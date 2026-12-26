"""The windmill, after its concept in docs/resource-concepts/improvement_improvement_windmill/ (the top left cell): a stout
tapering tower of whitewashed stone under a conical shingle cap, with four great lattice sails crossed on its front. Sizes
are kit_works' (world units); angles go round the tower from its front (+Z) to its right."""
from __future__ import annotations

import math

from mathutils import Matrix, Vector, noise

from .kit_town import _put_in_order as put_in_order
from .kit_works import PAINT, P, Part, shade, srgb


def paint(hex_colour):
    """An sRGB colour as the linear light the shader takes: this kit stores its colours unconverted."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb(hex_colour))


LIME = [paint(c) for c in (0xF6F2E9, 0xF1ECE1, 0xF8F5EE, 0xECE6DA, 0xF4EFE5)]  # the whitewash, block by block
WORN_LIME = [paint(c) for c in (0xDFD8CA, 0xE3DDD0)]  # and where it has thinned
JOINT, JOINT_LIFT = LIME[3], 1.65
DRESSED = [paint(c) for c in (0xBFB4A2, 0xB0A594, 0xCABFAD)]  # the bare stones round the openings
SHINGLES = [paint(c) for c in (0xB3976A, 0xA48A5F, 0xC1A678, 0x977D55, 0xAB9167)]
UNDER = paint(0x6B5038)
SAILS = [paint(c) for c in (0x8C6443, 0x7F593A, 0x98704D)]
STOCK = paint(0x795236)
CURB = paint(0x7C5D42)
DOOR = [paint(c) for c in (0x8A5F42, 0x7B5439)]
LEAD = paint(0x5C6068)
DARK = paint(0x1D1A18)

DEEP = -0.24           # the tower's foot: it stands on hills, and is wide
R0, R1 = 0.17, 0.097   # the tower's radius at the ground, but for its flare, and at its head
FLARE, FLARED = 0.014, 0.16  # how much further its foot runs out, and from what height down
HEAD = 0.669           # where the cap sits on it
EAVE, APEX = 0.142, 0.869  # the cap's radius at its eaves, and its tip's height
SIDES = 28
COURSE = 0.0262        # the height of one course of the tower's blocks, about
BEHIND = 0.0045        # how far behind the blocks' faces the wall lies that their joints open on
HUB = 0.704            # the height of the sails' axle
SAIL_Z = 0.205         # how far before the tower's middle the sails stand, clear of the eaves
REACH = 0.41           # the length of a sail


class Mill(Part):
    """A part whose mesh is laid out in the order of its places: Blender's cuts and chamfers hand theirs out in another order each
    run, and a rebuild is to write the same bytes."""

    def finish(self):
        ob = super().finish()

        def place(polygon):
            return tuple(round(c, 5) for c in polygon.center)

        rounded = {place(p) for p in ob.data.polygons if p.use_smooth}
        put_in_order(ob)
        mesh = ob.data
        mesh.name = self.name
        for polygon in mesh.polygons:
            polygon.use_smooth = place(polygon) in rounded
        # The blocks' faces are flat, but shaded as the round of the tower.
        shading = []
        for polygon in mesh.polygons:
            for i in polygon.vertices:
                x, y, up = mesh.vertices[i].co
                rise = lean(up - 0.005, up + 0.005) * math.hypot(x, y)
                shading.append(Vector((x, y, rise)).normalized() if polygon.use_smooth else polygon.normal.copy())
        mesh.normals_split_custom_set(shading)
        return ob


def radius(y):
    """The tower's radius: it narrows all the way up, fastest at its foot, and goes straight down below the ground."""
    y = max(y, 0.0)
    return R0 + (R1 - R0) * y / HEAD + FLARE * max(0.0, 1 - y / FLARED) ** 2


def lean(low, high):
    """How far the wall leans in for each step up, between two heights."""
    return (radius(low) - radius(high)) / (high - low)


def spot(a, y, r):
    return math.sin(a) * r, y, math.cos(a) * r


# The openings, each (angle, sill, head, half its width).
DOORWAY = (0.0, 0.0, 0.094, 0.026)
WINDOWS = [(-0.12, 0.304, 0.343, 0.0145), (1.3, 0.5, 0.539, 0.0135), (-1.75, 0.297, 0.336, 0.0135), (3.05, 0.406, 0.445, 0.0135)]


def wall(p: Part):
    """The whitewashed shaft: courses of blocks of all widths, laid close all round and staggered, each its own faint tone of
    lime, before a plain core that closes the joints and holds the openings."""
    levels = [DEEP, 0.0, 0.05, 0.1, FLARED, HEAD]
    around = [i * math.tau / SIDES for i in range(SIDES)]
    # Under the blocks the core lies in deep baked shade: it is painted so much the brighter, to leave the joints soft.
    p.m.loft([[spot(a, y, radius(y) - BEHIND) for a in around] for y in levels], PAINT, shade_over(JOINT, JOINT_LIFT))
    rng = p.random
    first, last = -4, round(HEAD / COURSE)
    beds = {c: c * HEAD / last + rng.uniform(-0.0032, 0.0032) for c in range(first + 1, last)}
    beds[first], beds[last] = DEEP, HEAD  # what a slope lays bare below the courses is one tall one
    for c in range(first, last):
        low, high = beds[c], beds[c + 1]
        widths = (0.036, 0.042, 0.049) if c < 1 else (0.036, 0.044, 0.053, 0.063)  # the foot is seen against the ground: rounder
        r = radius((low + high) / 2)
        start = a = rng.uniform(0, 1)
        cuts = []
        while a < start + math.tau - 0.2:
            cuts.append(a)
            a += min(rng.choice(widths) * rng.uniform(0.92, 1.08) / r, 0.43)
        for a, b in zip(cuts, [*cuts[1:], start + math.tau]):
            drift = noise.noise(Vector(spot((a + b) / 2, low, R0)) / 0.09)
            tone = rng.choice(WORN_LIME if rng.random() < 0.13 + 0.25 * drift else LIME)
            tone = shade(tone, 1 + 0.05 * drift)
            out = rng.uniform(-0.0005, 0.0005)
            for piece in clear(a, b, low, high):
                block(p, *piece, out, tone, c >= -1)


def shade_over(rgb, f):
    """A colour made brighter than white, for a place the bake will darken."""
    return tuple(c * f for c in rgb)


def clear(a, b, low, high):
    """What the openings leave of a block from angle a to b and from low to high: up to four pieces, their edges under the stones
    round the opening."""
    pieces = [(a, b, low, high)]
    for at, y0, y1, w in [DOORWAY, *WINDOWS]:
        half, y0, y1 = math.asin((w + 0.004) / radius(y1)), y0 - 0.004 if y0 else DEEP / 3, y1 + 0.004
        left = []
        for a, b, low, high in pieces:
            turn = round(((a + b) / 2 - at) / math.tau) * math.tau
            a0, a1 = at + turn - half, at + turn + half
            if b <= a0 or a >= a1 or high <= y0 or low >= y1:
                left.append((a, b, low, high))
                continue
            left += [(a, a0, low, high), (a1, b, low, high), (max(a, a0), min(b, a1), low, y0), (max(a, a0), min(b, a1), y1, high)]
        pieces = [q for q in left if (q[1] - q[0]) * R0 > 0.006 and q[3] - q[2] > 0.005]
    return pieces


def block(p: Part, a, b, low, high, out, tone, seen):
    """One block of the wall: its face, and if it is seen its worn upper and lower edges, falling back to the joint."""
    rng = p.random
    gap = 0.0011 / radius(low)  # half a joint
    a, b = a + gap, b - gap
    edge = 0.003 if seen else 0.0005
    ys = [low + 0.0006, low + edge, high - edge, high - 0.0006]
    ys[1] += rng.uniform(-0.0006, 0.0006)
    ys[2] += rng.uniform(-0.0006, 0.0006)
    tilt = rng.uniform(-0.0007, 0.0007) if seen else 0.0  # laid a little out of level
    rows = [[spot(u, y + t, radius(y) + out - back) for u, t in ((a, -tilt), (b, tilt))] for y, back in zip(ys, (0.0022, 0.0, 0.0, 0.0022))]
    way = spot((a + b) / 2, 0.0, 1.0)
    p.d.smooth([p.d.facet([*rows[1], *reversed(rows[2])], way, PAINT, tone)])
    if seen:
        p.d.facet([*rows[0], *reversed(rows[1])], way, PAINT, shade(tone, 0.9))
        p.d.facet([*rows[2], *reversed(rows[3])], way, PAINT, tone)


def dressed(p: Part, x0, x1, y0, y1, z0, z1, bevel=0.0, bottom=False):
    p.d.box(x0, x1, y0, y1, z0, z1, PAINT, shade(p.random.choice(DRESSED), p.random.uniform(0.95, 1.05)), bevel=bevel, bottom=bottom)


def against(p: Part, a, low, high):
    """What is built inside lies against the wall at the angle a, leaning with it: x along it, y up it from midway between two
    heights, z out of it."""
    y = (low + high) / 2
    return Part._Frame(p, Matrix.Rotation(a, 4, "Z") @ Matrix.Translation(P(0.0, y, (radius(low) + radius(high)) / 2))
                       @ Matrix.Rotation(-math.atan(lean(low, high)), 4, "X"))


def doorway(p: Part):
    """A plank door set deep in the wall between dressed stones, under a long lintel."""
    a, low, high, w = DOORWAY
    y1 = (high - low) / 2
    y0 = -y1
    with against(p, a, low, high):
        p.opening("+z", -w - 0.001, w + 0.001, y0 - 0.013, y1 + 0.001, 0.026, back=(PAINT, DARK), reveal=(PAINT, DRESSED[1]))
        for k in range(4):
            x = -w + k * w / 2
            p.d.box(x + 0.0006, x + w / 2 - 0.0006, y0 - 0.012, y1, -0.025, -0.016, PAINT, shade(DOOR[k % 2], p.random.uniform(0.92, 1.1)))
        p.d.box(w * 0.45, w * 0.7, y0 + 0.042, y0 + 0.047, -0.017, -0.013, PAINT, LEAD)
        rows = 5
        for s in (-1, 1):
            for k in range(rows):
                wide = 0.017 if k % 2 else 0.011
                lo, hi = -0.005 if k == 0 else 2 * y1 * k / rows + 0.0008, 2 * y1 * (k + 1) / rows - 0.0008
                x = sorted((s * w, s * (w + wide)))
                dressed(p, *x, y0 + lo, y0 + hi, -0.022, 0.0035 - k * 0.0002, 0.0018)
        dressed(p, -w - 0.018, w + 0.018, y1, y1 + 0.017, -0.026, 0.005, 0.002, True)
    with p.at(yaw=a):
        dressed(p, -w - 0.019, w + 0.019, -0.09, 0.008, radius(low) - 0.026, radius(low) + 0.011, 0.002)  # the doorstep


def window(p: Part, a, low, high, w):
    y1 = (high - low) / 2
    with against(p, a, low, high):
        p.opening("+z", -w - 0.001, w + 0.001, -y1 - 0.001, y1 + 0.001, 0.02, back=(PAINT, DARK), reveal=(PAINT, DRESSED[1]))
        for s in (-1, 1):
            dressed(p, *sorted((s * w, s * (w + 0.007))), -y1, y1, -0.014, 0.003)
        dressed(p, -w - 0.012, w + 0.012, y1, y1 + 0.0105, -0.014, 0.005, bottom=True)
        dressed(p, -w - 0.012, w + 0.012, -y1 - 0.0095, -y1, -0.012, 0.008, bottom=True)


def cap(p: Part):
    """The cone of shingles in seven bold courses, each hanging over the one below, a lead tip, and the timber curb under it."""
    low = HEAD - 0.012
    p.d.cylinder(0.0, 0.0, R1 + 0.012, R1 + 0.012, HEAD - 0.03, HEAD + 0.02, PAINT, CURB, n=SIDES, caps=False)
    p.d.cylinder(0.0, 0.0, EAVE + 0.001, 0.0, low, APEX - 0.003, PAINT, UNDER, n=SIDES)
    for inner, outer, y in ((R1 - 0.005, R1 + 0.012, HEAD - 0.03), (R1 + 0.01, EAVE + 0.009, low)):  # their undersides
        for i in range(SIDES):
            a, b = i * math.tau / SIDES, (i + 1) * math.tau / SIDES
            p.d.facet([spot(a, y, inner), spot(b, y, inner), spot(b, y, outer), spot(a, y, outer)], (0.0, -1.0, 0.0), PAINT, shade(UNDER, 0.7))
    slope = math.hypot(EAVE, APEX - low)
    nr, ny = (APEX - low) / slope, EAVE / slope  # out of the slope

    def at(a, t, lift):
        flare = 0.007 * max(0.0, 1 - t / 0.3) ** 2  # the eaves kick out a little
        return spot(a, low + (APEX - low) * t + ny * lift, EAVE * (1 - t) + flare + nr * lift)

    courses, rng, top = 7, p.random, 0.93
    for c in range(courses):
        t0, t1 = top * c / courses, top * min(1.0, (c + 1.2) / courses)
        count = max(8, round(math.tau * EAVE * (1 - t0) / 0.034))
        turn = rng.uniform(0, 1)
        cuts = [(k + turn + rng.uniform(-0.14, 0.14)) * math.tau / count for k in range(count)]
        for k in range(count):
            a, b = cuts[k], cuts[(k + 1) % count] + (math.tau if k == count - 1 else 0.0)
            tone = shade(rng.choice(SHINGLES), rng.uniform(0.92, 1.08))
            foot, thick = t0 - rng.uniform(0.0, 0.022), rng.uniform(0.0065, 0.009)
            q = [at(a, foot, thick), at(b, foot, thick), at(b, t1, 0.0012), at(a, t1, 0.0012)]
            way = spot((a + b) / 2, ny / nr, 1.0)
            p.d.facet(q, way, PAINT, tone)
            p.d.facet([at(a, foot, 0.0), at(b, foot, 0.0), q[1], q[0]], spot((a + b) / 2, -1.0, 1.0), PAINT, shade(tone, 0.72))
            gap = 0.0035 / max(0.03, EAVE * (1 - t0))  # the dark joint to its neighbour, as a sliver of side
            p.d.facet([at(b - gap, foot, thick + 0.0006), at(b, foot, thick + 0.0006), at(b, t1, 0.0018), at(b - gap * 0.6, t1, 0.0018)], way, PAINT, shade(tone, 0.6))
    p.d.cylinder(0.0, 0.0, 0.0175, 0.0, APEX - 0.024, APEX + 0.022, PAINT, LEAD, n=10)


def housing(p: Part):
    """The gabled hood over the axle where it leaves the cap, and the axle."""
    w, back, front, eave, top = 0.033, 0.07, SAIL_Z - 0.032, HUB + 0.024, HUB + 0.056
    base = HEAD - 0.008

    def prism(outline, z0, z1, rgb):
        p.d.loft([[(x, y, z) for x, y in outline] for z in (z0, z1)], PAINT, rgb)

    prism([(-w, base), (w, base), (w, eave), (0.0, top), (-w, eave)], back, front - 0.006, shade(CURB, 0.8))
    for k in range(4):  # boards across its face
        a, b = -w + k * w / 2, -w + (k + 1) * w / 2
        high = [eave + (top - eave) * (1 - abs(x) / w) for x in (a, b)]
        prism([(a + 0.0008, base - 0.004), (b - 0.0008, base - 0.004), (b - 0.0008, high[1]), (a + 0.0008, high[0])], front - 0.008, front,
              shade(DOOR[k % 2], p.random.uniform(0.9, 1.05)))
    for s in (-1, 1):
        out, low = s * (w + 0.012), eave - 0.0115
        prism([(out, low + 0.001), (0.0, top + 0.001), (0.0, top + 0.0095), (out, low + 0.0095)], back - 0.03, front + 0.008, SHINGLES[1 if s > 0 else 0])
    p.d.tube((0.0, HUB, front - 0.01), (0.0, HUB, SAIL_Z), 0.0135, PAINT, STOCK, n=10)


def sail(p: Part, angle):
    """One lattice sail: a heavy stock, a wide frame of two rows of openings on its driving side and a narrow one on the other.
    Its timbers are far thicker than life and its bars few, so that it reads from the strategy camera."""
    c, s = math.cos(angle), math.sin(angle)
    rng = p.random

    def at(r, off, dz=0.0):
        return c * r + s * off, HUB + s * r - c * off, SAIL_Z + dz

    inner, wide, narrow, bars = 0.115, 0.082, 0.034, 6
    p.d.block(at(0.0, 0.0), at(REACH, 0.0), 0.02, 0.021, PAINT, STOCK, bevel=0.003, edge=shade(STOCK, 1.25), up=(0, 0, 1))
    for off in (-narrow, wide * 0.52, wide):
        thick = 0.0085 if off == wide * 0.52 else 0.0105
        p.d.bar(at(inner - 0.009, off, -0.003), at(REACH - 0.006, off, -0.003), 0.0105, PAINT, shade(rng.choice(SAILS), rng.uniform(0.95, 1.05)), h=thick)
    for k in range(bars + 1):
        r = inner + (REACH - 0.018 - inner) * k / bars
        p.d.bar(at(r, -narrow - 0.007, -0.0068), at(r, wide + 0.007, -0.0068), 0.0085, PAINT, shade(rng.choice(SAILS), rng.uniform(0.95, 1.05)), h=0.0095)


def windmill():
    """It stands alone, to the front right of the tile's middle, which leaves the resource the back-left corner."""
    p = Mill("mill", 0.14, 0.18, yaw=-0.3, seed=47)
    wall(p)
    doorway(p)
    for w in WINDOWS:
        window(p, *w)
    cap(p)
    housing(p)
    for k in range(4):
        sail(p, math.radians(44) + k * math.pi / 2)
    # The hub: a block that holds the crossed stocks.
    with p.at(y=HUB, z=SAIL_Z, roll=math.radians(44)):
        p.d.box(-0.021, 0.021, -0.021, 0.021, -0.0135, 0.0165, PAINT, shade(STOCK, 1.12), bevel=0.004, bottom=True)
        p.d.box(-0.009, 0.009, -0.009, 0.009, 0.016, 0.023, PAINT, LEAD, bevel=0.002)
    return [p]
