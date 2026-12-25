"""Blender modelling kit of the settlements, extraction, military and landmark improvements (run.py drives it).

Coordinates are the game's: +X right, +Y up, +Z the front (toward the default camera). Pieces are authored at the
procedural kit's life-ish size and enlarged by SCALE as their vertices are made, so the old layouts carry over; the
part offsets passed to at() are world units (a hex tile has corner radius 1, inner radius ~0.87) and are not scaled.

Each Part is one top-level glTF node. The renderer seats every part on the terrain at its own origin, so each
building stands upright on a slope; parts named "ground..." tilt with the ground instead, and parts named
"nodecal..." get no soft earth patch (ImprovementRenderer.Decals.cs puts one under every other part's vertices that
lie at or below y = 0.06 world units). Parts named "bank..." bend over the ground vertex by vertex. Foundations reach below y = 0 (FOOT) so nothing floats on a slope.

Surfaces follow the city wall kits (tools/art/walls_blender.py): every face corner carries a colour whose alpha names
this kit's surface kind, alpha = 1 - kind / 16: 0 plain, 1 rubble stone, 2 ashlar, 3 slate, 4 wood, 5 thatch,
6 plaster, 7 clay tile, 8 glow (fire, lamps, lit screens),
9 brick. The rgb tints the kind's texture (or is the colour of a
plain face); colours are authored as sRGB and stored as linear values. The export rewrites them into the shared
contract (surface.py, through SURFACES below).

Depth is geometry: walls are solids with doors and windows cut into them (Part.cut, a boolean difference), so a
reveal is a face of its own; silhouette edges are chamfered (bevel=). After a model is assembled, the occlusion bake
(surface.bake_occlusion, with OCCLUSION below) casts rays from every face corner against all of its parts and the
ground plane and darkens the colour where the sky is hidden (under eaves, in doorways, between buildings, at the foot
of walls), so a model is not evenly lit.
"""
from __future__ import annotations

import contextlib
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

from . import surface

SCALE = 2.0
FOOT = -0.05  # foundations reach this deep (authoring units)
CARRIED = "Carried"  # the UV layer that says whose ground carries a vertex of a bank part (Part._name_places)

PLAIN, RUBBLE, ASHLAR, SLATE, WOOD, THATCH, PLASTER, TILE, GLOW, BRICK = range(10)
KIND_STEPS = 16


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


def carrier_uv(x, z):
    """The place (x, z), in authoring units, as the UV of a vertex its ground carries: glTF counts v the other way, so the game reads (x, z)."""
    return x * SCALE, 1 - z * SCALE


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
        self.sheets: list[tuple] = []  # single faces, added last: (points, kind, rgb, out)
        self.offset = (0.0, 0.0, 0.0)
        self.yaw = 0.0
        self.seat = 0.0
        self.carried = None  # for a bank part: a function of (x, z) and
        self.rigid = 0.0  # a size, see _name_places
        self.skin = None  # for a part with a texture of its own: what gives it to all the model's parts that name it (rockpack.py)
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
        for face in faces:
            for loop in face.loops:
                self.paint_corner(loop, kind, rgb)

    def paint_corner(self, loop, kind: int, rgb):
        loop[self.colour] = (*(_linear(c) for c in rgb), 1.0 - kind / KIND_STEPS)

    def weather(self, faces, kind: int, rgb, spread=0.07, worn=0.06):
        """Paint each face in its own slightly lighter or darker tone of rgb, those facing up a little lighter still, as worn
        and dusted surfaces are, so that no surface is one flat colour."""
        for face in faces:
            if face.is_valid:
                self.paint([face], kind, shade(rgb, (1 + worn * face.normal.z) * self.random.uniform(1 - spread, 1 + spread)))
        return faces

    def sheet(self, points, kind: int, rgb, out):
        """One face with no solid behind it (a shingle), seen from the side out points to (a direction)."""
        frame = self._frames[-1]
        self.sheets.append(([frame @ Vector(q) for q in points], kind, rgb, frame.to_3x3() @ Vector(out)))

    def _lay_sheets(self):
        """Add the sheets. Kept out of the solids until these are finished: with no inside of their own, their normals
        could not be told by recalculation."""
        for points, kind, rgb, out in self.sheets:
            face = self.bm.faces.new([self.bm.verts.new(_blender(q)) for q in points])
            face.normal_update()
            if face.normal.dot(_blender(out)) < 0:
                face.normal_flip()
            self.paint([face], kind, rgb)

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
        edges = _sorted({e for f in faces for e in f.edges})
        bmesh.ops.dissolve_limit(self.bm, angle_limit=0.0005, use_dissolve_boundaries=False, edges=edges)
        faces = _sorted({f for v in verts if v.is_valid for f in v.link_faces})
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

    def shell(self, rings, apex, kind, tones):
        """A closed solid of rings of points, lowest first, each as long as the last and turned half a step on from it, under
        one apex point: rock faces, slopes and heaps, which are not convex. Every facet takes one of tones, so the facets
        read apart in shade."""
        rows = [[self._v(q) for q in ring] for ring in rings]
        tip = self._v(apex)
        n = len(rows[0])
        faces = [self.bm.faces.new(rows[0])]
        for low, high in zip(rows, rows[1:]):
            for i in range(n):
                a, b, c, d = low[i], low[(i + 1) % n], high[(i + 1) % n], high[i]
                faces += [self.bm.faces.new((a, b, d)), self.bm.faces.new((b, c, d))]
        faces += [self.bm.faces.new((rows[-1][i], rows[-1][(i + 1) % n], tip)) for i in range(n)]
        for face in faces:
            self.paint([face], kind, self.random.choice(tones))
        return faces

    def land(self, outline, inside, deep, kind, tones):
        """A closed solid like a piece of land: outline is its foot, (x, z) points round it, inside (x, y, z) points of its
        surface, which is triangulated over them all, each facet in one of tones. Its foot reaches down to y = deep."""
        flat = [Vector(q) for q in outline] + [Vector((x, z)) for x, _, z in inside]
        n = len(outline)
        points, _, faces, *_ = delaunay_2d_cdt(flat, [], [list(range(n))], 1, 1e-6)
        if len(points) != len(flat):
            raise ValueError(f"{self.name}: points of a surface coincide")
        top = [self._v((x, 0.0, z)) for x, z in outline] + [self._v(q) for q in inside]
        low = [self._v((x, deep, z)) for x, z in outline]
        made = [self.bm.faces.new([top[i] for i in face]) for face in faces]
        made += [self.bm.faces.new((top[i], top[(i + 1) % n], low[(i + 1) % n], low[i])) for i in range(n)]
        made.append(self.bm.faces.new(low))
        for face in made:
            self.paint([face], kind, self.random.choice(tones))
        return made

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
        self._lay_sheets()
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
        return self._done(ob)

    def _done(self, ob) -> bpy.types.Object:
        """Shade the finished mesh flat, face by face, and stand it in its place."""
        _put_in_order(ob)
        mesh = ob.data
        mesh.name = self.name
        for polygon in mesh.polygons:
            polygon.use_smooth = False
        mesh.color_attributes.active_color = mesh.color_attributes["Color"]
        if self.carried is not None or self.rigid:
            self._name_places(mesh)
        self._stand(ob)
        return ob

    def _stand(self, ob):
        """Put the finished object where at() placed the part."""
        ob.data.transform(Matrix.Translation((0.0, self.seat, 0.0)))
        ob.location = Vector((self.offset[0], -self.offset[2], self.offset[1])) + Matrix.Rotation(self.yaw, 3, "Z") @ Vector((0.0, -self.seat, 0.0))
        ob.rotation_euler = (0.0, 0.0, self.yaw)

    def _name_places(self, mesh):
        """Write into the UVs of a bank part whose ground carries each vertex (ImprovementRenderer.Contours.cs): what carried
        makes of its place (x, z), in authoring units, or that place itself without one. Every loose piece no wider than
        rigid keeps its shape: the ground at its middle carries it whole."""
        places = [(v.co.x, v.co.y) for v in mesh.vertices]
        root = list(range(len(places)))

        def find(i):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i

        for edge in mesh.edges:
            a, b = (find(i) for i in edge.vertices)
            root[a] = b
        pieces: dict[int, list[int]] = {}
        for i in range(len(places)):
            pieces.setdefault(find(i), []).append(i)
        for piece in pieces.values():
            lo, hi = ([f(places[i][k] for i in piece) for k in (0, 1)] for f in (min, max))
            if max(hi[0] - lo[0], hi[1] - lo[1]) <= self.rigid * SCALE:
                for i in piece:
                    places[i] = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
        if self.carried is not None:
            carried = (self.carried(x / SCALE, -y / SCALE) for x, y in places)
            places = [(u * SCALE, -w * SCALE) for u, w in carried]
        layer = mesh.uv_layers.new(name=CARRIED)
        for loop in mesh.loops:
            x, y = places[loop.vertex_index]
            layer.data[loop.index].uv = (x, 1 + y)  # glTF counts v the other way, so the game reads (x, z)


def _sorted(elements):
    """Edges or faces in the order of their places: Blender hands hulls and unions out in the order of memory addresses, which differ from run
    to run."""
    return sorted(elements, key=lambda e: tuple(sorted(tuple(round(c, 6) for c in v.co) for v in e.verts)))


def _put_in_order(ob):
    """Lay an object's mesh out anew with its vertices and faces in the order of their places, so that a rebuild writes the same bytes."""
    old = ob.data
    count = len(old.vertices)
    co = np.empty(count * 3, dtype=np.float32)
    old.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    order = np.lexsort(np.round(co, 6).T[::-1])
    rank = np.empty(count, dtype=int)
    rank[order] = np.arange(count)
    faces = []
    for polygon in old.polygons:
        ring = [int(rank[v]) for v in polygon.vertices]
        first = ring.index(min(ring))
        loops = list(polygon.loop_indices)
        faces.append((ring[first:] + ring[:first], loops[first:] + loops[:first]))
    faces.sort(key=lambda f: f[0])
    mesh = bpy.data.meshes.new(old.name + "_ordered")
    mesh.from_pydata(co[order].tolist(), [], [ring for ring, _ in faces])
    loops = np.array([i for _, of in faces for i in of])
    for name, kind in [(a.name, a.data_type) for a in old.attributes if a.domain == "CORNER" and not a.name.startswith(".")]:
        part, wide = {"FLOAT2": ("vector", 2), "FLOAT_VECTOR": ("vector", 3), "FLOAT_COLOR": ("color", 4)}[kind]
        values = np.empty(len(loops) * wide, dtype=np.float32)
        old.attributes[name].data.foreach_get(part, values)
        made = mesh.uv_layers.new(name=name) if kind == "FLOAT2" else mesh.attributes.new(name, kind, "CORNER")
        mesh.attributes[made.name].data.foreach_set(part, values.reshape(-1, wide)[loops].ravel())
    ob.data = mesh
    bpy.data.meshes.remove(old)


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


def at(part: Part, x: float, z: float, yaw: float = 0.0, seat: float = 0.0) -> Part:
    """Put a part at (x, z) world units on the tile, turned by yaw about +Y. It is seated on the ground seat world units in
    front of that point: where the ground falls to its front, its near foot then meets the ground and its back sinks in,
    instead of its near side standing bare on a deep foundation."""
    part.seat = seat
    part.offset = (x, 0.0, z)
    part.yaw = yaw
    return part


# --- the runtime contract (surface.py) -------------------------------------------------------------------------------

# This kit's colours tint the kind's texture (its shader drew colour times texture), so a face averages to the colour
# times the texture's mean. Its plain mottle averaged 0.98, and its glow was emitted at strength 1.
SURFACES = {
    PLAIN: (surface.PLAIN, 0.98),
    RUBBLE: surface.tint(surface.RUBBLE), ASHLAR: surface.tint(surface.ASHLAR), SLATE: surface.tint(surface.SLATE),
    WOOD: surface.tint(surface.WOOD), THATCH: surface.tint(surface.THATCH), PLASTER: surface.tint(surface.PLASTER),
    TILE: surface.tint(surface.TILE),
    GLOW: surface.glow(1.0),
    BRICK: (surface.BRICK, 1.0),
}
OCCLUSION = {"rays": 32, "reach": 0.22, "strength": 0.45, "floor": 0.0, "inset": 0.08, "buried": True}


def model(build) -> list:
    """The model's parts as finished objects in the (empty) scene."""
    parts = build()
    objects = [part.finish() for part in parts]
    # A part of another kit has no skin of this one.
    skins = [getattr(part, "skin", None) for part in parts]
    for skin in dict.fromkeys(s for s in skins if s):
        skin([(part, ob) for part, ob, own in zip(parts, objects, skins) if own == skin])
    return objects
