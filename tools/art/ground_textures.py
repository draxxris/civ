#!/usr/bin/env python3
"""Build the ground textures (src/Ariel.Godot/Ground/<name>.png) from the generated sources.

Run: mise run art:ground-textures

Each source in tools/art/sources/ground/ (asphalt, gravel, needles, leaves, fronds) is a square, nearly seamless top-down texture made with an
image model (see src/Ariel.Godot/Ground/README.md). This tool makes it tile exactly (wall_textures.seamless), scales it
so its mean brightness is MEAN (in sRGB bytes), and shrinks it to SIZE. The city_ground shader draws the asphalt as it
is, so the texture alone sets the street's colour. The road shader tints the gravel (a railroad's ballast) by its own
colours and divides it by the texture's linear mean, which this tool prints: keep GRAVEL_MEAN in
src/Ariel.Godot/shaders/road.gdshader equal to it. The terrain draws the needles, leaves and fronds as they are, as
the leaf litter under conifers, broadleaf trees and palms (shaders/litter.gdshaderinc).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from wall_textures import seamless

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/art/sources/ground"
OUT = ROOT / "src/Ariel.Godot/Ground"
NAMES = ["asphalt", "gravel", "needles", "leaves", "fronds"]
SIZE = 512
# The mean brightness of each texture in sRGB bytes: worn street asphalt, a little lighter than fresh, pale crushed
# stone, and the shaded litter of a forest floor, dark beside the sunlit grass around it; the palms' dark green and
# brown leaves darkest.
MEAN = {"asphalt": 96.0, "gravel": 150.0, "needles": 92.0, "leaves": 84.0, "fronds": 56.0}
# How much of each texture's colour to keep about its grey: the image model paints dead pine needles a bright orange
# that would glow under the trees, where shed needles are a dull, weathered brown.
SATURATION = {"needles": 0.5}


def build(name: str) -> Path:
    rgb = seamless(np.asarray(Image.open(SOURCES / f"{name}.png").convert("RGB"), dtype=np.float32))
    grey = rgb.mean(axis=2, keepdims=True)
    rgb = grey + (rgb - grey) * SATURATION.get(name, 1.0)
    rgb *= MEAN[name] / rgb.mean()
    image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((SIZE, SIZE), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    image.save(path, optimize=True)
    srgb = np.asarray(image, dtype=np.float64) / 255.0
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4).mean(axis=(0, 1))
    print(f"{name}: linear mean ({linear[0]:.4f}, {linear[1]:.4f}, {linear[2]:.4f})")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=NAMES)
    args = parser.parse_args()
    for name in args.only or NAMES:
        print(build(name).relative_to(ROOT))


if __name__ == "__main__":
    main()
