"""Painted, tileable surface textures for the resource models, one per kind of stone: each stone has its own grain
(veined marble, speckled granite, spotted potato skin), not one shared noise. Colours are sRGB; the
model's baked shade darkens them in its creases, so the textures carry grain and staining only, no lighting."""
from __future__ import annotations

from functools import cache

import numpy as np
from PIL import Image

from .noise import blurred, periodic
from .veining import draw, grow

SIZE = 256


def _rgb(hex_colour: int) -> np.ndarray:
    return np.array([(hex_colour >> 16) & 255, (hex_colour >> 8) & 255, hex_colour & 255], float)


def _image(pixels: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGB")


def _mix(a: np.ndarray, b: np.ndarray, t: np.ndarray) -> np.ndarray:
    return a * (1 - t[..., None]) + b * t[..., None]


def _cracks(seed: int, scale: float, width: float) -> np.ndarray:
    """Thin dark lines where a smooth noise crosses its middle: 1 on a crack, 0 elsewhere."""
    n = periodic((SIZE, SIZE), scale, seed)
    return np.clip(1 - np.abs(n - 0.5) / width, 0, 1) ** 2


def _grain(seed: int, amount: float = 0.24, scale: float = 1.5) -> np.ndarray:
    return (1 - amount / 2 + amount * periodic((SIZE, SIZE), scale, seed))[..., None]


@cache
def marble() -> Image.Image:
    """White marble in the manner of Carrara's: clouded white and pale cool grey, crossed on one slant by a couple of broad smoky bands,
    middling veins that fork at narrow angles, and hairlines, here and there stained ochre. The broad bands are what reads as marble from the
    strategy camera; the image is large (it spans MARBLE_TILE, a whole rock) so that nothing repeats within a face."""
    size, seed, slant = 512, 104, -0.7
    rng = np.random.default_rng(seed)
    veins = []
    for count, length, width, strength, smoke, bend, forks in ((2, (480, 760), (9, 15), (0.8, 1), (2.4, 3.6), 0.38, 2),
                                                               (3, (260, 480), (2, 4), (0.55, 0.9), (3, 6), 0.5, 2),
                                                               (8, (120, 320), (0.6, 1.1), (0.35, 0.7), (2, 4), 0.6, 1)):
        for k in range(count):  # spread across the slant, so that no two broad ones lie on each other
            side = rng.choice((-1, 1))
            across, along = (k + rng.uniform(0.25, 0.75)) / count * size, rng.uniform(0, size)
            veins += grow(rng, (along, across), slant + rng.uniform(-0.15, 0.15), rng.uniform(*length), rng.uniform(*width),
                          rng.uniform(*strength), rng.uniform(*smoke) * side, bend, forks)

    def clouds(scale, k):
        return periodic((size, size), scale, seed + k)

    lines, smoke = draw(size, veins, ragged=clouds(9, 1))
    base = _mix(_rgb(0xF6F4F0)[None, None], _rgb(0xD3D6DB)[None, None], np.clip(clouds(46, 2) * 1.7 - 0.45, 0, 1) * 0.55)
    base = _mix(base, _rgb(0xFBFAF7)[None, None], np.clip(clouds(22, 3) * 2 - 1, 0, 1) * 0.6)
    base = _mix(base, _rgb(0x9299A4)[None, None], smoke * 0.95)
    stain = np.clip(clouds(30, 4) * 2.4 - 1.1, 0, 1) * 0.7
    base = _mix(base, _mix(_rgb(0x656C78)[None, None], _rgb(0xA58A62)[None, None], stain), lines * 0.85)
    # A rock wears the image's corner on its middle (box_uvs), so the heaviest band lies there.
    heavy = blurred(smoke + lines, 60)
    y, x = np.unravel_index(np.argmax(heavy), heavy.shape)
    return _image(np.roll(base, (-y, -x), (0, 1)))


@cache
def granite() -> Image.Image:
    """Grey granite: a salt-and-pepper speckle of white quartz, black mica and pink feldspar on mid grey."""
    base = _rgb(0x9A968E)[None, None] * np.ones((SIZE, SIZE, 1))
    for seed, colour, cut in ((161, 0x2A2A2C, 2.5), (162, 0xE8E4DE, 2.5), (163, 0xC08A78, 2.7)):
        spots = np.clip(periodic((SIZE, SIZE), 1.0, seed) * 5 - cut * 1.3, 0, 1)
        base = _mix(base, _rgb(colour)[None, None], spots)
    return _image(base * _grain(164, 0.14, 6) * (1 - 0.3 * _cracks(165, 12, 0.02))[..., None])


@cache
def soil() -> Image.Image:
    """Turned earth: dark, crumbly brown with paler clods."""
    base = _mix(_rgb(0x6A4A30)[None, None], _rgb(0x4A3220)[None, None], periodic((SIZE, SIZE), 9, 171))
    clods = np.clip(periodic((SIZE, SIZE), 4, 172) * 3 - 1.9, 0, 1)
    return _image(_mix(base, _rgb(0x8A6644)[None, None], clods * 0.6) * _grain(173, 0.2))


@cache
def potato_skin() -> Image.Image:
    """Russet potato skin: mottled brown with rough, darker netting, small dark eyes and smears of the earth it
    grew in."""
    base = _mix(_rgb(0xB98A55)[None, None], _rgb(0x94663A)[None, None], periodic((SIZE, SIZE), 12, 181))
    base = _mix(base, _rgb(0x7A5230)[None, None], _cracks(182, 5, 0.07) * 0.5)
    earth = np.clip(periodic((SIZE, SIZE), 10, 183) * 3 - 1.8, 0, 1)
    base = _mix(base, _rgb(0x5E3E26)[None, None], earth * 0.55)
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    eyes = np.zeros((SIZE, SIZE))
    for cx, cy in np.random.default_rng(184).uniform(0, SIZE, (9, 2)):
        dx, dy = ((x - cx + SIZE / 2) % SIZE - SIZE / 2, (y - cy + SIZE / 2) % SIZE - SIZE / 2)
        eyes = np.maximum(eyes, np.clip(1.6 - np.hypot(dx / 11, dy / 5), 0, 1))
    return _image(_mix(base, _rgb(0x40281A)[None, None], eyes * 0.85) * _grain(185, 0.16))


@cache
def cocoon_silk() -> Image.Image:
    """A cocoon's wound thread: cream strands crossing at a slant, with darker gaps between them. u runs once round
    the cocoon and tiles."""
    v, u = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    sway = 0.12 * periodic((SIZE, SIZE), 14, 191)
    strands = [np.abs(np.sin(np.pi * (v * 13 + way * u * 4 + sway * 5))) for way in (1, -1)]
    gap = np.maximum(*[np.clip(1 - s / 0.45, 0, 1) for s in strands])
    base = _mix(_rgb(0xFBEBBE)[None, None], _rgb(0xEACB84)[None, None], periodic((SIZE, SIZE), 12, 192))
    return _image(_mix(base, _rgb(0xC0914A)[None, None], gap * 0.55) * _grain(193, 0.08))
