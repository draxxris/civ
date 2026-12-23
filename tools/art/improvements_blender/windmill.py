"""The windmill, after its concept in docs/resource-concepts/improvement_improvement_windmill/ (the top left cell): a stout
tapering tower of whitewashed stone under a conical shingle cap, with four great lattice sails crossed on its front. Sizes
are kit_works' (world units); angles go round the tower from its front (+Z) to its right."""
from __future__ import annotations

import math

from mathutils import Vector, noise

from .kit_town import _put_in_order as put_in_order
from .kit_works import PAINT, Part, shade, srgb


def paint(hex_colour):
    """An sRGB colour as the linear light the shader takes: this kit stores its colours unconverted."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb(hex_colour))


LIME = paint(0xF3EEE4)  # the whitewash
WORN_LIME = paint(0xDED7C6)
STONES = [paint(c) for c in (0xFCFAF4, 0xEAE4D7, 0xDFD7C8, 0xF8F4EA, 0xD2C9B9)]  # whitewashed too, its lime thinner on some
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
R0, R1 = 0.147, 0.117  # the tower's radius at the ground and at its head
HEAD = 0.495           # where the cap sits on it
EAVE, APEX = 0.165, 0.71  # the cap's radius at its eaves, and its tip's height
SIDES = 32
BED, COURSE = 0.004, 0.0235  # where the tower's first course of stones lies, and the height of one
HUB = 0.53             # the height of the sails' axle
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
        beside: dict[tuple, list] = {}
        for polygon in mesh.polygons:
            for key in polygon.edge_keys:
                beside.setdefault(key, []).append(polygon)
        for edge in mesh.edges:
            faces = beside[edge.key]
            edge.use_edge_sharp = len(faces) != 2 or faces[0].normal.angle(faces[1].normal) >= self.CREASE
        return ob


def radius(y):
    return R0 + (R1 - R0) * y / HEAD


def spot(a, y, r):
    return math.sin(a) * r, y, math.cos(a) * r


# The openings, each (angle, sill, head, half its width).
DOORWAY = (0.0, 0.0, 0.094, 0.026)
WINDOWS = [(-0.12, 0.225, 0.264, 0.0145), (1.3, 0.37, 0.409, 0.0135), (-1.75, 0.22, 0.259, 0.0135), (3.05, 0.3, 0.339, 0.0135)]


def wall(p: Part):
    """The whitewashed shaft, softly blotched, with stones showing through the lime here and there in drifts."""
    levels = [DEEP, -0.03, 0.05, 0.15, 0.27, 0.39, HEAD]
    around = [i * math.tau / SIDES for i in range(SIDES)]
    faces = p.m.loft([[spot(a, y, radius(y)) for a in around] for y in levels], PAINT, LIME)  # closed, as it is cut into
    p.m.smooth(faces)
    p.m.stain(faces, WORN_LIME, (0.08, 0.08, 0.08), 0.5)
    rng = p.random
    for c in range(-1, int(HEAD / COURSE) - 1):
        y0 = BED + c * COURSE
        count = 19
        shift = rng.uniform(0, 1)
        for k in range(count):
            a = (k + shift) * math.tau / count
            half = math.pi / count * rng.uniform(0.7, 0.93)
            low = y0 + rng.uniform(0.001, 0.004)
            high = y0 + COURSE - rng.uniform(0.0035, 0.006)
            here = noise.noise(Vector(spot(a, y0 * 1.3, 0.145)) / 0.055 + Vector((3.1, 0.0, 7.7)))
            if here + 0.1 * (y0 < 0.12) < 0.02 or blocked(a, half, low, high):
                continue
            stone(p, a, half, low, high)


def blocked(a, half, low, high):
    """Whether a stone would run into an opening or the stones round it."""
    for at, y0, y1, w in [DOORWAY, *WINDOWS]:
        apart = abs((a - at + math.pi) % math.tau - math.pi)
        if apart < half + (w + 0.022) / R1 and high > y0 - 0.016 and low < y1 + 0.022:
            return True
    return False


def stone(p: Part, a, half, low, high):
    """One stone of the wall: a face just proud of the lime, on worn edges. The baked occlusion looks out from 0.002 off the wall:
    any prouder and a stone would blot the wall round it."""
    rng, out, edge = p.random, p.random.uniform(0.001, 0.0014), 0.0026
    tone = rng.choice(STONES)
    skew = lambda: rng.uniform(-0.0014, 0.0014)
    foot, face = [], []
    for s, y in ((-1, low), (1, low), (1, high), (-1, high)):
        da, dy = skew() / R0, skew()
        foot.append(spot(a + s * half + da, y + dy, radius(y) - 0.0012))
        y += edge if y == low else -edge
        face.append(spot(a + s * (half - edge / R0) + da, y + dy, radius(y) + out))
    way = spot(a, 0.0, 1.0)
    p.d.facet(face, way, PAINT, tone)
    for i, up in enumerate((-1.0, 0.0, 1.0, 0.0)):
        j = (i + 1) % 4
        p.d.facet([foot[i], foot[j], face[j], face[i]], (way[0], up, way[2]), PAINT, shade(tone, 0.72 if i == 0 else 0.92))


def dressed(p: Part, x0, x1, y0, y1, z0, z1, bevel=0.0, bottom=False):
    p.d.box(x0, x1, y0, y1, z0, z1, PAINT, shade(p.random.choice(DRESSED), p.random.uniform(0.95, 1.05)), bevel=bevel, bottom=bottom)


def doorway(p: Part):
    """A plank door set deep in the wall between dressed stones, under a long lintel."""
    a, y0, y1, w = DOORWAY
    z = radius(y0)
    with p.at(yaw=a):
        p.opening("+z", -w - 0.001, w + 0.001, -0.013, y1 + 0.001, 0.022, back=(PAINT, DARK), reveal=(PAINT, DRESSED[1]), at=z - 0.004)
        for k in range(4):
            x = -w + k * w / 2
            p.d.box(x + 0.0006, x + w / 2 - 0.0006, -0.012, y1, z - 0.025, z - 0.016, PAINT, shade(DOOR[k % 2], p.random.uniform(0.92, 1.1)))
        p.d.box(w * 0.45, w * 0.7, 0.042, 0.047, z - 0.017, z - 0.013, PAINT, LEAD)
        rows = 5
        for s in (-1, 1):
            for k in range(rows):
                wide = 0.017 if k % 2 else 0.011
                lo, hi = -0.03 if k == 0 else y1 * k / rows + 0.0008, y1 * (k + 1) / rows - 0.0008
                x = sorted((s * w, s * (w + wide)))
                dressed(p, *x, lo, hi, z - 0.022, radius(hi) + 0.0035 - k * 0.0002, 0.0018)
        dressed(p, -w - 0.018, w + 0.018, y1, y1 + 0.017, z - 0.026, z + 0.003, 0.002, True)
        dressed(p, -w - 0.006, w + 0.006, -0.09, -0.012, z - 0.026, z + 0.012)  # the threshold


def window(p: Part, a, y0, y1, w):
    z = radius((y0 + y1) / 2)
    with p.at(yaw=a):
        p.opening("+z", -w - 0.001, w + 0.001, y0 - 0.001, y1 + 0.001, 0.02, back=(PAINT, DARK), reveal=(PAINT, DRESSED[1]), at=z)
        for s in (-1, 1):
            dressed(p, *sorted((s * w, s * (w + 0.007))), y0, y1, z - 0.014, z + 0.003)
        dressed(p, -w - 0.012, w + 0.012, y1, y1 + 0.0105, z - 0.014, z + 0.005, bottom=True)
        dressed(p, -w - 0.012, w + 0.012, y0 - 0.0095, y0, z - 0.012, z + 0.008, bottom=True)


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
    """It stands alone, a little to the front right of the tile's middle, which leaves the resource the back-left corner."""
    p = Mill("mill", 0.09, 0.09, yaw=-0.3, seed=47)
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
