#!/usr/bin/env python3
"""Build the animal resource (bonus) models into <module>/art/models/<id suffix>.glb
(World by default), where <module> is src/Ariel.Rules/<mod> for a base module or src/Mods/<mod> for any other mod.

Run: mise run art:improvements -- [--only NAME ...]

The terrain improvements themselves are modelled in Blender (mise run art:improvements-blender,
tools/art/improvements_blender/). Each group module named in GROUPS defines MODELS: a dict from the content id suffix
(the part after "world:", or after the prefix of the mod named by the "mod" extra below) to a builder that returns a
list of parts, or to a (builder, clear) tuple where clear is "tile" (the default: no scatter props on the tile) or
"centre" (props stay, only the middle is cleared). A third tuple item may be a dict of scene extras. The extra "mod" is
not written: it names the mod that owns the content id (default "World"), so the model goes to that mod's art/models
folder. Conventions are in improvements/kit.py; the bonus_animals group holds the animal map resources, with its own
conventions in improvements/bonus_kit.py. The other map resources are built by mise run art:resources.
"""
from __future__ import annotations

import argparse
import importlib

from improvements.kit import REPO_ROOT, models_dir, write

GROUPS = ["bonus_animals"]


def models() -> dict:
    found = {}
    for group in GROUPS:
        module = importlib.import_module(f"improvements.{group}")
        for name, entry in module.MODELS.items():
            if name in found:
                raise ValueError(f"{name} is defined twice")
            found[name] = (entry if isinstance(entry, tuple) else (entry, "tile"))
            found[name] += ({},) * (3 - len(found[name]))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", help="build only these id suffixes (substring match)")
    args = parser.parse_args()
    for name, (build, clear, extras) in models().items():
        if args.only and not any(o in name for o in args.only):
            continue
        extras = dict(extras)
        mod = extras.pop("mod", "World")
        out = models_dir(mod)
        out.mkdir(parents=True, exist_ok=True)
        size, triangles = write(out / f"{name}.glb", build(), clear, **extras)
        print(f"{out.relative_to(REPO_ROOT)}/{name}.glb: {triangles} triangles, {size} bytes, clear={clear}"
              + (f", extras={extras}" if extras else ""))


if __name__ == "__main__":
    main()
