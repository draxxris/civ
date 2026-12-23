"""The submerged town, after the approved concept in docs/resource-concepts/improvement_improvement_submerged_town (muse1, top
left): glass domes of different sizes with lit houses in them, joined by thick tubes, and a small lit dock.

It is laid out as a thin ring, for a ship 1.17 long lies in the middle of its tile, turned any way: nothing stands nearer to the
middle than 0.58, and only foam reaches farther than REACH, just short of the tile's nearest edge. The largest ships are longer than
the ring is wide: they lie over its tubes, which are low, and mostly between its domes, which are few. The ring is open between the
dock and the front dome, the way in. Angles go round the tile from its right (+X) by its front (+Z).

The game draws no see-through surfaces here, so each dome's glass is drawn on its inner side only: the panes near the camera are not
there and show the houses, and the far ones stand behind them, lit from the floor. Streaks on the outside say that there is glass.
"""
from __future__ import annotations

import math
from typing import NamedTuple

from mathutils import Vector

from .foam import FOAM_SOFT, circle, foam
from .kit_works import GLOW, PAINT, WOOD, P, Part, shade, tone

REACH = 0.86

WHITE, WHITE_WORN = tone(0xE9EAE6), tone(0xF6F4EE)
WET = tone(0x4E6A70)
TEAL = tone(0x84BDC4)
PLANKS = [tone(c) for c in (0xF0E0C4, 0xE6D2B0, 0xF6EAD4)]
SEAM = tone(0x7C684E)
POST, POST_WORN = tone(0xC9A57C), tone(0xE2C6A0)


def lamp(hex_colour, k=1.0):
    """The vertex colour of a surface that shines by itself and shows about this colour."""
    return shade(tone(hex_colour), 0.4 * k)


WALLS = [lamp(c, 0.78) for c in (0xF2DDB4, 0xEBCB98, 0xF4E6CC)]
ROOFS = [lamp(c, 0.95) for c in (0xDD7748, 0xD0663C, 0xE38F58)]
WINDOW = lamp(0xFFE27A, 2.4)
FLAME = lamp(0xFFC266, 1.7)
FLOOR, FLOOR_EDGE = lamp(0xFFD58A, 1.3), lamp(0xF3BC6C, 1.15)
# The far panes, from the floor to the crown: warm light below, sea-green glass above.
PANES = [lamp(0xFFC470, 1.05), lamp(0xEFC988, 0.95), lamp(0xB4CDB4, 0.85), lamp(0x86BCBC, 0.8), lamp(0x86BCBC, 0.85)]
RIB_INSIDE = lamp(0xD9D6C2, 0.75)
GLINT = tone(0xD6EEF0)


class Dome(NamedTuple):
    """A dome on the ring: the angle it stands at, its radius with its white foot, and its panes round."""

    name: str
    angle: float
    radius: float
    panes: int

    @property
    def out(self):
        """How far its middle lies from the tile's."""
        return REACH - self.radius - 0.004


# Halfway between the six ways a ship turns to (every 60 degrees from the right), as far as the turn of the whole model allows.
DOMES = [Dome("front", 151, 0.128, 9), Dome("great", 210, 0.138, 11), Dome("small", 328, 0.114, 8), Dome("middle", 30, 0.134, 10)]
DOCK = 88
GLASS_IN = 0.016  # the glass springs this far inside the foot's edge
SPRING, RISE = 0.044, 1.16  # the height it springs from, and how much higher than wide it is
RINGS = (0.0, 0.38, 0.76, 1.12, 1.4)  # the heights of its rings, as angles
TUBE, TUBE_Y, TUBE_AT = 0.034, 0.02, 0.735  # low in the water: the largest ships are longer than the ring is wide, and lie over it


def spot(angle, r, y=0.0):
    a = math.radians(angle)
    return Vector((math.cos(a) * r, y, math.sin(a) * r))


def fade(p, points, colours, out, kind=GLOW):
    """A face with a colour for each of its corners."""
    face = p.d.facet(points, out, kind, colours[0])
    places = [(p.xf @ P(*q), colour) for q, colour in zip(points, colours)]
    for loop in face.loops:
        colour = min(places, key=lambda c: (c[0] - loop.vert.co).length)[1]
        loop[p.d.colour] = (*colour, 1.0 - kind / 8)


def shell(dome, i, turn, k=1.0):
    """The point of a dome on the meridian i at the angle turn over the horizon, k times as far out."""
    a, r = i * math.tau / dome.panes, (dome.radius - GLASS_IN) * k
    return Vector((math.cos(a) * math.cos(turn) * r, SPRING + math.sin(turn) * r * RISE, math.sin(a) * math.cos(turn) * r))


# --- the domes -------------------------------------------------------------------------------------------------------

def frame(p, dome):
    """The white foot at the water, the ribs, a thin bar between them and the crown."""
    r, n = dome.radius, dome.panes * 2
    glass = r - GLASS_IN
    p.d.revolve(0, 0, [(r, -0.05), (r - 0.003, 0.03), (r - 0.009, 0.039), (glass - 0.008, SPRING + 0.002), (glass - 0.008, 0.02)], n,
                lambda i, k: (GLOW, PANES[0]) if k == 3 else (PAINT, (WHITE, WHITE_WORN, WHITE)[k]), smooth=True)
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
            for k, (way, kind, colour) in enumerate(((out, PAINT, WHITE_WORN), (across, PAINT, WHITE), (-out, GLOW, RIB_INSIDE), (-across, PAINT, WHITE))):
                j = (k + 1) % 4
                p.d.facet([low[k], low[j], high[j], high[k]], way, kind, colour)
        q, s = shell(dome, i, RINGS[2], 1.012), shell(dome, i + 1, RINGS[2], 1.012)
        up, out = Vector((0, 0.0036, 0)), q + s - Vector((0, 2 * SPRING, 0))
        p.d.facet([q - up, s - up, s + up, q + up], out, PAINT, WHITE)
        p.d.facet([q - up, s - up, s + up, q + up], -out, GLOW, RIB_INSIDE)
    top = shell(dome, 0, math.pi / 2).y
    k = glass / 0.134
    p.d.revolve(0, 0, [(0.027 * k, top - 0.008), (0.034 * k, top + 0.001), (0.03 * k, top + 0.01), (0.014 * k, top + 0.017), (0.0, top + 0.018)], 8,
                lambda i, k: (PAINT, WHITE if k < 2 else WHITE_WORN))


def panes(p, dome):
    """The glass: its far side, lit from below, and a few streaks of light on its near side."""
    middle = Vector((0, SPRING, 0))
    for i in range(dome.panes):
        for k, (a, b) in enumerate(zip(RINGS, RINGS[1:])):
            corners = [shell(dome, i, a), shell(dome, i + 1, a), shell(dome, i + 1, b), shell(dome, i, b)]
            tint = p.random.uniform(0.94, 1.06)
            fade(p, corners, [shade(PANES[k], tint)] * 2 + [shade(PANES[k + 1], tint)] * 2, middle - corners[0])

        def on(u, v, k=1.006):
            """The point u across the pane and v of the way from its foot to its crown."""
            t = v * RINGS[-1]
            return shell(dome, i, t, k).lerp(shell(dome, i + 1, t, k), u)

        # Sea-green round the crown and down one edge of every pane: the glass seen edge on.
        teal = TEAL if i % 2 else shade(TEAL, 0.93)
        p.d.facet([on(0.02, 0.72), on(0.98, 0.72), on(0.98, 0.99), on(0.02, 0.99)], on(0.5, 0.9) - middle, PAINT, teal)
        p.d.facet([on(0.03, 0.26), on(0.32, 0.72), on(0.03, 0.72)], on(0.1, 0.5) - middle, PAINT, teal)
        if i % 3 == 1:
            p.d.facet([on(0.42, 0.22), on(0.54, 0.22), on(0.80, 0.66), on(0.68, 0.66)], on(0.6, 0.45) - middle, PAINT, GLINT)


def house(p, x, z, yaw, wide, deep, wall, seed, base=0.02):
    """A house of a few big shapes: pale walls, a lit window on each side and a tiled roof with a ridge along X."""
    rise = deep * 0.42
    walls, roof = WALLS[seed % 3], ROOFS[seed % 3]
    w, d, top = wide / 2, deep / 2, base + wall
    with p.at(x, 0, z, yaw):
        p.d.box(-w, w, base, top, -d, d, GLOW, walls)
        for s in (-1, 1):
            p.d.facet([(s * w, top, -d), (s * w, top, d), (s * w, top + rise, 0)], (s, 0, 0), GLOW, shade(walls, 0.86))
            o, e = 0.006, d + 0.007
            low = top - 0.007 * rise / d
            p.d.facet([(-w - o, low, s * e), (w + o, low, s * e), (w + o, top + rise + 0.003, 0), (-w - o, top + rise + 0.003, 0)], (0, d, s * rise), GLOW, shade(roof, 1.0 if s > 0 else 0.72))
            h0, h1, u = base + wall * 0.3, base + wall * 0.82, min(0.011, w * 0.32)
            for c in ((-w * 0.45, w * 0.45) if wide > 0.055 else (0.0,)):
                p.d.facet([(c - u, h0, s * (d + 0.001)), (c + u, h0, s * (d + 0.001)), (c + u, h1, s * (d + 0.001)), (c - u, h1, s * (d + 0.001))], (0, 0, s), GLOW, WINDOW)
            p.d.facet([(s * (w + 0.001), h0, -u), (s * (w + 0.001), h0, u), (s * (w + 0.001), h1, u), (s * (w + 0.001), h1, -u)], (s, 0, 0), GLOW, WINDOW)


HOUSES = {  # x, z, turn, width, depth and wall height, before the dome's own turn is taken off
    "great": [(-0.004, -0.044, 0.12, 0.09, 0.064, 0.1), (-0.06, 0.042, 0.5, 0.062, 0.052, 0.052), (0.05, 0.046, -0.35, 0.066, 0.052, 0.062)],
    "middle": [(0.03, -0.038, -0.2, 0.078, 0.06, 0.09), (-0.044, 0.026, 0.3, 0.068, 0.054, 0.056), (0.046, 0.054, 0.1, 0.056, 0.046, 0.044)],
    "front": [(-0.022, -0.03, 0.3, 0.074, 0.056, 0.08), (0.03, 0.04, -0.3, 0.064, 0.05, 0.05)],
    "small": [(0.0, -0.004, -0.15, 0.078, 0.058, 0.07)],
}


def dome_town(dome):
    """A dome's frame, its lit floor and its houses."""
    at = spot(dome.angle, dome.out)
    p = Part("dome_" + dome.name, at.x, at.z, seed=int(dome.angle))
    frame(p, dome)
    n = dome.panes
    r = (dome.radius - GLASS_IN - 0.006) / math.cos(math.pi / n)  # its corners lie under the foot, so no gap shows at its edge
    for i in range(n):
        a, b = (Vector((math.cos(t) * r, 0.021, math.sin(t) * r)) for t in (i * math.tau / n, (i + 1) * math.tau / n))
        fade(p, [Vector((0, 0.021, 0)), a, b], [FLOOR, FLOOR_EDGE, FLOOR_EDGE], (0, 1, 0))
    for k, (x, z, yaw, *size) in enumerate(HOUSES[dome.name]):
        house(p, x, z, yaw, *size, seed=k + int(dome.angle))
    return p.weather(vary=0.06, size=0.08, foot=0.018, grime=WET, dirt=0.35, fill=2.3)


def glass():
    p = Part("glass", seed=8)
    for dome in DOMES:
        at = spot(dome.angle, dome.out)
        with p.at(at.x, 0, at.z):
            panes(p, dome)
    return p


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
    c = (TUBE_AT ** 2 + dome.out ** 2 - (dome.radius - 0.01) ** 2) / (2 * TUBE_AT * dome.out)
    return dome.angle + side * math.degrees(math.acos(max(-1.0, min(1.0, c))))


DOCK_HALF = 10.5  # half the dock's width, as an angle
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
    """A plank pier on posts at the end of the tube, a shorter one off its outer side, and lamps on its corners. In the part's frame
    +Z is outward and +X runs along the ring to the tube."""
    at = spot(DOCK, 0.735)
    p = Part("dock", at.x, at.z, math.pi / 2 - math.radians(DOCK), seed=21)
    y = 0.044
    half, inner, outer = 0.132, -0.078, 0.03

    def deck(x0, x1, z0, z1, count):
        for k in range(count):
            a, b = x0 + (x1 - x0) * k / count, x0 + (x1 - x0) * (k + 1) / count - 0.0028
            p.d.box(a, b, y - 0.012, y + p.random.uniform(0, 0.0015), z0, z1, WOOD, p.random.choice(PLANKS))
        for z in (z0 + 0.006, z1 - 0.006):
            p.d.box(x0, x1, y - 0.022, y - 0.008, z - 0.005, z + 0.005, WOOD, SEAM)

    deck(-half, half, inner, outer, 9)
    deck(-0.055, 0.045, outer + 0.003, outer + 0.075, 4)
    lit = [(-half, inner), (-half, outer), (0.045, outer + 0.075), (half - 0.01, outer)]
    bare = [(half - 0.01, inner), (-0.055, outer + 0.075), (0.0, inner)]
    for x, z in lit + bare:
        high = y + (0.052 if (x, z) in lit else 0.024)
        p.d.cylinder(x, z, 0.0095, 0.0085, -0.06, high, WOOD, POST, n=6, top=(WOOD, POST_WORN))
        if (x, z) in lit:
            p.d.revolve(x, z, [(0.008, high), (0.0135, high + 0.006), (0.0135, high + 0.02), (0.0, high + 0.032)], 6, lambda i, k: (GLOW, FLAME))
    return p.weather(vary=0.1, size=0.05, foot=0.03, grime=WET, dirt=0.7, fill=2.2)


# --- the foam --------------------------------------------------------------------------------------------------------

def wash():
    p = Part("wash", seed=31)
    for k, dome in enumerate(DOMES):
        at = spot(dome.angle, dome.out)
        ring = circle(at.x, at.z, dome.radius - 0.002, 28)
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
    return [*(dome_town(dome) for dome in DOMES), glass(), tubes(), dock(), wash()]
