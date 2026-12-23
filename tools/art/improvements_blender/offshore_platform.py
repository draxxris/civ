"""The offshore platform, after the approved concept in docs/resource-concepts/improvement_improvement_offshore_platform (muse2, top
right): white and orange decks on dark legs, with white quarters, a grey derrick, a yellow crane and orange containers, and two dark
truss bridges to small satellite platforms on yellow and orange legs, each with a flare; the left one carries a helipad.

It is laid out as an open U, for a ship 1.17 long lies in the middle of its tile, turned any way: the main platform is wide and shallow
and stands at the back rim (-Z), and the bridges run along the left and right rims, bending once on a trestle. Nothing stands nearer to
the middle than CLEAR or farther from it than REACH, just short of the tile's nearest edge. The longest ships reach in under the main
deck, between its legs. Angles go round the tile from its back (-Z), to its right (+X) by its front (+Z).
"""
from __future__ import annotations

import math

from mathutils import Vector

from .foam import FOAM_SOFT, circle, foam
from .kit_works import GLOW, METAL, PAINT, Part, mix, shade, tone

CLEAR, REACH = 0.58, 0.86

WHITE, WHITE_WORN = tone(0xE8E8E2), tone(0xF8F6F0)
PLATES = [tone(c) for c in (0xE2E3DE, 0xD9DBD8, 0xE9E9E4, 0xDEDFD9)]
ORANGE, ORANGE_WORN = tone(0xF07A2C), tone(0xF7A266)
BOXES = [tone(c) for c in (0xEE7630, 0xE26A28, 0xF2823C)]
YELLOW, YELLOW_WORN = tone(0xE8AE22), tone(0xF4CC66)
IRON, IRON_WORN = tone(0x4A4F56), tone(0x7A8088)
TRUSS, WALK = tone(0x4B5159), tone(0x858A90)
LATTICE, LATTICE_WORN = tone(0xA9AEB4), tone(0xC8CCD0)
DARK, PANE = tone(0x2B3036), tone(0x34485A)
PAD, RED = tone(0x656B72), tone(0xC4382C)
RUST, WET = tone(0x9A6240), tone(0x3E4A44)
FLAME = [shade(tone(c), 0.42 * k) for c, k in ((0xFF5A10, 1.5), (0xFF6E14, 1.7), (0xFF8A1C, 1.9), (0xFFB838, 2.0))]

LOW, STOREY, TOP = 0.215, 0.262, 0.334  # the underside of the main deck, its open storey's floor, and the deck on top
BRIDGE_Y, BRIDGE_H, BRIDGE_W = 0.262, 0.062, 0.076  # a bridge's foot, its height and its width
SATELLITE_Y = 0.258  # a satellite's deck
SATELLITE_AT, SATELLITE_OUT, SATELLITE_HALF = 124, 0.736, 0.1
BEND = (81, 0.778)  # where a bridge bends, over its trestle
LEGS = ((0.29, -0.632), (0.262, -0.765))  # the main legs, to either side
LEG_R = 0.036


def spot(angle, r, y=0.0):
    a = math.radians(angle)
    return Vector((math.sin(a) * r, y, -math.cos(a) * r))


# --- shapes ----------------------------------------------------------------------------------------------------------

def clip(poly, axis, limit, sign):
    """A convex outline of (x, z) points cut off where sign * its coordinate goes beyond sign * limit."""
    out = []
    for a, b in zip(poly[-1:] + poly[:-1], poly):
        ina, inb = (sign * q[axis] <= sign * limit for q in (a, b))
        if ina != inb:
            t = (limit - a[axis]) / (b[axis] - a[axis])
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        if inb:
            out.append(b)
    return out


def inset(poly, d):
    """A convex outline moved in by d on every side."""
    cx, cz = (sum(q[i] for q in poly) / len(poly) for i in (0, 1))
    lines = []
    for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]):
        e = math.hypot(bx - ax, bz - az)
        nx, nz = (bz - az) / e, (ax - bx) / e
        if nx * (cx - ax) + nz * (cz - az) < 0:
            nx, nz = -nx, -nz
        lines.append((nx, nz, nx * ax + nz * az + d))
    out = []
    for (a, b, c), (e, f, g) in zip(lines[-1:] + lines[:-1], lines):
        det = a * f - b * e
        out.append(((c * f - b * g) / det, (a * g - c * e) / det))
    return out


def wall(p, poly, y0, y1, rgb, lean=0.0, long=0.09):
    """The upright side of an outline from y0 to y1, its top drawn in by lean, in lengths of about long."""
    upper = inset(poly, lean) if lean else poly
    n = len(poly)
    cx, cz = (sum(q[i] for q in poly) / n for i in (0, 1))
    faces = []
    for i in range(n):
        j = (i + 1) % n
        cuts = max(1, round(math.dist(poly[i], poly[j]) / long))
        at = lambda ring, t: tuple(a + (b - a) * t for a, b in zip(ring[i], ring[j]))
        for k in range(cuts):
            (ax, az), (bx, bz), (ex, ez), (fx, fz) = at(poly, k / cuts), at(poly, (k + 1) / cuts), at(upper, (k + 1) / cuts), at(upper, k / cuts)
            along = Vector((bx - ax, 0, bz - az)).normalized()
            out = Vector((along.z, 0, -along.x))
            if out.x * (ax - cx) + out.z * (az - cz) < 0:
                out = -out
            faces.append(p.d.facet([(ax, y0, az), (bx, y0, bz), (ex, y1, ez), (fx, y1, fz)], tuple(out), PAINT, rgb))
    return faces


def plating(p, poly, y, size, colours):
    """A level deck filling an outline, of square plates in slightly different tones."""
    x0, x1, z0, z1 = (f(q[i] for q in poly) for i in (0, 1) for f in (min, max))
    nx, nz = max(1, round((x1 - x0) / size)), max(1, round((z1 - z0) / size))
    faces = []
    for i in range(nx):
        for k in range(nz):
            cell = poly
            for axis, limit, sign in ((0, x0 + (x1 - x0) * i / nx, -1), (0, x0 + (x1 - x0) * (i + 1) / nx, 1),
                                      (1, z0 + (z1 - z0) * k / nz, -1), (1, z0 + (z1 - z0) * (k + 1) / nz, 1)):
                cell = clip(cell, axis, limit, sign) if cell else cell
            if len(cell) > 2:
                face = p.d.facet([(x, y, z) for x, z in cell], (0, 1, 0), PAINT, shade(p.random.choice(colours), p.random.uniform(0.97, 1.03)))
                if face is not None:
                    faces.append(face)
    return faces


def underside(p, poly, y, rgb=DARK):
    p.d.facet([(x, y, z) for x, z in poly], (0, -1, 0), PAINT, rgb)


def strut(p, a, b, w, rgb):
    """A square bar between two thicker ones, without the end faces they hide."""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized() * (w / 2)
    up = side.cross(axis)
    ring = lambda c: [tuple(c + side * i + up * k) for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    p.d.loft([ring(a), ring(b)], PAINT, rgb, cap0=False, cap1=False)


def rail(p, points, y, h=0.026, step=0.1, rgb=ORANGE, thick=0.0052):
    """A hand rail on posts along (x, z) points."""
    for a, b in zip(points, points[1:]):
        p.d.bar((a[0], y + h, a[1]), (b[0], y + h, b[1]), thick, PAINT, rgb)
        n = max(1, round(math.dist(a, b) / step))
        for i in range(n + 1):
            x, z = (q + (s - q) * i / n for q, s in zip(a, b))
            strut(p, (x, y, z), (x, y + h, z), thick, rgb)


def leg(p, foot, head, r, rgb, worn, n=12, collar=True):
    """A round leg from under the water up to a deck, with a broad ring where the waves reach it."""
    (x0, z0), (x1, z1) = (foot.x, foot.z), (head.x, head.z)
    at = lambda y: Vector((x0 + (x1 - x0) * max(0.0, y) / head.y, y, z0 + (z1 - z0) * max(0.0, y) / head.y))
    p.d.sweep([at(y) for y in ((-0.1, 0.0, 0.03, 0.06, 0.12, head.y) if n > 8 else (-0.1, 0.0, 0.05, head.y))], r, PAINT, lambda i, k: shade(rgb, 1.06 if k % 5 == 0 else 1.0), n=n, caps=False, smooth=True)
    if collar:
        p.d.sweep([at(-0.02), at(0.022)], r * 1.28, PAINT, rgb, n=n, smooth=True)
        p.d.sweep([at(0.022), at(0.03)], lambda i: r * (1.28 - 0.2 * i), PAINT, worn, n=n, smooth=True)


def container(p, x, z, y, L, w, h, rgb, yaw=0.0):
    """A ribbed steel box on a deck, its ribs in the sheet's own texture, between corner posts."""
    with p.at(x, y, z, yaw):
        p.d.box(-L / 2, L / 2, 0, h, -w / 2, w / 2, METAL, rgb, top=(METAL, shade(rgb, 1.1)))
        e = 0.005
        for s in (-1, 1):
            for x in (-L / 2, L / 2 - e):
                p.d.box(x, x + e, 0, h, *sorted((s * (w / 2 + 0.001), s * (w / 2 - e))), PAINT, shade(rgb, 0.82))
            p.d.box(-L / 2, L / 2, h - 0.004, h + 0.0015, *sorted((s * (w / 2 + 0.001), s * (w / 2 - 0.004))), PAINT, mix(rgb, ORANGE_WORN, 0.6))


# --- the main platform -----------------------------------------------------------------------------------------------

# Its outline: wide at the front, cut back at its rear corners by the tile's edge.
HULL = [(-0.35, -0.588), (0.35, -0.588), (0.436, -0.655), (0.436, -0.7), (0.27, -0.81), (-0.27, -0.81), (-0.436, -0.7), (-0.436, -0.655)]


def main_legs():
    p = Part("legs", seed=5)
    for s in (-1, 1):
        front, back = (Vector((s * x, 0, z)) for x, z in LEGS)
        up = Vector((0, LOW + 0.006, 0))
        for foot in (front, back):
            leg(p, foot, foot + up, LEG_R if foot is front else LEG_R * 0.92, IRON, IRON_WORN)
        level = lambda q, y: q + Vector((0, y, 0))
        for a, b in ((level(front, 0.055), level(back, 0.19)), (level(back, 0.055), level(front, 0.19)), (level(front, 0.055), level(back, 0.055))):
            strut(p, a, b, 0.016, IRON)
        # knees to the deck, and none across the middle, where a long ship reaches in
        for foot in (front, back):
            p.d.bar(level(foot, 0.08), Vector((s * 0.135, LOW, foot.z)), 0.017, PAINT, IRON)
    return p.weather(vary=0.1, size=0.07, foot=0.05, grime=WET, dirt=0.6, fill=2.4)


def hull():
    """The two decks: a white hull over an orange band, a dark open storey with its columns, and the white deck on top."""
    p = Part("decks", seed=7)
    foot = inset(HULL, 0.012)
    underside(p, foot, LOW)
    band = wall(p, foot, LOW, LOW + 0.02, ORANGE, lean=-0.012)
    wall(p, HULL, LOW + 0.02, LOW + 0.024, ORANGE_WORN)
    white = wall(p, HULL, LOW + 0.024, STOREY + 0.012, WHITE)
    p.d.stain([*band, *white], RUST, (0.03, 0.14, 0.03), amount=0.3, level=0.2)
    lip = inset(HULL, 0.01)
    for a, b, c, d in zip(HULL, HULL[1:] + HULL[:1], lip, lip[1:] + lip[:1]):
        p.d.facet([(a[0], STOREY + 0.012, a[1]), (b[0], STOREY + 0.012, b[1]), (d[0], STOREY + 0.012, d[1]), (c[0], STOREY + 0.012, c[1])], (0, 1, 0), PAINT, WHITE_WORN)
    p.d.facet([(x, STOREY, z) for x, z in lip], (0, 1, 0), PAINT, tone(0xA6A9A8))
    # the storey between the decks: a dark core, white columns, orange machines
    core, under, upper = inset(HULL, 0.052), TOP - 0.026, inset(HULL, 0.016)
    wall(p, core, STOREY, under, shade(IRON, 0.9))
    for x in (-0.31, -0.155, 0.0, 0.155, 0.31):
        for z in (-0.609, -0.79):
            if abs(x) < 0.3 or z > -0.7:
                p.d.box(x - 0.009, x + 0.009, STOREY, under, z - 0.009, z + 0.009, PAINT, WHITE)
    for s in (-1, 1):
        p.d.box(*sorted((s * 0.418, s * 0.4)), STOREY, under, -0.688, -0.67, PAINT, WHITE)
    for x, w, h, rgb in ((-0.24, 0.07, 0.032, ORANGE), (-0.085, 0.05, 0.038, LATTICE), (0.07, 0.085, 0.03, ORANGE), (0.235, 0.05, 0.036, YELLOW)):
        p.d.slab(x - w / 2, x + w / 2, STOREY, STOREY + h, -0.638, -0.606, PAINT, rgb, bevel=0.004)
        p.d.slab(-x - w / 2, -x + w / 2, STOREY, STOREY + h, -0.792, -0.762, PAINT, rgb, bevel=0.004)
    # the deck on top
    underside(p, upper, under)
    wall(p, upper, under, TOP - 0.004, WHITE)
    wall(p, upper, TOP - 0.004, TOP, WHITE_WORN, lean=0.004)
    top = plating(p, inset(upper, 0.004), TOP, 0.068, PLATES)
    p.d.stain(top, RUST, (0.06, 0.06, 0.06), amount=0.16, level=0.15)
    line = inset(upper, 0.007)
    rail(p, [*line, line[0]], TOP, rgb=ORANGE)
    # an orange boat hung at the front
    with p.at(0.0, STOREY + 0.02, -0.592):
        ends = [(0.0, -0.05), (0.013, -0.042), (0.0165, -0.022), (0.0165, 0.022), (0.013, 0.042), (0.0, 0.05)]
        with p.at(yaw=math.pi / 2):
            p.d.revolve_z(0, 0, ends, 10, PAINT, lambda i, k: ORANGE)
        p.d.slab(-0.016, 0.016, 0.01, 0.022, -0.009, 0.009, PAINT, WHITE, bevel=0.004)
    return p.weather(vary=0.06, size=0.08, foot=0.0, fill=2.3)


def quarters(p):
    """The white block at the left: two broad storeys of windows and a wider bridge of glass on top."""
    x0, x1, z0, z1, h = -0.335, -0.165, -0.752, -0.625, 0.118
    p.m.box(x0, x1, TOP, TOP + h, z0, z1, PAINT, WHITE)
    glass = {"back": (PAINT, PANE), "reveal": (PAINT, tone(0x8C949A))}
    for k in range(3):
        y = TOP + 0.017 + k * 0.034
        for face, at, a, b, n in (("+z", z1, x0, x1, 5), ("-z", z0, x0, x1, 5), ("+x", x1, z0, z1, 4), ("-x", x0, z0, z1, 4)):
            for i in range(n):
                u = a + 0.008 + (b - a - 0.016) * (i + 0.5) / n
                p.opening(face, u - 0.0095, u + 0.0095, y, y + 0.018, 0.005, at=at, **glass)
    y, e = TOP + h, 0.01
    p.d.slab(x0 - e, x1 + e, y - 0.002, y + 0.009, z0 - e, z1 + e, PAINT, WHITE, bevel=0.003, edge=WHITE_WORN, long=0.06)
    p.d.box(x0 + 0.002, x1 - 0.002, y + 0.009, y + 0.03, z0 + 0.002, z1 - 0.002, PAINT, PANE)
    for i in range(7):
        x = x0 + (x1 - x0) * i / 6
        for z in (z0, z1):
            p.d.box(x - 0.003, x + 0.003, y + 0.009, y + 0.03, z - 0.003, z + 0.003, PAINT, WHITE)
    for i in range(1, 5):
        for x in (x0, x1):
            z = z0 + (z1 - z0) * i / 5
            p.d.box(x - 0.003, x + 0.003, y + 0.009, y + 0.03, z - 0.003, z + 0.003, PAINT, WHITE)
    p.d.slab(x0 - e, x1 + e, y + 0.03, y + 0.043, z0 - e, z1 + e, PAINT, WHITE, bevel=0.004, edge=WHITE_WORN, long=0.06)
    for x, z, w in ((-0.29, -0.71, 0.02), (-0.235, -0.67, 0.016)):
        p.d.slab(x - w, x + w, y + 0.043, y + 0.056, z - 0.014, z + 0.014, PAINT, LATTICE, bevel=0.003)
    p.d.tube((-0.19, y + 0.043, -0.735), (-0.19, y + 0.12, -0.735), 0.004, PAINT, LATTICE, n=5)


def tower(p, x, z, base, top, y0, y1, levels, thick, rgb):
    """A square lattice tower tapering from base to top half widths, crossed on all four sides."""
    corner = lambda t, k: Vector((x + ((-1, 1, 1, -1)[k % 4]) * (base + (top - base) * t), y0 + (y1 - y0) * t, z + ((-1, -1, 1, 1)[k % 4]) * (base + (top - base) * t)))
    for k in range(4):
        p.d.bar(corner(0, k), corner(1, k), thick, PAINT, rgb)
        for i in range(levels):
            t0, t1 = i / levels, (i + 1) / levels
            strut(p, corner(t1, k), corner(t1, k + 1), thick * 0.62, rgb)
            strut(p, corner(t0, k), corner(t1, k + 1), thick * 0.55, rgb)
            strut(p, corner(t0, k + 1), corner(t1, k), thick * 0.55, rgb)


def derrick(p):
    x, z = -0.02, -0.708
    p.d.box(x - 0.074, x + 0.074, TOP, TOP + 0.022, z - 0.07, z + 0.07, PAINT, IRON)
    p.d.box(x - 0.07, x + 0.07, TOP + 0.022, TOP + 0.09, z - 0.066, z + 0.066, METAL, LATTICE_WORN, top=(PAINT, LATTICE))
    p.d.slab(x - 0.074, x + 0.074, TOP + 0.086, TOP + 0.095, z - 0.07, z + 0.07, PAINT, WHITE, bevel=0.003, edge=WHITE_WORN)
    foot, mid, high = TOP + 0.095, TOP + 0.335, TOP + 0.52
    tower(p, x, z, 0.058, 0.037, foot, mid, 3, 0.0135, LATTICE)
    tower(p, x, z, 0.034, 0.022, mid + 0.04, high, 3, 0.012, LATTICE)
    p.d.tube((x, foot, z), (x, high, z), 0.008, PAINT, IRON, n=6)
    p.d.box(x - 0.047, x + 0.047, mid - 0.004, mid + 0.042, z - 0.047, z + 0.047, METAL, LATTICE_WORN, top=(PAINT, IRON_WORN), bottom=True)
    p.d.box(x - 0.028, x + 0.028, high - 0.004, high + 0.024, z - 0.028, z + 0.028, METAL, LATTICE_WORN, top=(PAINT, IRON_WORN), bottom=True)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.d.bar((x + sx * 0.017, high + 0.022, z + sz * 0.017), (x + sx * 0.007, high + 0.066, z + sz * 0.007), 0.008, PAINT, LATTICE)
    p.d.slab(x - 0.012, x + 0.012, high + 0.062, high + 0.074, z - 0.012, z + 0.012, PAINT, RED, bevel=0.002)


def crane(p):
    """The yellow crane at the right: a braced pedestal, a turning cab and a lattice jib held up by its stays."""
    x, z = 0.205, -0.7
    with p.at(x, TOP, z):
        for sx in (-1, 1):
            for sz in (-1, 1):
                p.d.bar((sx * 0.036, 0, sz * 0.036), (sx * 0.016, 0.075, sz * 0.016), 0.012, PAINT, YELLOW)
        p.d.revolve(0, 0, [(0.02, 0.0), (0.02, 0.07), (0.034, 0.082), (0.034, 0.094), (0.0, 0.094)], 12, lambda i, k: (PAINT, YELLOW_WORN if k == 3 else YELLOW), smooth=True)
    with p.at(x, TOP + 0.094, z, 0.5):
        p.d.slab(-0.044, 0.026, 0.0, 0.05, -0.027, 0.027, PAINT, YELLOW, bevel=0.005, edge=YELLOW_WORN)
        p.d.slab(0.004, 0.031, 0.014, 0.043, 0.012, 0.031, PAINT, PANE, bevel=0.003, edge=YELLOW)
        head = Vector((-0.028, 0.125, 0))
        for sz in (-1, 1):
            p.d.bar((-0.042, 0.048, sz * 0.02), head + Vector((0, 0, sz * 0.006)), 0.009, PAINT, YELLOW)
            p.d.bar((0.0, 0.048, sz * 0.02), head + Vector((0, 0, sz * 0.006)), 0.009, PAINT, YELLOW)
        foot, tip = Vector((0.026, 0.03, 0)), Vector((0.185, 0.2, 0))
        run = tip - foot
        up = Vector((-run.y, run.x, 0)).normalized() * 0.017
        chord = lambda t, k: foot + run * t + (up if k == 0 else Vector((0, 0, (k * 2 - 3) * 0.013)) - up * 0.4) * (1 - 0.62 * t)
        for k in range(3):
            p.d.bar(chord(0, k), chord(1, k), 0.0085, PAINT, YELLOW)
            for i in range(4):
                strut(p, chord(i / 4, k), chord((i + 1) / 4, (k + 1) % 3), 0.0052, YELLOW)
        p.d.slab(tip.x - 0.012, tip.x + 0.012, tip.y - 0.01, tip.y + 0.01, -0.009, 0.009, PAINT, YELLOW_WORN, bevel=0.003)
        p.d.bar(head, tip, 0.0042, PAINT, IRON)
        p.d.bar(tip, tip - Vector((0, 0.075, 0)), 0.0036, PAINT, IRON)
        p.d.slab(tip.x - 0.007, tip.x + 0.007, tip.y - 0.095, tip.y - 0.073, -0.006, 0.006, PAINT, YELLOW, bevel=0.002)


def topside():
    p = Part("topside", seed=9)
    quarters(p)
    derrick(p)
    crane(p)
    y = TOP
    container(p, -0.104, -0.632, y, 0.05, 0.05, 0.05, BOXES[0])
    container(p, 0.095, -0.63, y, 0.088, 0.044, 0.05, BOXES[2])
    container(p, -0.05, -0.79, y, 0.13, 0.03, 0.05, BOXES[1])
    container(p, 0.115, -0.775, y, 0.085, 0.04, 0.046, BOXES[0])
    container(p, 0.33, -0.69, y, 0.09, 0.042, 0.048, BOXES[1], yaw=math.pi / 2)
    for x, z, w in ((0.275, -0.634, 0.026), (0.165, -0.632, 0.016)):
        p.d.slab(x - w, x + w, y, y + 0.03, z - 0.018, z + 0.018, PAINT, LATTICE, bevel=0.004)
    p.d.revolve(-0.375, -0.68, [(0.018, y), (0.018, y + 0.05), (0.012, y + 0.058), (0.0, y + 0.06)], 10, lambda i, k: (PAINT, ORANGE if k == 0 else ORANGE_WORN), smooth=True)
    return p.weather(vary=0.07, size=0.07, foot=0.0, fill=2.3)


# --- the bridges -----------------------------------------------------------------------------------------------------

def truss(p, a, b, side_a, side_b, y, h, cuts):
    """A bridge between two points: a walk between two trusses, whose heads are tied across. side_a and side_b go from its middle line
    to its right-hand truss at either end, so that two bridges can meet in a mitre."""
    up, drop = Vector((0, h, 0)), Vector((0, 0.008, 0))
    a, b = Vector((a.x, y, a.z)), Vector((b.x, y, b.z))
    at = lambda i, s: a.lerp(b, i / cuts) + side_a.lerp(side_b, i / cuts) * s
    for i in range(cuts):  # the walk, in plates
        plate = [at(i, -0.86), at(i + 1, -0.86), at(i + 1, 0.86), at(i, 0.86)]
        p.d.facet(plate, (0, 1, 0), PAINT, shade(WALK, p.random.uniform(0.92, 1.06)))
        p.d.facet([q - drop for q in plate], (0, -1, 0), PAINT, DARK)
    for s in (-1, 1):
        p.d.bar(at(0, s), at(cuts, s), 0.0145, PAINT, TRUSS, h=0.018)
        p.d.bar(at(0, s) + up, at(cuts, s) + up, 0.0145, PAINT, TRUSS)
        for i in range(cuts + 1):
            if i in (0, cuts):  # the end posts close the corner where two bridges meet
                p.d.bar(at(i, s) - Vector((0, 0.009, 0)), at(i, s) + up * 1.13, 0.0155, PAINT, TRUSS)
            else:
                strut(p, at(i, s), at(i, s) + up, 0.0105, TRUSS)
            if i < cuts:
                low, high = (i, i + 1) if i % 2 else (i + 1, i)
                strut(p, at(low, s), at(high, s) + up, 0.0095, TRUSS)
    for i in range(0, cuts + 1, 2):
        strut(p, at(i, -1) + up, at(i, 1) + up, 0.009, TRUSS)


def bridge(s):
    """The bridge on the right (s = 1) or left (-1) rim, and the trestle at its bend."""
    p = Part("bridge_right" if s > 0 else "bridge_left", seed=13 + s)
    start = Vector((s * 0.385, 0, -0.655))
    bend = spot(s * BEND[0], BEND[1])
    middle = spot(s * SATELLITE_AT, SATELLITE_OUT)
    end = middle + (bend - middle).normalized() * (SATELLITE_HALF * 0.96)
    ways = [(q - r).normalized() for q, r in ((bend, start), (end, bend))]
    first, last = (Vector((-w.z, 0, w.x)) * (BRIDGE_W / 2) for w in ways)
    mitre = (first + last) / (1 + ways[0].dot(ways[1]))
    truss(p, start, bend, first, mitre, BRIDGE_Y, BRIDGE_H, 6)
    truss(p, bend, end, mitre, last, BRIDGE_Y, BRIDGE_H, 5)
    head = Vector((0, BRIDGE_Y - 0.008, 0))
    out = spot(s * BEND[0], 1.0)
    run = Vector((-out.z, 0, out.x))
    p.d.slab(bend.x - 0.036, bend.x + 0.036, BRIDGE_Y - 0.012, BRIDGE_Y + 0.002, bend.z - 0.034, bend.z + 0.034, PAINT, TRUSS, bevel=0.003, edge=IRON_WORN)
    feet = [bend + run * (0.055 * k) + out * 0.012 for k in (-1, 1)]
    heads = [bend + run * (0.022 * k) + head for k in (-1, 1)]
    for foot, top in zip(feet, heads):
        leg(p, foot, top, 0.015, IRON, IRON_WORN, n=8)
    on = lambda k, t: feet[k].lerp(heads[k], t)
    for a, b in ((on(0, 0.24), on(1, 0.62)), (on(1, 0.24), on(0, 0.62)), (on(0, 0.62), on(1, 0.62))):
        strut(p, a, b, 0.0105, IRON)
    return p.weather(vary=0.08, size=0.08, foot=0.04, grime=WET, dirt=0.6, fill=2.4)


# --- the satellites --------------------------------------------------------------------------------------------------

def flare(p, foot, tip):
    """A small boom of lattice with a flame at its tip."""
    foot, tip = Vector(foot), Vector(tip)
    run = tip - foot
    across = Vector((-run.z, 0, run.x)).normalized() * 0.012
    for e in (-across, across):
        p.d.bar(foot + e, tip + e * 0.3, 0.0075, PAINT, LATTICE)
        p.d.bar(foot + e + Vector((0, 0.026, 0)), tip + e * 0.3, 0.0068, PAINT, LATTICE)
    for i in range(4):
        a, b = foot.lerp(tip, i / 4), foot.lerp(tip, (i + 1) / 4)
        k = 1 if i % 2 else -1
        p.d.bar(a + across * k * (1 - 0.7 * i / 4), b - across * k * (0.8 - 0.7 * i / 4), 0.005, PAINT, LATTICE)
        p.d.bar(a, a + Vector((0, 0.026 * (1 - i / 4), 0)), 0.005, PAINT, LATTICE)
    p.d.revolve(tip.x, tip.z, [(0.006, tip.y - 0.008), (0.0115, tip.y + 0.012), (0.0085, tip.y + 0.014)], 8, lambda i, k: (PAINT, IRON), smooth=True)
    y = tip.y + 0.01
    rings = [(0.007, 0.0, 0.0), (0.0165, 0.018, 0.0), (0.0145, 0.036, 0.003), (0.0085, 0.058, 0.007), (0.0, 0.082, 0.009)]
    p.d.sweep([(tip.x + dx, y + dy, tip.z) for _, dy, dx in rings], lambda i: max(0.0012, rings[i][0]), GLOW, lambda i, k: FLAME[3 - i], n=7, smooth=True)


def satellite(s):
    """A small white deck over an orange band on four braced legs: yellow ones under the helipad on the left (s = -1), orange ones
    under the valves on the right. In the part's frame +Z is outward and +X to the right of one looking out."""
    at = spot(s * SATELLITE_AT, SATELLITE_OUT)
    p = Part("satellite_right" if s > 0 else "satellite_left", at.x, at.z, yaw=math.atan2(at.x, at.z), seed=21 + s)
    paint, worn = (ORANGE, ORANGE_WORN) if s > 0 else (YELLOW, YELLOW_WORN)
    y, half = SATELLITE_Y, SATELLITE_HALF
    square = [(-half, -half), (half, -half), (half, half), (-half, half)]
    corner = lambda k, t: Vector(((-1, 1, 1, -1)[k % 4] * (0.084 - 0.01 * t), (y - 0.055) * t, (-1, -1, 1, 1)[k % 4] * (0.084 - 0.01 * t)))
    for k in range(4):
        leg(p, corner(k, 0), corner(k, 1), 0.0165, paint, worn, n=8)
        for a, b in ((corner(k, 0.2), corner(k + 1, 0.92)), (corner(k + 1, 0.2), corner(k, 0.92)), (corner(k, 0.2), corner(k + 1, 0.2))):
            strut(p, a, b, 0.0115, paint)
    small = inset(square, 0.008)
    underside(p, small, y - 0.06)
    sides = wall(p, small, y - 0.06, y - 0.042, ORANGE, lean=-0.008)
    sides += wall(p, square, y - 0.042, y - 0.004, WHITE)
    p.d.stain(sides, RUST, (0.03, 0.12, 0.03), amount=0.3, level=0.2)
    wall(p, square, y - 0.004, y, WHITE_WORN, lean=0.004)
    p.d.stain(plating(p, inset(square, 0.004), y, 0.066, PLATES), RUST, (0.05, 0.05, 0.05), amount=0.16, level=0.15)
    e = half - 0.007
    # the bridge comes in over the inner corner on the side of the main platform: it is left open
    edge = [(-s * e, e), (s * e, e), (s * e, -e), (s * 0.02, -e)]
    rail(p, edge, y, rgb=ORANGE)
    # the boom starts at the front corner, away from the bridge, and climbs along the rim
    flare(p, (s * 0.07, y + 0.004, 0.06), (s * 0.128, y + 0.095, 0.05))
    if s < 0:
        r = 0.082
        px, pz, py = 0.0, -0.006, y + 0.034
        p.d.revolve(px, pz, [(0.03, y), (0.03, py - 0.018), (r, py - 0.012), (r, py - 0.002), (r - 0.003, py)], 24, lambda i, k: (PAINT, IRON_WORN if k == 4 else WHITE if k == 2 else IRON), smooth=True)
        disc = p.d.revolve(px, pz, [(r - 0.003, py), (r * 0.8, py), (r * 0.69, py), (0.0, py)], 24, lambda i, k: (PAINT, WHITE if k == 1 else PAD))
        p.d.stain(disc, tone(0x7C8288), (0.04, 0.04, 0.04), amount=0.4, level=0.05)
        for a, b, c, d in ((-0.03, -0.017, -0.034, 0.034), (0.017, 0.03, -0.034, 0.034), (-0.017, 0.017, -0.0065, 0.0065)):
            p.d.box(px + a, px + b, py + 0.0004, py + 0.002, pz + c, pz + d, PAINT, WHITE_WORN)
    else:
        for x, z in ((0.0, 0.06), (0.042, 0.06), (0.021, 0.022)):  # red valve trees
            p.d.revolve(x, z, [(0.013, y), (0.013, y + 0.01), (0.007, y + 0.013), (0.007, y + 0.045), (0.0, y + 0.047)], 8, lambda i, k: (PAINT, RED), smooth=True)
            p.d.slab(x - 0.017, x + 0.017, y + 0.024, y + 0.034, z - 0.006, z + 0.006, PAINT, RED, bevel=0.002)
        p.d.slab(0.036, 0.08, y, y + 0.038, -0.075, -0.035, PAINT, LATTICE, bevel=0.004)
    return p.weather(vary=0.07, size=0.07, foot=0.045, grime=WET, dirt=0.6, fill=2.3)


# --- the foam --------------------------------------------------------------------------------------------------------

def wash():
    p = Part("wash", seed=31)
    feet = [(s * x, z, LEG_R * 1.28) for s in (-1, 1) for x, z in LEGS]
    for s in (-1, 1):
        at = spot(s * SATELLITE_AT, SATELLITE_OUT)
        out = at.normalized()
        across = Vector((out.z, 0, -out.x))
        feet += [((q := at + across * (a * 0.084) + out * (b * 0.084)).x, q.z, 0.021) for a in (-1, 1) for b in (-1, 1)]
        bend, away = spot(s * BEND[0], BEND[1]), spot(s * BEND[0], 1.0)
        along = Vector((-away.z, 0, away.x))
        feet += [((q := bend + along * (0.055 * k) + away * 0.012).x, q.z, 0.019) for k in (-1, 1)]
    for i, (x, z, r) in enumerate(feet):
        ring, t = circle(x, z, r - 0.002, 24 if r > 0.03 else 12), i * 0.17
        foam(p, ring, gap=0.0, width=0.02 if r > 0.03 else 0.018, rgb=FOAM_SOFT, arcs=[(t + a, t + b) for a, b in ((0.0, 0.3), (0.34, 0.62), (0.67, 0.96))])
        if r > LEG_R and z > -0.7:
            foam(p, ring, gap=0.026, width=0.01, rgb=FOAM_SOFT, arcs=[(t + a, t + b) for a, b in ((0.1, 0.34), (0.55, 0.8))])
    return p


def offshore_platform():
    return [main_legs(), hull(), topside(), bridge(-1), bridge(1), satellite(-1), satellite(1), wash()]
