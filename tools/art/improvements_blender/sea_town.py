"""The submerged town, after the approved concept in docs/resource-concepts/improvement_improvement_submerged_town (muse1, top
left), changed at the developer's wish: closed domes of different sizes that do not show what is in them, joined by thick tubes, and a
small dock of concrete slabs.

It is laid out as a thin ring, for a ship 1.17 long lies in the middle of its tile: the domes stand on the ring itself, in the
six ways toward the tile's corners, where the hexagon has the most room, so nothing stands nearer to the middle than 0.58 and only
foam reaches farther than REACH toward an edge, just short of the tile's nearest edge. For that the model stays unturned (scene extra
gridAligned). The largest ships are longer than the ring is wide: they lie over its tubes, which are low, and mostly between its
domes, which are few. The ring is open between the dock and the front dome, the way in. Angles go round the tile from its right (+X)
by its front (+Z).
"""
from __future__ import annotations

import math
from typing import NamedTuple

from mathutils import Vector

from .foam import FOAM_SOFT, circle, foam
from .kit_works import GLOW, KIND_STEPS, PAINT, P, Part, shade, tone

REACH = 0.86

WHITE, WHITE_WORN = tone(0xE9EAE6), tone(0xF6F4EE)
WET = tone(0x4E6A70)
TEAL = tone(0x84BDC4)
CONCRETE = [tone(c) for c in (0xB9BCBA, 0xC6C8C4, 0xAEB2B1)]
CONCRETE_SIDE, JOINT = tone(0x8E9494), tone(0x4C5356)
STEEL = tone(0x5C666B)


def lamp(hex_colour, k=1.0):
    """The vertex colour of a surface that shines by itself and shows about this colour."""
    return shade(tone(hex_colour), 0.4 * k)


LIGHT = lamp(0x7FF0FF, 2.2)
# The closed shell of a dome, from its foot to its crown: deep sea-green below, paler where it faces the sky.
SHELL = [tone(c) for c in (0x2F7C8C, 0x3F93A1, 0x5FAFB9, 0x8CCBCF, 0xB4E0E0)]
GLINT = tone(0xD6EEF0)


DOME_SCALE = 1.33  # every dome is built this many times the size its numbers below give, about the waterline under its middle


class Dome(NamedTuple):
    """A dome on the ring: the angle it stands at, its radius with its white foot before DOME_SCALE, and its panes round."""

    name: str
    angle: float
    radius: float
    panes: int

    @property
    def foot(self):
        """The radius of its white foot as built."""
        return self.radius * DOME_SCALE

    @property
    def farthest(self):
        """The farthest from the tile's middle it can stand and keep within REACH toward the nearest edge."""
        off = (self.angle + 30) % 60 - 30  # its angle from the way straight to that edge
        return (REACH - self.foot - 0.004) / math.cos(math.radians(off))


# Halfway between the six ways a ship turns to (every 60 degrees from the right).
DOMES = [Dome("front", 151, 0.128, 9), Dome("great", 210, 0.138, 11), Dome("small", 328, 0.114, 8), Dome("middle", 30, 0.134, 10)]
DOCK = 88
GLASS_IN = 0.016  # the glass springs this far inside the foot's edge
SPRING, RISE = 0.044, 1.16  # the height it springs from, and how much higher than wide it is
RINGS = (0.0, 0.38, 0.76, 1.12, 1.4)  # the heights of its rings, as angles
TUBE, TUBE_Y = 0.034, 0.02  # low in the water: the largest ships are longer than the ring is wide, and lie over it
TUBE_AT = min(dome.farthest for dome in DOMES)  # the ring's radius, the domes standing on it so each tube runs straight into them


def spot(angle, r, y=0.0):
    a = math.radians(angle)
    return Vector((math.cos(a) * r, y, math.sin(a) * r))


def fade(p, points, colours, out, kind=PAINT):
    """A face with a colour for each of its corners."""
    face = p.d.facet(points, out, kind, colours[0])
    places = [(p.xf @ P(*q), colour) for q, colour in zip(points, colours)]
    for loop in face.loops:
        colour = min(places, key=lambda c: (c[0] - loop.vert.co).length)[1]
        loop[p.d.colour] = (*colour, 1.0 - kind / KIND_STEPS)


def shell(dome, i, turn, k=1.0):
    """The point of a dome on the meridian i at the angle turn over the horizon, k times as far out."""
    a, r = i * math.tau / dome.panes, (dome.radius - GLASS_IN) * k
    return Vector((math.cos(a) * math.cos(turn) * r, SPRING + math.sin(turn) * r * RISE, math.sin(a) * math.cos(turn) * r))


# --- the domes -------------------------------------------------------------------------------------------------------

def frame(p, dome):
    """The white foot at the water with its band of light, the ribs, a bar between them and the crown."""
    r, n = dome.radius, dome.panes * 2
    glass = r - GLASS_IN
    p.d.revolve(0, 0, [(r, -0.05), (r - 0.002, 0.018), (r - 0.002, 0.028), (r - 0.009, 0.039), (glass - 0.008, SPRING + 0.002)], n,
                lambda i, k: (GLOW, LIGHT) if k == 1 and i % 4 else (PAINT, WHITE_WORN if k == 2 else WHITE), smooth=True)
    turns = (0.0, 0.36, 0.72, 1.08, 1.42)
    for i in range(dome.panes):
        a = i * math.tau / dome.panes
        across, wide = Vector((-math.sin(a), 0, math.cos(a))), 0.0068
        rows = []
        for t in turns:
            w = across * wide * (1 - 0.35 * t / 1.42)
            c, b = shell(dome, i, t, 1.035), shell(dome, i, t, 0.965)
            rows.append((c - w, c + w, b + w, b - w))
        for low, high in zip(rows, rows[1:]):
            out = low[0] + low[1] - low[2] - low[3]
            for k, way, colour in ((0, out, WHITE_WORN), (1, across, WHITE), (3, -across, WHITE)):
                j = (k + 1) % 4
                p.d.facet([low[k], low[j], high[j], high[k]], way, PAINT, colour)
        q, s = shell(dome, i, RINGS[2], 1.014), shell(dome, i + 1, RINGS[2], 1.014)
        up, out = Vector((0, 0.0036, 0)), q + s - Vector((0, 2 * SPRING, 0))
        p.d.facet([q - up, s - up, s + up, q + up], out, PAINT, WHITE)
    top = shell(dome, 0, math.pi / 2).y
    k = glass / 0.134
    p.d.revolve(0, 0, [(0.027 * k, top - 0.008), (0.034 * k, top + 0.001), (0.03 * k, top + 0.01), (0.014 * k, top + 0.017), (0.0, top + 0.021)], 8,
                lambda i, k: (GLOW, LIGHT) if k == 3 else (PAINT, WHITE if k < 2 else WHITE_WORN))


def panes(p, dome):
    """The closed shell between the ribs, with a few streaks of light on it."""
    middle = Vector((0, SPRING, 0))
    for i in range(dome.panes):
        for k, (a, b) in enumerate(zip(RINGS, RINGS[1:])):
            corners = [shell(dome, i, a), shell(dome, i + 1, a), shell(dome, i + 1, b), shell(dome, i, b)]
            tint = p.random.uniform(0.95, 1.05)
            fade(p, corners, [shade(SHELL[k], tint)] * 2 + [shade(SHELL[k + 1], tint)] * 2, sum(corners, Vector()) / 4 - middle)
        if i % 3 == 1:
            def on(u, t):
                """The point u across the pane at the angle t over the horizon."""
                return shell(dome, i, t, 1.012).lerp(shell(dome, i + 1, t, 1.012), u)

            p.d.facet([on(0.3, 0.42), on(0.46, 0.42), on(0.72, 0.72), on(0.56, 0.72)], on(0.5, 0.57) - middle, PAINT, GLINT)


def dome_town(dome):
    at = spot(dome.angle, TUBE_AT)
    p = Part("dome_" + dome.name, at.x, at.z, seed=int(dome.angle), scale=DOME_SCALE)
    panes(p, dome)
    frame(p, dome)
    return p.weather(vary=0.05, size=0.08, foot=0.018 * DOME_SCALE, grime=WET, dirt=0.3, fill=2.3)


# --- the tubes -------------------------------------------------------------------------------------------------------

def tube(p, start, end, closed_end=False):
    """A thick tube round the ring from one angle to another: bands of sea-green glass between broad white rings."""
    length = math.radians(end - start) * TUBE_AT
    count = max(2, round(length / 0.118))
    step = (end - start) / count
    path, radius, kinds = [], [], []
    for i in range(count):
        for share, r, colour in ((0.0, TUBE + 0.0035, WHITE), (0.32, TUBE + 0.0035, None), (0.38, TUBE, TEAL), (0.94, TUBE, None)):
            path.append(spot(start + (i + share) * step, TUBE_AT, TUBE_Y))
            radius.append(r)
            kinds.append(colour or WHITE_WORN)
    path.append(spot(end, TUBE_AT, TUBE_Y))
    radius.append(TUBE + 0.0035)
    p.d.sweep(path, lambda i: radius[i], PAINT, lambda i, k: kinds[i], n=10, caps=closed_end, smooth=True)


def collar(p, angle):
    """The broad white mouth where a tube goes into a dome or ends at the dock."""
    a, b = spot(angle - 1.3, TUBE_AT, TUBE_Y), spot(angle + 1.3, TUBE_AT, TUBE_Y)
    p.d.tube(a, b, TUBE + 0.0075, PAINT, WHITE_WORN, n=10)


def edge_angle(dome, side):
    """The angle at which the ring of tubes meets a dome's edge, before (-1) or after (1) it."""
    inside = dome.foot - 0.01 * DOME_SCALE  # the tube ends under the foot, short of the glass
    return dome.angle + side * math.degrees(2 * math.asin(inside / (2 * TUBE_AT)))


DOCK_HALF = math.degrees(math.asin(0.134 / TUBE_AT))  # half the dock's width, as an angle
front, great, small, middle = DOMES
LINKS = [(edge_angle(front, 1), edge_angle(great, -1)), (edge_angle(great, 1), edge_angle(small, -1)), (edge_angle(small, 1), edge_angle(middle, -1) + 360),
         (edge_angle(middle, 1), DOCK - DOCK_HALF)]


def tubes():
    p = Part("tubes", seed=11)
    for k, (a, b) in enumerate(LINKS):
        tube(p, a, b, closed_end=k == 3)
        for angle in (a + 1.0, b - 1.0):
            collar(p, angle)
    return p.weather(vary=0.06, size=0.08, foot=0.03, grime=WET, dirt=0.6, fill=2.3)


# --- the dock --------------------------------------------------------------------------------------------------------

def dock():
    """A landing of big concrete slabs on square piers at the end of the tube, a shorter one off its outer side, steel bollards and
    low lamps on its corners. In the part's frame +Z is outward and +X runs along the ring to the tube."""
    at = spot(DOCK, TUBE_AT)
    p = Part("dock", at.x, at.z, math.pi / 2 - math.radians(DOCK), seed=21)
    y, thick, gap = 0.046, 0.024, 0.0035
    half, inner, outer = 0.132, -0.078, 0.03

    def deck(x0, x1, z0, z1, across, deep):
        """Slabs with open joints on one darker bed."""
        p.d.box(x0 + 0.004, x1 - 0.004, y - thick - 0.008, y - 0.006, z0 + 0.004, z1 - 0.004, PAINT, JOINT)
        for i in range(across):
            for k in range(deep):
                a, b = (x0 + (x1 - x0) * t / across for t in (i, i + 1))
                c, d = (z0 + (z1 - z0) * t / deep for t in (k, k + 1))
                p.d.box(a + gap / 2, b - gap / 2, y - thick, y + p.random.uniform(0, 0.0012), c + gap / 2, d - gap / 2, PAINT, p.random.choice(CONCRETE))

    deck(-half, half, inner, outer, 4, 2)
    deck(-0.06, 0.05, outer, outer + 0.072, 2, 1)
    for x, z in ((-half + 0.02, inner + 0.02), (-half + 0.02, outer - 0.02), (half - 0.02, inner + 0.02), (half - 0.02, outer - 0.02), (-0.04, outer + 0.052), (0.03, outer + 0.052)):
        p.d.box(x - 0.013, x + 0.013, -0.06, y - thick, z - 0.013, z + 0.013, PAINT, CONCRETE_SIDE)
    for x, z in ((-half + 0.012, inner + 0.012), (-half + 0.012, outer - 0.012), (half - 0.012, outer - 0.012), (0.038, outer + 0.06)):
        p.d.box(x - 0.0065, x + 0.0065, y, y + 0.026, z - 0.0065, z + 0.0065, PAINT, WHITE)
        p.d.box(x - 0.0075, x + 0.0075, y + 0.026, y + 0.038, z - 0.0075, z + 0.0075, GLOW, LIGHT)
        p.d.box(x - 0.009, x + 0.009, y + 0.038, y + 0.043, z - 0.009, z + 0.009, PAINT, WHITE_WORN)
    for x, z in ((-0.048, outer + 0.06), (-0.04, inner + 0.012), (0.04, inner + 0.012)):
        p.d.cylinder(x, z, 0.007, 0.007, y, y + 0.014, PAINT, STEEL, n=6, top=(PAINT, STEEL))
        p.d.cylinder(x, z, 0.0105, 0.0095, y + 0.014, y + 0.02, PAINT, STEEL, n=6, top=(PAINT, STEEL))
    return p.weather(vary=0.1, size=0.05, foot=0.03, grime=WET, dirt=0.7, fill=2.2)


# --- the foam --------------------------------------------------------------------------------------------------------

def wash():
    p = Part("wash", seed=31)
    for k, dome in enumerate(DOMES):
        at = spot(dome.angle, TUBE_AT)
        ring = circle(at.x, at.z, dome.foot - 0.002, 28)
        foam(p, ring, gap=0.034, width=0.012, rgb=FOAM_SOFT, arcs=[(k * 0.13 + a, k * 0.13 + b) for a, b in ((0.05, 0.16), (0.3, 0.42), (0.55, 0.63), (0.76, 0.88))])
        s = 0.07 * k
        foam(p, ring, gap=0.0, width=0.026, rgb=FOAM_SOFT, arcs=[(s + a, s + b) for a, b in ((0.0, 0.2), (0.22, 0.43), (0.46, 0.64), (0.67, 0.83), (0.85, 0.99))])
    for a, b in LINKS:
        n = max(4, round((b - a) / 6))
        turns = [a + (b - a) * i / n for i in range(n + 1)]
        ring = [spot(t, TUBE_AT + TUBE * 0.72) for t in turns] + [spot(t, TUBE_AT - TUBE * 0.72) for t in reversed(turns)]
        foam(p, [(q.x, q.z) for q in ring], gap=0.0, width=0.024, rgb=FOAM_SOFT, arcs=((0.02, 0.2), (0.23, 0.46), (0.54, 0.72), (0.76, 0.97)))
    return p


def submerged_town():
    return [*(dome_town(dome) for dome in DOMES), tubes(), dock(), wash()]
