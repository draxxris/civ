"""mise run art:rocks -- build SET OUT [--size N]: bake a named set of rocks into OUT (mesh, normal map, colour per material, masks)."""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from . import bake, export, materials, shapes
from .sets import SETS


def main() -> None:
    parser = argparse.ArgumentParser(prog="rockgen")
    parser.add_argument("set", choices=sorted(SETS))
    parser.add_argument("out", type=Path)
    parser.add_argument("--size", type=int, default=2048, help="atlas size in texels")
    args = parser.parse_args()
    rocks = SETS[args.set]
    started = time.time()
    solids = [shapes.build(r.kind, r.seed) for r in rocks]
    built = time.time()
    maps = bake.bake(solids, args.size)
    baked = time.time()
    colours = {}
    for name in sorted({m for r in rocks for m in r.materials}):
        material = materials.MATERIALS[name]
        colours[name] = materials.paint(maps, material, 1, [r.moss for r in rocks], [r.blocks for r in rocks])
    export.write(args.out, maps, [r.name for r in rocks], colours)
    print(f"{len(rocks)} rocks: shapes {built - started:.1f} s, bake {baked - built:.1f} s ({(baked - built) / len(rocks):.1f} s per rock), "
          f"paint and write {time.time() - baked:.1f} s; {maps.density:.0f} texels per unit; triangles {[len(m[2]) for m in maps.meshes]}")


main()
