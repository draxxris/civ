#!/usr/bin/env python3
"""Build the crack atlas (src/Ariel.Godot/Weathering/cracks.png) the city ground lays over its paved grounds.

Run: mise run art:crack-textures

The sources in tools/art/sources/cracks/ are crack decals on a transparent background, one crack per square image,
made with an image model (see src/Ariel.Godot/Weathering/README.md). Where a crack meets the image's border it meets
a slab's joint in the game. This tool shrinks each into one cell of a COLS x ROWS sheet, inside a clear GUTTER so the
mipmaps never bleed one cell into the next. The shaders pick a cell per slab and turn or mirror it
(weathering.gdshaderinc, crack_cell), so a crack stops at the slab's joints as real ones do.

Channels, each 0..1:
- red: the crack's cover (the decal's alpha);
- green: the shade inside it times the cover (premultiplied, so it averages correctly down the mipmaps): dark in the
  gap, lighter where chipped aggregate shows;
- blue: grime, a soft band round the crack where dirt collects, blurred within its own cell.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/art/sources/cracks"
OUT = ROOT / "src/Ariel.Godot/Weathering/cracks.png"
# The cells in sheet order; the shader's CRACK_COLS and CRACK_ROWS match the sheet.
NAMES = ["through", "diagonal", "corner", "dying", "fork", "struck", "hairlines", "craze", "ell", "spall", "fine",
         "vertical"]
COLS, ROWS = 4, 3
CELL = 256
GUTTER = 6


def shrink(channel: np.ndarray) -> np.ndarray:
    """A full-size source channel box-filtered into a cell's inside, the gutter left clear."""
    inner = CELL - 2 * GUTTER
    image = Image.fromarray(channel.astype(np.float32), "F").resize((inner, inner), Image.BOX)
    out = np.zeros((CELL, CELL), dtype=np.float32)
    out[GUTTER:-GUTTER, GUTTER:-GUTTER] = np.asarray(image)
    return out


def cell(name: str) -> np.ndarray:
    rgba = np.asarray(Image.open(SOURCES / f"{name}.png").convert("RGBA"), dtype=np.float32) / 255.0
    alpha = rgba[..., 3]
    shade = rgba[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    cover = shrink(alpha)
    shaded = shrink(alpha * shade)
    # Grime: the cover spread and blurred, normalised so the band reads round thin cracks as well as wide ones.
    spread = Image.fromarray((cover * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    grime = np.asarray(spread.filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255.0
    grime = np.clip(grime / max(np.percentile(grime[grime > 0.01], 90), 1e-3), 0, 1)
    inside = np.zeros_like(grime)
    inside[GUTTER // 2:-(GUTTER // 2), GUTTER // 2:-(GUTTER // 2)] = 1
    return np.dstack([cover, shaded, grime * inside])


def build() -> Path:
    sheet = np.zeros((ROWS * CELL, COLS * CELL, 3), dtype=np.float32)
    for index, name in enumerate(NAMES):
        row, col = divmod(index, COLS)
        sheet[row * CELL:(row + 1) * CELL, col * CELL:(col + 1) * CELL] = cell(name)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(sheet, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(OUT, optimize=True)
    return OUT


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    assert len(NAMES) == COLS * ROWS
    print(build().relative_to(ROOT))


if __name__ == "__main__":
    main()
