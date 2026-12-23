"""Blender script: renders a baked rock set (the OBJ and PNG files that `rockgen build` writes) as a contact sheet, each rock in each of
its materials, under one sun and a plain background, the way a map shows it.

blender -b -P preview.py -- SET_DIR OUT.png [--columns N] [--pitch DEG] [--yaw DEG]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils

parser = argparse.ArgumentParser()
parser.add_argument("set_dir", type=Path)
parser.add_argument("out", type=Path)
parser.add_argument("--columns", type=int, default=6)
parser.add_argument("--pitch", type=float, default=45)
parser.add_argument("--yaw", type=float, default=0)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
CELL, SIZE = 2.1, 1.7


roughness = json.loads((args.set_dir / "set.json").read_text())["roughness"]


def material(name: str):
    colour, normal = args.set_dir / f"colour_{name}.png", args.set_dir / f"normal_{name}.png"
    m = bpy.data.materials.new(colour.stem)
    m.use_nodes = True
    tree = m.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = tree.nodes.new("ShaderNodeTexImage")
    c.image = bpy.data.images.load(str(colour))
    tree.links.new(c.outputs[0], shader.inputs["Base Color"])
    n = tree.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(normal))
    n.image.colorspace_settings.name = "Non-Color"
    q = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(n.outputs[0], q.inputs["Color"])
    tree.links.new(q.outputs[0], shader.inputs["Normal"])
    shader.inputs["Roughness"].default_value = roughness[name]
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(args.set_dir / "set.obj"), forward_axis="Y", up_axis="Z")
rocks = [o for o in bpy.data.objects if o.type == "MESH"]
colours = sorted(roughness)
placed = []
for k, (rock, colour) in enumerate((r, c) for r in rocks for c in colours):
    o = rock if colour == colours[0] else rock.copy()
    if o is not rock:
        o.data = rock.data.copy()
        bpy.context.collection.objects.link(o)
    o.data.materials.clear()
    o.data.materials.append(material(colour))
    bpy.context.view_layer.update()
    scale = SIZE / max(o.dimensions)
    o.matrix_world = mathutils.Matrix.Translation((k % args.columns * CELL, -(k // args.columns) * CELL * 1.15, 0)) @ mathutils.Matrix.Scale(scale, 4) @ o.matrix_world
    placed.append(o)
rows = (len(placed) + args.columns - 1) // args.columns
bpy.ops.object.light_add(type="SUN", rotation=(0.7, 0.3, 0.4))
bpy.context.object.data.energy = 4
world = bpy.data.worlds.new("w")
bpy.context.scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.27, 0.3, 1)
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
cam.ortho_scale = max(args.columns * CELL, rows * CELL * 1.5) * 1.05
cam_object = bpy.data.objects.new("c", cam)
bpy.context.collection.objects.link(cam_object)
cam_object.rotation_euler = (math.radians(args.pitch), 0, math.radians(args.yaw))
bpy.context.view_layer.update()
focus = mathutils.Vector(((args.columns - 1) * CELL / 2, -(rows - 1) * CELL * 1.15 / 2, 0.4))
cam_object.location = focus - cam_object.matrix_world.to_3x3() @ mathutils.Vector((0, 0, -1)) * 30
scene = bpy.context.scene
scene.camera = cam_object
scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.render.resolution_x, scene.render.resolution_y = 1800, int(1800 * rows * 1.15 / args.columns) + 100
scene.view_settings.view_transform = "Standard"
scene.render.filepath = str(args.out)
bpy.ops.render.render(write_still=True)
