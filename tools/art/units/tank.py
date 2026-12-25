"""The early tank: a riveted light hull on four road wheels and two toothed wheels, a big faceted owner-colour turret with a
short stepped gun, orange stowage boxes and yellow fittings."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, barrel, lathe, plate, round_bar, shell, split, bolt, bolts, box, cyl, flat, gun, loft, mirrored, panel, ring_at, track, unit,  # noqa: E402
                       wheel, write)
from kit_tanks import soften  # noqa: E402
from panel_plates import hold  # noqa: E402

soften(edge=.40, near=.70, foot=.60)

hold("tank", (.810, .669, 1.287))  # the built model's extents: the mech's rivets
ship = Ship()
ship.part("hull")

# running gear
TX = .305
for side, track_name in ((1, "track_left"), (-1, "track_right")):
    x = side * TX
    track(ship, track_name, x, .12, [(-.475, .125, .085), (-.31, .083, .108), (.30, .083, .108), (.475, .115, .088)],
          thick=.020, step=.040)
    base = 0 if side > 0 else 6
    x += side * .024  # the wheels stand just proud of the belt, as drawn
    wheel(ship, f"wheel_{base + 1}", x, .125, -.475, .082, .09, side, teeth=14, face="gun", hub="yellow")
    for k, z in enumerate((-.31, -.105, .10, .30)):
        wheel(ship, f"wheel_{base + 2 + k}", x, .083, z, .108, .10, side, face="steel", hub="yellow", lugs=6)
    wheel(ship, f"wheel_{base + 6}", x, .115, .475, .085, .09, side, teeth=14, face="steel", hub="yellow")
    for z in (-.30, -.04, .22):
        cyl(ship, "yellow", (x, .185, z), (x + side * .052, .185, z), .022, 8)
        cyl(ship, "gun", (x + side * .048, .185, z), (x + side * .060, .185, z), .011, 6)
    box(ship, "gun", (side * .235, .17, 0), (.03, .07, .80))

# lower hull and nose
across(ship, "light", [(-.50, .14), (-.46, .08), (.40, .08), (.53, .17), (.45, .262), (-.48, .262)], -.215, .215)
for side in (1, -1):
    cyl(ship, "yellow", (side * .15, .140, .485), (side * .15, .140, .545), .014, 6)
    for dz, dy in ((.0, -.035), ):
        cyl(ship, "yellow", (side * .13, .125, .545), (side * .17, .125, .545), .010, 6)
        cyl(ship, "yellow", (side * .13, .125, .545), (side * .13, .155, .515), .009, 6)
        cyl(ship, "yellow", (side * .17, .125, .545), (side * .17, .155, .515), .009, 6)


def panels(cell, x0, x1, near, far, count, out):
    """Riveted plates side by side from x0 to x1, between the (y, z) edges near and far."""
    for k in range(count):
        a, b = x0 + (x1 - x0) * k / count, x0 + (x1 - x0) * (k + 1) / count
        plate(ship, cell, [V(a, *near), V(b, *near), V(b, *far), V(a, *far)], out, width=.012, lift=.006, rivets=1)


# the nose: two plates on the upper slope, two under it, and a row across the deck ahead of the casemate
panels("paint", -.212, .212, (.170, .530), (.262, .450), 2, V(0, .8, .8))
panels("paint", -.212, .212, (.080, .400), (.170, .530), 2, V(0, -.8, .6))
panels("paint", -.212, .212, (.262, .450), (.262, .350), 2, V(0, 1, 0))

# fenders with their flaps
for side in (1, -1):
    x0, x1 = side * .19, side * .312
    across(ship, "paint", [(-.48, .258), (.44, .258), (.44, .278), (-.48, .278)], x0, x1)
    across(ship, "paint", [(.44, .258), (.565, .212), (.572, .228), (.44, .278)], x0, x1)
    across(ship, "paint", [(-.565, .205), (-.48, .258), (-.48, .278), (-.572, .222)], x0, x1)
    # the fender's top in four plates, and one down its front slope
    for za, zb in zip((-.48, -.25, -.02, .21), (-.25, -.02, .21, .44)):
        panels("paint", x0, x1, (.278, zb), (.278, za), 1, V(0, 1, 0))
    panels("paint", x0, x1, (.228, .572), (.278, .440), 1, V(0, 1, .4))
    cyl(ship, "yellow", (side * .302, .295, -.36), (side * .302, .295, .30), .008, 6)
    for z in (-.34, -.05, .26):
        box(ship, "gun", (side * .302, .286, z), (.012, .016, .012))

# superstructure: an octagonal casemate, its walls leaning in
low = mirrored([(.20, -.36), (.285, -.22), (.285, .20), (.17, .36)])
high = mirrored([(.18, -.345), (.245, -.215), (.245, .17), (.15, .30)])
rings = [ring_at(low, .275), ring_at(high, .385)]
loft(ship, "paint", rings, shade=.45)
shell(ship, "paint", rings, top=True, width=.014, lift=.005)
for i in range(len(low)):
    j = (i + 1) % len(low)
    q = [rings[0][i], rings[0][j], rings[1][j], rings[1][i]]
    mid = (q[0] + q[1]) / 2
    out = V(mid[0], 0, mid[2])
    for v in (.16, .84):
        a, b = q[0] + (q[3] - q[0]) * v, q[1] + (q[2] - q[1]) * v
        count = max(int(np.linalg.norm(b - a) / .05), 2)
        bolts(ship, a, b, count, out + V(0, .2, 0), .0055)
# vision blocks on the front plate
front = [V(.17, .275, .36), V(-.17, .275, .36), V(-.15, .385, .30), V(.15, .385, .30)]
for u0, u1 in ((.06, .34), (.66, .94)):
    panel(ship, "light", front, u0, u1, .18, .80, .022, facing=V(0, .4, 1))
    panel(ship, "dark", front, u0 + .045, u1 - .045, .40, .60, .025, facing=V(0, .4, 1))

# engine deck: grilles, hatch
for x in (-.12, .12):
    box(ship, "gun", (x, .392, -.285), (.15, .016, .11))
    for k in range(5):
        box(ship, "dark", (x, .402, -.33 + k * .022), (.125, .005, .010))
box(ship, "paint", (0, .39, -.19), (.10, .014, .07))
for side in (1, -1):
    # exhaust elbow
    cyl(ship, "yellow", (side * .23, .27, -.41), (side * .23, .355, -.41), .018, 8)
    cyl(ship, "yellow", (side * .23, .355, -.41), (side * .23, .355, -.47), .018, 8)
    cyl(ship, "amber", (side * .23, .355, -.465), (side * .23, .355, -.482), .023, 8)
# extinguisher and stowage on the right fender
cyl(ship, "steel", (-.300, .315, -.33), (-.300, .315, -.21), .026, 8)
cyl(ship, "yellow", (-.300, .315, -.215), (-.300, .315, -.19), .018, 8)
for z in (-.30, -.24):
    box(ship, "dark", (-.300, .315, z), (.058, .058, .010))


def crate(x, z, w, h, l):
    y = .278 + h / 2
    box(ship, "orange", (x, y, z), (w, h, l))
    box(ship, "amber", (x, .278 + h + .006, z), (w * 1.05, .014, l * 1.04))
    box(ship, "gun", (x, y + h * .2, z), (w * 1.08, .010, .016))


crate(-.305, -.095, .075, .075, .090)
crate(-.305, .012, .075, .075, .100)
crate(-.305, .108, .060, .070, .058)
for dz in (-.014, .014):
    box(ship, "dark", (-.305, .364, .108 + dz), (.040, .006, .008))
crate(.305, .02, .07, .07, .12)
crate(.305, .14, .07, .06, .08)

# the turret
cyl(ship, "gun", (0, .378, .01), (0, .398, .01), .21, 16)
ship.part("turret_1", pivot=(0, .398, .01))


def tz(outline):
    return [(x * .93, z * .93 + .01) for x, z in outline]


base = tz(mirrored([(.135, -.265), (.265, -.13), (.265, .09), (.14, .225)]))
roof = tz(mirrored([(.110, -.225), (.207, -.108), (.207, .080), (.122, .190)]))
trings = [ring_at(base, .398), ring_at(roof, .575)]
# every wall and slope its own riveted plate
loft(ship, "blue", trings, shade=.45)
shell(ship, "blue", trings, top_cell="blue", rivets=.052, rivet=.0072, width=.020, lift=.006, seam=.006)
# roof hatches with grab bars
for x, z, w, l in ((-.045, -.08, .12, .090), (.035, .060, .11, .085)):
    box(ship, "blue", (x, .585, z), (w, .016, l), shade=.3)
    plate(ship, "blue", [V(x - w / 2, .594, z - l / 2), V(x + w / 2, .594, z - l / 2), V(x + w / 2, .594, z + l / 2),
                         V(x - w / 2, .594, z + l / 2)], V(0, 1, 0), width=.014, lift=.007, rivets=.07)
    round_bar(ship, "gun", (x - w * .28, .617, z - l * .5), (x + w * .28, .617, z - l * .5), .0065, 8)
    for sx in (-1, 1):
        round_bar(ship, "gun", (x + sx * w * .28, .585, z - l * .5), (x + sx * w * .28, .620, z - l * .5), .0058, 8)
# the square mantlet block
box(ship, "blue", (0, .472, .228), (.19, .140, .085), shade=.4)
for quad, out in (([V(-.095, .402, .2705), V(.095, .402, .2705), V(.095, .542, .2705), V(-.095, .542, .2705)], V(0, 0, 1)),
                  ([V(-.095, .5425, .1855), V(.095, .5425, .1855), V(.095, .5425, .2705), V(-.095, .5425, .2705)],
                   V(0, 1, 0)),
                  ([V(.0955, .402, .1855), V(.0955, .402, .2705), V(.0955, .542, .2705), V(.0955, .542, .1855)],
                   V(1, 0, 0)),
                  ([V(-.0955, .402, .1855), V(-.0955, .402, .2705), V(-.0955, .542, .2705), V(-.0955, .542, .1855)],
                   V(-1, 0, 0))):
    plate(ship, "blue", quad, out, width=.016, rivets=.075, rivet=.0075)
ship.part("barrel_1", pivot=(0, .472, .262))
tip = barrel(ship, (0, .472, .262), (0, .06, 1),
             [("steel", .000, .070, .068), ("gun", .065, .115, .060), ("steel", .110, .135, .055),
              ("gun", .130, .245, .044), ("steel", .240, .265, .052), ("gun", .260, .372, .040),
              ("gun", .355, .440, .058), ("steel", .433, .447, .052)], sides=24, bore=.032, chamfer=.006)
ship.marker("muzzle_1", tip)

write(ship, "tank", {"barrel_1": "turret_1"})
