"""Bake the warrior (posed, idle) and the workboat as static meshes at the size the game draws them, for the sizer.

The size is ModelCache.Normalize's: 0.935 over the larger of the rest height and 0.8 of the rest length or width.
Run: tools/art/blender.sh -P tools/art/sizer/bake_reference.py -- OUT_DIR
"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / "src/Ariel.Rules/Military/art/models"
TARGET = 0.935


def points(rest):
    for ob in bpy.data.objects:
        if ob.type == "ARMATURE":
            ob.data.pose_position = "REST" if rest else "POSE"
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or ob.hide_get() or ob.name.startswith("Icosphere"):
            continue
        done = ob.evaluated_get(graph)
        mesh = done.to_mesh()
        verts = [done.matrix_world @ v.co for v in mesh.vertices]
        faces = [list(p.vertices) for p in mesh.polygons]
        meshes.append((verts, faces))
        done.to_mesh_clear()
    return meshes


def bounds(meshes):
    every = [v for verts, _ in meshes for v in verts]
    return (Vector([min(v[i] for v in every) for i in range(3)]), Vector([max(v[i] for v in every) for i in range(3)]))


def bake(name, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(MODELS / f"{name}.glb"))
    lo, hi = bounds(points(rest=True))
    size = hi - lo  # Blender is Z up
    scale = TARGET / max(size.z, max(size.x, size.y) * 0.8)
    posed = points(rest=False)
    lo, hi = bounds(posed)
    origin = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    verts, faces = [], []
    for part, polys in posed:
        first = len(verts)
        verts += [(v - origin) * scale for v in part]
        faces += [[first + i for i in p] for p in polys]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_materials="NONE")
    lo, hi = bounds([(verts, faces)])
    print(f"BAKED {name}: height {hi.z - lo.z:.3f} width {hi.x - lo.x:.3f} depth {hi.y - lo.y:.3f}")


out = Path(sys.argv[sys.argv.index("--") + 1])
out.mkdir(parents=True, exist_ok=True)
for unit in ("warrior", "workboat"):
    bake(unit, out)
