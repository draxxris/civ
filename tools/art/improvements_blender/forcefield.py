"""The Aquatic Forcefield, after the approved concept in docs/resource-concepts/improvement_improvement_sea_fort (muse5, top left):
three winged shields on three armoured floats round open water. From each float two curved arms sweep up and far outward, and
carry an arched beam three times as wide as the float; a field of blue light hangs from the beam down to the float.

Ships lie in the middle of the tile, up to 1.64 long and turned any way, so only the floats are low, and they stand no nearer
to the middle than 0.62; the wings between the floats hang over the water, where the longest ships pass beneath them. Nothing
but foam reaches farther than 0.86, just short of the tile's nearest edge.

A shield is built about the front of the tile (+Z) and turned to its place. Points on it are given by the angle a from its middle,
in degrees, and the height y (at): it bends round the tile and leans a little over its middle.

The improvement shader draws no see-through surface. The field is therefore made of cells of light with open gaps between them, wide
at the float and closed at the beam, so that the sea and the ships show through it, and its colour runs from the blue of the
sea below to a bright band under the beam.
"""
from __future__ import annotations

import math

from mathutils import Vector

from .foam import FOAM_SOFT, foam
from .kit_works import GLOW, PAINT, Part, mix, shade, tone
from .sea_town import fade, lamp

# The developer sized the fort down (sizes.json) but wants it to spread as wide as before: the floats and wings are laid
# this much farther from the tile's middle.
SPREAD = 0.085
MIDDLE = 0.72 + SPREAD  # how far a float's middle lies from the tile's

WHITE, WHITE_WORN, WHITE_SHADE = tone(0xDFE3E6), tone(0xF4F5F3), tone(0xB4BCC3)
GREY, GREY_LIGHT, SEAM = tone(0xC3CAD0), tone(0xD9DEE1), tone(0x5A646D)
DARK, DARK_EDGE = tone(0x3C454D), tone(0x5B6670)
WET = tone(0x2E444E)
LIGHT = lamp(0x2FD8D8, 1.2)
SOURCE = lamp(0x4FB4FF, 1.5)
# The field from its foot to the beam.
FIELD = [lamp(c, k) for c, k in ((0x1C5FB4, 0.9), (0x1F78D6, 1.1), (0x2F9CF0, 1.4), (0x6CCBFF, 1.9))]

TIP = 53.0  # the angle of the beam's tips: neighbours are 120 degrees apart
ARM_FOOT, ARM_HEAD = 9.0, 43.0
DECK = 0.088  # the top of the float


def beam_y(a):
    return 0.372 - 0.15 * (a / TIP) ** 2


def beam_r(a):
    """The beam's middle leans in over the water, and its tips spread outward."""
    return 0.672 + SPREAD + 0.16 * (a / TIP) ** 2


def foot_r(a):
    return 0.727 + SPREAD + 0.105 * (a / TIP) ** 2


def at(a, y):
    """A point on the shield's surface."""
    t = (y - DECK) / (beam_y(a) - DECK)
    r, turn = foot_r(a) + (beam_r(a) - foot_r(a)) * t, math.radians(a)
    return Vector((math.sin(turn) * r, y, math.cos(turn) * r))


def arm_y(a):
    """The arms rise steeply from the float and flatten out toward the beam, as a wing does."""
    t = max(0.0, min(1.0, (abs(a) - ARM_FOOT) / (ARM_HEAD - ARM_FOOT)))
    return DECK + (beam_y(ARM_HEAD) - 0.006 - DECK) * (1 - (1 - t) ** 1.9)


def normal(a, y):
    """The way the shield's surface faces, away from the middle of the tile."""
    e = 0.01
    across, up = at(a + e, y) - at(a - e, y), at(a, y + e) - at(a, y - e)
    return up.cross(across).normalized() * -1


def bar(p, path, section, caps=(True, True)):
    """A bar along a path of points on the shield's surface, each (angle, height). section(i) lists its corners after point i, in order
    round it, as (out of the surface, up across the bar, kind, colour), the side from a corner to the next having that corner's
    kind and colour. With (a, y, slant) the bar's end is cut at a slant: its upper side reaches farther by that much."""
    pts = [at(q[0], q[1]) for q in path]
    rings, count = [], len(path)
    for i, q in enumerate(path):
        axis = (pts[min(i + 1, count - 1)] - pts[max(i - 1, 0)]).normalized()
        out = normal(q[0], q[1])
        out = (out - axis * out.dot(axis)).normalized()
        up = axis.cross(out)
        if up.y < 0:
            up = -up
        slant = q[2] if len(q) > 2 else 0.0
        rings.append([(pts[i] + out * n + up * u + axis * slant * u, kind, rgb) for n, u, kind, rgb in section(i)])
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        centre = sum((c[0] for c in a + b), Vector()) / (2 * len(a))
        for k in range(len(a)):
            j = (k + 1) % len(a)
            quad = [a[k][0], a[j][0], b[j][0], b[k][0]]
            face = p.d.facet(quad, sum(quad, Vector()) / 4 - centre, a[k][1], a[k][2])
            if a[k][1] == PAINT:
                p.d.smooth([face])
    for wanted, ring, way in ((caps[0], rings[0], pts[0] - pts[1]), (caps[1], rings[-1], pts[-1] - pts[-2])):
        if wanted:
            p.d.facet([c[0] for c in ring], way, PAINT, WHITE_WORN)


def spread(a, b, count):
    return [a + (b - a) * i / count for i in range(count + 1)]


# --- the wings -------------------------------------------------------------------------------------------------------

def blade(k, sheath=False, lit=True):
    """The beam's section, k times its full size."""
    n, u = 0.0175 * k, 0.0245 * k
    if sheath:
        n, u = n + 0.0035, u + 0.0035
    return [(n, -u * 0.62, PAINT, WHITE), (n * 0.86, u * 0.55, PAINT, WHITE_WORN), (n * 0.3, u, PAINT, WHITE_WORN), (-n * 0.3, u, PAINT, WHITE_WORN),
            (-n * 0.86, u * 0.55, PAINT, WHITE), (-n, -u * 0.62, PAINT, WHITE_SHADE), (-n * 0.62, -u, *((GLOW, SOURCE) if lit else (PAINT, WHITE_SHADE))),
            (n * 0.62, -u, PAINT, WHITE_SHADE)]


def beam(p, start=-TIP, end=TIP, broken=False):
    """The arched beam: a blade with a keen upper edge, thickest in its middle, a line of light along its lower side and a
    sheath on each tip, cut at a slant."""
    def size(a):
        return 1.0 - 0.34 * abs(a / TIP) ** 1.5

    angles = spread(start, end, max(4, round((end - start) / 4.4)))
    bar(p, [(a, beam_y(a)) for a in angles], lambda i: blade(size(angles[i])), caps=(broken, broken))
    for side, tip in ((-1, start), (1, end)):
        if abs(tip) < TIP:
            continue
        sheath = spread(side * (TIP - 9), side * (TIP + 0.6), 3)
        bar(p, [(a, beam_y(a), (0.0, 0.0, 0.0, 0.75)[i]) for i, a in enumerate(sheath)], lambda i: blade(size(sheath[i]), sheath=True))


def arm(p, side, end=1.0):
    """A curved arm, a broad blade at the float that narrows toward the beam, with a long inlay of light on both its sides. end
    is the share of its length that stands."""
    steps = [end * i / 11 for i in range(12)]
    angles = [side * (ARM_FOOT + (ARM_HEAD + 1.0 - ARM_FOOT) * t ** 1.45) for t in steps]
    path = [(angles[0], DECK - 0.03)] + [(a, arm_y(a) - 0.004 * t) for a, t in zip(angles[1:], steps[1:])]

    def section(i):
        t = steps[i]
        u, n = 0.032 - 0.0165 * t, 0.0125 - 0.004 * t
        lit = 0.12 < t < 0.95
        inlay = (GLOW, mix(FIELD[0], FIELD[2], t)) if lit else (PAINT, WHITE)
        return [(n * 0.55, -u, PAINT, WHITE_SHADE if lit else WHITE), (n, -u * 0.35, *inlay), (n, u * 0.45, PAINT, WHITE_WORN), (n * 0.4, u, PAINT, WHITE_WORN),
                (-n * 0.4, u, PAINT, WHITE_WORN), (-n, u * 0.45, *inlay), (-n, -u * 0.35, PAINT, WHITE), (-n * 0.55, -u, PAINT, WHITE_SHADE)]

    bar(p, path, section, caps=(False, end < 1))
    foot = at(side * (ARM_FOOT + 0.2), DECK)
    p.d.tube(foot + Vector((0, 0.004, -0.024)), foot + Vector((0, 0.004, 0.026)), 0.021, PAINT, DARK_EDGE, n=10)


# --- the field -------------------------------------------------------------------------------------------------------

def field_light(share):
    """The colour of the field at a share of the way from its foot to the beam."""
    k = max(0.0, min(0.9999, share)) * (len(FIELD) - 1)
    return mix(FIELD[int(k)], FIELD[int(k) + 1], k % 1)


def low(a):
    return arm_y(a) if abs(a) > ARM_FOOT else DECK - 0.004


def two_sided(p, points, colours):
    """A thin cell of light, seen from both sides: the game draws no back faces."""
    out = sum(((b - a).cross(points[0] - a) for a, b in zip(points[1:], points[2:])), Vector())
    if out.length < 1e-9:
        return
    out.normalize()
    for way in (1, -1):
        fade(p, [q + out * way * 0.0012 for q in points], colours, out * way, kind=GLOW)


def honeycomb(p, across=6.2):
    """Cells of light that grow from the float to the beam, where they close to a whole pane."""
    size = math.radians(across) * 0.71 / math.sqrt(3)  # a cell's corner radius
    tall = size * 1.5
    for row in range(9):
        y = DECK + 0.026 + row * tall
        for col in range(-9, 10):
            a = (col + 0.5 * (row % 2)) * across
            if abs(a) > ARM_HEAD:
                continue
            bottom, top = low(a), beam_y(a)
            share = (y - bottom) / (top - bottom)
            if not -0.12 < share < 1.25:
                continue
            k = min(1.03, 0.66 + 0.45 * max(0.0, share))
            pts, colours = [], []
            for c in range(6):
                turn = math.radians(30 + 60 * c)
                x = max(-ARM_HEAD, min(ARM_HEAD, a + math.degrees(math.cos(turn) * size * k / 0.71)))
                h = max(low(x), min(beam_y(x), y + math.sin(turn) * size * k))
                pts.append(at(x, h))
                colours.append(field_light((h - low(x)) / max(0.02, beam_y(x) - low(x))))
            two_sided(p, pts, colours)


# --- the float -------------------------------------------------------------------------------------------------------

def octagon(x, z, cut, y, middle=MIDDLE):
    """The outline of a float's hull at one height: half its length and depth, and how far its corners are cut."""
    return [Vector((sx * a, y, middle + sz * b)) for sx, sz, a, b in
            ((-1, 1, x - cut * 1.25, z), (1, 1, x - cut * 1.25, z), (1, 1, x, z - cut), (1, -1, x, z - cut), (1, -1, x - cut * 1.25, z), (-1, -1, x - cut * 1.25, z),
             (-1, -1, x, z - cut), (-1, 1, x, z - cut))]


def float_hull(p):
    """An armoured float: a dark hull at the waterline, pale plates sloping up to a well of light, from which the field rises,
    and small lights on its shoulders and along its waterline."""
    rings = [octagon(0.198, 0.093, 0.05, -0.05), octagon(0.206, 0.099, 0.052, 0.016), octagon(0.203, 0.096, 0.051, 0.029), octagon(0.189, 0.082, 0.044, 0.032),
             octagon(0.187, 0.08, 0.043, 0.046), octagon(0.183, 0.076, 0.041, 0.051), octagon(0.137, 0.045, 0.024, DECK - 0.004), octagon(0.131, 0.041, 0.022, DECK),
             octagon(0.113, 0.029, 0.014, DECK), octagon(0.107, 0.025, 0.012, DECK - 0.024)]
    colours = [DARK, DARK_EDGE, DARK, GREY, WHITE_WORN, GREY_LIGHT, WHITE_WORN, WHITE]
    middle = Vector((0, 0.02, MIDDLE))
    for k, (low_ring, high) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            j = (i + 1) % 8
            quad = [low_ring[i], low_ring[j], high[j], high[i]]
            out = sum(quad, Vector()) / 4 - middle
            if k == 8:
                out = -out
            elif k in (2, 7):
                out = Vector((0, 1, 0))
            if k == 8:  # the wall of the well shines with the field's foot
                p.d.facet(quad, out, GLOW, FIELD[0])
                continue
            p.d.facet(quad, out, PAINT, shade(colours[k], (0.96, 1.0, 1.04)[(i + k) % 3] if k == 5 else 1.0))
    p.d.facet(rings[-1], (0, 1, 0), GLOW, FIELD[0])
    p.d.box(-0.098, 0.098, DECK - 0.026, DECK - 0.007, MIDDLE - 0.019, MIDDLE + 0.019, GLOW, FIELD[0])
    p.d.box(-0.088, 0.088, DECK - 0.008, DECK - 0.002, MIDDLE - 0.007, MIDDLE + 0.007, GLOW, SOURCE)

    def on(ring_a, ring_b, i, u, v, lift=0.0016):
        """A point on the hull's side i between two rings, u along it and v up it, a little off its surface."""
        a, b, c, d = rings[ring_a][i], rings[ring_a][(i + 1) % 8], rings[ring_b][(i + 1) % 8], rings[ring_b][i]
        way = (b - a).cross(d - a).normalized()
        if way.dot((a + b + c + d) / 4 - middle) < 0:
            way = -way
        return a.lerp(b, u).lerp(d.lerp(c, u), v) + way * lift, way

    def patch(ring_a, ring_b, i, corners, kind, rgb):
        spots = [on(ring_a, ring_b, i, u, v) for u, v in corners]
        p.d.facet([q[0] for q in spots], spots[0][1], kind, rgb)

    for i in (0, 4):
        for u in (0.3, 0.7):
            patch(5, 6, i, ((u - 0.008, 0.0), (u + 0.008, 0.0), (u + 0.008, 1.0), (u - 0.008, 1.0)), PAINT, SEAM)
        for u, lean in ((0.13, 0.05), (0.87, -0.05)):
            patch(0, 1, i, ((u - 0.075, 0.72), (u + 0.075, 0.72), (u + 0.075 + lean, 0.94), (u - 0.075 + lean, 0.94)), GLOW, LIGHT)
    for i in (1, 3, 5, 7):
        patch(5, 6, i, ((0.2, 0.2), (0.8, 0.2), (0.72, 0.55), (0.28, 0.55)), GLOW, LIGHT)
        patch(3, 4, i, ((0.25, 0.25), (0.75, 0.25), (0.75, 0.8), (0.25, 0.8)), GLOW, LIGHT)
    for i in (2, 6):  # a hatch on each end
        patch(5, 6, i, ((0.12, 0.2), (0.88, 0.2), (0.84, 0.75), (0.16, 0.75)), PAINT, SEAM)


# --- the model -------------------------------------------------------------------------------------------------------

SHIELDS = {"back": 180.0, "right": 60.0, "left": -60.0}  # how far each is turned from the front of the tile
BROKEN = "right"


def turned(p, name):
    return p.at(yaw=math.radians(SHIELDS[name]))


def floats():
    p = Part("floats", seed=5)
    for name in SHIELDS:
        with turned(p, name):
            float_hull(p)
    return p.weather(vary=0.06, size=0.09, foot=0.024, grime=WET, dirt=0.6, fill=2.1)


def wings(name):
    p = Part("wings_" + name, seed=7)
    with turned(p, name):
        beam(p)
        for side in (-1, 1):
            arm(p, side)
    return p.weather(vary=0.04, size=0.12, fill=2.1)


def broken_wings(name):
    """What is left of a shield's wings in disrepair: one arm with half the beam, a stump of the other, and the beam's fallen
    tip half sunk beside the float."""
    p = Part(f"wings_{name}_broken", seed=8)
    with turned(p, name):
        beam(p, end=4.0, broken=True)
        arm(p, -1)
        arm(p, 1, end=0.5)
        fallen = spread(19.0, 47.0, 6)
        bar(p, [(a, 0.034 - 0.05 * i / 6) for i, a in enumerate(fallen)], lambda i: blade(0.92 - 0.04 * i, lit=False))
    return p.weather(vary=0.08, size=0.08, foot=0.03, grime=WET, dirt=0.5, fill=2.1)


def field():
    p = Part("field", seed=9)
    for name in SHIELDS:
        with turned(p, name):
            honeycomb(p)
    return p


def wash():
    p = Part("wash", seed=31)
    for k, turn in enumerate(SHIELDS.values()):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        hull = octagon(0.205, 0.098, 0.052, 0.0)
        ring = []
        for a, b in zip(hull, hull[1:] + hull[:1]):  # evenly spaced corners, so that the foam runs evenly round
            n = max(2, round((b - a).length / 0.03))
            ring += [a.lerp(b, i / n) for i in range(n)]
        ring = [(q.x * c + q.z * s, q.z * c - q.x * s) for q in ring]
        shift = 0.07 * k
        foam(p, ring, gap=0.0, width=0.026, rgb=FOAM_SOFT, arcs=[(shift + a, shift + b) for a, b in ((0.0, 0.2), (0.22, 0.43), (0.46, 0.64), (0.67, 0.83), (0.85, 0.99))])
        foam(p, ring, gap=0.027, width=0.01, rgb=FOAM_SOFT, arcs=[(shift + a, shift + b) for a, b in ((0.05, 0.16), (0.3, 0.42), (0.55, 0.63), (0.76, 0.88))])
    return p


def sea_fort():
    return [floats(), *(wings(name) for name in SHIELDS), broken_wings(BROKEN), field(), wash()]


# In disrepair the field is gone, and one shield has lost half its beam.
RUIN = {"ruin": f"field,wings_{BROKEN}", "wreck": f"wings_{BROKEN}_broken"}
