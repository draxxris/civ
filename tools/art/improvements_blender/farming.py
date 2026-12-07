"""Farms, pastures, orchards, plantations, wineries, dome farms and wells, modelled after
tools/art/sources/improvements/farming/ (buildings.png: cottage, stable, plantation house, winery; modern.png: dome farm,
pump house and water tower, oil well).

Field crops are not geometry: the farm, winery and plantation lay a cover (kit_farm.cover) over most of the
tile, painted with a generated field texture (src/Ariel.Godot/Improvements), and stand a small building on it.
Orchards, pastures and the modern sites stay modelled, since their trees, fences and machines stand up from the ground.
"""
from __future__ import annotations

import math
import random

import bmesh
from mathutils import Matrix

from . import kit_farm as KIT
from .kit_farm import (BOARDS, CLOTH, FOLIAGE, FOOT, GLASS, GLOW, METAL, PANEL, PLAIN, STONE, TILE, P, Part, cover,
                       faces_of, paint)
from .farm_props import (CLAY_TILES, DOOR_GREEN, DOOR_OAK, FIELDSTONE, FIELDSTONE_DARK, HAY_GOLD, LIMESTONE, PANE,
                         SHINGLES, SHINGLES_DARK, SHUTTER_BROWN, SHUTTER_GREEN, THATCH_DARK, THATCH_GOLD, TIMBER,
                         TIMBER_LIGHT, WEATHERED, WHITEWASH, bale, barrel, barrel_lying, chimney, crate, fence_run,
                         haystack, log_pile, tree)

# Buildings, machines and animals are drawn this much larger than modelled, to read from the strategy camera.
SCALE = 1.25


def patch(radius, wobble=0.05, lobes=(3, 5), phase=0.0):
    """A roundish outline of about radius, wandering in and out, for a cover that stays inside its tile however the
    model is turned."""
    return lambda a: radius + wobble * (math.sin(lobes[0] * a + phase) * 0.6 + math.sin(lobes[1] * a + 2.1 + phase) * 0.4)


def cottage(name, x, z, yaw=0.0):
    """The farm worker's cottage: whitewashed walls in a dark timber frame on a fieldstone plinth, a deep thatched roof,
    an oak door and shuttered casements set into the walls, a stone chimney and a thatched lean-to with firewood."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.2, 0.13, 0.115
    p.box(-W / 2 - 0.008, W / 2 + 0.008, FOOT, 0.02, -D / 2 - 0.008, D / 2 + 0.008, FIELDSTONE, bevel=0.004)
    p.walls(W, D, 0.02, H, WHITEWASH)
    f = faces_of(W, D)
    # Timber frame standing proud of the wall: corner posts, sill and plate, studs either side of the openings.
    t = 0.009
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.box(sx * W / 2 - t / 2, sx * W / 2 + t / 2, 0.02, H, sz * D / 2 - t / 2, sz * D / 2 + t / 2, TIMBER)
    for name_, length in (("front", W), ("back", W), ("right", D), ("left", D)):
        fr = f[name_]
        p.box(-length / 2, length / 2, H - 0.009, H, 0, 0.004, TIMBER, frame=fr, skip=("k0",))
        p.box(-length / 2, length / 2, 0.02, 0.028, 0, 0.004, TIMBER, frame=fr, skip=("k0",))
    for u in (-0.032, 0.032):
        p.box(u - 0.004, u + 0.004, 0.028, H - 0.009, 0, 0.004, TIMBER, frame=f["front"], skip=("k0",))
    p.beam(f["back"].pt(-0.09, 0.03, 0.003), f["back"].pt(-0.02, H - 0.01, 0.003), 0.007, TIMBER, h=0.006)
    p.beam(f["back"].pt(0.09, 0.03, 0.003), f["back"].pt(0.02, H - 0.01, 0.003), 0.007, TIMBER, h=0.006)
    # Door and windows, cut into the wall.
    p.opening(f["front"], -0.017, 0.017, 0.022, 0.082, DOOR_OAK, depth=0.01, frame_paint=TIMBER)
    for u in (-0.066, 0.066):
        p.opening(f["front"], u - 0.014, u + 0.014, 0.05, 0.078, PANE, depth=0.008, frame_paint=TIMBER, bars=True)
        p.shutters(f["front"], u - 0.014, u + 0.014, 0.05, 0.078, SHUTTER_BROWN)
    p.opening(f["left"], -0.014, 0.014, 0.05, 0.078, PANE, depth=0.008, frame_paint=TIMBER, bars=True)
    p.opening(f["back"], -0.014, 0.014, 0.05, 0.078, PANE, depth=0.008, frame_paint=TIMBER, bars=True)
    # A doorstep.
    p.box(-0.024, 0.024, FOOT, 0.016, D / 2, D / 2 + 0.018, FIELDSTONE_DARK, bevel=0.003)
    top = p.gable(W, D, H, 0.095, 0.022, THATCH_GOLD, WHITEWASH, thick=0.022, ridge=THATCH_DARK, overx=0.02)
    chimney(p, -W / 2 + 0.035, -0.022, H - 0.02, top + 0.03)
    # Lean-to on the right: posts carrying a thatched slope down from the wall, firewood stacked under it.
    lx0, lx1 = W / 2, W / 2 + 0.075
    for zz in (-D / 2 + 0.008, D / 2 - 0.008):
        p.box(lx1 - 0.006, lx1, FOOT * 0.4, 0.062, zz - 0.003, zz + 0.003, TIMBER)
    slope = []
    for zz in (-D / 2 - 0.012, D / 2 + 0.012):
        slope += [(lx0, H - 0.005, zz), (lx1 + 0.02, 0.058, zz), (lx0, H - 0.02, zz), (lx1 + 0.02, 0.045, zz)]
    p.hull(slope, THATCH_GOLD)
    log_pile(p, (lx0 + lx1) / 2, 0.0, length=0.05, r=0.008, rows=(4, 3, 2), along_x=False)
    return p


def farm():
    """A worker's cottage, a rick and bales by the house. The fields are not part of the model: the scene extras ask the
    renderer to lay them out over the tile (FARM_EXTRAS)."""
    yard = Part("yard", 0.3, -0.3)
    haystack(yard, 0.0, 0.0, seed=3)
    haystack(yard, 0.1, -0.06, r=0.038, h=0.078, seed=4)
    bale(yard, -0.02, 0.1, yaw=0.4)
    bale(yard, 0.04, 0.12, yaw=-0.2)
    return [
        cottage("cottage", -0.04, -0.3, 0.55),
        yard,
    ]


# Pasture: a board stable, a railed paddock and horses.

COAT_BAY, COAT_GREY, COAT_BLACK = paint(0x7B4A2A, CLOTH), paint(0xB9B2A6, CLOTH), paint(0x3B2A1E, CLOTH)
MANE = paint(0x2A1D14, CLOTH)
HOOF = paint(0x2A2420)
OPENING = paint(0x2A2018)


def horse(name, x, z, yaw, coat, grazing=False):
    """A horse standing along +X: barrel body, four legs, a neck up (or down to the grass), head, mane and tail."""
    p = Part(name, x, z, yaw)
    L, top, belly = 0.05, 0.088, 0.056
    p.box(-L, L, belly, top, -0.016, 0.016, coat, bevel=0.011)
    for lx in (-L + 0.012, L - 0.012):
        for lz in (-0.009, 0.009):
            p.beam((lx, belly + 0.006, lz), (lx + 0.002, 0.004, lz), 0.009, coat)
            p.box(lx - 0.004, lx + 0.006, FOOT * 0.2, 0.006, lz - 0.004, lz + 0.004, HOOF)
    if grazing:
        neck_top, head = (L + 0.03, 0.04, 0.0), (L + 0.045, 0.012, 0.0)
    else:
        neck_top, head = (L + 0.022, 0.118, 0.0), (L + 0.042, 0.112, 0.0)
    p.beam((L - 0.008, top - 0.012, 0.0), neck_top, 0.02, coat, h=0.016)
    p.beam(neck_top, head, 0.016, coat, h=0.014)
    p.beam((L - 0.014, top + 0.002, 0.0), (neck_top[0] - 0.002, neck_top[1] + 0.006, 0.0), 0.006, MANE)
    p.beam((-L + 0.002, top - 0.006, 0.0), (-L - 0.018, belly - 0.01, 0.0), 0.008, MANE)
    return p


def stable(name, x, z, yaw):
    """A board stable: weathered upright boards, a shingle roof, two stall doors (top halves open) and a hay loft
    door in the gable."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.24, 0.14, 0.1
    p.box(-W / 2 - 0.006, W / 2 + 0.006, FOOT, 0.012, -D / 2 - 0.006, D / 2 + 0.006, FIELDSTONE_DARK, bevel=0.003)
    p.walls(W, D, 0.012, H, WEATHERED)
    f = faces_of(W, D)
    for u in (-0.05, 0.05):
        p.opening(f["front"], u - 0.03, u + 0.03, 0.012, 0.075, OPENING, depth=0.02, frame_paint=TIMBER)
        p.box(u - 0.03, u + 0.03, 0.012, 0.044, -0.012, -0.004, paint(0x6B5038, BOARDS), frame=f["front"], skip=())
        p.beam(f["front"].pt(u - 0.028, 0.016, -0.003), f["front"].pt(u + 0.028, 0.041, -0.003), 0.005, TIMBER, h=0.003)
    p.opening(f["right"], -0.022, 0.022, 0.02, 0.07, OPENING, depth=0.02, frame_paint=TIMBER)
    for name_, length in (("front", W), ("back", W), ("right", D), ("left", D)):
        p.box(-length / 2 - 0.005, length / 2 + 0.005, H - 0.008, H, 0, 0.005, TIMBER, frame=f[name_], skip=("k0",))
    p.gable(W, D, H, 0.075, 0.03, SHINGLES, WEATHERED, thick=0.012, ridge=SHINGLES_DARK, overx=0.02)
    g = f["right"]
    p.box(-0.02, 0.02, H + 0.008, H + 0.045, -0.002, 0.004, OPENING, frame=g, skip=("k0",))
    p.blob(g.pt(0.0, H + 0.016, 0.004), 0.016, HAY_GOLD, seed=2, squash=0.6, subdiv=0)
    return p


def pasture():
    """A board stable at the back, a railed paddock across the front with three horses, a trough and hay."""
    fence = Part("fence", 0.05, 0.12)
    corners = [(-0.46, -0.16), (-0.1, -0.36), (0.42, -0.3), (0.5, 0.18), (0.12, 0.44), (-0.4, 0.3)]
    for k in range(len(corners)):
        a, b = corners[k], corners[(k + 1) % len(corners)]
        fence_run(fence, a, b, max(3, int(math.dist(a, b) / 0.1) + 1), h=0.05)
    trough = Part("trough", -0.2, 0.26, 0.4)
    trough.box(-0.045, 0.045, FOOT * 0.3, 0.022, -0.014, 0.014, TIMBER_LIGHT, bevel=0.003)
    trough.box(-0.04, 0.04, 0.012, 0.0225, -0.009, 0.009, paint(0x3D6F8F, GLASS))
    hay = Part("hay", 0.5, -0.4)
    haystack(hay, 0.0, 0.0, seed=7)
    haystack(hay, 0.1, 0.06, r=0.036, h=0.075, seed=8)
    return [
        stable("stable", -0.2, -0.46, 0.18),
        fence,
        horse("horse", -0.06, 0.1, 0.5, COAT_BAY),
        horse("horse_b", 0.24, 0.24, 2.6, COAT_GREY, grazing=True),
        horse("horse_c", 0.26, -0.02, -0.5, COAT_BLACK, grazing=True),
        trough, hay,
    ]


# Orchard: apple trees in rows, a fruit shed and crates.

APPLE = paint(0xC8382A)


def fruit_shed(name, x, z, yaw):
    """An open-fronted board shed under a shingle lean-to roof, crates of apples inside and out."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.16, 0.1, 0.085
    p.box(-W / 2, W / 2, FOOT, 0.008, -D / 2, D / 2, FIELDSTONE_DARK, bevel=0.003)
    p.box(-W / 2, W / 2, 0.008, H + 0.02, -D / 2, -D / 2 + 0.008, WEATHERED)
    for sx in (-1, 1):
        p.box(sx * W / 2 - 0.004, sx * W / 2 + 0.004, 0.008, H + 0.02, -D / 2, D / 2 - 0.02, WEATHERED)
        p.box(sx * (W / 2 - 0.004) - 0.004, sx * (W / 2 - 0.004) + 0.004, 0.008, H, D / 2 - 0.008, D / 2, TIMBER)
    slope = []
    for xx in (-W / 2 - 0.015, W / 2 + 0.015):
        slope += [(xx, H + 0.032, -D / 2 - 0.015), (xx, H - 0.004, D / 2 + 0.02), (xx, H + 0.02, -D / 2 - 0.015),
                  (xx, H - 0.016, D / 2 + 0.02)]
    p.hull(slope, SHINGLES)
    for cx, cz, y in ((-0.04, -0.01, 0.008), (0.0, -0.01, 0.008), (-0.02, -0.01, 0.032), (0.045, 0.06, 0.0),
                      (0.075, 0.075, 0.0)):
        crate(p, cx, cz, s=0.034, y=y)
        p.box(cx - 0.013, cx + 0.013, y + 0.0272, y + 0.031, cz - 0.013, cz + 0.013, APPLE)
    return p


def orchard():
    """Three rows of apple trees across the tile, a fruit shed with crates, a ladder against a tree."""
    trees = []
    rows = [(-0.42, (-0.36, -0.06, 0.24)), (-0.06, (-0.5, -0.2, 0.1, 0.4)), (0.3, (-0.36, -0.06, 0.24))]
    k = 0
    for i, (z, xs) in enumerate(rows):
        part = Part(f"trees_{i}", 0.0, z)
        for x in xs:
            tree(part, x, 0.0, h=0.2 + 0.02 * ((k * 7) % 3), r=0.075, seed=k, lobes=2, fruit=APPLE)
            k += 1
        trees.append(part)
    ladder = Part("ladder", -0.02, 0.36, 0.2)
    for sx in (-1, 1):
        ladder.beam((sx * 0.012, 0.0, 0.03), (sx * 0.012, 0.13, -0.004), 0.005, TIMBER_LIGHT)
    for t in range(1, 6):
        y = t * 0.022
        zz = 0.03 - 0.034 * y / 0.13
        ladder.beam((-0.012, y, zz), (0.012, y, zz), 0.004, TIMBER_LIGHT)
    return trees + [fruit_shed("shed", 0.44, -0.24, -0.5), ladder]


# Plantation: rows of bushes (a cover), the planter's house with a veranda, a tobacco drying shed.

CLAPBOARD = paint(0xF0ECE2, BOARDS)
TOBACCO = paint(0xC19A3E, FOLIAGE)
BRICK = paint(0x9C4A32, STONE)


def plantation_house(name, x, z, yaw):
    """A white clapboard house on a brick footing, a hipped clay tile roof, green-shuttered sash windows and a deep
    veranda on posts across the front under its own roof, steps up to the door."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.24, 0.15, 0.13
    p.box(-W / 2 - 0.004, W / 2 + 0.004, FOOT, 0.022, -D / 2 - 0.004, D / 2 + 0.004, BRICK, bevel=0.002)
    p.walls(W, D, 0.022, H, CLAPBOARD)
    f = faces_of(W, D)
    p.opening(f["front"], -0.016, 0.016, 0.028, 0.08, DOOR_GREEN, depth=0.01, frame_paint=WHITEWASH)
    for u in (-0.08, -0.042, 0.042, 0.08):
        p.opening(f["front"], u - 0.011, u + 0.011, 0.034, 0.075, PANE, depth=0.008, frame_paint=WHITEWASH, bars=True)
        p.shutters(f["front"], u - 0.011, u + 0.011, 0.034, 0.075, SHUTTER_GREEN)
    for u in (-0.042, 0.042):
        p.opening(f["right"], u - 0.011, u + 0.011, 0.04, 0.08, PANE, depth=0.008, frame_paint=WHITEWASH, bars=True)
        p.shutters(f["right"], u - 0.011, u + 0.011, 0.04, 0.08, SHUTTER_GREEN)
    for u in (-0.08, 0.0, 0.08):
        p.opening(f["front"], u - 0.011, u + 0.011, 0.093, 0.122, PANE, depth=0.008, frame_paint=WHITEWASH, bars=True)
    # The veranda: floor, posts, rail, steps and its own tiled roof.
    vz0, vz1 = D / 2, D / 2 + 0.06
    p.box(-W / 2, W / 2, FOOT, 0.022, vz0, vz1, BRICK, bevel=0.002)
    p.box(-W / 2 - 0.002, W / 2 + 0.002, 0.022, 0.028, vz0, vz1 + 0.002, paint(0x9A8B78, BOARDS))
    for k in range(6):
        u = -W / 2 + 0.006 + k * (W - 0.012) / 5
        p.box(u - 0.004, u + 0.004, 0.028, 0.088, vz1 - 0.008, vz1, WHITEWASH)
    for x0, x1 in ((-W / 2, -0.03), (0.03, W / 2)):
        p.box(x0, x1, 0.045, 0.05, vz1 - 0.006, vz1 - 0.002, WHITEWASH)
    p.box(-0.03, 0.03, FOOT, 0.012, vz1, vz1 + 0.02, BRICK, bevel=0.002)
    porch = []
    for xx in (-W / 2 - 0.01, W / 2 + 0.01):
        porch += [(xx, 0.105, vz0 - 0.002), (xx, 0.088, vz1 + 0.012), (xx, 0.097, vz0 - 0.002), (xx, 0.081, vz1 + 0.012)]
    p.hull(porch, CLAY_TILES)
    top = p.hip(W, D, H, 0.085, 0.022, CLAY_TILES, thick=0.012)
    p.box(0.06, 0.088, H, top - 0.012, -0.02, 0.008, BRICK, bevel=0.002)
    p.box(0.056, 0.092, top - 0.012, top - 0.004, -0.024, 0.012, BRICK)
    return p


def drying_shed(name, x, z, yaw):
    """An open-sided tobacco barn: posts and braces under a steep shingle roof, leaves hung in rows from the beams."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.2, 0.12, 0.085
    for xx in (-W / 2, 0.0, W / 2):
        for zz in (-D / 2, D / 2):
            p.box(xx - 0.005, xx + 0.005, FOOT * 0.4, H, zz - 0.005, zz + 0.005, TIMBER)
    for zz in (-D / 2, D / 2):
        p.box(-W / 2 - 0.005, W / 2 + 0.005, H - 0.01, H, zz - 0.006, zz + 0.006, TIMBER)
    for xx in (-W / 2, W / 2):
        p.box(xx - 0.006, xx + 0.006, H - 0.01, H, -D / 2, D / 2, TIMBER)
    for row in range(3):
        zz = -D / 2 + (row + 1) * D / 4
        p.box(-W / 2, W / 2, H - 0.012, H - 0.006, zz - 0.002, zz + 0.002, TIMBER)
        for k in range(7):
            xx = -W / 2 + 0.016 + k * (W - 0.032) / 6
            p.box(xx - 0.007, xx + 0.007, H - 0.055, H - 0.012, zz - 0.003, zz + 0.003, TOBACCO)
    p.box(-W / 2, -W / 2 + 0.008, 0.0, H, -D / 2, D / 2, WEATHERED)
    p.gable(W, D, H, 0.08, 0.025, SHINGLES, WEATHERED, thick=0.01, ridge=SHINGLES_DARK, overx=0.02)
    return p


def plantation():
    return [
        cover(None, "plantation", patch(0.62, 0.05, phase=1.0), tile=0.9, angle=0.0, feather=0.14, seed=2),
        plantation_house("house", -0.1, -0.36, 0.1),
        drying_shed("drying_shed", 0.38, -0.12, -0.45),
    ]


# Winery: vineyard rows (a cover), a limestone press house with an arched cellar door, barrels and a cart.

CART_WOOD = paint(0x8E6A44, BOARDS)


def winery_house(name, x, z, yaw):
    """A limestone press house under a clay tile roof: a big arched oak door into the cellar in a ring of voussoirs,
    small green-shuttered windows, a stone chimney on the gable."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.21, 0.15, 0.11
    p.box(-W / 2 - 0.006, W / 2 + 0.006, FOOT, 0.014, -D / 2 - 0.006, D / 2 + 0.006, FIELDSTONE_DARK, bevel=0.003)
    p.walls(W, D, 0.014, H, LIMESTONE)
    f = faces_of(W, D)
    fr = f["front"]
    r, yb = 0.032, 0.014
    spring = yb + 0.045

    def arc(radius):
        return [(-math.cos(math.pi * k / 8) * radius, spring + math.sin(math.pi * k / 8) * radius) for k in range(9)]
    door = arc(r) + [(r, yb), (-r, yb)]
    p.hull([fr.pt(u, y, d) for u, y in door for d in (-0.016, 0.05)], DOOR_OAK, to="cut")
    p.hull([fr.pt(u, y, d) for u, y in door for d in (-0.016, -0.013)], DOOR_OAK)
    outer, inner = arc(r + 0.01), arc(r)
    for k in range(8):
        quad = (outer[k], outer[k + 1], inner[k + 1], inner[k])
        p.hull([fr.pt(u, y, d) for u, y in quad for d in (0.0, 0.006)], FIELDSTONE if k % 2 else LIMESTONE)
    for u in (-0.072, 0.072):
        p.opening(fr, u - 0.012, u + 0.012, 0.05, 0.078, PANE, depth=0.01, bars=True, frame_paint=TIMBER, sill=FIELDSTONE)
        p.shutters(fr, u - 0.012, u + 0.012, 0.05, 0.078, SHUTTER_GREEN)
    p.opening(f["left"], -0.012, 0.012, 0.05, 0.078, PANE, depth=0.01, bars=True, frame_paint=TIMBER, sill=FIELDSTONE)
    top = p.gable(W, D, H, 0.075, 0.024, CLAY_TILES, LIMESTONE, thick=0.012, ridge=paint(0x9A4630, TILE), overx=0.016)
    chimney(p, W / 2 - 0.02, 0.0, H - 0.02, top + 0.025, stone=LIMESTONE)
    return p


def winery():
    yard = Part("barrels", 0.3, -0.16, -0.3)
    for bx, bz in ((0.0, 0.0), (0.045, 0.0), (0.0225, 0.04)):
        barrel(yard, bx, bz)
    barrel_lying(yard, 0.03, 0.07, 0.022, along_x=True)
    cart = Part("cart", -0.32, -0.12, 0.5)
    cart.box(-0.045, 0.045, 0.03, 0.038, -0.028, 0.028, CART_WOOD)
    for sz in (-1, 1):
        cart.box(-0.045, 0.045, 0.038, 0.05, sz * 0.028 - 0.003, sz * 0.028 + 0.003, CART_WOOD)
        cart.rod((0.0, 0.022, sz * 0.034), (0.0, 0.022, sz * 0.04), 0.022, TIMBER, sides=10)
    cart.beam((0.045, 0.034, 0.0), (0.11, 0.02, 0.0), 0.006, TIMBER)
    barrel_lying(cart, 0.0, 0.062, 0.0, along_x=False)
    return [
        cover(None, "vineyard", patch(0.62, 0.05, phase=2.0), tile=0.75, angle=0.25, feather=0.14, seed=3),
        winery_house("winery", 0.0, -0.36, -0.25),
        yard, cart,
    ]


# Dome farm: geodesic greenhouse domes, a service block, a glass corridor and hydroponic beds.

COMPOSITE = paint(0xE9E6DE, PANEL)
TEAL = paint(0x2A9A9E, PANEL)
DOME_GLASS = paint(0x9ED8D6, GLASS)
FROST = paint(0xC8E8E6, GLASS)
CONCRETE = paint(0xB5B0A6, PLAIN)
STEEL = paint(0x8D9399, METAL)
PLANTS = paint(0x4E8A34, FOLIAGE)


def geodome(p: Part, x, z, r):
    """A glass geodesic dome on a composite ring wall with a teal band and a vent cap on top."""
    p.cyl(x, z, r + 0.006, r + 0.006, FOOT, 0.016, CONCRETE, sides=20)
    p.cyl(x, z, r, r, 0.016, 0.036, COMPOSITE, sides=20)
    p.cyl(x, z, r + 0.002, r + 0.002, 0.024, 0.032, TEAL, sides=20)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, -0.05), plane_no=(0, 0, 1),
                           clear_inner=True)
    p.absorb(bm, [DOME_GLASS, FROST, DOME_GLASS], matrix=Matrix.Translation(P(x, 0.036, z)) @ Matrix.Diagonal((r, r, r * 0.92, 1)))
    bm.free()
    p.cyl(x, z, r * 0.16, r * 0.14, 0.036 + r * 0.88, 0.036 + r * 0.96, COMPOSITE, sides=10)


def dome_farm():
    base = Part("base", 0.0, -0.05)
    base.box(-0.5, 0.42, FOOT, 0.012, -0.36, 0.3, CONCRETE, bevel=0.01)
    big = Part("dome", -0.22, -0.16)
    geodome(big, 0.0, 0.0, 0.2)
    small = Part("dome_b", 0.26, -0.2)
    geodome(small, 0.0, 0.0, 0.15)
    corridor = Part("corridor", 0.04, -0.17)
    corridor.rod((-0.04, 0.035, 0.0), (0.12, 0.035, 0.0), 0.026, FROST, sides=10)
    for xx in (-0.02, 0.03, 0.08):
        corridor.rod((xx - 0.003, 0.035, 0.0), (xx + 0.003, 0.035, 0.0), 0.029, TEAL, sides=10)
    block = Part("service", 0.16, 0.14, -0.15)
    W, D, H = 0.2, 0.12, 0.085
    block.walls(W, D, 0.0, H, COMPOSITE)
    f = faces_of(W, D)
    block.box(-W / 2 - 0.002, W / 2 + 0.002, 0.05, 0.06, -D / 2 - 0.002, D / 2 + 0.002, TEAL)
    block.opening(f["front"], -0.06, -0.025, 0.0, 0.06, TEAL, depth=0.01, frame_paint=STEEL)
    block.opening(f["front"], 0.02, 0.07, 0.025, 0.045, paint(0x2C3640, GLASS), depth=0.006)
    block.box(-W / 2 - 0.004, W / 2 + 0.004, H, H + 0.008, -D / 2 - 0.004, D / 2 + 0.004, paint(0xCFCBC2, PANEL))
    block.box(0.02, 0.07, H + 0.008, H + 0.03, -0.03, 0.01, STEEL, bevel=0.003)
    block.rod((-0.06, H + 0.008, -0.02), (-0.06, H + 0.07, -0.02), 0.002, STEEL)
    beds = Part("beds", -0.18, 0.26, 0.1)
    for k in range(4):
        zz = -0.06 + k * 0.04
        beds.box(-0.13, 0.13, FOOT * 0.3, 0.02, zz - 0.014, zz + 0.014, COMPOSITE, bevel=0.003)
        beds.box(-0.125, 0.125, 0.02, 0.032, zz - 0.01, zz + 0.01, PLANTS)
    return [base, big, small, corridor, block, beds]


# Groundwater well: a concrete pump house with pipes, a steel water tower, an irrigated field with a pivot arm.

PIPE_BLUE = paint(0x4F6A82, METAL)


def water_tower(name, x, z):
    p = Part(name, x, z)
    legs, spread, top = 0.2, 0.065, 0.045

    def at(y):
        return spread + (top - spread) * y / legs
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.beam((sx * spread, FOOT * 0.3, sz * spread), (sx * top, legs, sz * top), 0.009, STEEL)
            p.box(sx * spread - 0.012, sx * spread + 0.012, FOOT, 0.006, sz * spread - 0.012, sz * spread + 0.012, CONCRETE)
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for y0, y1 in ((0.02, 0.1), (0.1, 0.18)):
        for k in range(4):
            a, b = corners[k], corners[(k + 1) % 4]
            p.beam((a[0] * at(y0), y0, a[1] * at(y0)), (b[0] * at(y1), y1, b[1] * at(y1)), 0.004, STEEL)
            p.beam((a[0] * at(y1), y1, a[1] * at(y1)), (b[0] * at(y1), y1, b[1] * at(y1)), 0.005, STEEL)
    tank = paint(0xA9B4BA, METAL)
    p.cyl(0, 0, 0.068, 0.068, legs, legs + 0.07, tank, sides=16)
    p.cyl(0, 0, 0.074, 0.074, legs - 0.004, legs + 0.004, STEEL, sides=16)
    p.cyl(0, 0, 0.07, 0.012, legs + 0.07, legs + 0.1, tank, sides=16)
    p.cyl(0, 0, 0.012, 0.012, legs + 0.1, legs + 0.11, STEEL, sides=8)
    p.rod((0.0, 0.03, 0.0), (0.0, legs, 0.0), 0.008, PIPE_BLUE)
    return p


def pump_house(name, x, z, yaw):
    p = Part(name, x, z, yaw)
    W, D, H = 0.13, 0.11, 0.085
    p.box(-W / 2 - 0.01, W / 2 + 0.03, FOOT, 0.01, -D / 2 - 0.01, D / 2 + 0.035, CONCRETE, bevel=0.003)
    p.walls(W, D, 0.01, H, paint(0xC4BFB4, PANEL))
    f = faces_of(W, D)
    p.opening(f["front"], -0.02, 0.02, 0.01, 0.07, paint(0x6E7880, METAL), depth=0.008, frame_paint=STEEL)
    p.opening(f["right"], -0.02, 0.02, 0.05, 0.066, paint(0x2A2E33, METAL), depth=0.006, bars=True, frame_paint=STEEL)
    p.box(-W / 2 - 0.006, W / 2 + 0.006, H, H + 0.01, -D / 2 - 0.006, D / 2 + 0.006, paint(0xA8A398, PANEL), bevel=0.002)
    p.rod((W / 2 - 0.02, H + 0.01, 0.0), (W / 2 - 0.02, H + 0.035, 0.0), 0.009, PIPE_BLUE)
    p.rod((W / 2 - 0.02, H + 0.035, 0.0), (W / 2 + 0.05, H + 0.035, 0.0), 0.009, PIPE_BLUE)
    p.rod((W / 2 + 0.05, H + 0.035, 0.0), (W / 2 + 0.05, 0.01, 0.0), 0.009, PIPE_BLUE)
    p.rod((W / 2 + 0.05, 0.02, 0.0), (W / 2 + 0.2, 0.02, 0.0), 0.008, PIPE_BLUE)
    for yy in (0.045, 0.075):
        p.cyl(W / 2 + 0.05, 0.0, 0.012, 0.012, yy, yy + 0.006, STEEL, sides=8)
    p.box(-0.035, -0.025, 0.0, 0.03, D / 2 + 0.02, D / 2 + 0.028, paint(0xD9B13A))
    return p


def pivot(name, x, z, length, yaw):
    """A centre-pivot irrigation arm: a tower at the pivot, a pipe truss on wheeled towers out across the field."""
    p = Part(name, x, z, yaw)
    p.cyl(0, 0, 0.016, 0.01, FOOT * 0.3, 0.07, STEEL, sides=6)
    n = 3
    for k in range(1, n + 1):
        xx = length * k / n
        for sz in (-1, 1):
            p.beam((xx, 0.0, sz * 0.016), (xx, 0.055, 0.0), 0.004, STEEL)
        p.rod((xx, 0.008, -0.02), (xx, 0.008, 0.02), 0.009, paint(0x2A2A2A), sides=8)
    p.rod((0.0, 0.065, 0.0), (length, 0.055, 0.0), 0.005, STEEL)
    for k in range(n):
        x0, x1 = length * k / n, length * (k + 1) / n
        p.beam((x0, 0.065 - 0.01 * k / n, 0.0), ((x0 + x1) / 2, 0.035, 0.0), 0.003, STEEL)
        p.beam(((x0 + x1) / 2, 0.035, 0.0), (x1, 0.065 - 0.01 * (k + 1) / n, 0.0), 0.003, STEEL)
    return p


def groundwater_well():
    return [
        cover(None, "fields", patch(0.42, 0.03, phase=0.5), tile=1.1, angle=0.6, feather=0.12, seed=4, x=0.24, z=0.24),
        pump_house("pump_house", -0.32, -0.26, 0.15),
        water_tower("water_tower", 0.12, -0.44),
        pivot("pivot", 0.24, 0.24, 0.4, -2.2),
    ]


# Oil well: a steel lattice derrick, a nodding pumpjack, storage tanks and pipes on oil-stained ground.

DERRICK = paint(0x6E7478, METAL)
YELLOW = paint(0xD9A62A, METAL)
TANK_WHITE = paint(0xE2DED4, METAL)
TANK_RED = paint(0xB23A2C, METAL)
OIL = paint(0x1E1A17)


def derrick(name, x, z):
    p = Part(name, x, z)
    p.box(-0.08, 0.08, FOOT, 0.02, -0.08, 0.08, CONCRETE, bevel=0.004)
    h, b, t = 0.42, 0.055, 0.014
    levels = [0.02, 0.12, 0.21, 0.29, 0.36, h]

    def w(y):
        return b + (t - b) * (y - 0.02) / (h - 0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.beam((sx * b, 0.02, sz * b), (sx * t, h, sz * t), 0.008, DERRICK)
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for i in range(len(levels) - 1):
        y0, y1 = levels[i], levels[i + 1]
        for k in range(4):
            a, c = corners[k], corners[(k + 1) % 4]
            p.beam((a[0] * w(y1), y1, a[1] * w(y1)), (c[0] * w(y1), y1, c[1] * w(y1)), 0.005, DERRICK)
            p.beam((a[0] * w(y0), y0, a[1] * w(y0)), (c[0] * w(y1), y1, c[1] * w(y1)), 0.0035, DERRICK)
    p.box(-0.04, 0.04, 0.12, 0.128, -0.04, 0.04, YELLOW)
    p.box(-0.024, 0.024, h, h + 0.02, -0.024, 0.024, YELLOW, bevel=0.003)
    p.cyl(0, 0, 0.006, 0.006, h + 0.02, h + 0.032, paint(0xFF4A30, GLOW), sides=6)
    p.box(0.04, 0.08, 0.02, 0.06, -0.03, 0.03, paint(0x7D8287, PANEL), bevel=0.003)
    return p


def pumpjack(name, x, z, yaw):
    """A pumpjack seen side on (along X): skid, A-frame samson post, walking beam with the horsehead over the well,
    crank and counterweights, motor."""
    p = Part(name, x, z, yaw)
    p.box(-0.12, 0.08, FOOT, 0.012, -0.03, 0.03, CONCRETE, bevel=0.003)
    p.box(-0.11, 0.06, 0.012, 0.02, -0.022, 0.022, DERRICK)
    for sz in (-1, 1):
        p.beam((-0.03, 0.02, sz * 0.02), (0.0, 0.12, sz * 0.004), 0.008, YELLOW)
        p.beam((0.03, 0.02, sz * 0.02), (0.0, 0.12, sz * 0.004), 0.008, YELLOW)
    p.box(-0.1, 0.09, 0.118, 0.132, -0.007, 0.007, YELLOW, bevel=0.002)
    head = [(0.09, 0.148), (0.115, 0.13), (0.12, 0.1), (0.105, 0.09), (0.09, 0.105)]
    p.hull([(px, py, d) for px, py in head for d in (-0.009, 0.009)], YELLOW)
    p.rod((0.118, 0.09, 0.0), (0.118, 0.012, 0.0), 0.0015, DERRICK)
    p.cyl(0.118, 0.0, 0.008, 0.008, 0.0, 0.03, DERRICK, sides=8)
    for sz in (-1, 1):
        p.box(-0.105, -0.065, 0.03, 0.075, sz * 0.02 - 0.004, sz * 0.02 + 0.004, paint(0x4A4E52, METAL), bevel=0.003)
    p.beam((-0.085, 0.052, 0.0), (-0.085, 0.12, 0.0), 0.006, DERRICK)
    p.box(-0.12, -0.09, 0.02, 0.045, -0.018, 0.018, paint(0x3E5A73, METAL), bevel=0.003)
    return p


def oil_tank(p: Part, x, z, r=0.05, h=0.075):
    p.cyl(x, z, r + 0.006, r + 0.006, FOOT, 0.008, CONCRETE, sides=16)
    p.cyl(x, z, r, r, 0.008, h, TANK_WHITE, sides=16)
    p.cyl(x, z, r + 0.0015, r + 0.0015, h * 0.45, h * 0.62, TANK_RED, sides=16)
    p.cyl(x, z, r, r * 0.25, h, h + 0.018, TANK_WHITE, sides=16)
    p.beam((x + r * 0.7, 0.008, z + r * 0.7), (x + r * 0.7, h + 0.004, z + r * 0.7), 0.004, DERRICK)


def stain(name, x, z, rx, rz, seed):
    """A flat oil-dark patch on the ground (a ground part: it tilts with the slope)."""
    rng = random.Random(seed)
    p = Part(name, x, z)
    pts = []
    for k in range(10):
        a = -k * math.tau / 10
        s = rng.uniform(0.75, 1.15)
        pts.append((math.cos(a) * rx * s, 0.003, math.sin(a) * rz * s))
    p.poly(pts, OIL, (0.0, -1.0, 0.0))
    return p


def oil_well():
    tanks = Part("tanks", 0.38, -0.28)
    oil_tank(tanks, 0.0, 0.0)
    oil_tank(tanks, 0.12, 0.1, r=0.042, h=0.064)
    pipes = Part("pipes", 0.0, 0.0)
    pipe = paint(0x7D8287, METAL)
    for a, b in (((-0.12, 0.02, -0.26), (0.32, 0.02, -0.26)), ((0.1, 0.02, 0.34), (0.1, 0.02, -0.26)),
                 ((0.1, 0.02, 0.34), (0.2, 0.02, 0.34))):
        pipes.rod(a, b, 0.007, pipe)
    for px, pz in ((-0.12, -0.26), (0.1, -0.26), (0.1, 0.34)):
        pipes.box(px - 0.006, px + 0.006, FOOT, 0.016, pz - 0.006, pz + 0.006, CONCRETE)
    pipes.box(-0.01, 0.01, 0.0, 0.035, -0.27, -0.25, TANK_RED)
    return [
        stain("ground_stain", -0.22, -0.28, 0.13, 0.1, 1),
        stain("ground_stain_b", 0.2, 0.34, 0.11, 0.07, 2),
        derrick("derrick", -0.22, -0.28),
        pumpjack("pumpjack", 0.24, 0.34, 0.0),
        tanks, pipes,
    ]


# The farm's fields are laid out by the renderer over its tile (ImprovementRenderer.Fields.cs), cut from this cover texture.
FARM_EXTRAS = {"fields": "fields"}

MODELS = {
    "improvement_improvement_pasture": pasture,
    "improvement_improvement_farm": (farm, "tile", FARM_EXTRAS),
    "improvement_improvement_apple_farm": orchard,
    "improvement_improvement_plantation": plantation,
    "improvement_improvement_winery": winery,
    "improvement_improvement_dome_farm": dome_farm,
    "improvement_improvement_groundwater_well": groundwater_well,
    "improvement_improvement_well": oil_well,
}
