"""The littoral combat ship: a short broad angular hull with raised blue armour flanks, one bow gun, a two-tier hexagonal
bridge and an open mission bay aft closed by a raised ramp."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, disc, lid, octagon, output, panes, prism,  # noqa: E402
                        radar, raft, rail, ring, rod, turret)
import side_plates  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "littoral_combat_ship", (0.338, 0.478, 1.015))


class Chined(Hull):
    """Flat plates between hard knuckles: curves read as straight lines."""

    @staticmethod
    def curve(points, z):
        return float(np.interp(z, [p[0] for p in points], [p[1] for p in points]))


hull = Chined(
    stern=-0.46, bow=0.50,
    half=[(-0.46, .128), (-0.30, .142), (0.12, .142), (0.34, .096), (0.50, .022)],
    keel=[(-0.46, .040), (-0.34, .004), (-0.20, .000), (0.28, .000), (0.40, .028), (0.50, .085)],
    sheer=[(-0.46, .178), (0.18, .178), (0.50, .188)],
    section=[(0, .50), (.28, .90), (.42, 1.10), (.72, 1.13), (1.0, .97)])

ship.part("hull")
hull.band(ship, "iron", 0.0, 0.14, n=36, steps=1)
hull.band(ship, "orange", 0.14, 0.30, n=36, steps=1)
hull.band(ship, "white", 0.30, 0.50, n=36, steps=1)
hull.band(ship, "white", 0.50, 1.0, n=36, steps=2)
hull.close_end(ship, "iron", hull.stern, [0, .14], -1)
hull.close_end(ship, "orange", hull.stern, [.14, .28, .30], -1)
hull.close_end(ship, "white", hull.stern, [.30, .50, 1.0], -1)
ship.poly("white", [hull.point(.5, 0, -1), hull.point(.5, 0, 1), hull.point(.5, .5, 1), hull.point(.5, .5, -1)])
ship.poly("white", [hull.point(.5, .5, -1), hull.point(.5, .5, 1), hull.point(.5, 1, 1), hull.point(.5, 1, -1)])
# the armour: two rows of slanted plates on each flank, owner colour over grey, with a rib in every gap
KNOTS = [p[0] for p in hull.section]
for z0, z1 in ((-.40, -.28), (-.26, -.11), (-.09, .06), (.08, .21), (.23, .33)):
    side_plates.plate(ship, "blue", hull.point, z0, z1, .72, .93, KNOTS, lift=.006, slant=.022)
    side_plates.plate(ship, "light", hull.point, z0 - .012, z1 - .012, .52, .69, KNOTS, lift=.005, slant=.012)
for side in (1, -1):
    for z in (-.27, -.10, .07, .22):
        ship.tube("steel", [hull.point(z + d, t, side, .002) for d, t in ((-.012, .52), (0, .72), (.02, .93))], .0022, 4)
    for t in (.475, .965):
        for z in np.linspace(-.40, .34, 30):
            ship.box("steel", hull.point(z, t, side, .0012), (.0045, .0045, .0045))
    for z in (-.185, .145):
        p = hull.point(z, .825, side, .0055)
        ship.tube("orange", [p, p + V(side * .005, 0, 0)], .012, 10, (False, True))
        ship.tube("dark", [p + V(side * .005, 0, 0), p + V(side * .007, 0, 0)], .005, 8, (False, True))
    for z in (-.36, -.34, -.32, -.015, .005, .025):
        ship.tube("dark", [hull.point(z, t, side, .0065) for t in (.555, .665)], .0028, 4, (True, True))
hull.strip(ship, "yellow", 1.0, .0055, n=36)
hull.strip(ship, "yellow", .50, .0024, n=36, out=.001)
lid(ship, hull, "teak", n=36, inset=.004)
def deck(z):
    return hull.sheer(z)


# foredeck gun and fittings
turret(ship, "turret_1", (0, deck(.285), .285), 1, s=1.18, barrels=1, length=.115, roof_mark=False)
for side in (1, -1):
    ship.box("steel", (side * .045, deck(.20) + .001, .215), (.006, .002, .13))
    for z, x in [(.36, .045), (.17, .105), (.11, .108)]:
        for dz in (-.008, .008):
            disc(ship, "orange", side * x, deck(z), z + dz, .007, .010, 8)
ship.box("steel", (0, deck(.15) + .001, .15), (.096, .002, .006))
for side in (1, -1):
    rail(ship, [hull.point(z, 1.0, side, -.008) for z in (.36, .20, .02)], .020, .03)
    rail(ship, [hull.point(z, 1.0, side, -.008) for z in (.02, -.12)], .020, .03)
# the bridge: two faceted tiers, built small and then grown about its footing
from_count = {k: len(v[0]) for k, v in ship.parts["hull"].items()}
y = .178
low = prism(ship, "paint", octagon(0, .045, .172, .150, .26), y, y + .062)
panes(ship, low, "glass", .40, .78, .024, .005)
prism(ship, "yellow", octagon(0, .045, .180, .158, .26), y, y + .012)
prism(ship, "yellow", octagon(0, .045, .186, .164, .26), y + .062, y + .070, lid_cell="teak")
rail(ship, [V(x, y + .070, z) for x, z in octagon(0, .045, .180, .158, .26)], .017, closed=True)
upper = prism(ship, "paint", octagon(0, .050, .112, .100, .28), y + .070, y + .092)
glass = prism(ship, "paint", octagon(0, .050, .112, .100, .28), y + .092, y + .128, inset=-.010)
panes(ship, glass, "glass", .14, .88, .026, .004)
prism(ship, "yellow", octagon(0, .050, .146, .134, .28), y + .128, y + .142, lid_cell="teak")
rail(ship, [V(x, y + .142, z) for x, z in octagon(0, .050, .134, .122, .28)], .016, closed=True)
disc(ship, "yellow", 0, y + .142, .045, .032, .008, 12)
prism(ship, "white", octagon(0, .045, .036, .036, .3), y + .150, y + .190, inset=.008)
radar(ship, "radar_1", (0, y + .200, .045), .095, .012)
rod(ship, "iron", (.03, y + .142, .01), (.03, y + .25, .01), .002, 4)
rod(ship, "iron", (-.028, y + .142, .085), (-.028, y + .21, .085), .0015, 3)
for x, z in [(-.042, .05), (.04, .08), (.038, .02), (-.035, -.002)]:
    raft(ship, (x, y + .156, z), .014, .010)
for side in (1, -1):
    for dy, z in ((.035, -.012), (.035, .105), (.11, .06)):
        x = side * (.087 if dy < .06 else .062)
        ring(ship, "orange", x, y + dy + .012, z, .012, .005, 10)
        raft(ship, (x, y + dy, z), .010, .012, axis=(1, 0, 0))

for material, store in ship.parts["hull"].items():
    for k in range(from_count.get(material, 0), len(store[0])):
        store[0][k] = V(0, y, .045) + (store[0][k] - V(0, y, .045)) * 1.2
ship.parts["radar_1"]["hull"][0] = [V(0, y, .045) + (p - V(0, y, .045)) * 1.2 for p in ship.parts["radar_1"]["hull"][0]]
ship.pivots["radar_1"] = V(0, y, .045) + (ship.pivots["radar_1"] - V(0, y, .045)) * 1.2

# mission bay: raised side walls, a grating floor and the ramp
ship.part("hull")
ship.box("steel", (0, y + .002, -.245), (.190, .002, .245))
for x in (-.06, 0, .06):
    ship.box("yellow", (x, y + .0035, -.21), (.003, .0012, .17))
for z in (-.31, -.22, -.13):
    ship.box("iron", (0, y + .0036, z), (.188, .0012, .003))
for side in (1, -1):
    # wall outline along z, rising toward the stern
    zs = [-.45, -.33, -.20, -.115]
    top = [y + .092, y + .058, y + .042, y + .014]
    xo = [float(hull.point(z, 1, 1)[0]) - .004 for z in zs]
    xi = [x - .032 for x in xo]
    for i in range(3):
        a, b = zs[i], zs[i + 1]
        o0, o1 = V(side * xo[i], y, a), V(side * xo[i + 1], y, b)
        i0, i1 = V(side * xi[i], y, a), V(side * xi[i + 1], y, b)
        O0, O1 = V(side * xo[i], top[i], a), V(side * xo[i + 1], top[i + 1], b)
        I0, I1 = V(side * xi[i], top[i], a), V(side * xi[i + 1], top[i + 1], b)
        for cell, q in (("white", [o0, o1, O1, O0]), ("light", [i1, i0, I0, I1]), ("teak", [O0, O1, I1, I0])):
            n = np.cross(q[1] - q[0], q[2] - q[0])
            want = V(side, 0, 0) if cell == "white" else V(-side, 0, 0) if cell == "light" else V(0, 1, 0)
            ship.poly(cell, q if np.dot(n, want) > 0 else q[::-1])
        ship.tube("yellow", [O0, O1], .004, 4)
    ship.poly("light", [V(side * xi[3], y, zs[3]), V(side * xo[3], y, zs[3]), V(side * xo[3], top[3], zs[3]),
                        V(side * xi[3], top[3], zs[3])][::side])
    for k in range(5):
        ship.box("dark", (side * (xi[2] - .001), y + .024, -.215 + k * .018), (.002, .030, .009))
    rail(ship, [V(side * (xo[i] - .006), top[i], zs[i]) for i in (1, 2, 3)], .017, .028)
    for z in (-.14, -.24, -.36):
        x = float(hull.point(z, 1, 1)[0]) - .020
        disc(ship, "orange", side * x, float(np.interp(z, zs, top)), z, .008, .012, 8)
# the ramp leaning up to the stern sill
w = .096
foot, head = V(0, y + .004, -.335), V(0, y + .088, -.448)
for cell, x0, x1, lift in (("steel", -w, w, 0), ("iron", -w * .48, -.004, .002), ("iron", .004, w * .48, .002)):
    ship.poly(cell, [foot + V(x0, lift, 0), head + V(x0, lift, 0), head + V(x1, lift, 0), foot + V(x1, lift, 0)][::-1])
for k in range(1, 8):
    p = foot + (head - foot) * k / 8
    ship.box("steel", p + V(0, .004, .002), (w * 1.94, .003, .004))
for x in (-w, -w * .5, 0, w * .5, w):
    ship.tube("yellow" if abs(x) == w else "steel", [foot + V(x, .004, 0), head + V(x, .004, 0)], .0034, 4)
ship.box("teak", (0, y + .089, -.458), (.21, .008, .026))
ship.box("white", (0, y + .044, -.459), (.21, .090, .012))
ship.box("yellow", (0, y + .089, -.472), (.212, .009, .004))

# stern waterjets
for side in (1, -1):
    rod(ship, "steel", (side * .075, .060, -.455), (side * .075, .060, -.505), .024, 12)
    rod(ship, "iron", (side * .075, .060, -.495), (side * .075, .060, -.512), .018, 10)
    rod(ship, "dark", (side * .075, .060, -.511), (side * .075, .060, -.513), .012, 10)

ship.part("hull")
prism(ship, "steel", octagon(0, -.082, .052, .052, .3), .178, .216, lid_cell="light")
ship.ciws((0, .219, -.082), -1)
ship.part("hull")
ship.searchlight((.052, .178 + .142, .072), (.7, 0, .7), cell="steel")
ship.write(output("littoral_combat_ship"))
