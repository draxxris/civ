"""The climate farm: one long glass tunnel full of rows of plants, with its white plant room and a round water tank before it.

It follows the top left cell of docs/resource-concepts/improvement_improvement_climate_farm/muse2, with one tunnel where the picture has
two. The white and the blue are those of the windfarm and the windtrap (wind_power.py).

The game draws no see-through surfaces here, so the glass is drawn as in the hybrid forest's dome: the panes on their inner side only, so
the near ones are not there and show the plants, and the far ones stand behind them. Along the ridge and beside the hoops there is glass
on the outside too, which says from every side that the tunnel is closed. The plants shine a little: their sun comes through that glass,
which would shade them.

Sizes are world units. The tunnel runs from the tile's front left to its back right, which leaves the resource the back-left corner; with
the resource in the back-right one the game lays the farm out left for right (EXTRAS), each part turned but not mirrored. In the farm's
own frame +X runs along the tunnel to the back right and +Z looks to the front right; places in it are (along, before)."""
from __future__ import annotations

import math

from mathutils import Vector

from .kit_works import GLASS, GLOW, KIND_STEPS, PAINT, P, Part, mix, shade, tone
from .wind_power import BLUE, BLUE_EDGE, CONCRETE, PANES, SHADED, STEEL, TRIM, TRIM_EDGE, WHITE, beside, finished

DEEP = -0.3    # the footings reach this far down; it stands on flat land only
YAW = 0.56

LONG, HALF = 0.615, 0.205      # half the tunnel's length, and half its width at the glass
SPRING, RISE = 0.052, 0.27     # the height the glass springs from, and how much higher its ridge is
BAYS = 8
STEPS = 10                     # of a hoop, from foot to foot
BAND = math.radians(70)        # the glass outside begins at this angle on either side of the ridge
SILL = 0.03                    # how thick the low wall is

TUNNEL = (0.0, 0.235)
ROOM = (0.075, 0.6)
TANK = (0.335, 0.585)


def lamp(hex_colour, k=1.0):
    """The vertex colour of a surface that shines by itself and shows about this colour."""
    return shade(tone(hex_colour), 0.4 * k)


HOOP_INSIDE = lamp(0xD9E4EA, 0.8)
FAR_LOW, FAR_HIGH = lamp(0x8DC3DA, 0.85), lamp(0xB5DDEC, 0.95)  # the panes behind the plants, at their foot and at the ridge
OUTER = [lamp(c, 0.95) for c in (0x9CCDE2, 0xA8D5E7, 0x93C6DD)]    # and those one sees from outside
PANEL = lamp(0xBCC7CE, 0.72)      # of the low walls: they shine a little too, for the shader darkens everything near the ground
FLOOR = lamp(0xB4BCBE, 0.8)
SOIL = lamp(0x6B4630, 0.9)
TROUGH = lamp(0xE3E8EA, 0.75)
CANE = lamp(0xA97B4A, 1.0)
LETTUCE = [lamp(c, 1.15) for c in (0x8FD843, 0x9FE350, 0x80CC3A)]
HEART = [lamp(c, 1.15) for c in (0xB4EA72, 0xC0F080)]
BUSH = [lamp(c, 1.05) for c in (0x2F8A3A, 0x277C35, 0x3A9742)]
VINE = [lamp(c, 1.1) for c in (0x57B63A, 0x49A834, 0x67C444)]


def spot(place):
    return beside((0, 0), YAW, *place)


def section(turn, out=0.0):
    """The tunnel's outline (before, up) at the angle turn, from its front foot over the ridge to its back foot; out lies outside the glass."""
    return math.cos(turn) * (HALF + out), SPRING + math.sin(turn) * (RISE + out)


def fade(p, points, colours, out, kind=GLOW):
    """A face with a colour for each of its corners."""
    face = p.d.facet(points, out, kind, colours[0])
    places = [(p.xf @ P(*q), colour) for q, colour in zip(points, colours)]
    for loop in face.loops:
        colour = min(places, key=lambda c: (c[0] - loop.vert.co).length)[1]
        loop[p.d.colour] = (*colour, 1.0 - kind / KIND_STEPS)
    return face


# --- the tunnel -------------------------------------------------------------------------------------------------------

def hoop(p, x, wide, deep):
    """A white hoop over the tunnel at x."""
    b = p.d
    rows = []
    for k in range(STEPS + 1):
        turn = math.pi * k / STEPS
        (z0, y0), (z1, y1) = section(turn, 0.005), section(turn, 0.005 - deep)
        rows.append([Vector(q) for q in ((x - wide / 2, y0, z0), (x + wide / 2, y0, z0), (x + wide / 2, y1, z1), (x - wide / 2, y1, z1))])
    for k, (low, high) in enumerate(zip(rows, rows[1:])):
        turn = math.pi * (k + 0.5) / STEPS
        out = Vector((0, math.sin(turn), math.cos(turn)))
        for side, (way, kind, colour) in enumerate(((out, PAINT, WHITE[2]), (Vector((1, 0, 0)), PAINT, WHITE[1]), (-out, GLOW, HOOP_INSIDE), (Vector((-1, 0, 0)), PAINT, WHITE[1]))):
            j = (side + 1) % 4
            b.smooth([b.facet([low[side], low[j], high[j], high[side]], way, kind, colour)])


def sill(p):
    """The low white wall the glass stands on, a panel under every bay, on a thin foot of concrete."""
    b = p.d
    o, i, top = HALF + 0.014, HALF + 0.014 - SILL, SPRING + 0.004
    l = LONG + 0.014
    b.loft([[(x, y, z) for x, z in ((-l - 0.007, -o - 0.007), (l + 0.007, -o - 0.007), (l + 0.007, o + 0.007), (-l - 0.007, o + 0.007))] for y in (DEEP, 0.01)], PAINT, CONCRETE, cap0=False)
    for s in (-1, 1):
        b.slab(-l, l, -0.01, top, *sorted((s * i, s * o)), PAINT, WHITE[0], bevel=0.005, edge=WHITE[2])
        b.slab(*sorted((s * (l - SILL), s * l)), -0.01, top - 0.0006, -i - 0.012, i + 0.012, PAINT, WHITE[1], bevel=0.005, edge=WHITE[2])
        for k in range(BAYS):
            x0, x1 = ((l - 0.004) * (2 * (k + t) / BAYS - 1) for t in (0.015 * (k > 0), 1 - 0.015 * (k < BAYS - 1)))
            z = s * (o + 0.0012)
            b.facet([(x0, 0.01, z), (x1, 0.01, z), (x1, top - 0.006, z), (x0, top - 0.006, z)], (0, 0, s), GLOW, PANEL)
        for k in range(3):
            z0, z1 = ((o - 0.004) * (2 * (k + t) / 3 - 1) for t in (0.01 * (k > 0), 1 - 0.01 * (k < 2)))
            x = s * (l + 0.0012)
            b.facet([(x, 0.01, z0), (x, 0.01, z1), (x, top - 0.006, z1), (x, top - 0.006, z0)], (s, 0, 0), GLOW, PANEL)


def end_frame(p, s):
    """The bars of the glass wall at one end of the tunnel (s, -1 or 1): two posts, a bar across them and a door between."""
    b, x = p.d, s * (LONG - 0.004)
    z, across = 0.062, SPRING + 0.135
    reach = HALF * math.sqrt(1 - ((across - SPRING) / RISE) ** 2)
    high = SPRING + RISE * math.sqrt(1 - (z / HALF) ** 2)
    for side in (-1, 1):
        b.bar((x, SPRING - 0.01, side * z), (x, high, side * z), 0.012, PAINT, WHITE[1])
    b.bar((x, across, -reach), (x, across, reach), 0.012, PAINT, WHITE[1])


def tunnel_frame(p):
    sill(p)
    for k in range(BAYS + 1):
        end = k in (0, BAYS)
        hoop(p, -LONG + 2 * LONG * k / BAYS, 0.028 if end else 0.021, 0.024 if end else 0.017)
    b = p.d
    ridge = SPRING + RISE
    b.slab(-LONG - 0.014, LONG + 0.014, ridge - 0.012, ridge + 0.012, -0.0125, 0.0125, PAINT, WHITE[2], bevel=0.004, edge=WHITE[2])
    for turn in (BAND, math.pi - BAND):  # a slim rail where the outer glass ends
        z, y = section(turn, -0.002)
        b.bar((-LONG + 0.01, y, z), (LONG - 0.01, y, z), 0.008, PAINT, WHITE[1])
    for s in (-1, 1):
        end_frame(p, s)


# --- what grows in it -------------------------------------------------------------------------------------------------

def leafy(p, x, y, z, r, high, shape, tones, n=7, rough=0.16, low=0.55, top=1.2):
    """A clump of leaves: a ragged lump through rings of shape, each (share of r, share of high), dark at its foot and bright at its top."""
    rng = p.random
    base, phase = shade(rng.choice(tones), rng.uniform(0.93, 1.07)), rng.uniform(0, math.tau)
    rows = []
    for share, up in shape:
        row = []
        for i in range(n if share else 1):
            a = phase + (i + rng.uniform(-0.2, 0.2)) * math.tau / n
            k = r * share * rng.uniform(1 - rough, 1 + rough)
            row.append(Vector((x + math.cos(a) * k, y + high * (up + (rng.uniform(-0.07, 0.07) if 0 < up < 1 else 0)), z + math.sin(a) * k)))
        rows.append((row, up))
    middle = Vector((x, y + high * 0.4, z))
    light = lambda q: low + (top - low) * max(0.0, min(1.0, (q.y - y) / high))
    for (a, _), (c, _) in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            for tri in ((a[i], a[j], c[j % len(c)]), (a[i], c[j % len(c)], c[i % len(c)])):
                if len({tuple(q) for q in tri}) < 3:
                    continue
                k = rng.uniform(0.84, 1.16)
                fade(p, tri, [shade(base, light(q) * k) for q in tri], sum(tri, Vector()) / 3 - middle)


def leaf(p, root, turn, rise, length, wide, rgb):
    """A leaf of two halves folded along its rib, which leaves root at the angle turn round it, climbing by rise and then drooping."""
    out, across = Vector((math.cos(turn), 0, math.sin(turn))), Vector((-math.sin(turn), 0, math.cos(turn)))
    up = Vector((0, 1, 0))
    middle = root + out * length * 0.33 + up * length * (rise - 0.1)
    tip = root + out * length + up * length * (rise * 1.3 - 0.3)
    for s, k in ((-1, 0.85), (1, 1.12)):
        fade(p, [root, tip, middle + across * s * wide / 2], [shade(rgb, 0.65 * k), shade(rgb, 1.25 * k), shade(rgb, k)], out * 0.4 + up)


def bush(p, x, z, k):
    leafy(p, x, BED - 0.002, z, 0.032 * k, 0.07 * k, CLUMP, BUSH, n=6, low=0.45, top=1.0)
    rng = p.random
    for ring, (count, y, reach, rise) in enumerate(((6, 0.026, 0.04, 0.25), (5, 0.046, 0.034, 0.6))):
        phase = rng.uniform(0, math.tau)
        for i in range(count):
            turn = phase + (i + rng.uniform(-0.25, 0.25)) * math.tau / count
            root = Vector((x + math.cos(turn) * 0.01, BED + y * k, z + math.sin(turn) * 0.01))
            leaf(p, root, turn, rise, reach * k * rng.uniform(0.9, 1.1), 0.03 * k, shade(rng.choice(BUSH), (0.95, 1.35)[ring] * rng.uniform(0.9, 1.1)))


def climber(p, x, z, high):
    """A plant wound up a cane to the height high over the soil."""
    p.d.tube((x, BED, z), (x, BED + high + 0.014, z), 0.0055, GLOW, CANE, n=4)
    rng = p.random
    leafy(p, x, BED, z, 0.024, high * 0.52, CLUMP, VINE, n=5, rough=0.25, low=0.45, top=0.95)
    leafy(p, x, BED + high * 0.34, z, 0.017, high * 0.7, CLUMP, VINE, n=5, rough=0.25, low=0.55, top=1.1)
    count = 10
    for i in range(count):  # up and round
        t = i / (count - 1)
        turn = i * 2.4 + rng.uniform(-0.3, 0.3)
        root = Vector((x + math.cos(turn) * 0.002, BED + high * (0.14 + 0.74 * t), z + math.sin(turn) * 0.002))
        leaf(p, root, turn, 0.3 + 0.4 * t, (0.056 - 0.02 * t) * rng.uniform(0.9, 1.1), 0.038 - 0.01 * t, shade(rng.choice(VINE), (0.85 + 0.35 * t) * rng.uniform(0.92, 1.08)))


def lettuce(p, x, z, k):
    """A ruffle of outer leaves round a pale heart."""
    leafy(p, x, BED - 0.002, z, 0.034 * k, 0.027 * k, ((0.45, 0.0), (1.0, 0.72), (0.0, 0.5)), LETTUCE, n=8, rough=0.17, low=0.5, top=1.05)
    leafy(p, x, BED + 0.006, z, 0.019 * k, 0.032 * k, ((1.0, 0.3), (0.62, 0.86), (0.0, 1.0)), HEART, n=5, rough=0.1, low=0.6, top=1.15)


CLUMP = ((0.4, 0.0), (1.0, 0.45), (0.0, 1.0))
BED = 0.044                    # how high the soil lies
ROWS = 0.088, 0.153            # the bushes and the lettuces, from the middle


def bed(p, z, wide):
    """A pale trough of soil, the length of the tunnel."""
    x = LONG - 0.035
    b, w = p.d, wide / 2
    for s in (-1, 1):
        b.facet([(-x, 0.02, z + s * w), (x, 0.02, z + s * w), (x, BED, z + s * w), (-x, BED, z + s * w)], (0, 0, s), GLOW, TROUGH)
        b.facet([(s * x, 0.02, z - w), (s * x, 0.02, z + w), (s * x, BED, z + w), (s * x, BED, z - w)], (s, 0, 0), GLOW, TROUGH)
        b.facet([(-x, BED + 0.001, z + s * w), (x, BED + 0.001, z + s * w), (x, BED + 0.001, z + s * (w - 0.006)), (-x, BED + 0.001, z + s * (w - 0.006))], (0, 1, 0), GLOW, TROUGH)
    b.facet([(-x, BED, z - w), (x, BED, z - w), (x, BED, z + w), (-x, BED, z + w)], (0, 1, 0), GLOW, SOIL)


def planting(p):
    """Climbing plants on canes down the middle, a row of bushes on either side of them, and one of lettuces under each side's glass."""
    b, x = p.d, LONG - 0.035
    b.facet([(-LONG, 0.02, -HALF), (LONG, 0.02, -HALF), (LONG, 0.02, HALF), (-LONG, 0.02, HALF)], (0, 1, 0), GLOW, FLOOR)
    bed(p, 0.0, 0.07)
    for s in (-1, 1):
        bed(p, s * ROWS[0], 0.066)
        bed(p, s * ROWS[1], 0.054)
    along = lambda i, count: -x + 0.035 + (2 * x - 0.07) * i / (count - 1)
    rng = p.random
    for i in range(12):
        climber(p, along(i, 12), rng.uniform(-0.005, 0.005), rng.uniform(0.192, 0.212))
    for s in (-1, 1):
        for i in range(12):
            bush(p, along(i, 12), s * ROWS[0], rng.uniform(1.0, 1.16))
        for i in range(14):
            lettuce(p, along(i, 14), s * ROWS[1], rng.uniform(1.02, 1.16))


# --- the glass --------------------------------------------------------------------------------------------------------

def far_glass(p):
    """The panes from within: along the sides, and at both ends."""
    tint = lambda y: mix(FAR_LOW, FAR_HIGH, (y - SPRING) / RISE)
    arc = [section(math.pi * k / 10, -0.003) for k in range(11)]
    middle = Vector((0, SPRING + 0.09, 0))
    for i in range(BAYS):
        x0, x1 = (-LONG + 2 * LONG * k / BAYS for k in (i, i + 1))
        k = p.random.uniform(0.95, 1.05)
        for (z0, y0), (z1, y1) in zip(arc, arc[1:]):
            way = Vector((0, middle.y - (y0 + y1) / 2, -(z0 + z1) / 2))
            p.d.smooth([fade(p, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)], [shade(tint(y0), k)] * 2 + [shade(tint(y1), k)] * 2, way)])
    for s in (-1, 1):
        x = s * (LONG - 0.002)
        for (z0, y0), (z1, y1) in zip(arc[:5], arc[1:6]):  # level strips, each from side to side
            wall = [(x, y0, z0), (x, y0, -z0), (x, y1, -z1), (x, y1, z1)]
            colours = [tint(y0)] * 2 + [tint(y1)] * 2
            if y1 > SPRING + RISE - 0.004:
                wall, colours = wall[:3], colours[:3]
            fade(p, wall, [shade(c, 0.93) for c in colours], (-s, 0, 0))


def near_glass(p):
    """The glass one sees from outside: a band on either side of the ridge, a strip beside every hoop, and the top of either end."""
    b = p.d
    for i in range(BAYS):
        x0, x1 = (-LONG + 2 * LONG * k / BAYS for k in (i, i + 1))
        across = lambda t: x0 + (x1 - x0) * t
        for side in (0, 1):
            flip = lambda a: math.pi - a if side else a
            stops = [BAND + (math.pi / 2 - BAND) * k / 2 for k in range(3)]
            for a, c in zip(stops, stops[1:]):
                (z0, y0), (z1, y1) = section(flip(a), 0.0005), section(flip(c), 0.0005)
                out = Vector((0, math.sin((a + c) / 2), math.cos(flip((a + c) / 2))))
                b.smooth([b.facet([(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)], out, GLOW, OUTER[(i + side) % 3])])
            stops = [0.03 + (BAND - 0.03) * k / 3 for k in range(4)]
            for start in (0.07, 0.86):  # the pane seen edge on, beside each hoop
                for a, c in zip(stops, stops[1:]):
                    (z0, y0), (z1, y1) = section(flip(a), 0.0005), section(flip(c), 0.0005)
                    out = Vector((0, math.sin(a), math.cos(flip(a))))
                    b.smooth([b.facet([(across(start), y0, z0), (across(start + 0.07), y0, z0), (across(start + 0.07), y1, z1), (across(start), y1, z1)], out, GLOW, OUTER[1])])
    for s in (-1, 1):  # the top of each end, over the bar across it
        x = s * (LONG + 0.0005)
        arc = [section(t, -0.004) for t in (math.radians(d) for d in (31, 50, 70, 90, 110, 130, 149))]
        b.facet([(x, y, z) for z, y in arc], (s, 0, 0), GLOW, OUTER[1])


def tunnel():
    at = spot(TUNNEL)
    p = Part("tunnel", *at, YAW, seed=91)
    tunnel_frame(p)
    planting(p)
    glass = Part("nodecal_glass", *at, YAW, seed=92)
    far_glass(glass)
    near_glass(glass)
    return [finished(p), glass]


# --- the plant room ---------------------------------------------------------------------------------------------------

ROOM_W, ROOM_D, ROOM_R = 0.142, 0.098, 0.034  # half its width and depth, and its corners' radius
DOOR = 0.075                   # its right end, from here on, has the door and no window


def outline(grow):
    """The plan of the plant room, larger by grow all round: its corners round, its front cut where the windows end."""
    w, d, r = ROOM_W + grow, ROOM_D + grow, max(0.004, ROOM_R + grow)
    plan = []
    for cx, cz, first in ((w - r, d - r, 0), (-w + r, d - r, 90), (-w + r, -d + r, 180), (w - r, -d + r, 270)):
        plan += [(cx + math.cos(math.radians(first + 30 * k)) * r, cz + math.sin(math.radians(first + 30 * k)) * r) for k in range(4)]
        if first == 0:
            plan.append((DOOR - 0.03, d))
    return plan


def plant_room():
    """The white plant room: round corners, a blue band of windows round its front and left, a soft-edged roof, and a door."""
    p = Part("plant_room", *spot(ROOM), YAW, seed=93)
    b = p.d
    levels = [(DEEP, 0.007), (0.012, 0.007), (0.012, 0.0), (0.05, 0.0), (0.054, -0.007), (0.096, -0.007), (0.1, 0.003), (0.125, 0.004), (0.146, -0.012), (0.156, -0.034)]
    rings = [[(x, y, z) for x, z in outline(grow)] for y, grow in levels]
    count = len(rings[0])
    for k, (low, high) in enumerate(zip(rings, rings[1:])):
        for i in range(count):
            j = (i + 1) % count
            quad = [Vector(q) for q in (low[i], low[j], high[j], high[i])]
            mid = sum(quad, Vector()) / 4
            flat = levels[k + 1][0] - levels[k][0] < 0.006
            away = Vector((mid.x, 0, mid.z)) if not flat else Vector((0, 1 if levels[k + 1][1] < levels[k][1] else -1, 0))
            if k > 6:
                away.y = away.length
            window = k == 4 and mid.z > -ROOM_D + 0.03 and mid.x < DOOR - 0.03
            kind, colour = (GLASS, shade(PANES[(i * 3) % 4], 1.2)) if window else (GLOW, PANEL) if k == 2 else (PAINT, CONCRETE if k < 2 else SHADED if k == 5 else WHITE[2] if k > 6 else WHITE[0])
            b.smooth([b.facet(quad, away, kind, colour)])
    b.facet(rings[-1], (0, 1, 0), PAINT, WHITE[2])
    front, left = ROOM_D - 0.004, -ROOM_W + 0.004
    for x in (-0.108, -0.062, -0.016, 0.03):  # bars between the panes
        b.box(x - 0.003, x + 0.003, 0.05, 0.1, front - 0.006, front + 0.001, PAINT, WHITE[2])
    for z in (-0.024, 0.022, 0.066):
        b.box(left - 0.001, left + 0.006, 0.05, 0.1, z - 0.003, z + 0.003, PAINT, WHITE[2])
    b.slab(0.052, 0.102, 0.01, 0.104, ROOM_D - 0.01, ROOM_D + 0.004, PAINT, TRIM, bevel=0.003, edge=TRIM_EDGE)  # the door
    b.slab(0.059, 0.095, 0.012, 0.097, ROOM_D - 0.01, ROOM_D + 0.0065, PAINT, SHADED, bevel=0.002, edge=WHITE[2])
    b.facet([(0.066, 0.056, ROOM_D + 0.007), (0.088, 0.056, ROOM_D + 0.007), (0.088, 0.088, ROOM_D + 0.007), (0.066, 0.088, ROOM_D + 0.007)], (0, 0, 1), GLASS, PANES[1])
    b.slab(-0.085, -0.02, 0.15, 0.17, -0.034, 0.02, PAINT, WHITE[1], bevel=0.005, edge=WHITE[2])  # the air plant on the roof
    b.facet([(-0.078, 0.1705, -0.027), (-0.027, 0.1705, -0.027), (-0.027, 0.1705, 0.013), (-0.078, 0.1705, 0.013)], (0, 1, 0), PAINT, STEEL)
    return finished(p)


# --- the tank ---------------------------------------------------------------------------------------------------------

TANK_R = 0.09


def tank():
    """The round white water tank with its two blue bands and its low cone of a roof, and the pipes at its foot."""
    p = Part("tank", *spot(TANK), YAW, seed=97)
    b, r = p.d, TANK_R
    wall = [(r + 0.01, DEEP), (r + 0.01, 0.012), (r, 0.014), (r, 0.034), (r + 0.003, 0.036), (r + 0.003, 0.066), (r, 0.068), (r, 0.129), (r, 0.131), (r, 0.196),
            (r + 0.003, 0.198), (r + 0.003, 0.228), (r, 0.23), (r, 0.244), (r + 0.006, 0.247), (r + 0.006, 0.255), (r * 0.62, 0.284), (0.02, 0.303)]
    tints = {0: CONCRETE, 1: CONCRETE, 3: BLUE_EDGE, 4: BLUE, 5: BLUE_EDGE, 7: SHADED, 9: BLUE_EDGE, 10: BLUE, 11: BLUE_EDGE, 13: SHADED, 14: WHITE[2]}
    b.revolve(0, 0, wall, 18, lambda i, k: (PAINT, tints.get(k, (WHITE[2] if i // 3 % 2 else SHADED) if k > 14 else WHITE[i // 6 % 3])), smooth=True)
    b.revolve(0, 0, [(0.022, 0.298), (0.022, 0.312), (0.016, 0.318), (0.0, 0.318)], 10, lambda i, k: (PAINT, TRIM if k == 0 else TRIM_EDGE), smooth=True)
    for k in range(6):  # seams up the wall
        a = 0.3 + k * math.tau / 6
        at = Vector((math.cos(a), 0, math.sin(a))) * (r + 0.0005)
        b.tube(at + Vector((0, 0.068, 0)), at + Vector((0, 0.197, 0)), 0.0028, PAINT, SHADED, n=4, caps=False)
    pipe = tone(0xDCE2E6)

    def run(path, radius=0.0145):
        b.sweep([Vector(q) for q in path], radius, PAINT, pipe, n=8, smooth=True)

    def flange(at, way, radius=0.0145):
        at, way = Vector(at), Vector(way).normalized() * 0.006
        b.tube(at - way, at + way, radius + 0.008, PAINT, TRIM, n=8)
    # Straight to the plant room, and the same on the other side, closed: laid out left for right, that one leads to the plant room.
    y = 0.05
    for s in (-1, 1):
        run([(s * (r - 0.01), y, 0.01), (s * (r + 0.036), y, 0.01)], 0.017)
        flange((s * (r + 0.012), y, 0.01), (1, 0, 0), 0.017)
    # out of the front, along it, and down
    run([(-0.012, y, r - 0.012), (-0.012, y, r + 0.022), (-0.019, y, r + 0.035), (-0.032, y, r + 0.04), (-0.078, y, r + 0.04), (-0.091, y - 0.005, r + 0.04), (-0.096, y - 0.018, r + 0.04), (-0.096, -0.04, r + 0.04)])
    flange((-0.012, y, r + 0.006), (0, 0, 1))
    flange((-0.055, y, r + 0.04), (1, 0, 0))
    b.revolve(-0.096, r + 0.04, [(0.025, -0.04), (0.025, 0.008), (0.021, 0.012), (0.012, 0.012)], 10, lambda i, k: (PAINT, TRIM if k else CONCRETE), smooth=True)
    # and two risers with blue wheels at its right
    for a, high in ((0.68, 0.098), (1.14, 0.074)):
        out = Vector((math.cos(a), 0, math.sin(a)))
        foot = out * (r + 0.036)
        run([foot + Vector((0, -0.04, 0)), foot + Vector((0, high, 0))], 0.0115)
        run([out * (r - 0.012) + Vector((0, 0.04, 0)), foot + Vector((0, 0.04, 0))], 0.0095)
        b.tube(foot + Vector((0, high - 0.002, 0)), foot + Vector((0, high + 0.009, 0)), 0.021, PAINT, BLUE, n=8)
        b.tube(foot + Vector((0, -0.03, 0)), foot + Vector((0, 0.01, 0)), 0.02, PAINT, TRIM, n=8)
    return finished(p)


def climate_farm():
    return [*tunnel(), plant_room(), tank()]


# It leaves its tile's resource only the back corners, for it fills the others ("faceDownhill"). The glass is drawn on the side one sees
# through it, so it stands apart from the occlusion bake: it would shade the plants.
EXTRAS = {"lean": 0, "faceDownhill": True, "apart": {"nodecal_glass": False}}
