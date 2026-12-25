"""The stealth destroyer: a long faceted needle with slanted blue flanks, two angular turrets and a tall pyramid mast.
No propellers, at the developer's wish."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "stealth_destroyer", (0.378, 0.514, 1.424))


# a long hull; the mast keeps its plan and the turrets are set on the finished deck
RIGID = [(-.290, -.050)]
F = k.stretcher(RIGID, 1.55)


def section(w, keel, sheer):
    h = sheer - keel
    return [(0, keel), (w * .95, keel + h * .03), (w * 1.38, keel + h * .32), (w * .92, sheer)]


hull = k.Loft([(-.42, section(.122, .030, .112)), (-.28, section(.132, .006, .112)), (-.08, section(.134, .000, .112)),
               (.10, section(.110, .000, .114)), (.24, section(.078, .006, .118)), (.36, section(.043, .030, .124)),
               (.42, section(.024, .052, .128))], cuts=[e for span in RIGID for e in span])
ship.part("hull")
hull.skin(ship, ["deck", "paint", "paint"], deck="wood", ends="paint")
# the needle bow
tip = V(0, .150, .575)
a = [hull.at(.42, j, 1) for j in range(4)]
b = [hull.at(.42, j, -1) for j in range(4)]
for j in range(3):
    for p in (a, b):
        k.face(ship, "mast" if j < 1 else "blade", [p[j], p[j + 1], tip], (0, .08, .40))
k.face(ship, "blade", [a[3], b[3], tip], (0, .05, .42))
y = hull.deck_y
# slanted owner panel on each flank
hull.panel(ship, "blue", -.28, .34, lambda z: float(np.clip((z - .08) / .085, .12, 3)),
           lambda z: float(np.clip((z + .27) / .085, .12, 3)), out=.003)
hull.line(ship, "rope", 1.0, .0024, out=.002)
hull.line(ship, "gold", 3.0, .0085, -.42, .42, lift=.003)
for s in (1, -1):
    ship.tube("gold", [hull.at(-.42, 3, s, 0), hull.at(-.42, 1, s, 0)], .0075, 4, (True, True))
    ship.tube("gold", [hull.at(.37, 3, s, .002), hull.at(.42, 1.6, s, .002)], .0080, 4, (True, True))
    for z in (-.36, -.24, -.12, .02, .15, .27):
        ship.tube("rope", [hull.at(z, t, s, .004) for t in (1.0, 2.0, 3.0)], .0016, 3)
    k.rivets(ship, [hull.at(z, 2.82, s, .004) for z in np.linspace(-.40, .40, 40)], .0042, "iron")
    k.rivets(ship, [hull.at(z, 1.2, s, .004) for z in np.linspace(-.38, .30, 30)], .0042, "mast")
    for z in (-.30, .10):
        ship.tube("red", [hull.at(z, 2.5, s, .002), hull.at(z, 2.5, s, .009)], .009, 8, (False, True))
    ship.box("wood", hull.at(.34, 2.3, s, .004), (.005, .012, .040))
ship.tube("gold", [hull.at(-.42, 1, 1), hull.at(-.42, 1, -1)], .0060, 4, (True, True))
ship.tube("gold", [hull.at(-.42, 3, 1), hull.at(-.42, 3, -1)], .0090, 4, (True, True))
# the plain transom: a hangar door and lamps, no screws
ship.box("deck", (0, .076, -.422), (.085, .036, .006))
ship.box("gold", (0, .096, -.423), (.095, .006, .008))
ship.box("iron", (0, .074, -.426), (.004, .032, .004))
for s in (1, -1):
    ship.box("wood", (s * .070, .066, -.422), (.030, .022, .006))
    ship.box("red", (s * .098, .090, -.422), (.012, .012, .007))

# deck plating and hatches
for z in (-.36, -.28, -.04, .02, .15, .31):
    ship.tube("rope", [V(-hull.half(z) * .9, y(z) + .001, z), V(hull.half(z) * .9, y(z) + .001, z)], .0017, 3)
for s in (1, -1):
    ship.tube("rope", [V(s * hull.half(z) * .70, y(z) + .001, z) for z in (-.41, -.24, -.06, .12, .26, .40)], .0017, 3)
    k.rivets(ship, [V(s * hull.half(z) * .84, y(z) + .002, z) for z in np.linspace(-.40, .38, 30)], .0042, "iron")
    for z, w in ((-.02, .024), (-.34, .022)):
        k.hatch(ship, s * .078, y(z), z, w, .040, "deck", "wood", .006)
    k.rail(ship, [(s * hull.half(z) * .93, y(z), z) for z in (-.41, -.34, -.27)], .016, "mast", .035, .0016)
ship.silo((.012, y(-.335), -.335), .022)
with ship.hatch_lid((-.016, y(-.335) + .001, -.335), (0, 0, 1)):
    k.hatch(ship, .012, y(-.335), -.335, .056, .062, "red", "red", .010)
ship.silo((.028, y(.355), .355), .014)
with ship.hatch_lid((.011, y(.355) + .001, .355), (0, 0, 1)):
    k.hatch(ship, .028, y(.355), .355, .034, .042, "red", "red", .008)
k.hatch(ship, -.045, y(-.04), -.04, .020, .024, "red", "gold", .010)


def turret(name, on, z):
    b = y(on)
    ship.part("hull")
    ship.tube("dark", [V(0, b - .004, z), V(0, b + .014, z)], [.066, .062], 16, (False, True))
    ship.part(name, pivot=(0, b, z))
    low = [(-.040, z - .058), (.040, z - .058), (.072, z - .014), (.056, z + .036), (.022, z + .056),
           (-.022, z + .056), (-.056, z + .036), (-.072, z - .014)]
    mid = k.shrink(low, 1.06)
    top = k.shrink(low, .72, -.002)
    with ship.plating.turret():
        k.prism(ship, "deck", low, b + .013, mid, b + .034)
        k.prism(ship, "blade", mid, b + .034, top, b + .068, top="gold",
                side_cells=["paint", "blade", "paint", "blade", "paint", "blade", "paint", "blade"])
        for a_, b_ in zip(top, top[1:] + top[:1]):
            ship.tube("gold", [V(a_[0], b + .068, a_[1]), V(b_[0], b + .068, b_[1])], .0040, 4, (True, True))
        ship.tube("red", [V(0, b + .068, z - .004), V(0, b + .073, z - .004)], .020, 14, (False, True))
        ship.tube("dark", [V(0, b + .073, z - .004), V(0, b + .075, z - .004)], .009, 10, (False, True))
        for s in (1, -1):
            k.slab(ship, "mast", s * .022, b + .028, z + .050, .026, .030, .040, .75)
            with ship.elevating((0, b + .043, z + .062)):
                k.barrel(ship, (s * .022, b + .043, z + .062), (0, .09, 1), .118, .0068, "blade", 8)
    ship.part("hull")


# the pyramid mast
MZ = -.17
base = y(MZ)
foot = k.octagon(0, MZ, .196, .214, .36)
head = k.octagon(0, MZ, .072, .076, .36)
H = .245
cells = ["paint", "blue", "paint", "blue", "paint", "blue", "paint", "blue"]
k.prism(ship, "paint", foot, base - .003, head, base + H, top="deck", side_cells=cells)
for (x0, z0), (x1, z1) in zip(foot, head):
    ship.tube("mast", [V(x0, base, z0), V(x1, base + H, z1)], .0036, 4)
for i in range(8):
    ship.tube("gold", [V(foot[i][0], base + .004, foot[i][1]), V(foot[(i + 1) % 8][0], base + .004, foot[(i + 1) % 8][1])],
              .0062, 4, (True, True))
cap = k.shrink(head, 1.14)
k.prism(ship, "gold", cap, base + H - .004, cap, base + H + .020, top="wood", bottom="gold")
# bridge windows with a yellow brow, on the forward face
zf = MZ + .100
k.slab(ship, "paint", 0, base, zf - .006, .086, .058, .040, .8)
for x in (-.022, 0, .022):
    ship.box("dark", (x, base + .030, zf + .0145), (.017, .016, .004))
ship.box("gold", (0, base + .048, zf + .008), (.090, .009, .022))
for s in (1, -1):
    ship.box("dark", (s * .074, base + .040, MZ - .010), (.004, .012, .040))
    ship.box("gold", (s * .060, base + .100, MZ + .016), (.006, .008, .026))
    k.slab(ship, "wood", s * .090, base - .002, MZ + .070, .030, .024, .040, .75, top="mast")

top = base + H + .020
ship.tube("mast", [V(0, top, MZ), V(0, top + .018, MZ)], .020, 10, (False, True))
ship.part("radar_1", pivot=(0, top + .018, MZ))
ship.tube("deck", [V(0, top + .018, MZ), V(0, top + .032, MZ)], .014, 10, (False, True))
plate = k.octagon(0, MZ + .004, .086, .050, .40)
k.prism(ship, "mast", plate, top + .032, plate, top + .044, top="blade", bottom="deck")
for x in (-.022, 0, .022):
    ship.box("wood", (x, top + .046, MZ + .004), (.012, .004, .034))
ship.part("hull")
ship.tube("iron", [V(.0, top, MZ - .030), V(0, top + .120, MZ - .030)], .0035, 6, (False, True))
ship.tube("red", [V(0, top + .118, MZ - .030), V(0, top + .134, MZ - .030)], [.007, .004], 8, (True, True))

k.stretch(ship, F)
turret("turret_1", .235, .390)
turret("turret_2", .085, .130)

ship.part("hull")
ship.ciws((0, y(-.40), -.40), -1, house="paint", steel="blade", gun="iron", band="mast")
ship.part("hull")
ship.searchlight((.028, base + H + .020, MZ + .030), (.7, 0, .7), cell="mast")
k.centre(ship)
ship.write(output("stealth_destroyer"))
