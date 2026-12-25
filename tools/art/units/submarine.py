"""The submarine: a round grey hull with a plank-grey deck, blue flank stripes, yellow hoops, a tower and a deck gun."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "submarine", (0.308, 0.428, 1.345))
R = [(-.47, .024), (-.40, .046), (-.30, .074), (-.15, .089), (.10, .092), (.30, .087), (.40, .074), (.46, .050),
     (.49, .024), (.50, .004)]
CY = .10


# lengthened amidships and at the ends; the tower, the round hatches and the bollards keep their shape
RIGID = [(-.115, -.085), (-.055, .20), (.385, .415)]
F = k.stretcher(RIGID, 1.45)
hull = k.Round(ship, R, CY)
hull.cuts = [e for span in RIGID for e in span]
radius, sp, sheet = hull.radius, hull.at, hull.sheet


ship.part("hull")
sheet("paint", -.47, .50, -180, 180, na=20)
ship.poly("dark", [sp(-.47, a) for a in range(0, 360, 30)])
# the deck: a flat strip along the back
zs = np.linspace(-.27, .44, 15)
half = lambda z: min(.045, radius(z) * .62)
deck_y = lambda z: CY + radius(z) + .004
for a, b in zip(zs[:-1], zs[1:]):
    k.face(ship, "deck", [(-half(a), deck_y(a), a), (half(a), deck_y(a), a), (half(b), deck_y(b), b), (-half(b), deck_y(b), b)],
           (0, 0, (a + b) / 2))
    for s in (1, -1):
        k.face(ship, "wood", [(s * half(a), deck_y(a), a), (s * half(b), deck_y(b), b),
                              (s * (half(b) + .012), deck_y(b) - .016, b), (s * (half(a) + .012), deck_y(a) - .016, a)],
               (0, CY, (a + b) / 2))
for i in (-.016, .016):
    ship.tube("rope", [V(i, deck_y(z) + .001, z) for z in zs[::2]], .0012, 3)
for s in (1, -1):
    # blue flanks with slanted ends
    hi = lambda z, s=s: s * (30 + 38 * min(1, max(0, (z + .25) / .07)) * min(1, max(0, (.27 - z) / .07)))
    sheet("blue", -.25, .27, 0, 0, out=.0025, na=3, shade=1.0, lo=lambda z, s=s: s * 30, hi=hi)
    # ledge strake with yellow cleats
    ship.tube("wood", [sp(z, s * 72, .002) for z in np.linspace(-.24, .28, 12)], .005, 4, (True, True))
    for z in np.linspace(-.20, .24, 6):
        ship.box("gold", sp(z, s * 69, .008), (.009, .010, .020))
    ship.tube("rope", [sp(z, s * 112, 0) for z in np.linspace(-.38, .42, 20)], .0018, 3)
    for z in (-.20, -.08, .04, .16, .28):
        ship.tube("rope", [sp(z, s * a, .0005) for a in range(72, 181, 18)], .0016, 3)
    k.rivets(ship, [sp(z, s * 120, .001) for z in np.linspace(-.36, .40, 22)], .005, "mast")
    k.rivets(ship, [sp(z, s * 88, .001) for z in np.linspace(-.34, .38, 18)], .005, "mast")
    for z in (-.14, -.02, .10):
        ship.box("dark", sp(z, s * 100, 0), (.006, .010, .055))
# seams and yellow hoops
for z in (-.37, .42):
    ship.tube("rope", [sp(z, a, .0005) for a in range(-180, 181, 20)], .002, 3)
for z in (-.275, .345):
    hull.hoop(z)

# fins: bow planes and stern planes, yellow tipped
for s in (1, -1):
    for z, span, chord in ((.375, .070, .062), (-.34, .085, .075)):
        r = radius(z) - .006
        o = [(s * r, z - chord * .5), (s * (r + span), z - chord * .55), (s * (r + span), z - chord * .15),
             (s * r, z + chord * .55)]
        k.prism(ship, "blade", o, CY - .012, o, CY + .002, bottom="wood")
        tip = [(s * (r + span - .004), z - chord * .57), (s * (r + span + .012), z - chord * .57),
               (s * (r + span + .012), z - chord * .13), (s * (r + span - .004), z - chord * .13)]
        k.prism(ship, "gold", tip, CY - .014, tip, CY + .005, bottom="gold")
        ship.tube("gold", [V(o[3][0], CY - .004, o[3][1]), V(o[2][0], CY - .004, o[2][1])], .005, 4, (True, True))
# rudders above and below the screw
for s, h in ((-1, .10), (1, .045)):
    z0, z1 = -.45, -.37
    pts = [V(0, CY + s * .02, z1), V(0, CY + s * h, z1 - .03), V(0, CY + s * h, z0 - .01), V(0, CY + s * .02, z0)]
    for x in (.007, -.007):
        k.face(ship, "blade", [p + V(x, 0, 0) for p in pts], (0, CY, -.41))
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        k.face(ship, "gold" if i == 1 else "wood", [a + V(.007, 0, 0), b + V(.007, 0, 0), b - V(.007, 0, 0), a - V(.007, 0, 0)],
               (0, CY + s * .04, -.42))
ship.tube("iron", [V(0, CY, -.462), V(0, CY, -.485)], .030, 12, (True, True))
ship.tube("gold", [V(0, CY, -.466), V(0, CY, -.474)], .033, 12, (True, True))

# the tower
TZ = .045
base = deck_y(TZ) - .012
outline = k.octagon(0, TZ, .082, .17, .30)
# side 0 is the aft face, then round by port
cells = ["blue", "blue", "paint", "paint", "paint", "paint", "paint", "blue"]
k.prism(ship, "paint", outline, base, k.shrink(outline, .94), base + .10, top="wood", side_cells=cells)
ring = k.shrink(outline, .98)
for a, b in zip(ring, ring[1:] + ring[:1]):
    ship.tube("gold", [V(a[0], base + .10, a[1]), V(b[0], base + .10, b[1])], .0065, 5, (True, True))
inner = k.shrink(outline, .82)
k.rail(ship, [(x, base + .10, z) for x, z in inner + inner[:1]], .028, "iron", .03, .0018)
for s in (1, -1):
    for dz in (-.028, .022):
        ship.box("dark", (s * .040, base + .065, TZ + dz), (.004, .024, .030))
    ship.box("gold", (s * .042, base + .036, TZ + .01), (.012, .008, .085))
    for dz in (-.012, 0, .012):
        ship.box("iron", (s * .041, base + .018, TZ - .03 + dz), (.003, .022, .005))
ship.box("dark", (0, base + .070, TZ + .085), (.040, .020, .004))
k.hatch(ship, 0, base + .10, TZ - .035, .040, .045)
# periscope and lamp
ship.part("radar_1", pivot=(0, base + .10, TZ + .045))
ship.tube("mast", [V(0, base + .10, TZ + .045), V(0, base + .215, TZ + .045)], .0075, 8)
k.slab(ship, "dark", 0, base + .205, TZ + .05, .028, .040, .034, .7)
ship.box("gold", (0, base + .222, TZ + .069), (.020, .024, .006))
ship.parents["radar_1"] = "periscope_1"
with ship.moving("periscope", (0, base + .10, TZ + .045), travel=(0, .075, 0)):
    ship.tube("mast", [V(0, base + .005, TZ + .045), V(0, base + .101, TZ + .045)], .0065, 8)
ship.part("hull")
ship.tube("mast", [V(.022, base + .10, TZ + .055), V(.022, base + .145, TZ + .055)], .0035, 5)
ship.tube("red", [V(.022, base + .142, TZ + .055), V(.022, base + .162, TZ + .055)], [.010, .007], 8, (True, True))
ship.tube("red", [V(-.02, base + .10, TZ + .03), V(-.02, base + .118, TZ + .03)], .012, 8, (True, True))

# hatches and fittings on the deck
ship.tube("gold", [V(0, deck_y(.165) - .004, .165), V(0, deck_y(.165) + .010, .165)], .032, 14, (False, True))
ship.tube("gold", [V(0, deck_y(.165) + .010, .165), V(0, deck_y(.165) + .015, .165)], .020, 14, (False, True))
for x, z in ((.0, -.10), (.02, -.19), (-.02, .40)):
    ship.tube("gold", [V(x, deck_y(z), z), V(x, deck_y(z) + .016, z)], [.012, .009], 8, (False, True))
for x, z, w, l in ((0, -.15, .034, .040), (0, -.23, .028, .03), (0, .415, .030, .028)):
    k.hatch(ship, x, deck_y(z), z, w, l, "wood", "deck", .007)
for s in (1, -1):
    k.rail(ship, [(s * .040, deck_y(-.08), -.08), (s * .040, deck_y(-.22), -.22)], .016, "iron", .035, .0015)

k.screw(ship, "propeller_1", (0, CY, -.505), .068)

k.stretch(ship, F)

# the deck gun, set well back so that its barrel stays over the hull
GZ = .265
gy = deck_y(GZ)
GZ = .285
ship.part("turret_1", pivot=(0, gy, GZ))
ship.tube("gold", [V(0, gy - .004, GZ), V(0, gy + .014, GZ)], .038, 14, (False, True))
ship.tube("iron", [V(0, gy + .014, GZ), V(0, gy + .03, GZ)], .022, 10, (False, True))
with ship.plating.turret():
    k.slab(ship, "gold", 0, gy + .024, GZ - .004, .056, .048, .060, .84)
for s in (1, -1):
    ship.tube("iron", [V(s * .026, gy + .048, GZ - .004), V(s * .038, gy + .048, GZ - .004)], .012, 10, (True, True))
with ship.elevating((0, gy + .052, GZ + .026)):
    k.barrel(ship, (0, gy + .052, GZ + .026), (0, .03, 1), .140, .0085, "iron")
ship.box("dark", (.016, gy + .075, GZ), (.008, .010, .026))

k.centre(ship)
ship.write(output("submarine"))
