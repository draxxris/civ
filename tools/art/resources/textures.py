"""Painted, tileable surface textures for the resource models, one per kind of stone: each stone has its own grain
(granular quartz, layered coal, rust-stained ironstone, banded rind), not one shared noise. Colours are sRGB; the
model's baked shade darkens them in its creases, so the textures carry grain and staining only, no lighting."""
from __future__ import annotations

import math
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


@cache
def quartz() -> Image.Image:
    """Milky vein quartz: creamy white with grey translucent patches and a few rust stains, a coarse sugary grain."""
    base = _mix(_rgb(0xEDE6D6)[None, None], _rgb(0xB9B4AC)[None, None], periodic((SIZE, SIZE), 10, 1) ** 1.5)
    stain = np.clip(periodic((SIZE, SIZE), 6, 2) * 2.2 - 1.35, 0, 1)
    base = _mix(base, _rgb(0xC08A4E)[None, None], stain * 0.6)
    grain = periodic((SIZE, SIZE), 1.5, 3)
    base *= (0.9 + 0.2 * grain)[..., None]
    base *= (1 - 0.35 * _cracks(4, 14, 0.03))[..., None]
    return _image(base)


@cache
def ironstone() -> Image.Image:
    """Ironstone weathered to rust: warm red-brown, orange streaks running down the face, patches of the grey stone
    beneath and pitted dark spots. Rust, not the dark stone, is what reads as iron on the map."""
    base = _mix(_rgb(0x9A5434)[None, None], _rgb(0x6E3A26)[None, None], periodic((SIZE, SIZE), 9, 11))
    grey = np.clip(periodic((SIZE, SIZE), 8, 16) * 2.4 - 1.5, 0, 1)
    base = _mix(base, _rgb(0x5E5A56)[None, None], grey * 0.8)
    streak = np.clip(periodic((SIZE, SIZE), 3, 12, stretch=0.2) * 2 - 0.8, 0, 1)
    base = _mix(base, _rgb(0xC0642E)[None, None], streak * 0.7)
    base = _mix(base, _rgb(0xC6783A)[None, None], np.clip(periodic((SIZE, SIZE), 4, 13) * 3 - 2.2, 0, 1) * 0.6)
    base *= (0.88 + 0.24 * periodic((SIZE, SIZE), 1.5, 14))[..., None]
    base *= (1 - 0.45 * _cracks(15, 12, 0.025))[..., None]
    return _image(base)


@cache
def red_ore() -> Image.Image:
    """Haematite ore chunks: earthy red-brown, darker and metallic-looking in flecks."""
    base = _mix(_rgb(0x8E3E26)[None, None], _rgb(0x5C2A1E)[None, None], periodic((SIZE, SIZE), 12, 21))
    fleck = np.clip(periodic((SIZE, SIZE), 2.5, 22) * 4 - 3, 0, 1)
    base = _mix(base, _rgb(0x3A3438)[None, None], fleck)
    return _image(base * (0.9 + 0.2 * periodic((SIZE, SIZE), 1.5, 23))[..., None])


@cache
def geode_rind() -> Image.Image:
    """A geode's outer rind: dull grey-brown, lumpy, in faint concentric bands."""
    y = np.arange(SIZE)[:, None] / SIZE
    bands = 0.5 + 0.5 * np.sin((y + 0.08 * periodic((SIZE, SIZE), 8, 31)) * np.pi * 10)
    base = _mix(_rgb(0x8A7E70)[None, None], _rgb(0x6A6058)[None, None], bands * 0.6)
    base *= (0.85 + 0.3 * periodic((SIZE, SIZE), 2, 32))[..., None]
    return _image(base)


@cache
def agate() -> Image.Image:
    """The pale agate band inside a geode's rind, between the rind and the crystals: milky blue-white rings."""
    y = np.arange(SIZE)[:, None] / SIZE + 0.05 * periodic((SIZE, SIZE), 6, 41)
    rings = 0.5 + 0.5 * np.sin(y * np.pi * 26)
    base = _mix(_rgb(0xD8DCE6)[None, None], _rgb(0x9AA6BE)[None, None], rings)
    return _image(base * np.ones((SIZE, SIZE, 1)))


@cache
def bedrock() -> Image.Image:
    """Plain grey country rock for the stones round a crystal pocket: grey with lichen-green and ochre spots."""
    base = _mix(_rgb(0x8C8883)[None, None], _rgb(0x6C6964)[None, None], periodic((SIZE, SIZE), 10, 51))
    lichen = np.clip(periodic((SIZE, SIZE), 5, 52) * 3 - 2.1, 0, 1)
    base = _mix(base, _rgb(0x8C9A5A)[None, None], lichen * 0.7)
    base *= (0.88 + 0.24 * periodic((SIZE, SIZE), 1.5, 53))[..., None]
    base *= (1 - 0.4 * _cracks(54, 12, 0.025))[..., None]
    return _image(base)


def _grain(seed: int, amount: float = 0.24, scale: float = 1.5) -> np.ndarray:
    return (1 - amount / 2 + amount * periodic((SIZE, SIZE), scale, seed))[..., None]


def _cells(seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    """Tileable cells: each pixel's distance to its nearest and second-nearest of count random points (in pixels)."""
    rng = np.random.default_rng(seed)
    points = rng.uniform(0, SIZE, (count, 2))
    shifts = np.array([(dx, dy) for dx in (-SIZE, 0, SIZE) for dy in (-SIZE, 0, SIZE)])
    every = (points[None] + shifts[:, None]).reshape(-1, 2)
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    d = np.sqrt((x[..., None] - every[:, 0]) ** 2 + (y[..., None] - every[:, 1]) ** 2)
    d.sort(axis=-1)
    return d[..., 0], d[..., 1]


@cache
def schist() -> Image.Image:
    """Warm grey schist, the copper's country rock: foliated in long wavy streaks, glinting with mica flecks. Grey, not
    the real rock's green, so nothing on the copper reads as green."""
    base = _mix(_rgb(0x8A847C)[None, None], _rgb(0x625C56)[None, None], periodic((SIZE, SIZE), 3, 61, stretch=5))
    mica = np.clip(periodic((SIZE, SIZE), 1.2, 62) * 4 - 3.1, 0, 1)
    base = _mix(base, _rgb(0xC8CCB8)[None, None], mica * 0.7)
    return _image(base * _grain(63) * (1 - 0.35 * _cracks(64, 12, 0.025))[..., None])


@cache
def copper_ore() -> Image.Image:
    """Copper ore as the game shows it: bright copper-orange metal in lumps, darkened to brown and red-brown where it
    has tarnished, with dark pits. Copper coloured, not the green of the real ores' malachite crust."""
    base = _mix(_rgb(0xC86A34)[None, None], _rgb(0x8A4024)[None, None], periodic((SIZE, SIZE), 7, 75))
    bright = np.clip(periodic((SIZE, SIZE), 3, 76) * 3 - 1.6, 0, 1)
    base = _mix(base, _rgb(0xF0A060)[None, None], bright * 0.7)
    pits = np.clip(periodic((SIZE, SIZE), 1.2, 77) * 5 - 3.6, 0, 1)
    base = _mix(base, _rgb(0x3E2218)[None, None], pits * 0.7)
    return _image(base * _grain(78, 0.16))


@cache
def basalt() -> Image.Image:
    """Dark blue-grey basalt, the silver's host: fine and even, with pale calcite flecks."""
    base = _mix(_rgb(0x4C5058)[None, None], _rgb(0x363A42)[None, None], periodic((SIZE, SIZE), 9, 81))
    fleck = np.clip(periodic((SIZE, SIZE), 1.2, 82) * 4 - 3.2, 0, 1)
    base = _mix(base, _rgb(0x9A9EA6)[None, None], fleck * 0.6)
    return _image(base * _grain(83, 0.18) * (1 - 0.3 * _cracks(84, 12, 0.02))[..., None])


@cache
def limestone() -> Image.Image:
    """Buff limestone round the galena, warm so the steel-grey cubes stand out: smooth, pitted, faintly bedded."""
    base = _mix(_rgb(0xD2C6A6)[None, None], _rgb(0xAE9E80)[None, None], periodic((SIZE, SIZE), 5, 91, stretch=4))
    pits = np.clip(periodic((SIZE, SIZE), 1.3, 92) * 4 - 3.2, 0, 1)
    base = base * (1 - 0.4 * pits[..., None])
    return _image(base * _grain(93, 0.14) * (1 - 0.35 * _cracks(94, 10, 0.02))[..., None])


@cache
def strata() -> Image.Image:
    """Coal-measure sandstone and shale in level beds (down the image, so beds run round a rock's sides): buff,
    grey and brown layers of different thickness."""
    y = np.arange(SIZE)[:, None] / SIZE + 0.02 * periodic((SIZE, SIZE), 6, 101)
    layer = np.floor(y * 6 + 0.4 * np.sin(y * math.tau * 5)) % 3
    colours = np.array([_rgb(0xA89068), _rgb(0x7C7468), _rgb(0x8E6E50)])
    base = colours[layer.astype(int) % 3].reshape(SIZE, SIZE, 3) * np.ones((SIZE, SIZE, 1))
    return _image(base * _grain(102, 0.22) * (1 - 0.3 * _cracks(103, 10, 0.02))[..., None])


@cache
def coal() -> Image.Image:
    """Bituminous coal: near black, in thin bright and dull bands, broken by grey fracture lines."""
    y = np.arange(SIZE)[:, None] / SIZE + 0.03 * periodic((SIZE, SIZE), 6, 111)
    bands = 0.5 + 0.5 * np.sin(y * np.pi * 40)
    base = _mix(_rgb(0x1A1A1E)[None, None], _rgb(0x34363E)[None, None], bands * np.ones((SIZE, SIZE)))
    return _image(base * _grain(112, 0.2) * (1 + 0.8 * _cracks(113, 9, 0.02))[..., None])


@cache
def bauxite() -> Image.Image:
    """Bauxite as the game shows it: dull silvery white, packed with round pisolites, paler pea-sized nodules each
    with a grey rim (the real ore is red, which reads as copper)."""
    near, second = _cells(121, 90)
    base = _mix(_rgb(0xB4B6B8)[None, None], _rgb(0x8E9296)[None, None], periodic((SIZE, SIZE), 8, 122))
    pea = np.clip(1 - near / 9, 0, 1)
    rim = np.clip(1 - np.abs(near - 9) / 2, 0, 1)
    base = _mix(base, _rgb(0xE8EAEC)[None, None], pea ** 0.5 * 0.8)
    base = base * (1 - 0.35 * rim[..., None])
    return _image(base * _grain(123, 0.12))


@cache
def pitchblende() -> Image.Image:
    """The uranium's host: dark green-black granite, stained bright green where the ore has weathered."""
    base = _mix(_rgb(0x3E443A)[None, None], _rgb(0x2A2E28)[None, None], periodic((SIZE, SIZE), 9, 131))
    stain = np.clip(periodic((SIZE, SIZE), 10, 132) * 3 - 1.8, 0, 1)
    base = _mix(base, _rgb(0x7ACC3A)[None, None], stain * 0.75)
    base = _mix(base, _rgb(0xB8D040)[None, None], np.clip(periodic((SIZE, SIZE), 8, 133) * 3.5 - 2.6, 0, 1) * 0.6)
    return _image(base * _grain(134, 0.22) * (1 - 0.3 * _cracks(135, 12, 0.02))[..., None])


@cache
def obsidian() -> Image.Image:
    """Obsidian: glassy black with flow bands in smoky violet and pale chipped ripples, so its facets show from afar."""
    y = np.arange(SIZE)[:, None] / SIZE + 0.22 * periodic((SIZE, SIZE), 26, 141)
    flow = 0.5 + 0.5 * np.sin(y * np.pi * 8)
    base = _mix(_rgb(0x15121C)[None, None], _rgb(0x5C5078)[None, None], flow ** 3 * np.ones((SIZE, SIZE)))
    base = _mix(base, _rgb(0xA8A0C8)[None, None], _cracks(143, 16, 0.03) * 0.6)
    return _image(base * _grain(142, 0.1))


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
def salt_crust() -> Image.Image:
    """A salt pan's crust: fine, sugary white crystal with a faint grey and buff mottle. The pan's polygon net of
    ridges is modelled and shaded in the mesh, so the texture carries only the grain."""
    base = _mix(_rgb(0xF2F0EA)[None, None], _rgb(0xD8D2C4)[None, None], periodic((SIZE, SIZE), 5, 172))
    sparkle = np.clip(periodic((SIZE, SIZE), 0.6, 174) * 5 - 3.4, 0, 1)
    base = _mix(base, _rgb(0xFFFFFF)[None, None], sparkle * 0.6)
    return _image(base * _grain(173, 0.14, 0.8))


@cache
def halite() -> Image.Image:
    """Halite crystal: glassy white with faint pink and grey clouding and pale growth steps."""
    base = _mix(_rgb(0xFCFAF8)[None, None], _rgb(0xF0DCD8)[None, None], periodic((SIZE, SIZE), 8, 181))
    steps = 0.5 + 0.5 * np.sin(np.arange(SIZE)[:, None] / SIZE * np.pi * 16 + 3 * periodic((SIZE, SIZE), 10, 183))
    return _image(base * (0.92 + 0.08 * steps)[..., None] * _grain(182, 0.08, 1.0))


@cache
def brine() -> Image.Image:
    """Shallow brine standing in a salt pan: pale grey-teal, faintly clouded."""
    base = _mix(_rgb(0x8EA8AA)[None, None], _rgb(0xA8BEBC)[None, None], periodic((SIZE, SIZE), 12, 191))
    return _image(base)


@cache
def salt_flat_mud() -> Image.Image:
    """The damp grey-brown silt around a salt pan, dusted white where the salt creeps over it."""
    base = _mix(_rgb(0x7A6E5E)[None, None], _rgb(0x948A78)[None, None], periodic((SIZE, SIZE), 6, 195))
    dust = np.clip(periodic((SIZE, SIZE), 2, 196) * 3 - 1.7, 0, 1)
    base = _mix(base, _rgb(0xD8D4CA)[None, None], dust * 0.5)
    return _image(base * _grain(197, 0.2))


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
