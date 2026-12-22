"""Farms, pastures, orchards, plantations, wineries, dome farms and wells, modelled after
tools/art/sources/improvements/farming/ (buildings.png: cottage, stable, plantation house, winery; modern.png: dome farm,
pump house and water tower, oil well).

A farm, plantation, winery or orchard is only its buildings here, small and at the back of the tile. What it grows is the
tile's resource, whose own model carries a small copy for the rows (tools/art/resources/rows.py), and the game sets
those out straight on the ground round the buildings (CropPlan, ImprovementRenderer.Crops.cs). The scene extra "crop"
names what is planted where the tile has no such resource. A farm without one gets a patchwork of fields (FieldPlan).
"""
from __future__ import annotations

import math
import random

import bmesh
from mathutils import Matrix, Vector

from . import kit_farm as KIT  # noqa: F401 (run.py reads it)
from .kit_farm import (BOARDS, CLOTH, FOLIAGE, FOOT, GLASS, GLOW, METAL, PANEL, PLAIN, SHINGLE, STONE, TILE, P, Part, cover,
                       faces_of, paint)
from .farm_props import (CLAY_TILES, DOOR_OAK, FIELDSTONE, FIELDSTONE_DARK, HAY_GOLD, LIMESTONE, PANE, PLANKS,
                         SHINGLES, SHINGLES_DARK, SHUTTER_BROWN, SHUTTER_GREEN, THATCH_DARK, THATCH_GOLD, TIMBER,
                         TIMBER_LIGHT, WEATHERED, WHITEWASH, bale, barrel, chimney, fence_run, haystack, log_pile)

CART_WOOD = paint(0x8E6A44, BOARDS)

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


def produce_cart(name, x, z, yaw):
    """A two-wheeled harvest cart along X, resting on its shafts' prop: a plank bed with raised sides on two big spoked
    wheels. Its load comes from the crop the tile grows (crop_load in tools/art/resources/rows.py), heaped in the bed: the
    bed's height and half sizes there (CART) are these times SCALE. A ground part, so it leans with the slope."""
    p = Part(name, x, z, yaw)
    L, W, bed, rim, r = 0.08, 0.052, 0.066, 0.098, 0.045
    p.box(-L, L, bed, bed + 0.007, -W, W, CART_WOOD, skip=())
    for s in (-1, 1):
        for k in range(2):
            y = bed + 0.006 + k * 0.014
            p.box(-L, L, y, y + 0.012, s * W - 0.003, s * W + 0.003, CART_WOOD, skip=())
            p.box(s * L - 0.003, s * L + 0.003, y, y + 0.012, -W, W, CART_WOOD, skip=())
        for u in (-L, 0.0, L):
            p.box(u - 0.005, u + 0.005, bed - 0.008, rim, s * (W + 0.005) - 0.003, s * (W + 0.005) + 0.003, TIMBER, skip=())
        wheel(p, 0.0, r, s * (W + 0.017), r)
        p.beam((L - 0.01, bed, s * 0.03), (L + 0.1, bed - 0.022, s * 0.022), 0.008, TIMBER)
    p.rod((0.0, r, -W - 0.024), (0.0, r, W + 0.024), 0.006, TIMBER)
    p.beam((L + 0.05, bed - 0.012, 0.0), (L + 0.056, 0.0, 0.0), 0.007, TIMBER)
    p.beam((L + 0.05, bed - 0.014, -0.026), (L + 0.05, bed - 0.014, 0.026), 0.006, TIMBER)
    return p


def wheel(p, x, y, z, r, spokes=8):
    """A spoked wheel standing across Z: a rim of straight felloes, spokes and a hub."""
    rim = [(x + math.cos(math.tau * k / 12) * r * 0.92, y + math.sin(math.tau * k / 12) * r * 0.92, z) for k in range(12)]
    for k in range(12):
        p.beam(rim[k], rim[(k + 1) % 12], r * 0.17, TIMBER, h=0.008)
    for k in range(spokes // 2):
        a = math.pi * k / (spokes // 2)
        d = (math.cos(a) * r * 0.88, math.sin(a) * r * 0.88)
        p.beam((x - d[0], y - d[1], z), (x + d[0], y + d[1], z), 0.0055, TIMBER_LIGHT)
    p.rod((x, y, z - 0.008), (x, y, z + 0.008), r * 0.2, TIMBER, sides=8)


def farm():
    """A worker's cottage at the back left of the tile, and by it a hay yard, or the harvest cart once the farm grows a
    crop that is carted (CART_EXTRAS). Neither the crop's rows nor the patchwork of fields is part of the model: the game
    lays them out over the tile (CropPlan, FieldPlan)."""
    yard = Part("haystacks", 0.02, -0.47)
    haystack(yard, 0.0, 0.0, seed=3)
    haystack(yard, 0.1, -0.02, r=0.038, h=0.078, seed=4)
    bale(yard, 0.03, 0.08, yaw=0.4)
    bale(yard, 0.09, 0.07, yaw=-0.2)
    return [
        cottage("cottage", -0.3, -0.4, 0.3),
        yard,
        produce_cart("ground_cart", 0.05, -0.45, -0.2),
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


# Shingled roofs: the colours a slope's shingles are picked from.
CEDARS = [paint(c, PLAIN) for c in (0x8A7158, 0x79614A, 0x96805F, 0x6A5440, 0x84694C)]
SLATES = [paint(c, PLAIN) for c in (0x343B46, 0x2A3039, 0x434C58, 0x2F3843, 0x23282F)]


# Orchard: a fruit shed and the harvest cart; the trees are the crop's own (CropPlan).

def shingles(p, eave, ridge, tones, courses, width, thick=0.004, seed=1):
    """Lay a roof slope with shingles one by one: eave and ridge are the slope's lower and upper edges, each a pair of points
    in the same direction along the roof. Each course overlaps the one above it with a lip that catches the light, its joints
    staggered, every shingle a little longer or shorter and in one of tones. They are far larger than life, so the
    courses read from the strategy camera, where a slate texture blurs to bare grey."""
    rng = random.Random(seed)
    e0, e1, r0, r1 = (Vector(q) for q in (*eave, *ridge))
    out = (e1 - e0).cross((r0 + r1 - e0 - e1) / 2).normalized()
    out = out if out.y > 0 else -out
    middle = (e0 + e1 + r0 + r1) / 4 - out * 0.1

    def at(u, t):
        """The point u along the eave (world units) and t of the way up, kept between the slope's two hips."""
        left, right = e0.lerp(r0, t), e1.lerp(r1, t)
        way = (e1 - e0).normalized()
        a, b = (left - e0).dot(way), (right - e0).dot(way)
        return left + way * (min(max(u, a), b) - a)

    span = (e1 - e0).length
    for c in range(courses):
        low, high = c / courses, min(1.0, (c + 1.25) / courses)
        u = -width * (0.5 if c % 2 else 0.0) + rng.uniform(-0.1, 0.1) * width
        while u < span:
            wide = width * rng.uniform(0.85, 1.15)
            foot = max(low - rng.uniform(0.0, 0.12) / courses, -0.02)
            q = [at(u, foot), at(u + wide, foot), at(u + wide, high), at(u, high)]
            u += wide
            if (q[1] - q[0]).length < width * 0.12:
                continue
            tone = rng.choice(tones)
            up = [q[0] + out * thick, q[1] + out * thick, q[2] + out * 0.0008, q[3] + out * 0.0008]
            inside = tuple(middle)
            p.poly([tuple(v) for v in (up if (q[2] - q[3]).length > 0.001 else up[:3])], tone, inside)
            p.poly([tuple(v) for v in (q[0], q[1], up[1], up[0])], tone, inside)


def fruit_shed(name, x, z, yaw):
    """An open-fronted board shed under a shingle lean-to roof, a ladder leaning on its side."""
    p = Part(name, x, z, yaw)
    W, D, H = 0.19, 0.12, 0.13
    p.box(-W / 2, W / 2, FOOT, 0.008, -D / 2, D / 2, FIELDSTONE_DARK, bevel=0.003)
    p.box(-W / 2, W / 2, 0.008, H + 0.024, -D / 2, -D / 2 + 0.008, WEATHERED)
    p.box(-W / 2 + 0.01, W / 2 - 0.01, 0.05, 0.057, -D / 2 + 0.008, -D / 2 + 0.05, PLANKS, skip=())
    for sx in (-1, 1):
        p.box(sx * W / 2 - 0.004, sx * W / 2 + 0.004, 0.008, H + 0.012, -D / 2, D / 2 - 0.02, WEATHERED)
        p.box(sx * (W / 2 - 0.004) - 0.006, sx * (W / 2 - 0.004) + 0.006, 0.008, H, D / 2 - 0.012, D / 2, TIMBER)
    slope = []
    for xx in (-W / 2 - 0.018, W / 2 + 0.018):
        slope += [(xx, H + 0.04, -D / 2 - 0.018), (xx, H - 0.002, D / 2 + 0.028), (xx, H + 0.026, -D / 2 - 0.018),
                  (xx, H - 0.016, D / 2 + 0.028)]
    p.hull(slope, SHINGLES_DARK)
    over = W / 2 + 0.018
    shingles(p, [(-over, H - 0.002, D / 2 + 0.028), (over, H - 0.002, D / 2 + 0.028)],
             [(-over, H + 0.04, -D / 2 - 0.018), (over, H + 0.04, -D / 2 - 0.018)], CEDARS, 6, 0.024, seed=5)
    foot, head = W / 2 + 0.062, W / 2 + 0.012
    for sz in (-1, 1):
        p.beam((foot, 0.0, sz * 0.016), (head, 0.16, sz * 0.016), 0.006, TIMBER_LIGHT)
    for t in range(1, 7):
        y = t * 0.022
        xx = foot + (head - foot) * y / 0.16
        p.beam((xx, y, -0.016), (xx, y, 0.016), 0.005, TIMBER_LIGHT)
    return p


def orchard():
    """An open fruit shed at the back left and the harvest cart beside it."""
    return [fruit_shed("shed", -0.34, -0.42, 0.25), produce_cart("ground_cart", 0.02, -0.46, -0.25)]


# Plantation: the planter's mansion; the rows are the crop's own (CropPlan).

PILLAR = paint(0xF6F2E8, PLAIN)
SIDING = paint(0xEDE7D8, BOARDS)
SLATE_ROOF = paint(0x1E2329, PLAIN)
SLATE_RIDGE = paint(0x272D35, PLAIN)
BRICK = paint(0x94452F, STONE)
SHUTTER_DEEP = paint(0x2F4A35, BOARDS)


def plantation_house(name, x, z, yaw, scale):
    """A southern mansion: two white storeys on a brick footing under a slate hipped roof, brick chimneys at both ends, and
    across the front a portico as tall as the house: six thick round columns before a gallery with a balcony over it, a pediment
    over the middle ones and wide steps up to a double door. Columns, shutters and windows are larger than life, so the
    front reads from the strategy camera."""
    p = Part(name, x, z, yaw, scale)
    W, D, floor, upper, H = 0.3, 0.14, 0.026, 0.108, 0.19
    porch, front = 0.075, D / 2
    edge = front + porch
    # Footing under house and gallery, and the gallery's boards.
    p.box(-W / 2 - 0.008, W / 2 + 0.008, FOOT, floor - 0.004, -D / 2 - 0.008, edge + 0.006, BRICK, bevel=0.002)
    p.box(-W / 2 - 0.01, W / 2 + 0.01, floor - 0.004, floor, front - 0.01, edge + 0.01, PILLAR, skip=())
    p.walls(W, D, floor - 0.004, H, SIDING)
    f = faces_of(W, D)
    p.opening(f["front"], -0.022, 0.022, floor, floor + 0.06, DOOR_OAK, depth=0.01, frame_paint=PILLAR)
    p.opening(f["front"], -0.02, 0.02, upper + 0.006, upper + 0.056, PANE, depth=0.008, frame_paint=PILLAR, bars=True)
    for u in (-0.115, -0.066, 0.066, 0.115):
        for y in (floor + 0.014, upper + 0.012):
            p.opening(f["front"], u - 0.011, u + 0.011, y, y + 0.044, PANE, depth=0.008, frame_paint=PILLAR, bars=True)
            p.shutters(f["front"], u - 0.011, u + 0.011, y, y + 0.044, SHUTTER_DEEP)
    for side in ("left", "right", "back"):
        for u in ((-0.035, 0.035) if side != "back" else (-0.1, -0.033, 0.033, 0.1)):
            for y in (floor + 0.014, upper + 0.012):
                p.opening(f[side], u - 0.011, u + 0.011, y, y + 0.044, PANE, depth=0.008, frame_paint=PILLAR, bars=True)
                p.shutters(f[side], u - 0.011, u + 0.011, y, y + 0.044, SHUTTER_DEEP)
    # The balcony: its floor between house and columns, a rail and balusters.
    p.box(-W / 2 + 0.004, W / 2 - 0.004, upper - 0.008, upper, front, edge - 0.014, PILLAR, skip=())
    p.box(-W / 2 + 0.004, W / 2 - 0.004, upper + 0.024, upper + 0.029, edge - 0.02, edge - 0.014, PILLAR, skip=())
    for k in range(21):
        u = -W / 2 + 0.01 + k * (W - 0.02) / 20
        p.box(u - 0.002, u + 0.002, upper, upper + 0.025, edge - 0.019, edge - 0.015, PILLAR)
    # Columns the full height of the front, on square feet and under square heads.
    for k in range(6):
        u = -W / 2 + 0.012 + k * (W - 0.024) / 5
        p.box(u - 0.015, u + 0.015, floor, floor + 0.009, edge - 0.015, edge + 0.013, PILLAR)
        p.cyl(u, edge - 0.001, 0.0115, 0.0095, floor + 0.009, H - 0.009, PILLAR, sides=10, caps=False)
        p.box(u - 0.014, u + 0.014, H - 0.009, H, edge - 0.014, edge + 0.012, PILLAR, skip=())
    # The beam the columns carry, right round the house, and the hipped roof over all of it.
    middle, deep = porch / 2, D + porch
    p.box(-W / 2 - 0.012, W / 2 + 0.012, H, H + 0.018, -D / 2 - 0.012, edge + 0.014, PILLAR, skip=())
    top = p.hip(W + 0.02, deep + 0.02, H + 0.018, 0.075, 0.014, SLATE_ROOF, z=middle, thick=0.01)
    # The hip's own corners (Part.hip), and shingles over its four slopes.
    hw, hd, low = W / 2 + 0.024, deep / 2 + 0.024, H + 0.018 - 0.014 * 0.075 / ((deep + 0.02) / 2)
    r = hw - hd
    corner = {(sx, sz): (sx * hw, low, middle + sz * hd) for sx in (-1, 1) for sz in (-1, 1)}
    peak = {sx: (sx * r, top, middle) for sx in (-1, 1)}
    for k, sz in enumerate((1, -1)):
        shingles(p, [corner[-1, sz], corner[1, sz]], [peak[-1], peak[1]], SLATES, 7, 0.024, seed=11 + k)
    for k, sx in enumerate((1, -1)):
        shingles(p, [corner[sx, -1], corner[sx, 1]], [peak[sx], peak[sx]], SLATES, 7, 0.024, seed=13 + k)
    for (sx, _), foot in corner.items():
        p.beam(foot, peak[sx], 0.011, SLATE_RIDGE, h=0.012)
    ridge = (W - deep) / 2 + 0.014
    p.box(-ridge, ridge, top - 0.006, top + 0.005, middle - 0.008, middle + 0.008, SLATE_RIDGE, bevel=0.002)
    # The pediment over the four middle columns: a white gable under its own small roof.
    w, y0, y1, zz = 0.098, H + 0.016, H + 0.076, edge + 0.018
    p.hull([(-w, y0, zz), (w, y0, zz), (0, y1, zz), (-w, y0, middle), (w, y0, middle), (0, y1, middle)], PILLAR)
    for s in (-1, 1):
        rake = []
        for d in (middle, zz + 0.009):
            rake += [(s * (w + 0.013), y0 - 0.004, d), (s * (w + 0.013), y0 + 0.006, d), (0, y1 + 0.001, d), (0, y1 + 0.013, d)]
        p.hull(rake, SLATE_ROOF)
        shingles(p, [(s * (w + 0.013), y0 + 0.006, middle), (s * (w + 0.013), y0 + 0.006, zz + 0.009)],
                 [(0, y1 + 0.013, middle), (0, y1 + 0.013, zz + 0.009)], SLATES, 6, 0.024, seed=17 + s)
    for s in (-1, 1):
        p.box(s * (W / 2 - 0.012) - 0.013, s * (W / 2 - 0.012) + 0.013, H, top + 0.03, -0.018, 0.018, BRICK, bevel=0.002)
        p.box(s * (W / 2 - 0.012) - 0.017, s * (W / 2 - 0.012) + 0.017, top + 0.03, top + 0.038, -0.022, 0.022, FIELDSTONE_DARK, bevel=0.002)
    for k in range(3):
        p.box(-0.05 - 0.006 * k, 0.05 + 0.006 * k, FOOT * 0.3, floor - 0.0075 * k - 0.002, edge + 0.008 + 0.012 * k, edge + 0.021 + 0.012 * k, PILLAR)
    return p


def plantation():
    """The planter's mansion at the back of the tile, its columns to the camera, and the harvest cart beside it."""
    return [plantation_house("house", -0.16, -0.437, 0.08, 1.25), produce_cart("ground_cart", 0.24, -0.4, -0.25)]


# Winery: a limestone press house and barrels; the trellised rows are the crop's own (CropPlan).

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
    """The press house at the back left, with barrels at its side."""
    yard = Part("barrels", 0.0, -0.5, -0.2)
    for bx, bz in ((0.0, 0.0), (0.052, 0.004), (0.024, 0.044)):
        barrel(yard, bx, bz, r=0.025, h=0.06)
    return [winery_house("winery", -0.3, -0.42, 0.3), yard]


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
# A crop carted to market (one with a crop_load) fills the cart named here; without one the cart is not drawn, and the
# parts of "idle" stand in its place.
# The house a "yard" names keeps the ground beside and behind it: its crop grows only in front of it.
CART_EXTRAS = {"cart": "ground_cart"}
FARM_EXTRAS = {"fields": "fields", "idle": "haystacks", "yard": "cottage", **CART_EXTRAS}

MODELS = {
    "improvement_improvement_pasture": pasture,
    "improvement_improvement_farm": (farm, "tile", FARM_EXTRAS),
    "improvement_improvement_apple_farm": (orchard, "tile", {"crop": "world:apple", **CART_EXTRAS}),
    "improvement_improvement_plantation": (plantation, "tile", {"crop": "world:tobacco", "yard": "house", **CART_EXTRAS}),
    "improvement_improvement_winery": (winery, "tile", {"crop": "world:wine", "yard": "winery"}),
    "improvement_improvement_dome_farm": dome_farm,
    "improvement_improvement_groundwater_well": groundwater_well,
    "improvement_improvement_well": oil_well,
}
