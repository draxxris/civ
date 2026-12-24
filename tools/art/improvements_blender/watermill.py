"""The watermill, after its concept in docs/resource-concepts/improvement_improvement_watermill/ (top left): a tall fieldstone
mill under a steep slate roof between stone copings, a small slated porch on its gable, and a great timber wheel along its river
side. The concept's outside stairs, handcart and stone pier are left out.

The model faces the river: the game puts its origin on the near waterline, +X straight across the water and Z along the river
(MapRenderer.PlaceImprovement). The wheel turns about X just past x = 0, its lowest paddles under the water; everything else
stands on the bank (-X)."""
from __future__ import annotations

import math
import random

from . import roofing
from .kit_works import METAL, PAINT, RUBBLE, WOOD, Part, face_point, shade, tone

WALL = tone(0x9A968D)
STONES = [tone(c) for c in (0x908D86, 0x9A968D, 0x84827D, 0xA19C91, 0x8C867A)]  # single stones standing proud of the wall
DRESSED = [tone(c) for c in (0x96948E, 0x8D8B86, 0x9E9B94)]  # corner stones and copings
SLATES = [tone(c) for c in (0x606A75, 0x575F6A, 0x6C7580, 0x505862, 0x666D76)]
UNDER = tone(0x3E434B)  # what shows between the slates
WHEEL = [tone(c) for c in (0x9F7D5B, 0x957453, 0xA98865)]
PADDLES = [tone(c) for c in (0x8C6C4B, 0x816345, 0x957553)]
OAK = [tone(c) for c in (0x866B50, 0x7B6147)]
IRON = tone(0x4A4B4E)
DARK = tone(0x1C1A19)
DOOR = tone(0x5A3E28)
SACKING = tone(0xD1B788)
TIE = tone(0x8A6A42)
MOSS = tone(0x5C6142)
WET = tone(0x3E3426)

DEEP = -0.2  # the walls reach this far below their foot, for a bank that falls away or a hill
HALF_X, HALF_Z = 0.142, 0.172  # the mill's half width across the river and half length along it
EAVES, RISE = 0.31, 0.175
SAG = 0.012  # how far the old ridge sags in its middle
MILL_AT = (-0.05 - HALF_X, -0.035)
WHEEL_AT = 0.06  # where the wheel's part stands, out in the water: the ground there carries it
AXLE_Y, PADDLE_R = 0.166, 0.208  # the paddles dip about 0.04 under the waterline


# --- stonework ------------------------------------------------------------------------------------------------------

def proud(p, face, at, u0, u1, y0, y1, out, rgb, kind=PAINT, worn=0.004):
    """A stone standing out of an upright face, its front smaller than its foot, so its worn edges catch the light."""
    back = [face_point(face, at, u, y, -0.001) for u, y in ((u0, y0), (u1, y0), (u1, y1), (u0, y1))]
    c = min(worn, (u1 - u0) * 0.3, (y1 - y0) * 0.3)
    front = [face_point(face, at, u, y, out) for u, y in ((u0 + c, y0 + c), (u1 - c, y0 + c), (u1 - c, y1 - c), (u0 + c, y1 - c))]
    look = [a - b for a, b in zip(face_point(face, 0, 0, 0, 1), face_point(face, 0, 0, 0, 0))]
    p.d.facet(front, look, kind, rgb)
    middle = [sum(q[i] for q in back) / 4 for i in range(3)]
    for i in range(4):
        j = (i + 1) % 4
        side = [(back[i][k] + back[j][k]) / 2 - middle[k] for k in range(3)]
        p.d.facet([back[i], back[j], front[j], front[i]], side, kind, shade(rgb, 1.14))


def quoins(p, rng, hx, hz, y0, y1, corners, tall=0.036, long=0.05, short=0.03):
    """Dressed corner stones, long and short by turns on either face."""
    count = round((y1 - y0) / tall)
    for sx, sz in corners:
        for k in range(count):
            a, b = y0 + (y1 - y0) * k / count, y0 + (y1 - y0) * (k + 1) / count - 0.0015
            rgb = shade(rng.choice(DRESSED), rng.uniform(0.92, 1.06))
            across, along = (long, short) if k % 2 else (short, long)
            out = 0.0065
            for face, at, corner, s, reach in (("+z" if sz > 0 else "-z", sz * hz, sx * hx, sx, across), ("+x" if sx > 0 else "-x", sx * hx, sz * hz, sz, along)):
                u0, u1 = sorted((corner + s * out, corner - s * reach * rng.uniform(0.9, 1.1)))
                proud(p, face, at, u0, u1, a, b, out, rgb)


def fieldstones(p, rng, face, at, half, top, count, keep, y0=-0.05):
    """Single stones scattered over a wall in loose courses, clear of the rectangles keep (u0, u1, y0, y1); top(u) is the wall's
    height there."""
    taken, made = list(keep), 0
    for _ in range(count * 30):
        if made == count:
            return
        w, h = rng.uniform(0.026, 0.05), rng.uniform(0.014, 0.021)
        u, y = rng.uniform(-half + w / 2, half - w / 2), y0 + round(rng.uniform(0, 0.5) / 0.021) * 0.021
        box = (u - w / 2, u + w / 2, y, y + h)
        if box[3] > min(top(box[0]), top(box[1])) - 0.012:
            continue
        if any(box[0] < b[1] + 0.003 and box[1] > b[0] - 0.003 and box[2] < b[3] + 0.002 and box[3] > b[2] - 0.002 for b in taken):
            continue
        taken.append(box)
        made += 1
        proud(p, face, at, *box, rng.uniform(0.0025, 0.0045), shade(rng.choice(STONES), rng.uniform(0.9, 1.08)))


def window(p, rng, face, at, u, y0, y1, w):
    """A narrow dark window deep in the wall between dressed stones. Returns the wall it takes up."""
    p.opening(face, u - w / 2, u + w / 2, y0, y1, 0.016, back=(PAINT, DARK), reveal=(PAINT, STONES[2]), at=at)
    side, lintel = 0.013, 0.015
    middle = (y0 + y1) / 2
    for s in (-1, 1):
        for a, b, wide in ((y0, middle, side + 0.005 * (s > 0)), (middle, y1, side + 0.005 * (s < 0))):
            u0, u1 = sorted((u + s * w / 2, u + s * (w / 2 + wide)))
            proud(p, face, at, u0, u1, a, b - 0.001, 0.006, rng.choice(DRESSED), worn=0.003)
    proud(p, face, at, u - w / 2 - side - 0.004, u + w / 2 + side + 0.004, y1, y1 + lintel, 0.007, DRESSED[2], worn=0.003)
    proud(p, face, at, u - w / 2 - side, u + w / 2 + side, y0 - 0.011, y0, 0.009, DRESSED[2], worn=0.003)
    return u - w / 2 - 0.018, u + w / 2 + 0.018, y0 - 0.011, y1 + lintel


# --- the roof -------------------------------------------------------------------------------------------------------

def sagged(q):
    """A point of the main roof, let down toward the middle of the ridge."""
    x, y, z = q
    return x, y - SAG * max(0.0, 1 - (z / HALF_Z) ** 2) * max(0.0, (y - EAVES) / RISE), z


def slates(p, eave, ridge, courses, width, seed, thick=0.006, bend=lambda q: q):
    for rgb, faces, out in roofing.laid(eave, ridge, SLATES, courses, width, thick=thick, seed=seed):
        rgb = shade(rgb, p.random.uniform(0.92, 1.1))
        for k, face in enumerate(faces):  # the slate, then its lower edge
            p.d.facet([bend(q) for q in face], out if k == 0 else (out[0], -0.2, out[2]), PAINT, rgb if k == 0 else shade(rgb, 1.2))


def roof(p, rng):
    over, lift = 0.016, 0.011
    ends = (-HALF_Z + 0.012, HALF_Z - 0.012)
    pitch = RISE / HALF_X
    low, high = EAVES - over * pitch + lift, EAVES + RISE + lift
    for s in (-1, 1):
        ex = s * (HALF_X + over)
        for a, b in zip(range(5), range(1, 6)):
            z0, z1 = (ends[0] + (ends[1] - ends[0]) * t / 5 for t in (a, b))
            p.d.facet([sagged(q) for q in ((ex, low - 0.002, z0), (ex, low - 0.002, z1), (0, high - 0.002, z1), (0, high - 0.002, z0))], (s, 1, 0), PAINT, UNDER)
        p.d.facet([(ex, low, ends[0]), (ex, low, ends[1]), (ex, low - 0.012, ends[1]), (ex, low - 0.012, ends[0])], (s, 0, 0), PAINT, UNDER)
        p.d.facet([(ex, low - 0.012, ends[0]), (ex, low - 0.012, ends[1]), (s * HALF_X, low - 0.004, ends[1]), (s * HALF_X, low - 0.004, ends[0])], (0, -1, 0), PAINT, UNDER)
        slates(p, [(ex, low, ends[0]), (ex, low, ends[1])], [(0, high, ends[0]), (0, high, ends[1])], 9, 0.038, 61 + s, bend=sagged)
    count = 8
    for k in range(count):  # ridge stones
        z0, z1 = (ends[0] + (ends[1] - ends[0]) * t for t in (k / count, (k + 0.96) / count))
        rgb = shade(rng.choice(SLATES), 1.15)
        a, b = ([sagged(q) for q in ((-0.017, high - 0.014, z), (0.0, high + 0.0085, z), (0.017, high - 0.014, z))] for z in (z0, z1))
        for i, way in ((0, -1), (1, 1)):
            p.d.facet([a[i], a[i + 1], b[i + 1], b[i]], (way, 1, 0), PAINT, rgb)
    # Copings up both gables: flat stones standing above the slates, on a kneeler at the eaves, under a stone at the top.
    for sz in (-1, 1):
        z0, z1 = sorted((sz * (HALF_Z - 0.022), sz * (HALF_Z + 0.01)))
        for s in (-1, 1):
            foot, head = (s * (HALF_X + 0.012), low + 0.006), (s * 0.006, high - 0.002)
            n = math.hypot(head[0] - foot[0], head[1] - foot[1])
            ox, oy = s * (head[1] - foot[1]) / n, abs(head[0] - foot[0]) / n  # out of the slope
            for k in range(5):
                a, b = (tuple(f + (h - f) * t for f, h in zip(foot, head)) for t in (k / 5, (k + 0.975) / 5))
                rise = 0.0145 + rng.uniform(-0.0015, 0.0015)
                p.d.plate([(a[0] - ox * 0.016, a[1] - oy * 0.016), (b[0] - ox * 0.016, b[1] - oy * 0.016), (b[0] + ox * rise, b[1] + oy * rise),
                           (a[0] + ox * rise, a[1] + oy * rise)], z0, z1, PAINT, shade(rng.choice(DRESSED), rng.uniform(0.94, 1.05)), bevel=0.0035)
            x0, x1 = sorted((s * (HALF_X - 0.02), s * (HALF_X + 0.02)))
            p.d.plate([(x0, EAVES - 0.03), (x1, EAVES - 0.012), (x1, EAVES + 0.01), (x0, EAVES + 0.036)] if s > 0 else
                      [(x0, EAVES - 0.012), (x1, EAVES - 0.03), (x1, EAVES + 0.036), (x0, EAVES + 0.01)], z0 + 0.0015, z1 - 0.0015, PAINT, DRESSED[1], bevel=0.0035)
        p.d.plate([(-0.021, high - 0.018), (0.021, high - 0.018), (0.014, high + 0.017), (0.0, high + 0.025), (-0.014, high + 0.017)], z0 - 0.002, z1 + 0.002, PAINT, DRESSED[2], bevel=0.004)


# --- the mill -------------------------------------------------------------------------------------------------------

PORCH_X, PORCH_W, PORCH_D = -0.045, 0.058, 0.088  # its middle, half width and depth


def porch(p, rng):
    """Two stone cheeks before the door under a slate roof sloping away from the gable."""
    z0, z1, low, high = HALF_Z - 0.004, HALF_Z + PORCH_D, 0.122, 0.178
    cheek = 0.028
    for s in (-1, 1):
        a, b = sorted((PORCH_X + s * PORCH_W, PORCH_X + s * (PORCH_W - cheek)))
        p.d.loft([[(a, DEEP, z0), (b, DEEP, z0), (b, DEEP, z1), (a, DEEP, z1)], [(a, 0.0, z0), (b, 0.0, z0), (b, 0.0, z1), (a, 0.0, z1)],
                  [(a, high, z0), (b, high, z0), (b, low, z1), (a, low, z1)]], RUBBLE, WALL)
        for k in range(5):  # the cheeks are built of big stones at their front corners
            y0, y1 = -0.045 + k * 0.034, -0.045 + (k + 1) * 0.034 - 0.0015
            rgb = shade(rng.choice(DRESSED), rng.uniform(0.92, 1.05))
            proud(p, "+z", z1, a - 0.005, b + 0.003, y0, y1, 0.006, rgb)
            deep = 0.05 if k % 2 else 0.03
            proud(p, "+x" if s > 0 else "-x", b if s > 0 else a, z1 - deep, z1 + 0.006, y0, y1, 0.005, rgb)
    p.d.block((PORCH_X - PORCH_W - 0.012, low - 0.004, z1 - 0.012), (PORCH_X + PORCH_W + 0.012, low - 0.004, z1 - 0.012), 0.017, 0.017, WOOD, OAK[0], bevel=0.003)
    x0, x1 = PORCH_X - PORCH_W - 0.014, PORCH_X + PORCH_W + 0.014
    eave, top = (low - 0.002, z1 + 0.022), (high + 0.018, HALF_Z)
    p.d.loft([[(x, eave[0] - 0.001, eave[1]), (x, top[0] - 0.001, top[1]), (x, top[0] - 0.014, top[1]), (x, eave[0] - 0.012, eave[1])] for x in (x0 + 0.002, x1 - 0.002)], PAINT, UNDER)
    slates(p, [(x0, *eave), (x1, *eave)], [(x0, *top), (x1, *top)], 4, 0.034, 71)
    proud(p, "+z", HALF_Z, x0 + 0.004, x1 - 0.004, high + 0.013, high + 0.026, 0.013, DRESSED[1])  # the drip stone over it


def mill():
    p = Part("mill", *MILL_AT, seed=37)
    rng = random.Random(23)
    hx, hz = HALF_X, HALF_Z

    def ring(y, w=hx):
        side = [-1.0, -0.34, 0.34]
        return ([(w * t, y, -hz) for t in side] + [(w, y, hz * t) for t in side] + [(-w * t, y, hz) for t in side] + [(-w, y, -hz * t) for t in side])
    p.m.loft([ring(DEEP), ring(0.0), ring(0.09), ring(0.2), ring(EAVES), ring(EAVES + RISE * 0.96, hx * 0.04)], RUBBLE, WALL)

    def gable(u):
        return EAVES + RISE * (1 - abs(u) / hx)

    def level(u):
        return EAVES
    p.opening("+z", PORCH_X - 0.024, PORCH_X + 0.024, 0.0, 0.1, 0.014, back=(WOOD, DOOR), reveal=(PAINT, DARK), at=hz)
    front = [window(p, rng, "+z", hz, 0.004, 0.318, 0.375, 0.026), window(p, rng, "+z", hz, 0.076, 0.15, 0.2, 0.024),
             (PORCH_X - PORCH_W - 0.016, PORCH_X + PORCH_W + 0.016, -0.1, 0.21)]
    back = [window(p, rng, "-z", -hz, 0.0, 0.318, 0.375, 0.026), window(p, rng, "-z", -hz, -0.055, 0.14, 0.195, 0.026), window(p, rng, "-z", -hz, 0.055, 0.14, 0.195, 0.026)]
    land = [window(p, rng, "-x", -hx, -0.07, 0.15, 0.21, 0.028), window(p, rng, "-x", -hx, 0.07, 0.15, 0.21, 0.028)]
    edge = 0.045
    fieldstones(p, rng, "+z", hz, hx - edge + 0.012, gable, 24, front)
    fieldstones(p, rng, "-z", -hz, hx - edge + 0.012, gable, 22, back)
    fieldstones(p, rng, "-x", -hx, hz - edge, level, 26, land)
    fieldstones(p, rng, "+x", hx, hz - edge, level, 13, [])
    quoins(p, rng, hx, hz, -0.075, EAVES - 0.02, [(-1, -1), (-1, 1), (1, -1), (1, 1)])
    roof(p, rng)
    porch(p, rng)
    # The hearth's chimney, astride the ridge toward the back gable.
    p.d.box(-0.028, 0.028, EAVES + 0.08, EAVES + RISE + 0.07, -0.122, -0.068, PAINT, shade(DRESSED[0], 0.85), bevel=0.004)
    p.d.box(-0.036, 0.036, EAVES + RISE + 0.07, EAVES + RISE + 0.088, -0.13, -0.06, PAINT, DRESSED[1], bevel=0.003)
    p.d.box(-0.017, 0.017, EAVES + RISE + 0.087, EAVES + RISE + 0.091, -0.111, -0.079, PAINT, DARK)
    return p.weather(vary=0.12, size=0.07, foot=0.06, grime=MOSS, dirt=0.45, fill=1.75)


# --- the wheel ------------------------------------------------------------------------------------------------------

def spot(x, r, a):
    return x - WHEEL_AT, AXLE_Y + math.sin(a) * r, math.cos(a) * r


def radial(p, a, r0, r1, half, x0, x1, kind, rgb, edge=None):
    """A timber pointing out from the axle at the angle a, from r0 to r1, 2 * half thick round the wheel, from x0 to x1 across it."""
    c, s = math.cos(a), math.sin(a)

    def q(x, r, t):
        return x - WHEEL_AT, AXLE_Y + s * r + c * t, c * r - s * t
    for t in (-half, half):
        p.d.facet([q(x0, r0, t), q(x1, r0, t), q(x1, r1, t), q(x0, r1, t)], (0, c * t, -s * t), kind, rgb)
    for x, way in ((x0, -1), (x1, 1)):
        p.d.facet([q(x, r0, -half), q(x, r0, half), q(x, r1, half), q(x, r1, -half)], (way, 0, 0), kind, rgb)
    p.d.facet([q(x0, r1, -half), q(x1, r1, -half), q(x1, r1, half), q(x0, r1, half)], (0, s, c), kind, edge or shade(rgb, 1.2))


def wheel():
    """The wheel, its axle from the mill's wall to a trestle standing in the river. Its bottom paddles are under the water."""
    p = Part("nodecal_wheel", WHEEL_AT, 0.0, seed=41)
    rng = random.Random(5)
    n, inner, outer = 16, 0.157, 0.196
    x0, x1, thick = 0.014, 0.1, 0.014
    for i in range(n):
        a, b = i * math.tau / n, (i + 1) * math.tau / n
        m = (a + b) / 2
        up = (0, math.sin(m), math.cos(m))
        for x in (x0, x1 - thick):  # the two rims, of short thick lengths
            rgb = shade(rng.choice(WHEEL), rng.uniform(0.92, 1.08))
            for r, way in ((inner, -1), (outer, 1)):
                p.d.facet([spot(x, r, a), spot(x + thick, r, a), spot(x + thick, r, b), spot(x, r, b)], [way * v for v in up], WOOD, shade(rgb, 1.15))
            for xx, way in ((x, -1), (x + thick, 1)):
                p.d.facet([spot(xx, inner, a), spot(xx, outer, a), spot(xx, outer, b), spot(xx, inner, b)], (way, 0, 0), WOOD, rgb)
        board = shade(rng.choice(PADDLES), 0.85)
        for r, way in ((inner + 0.003, 1), (inner, -1)):  # the drum the buckets stand on
            p.d.facet([spot(x0 + thick, r, a), spot(x1 - thick, r, a), spot(x1 - thick, r, b), spot(x0 + thick, r, b)], [way * v for v in up], WOOD, board)
        radial(p, m, inner, PADDLE_R, 0.004, x0 + 0.004, x1 - 0.004, WOOD, shade(rng.choice(PADDLES), rng.uniform(0.9, 1.1)))
    for i in range(8):
        a = i * math.tau / 8 + 0.2
        for x in (x0, x1 - thick):
            radial(p, a, 0.02, outer - 0.004, 0.0085, x - 0.003, x + thick + 0.003, WOOD, shade(WHEEL[i % 3], rng.uniform(0.95, 1.12)))
    at = lambda x: (x - WHEEL_AT, AXLE_Y, 0.0)
    p.d.tube(at(x0 - 0.007), at(x1 + 0.006), 0.031, WOOD, OAK[0], n=8)
    p.d.tube(at(-0.075), at(0.134), 0.0115, PAINT, IRON, n=8)
    p.d.tube(at(-0.05), at(-0.034), 0.028, PAINT, DRESSED[1], n=8)  # the stone eye it leaves the wall by
    # The trestle in the water.
    x = 0.12
    for s in (-1, 1):
        p.d.block((x - WHEEL_AT, -0.12, s * 0.088), (x - WHEEL_AT, AXLE_Y - 0.012, s * 0.014), 0.017, 0.019, WOOD, OAK[0], bevel=0.003)
    p.d.block((x - WHEEL_AT, 0.062, -0.05), (x - WHEEL_AT, 0.062, 0.05), 0.013, 0.015, WOOD, OAK[1], bevel=0.003)
    p.d.slab(x - 0.0105 - WHEEL_AT, x + 0.0105 - WHEEL_AT, AXLE_Y - 0.018, AXLE_Y + 0.016, -0.026, 0.026, PAINT, IRON, bevel=0.005)
    return p.weather(vary=0.14, size=0.05, foot=0.075, grime=WET, dirt=0.75, fill=1.9)


def sack(name, x, z, scale, turn, seed):
    """A full sack of flour, slumped a little and tied at the neck, at (x, z) from the mill's middle."""
    p = Part(name, MILL_AT[0] + x, MILL_AT[1] + z, turn, seed=seed, scale=scale)
    rng = random.Random(seed)
    n = 10
    # Half width, height, slump and depth of the folds of each turn of the cloth, from the foot to the tuft over the tie.
    turns = ((0.031, -0.02, 0.0, 0.0), (0.036, 0.006, 0.0, 0.0), (0.034, 0.03, 0.002, 0.04), (0.024, 0.052, 0.005, 0.14), (0.0095, 0.066, 0.008, 0.1),
             (0.0095, 0.07, 0.009, 0.1), (0.0165, 0.083, 0.014, 0.35))
    rings = []
    for r, y, lean, fold in turns:
        wide = [r * (1 + fold * (-1) ** k) * rng.uniform(0.94, 1.06) for k in range(n)]
        rings.append([(lean + math.cos(k * math.tau / n) * wide[k] * 1.1, y + fold * 0.012 * (-1) ** k, math.sin(k * math.tau / n) * wide[k] * 0.82) for k in range(n)])
    for k, (low, high) in enumerate(zip(rings, rings[1:])):
        p.d.loft([low, high], PAINT, TIE if k == 4 else SACKING, cap0=False, cap1=k == len(rings) - 2)
    return p.weather(vary=0.1, size=0.03, foot=0.012, grime=WALL, dirt=0.3, fill=2.2)


def watermill():
    # The sacks stand on either side of the porch: farther toward the wheel the bank of a sharp bend is already water.
    return [mill(), wheel(), sack("sack_right", 0.05, HALF_Z + 0.046, 1.0, 0.25, 3), sack("sack_left", -0.142, HALF_Z + 0.04, 0.9, -0.5, 4)]
