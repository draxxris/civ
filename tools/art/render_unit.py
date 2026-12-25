"""Render one unit GLB matte with its textures, for approval: a large three-quarter view, and beside it the unit at about
the size it has on screen at the default zoom.

Run: mise run art:unit-render -- MODEL.glb OUT.png [--name UNIT] [--yaw DEG] [--pitch DEG]

--name is the unit whose modelSize sets the small view (the GLB's file name by default). Textures, vertex colours and the
"owner" material's tint are drawn as the glTF importer reads them; every material is made matte.

--frame takes the camera from another GLB, so that a model before and after a change is seen from the same place.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent / "units"))
from panel_plates import model_size, world_per_unit  # noqa: E402

LARGE, SIDE = (1100, 850), 320
PIXELS_PER_WORLD_UNIT = 75  # about the default camera on a 1080p to 1440p screen
BACKGROUND = (0.20, 0.24, 0.17, 1)  # linear: a muted grass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--name")
    parser.add_argument("--yaw", type=float, default=38.0, help="degrees round from the front")
    parser.add_argument("--pitch", type=float, default=40.0, help="degrees down")
    parser.add_argument("--ppu", type=float, help="draw the large view at this many pixels per world unit, to compare units")
    parser.add_argument("--frame", type=Path, help="frame the camera on this GLB instead")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    framing = None
    if args.frame:
        bpy.ops.import_scene.gltf(filepath=str(args.frame))
        bpy.context.view_layer.update()
        framing = [o.matrix_world @ v.co for o in bpy.context.scene.objects if o.type == "MESH" for v in o.data.vertices]
        bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.color_mode = "RGB"
    bpy.ops.import_scene.gltf(filepath=str(args.model))
    meshes = [o for o in scene.objects if o.type == "MESH"]
    for material in bpy.data.materials:
        shader = material.node_tree and material.node_tree.nodes.get("Principled BSDF")
        if shader:
            shader.inputs["Roughness"].default_value = 0.95
            shader.inputs["Specular IOR Level"].default_value = 0.1
    bpy.context.view_layer.update()
    points = framing or [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])

    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.55, 0.58, 0.65, 1)
    background.inputs["Strength"].default_value = 0.7

    mesh = bpy.data.meshes.new("ground")
    reach = 40 * max(high - low)
    mesh.from_pydata([(x * reach, y * reach, low.z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)])
    ground = bpy.data.materials.new("ground")
    ground.use_nodes = True
    ground.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = BACKGROUND
    ground.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
    ground.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
    mesh.materials.append(ground)
    scene.collection.objects.link(bpy.data.objects.new("ground", mesh))

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.6
    sun.data.angle = math.radians(8)
    sun.rotation_euler = (math.radians(38), math.radians(-22), math.radians(10))
    scene.collection.objects.link(sun)

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    scene.collection.objects.link(camera)
    scene.camera = camera
    yaw, pitch = math.radians(args.yaw), math.radians(args.pitch)
    # glTF's front (+Z) is Blender's -Y
    towards = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    turn = (-towards).to_track_quat("-Z", "Y")
    camera.rotation_euler = turn.to_euler()
    seen = [turn.inverted() @ p for p in points]
    u0, u1 = min(p.x for p in seen), max(p.x for p in seen)
    v0, v1 = min(p.y for p in seen), max(p.y for p in seen)
    centre = turn @ Vector(((u0 + u1) / 2, (v0 + v1) / 2, max(p.z for p in seen) + reach / 4))
    camera.location = centre
    camera.data.clip_end = reach * 4

    size = high - low  # Blender's z is up and its y the model's length
    scale = world_per_unit(model_size(args.name or args.model.stem), (size.x, size.z, size.y))

    def render(width, height, across):
        """Render with `across` model units over the longer side."""
        scene.render.resolution_x, scene.render.resolution_y = width, height
        camera.data.ortho_scale = across
        path = args.out.with_name(f"{args.out.stem}-part.png")
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(path), check_existing=False)
        pixels = np.empty(width * height * 4, np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        path.unlink()
        return pixels.reshape(height, width, 4)

    wide, tall = LARGE
    large = render(wide, tall, wide / (args.ppu * scale) if args.ppu else 1.08 * max(u1 - u0, (v1 - v0) * wide / tall))
    small = render(SIDE, SIDE, SIDE / (PIXELS_PER_WORLD_UNIT * scale))
    sheet = np.empty((tall, wide + SIDE, 4), np.float32)
    sheet[:] = small[0, 0]
    sheet[:, :wide] = large
    sheet[tall - SIDE:, wide:] = small  # rows run bottom-up, so this is the top right
    image = bpy.data.images.new("sheet", wide + SIDE, tall, alpha=True)
    image.pixels.foreach_set(sheet.ravel())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(args.out)
    image.file_format = "PNG"
    image.save()
    print("wrote", args.out)


main()
