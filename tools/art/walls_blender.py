"""Model the city wall kits in Blender: src/Ariel.Rules/Cities/art/models/walls.glb and high_walls.glb.

Run: mise run art:walls

The game lays each city's wall out itself (CityWallPlan in Ariel.Client.Core) from a kit of parts, so every part is a
top-level node at its own origin: "curtain" (one module, tiled along each wall edge), "tower" (on each outward corner),
and "gate". In the game's frame (glTF) local +X runs along the wall and +Z faces out of the city; the glTF
exporter turns Blender's -Y into +Z, so here the outside is -Y and up is +Z. Sizes are world units: a hex tile has a corner radius of 1.

The look follows tools/art/sources/walls/reference.png, recoloured: Walls in grey fieldstone rubble with square towers
and a timber gate under a stone arch; High Walls in lighter grey ashlar with battered bases, machicolations on corbels, round towers under
slate cones, and a gatehouse with a portcullis between two small drum towers. Geometry carries the depth (merlons,
plinths, string courses, corbels, the gate set back into its arch, rubble at the foot, chamfered edges); the stone,
slate and timber themselves are the wall_masonry shader's textures, chosen per face by the vertex colour alpha
(1 - kind / 8: 0 plain, 1 rubble, 2 ashlar, 3 slate, 4 timber, 5 paving: the pale flagstones of the wall walks
and tower tops, which a box lays with walk=True). On a textured face the colour is a brightness
multiplier; on a plain face (slits, passages, iron, water) it is the colour itself, stored as sRGB values.
Scene extra: cityRing (the tier).
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

PLAIN, RUBBLE, ASHLAR, SLATE, WOOD, PAVING = 0, 1, 2, 3, 4, 5

DARK = (0.07, 0.055, 0.045)
IRON = (0.2, 0.2, 0.21)
GOLD = (0.72, 0.58, 0.3)

MODULE = 0.204  # curtain module length
DEEP = -0.2  # foundations reach this deep so a part stays seated on a slope


class Part:
    """One kit part being built: a bmesh with a per-corner colour layer."""

    def __init__(self, name: str, seed: int = 1):
        self.name = name
        self.bm = bmesh.new()
        self.colour = self.bm.loops.layers.float_color.new("Color")
        self.random = random.Random(seed)
        self.bevel = []  # edges to chamfer

    def paint(self, faces, kind: int, shade=1.0):
        rgb = shade if isinstance(shade, tuple) else (shade, shade, shade)
        value = (*rgb, 1.0 - kind / 8)
        for face in faces:
            for loop in face.loops:
                loop[self.colour] = value

    def box(self, x0, x1, y0, y1, z0, z1, kind, shade=1.0, top=None, chamfer=True, taper=0.0, walk=False):
        """An axis-aligned block; top shades its upper face. taper pulls the top face in on the -Y (outer) side, for a
        battered wall. walk paves the upper face (a wall walk or tower top) in flagstones instead of the block's kind."""
        bm = self.bm
        v = [bm.verts.new(p) for p in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                       (x0, y0 + taper, z1), (x1, y0 + taper, z1), (x1, y1, z1), (x0, y1, z1)]]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        faces = [bm.faces.new([v[i] for i in q]) for q in quads]
        self.paint(faces, kind, shade)
        if walk:
            self.paint([faces[1]], PAVING, 1.0)
        elif top is not None:
            self.paint([faces[1]], kind, top)
        if chamfer:
            self.bevel += [e for f in faces[1:] for e in f.edges]
        return faces

    def prism(self, ring_bottom, ring_top, z0, z1, kind, shade=1.0, cap=True, apex=None):
        """A frustum between two rings of (x, y) points; apex makes a cone instead of a top ring."""
        bm = self.bm
        bottom = [bm.verts.new((x, y, z0)) for x, y in ring_bottom]
        faces = []
        if apex is not None:
            tip = bm.verts.new((apex[0], apex[1], z1))
            n = len(bottom)
            for i in range(n):
                faces.append(bm.faces.new([bottom[i], bottom[(i + 1) % n], tip]))
        else:
            top = [bm.verts.new((x, y, z1)) for x, y in ring_top]
            n = len(bottom)
            for i in range(n):
                faces.append(bm.faces.new([bottom[i], bottom[(i + 1) % n], top[(i + 1) % n], top[i]]))
            if cap:
                faces.append(bm.faces.new(top))
        self.paint(faces, kind, shade)
        return faces

    def drum(self, cx, cy, r0, r1, z0, z1, kind, shade=1.0, n=12, cap=True):
        ring = lambda r: [(cx + math.cos(i * math.tau / n) * r, cy + math.sin(i * math.tau / n) * r) for i in range(n)]
        return self.prism(ring(r0), ring(r1), z0, z1, kind, shade, cap)

    def cone(self, cx, cy, r, z0, z1, kind, shade=1.0, n=12):
        ring = [(cx + math.cos((i + 0.5) * math.tau / n) * r, cy + math.sin((i + 0.5) * math.tau / n) * r) for i in range(n)]
        return self.prism(ring, None, z0, z1, kind, shade, apex=(cx, cy))

    def rock(self, x, y, size, kind, shade):
        """A rough boulder half sunk into the ground."""
        m = Matrix.Translation((x, y, size * 0.2)) @ Matrix.Diagonal((size, size * 0.9, size * 0.7, 1))
        made = bmesh.ops.create_icosphere(self.bm, subdivisions=1, radius=1.0, matrix=m)
        for vert in made["verts"]:
            vert.co += Vector([self.random.uniform(-0.25, 0.25) * size for _ in range(3)])
        faces = list({f for vert in made["verts"] for f in vert.link_faces})
        self.paint(faces, kind, shade * self.random.uniform(0.85, 1.05))

    def finish(self, chamfer=0.0035) -> bpy.types.Object:
        bm = self.bm
        edges = [e for e in dict.fromkeys(self.bevel) if e.is_valid]
        if chamfer > 0 and edges:
            bmesh.ops.bevel(bm, geom=edges, offset=chamfer, segments=1, affect="EDGES", clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        for polygon in mesh.polygons:
            polygon.use_smooth = False
        mesh.color_attributes.active_color = mesh.color_attributes["Color"]
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def merlons(p, x0, x1, count, y0, y1, z, height, kind, shade, top):
    """count merlons spread evenly between x0 and x1, half the pitch wide, so modules tile without a seam."""
    pitch = (x1 - x0) / count
    for i in range(count):
        cx = x0 + (i + 0.5) * pitch
        p.box(cx - pitch * 0.27, cx + pitch * 0.27, y0, y1, z, z + height, kind, shade, top)


def foot_rocks(p, x0, x1, y, kind, shade, count):
    for _ in range(count):
        p.rock(p.random.uniform(x0, x1), y + p.random.uniform(-0.01, 0.006), p.random.uniform(0.006, 0.012), kind, shade)


def slit(p, x, y, z0, z1, width=0.008):
    """An arrow slit: a dark recess with a stone sill below it, on a face whose outside is -Y at depth y."""
    p.box(x - width / 2, x + width / 2, y - 0.0015, y + 0.004, z0, z1, PLAIN, DARK, chamfer=False)
    p.box(x - width, x + width, y - 0.004, y + 0.002, z0 - 0.004, z0, RUBBLE, 0.8)


# --- Walls (ancient): grey fieldstone rubble --------------------------------------------------------------------------

def walls_curtain():
    p = Part("curtain", 11)
    hl, t, h = MODULE / 2, 0.022, 0.132
    p.box(-hl, hl, -t - 0.008, t + 0.006, DEEP, 0.024, RUBBLE, 0.78, top=0.7, chamfer=False)  # plinth
    p.box(-hl, hl, -t, t, 0.024, h, RUBBLE, 1.0, chamfer=False, walk=True)
    p.box(-hl, hl, -t - 0.005, -t + 0.002, h - 0.03, h - 0.022, RUBBLE, 0.8, chamfer=False)  # string course
    p.box(-hl, hl, -t, -t + 0.012, h, h + 0.012, RUBBLE, 0.95, top=0.85, chamfer=False)  # parapet
    p.box(-hl, hl, t - 0.008, t, h, h + 0.008, RUBBLE, 0.9, top=0.85, chamfer=False)  # inner rail
    merlons(p, -hl, hl, 3, -t, -t + 0.012, h + 0.012, 0.022, RUBBLE, 1.0, 0.85)
    slit(p, 0, -t, 0.06, 0.088)
    foot_rocks(p, -hl, hl, -t - 0.012, RUBBLE, 0.75, 4)
    return p.finish()


def walls_tower():
    p = Part("tower", 12)
    t, h = 0.072, 0.2
    p.box(-t - 0.012, t + 0.012, -t - 0.012, t + 0.012, DEEP, 0.03, RUBBLE, 0.75, top=0.7)
    p.box(-t - 0.006, t + 0.006, -t - 0.006, t + 0.006, 0.03, h - 0.016, RUBBLE, 1.0, top=0.8)
    p.box(-t - 0.012, t + 0.012, -t - 0.012, t + 0.012, h - 0.016, h, RUBBLE, 0.85, walk=True)  # corbelled crown
    for sy, y0, y1 in ((-1, -t - 0.012, -t), (1, t, t + 0.012)):
        merlons(p, -t - 0.012, t + 0.012, 3, y0, y1, h, 0.026, RUBBLE, 1.0, 0.85)
    for sx in (-1, 1):  # side merlons, rotated by swapping axes
        for i in range(3):
            cy = -t - 0.012 + (i + 0.5) * (2 * t + 0.024) / 3
            if i == 1:
                x0, x1 = (-t - 0.012, -t) if sx < 0 else (t, t + 0.012)
                p.box(x0, x1, cy - 0.013, cy + 0.013, h, h + 0.026, RUBBLE, 1.0, 0.85)
    for z in (0.07, 0.13):
        slit(p, 0, -t - 0.006, z, z + 0.03)
    foot_rocks(p, -t, t, -t - 0.02, RUBBLE, 0.75, 4)
    return p.finish()


def walls_gate():
    p = Part("gate", 13)
    hw, d, h = 0.092, 0.03, 0.188
    ow, oh = 0.042, 0.1  # opening half width and height of the arch's springing
    p.box(-hw - 0.01, hw + 0.01, -d - 0.01, d + 0.01, DEEP, 0.026, RUBBLE, 0.75, top=0.7)
    for sx in (-1, 1):  # piers either side of the opening
        x0, x1 = sorted((sx * hw, sx * ow))
        p.box(x0, x1, -d, d, 0.026, h - 0.016, RUBBLE, 1.0, top=0.8)
    p.box(-ow, ow, -d, d, oh + 0.03, h - 0.016, RUBBLE, 1.0, top=0.8)  # over the arch
    # arch voussoirs: a ring of stones round the opening's head, standing proud of the face
    for i in range(7):
        a0, a1 = math.pi * i / 7, math.pi * (i + 1) / 7
        r0, r1 = ow, ow + 0.016
        pts = [(math.cos(a0) * r0, oh + math.sin(a0) * r0 * 0.7), (math.cos(a1) * r0, oh + math.sin(a1) * r0 * 0.7),
               (math.cos(a1) * r1, oh + math.sin(a1) * r1 * 0.7), (math.cos(a0) * r1, oh + math.sin(a0) * r1 * 0.7)]
        verts = [p.bm.verts.new((x, y, z)) for (x, z) in pts for y in (-d - 0.005, -d + 0.004)]
        faces = []
        for a, b in ((0, 2), (2, 4), (4, 6), (6, 0)):
            faces.append(p.bm.faces.new([verts[a], verts[b], verts[b + 1], verts[a + 1]]))
        faces.append(p.bm.faces.new([verts[0], verts[2], verts[4], verts[6]]))
        p.paint(faces, RUBBLE, 0.85)
    # the arch head fill above the opening, set back like the door
    p.box(-ow, ow, -d + 0.012, d, oh, oh + 0.03, PLAIN, DARK, chamfer=False)
    # timber gate leaves set back into the passage, with iron straps
    p.box(-ow, ow, -d + 0.012, -d + 0.02, 0.026, oh + 0.02, WOOD, 0.9, chamfer=False)
    for z in (0.045, 0.085):
        p.box(-ow, ow, -d + 0.01, -d + 0.012, z, z + 0.005, PLAIN, IRON, chamfer=False)
    p.box(-0.002, 0.002, -d + 0.01, -d + 0.012, 0.026, oh + 0.02, PLAIN, DARK, chamfer=False)
    p.box(-ow, ow, d - 0.008, d + 0.001, 0.026, oh + 0.02, PLAIN, DARK, chamfer=False)  # passage seen from inside
    p.box(-hw - 0.012, hw + 0.012, -d - 0.012, d + 0.012, h - 0.016, h, RUBBLE, 0.85, walk=True)
    for y0, y1 in ((-d - 0.012, -d), (d, d + 0.012)):
        merlons(p, -hw - 0.012, hw + 0.012, 4, y0, y1, h, 0.026, RUBBLE, 1.0, 0.85)
    slit(p, -0.068, -d, 0.08, 0.11)
    slit(p, 0.068, -d, 0.08, 0.11)
    foot_rocks(p, -hw, -ow - 0.01, -d - 0.02, RUBBLE, 0.75, 2)
    foot_rocks(p, ow + 0.01, hw, -d - 0.02, RUBBLE, 0.75, 2)
    return p.finish()


# --- High Walls (classical): light grey ashlar ------------------------------------------------------------------------

def machicolations(p, x0, x1, y_face, z, depth, count, kind):
    """Corbels under an overhanging parapet, with the dark drop holes between them."""
    pitch = (x1 - x0) / count
    p.box(x0, x1, y_face - depth, y_face, z - 0.018, z, PLAIN, DARK, chamfer=False)
    for i in range(count + 1):
        cx = x0 + i * pitch
        p.box(max(cx - 0.006, x0), min(cx + 0.006, x1), y_face - depth, y_face + 0.002, z - 0.022, z, kind, 0.82,
              chamfer=False)


def high_curtain():
    p = Part("curtain", 21)
    hl, t, h = MODULE / 2, 0.03, 0.22
    p.box(-hl, hl, -t - 0.03, t, DEEP, 0.06, ASHLAR, 0.82, top=0.75, chamfer=False, taper=0.026)  # battered base
    p.box(-hl, hl, -t, t, 0.06, h - 0.03, ASHLAR, 1.0, chamfer=False)
    p.box(-hl, hl, -t - 0.004, -t + 0.002, 0.06, 0.068, ASHLAR, 0.78, chamfer=False)  # torus moulding
    machicolations(p, -hl, hl, -t, h - 0.03, 0.018, 4, ASHLAR)
    p.box(-hl, hl, -t - 0.018, t, h - 0.03, h, ASHLAR, 1.0, chamfer=False, walk=True)  # overhanging parapet walk
    merlons(p, -hl, hl, 3, -t - 0.018, -t - 0.004, h, 0.04, ASHLAR, 1.0, 0.85)
    slit(p, 0, -t, 0.11, 0.15)
    foot_rocks(p, -hl, hl, -t - 0.035, ASHLAR, 0.72, 3)
    return p.finish()


def drum_tower(p, cx, cy, r, h, cone_h, n=12, slits=True):
    p.drum(cx, cy, r + 0.02, r, DEEP, 0.06, ASHLAR, 0.8, n=n, cap=False)  # battered foot
    p.drum(cx, cy, r, r, 0.06, h - 0.04, ASHLAR, 1.0, n=n, cap=False)
    p.drum(cx, cy, r, r + 0.014, h - 0.04, h - 0.026, ASHLAR, 0.8, n=n, cap=False)  # corbel ring
    p.drum(cx, cy, r + 0.014, r + 0.014, h - 0.026, h, ASHLAR, 1.0, n=n)
    for i in range(n):  # merlons round the crown, every other face
        if i % 2:
            continue
        a = (i + 0.5) * math.tau / n
        mx, my = cx + math.cos(a) * (r + 0.008), cy + math.sin(a) * (r + 0.008)
        p.box(mx - 0.008, mx + 0.008, my - 0.008, my + 0.008, h, h + 0.026, ASHLAR, 1.0, 0.85, chamfer=False)
    p.cone(cx, cy, r + 0.026, h + 0.012, h + 0.012 + cone_h, SLATE, 1.0, n=n)
    p.drum(cx, cy, r + 0.026, r + 0.026, h + 0.004, h + 0.012, SLATE, 0.7, n=n, cap=False)  # eaves band
    p.box(cx - 0.003, cx + 0.003, cy - 0.003, cy + 0.003, h + cone_h, h + cone_h + 0.03, PLAIN, GOLD, chamfer=False)
    if slits:
        for a in (-math.pi / 2 - 0.6, -math.pi / 2, -math.pi / 2 + 0.6):  # facing out (-Y) and to either side
            sx, sy = cx + math.cos(a) * r, cy + math.sin(a) * r
            obj = p.box(sx - 0.004, sx + 0.004, sy - 0.003, sy + 0.003, 0.13, 0.18, PLAIN, DARK, chamfer=False)
            bmesh.ops.rotate(p.bm, verts=list({v for f in obj for v in f.verts}), cent=(sx, sy, 0),
                             matrix=Matrix.Rotation(a + math.pi / 2, 3, "Z"))


def high_tower():
    p = Part("tower", 22)
    drum_tower(p, 0, 0, 0.1, 0.31, 0.15)
    foot_rocks(p, -0.08, 0.08, -0.12, ASHLAR, 0.72, 3)
    return p.finish()


def high_gate():
    p = Part("gate", 23)
    gw, d0, d1, h = 0.104, -0.074, 0.042, 0.27
    ow, oh = 0.046, 0.13
    p.box(-gw - 0.008, gw + 0.008, d0 - 0.008, d1 + 0.008, DEEP, 0.04, ASHLAR, 0.78, top=0.72)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * gw, sx * ow))
        p.box(x0, x1, d0, d1, 0.04, h - 0.03, ASHLAR, 1.0)
    p.box(-ow, ow, d0, d1, oh + 0.036, h - 0.03, ASHLAR, 1.0)
    p.box(-ow, ow, d0 + 0.014, d1, 0.04, oh + 0.036, PLAIN, DARK, chamfer=False)  # the passage
    for i in range(6):  # portcullis bars just inside the arch
        x = -ow + (i + 0.5) * 2 * ow / 6
        p.box(x - 0.003, x + 0.003, d0 + 0.008, d0 + 0.013, 0.05, oh + 0.03, PLAIN, IRON, chamfer=False)
    for z in (0.08, 0.12):
        p.box(-ow, ow, d0 + 0.008, d0 + 0.013, z, z + 0.005, PLAIN, IRON, chamfer=False)
    p.box(-ow - 0.012, ow + 0.012, d0 - 0.006, d0 + 0.002, oh + 0.036, oh + 0.05, ASHLAR, 0.82, chamfer=False)  # hood
    machicolations(p, -gw, gw, d0, h - 0.03, 0.016, 6, ASHLAR)
    p.box(-gw, gw, d0 - 0.016, d1, h - 0.03, h, ASHLAR, 1.0, walk=True)
    merlons(p, -gw, gw, 4, d0 - 0.016, d0 - 0.004, h, 0.04, ASHLAR, 1.0, 0.85)
    p.box(-0.014, 0.014, d0 - 0.002, d0 + 0.004, 0.2, 0.226, PLAIN, DARK, chamfer=False)  # window over the gate
    for sx in (-1, 1):
        drum_tower(p, sx * (gw + 0.03), d0 + 0.03, 0.064, 0.32, 0.12, n=10, slits=False)
    return p.finish()


KITS = {
    "walls": ([walls_curtain, walls_tower, walls_gate], {"cityRing": 1}),
    "high_walls": ([high_curtain, high_tower, high_gate], {"cityRing": 2}),
}


def export(name: str, builders, extras: dict, out_dir: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for builder in builders:
        builder()
    scene["clear"] = "tile"
    for key, value in extras.items():
        scene[key] = value
    path = out_dir / f"{name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_extras=True, export_yup=True,
                              export_materials="NONE", export_vertex_color="ACTIVE", export_normals=True,
                              export_apply=True)
    triangles = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in scene.objects if o.type == "MESH")
    print(f"{path}: {triangles} triangles")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--only", nargs="*", choices=list(KITS))
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in args.only or KITS:
        builders, extras = KITS[name]
        export(name, builders, extras, args.out_dir)


main()
