"""The galleass: two lateen sails with blue triangles, a brown hull with a cream upper strake, a blue gilded stern."""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.47, bow=0.45,
    half=[(-0.47, .108), (-0.30, .126), (-0.05, .132), (0.20, .120), (0.34, .086), (0.45, .012)],
    keel=[(-0.47, .045), (-0.36, .006), (-0.20, .000), (0.20, .000), (0.34, .018), (0.45, .100)],
    sheer=[(-0.47, .322), (-0.30, .275), (-0.05, .246), (0.20, .248), (0.45, .278)],
    section=[(0, .06), (.10, .52), (.28, .82), (.52, .97), (.70, 1.0), (1.0, .96)])

# ---- hull
ship.part("hull")
hull.band(ship, "wood", 0.0, 0.62, steps=5)
hull.band(ship, "cream", 0.62, 0.84)
hull.band(ship, "cream", 0.84, 1.0, z0=-0.20)
hull.band(ship, "blue", 0.84, 1.0, z1=-0.20, n=10, shade=1.0)
hull.close_end(ship, "wood", hull.stern, [0, .10, .28, .52, .62], -1)
hull.close_end(ship, "blue", hull.stern, [.62, .70, 1.0], -1)
hull.strip(ship, "gold", 0.62, .0042)
hull.strip(ship, "gold", 0.84, .0038)
hull.strip(ship, "gold", 1.0, .0055, lift=.003)
hull.strip(ship, "wood", 0.36, .0045)
hull.strip(ship, "wood", 0.05, .006, n=16)
hull.deck(ship, "deck", 0.07)
# inner face of the bulwark
for side in (1, -1):
    zs = hull.stations(20)
    pts = [[V(side * max(hull.point(z, t, 1)[0] - .008, 0), hull.point(z, t, 1)[1], z) for z in zs] for t in (.93, 1.0)]
    ship.grid("wood", pts, [[(i / 19, t) for i in range(20)] for t in (0, .4)], flip=side < 0, smooth=True)
# stem post and rudder
ship.tube("wood", [hull.point(z, 0, 1) * V(0, 1, 1) for z in (0.30, 0.38, 0.43)] + [V(0, hull.sheer(.45), .452)], .008, 4)
ship.box("wood", (0, .095, -.485), (.014, .15, .03))

# gunports and guns
for side in (1, -1):
    for i, z in enumerate(np.linspace(-0.33, 0.25, 10)):
        p = hull.point(z, 0.50, side)
        ship.box("gold", p + V(side * .001, 0, 0), (.008, .030, .030))
        ship.box("dark", p + V(side * .0045, 0, 0), (.004, .020, .020))
        ship.cannon(p, (side, 0.02, 0), length=.052, radius=.0095, sides=6)
    for z in (-0.24, -0.02, 0.19):
        p = hull.point(z, 0.73, side)
        ship.box("dark", p, (.006, .018, .024))
# bow chasers
for x, z, d in [(-.058, .355, (-.8, 0, .6)), (-.03, .405, (-.7, 0, .7)), (.05, .37, (.8, 0, .6))]:
    ship.cannon((x, hull.sheer(z) - .002, z), d, length=.07, radius=.011)
ship.cannon((0, hull.sheer(.37) + .012, .36), (-.25, .08, 1), length=.085, radius=.013)

# the long beak
beak = [V(0, .244, .40), V(0, .278, .47), V(0, .316, .56), V(0, .366, .70)]
ship.tube("cream", beak, [.030, .026, .014, .002], 6, (True, False))
ship.tube("gold", [beak[0] + V(0, .02, 0), beak[1] + V(0, .020, 0), V(0, .324, .56)], [.007, .006, .004], 4)
ship.tube("gold", [V(0, .270, .455), V(0, .283, .48)], .030, 6, (True, True))

# stern castle: upper rail, gallery and lit windows
zs = -0.47
ship.box("blue", (0, 0.278, zs - .006), (.204, .072, .016))
ship.box("gold", (0, 0.319, zs - .006), (.222, .012, .026))
ship.box("gold", (0, 00.252, zs - .024), (.236, .012, .056))  # gallery floor
ship.box("cream", (0, 0.204, zs - .018), (.205, .044, .034))
ship.box("gold", (0, 0.173, zs - .018), (.215, .010, .044))
ship.box("wood", (0, 0.148, zs - .010), (.170, .030, .026))
ship.box("gold", (0, 0.268, zs - .050), (.236, .007, .007))  # balcony rail
for x in np.linspace(-.114, .114, 7):
    ship.box("gold", (x, 0.252, zs - .050), (.007, .030, .007))
for x in np.linspace(-.075, .075, 4):
    ship.box("gold", (x, 0.204, zs - .037), (.026, .030, .004))
    ship.box("glow", (x, 0.204, zs - .040), (.015, .020, .003))
for x in (-.098, -.033, .033, .098):
    ship.box("gold", (x, 0.282, zs - .015), (.009, .062, .005))
for x in (-.065, .065):
    ship.box("gold", (x, 0.282, zs - .016), (.028, .030, .004))
    ship.box("glow", (x, 0.282, zs - .019), (.016, .019, .003))
for side in (1, -1):
    ship.box("gold", (side * .106, .226, zs - .020), (.012, .130, .040))
    for z in (-.43, -.37):
        p = hull.point(z, .91, side)
        ship.box("gold", p + V(side * .002, 0, 0), (.006, .024, .028))
        ship.box("glow", p + V(side * .0055, 0, 0), (.003, .014, .017))
# poop rail
hull.strip(ship, "gold", 1.0, .004, z0=-.47, z1=-.22, n=8, lift=.030, out=-.004)
for side in (1, -1):
    for z in np.linspace(-.46, -.23, 6):
        p = hull.point(z, 1.0, side, -.004)
        ship.box("gold", p + V(0, .018, 0), (.008, .030, .008))


def deck_y(z):
    return hull.point(z, .93, 1)[1]


# hatches and gratings
for x, z, w, l in [(.0, -.38, .05, .04), (-.055, -.33, .04, .04), (.055, -.33, .04, .04), (.0, -.21, .075, .07),
                   (.0, .04, .09, .08), (.0, .29, .05, .05), (-.07, .10, .035, .05)]:
    y = deck_y(z)
    ship.box("gold", (x, y + .007, z), (w, .014, l))
    ship.box("wood", (x, y + .0145, z), (w - .012, .004, l - .012))
    ship.box("dark", (x, y + .017, z), (w - .022, .002, .006))
for x, z in [(.07, -.08), (-.075, -.03), (.06, .26), (-.05, .24), (.08, .12)]:
    ship.tube("wood", [V(x, deck_y(z), z), V(x, deck_y(z) + .03, z)], .015, 7, (False, True))
    ship.tube("iron", [V(x, deck_y(z) + .01, z), V(x, deck_y(z) + .016, z)], .0158, 7)

# masts, yards and rigging
MASTS = [(-0.115, 0.94, 0.715), (0.185, 0.99, 0.760)]
for i, (z, top, nest) in enumerate(MASTS):
    foot = deck_y(z)
    ship.part("hull")
    ship.mast(0, z, foot, top, .0155, nest)
    ship.tube("gold", [V(0, foot, z), V(0, foot + .03, z)], .027, 8, (False, True))
    for side in (1, -1):
        rail = lambda dz: hull.point(z + dz, 1.0, side, -.003)
        ship.ratlines(V(side * .012, nest - .01, z - .004), rail(-.085), rail(-.015), rungs=8)
        ship.box("wood", rail(-.05) + V(side * .010, -.008, 0), (.020, .010, .095))
        for dz in (-.085, -.06, -.035, -.015):
            ship.box("iron", rail(dz) + V(side * .018, -.024, 0), (.008, .024, .012))
    # pennant
    for dx, order in ((-.0006, 1), (.0006, -1)):
        ship.poly("gold", [V(dx, top, z), V(dx, top - .030, z - .006), V(dx, top - .008, z - .065)][::order])
    # the lateen: the yard falls from the high after end on the port side to the fore end to starboard
    fore = V(-.128, 0, .140)
    aft = V(.118, 0, -.200)
    high = V(0, top - .045, z) + aft
    low = V(0, .43 + .01 * i, z) + fore
    clew_f = V(0, .285 + .01 * i, z) + fore * 1.02
    clew_a = V(0, .305 + .01 * i, z) + aft * .93
    centre = (high + low) / 2
    ship.part(f"sail_{i + 1}", pivot=(0, centre[1], z))
    normal = unit(np.cross(low - high, V(0, 1, 0)))
    if normal[2] < 0:
        normal = -normal
    belly = normal * .040

    # a blue triangle, its foot along the sail's foot, its point by the mast
    ship.sail([high, low, clew_f, clew_a], belly, lower=lambda u: .68 * max(1 - abs(u - .5) / .5, 0), nu=12, nv=10)
    along = unit(low - high)
    lift = normal * .004 + V(0, .006, 0)
    ship.tube("mast", [high - along * .03 + lift, centre + lift, low + along * .03 + lift], [.006, .009, .006], 6, (True, True))
    ship.part("hull")
    ship.rope(high - along * .03 + lift, V(0, top, z))
    ship.rope(low + along * .02 + lift, V(0, nest, z))

ship.part("hull")
ship.rope(V(0, .94, -.115), V(0, .80, .185))
ship.rope(V(0, .98, .185), V(0, .335, .66))
ship.rope(V(0, .77, .185), V(0, .295, .54))
ship.rope(V(0, .72, -.115), V(0, .31, -.465))

# oars
for side, name in ((1, "oar_left"), (-1, "oar_right")):
    zs_ = np.linspace(-0.31, 0.27, 12)
    for i, z in enumerate(zs_):  # one node each, pivoting at its own oarlock, so the game can row them
        root = hull.point(z, 0.33, side, -.006)
        ship.part(f"{name}_{i + 1}", pivot=root)
        tip = root + V(side * .175, -(root[1] - .012), -.012)
        mid = root + (tip - root) * .70
        ship.tube("blade", [root, mid], .0046, 4)
        d = unit(tip - root)
        flat = unit(np.cross(d, V(0, 0, 1)))
        wide = unit(np.cross(d, flat))
        ship.box("blade", (mid + tip) / 2, (np.linalg.norm(tip - mid), .005, .017), axes=[d, flat, wide])
    ship.part("hull")
    for z in zs_:
        ship.box("dark", hull.point(z, 0.33, side), (.006, .018, .016))

# the stern flag
px, pz = .105, -.475
ship.tube("mast", [V(px, .305, pz), V(px, .436, pz)], .0045, 5)
ship.cone("gold", V(px, .436, pz), V(px, .456, pz), .008)
ship.part("flag", pivot=(px, .416, pz))
pts, uvs = [], []
for v in (0, .5, 1):
    row, uvrow = [], []
    for u in np.linspace(0, 1, 6):
        droop = .012 * math.sin(u * 4.5)
        notch = -.022 if (v == .5 and u == 1) else 0
        row.append(V(px + .016 * math.sin(u * 7), .386 + .046 * v * (1 - .3 * u) + .008 * u + droop * .4,
                     pz - (u * .085 + notch)))
        uvrow.append((u, v))
    pts.append(row)
    uvs.append(uvrow)
ship.grid("bluecloth", pts, uvs)

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [hull.point(z, 0.50, side) + V(side * .052, .001, 0) for z in np.linspace(-0.33, 0.25, 10)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("galleass"))
