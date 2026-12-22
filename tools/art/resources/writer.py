"""Write a resource model as the GLB ImprovementRenderer reads: one top-level node per part at its offset from the
model's origin, each a mesh with one primitive per material; per-vertex shade as COLOR_0; scene extras
{"clear": "tile", "materials": "own"}, so the renderer keeps these materials instead of its vertex-colour one.

Part names follow the improvement conventions: "nodecal..." for a part that leaves no worn-earth patch under it.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from glb_writer import Glb  # noqa: E402

from .geometry import Mesh, merge  # noqa: E402


@dataclass(frozen=True)
class Material:
    name: str
    colour: tuple[float, float, float] = (1.0, 1.0, 1.0)
    texture: Image.Image | None = field(default=None, compare=False, hash=False)
    # A tangent-space normal map (x right, y up the image), for meshes that bring their own tangents.
    normal: Image.Image | None = field(default=None, compare=False, hash=False)
    metallic: float = 0.0
    roughness: float = 0.9
    emissive: tuple[float, float, float] = (0.0, 0.0, 0.0)
    # Alpha below which the texture is cut away (glTF MASK, drawn with alpha scissor), for cards; None is opaque.
    cutout: float | None = None
    # Drawn from both sides (thin leaves); the back face takes the normal reversed.
    double_sided: bool = False
    # World units the texture spans when run.py projects its coordinates; None takes the stones' default.
    tile: float | None = None


@dataclass
class Part:
    name: str
    offset: tuple[float, float, float]
    surfaces: list[tuple[Material, Mesh]] = field(default_factory=list)

    def add(self, material: Material, mesh: Mesh | None):
        if mesh is not None:
            self.surfaces.append((material, mesh))
        return self


def write(path: Path, parts: list[Part], extras: dict | None = None) -> int:
    glb = Glb()
    glb.doc["asset"]["generator"] = "tools/art/resources"
    materials: dict[str, int] = {}
    nodes = []
    for part in parts:
        by_material: dict[str, list] = {}
        for material, mesh in part.surfaces:
            by_material.setdefault(material.name, [material, []])[1].append(mesh)
        primitives = []
        for name, (material, meshes) in by_material.items():
            if name not in materials:
                entry = {"name": name, "pbrMetallicRoughness": {
                    "baseColorFactor": [*material.colour, 1.0],
                    "metallicFactor": material.metallic, "roughnessFactor": material.roughness}}
                if material.texture is not None:
                    entry["pbrMetallicRoughness"]["baseColorTexture"] = {"index": glb.image_texture(material.texture)}
                if material.normal is not None:
                    entry["normalTexture"] = {"index": glb.image_texture(material.normal)}
                if any(material.emissive):
                    entry["emissiveFactor"] = list(material.emissive)
                if material.double_sided:
                    entry["doubleSided"] = True
                if material.cutout is not None:
                    entry.update(alphaMode="MASK", alphaCutoff=material.cutout)
                glb.doc["materials"].append(entry)
                materials[name] = len(glb.doc["materials"]) - 1
            mesh = merge(meshes)
            count = len(mesh.positions)
            shade = np.clip(mesh.shade if mesh.shade is not None else np.ones(count), 0, 1)
            attributes = {
                "POSITION": glb.accessor(mesh.positions.astype(np.float32), "VEC3", target=34962, bounds=True),
                "NORMAL": glb.accessor(mesh.normals.astype(np.float32), "VEC3", target=34962),
                "COLOR_0": glb.accessor(np.stack([shade, shade, shade, np.ones(count)], 1).astype(np.float32), "VEC4",
                                        target=34962),
            }
            if mesh.uvs is not None:
                attributes["TEXCOORD_0"] = glb.accessor(mesh.uvs.astype(np.float32), "VEC2", target=34962)
            if mesh.tangents is not None:
                attributes["TANGENT"] = glb.accessor(np.column_stack([mesh.tangents, np.ones(count)]).astype(np.float32), "VEC4",
                                                     target=34962)
            index_type = "<u2" if count < 65536 else "<u4"
            primitives.append({"attributes": attributes, "material": materials[name],
                               "indices": glb.accessor(mesh.triangles.reshape(-1), "SCALAR", dtype=index_type,
                                                       target=34963)})
        glb.doc["meshes"].append({"name": part.name, "primitives": primitives})
        nodes.append({"name": part.name, "mesh": len(glb.doc["meshes"]) - 1,
                      "translation": [float(v) for v in part.offset]})
    glb.doc["nodes"] = nodes
    glb.doc["scenes"] = [{"nodes": list(range(len(nodes))),
                          "extras": {"clear": "tile", "materials": "own", **(extras or {})}}]
    return glb.write(path)
