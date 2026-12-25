"""Render a built improvement model for approval, lit and matte as `mise run shot:models` draws units.

Run: mise run art:improvement-render -- NAME [--out DIR] [--owner RRGGBB]

NAME is the content id suffix of a model in World's art/models. It writes front.png (a high view from the front, as the game
looks), top.png (straight down) and three_quarter.png into DIR, each with the tile's hexagon (pointy top, circumradius 1)
outlined on the ground. The GLB's vertex colours are read as the improvement shader reads them (surface.py): alpha names the
kind, of which only glow and the owner's paint (in --owner, the colour of the game's blue player) are told apart. Textures of
other kinds are not drawn.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "src/Ariel.Rules/World/art/models"
KINDS, GLOW, OWNER = 16, 8, 16
VIEWS = {"front": (0, 52), "top": (0, 90), "three_quarter": (50, 32)}  # degrees to the right of the front, and down


def linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def flat(name: str, rgb, roughness=0.9):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Specular IOR Level"].default_value = 0.2
    return material


def painted(owner):
    """The models' material: the vertex colour, tinted where it is the owner's paint and emitted where it glows."""
    material = flat("painted", (1, 1, 1))
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    colour = tree.nodes.new("ShaderNodeAttribute")
    colour.attribute_name = "Color"

    def node(kind, **values):
        made = tree.nodes.new(kind)
        for key, value in values.items():
            setattr(made, key, value)
        return made

    def is_kind(kind):
        near = node("ShaderNodeMath", operation="COMPARE")
        tree.links.new(colour.outputs["Alpha"], near.inputs[0])
        near.inputs[1].default_value = 1 - kind / KINDS
        near.inputs[2].default_value = 0.5 / KINDS
        return near.outputs[0]

    tinted = node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    tree.links.new(is_kind(OWNER), tinted.inputs["Factor"])
    tree.links.new(colour.outputs["Color"], tinted.inputs["A"])
    tinted.inputs["B"].default_value = (*owner, 1)
    tree.links.new(tinted.outputs["Result"], shader.inputs["Base Color"])
    tree.links.new(colour.outputs["Color"], shader.inputs["Emission Color"])
    strength = node("ShaderNodeMath", operation="MULTIPLY")
    tree.links.new(is_kind(GLOW), strength.inputs[0])
    strength.inputs[1].default_value = 1.2
    tree.links.new(strength.outputs[0], shader.inputs["Emission Strength"])
    return material


def mesh(name, verts, faces, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(material)
    made = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(made)


def ground():
    """Grass, and the tile's outline on it."""
    mesh("ground", [(-4, -4, -0.002), (4, -4, -0.002), (4, 4, -0.002), (-4, 4, -0.002)], [(0, 1, 2, 3)],
         flat("grass", (0.09, 0.17, 0.035), 1.0))
    line = flat("outline", (0.9, 0.9, 0.85))
    ring = lambda r: [(math.cos(math.radians(30 + 60 * k)) * r, math.sin(math.radians(30 + 60 * k)) * r, 0.001) for k in range(6)]
    mesh("hex", ring(1.0) + ring(0.982), [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)], line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--out", type=Path, default=Path("/var/tmp/ariel/shots/improvement"))
    parser.add_argument("--owner", default="4a86e8")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1200, 1000
    scene.world = bpy.data.worlds.new("world")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs[0].default_value = (0.18, 0.19, 0.22, 1)

    bpy.ops.import_scene.gltf(filepath=str(MODELS / f"{args.name}.glb"))
    owner = tuple(linear(int(args.owner[i:i + 2], 16) / 255) for i in (0, 2, 4))
    material = painted(owner)
    for ob in scene.objects:
        if ob.type == "MESH":
            ob.data.materials.clear()
            ob.data.materials.append(material)
    ground()

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.35
    scene.collection.objects.link(camera)
    scene.camera = camera
    # The unit renders' three suns, fixed to the camera.
    for name, energy, turn in (("key", 3.5, (-30, 30, 0)), ("fill", 1.8, (20, -40, 0)), ("rim", 1.5, (150, 0, 0))):
        light = bpy.data.lights.new(name, type="SUN")
        light.energy = energy
        sun = bpy.data.objects.new(name, light)
        sun.parent = camera
        sun.rotation_euler = tuple(math.radians(a) for a in turn)
        scene.collection.objects.link(sun)

    args.out.mkdir(parents=True, exist_ok=True)
    for view, (right, down) in VIEWS.items():
        yaw, pitch = math.radians(right), math.radians(down)
        way = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
        camera.location = Vector((0, 0, 0.15)) + way * 6
        camera.rotation_euler = (math.pi / 2 - pitch, 0, yaw)
        scene.render.filepath = str(args.out / f"{view}.png")
        bpy.ops.render.render(write_still=True)
        print(f"wrote {scene.render.filepath}")


main()
