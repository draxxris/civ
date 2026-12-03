"""Crop and farm-animal pieces of the procedural bonus (map resource) models: palette, bars, faceted crowns, stains,
ground plates and a horse. They came from the procedural farming group, whose improvements are now modelled in Blender
(tools/art/blender_improvements/farming.py)."""
import math  # noqa: F401

from .kit import *  # noqa: F401,F403
from .kit import FOOT, Part

GRAIN_GOLD = srgb(0xD4B04C)
GRAIN_GOLD_DARK = srgb(0xBA963C)
SOIL_DARK = srgb(0x4E3824)
LEAF = srgb(0x4F8030)
LEAF_DARK = srgb(0x3C6626)
LEAF_LIGHT = srgb(0x679A3A)
APPLE = srgb(0xC8382A)
BASKET = srgb(0xB08850)
BUSH = srgb(0x3E6C2A)
BUSH_LIGHT = srgb(0x5A8C34)
COTTON = srgb(0xF4F0E6)
BERRY = srgb(0xA8352B)
BANANA = srgb(0x93B83E)
BANANA_DARK = srgb(0x6F9530)
TOBACCO = srgb(0x9A7438)
VINE = srgb(0x5E8C34)
VINE_DARK = srgb(0x4A7429)
GRAPE = srgb(0x55305A)
OIL = srgb(0x1C1815)
OIL_SHEEN = srgb(0x2C2622)


def tube(part, a, b, r, colour, n=6, end=None):
    """A round bar from point a to point b."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    axis = (b - a) / np.linalg.norm(b - a)
    side = np.cross(axis, (0, 1, 0) if abs(axis[1]) < 0.9 else (1, 0, 0))
    side /= np.linalg.norm(side)
    up = np.cross(side, axis)
    ring = [(side * math.cos(k * math.tau / n) + up * math.sin(k * math.tau / n)) * r for k in range(n)]
    pts = [a + c for c in ring] + [b + c for c in ring]
    faces = [list(range(n)), list(range(n, 2 * n))] + [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)]
    part.hull(pts, faces, [end or colour, end or colour] + [colour] * n)


def ball(part, x, y, z, r, h, colours, n=6, phase=0.0):
    """A faceted crown or bush: a point below, two staggered rings and a point on top; r wide and h tall."""
    pts = [(x, y, z)]
    for ring, (t, s) in enumerate(((0.32, 1.0), (0.7, 0.85))):
        for i in range(n):
            a = phase + (i + 0.5 * ring) * math.tau / n
            pts.append((x + math.cos(a) * r * s, y + h * t, z + math.sin(a) * r * s))
    pts.append((x, y + h, z))
    centre = (x, y + h * 0.5, z)
    top = len(pts) - 1
    k = 0
    for i in range(n):
        i1 = (i + 1) % n
        part.tri(pts[0], pts[1 + i], pts[1 + i1], colours[k % len(colours)], centre)
        part.tri(pts[1 + i], pts[1 + n + i], pts[1 + i1], colours[(k + 1) % len(colours)], centre)
        part.tri(pts[1 + i1], pts[1 + n + i], pts[1 + n + i1], colours[(k + 2) % len(colours)], centre)
        part.tri(pts[1 + n + i], pts[top], pts[1 + n + i1], colours[(k + 3) % len(colours)], centre)
        k += 1


def blob(part, rx, rz, colour, rng, at=(0, 0, 0), y=0.003, n=10):
    """A flat irregular stain or puddle, fanned from its centre."""
    cx, _, cz = at
    pts = []
    for i in range(n):
        a = (i + 0.3 * rng.random()) * math.tau / n
        j = 0.55 + 0.45 * rng.random()
        pts.append((cx + math.cos(a) * rx * j, cz + math.sin(a) * rz * j))
    centre_top = (cx, y, cz)
    below = (cx, FOOT, cz)
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        part.tri(centre_top, (x0, y, z0), (x1, y, z1), colour, below)
        part.quad((x0, FOOT / 2, z0), (x1, FOOT / 2, z1), (x1, y, z1), (x0, y, z0), colour, (cx, y / 2, cz))


def slab(part, w, d, colour, y=0.005, x=0.0, z=0.0, top=None):
    """A ground plate centred at (x, z) that reaches a little below the surface."""
    box(part, x - w / 2, FOOT / 2, z - d / 2, x + w / 2, y, z + d / 2, colour, top=top)


def horse(name, coat=HORSE_BAY, mane=HORSE_DARK, grazing=False):
    """A small low-poly horse facing +X."""
    p = Part(name)
    body = [(-0.034, 0.042, -0.012), (0.03, 0.042, -0.012), (0.03, 0.042, 0.012), (-0.034, 0.042, 0.012),
            (-0.036, 0.068, -0.014), (0.032, 0.07, -0.014), (0.032, 0.07, 0.014), (-0.036, 0.068, 0.014)]
    p.hull(body, BOX_FACES, coat)
    for sx in (-0.026, 0.022):
        for sz in (-0.008, 0.008):
            beam(p, (sx, 0.046, sz), (sx + 0.002, 0.0, sz), 0.007, coat)
            box(p, sx - 0.003, 0.0, sz - 0.004, sx + 0.005, 0.008, sz + 0.004, HORSE_DARK)
    if grazing:
        neck_top, head_tip = (0.05, 0.03, 0.0), (0.058, 0.006, 0.0)
    else:
        neck_top, head_tip = (0.048, 0.098, 0.0), (0.07, 0.082, 0.0)
    beam(p, (0.024, 0.062, 0.0), neck_top, 0.016, coat)
    beam(p, neck_top, head_tip, 0.013, coat)
    beam(p, (0.022, 0.074, 0.0), (neck_top[0] - 0.004, neck_top[1] + 0.006, 0.0), 0.006, mane)
    beam(p, (-0.036, 0.066, 0.0), (-0.046, 0.03, 0.0), 0.006, mane)
    return p
