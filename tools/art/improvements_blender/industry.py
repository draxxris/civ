"""Wind and geothermal power and the oil well; the workshop (smithy.py), the two factories (factories.py), the groundwater well
(water_tower.py) and the mills (watermill.py, windmill.py) are listed here with them. The wind farm and the windtrap are modelled after the reference sheet
tools/art/sources/improvements/industry/reference_mills_power.png. The geothermal factory follows concept 3 of
docs/resource-concepts/improvement_improvement_geothermal_borehole.

Each model is made of separate parts, each seated on the ground at its own origin, so a model on hills stands upright piece
by piece. +Z is the front, toward the default camera.
"""
from __future__ import annotations

import math

from . import factories, kit_works as KIT, smithy
from .kit_works import (ASHLAR, DEEP, FOOT, GLASS, GLOW, METAL, PAINT, RUBBLE, WOOD, Part, shade, srgb, tone)
from .water_tower import groundwater_well
from .watermill import watermill
from .windmill import windmill

STONE_LIGHT = srgb(0xCFC2A6)
PANE = srgb(0x26303A)
STEEL = srgb(0x8E969E)
WHITE = srgb(0xE6E6E0)
CONCRETE = srgb(0xC4BFB4)
CONCRETE_DARK = srgb(0x9C978D)
ASPHALT = srgb(0x5F6164)
TEAL = srgb(0x2CA8A6)
SAND = srgb(0xD6AD6A)
SAND_DARK = srgb(0xB88A4C)
BRONZE = srgb(0xA0733A)
DARK = srgb(0x17130F)
GRAVEL = srgb(0x77736C)


# --- wind farm (desertwindmill) -------------------------------------------------------------------------------------

def turbine(name, x, z, yaw, h, blade, phase):
    """A three-bladed wind turbine: tapered tower, nacelle, spinner and blades in the XY plane facing +Z."""
    p = Part(name, x, z, yaw, seed=61)
    p.m.cylinder(0, 0, 0.05, 0.05, DEEP, 0.015, PAINT, CONCRETE_DARK, n=10)
    p.m.cylinder(0, 0, 0.018, 0.01, 0.015, h, PAINT, WHITE, n=10, caps=False)
    p.d.cylinder(0, 0, 0.0185, 0.0185, 0.015, 0.05, PAINT, srgb(0x6E9A6A), n=10, caps=False)  # a green foot band
    p.d.box(-0.014, 0.014, h - 0.006, h + 0.022, -0.04, 0.02, PAINT, WHITE, bevel=0.004, bottom=True)
    hub = (0.0, h + 0.008, 0.03)
    p.d.tube((0, hub[1], 0.018), (0, hub[1], 0.04), 0.012, PAINT, WHITE, n=8, r_end=0.002)
    for k in range(3):
        a = phase + k * math.tau / 3
        c, s = math.cos(a), math.sin(a)
        pts = []
        for r, wdt, th in ((0.012, 0.007, 0.004), (0.05, 0.012, 0.003), (blade, 0.003, 0.0015)):
            for off in (-wdt / 2, wdt / 2):
                for dz in (-th, th):
                    pts.append((c * r - s * off, hub[1] + s * r + c * off, hub[2] + dz))
        p.d.hull(pts, PAINT, shade(WHITE, 1.02))
    return p


def substation():
    p = Part("substation", -0.36, 0.36, seed=67)
    w, d = 0.26, 0.2
    p.m.box(-w / 2, w / 2, DEEP, 0.006, -d / 2, d / 2, RUBBLE, GRAVEL)
    # fence posts and mesh panels (dark, open-looking)
    posts = 6
    for side in range(4):
        for i in range(posts):
            t = i / (posts - 1)
            if side < 2:
                x, z = -w / 2 + w * t, (-d / 2 if side == 0 else d / 2)
            else:
                x, z = (-w / 2 if side == 2 else w / 2), -d / 2 + d * t
            p.d.box(x - 0.003, x + 0.003, 0.0, 0.055, z - 0.003, z + 0.003, METAL, STEEL)
    for (a, b, c, e) in ((-w / 2, w / 2, -d / 2, -d / 2), (-w / 2, w / 2, d / 2, d / 2),
                         (-w / 2, -w / 2, -d / 2, d / 2), (w / 2, w / 2, -d / 2, d / 2)):
        p.d.box(a - 0.001, b + 0.001, 0.05, 0.054, c - 0.001, e + 0.001, METAL, STEEL)
    # transformers with cooling fins and bushings
    for x in (-0.06, 0.04):
        p.d.box(x - 0.03, x + 0.03, 0.006, 0.06, -0.05, 0.0, METAL, srgb(0x8C949A), bevel=0.003,
                top=(PAINT, srgb(0x7A8288)))
        for k in range(3):
            xx = x - 0.018 + k * 0.018
            p.d.cylinder(xx, -0.025, 0.004, 0.003, 0.06, 0.09, PAINT, srgb(0xB86A3A), n=6)
    # a small switch house
    p.m.box(0.04, 0.11, 0.006, 0.07, 0.02, 0.08, PAINT, CONCRETE, bevel=0.002)
    p.d.box(0.036, 0.114, 0.07, 0.078, 0.016, 0.084, PAINT, CONCRETE_DARK)
    p.opening("+z", 0.06, 0.085, 0.006, 0.052, 0.005, back=(METAL, STEEL), reveal=(PAINT, CONCRETE_DARK), at=0.08)
    # an overhead gantry
    for x in (-0.1, 0.1):
        p.d.bar((x, 0.006, 0.05), (x, 0.11, 0.05), 0.006, METAL, STEEL)
    p.d.bar((-0.1, 0.11, 0.05), (0.1, 0.11, 0.05), 0.006, METAL, STEEL)
    return p


def windfarm():
    return [
        turbine("turbine", -0.36, -0.34, 0.25, 0.6, 0.22, 0.3),
        turbine("turbine_b", 0.36, -0.5, -0.15, 0.5, 0.19, 1.1),
        turbine("turbine_c", 0.52, 0.22, -0.35, 0.44, 0.17, 0.75),
        substation(),
    ]


# --- windtrap -------------------------------------------------------------------------------------------------------

def spire(name, x, z, h, seed):
    """A sandstone wind-catcher: a battered square shaft with teal glass strips, a bronze louvred head and a finial."""
    p = Part(name, x, z, seed=seed)
    b0, b1 = 0.055, 0.03
    p.m.box(-b0 - 0.01, b0 + 0.01, DEEP, 0.02, -b0 - 0.01, b0 + 0.01, ASHLAR, SAND_DARK, bevel=0.003)
    p.m.box(-b0, b0, 0.02, h * 0.75, -b0, b0, ASHLAR, SAND, taper=b0 - b1, bevel=0.003)
    # teal glass strips inset down the front and right faces
    for face in ("+z", "+x"):
        p.opening(face, -0.007, 0.007, 0.06, h * 0.6, 0.006, back=(GLOW, TEAL), reveal=(METAL, BRONZE),
                  at=b0 - (b0 - b1) * 0.35)
    # the head: a wider bronze box with louvre slots on every side
    y0, y1 = h * 0.75, h * 0.95
    hb = b1 + 0.012
    p.m.box(-hb, hb, y0, y1, -hb, hb, METAL, BRONZE, bevel=0.003, top=(METAL, shade(BRONZE, 0.85)))
    for face in ("+z", "-z", "+x", "-x"):
        for k in range(5):
            yy = y0 + 0.012 + k * (y1 - y0 - 0.02) / 5
            p.opening(face, -hb + 0.014, hb - 0.014, yy, yy + 0.01, 0.01, back=(PAINT, DARK), reveal=(METAL, BRONZE),
                      at=hb)
    p.d.cylinder(0, 0, hb * 0.6, 0.0, y1, h, METAL, BRONZE, n=4, phase=math.pi / 4)
    p.d.cylinder(0, 0, 0.004, 0.004, h - 0.01, h + 0.03, GLOW, TEAL, n=6)
    return p


def condenser():
    """A domed condenser hall: a sandstone drum with an arched door, under a teal glass dome on bronze ribs."""
    p = Part("condenser", 0.4, 0.34, seed=71)
    r, h = 0.11, 0.09
    p.m.cylinder(0, 0, r + 0.012, r + 0.012, DEEP, 0.015, ASHLAR, SAND_DARK, n=16)
    p.m.cylinder(0, 0, r, r, 0.015, h, ASHLAR, SAND, n=16, caps=False)
    p.d.cylinder(0, 0, r + 0.008, r + 0.008, h - 0.006, h + 0.006, METAL, BRONZE, n=16)
    p.opening("+z", -0.025, 0.025, 0.015, 0.06, 0.02, back=(WOOD, srgb(0x5A3A22)), reveal=(ASHLAR, SAND_DARK),
              at=r - 0.004, arch=True)
    for a in (0.9, 2.2):
        with p.at(0, 0, 0, a):
            p.opening("+z", -0.01, 0.01, 0.04, 0.065, 0.015, back=(GLOW, TEAL), reveal=(ASHLAR, SAND_DARK),
                      at=r - 0.004, arch=True)
    rings = [(r * math.cos(t), h + 0.006 + r * 0.9 * math.sin(t)) for t in (0.0, 0.45, 0.9, 1.25)]
    loops = [[(math.cos(i * math.tau / 16) * rr, y, math.sin(i * math.tau / 16) * rr) for i in range(16)]
             for rr, y in rings]
    p.d.loft(loops, GLASS, srgb(0x2E8A88), cap0=False, cap1=True)
    for i in range(8):
        a = i * math.tau / 8
        for (r_a, y_a), (r_b, y_b) in zip(rings, rings[1:]):
            p.d.bar((math.cos(a) * (r_a + 0.003), y_a, math.sin(a) * (r_a + 0.003)),
                    (math.cos(a) * (r_b + 0.003), y_b, math.sin(a) * (r_b + 0.003)), 0.006, METAL, BRONZE)
    p.d.cylinder(0, 0, 0.02, 0.012, rings[-1][1] - 0.004, rings[-1][1] + 0.02, METAL, BRONZE, n=8)
    p.d.cylinder(0, 0, 0.003, 0.003, rings[-1][1] + 0.02, rings[-1][1] + 0.05, METAL, BRONZE, n=6)
    # pipes from the condenser into the ground
    p.d.tube((r - 0.01, 0.03, -0.04), (r + 0.06, 0.03, -0.06), 0.009, METAL, BRONZE, n=8)
    return p


def cistern():
    """A low sandstone cistern with a bronze lid and a teal water glow at its hatch."""
    p = Part("cistern", -0.42, 0.28, seed=73)
    r = 0.08
    p.m.cylinder(0, 0, r + 0.01, r, DEEP, 0.05, ASHLAR, SAND, n=14, top=(ASHLAR, SAND_DARK))
    p.d.cylinder(0, 0, r * 0.7, r * 0.5, 0.05, 0.07, METAL, BRONZE, n=14)
    p.d.cylinder(0, 0, r * 0.3, r * 0.3, 0.07, 0.072, GLOW, TEAL, n=10)
    p.d.box(-0.01, 0.01, 0.0, 0.045, r - 0.004, r + 0.012, METAL, BRONZE)
    return p


def windtrap():
    return [
        spire("spire", -0.38, -0.4, 0.56, 79),
        spire("spire_b", 0.14, -0.58, 0.46, 83),
        spire("spire_c", 0.54, -0.12, 0.4, 89),
        condenser(),
        cistern(),
    ]


# --- geothermal ------------------------------------------------------------------------------------------------------

# A domed hall stands at the left and its chimney at the back; two thick pipes leave the hall, dive into the ground and come up again in
# humps round the middle of the tile, where the thermal vent stands (centreRoom), so the works seem to tap it.
# Colours after concept 3, the dome a paler, cleaner copper.
GEO_COPPER = [tone(c) for c in (0xDDB49E, 0xD3A892, 0xE4C0AC)]
GEO_BLOOM = tone(0x98A3B0)        # the blue-grey bloom on the copper
GEO_COPPER_WORN = tone(0xE6C0A6)
GEO_STEEL, GEO_STEEL_WORN = tone(0x66737F), tone(0x8E9AA5)
GEO_STEEL_DARK = tone(0x46525F)
GEO_WALL, GEO_WALL_WORN = tone(0xBDB6A6), tone(0xD2CCBE)
GEO_RUST = tone(0x9C6C50)
GEO_BRICK = tone(0x86604F)
GEO_PIPE, GEO_PIPE_SHADE = tone(0xCDD2D8), tone(0xBCC3CC)
GEO_RED, GEO_RED_WORN = tone(0xB4483A), tone(0xCC6E5E)
GEO_PANE = tone(0x36434F)
GEO_GRIME = tone(0x7A6B52)
HALL = (-0.58, -0.21)  # at the left, so the vent's steam rises beside the dome and not before it
HALL_R = 0.25
STACK = (-0.287, -0.616)
PIPE_R = 0.036
PIPE_Y = 0.054  # the pipes' axis above the ground
RING_R = 0.52   # the circle the humps lie on
RIBS = 14       # of the dome


def dome_hall():
    """The round hall: a concrete drum on a steel skirt under a great ribbed copper dome, with a lean-to, a control room and
    the red flanges the pipes leave by."""
    p = Part("hall", *HALL, seed=97)
    r, wall, n = HALL_R, 0.13, RIBS * 3
    steel = lambda i, k: (PAINT, GEO_STEEL_WORN if k == 1 else GEO_STEEL)
    p.d.revolve(0, 0, [(r + 0.016, DEEP), (r + 0.016, 0.026), (r + 0.009, 0.034), (r - 0.002, 0.034)], n, steel, smooth=True)
    concrete = p.d.revolve(0, 0, [(r, y) for y in (0.03, 0.055, 0.08, 0.105, wall)], n, lambda i, k: (PAINT, shade(GEO_WALL, 0.97 + 0.05 * (i // 6 % 2))), smooth=True)
    p.d.stain(concrete, GEO_RUST, (0.024, 0.1, 0.024), amount=0.6, level=0.08, fade=(0.03, wall))
    p.d.revolve(0, 0, [(r, wall - 0.034), (r + 0.012, wall - 0.03), (r + 0.014, wall - 0.012), (r + 0.026, wall - 0.01), (r + 0.03, wall + 0.012), (r + 0.024, wall + 0.02),
                       (r - 0.002, wall + 0.022)], n, lambda i, k: (PAINT, GEO_STEEL_DARK if k < 2 else GEO_STEEL_WORN if k == 4 else GEO_STEEL), smooth=True)
    # the dome
    rise = lambda t: ((r + 0.006) * math.cos(t), wall + 0.012 + 0.172 * math.sin(t))
    angles = [1.27 * k / 9 for k in range(10)]
    dome = p.d.revolve(0, 0, [rise(t) for t in angles], n, lambda i, k: (PAINT, shade(GEO_COPPER[(i // 3 + k // 3) % 3], 0.96 + 0.08 * ((i // 3 * 5 + k // 3 * 3) % 4) / 3)), smooth=True)
    p.d.stain(dome, GEO_BLOOM, (0.05, 0.08, 0.05), amount=0.75, level=0.0)
    p.d.stain(dome, GEO_RUST, (0.05, 0.12, 0.05), amount=0.18, level=0.14, seed=3)
    for i in range(RIBS):
        a = i * math.tau / RIBS
        path = [(math.cos(a) * q[0], q[1], math.sin(a) * q[0]) for q in (rise(1.27 * k / 5) for k in range(6))]
        for k, (q, nxt) in enumerate(zip(path, path[1:])):
            p.d.bar(q, nxt, 0.0115, PAINT, GEO_STEEL if k % 2 else shade(GEO_STEEL, 1.1), h=0.017)
    top = rise(angles[-1])[1]
    p.d.revolve(0, 0, [(0.076, top - 0.006), (0.078, top + 0.006), (0.07, top + 0.013), (0.062, top + 0.013)], 28, steel, smooth=True)
    p.d.revolve(0, 0, [(0.064, top + 0.01), (0.034, top + 0.03), (0.012, top + 0.04), (0.012, top + 0.052), (0.0, top + 0.056)], 28,
                lambda i, k: (PAINT, GEO_STEEL if k > 1 else GEO_COPPER[i // 4 % 3]), smooth=True)
    # the lean-to at the left: a wide louvred opening under a strip-seamed copper roof
    with p.at(yaw=LEAN_TO):
        shed(p, 0.074, r + 0.075, 0.105, 0.07, GEO_COPPER[1], 5, opening=(0.056, 0.022, 0.06))
    # the control room by the front pipe, with a roller door
    with p.at(yaw=CONTROL_ROOM):
        shed(p, 0.056, r + 0.075, 0.115, 0.088, GEO_STEEL, 0, opening=(0.036, 0.002, 0.066))
    # two short vent pipes
    for a in VENT_PIPES:
        with p.at(yaw=a):
            p.d.sweep([(0, 0.055, r - 0.02), (0, 0.055, r + 0.018), (0, 0.048, r + 0.033), (0, 0.034, r + 0.04), (0, -0.08, r + 0.04)], 0.0125, PAINT, GEO_STEEL_DARK, n=12, smooth=True)
    for run in (RUN_RIGHT, RUN_FRONT):  # the flanges
        (x0, _, z0), (x1, _, z1) = run[0], run[1]
        d = math.hypot(x1 - x0, z1 - z0)
        ux, uz = (x1 - x0) / d, (z1 - z0) / d
        x0, z0 = x0 - HALL[0], z0 - HALL[1]
        for a, b, ra, rb, rgb in ((-0.05, 0.022, 0.062, 0.062, GEO_RED), (0.022, 0.027, 0.062, 0.057, GEO_RED_WORN), (0.027, 0.036, 0.047, 0.047, GEO_STEEL_DARK)):
            p.d.smooth(p.d.tube((x0 + ux * a, PIPE_Y, z0 + uz * a), (x0 + ux * b, PIPE_Y, z0 + uz * b), ra, PAINT, rgb, n=26, r_end=rb))
    return p.weather(vary=0.12, size=0.1, foot=0.045, grime=GEO_GRIME, dirt=0.5, fill=2.6)


LEAN_TO, CONTROL_ROOM, VENT_PIPES = -0.92, -0.3, (0.56, 0.68)  # where they stand round the hall (0 faces the front)


def shed(p, half, front, back_y, front_y, roof, seams, opening):
    """A small block against the hall's wall, looking along +Z: concrete walls under a slanting roof from height back_y down
    to front_y at front, and a louvred opening (its half width, foot and head)."""
    w, y0, y1 = opening
    back = HALL_R * 0.86
    side = [(back, DEEP), (front, DEEP), (front, front_y - 0.004), (back, back_y - 0.004)]
    for s in (-1, 1):
        p.d.facet([(s * half, y, z) for z, y in side], (s, 0, 0), PAINT, GEO_WALL)
    for u0, u1, a, b in ((-half, -w, DEEP, front_y - 0.004), (w, half, DEEP, front_y - 0.004), (-w, w, y1, front_y - 0.004), (-w, w, DEEP, y0)):
        p.d.facet([(u0, a, front), (u1, a, front), (u1, b, front), (u0, b, front)], (0, 0, 1), PAINT, GEO_WALL)
    p.d.facet([(-w, y0, front - 0.012), (w, y0, front - 0.012), (w, y1, front - 0.012), (-w, y1, front - 0.012)], (0, 0, 1), PAINT, GEO_PANE)
    for s in (-1, 1):
        p.d.slab(*sorted((s * w, s * (w + 0.008))), y0, y1 + 0.008, front - 0.012, front + 0.005, PAINT, GEO_WALL_WORN, bevel=0.002)
    p.d.slab(-w, w, y1, y1 + 0.008, front - 0.012, front + 0.005, PAINT, GEO_WALL_WORN, bevel=0.002)
    slats = 5
    for k in range(slats):
        y = y0 + (y1 - y0) * (k + 0.5) / slats
        p.d.block((-w, y, front - 0.007), (w, y, front - 0.007), 0.006, (y1 - y0) / slats * 0.86, PAINT, shade(GEO_STEEL, 0.85 + 0.12 * (k % 2)), bevel=0.0015, up=(0, 0.93, -0.36))
    # the roof, in strips
    over, z0, z1 = 0.012, back, front + 0.02
    drop = (back_y - front_y) / (front - back)
    a, b = back_y + 0.004, back_y + 0.004 - drop * (z1 - z0)
    strips = max(3, seams)
    for k in range(strips):
        u = -half - over + 2 * (half + over) * (k + 0.5) / strips
        p.d.block((u, a, z0), (u, b, z1), 2 * (half + over) / strips - 0.0005, 0.012, PAINT, shade(roof, 0.94 + 0.1 * (k * 2 % 3) / 2), bevel=0.0025, edge=shade(roof, 1.25), long=0.05)
        if seams and k:
            v = u - (half + over) / strips
            p.d.bar((v, a + 0.007, z0), (v, b + 0.007, z1 + 0.001), 0.007, PAINT, GEO_STEEL, h=0.007)


def dive(at, inward, down=0.05, steps=4):
    """The bend of a pipe running along its heading (inward, a unit (x, z)) into the ground at (x, z) point at, from the
    level run to below the surface."""
    b = PIPE_Y
    x, z = at[0] - inward[0] * b, at[1] - inward[1] * b
    bend = [(x + inward[0] * b * math.sin(t), PIPE_Y - b * (1 - math.cos(t)), z + inward[1] * b * math.sin(t))
            for t in (k * math.pi / 2 / steps for k in range(steps + 1))]
    return bend + [(at[0], -down, at[1])]


def ring_point(degrees, r=RING_R):
    a = math.radians(degrees)
    return math.cos(a) * r, math.sin(a) * r


def ring_heading(degrees, sign, lean=0.0):
    """The way round the ring at an angle (sign 1 toward +Z from +X), leaning in toward the vent by lean."""
    a = math.radians(degrees)
    x, z = -math.sin(a) * sign - math.cos(a) * lean, math.cos(a) * sign - math.sin(a) * lean
    d = math.hypot(x, z)
    return x / d, z / d


def hump(a0, a1):
    """A pipe out of the ground at angle a0 of the ring, round it and down again at a1, its ends leaning toward the vent."""
    steps = max(2, round((a1 - a0) / 12))
    middle = [(x, PIPE_Y, z) for x, z in (ring_point(a0 + (a1 - a0) * k / steps) for k in range(steps + 1))]

    def end(a, sign):
        h = ring_heading(a, sign, 0.35)
        x, z = ring_point(a)
        return dive((x + h[0] * (PIPE_R + PIPE_Y + 0.02), z + h[1] * (PIPE_R + PIPE_Y + 0.02)), h)
    return list(reversed(end(a0, -1))) + middle + end(a1, 1)


def leave(angle, via, to, heading):
    """A pipe from the hall's wall at angle (degrees) past the (x, z) points via, into the ground at to."""
    a = math.radians(angle)
    start = (HALL[0] + math.cos(a) * HALL_R * 0.97, HALL[1] + math.sin(a) * HALL_R * 0.97)
    return [(x, PIPE_Y, z) for x, z in (start, *via)] + dive(to, heading)


# Both leave the wall where the ring runs through it, and follow the ring: one round the back, one to the front.
RUN_RIGHT = leave(-38, [ring_point(a) for a in (240, 250, 261, 272)], ring_point(289), ring_heading(289, 1, 0.2))
RUN_FRONT = leave(77, [ring_point(a) for a in (161, 154)], ring_point(137), ring_heading(137, -1, 0.2))
HUMPS = [hump(-18, 20), hump(64, 104)]


def tap_pipes():
    """The pipes, one contoured part: every point keeps its height over the ground under it, so they follow a slope."""
    p = Part("contour_pipes", seed=103)
    n = 16
    for run in (RUN_RIGHT, RUN_FRONT, *HUMPS):
        p.d.sweep(run, PIPE_R, PAINT, lambda i, k: GEO_PIPE_SHADE if (i // 2) % 2 else GEO_PIPE, n=n, smooth=True)
        level = [i for i, q in enumerate(run) if abs(q[1] - PIPE_Y) < 1e-6]
        inner = level[1:-1] if run in HUMPS else level[2:-1]
        for i in inner[::max(1, len(inner) // 2)]:  # steel bands, each on a saddle
            q, nxt = run[i], run[i + 1]
            d = math.hypot(nxt[0] - q[0], nxt[2] - q[2])
            u = (nxt[0] - q[0]) / d, (nxt[2] - q[2]) / d
            at = lambda k, y=PIPE_Y: (q[0] + u[0] * k, y, q[2] + u[1] * k)
            for a, b, ra, rb, rgb in ((-0.011, -0.008, 0.001, 0.0065, GEO_STEEL_WORN), (-0.008, 0.008, 0.0065, 0.0065, GEO_STEEL), (0.008, 0.011, 0.0065, 0.001, GEO_STEEL_WORN)):
                p.d.smooth(p.d.tube(at(a), at(b), PIPE_R + ra, PAINT, rgb, n=n, r_end=PIPE_R + rb, caps=False))
            side = -u[1], u[0]
            for s in (-1, 1):
                foot = lambda y, k: (q[0] + side[0] * s * k, y, q[2] + side[1] * s * k)
                p.d.bar(foot(-0.05, 0.024), foot(PIPE_Y - 0.012, 0.03), 0.016, PAINT, GEO_STEEL)
    return p.weather(vary=0.1, size=0.09, foot=0.03, grime=GEO_GRIME, dirt=0.4, fill=2.0)


def pipe_mouths():
    """A concrete collar at each place a pipe meets the ground, a part of its own, so it has the worked earth round it."""
    spots = [RUN_RIGHT[-1], RUN_FRONT[-1]] + [hump_[k] for hump_ in HUMPS for k in (0, -1)]
    parts = []
    for i, (x, _, z) in enumerate(spots):
        p = Part(f"mouth_{i}", x, z, seed=111 + i)
        p.d.revolve(0, 0, [(PIPE_R + 0.02, FOOT), (PIPE_R + 0.02, 0.01), (PIPE_R + 0.013, 0.017), (PIPE_R - 0.004, 0.017)], 22,
                    lambda i, k: (PAINT, GEO_WALL_WORN if k else GEO_WALL), smooth=True)
        parts.append(p.weather(vary=0.15, size=0.05, fill=2.4))
    return parts


STACK_H = 0.6


def chimney_stack():
    """The chimney: a rusty drum on a steel foot, a tapering concrete shaft hooped with steel, a copper lip, and a pipe
    climbing its side."""
    p = Part("stack", *STACK, seed=101)
    n = 24
    p.d.revolve(0, 0, [(0.086, DEEP), (0.086, 0.018), (0.08, 0.026), (0.074, 0.026)], n, lambda i, k: (PAINT, GEO_STEEL_WORN if k == 1 else GEO_STEEL), smooth=True)
    drum = p.d.revolve(0, 0, [(0.075, 0.02), (0.074, 0.055), (0.073, 0.09), (0.067, 0.097), (0.05, 0.1)], n, lambda i, k: (PAINT, shade(GEO_BRICK, 1.25 if k == 2 else 0.95 + 0.08 * (i // 7 % 2))), smooth=True)
    p.d.stain(drum, GEO_RUST, (0.03, 0.05, 0.03), amount=0.6, level=0.0)
    girth = lambda y: 0.052 - 0.015 * (y - 0.09) / (STACK_H - 0.09)
    levels = [0.095, 0.17, 0.25, 0.33, 0.41, 0.49]
    shaft = p.d.revolve(0, 0, [(girth(y), y) for y in levels], n, lambda i, k: (PAINT, shade(GEO_WALL, 0.95 + 0.07 * (k % 2))), smooth=True)
    p.d.stain(shaft, GEO_RUST, (0.02, 0.1, 0.02), amount=0.55, level=0.08)
    lip = p.d.revolve(0, 0, [(girth(0.49), 0.49), (girth(0.54), 0.54), (girth(STACK_H) + 0.001, STACK_H - 0.004), (girth(STACK_H) - 0.003, STACK_H), (girth(STACK_H) - 0.011, STACK_H),
                              (girth(STACK_H) - 0.012, STACK_H - 0.05)], n, lambda i, k: (PAINT, GEO_COPPER_WORN if k in (2, 3) else DARK if k == 4 else GEO_COPPER[1]), smooth=True)
    p.d.stain(lip[:3 * n], GEO_BRICK, (0.025, 0.04, 0.025), amount=0.5, level=0.0)
    p.d.revolve(0, 0, [(0.03, STACK_H - 0.045), (0.0, STACK_H - 0.045)], n, lambda i, k: (PAINT, DARK))
    for y, stout in ((0.125, 0.5), (0.22, 1), (0.36, 0.6), (0.49, 0.6), (0.555, 1)):
        g, h = girth(y), 0.009 * (0.6 + 0.4 * stout)
        p.d.revolve(0, 0, [(g, y - h), (g + 0.006 * stout + 0.001, y - h * 0.7), (g + 0.006 * stout + 0.001, y + h * 0.7), (g, y + h)], n, lambda i, k: (PAINT, GEO_STEEL_WORN if k == 2 else GEO_STEEL), smooth=True)
    x, z = -0.066, 0.022
    p.d.sweep([(x - 0.012, -0.08, z), (x - 0.014, 0.1, z), (x - 0.012, 0.125, z), (x + 0.002, 0.15, z), (x + 0.002, 0.52, z), (x + 0.008, 0.53, z), (-0.03, 0.532, 0.01)], 0.0075, PAINT,
              GEO_STEEL_DARK, n=10, smooth=True)
    for y in (0.22, 0.36, 0.47):
        p.d.bar((x - 0.006, y, z), (-0.03, y, 0.01), 0.011, PAINT, GEO_STEEL)
    return p.weather(vary=0.12, size=0.08, foot=0.05, grime=GEO_GRIME, dirt=0.4, fill=2.6)


def geothermal():
    return [dome_hall(), chimney_stack(), tap_pipes(), *pipe_mouths()]


GEOTHERMAL = {
    "lean": 0.0085,
    "centreRoom": 0.34,
    "effects": [{"kind": "steam", "at": [STACK[0], STACK_H, STACK[1]], "radius": 0.07, "height": 0.26}],
}

# --- oil well ----------------------------------------------------------------------------------------------------------

# One pumpjack, after concept 1 of docs/resource-concepts/improvement_improvement_well, in units of its skid's length. It
# stands where the oil pit was, which is no longer drawn (WELL): what shows of the oil is a leak at the wellhead.
PUMP_YELLOW = tone(0xDDB04A)
PUMP_YELLOW_WORN = tone(0xEBCB7C)
PUMP_STEEL = tone(0x525F6C)
PUMP_STEEL_WORN = tone(0x74818D)
PUMP_DARK = tone(0x4A5058)
PUMP_DARK_WORN = tone(0x6E767E)
PUMP_PANEL = tone(0x58646F)
PUMP_GREY = tone(0x9C9C9A)
PUMP_GREY_WORN = tone(0xB9B8B2)
PUMP_PIPE = tone(0xA6A7A5)
PUMP_GRIME = tone(0x6B5A48)
PUMP_OIL = tone(0x17130F)
PUMP_SCALE = 0.75
WELL_SCALE = 0.98         # how much smaller than modelled the whole well is drawn, to keep to the size limits (docs/MAP-MODELS.md)
PUMP_AT, PUMP_YAW = (0.05, -0.05), 0.52
PUMP_MIDDLE = 0.2         # the A-frame stands this far ahead (-X) of the pump's own origin
OUTLETS = 0.5            # how far the wellhead's two pipes are turned from square to the pump, so both show
OUTLET_Y, OUTLET_R, OUTLET_BEND = 0.105, 0.031, 0.075  # the pipes' height and bore, and the bend that takes them down
LEAK = 0.25               # how far out the leaking pipe comes down
PIVOT = 0.85              # the beam's bearing above the ground
HEAD_R = 0.5              # the horsehead's face curves round the bearing at this radius, so the rod hangs straight
BEAM_TILT = -0.26         # the beam's tail hangs low, the head is up


def round_outline(circles, n=14):
    """The outline round two circles (x, y, r) joined by straight sides, as a belt guard has."""
    (ax, ay, ar), (bx, by, br) = circles
    along = math.atan2(by - ay, bx - ax)
    lean = math.acos((ar - br) / math.hypot(bx - ax, by - ay))
    first = [along + lean + (math.tau - 2 * lean) * k / n for k in range(n + 1)]
    second = [along - lean + 2 * lean * k / n for k in range(n + 1)]
    return ([(ax + math.cos(a) * ar, ay + math.sin(a) * ar) for a in first]
            + [(bx + math.cos(a) * br, by + math.sin(a) * br) for a in second])


def horsehead(p):
    """The curved head at the beam's front, in the beam's own frame: a yellow plate whose face carries two cable grooves,
    its sides cut by four dark pockets."""
    arc = [(-HEAD_R * math.cos(a), HEAD_R * math.sin(a)) for a in (-0.62 + 1.4 * k / 12 for k in range(13))]
    back = [(-0.3, 0.33), (-0.272, 0.075), (-0.272, -0.07), (-0.315, -0.095), (-0.375, -0.265)]
    half = 0.078
    p.m.plate(arc + back, -half, half, PAINT, PUMP_YELLOW, bevel=0.009, edge=PUMP_YELLOW_WORN)
    pockets = ([(-0.4, 0.21), (-0.335, 0.285), (-0.318, 0.16), (-0.355, 0.135)],
               [(-0.447, 0.105), (-0.392, 0.112), (-0.392, -0.02), (-0.452, -0.03)],
               [(-0.45, -0.07), (-0.362, -0.082), (-0.402, -0.225), (-0.42, -0.232)],
               [(-0.35, 0.085), (-0.3, 0.095), (-0.3, -0.055), (-0.345, -0.05)])
    for outline in pockets:
        for s in (-1, 1):
            z0, z1 = sorted((s * (half - 0.024), s * (half + 0.05)))
            p.cut.plate(outline, z0, z1, PAINT, PUMP_YELLOW, bevel=0.0005, face=PUMP_PANEL)
    for z in (-0.03, 0.03):  # the grooves, and the cables lying in them
        outer = [(-(HEAD_R + 0.03) * math.cos(a), (HEAD_R + 0.03) * math.sin(a)) for a in (-0.8 + 1.7 * k / 12 for k in range(13))]
        inner = [(x * (HEAD_R - 0.02) / (HEAD_R + 0.03), y * (HEAD_R - 0.02) / (HEAD_R + 0.03)) for x, y in reversed(outer)]
        p.cut.plate(outer + inner, z - 0.013, z + 0.013, PAINT, PUMP_PANEL, bevel=0.0005)
        cable = [(-(HEAD_R - 0.007) * math.cos(a), (HEAD_R - 0.007) * math.sin(a), z)
                 for a in (BEAM_TILT + (0.76 - BEAM_TILT) * k / 12 for k in range(13))]
        p.d.sweep(cable, 0.0115, PAINT, PUMP_STEEL, n=8, smooth=True)


def walking_beam(p):
    """The beam: a deep web sunk between two flanges, closed by an end plate, with the bearings under it."""
    x0, x1, top, low, z = -0.285, 0.545, 0.075, -0.065, 0.05
    p.d.block((x0, 0.005, 0), (x1 - 0.01, 0.005, 0), 0.056, top - low - 0.03, PAINT, shade(PUMP_YELLOW, 0.9), bevel=0.002, long=0.12)
    for y in (top - 0.012, low + 0.012):
        p.d.block((x0, y, 0), (x1, y, 0), 2 * z, 0.026, PAINT, PUMP_YELLOW, bevel=0.005, edge=PUMP_YELLOW_WORN, long=0.12)
    p.d.block((x1 - 0.022, 0.005, 0), (x1, 0.005, 0), 2 * z, top - low, PAINT, PUMP_YELLOW, bevel=0.005, edge=PUMP_YELLOW_WORN)
    p.d.tube((0.455, low - 0.028, -0.075), (0.455, low - 0.028, 0.075), 0.036, PAINT, PUMP_DARK, n=24)
    p.d.tube((0.455, low - 0.028, -0.082), (0.455, low - 0.028, 0.082), 0.02, PAINT, PUMP_GREY, n=16)


def a_frame(p):
    """Four stout splayed legs tied at two heights, a cap plate, and the bearing the beam rocks on."""
    cap = PIVOT - 0.105

    def leg(sx, sz, y):
        t = y / cap
        return sx * (0.2 + (0.062 - 0.2) * t), y, sz * (0.135 + (0.052 - 0.135) * t)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.d.block(leg(sx, sz, -0.12), leg(sx, sz, cap), 0.05, 0.05, PAINT, PUMP_STEEL, bevel=0.006, edge=PUMP_STEEL_WORN, long=0.14,
                      up=(1, 0, 0), taper=0.92)
    for y, w in ((0.23, 0.036), (0.47, 0.032)):
        for s in (-1, 1):
            p.d.block(leg(-1, s, y), leg(1, s, y), w, w, PAINT, PUMP_STEEL, bevel=0.004, edge=PUMP_STEEL_WORN, long=0.12)
            p.d.block(leg(s, -1, y), leg(s, 1, y), w, w, PAINT, PUMP_STEEL, bevel=0.004, edge=PUMP_STEEL_WORN, long=0.12)
    p.d.slab(-0.098, 0.098, cap - 0.012, cap + 0.02, -0.09, 0.09, PAINT, PUMP_GREY, bevel=0.006, edge=PUMP_GREY_WORN)
    foot = cap + 0.02
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.056, s * 0.082))
        lug = [(-0.062, foot), (0.062, foot)] + [(math.cos(a) * 0.043, PIVOT - 0.02 + math.sin(a) * 0.043)
                                                 for a in (0.2 + (math.pi - 0.4) * k / 10 for k in range(11))]
        p.d.plate(lug, z0, z1, PAINT, PUMP_DARK, bevel=0.005, edge=PUMP_DARK_WORN)
        p.d.tube((0, PIVOT - 0.02, s * 0.08), (0, PIVOT - 0.02, s * 0.094), 0.024, PAINT, PUMP_GREY_WORN, n=20)
    p.d.tube((0, PIVOT - 0.02, -0.06), (0, PIVOT - 0.02, 0.06), 0.02, PAINT, PUMP_DARK, n=16)


CRANK = (0.375, 0.2)


def drive(p):
    """Behind the A-frame: the gearbox, the cranks with their stepped yellow counterweights, the two arms up to the beam's
    tail, the belt guard and the motor on its bed."""
    cx, cy = CRANK
    box = [(cx - 0.12, -0.1), (cx - 0.125, 0.19), (cx - 0.07, 0.3), (cx + 0.04, 0.325), (cx + 0.105, 0.27), (cx + 0.115, -0.1)]
    p.d.plate(box, -0.088, 0.088, PAINT, PUMP_DARK, bevel=0.014, edge=PUMP_DARK_WORN, face=shade(PUMP_DARK, 0.92))
    p.d.slab(cx - 0.05, cx + 0.03, 0.31, 0.342, -0.04, 0.04, PAINT, PUMP_DARK, bevel=0.008, edge=PUMP_DARK_WORN)
    # the counterweight: a crank bar with a wing low to the front and a wing high to the back
    weight = [(-0.036, -0.105), (0.04, -0.105), (0.04, -0.045), (0.11, -0.012), (0.168, 0.045), (0.172, 0.088), (0.125, 0.1),
              (0.036, 0.058), (0.036, 0.125), (-0.036, 0.108), (-0.036, 0.03), (-0.15, -0.026), (-0.158, -0.052), (-0.095, -0.098)]
    tail = (0.455 * math.cos(BEAM_TILT) + 0.093 * math.sin(BEAM_TILT), PIVOT + 0.455 * math.sin(BEAM_TILT) - 0.093 * math.cos(BEAM_TILT))
    beam_y = tail[1] - 0.052
    p.d.block((tail[0], beam_y, -0.205), (tail[0], beam_y, 0.205), 0.052, 0.058, PAINT, PUMP_STEEL, bevel=0.006, edge=PUMP_STEEL_WORN, long=0.1)
    p.d.tube((cx, cy, -0.2), (cx, cy, 0.2), 0.03, PAINT, PUMP_GREY, n=20)
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.112, s * 0.166))
        p.d.plate([(cx + x, cy + y) for x, y in weight], z0, z1, PAINT, PUMP_YELLOW, bevel=0.007, edge=PUMP_YELLOW_WORN)
        for x, y in ((-0.092, -0.052), (0.1, 0.052)):
            p.d.slab(cx + x - 0.014, cx + x + 0.014, cy + y - 0.016, cy + y + 0.016, *sorted((s * 0.164, s * 0.173)), PAINT,
                     shade(PUMP_YELLOW, 0.7), bevel=0.003)
        pin = (cx + 0.012, cy - 0.052, s * 0.194)
        p.d.block(pin, (tail[0], beam_y - 0.02, s * 0.19), 0.036, 0.042, PAINT, PUMP_STEEL, bevel=0.005, edge=PUMP_STEEL_WORN, long=0.12, up=(1, 0, 0))
        p.d.block((pin[0], pin[1] - 0.035, pin[2]), (pin[0], pin[1] + 0.028, pin[2]), 0.056, 0.06, PAINT, PUMP_DARK, bevel=0.006,
                  edge=PUMP_DARK_WORN, up=(1, 0, 0))
    # motor and belt guard
    mx, my = 0.67, 0.165
    p.d.slab(mx - 0.085, mx + 0.085, -0.17, 0.092, -0.115, 0.115, PAINT, shade(PUMP_STEEL, 0.85), bevel=0.007, edge=PUMP_STEEL_WORN)
    p.d.revolve_z(mx, my, [(0.0, -0.112), (0.045, -0.108), (0.066, -0.092), (0.066, 0.02), (0.05, 0.026), (0.0, 0.026)], 26, PAINT,
                  lambda i, k: PUMP_STEEL if i % 2 else shade(PUMP_STEEL, 0.86))
    p.d.slab(mx - 0.05, mx + 0.05, my + 0.045, my + 0.1, -0.085, 0.0, PAINT, tone(0x73879B), bevel=0.012, edge=PUMP_STEEL_WORN)
    p.d.plate(round_outline([(cx + 0.03, 0.235, 0.09), (mx, my, 0.066)]), 0.03, 0.078, PAINT, PUMP_DARK, bevel=0.007,
              edge=PUMP_DARK_WORN, face=shade(PUMP_DARK, 0.95))
    p.d.tube((mx, my, 0.07), (mx, my, 0.092), 0.046, PAINT, PUMP_GREY, n=24)
    p.d.tube((mx, my, 0.09), (mx, my, 0.108), 0.017, PAINT, PUMP_DARK, n=12)


def pumpjack():
    p = Part("pumpjack", *PUMP_AT, PUMP_YAW, seed=5, scale=PUMP_SCALE)
    with p.at(x=-PUMP_MIDDLE):
        pump_skid(p)
        a_frame(p)
        drive(p)
        with p.at(y=PIVOT, roll=BEAM_TILT):
            horsehead(p)
            walking_beam(p)
        # the cables down to the carrier bar, and the polished rod into the wellhead
        for z in (-0.03, 0.03):
            p.d.sweep([(-HEAD_R + 0.007, PIVOT + 0.02, z), (-HEAD_R + 0.007, 0.55, z)], 0.0115, PAINT, PUMP_STEEL, n=8, smooth=True)
        p.d.slab(-HEAD_R - 0.02, -HEAD_R + 0.034, 0.52, 0.565, -0.062, 0.062, PAINT, PUMP_GREY, bevel=0.006, edge=PUMP_GREY_WORN)
        p.d.tube((-HEAD_R + 0.007, 0.53, 0), (-HEAD_R + 0.007, 0.05, 0), 0.0135, PAINT, PUMP_GREY, n=12)
    return p.weather(vary=0.13, size=0.1, foot=0.1, grime=PUMP_GRIME, dirt=0.55, fill=3.2)


def pump_skid(p):
    """The frame the pump stands on: two straight broad beams tied across, deep enough to stay in the ground on a slope."""
    for s in (-1, 1):
        p.d.slab(-0.245, 0.79, -0.26, 0.05, s * 0.13 - 0.043, s * 0.13 + 0.043, PAINT, PUMP_GREY, bevel=0.008, edge=PUMP_GREY_WORN, long=0.09)
    for x, w in ((-0.2, 0.09), (0.21, 0.08), (0.54, 0.08), (0.745, 0.09)):
        p.d.slab(x - w / 2, x + w / 2, -0.2, 0.042, -0.09, 0.09, PAINT, shade(PUMP_GREY, 0.88), bevel=0.006, edge=PUMP_GREY_WORN, long=0.07)


def wellhead_spot():
    """Where the wellhead stands: under the horsehead's cables."""
    reach = (-PUMP_MIDDLE - HEAD_R + 0.007) * PUMP_SCALE
    return PUMP_AT[0] + reach * math.cos(PUMP_YAW), PUMP_AT[1] - reach * math.sin(PUMP_YAW)


def wellhead():
    """The wellhead the rod works in: a bolted flange on a steel body, a pipe to either side that bends into the ground, and a
    valve with a hand wheel."""
    p = Part("wellhead", *wellhead_spot(), PUMP_YAW, seed=9, scale=PUMP_SCALE)
    colours = [PUMP_STEEL, PUMP_STEEL_WORN, PUMP_STEEL, PUMP_STEEL, PUMP_GREY, PUMP_GREY, PUMP_GREY_WORN, PUMP_GREY]
    p.d.revolve(0, 0, [(0.078, -0.09), (0.078, 0.026), (0.072, 0.034), (0.05, 0.034), (0.05, 0.166), (0.076, 0.166), (0.076, 0.205),
                       (0.07, 0.212), (0.0, 0.212)], 24, lambda i, k: (PAINT, colours[k]), smooth=True)
    for i in range(8):
        a = (i + 0.5) * math.tau / 8
        p.d.cylinder(math.cos(a) * 0.056, math.sin(a) * 0.056, 0.0105, 0.0095, 0.21, 0.222, PAINT, PUMP_GREY_WORN, n=6)
    p.d.cylinder(0, 0, 0.033, 0.031, 0.21, 0.252, PAINT, PUMP_GREY, n=6, top=(PAINT, PUMP_GREY_WORN))
    with p.at(yaw=OUTLETS):
        for s, reach in ((1, LEAK), (-1, 0.27)):
            r, bend, y = OUTLET_R, OUTLET_BEND, OUTLET_Y
            run = [(0, y, s * 0.03), (0, y, s * (reach - bend))]
            run += [(0, y - bend * (1 - math.cos(t)), s * (reach - bend + bend * math.sin(t))) for t in (math.pi / 2 * k / 6 for k in range(1, 7))]
            p.d.sweep(run + [(0, -0.09, s * reach)], r, PAINT, PUMP_PIPE, n=18, smooth=True)
            for z0, z1, rr in ((0.055, 0.085, 0.045), (reach - bend - 0.022, reach - bend, 0.039)):
                p.d.tube((0, y, s * z0), (0, y, s * z1), rr, PAINT, PUMP_GREY, n=6 if rr > 0.04 else 18)
            p.d.revolve(0, s * reach, [(0.054, -0.09), (0.054, 0.012), (0.047, 0.02), (0.03, 0.02)], 18, lambda i, k: (PAINT, PUMP_GREY_WORN if k == 1 else PUMP_GREY), smooth=True)
        z = 0.125
        p.d.revolve(0, z, [(0.024, 0.1), (0.024, 0.15), (0.012, 0.156), (0.012, 0.185), (0.0, 0.187)], 12, lambda i, k: (PAINT, PUMP_GREY))
        p.d.hoop((0, 0.182, z), 0.045, 0.0085, PAINT, PUMP_GREY_WORN, n=24, m=8)
        for i in range(2):
            a = math.pi / 4 + i * math.pi / 2
            x, dz = math.cos(a) * 0.043, math.sin(a) * 0.043
            p.d.tube((-x, 0.182, z - dz), (x, 0.182, z + dz), 0.006, PAINT, PUMP_GREY_WORN, n=6)
    return p.weather(vary=0.14, size=0.05, foot=0.06, grime=PUMP_GRIME, dirt=0.35, fill=3.2)


def leak():
    """Oil weeping from the coupling before the front pipe's bend: a wet collar round it, two runs down the bend and the pipe,
    and a thread that drips off it to the ground."""
    p = Part("nodecal_leak", *wellhead_spot(), PUMP_YAW, seed=11, scale=PUMP_SCALE)
    r, bend, y = OUTLET_R, OUTLET_BEND, OUTLET_Y
    z0 = LEAK - bend

    def on_pipe(t, side, out=0.0):
        """A point on the pipe's outside: t from 0 at the coupling to 1 at the bend's end and on down to 2 at the
        ground, side the angle round it from its top."""
        a = min(t, 1) * math.pi / 2
        cy, cz = y - bend * (1 - math.cos(a)), z0 + bend * math.sin(a)
        if t > 1:
            cy -= (t - 1) * (y - bend + 0.004)
        up, off = math.cos(side) * (r + out), math.sin(side) * (r + out)
        return off, cy + up * math.cos(a), cz + up * math.sin(a)
    with p.at(yaw=OUTLETS):
        p.d.tube((0, y, z0 - 0.006), (0, y, z0 + 0.012), r + 0.0045, GLASS, PUMP_OIL, n=20)
        for side, end, wide in ((0.5, 2.0, 0.0135), (-0.5, 1.35, 0.01)):
            steps = 14
            run = [on_pipe(end * k / steps, side + 0.1 * math.sin(k * 0.6 + side * 5), -0.003) for k in range(steps + 1)]
            # Uneven, and swollen into a drop where it ends.
            p.d.sweep(run, lambda i, w=wide: w * (0.9 + 0.12 * math.sin(i * 0.9 + w * 900)) * (1.35 if i == steps - 1 else 0.6 if i == steps else 1),
                      GLASS, PUMP_OIL, n=10, smooth=True)
        x, z = 0.004, z0 - 0.002
        p.d.sweep([(x, y - r + 0.004, z), (x, y - r - 0.01, z), (x, y - r - 0.03, z + 0.001), (x, 0.03, z), (x, -0.03, z)],
                  lambda i: (0.015, 0.011, 0.0065, 0.0055, 0.009)[i], GLASS, PUMP_OIL, n=8, smooth=True)
    return p


def leak_spot():
    """The middle of the ground the leak has soaked, on the well as drawn: between the drip and the pipe's foot, a little out from them."""
    x, z = wellhead_spot()
    turn, out = PUMP_YAW + OUTLETS, (LEAK + 0.02) * PUMP_SCALE
    return [round((x + math.sin(turn) * out) * WELL_SCALE, 4), 0, round((z + math.cos(turn) * out) * WELL_SCALE, 4)]


def oil_well():
    return [pumpjack(), wellhead(), leak()]


# The pit the well has tapped is gone; what leaks soaks into the ground (ImprovementRenderer.Effects.cs).
WELL = {
    "lean": 0,
    "scale": WELL_SCALE,
    "resources": {"world:oil": {"hidden": True}},
    "effects": [{"kind": "stain", "at": leak_spot(), "radius": 0.25, "height": 1, "where": "land"}],
}


MODELS = {
    "improvement_improvement_well": (oil_well, "tile", WELL),
    "improvement_improvement_groundwater_well": (groundwater_well, "tile", {"lean": 0}),
    "improvement_improvement_workshop": (smithy.workshop, "tile", {"lean": 0}),
    "improvement_improvement_3factory": (factories.industry, "tile", {"lean": 0}),
    "improvement_improvement_5factory": (factories.industrial_complex, "tile", {"lean": 0}),
    "improvement_improvement_watermill": (watermill, "tile", {"faceRiver": True, "scale": 0.95}),
    "improvement_improvement_windmill": windmill,
    "improvement_improvement_desertwindmill": windfarm,
    "improvement_improvement_windtrap": windtrap,
    "improvement_improvement_geothermal_borehole": (geothermal, "tile", GEOTHERMAL),
}
