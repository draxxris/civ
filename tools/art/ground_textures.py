#!/usr/bin/env python3
"""Build the city ground textures (src/Ariel.Godot/Ground/<name>.png) from the generated sources.

Run: mise run art:ground-textures

Each source in tools/art/sources/ground/ (asphalt) is a square, nearly seamless top-down texture made with an image
model (see src/Ariel.Godot/Ground/README.md). This tool makes it tile exactly (wall_textures.seamless), scales it so
its mean brightness is the ground's albedo (MEAN, in sRGB bytes), and shrinks it to SIZE. The city_ground shader draws
it as it is, so the texture alone sets the ground's colour.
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
NAMES = ["asphalt"]
SIZE = 512
# The mean brightness of each texture in sRGB bytes: worn street asphalt, a little lighter than fresh.
MEAN = {"asphalt": 96.0}


def build(name: str) -> Path:
    rgb = seamless(np.asarray(Image.open(SOURCES / f"{name}.png").convert("RGB"), dtype=np.float32))
    rgb *= MEAN[name] / rgb.mean()
    image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((SIZE, SIZE), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    image.save(path, optimize=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=NAMES)
    args = parser.parse_args()
    for name in args.only or NAMES:
        print(build(name).relative_to(ROOT))


if __name__ == "__main__":
    main()
