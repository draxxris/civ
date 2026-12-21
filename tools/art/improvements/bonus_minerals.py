"""Mineral resources of the procedural kit: oil seeps, the thermal vent and methane. The ores, stone, salt and
crystals are built in tools/art/resources instead (mise run art:resources).

Conventions for resource models are in bonus_kit.py. The vent may lie on hills, so its chimney has a deep foot (it is
seated on the ground under its own origin and must not show a gap on a steep flank). Oil may also lie in the ocean: its slick is one flat ground part, so it drapes on a
slope ashore and floats flat at sea level. Methane lies only in the ocean.
"""
import random

from .bonus_kit import blobby, puffs, ripples
from .bonus_farm import OIL, OIL_SHEEN, blob
from .kit import *  # noqa: F401,F403
from .kit import Part, at
from .sea_shapes import solid

DEEP = -0.12  # a chimney's foot: deep enough for a hill's flank

VENT_ROCK = srgb(0x5A504A)
VENT_ROCK_DARK = srgb(0x443C38)
SULPHUR = srgb(0xE0C840)
SULPHUR_ORANGE = srgb(0xD08A3A)
STEAM = srgb(0xEEF0F0)
HYDRATE = srgb(0xE6F0F4)
HYDRATE_SHADE = srgb(0xC4D8E0)
BUBBLE = srgb(0xB8DCE6)


def vent_crust(name, rng):
    """Mineral crust round the vent: orange and sulphur-yellow rings on dark rock; tilts with the slope."""
    p = Part(name)
    blob(p, 0.1, 0.085, VENT_ROCK_DARK, rng, y=0.002, n=11)
    blob(p, 0.075, 0.062, SULPHUR_ORANGE, rng, y=0.003, n=10)
    blob(p, 0.05, 0.042, SULPHUR, rng, y=0.004, n=9)
    return p


def vent_cone(name, rng, r=0.04, h=0.05):
    """A squat mineral chimney with a steaming mouth."""
    p = Part(name)
    lumpy_mound(p, r, r * 0.9, h, [VENT_ROCK, VENT_ROCK_DARK, SULPHUR_ORANGE], rng, y0=DEEP, rings=3, n=8)
    cylinder(p, r * 0.32, h - 0.01, h + 0.002, SULPHUR, n=7, top=DARK)
    puffs(p, [(0.0, h + 0.014, 0.0, 0.012), (0.004, h + 0.034, 0.003, 0.016), (-0.003, h + 0.058, -0.002, 0.019),
              (0.006, h + 0.084, 0.002, 0.017)], STEAM, rng)
    return p


def thermal_vent():
    rng = random.Random(314)
    small = Part("vent_b")
    small.tris = vent_cone("tmp", rng, r=0.022, h=0.026).tris
    return [
        at(vent_crust("ground_crust", rng), 0.0, 0.0),
        at(vent_cone("vent", rng), -0.03, -0.03),
        at(small, 0.07, 0.04),
    ]


def slick(name, rng):
    """A black, glossy oil seep with a rainbow sheen and bubbles. On land it drapes on the slope; at sea it floats."""
    p = Part(name)
    blob(p, 0.09, 0.07, OIL, rng, y=0.003, n=12)
    blob(p, 0.055, 0.04, OIL_SHEEN, rng, at=(0.012, 0, -0.006), y=0.004, n=9)
    for k, colour in enumerate((srgb(0x5A3E6E), srgb(0x2E5A6A), srgb(0x6E6A2E))):
        blob(p, 0.018, 0.012, colour, rng, at=(-0.03 + 0.03 * k, 0, 0.02 - 0.012 * k), y=0.005, n=7)
    for k in range(4):
        x, z = -0.04 + 0.08 * rng.random(), -0.03 + 0.06 * rng.random()
        blobby(p, x, 0.006, z, 0.006, 0.005, 0.006, OIL_SHEEN, n=5, rings=2, phase=rng.random())
    return p


def oil():
    rng = random.Random(315)
    return [at(slick("ground_slick", rng), 0.0, 0.0)]


def hydrate_floe(name, rng, r=0.04):
    """A flat, pale chunk of methane ice floating at the surface."""
    p = Part(name)
    pts = []
    for k in range(7):
        a = k * math.tau / 7 + rng.random() * 0.4
        rr = r * (0.75 + 0.35 * rng.random())
        for y in (-0.012, 0.01 + 0.004 * rng.random()):
            pts.append((math.cos(a) * rr, y, math.sin(a) * rr * 0.8))
    solid(p, pts, HYDRATE_SHADE, HYDRATE)
    return p


def bubbles(name, rng):
    """Methane welling up: a dome of bubbles breaking the surface and a few rising above it."""
    p = Part(name)
    for k in range(12):
        a = rng.random() * math.tau
        rr = 0.03 * rng.random()
        r = 0.005 + 0.007 * rng.random()
        blobby(p, math.cos(a) * rr, -0.002 + 0.006 * rng.random(), math.sin(a) * rr, r, r * 0.8, r, BUBBLE, n=5,
               rings=2, phase=rng.random())
    for k in range(5):
        r = 0.004 + 0.003 * rng.random()
        blobby(p, 0.01 * (rng.random() - 0.5), 0.02 + 0.016 * k, 0.01 * (rng.random() - 0.5), r, r, r, HYDRATE,
               n=5, rings=2)
    return p


def methane():
    rng = random.Random(316)
    return [
        at(ripples("ground_ripples", [(0.0, 0.0, 0.05), (0.0, 0.0, 0.08), (0.0, 0.0, 0.11)], rng), -0.02, -0.02),
        at(bubbles("bubbles", rng), -0.02, -0.02),
        at(hydrate_floe("floe", rng), 0.1, 0.06),
        at(hydrate_floe("floe_b", rng, r=0.026), -0.1, 0.08),
    ]


MODELS = {
    "thermal_vent": thermal_vent,
    "oil": oil,
    "methane": methane,
}
