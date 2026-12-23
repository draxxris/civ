"""Tribal village (goody hut, tribal_village.py), city ruins, the dig site (dig_site.py) and Machu Picchu.

Reference: tools/art/sources/improvements/landmarks/reference.png (ruins, arcology ruins, the Inca citadel).
"""
from __future__ import annotations

import math

from . import dig_site
from . import kit_town as KIT
from .kit_town import (ASHLAR, FOOT, GLOW, PLAIN, RUBBLE, SLATE, THATCH, WOOD, Part, at, grey, ngon, shade,
                  srgb)
from .tribal_village import tribal_village

STRAW = srgb(0xF2E2C0)  # tint on the thatch texture
STRAW_DARK = srgb(0xC9B08A)
TIMBER = srgb(0x8A6A4E)
BLACK = srgb(0x1C140E)
IRON = srgb(0x4A4A4C)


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
    "goody_hut": (tribal_village, "tile", {"lean": 0.0}),
    "city_ruins": city_ruins,
    "city_ruins_arcology": city_ruins_arcology,
    "improvement_improvement_exploretemple": (dig_site.dig_site, "tile", dig_site.EXTRAS),
    "machu_picchu": machu_picchu,
}
