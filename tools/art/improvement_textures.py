#!/usr/bin/env python3
"""Build the improvement surface textures (src/Ariel.Godot/Improvements/<kind>.png) from the generated sources.

Run: mise run art:improvement-textures

Each source in tools/art/sources/improvements/textures/ (thatch, plaster, tile) is a square, nearly seamless texture
made with an image model (see src/Ariel.Godot/Improvements/README.md). Like the wall textures (wall_textures.py, whose
seamless blend this reuses) it is made to tile exactly, shrunk to SIZE and given a height map in alpha: the luminance,
softened and stretched to the full range, so thatch course edges and tile gaps sit low. The improvement shader
(shaders/improvement.gdshader) lays the colour in world space, tinted per face, and lights the relief from the height.
The stone, slate and timber of improvements are the wall textures themselves (src/Ariel.Godot/Walls).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from wall_textures import seamless

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/art/sources/improvements/textures"
OUT = ROOT / "src/Ariel.Godot/Improvements"
KINDS = ["thatch", "plaster", "tile"]
SIZE = 512


def build(kind: str) -> Path:
    source = Image.open(SOURCES / f"{kind}.png").convert("RGB")
    rgb = seamless(np.asarray(source, dtype=np.float32))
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
