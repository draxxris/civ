"""Shared Blender modelling for the city building scripts (city_buildings.py, city_towers.py).

A model is built as bmesh faces, each tagged with a surface kind (its material index). The scripts' own tables name the
kinds; the export writes the kind of every face as its UV, x = (kind + 0.5) / 16, for the game's shader to paint, and
carries no materials or textures. Coordinates are the game's (+Y up, +Z front), converted to Blender's by P.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

FRONT = ("i0", "i1", "j0", "j1", "k0")  # a thin bar: only its face toward the viewer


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



def preview(directory: Path, names, kinds, colours):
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
    for name, colour in colours.items():
        MATS[kinds[name]].diffuse_color = (*colour, 1)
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


def write(models, kinds, colours, out: Path, only, preview_dir=None):
    """Build every model of the table (name -> function returning a Building), or those in only, and export one GLB."""
    for coll in (bpy.data.objects, bpy.data.meshes):
        for block in list(coll):
            coll.remove(block)
    built = {}
    for name, make in models.items():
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
        preview(preview_dir, list(built), kinds, colours)



def main(models, kinds, colours, default_out: Path):
    """Command line: [--out FILE] [--only NAME ...] [--preview DIR]."""
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out, only, preview_dir = default_out, [], None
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
    write(models, kinds, colours, out, only, preview_dir)

