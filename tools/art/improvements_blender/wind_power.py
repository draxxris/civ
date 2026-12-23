"""The windfarm and the windtrap, today's wind power and the far future's: one family, in the same white with the same blue accent.

The windfarm follows the top right cell of docs/resource-concepts/improvement_improvement_desertwindmill/muse2: one stout white
turbine, a white control building with a band of blue-green windows, and three battery boxes. The windtrap follows the top left cell of
docs/resource-concepts/improvement_improvement_windtrap/muse1, with one curved wind sail where the picture has two: it stands on a
low armoured foot, and a thick pipe takes what it draws from the air to a round tank with blue bands.

Sizes are world units. Both groups stand to the right of the tile's middle and before it, which leaves the resource the back-left
corner. Each building stands upright on the ground under it; the windtrap's pipe leads from the one's height to the other's."""
from __future__ import annotations

import math

from mathutils import Vector

from .kit_works import GLASS, GLOW, PAINT, Part, shade, tone

DEEP = -0.45  # the footings reach this far down, for a tile on the flank of a peak

WHITE = [tone(c) for c in (0xF4F6F7, 0xEDF0F2, 0xF8F9F9, 0xE9EDEF)]
SHADED = tone(0xD3DADF)   # white in a seam or under an edge
TRIM = tone(0xA3B2BC)     # the grey-blue metal of rims, flanges and feet
TRIM_EDGE = tone(0xC6D1D8)
STEEL = tone(0x6F7D87)
DARK = tone(0x27323A)
BLUE = tone(0x3FA9D6)     # the family's accent
BLUE_EDGE = tone(0x7CCBE8)
GLOWING = (0.03, 0.4, 0.58)
# The sail's hollow side and its leading edge look away from the sun. They are lit from within, faintly, so that they stay as pale as the picture's.
LIT_SKIN = [(0.150, 0.192, 0.215), (0.140, 0.182, 0.207), (0.158, 0.200, 0.222)]
PANES = [tone(c) for c in (0x2C8EA3, 0x3BA0B2, 0x277F95, 0x4AB0BF)]
ROOF = tone(0xA7A9A8)
ORANGE = tone(0xE07A34)
CONCRETE = tone(0xB9BAB4)
GRIME = tone(0x8C8779)


def beside(at, yaw, u, v):
    """The place on the tile u to the right of and v in front of a place that is turned by yaw."""
    c, s = math.cos(yaw), math.sin(yaw)
    return at[0] + u * c + v * s, at[1] - u * s + v * c


def finished(p):
    """The part weathered, lightly: both are kept clean. What lies below the ground is lighter, for a slope may lay it bare, and the
    shader darkens every foot by about as much."""
    for face in p.d.bm.faces:
        for loop in face.loops:
            if loop.vert.co.z < -0.01:
                *rgb, kind = loop[p.d.colour]
                loop[p.d.colour] = (*shade(rgb, 2.2), kind)
    return p.weather(vary=0.05, size=0.11, foot=0.03, grime=GRIME, dirt=0.3, fill=1.75)


# --- windfarm ---------------------------------------------------------------------------------------------------------

FACING = 0.72                 # the way the turbine and the building look: to the front right
TURBINE = (0.09, -0.33)
HALL = (0.23, 0.09)
TOWER_R0, TOWER_R1 = 0.074, 0.049
HUB = 0.565                   # the height of the rotor's axle
ROTOR_Z = 0.118               # how far before the tower's middle the blades turn
BLADE = 0.365
BLADE_PHASE = math.radians(58)
HALL_W, HALL_D, HALL_H = 0.205, 0.134, 0.186  # half its width and depth, and its height
BATTERY = (0.05, 0.062, 0.122)
BATTERIES = [(-0.12, 0.262), (0.0, 0.262), (0.12, 0.262)]  # from the building's middle, in its own frame


def turbine():
    """The turbine: a tapering tower with a blue band at its foot, a round nacelle, and three broad blades."""
    p = Part("turbine", *TURBINE, FACING, seed=61)
    b, n = p.d, 24
    girth = lambda y: TOWER_R0 + (TOWER_R1 - TOWER_R0) * y / HUB
    b.revolve(0, 0, [(TOWER_R0 + 0.022, DEEP), (TOWER_R0 + 0.022, 0.012), (TOWER_R0 + 0.016, 0.02), (TOWER_R0, 0.021)], n,
              lambda i, k: (PAINT, CONCRETE if k == 0 else shade(CONCRETE, 1.15)), smooth=True)
    levels = [0.02, 0.05, 0.095, 0.17, 0.25, 0.252, 0.34, 0.425, 0.427, HUB - 0.03]
    shaft = b.revolve(0, 0, [(girth(y), y) for y in levels], n, lambda i, k: (
        PAINT, BLUE if k == 1 else SHADED if k in (4, 7) else WHITE[(k > 4) + (k > 7)]), smooth=True)
    b.stain(shaft, SHADED, (0.02, 0.16, 0.02), amount=0.45, level=0.0)
    for y in (0.049, 0.096):
        b.revolve(0, 0, [(girth(y), y - 0.004), (girth(y) + 0.004, y - 0.002), (girth(y) + 0.004, y + 0.002), (girth(y), y + 0.004)], n,
                  lambda i, k: (PAINT, TRIM_EDGE), smooth=True)
    # the door in the tower's front, at the top of two steps
    z = girth(0.05) - 0.004
    b.slab(-0.023, 0.023, 0.018, 0.103, z - 0.03, z + 0.011, PAINT, TRIM, bevel=0.004, edge=TRIM_EDGE)
    b.slab(-0.0155, 0.0155, 0.024, 0.095, z, z + 0.0135, PAINT, PANES[1], bevel=0.002, edge=PANES[3])
    b.slab(-0.028, 0.028, DEEP, 0.012, z, z + 0.045, PAINT, CONCRETE, bevel=0.004)
    with p.at(y=HUB):
        nacelle(p)
        for k in range(3):
            blade(p, BLADE_PHASE + k * math.tau / 3)
    return finished(p)


def nacelle(p):
    """The housing behind the rotor, round and closed at its tail, with a blue band, and the nose the blades grow from."""
    b = p.d
    r = 0.06
    tail = [(0.0, -0.152), (0.024, -0.15), (0.043, -0.14), (0.054, -0.122), (r, -0.098)]
    body = [(r, -0.052), (r + 0.0015, -0.05), (r + 0.0015, -0.022), (r, -0.02), (r, 0.056), (0.053, 0.066), (0.036, 0.068), (0.036, 0.078)]
    colours = [WHITE[0]] * 5 + [BLUE_EDGE, BLUE, BLUE_EDGE, WHITE[1], WHITE[2], STEEL, STEEL]
    b.revolve_z(0, 0, tail + body, 22, PAINT, lambda i, k: colours[k])
    b.revolve_z(0, 0, [(0.036, 0.078), (0.044, 0.08), (0.046, 0.09), (0.046, 0.134), (0.041, 0.15), (0.029, 0.163), (0.013, 0.17), (0.0, 0.171)], 20, PAINT,
                lambda i, k: WHITE[2] if k else SHADED)
    b.slab(-0.02, 0.02, r - 0.006, r + 0.02, -0.112, -0.066, PAINT, TRIM, bevel=0.005, edge=TRIM_EDGE)  # the cooler on its back


def blade(p, angle):
    """One blade, far broader and thicker than life: a round root, its widest a fifth of the way out, and a square-cut tip."""
    c, s = math.cos(angle), math.sin(angle)
    # how far out, the leading and the trailing edge, half the thickness, and the twist
    stations = [(0.03, 0.021, 0.021, 0.019, 0.5), (0.062, 0.022, 0.024, 0.0175, 0.5), (0.105, 0.032, 0.052, 0.0145, 0.42), (0.17, 0.031, 0.05, 0.0115, 0.3),
                (0.25, 0.028, 0.041, 0.009, 0.2), (BLADE - 0.006, 0.024, 0.028, 0.006, 0.12), (BLADE, 0.02, 0.024, 0.003, 0.12)]
    rings = []
    for r, lead, trail, half, twist in stations:
        ct, st = math.cos(twist), math.sin(twist)
        section = [(lead, 0.0), (lead * 0.62, half * 0.8), (0.0, half), (-trail * 0.55, half * 0.66), (-trail, 0.0014), (-trail, -0.0014), (-trail * 0.55, -half * 0.5), (0.0, -half * 0.85),
                   (lead * 0.62, -half * 0.7)]
        ring = []
        for off, out in section:
            off, out = off * ct - out * st, off * st + out * ct
            ring.append((c * r - s * off, s * r + c * off, ROTOR_Z + out))
        rings.append(ring)
    faces = p.d.smooth(p.d.loft(rings, PAINT, WHITE[2], cap0=False))
    p.d.stain(faces, SHADED, (0.05, 0.05, 0.05), amount=0.25, level=0.1, seed=angle)


def control_building():
    """The control building: a white box with windows round its front and left, a raised rim round a grey roof, and its plant."""
    p = Part("control_building", *HALL, FACING, seed=67)
    b = p.d
    w, d, h = HALL_W, HALL_D, HALL_H
    sill, head, solid = 0.05, 0.122, 0.085  # the windows' foot and head, and how much of the right end stays closed
    b.slab(-w - 0.006, w + 0.006, DEEP, 0.012, -d - 0.006, d + 0.006, PAINT, CONCRETE, bevel=0.004)
    b.slab(-w, w, 0.0, sill, -d, d, PAINT, WHITE[1], bevel=0.003, edge=WHITE[2], long=0.1)
    b.box(-w + 0.012, w - 0.004, sill - 0.004, head + 0.004, -d + 0.004, d - 0.012, PAINT, DARK)
    b.slab(w - solid, w, sill - 0.006, head + 0.006, -d, d, PAINT, WHITE[0], bevel=0.003, edge=WHITE[2])  # the closed end
    b.slab(-w, w - solid + 0.01, sill - 0.006, head + 0.006, -d, -d + 0.03, PAINT, WHITE[0], bevel=0.003, edge=WHITE[2], long=0.1)  # and the back
    count, z = 5, d - 0.0095
    step = (2 * w - solid - 0.008) / count
    for k in range(count):
        u = -w + 0.01 + step * k
        b.facet([(u, sill, z), (u + step, sill, z), (u + step, head, z), (u, head, z)], (0, 0, 1), GLASS, PANES[k * 3 % 4])
        b.box(u - 0.0032, u + 0.0032, sill - 0.002, head + 0.002, z - 0.002, z + 0.005, PAINT, SHADED)
    for k in range(3):
        v0 = -d + 0.03 + (2 * d - 0.04) * k / 3
        v1 = v0 + (2 * d - 0.04) / 3
        x = -w + 0.0095
        b.facet([(x, sill, v0), (x, sill, v1), (x, head, v1), (x, head, v0)], (-1, 0, 0), GLASS, PANES[(k + 1) % 4])
        b.box(x - 0.005, x + 0.002, sill - 0.002, head + 0.002, v1 - 0.0032, v1 + 0.0032, PAINT, SHADED)
    # the rim, the roof sunk in it, and a blue line round its foot
    o, t = 0.006, 0.024
    b.slab(-w - o + 0.002, w + o - 0.002, head, head + 0.01, -d - o + 0.002, d + o - 0.002, PAINT, BLUE, bevel=0.002, edge=BLUE_EDGE)
    for s in (-1, 1):
        b.slab(-w - o, w + o, head + 0.01, h, *sorted((s * (d + o), s * (d + o - t))), PAINT, WHITE[0], bevel=0.004, edge=WHITE[2], long=0.09)
        b.slab(*sorted((s * (w + o), s * (w + o - t))), head + 0.01, h - 0.0006, -d - o + t, d + o - t, PAINT, WHITE[0], bevel=0.004, edge=WHITE[2], long=0.09)
    for i in range(4):
        for j in range(3):
            u0, u1 = (-w + 0.01 + (2 * w - 0.02) * k / 4 for k in (i, i + 1))
            v0, v1 = (-d + 0.01 + (2 * d - 0.02) * k / 3 for k in (j, j + 1))
            b.facet([(u0, h - 0.018, v0), (u1, h - 0.018, v0), (u1, h - 0.018, v1), (u0, h - 0.018, v1)], (0, 1, 0), PAINT, shade(ROOF, 0.94 + 0.05 * ((i + 2 * j) % 3)))
    b.slab(0.045, 0.125, h - 0.02, h + 0.032, -0.07, 0.0, PAINT, WHITE[2], bevel=0.005)  # the plant on the roof
    b.revolve(0.085, -0.035, [(0.026, h + 0.03), (0.026, h + 0.037), (0.021, h + 0.037), (0.02, h + 0.0335), (0.0, h + 0.0335)], 14, lambda i, k: (PAINT, DARK if k > 2 else TRIM))
    b.slab(-0.12, -0.075, h - 0.02, h + 0.004, -0.06, -0.03, PAINT, TRIM, bevel=0.003, edge=TRIM_EDGE)
    # the door in the closed end's front, and one at the back, each under an orange lintel
    for s, u in ((1, w - solid / 2), (-1, -0.05)):
        z0, z1 = sorted((s * (d - 0.004), s * (d + 0.0045)))
        b.slab(u - 0.022, u + 0.022, 0.012, 0.098, z0, z1, PAINT, TRIM, bevel=0.002, edge=TRIM_EDGE)
        z0, z1 = sorted((s * d, s * (d + 0.0068)))
        b.slab(u - 0.0165, u + 0.0165, 0.014, 0.091, z0, z1, PAINT, PANES[0], bevel=0.0015, edge=PANES[3])
        z0, z1 = sorted((s * d, s * (d + 0.016)))
        b.slab(u - 0.027, u + 0.027, 0.099, 0.109, z0, z1, PAINT, ORANGE, bevel=0.002)
    for k in range(3):  # louvres in the back wall
        b.slab(0.045, 0.125, 0.06 + 0.017 * k, 0.071 + 0.017 * k, -d - 0.006, -d + 0.004, PAINT, STEEL, bevel=0.002, edge=TRIM)
    cabinet(b, -w - 0.034, 0.03)
    cabinet(b, w + 0.04, -0.045)
    return finished(p)


def cabinet(b, x, z):
    """A grey switch cabinet with a sloping lid."""
    b.slab(x - 0.024, x + 0.024, DEEP, 0.01, z - 0.026, z + 0.026, PAINT, CONCRETE, bevel=0.002)
    b.slab(x - 0.021, x + 0.021, 0.008, 0.082, z - 0.023, z + 0.023, PAINT, TRIM, bevel=0.003, edge=TRIM_EDGE)
    b.slab(x - 0.024, x + 0.024, 0.08, 0.09, z - 0.026, z + 0.026, PAINT, TRIM_EDGE, bevel=0.003)


def battery(i):
    """A battery box: a white frame round blue-green doors, on an orange foot."""
    p = Part(f"battery_{i}", *beside(HALL, FACING, *BATTERIES[i]), FACING, seed=71 + i)
    b = p.d
    w, d, h = BATTERY
    b.slab(-w + 0.002, w - 0.002, DEEP, 0.008, -d + 0.002, d - 0.002, PAINT, STEEL, bevel=0.002)
    b.slab(-w - 0.001, w + 0.001, 0.006, 0.018, -d - 0.001, d + 0.001, PAINT, ORANGE, bevel=0.002)
    b.slab(-w, w, 0.017, h, -d, d, PAINT, WHITE[i], bevel=0.005, edge=WHITE[2])
    for s in (-1, 1):  # the doors at the ends, and at the sides that no neighbour hides
        z0, z1 = sorted((s * (d - 0.002), s * (d + 0.0025)))
        b.slab(-w + 0.009, w - 0.009, 0.026, h - 0.016, z0, z1, PAINT, PANES[(i + 2) % 4], bevel=0.0015, edge=PANES[3])
        if 0 <= i + s < len(BATTERIES):
            continue
        x0, x1 = sorted((s * (w - 0.002), s * (w + 0.0025)))
        for v in (-1, 1):
            z0, z1 = sorted((v * 0.002, v * (d - 0.009)))
            b.slab(x0, x1, 0.026, h - 0.016, z0, z1, PAINT, PANES[(i + (v > 0)) % 4], bevel=0.0015, edge=PANES[3])
    b.slab(-w + 0.009, w - 0.009, h - 0.003, h + 0.004, -d + 0.009, d - 0.009, PAINT, SHADED, bevel=0.002, edge=WHITE[2])
    b.slab(-0.006, 0.006, h, h + 0.0075, -d + 0.014, d - 0.014, PAINT, ORANGE, bevel=0.002)
    return finished(p)


def windfarm():
    return [turbine(), control_building(), *(battery(i) for i in range(len(BATTERIES)))]


# --- windtrap ---------------------------------------------------------------------------------------------------------

SAIL_YAW = 0.6               # the way the sail's hollow looks: to the front right
SAIL = (0.17, -0.07)
TANK = (0.565, 0.115)
TANK_YAW = 0.8
TANK_R, TANK_LONG, TANK_Y = 0.128, 0.172, 0.15  # its radius, half its length, and its axle's height
FOOT_TOP = 0.078              # of the armoured foot
SPAN = 8                      # steps across the sail
RISE = 14                     # and up it


def curve(t):
    """The sail's profile (forward, up) from its foot to its lip: it leans back, then breaks forward like a wave."""
    points = ((0.0, FOOT_TOP - 0.02), (-0.085, 0.34), (-0.075, 0.68), (0.095, 0.85))
    s = 1 - t
    return tuple(s ** 3 * a + 3 * s * s * t * b + 3 * s * t * t * c + t ** 3 * d for a, b, c, d in zip(*points))


def edges(t):
    """Where the sail's thick leading edge and its thin trailing edge stand, right of its middle: it narrows, then flares."""
    return -0.205 + 0.11 * t, 0.232 - 0.36 * t + 0.3 * t * t


def sail_at(u, t):
    """A point of the hollow side: u from 0 at the leading edge to 1 at the trailing one, t from foot to lip."""
    left, right = edges(t)
    out, y = curve(t)
    out += 0.05 * (2 * u - 1) ** 2 * (1 - 0.3 * t)  # hollow from side to side as well
    tip = (u - 0.35) * t ** 3
    return Vector((left + (right - left) * u, y + 0.075 * tip, out + 0.06 * tip))


def sail_normal(u, t):
    """Which way the hollow side looks there."""
    e = 1e-3
    across = sail_at(min(1, u + e), t) - sail_at(max(0, u - e), t)
    up = sail_at(u, min(1, t + e)) - sail_at(u, max(0, t - e))
    return across.cross(up).normalized()


def depth(u, t):
    """How thick the sail is there."""
    return (0.105 - 0.03 * t) * (1 - u) ** 1.3 + 0.03


def back_at(u, t):
    return sail_at(u, t) - sail_normal(u, t) * depth(u, t)


def quad(b, pts, out, kind, rgb):
    return b.facet([tuple(q) for q in pts], tuple(out), kind, rgb)


def skin(b, at, out, rgb, kind=PAINT):
    """A side of the sail, laid over its steps."""
    faces = []
    for i in range(SPAN):
        for k in range(RISE):
            u0, u1, t0, t1 = i / SPAN, (i + 1) / SPAN, k / RISE, (k + 1) / RISE
            um, tm = (u0 + u1) / 2, (t0 + t1) / 2
            faces.append(quad(b, (at(u0, t0), at(u1, t0), at(u1, t1), at(u0, t1)), out * sail_normal(um, tm), kind, rgb(i, k)))
    return b.smooth(faces)


def rim(b, spots, wide, deep, rgb=TRIM, edge=TRIM_EDGE):
    """A chamfered metal rail along spots, each (place, the way its broad side looks, the way across it)."""
    rings = []
    for at, out, across in spots:
        c = min(wide, deep) * 0.3
        w, d = wide / 2, deep / 2
        rings.append([at + across * x + out * y for x, y in ((-w + c, -d), (w - c, -d), (w, -d + c), (w, d - c), (w - c, d), (-w + c, d), (-w, d - c), (-w, -d + c))])
    for a, c, (p0, *_), (p1, *_) in zip(rings, rings[1:], spots, spots[1:]):
        mid = (p0 + p1) / 2
        for k in range(8):
            j = (k + 1) % 8
            q = (a[k], a[j], c[j], c[k])
            b.smooth([quad(b, q, sum(q, Vector()) / 4 - mid, PAINT, edge if k % 2 else rgb)])
    quad(b, rings[0], spots[0][0] - spots[1][0], PAINT, rgb)
    quad(b, rings[-1], spots[-1][0] - spots[-2][0], PAINT, rgb)


def strip(b, at, out, across, reach, width):
    """A glowing strip let into the sail in a metal bed: at(t), out(t) and across(t) lay its middle, width(s) is half its width
    at the share s of its way."""
    steps = 11
    stops = [reach[0] + (reach[1] - reach[0]) * k / steps for k in range(steps + 1)]
    for lift, more, kind, rgb in ((0.0025, 0.0065, PAINT, TRIM), (0.0045, 0.0, GLOW, GLOWING)):
        line = []
        for k, t in enumerate(stops):
            half = width(k / steps) + more
            line.append([at(t) + across(t) * s * half + out(t) * lift for s in (-1, 1)])
        for k in range(steps):
            (a, c), (d, e) = line[k], line[k + 1]
            quad(b, (a, c, e, d), out(stops[k]), kind, rgb)


def sail(p):
    """The sail: a hollow face, a round back, and a thick leading edge that carries the light."""
    b = p.d
    skin(b, sail_at, 1, lambda i, k: shade(LIT_SKIN[k // 5 % 3], 1.1 - 0.025 * i), GLOW)
    skin(b, back_at, -1, lambda i, k: WHITE[(k // 5 + 1) % 3])
    for k in (5, 10):  # battens over the seams of the hollow face
        t = k / RISE
        for i in range(SPAN):
            line = [[sail_at(u, t + d) + sail_normal(u, t) * 0.0025 for u in (i / SPAN, (i + 1) / SPAN)] for d in (-0.006, 0.006)]
            quad(b, (*line[0], *reversed(line[1])), sail_normal((i + 0.5) / SPAN, t), PAINT, TRIM_EDGE)
    stops = [k / RISE for k in range(RISE + 1)]
    lead = lambda t: (sail_at(0, t) + back_at(0, t)) / 2
    away = lambda t: (sail_at(0, t) - sail_at(0.1, t)).normalized()
    through = lambda t: (sail_at(0, t) - back_at(0, t)).normalized()
    for k in range(RISE):  # the leading edge's own side, and the trailing one's
        t0, t1 = stops[k], stops[k + 1]
        b.smooth([quad(b, (back_at(0, t0), sail_at(0, t0), sail_at(0, t1), back_at(0, t1)), away(t0), GLOW, LIT_SKIN[k // 5 % 3])])
        quad(b, (back_at(1, t0), sail_at(1, t0), sail_at(1, t1), back_at(1, t1)), -away(t0), PAINT, TRIM)
    # rails down both corners of the leading edge, the trailing edge, and round the lip
    for at in (sail_at, back_at):
        rim(b, [(at(0, t), away(t), through(t)) for t in stops], 0.021, 0.021)
    rim(b, [((sail_at(1, t) + back_at(1, t)) / 2, -away(t), sail_normal(1, t)) for t in stops], depth(1, 0) + 0.006, 0.018)
    up = lambda u: (sail_at(u, 1) - sail_at(u, 0.97)).normalized()
    across = [i / SPAN for i in range(SPAN + 1)]
    for at in (sail_at, back_at):
        rim(b, [(at(u, 1), up(u), sail_normal(u, 1)) for u in across], 0.019, 0.022)
    for i in range(SPAN):
        u0, u1 = across[i], across[i + 1]
        quad(b, (sail_at(u0, 1), sail_at(u1, 1), back_at(u1, 1), back_at(u0, 1)), up(u0), PAINT, SHADED)
    for u in (0.0, 0.3):  # ribs across the lip
        rim(b, [(sail_at(u, 1), up(u), Vector((1, 0, 0))), (back_at(u, 1), up(u), Vector((1, 0, 0)))], 0.016, 0.02)
    # the lights: broad on the leading edge, slim down the back
    strip(b, lead, away, through, (0.07, 0.8), lambda s: 0.031 * (1 - s) ** 0.8 + 0.005)
    inner = 0.42
    side = lambda t: (back_at(inner + 0.05, t) - back_at(inner - 0.05, t)).normalized()
    strip(b, lambda t: back_at(inner, t), lambda t: -sail_normal(inner, t), side, (0.12, 0.8), lambda s: 0.019 * (1 - s) ** 0.8 + 0.004)
    # a conduit up the back, clipped on, from a box at its foot
    run = [back_at(0.76, t) - sail_normal(0.76, t) * 0.011 for t in (0.05, 0.15, 0.27, 0.4, 0.53, 0.66, 0.78, 0.88)]
    b.sweep([tuple(q) for q in run], 0.009, PAINT, TRIM, n=8, smooth=True)
    for q, nxt in ((run[k], run[k + 1]) for k in (2, 4, 6)):
        way = (nxt - q).normalized() * 0.008
        b.tube(tuple(q - way), tuple(q + way), 0.0145, PAINT, TRIM_EDGE, n=8)


def ring8(w, d, cut, y):
    """An octagon at height y: half its width and depth, and how much its corners are cut."""
    return [(x, y, z) for x, z in ((-w + cut, -d), (w - cut, -d), (w, -d + cut), (w, d - cut), (w - cut, d), (-w + cut, d), (-w, d - cut), (-w, -d + cut))]


def armoured_foot(p):
    """The low foot: a metal skirt, sloping white plates between ribs, a collar the sail grows from, and an intake in front."""
    b = p.d
    shape = [(0.282, 0.172, 0.088), (0.273, 0.163, 0.085), (0.238, 0.114, 0.062)]
    b.loft([ring8(*shape[0], DEEP), ring8(*shape[0], 0.014)], PAINT, TRIM, cap0=False, cap1=False)
    b.loft([ring8(*shape[0], 0.014), ring8(*shape[1], 0.024)], PAINT, TRIM_EDGE, cap0=False, cap1=False)
    low, high = ring8(*shape[1], 0.024), ring8(*shape[2], FOOT_TOP)
    faces = b.loft([low, [tuple((Vector(q) + Vector(r)) / 2) for q, r in zip(low, high)], high], PAINT, WHITE[1], cap0=False, top=(PAINT, WHITE[0]))
    b.stain(faces, SHADED, (0.05, 0.05, 0.05), amount=0.4, level=0.05)
    for q, r in zip(low, high):
        out = Vector((q[0], 0, q[2])).normalized() * 0.002
        b.block(Vector(q) + out, Vector(r) + out, 0.014, 0.012, PAINT, TRIM, bevel=0.003, edge=TRIM_EDGE)
    # the collar follows the sail's foot
    t = 0.02
    line = [sail_at(i / SPAN, t) for i in range(SPAN + 1)] + [back_at(i / SPAN, t) for i in range(SPAN, -1, -1)]
    middle = sum(line, Vector()) / len(line)
    grown = lambda k, y: [(middle.x + (q.x - middle.x) * k[0], y, middle.z + (q.z - middle.z) * k[1]) for q in line]
    b.loft([grown((1.03, 1.34), FOOT_TOP - 0.004), grown((1.03, 1.34), FOOT_TOP + 0.012), grown((1.01, 1.22), FOOT_TOP + 0.02)], PAINT, TRIM, cap0=False, top=(PAINT, TRIM_EDGE))
    # the intake: a housing on the front plate with dark slots
    b.slab(-0.16, -0.03, -0.02, 0.066, 0.09, 0.162, PAINT, WHITE[2], bevel=0.009, edge=WHITE[0])
    for k in range(3):
        y = 0.019 + 0.0145 * k
        b.slab(-0.148, -0.042, y, y + 0.0085, 0.155, 0.1635, PAINT, DARK, bevel=0.001, edge=STEEL)
    b.slab(-0.14, -0.05, 0.063, 0.0685, 0.108, 0.14, GLOW, GLOWING, bevel=0.001, edge=GLOWING)


def wind_sail():
    p = Part("wind_sail", *SAIL, SAIL_YAW, seed=79)
    armoured_foot(p)
    sail(p)
    return finished(p)


def tank():
    """The tank: a round white barrel lying on two saddles, with two blue bands and a lit port in its front end."""
    p = Part("tank", *TANK, TANK_YAW, seed=83)
    b, r, l = p.d, TANK_R, TANK_LONG
    end = [(0.052, l - 0.004), (0.088, l - 0.016), (0.11, l - 0.036), (r - 0.004, l - 0.066)]
    bands = [(r, 0.082), (r + 0.004, 0.08), (r + 0.004, 0.04), (r, 0.038)]
    half = end + bands
    profile = [(q, -z) for q, z in half] + [(q, z) for q, z in reversed(half)]
    count = len(half)
    tint = {4: BLUE_EDGE, 5: BLUE, 6: BLUE_EDGE}

    def colour(i, k):
        k = min(k, 2 * count - 2 - k)
        return tint.get(k, WHITE[(i // 7 + k) % 3])
    with p.at(y=TANK_Y):
        b.revolve_z(0, 0, profile, 28, PAINT, colour)
        for s in (-1, 1):  # the ports
            port = [(0.056, l - 0.014), (0.056, l + 0.008), (0.05, l + 0.014), (0.036, l + 0.014), (0.036, l + 0.006)]
            port = [(q, s * z) for q, z in port]
            b.revolve_z(0, 0, port if s > 0 else port[::-1], 18, PAINT, lambda i, k: TRIM_EDGE if k in (1, 2) else TRIM)
            disc = [(0.036, s * (l + 0.007)), (0.0, s * (l + 0.007))]
            b.revolve_z(0, 0, disc if s > 0 else disc[::-1], 18, GLOW, lambda i, k: GLOWING)
        b.revolve(0, 0, [(0.034, r - 0.01), (0.034, r + 0.012), (0.028, r + 0.017), (0.0, r + 0.017)], 14, lambda i, k: (PAINT, TRIM_EDGE if k else TRIM), smooth=True)  # the hatch
    for s in (-1, 1):
        z = s * 0.103
        arc = [(math.sin(a) * (r - 0.004), TANK_Y - math.cos(a) * (r - 0.004)) for a in (-0.95 + 1.9 * k / 8 for k in range(9))]
        b.plate([(-0.1, DEEP), *arc, (0.1, DEEP)], z - 0.013, z + 0.013, PAINT, TRIM, bevel=0.003, edge=TRIM_EDGE)
        b.slab(-0.116, 0.116, DEEP, 0.012, z - 0.022, z + 0.022, PAINT, STEEL, bevel=0.003, edge=TRIM)
    return finished(p)


class SpanningPipe(Part):
    """A pipe from the building at its own origin to another at the place to: each vertex is carried by the ground under the one, under
    the other or at a place between (ImprovementRenderer.Contours.cs reads the place in the UVs), so on a slope it keeps to both."""

    def __init__(self, name, x, z, yaw, seed, to, start, end):
        super().__init__(name, x, z, yaw, seed)
        self.to, self.start, self.end = Vector((to[0], 0, to[1])), start, end

    def finish(self):
        ob = super().finish()
        layer = ob.data.uv_layers.new(name="Carried")
        way = self.to.normalized()
        for loop in ob.data.loops:
            co = ob.data.vertices[loop.vertex_index].co
            along = co.x * way.x - co.y * way.z
            t = max(0.0, min(1.0, (along - self.start) / (self.end - self.start)))
            layer.data[loop.index].uv = (t * self.to.x, 1 - t * self.to.z)  # glTF counts v the other way
        return ob


def pipe():
    """The thick pipe from the foot's front round to the tank's side."""
    c, s = math.cos(SAIL_YAW), math.sin(SAIL_YAW)
    seen = lambda x, z: ((x - SAIL[0]) * c - (z - SAIL[1]) * s, (x - SAIL[0]) * s + (z - SAIL[1]) * c)  # from the sail
    to = seen(*TANK)
    p = SpanningPipe("bank_pipe", *SAIL, SAIL_YAW, 5, to, 0.17, math.hypot(*to) - 0.1)
    y, r = 0.062, 0.029
    start = Vector((0.04, y, 0.1))
    mouth = seen(*beside(TANK, TANK_YAW, -TANK_R * 0.6, 0.045))
    end = Vector((mouth[0], y, mouth[1]))
    corner = Vector((start.x, y, end.z))
    bend = 0.06
    a, q = corner - Vector((0, 0, bend)), corner + (end - corner).normalized() * bend
    turn = [a.lerp(corner, t).lerp(corner.lerp(q, t), t) for t in (0, 0.17, 0.34, 0.5, 0.66, 0.83, 1)]
    p.d.sweep([start, *turn, end], r, PAINT, tone(0xDCE2E6), n=14, smooth=True, caps=False)
    for at, way in ((start + Vector((0, 0, 0.055)), Vector((0, 0, 1))), (turn[0], Vector((0, 0, 1))), (turn[-1], end - corner), (end, end - corner)):
        way = way.normalized() * 0.011
        p.d.tube(at - way, at + way, r + 0.0125, PAINT, TRIM, n=14)
    return finished(p)


def windtrap():
    return [wind_sail(), tank(), pipe()]
