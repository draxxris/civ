"""Hypersonic wedge: a flat faceted delta with a yellow leading edge, spine canopy, blue tip panels and a row of eight
ramp exhausts."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("scramjet", (0.9, 0.16, 1.09)))  # the built model's extents
Y = .05
# rows from nose to tail: (centre z, centre height, edge x, edge z, edge height)
ROWS = [(.62, .006, .004, .62, .004), (.36, .048, .108, .335, .014), (.12, .074, .210, .095, .018),
        (-.12, .086, .305, -.145, .020), (-.34, .076, .370, -.335, .020)]


def point(i, f, lift=0.0):
    """f runs 0 on the centre line to 1 at the edge; negative f mirrors."""
    cz, cy, ex, ez, ey = ROWS[i]
    s, f = math.copysign(1, f), abs(f)
    y = cy + (ey - cy) * f ** 1.5
    return V(s * ex * f, Y + y + lift, cz + (ez - cz) * f)


for s in (1, -1):
    for i in range(len(ROWS) - 1):
        for f0, f1, cell in ((0, .28, "white"), (.28, .68, "white"), (.68, .90, "cream"), (.90, 1.0, "yellow")):
            if i == 3 and cell == "yellow":
                cell = "white"
            q = [point(i, s * f0), point(i, s * f1), point(i + 1, s * f1), point(i + 1, s * f0)]
            face(ship, cell, q, V(0, 1, 0), w=.004, seam=.22)
        # the flat belly and the edge
        a, b = point(i, s), point(i + 1, s)
        low = V(0, -.022, 0)
        oriented(ship, "yellow" if i < 3 else "grey", [a, b, b + low, a + low], V(s, 0, .4))
        face(ship, "shade", [a + low, b + low, V(0, Y - .03, ROWS[i + 1][0]), V(0, Y - .03, ROWS[i][0])], V(0, -1, 0))
    # tail closure
    tail = [point(4, s * f) for f in (0, .28, .68, .90, 1.0)]
    face(ship, "iron", tail + [point(4, s) - V(0, .022, 0), V(0, Y - .03, ROWS[4][0])], V(0, 0, -1))


def surf(x, z, lift=.004):
    """A point of the upper skin over (x, z)."""
    lo, hi = 0.0, len(ROWS) - 1.0
    for _ in range(30):
        t = (lo + hi) / 2
        i = min(int(t), len(ROWS) - 2)
        u = t - i
        ex = ROWS[i][2] * (1 - u) + ROWS[i + 1][2] * u
        f = min(abs(x) / max(ex, 1e-4), 1)
        zc = ROWS[i][0] * (1 - u) + ROWS[i + 1][0] * u
        ze = ROWS[i][3] * (1 - u) + ROWS[i + 1][3] * u
        if zc + (ze - zc) * f > z:
            lo = t
        else:
            hi = t
    p = point(i, math.copysign(f, x)) * (1 - u) + point(i + 1, math.copysign(f, x)) * u
    return V(x, p[1] + lift, z)


def decal(cell, corners, lift=.007, w=.004):
    face(ship, cell, [surf(x, z, lift) for x, z in corners], V(0, 1, 0), w=w, seam=.2)


def disc(x, z, r, cell="grey", lift=.012):
    ring = [surf(x + r * math.cos(TAU * k / 12), z + r * math.sin(TAU * k / 12), lift) for k in range(12)]
    face(ship, cell, ring, V(0, 1, 0), w=r * .35, seam=.15)


for s in (1, -1):
    m = lambda pts: [(s * x, z) for x, z in pts]
    # the two large access plates
    decal("white", m([(.078, .10), (.165, .045), (.245, -.11), (.060, -.10)]), .010)
    decal("white", m([(.060, -.11), (.245, -.12), (.235, -.19), (.165, -.29), (.070, -.29)]), .009)
    decal("grey", m([(.050, .42), (.075, .37), (.060, .34), (.040, .39)]), .008)
    for x, z in ((.10, .075), (.20, -.13), (.11, -.24)):
        disc(s * x, z, .016)
    for x, z in ((.04, .40), (.13, .21), (.27, -.27), (.22, -.31), (.30, -.31)):
        bolt(ship, surf(s * x, z, .004), V(0, 1, 0), .006)
    # raised blue tip panels
    top = [(.235, -.035), (.335, -.105), (.435, -.335), (.300, -.365)]
    pts = [V(s * x, Y + .072 - max(x - .2, 0) * .10, z) for x, z in top]
    mids = [(pts[0] + pts[3]) / 2, (pts[1] + pts[2]) / 2]
    a, b = pts[0] + (pts[3] - pts[0]) * .34, pts[1] + (pts[2] - pts[1]) * .34
    for quad in ([pts[0], pts[1], b, a], [a, b, pts[2], pts[3]]):
        plate(ship, "blue", quad, V(0, .030, 0), w=.008)
    inner = [p * .72 + sum(pts) / 4 * .28 + V(0, .007, 0) for p in (a, b, pts[2], pts[3])]
    face(ship, "blue", inner, V(0, 1, 0), w=.005)
    line(ship, [pts[3] + V(0, -.012, -.008), pts[2] + V(0, -.012, -.008), pts[2] + V(s * .008, -.012, .06)], .011, "yellow")
    for p in ((.29, -.385), (.40, -.355)):
        rod(ship, (s * p[0], Y + .03, p[1] + .045), (s * p[0], Y + .03, p[1] - .02), .014, "orange", 8, .010)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", surf(s * .2, -.02))

# spine: a ridge of flat facets that carries the canopy
SPINE = [(.50, .010, .005), (.36, .030, .022), (.29, .046, .040), (.19, .050, .044), (.08, .046, .030), (-.08, .038, .024),
         (-.24, .020, .010)]


def spine(z, w, h):
    base = lambda x: surf(x, z, 0)
    return [base(w * 1.25) + V(0, -.004, 0), V(w * .62, base(0)[1] + h, z), V(-w * .62, base(0)[1] + h, z),
            base(-w * 1.25) + V(0, -.004, 0)]


rings = [spine(*s) for s in SPINE]
for i in range(len(rings) - 1):
    for k in range(3):
        q = [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
        glazed = i in (1, 2)
        cell = ("glass" if k != 1 else "sky") if glazed and not (i == 2 and k == 1) else ("white" if k == 1 else "grey")
        if i == 1 or (i == 2 and k != 1):
            cell = "blue"
        face(ship, cell, q, V((1 - k) * 1.0, .8, 0), w=.0045, seam=.18)
        if glazed:
            line(ship, q + q[:1], .0036, "white")
face(ship, "grey", rings[-1], V(0, .3, -1))

# eight ramp exhausts under an overhanging lip
z0, z1 = -.34, -.47
face(ship, "grey", [V(-.27, Y + .050, z0 + .03), V(.27, Y + .050, z0 + .03), V(.235, Y + .058, z0 - .03),
                    V(-.235, Y + .058, z0 - .03)], V(0, 1, -.2))
for k in range(8):
    x = -.231 + k * .066
    cell = "white" if k % 2 == 0 else "iron"
    drop = .0 if 1 < k < 6 else -.006
    f = [V(x - .029, Y + .046 + drop, z0), V(x + .029, Y + .046 + drop, z0), V(x + .029, Y - .024, z0), V(x - .029, Y - .024, z0)]
    mid = [V(x - .029, Y + .040 + drop, -.405), V(x + .029, Y + .040 + drop, -.405), V(x + .029, Y - .030, -.405),
           V(x - .029, Y - .030, -.405)]
    b = [V(x - .019, Y + .014 + drop, z1), V(x + .019, Y + .014 + drop, z1), V(x + .019, Y - .008, z1),
         V(x - .019, Y - .008, z1)]
    for r0, r1, c in ((f, mid, cell), (mid, b, cell)):
        for i in range(4):
            j = (i + 1) % 4
            q = [r0[i], r0[j], r1[j], r1[i]]
            face(ship, c, q, sum(q) / 4 - V(x, Y + .006, sum(q)[2] / 4), w=.0035)
    face(ship, "dark", b, V(0, 0, -1), w=.004)
    rod(ship, (x, Y - .034, z0), (x, Y - .040, -.44), .016, "orange", 6, .010)
for k in range(8):
    ship.exhaust("plume", V(-.231 + k * .066, Y + .003, -.47), .017, .36)
write(ship, "scramjet")
