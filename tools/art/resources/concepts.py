"""Has an image model redraw one resource or improvement model, from a render of it on grey, and keeps what it draws.

mise run art:resource-concepts -- NAME --subject TEXT --direction TEXT [--direction TEXT ...] [--weak TEXT] [--note TEXT]
mise run art:resource-concepts -- NAME --subject TEXT --revise FILE --direction TEXT

mise run art:resource-concepts -- NAME --subject TEXT --grid --direction TEXT (four times) [--style NAME ...]
mise run art:resource-concepts -- NAME --subject TEXT --grid --no-reference --direction TEXT (four times) [--print-prompt]

The second form changes a concept already drawn (a file of the resource's folder) instead of starting from the model. The
third draws four designs in one image, a 2x2 grid with a direction for each cell, which costs far less than four images;
--style shows it finished models of other resources to match.

--no-reference (only with --grid) draws a grid for an animal resource from words alone: no sheet, no before.png and no
reference images are made or sent, and the prompt describes the layout itself and uses the animal rules (--subject is
the animals, such as 'a small herd of cattle'). --print-prompt shows the prompt and draws nothing.

--works crops (the default) is for improvements that grow rows of plants; --works ground is for workings or an enclosure
that grow nothing (mines, quarry, pasture, camp); --works water is for boats and platforms at sea; --works buildings is
for settlements, workshops and mills.

Everything goes to docs/resource-concepts/NAME: the images cost money and cannot be drawn again the same way, so nothing
is overwritten. The drawing itself is done by the OpenRouter image script (OPENROUTER_IMAGES, by default the one of the
developer's image generator skill), which needs OPENROUTER_API_KEY.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(os.environ.get("OPENROUTER_IMAGES",
                             Path.home() / ".claude/skills/openrouter-image-generator/scripts/openrouter_images.py"))
MODEL = "google/gemini-nano-banana-3"
PROMPT = """\
The reference image shows one 3D model from a strategy game: {subject}, {kind} on a map tile. The left \
half shows it close up, the right half shows the same model at the size the player normally sees it, from the same high \
camera angle (50 degrees down). {weak}

Redesign the model so it looks much better and is recognised at once as {subject}, even at the small size on the right. \
Keep exactly the same presentation: one image split into two halves, left close up, right the same new design small, the \
same camera angle, the same plain neutral grey background, soft shadow falling to the lower right, no text, no labels, \
no border.

Style: a stylised, hand-crafted 3D game asset with bold simple shapes, clean silhouettes and clear natural colours, \
simple enough to build as a low-poly mesh; not photorealistic and without tiny detail. {rules} {note}

Direction for this version: {direction}"""
REVISION = """\
The reference image is a concept for a 3D model in a strategy game: {subject}, close up on the left half and at the size \
the player normally sees it on the right half. Draw the same concept again with the same style, plant design, colours, \
camera angle, two-half layout, plain grey background and shadow, and no text. Both halves show the same new design. \
{note} Change only this: {direction}"""

GRID = """\
The first reference image shows one 3D model from a strategy game: {subject}, {kind} on a map tile. Its \
left half shows it close up, its right half the same model at the size the player normally sees it, from the same high \
camera angle (50 degrees down). {weak} {style}

Draw one image divided into a 2x2 grid of four equal cells, separated by thin straight white lines. Each cell is a \
different redesign of the model, clearly unlike the other three, that is recognised at once as {subject}, even when small. \
Every cell has the layout of the first reference: the design close up in its left half and the very same design small in \
its right half, wholly inside the cell, the same camera angle, the same plain neutral grey background, soft shadow \
falling to the lower right. No text, numbers or labels.

Style: a stylised, hand-crafted 3D game asset with bold simple shapes, clean silhouettes and clear natural colours, \
simple enough to build as a low-poly mesh; not photorealistic and without tiny detail. {rules} {note}

Top left cell: {cells[0]}
Top right cell: {cells[1]}
Bottom left cell: {cells[2]}
Bottom right cell: {cells[3]}"""
ANIMAL_GRID = """\
Draw one image divided into a 2x2 grid of four equal cells, separated by thin straight white lines. It is concept art for \
a 3D model on a strategy game map: {subject}. Each cell is a clearly different design of the same animal resource, \
unlike the other three, that is recognised at once as {subject}, even when small. Every cell has the same layout: the \
design close up in its left half and the very same design small in its right half, at the size the player normally sees \
it, wholly inside the cell, from a high camera angle (50 degrees down), on a plain neutral grey background, with a soft \
shadow falling to the lower right. No text, numbers or labels.

Style: a stylised, hand-crafted 3D game asset with bold simple shapes, clean silhouettes, clear natural muted colours \
with some tone variation, softly bevelled and rounded forms and no large single-colour surfaces; simple enough to build \
by hand as a low-poly mesh of roughly 8,000 to 12,000 triangles for the whole group. Not photorealistic, and not a cute \
cartoon with oversized eyes. {rules} {note}

Top left cell: {cells[0]}
Top right cell: {cells[1]}
Bottom left cell: {cells[2]}
Bottom right cell: {cells[3]}"""
ANIMAL_RULES = """Anatomy is correct: the right number of legs, the right joints and the right proportions. No busy fur \
texture and no fine hair, only broad shapes and soft colour patches. Each cell shows a small wild or free-standing group \
of about three animals (two or three for elephants) in varied poses, spaced so that none hides another and every leg \
stays readable. Show only the animals: no fences, troughs, barns, saddles, people, bones, hides or piles of tusks. They \
stand directly on the ground with no base, slab, plinth or disc of ground under them, in poses that work on a slope as \
well as on flat ground."""
KIND, WORKED_KIND = "a resource that stands", "an improvement that workers have built"
RULES = """Leaves are few, broad and solid, in a rich mid to deep green, never lime. Show only the resource as found in the \
wild: no pots, baskets, stakes, fences, tools, soil beds or people."""
WORKED_RULES = """Leaves are solid, in a rich mid to deep green, never lime. The rows of crops are the subject and fill most of \
the plot: real modelled plants, few and large enough to be told apart when small, in clear straight rows with bare earth \
between them. Buildings are few, small and stand together at the back edge, clear of the rows, so they hide no crop. The \
plot lies directly on the ground with a soft, irregular edge: no raised base, slab, plinth or frame under it, no people and \
no animals."""
WORKED_STYLE = """The other reference images show finished models of the crop in the same layout: the rows grow the same plant, \
much smaller, in the same shapes, colours and finish."""
GROUND_RULES = """The workings or enclosure are the subject: a few big, bold, simple shapes, readable at the small size. \
They are built directly on the ground with a soft, irregular edge: no raised base, slab, plinth or frame under them; dug \
earth and rock blend into the grass. The design must work on flat ground and on a slope, so nothing needs one big level \
platform. Leave a clear open spot beside the workings, because the game places the tile's own resource model there. No \
people and no animals, the game draws animals itself."""
WATER_RULES = """The vessels or the platform are the subject: a few big, bold, simple shapes, readable at the small size. \
They float on or stand in open sea, so draw no earth, no shore, no dock and no solid block, island or slab of water \
under them; the plain grey background stands for the sea, with at most a small soft wake or ripple at the waterline. \
Boats are large and each one is complete on its own: none overlaps or hides another. Leave a clear open spot beside \
the subject, because the game places the tile's own sea resource model there. No people and no animals, the game draws \
animals itself."""
BUILDING_RULES = """The buildings are the subject: a few big, bold, simple shapes with strong roof shapes and colours, \
readable from above at the small size. They stand close together as one group with a clear outline, each directly on the \
ground with a soft, irregular edge of worn earth: no raised base, slab, plinth, paved platform or frame under the group. \
Every building stands on its own small footing, so the group works on a slope as well as on flat ground. No people and no \
animals."""
GROUND_STYLE = """The other reference images show finished models of resources in the same layout: match their finish, \
colours and level of simplification, but not their shapes."""
STYLE = """The other reference images show finished models of other resources in the same layout: match their style, leaf \
shapes, colours and finish, but not their plants."""
# --works: the rules for each kind of improvement, and how it uses the --style sheets.
WORKS = {"crops": (WORKED_RULES, WORKED_STYLE), "ground": (GROUND_RULES, GROUND_STYLE),
         "water": (WATER_RULES, GROUND_STYLE), "buildings": (BUILDING_RULES, GROUND_STYLE)}
SHEETS = Path("/var/tmp/ariel/resource-sheets")


def sheet(name: str, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["mise", "run", "art:resource-sheet", "--", name, str(out)], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--subject", required=True, help="what the model shows, such as 'a wild coffee shrub'")
    parser.add_argument("--direction", action="append", required=True, help="one per concept")
    parser.add_argument("--weak", default="It is hard to recognise at the small size.", help="what is wrong with it now")
    parser.add_argument("--note", default="", help="anything else every concept must follow")
    parser.add_argument("--revise", metavar="FILE", help="a concept of this resource to change, such as option3-....jpg")
    parser.add_argument("--grid", action="store_true", help="draw four directions as one 2x2 grid")
    parser.add_argument("--no-reference", action="store_true",
                        help="with --grid: animals drawn from words alone, with no sheet, before.png or reference images")
    parser.add_argument("--print-prompt", action="store_true", help="show the prompt and draw nothing")
    parser.add_argument("--style", action="append", default=[], metavar="NAME", help="with --grid: a finished resource to match")
    parser.add_argument("--works", choices=tuple(WORKS), default="crops",
                        help="improvements only: crops (rows of plants, the default), ground (workings or an enclosure, nothing grown), water (boats or a platform at sea) or buildings (settlements, workshops, mills)")
    parser.add_argument("--resolution", help="1K, 2K, 4K or 8K (default 2K, or 4K for a grid)")
    args = parser.parse_args()
    if args.grid and (len(args.direction) != 4 or args.revise):
        parser.error("--grid takes four directions and no --revise")
    if args.style and not args.grid:
        parser.error("--style needs --grid")
    if args.no_reference and (not args.grid or args.style):
        parser.error("--no-reference needs --grid and takes no --style")
    out = ROOT / "docs/resource-concepts" / args.name
    out.mkdir(parents=True, exist_ok=True)
    before = out / "before.png"
    reference = out / args.revise if args.revise else before
    if args.revise and not reference.exists():
        parser.error(f"no concept {reference}")
    if not args.no_reference and not before.exists():
        sheet(args.name, before)
    kind = "grid" if args.grid else "option"
    first = len(list(out.glob(f"{kind}*"))) + 1
    references = [] if args.no_reference else [str(reference.relative_to(ROOT))] + [str(sheet(n, SHEETS / f"{n}.png")) for n in args.style]
    resolution = args.resolution or ("4K" if args.grid else "2K")

    worked = args.name.startswith("improvement_")
    kind_text = WORKED_KIND if worked else KIND
    rules, style = WORKS[args.works] if worked else (RULES, STYLE)

    def draw(k: int) -> int:
        if args.no_reference:
            prompt = ANIMAL_GRID.format(subject=args.subject, note=args.note, cells=args.direction, rules=ANIMAL_RULES)
        elif args.grid:
            prompt = GRID.format(subject=args.subject, weak=args.weak, note=args.note, cells=args.direction, kind=kind_text,
                                 rules=rules, style=style if args.style else "")
        else:
            prompt = (REVISION if args.revise else PROMPT).format(subject=args.subject, weak=args.weak, note=args.note,
                                                                 kind=kind_text, rules=rules, direction=args.direction[k])
        if args.print_prompt:
            print(prompt)
            return 0
        return subprocess.run([sys.executable, str(SCRIPT), "--model", MODEL, "--prompt", prompt, "--count", "1",
                               "--no-chain", "--resolution", resolution, "--aspect-ratio", "16:9",
                               *(a for f in references for a in ("--reference", f)),
                               "--output-dir", str(out.relative_to(ROOT)), "--prefix", f"{kind}{first + k}"],
                              cwd=ROOT).returncode

    with ThreadPoolExecutor(3) as pool:
        return max(pool.map(draw, range(1 if args.grid else len(args.direction))))


if __name__ == "__main__":
    sys.exit(main())
