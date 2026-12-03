"""Model the city residences in Blender and write them as one GLB, src/Ariel.Godot/models/city_lots.glb.

    blender -b --factory-startup -P tools/art/city_buildings.py -- [--out FILE] [--only NAME ...] [--preview DIR]

Each top-level object of the GLB is one building variant, named for CityRenderer to pick by lot kind, floors and seed
(`house_gable_2`, `terrace_mid_3`, `timber_2`, `hut`, `round_hut`, `church`; see MODELS at the bottom). Models stand
on y = 0 (the lowest ground under the lot) with a stone foundation skirt reaching down FOUNDATION below it, so a house
on a slope never floats; +X is the lot's width, +Z its depth and the front of a house. Sizes are world units, the same
units CityLayout uses with BuildingScale 1.6 applied, so one storey is the city's own storey height and the renderer
only turns each model and fits it to the lot with a small stretch.

Windows and doors are real recesses: a wall is a solid box with the openings boolean-cut out, so the reveal is a
face of its own, with the glass set back in it, glazing bars in front of the glass, and a stone sill and lintel
proud of the wall. Eaves overhang with a visible fascia, ridges have caps, chimneys have caps and pots, and a jettied
timber floor overhangs its beam.

There are no materials and no textures. The kind of every face is written as its UV (x = (kind + 0.5) / 16), and
the city_house shader draws brick, thatch, tiles and plaster from it (KINDS below mirrors the shader).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

KINDS = {"plaster": 0, "brick": 1, "stone": 2, "timber": 3, "glass": 4, "thatch": 5, "tile": 6, "slate": 7,
         "door": 8, "board": 9, "pot": 10, "trim": 11}
FOUNDATION = 0.08
STOREY_HUTS, STOREY_VICT = 0.064, 0.0576
FRONT = ("i0", "i1", "j0", "j1", "k0")  # a thin bar: only its face toward the viewer
DEFAULT_OUT = Path("src/Ariel.Godot/models/city_lots.glb")


def P(x, y, z):
    """Godot/glTF (+Y up, +Z front) to Blender (+Z up, -Y front)."""
    return Vector((x, -z, y))


class Frame:
    """A wall's local axes: u along the wall, y up, d out of it. Origin o is on the wall plane, n the outward normal
    (x, z), and t = (nz, -nx) the direction along it."""

    def __init__(self, ox, oz, nx, nz):
        self.o, self.n, self.t = (ox, oz), (nx, nz), (nz, -nx)

    def pt(self, u, y, d):
        return (self.o[0] + self.t[0] * u + self.n[0] * d, y, self.o[1] + self.t[1] * u + self.n[1] * d)


WORLD = Frame(0, 0, 0, 1)  # u = x, d = z


class Mesh:
    def __init__(self):
        self.bm = bmesh.new()

    def poly(self, pts, kind, inside):
        """One face, wound to look away from <inside>."""
        vs = [self.bm.verts.new(P(*p)) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return
        centre = sum((v.co for v in vs), Vector()) / len(vs)
        normal = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
        if normal.dot(centre - P(*inside)) < 0:
            f.normal_flip()
        f.material_index = kind

    def hexa(self, c, kind, skip=()):
        """A box from corners c[(i, j, k)], i, j, k in 0/1; skip lists faces to leave out, as 'i0', 'i1', 'j0'..."""
        inside = tuple(sum(c[(i, j, k)][a] for i in (0, 1) for j in (0, 1) for k in (0, 1)) / 8 for a in range(3))
        quads = {
            "i0": [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)], "i1": [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
            "j0": [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], "j1": [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)],
            "k0": [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], "k1": [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
        }
        for name, idx in quads.items():
            if name not in skip:
                self.poly([c[i] for i in idx], kind, inside)

    def box(self, frame, u0, u1, y0, y1, d0, d1, kind, skip=("j0",)):
        if frame is not WORLD and d0 >= 0:
            skip = tuple(set(skip) | {"k0"})  # the face against the wall is never seen
        c = {(i, j, k): frame.pt((u0, u1)[i], (y0, y1)[j], (d0, d1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        self.hexa(c, kind, skip)

    def brace(self, frame, p0, p1, width, d0, d1, kind):
        """A slanted bar from (u, y) p0 to p1, d0..d1 out of the wall."""
        du, dy = p1[0] - p0[0], p1[1] - p0[1]
        n = math.hypot(du, dy)
        px, py = -dy / n * width / 2, du / n * width / 2
        c = {}
        for i, p in enumerate((p0, p1)):
            for j, s in enumerate((-1, 1)):
                for k, d in enumerate((d0, d1)):
                    c[(i, j, k)] = frame.pt(p[0] + s * px, p[1] + s * py, d)
        self.hexa(c, kind, skip=("i0", "i1"))

    def prism(self, outline, x0, x1, kinds, inside):
        """The outline (z, y points, convex, in order) extruded along X from x0 to x1: kinds = (sides, ends)."""
        n = len(outline)
        for k in range(n):
            a, b = outline[k], outline[(k + 1) % n]
            self.poly([(x0, a[1], a[0]), (x1, a[1], a[0]), (x1, b[1], b[0]), (x0, b[1], b[0])], kinds[0][k], inside)
        for x in (x0, x1):
            self.poly([(x, p[1], p[0]) for p in outline], kinds[1], inside)

    def prism_z(self, outline, z0, z1, kinds, inside):
        """Like prism, along Z: the outline is (x, y) points."""
        n = len(outline)
        for k in range(n):
            a, b = outline[k], outline[(k + 1) % n]
            self.poly([(a[0], a[1], z0), (a[0], a[1], z1), (b[0], b[1], z1), (b[0], b[1], z0)], kinds[0][k], inside)
        for z in (z0, z1):
            self.poly([(p[0], p[1], z) for p in outline], kinds[1], inside)

    def cylinder(self, cx, cz, r0, r1, y0, y1, kind, sides=16, caps=True):
        """A cylinder (r1 at the top: a cone frustum if different)."""
        ring = [(math.cos(i * math.tau / sides), math.sin(i * math.tau / sides)) for i in range(sides)]
        inside = (cx, (y0 + y1) / 2, cz)
        for i in range(sides):
            a, b = ring[i], ring[(i + 1) % sides]
            self.poly([(cx + a[0] * r0, y0, cz + a[1] * r0), (cx + b[0] * r0, y0, cz + b[1] * r0),
                       (cx + b[0] * r1, y1, cz + b[1] * r1), (cx + a[0] * r1, y1, cz + a[1] * r1)], kind, inside)
        if caps:
            if r1 > 0:
                self.poly([(cx + p[0] * r1, y1, cz + p[1] * r1) for p in ring], kind, inside)
            self.poly([(cx + p[0] * r0, y0, cz + p[1] * r0) for p in ring], kind, inside)

    def absorb(self, mesh: bpy.types.Mesh, kinds_from_index=True):
        vmap = [self.bm.verts.new(v.co) for v in mesh.vertices]
        for p in mesh.polygons:
            try:
                f = self.bm.faces.new([vmap[i] for i in p.vertices])
            except ValueError:
                continue
            f.material_index = p.material_index


MATS = []


def object_of(m: Mesh, name):
    bmesh.ops.remove_doubles(m.bm, verts=m.bm.verts, dist=1e-6)
    me = bpy.data.meshes.new(name)
    m.bm.to_mesh(me)
    if not MATS:
        MATS.extend(bpy.data.materials.new(f"kind{i}") for i in range(16))
    for mat in MATS:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def cut_into(main: Mesh, wall: Mesh, cutters: Mesh):
    """Subtract the cutters from the wall solid and add what is left to the main mesh."""
    if not wall.bm.faces:
        return
    if not cutters.bm.faces:
        cutters.box(WORLD, 9, 9.1, 9, 9.1, 9, 9.1, 0)
    w, c = object_of(wall, "wall"), object_of(cutters, "cut")
    mod = w.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object, mod.use_self = "DIFFERENCE", "EXACT", c, True
    evaluated = w.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = evaluated.to_mesh()
    main.absorb(me)
    evaluated.to_mesh_clear()
    for ob in (w, c):
        data = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(data)


class Skip:
    """Stands in for a mesh that takes no detail: the far version of a building leaves out its small timber and stonework."""

    def box(self, *args, **kwargs):
        pass

    brace = box


class Building:
    """One model: a main mesh, plus the wall and cutter meshes of the walls with openings.

    A far building (name_far) is the same building as a shell for distant views: walls are plain solids with
    flat windows and doors laid on them, and the small timber, stonework and canopies are left out. CityRenderer draws
    it beyond a few units from the camera and the full model near."""

    def __init__(self, far=False):
        self.far = far
        self.m = Mesh()
        self.cut = Mesh()
        self.wall = self.m if far else Mesh()
        self.d = Skip() if far else self.m  # small detail goes here

    def finish(self, name):
        if not self.far:
            cut_into(self.m, self.wall, self.cut)
        return self.m


def window(b: Building, f: Frame, uc, yb, w=0.017, h=0.03, reveal=0.009, style="sash", wall_kind="brick", frame_kind="trim"):
    """An opening cut into the wall with glass set back in it, bars in front of the glass, sill and lintel."""
    K = KINDS
    if b.far:
        # A flat pane and its surround laid on the wall.
        face = f.pt
        b.m.poly([face(uc - w / 2, yb, 0.0008), face(uc + w / 2, yb, 0.0008), face(uc + w / 2, yb + h, 0.0008),
                  face(uc - w / 2, yb + h, 0.0008)], K["glass"], face(uc, yb + h / 2, -1))
        return
    b.cut.box(f, uc - w / 2, uc + w / 2, yb, yb + h, -reveal, 0.03, K[wall_kind], skip=())
    b.m.box(f, uc - w / 2, uc + w / 2, yb, yb + h, -reveal, -reveal + 0.0012, K["glass"], skip=("i0", "i1", "j0", "j1", "k0"))
    fk = K[frame_kind]
    bar = 0.0022
    z0, z1 = -reveal + 0.0012, -reveal + 0.0042
    # Stiles, rails and the glazing bars: one vertical, and a horizontal for a sash (two for a casement's transom).
    b.m.box(f, uc - w / 2, uc - w / 2 + bar, yb, yb + h, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc + w / 2 - bar, uc + w / 2, yb, yb + h, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc - w / 2, uc + w / 2, yb, yb + bar, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc - w / 2, uc + w / 2, yb + h - bar, yb + h, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc - bar / 2, uc + bar / 2, yb, yb + h, z0, z1, fk, skip=FRONT)
    b.m.box(f, uc - w / 2, uc + w / 2, yb + h * 0.5 - bar / 2, yb + h * 0.5 + bar / 2, z0, z1, fk, skip=FRONT)
    if style == "sash":
        b.m.box(f, uc - w / 2, uc + w / 2, yb + h * 0.75 - bar / 2, yb + h * 0.75 + bar / 2, z0, z1, fk, skip=FRONT)
        b.m.box(f, uc - w / 2, uc + w / 2, yb + h * 0.25 - bar / 2, yb + h * 0.25 + bar / 2, z0, z1, fk, skip=FRONT)
        stone = K["stone"]
        b.m.box(f, uc - w / 2 - 0.0045, uc + w / 2 + 0.0045, yb - 0.0055, yb, 0, 0.007, stone, skip=())
        b.m.box(f, uc - w / 2 - 0.0035, uc + w / 2 + 0.0035, yb + h, yb + h + 0.0065, 0, 0.0035, stone, skip=("j0",))
    else:
        # Timber casement: a surround that stands proud of the plaster, and a sill board.
        t = K["timber"]
        b.d.box(f, uc - w / 2 - 0.004, uc - w / 2, yb - 0.004, yb + h + 0.005, 0, 0.0045, t, skip=("j0",))
        b.d.box(f, uc + w / 2, uc + w / 2 + 0.004, yb - 0.004, yb + h + 0.005, 0, 0.0045, t, skip=("j0",))
        b.d.box(f, uc - w / 2 - 0.004, uc + w / 2 + 0.004, yb + h, yb + h + 0.005, 0, 0.0045, t, skip=("j0",))
        b.d.box(f, uc - w / 2 - 0.005, uc + w / 2 + 0.005, yb - 0.006, yb - 0.001, 0, 0.0075, t, skip=())


def door(b: Building, f: Frame, uc, w=0.02, h=0.04, style="brick", canopy=True, wall_kind="brick", y0=0.012):
    """A door in a reveal with its threshold at y0 (the plinth top): leaf, surround, steps, and a canopy over brick houses."""
    K = KINDS
    reveal = 0.008
    top = y0 + h
    if b.far:
        face = f.pt
        pad = 0.004
        b.m.poly([face(uc - w / 2 - pad, y0, 0.0004), face(uc + w / 2 + pad, y0, 0.0004), face(uc + w / 2 + pad, top + pad, 0.0004),
                  face(uc - w / 2 - pad, top + pad, 0.0004)], K["stone" if style == "brick" else "timber"], face(uc, y0, -1))
        b.m.poly([face(uc - w / 2, y0, 0.0008), face(uc + w / 2, y0, 0.0008), face(uc + w / 2, top, 0.0008), face(uc - w / 2, top, 0.0008)],
                 K["door"], face(uc, y0, -1))
        return
    b.cut.box(f, uc - w / 2, uc + w / 2, y0, top, -reveal, 0.03, K[wall_kind], skip=())
    b.m.box(f, uc - w / 2, uc + w / 2, y0, top, -reveal, -reveal + 0.003, K["door"], skip=("i0", "i1", "j0", "k0"))
    for lo, hi in ((0.012, 0.46), (0.54, 0.98)):
        b.m.box(f, uc - w / 2 + 0.003, uc + w / 2 - 0.003, y0 + h * lo if lo > 0.1 else y0 + 0.006, y0 + h * hi,
                -reveal + 0.003, -reveal + 0.0042, K["door"], skip=("j0", "k0"))
    stone = K["stone"]
    if style == "brick":
        b.m.box(f, uc - w / 2 - 0.004, uc - w / 2, y0, top + 0.006, 0, 0.004, stone, skip=("j0",))
        b.m.box(f, uc + w / 2, uc + w / 2 + 0.004, y0, top + 0.006, 0, 0.004, stone, skip=("j0",))
        b.m.box(f, uc - w / 2 - 0.004, uc + w / 2 + 0.004, top, top + 0.007, 0, 0.004, stone, skip=("j0",))
        if canopy:
            ytop = top + 0.019
            wing = w / 2 + 0.008
            c = {}
            for i, u in enumerate((uc - wing, uc + wing)):
                for j, (dd, yy) in enumerate(((0.0, ytop + 0.006), (0.021, ytop - 0.002))):
                    for k, thick in enumerate((0.0, 0.0035)):
                        c[(i, j, k)] = f.pt(u, yy - thick - 0.003, dd)
            b.m.hexa(c, K["slate"], skip=())
    else:
        t = K["timber"]
        b.d.box(f, uc - w / 2 - 0.0045, uc - w / 2, y0, top + 0.007, 0, 0.006, t, skip=("j0",))
        b.d.box(f, uc + w / 2, uc + w / 2 + 0.0045, y0, top + 0.007, 0, 0.006, t, skip=("j0",))
        b.d.box(f, uc - w / 2 - 0.0045, uc + w / 2 + 0.0045, top, top + 0.007, 0, 0.006, t, skip=("j0",))
    # Two steps down to the ground.
    b.m.box(f, uc - w / 2 - 0.006, uc + w / 2 + 0.006, -FOUNDATION, y0 - 0.004, 0.0, 0.017, stone, skip=("j0",))
    b.m.box(f, uc - w / 2 - 0.009, uc + w / 2 + 0.009, -FOUNDATION, y0 - 0.0085, 0.017, 0.026, stone, skip=("j0",))


def foundation(b: Building, W, D, ring=0.005):
    h = 0.012
    k = KINDS["stone"]
    b.m.box(WORLD, -W / 2 - ring, W / 2 + ring, -FOUNDATION, h, -D / 2 - ring, D / 2 + ring, k, skip=("j0",))
    if b.far:
        return
    # Dressed courses: a darker band lower and a thin cap on the plinth.
    b.m.box(WORLD, -W / 2 - ring - 0.0015, W / 2 + ring + 0.0015, h - 0.0025, h + 0.0015, -D / 2 - ring - 0.0015, D / 2 + ring + 0.0015, k, skip=("j0",))


def gable_roof(b: Building, W, D, y0, R, ov, ovx, t, kind, end_kind, fascia="board", x0=None, x1=None, drop=0.008):
    """A gable roof over a W x D body whose walls end at y0: the ridge R above y0, running along X; eaves overhang by
    ov (and the gable ends by ovx) with a fascia t thick. Returns the ridge height and the roof surface function."""
    a = D / 2 + ov
    tip = y0 - drop
    outline = [(-a, tip), (0.0, y0 + R), (a, tip), (a, tip - t), (-a, tip - t)]
    xa = -W / 2 - ovx if x0 is None else x0
    xb = W / 2 + ovx if x1 is None else x1
    sides = [KINDS[kind], KINDS[kind], KINDS[fascia], KINDS["board"], KINDS[fascia]]
    b.m.prism(outline, xa, xb, (sides, KINDS[end_kind]), ((xa + xb) / 2, y0, 0.0))
    return tip


def ridge_cap(b: Building, x0, x1, ytop, kind, w=0.008, h=0.005):
    b.m.box(WORLD, x0, x1, ytop - 0.002, ytop + h, -w / 2, w / 2, KINDS[kind], skip=("j0",))


def hip_roof(b: Building, W, D, y0, R, ov, t, kind, drop=0.008):
    ax, az = W / 2 + ov, D / 2 + ov
    tip = y0 - drop
    r = ax - az
    top = y0 + R
    K = KINDS
    inside = (0, y0, 0)
    b.m.poly([(-ax, tip, az), (ax, tip, az), (r, top, 0), (-r, top, 0)], K[kind], inside)
    b.m.poly([(ax, tip, -az), (-ax, tip, -az), (-r, top, 0), (r, top, 0)], K[kind], inside)
    b.m.poly([(ax, tip, az), (ax, tip, -az), (r, top, 0)], K[kind], inside)
    b.m.poly([(-ax, tip, -az), (-ax, tip, az), (-r, top, 0)], K[kind], inside)
    corners = [(-ax, az), (ax, az), (ax, -az), (-ax, -az)]
    for i in range(4):
        (x0, z0), (x1, z1) = corners[i], corners[(i + 1) % 4]
        b.m.poly([(x0, tip, z0), (x1, tip, z1), (x1, tip - t, z1), (x0, tip - t, z0)], K["board"], inside)
    b.m.poly([(x, tip - t, z) for x, z in corners], K["board"], inside)
    ridge_cap(b, -r - 0.004, r + 0.004, top, kind)
    # Hip rolls: thin ridge caps down each hip.
    return tip, r


def chimney(b: Building, x, z, y_base, y_top, brick="brick", w=0.02, d=0.016):
    K = KINDS
    if b.far:
        b.m.box(WORLD, x - w / 2, x + w / 2, y_base, y_top + 0.004, z - d / 2, z + d / 2, K[brick], skip=("j0",))
        return
    b.m.box(WORLD, x - w / 2, x + w / 2, y_base, y_top, z - d / 2, z + d / 2, K[brick], skip=("j0",))
    b.m.box(WORLD, x - w / 2 - 0.003, x + w / 2 + 0.003, y_top - 0.002, y_top + 0.004, z - d / 2 - 0.003, z + d / 2 + 0.003, K["stone"], skip=("j0",))
    for s in (-1, 1):
        b.m.cylinder(x + s * w * 0.22, z, 0.0042, 0.0034, y_top + 0.004, y_top + 0.016, K["pot"], sides=8)


def house(floors, hip, end=None, terrace=False, W=0.14, D=0.11, far=False):
    """A brick house: sash windows, a door with a canopy, stone plinth, slate roof and chimney."""
    b = Building(far)
    ST = STOREY_VICT
    H = floors * ST
    K = KINDS
    b.wall.box(WORLD, -W / 2, W / 2, 0, H, -D / 2, D / 2, K["brick"], skip=("j0",))
    foundation(b, W, D)
    front, back = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    for k in range(floors):
        yb = k * ST + 0.0175
        if terrace:
            cols = [-W * 0.25, W * 0.25]
            for u in cols:
                if k > 0 or u > 0:
                    window(b, front, u, yb)
                window(b, back, u, yb)
            if k == 0:
                door(b, front, -W * 0.25)
            if end:
                s = sideR if end == "R" else sideL
                for u in (-0.027, 0.027):
                    window(b, s, u, yb)
        else:
            for u in (-W * 0.29, W * 0.29):
                if k > 0 or abs(u) > 0:
                    window(b, front, u, yb)
            if k > 0:
                window(b, front, 0.0, yb)
            for u in (-W * 0.29, 0.0, W * 0.29):
                window(b, back, u, yb)
            for u in (-0.027, 0.027):
                window(b, sideR, u, yb)
                window(b, sideL, u, yb)
    if not terrace:
        door(b, front, 0.0)
    # Roof.
    R = 0.052
    ov = 0.012
    if terrace:
        ovx = 0.004 if end else 0.0
        x0 = -W / 2 - (ovx if end == "L" else 0.0)
        x1 = W / 2 + (ovx if end == "R" else 0.0)
        tip = gable_roof(b, W, D, H, R, ov, 0.0, 0.0045, "slate", "brick", x0=x0, x1=x1)
        ridge_cap(b, x0, x1, H + R, "slate")
        chimney(b, -0.0, 0.0, H + R * 0.45, H + R + 0.026, w=0.026)
    elif hip:
        hip_roof(b, W, D, H, R, ov, 0.0045, "slate")
        chimney(b, 0.0, 0.0, H + R * 0.4, H + R + 0.026, w=0.026)
    else:
        gable_roof(b, W, D, H, R, ov, 0.006, 0.0045, "slate", "brick")
        ridge_cap(b, -W / 2 - 0.006, W / 2 + 0.006, H + R, "slate")
        chimney(b, 0.04, 0.0, H + R * 0.4, H + R + 0.026, w=0.026)
    return b


def timber_house(floors, W=0.14, D=0.108, far=False):
    """Plaster and oak: a jettied upper floor over corbels, a steep tile roof, casements in timber surrounds."""
    b = Building(far)
    ST = STOREY_HUTS
    H = floors * ST
    K = KINDS
    jet = 0.013
    pl = K["plaster"]
    # Ground floor walls and the jettied floors above it.
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, pl, skip=("j0",))
    b.wall.box(WORLD, -W / 2 - 0.004, W / 2 + 0.004, ST, H, -D / 2 - jet, D / 2 + jet, pl, skip=("j0",))
    foundation(b, W, D)
    tk = K["timber"]
    front, back = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    jf, jb = Frame(0, D / 2 + jet, 0, 1), Frame(0, -D / 2 - jet, 0, -1)
    for f, frame_j in ((front, jf), (back, jb)):
        # Ground floor: window, door (front only), window; oak posts between them.
        cols = [-0.043, 0.0, 0.043]
        edges = [-W / 2, -0.0215, 0.0215, W / 2]
        for e in edges:
            b.d.box(f, e - 0.0035, e + 0.0035, 0, ST, 0, 0.0045, tk, skip=("j0",))
        b.d.box(f, -W / 2, W / 2, 0.012, 0.012 + 0.006, 0, 0.0045, tk, skip=("j0",))
        for u in (cols[0], cols[2]):
            window(b, f, u, 0.022, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
        if f is front:
            door(b, f, 0.0, w=0.021, h=0.04, style="timber", wall_kind="plaster")
        else:
            window(b, f, 0.0, 0.022, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
        # The jetty beam and corbels carrying the upper floor.
        b.d.box(f, -W / 2 - 0.004, W / 2 + 0.004, ST - 0.008, ST + 0.0, 0, jet + 0.002, tk, skip=("j0",))
        for e in edges:
            b.d.box(f, e - 0.0045, e + 0.0045, ST - 0.016, ST - 0.008, 0, jet - 0.001, tk, skip=("j0",))
        # Upper floors: posts, rails and a window bay either side of the middle.
        for k in range(1, floors):
            y0, y1 = k * ST, (k + 1) * ST
            ue = [-W / 2 - 0.004, -0.032, 0.0, 0.032, W / 2 + 0.004]
            for e in ue:
                b.d.box(frame_j, e - 0.0035, e + 0.0035, y0, y1, 0, 0.0045, tk, skip=("j0",))
            b.d.box(frame_j, -W / 2 - 0.004, W / 2 + 0.004, y1 - 0.006, y1, 0, 0.0045, tk, skip=("j0",))
            b.d.box(frame_j, -W / 2 - 0.004, W / 2 + 0.004, y0 + 0.008, y0 + 0.013, 0, 0.0045, tk, skip=("j0",))
            # Braces in the outer panels.
            b.d.brace(frame_j, (-W / 2 - 0.004 + 0.0035, y0 + 0.013), (-0.032 - 0.0035, y1 - 0.006), 0.0045, 0, 0.0045, tk)
            b.d.brace(frame_j, (W / 2 + 0.004 - 0.0035, y0 + 0.013), (0.032 + 0.0035, y1 - 0.006), 0.0045, 0, 0.0045, tk)
            for u in (-0.016, 0.016):
                window(b, frame_j, u, y0 + 0.016, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    # Sides: posts at the ends and a window on each floor (the upper floor stands 0.004 proud).
    for sx, f0 in ((1, sideR), (-1, sideL)):
        for k in range(floors):
            off = 0.0 if k == 0 else 0.004
            s = Frame(sx * (W / 2 + off), 0, sx, 0)
            half = D / 2 if k == 0 else D / 2 + jet
            y0 = k * ST
            window(b, s, 0.0, y0 + 0.022, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
            for e in (-half, half):
                b.d.box(s, e - 0.0035, e + 0.0035, y0, y0 + ST, 0, 0.0045, tk, skip=("j0",))
            b.d.box(s, -half, half, y0 + 0.008, y0 + 0.013, 0, 0.0045, tk, skip=("j0",))
    R = 0.092
    ov = 0.014
    gable_roof(b, W + 0.008, D + 2 * jet, H, R, ov, 0.012, 0.005, "tile", "plaster")
    ridge_cap(b, -W / 2 - 0.012, W / 2 + 0.012, H + R, "tile", w=0.011, h=0.007)
    # Gable end framing: collar beam, king post and braces on each end.
    for sx in (-1, 1):
        s = Frame(sx * (W / 2 + 0.012), 0, sx, 0)
        half = D / 2 + jet
        b.d.box(s, -half * 0.55, half * 0.55, H + R * 0.42, H + R * 0.42 + 0.005, 0, 0.004, tk, skip=("j0",))
        b.d.box(s, -0.0035, 0.0035, H + R * 0.42, H + R - 0.01, 0, 0.004, tk, skip=("j0",))
        b.d.box(s, -half - 0.002, half + 0.002, H - 0.004, H + 0.004, 0, 0.004, tk, skip=("j0",))
    chimney(b, 0.04, 0.0, H + R * 0.4, H + R + 0.026, brick="stone", w=0.024)
    return b


def hut(W=0.14, D=0.1, far=False):
    b = Building(far)
    ST = STOREY_HUTS
    K = KINDS
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, K["plaster"], skip=("j0",))
    foundation(b, W, D, ring=0.004)
    tk = K["timber"]
    front, back = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    door(b, front, -0.03, w=0.021, h=0.036, style="timber", wall_kind="plaster")
    window(b, front, 0.038, 0.02, w=0.017, h=0.022, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    window(b, back, 0.0, 0.02, w=0.017, h=0.022, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    window(b, sideR, 0.0, 0.02, w=0.017, h=0.022, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    # Corner posts and a wall plate, standing proud of the cob.
    for fr in (front, back):
        for e in (-W / 2, W / 2):
            b.d.box(fr, e - 0.004, e + 0.004, 0, ST, 0, 0.005, tk, skip=("j0",))
        b.d.box(fr, -W / 2, W / 2, ST - 0.007, ST, 0, 0.005, tk, skip=("j0",))
    b.d.box(front, 0.0 - 0.004 + 0.0, 0.004, 0, ST, 0, 0.005, tk, skip=("j0",))
    R = 0.056
    gable_roof(b, W, D, ST, R, 0.02, 0.016, 0.012, "thatch", "board", fascia="thatch", drop=0.014)
    ridge_cap(b, -W / 2 - 0.016, W / 2 + 0.016, ST + R + 0.0, "thatch", w=0.014, h=0.009)
    return b


def round_hut(r=0.05, far=False):
    b = Building(far)
    n = 9 if far else 16
    ST = STOREY_HUTS
    K = KINDS
    # Wattle walls as a cylinder with the door cut out; a stone ring under it.
    b.wall.cylinder(0, 0, r, r, 0, ST, K["plaster"], sides=n)
    b.m.cylinder(0, 0, r + 0.005, r + 0.005, -FOUNDATION, 0.012, K["stone"], sides=n)
    b.m.cylinder(0, 0, r + 0.0065, r + 0.0065, 0.009, 0.0135, K["stone"], sides=n, caps=True)
    front = Frame(0, r, 0, 1)
    tk = K["timber"]
    w, h = 0.021, 0.036
    if far:
        b.m.poly([front.pt(-w / 2, 0.012, 0.0006), front.pt(w / 2, 0.012, 0.0006), front.pt(w / 2, h, 0.0006), front.pt(-w / 2, h, 0.0006)], K["door"], front.pt(0, 0.02, -1))
    b.cut.box(front, -w / 2, w / 2, -0.02, h, -0.012, 0.03, K["plaster"], skip=())
    b.m.box(front, -w / 2, w / 2, 0.004, h, -0.011, -0.008, K["door"], skip=("i0", "i1", "j0", "k0"))
    b.d.box(front, -w / 2 - 0.0045, -w / 2, 0, h + 0.007, 0, 0.007, tk, skip=("j0",))
    b.d.box(front, w / 2, w / 2 + 0.0045, 0, h + 0.007, 0, 0.007, tk, skip=("j0",))
    b.d.box(front, -w / 2 - 0.0045, w / 2 + 0.0045, h, h + 0.007, 0, 0.007, tk, skip=("j0",))
    b.m.box(front, -w / 2 - 0.008, w / 2 + 0.008, -0.02, 0.005, 0.0, 0.02, K["stone"], skip=())
    b.m.box(front, -w / 2 - 0.01, w / 2 + 0.01, -0.02, 0.0015, 0.02, 0.03, K["stone"], skip=())
    # Thatch: a thick eave band under a cone, with a tied bundle at the top.
    ro = r + 0.022
    b.m.cylinder(0, 0, ro, ro, ST - 0.014, ST + 0.002, K["thatch"], sides=n, caps=False)
    b.m.poly([(math.cos(i * math.tau / n) * ro, ST - 0.014, math.sin(i * math.tau / n) * ro) for i in range(n)], K["board"], (0, ST, 0))
    b.m.cylinder(0, 0, ro, 0.012, ST + 0.002, ST + 0.062, K["thatch"], sides=n, caps=False)
    b.m.cylinder(0, 0, 0.012, 0.0, ST + 0.062, ST + 0.078, K["thatch"], sides=8, caps=False)
    return b


def church(far=False):
    b = Building(far)
    W, D = 0.16, 0.32
    H = 3 * STOREY_VICT
    K = KINDS
    nave_z0, nave_z1 = -0.096, 0.16
    tower = 0.096
    tz0, tz1 = -D / 2, -D / 2 + tower
    TH = H + 0.128
    b.wall.box(WORLD, -W / 2, W / 2, 0, H, nave_z0, nave_z1, K["stone"], skip=("j0",))
    b.wall.box(WORLD, -tower / 2, tower / 2, 0, TH, tz0, tz1, K["stone"], skip=("j0",))
    b.m.box(WORLD, -W / 2 - 0.005, W / 2 + 0.005, -FOUNDATION, 0.014, nave_z0 - 0.005 + 0.0, nave_z1 + 0.005, K["stone"], skip=("j0",))
    b.m.box(WORLD, -tower / 2 - 0.005, tower / 2 + 0.005, -FOUNDATION, 0.014, tz0 - 0.005, tz1 + 0.005, K["stone"], skip=("j0",))
    right, left = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    # Lancet windows (tall casements in stone surrounds) along the nave, buttresses between them.
    for fr, sgn in ((right, 1), (left, -1)):
        for z in (-0.06, 0.0, 0.06, 0.12):
            u = -z if sgn == 1 else z
            window(b, fr, u, 0.045, w=0.018, h=0.07, reveal=0.012, style="sash", wall_kind="stone")
        for z in (-0.096, -0.03, 0.03, 0.09, 0.16):
            u = -z if sgn == 1 else z
            b.d.box(fr, u - 0.005, u + 0.005, 0.0, H - 0.02, 0, 0.011, K["stone"], skip=("j0",))
            b.d.box(fr, u - 0.0045, u + 0.0045, H - 0.04, H - 0.02, 0, 0.007, K["stone"], skip=("j0",))
    front = Frame(0, tz0, 0, -1)
    door(b, front, 0.0, w=0.034, h=0.065, style="brick", canopy=False, wall_kind="stone")
    window(b, front, 0.0, 0.09, w=0.02, h=0.06, reveal=0.01, style="sash", wall_kind="stone")
    # Belfry: louvred openings on each face and a stone cornice.
    for fr in (Frame(0, tz0, 0, -1), Frame(0, tz1, 0, 1), Frame(tower / 2, (tz0 + tz1) / 2, 1, 0), Frame(-tower / 2, (tz0 + tz1) / 2, -1, 0)):
        window(b, fr, 0.0, H + 0.03, w=0.022, h=0.05, reveal=0.012, style="sash", wall_kind="stone")
        b.m.box(fr, -tower / 2 - 0.004, tower / 2 + 0.004, TH - 0.006, TH + 0.004, 0, 0.008, K["stone"], skip=("j0",))
    R = 0.085
    # Nave roof: the ridge runs along the nave (Z).
    a = W / 2 + 0.012
    tip = H - 0.01
    outline = [(-a, tip), (0.0, H + R), (a, tip), (a, tip - 0.005), (-a, tip - 0.005)]
    b.m.prism_z(outline, nave_z0 - 0.006, nave_z1 + 0.012, ([K["slate"], K["slate"], K["board"], K["board"], K["board"]], K["stone"]),
                (0.0, H, (nave_z0 + nave_z1) / 2))
    b.m.box(WORLD, -0.004, 0.004, H + R - 0.002, H + R + 0.005, nave_z0 - 0.006, nave_z1 + 0.012, K["slate"], skip=("j0",))
    # Spire.
    sw = tower * 0.56
    spire = H + 0.128
    sb = tower / 2 + 0.006
    top = spire + 0.26
    cz = (tz0 + tz1) / 2
    for i in range(4):
        a0 = math.pi / 4 + i * math.pi / 2
        a1 = a0 + math.pi / 2
        p0 = (math.cos(a0) * sb * math.sqrt(2), spire, cz + math.sin(a0) * sb * math.sqrt(2))
        p1 = (math.cos(a1) * sb * math.sqrt(2), spire, cz + math.sin(a1) * sb * math.sqrt(2))
        b.m.poly([p0, p1, (0, top, cz)], K["slate"], (0, spire, cz))
    b.m.poly([(math.cos(math.pi / 4 + i * math.pi / 2) * sb * math.sqrt(2), spire, cz + math.sin(math.pi / 4 + i * math.pi / 2) * sb * math.sqrt(2)) for i in range(4)], K["board"], (0, spire + 0.1, cz))
    return b


def terrace_models():
    out = {}
    for floors in (2, 3, 4):
        out[f"terrace_mid_{floors}"] = lambda f=floors, far=False: house(f, False, None, True, W=0.11, D=0.115, far=far)
        out[f"terrace_endL_{floors}"] = lambda f=floors, far=False: house(f, False, "L", True, W=0.11, D=0.115, far=far)
        out[f"terrace_endR_{floors}"] = lambda f=floors, far=False: house(f, False, "R", True, W=0.11, D=0.115, far=far)
    return out


def models():
    m = {}
    for f in (2, 3):
        m[f"house_gable_{f}"] = lambda f=f, far=False: house(f, False, far=far)
        m[f"house_hip_{f}"] = lambda f=f, far=False: house(f, True, far=far)
        m[f"timber_{f}"] = lambda f=f, far=False: timber_house(f, far=far)
    m.update(terrace_models())
    m["hut"] = hut
    m["round_hut"] = round_hut
    m["church"] = church
    # The far shell of each: the same call, with far=True.
    for name, make in list(m.items()):
        m[name + "_far"] = lambda make=make: make(far=True)
    return m


KIND_COLOURS = {"plaster": (0.85, 0.75, 0.55), "brick": (0.6, 0.27, 0.18), "stone": (0.62, 0.6, 0.55), "timber": (0.25, 0.16, 0.1),
                "glass": (0.08, 0.1, 0.14), "thatch": (0.72, 0.58, 0.28), "tile": (0.7, 0.32, 0.16), "slate": (0.3, 0.32, 0.38),
                "door": (0.15, 0.25, 0.2), "board": (0.4, 0.32, 0.25), "pot": (0.7, 0.35, 0.2), "trim": (0.9, 0.88, 0.8)}


def preview(directory: Path, names):
    """One 3/4 view PNG per model, flat-coloured by face kind, lit from the back left like the map's sun."""
    import mathutils
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.5, 0.55, 0.5)
    for name, colour in KIND_COLOURS.items():
        MATS[KINDS[name]].diffuse_color = (*colour, 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    directory.mkdir(parents=True, exist_ok=True)
    for ob in list(bpy.data.objects):
        if ob.type == "MESH":
            ob.hide_render = True
    for name in names:
        ob = bpy.data.objects[name]
        ob.hide_render = False
        size = max(ob.dimensions)
        # Camera: from the front-right, 35 degrees down, like the strategy camera close up (Blender -Y is the front).
        yaw, pitch, dist = math.radians(30), math.radians(35), size * 2.6
        target = mathutils.Vector((0, 0, ob.dimensions.z * 0.4 - 0.03))
        cam.location = target + mathutils.Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch))) * dist
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(directory / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        ob.hide_render = True


def write(out: Path, only, preview_dir=None):
    for coll in (bpy.data.objects, bpy.data.meshes):
        for block in list(coll):
            coll.remove(block)
    built = {}
    for name, make in models().items():
        if only and name not in only:
            continue
        b = make()
        mesh = b.finish(name)
        ob = object_of(mesh, name)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        uv = bm.loops.layers.uv.new("UVMap")
        for face in bm.faces:
            for loop in face.loops:
                loop[uv].uv = ((face.material_index + 0.5) / 16, 0.5)
        bm.to_mesh(ob.data)
        bm.free()
        for p in ob.data.polygons:
            p.use_smooth = False
        built[name] = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    for name, tris in built.items():
        print(f"{name}: {tris} triangles")
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_materials="NONE", export_yup=True,
                              export_texcoords=True, export_normals=True, export_apply=False, export_cameras=False,
                              export_lights=False)
    print(f"wrote {out}")
    if preview_dir:
        preview(preview_dir, list(built))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out, only, preview_dir = DEFAULT_OUT, [], None
    i = 0
    while i < len(args):
        if args[i] == "--out":
            out = Path(args[i + 1]); i += 2
        elif args[i] == "--preview":
            preview_dir = Path(args[i + 1]); i += 2
        elif args[i] == "--only":
            i += 1
            while i < len(args) and not args[i].startswith("--"):
                only.append(args[i]); i += 1
        else:
            i += 1
    write(out, only, preview_dir)
