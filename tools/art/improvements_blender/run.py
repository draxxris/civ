"""Model the terrain improvements in Blender and write each to <module>/art/models/<id suffix>.glb (World by default).

Run: mise run art:improvements-blender -- [--group NAME ...] [--only NAME ...] [--preview DIR [--view RIGHT DOWN]] [--no-write] [--parts]

Each group module in GROUPS defines MODELS, a dict from the content id suffix to a builder returning the model's parts,
or to (builder, clear) or (builder, clear, extras): clear is "tile" (the default: no scatter props on the tile)
or "centre" (only its middle is cleared); extras are scene extras (e.g. {"faceRiver": True} or {"centreRoom": 0.3}), except "mod", which names the module owning the id,
and "water": True, which marks a model floating at sea level (its occlusion bake has no ground plane), and "lean": r, which
leaves out the faces nobody sees (surface.drop_unseen) and builds ropes, rails and rings thinner than the radius r of
fewer pieces (kit_works.model; 0 for none), and "scale": s, which enlarges the finished model, layout and parts alike,
beyond its group's SCALE, and "apart": {part: baked}, which
leaves parts out of the model's occlusion bake: they neither shade the rest nor take shade from it, and each is baked by itself if
baked, or has its shade in its texture, and "covers": {name: draw}, the pictures of its ground covers that are drawn by code
with the model (draw returns rows x columns x sRGB and alpha), written to src/Ariel.Godot/Improvements/<name>.png. A group names
the modelling kit its parts come from (KIT: kit_farm, kit_town or kit_works) and may enlarge its models (SCALE) or bake
their occlusion its own way (OCCLUSION).

What moves and shines on a model while nothing happens is listed for all of them in idle.py, and the sizes the developer
set by hand in sizes.json (resize.py), and where the developer then moved the parts in layout.json (layout.py).

Every model then goes through the shared contract in surface.py: the kit's kinds and colours are rewritten into the one
kind table and average-colour convention the improvement shader reads, its occlusion is baked into the colours, and
the GLB carries the scene extra "shader": "improvement". The references each group follows are in
tools/art/sources/improvements/<group>/.

--group picks groups; --only matches id suffixes by substring; --preview writes a Workbench render of each model to
DIR/<suffix>.png; --no-write skips the GLBs; --parts lists each part's triangles and extent; --full
builds the models marked "lean" with all their triangles.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # tools/art: this package and city_kit
sys.path.insert(0, str(HERE.parents[1]))  # tools: content_roots

from content_roots import module_dir  # noqa: E402
from improvements_blender import idle, layout, links, resize, surface  # noqa: E402
from improvements_blender.rockpack import Missing  # noqa: E402

GROUPS = ["farming", "forestry", "settlements", "extraction", "military", "command_center", "landmarks", "industry", "water"]


def models(groups) -> dict:
    """Every model of the groups: id suffix to (group module, builder, clear, extras)."""
    found = {}
    for group in groups:
        module = importlib.import_module(f"improvements_blender.{group}")
        for name, entry in module.MODELS.items():
            if name in found:
                raise ValueError(f"{name} is defined twice")
            entry = entry if isinstance(entry, tuple) else (entry,)
            found[name] = (module, *(entry + ("tile", {})[len(entry) - 1:])[:3])
    return found


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", nargs="*", choices=GROUPS)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--view", nargs=2, type=float, default=(25, 40), metavar=("RIGHT", "DOWN"), help="where the preview looks from, degrees")
    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--parts", action="store_true")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args(argv)
    surface.check_means()
    missing = []
    for name, (module, build, clear, extras) in models(args.group or GROUPS).items():
        if args.only and not any(o in name for o in args.only):
            continue
        extras = layout.extras(name, resize.extras(name, idle.extras(name, extras)))
        mod = extras.pop("mod", "World")
        water = extras.pop("water", False)
        lean = None if args.full else extras.get("lean")
        extras.pop("lean", None)
        scale = extras.pop("scale", 1.0)
        apart = extras.pop("apart", {})
        covers = extras.pop("covers", {})
        kit = module.KIT
        surface.reset()
        try:
            objects = kit.model(build, thin=lean) if lean else kit.model(build)
        except Missing as why:
            missing.append(f"{name}: {why}")
            continue
        surface.enlarge(objects, getattr(module, "SCALE", 1.0) * scale)
        resize.apply(name, objects)
        layout.apply(name, objects)
        for shaded in ([ob for ob in objects if ob.name not in apart], *([ob] for ob in objects if apart.get(ob.name))):
            surface.bake_occlusion(shaded, ground=not water, **getattr(module, "OCCLUSION", kit.OCCLUSION))
        surface.convert(objects, kit.SURFACES, kit.KIND_STEPS)
        if lean is not None:
            surface.drop_unseen(objects)
        out = module_dir(mod) / "art" / "models" / f"{name}.glb"
        if not args.no_write:
            surface.export(out, clear, links.extras(name, extras, [ob.name for ob in objects]))
            for cover, draw in covers.items():
                surface.save_picture(surface.REPO_ROOT / "src" / "Ariel.Godot" / "Improvements" / f"{cover}.png", draw())
        tris = sum(surface.triangles(o) for o in objects)
        print(f"{out}: {tris} triangles, {len(objects)} parts, clear={clear}" + (f", extras={extras}" if extras else ""))
        if args.parts:
            surface.report_parts(objects)
        if args.preview:
            surface.preview(args.preview / f"{name}.png", objects, water=water, view=args.view)
    if missing:
        raise SystemExit("Not built, for want of a source:\n  " + "\n  ".join(missing))


main()
