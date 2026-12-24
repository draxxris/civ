"""Render a written GLB from the concept's camera (50 degrees down, bow to the upper right, starboard side seen) on a grey
ground, close up on the left and small on the right like the concept sheet, and put it beside the reference.

mise run art:unit-model -- tools/art/units/compare.py -- MODEL.glb REF.png OUT.png [--yaw DEG] [--pitch DEG] [--back DIST] [--lift Z]

--pitch lowers or raises the camera (50 by default) --back sets its distance and
--lift the height it looks at, for tall models.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
model, ref, out = (Path(a) for a in argv[:3])
yaw = float(argv[argv.index("--yaw") + 1]) if "--yaw" in argv else 32.0
W, H = 1424, 800

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.56, 0.6, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
scene.world = world


def place(path, offset, scale):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.parent is None]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    span = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
    mid = Vector(((max(p.x for p in pts) + min(p.x for p in pts)) / 2, (max(p.y for p in pts) + min(p.y for p in pts)) / 2,
                  min(p.z for p in pts)))
    fit = 2.7 / span  # every model the same overall size, as the game fits them
    for o in roots:
        o.location = (o.location - mid) * fit * scale + Vector(offset)
        o.scale = tuple(v * fit * scale for v in o.scale)
    return new


az = math.radians(yaw)
right = Vector((-math.sin(az), -math.cos(az), 0))
forward = Vector((math.cos(az), -math.sin(az), 0))
big = place(model, right * 0.45, 1.0)
small = place(model, right * 3.0 + forward * 0.8, 0.42)

ground_mat = bpy.data.materials.new("ground")
ground_mat.use_nodes = True
ground_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.31, 0.33, 1)
ground_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0.0))
bpy.context.object.data.materials.append(ground_mat)

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.0
sun.data.angle = math.radians(3)
sun.rotation_euler = (math.radians(42), 0, math.radians(-125))
scene.collection.objects.link(sun)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 50
scene.collection.objects.link(cam)
scene.camera = cam
pitch = math.radians(float(argv[argv.index("--pitch") + 1]) if "--pitch" in argv else 50.0)
# camera on the starboard (-X) quarter, abaft the beam, so the bow points to the upper right
target = right * 1.25 + forward * 0.30 + Vector((0, 0, float(argv[argv.index("--lift") + 1]) if "--lift" in argv else 0.45))
dist = float(argv[argv.index("--back") + 1]) if "--back" in argv else 7.3
d = Vector((-forward.x * math.cos(pitch), -forward.y * math.cos(pitch), math.sin(pitch)))
cam.location = target + d * dist
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()

tmp = out.with_name(out.stem + "-render.png")
scene.render.filepath = str(tmp)
bpy.ops.render.render(write_still=True)

mine = bpy.data.images.load(str(tmp))
theirs = bpy.data.images.load(str(ref))


def pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


a, b = pixels(mine), pixels(theirs)
if b.shape[:2] != a.shape[:2]:
    # nearest resize of the reference to the render's size
    ys = (np.arange(H) * b.shape[0] / H).astype(int)
    xs = (np.arange(W) * b.shape[1] / W).astype(int)
    b = b[ys][:, xs]
sheet = np.concatenate([a, b], axis=1)
img = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0], alpha=True)
img.pixels.foreach_set(sheet.ravel())
img.filepath_raw = str(out)
img.file_format = "PNG"
img.save()
tmp.unlink()
print("wrote", out)
