"""The destroyer: a grey hull with a slanted blue flank, one bow gun, a wide bridge under a tall tower with a white radome,
two banks of missile boxes, torpedo tubes and an empty helipad aft."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, disc, dome, flag, lid, octagon, output, panes, patch, porthole, prism,  # noqa: E402
                        propeller, radar, raft, rail, rect, ring, rod, side_rail, turret, unit)
import side_plates  # noqa: E402
from ship_plates import close_stem, plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "destroyer", (0.229, 0.505, 1.004))
hull = Hull(
    stern=-0.49, bow=0.50,
    half=[(-0.49, .092), (-0.30, .100), (-0.05, .102), (0.18, .092), (0.34, .060), (0.50, .004)],
    keel=[(-0.49, .066), (-0.36, .010), (-0.20, .000), (0.30, .000), (0.43, .012), (0.50, .070)],
    sheer=[(-0.49, .148), (0.00, .150), (0.25, .164), (0.50, .196)],
    section=[(0, .14), (.16, .74), (.40, .97), (.68, 1.0), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "iron", 0.0, 0.28, n=34, steps=3)
hull.band(ship, "paint", 0.28, 1.0, n=34, steps=4)
hull.close_end(ship, "iron", hull.stern, [0, .16, .28], -1)
hull.close_end(ship, "paint", hull.stern, [.28, .68, 1.0], -1)
# the stem, closed: the two sides stop short of each other
close_stem(ship, hull, ("iron", 0, 0.28), ("paint", 0.28, 1))
# slanted owner plates down each flank, above the water, with ribs between them and rivet rows above and below
KNOTS = [p[0] for p in hull.section]
for z0, z1 in ((-.225, -.105), (-.085, .045), (.065, .185), (.205, .325)):
    side_plates.plate(ship, "blue", hull.point, z0, z1, .57, .89, KNOTS, lift=.0055, slant=.028)
for side in (1, -1):
    for z in (-.095, .055, .195):
        ship.tube("steel", [hull.point(z + .028 * f, .57 + .32 * f, side, .002) for f in np.linspace(0, 1, 5)], .0022, 4)
    for t in (.52, .945):
        for z in np.linspace(-.22, .34, 24):
            ship.box("steel", hull.point(z, t, side, .0012), (.004, .004, .004))
    for z in (-.165, .125):
        p = hull.point(z, .73, side, .005)
        ship.tube("orange", [p, p + V(side * .005, 0, 0)], .010, 10, (False, True))
        ship.tube("dark", [p + V(side * .005, 0, 0), p + V(side * .007, 0, 0)], .004, 8, (False, True))
    for z in (-.45, -.43, -.41):
        ship.tube("dark", [hull.point(z, t, side, .002) for t in (.62, .84)], .0028, 4, (True, True))
hull.strip(ship, "steel", 1.0, .0035, n=34)
hull.strip(ship, "orange", 1.0, .0038, z0=.40, z1=.50, n=8, lift=.001)
lid(ship, hull, "light", n=34, inset=.002)
for z in (-.40, -.33, -.26):
    porthole(ship, hull, z, .70, .016)
side_rail(ship, hull, -.485, .485, n=22, height=.022, spacing=.032)
rail(ship, [hull.point(-.485, 1, 1, -.006), hull.point(-.485, 1, -1, -.006)], .022)


def deck(z):
    return hull.sheer(z)


# foredeck: gun, hatches, staff
turret(ship, "turret_1", (0, deck(.29), .29), 1, s=.95, barrels=1, length=.11, ring_cell="orange", roof_mark=False)
for x, z, w, l, c in [(.02, .40, .022, .016, "steel"), (-.018, .43, .016, .02, "yellow"), (.026, .37, .012, .016, "yellow"),
                      (-.03, .375, .02, .018, "steel"), (.0, .445, .012, .03, "steel"), (.05, .24, .014, .014, "yellow"),
                      (-.05, .22, .016, .02, "steel")]:
    ship.box(c, (x, deck(z) + .005, z), (w, .01, l))
rod(ship, "steel", (0, deck(.49), .49), (0, deck(.49) + .075, .49), .0022, 4)

# superstructure
y = .150
base = prism(ship, "light", octagon(0, .065, .150, .200, .14), y, y + .055)
panes(ship, base, "dark", .25, .65, .010, .030)
rail(ship, [V(x, y + .055, z) for x, z in octagon(0, .065, .146, .196, .14)], .016, closed=True)
bridge = prism(ship, "paint", octagon(0, .085, .140, .130, .25), y + .055, y + .098, inset=.006)
panes(ship, bridge, "dark", .42, .80, .017, .004, frame="yellow")
prism(ship, "yellow", octagon(0, .085, .136, .126, .25), y + .098, y + .104)
rail(ship, [V(x, y + .104, z) for x, z in octagon(0, .085, .132, .122, .25)], .015, closed=True)
house = prism(ship, "light", octagon(0, .065, .072, .074, .25), y + .104, y + .128)
panes(ship, house, "dark", .3, .75, .010, .006)
# tower and radome
prism(ship, "light", octagon(0, .060, .058, .058, .3), y + .128, y + .215, inset=.012)
prism(ship, "yellow", octagon(0, .060, .056, .056, .3), y + .215, y + .224)
dome(ship, "white", (0, y + .262, .060), .046, 9, 16)
rod(ship, "steel", (0, y + .30, .060), (0, y + .355, .060), .0016, 3)
ship.box("steel", (0, y + .200, .017), (.060, .006, .020))
for side in (1, -1):
    rod(ship, "steel", (side * .028, y + .180, .06), (side * .058, y + .200, .06), .0028, 4)
    ship.box("paint", (side * .058, y + .203, .06), (.016, .012, .022))
    prism(ship, "paint", rect(side * .045, .12, .022, .026), y + .104, y + .124, inset=.004)
    rod(ship, "iron", (side * .045, y + .118, .13), (side * .045, y + .124, .16), .003, 5)
radar(ship, "radar_1", (0, y + .140, .112), .060, .014)
radar(ship, "radar_2", (.030, y + .185, .012), .030, .010)
# mast with flag behind the tower
rod(ship, "steel", (0, y + .104, -.002), (0, y + .30, -.002), .0035, 5)
rod(ship, "steel", (-.03, y + .26, -.002), (.03, y + .26, -.002), .0018, 3)
flag(ship, (0, y + .298, -.004), .045, .025)

# after house carrying the missile boxes
aft = prism(ship, "light", rect(0, -.150, .120, .210), y, y + .052)
panes(ship, aft, "dark", .2, .65, .012, .030)
rail(ship, [V(x, y + .052, z) for x, z in rect(0, -.150, .116, .206)], .014, closed=True)
tilt = math.radians(38)
along = V(0, math.sin(tilt), math.cos(tilt))  # the boxes rise toward the bow
up = V(0, math.cos(tilt), -math.sin(tilt))
for z in (-.144, -.226):  # far enough aft that the close-in gun's barrels swing clear
    for x in (-.039, 0, .039):
        c = V(x, y + .093, z)
        axes = [V(1, 0, 0), up, along]
        ship.box("yellow", c, (.035, .026, .100), axes=axes)
        if x == 0:
            ship.box("dark", c + up * .0133, (.024, .0006, .082), axes=axes)
            ship.tube("orange", [c + up * .0142 - along * .034, c + up * .0142 + along * .022, c + up * .0142 + along * .040],
                      [.0042, .0042, .0006], 8, (True, False))
            with ship.hatch_lid(c + up * .0145 - V(.014, 0, 0), along):
                ship.box("white", c + up * .0165, (.028, .004, .090), axes=axes)
        else:
            ship.box("white", c + up * .0145, (.028, .004, .090), axes=axes)
        ship.box("steel", c + along * .0515, (.028, .020, .004), axes=axes)
    for x in (-.045, .045):
        rod(ship, "steel", (x, y + .052, z + .02), (x, y + .11, z + .02), .004, 4)
        rod(ship, "steel", (x, y + .052, z - .025), (x, y + .07, z - .025), .004, 4)

for side in (1, -1):
    prism(ship, "blue", rect(side * .0752, .045, .004, .11), y, y + .054)

# torpedo tubes and rafts down both sides
for side in (1, -1):
    for dy, dx in ((.012, .0), (.012, .017), (.026, .0085)):
        x = side * (.070 + dx)
        ship.tube("white", [V(x, y + dy, -.055), V(x, y + dy, .040)], .0082, 8, (True, True))
        ship.tube("iron", [V(x, y + dy, .034), V(x, y + dy, .043)], .0090, 8, (False, True))
    for z in (-.04, .025):
        ship.box("steel", (side * .079, y + .004, z), (.030, .008, .010))
    for z in (-.090, -.128, -.166):
        raft(ship, (side * .078, y + .018, z), .032, .0105)
    for z in (.105, .141):
        raft(ship, (side * .082, y + .040, z), .030, .0095)
        ship.box("steel", (side * .075, y + .030, z), (.012, .006, .02))

# helipad, painted and edged, with no aircraft
PY = y + .012
prism(ship, "steel", rect(0, -.375, .158, .190), y - .004, PY, lid_cell="light")
for x in (-.074, .074):
    ship.box("yellow", (x, PY + .001, -.375), (.009, .002, .182))
for z in (-.466, -.284):
    ship.box("yellow", (0, PY + .001, z), (.156, .002, .009))
ring(ship, "white", 0, PY + .0012, -.375, .060, .006, 24)
for side in (1, -1):
    rail(ship, [V(side * .086, y, -.47), V(side * .092, y, -.29)], .018)
    for z in (-.455, -.30):
        disc(ship, "orange", side * .066, PY, z, .006, .006, 8)

for x in (-.05, .05):
    raft(ship, (x, .126, -.494), .028, .008, axis=(1, 0, 0))

propeller(ship, "propeller_1", (.048, .032, -.462), .030)
propeller(ship, "propeller_2", (0, .026, -.452), .026)
propeller(ship, "propeller_3", (-.048, .032, -.462), .030)

ship.part("hull")
ship.ciws((0, y + .052, -.035), -1)
ship.part("hull")
ship.searchlight((.052, .150 + .104, .045), (1, 0, .2), cell="steel")
ship.write(output("destroyer"))
