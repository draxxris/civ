"""Mines and quarries: the ancient mine and the modern mine (digs.py), the shaft mine (pithead.py), and here the quarry.

Reference for the quarry: tools/art/sources/improvements/extraction/reference.png. Pale stepped benches of cut stone with a derrick crane.
The back of each rock face sinks into the slope.
"""
from __future__ import annotations

import math

from . import kit_town as KIT
from .digs import mine, modern_mine
from .kit_town import ASHLAR, FOOT, PLAIN, RUBBLE, WOOD, Part, at, shade, srgb
from .pithead import shaft_mine

ROCK = srgb(0xD4CCBC)  # rubble tints
ROCK_WARM = srgb(0xC4B092)
TIMBER = srgb(0xA0806A)
TIMBER_DARK = srgb(0x7A604E)
IRON = srgb(0x45464A)
ORE = srgb(0x8A847A)
LIMESTONE = srgb(0xF2EBDD)  # ashlar tints
LIMESTONE_SHADE = srgb(0xD8CFC0)


# --- shared pieces --------------------------------------------------------------------------------------------------

def outcrop(p: Part, rx, rz, h, z=-0.05, tint=ROCK, seed_rocks=9):
    """A craggy rock hill: a low lumpy core heap (the part's walls, so a tunnel can be cut into it) with big boulders
    bedded into its flanks and crags on its crown."""
    with p.walls():
        p.mound(0, z, rx, rz, h * 0.8, RUBBLE, tint, rings=3, n=10, rough=0.12)
    for i in range(seed_rocks):
        a = math.pi * (0.02 + 0.96 * i / max(seed_rocks - 1, 1)) + 0.2 * (p.random.random() - 0.5)
        t = 0.75 + 0.2 * p.random.random()
        x, zz = -math.cos(a) * rx * t, z - math.sin(a) * rz * t
        y = h * 0.8 * math.cos(t * math.pi / 2) * 0.6
        if abs(x) < 0.07 and zz > z:
            continue  # keep the front middle clear for the tunnel mouth
        p.rock(x, y, zz, 0.032 + 0.018 * p.random.random(), RUBBLE, tint, squash=0.85)
    for i in range(4):
        x = (i - 1.5) * rx * 0.36
        p.rock(x, h * 0.62 + 0.02 * p.random.random(), z - 0.03 + 0.03 * p.random.random(),
               0.034 + 0.01 * p.random.random(), RUBBLE, shade(tint, 1.06), squash=1.0)


def rails(name, length=0.2, seed=3):
    """A gravel bed with sleepers and two iron rails running along +Z from the origin. Tilts with the ground."""
    p = Part(name, seed)
    p.box(-0.04, 0.04, FOOT / 2, 0.003, -0.01, length, PLAIN, srgb(0x7A7268))
    n = 8
    for i in range(n):
        z = (i + 0.5) * length / n
        skew = (p.random.random() - 0.5) * 0.05
        with p.place(0, z, yaw=skew):
            p.box(-0.034, 0.034, 0.002, 0.009, -0.006, 0.006, WOOD, TIMBER_DARK)
    for sx in (-1, 1):
        p.box(sx * 0.02 - 0.0025, sx * 0.02 + 0.0025, 0.009, 0.015, -0.006, length, PLAIN, IRON)
    return p


def cart(name, load=ORE, seed=5):
    """An ore cart on four wheels, heaped with ore, facing along Z."""
    p = Part(name, seed)
    w, d, y0, h = 0.026, 0.038, 0.012, 0.042
    with p.walls():
        p.hull([(x, y0, z) for x in (-w * 0.8, w * 0.8) for z in (-d * 0.8, d * 0.8)] +
               [(x, h, z) for x in (-w, w) for z in (-d, d)], WOOD, TIMBER_DARK, bevel=0.0015)
    for z in (-d * 0.5, d * 0.5):
        p.box(-w - 0.0015, w + 0.0015, h - 0.008, h - 0.003, z - 0.003, z + 0.003, PLAIN, IRON)
    p.cut(-w + 0.005, w - 0.005, h - 0.012, h + 0.01, -d + 0.005, d - 0.005, WOOD, shade(TIMBER_DARK, 0.6))
    p.mound(0, 0, w * 0.85, d * 0.85, h + 0.014, RUBBLE, load, rings=2, n=8, y0=h - 0.012)
    for sx in (-1, 1):
        for z in (-d * 0.55, d * 0.55):
            p.hull([(sx * (w + 0.001), 0.011 + math.sin(a) * 0.011, z + math.cos(a) * 0.011)
                    for a in [i * math.tau / 8 for i in range(8)]] +
                   [(sx * (w + 0.006), 0.011 + math.sin(a) * 0.011, z + math.cos(a) * 0.011)
                    for a in [i * math.tau / 8 for i in range(8)]], PLAIN, IRON)
    return p


def spoil(name, r=0.07, h=0.05, tint=ORE, kind=RUBBLE, seed=7):
    p = Part(name, seed)
    p.mound(0, 0, r, r * 0.85, h, kind, tint, rings=3, n=10, rough=0.18)
    for i in range(5):
        a = i * math.tau / 5 + 0.4
        p.rock(math.cos(a) * r * 0.9, 0.0, math.sin(a) * r * 0.8, 0.008 + 0.006 * p.random.random(), RUBBLE, tint)
    return p


# --- the ancient mine -----------------------------------------------------------------------------------------------

# --- the quarry -----------------------------------------------------------------------------------------------------

def quarry_face(name, seed=17):
    """Pale stone cut in stepped benches climbing away from the camera, the cut faces dressed in courses of blocks,
    with rough rock round the back and sides. On a hill the back half sinks in."""
    p = Part(name, seed)
    outcrop(p, 0.19, 0.12, 0.16, z=-0.11, tint=ROCK_WARM, seed_rocks=8)
    benches = [(0.06, 0.05), (0.005, 0.1), (-0.05, 0.15)]  # (front z, top height)
    for i, (z, h) in enumerate(benches):
        w = 0.17 - 0.03 * i
        p.box(-w, w, FOOT, h, z - 0.12, z, ASHLAR, LIMESTONE_SHADE, top=LIMESTONE, bevel=0.002)
        for k in range(4):  # loose blocks left on the bench edge
            if p.random.random() < 0.55:
                x = -w + 0.02 + k * (2 * w - 0.04) / 3
                p.box(x - 0.012, x + 0.012, h, h + 0.018, z - 0.035, z - 0.012, ASHLAR, LIMESTONE, bevel=0.0015)
    # a ladder up the benches
    for sx in (-1, 1):
        p.beam((-0.09 + sx * 0.01, 0.0, 0.075), (-0.09 + sx * 0.01, 0.105, 0.012), 0.004, WOOD, TIMBER)
    for k in range(6):
        t = (k + 0.5) / 6
        p.box(-0.1, -0.08, t * 0.105 - 0.0015, t * 0.105 + 0.0015, 0.075 - t * 0.063 - 0.002, 0.075 - t * 0.063 + 0.002,
              WOOD, TIMBER)
    return p


def blocks(name, count=6, seed=19):
    """Cut ashlar blocks stacked in a pyramid."""
    p = Part(name, seed)
    spots = [(-0.035, 0), (0.0, 0), (0.035, 0), (-0.018, 1), (0.018, 1), (0.0, 2)][:count]
    for i, (x, level) in enumerate(spots):
        y = level * 0.028
        z = 0.004 * (p.random.random() - 0.5)
        p.box(x - 0.0165, x + 0.0165, y if level else FOOT / 2, y + 0.028, z - 0.021, z + 0.021, ASHLAR,
              LIMESTONE if i % 2 else LIMESTONE_SHADE, bevel=0.0018)
    return p


def derrick(name, seed=23):
    """A timber crane: a braced mast on a stone pad, a slanting jib, a treadwheel at its foot and a block hanging
    from the rope."""
    p = Part(name, seed)
    p.box(-0.035, 0.035, FOOT / 2, 0.008, -0.035, 0.035, RUBBLE, ROCK, bevel=0.002)
    for sx in (-1, 1):
        p.beam((sx * 0.035, 0.0, -0.025), (0.0, 0.18, 0.0), 0.01, WOOD, TIMBER_DARK)
    p.beam((0.0, 0.0, 0.035), (0.0, 0.18, 0.0), 0.01, WOOD, TIMBER_DARK)
    p.beam((0.0, 0.03, 0.0), (0.0, 0.22, 0.14), 0.009, WOOD, TIMBER)
    p.beam((0.0, 0.22, 0.14), (0.0, 0.075, 0.14), 0.003, PLAIN, srgb(0x3A3026))
    p.box(-0.016, 0.016, 0.05, 0.076, 0.124, 0.156, ASHLAR, LIMESTONE, bevel=0.0015)
    # treadwheel
    r = 0.04
    pts = [(0.0, 0.045 + math.sin(a) * r, -0.05 + math.cos(a) * r) for a in [i * math.tau / 12 for i in range(12)]]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        p.beam((0.03, a[1], a[2]), (0.03, b[1], b[2]), 0.006, WOOD, TIMBER)
    for a in pts[::3]:
        p.beam((0.03, 0.045, -0.05), (0.03, a[1], a[2]), 0.004, WOOD, TIMBER_DARK)
    return p


def sledge(name, seed=29):
    p = Part(name, seed)
    for sx in (-1, 1):
        p.box(sx * 0.025 - 0.005, sx * 0.025 + 0.005, 0.0, 0.01, -0.05, 0.05, WOOD, TIMBER_DARK)
    p.box(-0.034, 0.034, 0.01, 0.016, -0.04, 0.04, WOOD, TIMBER)
    p.box(-0.025, 0.025, 0.016, 0.05, -0.028, 0.028, ASHLAR, LIMESTONE, bevel=0.0018)
    return p


def quarry():
    return [
        at(quarry_face("face"), 0.0, -0.2),
        at(blocks("blocks"), 0.36, 0.22, -0.3),
        at(blocks("blocks_b", count=4, seed=31), -0.12, 0.36, 0.4),
        at(derrick("derrick"), -0.42, 0.0, 0.6),
        at(sledge("sledge"), 0.12, 0.28, -0.2),
        at(spoil("rubble", r=0.06, h=0.03, tint=LIMESTONE_SHADE, kind=ASHLAR, seed=33), 0.46, -0.08),
        at(spoil("rubble_b", r=0.045, h=0.025, tint=LIMESTONE_SHADE, kind=ASHLAR, seed=34), -0.44, 0.34),
    ]


# The feet of what is dug into a slope may lie bare, so they are baked as if at the surface.
OCCLUSION = {**KIT.OCCLUSION, "buried": "foot"}


def dug_in(half, height):
    """Extras of a model dug into a slope: it faces downhill, and the hill swallows its bank but for what frames an opening half wide each
    way and height high (world units)."""
    return {"faceDownhill": True, "dugIn": {"parts": "bank", "halfWidth": half, "height": height}}


MODELS = {
    "improvement_improvement_mine": (mine, "tile", dug_in(0.2, 0.31)),
    "improvement_improvement_quarry": quarry,
    "improvement_improvement_shaft_mine": (shaft_mine, "tile", {"faceDownhill": True}),
    "improvement_improvement_modern_mine": (modern_mine, "tile", dug_in(0.22, 0.32)),
}
