"""Cottage, hamlet, village and town: the commerce settlement chain.

Reference: tools/art/sources/improvements/settlements/reference.png. Whitewashed, half-timbered cottages under thick
rounded thatch with stone chimneys, fenced vegetable gardens, haystacks and a woodshed; the village adds a stone church
with a slate roof and a bell tower, and red clay tile roofs; the town has two-storey timber-framed houses round a
cobbled market of striped stalls and a church with a tall spire.
"""
from __future__ import annotations

import math

from . import kit_town as KIT
from .kit_town import (ASHLAR, FOOT, PLAIN, PLASTER, RUBBLE, SLATE, THATCH, TILE, WOOD, Part, at, grey, shade, srgb)

WHITE = (1.0, 0.98, 0.93)  # plaster tints
CREAM = srgb(0xF2DDB4)
OCHRE = srgb(0xE8C58E)
BEAM = srgb(0x8C6E5C)  # wood tints: dark oak framing
OAK = srgb(0xB89A80)
DOOR = srgb(0x9C6E4A)
GLASS = srgb(0x26303A)
STONE = grey(0.95)
STONE_DARK = grey(0.78)
STRAW = srgb(0xF4E4C4)
TILE_TINT = (1.0, 0.96, 0.92)
SLATE_TINT = grey(1.0)
CHURCH = srgb(0xEDE2CC)
SOIL = srgb(0x5E4430)
LEAF = srgb(0x5E8F36)
LEAF_DARK = srgb(0x44702A)
CARROT = srgb(0xD8742A)
HAY = srgb(0xF0DCA0)
IRON = srgb(0x3A3A3C)
WATER = srgb(0x2F5A72)
CLOTH = [srgb(0xC0392B), srgb(0x2F6DA8), srgb(0xE2C25A), srgb(0x3E8A4A)]
CANVAS = srgb(0xEFE6D2)
FRUIT = [srgb(0xC8442E), srgb(0xE0A030), srgb(0x6F9A3A)]


# --- house parts ----------------------------------------------------------------------------------------------------

def window(p: Part, x, y, z_face, w=0.022, h=0.024, depth=0.008, side=False, shutters=None):
    """A window cut into the wall face at z_face (the front, +Z; with side=True the +X face at x = z_face and the
    window centred at z = x): a dark recess with a timber cross and a stone sill. shutters paints two open shutters."""
    with p.place(yaw=(math.pi / 2 if side else 0.0)):
        if side:
            x, z_face = -x, z_face
        p.cut(x - w / 2, x + w / 2, y, y + h, z_face - depth, z_face + 0.02, PLAIN, GLASS)
        p.box(x - 0.0015, x + 0.0015, y, y + h, z_face - depth, z_face - depth + 0.003, WOOD, OAK)
        p.box(x - w / 2, x + w / 2, y + h * 0.5 - 0.0015, y + h * 0.5 + 0.0015, z_face - depth, z_face - depth + 0.003,
              WOOD, OAK)
        p.box(x - w / 2 - 0.003, x + w / 2 + 0.003, y - 0.004, y, z_face - 0.002, z_face + 0.005, RUBBLE, STONE)
        if shutters:
            for sx in (-1, 1):
                p.box(x + sx * (w / 2 + 0.0005), x + sx * (w / 2 + w * 0.45), y, y + h, z_face, z_face + 0.003, PLAIN,
                      shutters)


def door(p: Part, x, z_face, w=0.026, h=0.046, depth=0.009, y0=0.012, colour=DOOR):
    """A door set back in a cut opening, with a timber frame and a stone step."""
    p.cut(x - w / 2, x + w / 2, y0, y0 + h, z_face - depth, z_face + 0.02, WOOD, shade(BEAM, 0.8))
    p.box(x - w / 2, x + w / 2, y0, y0 + h, z_face - depth, z_face - depth + 0.003, WOOD, colour)
    p.box(x - 0.0012, x + 0.0012, y0 + h * 0.2, y0 + h * 0.8, z_face - depth + 0.003, z_face - depth + 0.0045, PLAIN,
          IRON)
    for sx in (-1, 1):
        p.box(x + sx * w / 2 - 0.003, x + sx * w / 2 + 0.003, y0, y0 + h + 0.003, z_face - 0.002, z_face + 0.003, WOOD,
              BEAM)
    p.box(x - w / 2 - 0.004, x + w / 2 + 0.004, y0 + h, y0 + h + 0.006, z_face - 0.002, z_face + 0.004, WOOD, BEAM)
    p.box(x - w / 2 - 0.004, x + w / 2 + 0.004, FOOT, y0, z_face - 0.002, z_face + 0.012, RUBBLE, STONE)


def framing(p: Part, hw, hd, y0, y1, braces=True):
    """Half-timbering: corner posts, a top plate and braces, proud of the front (+Z) and side (+X) faces."""
    t, o = 0.007, 0.0025
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.box(sx * hw - t / 2 - o * (sx < 0), sx * hw + t / 2 * 0 + o * (sx > 0) + t / 2 * (sx < 0),
                  y0, y1, sz * hd - t / 2 - o * (sz < 0), sz * hd + o * (sz > 0) + t / 2 * (sz < 0), WOOD, BEAM)
    p.box(-hw - o, hw + o, y1 - t, y1, hd - t / 2, hd + o, WOOD, BEAM)
    p.box(hw - t / 2, hw + o, y1 - t, y1, -hd - o, hd + o, WOOD, BEAM)
    p.box(-hw - o, hw + o, y0, y0 + t * 0.8, hd - t / 2, hd + o, WOOD, BEAM)
    if braces:
        for sx in (-1, 1):
            p.beam((sx * (hw - 0.002), y0 + 0.004, hd + o - 0.002), (sx * (hw - 0.034), y1 - 0.006, hd + o - 0.002),
                   0.005, WOOD, BEAM, t2=0.004)


def thatch_roof(p: Part, hw, hd, y_eave, rise, over=0.016, hip=0.6, thick=0.014, bulge=1.7):
    """A thick, rounded, hipped thatch roof: a convex hull whose slopes bulge outward, its ridge pulled in by hip
    (0..1 of the half width) at the ends."""
    ew, ed = hw + over, hd + over
    pts = []
    for s in (0.0, 0.25, 0.5, 0.75, 1.0):  # 0 at the eave, 1 at the ridge
        z = ed * (1 - s)
        y = y_eave + rise * (1 - (1 - s) ** bulge)
        x = ew - (ew * hip) * (s ** 0.8) + (over * 0.6 * s if hip < 0.05 else 0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                pts.append((sx * x, y, sz * z))
    for sx in (-1, 1):
        for sz in (-1, 1):
            pts.append((sx * ew, y_eave - thick, sz * ed))
    p.hull(pts, THATCH, STRAW, bevel=0.003)
    # the ridge roll: a rounded cap along the top
    rw = max(ew - ew * hip, 0.01)
    p.beam((-rw - 0.004, y_eave + rise + 0.002, 0), (rw + 0.004, y_eave + rise + 0.002, 0), 0.014, THATCH,
           shade(STRAW, 0.82), t2=0.01)
    return y_eave + rise


def gable_roof(p: Part, hw, hd, y_eave, rise, kind, tint, gable_kind=PLASTER, gable_tint=WHITE, over=0.014,
               thick=0.007, ridge=True):
    """A pitched roof of two slabs with real thickness and overhang, the gable triangles under them in plaster."""
    ew, ed = hw + over * 0.8, hd + over
    top = y_eave + rise
    drop = over * rise / hd
    for sz in (-1, 1):
        edge = [(sz * ed, y_eave - drop), (0.0, top)]
        p.hull([(x, y - k, z) for x in (-ew, ew) for (z, y) in edge for k in (0.0, thick)], kind, tint, bevel=0.0015)
    for sx in (-1, 1):  # gable ends, a touch inside the roof's overhang
        x0, x1 = sorted((sx * (hw - 0.004), sx * hw))
        p.hull([(x, y, z) for x in (x0, x1) for (y, z) in ((y_eave - 0.002, -hd), (y_eave - 0.002, hd), (top - 0.004, 0))],
               gable_kind, gable_tint)
    if ridge:
        p.beam((-ew - 0.002, top + 0.001, 0), (ew + 0.002, top + 0.001, 0), 0.008, kind, shade(tint, 0.75))
    return top


def chimney(p: Part, x, z, y_top, w=0.02):
    with p.walls():
        p.box(x - w / 2, x + w / 2, FOOT, y_top, z - w / 2, z + w / 2, RUBBLE, STONE_DARK, bevel=0.0015)
    p.box(x - w / 2 - 0.003, x + w / 2 + 0.003, y_top - 0.004, y_top + 0.002, z - w / 2 - 0.003, z + w / 2 + 0.003,
          RUBBLE, STONE)
    p.cut(x - w / 2 + 0.004, x + w / 2 - 0.004, y_top - 0.006, y_top + 0.01, z - w / 2 + 0.004, z + w / 2 - 0.004,
          PLAIN, grey(0.08))


def house(name, w=0.15, d=0.11, wall=0.082, rise=0.085, roof="thatch", walls=WHITE, storeys=1, chimney_at=0.55,
          seed=1, shutters=None, hip=0.55):
    """A cottage or townhouse: stone footing, plaster walls with dark framing, a door and windows cut into them, and a
    thatch, tile or slate roof; the front faces +Z."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    p.box(-hw - 0.006, hw + 0.006, FOOT, 0.012, -hd - 0.006, hd + 0.006, RUBBLE, STONE_DARK, bevel=0.002)
    with p.walls():
        p.box(-hw, hw, 0.012, wall, -hd, hd, PLASTER, walls, bevel=0.0015)
    framing(p, hw, hd, 0.012, wall, braces=storeys == 1 and w > 0.12)
    door(p, -hw * 0.25 if w > 0.12 else 0.0, hd)
    if storeys == 1:
        if w > 0.12:
            window(p, hw * 0.45, 0.032, hd, shutters=shutters)
        window(p, 0.0, 0.03, hw, side=True, shutters=shutters)
    else:
        band = 0.012 + (wall - 0.012) * 0.5
        p.box(-hw - 0.0025, hw + 0.0025, band - 0.003, band + 0.003, -hd - 0.0025, hd + 0.0025, WOOD, BEAM)
        window(p, hw * 0.5, 0.03, hd, w=0.018, h=0.022, shutters=shutters)
        for x in (-hw * 0.45, hw * 0.45):
            window(p, x, band + 0.012, hd, w=0.018, h=0.024, shutters=shutters)
        window(p, 0.0, band + 0.012, hw, side=True, w=0.018)
        for sx in (-1, 1):  # upper storey framing posts
            p.box(sx * hw * 0.12 - 0.003, sx * hw * 0.12 + 0.003, band, wall, hd - 0.003, hd + 0.0025, WOOD, BEAM)
    if roof == "thatch":
        top = thatch_roof(p, hw, hd, wall, rise, hip=hip)
    elif roof == "tile":
        top = gable_roof(p, hw, hd, wall, rise, TILE, TILE_TINT, gable_tint=walls)
    else:
        top = gable_roof(p, hw, hd, wall, rise, SLATE, SLATE_TINT, gable_tint=walls)
    if chimney_at:
        chimney(p, hw * chimney_at * (1 if seed % 2 else -1), -hd * 0.35, top + 0.012)
    return p


# --- yard pieces ----------------------------------------------------------------------------------------------------

def garden(name, w=0.2, d=0.13, rows=3, seed=5):
    """A fenced vegetable plot: dark soil, raised beds of cabbages and carrots, a post-and-rail fence with a gap at the
    front. Tilts with the ground."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    p.box(-hw, hw, FOOT / 2, 0.005, -hd, hd, PLAIN, SOIL)
    for i in range(rows):
        z = -hd + (i + 0.5) * d / rows
        p.box(-hw + 0.012, hw - 0.012, 0.005, 0.01, z - 0.012, z + 0.012, PLAIN, shade(SOIL, 0.85))
        n = int((w - 0.03) / 0.024)
        for k in range(n):
            x = -hw + 0.02 + k * (w - 0.04) / max(n - 1, 1)
            if i % 2 == 0:
                p.mound(x, z, 0.0095, 0.0095, 0.02, PLAIN, LEAF if k % 2 else LEAF_DARK, rings=2, n=6, y0=0.008)
            else:
                p.cone(x, z, 0.006, 0.008, 0.026, PLAIN, LEAF, n=4)
    posts = []
    for k in range(7):
        x = -hw + k * w / 6
        posts += [(x, -hd), (x, hd)]
    for k in range(1, 4):
        z = -hd + k * d / 4
        posts += [(-hw, z), (hw, z)]
    for x, z in posts:
        if abs(x) < 0.02 and z > 0:
            continue  # the gate gap
        p.box(x - 0.0035, x + 0.0035, FOOT / 2, 0.036, z - 0.0035, z + 0.0035, WOOD, OAK)
    for y in (0.016, 0.03):
        for sz in (-1, 1):
            if sz > 0:
                for x0, x1 in ((-hw, -0.02), (0.02, hw)):
                    p.box(x0, x1, y - 0.002, y + 0.002, sz * hd - 0.002, sz * hd + 0.002, WOOD, OAK)
            else:
                p.box(-hw, hw, y - 0.002, y + 0.002, sz * hd - 0.002, sz * hd + 0.002, WOOD, OAK)
        for sx in (-1, 1):
            p.box(sx * hw - 0.002, sx * hw + 0.002, y - 0.002, y + 0.002, -hd, hd, WOOD, OAK)
    return p


def haystack(name, r=0.04, h=0.085):
    """A beehive rick: a bulging thatch dome."""
    p = Part(name, 7)
    p.drum(0, 0, r * 0.9, r, FOOT / 2, h * 0.3, THATCH, HAY, n=10)
    p.drum(0, 0, r, r * 0.75, h * 0.3, h * 0.65, THATCH, HAY, n=10)
    p.cone(0, 0, r * 0.75, h * 0.65, h, THATCH, shade(HAY, 0.9), n=10)
    return p


def woodshed(name):
    """An open lean-to on posts over a stack of split logs."""
    p = Part(name, 9)
    w, d = 0.07, 0.04
    for sx in (-1, 1):
        for sz, h in ((-1, 0.06), (1, 0.045)):
            p.box(sx * w / 2 - 0.003, sx * w / 2 + 0.003, FOOT / 2, h, sz * d / 2 - 0.003, sz * d / 2 + 0.003, WOOD, BEAM)
    p.hull([(x, y, z) for x in (-w / 2 - 0.008, w / 2 + 0.008) for (y, z) in ((0.062, -d / 2 - 0.008),
                                                                                (0.047, d / 2 + 0.012),
                                                                                (0.056, -d / 2 - 0.008),
                                                                                (0.041, d / 2 + 0.012))],
           WOOD, OAK, bevel=0.001)
    r = 0.0055
    for row in range(4):
        for k in range(5 - row % 2):
            x = -w / 2 + 0.008 + k * 0.0125 + (row % 2) * 0.006
            p.log((x, r + row * 1.75 * r, -d / 2 + 0.006), (x, r + row * 1.75 * r, d / 2 - 0.002), r, WOOD, OAK)
    return p


def barrels(name, count=2):
    p = Part(name, 11)
    for k in range(count):
        x = k * 0.026
        p.drum(x, 0, 0.0105, 0.012, FOOT / 2, 0.016, WOOD, OAK, n=8)
        p.drum(x, 0, 0.012, 0.0105, 0.016, 0.03, WOOD, OAK, n=8)
        for y in (0.006, 0.026):
            p.drum(x, 0, 0.0122, 0.0122, y - 0.002, y + 0.002, PLAIN, IRON, n=8)
    return p


def well(name, roof=THATCH):
    """A round fieldstone well, hollow, dark water inside, two posts carrying a little roof and a windlass."""
    p = Part(name, 13)
    with p.walls():
        p.drum(0, 0, 0.03, 0.03, FOOT, 0.03, RUBBLE, STONE, n=12, bevel=0.002)
    p.cut_hull([(x, y, z) for x, z in [(math.cos(i * math.tau / 12) * 0.02, math.sin(i * math.tau / 12) * 0.02)
                                      for i in range(12)] for y in (0.012, 0.05)], PLAIN, WATER)
    for sx in (-1, 1):
        p.box(sx * 0.027 - 0.004, sx * 0.027 + 0.004, 0.025, 0.085, -0.004, 0.004, WOOD, BEAM)
    p.log((-0.032, 0.06, 0), (0.032, 0.06, 0), 0.004, WOOD, OAK)
    p.drum(0, 0, 0.007, 0.007, 0.035, 0.048, WOOD, OAK, n=6)
    if roof == THATCH:
        p.hull([(x, y, z) for x in (-0.04, 0.04) for (y, z) in ((0.078, -0.032), (0.078, 0.032), (0.112, 0.0),
                                                                    (0.072, -0.034), (0.072, 0.034))],
               THATCH, STRAW, bevel=0.002)
    else:
        p.hull([(x, y, z) for x in (-0.04, 0.04) for (y, z) in ((0.078, -0.03), (0.078, 0.03), (0.105, 0.0),
                                                                    (0.074, -0.03), (0.074, 0.03))],
               roof, TILE_TINT, bevel=0.0015)
    return p


# --- church and market ----------------------------------------------------------------------------------------------

def church(name, w=0.2, d=0.11, wall=0.1, tower=0.24, spire=0.13, seed=3):
    """A stone church: nave along X under a slate roof with buttresses and lancet windows, an arched west door on the
    front, and a square tower at the +X end with belfry openings and a slate spire crowned by a cross."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    p.box(-hw - 0.008, hw + 0.008, FOOT, 0.012, -hd - 0.008, hd + 0.008, RUBBLE, STONE_DARK, bevel=0.002)
    with p.walls():
        p.box(-hw, hw, 0.012, wall, -hd, hd, ASHLAR, CHURCH, bevel=0.002)
    for i in range(3):
        x = -hw + 0.03 + i * (w - 0.08) / 2.4
        # a lancet: a tall cut with a pointed head
        p.cut(x - 0.008, x + 0.008, 0.035, 0.07, hd - 0.009, hd + 0.02, PLAIN, GLASS)
        p.cut_hull([(x - 0.008, 0.07, hd - 0.009), (x + 0.008, 0.07, hd - 0.009), (x, 0.082, hd - 0.009),
                    (x - 0.008, 0.07, hd + 0.02), (x + 0.008, 0.07, hd + 0.02), (x, 0.082, hd + 0.02)], PLAIN, GLASS)
        p.box(x - 0.011, x + 0.011, 0.031, 0.035, hd - 0.002, hd + 0.005, ASHLAR, shade(CHURCH, 0.9))
        if i < 2:  # buttresses between the windows
            bx = x + (w - 0.08) / 4.8
            p.box(bx - 0.007, bx + 0.007, FOOT, wall * 0.8, hd - 0.002, hd + 0.014, ASHLAR, CHURCH, taper=0.0,
                  bevel=0.0015)
            p.hull([(bx - 0.007, wall * 0.8, hd + 0.014), (bx + 0.007, wall * 0.8, hd + 0.014),
                    (bx - 0.007, wall * 0.8, hd), (bx + 0.007, wall * 0.8, hd), (bx - 0.007, wall * 0.92, hd),
                    (bx + 0.007, wall * 0.92, hd)], ASHLAR, shade(CHURCH, 0.92))
    # west door on the -X gable end, facing -X? The camera sees the front: put a porch door on the front near -X
    dx = -hw + 0.028
    p.cut(dx - 0.013, dx + 0.013, 0.012, 0.055, hd - 0.01, hd + 0.02, WOOD, shade(BEAM, 0.7))
    p.cut_hull([(dx - 0.013, 0.055, hd - 0.01), (dx + 0.013, 0.055, hd - 0.01), (dx, 0.068, hd - 0.01),
                (dx - 0.013, 0.055, hd + 0.02), (dx + 0.013, 0.055, hd + 0.02), (dx, 0.068, hd + 0.02)], WOOD,
               shade(BEAM, 0.7))
    p.box(dx - 0.013, dx + 0.013, 0.012, 0.06, hd - 0.01, hd - 0.007, WOOD, DOOR)
    p.box(dx - 0.017, dx + 0.017, FOOT, 0.012, hd, hd + 0.016, ASHLAR, STONE)
    top = gable_roof(p, hw, hd, wall, 0.085, SLATE, SLATE_TINT, gable_kind=ASHLAR, gable_tint=CHURCH, over=0.012)
    # tower
    t = 0.042
    tx = hw + t - 0.012
    with p.walls():
        p.box(tx - t, tx + t, FOOT, tower, -t, t, ASHLAR, CHURCH, bevel=0.002)
    p.box(tx - t - 0.005, tx + t + 0.005, FOOT, 0.02, -t - 0.005, t + 0.005, RUBBLE, STONE_DARK, bevel=0.002)
    for y in (tower * 0.45, tower - 0.006):  # string courses
        p.box(tx - t - 0.003, tx + t + 0.003, y - 0.004, y + 0.002, -t - 0.003, t + 0.003, ASHLAR, shade(CHURCH, 0.9))
    for face in range(2):  # belfry openings cut through on the front and the +X side
        with p.place(tx, 0, yaw=face * math.pi / 2):
            p.cut(-0.01, 0.01, tower - 0.06, tower - 0.024, t - 0.02, t + 0.02, PLAIN, grey(0.1))
            p.cut_hull([(-0.01, tower - 0.024, t - 0.02), (0.01, tower - 0.024, t - 0.02), (0, tower - 0.014, t - 0.02),
                        (-0.01, tower - 0.024, t + 0.02), (0.01, tower - 0.024, t + 0.02), (0, tower - 0.014, t + 0.02)],
                       PLAIN, grey(0.1))
            p.cut(-0.005, 0.005, tower * 0.55, tower * 0.55 + 0.022, t - 0.008, t + 0.02, PLAIN, GLASS)
    for sx in (-1, 1):  # corner pinnacles
        for sz in (-1, 1):
            p.cone(tx + sx * (t - 0.004), sz * (t - 0.004), 0.006, tower, tower + 0.025, ASHLAR, CHURCH, n=4,
                   phase=math.pi / 4)
    p.cone(tx, 0, t * 0.95, tower, tower + spire, SLATE, SLATE_TINT, n=8, phase=math.pi / 8, bevel=0.0015)
    cy = tower + spire
    p.box(tx - 0.0018, tx + 0.0018, cy - 0.004, cy + 0.03, -0.0018, 0.0018, PLAIN, srgb(0xC9A44A))
    p.box(tx - 0.009, tx + 0.009, cy + 0.016, cy + 0.0195, -0.0018, 0.0018, PLAIN, srgb(0xC9A44A))
    return p


def stall(p: Part, x, z, yaw, colour):
    """A market stall: a trestle counter heaped with produce under a striped awning on four posts."""
    with p.place(x, z, yaw):
        w, d = 0.064, 0.04
        for sx in (-1, 1):
            for sz in (-1, 1):
                p.box(sx * w / 2 - 0.003, sx * w / 2 + 0.003, 0.0, 0.07 if sz < 0 else 0.058, sz * d / 2 - 0.003,
                      sz * d / 2 + 0.003, WOOD, BEAM)
        p.box(-w / 2, w / 2, 0.022, 0.03, -0.004, d / 2, WOOD, OAK)
        for k, colour_f in enumerate(FRUIT):
            p.mound(-w / 3 + k * w / 3, d / 4, 0.01, 0.008, 0.04, PLAIN, colour_f, rings=2, n=6, y0=0.029)
        stripes = 5
        for k in range(stripes):
            x0 = -w / 2 - 0.006 + k * (w + 0.012) / stripes
            x1 = x0 + (w + 0.012) / stripes
            c = colour if k % 2 == 0 else CANVAS
            p.hull([(xx, y, zz) for xx in (x0, x1) for (y, zz) in ((0.074, -d / 2 - 0.006), (0.0765, -d / 2 - 0.006),
                                                                      (0.056, d / 2 + 0.012), (0.0585, d / 2 + 0.012))],
                   PLAIN, c)
            p.hull([(xx, y, d / 2 + 0.012) for xx in (x0, x1) for y in (0.046, 0.0585)] +
                   [(xx, y, d / 2 + 0.0145) for xx in (x0, x1) for y in (0.046, 0.0585)], PLAIN, c)


def market(name, r=0.135):
    """A cobbled square with a kerb, four striped stalls, crates and a cart: it tilts with the ground."""
    p = Part(name, 17)
    n = 10
    ring = [(math.cos(i * math.tau / n + 0.3) * r, math.sin(i * math.tau / n + 0.3) * r) for i in range(n)]
    p.prism([(x * 1.04, z * 1.04) for x, z in ring], FOOT / 2, 0.004, RUBBLE, STONE_DARK)
    p.prism(ring, 0.0, 0.007, ASHLAR, grey(0.84))
    stall(p, -0.07, -0.06, 0.25, CLOTH[0])
    stall(p, 0.072, -0.055, -0.3, CLOTH[1])
    stall(p, -0.075, 0.06, -0.2 + math.pi, CLOTH[2])
    for x, z in ((0.05, 0.06), (0.065, 0.075), (0.04, 0.08)):  # crates
        p.box(x - 0.008, x + 0.008, 0.006, 0.02, z - 0.008, z + 0.008, WOOD, OAK)
    return p


# --- the settlements ------------------------------------------------------------------------------------------------

def cottage():
    return [
        at(house("house", w=0.19, d=0.13, wall=0.088, rise=0.1, seed=1, shutters=srgb(0x4F7A4A)), 0.06, -0.22, 0.25),
        at(garden("ground_garden"), -0.32, 0.12, -0.15),
        at(haystack("haystack"), 0.42, 0.2),
        at(woodshed("woodshed"), 0.48, -0.16, -0.9),
        at(barrels("barrels"), 0.12, 0.16, 0.4),
    ]


def hamlet():
    return [
        at(house("house_a", seed=0, shutters=srgb(0x4F7A4A)), 0.05, -0.44, 0.2),
        at(house("house_b", w=0.13, d=0.1, seed=1, walls=CREAM, chimney_at=0.0), -0.46, -0.1, -0.5),
        at(house("house_c", w=0.15, d=0.11, wall=0.078, seed=2, walls=WHITE, shutters=srgb(0x7A4A3A)), 0.46, 0.06, 0.7),
        at(well("well"), -0.02, 0.0),
        at(garden("ground_garden", w=0.22, d=0.14, rows=4), -0.22, 0.42, 0.1),
        at(haystack("haystack"), 0.24, 0.46),
        at(haystack("haystack_b", r=0.033, h=0.07), 0.36, 0.38),
    ]


def village():
    return [
        at(church("church"), -0.08, -0.46),
        at(house("house_a", seed=0, hip=0.5), -0.5, -0.1, -0.45),
        at(house("house_b", roof="tile", walls=CREAM, rise=0.075, seed=1, shutters=srgb(0x4F7A4A)), 0.5, -0.08, 0.5),
        at(house("house_c", w=0.14, seed=2), -0.18, 0.42, 0.15),
        at(house("house_d", w=0.12, d=0.1, roof="tile", rise=0.07, chimney_at=0.0, seed=3), 0.28, 0.46, -0.3),
        at(well("well", roof=TILE), 0.06, 0.02),
        at(garden("ground_garden", w=0.18, d=0.12, rows=3), -0.56, 0.3, 0.3),
        at(haystack("haystack"), 0.56, 0.32),
    ]


def town():
    two = dict(w=0.12, d=0.1, wall=0.13, rise=0.075, roof="tile", storeys=2)
    return [
        at(church("church", w=0.22, d=0.12, wall=0.11, tower=0.3, spire=0.17), -0.14, -0.5),
        at(market("ground_market"), 0.02, 0.04),
        at(house("house_a", walls=WHITE, seed=0, **two), 0.42, -0.34, 0.35),
        at(house("house_b", walls=CREAM, seed=1, **two), 0.6, 0.04, 1.2),
        at(house("house_c", walls=WHITE, seed=2, shutters=srgb(0x4F6E8A), **two), 0.36, 0.46, -0.4),
        at(house("house_d", walls=OCHRE, seed=3, **two), -0.12, 0.54, 0.1),
        at(house("house_e", walls=WHITE, seed=4, **two), -0.54, 0.24, -0.6),
        at(house("house_f", w=0.14, d=0.11, wall=0.085, roof="slate", walls=CREAM, seed=5), -0.58, -0.16, -0.2),
        at(well("well", roof=TILE), 0.24, -0.12),
    ]


MODELS = {
    "improvement_improvement_cottage": cottage,
    "improvement_improvement_hamlet": hamlet,
    "improvement_improvement_village": village,
    "improvement_improvement_town": town,
}
