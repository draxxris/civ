"""Blender modelling kit for the terrain improvement models (tools/art/improvement_blender.py drives it).

Coordinates are the game's: +X right, +Y up, +Z the front (toward the default camera). Pieces are authored at the
procedural kit's life-ish size and enlarged by SCALE as their vertices are made, so the old layouts carry over; the
part offsets passed to at() are world units (a hex tile has corner radius 1, inner radius ~0.87) and are not scaled.

Each Part is one top-level glTF node. The renderer seats every part on the terrain at its own origin, so each
building stands upright on a slope; parts named "ground..." tilt with the ground instead, and parts named
"nodecal..." get no soft earth patch (ImprovementRenderer.Decals.cs puts one under every other part's vertices that
lie at or below y = 0.06 world units). Foundations reach below y = 0 (FOOT) so nothing floats on a slope.

Surfaces follow the city wall kits (tools/art/walls_blender.py): every face corner carries a colour whose alpha names
the surface kind, alpha = 1 - kind / 8, and the improvement shader (src/Ariel.Godot/shaders/improvement.gdshader)
draws the kind's texture tinted by the rgb, or the rgb itself on a plain face. Kinds 0-4 are the wall kinds:
0 plain, 1 rubble stone, 2 ashlar, 3 slate, 4 wood; then 5 thatch, 6 plaster, 7 clay tile, 8 glow (fire, lamps,
lit screens: the rgb is emitted). Colours are authored as sRGB and stored as linear values.

Depth is geometry: walls are solids with doors and windows cut into them (Part.cut, a boolean difference), so a
reveal is a face of its own; silhouette edges are chamfered (bevel=). After a model is assembled, bake_occlusion
casts rays from every face corner against all of its parts and the ground plane and darkens the colour where the
sky is hidden (under eaves, in doorways, between buildings, at the foot of walls), so a model is not evenly lit.
"""
from __future__ import annotations

import contextlib
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SCALE = 2.0
FOOT = -0.05  # foundations reach this deep (authoring units)

PLAIN, RUBBLE, ASHLAR, SLATE, WOOD, THATCH, PLASTER, TILE, GLOW = range(9)


def srgb(hex_colour: int) -> tuple[float, float, float]:
    return tuple(((hex_colour >> shift) & 0xFF) / 255 for shift in (16, 8, 0))


def grey(v: float) -> tuple[float, float, float]:
    return (v, v, v)


def shade(rgb, f: float):
    return tuple(min(1.0, c * f) for c in rgb)


def _linear(c: float) -> float:
    """An sRGB value as linear light: the shader takes the vertex colour as linear albedo (and the fog shade
    multiplies it linearly), so swatches are authored in sRGB and stored linear."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _blender(p) -> Vector:
    """Game (+Y up, +Z front) to Blender (+Z up, -Y front), scaled to world units."""
    return Vector((p[0] * SCALE, -p[2] * SCALE, p[1] * SCALE))


def ngon(r, n, phase=0.0):
    return [(math.cos(phase + i * math.tau / n) * r, math.sin(phase + i * math.tau / n) * r) for i in range(n)]


class Part:
    """One part being built: a bmesh whose face corners carry (rgb, kind) colours, edges to chamfer, and cutter
    solids subtracted from it at the end."""

    def __init__(self, name: str, seed: int = 1):
        self.name = name
        self.bm = bmesh.new()
        self.colour = self.bm.loops.layers.float_color.new("Color")
        self.random = random.Random(seed)
        self.bevels: dict[float, list] = {}
        self.cutter: Part | None = None
        self.wall: Part | None = None
        self.offset = (0.0, 0.0, 0.0)
        self.yaw = 0.0
        self._frames = [Matrix.Identity(4)]

    # --- placement inside the part ---------------------------------------------------------------------------------

    @contextlib.contextmanager
    def place(self, x=0.0, z=0.0, yaw=0.0, y=0.0, roll=0.0):
        """Build the enclosed pieces moved to (x, y, z), turned by yaw about +Y and before that rolled about +Z
        (authoring units)."""
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(roll, 4, "Z")
        self._frames.append(self._frames[-1] @ m)
        try:
            yield self
        finally:
            self._frames.pop()

    @contextlib.contextmanager
    def walls(self):
        """Build the enclosed solids as the part's walls: the only solids the cuts (doors, windows, openings) go into.
        Cutting just these keeps the boolean from re-cutting every beam and trim piece that overlaps them. A part
        with cuts and no walls has the cuts taken out of everything."""
        if self.wall is None:
            self.wall = Part(self.name + "_wall")
        saved = self.bm, self.colour, self.bevels
        self.bm, self.colour, self.bevels = self.wall.bm, self.wall.colour, self.wall.bevels
        try:
            yield self
        finally:
            self.bm, self.colour, self.bevels = saved

    def _v(self, p):
        q = self._frames[-1] @ Vector((p[0], p[1], p[2]))
        return self.bm.verts.new(_blender(q))

    # --- surface ----------------------------------------------------------------------------------------------------

    def paint(self, faces, kind: int, rgb):
        value = (*(_linear(c) for c in rgb), 1.0 - kind / 8)
        for face in faces:
            for loop in face.loops:
                loop[self.colour] = value

    def _finish_solid(self, faces, kind, rgb, top, bevel):
        self.paint(faces, kind, rgb)
        if top is not None:
            ups = [f for f in faces if f.normal.z > 0.9]
            self.paint(ups, kind, top)
        if bevel:
            self.bevels.setdefault(bevel, []).extend(e for f in faces for e in f.edges)
        return faces

    # --- solids -----------------------------------------------------------------------------------------------------

    def hull(self, points, kind, rgb, top=None, bevel=0.0):
        """The convex hull of points."""
        verts = [self._v(p) for p in points]
        out = bmesh.ops.convex_hull(self.bm, input=verts)
        drop = list(dict.fromkeys(v for v in out["geom_interior"] + out["geom_unused"] if isinstance(v, bmesh.types.BMVert)))
        if drop:
            bmesh.ops.delete(self.bm, geom=drop, context="VERTS")
        faces = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace) and g.is_valid]
        # The hull comes as triangles: merge coplanar ones back into polygons, so a box has six faces and a chamfer
        # follows only its real edges.
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.dissolve_limit(self.bm, angle_limit=0.0005, use_dissolve_boundaries=False, edges=edges)
        faces = list({f for v in verts if v.is_valid for f in v.link_faces})
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)
        for f in faces:
            f.normal_update()
        return self._finish_solid(faces, kind, rgb, top, bevel)

    def box(self, x0, x1, y0, y1, z0, z1, kind, rgb, top=None, bevel=0.0, taper=0.0, skew=0.0):
        """An axis-aligned block (in the current frame). taper pulls the top in on every side, skew shifts it along X."""
        pts = [(x, y0, z) for x in (x0, x1) for z in (z0, z1)]
        pts += [(x + skew + (taper if x == x0 else -taper), y1, z + (taper if z == z0 else -taper))
                for x in (x0, x1) for z in (z0, z1)]
        return self.hull(pts, kind, rgb, top, bevel)

    def prism(self, outline, y0, y1, kind, rgb, top=None, bevel=0.0, shrink=1.0, lift=None):
        """A convex outline of (x, z) points extruded from y0 to y1; shrink < 1 tapers the top toward the centre."""
        cx = sum(p[0] for p in outline) / len(outline)
        cz = sum(p[1] for p in outline) / len(outline)
        pts = [(x, y0, z) for x, z in outline]
        pts += [(cx + (x - cx) * shrink, y1 if lift is None else y1 + lift(x, z), cz + (z - cz) * shrink) for x, z in outline]
        return self.hull(pts, kind, rgb, top, bevel)

    def drum(self, cx, cz, r0, r1, y0, y1, kind, rgb, n=10, top=None, bevel=0.0, phase=0.0):
        pts = [(cx + x, y0, cz + z) for x, z in ngon(r0, n, phase)] + [(cx + x, y1, cz + z) for x, z in ngon(r1, n, phase)]
        return self.hull(pts, kind, rgb, top, bevel)

    def cone(self, cx, cz, r, y0, y1, kind, rgb, n=10, phase=0.0, apex=(0.0, 0.0), bevel=0.0):
        pts = [(cx + x, y0, cz + z) for x, z in ngon(r, n, phase)] + [(cx + apex[0], y1, cz + apex[1])]
        return self.hull(pts, kind, rgb, None, bevel)

    def beam(self, a, b, t, kind, rgb, t2=None):
        """A square-section timber from a to b (t wide, t2 deep)."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        t2 = t if t2 is None else t2
        corners = [side * sx * t / 2 + up * sy * t2 / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return self.hull([a + c for c in corners] + [b + c for c in corners], kind, rgb)

    def log(self, a, b, r, kind=WOOD, rgb=(0.55, 0.42, 0.3), n=6):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        ring = [side * math.cos(i * math.tau / n) * r + up * math.sin(i * math.tau / n) * r for i in range(n)]
        return self.hull([a + c for c in ring] + [b + c for c in ring], kind, rgb)

    def rock(self, x, y, z, size, kind, rgb, squash=0.7, jitter=0.28):
        """A rough faceted boulder."""
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        pts = []
        for v in bm.verts:
            j = Vector([self.random.uniform(-jitter, jitter) for _ in range(3)])
            pts.append((x + (v.co.x + j.x) * size, y + (v.co.z + j.z) * size * squash, z + (v.co.y + j.y) * size))
        bm.free()
        f = self.random.uniform(0.88, 1.08)
        return self.hull(pts, kind, shade(rgb, f))

    def mound(self, x, z, rx, rz, h, kind, rgb, rings=3, n=10, y0=FOOT, rough=0.15):
        """A heap: a lumpy dome from y0 up to h."""
        pts = [(x, h, z)]
        for ring in range(rings):
            t = (ring + 1) / rings
            y = h * math.cos(t * math.pi / 2) if ring < rings - 1 else y0
            s = math.sin(t * math.pi / 2)
            for i in range(n):
                a = (i + 0.5 * ring) * math.tau / n
                j = 1 - rough + 2 * rough * self.random.random()
                pts.append((x + math.cos(a) * rx * s * j, y, z + math.sin(a) * rz * s * j))
        return self.hull(pts, kind, rgb)

    def panel(self, pts, kind, rgb, thick=0.002):
        """A thin flat sheet (cloth, hide, sign) from a convex outline in a plane, given thickness along its normal."""
        a, b, c = (Vector(p) for p in pts[:3])
        n = (b - a).cross(c - a).normalized() * thick / 2
        return self.hull([Vector(p) + n for p in pts] + [Vector(p) - n for p in pts], kind, rgb)

    # --- openings ---------------------------------------------------------------------------------------------------

    def cut(self, x0, x1, y0, y1, z0, z1, kind, rgb):
        """Subtract a block from the part at the end; the faces it leaves (reveals, floor, back) take kind and rgb."""
        if self.cutter is None:
            self.cutter = Part(self.name + "_cut")
        self.cutter._frames = [self._frames[-1].copy()]
        self.cutter.box(x0, x1, y0, y1, z0, z1, kind, rgb)

    def cut_hull(self, points, kind, rgb):
        if self.cutter is None:
            self.cutter = Part(self.name + "_cut")
        self.cutter._frames = [self._frames[-1].copy()]
        self.cutter.hull(points, kind, rgb)

    # --- finishing --------------------------------------------------------------------------------------------------

    def _chamfer(self):
        bm = self.bm
        for offset, edges in self.bevels.items():
            edges = [e for e in dict.fromkeys(edges) if e.is_valid]
            if edges:
                bmesh.ops.bevel(bm, geom=edges, offset=offset * SCALE, segments=1, affect="EDGES", clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    def finish(self) -> bpy.types.Object:
        self._chamfer()
        if self.wall is not None:
            self.wall._chamfer()
            walls = _object(self.name + "_wall", self.wall.bm)
            if self.cutter is not None:
                _subtract(walls, self.cutter)
            self.bm.from_mesh(walls.data)
            data = walls.data
            bpy.data.objects.remove(walls)
            bpy.data.meshes.remove(data)
            ob = _object(self.name, self.bm)
        else:
            ob = _object(self.name, self.bm)
            if self.cutter is not None:
                _subtract(ob, self.cutter)
        mesh = ob.data
        mesh.name = self.name
        for polygon in mesh.polygons:
            polygon.use_smooth = False
        mesh.color_attributes.active_color = mesh.color_attributes["Color"]
        ob.location = Vector((self.offset[0], -self.offset[2], self.offset[1]))
        ob.rotation_euler = (0.0, 0.0, self.yaw)
        return ob


def _subtract(ob, cutter_part: Part):
    """Apply the cutter solids to the object as an exact boolean difference."""
    cutter = _object(ob.name + "_cut", cutter_part.bm)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object, mod.use_self = "DIFFERENCE", "EXACT", cutter, True
    evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    old = ob.data
    ob.modifiers.clear()
    ob.data = mesh
    bpy.data.meshes.remove(old)
    data = cutter.data
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(data)


def _object(name: str, bm) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def at(part: Part, x: float, z: float, yaw: float = 0.0) -> Part:
    """Put a part at (x, z) world units on the tile, turned by yaw about +Y."""
    part.offset = (x, 0.0, z)
    part.yaw = yaw
    return part


# --- ambient occlusion ------------------------------------------------------------------------------------------------

def _hemisphere(count: int) -> list[Vector]:
    """Cosine-weighted directions about +Z (a fixed spiral, so every bake is the same)."""
    dirs = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(count):
        r = math.sqrt((i + 0.5) / count)
        a = i * golden
        dirs.append(Vector((math.cos(a) * r, math.sin(a) * r, math.sqrt(max(0.0, 1 - r * r)))))
    return dirs


def bake_occlusion(objects, rays: int = 32, reach: float = 0.22, floor: float = 0.55):
    """Darken every face corner's colour by how much of its sky the model and the ground hide: rays from the corner
    (nudged into its face and off it) over the hemisphere around the face normal, each blocked ray counting more
    the closer its hit, within reach world units. The ground is the plane y = 0 around the model."""
    verts, polys = [], []
    for ob in objects:
        mw = ob.matrix_world
        base = len(verts)
        verts += [mw @ v.co for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
    dirs = _hemisphere(rays)
    for ob in objects:
        mesh = ob.data
        mw = ob.matrix_world
        rot = mw.to_3x3()
        colours = mesh.attributes["Color"].data
        co = [mw @ v.co for v in mesh.vertices]
        for p in mesh.polygons:
            n = (rot @ p.normal).normalized()
            t = n.orthogonal().normalized()
            b = n.cross(t)
            centre = sum((co[i] for i in p.vertices), Vector()) / len(p.vertices)
            world_dirs = [t * d.x + b * d.y + n * d.z for d in dirs]
            for li, vi in zip(p.loop_indices, p.vertices):
                origin = co[vi] + (centre - co[vi]) * 0.08 + n * 0.002
                blocked = 0.0
                for d in world_dirs:
                    hit = None
                    if d.z < -1e-4 and origin.z > 0:
                        g = origin.z / -d.z
                        if g < reach:
                            hit = g
                    elif origin.z <= 0:
                        hit = 0.0
                    loc, _, _, dist = tree.ray_cast(origin, d, reach)
                    if loc is not None and (hit is None or dist < hit):
                        hit = dist
                    if hit is not None:
                        blocked += 1.0 - 0.6 * hit / reach
                ao = 1.0 - blocked / len(dirs)
                k = floor + (1 - floor) * ao
                c = colours[li].color
                colours[li].color = (c[0] * k, c[1] * k, c[2] * k, c[3])
