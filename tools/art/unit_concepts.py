"""Has an image model draw four designs for one unit as a 2x2 grid, in the style of the Extraction Facility.

mise run art:unit-concepts -- SPECS.json [--only ID ...] [--jobs N] [--redo] [--print-prompt]

SPECS.json is a list of {"id", "subject", "directions": [four], "note"?, "base"?}. "base" is an image of an earlier
design of this unit (a chosen cell) that all four new ones start from. Each grid goes to docs/unit-concepts/ID with its
prompt in manifest.jsonl; nothing is overwritten, and a unit that already has a grid is skipped unless --redo is given.
The references are our own renders (style-sheet.jpg and style-ingame.jpg), never the converted unit models. Drawing is
done by the OpenRouter image script (OPENROUTER_IMAGES), which needs OPENROUTER_API_KEY.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(os.environ.get("OPENROUTER_IMAGES",
                             Path.home() / ".claude/skills/openrouter-image-generator/scripts/openrouter_images.py"))
MODEL = "meta/muse-image-2"
OUT = Path("docs/unit-concepts")
REFERENCES = [OUT / "style-sheet.jpg", OUT / "style-ingame.jpg"]
PROMPT = """\
The two reference images are style references only. They show one 3D model from a strategy game, on plain grey (close up \
on the left, small on the right) and in the game. Copy their art style, finish, level of detail, lighting, camera angle \
and bright colourful palette. Do not copy their subject: draw no pipe ring, valve boxes, floats or tank.

Draw one image divided into a 2x2 grid of four equal cells, separated by thin straight white lines. The subject of every \
cell is {subject}, a unit in the strategy game. Each cell is a clearly different design of it, recognised at once even \
when small. Every cell has the layout of the first reference: the design close up in its left half and the very same \
design small in its right half, wholly inside the cell, seen from a high three-quarter angle (50 degrees down), on a \
plain neutral grey background, soft shadow falling to the lower right. No text, numbers, flags with writing or labels.

Style: a stylised, hand-crafted low-poly 3D game asset with chunky bold shapes, clean silhouettes, bevelled edges, \
saturated cheerful colours (strong yellow, orange, red and white accents against mid greys and warm wood), a little \
crisp detail such as bands, hatches and rivets. Not photorealistic, not muted or grimy, and not a cute cartoon with \
faces or squashed toy proportions.

Keep the main body light and bright: pale grey, cream, white, warm wood or light metal with plenty of yellow and orange trim, never dark gunmetal or charcoal, apart from tracks, tyres and gun barrels.

The model will be built by hand in Blender and animated as rigid parts, so every moving part (wheels, tracks, turret, \
barrel, throwing arm, oars, sails, rotors, propellers, legs) is a separate, clearly jointed piece. The owner's colour is plain bright blue, painted over a whole large part of the unit \
itself (such as the turret, the whole hull side, the sail or the wings), following its shape and keeping its rivets and \
details; never a separate plate, sign or box stuck on. It covers about a quarter of what is seen from above, and nothing \
else is blue. No people and no \
animals. No base, plinth, ground patch or slab of water under the unit. {note}

Top left cell: {cells[0]}
Top right cell: {cells[1]}
Bottom left cell: {cells[2]}
Bottom right cell: {cells[3]}"""


def draw(spec: dict, redo: bool, show: bool) -> str | None:
    name = spec["id"]
    folder = OUT / name
    drawn = len(list((ROOT / folder).glob("grid*")))
    if drawn and not redo:
        return None
    base = [spec["base"]] if spec.get("base") else []
    note = spec.get("note", "")
    if base:
        note += (" The third reference image is the chosen earlier design of this unit: keep it recognisably the same design "
                 "in all four cells and apply only the changes each cell asks for.")
    prompt = PROMPT.format(subject=spec["subject"], note=note, cells=spec["directions"])
    if show:
        print(f"--- {name}\n{prompt}")
        return None
    code = subprocess.run([sys.executable, str(SCRIPT), "--model", MODEL, "--prompt", prompt, "--count", "1", "--no-chain",
                           "--resolution", "4K", "--aspect-ratio", "16:9",
                           *(a for f in [*REFERENCES, *base] for a in ("--reference", str(f))),
                           "--output-dir", str(folder), "--prefix", f"grid{drawn + 1}"], cwd=ROOT).returncode
    return name if code else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("specs", type=Path)
    parser.add_argument("--only", nargs="+", metavar="ID")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--redo", action="store_true", help="draw a further grid for a unit that has one")
    parser.add_argument("--print-prompt", action="store_true")
    args = parser.parse_args()
    specs = json.loads(args.specs.read_text())
    bad = [s.get("id") for s in specs if len(s.get("directions", [])) != 4 or not s.get("subject")]
    if bad:
        parser.error(f"each unit needs a subject and four directions: {bad}")
    if args.only:
        specs = [s for s in specs if s["id"] in args.only]
    with ThreadPoolExecutor(args.jobs) as pool:
        failed = [f for f in pool.map(lambda s: draw(s, args.redo, args.print_prompt), specs) if f]
    if failed:
        print("failed:", " ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
