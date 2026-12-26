"""Build the map resource models of tools/art/resources and write each to <module>/art/models/<id suffix>.glb (World).

Run: mise run art:resources -- [--only NAME ...]

Every model is drawn in its own materials (writer.py), so the map keeps textures, metal and gloss; its occlusion is
baked into vertex shade here, over all its parts and the ground together, before the textured surfaces get their
coordinates. A model with a ground cover of its own (a group's COVERS) also writes the cover's picture to
src/Ariel.Godot/Improvements.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # tools/art: this package and glb_writer
sys.path.insert(0, str(HERE.parents[1]))  # tools: content_roots

from content_roots import module_dir  # noqa: E402
from resources import beasts, crops, groves, idle, minerals, plants, rows, salt, sea, sites, tallcrops  # noqa: E402
from resources.geometry import box_uvs, finish  # noqa: E402
from resources.minerals import TILE  # noqa: E402
from resources.occlusion import bake  # noqa: E402
from resources.writer import write  # noqa: E402

GROUPS = [beasts, minerals, salt, plants, crops, tallcrops, groves, sea, sites]
REPO_ROOT = HERE.parents[2]
COVER_PICTURES = REPO_ROOT / "src/Ariel.Godot/Improvements"


def models() -> dict:
    found = {}
    for group in GROUPS:
        for name, build in group.MODELS.items():
            if name in found:
                raise ValueError(f"{name} is defined twice")
            found[name] = build
    return found


def prepare(parts) -> None:
    """Normals, baked occlusion, then texture coordinates for textured surfaces. A mesh that carries its own shade
    (a tree's crown, a fruit) is not baked but still occludes the rest; one with its own coordinates keeps them."""
    for part in parts:
        part.surfaces = [(m, mesh if mesh.normals is not None else finish(mesh)) for m, mesh in part.surfaces]
    meshes = [(mesh, np.asarray(part.offset, float)) for part in parts for _, mesh in part.surfaces]
    bake(meshes, reach=0.06)
    for part in parts:
        part.surfaces = [(m, box_uvs(mesh, m.tile or TILE) if m.texture is not None and mesh.uvs is None else mesh)
                         for m, mesh in part.surfaces]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", help="build only these id suffixes (substring match)")
    args = parser.parse_args()
    clearings = {name: radius for group in GROUPS for name, radius in getattr(group, "CLEARINGS", {}).items()}
    effects = {name: listed for group in GROUPS for name, listed in getattr(group, "EFFECTS", {}).items()}
    footings = {name: footing for group in GROUPS for name, footing in getattr(group, "FOOTINGS", {}).items()}
    ashore = {name: parts for group in GROUPS for name, parts in getattr(group, "ASHORE", {}).items()}
    reaches = {name: reach for group in GROUPS for name, reach in getattr(group, "REACHES", {}).items()}
    covers = {name: pictures for group in GROUPS for name, pictures in getattr(group, "COVERS", {}).items()}
    out = module_dir("World") / "art" / "models"
    for name, build in models().items():
        if args.only and not any(o in name for o in args.only):
            continue
        parts = build()
        prepare(parts)
        planted = rows.CROPS.get(name)
        grown = planted.parts() if planted else []
        for part in grown:
            prepare([part])  # each stands by itself in its row, so none shades another
            rows.thin(part)
        extras = {key: found[name] for key, found in (("clearing", clearings), ("effects", effects), ("ashore", ashore), ("footing", footings), ("reach", reaches)) if name in found}
        for group in GROUPS:
            extras.update(getattr(group, "EXTRAS", {}).get(name, {}))
        if planted:
            extras["crop"] = planted.extras()
        if name in idle.ANIM:
            extras["anim"] = idle.ANIM[name]
        if name in idle.EFFECTS:
            extras["effects"] = [*extras.get("effects", []), *idle.EFFECTS[name]]
        size = write(out / f"{name}.glb", parts + grown, extras)
        for picture, paint in covers.get(name, {}).items():
            paint().save(COVER_PICTURES / f"{picture}.png", optimize=True)
        triangles = sum(len(mesh.triangles) for part in parts for _, mesh in part.surfaces)
        # How far the model reaches from its origin across the ground (BonusModelTests bounds it).
        reach = max(float(np.hypot(*(mesh.positions[:, [0, 2]] + np.asarray(part.offset)[[0, 2]]).T).max())
                    for part in parts for _, mesh in part.surfaces)
        print(f"{(out / name).relative_to(REPO_ROOT)}.glb: {len(parts)} parts, {triangles} triangles, {size} bytes, "
              f"reach {reach:.3f}" + "".join(f", {part.name} {sum(len(m.triangles) for _, m in part.surfaces)}" for part in grown))


if __name__ == "__main__":
    main()
