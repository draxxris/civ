"""Render one resource or improvement model on plain grey, side by side as the player sees it: near (left) and at the closest zoom the
game allows (right). The sheet is what an image model or a reviewer is shown to judge the resource on its own. Moving effects
(ImprovementRenderer.Effects.cs) belong to the game and are not in it. An improvement's ground covers are painted as ImprovementRenderer.Covers.cs does, and a farm, whose fields the game
lays out itself (FieldPlan), gets a plain patchwork of them.

blender -b --factory-startup -P sheet_blender.py -- NAME OUT.png
"""
import argparse
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

_p = argparse.ArgumentParser(description="Render a resource or improvement model sheet.")
_p.add_argument("name", help="Model file stem under src/Ariel.Rules/World/art/models/")
_p.add_argument("out", help="Output PNG path")
_p.add_argument("--fast", action="store_true", help="Use Workbench renderer for fast review sheets (~2s)")
_p.add_argument("--samples", type=int, default=24, help="Cycles samples (default: 24 with OpenImageDenoise)")
_p.add_argument("--no-denoise", action="store_true", help="Disable Cycles denoising")
_p.add_argument("--width", type=int, default=1024, help="Single panel width (default: 1024)")
_args = _p.parse_args(sys.argv[sys.argv.index("--") + 1:])

NAME, OUT = _args.name, _args.out
ROOT = Path(__file__).resolve().parents[3]
MODEL = str(ROOT / f"src/Ariel.Rules/World/art/models/{NAME}.glb")
IMPROVEMENT = NAME.startswith("improvement_")
SCALE = 1.0 if IMPROVEMENT else 1.4  # BonusSpot.ModelScale; improvements are drawn as authored
PITCH, FOV = 50, 50  # degrees; CameraRig's
NEAR, GAME = 2.5 if IMPROVEMENT else 1.45, 6.0  # camera distance; the second is CameraRig.MinDistance
WIDTH = _args.width
HEIGHT = round(WIDTH * 1152 / 1024)  # one panel; the sheet is 16:9
GREY = 0.18

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=MODEL)
for ob in list(bpy.data.objects):
    if ob.parent is None:
        ob.location *= SCALE
        ob.scale *= SCALE


def painted(texture: str) -> bpy.types.Material:
    """A ground cover's paint: its texture, faded out at the edge by the vertex alpha."""
    mat = bpy.data.materials.new(f"cover {texture}")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader, image, edge = nodes["Principled BSDF"], nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeVertexColor")
    image.image = bpy.data.images.load(str(ROOT / f"src/Ariel.Godot/Improvements/{texture}.png"), check_existing=True)
    links.new(image.outputs["Color"], shader.inputs["Base Color"])
    links.new(edge.outputs["Alpha"], shader.inputs["Alpha"])
    shader.inputs["Roughness"].default_value = 1.0
    return mat


def patchwork() -> None:
    """Rows of single-crop fields before the farmhouse, cut from fields.png as ImprovementRenderer.Fields.cs cuts them."""
    swatches = [(97, 782, 423, 998), (592, 302, 983, 468), (12, 317, 368, 458), (150, 37, 378, 243), (822, 789, 1018, 998)]
    mat = painted("fields")
    for k in range(11):
        row, column = divmod(k, 4)
        x, y = -0.51 + 0.34 * column + 0.08 * (row % 2), -0.02 - 0.24 * row
        left, top, right, bottom = swatches[(k * 3 + row) % len(swatches)]
        mesh = bpy.data.meshes.new("field")
        mesh.from_pydata([(x - 0.155, y - 0.1, 0.004), (x + 0.155, y - 0.1, 0.004), (x + 0.155, y + 0.1, 0.004), (x - 0.155, y + 0.1, 0.004)], [], [(0, 1, 2, 3)])
        uv = mesh.uv_layers.new()
        for loop, at in zip(uv.data, ((left, bottom), (right, bottom), (right, top), (left, top))):
            loop.uv = (at[0] / 1024, 1 - at[1] / 1024)
        mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", [1.0] * 16)
        mesh.materials.append(mat)
        scene.collection.objects.link(bpy.data.objects.new("field", mesh))


# The baked shade is in the vertex colour. The importer already multiplies it into the base colour, and a second pass would
# square it, so only a material that does not read it yet gets it.
for mat in bpy.data.materials:
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if shader is None or any(n.type == "VERTEX_COLOR" for n in nodes):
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

for ob in list(bpy.data.objects):
    if ob.type == "MESH" and ob.name.startswith("cover_"):
        ob.location.z += 0.004
        ob.data.materials.clear()
        ob.data.materials.append(painted(ob.name.removeprefix("cover_").replace(".", "_").split("_")[0]))
if NAME == "improvement_improvement_farm":
    patchwork()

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
if _args.fast:
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
else:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = _args.samples
    scene.cycles.use_denoising = not _args.no_denoise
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
        buf = np.empty(WIDTH * HEIGHT * 4, dtype=np.float32)
        image.pixels.foreach_get(buf)
        panels.append(buf.reshape(HEIGHT, WIDTH, 4))
        bpy.data.images.remove(image)
    combined = np.concatenate(panels, axis=1)
    sheet = bpy.data.images.new("sheet", WIDTH * 2, HEIGHT, alpha=True)
    sheet.pixels.foreach_set(combined.ravel())
    sheet.filepath_raw, sheet.file_format = OUT, "PNG"
    sheet.save()
