"""Camps, woodcutters, lumber mills, forest preserves and hybrid forests, modelled after
tools/art/sources/improvements/forestry/ (camps.png: hunting camp, jungle stilt hut, log cabin, saw shed, ranger lodge
and lookout tower; hybrid.png: research pod, sensor mast, engineered trees).

These stand among the tile's trees (clear "centre": the scatter keeps no tree trunk within 0.35 of the centre), so
each keeps to the middle of the tile: its layout within about 0.3 of the centre once enlarged by SCALE.
"""
from __future__ import annotations

import math

from . import kit_farm as KIT
from .kit_farm import (BOARDS, CLOTH, FOLIAGE, FOOT, GLASS, GLOW, LOGS, METAL, PANEL, PLAIN, THATCH, Part, faces_of,
                       paint)
from .farm_props import (ASH, BARK, DARK, DOOR_OAK, EMBER, FIELDSTONE, FIELDSTONE_DARK, HIDE, HIDE_DARK, IRON, LOG,
                         LOG_END, PANE, PLANKS, SHINGLES, SHINGLES_DARK, SLATES, TIMBER, TIMBER_LIGHT, WEATHERED,
                         chimney, log, log_pile, stone_ring)

# Drawn this much larger than modelled, to read among the tile's trees from the strategy camera.
SCALE = 1.3

POLE = paint(0x6E5236, BOARDS)
HIDE_BAND = paint(0x8E4A2E, CLOTH)
STUMP = paint(0x7A5A3A, LOGS)
STUMP_TOP = paint(0xC99E68)
BLADE = paint(0xB8BEC4, METAL)


def stump(p: Part, x, z, r=0.022, h=0.03, axe=False):
    p.cyl(x, z, r * 1.15, r, FOOT * 0.3, h, STUMP, sides=8)
    p.cyl(x, z, r * 0.92, r * 0.92, h, h + 0.002, STUMP_TOP, sides=8)
    if axe:
        p.beam((x - 0.004, h + 0.002, z), (x - 0.03, h + 0.05, z + 0.01), 0.005, TIMBER_LIGHT)
        p.box(x - 0.012, x + 0.006, h - 0.004, h + 0.012, z - 0.002, z + 0.002, IRON)


# Hunting camp: hide tipis, a fire ring, a drying rack with hides.

def tipi(name, x, z, yaw, r=0.07, h=0.17, seed=0):
    """A tipi: a hide cone with a painted band and a door flap pinned open, the poles crossing out of the top."""
    p = Part(name, x, z, yaw)
    sides = 9
    cover_h = h * 0.78
    p.cyl(0, 0, r, r * 0.12, FOOT * 0.3, cover_h, HIDE, sides=sides, caps=False, phase=math.pi / 2 + math.pi / sides)
    # The painted band and a darker skirt, as thin rings standing a hair proud of the cover.
    for y0, y1, colour in ((0.012, 0.028, HIDE_BAND), (h * 0.42, h * 0.47, HIDE_DARK)):
        r0, r1 = r * (1 - y0 / cover_h * 0.88) + 0.0015, r * (1 - y1 / cover_h * 0.88) + 0.0015
        p.cyl(0, 0, r0, r1, y0, y1, colour, sides=sides, caps=False, phase=math.pi / 2 + math.pi / sides)
    # Door: a dark triangle on the +Z front and the flap folded back beside it.
    fz = r * 0.98
    p.poly([(-0.018, 0.004, fz - 0.002), (0.018, 0.004, fz - 0.002), (0.0, 0.07, fz * 0.62)], DARK, (0, 0.03, 0))
    p.hull([(0.018, 0.004, fz), (0.0, 0.07, fz * 0.63), (0.04, 0.03, fz * 0.92), (0.018, 0.004, fz + 0.004),
            (0.0, 0.07, fz * 0.63 + 0.004)], HIDE_DARK)
    for k in range(6):
        a = k * math.tau / 6 + 0.3
        base = (math.cos(a) * r * 0.95, 0.0, math.sin(a) * r * 0.95)
        tip = (-math.cos(a) * 0.022, h, -math.sin(a) * 0.022)
        p.beam(base, tip, 0.0045, POLE)
    return p


def drying_rack(name, x, z, yaw):
    """Two crossed-pole trestles, a ridge pole across them, hides hung over it."""
    p = Part(name, x, z, yaw)
    L, H = 0.16, 0.08
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.beam((sx * L / 2, FOOT * 0.2, sz * 0.026), (sx * L / 2, H + 0.012, -sz * 0.006), 0.005, POLE)
    p.beam((-L / 2 - 0.012, H, 0.0), (L / 2 + 0.012, H, 0.0), 0.006, POLE)
    for k, colour in enumerate((HIDE, HIDE_DARK, HIDE, HIDE_DARK)):
        xx = -L / 2 + 0.022 + k * (L - 0.044) / 3
        w = 0.016 + 0.003 * (k % 2)
        for sz in (-1, 1):
            p.hull([(xx - w, H, 0.0), (xx + w, H, 0.0), (xx - w * 0.8, H - 0.05, sz * 0.012),
                    (xx + w * 0.8, H - 0.05, sz * 0.012), (xx - w, H + 0.002, 0.0), (xx + w, H + 0.002, 0.0)], colour)
    return p


def fire(name, x, z):
    p = Part(name, x, z)
    stone_ring(p, 0.0, 0.0, 0.036, 8, 0.012, seed=3)
    p.cyl(0, 0, 0.03, 0.03, FOOT * 0.2, 0.004, ASH, sides=10)
    for k in range(3):
        a = k * math.tau / 3
        log(p, (math.cos(a) * 0.026, 0.006, math.sin(a) * 0.026), (math.cos(a) * 0.004, 0.022, math.sin(a) * 0.004), 0.005,
            sides=5)
    p.cyl(0, 0, 0.012, 0.0, 0.004, 0.036, EMBER, sides=5)
    return p


def camp():
    p_stumps = Part("stumps", 0.04, 0.15)
    stump(p_stumps, 0.0, 0.0)
    stump(p_stumps, -0.12, 0.04, r=0.018, h=0.024)
    return [
        tipi("tipi", -0.15, -0.1, 0.3, seed=1),
        tipi("tipi_b", 0.07, -0.19, -0.4, r=0.062, h=0.15, seed=2),
        fire("fire", -0.02, 0.03),
        drying_rack("rack", 0.16, 0.02, -0.6),
        p_stumps,
    ]


# Jungle camp: a woven hut on stilts under a deep palm-leaf roof, a smaller hut, baskets and a dugout canoe.

BAMBOO = paint(0xB7934F, BOARDS)
WOVEN = paint(0xC6A762, CLOTH)
PALM = paint(0xA89452, THATCH)  # dried palm leaves, pale against the jungle canopy
PALM_DARK = paint(0x8C7A3E, THATCH)


def stilt_hut(name, x, z, yaw, w=0.15, d=0.12, floor=0.07, wall=0.06, rise=0.1):
    p = Part(name, x, z, yaw)
    for sx in (-1, 0, 1):
        for sz in (-1, 1):
            p.cyl(sx * (w / 2 - 0.008), sz * (d / 2 - 0.008), 0.006, 0.006, FOOT * 0.4, floor, BAMBOO, sides=6)
    p.box(-w / 2 - 0.012, w / 2 + 0.012, floor, floor + 0.008, -d / 2 - 0.018, d / 2 + 0.03, BAMBOO, bevel=0.002)
    p.walls(w, d, floor + 0.008, floor + 0.008 + wall, WOVEN)
    f = faces_of(w, d)
    p.opening(f["front"], -0.018, 0.018, floor + 0.008, floor + 0.008 + wall * 0.85, DARK, depth=0.01, frame_paint=BAMBOO)
    p.opening(f["right"], -0.016, 0.016, floor + 0.03, floor + 0.05, DARK, depth=0.01, frame_paint=BAMBOO)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.cyl(sx * w / 2, sz * d / 2, 0.005, 0.005, floor + 0.008, floor + 0.008 + wall, BAMBOO, sides=6)
    # A deep hipped roof of palm thatch in two layers, eaves hanging well past the walls.
    y0 = floor + 0.008 + wall
    p.hip(w, d, y0, rise, 0.022, PALM, thick=0.016)
    p.hip(w * 0.7, d * 0.6, y0 + rise * 0.42, rise * 0.62, 0.01, PALM_DARK, thick=0.01)
    # Ladder up to the door.
    z0 = d / 2 + 0.03
    for sx in (-1, 1):
        p.beam((sx * 0.014, FOOT * 0.2, z0 + 0.05), (sx * 0.014, floor + 0.01, z0), 0.0045, BAMBOO)
    for t in range(1, 4):
        y = floor * t / 4
        zz = z0 + 0.05 * (1 - y / floor)
        p.beam((-0.014, y, zz), (0.014, y, zz), 0.0035, BAMBOO)
    return p


def canoe(name, x, z, yaw):
    p = Part(name, x, z, yaw)
    L, w = 0.15, 0.028
    pts = []
    for t in (-1, -0.6, 0, 0.6, 1):
        hw = w / 2 * (1 - t * t * 0.85)
        for s in (-1, 1):
            pts += [(t * L / 2, 0.018 + 0.006 * t * t, s * hw), (t * L / 2 * 0.96, 0.0, s * hw * 0.55)]
    p.hull(pts, paint(0x6A4426, BOARDS))
    p.box(-L / 2 * 0.8, L / 2 * 0.8, 0.012, 0.0185, -w / 2 * 0.7, w / 2 * 0.7, DARK)
    p.beam((-0.03, 0.022, -0.03), (0.05, 0.022, 0.025), 0.004, TIMBER_LIGHT)
    return p


def jungle_camp():
    baskets = Part("baskets", 0.17, 0.1)
    for bx, bz, r in ((0.0, 0.0, 0.018), (0.035, 0.012, 0.015), (0.012, 0.036, 0.016)):
        baskets.cyl(bx, bz, r * 0.8, r, FOOT * 0.2, 0.024, WOVEN, sides=8)
        baskets.blob((bx, 0.024, bz), r * 0.8, paint(0xC9772E, FOLIAGE), seed=int(bx * 1000), squash=0.5, subdiv=0)
    return [
        stilt_hut("hut", -0.1, -0.1, 0.2),
        stilt_hut("hut_b", 0.16, -0.12, -0.5, w=0.11, d=0.1, floor=0.06, wall=0.05, rise=0.085),
        baskets,
        fire("fire", 0.0, 0.1),
        canoe("canoe", -0.16, 0.14, 0.4),
    ]


# Woodcutter: a log cabin with notched corners, a log pile, a chopping block with an axe, a sawhorse.

def log_cabin(name, x, z, yaw):
    """Round logs laid in courses (the walls carry the log pattern), log ends crossing at the corners, a shingle
    roof, a plank door and a window cut into the logs, a fieldstone chimney."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.2, 0.14, 0.1
    p.box(-W / 2 - 0.006, W / 2 + 0.006, FOOT, 0.012, -D / 2 - 0.006, D / 2 + 0.006, FIELDSTONE, bevel=0.003)
    p.walls(W, D, 0.012, H, LOG)
    f = faces_of(W, D)
    p.opening(f["front"], -0.04, -0.008, 0.012, 0.078, DOOR_OAK, depth=0.012, frame_paint=TIMBER_LIGHT)
    p.opening(f["front"], 0.03, 0.062, 0.045, 0.072, PANE, depth=0.01, frame_paint=TIMBER_LIGHT, bars=True)
    p.opening(f["right"], -0.016, 0.016, 0.045, 0.072, PANE, depth=0.01, frame_paint=TIMBER_LIGHT, bars=True)
    # Log ends crossing at each corner, alternating courses along X and Z.
    course = 0.017
    n = int((H - 0.012) / course)
    for k in range(n):
        y = 0.012 + (k + 0.5) * course
        for sx in (-1, 1):
            for sz in (-1, 1):
                if k % 2 == 0:
                    a = (sx * W / 2 - sx * 0.006, y, sz * D / 2)
                    b = (sx * W / 2 + sx * 0.016, y, sz * D / 2)
                else:
                    a = (sx * W / 2, y, sz * D / 2 - sz * 0.006)
                    b = (sx * W / 2, y, sz * D / 2 + sz * 0.016)
                p.rod(a, b, course * 0.5, LOG, sides=6, ends=LOG_END)
    p.box(-0.05, 0.0, FOOT, 0.01, D / 2, D / 2 + 0.02, PLANKS, bevel=0.002)
    top = p.gable(W, D, H, 0.085, 0.026, SHINGLES, LOG, thick=0.012, ridge=SHINGLES_DARK, overx=0.026)
    chimney(p, -W / 2 - 0.014, 0.0, FOOT, top + 0.02, w=0.034)
    return p


def sawhorse(p: Part, x, z, yaw=0.0):
    c, s = math.cos(yaw), math.sin(yaw)

    def at(u, y, v):
        return (x + c * u + s * v, y, z - s * u + c * v)
    for su in (-1, 1):
        for sv in (-1, 1):
            p.beam(at(su * 0.03, FOOT * 0.1, sv * 0.016), at(su * 0.03, 0.04, 0.0), 0.004, TIMBER_LIGHT)
    p.beam(at(-0.04, 0.042, 0.0), at(0.04, 0.042, 0.0), 0.006, TIMBER_LIGHT)
    log(p, at(-0.035, 0.054, 0.0), at(0.05, 0.054, 0.0), 0.008)


def woodcutter():
    yard = Part("yard", 0.06, 0.1)
    stump(yard, -0.16, -0.02, axe=True)
    sawhorse(yard, 0.04, 0.06, 0.3)
    for k in range(5):
        a = k * 1.3
        yard.box(-0.18 + math.cos(a) * 0.04 - 0.006, -0.18 + math.cos(a) * 0.04 + 0.006, 0.0, 0.004,
                 0.02 + math.sin(a) * 0.03 - 0.003, 0.02 + math.sin(a) * 0.03 + 0.003, STUMP_TOP)
    logs = Part("logs", 0.19, -0.06, -0.3)
    log_pile(logs, 0.0, 0.0, length=0.14, r=0.014, rows=(4, 3, 2))
    return [log_cabin("cabin", -0.05, -0.12, 0.15), logs, yard]


# Lumber mill: an open timber saw shed with a circular saw bench, stacks of sawn planks, a log pile and a cart.

SAWN = paint(0xD0A267, BOARDS)
SAWN_DARK = paint(0xB78A52, BOARDS)


def saw_shed(name, x, z, yaw):
    """A big open-sided shed: a timber frame of posts, plates and knee braces under a plank gable roof, a boarded back
    wall, a long saw bench down the middle with a circular blade and a log on the carriage."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.32, 0.18, 0.11
    p.box(-W / 2 - 0.01, W / 2 + 0.01, FOOT, 0.008, -D / 2 - 0.01, D / 2 + 0.01, paint(0x8A7A62, PLAIN), bevel=0.004)
    posts = (-W / 2, -W / 6, W / 6, W / 2)
    for xx in posts:
        for zz in (-D / 2, D / 2):
            p.box(xx - 0.007, xx + 0.007, 0.008, H, zz - 0.007, zz + 0.007, TIMBER, bevel=0.002)
            p.beam((xx + (0.03 if xx < W / 2 else -0.03), H - 0.002, zz), (xx, H - 0.032, zz), 0.006, TIMBER)
    for zz in (-D / 2, D / 2):
        p.box(-W / 2 - 0.01, W / 2 + 0.01, H - 0.012, H, zz - 0.009, zz + 0.009, TIMBER, bevel=0.002)
    for xx in posts:
        p.box(xx - 0.008, xx + 0.008, H - 0.012, H, -D / 2, D / 2, TIMBER)
    p.box(-W / 2, W / 2, 0.008, H - 0.012, -D / 2 - 0.004, -D / 2 + 0.004, WEATHERED)
    p.gable(W, D, H, 0.08, 0.03, paint(0x9A7448, BOARDS), WEATHERED, thick=0.012, ridge=TIMBER, overx=0.02)
    # Saw bench along X, the blade standing up through it, a log on the carriage.
    p.box(-0.13, 0.13, 0.008, 0.04, -0.02, 0.02, TIMBER_LIGHT, bevel=0.002)
    for xx in (-0.12, 0.12):
        p.box(xx - 0.006, xx + 0.006, 0.008, 0.04, -0.026, 0.026, TIMBER)
    p.rod((0.02, 0.05, -0.0015), (0.02, 0.05, 0.0015), 0.028, BLADE, sides=14)
    log(p, (-0.12, 0.054, 0.0), (-0.01, 0.054, 0.0), 0.012)
    p.box(0.03, 0.12, 0.04, 0.05, -0.012, 0.012, SAWN)
    return p


def plank_stack(p: Part, x, z, yaw, w=0.12, d=0.06, layers=5):
    c, s = math.cos(yaw), math.sin(yaw)
    for k in range(layers):
        y = k * 0.011
        pts = []
        for u in (-w / 2, w / 2):
            for v in (-d / 2, d / 2):
                for yy in (y, y + 0.009):
                    pts.append((x + c * u + s * v, yy, z - s * u + c * v))
        p.hull(pts, SAWN if k % 2 == 0 else SAWN_DARK)
        if k < layers - 1:
            for u in (-w / 2 + 0.01, w / 2 - 0.01):
                pts = []
                for uu in (u - 0.004, u + 0.004):
                    for v in (-d / 2, d / 2):
                        for yy in (y + 0.009, y + 0.011):
                            pts.append((x + c * uu + s * v, yy, z - s * uu + c * v))
                p.hull(pts, TIMBER)


def lumbermill():
    yard = Part("yard", 0.0, 0.0)
    plank_stack(yard, -0.19, 0.15, 0.3)
    plank_stack(yard, -0.05, 0.2, 0.2, w=0.1, layers=4)
    logs = Part("logs", 0.2, 0.12, 1.2)
    log_pile(logs, 0.0, 0.0, length=0.14, r=0.016, rows=(4, 3, 2, 1))
    return [saw_shed("mill", -0.02, -0.1, 0.1), logs, yard]


# Forest preserve: a ranger lodge on a stone storey and a timber lookout tower.

def lodge(name, x, z, yaw):
    """A ranger lodge: a fieldstone ground storey, a timber upper wall under a slate roof, a porch with steps."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.2, 0.14, 0.11
    p.box(-W / 2 - 0.004, W / 2 + 0.004, FOOT, 0.05, -D / 2 - 0.004, D / 2 + 0.004, FIELDSTONE, bevel=0.003)
    p.walls(W - 0.006, D - 0.006, 0.05, H, paint(0x7C5A38, LOGS))
    f = faces_of(W - 0.006, D - 0.006)
    for u in (-0.055, 0.055):
        p.opening(f["front"], u - 0.014, u + 0.014, 0.062, 0.092, PANE, depth=0.008, frame_paint=TIMBER_LIGHT, bars=True)
    p.opening(f["right"], -0.014, 0.014, 0.062, 0.092, PANE, depth=0.008, frame_paint=TIMBER_LIGHT, bars=True)
    fs = faces_of(W + 0.008, D + 0.008)
    p.box(-0.016, 0.016, 0.0, 0.05, -0.002, 0.004, DOOR_OAK, frame=fs["front"], skip=("k0",))
    # Porch deck, posts and rail at the front, steps down.
    p.box(-W / 2, W / 2, FOOT, 0.05, D / 2, D / 2 + 0.05, FIELDSTONE_DARK, bevel=0.003)
    for k in range(4):
        u = -W / 2 + 0.008 + k * (W - 0.016) / 3
        p.box(u - 0.004, u + 0.004, 0.05, 0.1, D / 2 + 0.042, D / 2 + 0.05, TIMBER)
    p.box(-W / 2, W / 2, 0.066, 0.071, D / 2 + 0.044, D / 2 + 0.048, TIMBER)
    porch = []
    for xx in (-W / 2 - 0.01, W / 2 + 0.01):
        porch += [(xx, 0.112, D / 2 - 0.004), (xx, 0.098, D / 2 + 0.06), (xx, 0.104, D / 2 - 0.004), (xx, 0.09, D / 2 + 0.06)]
    p.hull(porch, SLATES)
    top = p.gable(W, D, H, 0.08, 0.02, SLATES, paint(0x7C5A38, LOGS), thick=0.012, ridge=paint(0x464C55, PLAIN),
                  overx=0.02)
    chimney(p, -W / 2 + 0.03, -0.03, H - 0.02, top + 0.025)
    return p


def lookout(name, x, z, yaw):
    """A lookout tower: four splayed timber legs with cross braces on stone pads, a railed cabin on top under a
    slate pyramid roof, a ladder up one side."""
    p = Part(name, x, z, yaw)
    H, b, t = 0.26, 0.05, 0.032
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.box(sx * b - 0.012, sx * b + 0.012, FOOT, 0.01, sz * b - 0.012, sz * b + 0.012, FIELDSTONE)
            p.beam((sx * b, 0.0, sz * b), (sx * t, H, sz * t), 0.008, TIMBER)

    def w(y):
        return b + (t - b) * y / H
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for y0, y1 in ((0.01, 0.13), (0.13, H)):
        for k in range(4):
            a, c = corners[k], corners[(k + 1) % 4]
            p.beam((a[0] * w(y0), y0, a[1] * w(y0)), (c[0] * w(y1), y1, c[1] * w(y1)), 0.004, TIMBER_LIGHT)
            p.beam((c[0] * w(y0), y0, c[1] * w(y0)), (a[0] * w(y1), y1, a[1] * w(y1)), 0.004, TIMBER_LIGHT)
            p.beam((a[0] * w(y1), y1, a[1] * w(y1)), (c[0] * w(y1), y1, c[1] * w(y1)), 0.005, TIMBER)
    c = 0.045
    p.box(-c - 0.008, c + 0.008, H, H + 0.008, -c - 0.008, c + 0.008, PLANKS, bevel=0.002)
    p.box(-c, c, H + 0.008, H + 0.03, -c, c, WEATHERED)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.box(sx * c - 0.004, sx * c + 0.004, H + 0.03, H + 0.065, sz * c - 0.004, sz * c + 0.004, TIMBER)
    for k in range(4):
        a, cc = corners[k], corners[(k + 1) % 4]
        p.beam((a[0] * c, H + 0.03, a[1] * c), (cc[0] * c, H + 0.03, cc[1] * c), 0.005, TIMBER)
    p.hip(2 * c, 2 * c, H + 0.065, 0.05, 0.012, SLATES, thick=0.008)
    for sx in (-1, 1):
        p.beam((sx * 0.01, 0.0, b + 0.03), (sx * 0.01, H, c + 0.006), 0.004, TIMBER_LIGHT)
    return p


def forest_preserve():
    pads = Part("sign", 0.14, 0.15, -0.3)
    pads.box(-0.004, 0.004, FOOT * 0.3, 0.07, -0.004, 0.004, TIMBER)
    pads.box(-0.032, 0.032, 0.045, 0.07, -0.003, 0.004, paint(0x4E6B3A, BOARDS), bevel=0.002)
    return [lodge("lodge", -0.08, -0.1, 0.2), lookout("tower", 0.17, -0.05, -0.2), pads]


# Hybrid forest: a white research pod, a sensor mast and engineered trees in ring planters.

POD_WHITE = paint(0xECE8E0, PANEL)
POD_GREY = paint(0x5E6266, PANEL)
STRIPE = paint(0xE08A2A, PANEL)
SOLAR = paint(0x22324A, GLASS)
STEEL = paint(0x9AA0A6, METAL)
GENE_LEAF = paint(0x2FA088, FOLIAGE)
GENE_LEAF_DARK = paint(0x1F7E73, FOLIAGE)
GENE_GLOW = paint(0x7FF0D0, GLOW)


def research_pod(name, x, z, yaw):
    p = Part(name, x, z, yaw)
    W, D, H = 0.2, 0.13, 0.09
    p.box(-W / 2 - 0.014, W / 2 + 0.014, FOOT, 0.012, -D / 2 - 0.014, D / 2 + 0.03, POD_GREY, bevel=0.004)
    p.box(-W / 2, W / 2, 0.012, H, -D / 2, D / 2, POD_WHITE, to="wall", skip=(), bevel=0.02)
    f = faces_of(W, D)
    p.opening(f["front"], -0.07, 0.07, 0.04, 0.068, paint(0x1E2A34, GLASS), depth=0.008)
    p.opening(f["right"], -0.04, 0.04, 0.04, 0.068, paint(0x1E2A34, GLASS), depth=0.008)
    p.opening(f["front"], 0.075, 0.092, 0.012, 0.07, paint(0x30383F, GLASS), depth=0.008)
    p.box(-W / 2 + 0.006, W / 2 - 0.006, 0.026, 0.031, D / 2 - 0.004, D / 2 + 0.001, STRIPE)
    for k in range(3):
        xx = -0.06 + k * 0.045
        p.hull([(xx - 0.02, H + 0.004, -0.04), (xx + 0.02, H + 0.004, -0.04), (xx - 0.02, H + 0.018, 0.02),
                (xx + 0.02, H + 0.018, 0.02), (xx - 0.02, H + 0.008, -0.04), (xx + 0.02, H + 0.008, -0.04),
                (xx - 0.02, H + 0.022, 0.02), (xx + 0.02, H + 0.022, 0.02)], SOLAR)
    p.rod((0.07, H - 0.004, -0.03), (0.07, H + 0.06, -0.03), 0.0022, STEEL)
    p.blob((0.05, H + 0.008, 0.02), 0.012, POD_WHITE, subdiv=1, jitter=0.0)
    p.cyl(W / 2 + 0.02, -0.02, 0.016, 0.016, 0.012, 0.07, POD_WHITE, sides=10)
    return p


def mast(name, x, z):
    p = Part(name, x, z)
    for k in range(3):
        a = k * math.tau / 3
        p.beam((math.cos(a) * 0.03, FOOT * 0.2, math.sin(a) * 0.03), (0.0, 0.06, 0.0), 0.004, STEEL)
    p.cyl(0, 0, 0.006, 0.004, 0.0, 0.26, STEEL, sides=6)
    p.box(-0.012, 0.012, 0.08, 0.11, 0.004, 0.016, POD_WHITE, bevel=0.002)
    p.cyl(0.0, -0.012, 0.009, 0.009, 0.16, 0.19, POD_WHITE, sides=8)
    p.beam((0.0, 0.24, 0.0), (0.03, 0.24, 0.0), 0.003, STEEL)
    p.blob((0.03, 0.245, 0.0), 0.006, STEEL, subdiv=0, jitter=0.0)
    p.cyl(0, 0, 0.004, 0.004, 0.26, 0.268, paint(0xFF5040, GLOW), sides=6)
    return p


def gene_tree(p: Part, x, z, h, r, seed):
    """An engineered tree: a white ring planter with a glowing band, a straight trunk and a round teal crown."""
    p.cyl(x, z, r * 0.62, r * 0.62, FOOT, 0.022, POD_WHITE, sides=12)
    p.cyl(x, z, r * 0.64, r * 0.64, 0.006, 0.01, GENE_GLOW, sides=12, caps=False)
    p.cyl(x, z, r * 0.55, r * 0.55, 0.022, 0.024, paint(0x4A6A30, FOLIAGE), sides=12)
    p.cyl(x, z, r * 0.09, r * 0.07, 0.02, h * 0.6, BARK, sides=6)
    p.blob((x, h - r * 0.75, z), r, GENE_LEAF, seed=seed, squash=0.9, jitter=0.12)
    p.blob((x + r * 0.35, h - r * 1.05, z + r * 0.2), r * 0.7, GENE_LEAF_DARK, seed=seed + 5, squash=0.9, jitter=0.12)


def hybrid_forest():
    grove = Part("trees", 0.0, 0.0)
    for k, (tx, tz, h, r) in enumerate(((-0.17, -0.02, 0.24, 0.07), (0.18, 0.06, 0.21, 0.062), (-0.09, 0.16, 0.2, 0.06),
                                        (0.08, 0.17, 0.18, 0.055))):
        gene_tree(grove, tx, tz, h, r, seed=k)
    return [research_pod("pod", 0.0, -0.13, 0.1), mast("mast", 0.2, -0.13), grove]


MODELS = {
    "improvement_improvement_camp": (camp, "centre"),
    "improvement_improvement_jungle_camp": (jungle_camp, "centre"),
    "improvement_improvement_woodcutter": (woodcutter, "centre"),
    "improvement_improvement_lumbermill": (lumbermill, "centre"),
    "improvement_improvement_forest_preserve": (forest_preserve, "centre"),
    "improvement_improvement_hybrid_forest": (hybrid_forest, "centre"),
}
