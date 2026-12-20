"""Render the painted symbol icons with tools/art/symbol_models.py in Blender, then finish each render as a symbol
icon: trim it to its square, pad it a little and scale it to the 64 pixel icon (the renders carry their own dark
outline). With --sheet, also write a proof sheet of each icon at 64, 40 (the map) and 18 and 14 pixels (inline text)
on the UI's slate.

Run: mise run art:symbols-painted -- [--only KEY ...]
"""
import argparse
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageFilter

SIZE = 64
MODELS = Path(__file__).resolve().parent / "symbol_models.py"


def finish(raw: Image.Image) -> Image.Image:
    raw = raw.convert("RGBA")
    box = raw.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    raw = raw.crop(box)
    side = max(raw.size)
    pad = side // 24
    square = Image.new("RGBA", (side + 2 * pad, side + 2 * pad))
    square.alpha_composite(raw, ((square.width - raw.width) // 2, (square.height - raw.height) // 2))
    icon = square.resize((SIZE, SIZE), Image.LANCZOS)
    return icon.filter(ImageFilter.UnsharpMask(radius=0.8, percent=60, threshold=2))


def sheet(keys, out: Path, finished: Path):
    sizes = [64, 40, 18, 14]
    cell = 76
    width = 20 + len(keys) * len(sizes) * cell
    img = Image.new("RGBA", (width, 20 + cell), (36, 40, 48, 255))
    for k, key in enumerate(keys):
        src = Image.open(finished / f"{key}.png").convert("RGBA")
        for s, size in enumerate(sizes):
            icon = src.resize((size, size), Image.LANCZOS)
            x = 10 + (k * len(sizes) + s) * cell + (cell - size) // 2
            y = 10 + (cell - size) // 2
            img.alpha_composite(icon, (x, y))
    img.save(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True, help="where Blender writes its renders; emptied first")
    parser.add_argument("--out", required=True)
    parser.add_argument("--sheet")
    parser.add_argument("--only", nargs="*", help="render and write only these keys")
    a = parser.parse_args()
    raw_dir, out = Path(a.raw), Path(a.out)
    # An empty folder first, so only what this run renders is finished.
    shutil.rmtree(raw_dir, ignore_errors=True)
    subprocess.run(["blender", "-b", "--factory-startup", "-P", str(MODELS), "--", "--out", str(raw_dir),
                    *(["--only", *a.only] if a.only else [])], check=True)
    out.mkdir(parents=True, exist_ok=True)
    keys = []
    for raw in sorted(raw_dir.glob("*.png")):
        finish(Image.open(raw)).save(out / raw.name)
        keys.append(raw.stem)
        print(f"wrote {out / raw.name}")
    if a.sheet:
        sheet(keys, Path(a.sheet), out)
        print(f"wrote {a.sheet}")


if __name__ == "__main__":
    main()
