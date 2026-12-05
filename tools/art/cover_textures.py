#!/usr/bin/env python3
"""Build the improvement ground cover textures (src/Ariel.Godot/Improvements/<name>.png) from the generated sources.

Run: mise run art:cover-textures

The sources in tools/art/sources/improvements/<group>/ were generated with an OpenAI image model as top-down ground
textures (see src/Ariel.Godot/Improvements/README.md). A patchwork source ("fields", "mud") was made to tile by
repainting its seams with the model, so it is only shrunk. A source of rows ("vineyard", "plantation") is cut to a whole, even
number of rows, found from the brightness repeating down the image, so the rows meet themselves across the top and
bottom edge; then it is blended with a copy shifted half a tile (half the rows: the rows stay in step) to hide the
left and right edges. Each is scaled by its brightness gain and saturation, so the covers sit in the terrain's tone,
and written at SIZE with full alpha (the shader feathers the edges itself).

The trampled mud of a fort's yard ("mud") was made to tile the same way as the fields, and the rows and columns of the
repainted cross were then evened in brightness to its surroundings, so it too is only shrunk.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "tools/art/sources/improvements"
OUT = ROOT / "src/Ariel.Godot/Improvements"
SIZE = 1024
# name: (group, layout, brightness gain, saturation)
COVERS = {
    "fields": ("farming", "patchwork", 0.92, 0.9),
    "vineyard": ("farming", "rows", 0.9, 0.9),
    "plantation": ("farming", "rows", 0.82, 0.7),
    "mud": ("military", "patchwork", 0.95, 0.9),
}


def seamless(rgb: np.ndarray) -> np.ndarray:
    """Blend the image with itself shifted half a tile, the shifted copy weighted toward the borders."""
    h, w, _ = rgb.shape
    shifted = np.roll(rgb, (h // 2, w // 2), axis=(0, 1))
    y = np.abs(np.linspace(-1, 1, h))[:, None]
    x = np.abs(np.linspace(-1, 1, w))[None, :]
    border = np.clip((np.maximum(x, y) - 0.55) / 0.4, 0, 1)
    weight = (border * border * (3 - 2 * border))[..., None]
    return rgb * (1 - weight) + shifted * weight


def row_period(rgb: np.ndarray) -> float:
    """The spacing of the rows in pixels: the strongest repeat of the mean brightness of each pixel row."""
    profile = rgb.mean(axis=(1, 2))
    profile = profile - profile.mean()
    spectrum = np.abs(np.fft.rfft(profile))
    spectrum[:3] = 0
    k = int(np.argmax(spectrum))
    # Refine between neighbouring frequencies (parabolic peak).
    a, b, c = spectrum[k - 1], spectrum[k], spectrum[k + 1]
    k += 0.5 * (a - c) / (a - 2 * b + c)
    return len(profile) / k


def rows(rgb: np.ndarray) -> np.ndarray:
    h = rgb.shape[0]
    period = row_period(rgb)
    count = int(h // period) // 2 * 2
    height = int(round(count * period))
    crop = rgb[:height]
    return np.asarray(Image.fromarray(crop.astype(np.uint8)).resize((rgb.shape[1], rgb.shape[1]), Image.LANCZOS),
                      dtype=np.float32)


def build(name: str) -> Path:
    group, layout, gain, saturation = COVERS[name]
    rgb = np.asarray(Image.open(SOURCES / group / f"{name}.png").convert("RGB"), dtype=np.float32)
    if layout == "rows":
        rgb = seamless(rows(rgb))
    grey = rgb.mean(axis=2, keepdims=True)
    rgb = grey + (rgb - grey) * saturation
    image = Image.fromarray(np.clip(rgb * gain, 0, 255).astype(np.uint8)).resize((SIZE, SIZE), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    image.save(path, optimize=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=list(COVERS))
    args = parser.parse_args()
    for name in args.only or COVERS:
        print(build(name).relative_to(ROOT))


if __name__ == "__main__":
    main()
