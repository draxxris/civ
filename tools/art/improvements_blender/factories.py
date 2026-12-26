"""The two factories, after the developer's choices in docs/resource-concepts/improvement_improvement_3factory/ (muse1, top
right) and .../improvement_improvement_5factory/ (muse1, top left): Industry is two brick halls under slate with a pair of
chimneys between them and a great heap of coal in front; the Industrial Complex that it is upgraded to is a long white steel
hall with two silver silos, thick pipes, a truck and a few crates.

They are one family: both lie along the same line across the tile (TURN), with doors, walls and crates of the same size. Each
is one close group to the front right of a line through the tile's middle, for the tile's resource stands at the back left
(BonusSpot). Every building is a part of its own, upright on a deep footing.

Walls are laid here in strips round their openings (wall), so doors and windows are true holes without the kit's cutters, and
nothing uses its bevel, which writes a rebuild's vertices in another order. Colours are those the parts show on the concept
picture (kit_works.tone), weathered at the end (Part.weather)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from mathutils import Vector

from . import layout, resize
from .kit_works import BRICK, GLASS, METAL, PAINT, Part, face_point, mix, shade, tone
from .smithy import arch, tiles, worn_block

DEEP = -0.16           # footings and legs reach this far down
TURN = 0.5             # how far both groups are turned: their long side runs to the back right
DOOR_H = 0.135         # the height of a goods door, in both

BRICKWORK = tone(0xA5553F)
PIERS = tone(0x95493A)
ARCHES = [tone(c) for c in (0xB5674A, 0xA85C43, 0xBD7252)]
FOOTING = [tone(c) for c in (0xB9B1A2, 0xACA496, 0xC3BBAC)]
SLATES = [tone(c) for c in (0x5B6068, 0x52575F, 0x666B74, 0x4B5058, 0x5D636D)]
SLATE_UNDER, SLATE_RIDGE = tone(0x3A3E46), tone(0x565B65)
DOORS = [tone(c) for c in (0x3F6A62, 0x37605A, 0x47736A)]
SILL = tone(0x8A5A40)
PANE, BARS = tone(0x232A30), tone(0x6B5140)
STONE_CAP = [tone(c) for c in (0xD6CBB4, 0xC9BEA8)]
BAND = tone(0x3B424C)
SOOT, DARK = tone(0x2B2624), tone(0x15110F)
COALS = [tone(c) for c in (0x3A3C41, 0x2B2D31, 0x4B4E55, 0x222327, 0x6A6E77)]
CRATE, CRATE_EDGE = tone(0x8A5A3C), tone(0xA9744E)
BARROW, BARROW_EDGE = tone(0x9A683F), tone(0xB9875A)
GRIME = tone(0x5E4F40)

WHITE = tone(0xE3E5E6)
WHITE_SHEETS = [tone(c) for c in (0xE9EBEC, 0xDFE2E4, 0xE5E7E9)]
SEAM = tone(0xCDD1D4)
PLINTH = tone(0x9A9C9D)
STEEL_BLUE, STEEL_BLUE_DARK = tone(0x7D9AAD), tone(0x648196)
SILVERS = [tone(c) for c in (0xA9B2B9, 0x9AA4AC)]
SILVER_LIGHT, SILVER_DARK = tone(0xE9EDEF), tone(0x7D868E)
FRAME = tone(0x7E868D)
YELLOW = tone(0xD9B63A)
BAND_PANE = tone(0x33424E)
TYRE = tone(0x26272A)
CAB = tone(0xF0F1F0)


# The sun stands behind the buildings, so the sides toward the camera are in shade. They are painted lighter, and those in the
# sun darker, so that both show the colour of the concept.
LIGHT = {"+z": 1.4, "+x": 1.25, "-x": 0.95, "-z": 0.75}


def spot(origin, u, v):
    """The place on the tile that lies u along a group and v before it."""
    c, s = math.cos(TURN), math.sin(TURN)
    return origin[0] + u * c + v * s, origin[1] - u * s + v * c


def part(name, origin, u, v, yaw=0.0, seed=1):
    return Part(name, *spot(origin, u, v), TURN + yaw, seed=seed)


# --- walls -----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Hole:
    """An opening in a wall: its middle, half its width, its sill and its top, which an arch adds its rise to."""
    u: float
    w: float
    y0: float
    y1: float
    arched: bool = False

    def outline_top(self):
        """The upper edge from left to right."""
        return arch(self.u, self.w, self.y1, 6) if self.arched else [(self.u - self.w, self.y1), (self.u + self.w, self.y1)]


def height_at(line, u):
    """The height of a line of (u, y) points at u."""
    for (a, ya), (b, yb) in zip(line, line[1:]):
        if a - 1e-9 <= u <= b + 1e-9:
            return ya + (yb - ya) * (u - a) / (b - a)
    raise ValueError(u)


def wall(p, face, at, y0, top, holes, kind, rgb):
    """An upright wall from y0 up to the line top of (u, y) points, open at its holes. It is cut across near its foot and
    its eaves, so the shade baked into its corners stays there."""
    levels = (y0 + 0.07, top[0][1] - 0.05)
    cuts = sorted({round(u, 6) for u, _ in top} | {round(u, 6) for h in holes for u, _ in h.outline_top()})
    out = face_point(face, 0.0, 0.0, 0.0, 1.0)

    def piece(a, b, low, high):
        for y in (*(y for y in levels if max(low) + 0.01 < y < min(high) - 0.01), None):
            up = high if y is None else (y, y)
            p.d.facet([face_point(face, at, *q, 0.0) for q in ((a, low[0]), (b, low[1]), (b, up[1]), (a, up[0]))], out, kind, rgb)
            low = up
    for a, b in zip(cuts, cuts[1:]):
        low = (y0, y0)
        for hole in sorted((h for h in holes if h.u - h.w < (a + b) / 2 < h.u + h.w), key=lambda h: h.y0):
            piece(a, b, low, (hole.y0, hole.y0))
            low = tuple(height_at(hole.outline_top(), u) for u in (a, b))
        piece(a, b, low, tuple(height_at(top, u) for u in (a, b)))


def recess(p, face, at, hole, depth, side, backs, kind=PAINT):
    """The inside of an opening: its sides, and its back in upright strips in the colours backs by turns."""
    top = hole.outline_top()
    ring = [(hole.u - hole.w, hole.y0)] + top + [(hole.u + hole.w, hole.y0)]
    middle = (hole.u, (hole.y0 + hole.y1) / 2)
    out = face_point(face, 0.0, 0.0, 0.0, 1.0)
    put = lambda q, d: face_point(face, at, *q, d)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        inward = Vector(face_point(face, 0.0, middle[0] - (a[0] + b[0]) / 2, middle[1] - (a[1] + b[1]) / 2, 0.0))
        p.d.facet([put(a, 0.0), put(b, 0.0), put(b, -depth), put(a, -depth)], tuple(inward), PAINT, side)
    if len(top) == 2 and len(backs) > 1:
        n = len(backs)
        top = [(top[0][0] + (top[1][0] - top[0][0]) * k / n, hole.y1) for k in range(n + 1)]
    for k, (a, b) in enumerate(zip(top, top[1:])):
        p.d.facet([put((a[0], hole.y0), -depth), put((b[0], hole.y0), -depth), put(b, -depth), put(a, -depth)], out, kind, backs[k % len(backs)])


def on_face(p, face, at, u0, u1, y0, y1, d0, d1, kind, rgb, bottom=False):
    """A plain block on a wall."""
    a, b = face_point(face, at, u0, y0, d0), face_point(face, at, u1, y1, d1)
    p.d.box(min(a[0], b[0]), max(a[0], b[0]), y0, y1, min(a[2], b[2]), max(a[2], b[2]), kind, rgb, bottom=bottom)


def arch_ring(p, face, at, hole, wide, proud):
    """The arch of bricks over an opening, its stones in turns of tone, down to a foot on each side."""
    inner, outer = arch(hole.u, hole.w, hole.y1, 6), arch(hole.u, hole.w + wide, hole.y1, 6)
    out = Vector(face_point(face, 0.0, 0.0, 0.0, 1.0))
    put = lambda q, d: face_point(face, at, *q, d)
    for k, (a, b, c, d) in enumerate(zip(inner, inner[1:], outer[1:], outer)):
        rgb = ARCHES[k % 3]
        away = Vector(face_point(face, 0.0, (c[0] + d[0]) / 2 - hole.u, (c[1] + d[1]) / 2 - hole.y1, 0.0))
        p.d.facet([put(q, proud) for q in (a, b, c, d)], tuple(out), PAINT, rgb)
        p.d.facet([put(d, 0.0), put(c, 0.0), put(c, proud), put(d, proud)], tuple(away), PAINT, shade(rgb, 1.15))
        p.d.facet([put(a, 0.0), put(b, 0.0), put(b, proud), put(a, proud)], tuple(-away), PAINT, shade(rgb, 0.7))
    for s in (-1, 1):
        u0, u1 = sorted((hole.u + s * hole.w, hole.u + s * (hole.w + wide)))
        on_face(p, face, at, u0, u1, hole.y1 - 0.016, hole.y1, 0.0, proud, PAINT, ARCHES[1])


# --- Industry ----------------------------------------------------------------------------------------------------------

BASE = 0.03  # the top of a brick hall's stone footing


def door(u, w=0.046):
    return Hole(u, w, BASE, DOOR_H - 0.03, arched=True)


def window(u, w=0.02, y0=0.075, y1=0.135):
    return Hole(u, w, y0, y1, arched=True)


def brick_wall(p, face, at, top, holes):
    """A wall of brick with its arched openings: the low ones are doors of green boards, the rest windows."""
    wall(p, face, at, 0.0, top, holes, BRICK, shade(BRICKWORK, LIGHT[face]))
    for hole in holes:
        if hole.y0 <= BASE:
            recess(p, face, at, hole, 0.014, SILL, DOORS)
            arch_ring(p, face, at, hole, 0.017, 0.007)
            on_face(p, face, at, hole.u - 0.0015, hole.u + 0.0015, hole.y0, hole.y1 + hole.w * 0.9, -0.014, -0.012, PAINT, shade(DOORS[1], 0.45))
        else:
            recess(p, face, at, hole, 0.012, shade(BRICKWORK, 0.8), [PANE])
            arch_ring(p, face, at, hole, 0.012, 0.006)
            on_face(p, face, at, hole.u - 0.0018, hole.u + 0.0018, hole.y0, hole.y1 + hole.w, -0.012, -0.007, PAINT, BARS)
            for t in (0.36, 0.76):
                y = hole.y0 + (hole.y1 - hole.y0) * t
                on_face(p, face, at, hole.u - hole.w, hole.u + hole.w, y - 0.0018, y + 0.0018, -0.012, -0.0075, PAINT, BARS)
            on_face(p, face, at, hole.u - hole.w - 0.009, hole.u + hole.w + 0.009, hole.y0 - 0.011, hole.y0, 0.0, 0.012, PAINT, SILL)


def slate_roof(p, x, half, eave, ridge, seed, courses, over=0.024):
    """A gable roof of big slates, some of them ridden up, on a dark deck under a heavy ridge."""
    b, r = p.d, p.random
    x0, x1 = -x - over, x + over
    slope = (ridge - eave) / half
    foot, top = (eave + 0.01 - over * slope, half + over), ridge + 0.01
    deck = [(-foot[1], foot[0]), (0, top), (foot[1], foot[0]), (foot[1] - 0.004, foot[0] - 0.014), (0, top - 0.02), (-foot[1] + 0.004, foot[0] - 0.014)]
    with p.at(yaw=math.pi / 2):
        b.plate([(-z, y) for z, y in deck], x0 + 0.001, x1 - 0.001, PAINT, SLATE_UNDER, bevel=0.0015, face=shade(SLATE_UNDER, 1.1))
    for s in (-1, 1):
        tiles(p, [(x0, foot[0], s * foot[1]), (x1, foot[0], s * foot[1])], [(x0, top, 0.0), (x1, top, 0.0)], courses, 0.055, seed + s, loose=0.2, tones=[shade(c, 1.75 if s > 0 else 0.9) for c in SLATES])
    count = max(3, round((x1 - x0) / 0.1))
    for k in range(count):
        a, c = (x0 - 0.005 + (x1 - x0 + 0.01) * (k + t) / count for t in (0, 1))
        y = top + r.uniform(-0.001, 0.001)
        ring = lambda xx: [(xx, y - 0.02, -0.02), (xx, y + 0.007, -0.013), (xx, y + 0.013, -0.005), (xx, y + 0.013, 0.005), (xx, y + 0.007, 0.013), (xx, y - 0.02, 0.02)]
        b.loft([ring(a + 0.0008), ring(c - 0.0008)], PAINT, shade(SLATE_RIDGE, r.uniform(0.92, 1.12)))


def brick_hall(name, at, x, half, eave, ridge, seed, courses, front=(), back=(), left=(), right=()):
    """A hall of brick from -x to x along its ridge, on a pale stone footing, with piers at its corners."""
    p = part(name, INDUSTRY_AT, *at, seed=seed)
    level = [(-x, eave), (x, eave)]
    gable = [(-half, eave), (0.0, ridge), (half, eave)]
    brick_wall(p, "+z", half, level, front)
    brick_wall(p, "-z", -half, level, back)
    brick_wall(p, "-x", -x, gable, left)
    brick_wall(p, "+x", x, gable, right)
    footing(p, x, half, BASE, 0.011, [h for h in front if h.y0 <= BASE], [h for h in left if h.y0 <= BASE])
    for sx in (-1, 1):
        for sz in (-1, 1):
            xs, zs = sorted((sx * (x + 0.006), sx * (x - 0.024))), sorted((sz * (half + 0.006), sz * (half - 0.024)))
            p.d.box(*xs, BASE - 0.004, eave - 0.002, *zs, BRICK, shade(PIERS, LIGHT["+z" if sz > 0 else "-z"]))
    for sz in (-1, 1):  # the course of brick under the eaves
        a, c = sorted((sz * half, sz * (half + 0.007)))
        p.d.box(-x, x, eave - 0.02, eave - 0.004, a, c, BRICK, shade(PIERS, LIGHT["+z" if sz > 0 else "-z"]), bottom=True)
    slate_roof(p, x, half, eave, ridge, seed, courses)
    return p.weather(vary=0.14, size=0.09, foot=0.06, grime=GRIME, dirt=0.3, fill=1.7)


def footing(p, x, half, height, out, front_doors=(), left_doors=()):
    """Blocks of pale stone round a building's foot, far down into the ground; before a door they are only a step."""
    r = p.random
    for lo, hi, across in ((-x, x, False), (-half, half, True)):
        count = round((hi - lo) / 0.085)
        for side in (-1, 1):
            doors = left_doors if across and side < 0 else front_doors if not across and side > 0 else ()
            for k in range(count):
                a, c = lo + (hi - lo) * k / count, lo + (hi - lo) * (k + 1) / count
                y = height + r.uniform(-0.003, 0.004)
                if any(d.u - d.w < c and d.u + d.w > a for d in doors):
                    y = height - 0.002
                edge = half if not across else x
                inner, outer = sorted((side * (edge - 0.012), side * (edge + out)))
                past = out - 0.0006
                if across:
                    p.d.box(inner, outer, DEEP, y, a, c, PAINT, r.choice(FOOTING))
                else:
                    p.d.box(a - past * (k == 0), c + past * (k == count - 1), DEEP, y, inner, outer, PAINT, r.choice(FOOTING))


def chimneys():
    """Two stout chimneys of brick with iron bands and heavy stone mouths, on one plinth, black inside."""
    p = part("chimneys", INDUSTRY_AT, -0.012, 0.0, seed=7)
    b = p.d
    hx, hz, top = 0.078, 0.15, 0.085
    p.d.box(-hx, hx, DEEP, top, -hz, hz, BRICK, PIERS)
    worn_block(b, -hx - 0.012, hx + 0.012, top, top + 0.02, -hz - 0.012, hz + 0.012, STONE_CAP[1], c=0.004, bottom=True)
    y0, n = top + 0.02, 12
    for z, height in ((-0.078, 0.83), (0.078, 0.75)):
        foot, neck = 0.057, 0.045
        radius = lambda y: foot + (neck - foot) * (y - y0) / (height - y0)
        ring = lambda rr, y: [(math.cos((i + 0.5) * math.tau / n) * rr, y, z + math.sin((i + 0.5) * math.tau / n) * rr) for i in range(n)]
        bands = [y0 + (height - y0) * (k + 0.75) / 4 for k in range(4)]
        shaft = b.loft([ring(radius(y), y) for y in [y0] + [y + 0.005 for y in bands] + [height]], BRICK, BRICKWORK, cap0=False, cap1=False)
        for face in shaft:  # lit as the halls' walls are
            face.normal_update()
            toward = max(0.0, (Vector((0.35, -1.0, 0.0)).normalized()).dot(face.normal))
            b.paint([face], BRICK, shade(BRICKWORK, 0.85 + 0.5 * toward))
        b.stain(shaft, SOOT, size=(0.4, 0.4, 0.4), amount=0.5, level=-1.0, fade=(height - 0.2, height))
        b.loft([ring(foot + 0.008, y0), ring(foot + 0.008, y0 + 0.014), ring(radius(y0 + 0.02), y0 + 0.02)], BRICK, PIERS, cap0=False, cap1=False)
        for y in bands:
            rr = radius(y) + 0.0045
            b.loft([ring(rr - 0.005, y - 0.001), ring(rr, y), ring(rr, y + 0.011), ring(rr - 0.005, y + 0.012)], PAINT, BAND, cap0=False, cap1=False)
        # The mouth: stone swelling out over the neck, then drawn in.
        wide, bore = neck + 0.018, neck - 0.012
        b.loft([ring(neck - 0.001, height - 0.004), ring(wide - 0.003, height + 0.022), ring(wide, height + 0.028), ring(wide - 0.003, height + 0.046),
                ring(wide - 0.009, height + 0.052)], PAINT, STONE_CAP[0], cap0=False, cap1=False)
        up = lambda a, c: [b.facet([a[i], a[(i + 1) % n], c[(i + 1) % n], c[i]], (0, 1, 0), PAINT, shade(STONE_CAP[1], 0.8)) for i in range(n)]
        up(ring(wide - 0.009, height + 0.052), ring(bore, height + 0.052))
        deep, rim = ring(bore, height + 0.012), ring(bore, height + 0.052)
        for i in range(n):
            j = (i + 1) % n
            b.facet([rim[i], rim[j], deep[j], deep[i]], (-rim[i][0], 0, z - rim[i][2]), PAINT, SOOT)
        b.facet(deep, (0, 1, 0), PAINT, shade(DARK, 0.4))
    return p.weather(vary=0.14, size=0.09, foot=0.06, grime=GRIME, dirt=0.3, fill=1.7)


def lump(p, x, y, z, size):
    """A broken lump of coal: flat faces, each catching the light its own way."""
    r = p.random
    points = []
    for k in range(8):
        up = 1 - 2 * (k + 0.5) / 8
        a = k * 2.39996 + r.uniform(-0.5, 0.5)
        flat = math.sqrt(1 - up * up)
        rr = size * r.uniform(0.82, 1.12)
        points.append((x + math.cos(a) * flat * rr, y + up * rr * 0.85, z + math.sin(a) * flat * rr))
    for face in p.d.hull(points, PAINT, COALS[0]):
        p.d.paint([face], PAINT, shade(r.choice(COALS), r.uniform(0.85, 1.15)))


def coal_heap():
    """A great heap of coal in big lumps, a few rolled off its foot."""
    p = part("coal", INDUSTRY_AT, 0.17, 0.3, seed=11)
    r = p.random
    across, high = 0.158, 0.14
    rise = lambda d: high * (1 - d) ** 0.8
    rings = [[(math.cos(i * math.tau / 14) * across * d * 0.95, y, math.sin(i * math.tau / 14) * across * d * 0.95) for i in range(14)]
             for d, y in ((1.0, DEEP / 3), (0.95, 0.0), (0.6, rise(0.6) - 0.012), (0.2, rise(0.2) - 0.012))]
    p.d.loft(rings, PAINT, COALS[3], cap0=False)
    count = 54
    for k in range(count):
        d = math.sqrt((k + 0.5) / count)
        a = k * 2.39996
        size = r.uniform(0.02, 0.034) * (1.1 - 0.25 * d)
        lump(p, math.cos(a) * d * across, rise(d) + size * 0.1, math.sin(a) * d * across, size)
    for a, d, size in ((0.5, 1.2, 0.019), (1.4, 1.17, 0.023), (2.3, 1.2, 0.017), (5.8, 1.18, 0.02)):
        lump(p, math.cos(a) * d * across, size * 0.45, math.sin(a) * d * across, size)
    return p.weather(vary=0.1, size=0.05, fill=1.9)


def crate(p, x, y, z, half, yaw, rgb, edge):
    """A crate: boards round darker panels on every side that shows."""
    b, h, t = p.d, half * 2, half * 0.26
    with p.at(x, y, z, yaw):
        for out in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0)):
            def put(u, v):
                return (u - half, h, v - half) if out[1] else (u - half, v, out[2] * half) if out[2] else (out[0] * half, v, u - half)
            rim, panel = [(0, 0), (h, 0), (h, h), (0, h)], [(t, t), (h - t, t), (h - t, h - t), (t, h - t)]
            for i in range(4):
                j = (i + 1) % 4
                b.facet([put(*rim[i]), put(*rim[j]), put(*panel[j]), put(*panel[i])], out, PAINT, shade(edge, 1.0 if i % 2 else 0.93))
            b.facet([put(*q) for q in panel], out, PAINT, rgb)
        if y == 0:
            b.box(-half + 0.002, half - 0.002, -0.03, 0.0, -half + 0.002, half - 0.002, PAINT, rgb)


def crates(name, origin, at, stack, rgb, edge, seed):
    """Crates standing together: each (x, y, z, half its size, its turn)."""
    p = part(name, origin, *at, seed=seed)
    for k, (x, y, z, half, yaw) in enumerate(stack):
        crate(p, x, y, z, half, yaw, shade(rgb, (1.0, 0.9, 1.08)[k % 3]), edge)
    return p.weather(vary=0.1, size=0.05, foot=0.02, grime=GRIME, dirt=0.25, fill=1.7)


def barrow():
    """A wheelbarrow full of coal, its wheel to the heap."""
    p = part("barrow", INDUSTRY_AT, -0.092, 0.335, yaw=0.25, seed=17)
    b = p.d
    rect = lambda w, d, y, x=0.0: [(x + sx * w, y, sz * d) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b.loft([rect(0.034, 0.022, 0.03), rect(0.056, 0.038, 0.066)], PAINT, BARROW, cap0=True, cap1=False)
    for s in (-1, 1):
        b.bar((-0.056, 0.067, s * 0.038), (0.056, 0.067, s * 0.038), 0.007, PAINT, BARROW_EDGE)
        b.bar((s * 0.056, 0.067, -0.038), (s * 0.056, 0.067, 0.038), 0.007, PAINT, BARROW_EDGE)
        b.bar((-0.105, 0.05, s * 0.03), (0.075, 0.022, s * 0.014), 0.008, PAINT, BARROW_EDGE)
        b.bar((-0.04, 0.045, s * 0.028), (-0.05, -0.02, s * 0.034), 0.008, PAINT, BARROW)
    b.tube((0.076, 0.022, -0.006), (0.076, 0.022, 0.006), 0.024, PAINT, BAND, n=10)
    b.facet(rect(0.052, 0.034, 0.058), (0, 1, 0), PAINT, COALS[3])
    for x, z, size in ((-0.028, 0.008, 0.02), (0.004, -0.01, 0.024), (0.032, 0.008, 0.019), (0.006, 0.016, 0.018), (-0.03, -0.014, 0.016)):
        lump(p, x, 0.066, z, size)
    return p.weather(vary=0.1, size=0.05, foot=0.02, grime=GRIME, dirt=0.25, fill=1.7)


INDUSTRY_AT = spot((0.0, 0.0), 0.075, 0.185)


def industry():
    return [
        brick_hall("hall", (-0.36, 0.03), 0.235, 0.185, 0.215, 0.405, 23, 8,
                   front=(window(-0.155), door(0.005), window(0.155)), back=(window(-0.1), window(0.1)),
                   left=(window(-0.12), door(0.0), window(0.12))),
        brick_hall("annex", (0.29, -0.06), 0.175, 0.15, 0.175, 0.33, 31, 7,
                   front=tuple(window(u, y0=0.065, y1=0.115) for u in (-0.105, 0.0, 0.105)), back=tuple(window(u, y0=0.065, y1=0.115) for u in (-0.09, 0.09)),
                   right=(window(0.075, y0=0.065, y1=0.115), door(-0.03))),
        chimneys(),
        coal_heap(),
        barrow(),
        crates("crates_a", INDUSTRY_AT, (-0.4, 0.285), ((-0.035, 0.0, 0.005, 0.031, 0.15), (0.032, 0.0, -0.012, 0.029, -0.2), (0.02, 0.0, 0.046, 0.019, 0.4)), CRATE, CRATE_EDGE, 5),
        crates("crates_b", INDUSTRY_AT, (0.4, 0.15), ((-0.03, 0.0, 0.0, 0.027, 0.2), (0.03, 0.0, 0.004, 0.027, -0.1), (0.002, 0.054, 0.0, 0.023, 0.5)), CRATE, CRATE_EDGE, 6),
    ]


# --- the Industrial Complex ----------------------------------------------------------------------------------------------

HALL_X, HALL_HALF, HALL_EAVE, HALL_RIDGE = 0.4, 0.19, 0.27, 0.385
LIGHTS = (0.172, 0.214)  # the foot and top of its long windows


def dark_band(p, face, at, hole, panes, frame):
    """A long low window: dark glass behind upright bars, shallow, or it would vanish from the side."""
    recess(p, face, at, hole, 0.004, shade(WHITE, 0.5), [BAND_PANE])
    for k in range(1, panes):
        u = hole.u - hole.w + 2 * hole.w * k / panes
        on_face(p, face, at, u - 0.0022, u + 0.0022, hole.y0, hole.y1, -0.004, 0.001, PAINT, frame)


def roller_door(p, face, at, hole):
    """A goods door of blue slats under its drum, in a steel frame."""
    count = 8
    for k in range(count):
        a, c = (hole.y0 + (hole.y1 - hole.y0) * t / count for t in (k, k + 1))
        put = lambda u, y, d: face_point(face, at, u, y, d)
        out = Vector(face_point(face, 0.0, 0.0, 0.0, 1.0))
        rgb = mix(STEEL_BLUE, STEEL_BLUE_DARK, (k % 2) * 0.35)
        lo, hi = hole.u - hole.w, hole.u + hole.w
        m = c - (c - a) * 0.22
        p.d.facet([put(lo, a, -0.008), put(hi, a, -0.008), put(hi, m, -0.010), put(lo, m, -0.010)], tuple(out), PAINT, rgb)
        p.d.facet([put(lo, m, -0.010), put(hi, m, -0.010), put(hi, c, -0.008), put(lo, c, -0.008)], tuple(out), PAINT, shade(rgb, 0.62))
    for s in (-1, 1):
        u0, u1 = sorted((hole.u + s * hole.w, hole.u + s * (hole.w + 0.009)))
        on_face(p, face, at, u0, u1, 0.0, hole.y1 + 0.012, -0.01, 0.006, PAINT, FRAME)
    on_face(p, face, at, hole.u - hole.w - 0.009, hole.u + hole.w + 0.009, hole.y1, hole.y1 + 0.016, -0.01, 0.009, PAINT, FRAME, bottom=True)


def steel_hall():
    """The long white hall: steel sheets on a low grey plinth, a shallow roof with standing seams and a raised ridge."""
    p = part("hall", COMPLEX_AT, -0.215, -0.02, seed=41)
    b = p.d
    x, half, eave, ridge = HALL_X, HALL_HALF, HALL_EAVE, HALL_RIDGE
    base = 0.028
    goods = Hole(-0.2, 0.085, 0.012, DOOR_H + 0.005)
    level, gable = [(-x, eave), (x, eave)], [(-half, eave), (0.0, ridge), (half, eave)]
    front = [goods, Hole(-0.215, 0.145, *LIGHTS), Hole(0.275, 0.09, *LIGHTS)]
    back = [Hole(u, 0.15, *LIGHTS) for u in (-0.19, 0.19)]
    left = [Hole(0.0, 0.15, *LIGHTS), Hole(-0.09, 0.05, 0.085, 0.125)]
    right = [Hole(0.0, 0.14, *LIGHTS)]
    for face, at, top, holes, panes in (("+z", half, level, front, 6), ("-z", -half, level, back, 6), ("-x", -x, gable, left, 6), ("+x", x, gable, right, 6)):
        wall(p, face, at, 0.0, top, holes, METAL, shade(WHITE, 0.85 if face == "-z" else 1.0))
        for hole in holes:
            if hole is goods:
                roller_door(p, face, at, hole)
            else:
                dark_band(p, face, at, hole, panes if hole.w > 0.1 else 3, STEEL_BLUE_DARK if face == "-x" else FRAME)
    # The plinth, open at the goods door.
    lo, hi = goods.u - goods.w - 0.009, goods.u + goods.w + 0.009
    for x0, x1, y, z0, z1 in ((-x - 0.009, lo, base, half - 0.01, half + 0.009), (hi, x + 0.009, base, half - 0.01, half + 0.009), (lo, hi, 0.012, half - 0.012, half + 0.02),
                              (-x - 0.009, x + 0.009, base, -half - 0.009, -half + 0.01), (-x - 0.009, -x + 0.01, base, -half, half), (x - 0.01, x + 0.009, base, -half, half)):
        b.box(x0, x1, DEEP, y, z0, z1, PAINT, PLINTH)
    for sx in (-1, 1):  # corner flashings
        for sz in (-1, 1):
            xs, zs = sorted((sx * (x + 0.004), sx * (x - 0.012))), sorted((sz * (half + 0.004), sz * (half - 0.012)))
            b.box(*xs, base, eave, *zs, PAINT, SEAM)
    steel_roof(p, x, half, eave, ridge)
    # The vent box on the ridge, open at the top, with a bent pipe.
    vx, vy = -x + 0.085, ridge - 0.03
    with p.at(vx, vy, 0.0):
        w, h, t = 0.052, 0.082, 0.007
        for s in (-1, 1):
            a, c = sorted((s * w, s * (w - t)))
            b.box(-w, w, 0.0, h, a, c, PAINT, SEAM)
            b.box(a, c, 0.0, h, -w + t, w - t, PAINT, SEAM)
        b.facet([(-w + t, h - 0.012, -w + t), (w - t, h - 0.012, -w + t), (w - t, h - 0.012, w - t), (-w + t, h - 0.012, w - t)], (0, 1, 0), PAINT, tone(0x8C837A))
        pipe(p, [(0.0, h - 0.02, -0.005), (0.0, h + 0.05, -0.005), (-0.05, h + 0.062, -0.005)], 0.0135, 0.022, n=8)
    return p.weather(vary=0.07, size=0.12, foot=0.05, grime=GRIME, dirt=0.28, fill=1.55)


def steel_roof(p, x, half, eave, ridge, over=0.02):
    """Sheets side by side, each a shade of white, with standing seams; the eaves and the ridge are folded steel."""
    b, r = p.d, p.random
    slope = (ridge - eave) / half
    x0, x1 = -x - over, x + over
    foot, top = (eave + 0.008 - over * slope, half + over), ridge + 0.008
    count = 14
    for s in (-1, 1):
        at = lambda xx, t, up=0.0: (xx, foot[0] + (top - foot[0]) * t + up, s * foot[1] * (1 - t))
        for k in range(count):
            a, c = (x0 + (x1 - x0) * q / count for q in (k, k + 1))
            rgb = mix(shade(WHITE_SHEETS[k % 3], r.uniform(0.96, 1.03)), (1.0, 0.98, 0.93), 0.7 if s > 0 else 0.0)
            for t0, t1 in ((0.0, 0.5), (0.5, 1.0)):
                b.facet([at(a, t0), at(c, t0), at(c, t1), at(a, t1)], (0, 1, s * 0.5), PAINT, rgb)
        for k in range(count + 1):  # the seams, wider at the two gables
            xx, w = x0 + (x1 - x0) * k / count, 0.0032
            up = 0.0065
            if k in (0, count):
                w, up = 0.0055, 0.008
                xx += w if k == 0 else -w
            for q, out in (([at(xx - w, 0.0, up), at(xx + w, 0.0, up), at(xx + w, 1.0, up), at(xx - w, 1.0, up)], (0, 1, s * 0.5)),
                           ([at(xx - w, 0.0, up), at(xx - w, 1.0, up), at(xx - w, 1.0), at(xx - w, 0.0)], (-1, 0, 0)),
                           ([at(xx + w, 0.0, up), at(xx + w, 1.0, up), at(xx + w, 1.0), at(xx + w, 0.0)], (1, 0, 0)),
                           ([at(xx - w, 0.0, up), at(xx + w, 0.0, up), at(xx + w, 0.0), at(xx - w, 0.0)], (0, 0, s))):
                b.facet(q, out, PAINT, SEAM if k not in (0, count) else shade(WHITE, 0.96))
        # The eave: a gutter along it, and the roof's underside back to the wall.
        z0, z1 = sorted((s * (foot[1] - 0.006), s * (foot[1] + 0.012)))
        b.box(x0, x1, foot[0] - 0.02, foot[0] - 0.003, z0, z1, PAINT, SILVER_DARK, bottom=True)
        b.facet([at(x0, 0.0, -0.012), at(x1, 0.0, -0.012), (x1, eave - 0.006, s * half), (x0, eave - 0.006, s * half)], (0, -1, 0), PAINT, SEAM)
        for xx, out in ((x0, -1), (x1, 1)):  # the barge boards
            b.facet([at(xx, 0.0, 0.008), at(xx, 1.0, 0.008), at(xx, 1.0, -0.018), at(xx, 0.0, -0.018)], (out, 0, 0), PAINT, WHITE)
            b.facet([at(xx, 0.0, -0.018), at(xx, 1.0, -0.018), (xx - out * over, *at(xx, 1.0, -0.018)[1:]), (xx - out * over, *at(xx, 0.0, -0.018)[1:])], (0, -1, 0), PAINT, SEAM)
    ring = lambda xx: [(xx, top - 0.02, -0.046), (xx, top - 0.004, -0.044), (xx, top + 0.014, 0.0), (xx, top - 0.004, 0.044), (xx, top - 0.02, 0.046)]
    b.loft([ring(x0 - 0.004), ring(x1 + 0.004)], PAINT, tone(0xF1F2F2))


def bent(path, r, steps=3):
    """A path with its corners rounded to the radius r."""
    pts = [Vector(q) for q in path]
    out = [pts[0]]
    for a, c, d in zip(pts, pts[1:], pts[2:]):
        k = min(r, (a - c).length * 0.49, (d - c).length * 0.49)
        start, end = c + (a - c).normalized() * k, c + (d - c).normalized() * k
        for i in range(steps + 1):
            t = i / steps
            out.append(start.lerp(c, t).lerp(c.lerp(end, t), t))
    return [tuple(q) for q in (*out, pts[-1])]


def pipe(p, path, r, bend, n=10, collars=(), rgb=None):
    """A thick pipe through the points of a path, with collars at (point index, share of the way to the next)."""
    rgb = rgb or SILVERS[0]
    light = lambda i, k: mix(rgb, SILVER_LIGHT, 0.5) if k % n in (n // 4, n // 4 + 1) else rgb
    p.d.sweep(bent(path, bend), r, PAINT, light, n=n, smooth=True)
    for i, t in collars:
        a, c = Vector(path[i]), Vector(path[i + 1])
        mid, way = a.lerp(c, t), (c - a).normalized()
        p.d.tube(tuple(mid - way * 0.006), tuple(mid + way * 0.006), r * 1.32, PAINT, SILVER_DARK, n=n)


def silo(p, x, z, r, low, high):
    """A silver silo on legs: a hopper below, a drum in rings of sheet, a yellow rail and a cone on top."""
    b, n, throat = p.d, 20, 0.07
    cone = high + r * 0.46

    def sheen(i, k):
        """Bright down the two sides that catch the light, duller between."""
        a = (i + 0.5) * math.tau / n
        gleam = max(0.0, math.cos(a - 1.95)) ** 6 + 0.7 * max(0.0, math.cos(a - 5.1)) ** 6
        rgb = mix(SILVERS[k % 2], SILVER_LIGHT, min(1.0, gleam))
        return PAINT, mix(rgb, SILVER_DARK, 0.45 * max(0.0, math.cos(a - 0.3)) ** 4)
    rows = [low + (high - low) * k / 4 for k in range(5)]
    b.revolve(x, z, [(0.0, throat), (0.022, throat), (r, low)], n, lambda i, k: (PAINT, SILVER_DARK), smooth=True)
    b.revolve(x, z, [(r, y) for y in rows], n, sheen, smooth=True)
    b.revolve(x, z, [(r + 0.004, high), (0.024, cone), (0.0, cone + 0.002)], n, lambda i, k: (PAINT, mix(sheen(i, 0)[1], SILVER_LIGHT, 0.3)), smooth=True)
    for y in rows[1:-1]:
        b.revolve(x, z, [(r, y - 0.004), (r + 0.0025, y), (r, y + 0.004)], n, lambda i, k: (PAINT, SILVER_DARK), smooth=True)
    for y, rgb, t in ((high - 0.002, YELLOW, 0.0055), (low, FRAME, 0.006)):
        b.revolve(x, z, [(r, y - t), (r + t, y - t * 0.5), (r + t, y + t * 0.5), (r, y + t)], n, lambda i, k, rgb=rgb: (PAINT, rgb))
    legs = [(x + math.cos((k + 0.25) * math.tau / 6) * r * 0.96, z + math.sin((k + 0.25) * math.tau / 6) * r * 0.96) for k in range(6)]
    for k, (a, c) in enumerate(legs):
        b.bar((a, DEEP, c), (a, low + 0.03, c), 0.011, PAINT, FRAME)
        a2, c2 = legs[(k + 1) % 6]
        b.bar((a, 0.018, c), (a2, low - 0.01, c2), 0.0055, PAINT, SILVER_DARK)
        b.bar((a2, 0.018, c2), (a, low - 0.01, c), 0.0055, PAINT, SILVER_DARK)
    return cone


SILOS_AT, DUCT_AT = (0.2, 0.29), (-0.215, -0.02)  # the duct's is the hall's


def _seen_from(name, at, other, there):
    """Where the part other of the industrial complex ends up, sized (sizes.json) and arranged (layout.json), in the frame the part name
    is built in, so that a pipe between them still meets it."""
    model = "improvement_improvement_5factory"

    def placed(part_name, u_v):
        x, z = spot(COMPLEX_AT, *u_v)
        x, _, z = resize.Size(model, part_name).point((x, 0.0, z))
        x, _, z = layout.point(layout.of(model, part_name), (x, 0.0, z))
        return x, z

    size = resize.Size(model, name)
    move = layout.of(model, name)
    x, _, z = layout.back(move, (placed(other, there)[0], 0.0, placed(other, there)[1]))
    x, z = (p + (v / size.all - p) / size.own for p, v in ((size.x, x), (size.z, z)))
    ox, oz = spot(COMPLEX_AT, *at)
    return layout.turned(x - ox, z - oz, -math.degrees(TURN))


def silos():
    """The two silos and the pipes between them: one part, since the pipes tie them together."""
    p = part("silos", COMPLEX_AT, *SILOS_AT, seed=43)
    b = p.d
    r, low, high = 0.102, 0.135, 0.4
    far = (0.232, -0.085)
    cone = silo(p, 0.0, 0.0, r, low, high)
    silo(p, *far, r, low, high)
    # Over the tops, and down at the far side.
    pipe(p, [(0.0, cone - 0.01, 0.0), (0.0, cone + 0.055, 0.0), (far[0], cone + 0.055, far[1]), (far[0], cone - 0.01, far[1])], 0.019, 0.035, collars=((0, 0.35), (2, 0.65)))
    down = (far[0] + 0.115, far[1] + 0.06)
    pipe(p, [(far[0] + 0.03, high + 0.035, far[1] + 0.016), (*down[:1], high + 0.035, down[1]), (down[0], DEEP, down[1])], 0.0165, 0.035)
    for y in (0.12, 0.25, 0.355):
        b.tube((down[0], y - 0.006, down[1]), (down[0], y + 0.006, down[1]), 0.022, PAINT, YELLOW, n=10)
        b.bar((down[0], y, down[1]), (far[0] + 0.08, y, far[1] + 0.04), 0.007, PAINT, FRAME)
    return p.weather(vary=0.08, size=0.08, foot=0.03, grime=GRIME, dirt=0.25, fill=1.35)


def duct():
    """The great pipe from the silos to the hall on its trestle, and the manifold below. It is laid out from the hall, and
    layout.json moves it as the hall: its far end is where the silos stand once both are arranged."""
    p = part("duct", COMPLEX_AT, *DUCT_AT, seed=44)
    b = p.d
    y, run = 0.218, 0.07  # the pipe's height, and how far forward it meets the wall
    silo_x, silo_z = _seen_from("duct", DUCT_AT, "silos", SILOS_AT)
    pipe(p, [(silo_x, y, silo_z - 0.09), (silo_x, y, run), (HALL_X - 0.01, y, run)], 0.0265, 0.045, n=12, collars=((0, 0.2), (1, 0.55)))
    x = 0.49
    for dx in (-0.045, 0.03):
        for dz in (-0.036, 0.036):
            b.bar((x + dx, DEEP, run + dz), (x + dx, y - 0.034, run + dz), 0.011, PAINT, FRAME)
        b.bar((x + dx, y - 0.036, run - 0.044), (x + dx, y - 0.036, run + 0.044), 0.013, PAINT, FRAME)
    for dz in (-0.036, 0.036):  # its blue girders
        b.bar((x - 0.075, y - 0.027, run + dz), (x + 0.06, y - 0.027, run + dz), 0.013, PAINT, STEEL_BLUE, h=0.016)
    # Down from it to the manifold: a thick pipe with collars low on the ground.
    pipe(p, [(x, y, run), (x, y - 0.06, run + 0.06), (x, 0.04, run + 0.095)], 0.0185, 0.04, collars=((1, 0.5),))
    for z, yy, x0, x1, rr in ((run + 0.095, 0.034, -0.075, 0.075, 0.021), (run + 0.04, 0.03, -0.06, 0.06, 0.0165)):
        pipe(p, [(x + x0, yy, z), (x + x1, yy, z)], rr, 0.01, collars=((0, 0.05), (0, 0.5), (0, 0.95)))
    for dx in (-0.04, 0.04):
        pipe(p, [(x + dx, 0.034, run + 0.095), (x + dx, 0.03, run + 0.04)], 0.014, 0.01, n=8)
    return p.weather(vary=0.08, size=0.08, foot=0.03, grime=GRIME, dirt=0.25, fill=1.35)


def truck():
    """A lorry with a white cab and a ribbed blue-grey box, larger than life; it lies with the ground it stands on."""
    p = part("ground_truck", COMPLEX_AT, 0.165, 0.485, yaw=0.08, seed=47)
    b = p.d
    w = 0.036
    b.box(-0.125, 0.105, 0.022, 0.034, -w * 0.72, w * 0.72, PAINT, TYRE, bottom=True)
    x0, x1, y0, y1 = -0.13, 0.05, 0.034, 0.112
    b.box(x0, x1, y0, y1, -w, w, PAINT, shade(STEEL_BLUE, 0.95), top=(PAINT, mix(STEEL_BLUE, WHITE, 0.3)), bottom=True)
    for k in range(10):  # its ribs, and a frame round the ends
        xx = x0 + 0.004 + (x1 - x0 - 0.008) * k / 9
        t = 0.004 if k in (0, 9) else 0.0025
        b.box(xx - t, xx + t, y0, y1 + 0.0025, -w - 0.003, w + 0.003, PAINT, mix(STEEL_BLUE, WHITE, 0.35) if k in (0, 9) else mix(STEEL_BLUE, WHITE, 0.15))
    b.box(x0 - 0.003, x0, y0 + 0.004, y1 - 0.004, -0.0012, 0.0012, PAINT, STEEL_BLUE_DARK)
    for z in (-w - 0.0035, w + 0.0035):  # a yellow stripe along each side
        a, c = sorted((z, z * 0.95))
        b.box(x0 + 0.006, x1 - 0.006, y0 + 0.012, y0 + 0.021, a, c, PAINT, YELLOW, bottom=True)
    side = [(0.058, 0.026), (0.116, 0.026), (0.116, 0.058), (0.104, 0.097), (0.058, 0.1)]  # the cab, seen from the side
    b.plate(side, -w * 0.95, w * 0.95, PAINT, CAB, bevel=0.003, edge=CAB)
    glass = [(0.1168, 0.0605), (0.1055, 0.0945)]
    b.facet([(x + 0.0012, y, z) for (x, y), z in ((glass[0], -w * 0.8), (glass[0], w * 0.8), (glass[1], w * 0.8), (glass[1], -w * 0.8))], (1, 0.3, 0), GLASS, PANE)
    for s in (-1, 1):
        z = s * (w * 0.95 + 0.0008)
        b.facet([(0.071, 0.061, z), (0.108, 0.061, z), (0.1, 0.09, z), (0.071, 0.092, z)], (0, 0, s), GLASS, PANE)
        for x in (-0.1, -0.062, 0.086):
            a, c = sorted((s * (w - 0.012), s * (w + 0.002)))
            b.tube((x, 0.0195, a), (x, 0.0195, c), 0.0205, PAINT, TYRE, n=10)
            z1 = s * (w + 0.0026)
            b.facet([(x + math.cos(i * math.tau / 6) * 0.009, 0.0195 + math.sin(i * math.tau / 6) * 0.009, z1) for i in range(6)], (0, 0, s), PAINT, SILVERS[1])
    b.box(0.114, 0.12, 0.024, 0.036, -w * 0.9, w * 0.9, PAINT, FRAME, bottom=True)
    return p.weather(vary=0.06, size=0.06, foot=0.03, grime=GRIME, dirt=0.2, fill=1.6)


COMPLEX_AT = spot((0.0, 0.0), 0.02, 0.185)


def industrial_complex():
    return [
        steel_hall(),
        silos(),
        duct(),
        truck(),
        crates("crates", COMPLEX_AT, (-0.165, 0.45), ((-0.035, 0.0, 0.0, 0.031, 0.1), (0.034, 0.0, 0.006, 0.031, -0.12), (0.0, 0.062, 0.002, 0.029, 0.35)), STEEL_BLUE_DARK, mix(STEEL_BLUE, WHITE, 0.55), 9),
    ]
