"""Model the terrain improvements in Blender and write each as <module>/art/models/<id suffix>.glb.

Run: mise run art:improvement-models -- [--group NAME ...] [--only NAME ...] [--preview DIR] [--no-write]

Each group module in tools/art/blender_improvements/ defines MODELS: the content id suffix (after "world:") to a builder
returning a list of improvement_kit Parts, or to (builder, clear) or (builder, clear, extras) as in
tools/art/improvement_models.py (clear "tile" or "centre"; extras such as {"mod": "Cities"} pick the owning module).
A group's SCALE (default 1) enlarges its models, but not their covers, so they read at the game's camera distance
next to 0.85-tall units. The look of each group follows its generated reference sheets in tools/art/sources/improvements/<group>/.
--only matches id suffixes by substring; --preview writes a Workbench render of each model to DIR; --no-write skips
the GLBs (for previews).
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import improvement_kit as kit  # noqa: E402

GROUPS = ["farming", "forestry"]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", nargs="*", choices=GROUPS)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--parts", action="store_true", help="list each part's triangles and extent")
    args = parser.parse_args(argv)
    for group in args.group or GROUPS:
        module = importlib.import_module(f"blender_improvements.{group}")
        for name, entry in module.MODELS.items():
            if args.only and not any(o in name for o in args.only):
                continue
            entry = entry if isinstance(entry, tuple) else (entry,)
            build, clear = entry[0], entry[1] if len(entry) > 1 else "tile"
            extras = dict(entry[2]) if len(entry) > 2 else {}
            out = kit.models_dir(extras.pop("mod", "World")) / f"{name}.glb"
            triangles = kit.build(build(), clear, getattr(module, "SCALE", 1.0), **extras)
            if not args.no_write:
                kit.write(out)
                print(f"{out.relative_to(kit.REPO_ROOT)}: {triangles} triangles, clear={clear}")
            else:
                print(f"{name}: {triangles} triangles")
            if args.parts:
                kit.report_parts()
            if args.preview:
                kit.preview(args.preview / f"{name}.png")

main()
