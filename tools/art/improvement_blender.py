"""Model terrain improvements in Blender and write each to <module>/art/models/<id suffix>.glb (World by default).

Run: mise run art:improvement-blender -- [--only NAME ...] [--preview DIR] [--no-export]

Each group module in tools/art/improvement_groups/ defines MODELS: a dict from the content id suffix to a builder that
returns a list of improvement_kit.Part, or to a tuple (builder, clear, extras) as in tools/art/improvement_models.py:
clear is "tile" or "centre", extras are scene extras (e.g. {"faceRiver": True}); the extra "mod" names the module that
owns the content id and is not written, and "water": True marks a model that floats at sea level, so its occlusion bake
has no ground plane. The modelling kit and the GLB contract are in tools/art/improvement_kit.py. Groups modelled here
are left out of the procedural script (tools/art/improvement_models.py), which skips a group whose module is gone.

--only takes substrings of the id suffix. --preview writes a Workbench render of each model to DIR/<suffix>.png.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from content_roots import module_dir  # noqa: E402
import improvement_kit as kit  # noqa: E402

GROUPS = ["industry", "water"]


def models() -> dict:
    found = {}
    for group in GROUPS:
        try:
            module = importlib.import_module(f"improvement_groups.{group}")
        except ModuleNotFoundError as e:
            if e.name != f"improvement_groups.{group}":
                raise
            continue
        for name, entry in module.MODELS.items():
            if name in found:
                raise ValueError(f"{name} is defined twice")
            entry = entry if isinstance(entry, tuple) else (entry,)
            entry += ("tile", {})[len(entry) - 1:]
            found[name] = entry
    return found


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--no-export", action="store_true")
    args = parser.parse_args(argv)
    for name, (build, clear, extras) in models().items():
        if args.only and not any(o in name for o in args.only):
            continue
        extras = dict(extras)
        mod = extras.pop("mod", "World")
        water = extras.pop("water", False)
        kit.reset()
        objects = kit.build_model(build, ground=not water)
        out = module_dir(mod) / "art" / "models" / f"{name}.glb"
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objects)
        if not args.no_export:
            kit.export(out, objects, clear, extras)
        print(f"{out}: {tris} triangles, {len(objects)} parts, clear={clear}" + (f", extras={extras}" if extras else ""))
        if args.preview:
            kit.preview(args.preview / f"{name}.png", objects, water=water)


main()
