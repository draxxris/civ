"""Surfaces with a texture of their own instead of one of the shared kinds (surface.py): a page holding a colour map and a normal map, which
any number of parts may share, taken from elsewhere (rockpack.py). The game draws them with
improvement_baked.gdshader, multiplied by the vertex colour."""
from __future__ import annotations

import bpy
import numpy as np

PLACES = "Page"  # the UV layer


def lay(ob, page, places):
    """Give an object a material, each corner of it at its place (u, v) on it, v counting down."""
    mesh = ob.data
    # The texture's layer comes first, as glTF importers expect.
    others = [(layer.name, [tuple(d.uv) for d in layer.data]) for layer in mesh.uv_layers]
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    for name, uvs in [(PLACES, [(u, 1 - v) for u, v in places]), *others]:
        layer = mesh.uv_layers.new(name=name)
        for d, uv in zip(layer.data, uvs):
            d.uv = uv
    mesh.materials.append(page)


def _image(name, pixels, space):
    size = len(pixels)
    image = bpy.data.images.new(name, size, size, alpha=False)
    image.colorspace_settings.name = space
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[..., :3] = pixels[::-1]  # Blender's rows run upward
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    return image


def material(name, colour, normal, roughness=0.85):
    """A material of a colour map (sRGB) and a tangent space normal map, both square arrays in 0..1, first row on top."""
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    made.use_backface_culling = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = roughness
    place = nodes.new("ShaderNodeUVMap")
    place.uv_map = PLACES
    bump = nodes.new("ShaderNodeNormalMap")
    bump.uv_map = PLACES
    for what, pixels, space, end in (("colour", colour, "sRGB", shader.inputs["Base Color"]), ("normal", normal, "Non-Color", bump.inputs["Color"])):
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = _image(what, pixels, space)
        links.new(place.outputs["UV"], texture.inputs["Vector"])
        links.new(texture.outputs["Color"], end)
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return made
