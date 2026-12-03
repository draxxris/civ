"""Mines and quarries: the ancient mine, the quarry, the shaft mine, the modern open-pit mine and the depleted mine.

Reference: tools/art/sources/improvements/extraction/reference.png. A timber portal cut into a rocky outcrop with a
lantern, an ore cart on rails, a spoil heap and a lean-to; pale stepped benches of cut stone with a derrick crane; a
timber headframe with a winding wheel beside a brick engine house with a tall chimney and a black slag heap; a
terraced pit with a conveyor, a corrugated plant, silos and a yellow haul truck; and the old mine fallen in, boarded
up and grown over. The mines stand on hills: the back of each rock face sinks into the slope.
"""
from __future__ import annotations

import math

from . import kit_town as KIT
from .kit_town import (ASHLAR, FOOT, GLOW, PLAIN, PLASTER, RUBBLE, SLATE, TILE, WOOD, Part, at, grey, shade, srgb)

ROCK = srgb(0xD4CCBC)  # rubble tints
ROCK_WARM = srgb(0xC4B092)
TIMBER = srgb(0xA0806A)
TIMBER_DARK = srgb(0x7A604E)
OLD = srgb(0x9A948A)  # weathered grey timber
OLD_DARK = srgb(0x7A746A)
DARK = srgb(0x0E0B09)
IRON = srgb(0x45464A)
RUST = srgb(0x8A4A2C)
ORE = srgb(0x8A847A)
COAL = srgb(0x2A2826)
LAMP = srgb(0xFFB040)
LIMESTONE = srgb(0xF2EBDD)  # ashlar tints
LIMESTONE_SHADE = srgb(0xD8CFC0)
BRICK = srgb(0xB4553A)
BRICK_DARK = srgb(0x8A3E2A)
GLASS = srgb(0x26303A)
STEEL = srgb(0x8A929A)
STEEL_DARK = srgb(0x5A626A)
GREEN_STEEL = srgb(0x5E7A6E)
CONCRETE = srgb(0xC8C4BA)
YELLOW = srgb(0xE8B020)
YELLOW_DARK = srgb(0xB88818)
TYRE = srgb(0x242220)
EARTH = srgb(0x8A6A48)
RED_ORE = srgb(0x9A5A3A)
GRASS = srgb(0x7A9440)
GRASS_DARK = srgb(0x5E7A32)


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


def portal(p: Part, z, w=0.04, h=0.085, tint=TIMBER, tint_dark=TIMBER_DARK, depth=0.08):
    """A timber-framed tunnel mouth facing +Z: a dark opening cut into the rock behind two posts and a heavy lintel."""
    p.cut(-w, w, FOOT, h, z - depth, z + 0.06, PLAIN, DARK)
    for sx in (-1, 1):
        p.box(sx * (w + 0.006) - 0.009, sx * (w + 0.006) + 0.009, FOOT, h + 0.006, z - 0.012, z + 0.006, WOOD, tint,
              bevel=0.0015)
    p.box(-w - 0.024, w + 0.024, h, h + 0.02, z - 0.014, z + 0.01, WOOD, tint_dark, bevel=0.002)
    for k in range(3):  # inner frames receding into the dark
        zz = z - 0.022 - k * 0.018
        for sx in (-1, 1):
            p.box(sx * w - 0.004, sx * w + 0.004, FOOT, h - 0.004, zz - 0.004, zz + 0.004, WOOD, shade(tint, 0.6 - k * 0.12))
        p.box(-w, w, h - 0.01, h - 0.002, zz - 0.004, zz + 0.004, WOOD, shade(tint, 0.6 - k * 0.12))


def rails(name, length=0.2, broken=False, seed=3):
    """A gravel bed with sleepers and two iron rails running along +Z from the origin. Tilts with the ground."""
    p = Part(name, seed)
    p.box(-0.04, 0.04, FOOT / 2, 0.003, -0.01, length, PLAIN, srgb(0x7A7268))
    n = 8
    for i in range(n):
        z = (i + 0.5) * length / n
        skew = (p.random.random() - 0.5) * (0.4 if broken else 0.05)
        with p.place(0, z, yaw=skew):
            p.box(-0.034, 0.034, 0.002, 0.009, -0.006, 0.006, WOOD, OLD if broken else TIMBER_DARK)
    for sx in (-1, 1):
        z1 = length * (0.55 if broken and sx > 0 else 1.0)
        p.box(sx * 0.02 - 0.0025, sx * 0.02 + 0.0025, 0.009, 0.015, -0.006, z1, PLAIN, RUST if broken else IRON)
    if broken:
        p.beam((0.02, 0.012, length * 0.6), (0.05, 0.03, length * 0.95), 0.005, PLAIN, RUST)
    return p


def cart(name, load=ORE, tipped=False, seed=5):
    """An ore cart on four wheels, heaped with ore, facing along Z."""
    p = Part(name, seed)
    # tipped, the cart lies on its side: turned a quarter about its length and lifted by its half width
    with p.place(y=0.03 if tipped else 0.0, roll=math.pi / 2 if tipped else 0.0):
        w, d, y0, h = 0.026, 0.038, 0.012, 0.042
        with p.walls():
            p.hull([(x, y0, z) for x in (-w * 0.8, w * 0.8) for z in (-d * 0.8, d * 0.8)] +
                   [(x, h, z) for x in (-w, w) for z in (-d, d)], WOOD, TIMBER_DARK if not tipped else OLD_DARK,
                   bevel=0.0015)
        for z in (-d * 0.5, d * 0.5):
            p.box(-w - 0.0015, w + 0.0015, h - 0.008, h - 0.003, z - 0.003, z + 0.003, PLAIN, IRON if not tipped else RUST)
        p.cut(-w + 0.005, w - 0.005, h - 0.012, h + 0.01, -d + 0.005, d - 0.005, WOOD, shade(TIMBER_DARK, 0.6))
        if not tipped:
            p.mound(0, 0, w * 0.85, d * 0.85, h + 0.014, RUBBLE, load, rings=2, n=8, y0=h - 0.012)
        for sx in (-1, 1):
            for z in (-d * 0.55, d * 0.55):
                if tipped and sx > 0 and z > 0:
                    continue
                p.hull([(sx * (w + 0.001), 0.011 + math.sin(a) * 0.011, z + math.cos(a) * 0.011)
                        for a in [i * math.tau / 8 for i in range(8)]] +
                       [(sx * (w + 0.006), 0.011 + math.sin(a) * 0.011, z + math.cos(a) * 0.011)
                        for a in [i * math.tau / 8 for i in range(8)]], PLAIN, IRON if not tipped else RUST)
    return p


def spoil(name, r=0.07, h=0.05, tint=ORE, kind=RUBBLE, seed=7, grass=False):
    p = Part(name, seed)
    p.mound(0, 0, r, r * 0.85, h, kind, tint, rings=3, n=10, rough=0.18)
    for i in range(5):
        a = i * math.tau / 5 + 0.4
        p.rock(math.cos(a) * r * 0.9, 0.0, math.sin(a) * r * 0.8, 0.008 + 0.006 * p.random.random(), RUBBLE, tint)
    if grass:
        for i in range(6):
            a = i * math.tau / 6 + 0.2
            rr = r * (0.3 + 0.5 * p.random.random())
            p.cone(math.cos(a) * rr, math.sin(a) * rr, 0.012, h * (1 - rr / r) * 0.9, h * (1 - rr / r) * 0.9 + 0.022,
                   PLAIN, GRASS if i % 2 else GRASS_DARK, n=4)
    return p


def lantern(p: Part, x, y, z):
    """A hanging lantern on a bracket: it glows."""
    p.beam((x, y + 0.03, z - 0.012), (x, y + 0.03, z + 0.006), 0.003, PLAIN, IRON)
    p.box(x - 0.005, x + 0.005, y, y + 0.014, z + 0.001, z + 0.011, GLOW, LAMP)
    p.box(x - 0.006, x + 0.006, y + 0.014, y + 0.018, z, z + 0.012, PLAIN, IRON)


def lean_to(name, ruined=False, seed=9):
    """An open-fronted plank shed on posts with a sloping roof, crates and a barrel inside; ruined, the roof has slid
    down and the posts lean."""
    p = Part(name, seed)
    w, d = 0.1, 0.06
    wood, dark = (OLD, OLD_DARK) if ruined else (TIMBER, TIMBER_DARK)
    p.box(-w / 2 - 0.004, w / 2 + 0.004, FOOT, 0.006, -d / 2 - 0.004, d / 2 + 0.004, RUBBLE, ROCK)
    for sx in (-1, 1):
        for sz, h in ((-1, 0.085), (1, 0.065)):
            if ruined and sx > 0 and sz > 0:
                continue
            lean = 0.012 if ruined and sx < 0 else 0.0
            p.beam((sx * w / 2, 0.0, sz * d / 2), (sx * w / 2 + lean, h, sz * d / 2), 0.008, WOOD, dark)
    p.box(-w / 2, w / 2, 0.006, 0.07, -d / 2, -d / 2 + 0.006, WOOD, wood)  # back wall
    if ruined:
        p.hull([(x, y, z) for x in (-w / 2 - 0.01, w / 2 + 0.01) for (y, z) in ((0.08, -d / 2 - 0.01), (0.087, -d / 2 - 0.01),
                                                                               (0.005, d / 2 + 0.03), (0.012, d / 2 + 0.03))],
               WOOD, srgb(0x8A5A40))
        for k in range(3):
            p.box(-0.03 + k * 0.03, -0.012 + k * 0.03, 0.0, 0.006, d / 2 + 0.02, d / 2 + 0.07, WOOD, wood)
    else:
        p.hull([(x, y, z) for x in (-w / 2 - 0.012, w / 2 + 0.012) for (y, z) in ((0.084, -d / 2 - 0.012), (0.092, -d / 2 - 0.012),
                                                                                 (0.062, d / 2 + 0.016), (0.07, d / 2 + 0.016))],
               WOOD, srgb(0x9A6A4A), bevel=0.001)
        for x, s in ((-0.025, 0.018), (0.0, 0.014)):
            p.box(x - s, x + s, 0.006, 0.006 + 2 * s * 0.8, -0.01 - s, -0.01 + s, WOOD, wood, bevel=0.001)
        p.drum(0.03, 0.004, 0.012, 0.012, 0.006, 0.036, WOOD, wood, n=8)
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

def adit(name, seed=13):
    p = Part(name, seed)
    outcrop(p, 0.16, 0.13, 0.15)
    z = 0.075
    portal(p, z)
    lantern(p, 0.062, 0.06, z + 0.006)
    return p


def mine():
    return [
        at(adit("adit"), 0.0, -0.22),
        at(rails("ground_rails"), 0.0, -0.08),
        at(cart("cart"), 0.0, 0.26),
        at(spoil("spoil"), 0.42, 0.16),
        at(spoil("spoil_b", r=0.05, h=0.04, seed=8), 0.52, -0.12),
        at(lean_to("shed"), -0.42, 0.0, 0.35),
        at(props_stack("props"), -0.3, 0.42, -0.2),
    ]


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

def open_pit(name, seed=47):
    """Terraced benches in a horseshoe round the pit floor, a haul road spiralling down, opening toward the camera.
    The back half sinks into a hillside; on flat land it reads as a terraced crater rim."""
    p = Part(name, seed)
    levels = [(0.07, 0.03), (0.11, 0.065), (0.15, 0.1), (0.19, 0.12)]  # (inner radius, top)
    a0, a1, n = math.radians(160), math.radians(380), 9
    for i, (r, h) in enumerate(levels):
        r2 = r + 0.045
        for k in range(n):
            t0 = a0 + (a1 - a0) * k / n
            t1 = a0 + (a1 - a0) * (k + 1) / n
            pts = []
            for t in (t0, t1):
                for rr in (r, r2):
                    for y in (FOOT if i else FOOT / 2, h):
                        pts.append((math.cos(t) * rr * 1.25, y, math.sin(t) * rr * 0.8))
            p.hull(pts, RUBBLE, shade(srgb(0xDCCCB0), 0.9 + 0.1 * ((i + k) % 2)), top=srgb(0xEEDCC0))
    return p


def pit_floor(name):
    p = Part(name, 49)
    p.prism([(math.cos(a) * 0.1, -math.sin(a) * 0.06) for a in [i * math.tau / 10 for i in range(10)]], FOOT / 2, -0.004,
            PLAIN, srgb(0x6A5E50))
    p.mound(0.02, -0.01, 0.025, 0.02, 0.012, RUBBLE, RED_ORE, rings=2, n=7, y0=-0.006)
    return p


def conveyor(name, length=0.36, rise=0.16, seed=53):
    """A steel belt conveyor along +X climbing from x = -length/2 to +length/2, on lattice trestles."""
    p = Part(name, seed)
    x0, x1 = -length / 2, length / 2
    def y_at(x):
        return 0.02 + rise * (x - x0) / length
    p.hull([(x, y_at(x) + dy, z) for x in (x0, x1) for dy in (0.0, 0.012) for z in (-0.014, 0.014)], PLAIN, STEEL_DARK)
    p.hull([(x, y_at(x) + 0.012, z) for x in (x0, x1) for z in (-0.011, 0.011)] +
           [(x, y_at(x) + 0.016, z) for x in (x0, x1) for z in (-0.011, 0.011)], PLAIN, srgb(0x2A2826))
    p.hull([(x, y_at(x) + 0.016, z) for x in (x0 + 0.02, x1 - 0.03) for z in (-0.008, 0.008)] +
           [(x, y_at(x) + 0.024, 0.0) for x in (x0 + 0.02, x1 - 0.03)], RUBBLE, RED_ORE)
    for k in range(4):
        x = x0 + 0.04 + k * (length - 0.08) / 3
        for sz in (-1, 1):
            p.beam((x - 0.01, FOOT, sz * 0.016), (x, y_at(x), sz * 0.014), 0.005, PLAIN, GREEN_STEEL)
            p.beam((x + 0.01, FOOT, sz * 0.016), (x, y_at(x), sz * 0.014), 0.005, PLAIN, GREEN_STEEL)
    p.box(x1 - 0.02, x1 + 0.02, y_at(x1) - 0.02, y_at(x1) + 0.025, -0.02, 0.02, PLAIN, GREEN_STEEL, bevel=0.0015)
    return p


def plant(name, w=0.16, d=0.1, wall=0.11, seed=59):
    """A corrugated processing shed: steel walls with ribs, a gable roof, a band of windows and a roller door."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    p.box(-hw - 0.006, hw + 0.006, FOOT, 0.01, -hd - 0.006, hd + 0.006, ASHLAR, CONCRETE, bevel=0.002)
    with p.walls():
        p.box(-hw, hw, 0.01, wall, -hd, hd, WOOD, GREEN_STEEL, bevel=0.0015)
    for k in range(9):  # vertical ribs on the front
        x = -hw + (k + 0.5) * w / 9
        if -hw * 0.6 - 0.002 < x < -hw * 0.05 + 0.002:
            continue  # the roller door
        p.box(x - 0.0015, x + 0.0015, 0.01, wall, hd, hd + 0.002, PLAIN, shade(GREEN_STEEL, 0.75))
    p.cut(-hw * 0.6, -hw * 0.05, 0.01, 0.07, hd - 0.008, hd + 0.02, PLAIN, srgb(0x4A4E52))
    for k in range(4):
        x = hw * 0.15 + k * 0.016
        p.cut(x, x + 0.011, wall - 0.035, wall - 0.016, hd - 0.006, hd + 0.02, PLAIN, GLASS)
    top = wall + 0.04
    for sz in (-1, 1):
        edge = [(sz * (hd + 0.01), wall - 0.006), (0.0, top)]
        p.hull([(x, y - k, z) for x in (-hw - 0.008, hw + 0.008) for (z, y) in edge for k in (0.0, 0.006)], PLAIN,
               STEEL, bevel=0.001)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (hw - 0.004), sx * hw))
        p.hull([(x, y, z) for x in (x0, x1) for (y, z) in ((wall - 0.002, -hd), (wall - 0.002, hd), (top - 0.004, 0))],
               WOOD, GREEN_STEEL)
    return p


def silos(name, seed=61):
    p = Part(name, seed)
    for k, x in enumerate((-0.035, 0.0, 0.035)):
        p.drum(x, 0, 0.017, 0.017, FOOT, 0.17, PLAIN, srgb(0xD4D2CC), n=10)
        p.cone(x, 0, 0.018, 0.17, 0.192, PLAIN, STEEL, n=10)
        for y in (0.05, 0.1, 0.15):
            p.drum(x, 0, 0.0178, 0.0178, y - 0.002, y + 0.002, PLAIN, STEEL_DARK, n=10)
    p.box(-0.05, 0.05, 0.19, 0.2, -0.006, 0.006, PLAIN, STEEL_DARK)
    return p


def haul_truck(name, seed=67):
    """A big yellow dump truck facing +X: cab on the left of the bonnet, a tipping body heaped with ore, huge tyres."""
    p = Part(name, seed)
    for x in (-0.04, 0.045):
        for sz in (-1, 1):
            p.hull([(x + math.cos(a) * 0.024, 0.024 + math.sin(a) * 0.024, sz * zz)
                    for a in [i * math.tau / 10 for i in range(10)] for zz in (0.022, 0.042)], PLAIN, TYRE)
            p.hull([(x + math.cos(a) * 0.012, 0.024 + math.sin(a) * 0.012, sz * 0.0425)
                    for a in [i * math.tau / 6 for i in range(6)]] +
                   [(x, 0.024, sz * 0.045)], PLAIN, YELLOW_DARK)
    p.box(-0.075, 0.075, 0.03, 0.045, -0.03, 0.03, PLAIN, YELLOW_DARK, bevel=0.0015)
    with p.walls():
        p.hull([(-0.08, 0.045, -0.04), (-0.08, 0.045, 0.04), (0.035, 0.045, -0.04), (0.035, 0.045, 0.04),
                (-0.085, 0.09, -0.044), (-0.085, 0.09, 0.044), (0.04, 0.1, -0.044), (0.04, 0.1, 0.044)], PLAIN, YELLOW,
               bevel=0.002)
    p.cut(-0.075, 0.032, 0.06, 0.12, -0.037, 0.037, PLAIN, YELLOW_DARK)
    p.mound(-0.02, 0.0, 0.05, 0.034, 0.105, RUBBLE, RED_ORE, rings=2, n=8, y0=0.06)
    p.box(0.045, 0.085, 0.045, 0.08, -0.03, 0.03, PLAIN, YELLOW, bevel=0.002)  # bonnet and cab
    p.box(0.045, 0.072, 0.08, 0.108, -0.03, 0.0, PLAIN, YELLOW, bevel=0.002)
    p.box(0.07, 0.0735, 0.084, 0.104, -0.027, -0.003, PLAIN, GLASS)
    p.box(0.084, 0.087, 0.05, 0.075, -0.026, 0.026, PLAIN, srgb(0x3A3A3A))
    return p


def site_hut(name, seed=71):
    p = Part(name, seed)
    with p.walls():
        p.box(-0.03, 0.03, FOOT / 2, 0.04, -0.018, 0.018, PLAIN, srgb(0xE4E0D6), bevel=0.002)
    p.cut(-0.02, -0.008, 0.02, 0.032, 0.012, 0.03, PLAIN, GLASS)
    p.cut(0.005, 0.017, 0.004, 0.034, 0.012, 0.03, PLAIN, srgb(0x6A7078))
    p.box(-0.032, 0.032, 0.04, 0.044, -0.02, 0.02, PLAIN, STEEL_DARK)
    return p


def modern_mine():
    return [
        at(open_pit("pit"), 0.12, -0.3),
        at(pit_floor("ground_pit"), 0.12, -0.3),
        at(conveyor("conveyor"), -0.16, -0.08, -0.75),
        at(plant("plant"), -0.46, 0.16, -0.6),
        at(silos("silo"), -0.44, -0.26),
        at(haul_truck("truck"), 0.3, 0.32, 0.45),
        at(spoil("ore", r=0.06, h=0.05, tint=RED_ORE, seed=73), 0.54, 0.02),
        at(spoil("ore_b", r=0.05, h=0.04, tint=ORE, seed=74), -0.06, 0.42),
        at(site_hut("hut"), 0.02, 0.2, 0.1),
    ]


# --- the depleted mine ----------------------------------------------------------------------------------------------

def collapsed_adit(name, seed=79):
    """The ancient mine's tunnel mouth, abandoned: grey timbers, a sagging lintel, planks nailed across and grass on
    the rock."""
    p = Part(name, seed)
    outcrop(p, 0.16, 0.13, 0.15, tint=srgb(0xA8A496))
    z = 0.075
    portal(p, z, tint=OLD, tint_dark=OLD_DARK)
    for k, (y, tilt) in enumerate(((0.02, 0.15), (0.045, -0.2), (0.068, 0.1))):  # planks across the mouth
        p.hull([(x, y + tilt * x + dy, z + 0.008 + dz) for x in (-0.05, 0.05) for dy in (0.0, 0.012)
                for dz in (0.0, 0.004)], WOOD, OLD if k % 2 else OLD_DARK)
    for i in range(10):
        a = math.pi * (0.1 + 0.8 * p.random.random())
        r = 0.12 * p.random.random()
        x, zz = -math.cos(a) * r, -0.05 - math.sin(a) * r * 0.6
        p.cone(x, zz, 0.014, 0.1 + 0.03 * p.random.random(), 0.15 + 0.03 * p.random.random(), PLAIN,
               GRASS if i % 2 else GRASS_DARK, n=4)
    return p


def tipped_cart(name):
    """An ore cart lying on its side with a wheel gone."""
    p = cart(name, tipped=True, seed=83)
    return p


def depleted_mine():
    tipped = tipped_cart("cart")
    return [
        at(collapsed_adit("adit"), 0.0, -0.22),
        at(rails("ground_rails", length=0.18, broken=True, seed=85), 0.0, -0.06),
        at(tipped, 0.24, 0.28, -1.2),
        at(spoil("spill", r=0.035, h=0.018, seed=86), 0.24, 0.42),
        at(spoil("spoil", r=0.07, h=0.045, tint=srgb(0x7A7468), seed=87, grass=True), 0.44, -0.1),
        at(lean_to("shed", ruined=True), -0.42, 0.0, 0.35),
        at(spoil("spoil_b", r=0.05, h=0.03, tint=srgb(0x7A7468), seed=88, grass=True), -0.3, 0.4),
    ]


MODELS = {
    "improvement_improvement_mine": mine,
    "improvement_improvement_quarry": quarry,
    "improvement_improvement_shaft_mine": shaft_mine,
    "improvement_improvement_modern_mine": modern_mine,
    "depleted_mine": depleted_mine,
}
