"""Water improvements: fishing and whaling boats, the offshore platform and the future sea structures, modelled after
the reference sheets in tools/art/sources/improvements/water: reference_boats_platform.png (fishing boats, whaling,
offshore platform) and reference_sea_installations.png (extraction facility, air defence, sea fort, submerged town).

Every part is seated at sea level (y = 0). Hulls ride above it with a little draft below; legs, pilings and the
submerged town's lower levels reach down into the translucent water, where they show faintly. These models bake their
occlusion without a ground plane (the "water" extra).
"""
from __future__ import annotations

import math
import random

from . import kit_works as KIT
from .kit_works import ASHLAR, GLASS, GLOW, METAL, PAINT, SLATE, WOOD, Part, shade, srgb

HULL_WOOD = srgb(0x6A4A2E)
HULL_DARK = srgb(0x3A2A1E)
DECK = srgb(0x9A7650)
TIMBER = srgb(0x5E4128)
CANVAS = srgb(0xE8DDC4)
ROPE = srgb(0x8A7556)
NET = srgb(0x7A6A50)
FLOAT = srgb(0xE6E0CF)
BLUE_PAINT = srgb(0x4C6E8A)
RED = srgb(0xB8412F)
ORANGE = srgb(0xD8662A)
WHITE = srgb(0xE6E8E6)
PALE = srgb(0xC5CBCF)
STEEL = srgb(0x7C8288)
STEEL_DARK = srgb(0x50565C)
YELLOW = srgb(0xD9A62B)
HELIPAD = srgb(0x3F6A4A)
PANE = srgb(0x26323C)
TEAL = srgb(0x2FC8BC)
TEAL_GLASS = srgb(0x2E8C92)
CONCRETE = srgb(0xA8A49C)
NAVY = srgb(0x7A8188)
NAVY_DARK = srgb(0x535A61)
WHALE = srgb(0x1A1D22)
WHALE_LIGHT = srgb(0x3A3F46)
SPRAY = srgb(0xE2F0F2)
FLAME = srgb(0xFF9A30)
DARK = srgb(0x17130F)
GREEN_BOARD = srgb(0x50705A)


# --- boats ---------------------------------------------------------------------------------------------------------

def hull(p, length, width, height, draft, kind=WOOD, rgb=HULL_WOOD, deck=(WOOD, DECK), well=0.012,
         transom=0.35):
    """A boat hull along X (bow at +X): a convex hull of the sheer line and the keel, with the deck set down inside
    the bulwarks. transom is the stern's width as a share of the beam."""
    L, W = length / 2, width / 2
    sheer = [(-L, height, -W * transom), (-L * 0.6, height * 0.95, -W), (0.0, height * 0.92, -W * 1.0),
             (L * 0.55, height, -W * 0.75), (L, height * 1.15, 0.0)]
    sheer += [(x, y, -z) for x, y, z in sheer if z != 0]
    keel = [(-L * 0.95, -draft * 0.6, 0.0), (-L * 0.4, -draft, 0.0), (L * 0.6, -draft, 0.0), (L * 0.95, height * 0.4, 0.0)]
    waist = [(-L * 0.9, height * 0.2, -W * transom * 0.9), (0.0, 0.0, -W * 0.85), (-L * 0.5, 0.0, -W * 0.85)]
    waist += [(x, y, -z) for x, y, z in waist]
    p.m.hull(sheer + keel + waist, kind, rgb)
    # the deck well: a cutter shaped like the deck, a little inside the sheer
    inner = [(x * 0.9 if x > 0 else x * 0.92, height - well, z * 0.78) for x, y, z in sheer]
    inner += [(x, height + 0.05, z) for x, _, z in inner]
    p.cut.hull(inner, *deck)


def mast(p, x, h, z=0.0, r=0.005, rgb=TIMBER):
    p.d.tube((x, 0.0, z), (x, h, z), r, WOOD, rgb, n=6, r_end=r * 0.7)


def lug_sail(p, x, y0, y1, aft, fore, z=0.0, rgb=CANVAS, belly=0.006):
    """A four-sided sail in the XY plane, a little bellied."""
    pts = [(x - aft, y0, z), (x + fore, y0 + 0.01, z), (x + fore * 0.6, y1, z), (x - aft * 1.1, y1 - 0.03, z)]
    pts += [(px, py, pz + belly) for px, py, pz in pts]
    p.d.hull(pts, PAINT, rgb)


def sail_boat(name, x, z, yaw):
    p = Part(name, x, z, yaw, seed=3)
    hull(p, 0.3, 0.1, 0.045, 0.03, rgb=HULL_WOOD)
    mast(p, 0.02, 0.28)
    lug_sail(p, 0.0, 0.07, 0.27, 0.1, 0.06, z=0.006)
    p.d.bar((-0.09, 0.07, 0.003), (0.08, 0.08, 0.003), 0.004, WOOD, TIMBER)  # boom
    p.d.box(-0.12, -0.06, 0.035, 0.06, -0.03, 0.03, WOOD, shade(DECK, 0.85), bevel=0.002)  # stern locker
    for i, (bx, bz) in enumerate(((0.05, -0.02), (0.07, 0.015))):
        p.d.cylinder(bx, bz, 0.012, 0.012, 0.035, 0.055, WOOD, TIMBER, n=8)  # barrels
    return p


def trawler(name, x, z, yaw):
    """A small motor fishing boat: a white wheelhouse aft, a mast with a derrick and a net heap."""
    p = Part(name, x, z, yaw, seed=5)
    hull(p, 0.32, 0.11, 0.05, 0.035, rgb=BLUE_PAINT, transom=0.55)
    p.d.box(-0.1, -0.03, 0.04, 0.105, -0.032, 0.032, PAINT, WHITE, bevel=0.003, top=(PAINT, RED))
    for zz in (-0.016, 0.016):
        p.d.box(-0.031, -0.028, 0.075, 0.095, zz - 0.009, zz + 0.009, GLASS, PANE)
    p.d.box(-0.085, -0.045, 0.075, 0.095, 0.032, 0.034, GLASS, PANE)
    p.d.tube((-0.07, 0.105, 0.0), (-0.07, 0.14, 0.0), 0.006, PAINT, DARK, n=6)  # funnel
    mast(p, 0.04, 0.24)
    p.d.bar((0.04, 0.06, 0.0), (-0.0, 0.2, 0.0), 0.005, WOOD, TIMBER)  # derrick
    p.d.bar((0.04, 0.2, 0.0), (0.06, 0.2, 0.0), 0.002, PAINT, RED)
    p.d.hull([(0.05, 0.12, 0.0), (0.06, 0.13, 0.0), (0.05, 0.125, 0.01), (0.04, 0.215, 0.0), (0.09, 0.215, 0.0),
              (0.04, 0.2, 0.0)], PAINT, RED)  # pennant
    rng = random.Random(1)
    pts = [(0.08 + rng.uniform(-0.03, 0.03), 0.04 + rng.uniform(0, 0.02), rng.uniform(-0.03, 0.03)) for _ in range(14)]
    p.d.hull(pts, PAINT, NET)
    p.d.tube((0.0, 0.06, 0.055), (0.0, 0.06, 0.058), 0.012, PAINT, ORANGE, n=8)  # life ring
    return p


def rowboat(name, x, z, yaw, length=0.2):
    p = Part(name, x, z, yaw, seed=7)
    hull(p, length, 0.075, 0.03, 0.02, rgb=srgb(0x8A6440), transom=0.5, well=0.016)
    for t in (-0.25, 0.1):
        p.d.box(length * t - 0.008, length * t + 0.008, 0.016, 0.024, -0.034, 0.034, WOOD, DECK)  # thwarts
    for s in (-1, 1):
        p.d.bar((0.0, 0.03, s * 0.03), (-0.04, -0.002, s * 0.11), 0.005, WOOD, TIMBER)  # oars
    return p


def net_line(name, x, z, yaw, span=0.5, count=8):
    p = Part(name, x, z, yaw, seed=9)
    rng = random.Random(9)
    pts = []
    for i in range(count):
        xx = -span / 2 + span * i / (count - 1)
        zz = math.sin(i * 0.8) * 0.03
        pts.append((xx, zz))
        p.d.cylinder(xx, zz, 0.013, 0.011, -0.006, 0.012, PAINT, FLOAT, n=8, top=(PAINT, shade(FLOAT, 0.9)))
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        p.d.bar((ax, 0.004, az), (bx, 0.004, bz), 0.003, PAINT, ROPE)
    p.d.cylinder(pts[0][0], pts[0][1], 0.016, 0.0, 0.0, 0.07, PAINT, ORANGE, n=8)  # marker buoy
    return p


def fish_trap(name, x, z):
    """A ring of stakes with net between them."""
    p = Part(name, x, z, seed=11)
    n, r = 9, 0.09
    for i in range(n):
        a = i * math.tau / n
        p.d.tube((math.cos(a) * r, -0.04, math.sin(a) * r), (math.cos(a) * r, 0.07, math.sin(a) * r), 0.006, WOOD,
                 TIMBER, n=6)
    ring = [(math.cos(i * math.tau / n) * r, math.sin(i * math.tau / n) * r) for i in range(n)]
    for k, y in enumerate((0.01, 0.035, 0.06)):
        for i in range(n - 1):  # leave a gap as the trap's mouth
            (ax, az), (bx, bz) = ring[i], ring[i + 1]
            p.d.bar((ax, y, az), (bx, y, bz), 0.0025, PAINT, ROPE)
    # net panels, thin and dark
    for i in range(n - 1):
        (ax, az), (bx, bz) = ring[i], ring[i + 1]
        p.d.hull([(ax, -0.01, az), (bx, -0.01, bz), (ax, 0.06, az), (bx, 0.06, bz),
                  (ax * 0.99, -0.01, az * 0.99), (bx * 0.99, 0.06, bz * 0.99)], PAINT, shade(NET, 0.7))
    return p


def fishing_boats():
    return [
        sail_boat("boat_sail", -0.4, -0.22, 0.35),
        trawler("boat_mast", 0.42, 0.24, 2.7),
        rowboat("boat_oars", 0.1, -0.5, -0.25),
        net_line("nets", -0.28, 0.42, -0.2),
        fish_trap("trap", 0.5, -0.3),
    ]


# --- whaling -------------------------------------------------------------------------------------------------------

def square_rig(p, x, h, yards, z=0.0):
    """A mast with furled sails on its yards."""
    mast(p, x, h, z, r=0.007, rgb=HULL_DARK)
    for k, (y, half) in enumerate(yards):
        p.d.bar((x, y, -half), (x, y, half), 0.004, WOOD, HULL_DARK)
        # a furled sail under the yard, and on the lower yards a sail set and bellied
        if k == 0:
            pts = [(x + 0.004, y - 0.004, -half * 0.9), (x + 0.004, y - 0.004, half * 0.9),
                   (x + 0.004, y - 0.07, -half), (x + 0.004, y - 0.07, half),
                   (x + 0.018, y - 0.035, -half * 0.9), (x + 0.018, y - 0.035, half * 0.9)]
            p.d.hull(pts, PAINT, CANVAS)
        else:
            p.d.tube((x, y - 0.006, -half * 0.9), (x, y - 0.006, half * 0.9), 0.006, PAINT, CANVAS, n=6)
    p.d.cylinder(x, z, 0.014, 0.014, yards[0][0] + 0.01, yards[0][0] + 0.016, WOOD, HULL_DARK, n=8)  # top


def whaling_ship():
    """A three-masted whaler: dark hull with a pale gun stripe, a raised stern cabin, try-works smoking amidships."""
    p = Part("ship", -0.08, -0.38, 0.12, seed=13)
    L = 0.56
    hull(p, L, 0.15, 0.08, 0.05, rgb=HULL_DARK, deck=(WOOD, DECK), transom=0.6, well=0.014)
    # pale stripe with gunports
    for s in (-1, 1):
        p.d.box(-0.2, 0.18, 0.05, 0.062, s * 0.071 - 0.003, s * 0.071 + 0.003, PAINT, srgb(0xC9B98E))
        for k in range(6):
            xx = -0.16 + k * 0.06
            p.d.box(xx - 0.007, xx + 0.007, 0.052, 0.06, s * 0.074 - 0.002, s * 0.074 + 0.002, PAINT, DARK)
    # stern cabin with windows
    p.d.box(-0.28, -0.17, 0.065, 0.11, -0.06, 0.06, WOOD, HULL_DARK, bevel=0.003, top=(WOOD, DECK))
    p.d.box(-0.285, -0.281, 0.075, 0.098, -0.045, 0.045, GLASS, srgb(0xD8B860))
    p.d.box(-0.29, -0.16, 0.11, 0.116, -0.064, 0.064, WOOD, srgb(0xB08A40))  # gilded rail
    # try-works: a brick furnace with a little smoke
    p.d.box(0.02, 0.08, 0.06, 0.09, -0.03, 0.03, PAINT, srgb(0xA0503A), bevel=0.002)
    p.d.box(0.03, 0.07, 0.09, 0.094, -0.02, 0.02, GLOW, FLAME)
    # bowsprit
    p.d.tube((0.26, 0.09, 0.0), (0.4, 0.14, 0.0), 0.006, WOOD, HULL_DARK, n=6, r_end=0.003)
    for x, h, yards in ((0.16, 0.4, ((0.38, 0.07), (0.3, 0.085), (0.2, 0.1))),
                        (0.0, 0.46, ((0.44, 0.08), (0.35, 0.095), (0.23, 0.11))),
                        (-0.16, 0.38, ((0.36, 0.065), (0.28, 0.08)))):
        square_rig(p, x, h, yards)
    # stays from the masthead to bow and stern
    p.d.bar((0.16, 0.39, 0.0), (0.39, 0.14, 0.0), 0.002, PAINT, ROPE)
    p.d.bar((0.0, 0.45, 0.0), (0.16, 0.39, 0.0), 0.002, PAINT, ROPE)
    p.d.bar((-0.16, 0.37, 0.0), (-0.28, 0.12, 0.0), 0.002, PAINT, ROPE)
    # whaleboats slung on the side davits
    for xx in (-0.08, 0.08):
        p.d.hull([(xx - 0.05, 0.1, 0.085), (xx + 0.05, 0.1, 0.085), (xx, 0.1, 0.1), (xx, 0.1, 0.07),
                  (xx - 0.04, 0.085, 0.085), (xx + 0.04, 0.085, 0.085)], WOOD, srgb(0xD8CDB0))
    return p


def whaleboat(name, x, z, yaw):
    p = Part(name, x, z, yaw, seed=17)
    hull(p, 0.22, 0.06, 0.028, 0.018, rgb=srgb(0xD8CDB0), transom=0.1, well=0.014)
    for k in range(3):
        xx = -0.05 + k * 0.045
        p.d.box(xx - 0.006, xx + 0.006, 0.014, 0.02, -0.026, 0.026, WOOD, DECK)
        for s in (-1, 1):
            p.d.bar((xx, 0.026, s * 0.024), (xx - 0.02, -0.002, s * 0.1), 0.004, WOOD, TIMBER)
    p.d.box(0.08, 0.09, 0.02, 0.05, -0.004, 0.004, PAINT, srgb(0x9A3A2C))  # harpooner
    p.d.bar((0.085, 0.045, 0.0), (0.13, 0.06, 0.0), 0.003, METAL, STEEL_DARK)
    return p


def whale_body(p, sections, y_shift=0.0, n=10):
    """A whale's body lofted through (x, top, bottom, half width) sections, head at +X."""
    rings = []
    for x, top, bottom, rz in sections:
        mid, half = (top + bottom) / 2 + y_shift, (top - bottom) / 2
        rings.append([(x, mid + half * math.sin(i * math.tau / n), rz * math.cos(i * math.tau / n)) for i in range(n)])
    faces = p.d.loft(rings, PAINT, WHALE)
    p.d.paint([f for f in faces if f.normal.z < -0.3], PAINT, WHALE_LIGHT)
    return faces


def whale_back():
    """A whale surfacing: a long dark back just above the water, a small fin, flippers below and a spout."""
    p = Part("whale_back", 0.34, 0.22, 0.5, seed=19)
    # a dark ridge of the back breaks the surface; the belly shows faintly through the water
    whale_body(p, ((-0.24, -0.03, -0.06, 0.012), (-0.14, 0.012, -0.08, 0.04), (-0.02, 0.04, -0.095, 0.062),
                   (0.1, 0.044, -0.095, 0.066), (0.19, 0.022, -0.08, 0.05), (0.24, -0.01, -0.06, 0.02)))
    p.d.hull([(-0.1, 0.0, -0.01), (-0.1, 0.0, 0.01), (-0.05, 0.015, -0.012), (-0.05, 0.015, 0.012),
              (-0.09, 0.05, 0.0)], PAINT, WHALE)
    for s in (-1, 1):
        p.d.hull([(0.1, -0.04, s * 0.055), (0.14, -0.04, s * 0.055), (0.07, -0.055, s * 0.14), (0.1, -0.045, s * 0.06),
                  (0.13, -0.05, s * 0.06)], PAINT, WHALE_LIGHT)
        p.d.hull([(-0.22, -0.04, 0.0), (-0.24, -0.046, 0.0), (-0.3, -0.045, s * 0.09), (-0.28, -0.04, s * 0.1),
                  (-0.24, -0.042, s * 0.025)], PAINT, WHALE)
    rng = random.Random(3)
    for k in range(5):
        cy = 0.06 + k * 0.025
        rr = 0.012 + k * 0.004
        cx, cz = 0.17 + rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01)
        p.d.hull([(cx + math.cos(a) * rr * math.cos(t), cy + rr * math.sin(t), cz + math.sin(a) * rr * math.cos(t))
                  for a in (0, 1.6, 3.1, 4.7) for t in (-1.0, 0.0, 1.0)], PAINT, SPRAY)
    return p


def whale_tail():
    """A second whale diving: its tail stock and broad flukes raised out of the water, with white water round it."""
    p = Part("whale_tail", 0.56, -0.14, 0.3, seed=23)
    rings = []
    for y, rx, rz in ((-0.08, 0.04, 0.032), (0.0, 0.028, 0.022), (0.09, 0.012, 0.012), (0.14, 0.008, 0.006)):
        rings.append([(math.cos(i * math.tau / 8) * rx, y, math.sin(i * math.tau / 8) * rz) for i in range(8)])
    p.d.loft(rings, PAINT, WHALE)
    for s in (-1, 1):
        lobe = [(0.0, 0.13, 0.0), (s * 0.02, 0.16, 0.0), (s * 0.13, 0.22, 0.0), (s * 0.14, 0.195, 0.0),
                (s * 0.07, 0.15, 0.0)]
        p.d.hull(lobe + [(x, y, 0.01) for x, y, _ in lobe], PAINT, WHALE)
    for i in range(7):
        a = i * math.tau / 7
        p.d.cylinder(math.cos(a) * 0.05, math.sin(a) * 0.05, 0.016, 0.006, -0.004, 0.012, PAINT, SPRAY, n=6)
    return p


def whaling_boats():
    return [
        whaling_ship(),
        whaleboat("longboat_a", -0.46, 0.2, -0.35),
        whaleboat("longboat_b", 0.04, 0.46, 0.15),
        whale_back(),
        whale_tail(),
    ]


# --- offshore platform ---------------------------------------------------------------------------------------------

def lattice_tower(p, x, z, base, top, y0, y1, rgb, levels=4):
    """A four-legged lattice tower tapering from base to top half widths."""
    def corner(t, sx, sz):
        w = base + (top - base) * t
        return (x + sx * w, y0 + (y1 - y0) * t, z + sz * w)
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for sx, sz in corners:
        p.d.bar(corner(0, sx, sz), corner(1, sx, sz), 0.006, METAL, rgb)
    for k in range(levels):
        t0, t1 = k / levels, (k + 1) / levels
        for i in range(4):
            a, b = corners[i], corners[(i + 1) % 4]
            p.d.bar(corner(t1, *a), corner(t1, *b), 0.004, METAL, rgb)
            p.d.bar(corner(t0, *a), corner(t1, *b), 0.003, METAL, rgb)


def platform():
    """Four yellow legs, a two-level steel deck, the white quarters with a green helipad, the derrick, a crane and a
    flare boom burning at its tip."""
    p = Part("platform", -0.06, -0.26, seed=29)
    lx, lz, deck = 0.16, 0.12, 0.17
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.m.cylinder(sx * lx, sz * lz, 0.032, 0.03, -0.3, deck - 0.02, PAINT, YELLOW, n=12, caps=False)
            p.d.cylinder(sx * lx, sz * lz, 0.036, 0.036, -0.01, 0.012, PAINT, shade(YELLOW, 0.75), n=12, caps=False)
    for sx in (-1, 1):  # bracing between the legs, just above the water
        p.d.tube((sx * lx, 0.05, -lz), (sx * lx, 0.05, lz), 0.01, PAINT, YELLOW, n=6)
        p.d.tube((sx * lx, 0.03, -lz), (sx * lx, deck - 0.03, lz), 0.007, PAINT, YELLOW, n=6)
    for sz in (-1, 1):
        p.d.tube((-lx, 0.05, sz * lz), (lx, 0.05, sz * lz), 0.01, PAINT, YELLOW, n=6)
    # cellar deck and main deck with a truss edge
    p.d.box(-0.23, 0.23, deck - 0.03, deck - 0.02, -0.17, 0.17, METAL, STEEL_DARK)
    p.m.box(-0.24, 0.24, deck, deck + 0.03, -0.18, 0.18, METAL, STEEL, bevel=0.003, bottom=True,
            top=(PAINT, srgb(0x8A9096)))
    for k in range(9):
        x = -0.23 + k * 0.0575
        p.d.bar((x, deck - 0.02, 0.18), (x + 0.0575, deck, 0.18), 0.003, METAL, STEEL_DARK)
    # quarters: a white block with rows of windows
    p.m.box(-0.22, -0.06, deck + 0.03, deck + 0.15, -0.16, 0.0, PAINT, WHITE, bevel=0.003, top=(PAINT, PALE))
    for k, y in enumerate((deck + 0.05, deck + 0.09, deck + 0.125)):
        p.opening("+z", -0.21, -0.07, y, y + 0.014, 0.005, back=(GLASS, PANE), reveal=(PAINT, PALE), at=0.0)
        p.opening("+x", -0.15, -0.01, y, y + 0.014, 0.005, back=(GLASS, PANE), reveal=(PAINT, PALE), at=-0.06)
    # helipad cantilevered off the quarters
    hp = (-0.24, deck + 0.17, 0.02)
    p.d.cylinder(hp[0], hp[2], 0.085, 0.085, hp[1] - 0.012, hp[1], PAINT, HELIPAD, n=12, top=(PAINT, HELIPAD))
    p.d.cylinder(hp[0], hp[2], 0.06, 0.06, hp[1], hp[1] + 0.001, PAINT, YELLOW, n=12)
    p.d.cylinder(hp[0], hp[2], 0.055, 0.055, hp[1] + 0.001, hp[1] + 0.002, PAINT, HELIPAD, n=12)
    p.d.box(hp[0] - 0.022, hp[0] - 0.014, hp[1] + 0.002, hp[1] + 0.003, hp[2] - 0.025, hp[2] + 0.025, PAINT, WHITE)
    p.d.box(hp[0] + 0.014, hp[0] + 0.022, hp[1] + 0.002, hp[1] + 0.003, hp[2] - 0.025, hp[2] + 0.025, PAINT, WHITE)
    p.d.box(hp[0] - 0.014, hp[0] + 0.014, hp[1] + 0.002, hp[1] + 0.003, hp[2] - 0.004, hp[2] + 0.004, PAINT, WHITE)
    p.d.bar((hp[0] + 0.06, deck + 0.15, hp[2] - 0.03), (hp[0] + 0.02, hp[1] - 0.012, hp[2]), 0.006, METAL, STEEL)
    # derrick with a drill floor and a red crown block
    p.d.box(0.02, 0.16, deck + 0.03, deck + 0.07, -0.08, 0.06, METAL, srgb(0x9AA0A6), top=(PAINT, STEEL_DARK))
    lattice_tower(p, 0.09, -0.01, 0.05, 0.016, deck + 0.07, deck + 0.42, srgb(0xB8BEC4), levels=6)
    p.d.box(0.07, 0.11, deck + 0.42, deck + 0.45, -0.03, 0.01, PAINT, RED)
    # containers and tanks on the deck
    for i, (x, z, rgb) in enumerate(((0.2, 0.12, ORANGE), (0.2, 0.06, BLUE_PAINT), (-0.02, 0.13, srgb(0x6E9A5A)))):
        p.d.box(x - 0.03, x + 0.03, deck + 0.03, deck + 0.062, z - 0.022, z + 0.022, METAL, rgb,
                top=(PAINT, shade(rgb, 0.9)))
    p.d.cylinder(0.03, 0.1, 0.022, 0.022, deck + 0.03, deck + 0.075, PAINT, WHITE, n=10)
    # crane on a pedestal, jib over the water
    p.d.cylinder(0.2, -0.13, 0.02, 0.018, deck + 0.03, deck + 0.11, PAINT, YELLOW, n=10)
    p.d.box(0.18, 0.225, deck + 0.11, deck + 0.14, -0.15, -0.11, PAINT, YELLOW, bevel=0.002)
    p.d.bar((0.2, deck + 0.13, -0.13), (0.4, deck + 0.3, -0.2), 0.012, METAL, YELLOW)
    p.d.bar((0.4, deck + 0.3, -0.2), (0.4, deck + 0.18, -0.2), 0.0025, PAINT, DARK)
    # flare boom off the back corner, burning
    p.d.bar((-0.22, deck + 0.03, -0.16), (-0.44, deck + 0.3, -0.3), 0.012, METAL, srgb(0xB8BEC4))
    tip = (-0.44, deck + 0.3, -0.3)
    p.d.hull([(tip[0] + dx, tip[1] + dy, tip[2] + dz) for dx, dy, dz in
              ((0.02, 0.0, 0.0), (-0.02, 0.0, 0.0), (0.0, 0.0, 0.02), (0.0, 0.0, -0.02), (-0.01, 0.05, -0.005),
               (0.005, 0.09, 0.0))], GLOW, FLAME)
    return p


def supply_boat():
    p = Part("supply_boat", 0.42, 0.3, 2.6, seed=31)
    hull(p, 0.26, 0.085, 0.045, 0.03, kind=PAINT, rgb=ORANGE, deck=(METAL, STEEL), transom=0.85, well=0.006)
    p.d.box(0.02, 0.1, 0.04, 0.1, -0.03, 0.03, PAINT, WHITE, bevel=0.003, top=(PAINT, PALE))
    p.d.box(0.03, 0.09, 0.08, 0.092, -0.031, 0.031, GLASS, PANE)
    p.d.box(0.1, 0.103, 0.08, 0.092, -0.022, 0.022, GLASS, PANE)
    p.d.tube((0.06, 0.1, 0.0), (0.06, 0.15, 0.0), 0.003, METAL, STEEL, n=6)
    p.d.box(-0.1, -0.02, 0.04, 0.06, -0.025, 0.025, METAL, BLUE_PAINT, top=(PAINT, shade(BLUE_PAINT, 0.9)))
    return p


def offshore_platform():
    return [platform(), supply_boat()]


# --- extraction facility -------------------------------------------------------------------------------------------

def pontoon_ring(p, x, z, r, y0=-0.03, y1=0.03):
    p.d.cylinder(x, z, r, r, y0, y1, PAINT, srgb(0x2E3236), n=16, top=(PAINT, srgb(0x3A3F44)))


def extraction_hub():
    """A round white hub on a dark pontoon: a teal glass control ring, a rooftop pad and a mast."""
    p = Part("hub", -0.22, -0.24, seed=37)
    r = 0.14
    pontoon_ring(p, 0, 0, r + 0.03)
    p.m.cylinder(0, 0, r, r, 0.03, 0.09, PAINT, WHITE, n=18, top=(PAINT, PALE))
    p.d.cylinder(0, 0, r + 0.004, r + 0.004, 0.06, 0.068, PAINT, YELLOW, n=18, caps=False)
    for a in (0.6, 1.4, 2.2):
        with p.at(0, 0, 0, a):
            p.opening("+z", -0.02, 0.02, 0.035, 0.075, 0.01, back=(METAL, STEEL), reveal=(PAINT, PALE), at=r - 0.004)
    p.m.cylinder(0, 0, r * 0.7, r * 0.75, 0.09, 0.14, GLASS, TEAL_GLASS, n=18, caps=False)
    for i in range(9):
        a = i * math.tau / 9
        p.d.bar((math.cos(a) * r * 0.71, 0.09, math.sin(a) * r * 0.71),
                (math.cos(a) * r * 0.76, 0.14, math.sin(a) * r * 0.76), 0.006, PAINT, WHITE)
    p.d.cylinder(0, 0, r * 0.8, r * 0.62, 0.14, 0.17, PAINT, WHITE, n=18, top=(PAINT, PALE))
    p.d.cylinder(0, 0, r * 0.4, r * 0.4, 0.17, 0.171, PAINT, YELLOW, n=12)
    p.d.cylinder(0, 0, r * 0.35, r * 0.35, 0.171, 0.172, PAINT, PALE, n=12)
    p.d.tube((0.05, 0.17, -0.05), (0.05, 0.3, -0.05), 0.004, METAL, STEEL, n=6)
    p.d.cylinder(0.05, -0.05, 0.007, 0.007, 0.3, 0.312, GLOW, TEAL, n=6)
    # a pipe from the hub down into the sea
    p.d.tube((-r - 0.005, 0.07, 0.0), (-r - 0.005, -0.15, 0.0), 0.014, METAL, STEEL, n=8)
    p.d.tube((-r * 0.6, 0.07, -r * 0.8), (-r * 0.6, 0.12, -r * 0.8), 0.016, METAL, STEEL, n=8)
    return p


def tank_float(name, x, z, r, h, seed):
    p = Part(name, x, z, seed=seed)
    pontoon_ring(p, 0, 0, r + 0.02)
    p.m.cylinder(0, 0, r, r, 0.03, 0.03 + h, PAINT, WHITE, n=16, caps=False)
    p.d.cylinder(0, 0, r, r * 0.6, 0.03 + h, 0.05 + h, PAINT, PALE, n=16)
    p.d.cylinder(0, 0, r + 0.003, r + 0.003, 0.03 + h * 0.45, 0.03 + h * 0.62, PAINT, YELLOW, n=16, caps=False)
    p.d.cylinder(0, 0, r * 0.18, r * 0.18, 0.05 + h, 0.058 + h, METAL, STEEL, n=8)
    return p


def bridge_walk(a, b):
    """A covered glass walkway from hub to tanks, on a pontoon at each end."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dz)
    p = Part("bridge", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, math.atan2(-dz, dx), seed=41)
    p.d.box(-L / 2, L / 2, 0.06, 0.07, -0.025, 0.025, METAL, STEEL)
    rings = [[(x, 0.07 + 0.045 * max(0.0, math.sin(t)), 0.025 * math.cos(t)) for t in
              (0.0, 0.6, 1.2, 1.94, 2.54, math.pi)] for x in (-L / 2, L / 2)]
    p.d.loft(rings, GLASS, TEAL_GLASS, cap0=False, cap1=False)
    k = 6
    for i in range(k + 1):
        x = -L / 2 + L * i / k
        ring = [(x, 0.07 + 0.047 * max(0.0, math.sin(t)), 0.027 * math.cos(t)) for t in (0.0, 0.6, 1.2, 1.94, 2.54, math.pi)]
        for s, e in zip(ring, ring[1:]):
            p.d.bar(s, e, 0.005, PAINT, WHITE)
    for x in (-L / 4, L / 4):
        p.d.cylinder(x, 0, 0.018, 0.018, -0.04, 0.06, PAINT, srgb(0x2E3236), n=10)
    return p


def beacon(name, x, z):
    p = Part(name, x, z, seed=43)
    p.d.cylinder(0, 0, 0.03, 0.03, -0.02, 0.02, PAINT, srgb(0x2E3236), n=10)
    for k, rgb in enumerate((RED, WHITE, RED)):
        y = 0.02 + k * 0.025
        p.d.cylinder(0, 0, 0.022 - k * 0.003, 0.019 - k * 0.003, y, y + 0.025, PAINT, rgb, n=10, caps=k == 2)
    p.d.cylinder(0, 0, 0.007, 0.007, 0.095, 0.11, GLOW, srgb(0xFF4A3A), n=6)
    return p


def extraction_facility():
    hub, tanks = (-0.22, -0.24), (0.34, -0.06)
    return [
        extraction_hub(),
        tank_float("tanks", tanks[0], tanks[1], 0.09, 0.09, 47),
        tank_float("tanks_b", 0.08, 0.34, 0.075, 0.075, 53),
        bridge_walk((hub[0] + 0.17, hub[1] + 0.05), (tanks[0] - 0.11, tanks[1] - 0.02)),
        beacon("beacon_a", -0.5, 0.3),
        beacon("beacon_b", 0.48, 0.42),
    ]


# --- sea air defence -----------------------------------------------------------------------------------------------

def hex_barge(p, r, h, rgb=CONCRETE):
    ring = lambda rr, y: [(math.cos(i * math.tau / 6 + math.pi / 6) * rr, y, math.sin(i * math.tau / 6 + math.pi / 6) * rr)
                          for i in range(6)]
    p.m.loft([ring(r * 0.95, -0.04), ring(r, 0.0), ring(r, h * 0.6), ring(r * 0.93, h)], ASHLAR, rgb,
             top=(PAINT, shade(rgb, 0.9)))
    p.d.loft([ring(r * 1.01, -0.006), ring(r * 1.01, 0.012)], PAINT, srgb(0x2E3236), cap0=False, cap1=False)


def gun_turret(p, x, z, yaw, y):
    with p.at(x, y, z, yaw):
        p.d.cylinder(0, 0, 0.04, 0.036, 0.0, 0.016, METAL, NAVY_DARK, n=12)
        p.d.hull([(-0.035, 0.016, -0.03), (0.03, 0.016, -0.03), (-0.035, 0.016, 0.03), (0.03, 0.016, 0.03),
                  (-0.03, 0.06, -0.025), (0.015, 0.06, -0.025), (-0.03, 0.06, 0.025), (0.015, 0.06, 0.025),
                  (0.04, 0.035, -0.02), (0.04, 0.035, 0.02)], METAL, NAVY, top=(PAINT, shade(NAVY, 0.9)))
        for s in (-1, 1):
            p.d.tube((0.03, 0.042, s * 0.011), (0.12, 0.075, s * 0.011), 0.0055, METAL, STEEL_DARK, n=6)


def gun_barge():
    p = Part("gun_barge", -0.06, -0.36, seed=59)
    hex_barge(p, 0.2, 0.06)
    p.m.box(-0.07, 0.05, 0.06, 0.1, -0.06, 0.04, ASHLAR, CONCRETE, bevel=0.003, top=(PAINT, shade(CONCRETE, 0.85)))
    p.opening("+z", -0.03, 0.01, 0.06, 0.09, 0.008, back=(METAL, STEEL_DARK), reveal=(ASHLAR, CONCRETE), at=0.04)
    gun_turret(p, -0.12, 0.06, 0.5, 0.06)
    gun_turret(p, 0.11, 0.07, 0.9, 0.06)
    gun_turret(p, -0.01, -0.02, 0.3, 0.1)
    # radar dome and railings
    p.d.cylinder(0.12, -0.1, 0.02, 0.02, 0.06, 0.08, METAL, NAVY, n=10)
    p.d.loft([[(0.12 + math.cos(i * math.tau / 10) * 0.028 * math.cos(t), 0.08 + 0.028 * math.sin(t),
                -0.1 + math.sin(i * math.tau / 10) * 0.028 * math.cos(t)) for i in range(10)]
              for t in (0.0, 0.7, 1.3)], PAINT, WHITE)
    return p


def missile_barge():
    p = Part("missiles", -0.46, 0.2, 0.4, seed=61)
    hex_barge(p, 0.13, 0.05)
    p.m.box(-0.06, 0.06, 0.05, 0.08, -0.05, 0.05, METAL, NAVY, bevel=0.003)
    with p.at(0, 0.08, 0, 0.0):
        for k in range(3):
            z = (k - 1) * 0.03
            a, b = (-0.05, 0.0, z), (0.1, 0.1, z)
            p.d.tube(a, b, 0.012, PAINT, WHITE, n=8)
            tip = (0.1 + 0.03 * 0.83, 0.1 + 0.03 * 0.55, z)
            p.d.tube(b, tip, 0.012, PAINT, RED, n=8, r_end=0.001)
            p.d.box(-0.06, -0.04, -0.005, 0.01, z - 0.016, z + 0.016, METAL, STEEL_DARK)
    return p


def radar_tower():
    p = Part("radar", 0.46, 0.12, seed=67)
    p.m.cylinder(0, 0, 0.09, 0.09, -0.04, 0.04, ASHLAR, CONCRETE, n=8, top=(PAINT, shade(CONCRETE, 0.85)))
    lattice_tower(p, 0, 0, 0.04, 0.015, 0.04, 0.3, STEEL, levels=4)
    # a tilted dish on top
    with p.at(0, 0.31, 0, 0.6):
        rings = [[(0.012 + 0.015 * t, math.sin(i * math.tau / 12) * 0.06 * t, math.cos(i * math.tau / 12) * 0.06 * t)
                  for i in range(12)] for t in (0.15, 0.6, 1.0)]
        p.d.loft(rings, PAINT, WHITE, cap0=True, cap1=False)
        p.d.tube((0.0, 0.0, 0.0), (0.05, 0.0, 0.0), 0.004, METAL, STEEL, n=6)
    p.d.cylinder(0, 0, 0.004, 0.004, 0.3, 0.36, METAL, STEEL, n=6)
    p.d.cylinder(0, 0, 0.006, 0.006, 0.36, 0.37, GLOW, srgb(0xFF4A3A), n=6)
    return p


def sea_air_defense():
    return [gun_barge(), missile_barge(), radar_tower()]


# --- sea fort (energy shield) -----------------------------------------------------------------------------------------

PYLON_R = 0.56


def pylon(name, x, z):
    """A slim white pylon on a dark float, teal light strips and a glowing crown."""
    p = Part(name, x, z, seed=71)
    p.d.cylinder(0, 0, 0.055, 0.055, -0.04, 0.025, PAINT, srgb(0x2E3236), n=12, top=(PAINT, srgb(0x3A3F44)))
    p.m.cylinder(0, 0, 0.04, 0.024, 0.025, 0.24, PAINT, WHITE, n=8, caps=False)
    for a in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
        with p.at(0, 0, 0, a):
            p.d.box(-0.006, 0.006, 0.06, 0.2, 0.032 - 0.004 - 0.012 * 0.5, 0.036, GLOW, TEAL)
    p.d.cylinder(0, 0, 0.028, 0.028, 0.24, 0.255, METAL, STEEL, n=8)
    p.d.cylinder(0, 0, 0.02, 0.016, 0.255, 0.3, GLOW, TEAL, n=8)
    p.d.cylinder(0, 0, 0.022, 0.0, 0.3, 0.32, METAL, STEEL, n=8)
    return p


def generator():
    p = Part("generator", 0.0, -0.02, seed=73)
    r = 0.15
    pontoon_ring(p, 0, 0, r + 0.02)
    p.m.cylinder(0, 0, r, r * 0.95, 0.03, 0.07, PAINT, WHITE, n=16, top=(PAINT, PALE))
    p.d.cylinder(0, 0, r + 0.004, r + 0.004, 0.045, 0.055, PAINT, YELLOW, n=16, caps=False)
    p.d.cylinder(0, 0, 0.07, 0.07, 0.07, 0.17, GLASS, TEAL_GLASS, n=12, caps=False)
    p.d.cylinder(0, 0, 0.04, 0.04, 0.07, 0.16, GLOW, TEAL, n=10)
    for i in range(6):
        a = i * math.tau / 6
        p.d.bar((math.cos(a) * 0.072, 0.07, math.sin(a) * 0.072), (math.cos(a) * 0.072, 0.17, math.sin(a) * 0.072),
                0.008, PAINT, WHITE)
    p.d.cylinder(0, 0, 0.085, 0.05, 0.17, 0.2, PAINT, WHITE, n=12)
    p.d.cylinder(0, 0, 0.004, 0.004, 0.2, 0.27, METAL, STEEL, n=6)
    # catwalk arms toward three of the pylons
    for i in range(3):
        a = math.pi / 6 + i * math.tau / 3
        with p.at(0, 0, 0, -a):
            p.d.box(r - 0.01, PYLON_R - 0.06, 0.06, 0.07, -0.012, 0.012, METAL, STEEL)
            p.d.box(r - 0.01, PYLON_R - 0.06, 0.08, 0.084, 0.012, 0.015, METAL, STEEL)
    return p


def shield_ring():
    """Pipes joining the pylons at mid height, and a faint glowing band between them."""
    p = Part("shield", 0.0, 0.0, seed=79)
    pts = [(math.cos(math.pi / 6 + i * math.tau / 6) * PYLON_R, math.sin(math.pi / 6 + i * math.tau / 6) * PYLON_R)
           for i in range(6)]
    for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
        p.d.tube((ax, 0.12, az), (bx, 0.12, bz), 0.008, PAINT, PALE, n=6)
        p.d.tube((ax, 0.22, az), (bx, 0.22, bz), 0.003, GLOW, TEAL, n=4)
    return p


def sea_fort():
    parts = []
    for i in range(6):
        a = math.pi / 6 + i * math.tau / 6
        parts.append(pylon(f"pylon_{i}", math.cos(a) * PYLON_R, math.sin(a) * PYLON_R))
    parts.append(generator())
    parts.append(shield_ring())
    return parts


# --- submerged town ------------------------------------------------------------------------------------------------

def glass_dome(name, x, z, r, seed, towers=()):
    """A glass dome on a white rim just above the water, with little white blocks and green inside it."""
    p = Part(name, x, z, seed=seed)
    rng = random.Random(seed)
    p.m.cylinder(0, 0, r + 0.012, r + 0.012, -0.06, 0.02, PAINT, WHITE, n=18, top=(PAINT, srgb(0x6E9A5A)))
    p.d.cylinder(0, 0, r + 0.014, r + 0.014, 0.0, 0.01, GLASS, PANE, n=18, caps=False)
    for _ in range(5):
        bx, bz = rng.uniform(-r * 0.5, r * 0.5), rng.uniform(-r * 0.5, r * 0.5)
        bh = rng.uniform(0.02, 0.05)
        p.d.box(bx - 0.014, bx + 0.014, 0.02, 0.02 + bh, bz - 0.012, bz + 0.012, PAINT, WHITE, top=(PAINT, PALE))
    for tx, tz, th in towers:
        p.d.box(tx - 0.012, tx + 0.012, 0.02, th, tz - 0.012, tz + 0.012, PAINT, WHITE, top=(PAINT, PALE))
    rings = [(r * math.cos(t), 0.02 + r * 0.85 * math.sin(t)) for t in (0.0, 0.5, 0.95, 1.3)]
    p.d.loft([[(math.cos(i * math.tau / 18) * rr, y, math.sin(i * math.tau / 18) * rr) for i in range(18)]
              for rr, y in rings], GLASS, srgb(0x6FAAB4), cap0=False, cap1=True)
    for i in range(6):
        a = i * math.tau / 6
        for (ra, ya), (rb, yb) in zip(rings, rings[1:]):
            p.d.bar((math.cos(a) * (ra + 0.002), ya, math.sin(a) * (ra + 0.002)),
                    (math.cos(a) * (rb + 0.002), yb, math.sin(a) * (rb + 0.002)), 0.005, PAINT, WHITE)
    p.d.cylinder(0, 0, 0.012, 0.008, rings[-1][1] - 0.004, rings[-1][1] + 0.02, PAINT, WHITE, n=8)
    return p


def city_tower(name, x, z, h, r, seed):
    p = Part(name, x, z, seed=seed)
    p.m.cylinder(0, 0, r * 1.5, r * 1.5, -0.12, 0.03, PAINT, WHITE, n=12, top=(PAINT, PALE))
    p.m.cylinder(0, 0, r, r * 0.9, 0.03, h, PAINT, WHITE, n=12, caps=False)
    for a in (0.0, 2.1, 4.2):
        with p.at(0, 0, 0, a):
            p.opening("+z", -r * 0.45, r * 0.45, 0.06, h - 0.04, 0.008, back=(GLASS, TEAL_GLASS), reveal=(PAINT, PALE),
                      at=r * 0.93)
    p.d.cylinder(0, 0, r * 1.15, r * 1.15, h, h + 0.016, PAINT, PALE, n=12)
    p.d.cylinder(0, 0, r * 0.6, r * 0.3, h + 0.016, h + 0.05, PAINT, WHITE, n=12)
    p.d.cylinder(0, 0, 0.003, 0.003, h + 0.05, h + 0.1, METAL, STEEL, n=6)
    p.d.cylinder(0, 0, 0.006, 0.006, h + 0.1, h + 0.11, GLOW, TEAL, n=6)
    return p


def landing_deck(name, x, z, yaw):
    p = Part(name, x, z, yaw, seed=83)
    w, d = 0.2, 0.14
    p.m.box(-w / 2, w / 2, -0.05, 0.025, -d / 2, d / 2, PAINT, srgb(0xD8D4C8), bevel=0.004,
            top=(PAINT, srgb(0x9EA4A8)))
    p.d.box(-w / 2 + 0.015, w / 2 - 0.015, 0.025, 0.026, -d / 2 + 0.015, d / 2 - 0.015, PAINT, YELLOW)
    p.d.box(-w / 2 + 0.02, w / 2 - 0.02, 0.026, 0.027, -d / 2 + 0.02, d / 2 - 0.02, PAINT, srgb(0x9EA4A8))
    p.d.box(-0.004, 0.004, 0.027, 0.028, -0.03, 0.03, PAINT, YELLOW)
    p.d.box(-0.03, 0.03, 0.027, 0.028, -0.004, 0.004, PAINT, YELLOW)
    return p


def tubes(links):
    """Glass tubes on white rings joining the domes and towers, just above the water."""
    p = Part("tubes", 0.0, 0.0, seed=89)
    for (ax, az), (bx, bz) in links:
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz)
        ux, uz = dx / L, dz / L
        a = (ax + ux * 0.08, 0.04, az + uz * 0.08)
        b = (bx - ux * 0.08, 0.04, bz - uz * 0.08)
        p.d.tube(a, b, 0.02, GLASS, srgb(0x6FAAB4), n=8, caps=False)
        k = max(2, int(L / 0.08))
        for i in range(k + 1):
            t = i / k
            c = tuple(a[j] + (b[j] - a[j]) * t for j in range(3))
            p.d.tube((c[0] - ux * 0.005, c[1], c[2] - uz * 0.005), (c[0] + ux * 0.005, c[1], c[2] + uz * 0.005), 0.023,
                     PAINT, WHITE, n=8)
    return p


def submerged_town():
    spots = {
        "dome_a": (-0.34, -0.28), "dome_b": (0.4, -0.22), "dome_c": (-0.4, 0.34),
        "tower_a": (0.02, -0.5), "tower_b": (0.52, 0.22), "deck": (0.16, 0.44),
    }
    links = [(spots["dome_a"], spots["tower_a"]), (spots["tower_a"], spots["dome_b"]),
             (spots["dome_b"], spots["tower_b"]), (spots["tower_b"], spots["deck"]),
             (spots["dome_a"], spots["dome_c"])]
    return [
        glass_dome("dome_a", *spots["dome_a"], 0.15, 97, towers=((0.04, -0.03, 0.12),)),
        glass_dome("dome_b", *spots["dome_b"], 0.11, 101),
        glass_dome("dome_c", *spots["dome_c"], 0.095, 103),
        city_tower("tower_a", *spots["tower_a"], 0.4, 0.04, 107),
        city_tower("tower_b", *spots["tower_b"], 0.3, 0.034, 109),
        landing_deck("deck", *spots["deck"], 0.3),
        tubes(links),
    ]


WATER = {"water": True}

MODELS = {
    "improvement_improvement_fishing_boats": (fishing_boats, "tile", WATER),
    "improvement_improvement_whaling_boats": (whaling_boats, "tile", WATER),
    "improvement_improvement_offshore_platform": (offshore_platform, "tile", WATER),
    "improvement_improvement_extraction_facility": (extraction_facility, "tile", WATER),
    "improvement_improvement_sea_air_defense": (sea_air_defense, "tile", WATER),
    # In disrepair its shield is down and two pylons are gone.
    "improvement_improvement_sea_fort": (sea_fort, "tile", {**WATER, "ruin": "shield,pylon_1,pylon_4"}),
    "improvement_improvement_submerged_town": (submerged_town, "tile", WATER),
}
