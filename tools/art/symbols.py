#!/usr/bin/env python3
"""Rasterize the symbol icons (src/Ariel.Godot/Symbols/<key>.png) from their SVG sources.

Run: mise run art:symbols -- [--sheet FILE]

Each source in tools/art/sources/symbols/ is a hand-drawn SVG on a 64 x 64 viewBox with a transparent background (see
src/Ariel.Godot/Symbols/README.md). Its file name is the key the UI asks for ("food", "happy"). This tool renders
every one of them with CairoSVG to a 64 x 64 RGBA PNG of the same name. CairoSVG draws no SVG filters, so the sources
use plain shapes, gradients and clip paths only.

--sheet FILE also writes a proof sheet, which is not committed: every icon at 64, 18 and 14 pixels on the UI's panel
and button colours, each beside a 13 pixel sample text, then all of them in one line. The small sizes are scaled from
the written PNG, as the game scales them, not drawn again from the SVG. FILE with "-zoom" before its extension is the
14 and 18 pixel lines enlarged without smoothing, to judge single pixels.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/art/sources/symbols"
OUT = ROOT / "src/Ariel.Godot/Symbols"
FONT = ROOT / "src/Ariel.Godot/Fonts/NotoSerif-VariableFont.ttf"
SIZE = 64
# The proof sheet: the UI's panel and button colours, its text colour and size, and the inline sizes to judge.
BACKGROUNDS = [(0x1B, 0x20, 0x29), (0x24, 0x38, 0x48)]
TEXT = (0xE6, 0xE2, 0xD6)
TEXT_SIZE = 13
SMALL = [18, 14]
ZOOM = 6


def rasterize(source: Path) -> Image.Image:
    png = cairosvg.svg2png(url=str(source), output_width=SIZE, output_height=SIZE)
    image = Image.open(io.BytesIO(png)).convert("RGBA")
    if image.size != (SIZE, SIZE):
        raise SystemExit(f"{source.name}: rendered {image.size}, expected a square {SIZE} viewBox")
    return image


def scaled(image: Image.Image, size: int) -> Image.Image:
    return image if size == image.width else image.resize((size, size), Image.BILINEAR)


def line(icons: dict[str, Image.Image], size: int, background: tuple[int, int, int], font) -> Image.Image:
    """All icons at one size in a single text line: "+2" and an icon, again and again."""
    step = 52
    strip = Image.new("RGBA", (10 + step * len(icons), size + 10), background + (255,))
    draw = ImageDraw.Draw(strip)
    for index, image in enumerate(icons.values()):
        x = 8 + index * step
        draw.text((x, strip.height // 2), "+2", font=font, fill=TEXT, anchor="lm")
        strip.alpha_composite(scaled(image, size), (x + 18, 5))
    return strip


def sheet(icons: dict[str, Image.Image], path: Path) -> None:
    font = ImageFont.truetype(str(FONT), TEXT_SIZE)
    row, cell = SIZE + 8, 170
    block = 10 + cell * (1 + len(SMALL))
    lines = [line(icons, size, background, font) for background in BACKGROUNDS for size in SMALL]
    width = max(block * len(BACKGROUNDS), max(strip.width for strip in lines))
    height = row * len(icons) + sum(strip.height for strip in lines)
    page = Image.new("RGBA", (width, height), BACKGROUNDS[0] + (255,))
    draw = ImageDraw.Draw(page)
    for column, background in enumerate(BACKGROUNDS):
        left = column * block
        draw.rectangle([left, 0, left + block - 1, row * len(icons) - 1], fill=background)
        for index, (key, image) in enumerate(icons.items()):
            y = index * row + row // 2
            for slot, size in enumerate([SIZE, *SMALL]):
                x = left + 10 + slot * cell
                page.alpha_composite(scaled(image, size), (x, y - size // 2))
                draw.text((x + size + 4, y), f"+2 {key}", font=font, fill=TEXT, anchor="lm")
    y = row * len(icons)
    for strip in lines:
        page.alpha_composite(strip, (0, y))
        y += strip.height
    path.parent.mkdir(parents=True, exist_ok=True)
    page.convert("RGB").save(path)
    zoom = Image.new("RGB", (max(strip.width for strip in lines), sum(strip.height for strip in lines)))
    y = 0
    for strip in lines:
        zoom.paste(strip.convert("RGB"), (0, y))
        y += strip.height
    zoom = zoom.resize((zoom.width * ZOOM, zoom.height * ZOOM), Image.NEAREST)
    zoom_path = path.with_name(f"{path.stem}-zoom{path.suffix}")
    zoom.save(zoom_path)
    print(f"wrote {path} and {zoom_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sheet", type=Path, help="also write a proof sheet to this file")
    args = parser.parse_args()
    sources = sorted(SOURCES.glob("*.svg"))
    if not sources:
        raise SystemExit(f"no SVG sources in {SOURCES}")
    OUT.mkdir(parents=True, exist_ok=True)
    icons = {}
    for source in sources:
        icons[source.stem] = rasterize(source)
        icons[source.stem].save(OUT / f"{source.stem}.png", optimize=True)
    print(f"wrote {len(icons)} symbols to {OUT.relative_to(ROOT)}: {', '.join(icons)}")
    if args.sheet:
        sheet(icons, args.sheet)


if __name__ == "__main__":
    main()
