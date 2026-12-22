"""Mines and quarries: the ancient mine and the modern mine (digs.py), and here the quarry and the shaft mine.

Reference for the quarry and the shaft mine: tools/art/sources/improvements/extraction/reference.png. Pale stepped benches of cut stone
with a derrick crane; a timber headframe with a winding wheel beside a brick engine house with a tall chimney and a black slag heap.
The back of each rock face sinks into the slope.
"""
from __future__ import annotations

import math

from . import kit_town as KIT
from .digs import mine, modern_mine
from .kit_town import (ASHLAR, FOOT, PLAIN, RUBBLE, SLATE, TILE, WOOD, Part, at, grey, shade, srgb)

ROCK = srgb(0xD4CCBC)  # rubble tints
ROCK_WARM = srgb(0xC4B092)
TIMBER = srgb(0xA0806A)
TIMBER_DARK = srgb(0x7A604E)
DARK = srgb(0x0E0B09)
IRON = srgb(0x45464A)
RUST = srgb(0x8A4A2C)
ORE = srgb(0x8A847A)
COAL = srgb(0x2A2826)
LIMESTONE = srgb(0xF2EBDD)  # ashlar tints
LIMESTONE_SHADE = srgb(0xD8CFC0)
BRICK = srgb(0xB4553A)
BRICK_DARK = srgb(0x8A3E2A)
GLASS = srgb(0x26303A)
STEEL_DARK = srgb(0x5A626A)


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


def props_stack(name, seed=11):
    """A stack of pit props: logs lying along X."""
    p = Part(name, seed)
    r = 0.008
    for row, count in enumerate((4, 3, 2)):
        for k in range(count):
            z = (k - (count - 1) / 2) * 2 * r + row * 0.0
            p.log((-0.05, r + row * 1.7 * r, z), (0.05, r + row * 1.7 * r, z), r, WOOD, TIMBER)
    for sx in (-1, 1):
        p.box(sx * 0.04 - 0.003, sx * 0.04 + 0.003, FOOT / 2, 0.05, -0.04, -0.034, WOOD, TIMBER_DARK)
        p.box(sx * 0.04 - 0.003, sx * 0.04 + 0.003, FOOT / 2, 0.05, 0.034, 0.04, WOOD, TIMBER_DARK)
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


# --- the shaft mine -------------------------------------------------------------------------------------------------

def headframe(name, seed=37):
    """A timber pithead tower over a shaft collar: four raking legs braced in two stages, a platform and the winding
    wheel on top, back struts leaning toward the engine house (-X), and a dark shaft mouth."""
    p = Part(name, seed)
    with p.walls():
        p.box(-0.05, 0.05, FOOT, 0.012, -0.05, 0.05, RUBBLE, ROCK, bevel=0.002)
    p.cut(-0.025, 0.025, -0.03, 0.02, -0.025, 0.025, PLAIN, DARK)
    top, b, t = 0.26, 0.042, 0.022
    legs = [(sx, sz) for sx in (-1, 1) for sz in (-1, 1)]
    for sx, sz in legs:
        p.beam((sx * b, 0.0, sz * b), (sx * t, top, sz * t), 0.01, WOOD, TIMBER_DARK)
    for y in (0.08, 0.17):
        k = b + (t - b) * y / top
        for sx in (-1, 1):
            p.beam((sx * k, y, -k), (sx * k, y, k), 0.006, WOOD, TIMBER)
            p.beam((-k, y, sx * k), (k, y, sx * k), 0.006, WOOD, TIMBER)
    for sz in (-1, 1):  # X braces on the front and back
        p.beam((-b * 0.95, 0.01, sz * b * 0.95), (t * 1.4, 0.16, sz * t * 1.4), 0.005, WOOD, TIMBER)
        p.beam((b * 0.95, 0.01, sz * b * 0.95), (-t * 1.4, 0.16, sz * t * 1.4), 0.005, WOOD, TIMBER)
    p.box(-0.034, 0.034, top, top + 0.008, -0.034, 0.034, WOOD, TIMBER, bevel=0.001)
    for sx in (-1, 1):  # railing posts
        for sz in (-1, 1):
            p.box(sx * 0.031 - 0.002, sx * 0.031 + 0.002, top, top + 0.022, sz * 0.031 - 0.002, sz * 0.031 + 0.002, WOOD,
                  TIMBER_DARK)
    p.box(-0.033, 0.033, top + 0.018, top + 0.022, 0.029, 0.033, WOOD, TIMBER_DARK)
    # the winding wheel, upright in the XY plane, and its little roof
    cy, r = top + 0.04, 0.034
    rim = [(math.cos(a) * r, cy + math.sin(a) * r) for a in [i * math.tau / 14 for i in range(14)]]
    for a, c in zip(rim, rim[1:] + rim[:1]):
        p.beam((a[0], a[1], 0.0), (c[0], c[1], 0.0), 0.006, PLAIN, IRON)
    for a in rim[::2]:
        p.beam((0, cy, 0), (a[0], a[1], 0), 0.0025, PLAIN, IRON)
    p.drum(0, 0, 0.006, 0.006, cy - 0.003, cy + 0.003, PLAIN, IRON, n=6)
    for sz in (-1, 1):
        p.box(-0.004, 0.004, top + 0.008, cy, sz * 0.012 - 0.003, sz * 0.012 + 0.003, WOOD, TIMBER_DARK)
    p.hull([(x, y, z) for x in (-0.045, 0.045) for (y, z) in ((cy + r + 0.008, -0.022), (cy + r + 0.008, 0.022),
                                                              (cy + r + 0.024, 0.0))], SLATE, grey(1.0))
    # back struts to the engine house side
    for sz in (-1, 1):
        p.beam((-0.15, 0.0, sz * 0.03), (-t, top - 0.01, sz * t), 0.009, WOOD, TIMBER)
    p.beam((-0.03, cy, 0.0), (-0.2, 0.15, 0.0), 0.0025, PLAIN, srgb(0x2A2622))  # the winding rope
    return p


def engine_house(name, w=0.13, d=0.09, wall=0.1, seed=41):
    """A brick engine house: arched windows cut into the walls, a slate roof, a tall round-topped chimney."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    p.box(-hw - 0.006, hw + 0.006, FOOT, 0.012, -hd - 0.006, hd + 0.006, RUBBLE, ROCK, bevel=0.002)
    with p.walls():
        p.box(-hw, hw, 0.012, wall, -hd, hd, TILE, BRICK, bevel=0.0015)
    for x in (-hw * 0.5, hw * 0.5):  # arched windows on the front
        p.cut(x - 0.011, x + 0.011, 0.04, 0.075, hd - 0.008, hd + 0.02, PLAIN, GLASS)
        p.cut_hull([(x + math.cos(a) * 0.011, 0.075 + math.sin(a) * 0.011, zz) for a in
                    [i * math.pi / 6 for i in range(7)] for zz in (hd - 0.008, hd + 0.02)], PLAIN, GLASS)
        p.box(x - 0.014, x + 0.014, 0.036, 0.04, hd - 0.002, hd + 0.005, ASHLAR, LIMESTONE)
    p.cut(-0.012, 0.012, 0.012, 0.055, hd - 0.008, hd + 0.02, WOOD, TIMBER_DARK)
    p.box(-0.012, 0.012, 0.012, 0.055, hd - 0.008, hd - 0.005, WOOD, srgb(0x6A4A36))
    for x in (hw - 0.001,):  # a round window in the gable side
        pass
    over, rise, top = 0.01, 0.055, wall + 0.055
    for sz in (-1, 1):
        edge = [(sz * (hd + over), wall - 0.006), (0.0, top)]
        p.hull([(x, y - k, z) for x in (-hw - over, hw + over) for (z, y) in edge for k in (0.0, 0.007)], SLATE,
               grey(1.0), bevel=0.0012)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (hw - 0.004), sx * hw))
        p.hull([(x, y, z) for x in (x0, x1) for (y, z) in ((wall - 0.002, -hd), (wall - 0.002, hd), (top - 0.004, 0))],
               TILE, BRICK)
    # chimney at the back corner
    cx, cz = hw - 0.016, -hd - 0.012
    p.box(cx - 0.016, cx + 0.016, FOOT, 0.03, cz - 0.016, cz + 0.016, TILE, BRICK_DARK, bevel=0.002)
    with p.walls():
        p.drum(cx, cz, 0.013, 0.01, 0.03, 0.26, TILE, BRICK, n=8)
    p.drum(cx, cz, 0.014, 0.014, 0.25, 0.266, TILE, BRICK_DARK, n=8)
    p.cut_hull([(cx + x, y, cz + z) for x, z in [(math.cos(i * math.tau / 8) * 0.007, math.sin(i * math.tau / 8) * 0.007)
                                                  for i in range(8)] for y in (0.25, 0.28)], PLAIN, grey(0.05))
    return p


def water_tank(name, seed=43):
    p = Part(name, seed)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.beam((sx * 0.02, 0.0, sz * 0.02), (sx * 0.016, 0.07, sz * 0.016), 0.006, WOOD, TIMBER_DARK)
    p.drum(0, 0, 0.026, 0.026, 0.07, 0.11, PLAIN, STEEL_DARK, n=10, bevel=0.0015)
    p.cone(0, 0, 0.028, 0.11, 0.125, PLAIN, RUST, n=10)
    return p


def shaft_mine():
    hx, hz = 0.08, -0.3
    yaw = 0.75
    dx, dz = math.sin(yaw), math.cos(yaw)
    rx, rz = 0.1, -0.16
    return [
        at(headframe("headframe"), hx, hz),
        at(engine_house("engine_house"), hx - 0.4, hz),
        at(water_tank("tank"), hx - 0.58, hz + 0.24),
        at(rails("ground_rails", length=0.11), rx + dx * 0.07, rz + dz * 0.07, yaw),
        at(rails("ground_rails_b", length=0.11, seed=4), rx + dx * 0.29, rz + dz * 0.29, yaw),
        at(cart("cart", load=COAL), rx + dx * 0.12, rz + dz * 0.12, yaw),
        at(cart("cart_b", load=COAL, seed=6), rx + dx * 0.34, rz + dz * 0.34, yaw),
        at(spoil("slag", r=0.11, h=0.12, tint=COAL, seed=45), 0.48, -0.16),
        at(spoil("spoil_b", r=0.055, h=0.04, seed=46), 0.56, 0.24),
        at(props_stack("props"), -0.34, 0.3, -0.3),
    ]


# --- the modern open-pit mine ---------------------------------------------------------------------------------------

# The feet of what is dug into a slope may lie bare, so they are baked as if at the surface.
OCCLUSION = {**KIT.OCCLUSION, "buried": "foot"}


def dug_in(half, height):
    """Extras of a model dug into a slope: it faces downhill, and the hill swallows its bank but for what frames an opening half wide each
    way and height high (world units)."""
    return {"faceDownhill": True, "dugIn": {"parts": "bank", "halfWidth": half, "height": height}}


MODELS = {
    "improvement_improvement_mine": (mine, "tile", dug_in(0.2, 0.31)),
    "improvement_improvement_quarry": quarry,
    "improvement_improvement_shaft_mine": shaft_mine,
    "improvement_improvement_modern_mine": (modern_mine, "tile", dug_in(0.22, 0.32)),
}
