"""Workshops, factories, mills, wind and geothermal power, modelled after the reference sheets in
tools/art/sources/improvements/industry: reference_workshop_factories.png (workshop, factory, industrial complex) and
reference_mills_power.png (watermill, windmill, wind farm, windtrap, geothermal plant).

Each model keeps the layout of the procedural models it replaces: separate parts, each seated on the ground at its own
origin, so a model on hills stands upright piece by piece. +Z is the front, toward the default camera.
"""
from __future__ import annotations

import math
import random

from . import kit_works as KIT
from .kit_works import (ASHLAR, BRICK, DEEP, FOOT, GLASS, GLOW, METAL, PAINT, RUBBLE, SLATE, WOOD, Part,
                             face_box, shade, srgb)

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
STEAM = srgb(0xF2F2EF)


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

def power_house():
    p = Part("plant", -0.28, -0.38, seed=97)
    w, d, h = 0.3, 0.2, 0.12
    x0, x1, z0, z1 = -w / 2, w / 2, -d / 2, d / 2
    p.m.box(x0 - 0.008, x1 + 0.008, DEEP, 0.012, z0 - 0.008, z1 + 0.008, PAINT, CONCRETE_DARK, bevel=0.003)
    p.m.box(x0, x1, 0.012, h, z0, z1, PAINT, CONCRETE, bevel=0.003)
    # concrete pilasters
    for x in (x0 + 0.002, -0.05, 0.05, x1 - 0.002):
        p.d.box(x - 0.008, x + 0.008, 0.012, h, z1, z1 + 0.008, PAINT, shade(CONCRETE, 0.92))
    p.d.gable(x0, x1, z0, z1, h, 0.04, METAL, srgb(0x8A9096), end=(PAINT, CONCRETE), over=0.012, thick=0.008)
    windows(p, "+z", z1, [-0.1, 0.0, 0.1], 0.06, 0.1, 0.05, sill=(PAINT, CONCRETE_DARK), reveal=(PAINT, CONCRETE_DARK))
    windows(p, "+x", x1, [-0.05, 0.05], 0.06, 0.1, 0.05, sill=(PAINT, CONCRETE_DARK), reveal=(PAINT, CONCRETE_DARK))
    p.opening("+x", -0.025, 0.025, 0.012, 0.05, 0.01, back=(METAL, STEEL), reveal=(PAINT, CONCRETE_DARK), at=x1)
    # a side annex with a roller door
    p.m.box(x1, x1 + 0.08, 0.012, 0.07, z0 + 0.03, z1 - 0.03, PAINT, shade(CONCRETE, 0.95), bevel=0.002,
            top=(PAINT, CONCRETE_DARK))
    p.opening("+z", x1 + 0.015, x1 + 0.065, 0.012, 0.055, 0.008, back=(METAL, srgb(0x7E848A)),
              reveal=(PAINT, CONCRETE_DARK), at=z1 - 0.03)
    return p


def cooling_stacks():
    """Two short concrete stacks with red bands, venting white steam."""
    p = Part("stacks", 0.3, -0.42, seed=101)
    p.m.box(-0.12, 0.12, DEEP, 0.02, -0.07, 0.07, PAINT, CONCRETE_DARK, bevel=0.003)
    rng = random.Random(5)
    for x in (-0.06, 0.06):
        p.d.cylinder(x, 0, 0.052, 0.044, 0.02, 0.2, PAINT, CONCRETE, n=16, caps=False)
        p.d.cylinder(x, 0, 0.045, 0.05, 0.2, 0.23, PAINT, CONCRETE, n=16, caps=False)
        p.d.cylinder(x, 0, 0.05, 0.04, 0.23, 0.232, PAINT, CONCRETE_DARK, n=16, caps=False)
        p.d.cylinder(x, 0, 0.04, 0.04, 0.22, 0.232, PAINT, DARK, n=16)
        p.d.cylinder(x, 0, 0.049, 0.049, 0.18, 0.2, PAINT, RED, n=16, caps=False)
        # steam: a few puffs rising and drifting
        for k, (dy, rr) in enumerate(((0.26, 0.035), (0.31, 0.045), (0.37, 0.05))):
            cx, cz = x + 0.015 * k + rng.uniform(-0.005, 0.005), -0.01 * k
            pts = [(cx + math.cos((i + 0.5 * j) * math.tau / 9) * rr * math.cos(t), dy + rr * 0.8 * math.sin(t),
                    cz + math.sin((i + 0.5 * j) * math.tau / 9) * rr * math.cos(t))
                   for i in range(9) for j, t in enumerate((-1.1, -0.55, 0.0, 0.55, 1.1))]
            pts += [(cx, dy + rr * 0.8, cz), (cx, dy - rr * 0.8, cz)]
            p.d.hull(pts, PAINT, STEAM, bevel=0.0)
    return p


def wellhead(name, x, z, seed):
    """A wellhead on a concrete pad: a valve tree with red handwheels."""
    p = Part(name, x, z, seed=seed)
    p.m.box(-0.06, 0.06, DEEP, 0.015, -0.06, 0.06, PAINT, CONCRETE_DARK, bevel=0.003, top=(PAINT, CONCRETE))
    p.d.cylinder(0, 0, 0.022, 0.022, 0.015, 0.03, METAL, STEEL, n=10)
    p.d.cylinder(0, 0, 0.012, 0.012, 0.03, 0.12, METAL, SILVER, n=10)
    for y in (0.055, 0.095):
        p.d.cylinder(0, 0, 0.018, 0.018, y - 0.006, y + 0.006, METAL, STEEL, n=10)
    for y, side in ((0.075, 1), (0.105, -1)):
        p.d.tube((0, y, 0), (side * 0.04, y, 0), 0.007, METAL, SILVER, n=8)
        p.d.tube((side * 0.04, y - 0.016, 0), (side * 0.04, y + 0.016, 0), 0.004, PAINT, RED, n=8)
    p.d.tube((0, 0.13, -0.012), (0, 0.13, 0.012), 0.02, PAINT, RED, n=10)
    return p


def pipe_run(name, a, b, trim=(0.08, 0.06), step=0.12):
    """Silver insulated pipe on low supports from (x, z) point a toward b, shortened by trim at each end, with an
    expansion loop halfway. It is cut into segments of about step, each a part of its own (name_0, name_1, ...) seated
    at its own middle, so on a slope the run follows the ground instead of floating off it."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    dist = math.hypot(dx, dz)
    ux, uz = dx / dist, dz / dist
    L = dist - trim[0] - trim[1]
    count = max(1, round(L / step))
    seg = L / count
    y, r = 0.04, 0.012
    parts = []
    for i in range(count):
        t = trim[0] + (i + 0.5) * seg
        p = Part(f"{name}_{i}", a[0] + ux * t, a[1] + uz * t, math.atan2(-dz, dx), seed=103 + i)
        half = seg / 2 + 0.004  # a little overlap hides the joint when neighbours sit at different heights
        if i == count // 2:
            lw, lh = 0.05, 0.07
            pts = [(-half, y, 0), (-lw / 2, y, 0), (-lw / 2, y + lh, 0), (lw / 2, y + lh, 0), (lw / 2, y, 0), (half, y, 0)]
            for c in pts[1:-1]:
                p.d.cylinder(c[0], 0, r * 1.15, r * 1.15, c[1] - r * 1.15, c[1] + r * 1.15, METAL, SILVER, n=8)
            supports = (-seg / 2 + 0.015, seg / 2 - 0.015)
        else:
            pts = [(-half, y, 0), (half, y, 0)]
            supports = (0.0,)
        for s_, e in zip(pts, pts[1:]):
            p.d.tube(s_, e, r, METAL, SILVER, n=8, caps=False)
        for x in supports:
            p.m.box(x - 0.007, x + 0.007, DEEP, y - r, -0.014, 0.014, PAINT, CONCRETE_DARK)
            p.d.box(x - 0.004, x + 0.004, y - r, y + r * 1.2, -r - 0.003, -r, METAL, STEEL)
        parts.append(p)
    return parts


def geothermal():
    well, well_b = (0.54, 0.2), (-0.52, 0.16)
    return [
        power_house(),
        cooling_stacks(),
        wellhead("well", *well, 107),
        wellhead("well_b", *well_b, 109),
        *pipe_run("pipes", well, (0.4, -0.26)),
        *pipe_run("pipes_b", well_b, (-0.34, -0.2)),
    ]


MODELS = {
    "improvement_improvement_workshop": workshop,
    "improvement_improvement_3factory": factory,
    "improvement_improvement_5factory": industrial_complex,
    "improvement_improvement_watermill": (watermill, "tile", {"faceRiver": True}),
    "improvement_improvement_windmill": windmill,
    "improvement_improvement_desertwindmill": windfarm,
    "improvement_improvement_windtrap": windtrap,
    "improvement_improvement_geothermal_borehole": geothermal,
}
