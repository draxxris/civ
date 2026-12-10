"""Procedural tree textures: toon ramps, alpha-cut frond atlases and tileable bark, painted with numpy and Pillow
from fixed seeds, so every run writes the same bytes (the renderer shares a texture between models only when its pixels
match).

The foliage is drawn for the strategy map's distance, in a few flat tones: a crown's solids sample a ramp of hard
bands (ramp), and fronds are solid serrated shapes, one tone per atlas tile (mesh.Atlas). Nothing is fine enough to
speckle or shimmer once minified. The client draws these colours as they are (their materials say so, see
tree_models.py) rather than grading them as it does the pack props. Barks wrap once around a branch (u) and repeat along
it (v); they tile in both directions because their noise is filtered white noise on a torus.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw

SUPERSAMPLE = 4


def _rgb(hex_colour: int):
    return (hex_colour >> 16 & 255, hex_colour >> 8 & 255, hex_colour & 255)


def _shade(colour, factor: float):
    return tuple(max(0, min(255, round(c * factor))) for c in colour)


def _finish(canvas: Image.Image, size) -> Image.Image:
    """Downsample a supersampled canvas and cut its alpha hard at one half, the material's cutoff, so the stored
    colour under every kept pixel is the painted colour, not a blend with the transparent background."""
    small = canvas.resize(size, Image.Resampling.LANCZOS)
    data = np.asarray(small).copy()
    data[..., 3] = np.where(data[..., 3] >= 128, 255, 0)
    # Bleed colour into cut pixels so mipmaps do not darken the leaves' edges.
    rgb = data[..., :3].astype(float)
    mask = data[..., 3] > 0
    if mask.any():
        mean = rgb[mask].mean(axis=0)
        rgb[~mask] = mean
    data[..., :3] = rgb.astype(np.uint8)
    return Image.fromarray(data, "RGBA")


def ramp(tones: list[int], width: int = 64) -> Image.Image:
    """A toon ramp: the tones side by side, darkest at the left, in equal hard bands. A crown vertex samples it at its
    light (mesh.tone_uv), so shading steps between a few flat colours instead of shading smoothly."""
    data = np.zeros((4, width, 4), np.uint8)
    for x in range(width):
        data[:, x, :3] = _rgb(tones[min(len(tones) - 1, x * len(tones) // width)])
    data[..., 3] = 255
    return Image.fromarray(data, "RGBA")


def frond_atlas(tiles: list[int], seed: int, *, size: int = 256, leaflets: int = 7,
                droop: float = 0.55) -> Image.Image:
    """Palm frond tiles side by side, one flat tone each, from the frond's foot at the top of the tile (v = 0) to its
    tip at the bottom: a solid feather, widest a third of the way out, whose edges are cut into a few broad leaflet
    points swept toward the tip. Solid, so a frond reads as one shape from afar rather than as thin strokes that
    alias."""
    columns = len(tiles)
    tile_w, tile_h = size // columns * SUPERSAMPLE, size * SUPERSAMPLE
    canvas = Image.new("RGBA", (tile_w * columns, tile_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rng = random.Random(seed)
    for index, tone in enumerate(tiles):
        ox = index * tile_w

        def to_px(u, v, ox=ox):
            return ox + u * tile_w, v * tile_h

        colour = (*_rgb(tone), 255)
        for side in (-1, 1):
            # Alternate rib points and leaflet tips down one side; the polygon closes along the rib.
            outline = [(0.5, 0.0)]
            for k in range(leaflets):
                t0 = 0.03 + 0.94 * k / leaflets
                t1 = 0.03 + 0.94 * (k + 1) / leaflets
                reach = 0.47 * math.sin(math.pi * min(1.0, (t0 + t1) / 2 * 1.15)) ** 0.6
                notch = 0.5 + side * reach * 0.45
                tip = 0.5 + side * reach * rng.uniform(0.9, 1.0)
                outline += [(notch, t0), (tip, t1 + reach * droop * 0.35)]
            outline.append((0.5, 1.0))
            draw.polygon([to_px(u, v) for u, v in outline], fill=colour)
    return _finish(canvas, (size, size))


def _periodic_noise(shape, scale_x: float, scale_y: float, rng: np.random.Generator) -> np.ndarray:
    """White noise low-passed in Fourier space: periodic in both directions, with feature sizes near scale_x by
    scale_y pixels. Normalised to 0..1."""
    h, w = shape
    noise = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None] * scale_y
    fx = np.fft.fftfreq(w)[None, :] * scale_x
    filtered = np.real(np.fft.ifft2(np.fft.fft2(noise) * np.exp(-(fx ** 2 + fy ** 2) * 4)))
    return (filtered - filtered.min()) / (np.ptp(filtered) or 1.0)


def bark(kind: str, seed: int, size: int = 128) -> Image.Image:
    """A tileable bark: "furrowed" (oak, rainforest), "plated" (conifers), "palm" (leaf scars in rings)
    or "weathered" (dead wood)."""
    rng = np.random.default_rng(seed)
    shape = (size, size)
    fine = _periodic_noise(shape, 6, 2, rng)
    coarse = _periodic_noise(shape, 24, 6, rng)
    if kind == "palm":
        y = np.arange(size)[:, None] / size
        rings = 0.5 + 0.5 * np.cos(y * math.tau * 8)
        value = 0.55 + 0.3 * rings ** 3 + 0.15 * fine
        img = np.array(_rgb(0x8A7356), float) * value[..., None]
    elif kind == "plated":
        cracks = np.abs(_periodic_noise(shape, 3, 8, rng) - 0.5) < 0.04
        value = 0.7 + 0.3 * coarse * fine
        img = np.array(_rgb(0x7A4E36), float) * value[..., None]
        img[cracks] *= 0.45
    elif kind == "weathered":
        value = 0.6 + 0.4 * fine * (0.6 + 0.4 * coarse)
        img = np.array(_rgb(0x8C8379), float) * value[..., None]
    else:
        # Soft, painted furrows: a warm brown with gentle streaks, not photographic bark.
        furrows = _periodic_noise(shape, 2.5, 14, rng)
        value = 0.72 + 0.28 * (0.7 * furrows + 0.3 * fine)
        img = np.array(_rgb(0x7A5235), float) * value[..., None]
    img = np.clip(img, 0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGB").convert("RGBA")
