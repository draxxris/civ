"""Tribal village (goody hut, tribal_village.py), city ruins (city_ruins.py), the dig site (dig_site.py) and Machu Picchu.

Reference: tools/art/sources/improvements/landmarks/reference.png (the Inca citadel).
"""
from __future__ import annotations

import math

from . import city_ruins, dig_site
from . import kit_town as KIT
from .kit_town import ASHLAR, PLAIN, THATCH, Part, at, ngon, srgb
from .tribal_village import tribal_village

STRAW = srgb(0xF2E2C0)  # tint on the thatch texture
STRAW_DARK = srgb(0xC9B08A)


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
    "city_ruins": (city_ruins.city_ruins, "tile", {"lean": 0}),
    "city_ruins_arcology": (city_ruins.city_ruins_arcology, "tile", {"lean": 0}),
    "improvement_improvement_exploretemple": (dig_site.dig_site, "tile", dig_site.EXTRAS),
    "machu_picchu": machu_picchu,
}
