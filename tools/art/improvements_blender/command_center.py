"""The Command Center, after the approved concept in docs/resource-concepts/improvement_improvement_future_bunker (muse2 of
24 December, top left): a hexagonal ring of thick sloped armour walls with an open gateway at the front, a large command
blockhouse with a radar dish built into the back, and a chunky gun turret on each front side corner.

The ring lies as the tile's hexagon does (pointy top, Ariel.Hex): corners to the front and back and every 60 degrees from
there, sides parallel to the tile's edges. The scene extra gridAligned keeps the game from turning it at random, as it
turns other improvements. The gateway is an opening at the front corner, the blockhouse sits over the back corner, and the
turrets stand on the corners either side of the gateway.

It is a defensive tile: the game draws a unit on the tile's middle, and a large one may overlap the buildings. Every length of
wall is a part of its own, so each sits on its own piece of a slope. The dish (radar_dish) and the turret heads
(turret_head_1 on the left, 2 on the right) are parts of their own, each with its origin on the upright it turns about, and
each head's guns are its child (barrel_1, barrel_2), hinged on their trunnion. All can turn a full circle without touching
anything. That origin is also the origin of the part that carries it, so both are seated at one height. The roof, the dish
and the turrets' domes are painted in the OWNER kind, which the game colours with the owner's colour.
"""
from __future__ import annotations

import math

from mathutils import Vector

from . import kit_works as KIT  # run.py builds the group's parts with it
from .kit_works import GLOW, OWNER, PAINT, Part, shade, tone

ARMOUR, ARMOUR_WORN = tone(0xE9E3D6), tone(0xF6F2E8)
STEEL, STEEL_WORN = tone(0x6A737E), tone(0x929BA6)
DARK, DARKER = tone(0x3A4048), tone(0x23272E)
YELLOW, YELLOW_WORN = tone(0xF0A41E), tone(0xF8C458)
LIGHT = shade(tone(0x46E4F4), 0.75)
EARTH = tone(0x8A7055)
# Greys under the owner's colour: 1 would be the colour itself.
BLUE, BLUE_WORN, BLUE_DEEP = (0.82,) * 3, (0.97,) * 3, (0.62,) * 3

THICK = 1.12  # the walls' cross-section, across
DEEP = -0.16  # walls reach this deep, to stay seated on a slope
R = 0.715  # the ring's corners from the tile centre, along the middle of the wall
GATE = 0.175  # from the front corner's middle line to the middle of a gatepost
HOUSE_Z, HOUSE_W, HOUSE_D = -0.6, 0.255, 0.15  # the blockhouse's place, and its half size before HOUSE_SCALE
HOUSE_SCALE, TURRET_SCALE = 1.3, 1.5


def corner(degrees):
    """A corner of the ring, at an angle from the tile's right (+X) by its front (+Z), as (x, z)."""
    return math.cos(math.radians(degrees)) * R, math.sin(math.radians(degrees)) * R


def worn(p: Part, fill=2.0):
    return p.weather(vary=0.06, size=0.1, foot=0.022, grime=EARTH, dirt=0.45, fill=fill)


# --- the walls -------------------------------------------------------------------------------------------------------

def section(p, x0, x1, profile, colour, top=None):
    """A length from x0 to x1 of a cross-section given as (z, y) points, listed round it."""
    faces = p.d.loft([[(x, y, z * THICK) for z, y in profile] for x in (x0, x1)], PAINT, colour)
    if top is not None:
        p.d.paint([f for f in faces if f.normal.z > 0.9], PAINT, top)


def wall(p, x0, x1, h, plate=False):
    """A sloped armour wall along X, its outer face on +Z: a steel plinth, an off-white body whose shoulders slope in to a
    flat top, a steel joint at each end and a lit slot in either face."""
    section(p, x0, x1, [(-0.064, DEEP), (0.074, DEEP), (0.068, 0.028), (-0.06, 0.028)], STEEL)
    shoulder = h - 0.032
    section(p, x0 + 0.006, x1 - 0.006, [(-0.052, 0.027), (0.062, 0.027), (0.052, shoulder), (0.026, h), (-0.026, h), (-0.047, shoulder)],
            ARMOUR, top=ARMOUR_WORN)
    for x in (x0, x1):
        a, b = x - 0.011, x + 0.011
        section(p, a, b, [(-0.058, 0.0), (0.069, 0.0), (0.059, shoulder + 0.003), (0.029, h + 0.006), (-0.029, h + 0.006),
                          (-0.053, shoulder + 0.003)], DARK, top=STEEL)
    mid, half = (x0 + x1) / 2, min(0.065, (x1 - x0) * 0.24)
    for side, z in ((1, 0.0575), (-1, -0.0495)):
        z *= THICK
        p.d.box(mid - half - 0.012, mid + half + 0.012, 0.036, 0.062, z - 0.006, z + 0.006, PAINT, DARK)
        z2 = z + side * 0.0045
        p.d.box(mid - half, mid + half, 0.043, 0.055, z2 - 0.003, z2 + 0.003, GLOW, LIGHT)
    if plate:  # a yellow hazard plate on the top, striped aslant
        w = min(0.07, (x1 - x0) * 0.28)
        p.d.box(mid - w, mid + w, h - 0.004, h + 0.004, -0.022, 0.022, PAINT, YELLOW, top=(PAINT, YELLOW_WORN))
        for k in (-1, 0, 1):
            x = mid + k * w * 0.58
            p.d.facet([(x - 0.02, h + 0.0046, 0.019), (x - 0.006, h + 0.0046, 0.019), (x + 0.02, h + 0.0046, -0.019),
                       (x + 0.006, h + 0.0046, -0.019)], (0, 1, 0), PAINT, DARK)


def stretch(name, a, b, h, plate=False, seed=1):
    """A wall from ground point a to ground point b, its outer face away from the tile centre."""
    (ax, az), (bx, bz) = a, b
    mx, mz, length = (ax + bx) / 2, (az + bz) / 2, math.hypot(bx - ax, bz - az)
    yaw = math.atan2(-(bz - az), bx - ax)
    if math.sin(yaw) * mx + math.cos(yaw) * mz < 0:
        yaw += math.pi
    p = Part(name, mx, mz, yaw, seed=seed)
    wall(p, -length / 2, length / 2, h, plate)
    return worn(p)


def walls():
    between = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    right, front, left, back_left, back, back_right = (corner(d) for d in (30, 90, 150, 210, 270, 330))
    post = GATE / math.cos(math.radians(30)) / R  # the share of a front side the gateway takes
    house = 1 - 0.27 / abs(back_left[0])  # the share of a back side left clear of the blockhouse
    parts = []
    seed = 2
    for name, a, b, h in (("wall_front_r", right, between(front, right, post), 0.112),
                          ("wall_front_l", between(front, left, post), left, 0.112),
                          ("wall_r", back_right, right, 0.132), ("wall_l", left, back_left, 0.132)):
        for k in range(2):
            plate = (k == 0) == (name in ("wall_r", "wall_front_l"))
            parts.append(stretch(f"{name}_{k + 1}", between(a, b, k / 2), between(a, b, (k + 1) / 2), h, plate, seed))
            seed += 1
    parts.append(stretch("wall_back_l", back_left, between(back_left, back, house), 0.142, True, seed=14))
    parts.append(stretch("wall_back_r", between(back_right, back, house), back_right, 0.142, seed=15))
    for name, degrees in (("pylon_bl", 210), ("pylon_br", 330)):
        parts.append(pylon(name, *corner(degrees), 0.142, seed))
        seed += 1
    return parts


def pylon(name, x, z, h, seed):
    """The steel buttress that joins two sides at a corner: +Z looks out along the corner."""
    p = Part(name, x, z, math.atan2(x, z), seed=seed)
    p.d.box(-0.056, 0.056, DEEP, 0.03, -0.072, 0.082, PAINT, DARK)
    p.d.box(-0.047, 0.047, 0.028, h + 0.02, -0.062, 0.072, PAINT, STEEL, top=(PAINT, STEEL_WORN), taper=0.014, bevel=0.006)
    p.d.box(-0.022, 0.022, h + 0.018, h + 0.032, -0.03, 0.038, PAINT, ARMOUR, top=(PAINT, ARMOUR_WORN), taper=0.005)
    p.d.box(-0.02, 0.02, DEEP, 0.052, 0.072, 0.098, PAINT, YELLOW, top=(PAINT, YELLOW_WORN), taper=0.005)
    return worn(p)


def gatepost(name, side, seed):
    """A post closing a front wall at the gateway, turned as that side of the ring lies: side is -1 on the left, 1 on the
    right. It is lit on the face toward the opening."""
    x, z = corner(90)
    end = corner(90 - side * 60)
    t = GATE / math.cos(math.radians(30)) / R
    p = Part(name, x + (end[0] - x) * t, z + (end[1] - z) * t, side * math.radians(30), seed=seed)
    top = 0.215
    p.d.box(-0.054, 0.054, DEEP, 0.038, -0.086, 0.098, PAINT, DARK)
    p.d.box(-0.042, 0.042, 0.034, top, -0.064, 0.072, PAINT, ARMOUR, top=(PAINT, ARMOUR_WORN), taper=0.008)
    p.d.box(-0.03, 0.03, top - 0.002, top + 0.018, -0.046, 0.052, PAINT, STEEL, top=(PAINT, STEEL_WORN), taper=0.008)
    p.d.box(-0.024, 0.024, DEEP, 0.078, 0.064, 0.108, PAINT, YELLOW, top=(PAINT, YELLOW_WORN), taper=0.005)
    face = -side * 0.041
    p.d.box(face - 0.005, face + 0.005, 0.055, 0.15, -0.018, 0.022, GLOW, LIGHT)
    return worn(p)


# --- the blockhouse and its dish -------------------------------------------------------------------------------------

def octagon(hw, hd, cut, y):
    return [(-hw + cut, y, -hd), (hw - cut, y, -hd), (hw, y, -hd + cut), (hw, y, hd - cut), (hw - cut, y, hd),
            (-hw + cut, y, hd), (-hw, y, hd - cut), (-hw, y, -hd + cut)]


EAVES, ROOF_TOP, RING_TOP = 0.165, 0.245, 0.272


def blockhouse():
    p = Part("blockhouse", 0.0, HOUSE_Z, seed=31, scale=HOUSE_SCALE)
    w, d = HOUSE_W, HOUSE_D
    p.d.loft([octagon(w + 0.012, d + 0.012, 0.05, DEEP), octagon(w + 0.006, d + 0.006, 0.047, 0.042)], PAINT, STEEL, cap0=False)
    p.d.loft([octagon(w - 0.006, d - 0.006, 0.044, 0.04), octagon(w - 0.012, d - 0.012, 0.042, EAVES)], PAINT, ARMOUR, cap0=False)
    # the lit window band under the eaves
    p.d.loft([octagon(w - 0.006, d - 0.006, 0.043, 0.112), octagon(w - 0.006, d - 0.006, 0.043, 0.152)], PAINT, DARK)
    front = d - 0.006
    for x in (-0.196, -0.138, 0.138, 0.196):
        p.d.box(x - 0.019, x + 0.019, 0.121, 0.143, front - 0.004, front + 0.004, GLOW, LIGHT)
    for s in (-1, 1):
        for z in (-0.07, 0.05):
            x = s * (w - 0.006)
            p.d.box(x - 0.004, x + 0.004, 0.121, 0.143, z - 0.022, z + 0.022, GLOW, LIGHT)
    # the doorway, standing out of the front
    for s in (-1, 1):
        x = s * 0.056
        p.d.box(x - 0.018, x + 0.018, DEEP, 0.116, d - 0.02, d + 0.026, PAINT, ARMOUR, top=(PAINT, ARMOUR_WORN))
        p.d.box(s * 0.098 - 0.012, s * 0.098 + 0.012, DEEP, 0.06, d - 0.01, d + 0.018, PAINT, YELLOW, top=(PAINT, YELLOW_WORN), taper=0.003)
    p.d.box(-0.076, 0.076, 0.096, 0.134, d - 0.02, d + 0.03, PAINT, ARMOUR, top=(PAINT, ARMOUR_WORN))
    p.d.box(-0.03, 0.03, 0.108, 0.122, d + 0.028, d + 0.033, PAINT, YELLOW)
    p.d.box(-0.039, 0.039, -0.02, 0.096, d - 0.012, d - 0.002, PAINT, DARKER)
    p.d.box(-0.002, 0.002, 0.0, 0.094, d - 0.003, d, PAINT, STEEL)
    # the roof: a broad chamfered slab in the owner's colour, over a steel lip
    p.d.loft([octagon(w + 0.012, d + 0.012, 0.07, EAVES - 0.008), octagon(w + 0.016, d + 0.016, 0.072, EAVES + 0.008)], PAINT, DARK)
    p.d.loft([octagon(w + 0.022, d + 0.02, 0.075, EAVES + 0.006), octagon(w + 0.022, d + 0.02, 0.075, EAVES + 0.028),
              octagon(w - 0.04, d - 0.03, 0.055, ROOF_TOP)], OWNER, BLUE, cap0=False, top=(OWNER, BLUE_WORN))
    for x, z in ((-0.175, 0.095), (0.175, 0.095), (-0.175, -0.095), (0.175, -0.095)):
        p.d.box(x - 0.018, x + 0.018, ROOF_TOP - 0.02, ROOF_TOP + 0.008, z - 0.012, z + 0.012, PAINT, YELLOW,
                top=(PAINT, YELLOW_WORN), taper=0.003)
    # the dish's bearing
    p.d.cylinder(0, 0, 0.108, 0.104, ROOF_TOP - 0.004, ROOF_TOP + 0.014, PAINT, DARK, n=16)
    p.d.cylinder(0, 0, 0.098, 0.09, ROOF_TOP + 0.012, RING_TOP, PAINT, ARMOUR, n=16, top=(PAINT, ARMOUR_WORN))
    return worn(p)


DISH_R, DISH_DEPTH, DISH_AT, DISH_TILT = 0.158, 0.052, Vector((0.0, 0.44, 0.012)), math.radians(50)


def radar_dish():
    """The turntable head, the fork and the dish it holds, which looks to the front and up. Turns about the upright."""
    p = Part("radar_dish", 0.0, HOUSE_Z, seed=32, scale=HOUSE_SCALE)
    c = DISH_AT
    n = Vector((0.0, math.cos(DISH_TILT), math.sin(DISH_TILT)))  # the way the dish looks
    u = Vector((1.0, 0.0, 0.0))
    v = n.cross(u)
    p.d.cylinder(0, 0, 0.07, 0.06, RING_TOP - 0.002, RING_TOP + 0.032, PAINT, ARMOUR, n=12, top=(PAINT, ARMOUR_WORN))
    p.d.cylinder(0, 0, 0.074, 0.074, RING_TOP + 0.006, RING_TOP + 0.017, PAINT, STEEL, n=12)
    for s in (-1, 1):  # the fork's arms, up to the trunnions at the dish's sides
        x = s * (DISH_R + 0.014)
        p.d.block((s * 0.045, RING_TOP + 0.02, -0.015), (x, RING_TOP + 0.06, -0.01), 0.04, 0.03, PAINT, ARMOUR, edge=ARMOUR_WORN)
        p.d.block((x, RING_TOP + 0.05, -0.01), (x, c.y + 0.015, c.z), 0.036, 0.028, PAINT, ARMOUR, edge=ARMOUR_WORN)
        p.d.tube((s * (DISH_R - 0.012), c.y, c.z), (s * (DISH_R + 0.036), c.y, c.z), 0.022, PAINT, STEEL, n=8)
    sides, steps = 20, 4

    def ring(r, depth):
        return [tuple(c + (u * math.cos(k * math.tau / sides) + v * math.sin(k * math.tau / sides)) * r + n * depth)
                for k in range(sides)]

    def band(a, b, out, colour):
        for k in range(sides):
            j = (k + 1) % sides
            quad = [a[k], a[j], b[j], b[k]]
            middle = sum((Vector(q) for q in quad), Vector()) / 4
            p.d.smooth([p.d.facet(quad, tuple(out(middle)), OWNER, colour)])

    inner = [(DISH_R * 0.9 * i / steps, DISH_DEPTH * (i / steps) ** 2 - DISH_DEPTH * 0.55) for i in range(steps + 1)]
    for i, ((r0, d0), (r1, d1)) in enumerate(zip(inner, inner[1:])):  # the bowl's face, darker toward its middle
        shade_ = BLUE_DEEP if i < 2 else BLUE
        if r0 == 0:
            a, centre = ring(r1, d1), tuple(c + n * d0)
            for k in range(sides):
                p.d.smooth([p.d.facet([centre, a[k], a[(k + 1) % sides]], tuple(n), OWNER, shade_)])
        else:
            band(ring(r0, d0), ring(r1, d1), lambda m: n, shade_)
    lip = inner[-1][1]
    band(ring(DISH_R * 0.9, lip), ring(DISH_R, lip + 0.004), lambda m: n, BLUE_WORN)
    behind = [(DISH_R, lip + 0.004), (DISH_R, lip - 0.016), (DISH_R * 0.66, lip - 0.052), (DISH_R * 0.28, lip - 0.072)]
    for (r0, d0), (r1, d1) in zip(behind, behind[1:]):
        band(ring(r0, d0), ring(r1, d1), lambda m: (m - c) - n * ((m - c).dot(n)) - n * 0.08, BLUE)
    p.d.facet(ring(behind[-1][0], behind[-1][1]), tuple(-n), OWNER, BLUE_DEEP)
    boss = c + n * (inner[0][1])
    p.d.tube(tuple(boss), tuple(boss + n * 0.09), 0.008, PAINT, STEEL, n=6)
    p.d.tube(tuple(boss + n * 0.085), tuple(boss + n * 0.105), 0.018, PAINT, ARMOUR, n=8)
    return worn(p, fill=1.7)


# --- the turrets -----------------------------------------------------------------------------------------------------

SEAT = 0.174  # where a turret's head sits on its base, before TURRET_SCALE: its guns, level, pass well over the walls
PILLAR_TOP, HEAD_R = 0.108, 0.074  # the radius of the pillar's cap and of the head's widest ring, before TURRET_SCALE
GUN_Y, TRUNNION = SEAT + 0.022, 0.082  # the barrels' height, and how far ahead of the head's upright they are hinged


def turret_part(name, degrees, seed):
    """A turret's part on a corner of the ring, its +Z looking out along the corner."""
    x, z = corner(degrees)
    return Part(name, x, z, math.atan2(x, z), seed=seed, scale=TURRET_SCALE)


def turret_base(number, degrees):
    p = turret_part(f"turret_base_{number}", degrees, 40 + number)
    p.d.cylinder(0, 0, 0.136, 0.13, DEEP, 0.036, PAINT, DARK, n=6, top=(PAINT, STEEL))
    p.d.cylinder(0, 0, 0.122, 0.11, 0.034, 0.128, PAINT, ARMOUR, n=6, top=(PAINT, ARMOUR_WORN))
    # the pillar's cap, wider than the head that sits on it, so a rim shows all round
    p.d.cylinder(0, 0, PILLAR_TOP, PILLAR_TOP, 0.124, SEAT, PAINT, DARK, n=12, top=(PAINT, STEEL_WORN))
    p.d.box(-0.028, 0.028, 0.056, 0.08, 0.094, 0.11, PAINT, DARK)
    p.d.box(-0.019, 0.019, 0.062, 0.074, 0.108, 0.114, GLOW, LIGHT)
    p.d.box(-0.022, 0.022, DEEP, 0.052, 0.11, 0.138, PAINT, YELLOW, top=(PAINT, YELLOW_WORN), taper=0.004)
    return worn(p)


def turret_head(number, degrees):
    """The domed head and its twin guns, which point along +Z. Turns about the upright through the base."""
    p = turret_part(f"turret_head_{number}", degrees, 50 + number)
    p.d.cylinder(0, 0, 0.063, 0.067, SEAT - 0.002, SEAT + 0.042, PAINT, ARMOUR, n=12, top=(PAINT, ARMOUR_WORN))
    foot = SEAT + 0.042
    p.d.cylinder(0, 0, HEAD_R, HEAD_R, foot - 0.006, foot + 0.008, PAINT, DARK, n=16)
    dome = [((HEAD_R - 0.004) * math.cos(a), foot + 0.006 + 0.066 * math.sin(a)) for a in (0.0, 0.35, 0.7, 1.05, 1.35)]
    p.d.revolve(0, 0, dome, 16, lambda i, k: (OWNER, BLUE_WORN if k == 3 else BLUE), smooth=True)
    top = dome[-1]
    p.d.revolve(0, 0, [top, (0.0, foot + 0.073)], 16, lambda i, k: (OWNER, BLUE_WORN), smooth=True)
    p.d.box(-0.042, 0.042, GUN_Y - 0.019, GUN_Y + 0.019, 0.044, 0.092, PAINT, STEEL, top=(PAINT, STEEL_WORN), bevel=0.004)
    return worn(p, fill=1.7)


def barrels(number):
    """The twin guns of a turret head, a child of it with its origin on the trunnion: they rise about its X axis."""
    p = Part(f"barrel_{number}", 0.0, TRUNNION * TURRET_SCALE, seed=60 + number, parent=f"turret_head_{number}",
             lift=GUN_Y * TURRET_SCALE, scale=TURRET_SCALE)
    p.d.tube((-0.038, 0, 0), (0.038, 0, 0), 0.011, PAINT, STEEL, n=8)
    for s in (-1, 1):
        gx = s * 0.024
        p.d.tube((gx, 0, 0.004), (gx, 0, 0.085), 0.012, PAINT, DARK, n=8)
        p.d.tube((gx, 0, 0.07), (gx, 0, 0.09), 0.016, PAINT, STEEL_WORN, n=8)
    return p.weather(vary=0.06, size=0.1, fill=1.7)


def command_center():
    sides = ((1, 150), (2, 30))  # the turrets: their number and corner
    return [*walls(), gatepost("gate_l", -1, 21), gatepost("gate_r", 1, 22), blockhouse(), radar_dish(),
            *(turret_base(*side) for side in sides), *(turret_head(*side) for side in sides), barrels(1), barrels(2)]


MODELS = {
    "improvement_improvement_future_bunker": (command_center, "tile", {"ownerColour": True, "gridAligned": True}),
}
