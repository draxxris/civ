"""The ancient temple and fossils of the procedural resource kit. The plants and crops are grown in tools/art/resources
instead (mise run art:resources).

Conventions for resource models are in bonus_kit.py.
"""
import random

from .bonus_farm import ball, blob
from .kit import *  # noqa: F401,F403
from .kit import FOOT, Part, at
from .sea_shapes import solid

MOSS = srgb(0x5E7A3A)
MOSS_DARK = srgb(0x4A6230)
TEMPLE = srgb(0xA49A84)
TEMPLE_LIGHT = srgb(0xBEB49C)
TEMPLE_DARK = srgb(0x847A66)
BONE = srgb(0xE8DEC4)
BONE_SHADE = srgb(0xCFC3A4)
DIG = srgb(0xB89A6E)
DIG_DARK = srgb(0x9A7E56)


# --- ruins and digs -------------------------------------------------------------------------------------------

def ziggurat(name, rng):
    """A stepped, overgrown stone shrine: three tiers, a small sanctuary on top and moss on the ledges."""
    p = Part(name)
    for k, (r, y0, y1) in enumerate(((0.07, FOOT, 0.022), (0.052, 0.022, 0.044), (0.036, 0.044, 0.066))):
        box(p, -r, y0, -r, r, y1, r, TEMPLE if k % 2 else TEMPLE_DARK, top=MOSS if k < 2 else TEMPLE_LIGHT)
    box(p, -0.022, 0.066, -0.022, 0.022, 0.094, 0.022, TEMPLE_LIGHT)
    box(p, -0.009, 0.066, 0.02, 0.009, 0.086, 0.024, DARK)
    prism_roof(p, 0.044, 0.044, 0.094, 0.02, 0.006, TEMPLE_DARK, TEMPLE_LIGHT)
    for k in range(5):  # stair down the front
        y = FOOT + k * 0.016
        z = 0.07 + 0.012 - k * 0.006
        box(p, -0.014, y, z - 0.016, 0.014, y + 0.016, z, TEMPLE_LIGHT)
    for sx, sz in ((-1, -1), (1, -1), (-1, 1)):  # moss tufts and creepers
        ball(p, sx * 0.06, 0.018, sz * 0.06, 0.014, 0.02, [MOSS, MOSS_DARK], n=5, phase=rng.random())
    return p


def broken_column(name, h):
    p = Part(name)
    box(p, -0.012, FOOT, -0.012, 0.012, 0.006, 0.012, TEMPLE_DARK)
    cylinder(p, 0.0085, 0.006, h, TEMPLE_LIGHT, n=7, top=TEMPLE)
    return p


def ancienttemple():
    rng = random.Random(121)
    lying = Part("column_fallen")
    log(lying, -0.03, 0.03, 0.008, 0.0, 0.0085, end=TEMPLE, bark=TEMPLE_LIGHT, n=7)
    return [
        at(ziggurat("temple", rng), -0.03, -0.04),
        at(broken_column("column_a", 0.06), 0.13, 0.04),
        at(broken_column("column_b", 0.034), 0.1, 0.12),
        at(lying, -0.07, 0.14, 0.5),
    ]


def dig_site(name, rng):
    """A shallow, roped dig: pale sandy earth with a skeleton half exposed; tilts with the slope."""
    p = Part(name)
    blob(p, 0.09, 0.07, DIG_DARK, rng, y=0.002, n=10)
    blob(p, 0.075, 0.055, DIG, rng, y=0.003, n=10)
    # spine and ribs
    for k in range(7):
        x = -0.04 + k * 0.011
        box(p, x - 0.004, 0.003, -0.003, x + 0.004, 0.009, 0.003, BONE)
        if 1 <= k <= 5:
            h = 0.018 + 0.006 * (k in (2, 3, 4))
            for sz in (-1, 1):
                beam(p, (x, 0.008, sz * 0.003), (x + 0.002, 0.004 + h * 0.4, sz * (0.018 + h * 0.4)), 0.003, BONE_SHADE)
    # skull at the +X end
    solid(p, [(0.04, 0.003, -0.01), (0.04, 0.003, 0.01), (0.07, 0.003, -0.006), (0.07, 0.003, 0.006),
              (0.044, 0.02, 0.0), (0.06, 0.014, 0.0)], BONE, BONE)
    box(p, 0.05, 0.012, 0.004, 0.056, 0.016, 0.009, DARK)
    # tail
    for k in range(4):
        x = -0.05 - k * 0.009
        box(p, x - 0.003, 0.003, -0.002 + 0.002 * k, x + 0.003, 0.007, 0.002 + 0.002 * k, BONE_SHADE)
    # ropes and pegs round the dig
    for x, z in ((-0.08, -0.06), (0.08, -0.06), (0.08, 0.06), (-0.08, 0.06)):
        box(p, x - 0.003, 0.0, z - 0.003, x + 0.003, 0.026, z + 0.003, TIMBER_LIGHT)
    for (x0, z0), (x1, z1) in (((-0.08, -0.06), (0.08, -0.06)), ((0.08, -0.06), (0.08, 0.06)),
                               ((0.08, 0.06), (-0.08, 0.06)), ((-0.08, 0.06), (-0.08, -0.06))):
        beam(p, (x0, 0.022, z0), (x1, 0.022, z1), 0.0025, CLOTH_RED)
    return p


def fossils():
    rng = random.Random(122)
    tools = Part("tools")
    box(tools, -0.012, FOOT / 2, -0.008, 0.012, 0.014, 0.008, BOARDS, top=BOARDS_DARK)
    beam(tools, (0.016, 0.0, 0.0), (0.02, 0.05, -0.004), 0.004, TIMBER_LIGHT)
    box(tools, 0.012, 0.0, -0.006, 0.026, 0.004, 0.004, IRON)
    return [at(dig_site("ground_dig", rng), -0.02, -0.02), at(tools, 0.15, 0.1, 0.3)]


MODELS = {
    "ancienttemple": ancienttemple,
    "fossils": fossils,
}
