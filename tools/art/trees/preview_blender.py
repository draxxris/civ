"""Render GLB trees in a row, seen from a little above, into one PNG (run by tools/art/tree_models.py --preview).

blender -b --factory-startup -P preview_blender.py -- OUT.png A.glb B.glb ...
"""
import math
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
out, paths = argv[0], argv[1:]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
columns = min(len(paths), 6)
spacing = 0.6
# Rows recede by DEPTH, which at the camera's 20 degree pitch lifts each row clear of the one in front.
DEPTH = 1.8
for i, path in enumerate(paths):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    for obj in set(bpy.data.objects) - before:
        if obj.parent is None:
            obj.location.x += (i % columns) * spacing
            obj.location.y += (i // columns) * DEPTH
rows = math.ceil(len(paths) / columns)

ground = bpy.data.meshes.new("ground")
ground.from_pydata([(-3, -3, 0), (columns * spacing + 3, -3, 0), (columns * spacing + 3, rows * DEPTH + 3, 0),
                    (-3, rows * DEPTH + 3, 0)], [], [(0, 1, 2, 3)])
ground_obj = bpy.data.objects.new("ground", ground)
scene.collection.objects.link(ground_obj)
mat = bpy.data.materials.new("ground")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.45, 0.3, 1)
ground.materials.append(mat)

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(30))
scene.collection.objects.link(sun)
world = bpy.data.worlds.new("world")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.65, 0.8, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
scene.world = world

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
width = (columns - 1) * spacing + 0.6
height = (rows - 1) * DEPTH * math.sin(math.radians(20)) + 0.6
cam.data.ortho_scale = max(width, height * 1.6) * 1.02
cx, cy = (columns - 1) * spacing / 2, (rows - 1) * DEPTH / 2
cam.location = (cx, cy - 6 * math.cos(math.radians(20)), 0.2 + 6 * math.sin(math.radians(20)))
cam.rotation_euler = (math.radians(70), 0, 0)
scene.collection.objects.link(cam)
scene.camera = cam

scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 2000
scene.render.resolution_y = int(2000 / 1.6)
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
