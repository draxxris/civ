"""Forts, bunkers and the future command base.

Reference: tools/art/sources/improvements/military/reference.png. A square stone fort with crenellated curtain
walls, square corner towers under red pyramid roofs, a gatehouse with a timber gate and a flag; a concrete pillbox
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


def merlons(p: Part, x0, x1, y, z0, z1, pitch=0.026, kind=RUBBLE, tint=STONE):
    n = max(2, round((x1 - x0) / pitch))
    step = (x1 - x0) / n
    for i in range(n):
        cx = x0 + (i + 0.5) * step
        p.box(cx - step * 0.3, cx + step * 0.3, y, y + 0.016, z0, z1, kind, tint, top=STONE_TOP)


def wall_segment(name, length):
    """A crenellated stone curtain wall along X: a battered plinth, the wall, a wall-walk and merlons on the outer
    (+Z) and inner faces."""
    p = Part(name, int(length * 1000))
    hl, ht = length / 2, WALL_T / 2
    p.box(-hl, hl, DEEP, 0.014, -ht - 0.006, ht + 0.006, RUBBLE, STONE_DARK, top=STONE_TOP, bevel=0.002)
    p.box(-hl, hl, 0.014, WALL_H, -ht, ht, RUBBLE, STONE, top=STONE_TOP, bevel=0.0015)
    # The wall-walk: smooth pale flags, worn by the patrols.
    p.box(-hl, hl, WALL_H - 0.006, WALL_H, -ht - 0.003, ht + 0.003, ASHLAR, STONE_DARK, top=WALK)
    merlons(p, -hl, hl, WALL_H, ht - 0.006, ht + 0.003)
    merlons(p, -hl, hl, WALL_H, -ht - 0.003, -ht + 0.005)
    return p


TOWER_T, TOWER_H = 0.04, 0.13


def tower(name, seed=1):
    """A square corner tower: battered base, arrow slits cut into every face, a corbelled parapet and a red tiled
    pyramid roof."""
    p = Part(name, seed)
    t, h = TOWER_T, TOWER_H
    p.box(-t - 0.008, t + 0.008, DEEP, 0.02, -t - 0.008, t + 0.008, RUBBLE, STONE_DARK, top=STONE_TOP, bevel=0.002)
    with p.walls():
        p.box(-t, t, 0.02, h, -t, t, RUBBLE, STONE, bevel=0.0015)
    for k in range(4):
        with p.place(yaw=k * math.pi / 2):
            p.cut(-0.0035, 0.0035, 0.055, 0.09, t - 0.01, t + 0.01, PLAIN, DARK)
            p.cut(-0.008, 0.008, 0.07, 0.076, t - 0.006, t + 0.01, PLAIN, DARK)
    p.box(-t - 0.006, t + 0.006, h - 0.004, h + 0.008, -t - 0.006, t + 0.006, RUBBLE, STONE_DARK, top=STONE_TOP,
          bevel=0.0015)
    for k in range(4):  # corbels under the parapet
        with p.place(yaw=k * math.pi / 2):
            for x in (-t * 0.6, 0.0, t * 0.6):
                p.box(x - 0.004, x + 0.004, h - 0.014, h - 0.004, t, t + 0.005, RUBBLE, STONE_DARK)
    p.cone(0, 0, (t + 0.016) * math.sqrt(2), h + 0.008, h + 0.09, TILE, ROOF, n=4, phase=math.pi / 4, bevel=0.002)
    p.cone(0, 0, 0.006, h + 0.085, h + 0.1, PLAIN, IRON, n=4, phase=math.pi / 4)
    return p


def tower_flag(name, seed=2):
    """The flag on a tower's roof, a part of its own so a fort in disrepair can strike it."""
    p = Part(name, seed)
    top = TOWER_H + 0.09
    p.box(-0.0018, 0.0018, top - 0.01, top + 0.08, -0.0018, 0.0018, PLAIN, IRON)
    p.panel([(0.002, top + 0.078, 0.0), (0.07, top + 0.066, 0.0), (0.05, top + 0.055, 0.0), (0.066, top + 0.042, 0.0),
             (0.002, top + 0.045, 0.0)], PLAIN, FLAG, thick=0.003)
    p.panel([(0.016, top + 0.066, 0.0), (0.026, top + 0.06, 0.0), (0.016, top + 0.054, 0.0), (0.008, top + 0.06, 0.0)],
            PLAIN, FLAG_GOLD, thick=0.0045)
    return p


def gatehouse(name):
    """A gate tower facing +Z: an arched passage cut through, a timber gate with iron straps set back in it, a
    portcullis slot, battlements, red banners either side and two braziers."""
    p = Part(name, 3)
    hw, d, h = 0.07, 0.04, 0.12
    p.box(-hw - 0.006, hw + 0.006, DEEP, 0.014, -d - 0.006, d + 0.006, RUBBLE, STONE_DARK, top=STONE_TOP, bevel=0.002)
    with p.walls():
        p.box(-hw, hw, 0.014, h, -d, d, RUBBLE, STONE, bevel=0.0015)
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
    p.box(-hw - 0.005, hw + 0.005, h - 0.004, h + 0.008, -d - 0.005, d + 0.005, ASHLAR, STONE_DARK, top=WALK)
    merlons(p, -hw - 0.005, hw + 0.005, h + 0.008, d - 0.004, d + 0.005)
    merlons(p, -hw - 0.005, hw + 0.005, h + 0.008, -d - 0.005, -d + 0.004)
    for sx in (-1, 1):
        x = sx * (gw + 0.022)
        p.panel([(x - 0.012, h - 0.012, d + 0.004), (x + 0.012, h - 0.012, d + 0.004), (x + 0.012, h - 0.065, d + 0.004),
                 (x, h - 0.075, d + 0.004), (x - 0.012, h - 0.065, d + 0.004)], PLAIN, FLAG, thick=0.002)
        p.panel([(x, h - 0.03, d + 0.0055), (x + 0.006, h - 0.04, d + 0.0055), (x, h - 0.05, d + 0.0055),
                 (x - 0.006, h - 0.04, d + 0.0055)], PLAIN, FLAG_GOLD, thick=0.0015)
        bx = sx * (hw + 0.012)
        p.box(bx - 0.008, bx + 0.008, DEEP, 0.03, d + 0.008, d + 0.024, RUBBLE, STONE_DARK, bevel=0.0015)
        p.drum(bx, d + 0.016, 0.006, 0.01, 0.03, 0.04, PLAIN, IRON, n=8)
        p.cone(bx, d + 0.016, 0.008, 0.038, 0.055, GLOW, FIRE, n=5)
    return p


def keep_house(name, seed=5):
    """A timber hall inside the walls under a plank roof."""
    p = Part(name, seed)
    w, d, h = 0.12, 0.07, 0.06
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


def fort():
    s = 0.46  # world half side of the square ring
    side = s / 2  # authored length of half a side wall (world length s)
    gate = 0.14  # world half width of the gatehouse
    front = (s - gate) / 2
    parts = []
    for name, x, z, yaw in (("wall_back_l", -s / 2, -s, 0.0), ("wall_back_r", s / 2, -s, 0.0),
                            ("wall_left_b", -s, -s / 2, math.pi / 2), ("wall_left_f", -s, s / 2, math.pi / 2),
                            ("wall_right_b", s, -s / 2, math.pi / 2), ("wall_right_f", s, s / 2, math.pi / 2)):
        parts.append(at(wall_segment(name, side + 0.01), x, z, yaw))
    # The front walls run from the gatehouse to the corner towers, overlapping both a little so they meet.
    for sx in (-1, 1):
        parts.append(at(wall_segment(f"wall_front_{'lr'[sx > 0]}", front + 0.01), sx * (gate + s) / 2, s))
    parts += [at(tower(f"tower_{i}", seed=i + 1), x, z) for i, (x, z) in
              enumerate(((-s, -s), (s, -s), (-s, s), (s, s)))]
    parts.append(at(tower_flag("flag"), s, -s))
    # The yard, churned to mud by the garrison: square, reaching under the walls, out through the gate a little.
    inner = s - 0.06
    parts.append(cover("cover_mud", "mud", lambda a: inner / max(abs(math.cos(a)), abs(math.sin(a))), tile=0.6,
                       rings=4, feather=0.06, seed=4))
    parts.append(at(gatehouse("gatehouse"), 0.0, s))
    parts.append(at(keep_house("hall"), -0.12, -0.18, 0.0))
    parts.append(at(keep_house("hall_b", seed=6), 0.2, -0.05, math.pi / 2))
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


# A fort's walls are splashed with mud near the ground; in disrepair it loses its flag, a hall and two stretches of wall.
FORT_EXTRAS = {"splash": 1.0, "ruin": "flag,hall_b,wall_left_f,wall_front_r"}

MODELS = {
    "improvement_improvement_fort": (fort, "tile", FORT_EXTRAS),
    "improvement_improvement_bunker": bunker,
    "improvement_improvement_future_bunker": future_bunker,
}
