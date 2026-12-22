"""Farms, pastures, orchards, plantations, wineries, dome farms and water wells, modelled after
tools/art/sources/improvements/farming/ (buildings.png: cottage, plantation house, winery; modern.png: dome farm,
pump house and water tower).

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
from . import roofing
from .kit_farm import (BOARDS, FOLIAGE, FOOT, GLASS, HAY, METAL, PANEL, PLAIN, STONE, TILE, P, Part, cover, faces_of, paint)
from .farm_props import (CLAY_TILES, DOOR_OAK, FIELDSTONE, FIELDSTONE_DARK, LIMESTONE, PANE, PLANKS,
                         SHINGLES_DARK, SHUTTER_BROWN, SHUTTER_GREEN, THATCH_DARK, THATCH_GOLD, TIMBER,
                         TIMBER_LIGHT, WEATHERED, WHITEWASH, bale, barrel, chimney, haystack, log_pile)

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


# Pasture: a round paddock of posts and rails with an open shelter in its ring and a water trough (concept 1 of
# docs/resource-concepts/improvement_improvement_pasture). Its middle stays empty: the tile's herd stands there.

RING = 0.45  # the paddock's radius, authored (times SCALE)
CENTRE_ROOM = 0.4  # world units kept free for the herd
FENCE_WOOD = [paint(c, BOARDS) for c in (0x6E4A2C, 0x7A5333, 0x634226)]
ROOF_PLANKS = [paint(c, BOARDS) for c in (0x5E5147, 0x6B5D51, 0x524740, 0x655447)]
STRAW = paint(0xB08A34, HAY)
WATER = paint(0x3F8FC0, GLASS)
SHELTER = (math.radians(-46), 0.125)  # where the shelter stands in the ring (angle from +X toward +Z), and half its front


def paddock():
    """The fence, open where the shelter stands: every post is a part of its own, upright on the ground it stands in with
    earth round its foot, and the rails are one contoured part, so each runs from post to post with the lie of the land."""
    at_angle = lambda a, r=RING: (math.cos(a) * r, math.sin(a) * r)
    gap = 2 * math.asin(SHELTER[1] / (2 * RING)) * 2
    count = 13
    angles = [SHELTER[0] + gap / 2 + (math.tau - gap) * k / (count - 1) for k in range(count)]
    posts, height = [], 0.088
    for k, a in enumerate(angles):
        x, z = at_angle(a)
        post = Part(f"post_{k}", x, z, -a)
        post.box(-0.0115, 0.0115, FOOT * 0.6, height + 0.003 * (k % 3), -0.0115, 0.0115, FENCE_WOOD[k % 3], bevel=0.003)
        posts.append(post)
    rails = Part("contour_rails")
    for k, (a, b) in enumerate(zip(angles, angles[1:])):
        for level in range(3):
            y = 0.022 + 0.023 * level
            ends = [at_angle(t, RING - 0.006) for t in (a, b)]
            rails.beam((ends[0][0], y, ends[0][1]), (ends[1][0], y, ends[1][1]), 0.009, FENCE_WOOD[(k + level) % 3], h=0.0125)
    return posts + [rails]


def shelter(name, x, z, yaw):
    """An open shelter facing the paddock: six stout posts, knee braces, half walls of upright boards round the back and sides,
    straw on the ground and a steep roof of single wide planks, ragged at the eaves."""
    p = Part(name, x, z, yaw)
    W, D, H, rise = 0.24, 0.15, 0.115, 0.06
    rng = random.Random(9)
    posts = [(sx * W / 2, sz * D / 2) for sx in (-1, 0, 1) for sz in (-1, 1)]
    for px, pz in posts:
        p.box(px - 0.008, px + 0.008, FOOT, H, pz - 0.008, pz + 0.008, TIMBER)
    for sz in (-1, 1):
        p.box(-W / 2 - 0.014, W / 2 + 0.014, H - 0.006, H + 0.008, sz * D / 2 - 0.007, sz * D / 2 + 0.007, TIMBER, skip=())
    for sx in (-1, 1):
        p.box(sx * W / 2 - 0.006, sx * W / 2 + 0.006, H - 0.004, H + 0.008, -D / 2, D / 2, TIMBER, skip=())
        p.beam((sx * W / 2, H, 0.0), (sx * W / 2, H + rise, 0.0), 0.011, TIMBER)
        p.beam((sx * W / 2, H - 0.034, D / 2), (sx * (W / 2 - 0.034), H, D / 2), 0.008, TIMBER)
        p.beam((sx * W / 2, H - 0.034, D / 2), (sx * W / 2, H, D / 2 - 0.034), 0.008, TIMBER)
    # Half walls, board by board.
    for k in range(9):
        u0 = -W / 2 + k * W / 9
        p.box(u0 + 0.001, u0 + W / 9 - 0.001, FOOT * 0.6, 0.062 + rng.uniform(0, 0.012), -D / 2 - 0.004, -D / 2 + 0.004,
              FENCE_WOOD[k % 3])
    for sx in (-1, 1):
        for k in range(5):
            w0 = -D / 2 + k * D * 0.94 / 5
            p.box(sx * W / 2 - 0.004, sx * W / 2 + 0.004, FOOT * 0.6, 0.062 + rng.uniform(0, 0.012), w0 + 0.001, w0 + D * 0.94 / 5 - 0.001,
                  FENCE_WOOD[(k + 1) % 3])
    for s in (-1, 1):
        p.blob((s * 0.052, -0.002, 0.008), 0.066, STRAW, seed=5 + s, squash=0.24, jitter=0.1)
    p.blob((-0.05, 0.012, -0.024), 0.04, STRAW, seed=6, squash=0.6, jitter=0.15)
    over, planks, half = 0.03, 9, W / 2 + 0.024
    for sz in (-1, 1):
        for k in range(planks):
            u0 = -half + k * 2 * half / planks
            u1 = u0 + 2 * half / planks - 0.0015
            reach = 1 + (over + rng.uniform(-0.006, 0.008)) / (D / 2)
            lift = rng.uniform(0.0, 0.003)
            p.hull([(u, H + 0.008 + lift + rise * (1 - t) + e, sz * D / 2 * t) for u in (u0, u1) for t in (0.0, reach) for e in (0.0, 0.008)],
                   ROOF_PLANKS[rng.randrange(4)])
    p.box(-half - 0.004, half + 0.004, H + rise + 0.012, H + rise + 0.022, -0.01, 0.01, TIMBER_LIGHT, skip=())
    return p


def trough(name, x, z, yaw):
    """A water trough hollowed from a thick log, on two chocks."""
    p = Part(name, x, z, yaw)
    L, wood, inside = 0.078, FENCE_WOOD[1], paint(0x4A3120, BOARDS)
    for s in (-1, 1):
        p.box(s * 0.05 - 0.008, s * 0.05 + 0.008, FOOT * 0.6, 0.016, -0.02, 0.02, TIMBER)
        p.hull([(s * d, y, w) for d in (L - 0.008, L) for y, w in ((0.012, -0.015), (0.012, 0.015), (0.05, -0.029), (0.05, 0.029))], wood)
        p.hull([(u, y, s * w) for u in (-L, L) for y, w in ((0.012, 0.0), (0.012, 0.015), (0.05, 0.029), (0.05, 0.022))], wood)
    p.box(-L + 0.006, L - 0.006, 0.02, 0.04, -0.0225, 0.0225, WATER, skip=())
    p.box(-L + 0.004, L - 0.004, 0.0135, 0.0145, -0.014, 0.014, inside, skip=())
    return p


def pasture():
    a = SHELTER[0]
    back = RING + 0.03
    return [
        *paddock(),
        # Its open side (+Z) toward the paddock's middle.
        shelter("shelter", math.cos(a) * back, math.sin(a) * back, math.atan2(-math.cos(a), -math.sin(a))),
        trough("trough", -0.17, 0.33, -0.48),
    ]


# Shingled roofs: the colours a slope's shingles are picked from.
CEDARS = [paint(c, PLAIN) for c in (0x8A7158, 0x79614A, 0x96805F, 0x6A5440, 0x84694C)]
SLATES = [paint(c, PLAIN) for c in (0x343B46, 0x2A3039, 0x434C58, 0x2F3843, 0x23282F)]


# Orchard: a fruit shed and the harvest cart; the trees are the crop's own (CropPlan).

def shingles(p, eave, ridge, tones, courses, width, thick=0.004, seed=1):
    """Lay a roof slope with shingles one by one (roofing.laid)."""
    middle = sum((Vector(q) for q in (*eave, *ridge)), Vector()) / 4
    for tone, faces, out in roofing.laid(eave, ridge, tones, courses, width, thick, seed):
        for face in faces:
            p.poly(face, tone, tuple(middle - out * 0.1))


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


# The farm's fields are laid out by the renderer over its tile (ImprovementRenderer.Fields.cs), cut from this cover texture.
# A crop carted to market (one with a crop_load) fills the cart named here; without one the cart is not drawn, and the
# parts of "idle" stand in its place.
# The house a "yard" names keeps the ground beside and behind it: its crop grows only in front of it.
CART_EXTRAS = {"cart": "ground_cart"}
FARM_EXTRAS = {"fields": "fields", "idle": "haystacks", "yard": "cottage", **CART_EXTRAS}

MODELS = {
    "improvement_improvement_pasture": (pasture, "tile", {"centreRoom": CENTRE_ROOM}),
    "improvement_improvement_farm": (farm, "tile", FARM_EXTRAS),
    "improvement_improvement_apple_farm": (orchard, "tile", {"crop": "world:apple", **CART_EXTRAS}),
    "improvement_improvement_plantation": (plantation, "tile", {"crop": "world:tobacco", "yard": "house", **CART_EXTRAS}),
    "improvement_improvement_winery": (winery, "tile", {"crop": "world:wine", "yard": "winery"}),
    "improvement_improvement_dome_farm": dome_farm,
    "improvement_improvement_groundwater_well": groundwater_well,
}
