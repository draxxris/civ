"""Tribal village (goody hut), city ruins, the dig site and Machu Picchu.

References: tools/art/sources/improvements/landmarks/goody_hut.png (the tribal village) and reference.png (ruins,
arcology ruins, dig site, the Inca citadel).
"""
from __future__ import annotations

import math

from . import kit_town as KIT
from .kit_town import (ASHLAR, FOOT, GLOW, PLAIN, PLASTER, RUBBLE, SLATE, THATCH, WOOD, Part, at, grey, ngon, shade,
                  srgb)

MUD = srgb(0xB08A66)  # tint on the plaster texture: sun-baked mud
MUD_DARK = srgb(0x7A5A40)
STRAW = srgb(0xF2E2C0)  # tint on the thatch texture
STRAW_DARK = srgb(0xC9B08A)
TIMBER = srgb(0x8A6A4E)
TIMBER_DARK = srgb(0x5E4636)
RED = srgb(0xB23A26)
RED_DARK = srgb(0x8A2A1C)
BLUE = srgb(0x2E78A0)
TEAL = srgb(0x3AA6A6)
YELLOW = srgb(0xE8B83A)
WHITE = srgb(0xEDE3CC)
BONE = srgb(0xE9DFC6)
BONE_DARK = srgb(0xBFB298)
BLACK = srgb(0x1C140E)
HEARTH = srgb(0xFF9A3A)  # glow: a fire-lit doorway
FLAME = srgb(0xFFC248)
EMBER = srgb(0xFF6A1E)
GOLD = srgb(0xB8800F)
IRON = srgb(0x4A4A4C)
CLAY = srgb(0xA65A3A)
CLAY_LIGHT = srgb(0xC27B52)
HIDE = srgb(0xD9BE96)
STONE = grey(0.78)


# --- the tribal village (goody hut) -----------------------------------------------------------------------------------

def thatch_cone(p: Part, r_eave, y_eave, height, tiers=2, apex=(0.0, 0.0), band=None):
    """A thick, layered conical thatch roof: each tier a frustum with a fringe lip under it; the top tier a cone.
    band = (y0, y1, colour) paints a ring of the roof."""
    lip = 0.012
    y = y_eave
    r = r_eave
    top = y_eave + height
    step = height / (tiers + 0.6)
    for t in range(tiers):
        y_next = y + step
        r_next = r_eave * (1 - (y_next - y_eave) / height)
        # the fringe: a short, nearly upright band at the tier's foot, then the sloping tier itself
        p.drum(apex[0] * (y - y_eave) / height, apex[1] * (y - y_eave) / height, r, r * 0.97, y - lip, y, THATCH,
               STRAW_DARK, n=14)
        p.drum(0, 0, r * 0.97, r_next, y, y_next, THATCH, STRAW, n=14)
        y, r = y_next - lip * 0.35, r_next * 1.1
    p.drum(0, 0, r, r * 0.97, y - lip, y, THATCH, STRAW_DARK, n=14)
    p.cone(0, 0, r * 0.97, y, top, THATCH, STRAW, n=14, apex=apex)
    if band:
        y0, y1, colour = band
        r0 = r_eave * (1 - (y0 - y_eave) / height) + 0.004
        r1 = r_eave * (1 - (y1 - y_eave) / height) + 0.004
        p.drum(0, 0, r0, r1, y0, y1, PLAIN, colour, n=14)
    return top


def finial(p: Part, y, apex=(0.0, 0.0), spread=0.018, length=0.03):
    """A bundle of sticks bound at the roof's peak, fanning up."""
    for i in range(5):
        a = i * math.tau / 5 + 0.3
        base = (apex[0], y - 0.014, apex[1])
        tip = (apex[0] + math.cos(a) * spread, y + length, apex[1] + math.sin(a) * spread)
        p.beam(base, tip, 0.0045, WOOD, TIMBER)
    p.drum(apex[0], apex[1], 0.007, 0.007, y - 0.012, y - 0.002, PLAIN, srgb(0x6B4A2C), n=6)


def round_hut(name, r=0.06, wall=0.045, rise=0.085, seed=1, glow_windows=True, band=True):
    """A round mud hut with a painted band and a thick layered thatch roof; the doorway faces +Z, cut into the wall,
    fire-lit inside, with a timber frame."""
    p = Part(name, seed)
    p.drum(0, 0, r + 0.008, r + 0.005, FOOT, 0.008, RUBBLE, shade(STONE, 0.9), n=14, bevel=0.002)
    with p.walls():
        p.drum(0, 0, r, r * 0.94, 0.008, wall, PLASTER, MUD, n=14)
    if band:
        p.drum(0, 0, r * 0.968 + 0.0015, r * 0.957 + 0.0015, wall * 0.5, wall * 0.66, PLAIN, RED, n=14)
        for i in range(-3, 4):  # white zigzag diamonds on the band, toward the front
            a = math.pi / 2 + i * 0.32
            cx, cz = math.cos(a) * (r * 0.965 + 0.003), math.sin(a) * (r * 0.965 + 0.003)
            ym = wall * 0.58
            p.hull([(cx, ym - 0.005, cz), (cx, ym + 0.005, cz),
                    (cx - math.sin(a) * 0.005, ym, cz + math.cos(a) * 0.005),
                    (cx + math.sin(a) * 0.005, ym, cz - math.cos(a) * 0.005),
                    (cx + math.cos(a) * 0.002, ym, cz + math.sin(a) * 0.002)], PLAIN, WHITE)
    # doorway: cut into the wall, a glowing hearth inside, a timber frame and a step
    dw, dh = 0.015 * r / 0.06, 0.032 * wall / 0.045
    front = r * 0.985
    p.cut(-dw, dw, 0.008, dh, front - 0.03, front + 0.02, PLASTER, MUD_DARK)
    p.box(-dw, dw, 0.008, dh, front - 0.029, front - 0.026, GLOW, HEARTH)
    for sx in (-1, 1):
        p.box(sx * dw - 0.003, sx * dw + 0.003, 0.008, dh + 0.004, front - 0.004, front + 0.004, WOOD, TIMBER_DARK)
    p.box(-dw - 0.006, dw + 0.006, dh, dh + 0.007, front - 0.004, front + 0.005, WOOD, TIMBER_DARK, bevel=0.0015)
    p.box(-dw - 0.004, dw + 0.004, FOOT, 0.006, front, front + 0.014, RUBBLE, STONE, bevel=0.0015)
    if glow_windows:
        for a in (math.pi / 2 + 1.1, math.pi / 2 - 1.1):  # small lit windows either side
            cx, cz = math.cos(a) * front, math.sin(a) * front
            with p.place(cx, cz, yaw=math.pi / 2 - a):
                p.cut(-0.006, 0.006, wall * 0.42, wall * 0.42 + 0.012, -0.02, 0.02, PLASTER, MUD_DARK)
                p.box(-0.006, 0.006, wall * 0.42, wall * 0.42 + 0.012, -0.016, -0.014, GLOW, HEARTH)
                p.box(-0.008, 0.008, wall * 0.42 - 0.003, wall * 0.42, -0.002, 0.004, WOOD, TIMBER)
    y_eave = wall - 0.006
    band_y = (y_eave + rise * 0.3, y_eave + rise * 0.42, RED) if band else None
    top = thatch_cone(p, r * 1.2, y_eave, rise, band=band_y)
    finial(p, top)
    return p


def bone_portal(name, w=0.032, h=0.07):
    """The great hut's entrance: two curved tusks rising from stone footings, an ox skull with horns between their tips
    and hanging banners. It stands in front of the doorway, facing +Z."""
    p = Part(name, 7)
    for sx in (-1, 1):
        p.box(sx * w - 0.007, sx * w + 0.007, FOOT, 0.008, -0.007, 0.007, RUBBLE, STONE, bevel=0.002)
        pts = [(sx * w, 0.006, 0.0), (sx * (w + 0.006), h * 0.45, 0.004), (sx * (w - 0.002), h * 0.8, 0.006),
               (sx * (w * 0.45), h, 0.004)]
        for a, b in zip(pts, pts[1:]):
            p.beam(a, b, 0.009, PLAIN, BONE)
        for y in (h * 0.25, h * 0.55):  # red bindings
            p.drum(sx * (w + 0.003), 0.003, 0.0065, 0.0065, y, y + 0.006, PLAIN, RED, n=6)
    # ox skull: a tapered muzzle, a brow, dark eye sockets and long horns
    y = h * 0.93
    p.hull([(-0.011, y, -0.004), (0.011, y, -0.004), (-0.011, y + 0.016, -0.004), (0.011, y + 0.016, -0.004),
            (-0.006, y - 0.022, 0.01), (0.006, y - 0.022, 0.01), (-0.009, y + 0.012, 0.01), (0.009, y + 0.012, 0.01)],
           PLAIN, BONE)
    for sx in (-1, 1):
        p.box(sx * 0.0055 - 0.003, sx * 0.0055 + 0.003, y + 0.002, y + 0.008, 0.009, 0.012, PLAIN, BLACK)
        horn = [(sx * 0.009, y + 0.012, 0.0), (sx * 0.025, y + 0.016, 0.003), (sx * 0.036, y + 0.028, 0.006),
                (sx * 0.038, y + 0.04, 0.006)]
        for i, (a, b) in enumerate(zip(horn, horn[1:])):
            p.beam(a, b, 0.0075 - i * 0.0018, PLAIN, BONE_DARK if i == 2 else BONE)
    # banners on a cross pole above
    return p


def banner_pole(name, colour, emblem, h=0.12, seed=3):
    """A pole with a long cloth banner (a painted emblem on it) hanging from a crossbar, facing +Z."""
    p = Part(name, seed)
    p.box(-0.006, 0.006, FOOT, 0.005, -0.006, 0.006, RUBBLE, STONE)
    p.beam((0, 0.0, 0), (0, h, 0), 0.006, WOOD, TIMBER_DARK)
    p.beam((-0.016, h - 0.008, 0.002), (0.016, h - 0.008, 0.002), 0.005, WOOD, TIMBER)
    top, bottom = h - 0.01, h - 0.07
    p.panel([(-0.013, top, 0.006), (0.013, top, 0.006), (0.013, bottom + 0.008, 0.006), (0.0, bottom, 0.006),
             (-0.013, bottom + 0.008, 0.006)], PLAIN, colour, thick=0.0025)
    ym = (top + bottom) / 2 + 0.004
    p.panel([(0, ym + 0.011, 0.0078), (0.008, ym, 0.0078), (0, ym - 0.011, 0.0078), (-0.008, ym, 0.0078)],
            PLAIN, emblem, thick=0.0015)
    p.panel([(0, ym + 0.005, 0.0088), (0.0035, ym, 0.0088), (0, ym - 0.005, 0.0088), (-0.0035, ym, 0.0088)],
            PLAIN, colour, thick=0.0012)
    return p


def totem(name):
    """A tall carved pole: stacked painted faces with eyes, outspread striped wings and a hooked yellow beak."""
    p = Part(name, 5)
    p.box(-0.022, 0.022, FOOT, 0.008, -0.022, 0.022, RUBBLE, STONE, bevel=0.003)
    paint = [RED, TEAL, RED, BLUE]
    y = 0.008
    w = 0.015
    for i, colour in enumerate(paint):
        h = 0.04
        p.box(-w, w, y, y + h, -w, w, PLAIN, colour, bevel=0.002)
        p.box(-w - 0.002, w + 0.002, y + h - 0.006, y + h, -w - 0.002, w + 0.002, WOOD, TIMBER, bevel=0.001)
        for sx in (-1, 1):  # eyes: white with a dark pupil, set proud of the front
            p.box(sx * 0.0075 - 0.0045, sx * 0.0075 + 0.0045, y + 0.02, y + 0.029, w - 0.001, w + 0.003, PLAIN, WHITE)
            p.box(sx * 0.0075 - 0.002, sx * 0.0075 + 0.002, y + 0.022, y + 0.027, w + 0.002, w + 0.0042, PLAIN, BLACK)
        if i % 2 == 0:  # a mouth or a snout
            p.box(-0.007, 0.007, y + 0.007, y + 0.012, w - 0.001, w + 0.004, PLAIN, BLACK)
        else:
            p.hull([(-0.005, y + 0.018, w), (0.005, y + 0.018, w), (0, y + 0.006, w + 0.008), (0, y + 0.018, w + 0.004)],
                   PLAIN, YELLOW)
        y += h
    # the bird on top: head, eyes, beak, wings
    p.box(-0.017, 0.017, y, y + 0.034, -0.017, 0.017, PLAIN, RED, bevel=0.003)
    for sx in (-1, 1):
        p.box(sx * 0.008 - 0.005, sx * 0.008 + 0.005, y + 0.016, y + 0.026, 0.016, 0.02, PLAIN, WHITE)
        p.box(sx * 0.008 - 0.0022, sx * 0.008 + 0.0022, y + 0.018, y + 0.024, 0.019, 0.0215, PLAIN, BLACK)
    p.hull([(-0.008, y + 0.016, 0.016), (0.008, y + 0.016, 0.016), (-0.006, y + 0.006, 0.016), (0.006, y + 0.006, 0.016),
            (0, y + 0.004, 0.036), (0, y - 0.004, 0.03)], PLAIN, YELLOW)
    wy = y - 0.006
    for sx in (-1, 1):
        for k, colour in enumerate((RED, WHITE, BLUE)):
            x0, x1 = sx * (0.016 + k * 0.026), sx * (0.016 + (k + 1) * 0.026)
            lo, hi = wy - k * 0.006, wy + 0.03 + k * 0.012
            p.hull([(x0, lo, -0.004), (x1, lo - 0.004, -0.004), (x1, hi, -0.004), (x0, hi - 0.012, -0.004),
                    (x0, lo, 0.005), (x1, lo - 0.004, 0.005), (x1, hi, 0.005), (x0, hi - 0.012, 0.005)], PLAIN, colour)
            p.box(min(x0, x1) + 0.004, max(x0, x1) - 0.004, lo + 0.004, lo + 0.008, 0.004, 0.0065, PLAIN,
                  WHITE if colour != WHITE else RED)
    return p


def fire_pit(name):
    """A ring of stones round a log fire with tall flames: it glows."""
    p = Part(name, 9)
    for i, (x, z) in enumerate(ngon(0.034, 9, 0.2)):
        p.rock(x, 0.004, z, 0.0105, RUBBLE, STONE if i % 2 else shade(STONE, 0.85))
    p.drum(0, 0, 0.028, 0.028, FOOT / 2, 0.002, PLAIN, srgb(0x2A1E16), n=9)
    for a in (0.3, 1.5, 2.6, 3.8, 5.0):
        c, s = math.cos(a), math.sin(a)
        p.log((c * 0.03, 0.003, s * 0.03), (-c * 0.004, 0.022, -s * 0.004), 0.0045, WOOD, TIMBER_DARK)
    p.drum(0, 0, 0.018, 0.016, 0.0, 0.006, GLOW, EMBER, n=7)
    p.cone(0, 0, 0.017, 0.004, 0.055, GLOW, EMBER, n=6, apex=(0.003, 0.0))
    p.cone(0.004, 0.003, 0.011, 0.01, 0.074, GLOW, FLAME, n=5, apex=(-0.002, 0.002))
    p.cone(-0.007, -0.004, 0.008, 0.006, 0.05, GLOW, FLAME, n=5)
    return p


def treasure(name):
    """An iron-bound chest with its lid thrown back, heaped with gold that glows, and coins and gems spilled in front."""
    p = Part(name, 13)
    w, d, h = 0.032, 0.022, 0.026
    p.box(-w, w, 0.0, h, -d, d, WOOD, srgb(0x9A6A42), bevel=0.0025)
    for x in (-w * 0.6, w * 0.6):  # iron straps
        p.box(x - 0.003, x + 0.003, -0.001, h + 0.001, -d - 0.0015, d + 0.0015, PLAIN, IRON)
    p.box(-w - 0.0015, w + 0.0015, h - 0.006, h - 0.002, -d - 0.0015, d + 0.0015, PLAIN, IRON)
    p.box(-0.004, 0.004, h - 0.012, h - 0.003, d, d + 0.003, PLAIN, GOLD)  # lock plate
    # the lid, hinged at the back top edge and thrown back past upright
    a = math.radians(110)
    hinge_y, hinge_z = h, -d
    def lid(u, v):  # u across the lid (0 at the hinge, 2d at the front), v its thickness
        return (hinge_y + math.sin(a) * u + math.cos(a) * v, hinge_z + math.cos(a) * u - math.sin(a) * v)
    pts = []
    for x in (-w, w):
        for u, v in ((0, 0), (2 * d, 0), (2 * d, 0.012), (d * 1.0, 0.018), (0, 0.012)):
            y, z = lid(u, v)
            pts.append((x, y, z))
    p.hull(pts, WOOD, srgb(0x8E5E3A), bevel=0.002)
    # gold heaped in the chest and spilled in front
    p.mound(0, 0, w * 0.92, d * 0.85, h + 0.014, GLOW, GOLD, y0=h - 0.004, rough=0.05)
    p.mound(0.006, d + 0.022, 0.03, 0.018, 0.009, GLOW, GOLD, y0=-0.004, rings=2, n=9)
    p.mound(-0.03, d + 0.012, 0.012, 0.01, 0.005, GLOW, GOLD, y0=-0.003, rings=2, n=7)
    for x, z, colour in ((-0.012, 0.0, RED), (0.012, 0.004, TEAL), (0.02, d + 0.02, RED), (-0.004, d + 0.028, BLUE)):
        y = h + 0.012 if z < d else 0.008
        p.hull([(x - 0.004, y, z), (x + 0.004, y, z), (x, y, z - 0.004), (x, y, z + 0.004), (x, y + 0.006, z),
                (x, y - 0.004, z)], PLAIN, colour)
    return p


def skull_spears(name):
    """Two spears planted in the ground, each with a skull on its shaft and a red rag."""
    p = Part(name, 17)
    for x, z, lean in ((-0.018, 0.0, -0.01), (0.02, 0.008, 0.008)):
        top = 0.15
        p.beam((x, FOOT, z), (x + lean, top, z), 0.006, WOOD, TIMBER_DARK)
        p.hull([(x + lean - 0.006, top, z), (x + lean + 0.006, top, z), (x + lean, top, z - 0.003),
                (x + lean, top, z + 0.003), (x + lean * 1.05, top + 0.03, z)], PLAIN, srgb(0xB8B2A6))
        sy = top - 0.03
        sx = x + lean * 0.8
        p.hull([(sx - 0.009, sy, z - 0.008), (sx + 0.009, sy, z - 0.008), (sx - 0.009, sy, z + 0.006),
                (sx + 0.009, sy, z + 0.006), (sx - 0.01, sy + 0.012, z - 0.006), (sx + 0.01, sy + 0.012, z - 0.006),
                (sx - 0.008, sy + 0.016, z + 0.004), (sx + 0.008, sy + 0.016, z + 0.004),
                (sx - 0.005, sy - 0.006, z + 0.008), (sx + 0.005, sy - 0.006, z + 0.008)], PLAIN, BONE)
        for k in (-1, 1):
            p.box(sx + k * 0.0045 - 0.0028, sx + k * 0.0045 + 0.0028, sy + 0.004, sy + 0.009, z + 0.005, z + 0.0085,
                  PLAIN, BLACK)
        p.box(sx - 0.004, sx + 0.004, sy - 0.004, sy - 0.002, z + 0.007, z + 0.009, PLAIN, BLACK)
        p.panel([(sx, sy - 0.022, z + 0.004), (sx + 0.012, sy - 0.03, z + 0.004), (sx + 0.006, sy - 0.05, z + 0.004)],
                PLAIN, RED, thick=0.002)
    return p


def hide_rack(name):
    """Two crossed-pole frames and a rail with a stretched, painted hide."""
    p = Part(name, 19)
    for sx in (-1, 1):
        p.beam((sx * 0.05, FOOT / 2, -0.01), (sx * 0.046, 0.075, 0.0), 0.007, WOOD, TIMBER)
        p.beam((sx * 0.05, FOOT / 2, 0.01), (sx * 0.046, 0.075, 0.0), 0.007, WOOD, TIMBER)
    p.beam((-0.058, 0.07, 0.0), (0.058, 0.07, 0.0), 0.007, WOOD, TIMBER_DARK)
    p.panel([(-0.036, 0.068, 0.006), (0.036, 0.068, 0.006), (0.04, 0.03, 0.008), (0.02, 0.016, 0.008),
             (-0.024, 0.018, 0.008), (-0.04, 0.034, 0.008)], PLAIN, HIDE, thick=0.003)
    for x, y in ((-0.012, 0.046), (0.014, 0.04), (0.0, 0.028)):  # painted handprints
        p.panel([(x - 0.005, y + 0.005, 0.0105), (x + 0.005, y + 0.005, 0.0105), (x + 0.004, y - 0.006, 0.0105),
                 (x - 0.004, y - 0.006, 0.0105)], PLAIN, RED_DARK, thick=0.001)
    return p


def pots(name):
    """Painted clay pots and a basket of red berries by the door."""
    p = Part(name, 23)
    for x, z, r, h, colour in ((-0.02, 0.0, 0.014, 0.03, CLAY), (0.012, -0.008, 0.011, 0.024, CLAY_LIGHT),
                               (0.004, 0.018, 0.009, 0.018, CLAY)):
        p.drum(x, z, r * 0.6, r, 0.0, h * 0.5, PLAIN, colour, n=9)
        p.drum(x, z, r, r * 0.55, h * 0.5, h * 0.9, PLAIN, colour, n=9)
        p.drum(x, z, r * 0.6, r * 0.62, h * 0.9, h, PLAIN, shade(colour, 0.8), n=9)
        p.drum(x, z, r * 1.01, r * 0.99, h * 0.45, h * 0.55, PLAIN, WHITE, n=9)
    p.drum(0.03, 0.012, 0.011, 0.014, 0.0, 0.008, WOOD, TIMBER, n=9)
    p.mound(0.03, 0.012, 0.012, 0.012, 0.013, PLAIN, srgb(0xA0242A), y0=0.006, rings=2, n=7)
    return p


def stones(name, spots, seed=29):
    p = Part(name, seed)
    for x, z, s in spots:
        p.rock(x, 0.0, z, s, RUBBLE, srgb(0x8E8A80))
    return p


def goody_hut():
    return [
        at(round_hut("hut", r=0.1, wall=0.085, rise=0.13, seed=1), 0.0, -0.3),
        at(bone_portal("portal", w=0.036, h=0.1), 0.0, -0.06),
        at(round_hut("hut_b", r=0.066, wall=0.06, rise=0.09, seed=2), -0.5, -0.1, 0.7),
        at(round_hut("hut_c", r=0.06, wall=0.056, rise=0.085, seed=3, band=False), 0.52, -0.02, -0.8),
        at(totem("totem"), 0.36, -0.5),
        at(banner_pole("banner", RED, WHITE), -0.22, -0.02, 0.15),
        at(banner_pole("banner_b", BLUE, YELLOW, seed=4), 0.22, -0.02, -0.15),
        at(fire_pit("fire"), -0.02, 0.24),
        at(treasure("treasure"), 0.4, 0.36, -0.35),
        at(skull_spears("spears"), -0.56, 0.3, 0.3),
        at(hide_rack("rack"), -0.3, 0.5, 0.25),
        at(pots("pots"), -0.2, 0.15, 0.2),
        at(stones("nodecal_stones", [(-0.06, -0.08, 0.012), (0.08, 0.1, 0.01), (-0.02, 0.14, 0.008)]), 0.12, 0.5),
    ]


# --- ancient city ruins ---------------------------------------------------------------------------------------------

RUIN = srgb(0xE6DCC8)  # ashlar tints: weathered limestone
RUIN_SHADE = srgb(0xCFC4AE)
MOSS = srgb(0x6E8E3A)
MOSS_DARK = srgb(0x557430)
DEEP_RUIN = -0.08


def tufts(p: Part, spots, h=0.022):
    for i, (x, z) in enumerate(spots):
        p.cone(x, z, 0.012, -0.004, h * (0.7 + 0.6 * p.random.random()), PLAIN, MOSS if i % 2 else MOSS_DARK, n=4,
               phase=p.random.random())


def block_course(p: Part, x0, x1, y, h, z0, z1, ragged=0.0, tint=RUIN):
    """One course of squared stones along X, with gaps where blocks have fallen (ragged = chance a block is gone)."""
    n = max(1, round((x1 - x0) / 0.028))
    step = (x1 - x0) / n
    for k in range(n):
        if p.random.random() < ragged:
            continue
        a = x0 + k * step + 0.0008
        b = a + step - 0.0016
        jut = 0.0015 * (p.random.random() - 0.5)
        p.box(a, b, y, y + h - 0.0012, z0 + jut, z1 + jut, ASHLAR, tint if k % 2 else RUIN_SHADE)


def broken_wall(name, length=0.22, h=0.11, corner=0.0, seed=1):
    """A ruined wall along X built of courses of squared stones, its top stepped and ragged, higher at one end;
    corner > 0 adds a return wall running to -Z."""
    p = Part(name, seed)
    hl, t = length / 2, 0.012
    p.box(-hl - 0.006, hl + 0.006, DEEP_RUIN, 0.008, -t - 0.006, t + 0.006, RUBBLE, RUIN_SHADE)
    course = 0.018
    y = 0.008
    k = 0
    while y < h:
        frac = (y - 0.008) / h
        reach = hl - length * frac * 0.75 * p.random.random() ** 0.6
        block_course(p, -hl + (0.014 if k % 2 else 0.0), reach, y, course, -t, t, ragged=0.1 + 0.3 * frac)
        if corner and y < h * 0.8:
            with p.place(-hl + t, -corner / 2, yaw=math.pi / 2):
                block_course(p, -corner / 2, corner / 2 - 0.02 * frac * 3, y, course, -t, t, ragged=0.15 + 0.3 * frac)
        y += course
        k += 1
    for i in range(4):
        p.rock(-hl + p.random.random() * length, 0.0, t + 0.02 + 0.02 * p.random.random(), 0.012, ASHLAR, RUIN_SHADE,
               squash=0.7, jitter=0.12)
    tufts(p, [(-hl + 0.02, t + 0.012), (hl * 0.3, -t - 0.012), (hl - 0.01, t + 0.016)])
    return p



def column(p: Part, x, z, h, r=0.016, capital=True):
    """A fluted column: a square base, a drum shaft in sections, and a capital block."""
    p.box(x - r * 1.4, x + r * 1.4, DEEP_RUIN, 0.012, z - r * 1.4, z + r * 1.4, ASHLAR, RUIN_SHADE)
    y = 0.012
    while y < h - 0.001:
        y1 = min(h, y + 0.03)
        p.drum(x, z, r, r * 0.97, y, y1 - 0.0012, ASHLAR, RUIN, n=10)
        y = y1
    if capital:
        p.box(x - r * 1.35, x + r * 1.35, h, h + 0.012, z - r * 1.35, z + r * 1.35, ASHLAR, RUIN, bevel=0.0015)


def colonnade(name, seed=3):
    """A row of four columns on a stepped stylobate, an architrave still spanning the left three."""
    p = Part(name, seed)
    p.box(-0.09, 0.09, DEEP_RUIN, 0.008, -0.03, 0.03, ASHLAR, RUIN_SHADE, bevel=0.002)
    p.box(-0.082, 0.082, 0.008, 0.016, -0.024, 0.024, ASHLAR, RUIN, bevel=0.0015)
    xs, h = (-0.06, -0.02, 0.02, 0.06), 0.13
    for i, x in enumerate(xs):
        column(p, x, 0.0, h if i < 3 else 0.07, capital=i < 3)
    p.box(-0.08, 0.04, h + 0.012, h + 0.03, -0.02, 0.02, ASHLAR, RUIN, bevel=0.002)
    p.box(-0.08, 0.035, h + 0.03, h + 0.036, -0.022, 0.022, ASHLAR, RUIN_SHADE)
    return p


def ruined_arch(name, seed=5):
    """A gateway: two piers of squared stone and a round arch of voussoirs, broken off just past the crown."""
    p = Part(name, seed)
    span, pier, h, t = 0.05, 0.026, 0.09, 0.02
    for sx in (-1, 1):
        cx = sx * (span + pier / 2)
        p.box(cx - pier / 2 - 0.004, cx + pier / 2 + 0.004, DEEP_RUIN, 0.01, -t - 0.004, t + 0.004, ASHLAR, RUIN_SHADE)
        y = 0.01
        while y < h:
            p.box(cx - pier / 2, cx + pier / 2, y, y + 0.0168, -t, t, ASHLAR, RUIN if int(y * 100) % 2 else RUIN_SHADE)
            y += 0.018
    n = 9
    for k in range(n):
        if k >= 7:
            break  # fallen
        a0, a1 = math.pi - k * math.pi / n, math.pi - (k + 1) * math.pi / n
        ri, ro = span, span + 0.022
        pts = []
        for a in (a0 + 0.01, a1 - 0.01):
            for r in (ri, ro):
                for z in (-t, t):
                    pts.append((math.cos(a) * r, h + math.sin(a) * r, z))
        p.hull(pts, ASHLAR, RUIN if k % 2 else RUIN_SHADE)
    p.box(span - 0.01, span + 0.034, h + 0.004, h + 0.022, -t, t, ASHLAR, RUIN_SHADE)
    tufts(p, [(-0.07, t + 0.01), (0.07, -t - 0.01)])
    return p


def tower_stump(name, r=0.05, h=0.12, seed=7):
    """A round tower broken off with a ragged rim, higher at the back, a dark doorway and a window cut into it."""
    p = Part(name, seed)
    p.drum(0, 0, r + 0.008, r + 0.006, DEEP_RUIN, 0.012, RUBBLE, RUIN_SHADE, n=14)
    with p.walls():
        p.drum(0, 0, r, r * 0.96, 0.012, h * 0.55, ASHLAR, RUIN, n=14)
        n = 14
        for k in range(n):  # the ragged upper courses: blocks of the rim, higher round the back
            a0, a1 = k * math.tau / n, (k + 0.94) * math.tau / n
            back = 0.5 - 0.5 * math.sin((a0 + a1) / 2)
            top = h * 0.55 + h * 0.45 * back * (0.6 + 0.4 * p.random.random())
            if top < h * 0.6:
                continue
            pts = [(math.cos(a) * rr, y, math.sin(a) * rr) for a in (a0, a1) for rr in (r * 0.7, r * 0.96)
                   for y in (h * 0.55 - 0.001, top)]
            p.hull(pts, ASHLAR, RUIN if k % 2 else RUIN_SHADE)
    p.cut_hull([(math.cos(i * math.tau / 12) * r * 0.7, y, math.sin(i * math.tau / 12) * r * 0.7) for i in range(12)
                for y in (0.03, h * 1.2)], ASHLAR, RUIN_SHADE)
    p.cut(-0.013, 0.013, 0.012, 0.05, r * 0.6, r + 0.02, PLAIN, srgb(0x2A241E))
    with p.place(yaw=0.9):
        p.cut(-0.006, 0.006, 0.065, 0.085, r * 0.6, r + 0.02, PLAIN, srgb(0x2A241E))
    tufts(p, [(r * 0.9, 0.02), (-r * 0.7, r * 0.8)])
    return p


def fallen_column(name, seed=9):
    """Drums of a toppled column lying along X, slightly out of line, with its capital nearby."""
    p = Part(name, seed)
    for k in range(3):
        x = -0.05 + k * 0.034
        z = 0.004 * (p.random.random() - 0.5)
        p.log((x, 0.015, z), (x + 0.031, 0.015, z + 0.003), 0.016, ASHLAR, RUIN if k % 2 else RUIN_SHADE, n=10)
    p.box(0.06, 0.09, DEEP_RUIN / 4, 0.022, -0.016, 0.016, ASHLAR, RUIN, bevel=0.002)
    return p


def paving(name, seed=11):
    """Cracked flagstones of an old street with grass between them. Tilts with the ground."""
    p = Part(name, seed)
    for i in range(5):
        for k in range(4):
            if p.random.random() < 0.2:
                continue
            x, z = -0.1 + i * 0.042, -0.07 + k * 0.042
            lift = 0.004 * p.random.random()
            p.box(x - 0.019, x + 0.019, FOOT / 3, 0.004 + lift, z - 0.019, z + 0.019, ASHLAR,
                  RUIN if (i + k) % 2 else RUIN_SHADE)
    tufts(p, [(-0.08, 0.05), (0.06, -0.06), (0.1, 0.05)], h=0.016)
    return p


def rubble_heap(name, r=0.06, tint=RUIN, seed=13):
    p = Part(name, seed)
    p.mound(0, 0, r, r * 0.8, 0.025, RUBBLE, shade(tint, 0.9), rings=2, n=8, y0=FOOT / 2)
    for i in range(7):
        a = i * math.tau / 7
        rr = r * (0.3 + 0.6 * p.random.random())
        with p.place(math.cos(a) * rr, math.sin(a) * rr, yaw=p.random.random() * 3):
            s = 0.008 + 0.006 * p.random.random()
            p.box(-s * 1.4, s * 1.4, 0.0, s * 1.6, -s, s, ASHLAR, tint if i % 2 else RUIN_SHADE)
    return p


def city_ruins():
    return [
        at(ruined_arch("arch"), -0.08, -0.5),
        at(tower_stump("tower"), 0.54, -0.1),
        at(broken_wall("wall", length=0.24, h=0.11, corner=0.14), -0.42, 0.06),
        at(broken_wall("wall_b", length=0.16, h=0.08, seed=2), 0.44, 0.38, -0.9),
        at(colonnade("columns"), 0.3, -0.46, -0.4),
        at(fallen_column("fallen"), -0.02, 0.58, 0.15),
        at(rubble_heap("rubble"), -0.52, -0.36),
        at(rubble_heap("rubble_b", r=0.05, seed=14), 0.12, 0.16),
        at(paving("ground_paving"), -0.06, -0.12, 0.2),
    ]


# --- arcology ruins -------------------------------------------------------------------------------------------------

SLAB = srgb(0xE8ECEE)
SLAB_GREY = srgb(0xB8BEC4)
SLAB_DARK = srgb(0x70787E)
GIRDER = srgb(0x8A4A2E)
STRIP = srgb(0x6ADFF0)
DIM_GLASS = srgb(0x22303A)


def shard_tower(name, w, d, h, cut, tilt=0.0, seed=1):
    """A shattered composite tower: a chamfered slab broken off at a slant (its top falls from h to h - cut across X),
    with dark window bands, a glowing light strip up one face and steel ribs showing at the break."""
    p = Part(name, seed)
    c = min(w, d) * 0.3
    outline = [(-w + c, -d), (w - c, -d), (w, -d + c), (w, d - c), (w - c, d), (-w + c, d), (-w, d - c), (-w, -d + c)]
    lift = lambda x, z: -cut * (x + w) / (2 * w) - 0.012 * math.sin(x * 140 + z * 70)
    p.prism([(x, z) for x, z in outline], DEEP_RUIN, h, PLAIN, SLAB, lift=lift)
    for k in range(int(h / 0.05)):  # window bands on the front, stopping under the break
        y = 0.04 + k * 0.05
        x1 = min(w * 0.8, w - (y - (h - cut)) / cut * 2 * w if y > h - cut else w * 0.8)
        if x1 < -w * 0.6:
            break
        p.box(-w * 0.8, x1, y, y + 0.016, d - 0.001, d + 0.002, PLAIN, DIM_GLASS)
    p.box(-w * 0.95, -w * 0.85, 0.01, h - cut * 0.1 - 0.02, d - 0.001, d + 0.0035, GLOW, STRIP)
    for x in (-w * 0.5, 0.0, w * 0.5):  # ribs at the break
        top = h + lift(x, 0)
        p.beam((x, top - 0.02, 0.0), (x + 0.01, top + 0.03, 0.006), 0.005, PLAIN, GIRDER)
    return p


def girders(name, seed=17):
    """Steel girders twisted out of a heap of composite debris."""
    p = Part(name, seed)
    p.mound(0, 0, 0.07, 0.055, 0.03, PLAIN, SLAB_GREY, rings=2, n=8, y0=FOOT / 2)
    for (a, b) in (((-0.04, 0.0, -0.01), (0.03, 0.12, 0.01)), ((0.03, 0.0, 0.02), (-0.02, 0.09, -0.03)),
                   ((0.0, 0.01, -0.03), (0.07, 0.06, 0.0)), ((-0.05, 0.01, 0.02), (-0.06, 0.08, 0.05))):
        p.beam(a, b, 0.008, PLAIN, GIRDER, t2=0.004)
    for i in range(5):
        a = i * 1.3
        with p.place(math.cos(a) * 0.05, math.sin(a) * 0.04, yaw=a):
            p.box(-0.014, 0.014, 0.0, 0.01, -0.01, 0.01, PLAIN, SLAB if i % 2 else SLAB_GREY)
    return p


def fallen_panel(name, seed=19):
    """A broken curved wall panel lying tilted on the ground, its dim light strip still glowing."""
    p = Part(name, seed)
    pts = []
    for k in range(5):
        a = k * 0.25
        x = -0.07 + k * 0.035
        y = 0.01 + 0.05 * math.sin(a * 2)
        for z in (-0.03, 0.03):
            pts.append((x, y, z))
            pts.append((x, y - 0.012, z))
    p.hull(pts, PLAIN, SLAB)
    p.box(-0.06, 0.05, 0.02, 0.026, 0.03, 0.0335, GLOW, shade(STRIP, 0.7))
    return p


def city_ruins_arcology():
    return [
        at(shard_tower("tower", 0.08, 0.06, 0.32, 0.12, tilt=0.06), -0.18, -0.48, 0.1),
        at(shard_tower("tower_b", 0.07, 0.055, 0.22, 0.1, seed=2), 0.44, -0.28, -0.4),
        at(shard_tower("tower_c", 0.065, 0.05, 0.15, 0.07, seed=3), -0.52, 0.06, 0.6),
        at(girders("girders"), 0.46, 0.3, -0.3),
        at(fallen_panel("slab"), -0.26, 0.46, 0.3),
        at(rubble_heap("rubble", tint=SLAB_GREY, seed=21), 0.12, 0.58),
        at(rubble_heap("rubble_b", r=0.05, tint=SLAB, seed=22), -0.5, -0.3),
        at(rubble_heap("rubble_c", r=0.045, tint=SLAB_GREY, seed=23), 0.06, -0.02),
    ]


# --- the dig site ---------------------------------------------------------------------------------------------------

SAND = srgb(0xD8B47A)
SAND_DARK = srgb(0xB08C58)
CANVAS = srgb(0xEDE2C4)
STRING = srgb(0xF4F0E4)
BONE_FOSSIL = srgb(0xEADFC2)


def excavation(name, w, d, find, seed=29):
    """A sandy pit dug in steps, raised spoil lips round it, posts with a string grid over it and a find exposed in its
    floor. Tilts with the ground."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    with p.walls():
        p.box(-hw - 0.02, hw + 0.02, FOOT, 0.03, -hd - 0.02, hd + 0.02, PLAIN, SAND)
    # The floor stays a hair above the ground: the terrain hides anything below it.
    p.cut(-hw, hw, 0.004, 0.05, -hd, hd, PLAIN, SAND_DARK)
    p.cut(-hw - 0.012, hw + 0.012, 0.017, 0.05, -hd - 0.012, hd + 0.012, PLAIN, SAND)
    for sz in (-1, 1):
        p.hull([(x, y, sz * z) for x in (-hw - 0.02, hw + 0.02) for (y, z) in ((0.03, hd + 0.02), (0.0, hd + 0.05),
                                                                               (0.042, hd + 0.028))], PLAIN, SAND_DARK)
    posts = [(x, z) for x in (-hw - 0.006, 0.0, hw + 0.006) for z in (-hd - 0.006, hd + 0.006)]
    for x, z in posts:
        p.box(x - 0.002, x + 0.002, 0.0, 0.052, z - 0.002, z + 0.002, WOOD, TIMBER)
    for z in (-hd - 0.006, hd + 0.006):
        p.box(-hw - 0.006, hw + 0.006, 0.047, 0.0485, z - 0.0007, z + 0.0007, PLAIN, STRING)
    for x in (-hw - 0.006, 0.0, hw + 0.006):
        p.box(x - 0.0007, x + 0.0007, 0.047, 0.0485, -hd - 0.006, hd + 0.006, PLAIN, STRING)
    find(p)
    return p


def column_find(p: Part):
    with p.place(0.0, 0.0, y=0.004):
        column(p, -0.02, 0.0, 0.05, r=0.014)
    p.log((0.01, 0.016, 0.0), (0.04, 0.016, 0.006), 0.012, ASHLAR, RUIN, n=10)


def fossil_find(p: Part):
    """The skeleton of a big beast: a curving spine, arched ribs and a long skull, laid in the pit floor."""
    spine = [(-0.07 + k * 0.018, 0.012 + 0.004 * math.sin(k * 0.8), 0.006 * math.sin(k * 0.6)) for k in range(9)]
    for a, b in zip(spine, spine[1:]):
        p.beam(a, b, 0.006, PLAIN, BONE_FOSSIL)
    for k in range(1, 6):
        x, y, z = spine[k]
        for sz in (-1, 1):
            p.beam((x, y, z), (x - 0.006, y + 0.012, z + sz * 0.018), 0.003, PLAIN, BONE_FOSSIL)
            p.beam((x - 0.006, y + 0.012, z + sz * 0.018), (x - 0.01, y - 0.002, z + sz * 0.028), 0.003, PLAIN,
                   BONE_FOSSIL)
    x, y, z = spine[-1]
    p.hull([(x, y - 0.004, z - 0.008), (x, y - 0.004, z + 0.008), (x, y + 0.01, z), (x + 0.035, y - 0.004, z - 0.004),
            (x + 0.035, y - 0.004, z + 0.004), (x + 0.03, y + 0.004, z)], PLAIN, BONE_FOSSIL)
    p.box(x + 0.012, x + 0.018, y + 0.002, y + 0.007, z - 0.005, z + 0.005, PLAIN, BLACK)


def tent(name, colour=CANVAS, seed=31):
    """A ridge tent with its front flap tied open on a dark inside, guy ropes and pegs."""
    p = Part(name, seed)
    w, d, h = 0.05, 0.07, 0.06
    with p.walls():
        p.hull([(x, 0.0, z) for x in (-w, w) for z in (-d, d)] + [(0.0, h, z) for z in (-d, d)], PLAIN, colour)
    p.cut_hull([(x * 0.6, 0.0, d + 0.02) for x in (-w, w)] + [(0.0, h * 0.6, d + 0.02)] +
               [(x * 0.5, 0.0, d - 0.05) for x in (-w, w)] + [(0.0, h * 0.5, d - 0.05)], PLAIN, srgb(0x3A3024))
    p.beam((0.0, 0.0, d + 0.002), (0.0, h + 0.012, d + 0.002), 0.004, WOOD, TIMBER)
    p.panel([(-0.002, h * 0.9, d + 0.004), (-w * 0.55, 0.004, d + 0.004), (-w * 0.25, 0.004, d + 0.008)], PLAIN,
            shade(colour, 0.85), thick=0.002)
    for sx in (-1, 1):
        p.beam((sx * w * 0.5, h * 0.5, d * 0.5), (sx * (w + 0.03), 0.0, d * 0.6), 0.0012, PLAIN, STRING)
    return p


def finds_table(name, seed=37):
    """A trestle table with pots and a sieve, crates stacked by it and a wheelbarrow."""
    p = Part(name, seed)
    for sx in (-1, 1):
        p.beam((sx * 0.04, 0.0, -0.012), (sx * 0.04, 0.028, 0.0), 0.004, WOOD, TIMBER)
        p.beam((sx * 0.04, 0.0, 0.012), (sx * 0.04, 0.028, 0.0), 0.004, WOOD, TIMBER)
    p.box(-0.048, 0.048, 0.028, 0.032, -0.016, 0.016, WOOD, TIMBER)
    for x, colour in ((-0.025, srgb(0xB06A40)), (0.0, srgb(0x9A5A3A))):
        p.drum(x, 0.0, 0.006, 0.009, 0.032, 0.046, PLAIN, colour, n=8)
    p.drum(0.03, 0.0, 0.013, 0.013, 0.032, 0.038, WOOD, TIMBER, n=10)
    p.drum(0.03, 0.0, 0.011, 0.011, 0.0365, 0.0385, PLAIN, srgb(0x3A3A3A), n=10)
    for x, z, y in ((0.07, 0.0, 0.0), (0.07, 0.03, 0.0), (0.072, 0.014, 0.026)):
        p.box(x - 0.013, x + 0.013, y if y else FOOT / 2, y + 0.026, z - 0.013, z + 0.013, WOOD, srgb(0xA0805A),
              bevel=0.0012)
    with p.place(-0.08, 0.02, yaw=0.5):  # wheelbarrow
        p.hull([(x, 0.012, z) for x in (-0.012, 0.012) for z in (-0.016, 0.012)] +
               [(x, 0.03, z) for x in (-0.018, 0.018) for z in (-0.024, 0.02)], WOOD, srgb(0x8A6A4A))
        p.hull([(sx * 0.003, 0.01 + math.sin(a) * 0.01, 0.026 + math.cos(a) * 0.01) for sx in (-1, 1)
                for a in [i * math.tau / 8 for i in range(8)]], PLAIN, IRON)
        for sx in (-1, 1):
            p.beam((sx * 0.012, 0.02, -0.02), (sx * 0.016, 0.022, -0.05), 0.003, WOOD, TIMBER)
    return p


def sand_spoil(name, seed=41):
    p = Part(name, seed)
    p.mound(0, 0, 0.07, 0.06, 0.055, PLAIN, SAND, rings=3, n=10, rough=0.1)
    return p


def exploretemple():
    return [
        at(excavation("ground_dig", 0.17, 0.11, column_find), -0.26, -0.28, 0.15),
        at(excavation("ground_dig_b", 0.21, 0.11, fossil_find, seed=30), 0.3, 0.36, -0.2),
        at(tent("tent"), 0.42, -0.4, 0.4),
        at(tent("tent_b", colour=srgb(0xD8C9A0), seed=32), -0.5, 0.32, -0.9),
        at(finds_table("table"), -0.16, 0.52, 0.1),
        at(sand_spoil("spoil"), 0.58, 0.02),
        at(sand_spoil("spoil_b", seed=42), -0.04, -0.6),
    ]


# --- Machu Picchu ---------------------------------------------------------------------------------------------------

GRANITE = srgb(0xE4DCCC)  # ashlar tints: fitted granite
GRANITE_DARK = srgb(0xB4AC9C)
GREEN = srgb(0x6E9A40)
GREEN_DARK = srgb(0x5A8236)
DEEP_PEAK = -0.15


def terrace(name, length=0.13, depth=0.026, rise=0.03, seed=43):
    """One farming terrace: a battered dry-stone retaining wall with a grassy top, its face toward +Z. The wall drops
    deep so the step stays seated on a steep peak, where it shows as a tall retaining wall."""
    p = Part(name, seed)
    hl = length / 2
    outline = [(-hl, -depth), (hl, -depth), (hl, depth * 0.3), (hl - 0.012, depth), (-hl + 0.012, depth),
               (-hl, depth * 0.3)]
    p.prism(outline, DEEP_PEAK, rise, ASHLAR, GRANITE, shrink=0.97, bevel=0.002)
    p.prism([(x * 0.97, z * 0.9 - 0.001) for x, z in outline], rise, rise + 0.004, PLAIN, GREEN)
    for i in range(3):
        x = -hl * 0.6 + i * hl * 0.6
        p.mound(x, -depth * 0.3, 0.008, 0.006, rise + 0.012, PLAIN, GREEN_DARK, rings=2, n=5, y0=rise)
    return p


def inca_house(name, w=0.09, d=0.06, wall=0.055, rise=0.065, seed=47):
    """A granite house with walls leaning in, a trapezoid doorway and windows cut into them, and a steep thatch roof
    with gable ends of stone."""
    p = Part(name, seed)
    hw, hd = w / 2, d / 2
    lean = 0.006
    with p.walls():
        p.box(-hw, hw, DEEP_PEAK, wall, -hd, hd, ASHLAR, GRANITE, taper=lean, bevel=0.0015)
        p.hull([(x, y, z) for x in (-hw + lean, hw - lean) for (y, z) in ((wall - 0.001, -hd + lean), (wall - 0.001, hd - lean),
                                                                            (wall + rise * 0.85, 0.0))], ASHLAR, GRANITE)
    p.cut_hull([(-0.013, 0.0, hd - 0.012), (0.013, 0.0, hd - 0.012), (-0.009, 0.04, hd - 0.012), (0.009, 0.04, hd - 0.012),
                (-0.013, 0.0, hd + 0.02), (0.013, 0.0, hd + 0.02), (-0.009, 0.04, hd + 0.02), (0.009, 0.04, hd + 0.02)],
               PLAIN, srgb(0x2A241E))
    with p.place(yaw=math.pi / 2):
        p.cut_hull([(x, y, hw - 0.012 + dz) for (x, y) in ((-0.007, 0.022), (0.007, 0.022), (-0.005, 0.038),
                                                           (0.005, 0.038)) for dz in (0.0, 0.03)], PLAIN, srgb(0x2A241E))
    for sz in (-1, 1):
        edge = [(sz * (hd + 0.012), wall - 0.01), (0.0, wall + rise)]
        p.hull([(x, y - k, z) for x in (-hw - 0.004, hw + 0.004) for (z, y) in edge for k in (0.0, 0.012)], THATCH,
               STRAW, bevel=0.002)
    p.beam((-hw - 0.006, wall + rise + 0.003, 0.0), (hw + 0.006, wall + rise + 0.003, 0.0), 0.01, THATCH, STRAW_DARK)
    return p


def plaza(name, r=0.08, seed=53):
    """The levelled central green on a granite platform with steps up the front. Level (not tilted), so it stays flat
    on a peak."""
    p = Part(name, seed)
    p.prism(ngon(r, 8, math.pi / 8), DEEP_PEAK, 0.02, ASHLAR, GRANITE, bevel=0.002)
    p.prism(ngon(r - 0.008, 8, math.pi / 8), 0.02, 0.024, PLAIN, GREEN)
    for k in range(3):
        z = r * 0.92 + k * 0.01
        p.box(-0.025, 0.025, DEEP_PEAK, 0.02 - k * 0.007, z - 0.006, z + 0.006, ASHLAR, GRANITE_DARK)
    with p.place(y=0.024):
        sun_stone(p)
    return p


def sun_stone(p: Part):
    """The carved sun stone: a disc with a rayed rim on a stepped plinth."""
    p.box(-0.034, 0.034, DEEP_PEAK, 0.012, -0.034, 0.034, ASHLAR, GRANITE_DARK, bevel=0.002)
    p.box(-0.024, 0.024, 0.012, 0.024, -0.024, 0.024, ASHLAR, GRANITE, bevel=0.0015)
    cy, r = 0.06, 0.03
    disc = [(math.cos(a) * r, cy + math.sin(a) * r) for a in [i * math.tau / 16 for i in range(16)]]
    p.hull([(x, y, z) for x, y in disc for z in (-0.007, 0.007)], ASHLAR, GRANITE)
    p.hull([(x * 0.55, cy + (y - cy) * 0.55, z) for x, y in disc for z in (0.006, 0.01)], ASHLAR, srgb(0xE8D8A8))
    for k in range(8):
        a = k * math.tau / 8
        p.hull([(math.cos(a) * r * 0.6, cy + math.sin(a) * r * 0.6, 0.008), (math.cos(a) * r * 1.0, cy + math.sin(a) * r, 0.008),
                (math.cos(a + 0.2) * r * 0.62, cy + math.sin(a + 0.2) * r * 0.62, 0.008),
                (math.cos(a) * r * 0.6, cy + math.sin(a) * r * 0.6, 0.004), (math.cos(a) * r * 1.0, cy + math.sin(a) * r, 0.004),
                (math.cos(a + 0.2) * r * 0.62, cy + math.sin(a + 0.2) * r * 0.62, 0.004)], ASHLAR, srgb(0xE8D8A8))


def machu_picchu():
    parts = []
    rings = [(0.64, 0.02, 0.24, (-1.5, -0.5, 0.5, 1.5, 2.6)), (0.44, 0.04, 0.2, (-0.55, 0.55))]
    for k, (r, rise, length, angles) in enumerate(rings):
        for i, theta in enumerate(angles):
            parts.append(at(terrace(f"terrace_{k}{i}", length=length, rise=rise, seed=43 + k * 7 + i),
                            r * math.sin(theta), r * math.cos(theta), theta))
    return parts + [
        at(inca_house("house", w=0.1), -0.26, -0.26, 0.5),
        at(inca_house("house_b", w=0.08, d=0.055, wall=0.05, seed=48), 0.28, -0.22, -0.5),
        at(inca_house("house_c", w=0.08, d=0.055, wall=0.05, rise=0.06, seed=49), -0.04, -0.5, 0.0),
        at(plaza("plaza"), 0.0, 0.08),
    ]


MODELS = {
    "goody_hut": goody_hut,
    "city_ruins": city_ruins,
    "city_ruins_arcology": city_ruins_arcology,
    "improvement_improvement_exploretemple": exploretemple,
    "machu_picchu": machu_picchu,
}
