"""Render one resource model on plain grey, side by side as the player sees it: near (left) and at the closest zoom the
game allows (right). The sheet is what an image model or a reviewer is shown to judge the resource on its own. Moving effects
(ImprovementRenderer.Effects.cs) belong to the game and are not in it.

blender -b --factory-startup -P sheet_blender.py -- NAME OUT.png
"""
import math
import sys
import tempfile
from pathlib import Path

import bpy

NAME, OUT = sys.argv[sys.argv.index("--") + 1:]
MODEL = str(Path(__file__).resolve().parents[3] / f"src/Ariel.Rules/World/art/models/{NAME}.glb")
SCALE = 1.4  # BonusSpot.ModelScale
PITCH, FOV = 50, 50  # degrees; CameraRig's
NEAR, GAME = 1.45, 6.0  # camera distance; the second is CameraRig.MinDistance
WIDTH, HEIGHT = 1024, 1152  # one panel; the sheet is 16:9
GREY = 0.18

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=MODEL)
for ob in list(bpy.data.objects):
    if ob.parent is None:
        ob.location *= SCALE
        ob.scale *= SCALE
# The baked shade is in the vertex colour, which the importer leaves out of the materials.
for mat in bpy.data.materials:
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if shader is None:
        continue
    base = shader.inputs["Base Color"]
    shade = nodes.new("ShaderNodeVertexColor")
    mix = nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    if base.is_linked:
        links.new(base.links[0].from_socket, mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = base.default_value
    links.new(shade.outputs["Color"], mix.inputs["B"])
    links.new(mix.outputs["Result"], base)

bpy.ops.mesh.primitive_plane_add(size=60)
ground = bpy.data.materials.new("ground")
ground.use_nodes = True
ground.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (GREY, GREY, GREY, 1)
ground.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
bpy.context.object.data.materials.append(ground)

# From the back left, as the game's sun.
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle = 3.6, 0.03
sun.rotation_euler = (math.radians(-45), math.radians(-40), 0)
scene.collection.objects.link(sun)
world = bpy.data.worlds.new("world")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.88, 1.0, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.75
scene.world = world

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.sensor_fit = "VERTICAL"
cam.data.angle_y = math.radians(FOV)
cam.rotation_euler = (math.radians(90 - PITCH), 0, 0)
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 96
scene.cycles.use_denoising = False
scene.cycles.transparent_max_bounces = 24
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT

panels = []
with tempfile.TemporaryDirectory(dir=Path(OUT).parent) as folder:
    for name, away in (("near", NEAR), ("game", GAME)):
        cam.location = (0, -away * math.cos(math.radians(PITCH)), 0.12 + away * math.sin(math.radians(PITCH)))
        scene.render.filepath = f"{folder}/{name}.png"
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(scene.render.filepath)
        panels.append(list(image.pixels))
    row = WIDTH * 4
    pixels = []
    for y in range(HEIGHT):
        pixels += panels[0][y * row:(y + 1) * row] + panels[1][y * row:(y + 1) * row]
    sheet = bpy.data.images.new("sheet", WIDTH * 2, HEIGHT)
    sheet.pixels = pixels
    sheet.filepath_raw, sheet.file_format = OUT, "PNG"
    sheet.save()
