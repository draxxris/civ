#!/usr/bin/env python3
"""Build the city wall surface textures (src/Ariel.Godot/Walls/<kind>.png) from the generated sources.

Run: mise run art:wall-textures

Each source in tools/art/sources/walls/ (rubble, ashlar, slate, wood, paving) is a square, nearly seamless texture made with an
image model (see src/Ariel.Godot/Walls/README.md). This tool makes it tile exactly, by blending in a copy shifted half
a tile so the source's own edges never show, applies the kind's brightness GAIN, shrinks it to SIZE and stores a height map in alpha: the luminance,
softened and stretched to the full range, so mortar joints and board gaps sit low. The wall_masonry shader lays the
colour in world space and lights the relief from the height.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/art/sources/walls"
OUT = ROOT / "src/Ariel.Godot/Walls"
KINDS = ["rubble", "ashlar", "slate", "wood", "paving"]
SIZE = 512
# Brightness gain per kind on top of the source: mid-grey rubble for Walls, lighter ashlar for High Walls.
GAIN = {"rubble": 1.12, "ashlar": 1.25}


def seamless(rgb: np.ndarray) -> np.ndarray:
    """Blend the image with itself shifted half a tile: the shifted copy tiles exactly at the borders and the
    original covers the shifted copy's seam in the middle."""
    h, w, _ = rgb.shape
    shifted = np.roll(rgb, (h // 2, w // 2), axis=(0, 1))
    y = np.abs(np.linspace(-1, 1, h))[:, None]
    x = np.abs(np.linspace(-1, 1, w))[None, :]
    border = np.clip((np.maximum(x, y) - 0.55) / 0.4, 0, 1)
    weight = (border * border * (3 - 2 * border))[..., None]
    return rgb * (1 - weight) + shifted * weight


def build(kind: str) -> Path:
    source = Image.open(SOURCES / f"{kind}.png").convert("RGB")
    rgb = seamless(np.asarray(source, dtype=np.float32))
    rgb = rgb * GAIN.get(kind, 1.0)
    image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((SIZE, SIZE), Image.LANCZOS)
    grey = image.convert("L").filter(ImageFilter.GaussianBlur(1.2))
    height = np.asarray(grey, dtype=np.float32)
    lo, hi = np.percentile(height, [3, 97])
    height = np.clip((height - lo) / max(hi - lo, 1), 0, 1)
    rgba = np.dstack([np.asarray(image), (height * 255).astype(np.uint8)])
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{kind}.png"
    Image.fromarray(rgba, "RGBA").save(path, optimize=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=KINDS)
    args = parser.parse_args()
    for kind in args.only or KINDS:
        print(build(kind).relative_to(ROOT))


if __name__ == "__main__":
    main()
