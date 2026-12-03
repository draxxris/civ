"""Shared Blender modelling for the terrain improvement models (tools/art/improvement_models_blender.py).

Each improvement is one GLB, <module>/art/models/<id suffix>.glb, in the contract ImprovementRenderer reads: every
top-level node is one *part*, placed at its offset from the tile centre and seated on the ground there, +Y up and +Z
the front (toward the default camera). Sizes are world units: a hex tile has corner radius 1 and inner radius ~0.87,
scatter trees stand ~0.4 and units ~0.85. A part reaches below y = 0 (FOOT) so it stays seated on a slope. Part name
prefixes keep their meaning: "ground*" tilts with the surface, "nodecal*" gets no earth patch, and "cover_<texture>"
is a flat patch the renderer drapes over the height field and paints with src/Ariel.Godot/Improvements/<texture>.png
(its UVs place the texture; its vertex colour alpha feathers the edge).

Faces are built with city_kit's bmesh helpers (Mesh, Frame, Building, cut_into: openings are real recesses cut out of
solid walls). Each face carries a *paint*: a colour and a surface kind. The export writes the colour (sRGB values, as
the renderer shows them unconverted) into the vertex colour and the kind into its alpha, alpha = 1 - kind / 16, so an
old procedural model (alpha 1) reads as PLAIN. The improvement shader (src/Ariel.Godot/shaders/improvement.gdshader)
draws the kind's pattern (planks, thatch, tiles, stone...) over the colour and shades the ambient light. The scene
extra "shader": "improvement" asks the renderer for that material.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_kit  # noqa: E402
from city_kit import FRONT, WORLD, Building, Frame, Mesh, P, cut_into  # noqa: E402,F401
from content_roots import module_dir  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
FOOT = -0.1  # foundations reach this far below the seat point
SLOTS = 64  # paints per part (material slots)

# Surface kinds: mirrored in improvement.gdshader.
PLAIN, PLASTER, STONE, BOARDS, LOGS, THATCH, SHINGLE, TILE, GLASS, METAL, FOLIAGE, CLOTH, HAY, PANEL, DOOR, GLOW = range(16)


def rgb(hex_colour: int) -> tuple[float, float, float]:
    return tuple(((hex_colour >> shift) & 0xFF) / 255 for shift in (16, 8, 0))


def paint(hex_colour: int, kind: int = PLAIN) -> tuple:
    """A face paint: (r, g, b) and the surface kind."""
    return (rgb(hex_colour), kind)


def models_dir(mod: str = "World") -> Path:
    return module_dir(mod) / "art" / "models"


class Part:
    """One top-level node: a Building (main mesh m, wall solid, cutters cut) and the paints its faces use."""

    def __init__(self, name: str, x: float = 0.0, z: float = 0.0, yaw: float = 0.0):
        self.name, self.offset, self.yaw = name, (x, 0.0, z), yaw
        self.b = Building()
        self.paints: list[tuple] = []
        self.uv: dict | None = None  # a cover's texture placement

    @property
    def m(self) -> Mesh:
        return self.b.m

    def slot(self, p) -> int:
        if p not in self.paints:
            if len(self.paints) >= SLOTS:
                raise ValueError(f"{self.name}: more than {SLOTS} paints")
            self.paints.append(p)
        return self.paints.index(p)

    def target(self, to: str) -> Mesh:
        return {"m": self.b.m, "wall": self.b.wall, "cut": self.b.cut}[to]

    # Primitives. Coordinates are the part's own, in world units.

    def poly(self, pts, p, inside, to="m"):
        self.target(to).poly(pts, self.slot(p), inside)

    def box(self, x0, x1, y0, y1, z0, z1, p, to="m", skip=("j0",), bevel=0.0, frame=WORLD):
        """An axis-aligned block (u, y, d in a frame's axes); bevel > 0 chamfers every edge (a convex hull)."""
        if bevel > 0:
            b = min(bevel, (x1 - x0) / 3, (y1 - y0) / 3, (z1 - z0) / 3)
            pts = []
            for u in (x0, x1):
                for y in (y0, y1):
                    for d in (z0, z1):
                        su, sy, sd = (1 if u == x0 else -1), (1 if y == y0 else -1), (1 if d == z0 else -1)
                        pts += [frame.pt(u + su * b, y, d), frame.pt(u, y + sy * b, d), frame.pt(u, y, d + sd * b)]
            self.hull(pts, p, to)
            return
        self.target(to).box(frame, x0, x1, y0, y1, z0, z1, self.slot(p), skip=skip)

    def hull(self, pts, p, to="m", ends=None, axis=None):
        """The convex hull of points, coplanar triangles merged into polygons. With ends, the faces square to axis
        (a game-space direction) take that paint instead: the sawn ends of a log."""
        bm = bmesh.new()
        for q in pts:
            bm.verts.new(P(*q))
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.dissolve_limit(bm, angle_limit=0.002, verts=bm.verts, edges=bm.edges)
        if ends is not None:
            along = P(*axis).normalized()
            paints = p

            def p(face):
                return ends if abs(face.normal.dot(along)) > 0.9 else paints
        self.absorb(bm, p, to)
        bm.free()

    def absorb(self, bm, p, to="m", matrix=None):
        """Copy a bmesh's faces (Blender coordinates) into the target mesh, painted p (by face index if p is a list of
        paints, or p(face) if it is a function)."""
        target = self.target(to).bm
        bm.faces.index_update()
        vmap = {}
        for v in bm.verts:
            if v.link_faces:
                vmap[v] = target.verts.new(matrix @ v.co if matrix else v.co)
        for f in bm.faces:
            try:
                nf = target.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            paint_ = p(f) if callable(p) else p[f.index % len(p)] if isinstance(p, list) else p
            nf.material_index = self.slot(paint_)

    def cyl(self, cx, cz, r0, r1, y0, y1, p, sides=10, caps=True, to="m", phase=0.0, top=None):
        """An upright cylinder or cone frustum; r1 = 0 makes a cone. top paints the top cap."""
        ring = [(math.cos(phase + i * math.tau / sides), math.sin(phase + i * math.tau / sides)) for i in range(sides)]
        s = self.slot(p)
        mesh = self.target(to)
        inside = (cx, (y0 + y1) / 2, cz)
        for i in range(sides):
            a, b = ring[i], ring[(i + 1) % sides]
            if r1 > 0:
                mesh.poly([(cx + a[0] * r0, y0, cz + a[1] * r0), (cx + b[0] * r0, y0, cz + b[1] * r0),
                           (cx + b[0] * r1, y1, cz + b[1] * r1), (cx + a[0] * r1, y1, cz + a[1] * r1)], s, inside)
            else:
                mesh.poly([(cx + a[0] * r0, y0, cz + a[1] * r0), (cx + b[0] * r0, y0, cz + b[1] * r0), (cx, y1, cz)], s,
                          inside)
        if caps:
            if r1 > 0:
                mesh.poly([(cx + q[0] * r1, y1, cz + q[1] * r1) for q in ring], self.slot(top) if top else s, inside)
            mesh.poly([(cx + q[0] * r0, y0, cz + q[1] * r0) for q in ring], s, inside)

    def rod(self, a, b, r, p, sides=6, to="m", ends=None):
        """A round bar from point a to point b; ends paints its two end faces."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        pts = []
        for i in range(sides):
            t = i * math.tau / sides
            off = (side * math.cos(t) + up * math.sin(t)) * r
            pts += [tuple(a + off), tuple(b + off)]
        self.hull(pts, p, to, ends=ends, axis=tuple(axis))

    def beam(self, a, b, w, p, h=None, to="m"):
        """A square timber from point a to point b, w wide and h deep."""
        a, b = Vector(a), Vector(b)
        h = w if h is None else h
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        pts = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            off = side * sx * w / 2 + up * sy * h / 2
            pts += [tuple(a + off), tuple(b + off)]
        self.hull(pts, p, to)

    def blob(self, centre, radius, p, seed=0, squash=1.0, subdiv=1, jitter=0.22, to="m"):
        """A lumpy ball (icosphere with its points pushed about): crowns, hay, bushes, boulders."""
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
        rng = random.Random(seed)
        for v in bm.verts:
            k = 1 + rng.uniform(-jitter, jitter)
            v.co = Vector((v.co.x * k, v.co.y * k, v.co.z * k * squash))
        cx, cy, cz = centre
        self.absorb(bm, p, to, Matrix.Translation(P(cx, cy, cz)) @ Matrix.Scale(radius, 4))
        bm.free()

    def prism(self, outline, x0, x1, sides, ends, to="m"):
        """An outline of (z, y) points, convex and in order, extruded along X; sides is a paint or one per edge."""
        n = len(outline)
        side_slots = [self.slot(sides[k] if isinstance(sides, list) else sides) for k in range(n)]
        cy = sum(q[1] for q in outline) / n
        cz = sum(q[0] for q in outline) / n
        self.target(to).prism(outline, x0, x1, (side_slots, self.slot(ends)), ((x0 + x1) / 2, cy, cz))

    def gable(self, w, d, y0, rise, over, roof, end, thick=0.012, x=0.0, z=0.0, ridge=None, overx=None, to="m"):
        """A gable roof over a w (along X) by d body whose walls end at y0, ridge along X: two slabs thick deep, eaves
        overhanging by over (gable ends by overx), and end painting the gable triangles. Returns the ridge height."""
        overx = over * 0.8 if overx is None else overx
        a = d / 2 + over
        tip = y0 - over * rise / (d / 2)
        top = y0 + rise
        xa, xb = x - w / 2 - overx, x + w / 2 + overx
        # The slab's underside runs through the top edge of the walls, so nothing on the wall pokes through it.
        lift = thick * math.hypot(1.0, rise / (d / 2))
        for s in (-1, 1):
            pts = []
            for xx in (xa, xb):
                pts += [(xx, tip + lift, z + s * a), (xx, top + lift, z), (xx, tip, z + s * a), (xx, top, z)]
            self.hull(pts, roof, to)
        for sx in (-1, 1):
            xe = x + sx * w / 2
            self.poly([(xe, y0, z - d / 2), (xe, y0, z + d / 2), (xe, top, z)], end, (x, y0, z), to)
        top += lift
        if ridge:
            self.box(xa - 0.004, xb + 0.004, top - 0.01, top + 0.007, z - 0.012, z + 0.012, ridge, to, bevel=0.003)
        return top

    def hip(self, w, d, y0, rise, over, roof, x=0.0, z=0.0, thick=0.01, to="m"):
        """A hipped roof (pyramid when w == d) over a w by d body ending at y0."""
        hw, hd = w / 2 + over, d / 2 + over
        drop = over * rise / (min(w, d) / 2)
        y = y0 - drop
        r = max(hw - hd, 0.0)
        pts = [(x - hw, y, z - hd), (x + hw, y, z - hd), (x + hw, y, z + hd), (x - hw, y, z + hd),
               (x - hw, y - thick, z - hd), (x + hw, y - thick, z - hd), (x + hw, y - thick, z + hd), (x - hw, y - thick, z + hd)]
        pts += [(x - r, y0 + rise, z), (x + r, y0 + rise, z)] if r > 1e-4 else [(x, y0 + rise, z)]
        self.hull(pts, roof, to)
        return y0 + rise

    # Walls with openings.

    def walls(self, w, d, y0, y1, p, x=0.0, z=0.0):
        """A solid wall block; openings cut into it with opening()."""
        self.box(x - w / 2, x + w / 2, y0, y1, z - d / 2, z + d / 2, p, to="wall", skip=())

    def opening(self, frame: Frame, u0, u1, y0, y1, back, depth=0.012, frame_paint=None, bars=False, sill=None):
        """A recess cut into the wall through the frame's face: its back (glass, door, dark) set depth deep, an
        optional surround standing proud of the wall, glazing bars and a sill."""
        self.b.cut.box(frame, u0, u1, y0, y1, -depth, 0.05, self.slot(back), skip=())
        self.b.m.box(frame, u0, u1, y0, y1, -depth, -depth + 0.002, self.slot(back), skip=("i0", "i1", "j0", "j1", "k0"))
        if bars and frame_paint:
            t = 0.0035
            uc, yc = (u0 + u1) / 2, (y0 + y1) / 2
            self.b.m.box(frame, uc - t / 2, uc + t / 2, y0, y1, -depth, -depth + 0.005, self.slot(frame_paint), skip=FRONT)
            self.b.m.box(frame, u0, u1, yc - t / 2, yc + t / 2, -depth, -depth + 0.005, self.slot(frame_paint), skip=FRONT)
        if frame_paint:
            t = 0.006
            s = self.slot(frame_paint)
            self.b.m.box(frame, u0 - t, u0, y0, y1 + t, 0, 0.005, s, skip=("k0",))
            self.b.m.box(frame, u1, u1 + t, y0, y1 + t, 0, 0.005, s, skip=("k0",))
            self.b.m.box(frame, u0 - t, u1 + t, y1, y1 + t, 0, 0.005, s, skip=("k0",))
        if sill:
            self.b.m.box(frame, u0 - 0.005, u1 + 0.005, y0 - 0.006, y0, 0, 0.01, self.slot(sill), skip=("k0",))

    def shutters(self, frame: Frame, u0, u1, y0, y1, p):
        w = (u1 - u0) * 0.5
        s = self.slot(p)
        self.b.m.box(frame, u0 - w - 0.006, u0 - 0.006, y0, y1, 0, 0.004, s, skip=("k0",))
        self.b.m.box(frame, u1 + 0.006, u1 + w + 0.006, y0, y1, 0, 0.004, s, skip=("k0",))


def faces_of(w, d, x=0.0, z=0.0):
    """The four wall frames of a w by d body: front (+Z), back, right (+X), left. Each frame's u runs left to right
    as seen from outside, centred on the wall."""
    return {
        "front": Frame(x, z + d / 2, 0, 1), "back": Frame(x, z - d / 2, 0, -1),
        "right": Frame(x + w / 2, z, 1, 0), "left": Frame(x - w / 2, z, -1, 0),
    }


def cover(name: str | None, texture: str, outline, tile: float, rings: int = 4, angle: float = 0.0, offset=(0.0, 0.0),
          feather: float = 0.12, seed: int = 0, x: float = 0.0, z: float = 0.0) -> Part:
    """A flat patch the renderer drapes over the ground and paints with the texture: outline(theta) is the distance
    from the centre to the edge at that angle (a star-shaped outline). Rings of points run from the centre to the
    edge; the last ring, feather further out with a wandering edge, fades to alpha 0. One texture tile spans tile
    world units, turned by angle."""
    part = Part(f"cover_{texture}" if name is None else name, x, z)
    part.uv = {"tile": tile, "angle": angle, "offset": offset}
    part.cover = {"outline": outline, "rings": rings, "feather": feather, "seed": seed}
    return part


def _cover_mesh(part: Part) -> bpy.types.Mesh:
    c, uvp = part.cover, part.uv
    rng = random.Random(c["seed"])
    n = 32
    angles = [i * math.tau / n for i in range(n)]
    bm = bmesh.new()
    centre = bm.verts.new(P(0, 0, 0))
    alpha = {centre: 1.0}
    rings = []
    for k in range(1, c["rings"] + 2):
        ring = []
        for a in angles:
            edge = c["outline"](a)
            if k <= c["rings"]:
                r = edge * k / c["rings"]
                al = 1.0
            else:
                r = edge + c["feather"] * rng.uniform(0.6, 1.4)
                al = 0.0
            v = bm.verts.new(P(math.cos(a) * r, 0, math.sin(a) * r))
            alpha[v] = al
            ring.append(v)
        rings.append(ring)
    for i in range(n):
        bm.faces.new([centre, rings[0][(i + 1) % n], rings[0][i]])
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([a[i], a[j], b[j], b[i]])
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    colour = bm.loops.layers.float_color.new("Color")
    uv = bm.loops.layers.uv.new("UVMap")
    ca, sa = math.cos(uvp["angle"]), math.sin(uvp["angle"])
    for f in bm.faces:
        for loop in f.loops:
            v = loop.vert
            gx, gz = v.co.x + part.offset[0], -v.co.y + part.offset[2]
            u = (ca * gx + sa * gz) / uvp["tile"] + uvp["offset"][0]
            w = (-sa * gx + ca * gz) / uvp["tile"] + uvp["offset"][1]
            loop[uv].uv = (u, 1 - w)
            loop[colour] = (1.0, 1.0, 1.0, alpha[v])
    mesh = bpy.data.meshes.new(part.name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.color_attributes.active_color = mesh.color_attributes["Color"]
    return mesh


def _object(part: Part, scale: float = 1.0) -> bpy.types.Object:
    """The part as a scene object. scale enlarges the part about its origin and moves it out from the model's
    origin by the same factor; a cover keeps its size (its outline and texture are laid in world units) and only
    moves."""
    if getattr(part, "cover", None):
        mesh = _cover_mesh(part)
    else:
        m = part.b.finish(part.name)
        ob = city_kit.object_of(m, part.name + "_tmp")
        mesh = ob.data
        bpy.data.objects.remove(ob)
        mesh.name = part.name
        attr = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        for poly in mesh.polygons:
            colour, kind = part.paints[min(poly.material_index, len(part.paints) - 1)]
            value = (*colour, 1.0 - kind / 16)
            for li in poly.loop_indices:
                attr.data[li].color = value
            poly.use_smooth = False
        mesh.color_attributes.active_color = attr
        mesh.materials.clear()
        mesh.transform(Matrix.Scale(scale, 4))
    ob = bpy.data.objects.new(part.name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = P(*part.offset) * scale
    ob.rotation_euler = (0, 0, part.yaw)
    return ob


def fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    city_kit.MATS.clear()
    city_kit.MATS.extend(bpy.data.materials.new(f"slot{i}") for i in range(SLOTS))


def build(parts: list[Part], clear: str = "tile", scale: float = 1.0, **extras) -> int:
    """Build the parts into a fresh scene with the model's scene extras; returns the triangle count (covers included).
    scale enlarges the whole model (but not its covers) so it reads at the game's camera distance."""
    fresh_scene()
    objects = [_object(p, scale) for p in parts]
    scene = bpy.context.scene
    if clear not in ("tile", "centre"):
        raise ValueError(f"clear must be tile or centre, not {clear}")
    scene["clear"] = clear
    scene["shader"] = "improvement"
    for key, value in extras.items():
        scene[key] = value
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objects)


def report_parts():
    """Print each part of the built scene: its triangles and its extent in the game's axes (x, y up, z front)."""
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        lo = [min(v.co[i] for v in ob.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in ob.data.vertices) for i in range(3)]
        print(f"  {ob.name}: {tris} triangles, x {lo[0]:.3f}..{hi[0]:.3f}, y {lo[2]:.3f}..{hi[2]:.3f}, "
              f"z {-hi[1]:.3f}..{-lo[1]:.3f}")


def write(path: Path):
    """Export the built scene as one GLB."""
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_extras=True, export_yup=True,
                              export_materials="NONE", export_vertex_color="ACTIVE", export_normals=True,
                              export_texcoords=True, export_apply=False, export_cameras=False, export_lights=False)


def preview(path: Path, size=900, distance=None, pitch=40.0):
    """A Workbench render of the current scene from the game's default angle (from +Z, looking down), vertex colours
    shown flat-lit with shadows and cavity, over a grass-coloured ground disc."""
    scene = bpy.context.scene
    for ob in list(scene.objects):
        if ob.name.startswith("cover_"):
            ob.hide_render = True
    bpy.ops.mesh.primitive_circle_add(vertices=6, radius=1.0, fill_type="NGON", location=(0, 0, -0.002))
    ground = bpy.context.active_object
    ground.rotation_euler = (0, 0, math.pi / 6)
    mat = bpy.data.materials.new("grass")
    mat.diffuse_color = (0.25, 0.4, 0.12, 1)
    ground.data.materials.append(mat)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = size, int(size * 0.7)
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "VERTEX"
    shading.show_shadows = True
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    scene.world = bpy.data.worlds.new("w")
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    scene.collection.objects.link(cam)
    scene.camera = cam
    t = math.radians(pitch)
    solid = [o for o in scene.objects if o.type == "MESH" and o is not ground and not o.name.startswith("cover_")]
    corners = [o.matrix_world @ Vector(c) for o in solid for c in o.bound_box]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    target = (lo + hi) / 2
    distance = distance if distance else max(0.5, (hi - lo).length * 1.6)
    cam.location = target + Vector((0, -math.cos(t), math.sin(t))) * distance
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
