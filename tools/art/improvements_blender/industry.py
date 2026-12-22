"""Workshops, factories, mills, wind and geothermal power, modelled after the reference sheets in
tools/art/sources/improvements/industry: reference_workshop_factories.png (workshop, factory, industrial complex) and
reference_mills_power.png (watermill, windmill, wind farm, windtrap). The geothermal factory follows concept 3 of
docs/resource-concepts/improvement_improvement_geothermal_borehole.

Each model keeps the layout of the procedural models it replaces: separate parts, each seated on the ground at its own
origin, so a model on hills stands upright piece by piece. +Z is the front, toward the default camera.
"""
from __future__ import annotations

import math
import random

from . import kit_works as KIT
from .kit_works import (ASHLAR, BRICK, DEEP, FOOT, GLASS, GLOW, METAL, PAINT, RUBBLE, SLATE, WOOD, Part,
                             face_box, shade, srgb, tone)

BRICK_RED = srgb(0xA4503A)
STONE_LIGHT = srgb(0xCFC2A6)
STONE = srgb(0x9A9080)
SLATE_GREY = srgb(0x5C6470)
CLAY = srgb(0xB85A38)
TIMBER = srgb(0x5E4128)
TIMBER_LIGHT = srgb(0x9A7146)
BOARDS = srgb(0x7A5434)
PLASTER = srgb(0xE6DAC0)
WHITEWASH = srgb(0xEDE8DC)
PANE = srgb(0x26303A)
ROOF_GLASS = srgb(0x3E5566)
DOOR_GREEN = srgb(0x2F5A44)
INTERIOR = srgb(0x2A2118)
IRON = srgb(0x3A3B3E)
COAL = srgb(0x242322)
STEEL = srgb(0x8E969E)
SILVER = srgb(0xC4CACF)
WHITE = srgb(0xE6E6E0)
CONCRETE = srgb(0xC4BFB4)
CONCRETE_DARK = srgb(0x9C978D)
ASPHALT = srgb(0x5F6164)
RED = srgb(0xBE3A2C)
YELLOW = srgb(0xD8AE2E)
BLUE = srgb(0x3F6E9C)
TEAL = srgb(0x2CA8A6)
SAND = srgb(0xD6AD6A)
SAND_DARK = srgb(0xB88A4C)
BRONZE = srgb(0xA0733A)
CANVAS = srgb(0xE8DDC4)
SACK = srgb(0xD8C8A0)
DARK = srgb(0x17130F)
GRAVEL = srgb(0x77736C)
QUERN = srgb(0xC9BFAA)
FIRE = srgb(0xFF9A3C)


# --- shared pieces ------------------------------------------------------------------------------------------------

def windows(p, face, at, us, y0, y1, w, depth=0.009, arch=False, sill=(ASHLAR, STONE_LIGHT), reveal=(ASHLAR, STONE_LIGHT),
            back=(GLASS, PANE)):
    for u in us:
        p.opening(face, u - w / 2, u + w / 2, y0, y1, depth, back=back, reveal=reveal, at=at, sill=sill, arch=arch)


def timber_frame(p, face, at, u0, u1, y0, y1, bays=3, rgb=TIMBER, braces=True):
    """Posts, rails and corner braces standing proud of an upright face."""
    t, out = 0.008, 0.005
    for i in range(bays + 1):
        u = u0 + (u1 - u0) * i / bays
        face_box(p.d, face, at, u - t / 2, u + t / 2, y0, y1, 0.0, out, WOOD, rgb)
    for y in (y0, y1 - t):
        face_box(p.d, face, at, u0 - t / 2, u1 + t / 2, y, y + t, 0.0, out, WOOD, rgb)
    if braces:
        from .kit_works import face_point
        bw = (u1 - u0) / bays
        for ua, ub in ((u0, u0 + bw), (u1, u1 - bw)):
            a = face_point(face, at, ua, y0 + t, out / 2)
            b = face_point(face, at, ub, y1 - t, out / 2)
            p.d.bar(a, b, t * 0.8, WOOD, rgb, h=out)


def sack(p, x, z, rng, s=1.0, lying=False, y0=0.0):
    w, h = 0.022 * s, 0.03 * s
    pts = []
    for y, f in ((0.0, 0.8), (h * 0.35, 1.0), (h * 0.8, 0.75), (h, 0.35)):
        for i in range(6):
            a = i * math.tau / 6 + rng.random() * 0.3
            pts.append((x + math.cos(a) * w * f, y0 + (y if not lying else y * 0.5), z + math.sin(a) * w * f * 0.8))
    p.d.hull(pts, PAINT, shade(SACK, 0.92 + 0.12 * rng.random()))


def sacks(name, x, z, count, seed, yaw=0.0):
    rng = random.Random(seed)
    p = Part(name, x, z, yaw)
    for i in range(count):
        row = i // 3
        sack(p, (i % 3 - 1) * 0.04 + row * 0.02, row * -0.035, rng, lying=row > 0)
    p.m.box(-0.06, 0.06, FOOT, 0.002, -0.05, 0.03, WOOD, BOARDS)  # a pallet under them
    return p


def barrel(p, x, z, r=0.016, h=0.04):
    p.d.cylinder(x, z, r * 0.85, r, 0.0, h / 2, WOOD, BOARDS, n=10, caps=False, bottom=False)
    p.d.cylinder(x, z, r, r * 0.85, h / 2, h, WOOD, BOARDS, n=10, top=(WOOD, shade(BOARDS, 0.8)))
    for y in (h * 0.2, h * 0.8):
        rr = r * (0.9 + 0.1 * (1 - abs(y - h / 2) / (h / 2)))
        p.d.cylinder(x, z, rr + 0.0015, rr + 0.0015, y - 0.002, y + 0.002, METAL, IRON, n=10, caps=False)


def handcart(name, x, z, yaw, load="planks", seed=3):
    p = Part(name, x, z, yaw)
    L, W = 0.1, 0.06
    p.m.box(-L / 2, L / 2, 0.03, 0.036, -W / 2, W / 2, WOOD, TIMBER_LIGHT, bottom=True)
    for s in (-1, 1):
        p.d.box(-L / 2, L / 2, 0.036, 0.05, s * W / 2 - 0.003, s * W / 2 + 0.003, WOOD, TIMBER_LIGHT)
        p.d.bar((L / 2, 0.034, s * 0.018), (L / 2 + 0.07, 0.01, s * 0.018), 0.006, WOOD, TIMBER)  # shafts
    for s in (-1, 1):
        wheel_disc(p, (0.0, 0.024, s * (W / 2 + 0.006)), 0.024, axis="z")
    p.d.bar((-L / 2 + 0.005, 0.0, 0.0), (-L / 2 + 0.005, 0.03, 0.0), 0.006, WOOD, TIMBER)  # prop leg
    rng = random.Random(seed)
    if load == "sacks":
        for i in range(3):
            sack(p, (i - 1) * 0.03, 0.0, rng, s=0.8, lying=True, y0=0.036)
    else:
        for i in range(4):
            y = 0.036 + i * 0.006
            p.d.box(-L / 2 + 0.008, L / 2 + 0.02, y, y + 0.006, -0.022 + i * 0.003, 0.022 - i * 0.003, WOOD,
                    shade(TIMBER_LIGHT, 1.1 - 0.05 * i))
    return p


def wheel_disc(p, centre, r, axis="z", w=0.006, spokes=6, kind=WOOD, rgb=TIMBER):
    """A spoked cart wheel: rim segments, spokes and a hub, turning about the given axis ("x" or "z")."""
    cx, cy, cz = centre
    n = 10

    def pt(a, rr, off=0.0):
        if axis == "z":
            return (cx + math.cos(a) * rr, cy + math.sin(a) * rr, cz + off)
        return (cx + off, cy + math.sin(a) * rr, cz + math.cos(a) * rr)

    for i in range(n):
        a0, a1 = i * math.tau / n, (i + 1) * math.tau / n
        p.d.bar(pt(a0, r), pt(a1, r), w * 0.9, kind, rgb, h=w)
    for i in range(spokes):
        a = i * math.tau / spokes
        p.d.bar(pt(a, r * 0.15), pt(a, r * 0.95), w * 0.45, kind, rgb)
    p.d.tube(pt(0, 0, -w), pt(0, 0, w), r * 0.18, kind, shade(rgb, 0.8), n=6)


def woodpile(name, x, z, yaw):
    p = Part(name, x, z, yaw)
    r = 0.012
    for row, count in enumerate((4, 3, 2)):
        for k in range(count):
            zz = (k - (count - 1) / 2) * 2.05 * r
            y = r + row * 1.75 * r
            p.d.tube((-0.05, y, zz), (0.05, y, zz), r, WOOD, shade(TIMBER, 0.95 + 0.1 * ((k + row) % 2)), n=6)
    return p


# --- workshop -----------------------------------------------------------------------------------------------------

def workshop_hall():
    """A craftsman's hall: a stone ground storey, timber-framed plaster above, a steep clay tile roof, and wide double
    doors standing open on a dark interior."""
    p = Part("workshop", -0.16, -0.38, seed=7)
    w, d, h0, h = 0.3, 0.2, 0.07, 0.15
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    p.m.box(x0 - 0.008, x1 + 0.008, FOOT, 0.012, z0 - 0.008, z1 + 0.008, RUBBLE, STONE, bevel=0.003)
    p.m.box(x0, x1, 0.012, h0, z0, z1, RUBBLE, STONE, bevel=0.003)
    p.m.box(x0 - 0.004, x1 + 0.004, h0, h, z0 - 0.004, z1 + 0.004, PAINT, PLASTER)
    timber_frame(p, "+z", z1 + 0.004, x0, x1, h0, h, bays=4)
    timber_frame(p, "+x", x1 + 0.004, z0, z1, h0, h, bays=3)
    timber_frame(p, "-x", x0 - 0.004, z0, z1, h0, h, bays=3)
    p.d.gable(x0, x1, z0, z1, h, 0.13, SLATE, CLAY, end=(PAINT, PLASTER), over=0.02, thick=0.012)
    timber_frame(p, "+x", x1 + 0.004, z0 + 0.02, z1 - 0.02, h, h + 0.08, bays=2, braces=False)
    # ridge tiles and a little finial
    p.d.bar((x0 - 0.02, h + 0.132, 0), (x1 + 0.02, h + 0.132, 0), 0.014, SLATE, shade(CLAY, 0.8))
    # a dormer on the front slope
    with p.at(0.06, 0, z1 - 0.045):
        p.d.box(-0.025, 0.025, h - 0.01, h + 0.06, -0.03, 0.03, PAINT, PLASTER)
        p.d.gable(-0.025, 0.025, -0.03, 0.03, h + 0.06, 0.03, SLATE, CLAY, end=(PAINT, PLASTER), over=0.008,
                  thick=0.006)
    # the big doorway, set deep, with the two leaves swung out
    p.opening("+z", -0.105, -0.015, 0.012, 0.1, 0.12, back=(PAINT, INTERIOR), reveal=(WOOD, TIMBER), at=z1)
    p.d.box(-0.11, -0.01, 0.1, 0.11, z1, z1 + 0.008, WOOD, TIMBER)  # lintel
    for hinge, sgn in ((-0.105, -1), (-0.015, 1)):
        with p.at(hinge, 0, z1 + 0.004, sgn * 1.15):
            p.d.box(-0.045 if sgn > 0 else 0.0, 0.0 if sgn > 0 else 0.045, 0.012, 0.096, -0.004, 0.004, WOOD,
                    TIMBER_LIGHT)
            p.d.bar((0.0, 0.02, 0.005), (0.042 * -sgn, 0.09, 0.005), 0.006, WOOD, TIMBER)
    windows(p, "+z", z1, [0.05, 0.11], 0.035, 0.06, 0.026, sill=(WOOD, TIMBER), reveal=(RUBBLE, STONE))
    windows(p, "+z", z1 + 0.004, [-0.075, 0.075], 0.09, 0.13, 0.03, sill=(WOOD, TIMBER), reveal=(WOOD, TIMBER))
    windows(p, "+x", x1, [-0.04, 0.04], 0.035, 0.06, 0.026, sill=(WOOD, TIMBER), reveal=(RUBBLE, STONE))
    # a cart wheel and a bench just inside the door
    wheel_disc(p, (-0.085, 0.035, z1 - 0.06), 0.024)
    return p


def smithy():
    """A forge under a shingled lean-to: brick hearth with a glowing fire, a brick chimney, anvil on a stump."""
    p = Part("smithy", 0.42, -0.14, -0.5, seed=11)
    w, d = 0.17, 0.13
    p.m.box(-w / 2, w / 2, FOOT, 0.008, -d / 2, d / 2, RUBBLE, STONE, bevel=0.002)
    # back wall and the hearth
    p.m.box(-w / 2, w / 2, 0.008, 0.1, -d / 2, -d / 2 + 0.03, RUBBLE, STONE, bevel=0.002)
    p.m.box(-0.06, 0.03, 0.008, 0.05, -d / 2 + 0.03, -d / 2 + 0.075, BRICK, BRICK_RED, bevel=0.002)
    p.opening("+z", -0.045, 0.015, 0.024, 0.045, 0.03, back=(GLOW, FIRE), reveal=(BRICK, shade(BRICK_RED, 0.6)),
              at=-d / 2 + 0.075)
    p.d.box(-0.05, 0.02, 0.018, 0.024, -d / 2 + 0.035, -d / 2 + 0.07, GLOW, shade(FIRE, 0.8))
    # chimney rising behind the roof
    p.m.box(-0.06, -0.01, 0.05, 0.2, -d / 2, -d / 2 + 0.05, BRICK, BRICK_RED, bevel=0.002, top=(PAINT, DARK))
    p.d.box(-0.064, -0.006, 0.19, 0.198, -d / 2 - 0.004, -d / 2 + 0.054, ASHLAR, STONE_LIGHT)
    # posts and a lean-to roof sloping to the front
    for x in (-w / 2 + 0.008, w / 2 - 0.008):
        p.d.box(x - 0.006, x + 0.006, 0.008, 0.08, d / 2 - 0.014, d / 2 - 0.002, WOOD, TIMBER)
    p.d.box(-w / 2, w / 2, 0.076, 0.084, d / 2 - 0.014, d / 2 - 0.002, WOOD, TIMBER)
    p.d.hull([(-w / 2 - 0.012, 0.11, -d / 2 - 0.01), (w / 2 + 0.012, 0.11, -d / 2 - 0.01),
              (-w / 2 - 0.012, 0.08, d / 2 + 0.02), (w / 2 + 0.012, 0.08, d / 2 + 0.02),
              (-w / 2 - 0.012, 0.1, -d / 2 - 0.01), (w / 2 + 0.012, 0.1, -d / 2 - 0.01),
              (-w / 2 - 0.012, 0.07, d / 2 + 0.02), (w / 2 + 0.012, 0.07, d / 2 + 0.02)], SLATE, srgb(0x7B5A3E))
    # anvil on a stump, quench barrel
    p.d.cylinder(0.04, 0.03, 0.014, 0.012, 0.008, 0.03, WOOD, TIMBER_LIGHT, n=8)
    p.d.hull([(0.025, 0.03, 0.025), (0.055, 0.03, 0.025), (0.025, 0.03, 0.035), (0.055, 0.03, 0.035),
              (0.02, 0.042, 0.024), (0.066, 0.042, 0.03), (0.02, 0.042, 0.036)], METAL, IRON)
    barrel(p, -0.06, 0.03)
    return p


def planks():
    p = Part("planks", 0.36, 0.4, 0.15)
    for i in range(5):
        y = 0.006 + i * 0.007
        p.m.box(-0.07, 0.07, y, y + 0.007, -0.028 + (i % 2) * 0.003, 0.028 - (i % 2) * 0.003, WOOD,
                shade(TIMBER_LIGHT, 1.08 - 0.04 * i))
    for x in (-0.05, 0.05):
        p.m.box(x - 0.006, x + 0.006, FOOT, 0.006, -0.03, 0.03, WOOD, TIMBER)
    for i in range(3):  # boards leaning on a trestle
        x = -0.04 + i * 0.03
        p.d.bar((x, 0.0, 0.06), (x + 0.005, 0.07, 0.035), 0.012, WOOD, shade(TIMBER_LIGHT, 0.95 + 0.05 * i), h=0.004)
    return p


def workshop():
    return [
        workshop_hall(),
        smithy(),
        planks(),
        handcart("cart", -0.44, 0.22, 0.5),
        woodpile("woodpile", -0.52, -0.06, 1.3),
        sacks("sacks", 0.56, 0.16, 4, 5, -0.4),
    ]


# --- factory (3factory) -------------------------------------------------------------------------------------------

def brick_hall():
    """Two brick bays under pitched slate roofs with glazed strips, ridges running back from the front gables."""
    p = Part("hall", -0.14, -0.38, seed=3)
    w, d, h = 0.5, 0.3, 0.16
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    p.m.box(x0 - 0.01, x1 + 0.01, FOOT, 0.025, z0 - 0.01, z1 + 0.01, RUBBLE, STONE, bevel=0.003)
    p.m.box(x0, x1, 0.025, h, z0, z1, BRICK, BRICK_RED, bevel=0.003)
    for x in (x0, x1):
        for z in (z0, z1):
            p.d.box(x - 0.007, x + 0.007, 0.025, h, z - 0.007, z + 0.007, ASHLAR, STONE_LIGHT)
    p.d.box(x0 - 0.005, x1 + 0.005, h - 0.012, h, z0 - 0.005, z1 + 0.005, ASHLAR, STONE_LIGHT)
    bays = 2
    bw = w / bays
    rise = 0.1
    for b in range(bays):
        cx = x0 + (b + 0.5) * bw
        with p.at(cx, 0, 0, math.pi / 2):  # local X runs along the hall's depth
            p.d.gable(-d / 2, d / 2, -bw / 2, bw / 2, h, rise, SLATE, SLATE_GREY, end=(BRICK, BRICK_RED), over=0.012,
                      thick=0.01)
        for s in (-1, 1):
            # roof lights: a raised glass strip on each slope
            pts = []
            for zz in (-d / 2 + 0.03, d / 2 - 0.03):
                for u in (bw / 4 - 0.03, bw / 4 + 0.03):
                    yy = h + rise * (1 - u / (bw / 2))
                    pts += [(cx + s * u, yy + 0.006, zz), (cx + s * u, yy - 0.002, zz)]
            p.d.hull(pts, GLASS, ROOF_GLASS)
            for zz in (-0.04, 0.04):  # glazing bars
                p.d.bar((cx + s * (bw / 4 - 0.032), h + rise * (1 - (bw / 4 - 0.032) / (bw / 2)) + 0.008, zz),
                        (cx + s * (bw / 4 + 0.032), h + rise * (1 - (bw / 4 + 0.032) / (bw / 2)) + 0.008, zz),
                        0.004, METAL, IRON)
        # an oculus in each gable and a vent on the ridge
        with p.at(cx, h + 0.04, z1 + 0.001):
            p.d.tube((0, 0, -0.002), (0, 0, 0.006), 0.016, ASHLAR, STONE_LIGHT, n=10)
            p.d.tube((0, 0, 0.006), (0, 0, 0.007), 0.011, GLASS, PANE, n=10)
        p.d.box(cx - 0.014, cx + 0.014, h + rise - 0.01, h + rise + 0.03, -0.022, 0.022, METAL, IRON,
                top=(METAL, shade(IRON, 1.3)))
    windows(p, "+z", z1, [x0 + 0.05, x0 + 0.11, x1 - 0.11, x1 - 0.05], 0.05, 0.115, 0.036, arch=True)
    windows(p, "+x", x1, [-0.1, -0.035, 0.035, 0.1], 0.05, 0.115, 0.036, arch=True)
    windows(p, "-x", x0, [-0.07, 0.07], 0.05, 0.115, 0.036, arch=True)
    p.opening("+z", -0.04, 0.04, 0.025, 0.1, 0.014, back=(WOOD, DOOR_GREEN), reveal=(ASHLAR, STONE_LIGHT), at=z1,
              arch=True)
    return p


def stack(name, x, z, h, r=0.03, seed=1):
    """A round brick smokestack on a square plinth, banded with iron, under a flared crown."""
    p = Part(name, x, z, seed=seed)
    p.m.box(-r * 1.6, r * 1.6, FOOT, 0.06, -r * 1.6, r * 1.6, BRICK, shade(BRICK_RED, 0.92), bevel=0.003)
    p.m.box(-r * 1.75, r * 1.75, 0.06, 0.072, -r * 1.75, r * 1.75, ASHLAR, STONE_LIGHT, bevel=0.002)
    p.m.cylinder(0, 0, r * 1.15, r * 0.8, 0.072, h, BRICK, BRICK_RED, n=14, caps=False)
    p.d.cylinder(0, 0, r * 0.8, r * 1.12, h, h + 0.024, BRICK, shade(BRICK_RED, 0.9), n=14, caps=False)
    p.d.cylinder(0, 0, r * 1.12, r * 0.78, h + 0.024, h + 0.03, BRICK, shade(BRICK_RED, 0.8), n=14, caps=False)
    p.d.cylinder(0, 0, r * 0.78, r * 0.78, h - 0.02, h + 0.03, PAINT, DARK, n=14, caps=True)
    for k in range(4):
        y = 0.072 + (h - 0.072) * (k + 0.6) / 4.6
        rr = r * 1.15 + (r * 0.8 - r * 1.15) * (y - 0.072) / (h - 0.072)
        p.d.cylinder(0, 0, rr + 0.003, rr + 0.003, y, y + 0.008, METAL, IRON, n=14, caps=False)
    return p


def coal_heap(p, cx, cz, rx, rz, h, rng):
    pts = []
    for ring, (f, y) in enumerate(((1.0, FOOT), (0.75, h * 0.55), (0.35, h * 0.95))):
        for i in range(9):
            a = (i + 0.5 * ring) * math.tau / 9
            j = 0.85 + 0.3 * rng.random()
            pts.append((cx + math.cos(a) * rx * f * j, y, cz + math.sin(a) * rz * f * j))
    pts.append((cx, h, cz))
    p.d.hull(pts, RUBBLE, COAL)


def bunker():
    rng = random.Random(29)
    p = Part("coal", 0.5, -0.06, seed=5)
    w, d, h = 0.17, 0.13, 0.045
    p.m.box(-w / 2, w / 2, FOOT, h, -d / 2, -d / 2 + 0.016, RUBBLE, STONE, bevel=0.002)
    p.m.box(-w / 2, -w / 2 + 0.016, FOOT, h, -d / 2, d / 2, RUBBLE, STONE, bevel=0.002)
    p.m.box(w / 2 - 0.016, w / 2, FOOT, h, -d / 2, d / 2, RUBBLE, STONE, bevel=0.002)
    coal_heap(p, 0.0, -0.005, w * 0.46, d * 0.46, h + 0.035, rng)
    coal_heap(p, 0.02, d * 0.48, 0.05, 0.035, 0.022, rng)
    return p


def wagon(name, x, z, yaw=0.0, load=COAL):
    p = Part(name, x, z, yaw)
    L, W = 0.11, 0.065
    p.m.box(-L / 2, L / 2, 0.022, 0.03, -W / 2, W / 2, METAL, IRON, bottom=True)
    p.m.box(-L / 2, L / 2, 0.03, 0.066, -W / 2, W / 2, WOOD, srgb(0x5A3A24), bevel=0.002)
    rng = random.Random(3)
    pts = [(rng.uniform(-L / 2 + 0.006, L / 2 - 0.006), 0.066 + rng.uniform(0, 0.012), rng.uniform(-W / 2 + 0.006, W / 2 - 0.006))
           for _ in range(14)] + [(sx * (L / 2 - 0.005), 0.062, sz * (W / 2 - 0.005)) for sx in (-1, 1) for sz in (-1, 1)]
    p.d.hull(pts, RUBBLE, load)
    for x in (-L / 2, 0, L / 2):
        p.d.box(x - 0.003, x + 0.003, 0.03, 0.066, -W / 2 - 0.003, W / 2 + 0.003, METAL, IRON)
    for x in (-0.032, 0.032):
        for z in (-W / 2 + 0.002, W / 2 - 0.002):
            p.d.tube((x, 0.017, z - 0.004), (x, 0.017, z + 0.004), 0.016, METAL, IRON, n=10)
    return p


def rails(p, x0, x1, z, sleepers=9):
    """A short track along X at depth z on its own gravel bed."""
    p.d.box(x0, x1, -0.012, 0.002, z - 0.065, z + 0.065, RUBBLE, GRAVEL)
    for i in range(sleepers):
        x = x0 + (i + 0.5) * (x1 - x0) / sleepers
        p.d.box(x - 0.012, x + 0.012, 0.0, 0.009, z - 0.05, z + 0.05, WOOD, TIMBER)
    for s in (-1, 1):
        p.d.box(x0, x1, 0.009, 0.019, z + s * 0.033 - 0.004, z + s * 0.033 + 0.004, METAL, STEEL)


def siding():
    p = Part("ground_siding", -0.04, 0.42)
    rails(p, -0.34, 0.34, 0.0, sleepers=14)
    p.d.box(0.3, 0.34, 0.0, 0.04, -0.045, 0.045, WOOD, TIMBER)  # buffer stop
    p.d.box(0.296, 0.3, 0.02, 0.034, -0.04, 0.04, PAINT, RED)
    return p


def office():
    p = Part("office", -0.5, 0.06, 0.45)
    w, d, h = 0.13, 0.1, 0.09
    p.m.box(-w / 2 - 0.006, w / 2 + 0.006, FOOT, 0.016, -d / 2 - 0.006, d / 2 + 0.006, RUBBLE, STONE, bevel=0.002)
    p.m.box(-w / 2, w / 2, 0.016, h, -d / 2, d / 2, BRICK, BRICK_RED, bevel=0.002)
    for x in (-w / 2, w / 2):
        for z in (-d / 2, d / 2):
            p.d.box(x - 0.005, x + 0.005, 0.016, h, z - 0.005, z + 0.005, ASHLAR, STONE_LIGHT)
    p.d.gable(-w / 2, w / 2, -d / 2, d / 2, h, 0.055, SLATE, SLATE_GREY, over=0.012, thick=0.008, hip=0.055)
    p.opening("+z", -0.014, 0.014, 0.016, 0.06, 0.008, back=(WOOD, DOOR_GREEN), reveal=(ASHLAR, STONE_LIGHT), at=d / 2,
              arch=True)
    windows(p, "+z", d / 2, [-0.042, 0.042], 0.035, 0.062, 0.022, arch=True)
    windows(p, "+x", w / 2, [-0.02, 0.02], 0.035, 0.062, 0.02, arch=True)
    p.d.box(-0.03, -0.016, h + 0.01, h + 0.07, -0.012, 0.002, BRICK, BRICK_RED, top=(PAINT, DARK))
    return p


def factory():
    return [
        brick_hall(),
        stack("stack", 0.27, -0.52, 0.56, seed=2),
        stack("stack_b", 0.4, -0.36, 0.48, r=0.027, seed=3),
        bunker(),
        siding(),
        wagon("wagon", 0.1, 0.42),
        office(),
    ]


# --- industrial complex (5factory) ----------------------------------------------------------------------------------

def plant():
    """A concrete works with a ribbed steel upper block, ribbon windows, a roller door under a canopy and roof plant."""
    p = Part("plant", -0.24, -0.38, seed=13)
    w, d = 0.34, 0.24
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    p.m.box(x0 - 0.006, x1 + 0.006, FOOT, 0.012, z0 - 0.006, z1 + 0.006, PAINT, CONCRETE_DARK)
    p.m.box(x0, x1, 0.012, 0.13, z0, z1, PAINT, CONCRETE, bevel=0.003, top=(PAINT, shade(CONCRETE, 0.85)))
    # a taller ribbed steel block at the back left
    p.m.box(x0 + 0.02, x0 + 0.2, 0.13, 0.23, z0 + 0.01, z0 + 0.15, METAL, srgb(0xB8BCC0), bevel=0.003,
            top=(PAINT, srgb(0x8F9499)))
    p.d.box(x0 + 0.015, x0 + 0.205, 0.226, 0.236, z0 + 0.005, z0 + 0.155, PAINT, srgb(0x9EA3A8))
    # ribbon windows
    p.opening("+z", x0 + 0.02, x1 - 0.12, 0.08, 0.105, 0.008, back=(GLASS, PANE), reveal=(PAINT, CONCRETE_DARK), at=z1)
    p.opening("+x", z0 + 0.02, z1 - 0.02, 0.08, 0.105, 0.008, back=(GLASS, PANE), reveal=(PAINT, CONCRETE_DARK), at=x1)
    p.opening("+z", x0 + 0.04, x0 + 0.18, 0.185, 0.205, 0.006, back=(GLASS, PANE), reveal=(METAL, STEEL), at=z0 + 0.15)
    p.opening("+x", z0 + 0.03, z0 + 0.13, 0.185, 0.205, 0.006, back=(GLASS, PANE), reveal=(METAL, STEEL), at=x0 + 0.2)
    # roller door with a canopy
    p.opening("+z", x1 - 0.1, x1 - 0.03, 0.012, 0.075, 0.01, back=(METAL, srgb(0x8A8F94)), reveal=(PAINT, CONCRETE_DARK),
              at=z1)
    p.d.hull([(x1 - 0.11, 0.09, z1), (x1 - 0.02, 0.09, z1), (x1 - 0.11, 0.08, z1 + 0.04), (x1 - 0.02, 0.08, z1 + 0.04),
              (x1 - 0.11, 0.084, z1), (x1 - 0.02, 0.084, z1), (x1 - 0.11, 0.075, z1 + 0.04),
              (x1 - 0.02, 0.075, z1 + 0.04)], METAL, srgb(0x5E7A76))
    p.d.box(x1 - 0.1, x1 - 0.03, 0.002, 0.008, z1, z1 + 0.05, PAINT, YELLOW)
    p.opening("+z", x0 + 0.05, x0 + 0.075, 0.012, 0.06, 0.006, back=(PAINT, BLUE), reveal=(PAINT, CONCRETE_DARK), at=z1)
    # roof plant: an air handler box and a vent
    p.d.box(x1 - 0.1, x1 - 0.03, 0.13, 0.16, z0 + 0.04, z0 + 0.11, METAL, srgb(0xA6ABB0), top=(PAINT, srgb(0x8C9196)))
    p.d.cylinder(x1 - 0.05, z1 - 0.05, 0.014, 0.014, 0.13, 0.16, METAL, STEEL, n=10)
    # parapet on the low roof
    for (a, b, c, e) in ((x0, x1, z1 - 0.005, z1), (x1 - 0.005, x1, z0, z1)):
        p.d.box(a, b, 0.13, 0.14, c, e, PAINT, CONCRETE)
    return p


def striped_chimney():
    p = Part("chimney", 0.08, -0.6, seed=17)
    p.m.box(-0.05, 0.05, FOOT, 0.03, -0.05, 0.05, PAINT, CONCRETE, bevel=0.003)
    h, r0, r1 = 0.62, 0.032, 0.022
    bands = 8
    y0 = 0.03
    for k in range(bands):
        ya, yb = y0 + (h - y0) * k / bands, y0 + (h - y0) * (k + 1) / bands
        ra = r0 + (r1 - r0) * k / bands
        rb = r0 + (r1 - r0) * (k + 1) / bands
        p.m.cylinder(0, 0, ra, rb, ya, yb, PAINT, RED if (bands - k) % 2 else WHITE, n=14, caps=k == bands - 1,
                     top=(PAINT, DARK))
    # a walkway ring near the top
    yr = y0 + (h - y0) * 0.8
    p.d.cylinder(0, 0, r1 + 0.016, r1 + 0.016, yr, yr + 0.005, METAL, STEEL, n=14)
    p.d.cylinder(0, 0, r1 + 0.016, r1 + 0.016, yr + 0.02, yr + 0.023, METAL, YELLOW, n=14, caps=False)
    return p


def tank(p, x, z, r, h):
    p.d.cylinder(x, z, r + 0.004, r + 0.004, FOOT, 0.01, PAINT, CONCRETE_DARK, n=16)
    p.d.cylinder(x, z, r, r, 0.01, h, PAINT, WHITE, n=16, caps=False)
    p.d.cylinder(x, z, r, r * 0.25, h, h + r * 0.3, PAINT, shade(WHITE, 0.95), n=16)
    p.d.cylinder(x, z, r + 0.002, r + 0.002, h * 0.55, h * 0.6, PAINT, YELLOW, n=16, caps=False)
    # railing round the top and a ladder up the front
    p.d.cylinder(x, z, r + 0.003, r + 0.003, h + 0.018, h + 0.021, METAL, YELLOW, n=16, caps=False)
    for i in range(8):
        a = i * math.tau / 8
        p.d.bar((x + math.cos(a) * (r + 0.002), h, z + math.sin(a) * (r + 0.002)),
                (x + math.cos(a) * (r + 0.002), h + 0.02, z + math.sin(a) * (r + 0.002)), 0.003, METAL, YELLOW)
    for s in (-1, 1):
        p.d.bar((x + s * 0.008, 0.01, z + r + 0.006), (x + s * 0.008, h + 0.02, z + r + 0.006), 0.003, METAL, YELLOW)
    for k in range(6):
        y = 0.03 + k * (h - 0.03) / 6
        p.d.bar((x - 0.008, y, z + r + 0.006), (x + 0.008, y, z + r + 0.006), 0.002, METAL, YELLOW)


def tanks():
    p = Part("tanks", 0.44, -0.3, seed=19)
    tank(p, -0.06, 0.02, 0.07, 0.2)
    tank(p, 0.1, -0.06, 0.055, 0.16)
    p.d.tube((-0.06 + 0.07, 0.12, 0.02), (0.1 - 0.055, 0.12, -0.06), 0.008, METAL, SILVER, n=8)
    return p


def pipe_rack():
    """A steel trestle carrying three pipes from the plant to the tanks."""
    p = Part("piperack", 0.14, -0.34, seed=23)
    L = 0.24
    for x in (-L / 2 + 0.02, 0.0, L / 2 - 0.02):
        for z in (-0.025, 0.025):
            p.m.box(x - 0.004, x + 0.004, FOOT, 0.1, z - 0.004, z + 0.004, METAL, STEEL)
        p.d.box(x - 0.005, x + 0.005, 0.092, 0.1, -0.032, 0.032, METAL, STEEL)
        p.d.box(x - 0.005, x + 0.005, 0.05, 0.056, -0.032, 0.032, METAL, STEEL)
    for k, (z, r, rgb) in enumerate(((-0.018, 0.008, SILVER), (0.0, 0.006, YELLOW), (0.018, 0.008, SILVER))):
        p.d.tube((-L / 2, 0.108, z), (L / 2, 0.108, z), r, METAL if rgb == SILVER else PAINT, rgb, n=8)
    p.d.tube((-L / 2, 0.06, 0.0), (L / 2, 0.06, 0.0), 0.007, PAINT, srgb(0x4E7FA8), n=8)
    return p


def apron():
    p = Part("ground_apron", -0.24, 0.4)
    w, d = 0.5, 0.3
    p.d.box(-w / 2, w / 2, -0.02, 0.005, -d / 2, d / 2, PAINT, CONCRETE_DARK, bevel=0.003)
    for x in (-0.12, 0.0, 0.12):  # parking lines
        p.d.box(x - 0.003, x + 0.003, 0.005, 0.0062, -d / 2 + 0.02, d / 2 - 0.02, PAINT, YELLOW)
    p.d.box(-w / 2 + 0.02, w / 2 - 0.02, 0.005, 0.0062, -0.003, 0.003, PAINT, WHITE)
    return p


def container(p, x, z, yaw, rgb, y=0.005, L=0.12):
    with p.at(x, y, z, yaw):
        p.m.box(-L / 2, L / 2, 0.0, 0.05, -0.024, 0.024, METAL, rgb, bevel=0.002, top=(PAINT, shade(rgb, 0.9)))
        for xx in (-L / 2, L / 2):
            p.d.box(xx - 0.003, xx + 0.003, 0.0, 0.05, -0.026, 0.026, PAINT, shade(rgb, 0.7))


def containers():
    p = Part("containers", -0.3, 0.38, seed=31)
    container(p, -0.1, -0.06, 0.0, RED)
    container(p, -0.1, 0.0, 0.0, BLUE)
    container(p, -0.1, -0.03, 0.0, srgb(0x4C8C5A), y=0.055)
    container(p, 0.1, -0.05, 0.0, YELLOW)
    for i, (x, z) in enumerate(((0.06, 0.05), (0.1, 0.06), (0.08, 0.09))):
        p.d.box(x - 0.016, x + 0.016, 0.005, 0.035, z - 0.016, z + 0.016, WOOD, srgb(0xC09A5A),
                top=(WOOD, srgb(0xB08A4C)))
    return p


def lorry():
    p = Part("lorry", 0.5, 0.3, 0.6)
    # cab at +X, trailer behind
    p.m.box(-0.11, 0.06, 0.016, 0.026, -0.024, 0.024, METAL, IRON, bottom=True)
    p.m.box(0.06, 0.1, 0.016, 0.07, -0.026, 0.026, PAINT, WHITE, bevel=0.004)
    p.opening("+x", -0.02, 0.02, 0.045, 0.064, 0.004, back=(GLASS, PANE), reveal=(PAINT, WHITE), at=0.1)
    p.m.box(-0.12, 0.054, 0.026, 0.08, -0.026, 0.026, METAL, BLUE, bevel=0.003, top=(PAINT, shade(BLUE, 0.9)))
    for x in (-0.09, -0.06, 0.08):
        for z in (-0.024, 0.024):
            p.d.tube((x, 0.014, z - 0.004), (x, 0.014, z + 0.004), 0.014, PAINT, srgb(0x222222), n=10)
    return p


def industrial_complex():
    return [
        plant(),
        striped_chimney(),
        pipe_rack(),
        tanks(),
        apron(),
        containers(),
        lorry(),
    ]


# --- watermill ------------------------------------------------------------------------------------------------------

def mill_house():
    """Stone ground floor, a timber-framed upper storey, a clay tile roof; the wheel hangs on the +X gable."""
    p = Part("mill", -0.19, -0.05, seed=37)
    w, d, h0, h = 0.24, 0.2, 0.09, 0.17
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    p.m.box(x0 - 0.008, x1 + 0.008, DEEP, 0.012, z0 - 0.008, z1 + 0.008, RUBBLE, STONE, bevel=0.003)
    p.m.box(x0, x1, 0.012, h0, z0, z1, RUBBLE, STONE, bevel=0.003)
    p.m.box(x0 - 0.006, x1 + 0.006, h0, h, z0 - 0.006, z1 + 0.006, PAINT, PLASTER)
    timber_frame(p, "+z", z1 + 0.006, x0 - 0.006, x1 + 0.006, h0, h, bays=4)
    timber_frame(p, "+x", x1 + 0.006, z0 - 0.006, z1 + 0.006, h0, h, bays=3)
    timber_frame(p, "-x", x0 - 0.006, z0 - 0.006, z1 + 0.006, h0, h, bays=3)
    p.d.gable(x0 - 0.006, x1 + 0.006, z0 - 0.006, z1 + 0.006, h, 0.12, SLATE, CLAY, end=(PAINT, PLASTER), over=0.02,
              thick=0.012)
    timber_frame(p, "+x", x1 + 0.006, z0 + 0.02, z1 - 0.02, h, h + 0.07, bays=2, braces=False)
    p.d.bar((x0 - 0.03, h + 0.122, 0), (x1 + 0.03, h + 0.122, 0), 0.014, SLATE, shade(CLAY, 0.8))
    # chimney
    p.d.box(x0 + 0.03, x0 + 0.065, h + 0.03, h + 0.16, -0.05, -0.015, RUBBLE, STONE, top=(PAINT, DARK))
    # door and windows
    p.opening("+z", -0.07, -0.03, 0.012, 0.075, 0.01, back=(WOOD, srgb(0x5A3A22)), reveal=(RUBBLE, STONE), at=z1, arch=True)
    windows(p, "+z", z1, [0.04, 0.085], 0.035, 0.065, 0.026, sill=(WOOD, TIMBER), reveal=(RUBBLE, STONE))
    windows(p, "+z", z1 + 0.006, [-0.07, 0.0, 0.07], 0.11, 0.145, 0.028, sill=(WOOD, TIMBER), reveal=(WOOD, TIMBER))
    windows(p, "+x", x1, [-0.04, 0.04], 0.04, 0.07, 0.024, sill=(WOOD, TIMBER), reveal=(RUBBLE, STONE))
    windows(p, "+x", x1 + 0.006, [0.0], 0.11, 0.145, 0.028, sill=(WOOD, TIMBER), reveal=(WOOD, TIMBER))
    # loft hoist beam over the front
    p.d.bar((0.0, h + 0.02, z1), (0.0, h + 0.02, z1 + 0.05), 0.01, WOOD, TIMBER)
    # a flower box under the upper windows
    p.d.box(-0.1, 0.1, 0.1, 0.108, z1 + 0.006, z1 + 0.018, WOOD, TIMBER)
    return p


def water_wheel():
    """An undershot wheel turning about X, so it stands in the YZ plane along the river. The origin is on the
    waterline, so the bottom paddles dip into the river; the axle runs from the mill wall (-X) to a trestle in the water."""
    p = Part("nodecal_wheel", 0.06, 0.0, seed=41)
    r = 0.14
    y = r - 0.03
    xa, xb = -0.035, 0.03
    p.d.tube((-0.13, y, 0.0), (0.07, y, 0.0), 0.009, METAL, IRON, n=8)
    n = 16
    for x in (xa, xb):
        for i in range(n):
            a0, a1 = i * math.tau / n, (i + 1) * math.tau / n
            p.d.bar((x, y + math.sin(a0) * r, math.cos(a0) * r), (x, y + math.sin(a1) * r, math.cos(a1) * r), 0.012,
                    WOOD, TIMBER, h=0.012)
        for i in range(8):
            a = i * math.tau / 8 + 0.2
            p.d.bar((x, y, 0.0), (x, y + math.sin(a) * r, math.cos(a) * r), 0.008, WOOD, TIMBER)
        p.d.tube((x - 0.01, y, 0.0), (x + 0.01, y, 0.0), 0.022, WOOD, shade(TIMBER, 0.8), n=8)
    for i in range(n):
        a = (i + 0.5) * math.tau / n
        c, s = math.cos(a), math.sin(a)
        pts = []
        for x in (xa - 0.006, xb + 0.006):
            for rr, t in ((r * 0.78, -0.003), (r * 0.78, 0.003), (r * 1.08, 0.003), (r * 1.08, -0.003)):
                pts.append((x, y + s * rr + c * t, c * rr - s * t))
        p.d.hull(pts, WOOD, TIMBER_LIGHT)
    # trestle in the river
    for sz in (-1, 1):
        p.d.bar((0.06, -0.06, sz * 0.05), (0.06, y - 0.008, sz * 0.008), 0.012, WOOD, TIMBER)
    p.d.box(0.05, 0.072, y - 0.016, y - 0.006, -0.02, 0.02, WOOD, TIMBER_LIGHT)
    return p


def millstones():
    p = Part("millstones", -0.5, -0.22, seed=43)
    p.m.cylinder(0, 0, 0.05, 0.05, FOOT, 0.022, RUBBLE, QUERN, n=14, top=(ASHLAR, QUERN))
    p.d.cylinder(0, 0, 0.012, 0.012, 0.022, 0.024, PAINT, DARK, n=8)
    p.d.tube((0.02, 0.05, -0.05), (0.04, 0.05, -0.05), 0.048, RUBBLE, shade(QUERN, 0.92), n=14)
    barrel(p, 0.08, 0.04)
    return p


def fence(name, x, z, yaw, length=0.32, posts=6):
    p = Part(name, x, z, yaw)
    for i in range(posts):
        xx = -length / 2 + length * i / (posts - 1)
        p.m.box(xx - 0.006, xx + 0.006, FOOT, 0.06, -0.006, 0.006, WOOD, TIMBER)
    for y in (0.022, 0.046):
        p.d.box(-length / 2, length / 2, y - 0.004, y + 0.004, 0.006, 0.012, WOOD, TIMBER_LIGHT)
    return p


def watermill():
    """Convention for faceRiver models: the game puts the origin on the near waterline of the river, with +X straight
    across the water and Z along the river. The wheel stands in the water; everything else stays on the bank (-X)."""
    return [
        mill_house(),
        water_wheel(),
        sacks("sacks", -0.2, 0.2, 5, 9),
        handcart("cart", -0.5, 0.2, 0.4),
        millstones(),
        fence("fence", -0.38, -0.42, 0.1),
    ]


# --- windmill -------------------------------------------------------------------------------------------------------

def sail(p, hub, angle, length, inner=0.04, width=0.06, z=0.0, cloth=True):
    """One lattice sail in the XY plane at depth z: a stock from the hub, a lattice frame beside it, canvas over part."""
    c, s = math.cos(angle), math.sin(angle)
    px, py = -s, c

    def pt(r, off, dz=0.0):
        return (hub[0] + c * r + px * off, hub[1] + s * r + py * off, z + dz)

    p.d.bar(pt(0.0, 0.0), pt(length, 0.0), 0.009, WOOD, TIMBER)
    p.d.bar(pt(inner, width), pt(length, width), 0.005, WOOD, TIMBER_LIGHT)
    bars = 7
    for k in range(bars + 1):
        r = inner + (length - inner) * k / bars
        p.d.bar(pt(r, -0.004), pt(r, width), 0.004, WOOD, TIMBER_LIGHT)
    if cloth:
        a, b = inner + 0.01, length - 0.02
        pts = [pt(a, 0.004, -0.003), pt(b, 0.004, -0.003), pt(b, width - 0.004, -0.003), pt(a, width - 0.004, -0.003)]
        pts += [(x, y, zz - 0.003) for x, y, zz in pts]
        p.d.hull(pts, PAINT, CANVAS)


def tower_mill():
    """A plastered tower mill on a stone base, with a boat-shaped wooden cap and four lattice sails on the front."""
    p = Part("mill", -0.12, -0.34, seed=47)
    r0, r1, h = 0.1, 0.07, 0.36
    p.m.cylinder(0, 0, r0 + 0.012, r0 + 0.006, DEEP, 0.05, RUBBLE, STONE, n=14)
    p.m.cylinder(0, 0, r0, r1, 0.05, h, PAINT, WHITEWASH, n=14)
    for y, rr in ((0.12, None), (0.24, None)):
        f = (y - 0.05) / (h - 0.05)
        rr = r0 + (r1 - r0) * f
        p.opening("+z", -0.012, 0.012, y, y + 0.03, 0.02, back=(GLASS, PANE), reveal=(PAINT, shade(WHITEWASH, 0.8)),
                  at=rr, arch=True)
    p.opening("+z", -0.022, 0.022, 0.05, 0.11, 0.025, back=(WOOD, srgb(0x5A3A22)), reveal=(RUBBLE, STONE),
              at=r0 - 0.01, arch=True)
    p.opening("+x", -0.012, 0.012, 0.18, 0.21, 0.02, back=(GLASS, PANE), reveal=(PAINT, shade(WHITEWASH, 0.8)),
              at=r0 + (r1 - r0) * 0.5, arch=True)
    p.d.cylinder(0, 0, r0 + 0.016, r0 + 0.016, 0.046, 0.056, RUBBLE, STONE, n=14, caps=False)
    # cap: a curb ring and a ribbed wooden dome
    p.d.cylinder(0, 0, r1 + 0.012, r1 + 0.012, h, h + 0.014, WOOD, TIMBER, n=14, top=(WOOD, TIMBER))
    p.d.cylinder(0, 0, r1 + 0.01, 0.0, h + 0.014, h + 0.11, SLATE, srgb(0x5A4632), n=14)
    p.d.tube((0, h + 0.05, 0.0), (0, h + 0.05, r1 + 0.05), 0.012, WOOD, TIMBER, n=8)  # windshaft
    hub = (0.0, h + 0.05)
    zs = r1 + 0.05
    for k in range(4):
        sail(p, hub, math.pi / 4 + k * math.pi / 2, 0.3, z=zs)
    p.d.tube((0, h + 0.05, zs - 0.005), (0, h + 0.05, zs + 0.014), 0.018, WOOD, shade(TIMBER, 0.8), n=8)
    # a gallery ring around the waist
    p.d.cylinder(0, 0, r0 + 0.02, r0 + 0.02, 0.15, 0.158, WOOD, TIMBER, n=14)
    return p


def store_shed():
    p = Part("store", 0.44, -0.16, -0.45, seed=53)
    w, d, h = 0.14, 0.11, 0.08
    p.m.box(-w / 2 - 0.005, w / 2 + 0.005, DEEP, 0.01, -d / 2 - 0.005, d / 2 + 0.005, RUBBLE, STONE)
    p.m.box(-w / 2, w / 2, 0.01, h, -d / 2, d / 2, WOOD, BOARDS, bevel=0.002)
    p.d.gable(-w / 2, w / 2, -d / 2, d / 2, h, 0.06, SLATE, srgb(0x6E5C48), end=(WOOD, BOARDS), over=0.014, thick=0.008)
    p.opening("+z", -0.022, 0.022, 0.01, 0.07, 0.008, back=(WOOD, shade(BOARDS, 0.7)), reveal=(WOOD, TIMBER), at=d / 2)
    p.opening("+x", -0.014, 0.014, 0.04, 0.062, 0.006, back=(GLASS, PANE), reveal=(WOOD, TIMBER), at=w / 2)
    barrel(p, w / 2 + 0.02, d / 2 + 0.02)
    return p


def haystack():
    p = Part("haystack", 0.6, 0.1, seed=59)
    hay, dark = srgb(0xD8B85E), srgb(0xA4813C)
    p.m.cylinder(0, 0, 0.06, 0.068, FOOT, 0.05, PAINT, hay, n=10, caps=False)
    p.m.cylinder(0, 0, 0.068, 0.0, 0.05, 0.15, SLATE, dark, n=10)
    return p


def windmill():
    return [
        tower_mill(),
        store_shed(),
        sacks("sacks", 0.36, 0.34, 5, 13, 0.2),
        handcart("cart", -0.46, 0.24, 0.6),
        haystack(),
    ]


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
    """The middle of the ground the leak has soaked: between the drip and the pipe's foot, a little out from them."""
    x, z = wellhead_spot()
    turn, out = PUMP_YAW + OUTLETS, (LEAK + 0.02) * PUMP_SCALE
    return [round(x + math.sin(turn) * out, 4), 0, round(z + math.cos(turn) * out, 4)]


def oil_well():
    return [pumpjack(), wellhead(), leak()]


# The pit the well has tapped is gone; what leaks soaks into the ground (ImprovementRenderer.Effects.cs).
WELL = {
    "lean": 0,
    "resources": {"world:oil": {"hidden": True}},
    "effects": [{"kind": "stain", "at": leak_spot(), "radius": 0.25, "height": 1, "where": "land"}],
}


MODELS = {
    "improvement_improvement_well": (oil_well, "tile", WELL),
    "improvement_improvement_workshop": workshop,
    "improvement_improvement_3factory": factory,
    "improvement_improvement_5factory": industrial_complex,
    "improvement_improvement_watermill": (watermill, "tile", {"faceRiver": True}),
    "improvement_improvement_windmill": windmill,
    "improvement_improvement_desertwindmill": windfarm,
    "improvement_improvement_windtrap": windtrap,
    "improvement_improvement_geothermal_borehole": (geothermal, "tile", GEOTHERMAL),
}
