"""The panzer: a light hull with sloped owner-colour flanks over five big road wheels, a faceted turret with owner-colour
cheek plates, and a long gun ending in a slotted muzzle brake."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, across_p, barrel, block, bolt, bolts, box, cyl, lathe, plate, round_bar, shell, split, stud, octagon, flat, gun, loft, mirrored, panel, ring_at, track, unit,  # noqa: E402
                       wheel, write)
from panel_plates import hold  # noqa: E402

TAU = math.tau
hold("german_panzer", (.707, .609, 1.694), seams=True)  # the built model's extents: the mech's rivets and no heavier seams
ship = Ship()
ship.part("hull")

TX = .255
for side, name in ((1, "track_left"), (-1, "track_right")):
    x = side * TX
    # the front sprocket is smaller and sits low, so the belt passes under the sloped nose and its flap
    track(ship, name, x, .11, [(-.485, .125, .070), (-.34, .093, .093), (.34, .093, .093), (.482, .116, .056)],
          thick=.017, step=.034)
    base = 0 if side > 0 else 7
    xw = x + side * .030
    wheel(ship, f"wheel_{base + 1}", xw, .125, -.485, .068, .085, side, teeth=14, face="steel", hub="yellow")
    for k, z in enumerate((-.34, -.17, 0.0, .17, .34)):
        wheel(ship, f"wheel_{base + 2 + k}", xw, .093, z, .090, .085, side, face="paint", hub="yellow", lugs=6)
    wheel(ship, f"wheel_{base + 7}", xw, .116, .482, .055, .085, side, teeth=14, face="steel", hub="yellow")
    box(ship, "gun", (side * .19, .13, 0), (.03, .07, .86))

# belly and nose
across(ship, "paint", [(-.47, .15), (-.42, .07), (.42, .07), (.52, .17), (.45, .22), (-.47, .22)], -.195, .195)
# the plate under the nose, between the belts
plate(ship, "paint", [V(-.19, .07, .42), V(.19, .07, .42), V(.19, .17, .52), V(-.19, .17, .52)], V(0, -1, 1), width=.012,
      rivets=1)

# upper hull: a deck with flanks sloping down over the tracks
DECK = .318
for side in (1, -1):
    pass


def section(z, half_low, half_high, low, high):
    return [V(-half_low, low, z), V(half_low, low, z), V(half_high, high, z), V(-half_high, high, z)]


HULL = [(-.34, .318, .225, .205, DECK), (.20, .318, .225, .205, DECK), (.38, .318, .205, .205, DECK),
        (.53, .300, .200, .195, .222)]
loft(ship, "paint", [section(*s) for s in HULL], top=True, bottom=True, shade=.4)
# deck plates and flank plates, each on its own
for (za, la, ha, ya, da), (zb, lb, hb, yb, db) in zip(HULL, HULL[1:]):
    plate(ship, "paint", [V(-ha, da, za), V(ha, da, za), V(hb, db, zb), V(-hb, db, zb)], V(0, 1, 0), width=.014, rivets=1)
    for side in (1, -1):
        plate(ship, "paint", [V(side * la, ya, za), V(side * lb, yb, zb), V(side * hb, db, zb), V(side * ha, da, za)],
              V(side, 1, 0), width=.012, rivets=1)


def flank(side, z, v, out=.004):
    """A point of the sloped flank, v from its foot to its top."""
    zs = [h[0] for h in HULL]
    lo, hi, y0, y1 = (float(np.interp(z, zs, [h[i] for h in HULL])) for i in (1, 2, 3, 4))
    return V(side * (lo + (hi - lo) * v + out * .7), y0 + (y1 - y0) * v + out * .7, z)


for side in (1, -1):
    # the owner-colour flank plate, in three lengths, its ends slanted
    for za, zb in (((-.315, -.215), (.195, .195)), ((.205, .205), (.378, .350))):
        q = [flank(side, za[0], .10, .007), flank(side, zb[0], .10, .007), flank(side, zb[1], .90, .007),
             flank(side, za[1], .90, .007)]
        plate(ship, "blue", q, V(side, 1, 0), width=.016, lift=.006, rivets=.05)
    # trim along its foot
    for za, zb in ((-.34, .20), (.20, .38), (.38, .53)):
        cyl(ship, "amber", flank(side, za, 0, .006), flank(side, zb, 0, .006), .0085, 6)
    # rear fender and front flap
    across_p(ship, "paint", [(-.53, .205), (-.34, .205), (-.34, .232), (-.53, .232)], side * .195, side * .322,
             width=.010, lift=.002)
    across(ship, "paint", [(-.585, .150), (-.53, .205), (-.53, .232), (-.597, .166)], side * .195, side * .322)
    cyl(ship, "amber", (side * .196, .157, -.595), (side * .322, .157, -.595), .011, 6)
    across(ship, "paint", [(.53, .200), (.575, .175), (.580, .192), (.53, .222)], side * .19, side * .318)
    cyl(ship, "amber", (side * .19, .184, .58), (side * .318, .184, .58), .010, 6)
    # jerrycan on the rear fender
    box(ship, "orange", (side * .272, .267, -.45), (.070, .070, .085))
    box(ship, "amber", (side * .272, .309, -.43), (.040, .016, .030))
    box(ship, "amber", (side * .310, .268, -.45), (.008, .045, .060))
    # towing eyes
    for z, y in ((-.505, .13), (.515, .15)):
        cyl(ship, "amber", (side * .13, y, z), (side * .13, y, z + math.copysign(.035, z)), .013, 7)
        cyl(ship, "gun", (side * .11, y - .015, z + math.copysign(.035, z)),
            (side * .15, y - .015, z + math.copysign(.035, z)), .007, 6)
    cyl(ship, "amber", (side * .15, DECK - .05, .46), (side * .15, DECK + .01, .46), .014, 7)

# the tall engine housing at the back, with its two vision ports
across(ship, "paint", [(-.515, .14), (-.32, .14), (-.32, .355), (-.495, .345)], -.185, .185, shade=.4)
across_p(ship, "paint", [(-.515, .14), (-.32, .14), (-.32, .355), (-.495, .345)], -.185, .185, width=.014, rivets=.065)
block(ship, "light", (0, .358, -.41), (.29, .012, .13))
box(ship, "paint", (.06, .364, -.41), (.11, .010, .09))
cyl(ship, "light", (-.09, .35, -.43), (-.09, .372, -.43), .028, 10)
for x in (-.09, .09):
    box(ship, "light", (x, .255, -.515), (.065, .062, .016))
    box(ship, "dark", (x, .255, -.524), (.044, .022, .006))
for x in np.linspace(-.165, .165, 7):
    bolt(ship, (x, .325, -.509), (0, 0, -1), .0055)
    bolt(ship, (x, .165, -.515), (0, 0, -1), .0055)
# rear deck plates beside it and deck fittings in front
for side in (1, -1):
    box(ship, "light", (side * .125, DECK + .006, -.25), (.12, .012, .10))
    for x, z in ((.13, .25), (.08, .34)):
        cyl(ship, "light", (side * x, DECK - .02, z), (side * x, DECK + .012, z), .026, 8)
box(ship, "orange", (-.13, DECK + .014, .29), (.075, .032, .052))
box(ship, "amber", (-.13, DECK + .033, .29), (.055, .010, .030))
for x in np.linspace(-.18, .18, 8):
    bolt(ship, (x, .262, .462), (0, 1, .7), .006)

# the turret
CZ = -.035
cyl(ship, "gun", (0, DECK - .01, CZ), (0, DECK + .012, CZ), .19, 16)
ship.part("turret_1", pivot=(0, DECK + .012, CZ))


def tz(outline):
    return [(x * 1.11, z * 1.08 + CZ) for x, z in outline]


base = tz(mirrored([(.155, -.265), (.262, -.082), (.240, .108), (.100, .265)]))
roof = tz(mirrored([(.096, -.205), (.160, -.066), (.146, .080), (.064, .188)]))
rings = [ring_at(base, DECK + .012), ring_at(roof, DECK + .186)]
loft(ship, "paint", rings, shade=.4)
n = len(base)
centre = V(0, DECK + .08, CZ)
for i in range(n):
    j = (i + 1) % n
    q = [rings[0][i], rings[0][j], rings[1][j], rings[1][i]]
    mid_point = (q[0] + q[1]) / 2
    cheek = abs(mid_point[0]) > .12
    # the plain front and back faces are riveted; a cheek's rivets are on its colour plate
    plate(ship, "paint", q, sum(q) / 4 - centre, width=.014, lift=.003, rivets=0 if cheek else 1)
    if cheek:
        out = unit(np.cross(q[1] - q[0], q[3] - q[0]))
        if np.dot(out, sum(q) / 4 - centre) < 0:
            out = -out
        plate(ship, "blue", [p + out * .008 for p in split(q, .07, .93, .10, .90)], out, width=.013, lift=.006,
              rivets=.052, rivet=.0065)

# the roof in three plates, fore to aft
ROOF = DECK + .1865


def slice_roof(z0, z1):
    """The part of the roof outline between two stations."""
    poly = [np.array((x, z)) for x, z in roof]
    for limit, sign in ((z0 + CZ, 1), (z1 + CZ, -1)):
        kept = []
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            da, db = (a[1] - limit) * sign, (b[1] - limit) * sign
            if da >= 0:
                kept.append(a)
            if (da >= 0) != (db >= 0):
                kept.append(a + (b - a) * (da / (da - db)))
        poly = kept
    return [V(x, ROOF, z) for x, z in poly]


for z0, z1 in ((-.3, -.105), (-.105, .045), (.045, .3)):
    plate(ship, "paint", slice_roof(z0, z1), V(0, 1, 0), width=.015, lift=.005, rivets=.050, rivet=.0058)

# roof hatches, vent and sight
top = DECK + .198
# the two roof hatches, their corners rounded off
for x, z, w, l in ((-.070, -.035, .108, .072), (.062, .045, .082, .052)):
    c, sn = math.cos(-.25), math.sin(-.25)
    outline = [(x + px * c + pz * sn, z + CZ - px * sn + pz * c) for px, pz in octagon(0, 0, w, l, .2)]
    loft(ship, "amber", [ring_at(outline, top - .012), ring_at(outline, top + .004)], top=False, shade=.6)
    plate(ship, "amber", ring_at(outline, top + .004), V(0, 1, 0), width=.012, lift=.008)
    round_bar(ship, "orange", (x - w * .22, top + .016, z + CZ - .008), (x + w * .22, top + .016, z + CZ + .008), .008, 10)
cyl(ship, "light", (.04, top - .02, -.13 + CZ), (.04, top + .014, -.13 + CZ), .028, 10)
cyl(ship, "gun", (.04, top + .01, -.13 + CZ), (.04, top + .075, -.13 + CZ), .006, 5)
box(ship, "light", (-.06, top, .10 + CZ), (.045, .022, .035))
# the orange locker on the back of the turret
rear = -.282 + CZ
box(ship, "orange", (0, DECK + .09, rear), (.165, .120, .032))
for x in (-.040, .040):
    box(ship, "amber", (x, DECK + .09, rear - .019), (.050, .095, .008))
    box(ship, "gun", (x, DECK + .132, rear - .024), (.018, .014, .008))

front = .272 + CZ
Y = DECK + .100
block(ship, "light", (0, Y, front - .02), (.135, .105, .06))
round_bar(ship, "light", (0, Y, front), (0, Y, front + .045), .058, 24)
ship.part("barrel_1", pivot=(0, Y, front + .03))
tip = barrel(ship, (0, Y, front + .03), (0, .055, 1),
          [("light", .000, .105, .046), ("steel", .100, .165, .036), ("iron", .160, .650, .027), ("light", .645, .695, .033),
           ("iron", .690, .715, .040), ("iron", .795, .820, .046)], sides=20)
# the brake's slots: a core with bars round it
for a in (math.pi / 4 + TAU * k / 4 for k in range(4)):
    off = V(math.cos(a), math.sin(a), 0) * .032
    root = V(0, Y, front + .03) + V(0, .055, 1) * .712
    round_bar(ship, "iron", root + off, root + off + V(0, .055, 1) * .09, .016, 8)
cyl(ship, "dark", V(0, Y, front + .03) + V(0, .055, 1) * .71, V(0, Y, front + .03) + V(0, .055, 1) * .818, .019, 14)
ship.marker("muzzle_1", tip)

write(ship, "german_panzer", {"barrel_1": "turret_1"})
