"""Has an image model redraw one resource model, from a render of it on grey, and keeps what it draws.

mise run art:resource-concepts -- NAME --subject TEXT --direction TEXT [--direction TEXT ...] [--weak TEXT] [--note TEXT]
mise run art:resource-concepts -- NAME --subject TEXT --revise FILE --direction TEXT

The second form changes a concept already drawn (a file of the resource's folder) instead of starting from the model.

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
The reference image shows one 3D model from a strategy game: {subject}, a resource that stands on a map tile. The left \
half shows it close up, the right half shows the same model at the size the player normally sees it, from the same high \
camera angle (50 degrees down). {weak}

Redesign the model so it looks much better and is recognised at once as {subject}, even at the small size on the right. \
Keep exactly the same presentation: one image split into two halves, left close up, right the same new design small, the \
same camera angle, the same plain neutral grey background, soft shadow falling to the lower right, no text, no labels, \
no border.

Style: a stylised, hand-crafted 3D game asset with bold simple shapes, clean silhouettes and clear natural colours, \
simple enough to build as a low-poly mesh; not photorealistic and without tiny detail. Leaves are few, broad and solid, \
in a rich mid to deep green, never lime. Show only the resource as found in the wild: no pots, baskets, stakes, fences, \
tools, soil beds or people. {note}

Direction for this version: {direction}"""
REVISION = """\
The reference image is a concept for a 3D model in a strategy game: {subject}, close up on the left half and at the size \
the player normally sees it on the right half. Draw the same concept again with the same style, plant design, colours, \
camera angle, two-half layout, plain grey background and shadow, and no text. Both halves show the same new design. \
{note} Change only this: {direction}"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--subject", required=True, help="what the model shows, such as 'a wild coffee shrub'")
    parser.add_argument("--direction", action="append", required=True, help="one per concept")
    parser.add_argument("--weak", default="It is hard to recognise at the small size.", help="what is wrong with it now")
    parser.add_argument("--note", default="", help="anything else every concept must follow")
    parser.add_argument("--revise", metavar="FILE", help="a concept of this resource to change, such as option3-....jpg")
    args = parser.parse_args()
    out = ROOT / "docs/resource-concepts" / args.name
    out.mkdir(parents=True, exist_ok=True)
    before = out / "before.png"
    reference = out / args.revise if args.revise else before
    if args.revise and not reference.exists():
        parser.error(f"no concept {reference}")
    if not before.exists():
        subprocess.run(["mise", "run", "art:resource-sheet", "--", args.name, str(before)], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
    first = len(list(out.glob("option*"))) + 1

    def draw(k: int) -> int:
        prompt = (REVISION if args.revise else PROMPT).format(subject=args.subject, weak=args.weak, note=args.note, direction=args.direction[k])
        return subprocess.run([sys.executable, str(SCRIPT), "--model", MODEL, "--prompt", prompt, "--count", "1",
                               "--no-chain", "--resolution", "2K", "--aspect-ratio", "16:9",
                               "--reference", str(reference.relative_to(ROOT)),
                               "--output-dir", str(out.relative_to(ROOT)), "--prefix", f"option{first + k}"],
                              cwd=ROOT).returncode

    with ThreadPoolExecutor(3) as pool:
        return max(pool.map(draw, range(len(args.direction))))


if __name__ == "__main__":
    sys.exit(main())
