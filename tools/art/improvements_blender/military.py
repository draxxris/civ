"""Forts, bunkers and the future command base.

Reference: tools/art/sources/improvements/military/reference.png. A square stone fort with crenellated,
buttressed curtain walls, corner towers (round here, square in the reference) under red tiled cones, a turreted
gatehouse with a timber gate and a flag, and the wrecks that stand in for its lost parts in disrepair; a concrete pillbox
ringed with sandbags beside a timber-revetted trench, dragon's teeth and a lattice radar mast; and an angular white
composite command block with glowing teal light bands, a glazed deck, twin-barrel turrets, a dish and a landing pad.
"""
from __future__ import annotations

import math

from . import kit_town as KIT
from .kit_farm import cover
from .kit_town import (ASHLAR, FOOT, GLOW, PLAIN, PLASTER, RUBBLE, TILE, WOOD, Part, at, grey, shade, srgb)

STONE = srgb(0xD8D2C6)  # rubble tints
STONE_TOP = srgb(0xE8E2D6)
STONE_DARK = srgb(0xB8B2A6)
WALK = srgb(0xF6F2EA)  # ashlar tints for the paving the garrison walks on: worn smooth and pale
ROOF = srgb(0xE8A890)  # on the clay tile texture: a brighter red
TIMBER = srgb(0x9A7A5E)
TIMBER_DARK = srgb(0x6E5442)
DARK = srgb(0x100C0A)
IRON = srgb(0x3E3E42)
FLAG = srgb(0xB8302A)
FLAG_GOLD = srgb(0xE0B840)
FIRE = srgb(0xFFA040)
CONCRETE = srgb(0xD6D2C8)  # ashlar tints for poured concrete
CONCRETE_DARK = srgb(0xB4B0A6)
SANDBAG = srgb(0xC8B48A)
SANDBAG_DARK = srgb(0xA8946C)
EARTH = srgb(0x7A5E40)
TRENCH = srgb(0x3A2C20)
STEEL = srgb(0x5A5E62)
COMPOSITE = srgb(0xE6E9EB)
COMPOSITE_GREY = srgb(0xB8BEC4)
COMPOSITE_DARK = srgb(0x6E767E)
TEAL = srgb(0x3FE0D0)
GLASS = srgb(0x1E3A48)
PAD = srgb(0x50565C)
HAZARD = srgb(0xE0B030)
WHITE_MARK = srgb(0xE6E6E0)

DEEP = -0.1  # walls and towers reach this deep so they stay seated on hills


# --- the fort -------------------------------------------------------------------------------------------------------

WALL_H, WALL_T = 0.07, 0.024
CHARRED = srgb(0x2A2420)


def merlons(p: Part, x0, x1, y, z0, z1, pitch=0.03, kind=RUBBLE, tint=STONE):
    """A parapet from x0 to x1 between z0 and z1: a low breast wall with merlons on it, each a little off the next in
    height so the line is not ruled."""
    p.box(x0, x1, y, y + 0.006, z0, z1, kind, tint, top=STONE_TOP)
    n = max(2, round((x1 - x0) / pitch))
    step = (x1 - x0) / n
    for i in range(n):
        cx = x0 + (i + 0.5) * step
        p.box(cx - step * 0.3, cx + step * 0.3, y + 0.006, y + 0.017 + p.random.uniform(-0.0012, 0.0012), z0, z1, kind,
              shade(tint, p.random.uniform(0.93, 1.05)), top=STONE_TOP, taper=0.0008)


def battered(p: Part, x0, x1, y0, y1, foot, head, kind, tint, top=None, bevel=0.0):
    """A wall along X from y0 to y1, leaning in on both faces: half as thick as foot at the bottom, head at the top."""
    return p.hull([(x, y, sz * half) for x in (x0, x1) for (y, half) in ((y0, foot), (y1, head)) for sz in (-1, 1)],
                  kind, tint, top, bevel)


def curtain(p: Part, x0, x1):
    """A stretch of crenellated curtain wall from x0 to x1, its outer face toward +Z: a battered plinth and wall, a
    paved wall-walk, a parapet with merlons outside and a kerb inside."""
    ht = WALL_T / 2
    battered(p, x0, x1, DEEP, 0.018, ht + 0.011, ht + 0.006, RUBBLE, STONE_DARK, top=STONE_TOP, bevel=0.003)
    battered(p, x0, x1, 0.018, WALL_H - 0.006, ht + 0.004, ht, RUBBLE, STONE)
    # The wall-walk: smooth pale flags, worn by the patrols, on a course that juts out over the wall.
    p.box(x0, x1, WALL_H - 0.006, WALL_H, -ht - 0.003, ht + 0.004, ASHLAR, STONE_DARK, top=WALK, bevel=0.0015)
    merlons(p, x0, x1, WALL_H, ht - 0.004, ht + 0.004)
    p.box(x0, x1, WALL_H, WALL_H + 0.004, -ht - 0.003, -ht + 0.003, RUBBLE, STONE, top=STONE_TOP)


def buttress(p: Part, x):
    """A sloping buttress against the outer face at x."""
    ht = WALL_T / 2
    p.hull([(x + sx * w, y, z) for sx in (-1, 1)
            for (w, y, z) in ((0.009, DEEP, ht), (0.009, DEEP, ht + 0.02), (0.009, 0.02, ht + 0.018),
                              (0.006, WALL_H - 0.016, ht + 0.003), (0.006, WALL_H - 0.016, ht))],
           RUBBLE, STONE_DARK, bevel=0.002)


def wall_segment(name, length, seed=1):
    """A crenellated stone curtain wall along X, its outer face toward +Z, buttressed where it is long."""
    p = Part(name, seed)
    hl = length / 2
    curtain(p, -hl, hl)
    for k in range(round(length / 0.12)):
        buttress(p, (k + 0.5) * length / round(length / 0.12) - hl)
    return p


def breached_wall(name, length, gap, seed=1):
    """The same wall breached between the two x of gap: the ends of the standing stretches step down ragged toward the
    breach, a slab of the wall lies where it fell outward, and the stones have spilled down both sides."""
    p = Part(name, seed)
    hl, ht = length / 2, WALL_T / 2
    g0, g1 = gap
    steps = 4
    for x_end, x_gap in ((-hl, g0), (hl, g1)):
        run = 0.014 * steps * (1 if x_gap > x_end else -1)
        if abs(x_gap - run - x_end) > 0.02:
            curtain(p, *sorted((x_end, x_gap - run)))
        for k in range(steps):  # the ragged end: courses stepping down into the breach
            xa, xb = sorted((x_gap - run * (steps - k) / steps, x_gap - run * (steps - k - 1) / steps))
            top = WALL_H * (0.86 - 0.21 * k) + p.random.uniform(-0.005, 0.005)
            battered(p, xa, xb, DEEP, top, ht + 0.008, ht + p.random.uniform(-0.002, 0.001), RUBBLE,
                     shade(STONE, p.random.uniform(0.85, 1.0)), top=STONE_DARK)
    # What is left of the plinth across the breach, under the spill.
    battered(p, g0, g1, DEEP, 0.008, ht + 0.011, ht + 0.007, RUBBLE, STONE_DARK)
    mid, width = (g0 + g1) / 2, g1 - g0
    p.mound(mid, 0.016, width * 0.62, 0.05, 0.022, RUBBLE, STONE_DARK, y0=DEEP, rough=0.3)
    p.mound(mid + width * 0.1, -0.012, width * 0.45, 0.03, 0.014, RUBBLE, STONE_DARK, y0=DEEP, rough=0.3)
    # The fallen slab, face down on the spill, its merlons still on it.
    with p.place(mid - width * 0.08, 0.04, yaw=math.pi / 2 + 0.2, y=0.016, roll=-1.25):
        p.box(-0.003, 0.021, -0.004, 0.04, -width * 0.3, width * 0.3, RUBBLE, STONE, top=STONE_TOP)
        for k in (-1, 0, 1):
            p.box(0.013, 0.021, 0.04, 0.05, k * width * 0.2 - 0.008, k * width * 0.2 + 0.008, RUBBLE, STONE)
    for _ in range(18):  # loose stones, thrown furthest on the outside
        x = mid + p.random.uniform(-0.6, 0.6) * width
        z = p.random.uniform(-0.04, 0.085)
        size = p.random.uniform(0.005, 0.012)
        p.rock(x, max(0.0, 0.02 - abs(z - 0.01) * 0.4) + size * 0.3, z, size, RUBBLE, STONE)
    return p


TOWER_R = 0.043
SIDES = 12
FACE = math.pi / SIDES  # turns the drums so a flat face looks along each axis


def tower(name, h=0.13, seed=1):
    """A round corner tower: a spreading battered base, arrow slits cut into four faces, a string course, and a
    parapet with merlons carried out on a flaring corbel course. Its roof is a part of its own (tower_roof)."""
    p = Part(name, seed)
    r = TOWER_R
    p.drum(0, 0, r + 0.016, r + 0.004, DEEP, 0.034, RUBBLE, STONE_DARK, n=SIDES, phase=FACE, bevel=0.002)
    with p.walls():
        p.drum(0, 0, r + 0.004, r, 0.034, h - 0.012, RUBBLE, STONE, n=SIDES, phase=FACE)
    for k in range(4):
        with p.place(yaw=k * math.pi / 2):
            p.cut(-0.003, 0.003, 0.06, 0.095, r - 0.014, r + 0.01, PLAIN, DARK)
            p.cut(-0.008, 0.008, 0.075, 0.08, r - 0.01, r + 0.01, PLAIN, DARK)
    p.drum(0, 0, r + 0.004, r + 0.004, 0.044, 0.049, RUBBLE, STONE_DARK, n=SIDES, phase=FACE, top=STONE_TOP)
    p.drum(0, 0, r, r + 0.009, h - 0.012, h - 0.002, RUBBLE, STONE_DARK, n=SIDES, phase=FACE)
    p.drum(0, 0, r + 0.009, r + 0.009, h - 0.002, h + 0.008, RUBBLE, STONE, n=SIDES, phase=FACE, top=WALK)
    for k in range(SIDES):
        with p.place(yaw=k * math.tau / SIDES):
            p.box(-0.007, 0.007, h + 0.008, h + 0.02 + p.random.uniform(-0.001, 0.001), r - 0.001, r + 0.0085, RUBBLE,
                  shade(STONE, p.random.uniform(0.93, 1.05)), top=STONE_TOP, taper=0.0008)
    return p


def tower_roof(name, h=0.13, seed=1):
    """A tower's red tiled cone, standing inside its ring of merlons, with an iron finial."""
    p = Part(name, seed)
    r = TOWER_R
    p.drum(0, 0, r - 0.004, r - 0.004, h + 0.004, h + 0.014, WOOD, TIMBER_DARK, n=SIDES, phase=FACE)
    p.cone(0, 0, r + 0.001, h + 0.013, h + 0.095, TILE, ROOF, n=SIDES, phase=FACE)
    p.cone(0, 0, 0.005, h + 0.09, h + 0.108, PLAIN, IRON, n=4, phase=math.pi / 4)
    return p


def tower_roof_wreck(name, h=0.13, seed=1):
    """What is left of a burnt tower roof: charred rafters still leaning together, a few courses of tile hanging on
    one side."""
    p = Part(name, seed)
    r = TOWER_R - 0.002
    ring = [(x, h + 0.01, z) for x, z in KIT.ngon(r, SIDES, FACE)]
    apex = (0.008, h + 0.07, -0.006)
    for k in (0, 2, 3, 5, 7, 8, 10):
        p.beam(ring[k], apex if k % 2 == 0 else tuple(a + (b - a) * 0.6 for a, b in zip(ring[k], apex)), 0.0035,
               WOOD, CHARRED)
    for k in (7, 8):  # the tiles left on the lee side, up to a broken edge
        a, b = ring[k], ring[k + 1]
        cut = [tuple(q + (c - q) * f for q, c in zip(end, apex)) for end, f in ((b, 0.55), (a, 0.4))]
        p.panel([a, b, *cut], TILE, shade(ROOF, 0.7), thick=0.004)
    return p


def tower_flag(name, h=0.13, seed=2):
    """The flag on a tower's roof, a part of its own so a fort in disrepair can strike it."""
    p = Part(name, seed)
    top = h + 0.1
    p.box(-0.0018, 0.0018, top - 0.01, top + 0.08, -0.0018, 0.0018, PLAIN, IRON)
    p.panel([(0.002, top + 0.078, 0.0), (0.07, top + 0.066, 0.0), (0.05, top + 0.055, 0.0), (0.066, top + 0.042, 0.0),
             (0.002, top + 0.045, 0.0)], PLAIN, FLAG, thick=0.003)
    p.panel([(0.016, top + 0.066, 0.0), (0.026, top + 0.06, 0.0), (0.016, top + 0.054, 0.0), (0.008, top + 0.06, 0.0)],
            PLAIN, FLAG_GOLD, thick=0.0045)
    return p


def gatehouse(name):
    """A gate tower facing +Z between two round turrets under tiled caps: an arched passage cut through, a timber
    gate with iron straps set back in it, a portcullis slot, battlements, red banners either side and two braziers."""
    p = Part(name, 3)
    hw, d, h = 0.064, 0.04, 0.115
    p.box(-hw - 0.008, hw + 0.008, DEEP, 0.018, -d - 0.008, d + 0.008, RUBBLE, STONE_DARK, top=STONE_TOP, taper=0.003,
          bevel=0.003)
    with p.walls():
        p.box(-hw, hw, 0.018, h, -d, d, RUBBLE, STONE, taper=0.002)
    gw, gh = 0.026, 0.06
    p.cut(-gw, gw, 0.0, gh, -d - 0.01, d + 0.01, PLAIN, shade(STONE_DARK, 0.5))
    p.cut_hull([(math.cos(a) * gw, gh + math.sin(a) * gw * 0.8, z) for a in [i * math.pi / 8 for i in range(9)]
                for z in (-d - 0.01, d + 0.01)], PLAIN, shade(STONE_DARK, 0.5))
    p.box(-gw, gw, 0.014, gh + 0.012, d - 0.022, d - 0.016, WOOD, TIMBER, bevel=0.001)
    for y in (0.03, 0.06):
        p.box(-gw, gw, y, y + 0.004, d - 0.016, d - 0.014, PLAIN, IRON)
    p.box(-0.0015, 0.0015, 0.014, gh + 0.012, d - 0.016, d - 0.0145, PLAIN, IRON)
    for k in range(5):  # the portcullis, raised, its teeth just showing under the arch
        x = -gw + (k + 0.5) * 2 * gw / 5
        p.box(x - 0.0018, x + 0.0018, gh + 0.004, gh + gw * 0.7, d - 0.008, d - 0.005, PLAIN, IRON)
    p.box(-hw - 0.004, hw + 0.004, h - 0.004, h + 0.006, -d - 0.004, d + 0.004, ASHLAR, STONE_DARK, top=WALK,
          bevel=0.0015)
    merlons(p, -hw + 0.012, hw - 0.012, h + 0.006, d - 0.004, d + 0.004)
    merlons(p, -hw - 0.004, hw + 0.004, h + 0.006, -d - 0.004, -d + 0.004)
    for sx in (-1, 1):
        x = sx * (gw + 0.016)
        p.panel([(x - 0.01, h - 0.014, d + 0.002), (x + 0.01, h - 0.014, d + 0.002), (x + 0.01, h - 0.06, d + 0.002),
                 (x, h - 0.07, d + 0.002), (x - 0.01, h - 0.06, d + 0.002)], PLAIN, FLAG, thick=0.002)
        p.panel([(x, h - 0.03, d + 0.0035), (x + 0.005, h - 0.039, d + 0.0035), (x, h - 0.048, d + 0.0035),
                 (x - 0.005, h - 0.039, d + 0.0035)], PLAIN, FLAG_GOLD, thick=0.0015)
        # The flanking turret: round, battered at the foot, corbelled out under a tiled cap.
        tx, tz, tr = sx * (hw + 0.004), d + 0.002, 0.021
        p.drum(tx, tz, tr + 0.009, tr + 0.002, DEEP, 0.03, RUBBLE, STONE_DARK, n=10, bevel=0.002)
        p.drum(tx, tz, tr + 0.002, tr, 0.03, h + 0.006, RUBBLE, STONE, n=10)
        p.drum(tx, tz, tr, tr + 0.005, h + 0.006, h + 0.014, RUBBLE, STONE_DARK, n=10)
        p.drum(tx, tz, tr + 0.005, tr + 0.005, h + 0.014, h + 0.024, RUBBLE, STONE, n=10, top=STONE_TOP)
        p.cone(tx, tz, tr + 0.009, h + 0.024, h + 0.075, TILE, ROOF, n=10)
        bx = sx * (hw + 0.04)
        p.box(bx - 0.008, bx + 0.008, DEEP, 0.03, d + 0.018, d + 0.034, RUBBLE, STONE_DARK, taper=0.0015, bevel=0.0015)
        p.drum(bx, d + 0.026, 0.006, 0.01, 0.03, 0.04, PLAIN, IRON, n=8)
        p.cone(bx, d + 0.026, 0.008, 0.038, 0.055, GLOW, FIRE, n=5)
    return p


HALL_W, HALL_D, HALL_H = 0.12, 0.07, 0.06


def keep_house(name, seed=5):
    """A timber hall inside the walls under a plank roof."""
    p = Part(name, seed)
    w, d, h = HALL_W, HALL_D, HALL_H
    p.box(-w / 2 - 0.004, w / 2 + 0.004, FOOT, 0.01, -d / 2 - 0.004, d / 2 + 0.004, RUBBLE, STONE_DARK)
    with p.walls():
        p.box(-w / 2, w / 2, 0.01, h, -d / 2, d / 2, PLASTER, srgb(0xE8D8B8), bevel=0.0015)
    p.cut(-0.01, 0.01, 0.01, 0.042, d / 2 - 0.006, d / 2 + 0.02, WOOD, TIMBER_DARK)
    for x in (-w / 2, -w / 6, w / 6, w / 2):
        p.box(x - 0.003, x + 0.003, 0.01, h, d / 2 - 0.002, d / 2 + 0.002, WOOD, TIMBER_DARK)
    for sz in (-1, 1):
        edge = [(sz * (d / 2 + 0.012), h - 0.006), (0.0, h + 0.045)]
        p.hull([(x, y - k, z) for x in (-w / 2 - 0.01, w / 2 + 0.01) for (z, y) in edge for k in (0.0, 0.006)], WOOD,
               srgb(0x8A6A50), bevel=0.0012)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (w / 2 - 0.004), sx * w / 2))
        p.hull([(x, y, z) for x in (x0, x1) for (y, z) in ((h - 0.002, -d / 2), (h - 0.002, d / 2), (h + 0.041, 0))],
               WOOD, TIMBER)
    return p


def burnt_hall(name, seed=5):
    """The same hall burnt out: its footing, smoke-blackened wall stubs of uneven height, a gable end still standing,
    and the charred roof timbers fallen in on a heap of ash."""
    p = Part(name, seed)
    w, d, h = HALL_W, HALL_D, HALL_H
    soot = srgb(0x8E8274)
    p.box(-w / 2 - 0.004, w / 2 + 0.004, FOOT, 0.01, -d / 2 - 0.004, d / 2 + 0.004, RUBBLE, STONE_DARK)
    for sz in (-1, 1):  # the long walls, in broken lengths
        x, z0, z1 = -w / 2, *sorted((sz * (d / 2 - 0.004), sz * d / 2))
        while x < w / 2 - 0.001:
            run = min(p.random.uniform(0.015, 0.03), w / 2 - x)
            p.box(x, x + run, 0.01, 0.01 + h * p.random.uniform(0.15, 0.7), z0, z1, PLASTER,
                  shade(soot, p.random.uniform(0.7, 1.0)))
            x += run
    p.hull([(x, y, z) for x in (-w / 2, -w / 2 + 0.004) for (y, z) in ((0.01, -d / 2), (0.01, d / 2), (h, -d / 2),
                                                                       (h * 0.7, d / 2), (h + 0.036, -0.004))],
           PLASTER, soot)
    p.box(w / 2 - 0.004, w / 2, 0.01, 0.01 + h * 0.4, -d / 2, d / 2, PLASTER, shade(soot, 0.8))
    p.mound(0.0, 0.0, w * 0.4, d * 0.36, 0.014, PLAIN, shade(CHARRED, 1.6), y0=0.005, rough=0.3)
    for k in range(7):  # rafters and the ridge beam, where they came down
        x = -w / 2 + 0.012 + k * (w - 0.024) / 6 + p.random.uniform(-0.004, 0.004)
        sz = 1 if k % 2 else -1
        p.beam((x, 0.014 + p.random.uniform(0.0, 0.006), sz * p.random.uniform(0.0, 0.012)),
               (x + p.random.uniform(-0.012, 0.012), p.random.uniform(0.02, 0.05), -sz * (d / 2 - 0.004)), 0.004, WOOD,
               CHARRED)
    p.beam((-w / 2 + 0.004, h + 0.03, -0.004), (w * 0.2, 0.018, 0.01), 0.005, WOOD, CHARRED)
    return p


# The walls a fort in disrepair has lost, each to the breach (the two x along it) that stands in its place.
BREACHES = {"wall_left_f": (-0.07, 0.035), "wall_front_r": (-0.03, 0.06)}
BURNT_ROOF = 2  # the tower whose roof has burnt


def fort():
    s = 0.46  # world half side of the square ring
    side = s / 2  # authored length of half a side wall (world length s)
    gate = 0.14  # world half width of the gatehouse
    front = (s - gate) / 2
    parts = []

    def wall(name, length, x, z, yaw, seed):
        parts.append(at(wall_segment(name, length, seed), x, z, yaw))
        if name in BREACHES:
            parts.append(at(breached_wall(name + "_breach", length, BREACHES[name], seed), x, z, yaw))

    # Each wall is turned so its outer face (+Z as built) looks away from the yard.
    for seed, (name, x, z, yaw) in enumerate((
            ("wall_back_l", -s / 2, -s, math.pi), ("wall_back_r", s / 2, -s, math.pi),
            ("wall_left_b", -s, -s / 2, -math.pi / 2), ("wall_left_f", -s, s / 2, -math.pi / 2),
            ("wall_right_b", s, -s / 2, math.pi / 2), ("wall_right_f", s, s / 2, math.pi / 2))):
        wall(name, side + 0.01, x, z, yaw, seed + 11)
    # The front walls run from the gatehouse to the corner towers, overlapping both a little so they meet.
    for sx in (-1, 1):
        wall(f"wall_front_{'lr'[sx > 0]}", front + 0.01, sx * (gate + s) / 2, s, 0.0, 20 + sx)
    # The two towers at the back stand taller than those flanking the gate front.
    heights = (0.15, 0.15, 0.125, 0.125)
    for i, (x, z) in enumerate(((-s, -s), (s, -s), (-s, s), (s, s))):
        parts.append(at(tower(f"tower_{i}", heights[i], seed=i + 1), x, z))
        parts.append(at(tower_roof(f"roof_{i}", heights[i], seed=i + 1), x, z))
    parts.append(at(tower_roof_wreck(f"roof_{BURNT_ROOF}_wreck", heights[BURNT_ROOF]), -s, s))
    parts.append(at(tower_flag("flag", heights[1]), s, -s))
    # The yard, churned to mud by the garrison: square, reaching under the walls, out through the gate a little.
    inner = s - 0.06
    parts.append(cover("cover_mud", "mud", lambda a: inner / max(abs(math.cos(a)), abs(math.sin(a))), tile=0.6,
                       rings=4, feather=0.06, seed=4))
    parts.append(at(gatehouse("gatehouse"), 0.0, s))
    parts.append(at(keep_house("hall"), -0.12, -0.18, 0.0))
    parts.append(at(keep_house("hall_b", seed=6), 0.2, -0.05, math.pi / 2))
    parts.append(at(burnt_hall("hall_b_burnt", seed=6), 0.2, -0.05, math.pi / 2))
    return parts


# --- the bunker -----------------------------------------------------------------------------------------------------

def sandbags(p: Part, points, rows=2, r=0.0):
    """Sandbags laid along a polyline of (x, z) points, rows high, alternate bags offset."""
    for row in range(rows):
        y = r + row * 0.0105
        for (x0, z0), (x1, z1) in zip(points, points[1:]):
            length = math.hypot(x1 - x0, z1 - z0)
            n = max(1, round(length / 0.027))
            yaw = math.atan2(-(z1 - z0), x1 - x0)
            for k in range(n):
                t = (k + 0.5 + (0.5 if row % 2 else 0)) / n
                if t > 1:
                    continue
                cx, cz = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
                with p.place(cx, cz, yaw=yaw, y=y):
                    p.hull([(-0.0135, 0.0, -0.008), (0.0135, 0.0, -0.008), (-0.0135, 0.0, 0.008), (0.0135, 0.0, 0.008),
                            (-0.011, 0.011, -0.0055), (0.011, 0.011, -0.0055), (-0.011, 0.011, 0.0055),
                            (0.011, 0.011, 0.0055), (-0.015, 0.005, 0.0), (0.015, 0.005, 0.0)],
                           PLAIN, SANDBAG if (k + row) % 2 else SANDBAG_DARK)


def pillbox(name, r=0.075, seed=7):
    """A squat octagonal concrete pillbox with firing slits cut into the front faces, a steel door, a slab roof
    with a sandbag ring and a periscope."""
    p = Part(name, seed)
    n = 8
    with p.walls():
        p.drum(0, 0, r * 1.06, r, FOOT, 0.06, ASHLAR, CONCRETE, n=n, phase=math.pi / 8, bevel=0.003)
    for k in (1, 2, 3):  # slits on the front faces
        a = math.pi / 8 + k * math.tau / n + math.pi / 8
        with p.place(yaw=math.pi / 2 - a):
            p.cut(-0.016, 0.016, 0.03, 0.039, r * 0.9 - 0.02, r + 0.03, PLAIN, DARK)
            p.box(-0.02, 0.02, 0.026, 0.03, r * 0.92, r * 0.98 + 0.006, ASHLAR, CONCRETE_DARK)
    p.drum(0, 0, r * 1.12, r * 1.1, 0.06, 0.072, ASHLAR, CONCRETE_DARK, n=n, phase=math.pi / 8, bevel=0.002)
    ring = [(math.cos(a) * r * 0.85, math.sin(a) * r * 0.85) for a in [i * math.tau / 12 for i in range(13)]]
    sandbags(p, ring, rows=1, r=0.072)
    p.drum(0, 0, 0.007, 0.007, 0.072, 0.1, PLAIN, STEEL, n=6)
    p.box(-0.006, 0.006, 0.095, 0.104, -0.002, 0.012, PLAIN, STEEL)
    return p


def trench(name, points, seed=11):
    """A zigzag trench: a dark cut floor with plank revetments and earth berms on both lips. Tilts with the ground."""
    p = Part(name, seed)
    for (x0, z0), (x1, z1) in zip(points, points[1:]):
        length = math.hypot(x1 - x0, z1 - z0) + 0.024
        yaw = math.atan2(-(z1 - z0), x1 - x0)
        with p.place((x0 + x1) / 2, (z0 + z1) / 2, yaw=yaw):
            p.box(-length / 2, length / 2, FOOT / 2, -0.004, -0.014, 0.014, PLAIN, TRENCH)
            for sz in (-1, 1):
                p.box(-length / 2, length / 2, -0.004, 0.012, sz * 0.014 - 0.002, sz * 0.014 + 0.002, WOOD, TIMBER)
                p.hull([(x, y, sz * z) for x in (-length / 2, length / 2)
                        for (y, z) in ((0.0, 0.016), (0.0, 0.04), (0.018, 0.02), (0.012, 0.03))], PLAIN, EARTH)
            for x in (-length / 3, 0.0, length / 3):
                for sz in (-1, 1):
                    p.box(x - 0.002, x + 0.002, -0.004, 0.016, sz * 0.016 - 0.002, sz * 0.016 + 0.002, WOOD, TIMBER_DARK)
    return p


def radar(name, seed=13):
    """A lattice mast on a concrete pad carrying a rectangular radar screen."""
    p = Part(name, seed)
    p.box(-0.03, 0.03, FOOT, 0.008, -0.03, 0.03, ASHLAR, CONCRETE, bevel=0.002)
    h = 0.17
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.beam((sx * 0.022, 0.008, sz * 0.022), (sx * 0.008, h, sz * 0.008), 0.004, PLAIN, STEEL)
    for k in range(4):
        y0, y1 = 0.01 + k * (h - 0.02) / 4, 0.01 + (k + 1) * (h - 0.02) / 4
        w0, w1 = 0.022 - 0.014 * y0 / h, 0.022 - 0.014 * y1 / h
        for sz in (-1, 1):
            p.beam((-w0, y0, sz * w0), (w1, y1, sz * w1), 0.0025, PLAIN, STEEL)
            p.beam((sz * w0, y0, -w0), (sz * w1, y1, w1), 0.0025, PLAIN, STEEL)
    for i in range(5):  # the screen: a grid of bars, tilted back
        y = h + 0.012 + i * 0.01
        p.beam((-0.035, y, 0.004 - i * 0.003), (0.035, y, 0.004 - i * 0.003), 0.003, PLAIN, IRON)
    for x in (-0.035, -0.012, 0.012, 0.035):
        p.beam((x, h + 0.012, 0.004), (x, h + 0.052, -0.008), 0.003, PLAIN, IRON)
    p.drum(0, 0, 0.008, 0.008, h - 0.004, h + 0.014, PLAIN, IRON, n=6)
    return p


def tank_traps(name, count=5, seed=17):
    """A row of concrete dragon's teeth: truncated pyramids."""
    p = Part(name, seed)
    for k in range(count):
        x = (k - (count - 1) / 2) * 0.05
        z = 0.012 * ((k % 2) * 2 - 1)
        p.box(x - 0.017, x + 0.017, FOOT / 2, 0.04, z - 0.017, z + 0.017, ASHLAR, CONCRETE, taper=0.012, bevel=0.002)
    return p


def sandbag_wall(name, n=6, seed=19):
    p = Part(name, seed)
    pts = [((k - n / 2) * 0.027, 0.02 * math.cos((k - n / 2) / n * math.pi)) for k in range(n + 1)]
    sandbags(p, pts, rows=2)
    return p


def bunker():
    return [
        at(pillbox("pillbox", r=0.08), -0.3, -0.32, 0.3),
        at(pillbox("pillbox_b", r=0.064, seed=8), 0.46, -0.1, -0.5),
        at(radar("radar"), 0.12, -0.56),
        at(trench("ground_trench", [(-0.11, 0.0), (-0.05, 0.035), (0.02, -0.01), (0.1, 0.03)]), -0.3, 0.42, -0.25),
        at(trench("ground_trench_b", [(-0.1, 0.02), (-0.03, -0.02), (0.04, 0.025), (0.1, -0.01)], seed=12), 0.28, 0.44,
           0.3),
        at(sandbag_wall("sandbags"), -0.56, 0.04, 1.3),
        at(sandbag_wall("sandbags_b", n=5, seed=20), 0.54, 0.3, -1.1),
        at(tank_traps("traps"), 0.0, 0.66),
    ]


# --- the future command base -----------------------------------------------------------------------------------------

def command(name, seed=23):
    """An angular armoured command block: a chamfered base with glowing teal bands, sloped armour, a recessed lit
    doorway on the front, and a glazed command deck on top under a slab roof with antennas."""
    p = Part(name, seed)
    w, d = 0.15, 0.1
    oct_ = lambda hw, hd, c: [(-hw + c, -hd), (hw - c, -hd), (hw, -hd + c), (hw, hd - c), (hw - c, hd), (-hw + c, hd),
                              (-hw, hd - c), (-hw, -hd + c)]
    with p.walls():
        p.prism(oct_(w, d, 0.03), FOOT, 0.05, PLAIN, COMPOSITE_GREY, bevel=0.002)
        p.prism(oct_(w, d, 0.03), 0.05, 0.085, PLAIN, COMPOSITE, shrink=0.86, bevel=0.002)
    p.cut(-0.022, 0.022, 0.0, 0.05, d - 0.016, d + 0.03, PLAIN, COMPOSITE_DARK)
    p.box(-0.02, 0.02, 0.002, 0.046, d - 0.015, d - 0.012, GLOW, shade(TEAL, 0.6))
    p.box(-0.0015, 0.0015, 0.002, 0.046, d - 0.012, d - 0.0105, PLAIN, COMPOSITE_DARK)
    for sx in (-1, 1):  # teal light bands
        p.box(sx * 0.04 - 0.03, sx * 0.04 + 0.03, 0.03, 0.036, d - 0.001, d + 0.003, GLOW, TEAL)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (w - 0.001), sx * (w + 0.003)))
        p.box(x0, x1, 0.03, 0.036, -d * 0.5, d * 0.5, GLOW, TEAL)
    # the deck: glazed band of panes under a slab roof
    dw, dd = w * 0.6, d * 0.62
    p.prism(oct_(dw, dd, 0.02), 0.085, 0.118, PLAIN, GLASS)
    for k in range(8):
        a = k * math.tau / 8
        x, z = math.cos(a) * dw * 1.01, math.sin(a) * dd * 1.01
        p.box(x - 0.002, x + 0.002, 0.085, 0.118, z - 0.002, z + 0.002, PLAIN, COMPOSITE_GREY)
    p.prism(oct_(dw + 0.008, dd + 0.008, 0.024), 0.118, 0.13, PLAIN, COMPOSITE, shrink=0.94, bevel=0.0015)
    p.box(-dw - 0.006, dw + 0.006, 0.112, 0.116, dd + 0.004, dd + 0.008, GLOW, TEAL)
    for x, h in ((-0.05, 0.08), (0.04, 0.05)):
        p.drum(x, -0.02, 0.003, 0.002, 0.13, 0.13 + h, PLAIN, COMPOSITE_DARK, n=5)
        p.box(x - 0.0035, x + 0.0035, 0.127 + h, 0.134 + h, -0.0235, -0.0165, GLOW, TEAL)
    return p


def turret(name, seed=29):
    """A turret pod: a hexagonal armoured base with a teal ring, a faceted head and twin barrels pointing +Z."""
    p = Part(name, seed)
    p.drum(0, 0, 0.05, 0.044, FOOT, 0.03, PLAIN, COMPOSITE_GREY, n=6, bevel=0.002)
    p.drum(0, 0, 0.0445, 0.0445, 0.024, 0.029, GLOW, TEAL, n=6)
    p.hull([(-0.03, 0.03, -0.03), (0.03, 0.03, -0.03), (-0.034, 0.03, 0.02), (0.034, 0.03, 0.02),
            (-0.024, 0.064, -0.024), (0.024, 0.064, -0.024), (-0.022, 0.058, 0.03), (0.022, 0.058, 0.03)],
           PLAIN, COMPOSITE, bevel=0.002)
    for sx in (-1, 1):
        p.beam((sx * 0.011, 0.046, 0.02), (sx * 0.011, 0.05, 0.09), 0.009, PLAIN, COMPOSITE_DARK)
        p.beam((sx * 0.011, 0.05, 0.088), (sx * 0.011, 0.0503, 0.096), 0.012, PLAIN, STEEL)
    p.box(-0.014, 0.014, 0.05, 0.056, 0.028, 0.031, GLOW, TEAL)
    return p


def dish(name, seed=31):
    """A satellite dish on a pylon, tilted toward the sky."""
    p = Part(name, seed)
    p.box(-0.03, 0.03, FOOT, 0.01, -0.03, 0.03, PLAIN, COMPOSITE_GREY, bevel=0.002)
    p.drum(0, 0, 0.012, 0.009, 0.01, 0.07, PLAIN, COMPOSITE, n=8)
    with p.place(y=0.085):
        r, depth = 0.06, 0.022
        tilt = math.radians(50)
        def q(x, y, z):  # tip the dish back about X
            return (x, 0.0 + y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt))
        rim = [(math.cos(a) * r, math.sin(a) * r) for a in [i * math.tau / 12 for i in range(12)]]
        p.hull([q(x, y, depth) for x, y in rim] + [q(0, 0, 0.0)] + [q(x * 0.5, y * 0.5, depth * 0.3) for x, y in rim],
               PLAIN, COMPOSITE)
        p.beam(q(0, 0, 0.0), q(0, 0, 0.06), 0.004, PLAIN, COMPOSITE_DARK)
        _, fy, fz = q(0, 0, 0.06)
        p.box(-0.005, 0.005, fy - 0.005, fy + 0.005, fz - 0.005, fz + 0.005, GLOW, TEAL)  # the feed horn
    return p


def landing_pad(name, r=0.12, seed=37):
    """An octagonal pad: dark deck, a white ring and an H, hazard-striped edge and teal corner lights. Tilts with the
    ground."""
    p = Part(name, seed)
    n = 8
    ring = [(math.cos(a) * r, math.sin(a) * r) for a in [math.pi / 8 + i * math.tau / n for i in range(n)]]
    p.prism([(x * 1.06, z * 1.06) for x, z in ring], FOOT / 2, 0.006, PLAIN, COMPOSITE_GREY)
    p.prism(ring, 0.006, 0.01, PLAIN, PAD)
    for i in range(16):  # the white ring, as short segments
        a0, a1 = i * math.tau / 16, (i + 0.8) * math.tau / 16
        rr = r * 0.72
        p.hull([(math.cos(a) * rr * k, y, math.sin(a) * rr * k) for a in (a0, a1) for k in (0.9, 1.0)
                for y in (0.0095, 0.0115)], PLAIN, WHITE_MARK)
    for x in (-0.03, 0.03):
        p.box(x - 0.006, x + 0.006, 0.0095, 0.0115, -0.04, 0.04, PLAIN, WHITE_MARK)
    p.box(-0.03, 0.03, 0.0095, 0.0115, -0.005, 0.005, PLAIN, WHITE_MARK)
    for x, z in ring:
        p.box(x * 0.94 - 0.005, x * 0.94 + 0.005, 0.01, 0.016, z * 0.94 - 0.005, z * 0.94 + 0.005, GLOW, TEAL)
    return p


def barrier(name, seed=41):
    """A low composite barrier in sections with teal running lights."""
    p = Part(name, seed)
    for k in range(-2, 3):
        x = k * 0.05
        p.box(x - 0.022, x + 0.022, FOOT / 2, 0.03, -0.012, 0.012, PLAIN, COMPOSITE_GREY, taper=0.004, bevel=0.002)
        p.box(x - 0.014, x + 0.014, 0.012, 0.018, 0.009, 0.0115, GLOW, TEAL)
    return p


def crates(name, seed=43):
    p = Part(name, seed)
    for x, z, s in ((0.0, 0.0, 0.016), (0.034, 0.004, 0.014), (0.016, -0.03, 0.013), (0.01, 0.0, 0.012)):
        y = 0.032 if s == 0.012 else 0.0
        p.box(x - s, x + s, y if y else FOOT / 2, y + 2 * s, z - s, z + s, PLAIN, COMPOSITE_DARK, bevel=0.0015)
        p.box(x - s * 0.6, x + s * 0.6, y + s * 0.9, y + s * 1.1, z + s, z + s + 0.0015, GLOW, TEAL)
    return p


def future_bunker():
    return [
        at(command("command"), 0.0, -0.38),
        at(dish("dish"), -0.5, -0.16, 0.6),
        at(turret("turret"), 0.5, 0.28, 0.4),
        at(turret("turret_b", seed=30), -0.46, 0.34, -0.4),
        at(landing_pad("ground_pad"), 0.48, -0.2),
        at(barrier("barrier"), 0.02, 0.62),
        at(crates("crates"), -0.2, 0.06, 0.3),
    ]


# A fort's walls are splashed with mud near the ground. In disrepair it strikes its flag, and a hall, a tower roof and
# two stretches of wall give way to their wrecks: the hall burnt out, the roof down to its rafters, the walls breached.
FORT_EXTRAS = {
    "splash": 1.0,
    "ruin": ",".join(["flag", "hall_b", f"roof_{BURNT_ROOF}", *BREACHES]),
    "wreck": ",".join(["hall_b_burnt", f"roof_{BURNT_ROOF}_wreck", *(f"{name}_breach" for name in BREACHES)]),
}

MODELS = {
    "improvement_improvement_fort": (fort, "tile", FORT_EXTRAS),
    "improvement_improvement_bunker": bunker,
    "improvement_improvement_future_bunker": future_bunker,
}
