"""Faceted stealth fighter: flat-panelled wedge, angled canopy, small swept wings, two canted fins, octagonal exhaust."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("f117", (0.92, 0.39, 1.1)))  # the built model's extents
Y = .09
# (z, half width, half top width, top, shoulder, bottom)
SECTIONS = [(.59, .026, .010, .000, -.006, -.022), (.46, .070, .022, .036, .020, -.040), (.30, .118, .042, .070, .040, -.055),
            (.10, .160, .068, .100, .056, -.066), (-.08, .188, .085, .108, .062, -.070), (-.26, .176, .085, .104, .062, -.070),
            (-.42, .128, .070, .092, .058, -.052)]


def section(s):
    z, w, tw, top, sh, bot = s
    half = [(tw, top), (w * .72, sh), (w, -.004), (w * .74, bot * .72), (w * .36, bot)]
    pts = [V(0, Y + top + (.004 if tw > .01 else 0), z)] + [V(x, Y + y, z) for x, y in half]
    pts += [V(0, Y + bot, z)] + [V(-x, Y + y, z) for x, y in half[::-1]]
    return pts


rings = [section(s) for s in SECTIONS]
for i in range(len(rings) - 1):
    a, b = rings[i], rings[i + 1]
    for k in range(len(a)):
        j = (k + 1) % len(a)
        q = [a[k], a[j], b[j], b[k]]
        out = sum(q) / 4 - V(0, Y, sum(q)[2] / 4)
        low = out[1] < -.02
        cell = "shade" if low else ("cream" if (k in (1, 10) and i in (0, 3)) else "white")
        face(ship, cell, q, out, rivets=i in (2, 4) and k in (1, 10))
face(ship, "grey", rings[0], V(0, 0, 1), w=.002)
face(ship, "iron", rings[-1], V(0, 0, -1))


def top_at(z, x, lift=.004):
    """A point on the upper skin."""
    zs = [s[0] for s in SECTIONS][::-1]
    pick = lambda k: float(np.interp(z, zs, [s[k] for s in SECTIONS][::-1]))
    w, tw, top, sh = pick(1), pick(2), pick(3), pick(4)
    y = float(np.interp(abs(x), [0, tw, w * .72, w], [top + .004, top, sh, -.004]))
    return V(x, Y + y + lift, z)


def decal(cell, corners, lift=.005, w=.003):
    face(ship, cell, [top_at(z, x, lift) for x, z in corners], V(0, 1, 0), w=w)


# the yellow line down the nose and round the canopy, hatches and vents
for s in (1, -1):
    for z0, z1, x0, x1 in ((.56, .46, .016, .046), (.46, .30, .046, .080), (.30, .16, .080, .082), (.16, .05, .082, .070)):
        line(ship, [top_at(z0, s * x0), top_at((z0 + z1) / 2, s * (x0 + x1) / 2), top_at(z1, s * x1)], .0075, "yellow")
    for x, z in ((.125, .03), (.135, -.08), (.130, -.19)):
        decal("orange", [(s * (x - .020), z + .034), (s * (x + .002), z + .026), (s * (x + .008), z - .036), (s * (x - .014), z - .028)])
    decal("grey", [(s * .03, -.13), (s * .075, -.13), (s * .075, -.25), (s * .03, -.25)], .004)
    decal("cream", [(s * .02, -.28), (s * .07, -.28), (s * .065, -.38), (s * .02, -.38)], .006)
    decal("grey", [(s * .03, .50), (s * .05, .43), (s * .012, .43), (s * .010, .50)])
    for z in (-.02, -.12, -.22, -.32):
        bolt(ship, top_at(z, s * .09, 0), (s * .2, 1, 0), .006)
decal("grey", [(-.022, -.02), (.022, -.02), (.022, -.26), (-.022, -.26)], .007)
decal("iron", [(-.006, -.06), (.006, -.06), (.006, -.20), (-.006, -.20)], .010)

# canopy: flat panes on a peaked frame
sill = [(.000, .34), (.050, .25), (.064, .10), (.048, .03)]
ridge = [V(0, Y + .098, .28), V(0, Y + .150, .17), V(0, Y + .138, .06)]
for s in (1, -1):
    p = [top_at(z, s * x, .006) for x, z in sill]
    panes = [[p[0], p[1], ridge[0]], [p[1], p[2], ridge[1], ridge[0]], [p[2], p[3], ridge[2], ridge[1]]]
    for pane in panes:
        face(ship, "glass", pane, V(s, .9, .2), w=.004, seam=.6)
        line(ship, pane + pane[:1], .0045, "iron")
    line(ship, p, .007, "yellow")
face(ship, "white", [ridge[2], top_at(.03, .048, .006), top_at(-.05, .02, .004), top_at(-.05, -.02, .004),
                     top_at(.03, -.048, .006)], V(0, 1, -.3))
line(ship, [top_at(.34, 0, .006), ridge[0], ridge[1], ridge[2]], .0045, "steel")

# exhaust
octa = lambda r, z: [V(r * math.cos(TAU * (k + .5) / 8) * 1.25, Y + .018 + r * math.sin(TAU * (k + .5) / 8), z) for k in range(8)]
for r0, z0, r1, z1, cell in ((.070, -.42, .082, -.44, "orange"), (.082, -.44, .080, -.50, "dark"), (.080, -.50, .062, -.505, "iron"),
                             (.062, -.505, .050, -.46, "dark")):
    a, b = octa(r0, z0), octa(r1, z1)
    for k in range(8):
        j = (k + 1) % 8
        mid = (a[k] + a[j] + b[j] + b[k]) / 4
        face(ship, cell, [a[k], a[j], b[j], b[k]], (mid - V(0, Y + .018, mid[2])) * (-1 if z1 > z0 else 1) + V(0, 0, -.02))
oriented(ship, "glow", octa(.050, -.46), V(0, 0, -1))

# wings
for s in (1, -1):
    def at(x, z):
        return V(s * x, Y + .004 - (x - .15) * .03, z)

    strips = [("blue", .15, .25), ("blue", .25, .35), ("blue", .35, .415), ("yellow", .415, .455)]
    lead = lambda x: float(np.interp(x, [.15, .455], [.015, -.235]))
    trail = lambda x: float(np.interp(x, [.15, .455], [-.285, -.310]))
    for cell, x0, x1 in strips:
        mid0, mid1 = lead(x0) * .45 + trail(x0) * .55, lead(x1) * .45 + trail(x1) * .55
        for z00, z01, z10, z11 in ((lead(x0), lead(x1), mid0, mid1), (mid0, mid1, trail(x0), trail(x1))):
            plate(ship, cell, [at(x0, z00), at(x1, z01), at(x1, z11), at(x0, z10)], V(0, .016, 0), under="shade")
    line(ship, [at(.15, .018), at(.455, -.235)], .0065, "blue")
    line(ship, [at(.17, -.222), at(.40, -.262)], .0022, "iron")
    for x, z in ((.23, -.15), (.33, -.23)):
        bolt(ship, at(x, z), V(0, 1, 0), .007)

# canted fins
for s in (1, -1):
    root = V(s * .075, Y + .090, 0)
    up = unit(V(s * .52, .85, 0))
    side = unit(V(s * .85, -.52, 0))
    at = lambda h, z: root + up * h + V(0, 0, z)
    lead = lambda h: float(np.interp(h, [0, .27], [-.16, -.335]))
    trail = lambda h: float(np.interp(h, [0, .27], [-.385, -.415]))
    for cell, h0, h1 in (("blue", 0, .12), ("blue", .12, .232), ("yellow", .232, .27)):
        e0, e1 = lead(h0) - .022, lead(h1) - .018
        for c, z00, z01, z10, z11 in (("grey", lead(h0), lead(h1), e0, e1), (cell, e0, e1, trail(h0), trail(h1))):
            c = "yellow" if cell == "yellow" else c
            plate(ship, c, [at(h0, z00) + side * .006, at(h1, z01) + side * .006, at(h1, z11) + side * .006,
                            at(h0, z10) + side * .006], side * .012)
ship.exhaust("shimmer", V(0, Y + .018, -.50), .070, .45)
write(ship, "f117")
