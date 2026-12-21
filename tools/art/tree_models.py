#!/usr/bin/env python3
"""Grow the procedural trees and write them into the World module's scatter sets
(src/Ariel.Rules/World/art/scatter/<set>/<Species>_<n>.glb).

Run: mise run art:trees -- [--only NAME ...] [--preview DIR]

Species and the sets they fill are in trees/species.py; the branch growth (a port of ez-tree) is in trees/growth.py,
the geometry in trees/mesh.py and the painted textures in trees/textures.py. Each GLB holds one mesh at the origin with
no node transform (Canopies reads its triangles as stored), its foot at y = 0, with up to three surfaces: "Bark",
"Leaves" (alpha-cut frond cards) and "Crown" (opaque toon solids on a ramp texture). Both foliage surfaces are
alpha-masked and double-sided, and their extras carry authoredColours, which tells the client to draw their toon colours
as painted (ScatterRenderer). The node's extras name the species' litter (Species.litter), which the game draws on
the ground under the crown (Canopies). A species' textures are byte-identical in every file, so the client shares them between
models. --preview renders every written model in Blender to DIR/trees.png.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glb_writer import Glb
from trees.species import SETS, SPECIES, Model

REPO_ROOT = Path(__file__).resolve().parents[2]
SCATTER = REPO_ROOT / "src/Ariel.Rules/World/art/scatter"
BLENDER_DEPS = "/var/tmp/ariel/blender-deps"


def write(path: Path, name: str, model: Model, litter: str) -> tuple[int, int]:
    glb = Glb()
    glb.doc["asset"]["generator"] = GENERATOR
    primitives = []
    triangles = 0
    for surface, group in model.surfaces.groups():
        material = {"name": surface.capitalize(), "doubleSided": True,
                    "pbrMetallicRoughness": {"baseColorTexture": {"index": glb.image_texture(model.textures[surface])},
                                             "metallicFactor": 0.0, "roughnessFactor": 0.9}}
        if surface != "bark":
            # Foliage: alpha-masked, which is how the client tells it from bark (for its shadows, ScatterRenderer and
            # TreeShadow) even where, as on a crown's opaque ramp, nothing is cut away; and painted in its final toon
            # colours, which the client draws as they are instead of grading them as it grades the pack's leaves.
            material.update(alphaMode="MASK", alphaCutoff=0.5, extras={"authoredColours": True})
        glb.doc["materials"].append(material)
        count = len(group.positions)
        index_type = "<u2" if count < 65536 else "<u4"
        primitives.append({
            "attributes": {
                "POSITION": glb.accessor(np.array(group.positions, dtype=np.float32), "VEC3", target=34962,
                                         bounds=True),
                "NORMAL": glb.accessor(np.array(group.normals, dtype=np.float32), "VEC3", target=34962),
                "TEXCOORD_0": glb.accessor(np.array(group.uvs, dtype=np.float32), "VEC2", target=34962),
            },
            "indices": glb.accessor(np.array(group.indices), "SCALAR", dtype=index_type, target=34963),
            "material": len(glb.doc["materials"]) - 1,
        })
        triangles += group.triangles
    glb.doc["meshes"].append({"name": name, "primitives": primitives})
    glb.doc["nodes"] = [{"name": name, "mesh": 0, "extras": {"litter": litter}}]
    glb.doc["scenes"] = [{"nodes": [0]}]
    return glb.write(path), triangles


def outputs():
    for set_name, entries in SETS.items():
        for species_name, count in entries:
            species = SPECIES[species_name]
            if count > species.variants:
                raise ValueError(f"{set_name} asks for {count} {species_name} but it has {species.variants} variants")
            for stem, variant in species.files()[:count]:
                yield set_name, stem, species, variant


GENERATOR = "tree-models"


def generated(path: Path) -> bool:
    """Whether path is a GLB this tool wrote, by the generator its glTF asset names."""
    data = path.read_bytes()
    if data[:4] != b"glTF":
        return False
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + length]).get("asset", {}).get("generator") == GENERATOR


def remove_stale(root: Path, written: list[Path]):
    """Delete the files this tool wrote earlier that a full run no longer writes, such as a dropped species'."""
    for set_name in SETS:
        for folder in (root / set_name, root / set_name / "lod"):
            if not folder.exists():
                continue
            for path in sorted(folder.glob("*.glb")):
                if path not in written and generated(path):
                    path.unlink()
                    print(f"{set_name}/{path.relative_to(root / set_name)}: removed")


def preview(paths: list[Path], out: Path):
    blender = shutil.which("blender")
    if not blender:
        print("blender is not on PATH; skipping the preview")
        return
    script = Path(__file__).resolve().parent / "trees" / "preview_blender.py"
    out.mkdir(parents=True, exist_ok=True)
    # Blender's glTF importer needs numpy for Blender's own Python, which the mise task installs into BLENDER_DEPS.
    env = {**os.environ, "PYTHONPATH": BLENDER_DEPS}
    subprocess.run([blender, "-b", "--factory-startup", "--python-use-system-env", "-P", str(script), "--",
                    str(out / "trees.png"), *map(str, paths)], check=True, stdout=subprocess.DEVNULL, env=env)
    print(f"preview: {out / 'trees.png'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", help="write only files whose set/name contains one of these")
    parser.add_argument("--preview", type=Path, help="render the written models into this directory")
    parser.add_argument("--out", type=Path, default=SCATTER, help="scatter root to write into (default: the World "
                                                                  "module's)")
    args = parser.parse_args()
    written = []
    preview_paths = []
    models = {}
    lod_models = {}
    for set_name, stem, species, variant in outputs():
        label = f"{set_name}/{stem}"
        if args.only and not any(o in label for o in args.only):
            continue
        key = (species.name, variant)
        if key not in models:
            models[key] = species.build(variant)
        path = args.out / set_name / f"{stem}.glb"
        path.parent.mkdir(parents=True, exist_ok=True)
        size, triangles = write(path, stem, models[key], species.litter)
        low = min(float(p[1]) for _, g in models[key].surfaces.groups() for p in g.positions)
        print(f"{label}: {triangles} triangles, {size} bytes, foot {low:+.4f}")
        written.append(path)
        preview_paths.append(path)
        if species.build_lod is not None:
            if key not in lod_models:
                lod_models[key] = species.build_lod(variant)
            lod_path = args.out / set_name / "lod" / f"{stem}.glb"
            lod_path.parent.mkdir(parents=True, exist_ok=True)
            lsize, ltris = write(lod_path, f"{stem}_lod", lod_models[key], species.litter)
            print(f"{label} (lod): {ltris} triangles, {lsize} bytes")
            written.append(lod_path)
    if not args.only:
        remove_stale(args.out, written)
    if args.preview:
        preview(preview_paths, args.preview)


if __name__ == "__main__":
    main()
