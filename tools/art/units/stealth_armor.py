"""Stealth armour: a tortoise. A domed shell of pale hexagonal plates, a faceted owner-colour hood over its front with a
thin low gun, and four small armoured track pods under the corners."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, across_p, barrel, block, bolt, box, curved, cyl, flat, loft, plate,  # noqa: E402
                       round_bar, track, unit, wheel, write)
from panel_plates import hold  # noqa: E402

TAU = math.tau
hold("stealth_armor", (1.035, .539, 1.681), seams=True)  # the built model's extents: the mech's rivets and no heavier seams
ship = Ship()

A, B = .400, .625  # the shell's half width and half length
BASE, HIGH = .155, .345
BACK = .110  # where the hood begins

# ---------------------------------------------------------------------- four track pods
for n, (side, z) in enumerate(((1, .325), (-1, .325), (1, -.330), (-1, -.330)), 1):
    x = side * .405
    za, zb = z - .110, z + .110
    track(ship, f"track_{n}", x, .125, [(za, .064, .048), (zb, .064, .048)], thick=.016, step=.033)
    for k, wz in enumerate((za, zb)):
        wheel(ship, f"wheel_{(n - 1) * 2 + k + 1}", x + side * .012, .064, wz, .048, .10, side, face="gun",
              hub="steel", sides=10)
    # the armoured housing saddling the belt, its own part so that the game can tilt the whole carriage
    ship.part(f"carriage_{n}", pivot=(x, .064, z))
    profile = [(z - .130, .085), (z - .095, .070), (z + .095, .070), (z + .130, .085), (z + .130, .145),
               (z + .095, .182), (z - .095, .182), (z - .130, .145)]
    across(ship, "paint", profile, x + side * .064, x + side * .090, shade=.45)
    across_p(ship, "paint", profile, x + side * .064, x + side * .090, width=.009, lift=.0025)
    top = [(z - .132, .128), (z + .132, .128), (z + .132, .146), (z + .095, .186), (z - .095, .186), (z - .132, .146)]
    across(ship, "light", top, x - side * .075, x + side * .068, shade=.45)
    across_p(ship, "light", top, x - side * .075, x + side * .068, width=.009, lift=.0025)
    # its yellow rim at both ends and along the foot
    for end in (-1, 1):
        cyl(ship, "yellow", (x - side * .076, .130, z + end * .134), (x + side * .092, .130, z + end * .134), .009, 6)
    cyl(ship, "yellow", (x + side * .090, .074, z - .11), (x + side * .090, .074, z + .11), .008, 6)
    box(ship, "cream", (x - side * .008, .190, z), (.095, .012, .135))
    box(ship, "yellow", (x - side * .010, .203, z - .02), (.078, .024, .032))
    box(ship, "amber", (x - side * .010, .218, z - .02), (.034, .012, .036))
    for dz in (-.035, .045):
        box(ship, "orange", (x + side * .094, .118, z + dz), (.008, .024, .034))
    for dz in (-.095, .095):
        for y in (.094, .150):
            bolt(ship, (x + side * .090, y, z + dz), (side, 0, 0), .009)
    # the arm into the belly
    ship.part("hull")
    cyl(ship, "gun", (side * .15, .15, z * .9), (x - side * .06, .10, z), .038, 8)

# the pods stand large under the shell: each grown about its own foot
GROW = 1.14


def grown(p):
    c = np.stack([np.where(p[..., 0] > 0, .402, -.402), np.zeros(p.shape[:-1]),
                  np.where(p[..., 2] > 0, .330, -.335)], -1)
    return c + (p - c) * GROW


for part, surfaces in ship.parts.items():
    for store in surfaces.values():
        store[0] = [grown(p) for p in store[0]]
    if part in ship.pivots:
        ship.pivots[part] = grown(ship.pivots[part])


# ---------------------------------------------------------------------- the shell
def surf(x, z, lift=0.0):
    r2 = min((x / A) ** 2 + (z / B) ** 2, 1.0)
    y = BASE + HIGH * (1 - r2) ** .60
    p = V(x, y, z)
    n = unit(V(x / A ** 2 * .5, max(1 - r2, .08) / HIGH * 1.6, z / B ** 2 * .5))
    return p + n * lift


def rim(k, scale=1.0):
    t = TAU * k / 28
    return (A * scale * math.cos(t), B * scale * math.sin(t))


# the dark joint layer under the plates, and the belly
radii = [1.0, .93, .80, .62, .42, .20, .001]
def under(x, z):
    """The joint layer stops where the hood takes over."""
    return surf(x, min(z, BACK + .03), lift=-.004)


rings = [[under(*rim(k, f)) for k in range(28)] for f in radii]
loft(ship, "steel", rings, top=False)
low = [V(x, BASE - .055, min(z, .45)) for x, z in (rim(k, .80) for k in range(28))]
loft(ship, "gun", [low, rings[0]], top=False, bottom=True)
for k in range(28):
    a, b = surf(*rim(k)), surf(*rim(k + 1))
    if (a[2] + b[2]) / 2 < BACK:
        ship.tube("yellow", [a, b], .010, 5)


def hood_edge(x):
    """The z where the hood begins: an all but straight cut across the dome, a little forward at the flanks."""
    return BACK + .030 * min(abs(x) / A, 1) ** 2


def clip(poly, inside, cross):
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        a, b = inside(p), inside(q)
        if a >= 0:
            out.append(p)
        if (a >= 0) != (b >= 0):
            out.append(p + (q - p) * (a / (a - b)))
    return out


SIZE = .134
outline = [np.array(rim(k, .975)) for k in range(28)]
for col in range(-5, 6):
    for row in range(-7, 8):
        centre = np.array((col * SIZE * 1.5, (row + (col % 2) * .5) * SIZE * math.sqrt(3)))
        centre[1] -= .03
        poly = [centre + np.array((math.cos(TAU * k / 6), math.sin(TAU * k / 6))) * SIZE * .935 for k in range(6)]
        for i in range(28):
            p, q = outline[i], outline[(i + 1) % 28]
            e = q - p
            poly = clip(poly, lambda v, p=p, e=e: e[0] * (v[1] - p[1]) - e[1] * (v[0] - p[0]), None)
            if not poly:
                break
        if poly:
            poly = clip(poly, lambda v: hood_edge(v[0]) - .008 - v[1], None)
        if len(poly) < 3:
            continue
        mid = sum(poly) / len(poly)
        area = abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                       for i in range(len(poly)))) / 2
        if area < .0016:
            continue
        cell = ("cream", "cream", "cream", "light", "cream")[(col * 3 + row * 2) % 5]
        # each plate is flat: its corners dropped on to the plane that touches the dome at its middle
        heart = surf(*mid, lift=.015)
        out = unit(surf(*mid, lift=1.0) - surf(*mid))
        top = [surf(*p, lift=.012) for p in poly]
        top = [p - out * np.dot(p - heart, out) * .8 for p in top]
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            a, b = surf(*poly[i], lift=-.003), surf(*poly[j], lift=-.003)
            flat(ship, cell, [a, b, top[j], top[i]], (top[i] + top[j]) / 2 - heart, shade=.45)
        plate(ship, cell, top, out, width=.019, lift=.005, seam=.006)
        centre_point = sum(top) / len(top)
        for i in range(0, len(poly), 2):
            bolt(ship, top[i] + (centre_point - top[i]) * .24 + out * .006, out, .0075, "steel")

# ---------------------------------------------------------------------- the hood
# a faceted owner-colour cap: one arched ridge panel down the middle, a long panel falling away each side of it, and two
# upright panels under each of those. Lines are given as (s, value) from the back edge (0) to the nose (1).
S = (0.0, .28, .55, .80, 1.0)


def line(points, s):
    return float(np.interp(s, S, points))


def spline(points, s):
    """A smooth curve through the values at S."""
    i = max(min(int(np.searchsorted(S, s, side="right")) - 1, len(S) - 2), 0)
    h = S[i + 1] - S[i]
    t = (s - S[i]) / h

    def slope(k):
        a, b = max(k - 1, 0), min(k + 1, len(S) - 1)
        return (points[b] - points[a]) / (S[b] - S[a])

    t2, t3 = t * t, t * t * t
    return float((2 * t3 - 3 * t2 + 1) * points[i] + (t3 - 2 * t2 + t) * h * slope(i)
                 + (-2 * t3 + 3 * t2) * points[i + 1] + (t3 - t2) * h * slope(i + 1))


RIDGE_Z = (BACK - .015, .245, .385, .505, .590)
RIDGE_Y = (.528, .505, .455, .378, .292)
RIDGE_W = (.135, .128, .112, .088, .064)
CREASE = ((.345, .312, .262, .205, .150), (.385, .366, .330, .292, .258), (BACK + .010, .255, .390, .505, .590))
FOOT = ((.375, .340, .290, .228, .160), (.180, .170, .160, .150, .148), (BACK + .030, .285, .425, .535, .595))


def ridge(u, s):
    """u across the ridge panel, -1..1."""
    return V(u * spline(RIDGE_W, s), spline(RIDGE_Y, s) - .022 * u * u, spline(RIDGE_Z, s))


def crease(side, s):
    return V(side * line(CREASE[0], s), line(CREASE[1], s), line(CREASE[2], s))


def foot(side, s):
    return V(side * line(FOOT[0], s), line(FOOT[1], s), line(FOOT[2], s))


INSIDE = V(0, .15, .30)
curved(ship, "blue", ridge, (-1, 1), (0, 1), INSIDE, nu=6, nv=10, width=.020, seam=.007, lift=.006, rivets=.105,
       rivet=.0075)
for side in (1, -1):
    # the ridge panel's chamfer, down to the side panels
    def chamfer(u, s, side=side):
        a = ridge(side, s)
        return a + V(side * .016, -.020, 0) * u

    curved(ship, "blue", chamfer, (0, 1), (0, 1), INSIDE, nu=2, nv=10, width=.004, seam=.002, edges=(0, 0, 1, 1))
    def flank(u, s, side=side):
        a = chamfer(1, s)
        return a + (crease(side, s) - a) * u

    for s0, s1, first, last in ((0, .55, 1, 0), (.55, 1.0, 0, 1)):
        curved(ship, "blue", flank, (0, 1), (s0, s1), INSIDE, nu=3, nv=5, width=.018, seam=.006, lift=.005,
               edges=(1, 1, first, last), rivets=.11, rivet=.0072)
    for s0, s1 in ((0.0, .28), (.28, .55), (.55, .80), (.80, 1.0)):
        q = [p - V(side * .006, .003, 0) for p in (foot(side, s0), foot(side, s1), crease(side, s1), crease(side, s0))]
        for tri in ((0, 1, 2), (0, 2, 3)):
            flat(ship, "blue", [q[t] for t in tri], V(side, .2, .2), shade=.4)
    for s0, s1 in ((0.0, .55), (.55, 1.0)):
        q = [foot(side, s0), foot(side, s1), crease(side, s1), crease(side, s0)]
        plate(ship, "blue", q, V(side, .2, .2), width=.018, lift=.006, seam=.006, rivets=.10, rivet=.0075)
    # the yellow strip along the foot and the dark skirt under it
    ship.tube("yellow", [foot(side, s) + V(side * .010, .006, .004) for s in (.06, .28, .55, .80, .93)], .012, 6,
              (True, True))
    for s0, s1 in ((0.0, .28), (.28, .55), (.55, .80), (.80, 1.0)):
        a, b = foot(side, s0), foot(side, s1)
        la, lb = V(a[0] * .86, BASE - .055, a[2] * .93), V(b[0] * .86, BASE - .055, b[2] * .93)
        flat(ship, "steel", [la, lb, b, a], V(side, 0, .3))
# the nose, behind the gun, and the floor under it
nose = [ridge(1, 1), crease(1, 1), foot(1, 1), foot(-1, 1), crease(-1, 1), ridge(-1, 1), ridge(0, 1)]
for i in range(len(nose)):
    flat(ship, "steel", [V(0, .22, .590), nose[i], nose[(i + 1) % len(nose)]], V(0, 0, 1))
low_a, low_b = (V(sx * foot(1, 1)[0] * .86, BASE - .055, foot(1, 1)[2] * .93) for sx in (1, -1))
flat(ship, "steel", [low_a, foot(1, 1), foot(-1, 1), low_b], V(0, -.3, 1))
# the back edge: a grey lip closing the hood on to the shell
back = [foot(1, 0), crease(1, 0), ridge(1, 0), ridge(.5, 0), ridge(0, 0), ridge(-.5, 0), ridge(-1, 0), crease(-1, 0),
        foot(-1, 0)]
for a, b in zip(back[:-1], back[1:]):
    la, lb = (surf(p[0] * .97, p[2], lift=-.006) for p in (a, b))
    flat(ship, "steel", [la, lb, b, a], V(0, .2, -1))
ship.tube("steel", [p + V(0, .002, -.004) for p in back], .008, 5)

# orange vents and yellow fittings round the rim
for side in (1, -1):
    for z in (-.11, -.05):
        x = side * A * math.sqrt(1 - (z / B) ** 2)
        box(ship, "orange", (x, BASE + .022, z), (.022, .034, .048), yaw=side * -.12)
        for k in range(3):
            box(ship, "dark", (x + side * .012, BASE + .022, z - .014 + k * .014), (.004, .028, .005))
for x, z in ((.21, -.50), (-.21, -.50), (.0, -.605)):
    p = surf(x, z, .028)
    box(ship, "yellow", p, (.062, .040, .048))
    box(ship, "amber", p + V(0, .024, 0), (.040, .012, .030))
cyl(ship, "amber", (.07, BASE - .05, .555), (.07, BASE - .01, .575), .020, 8)

# ---------------------------------------------------------------------- the gun, low in the nose
Y = BASE + .055
NOSE = .600
box(ship, "light", (0, Y, NOSE + .005), (.125, .095, .075))
box(ship, "yellow", (0, Y + .052, NOSE + .010), (.095, .018, .060))
for x in (-.064, .064):
    box(ship, "yellow", (x, Y, NOSE + .020), (.016, .070, .050))
ship.part("barrel_1", pivot=(0, Y, NOSE + .035))
tip = barrel(ship, (0, Y, NOSE + .035), (0, -.02, 1),
          [("light", .000, .055, .040), ("yellow", .048, .068, .043), ("white", .065, .095, .028),
           ("gun", .095, .140, .022), ("gun", .135, .345, .0135), ("iron", .340, .390, .019)], sides=20, bore=.009)
ship.marker("muzzle_1", tip)

write(ship, "stealth_armor")
