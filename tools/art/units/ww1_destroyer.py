"""The WW1 destroyer: a long slim grey hull with a blue flank, two tall raked funnels, a small bridge, big gun turrets and a
rack of torpedoes aft."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, boat, disc, flag, funnel, lid, octagon, output, panes, patch, pole_mast,  # noqa: E402
                        porthole, prism, propeller, rail, rect, rod, side_rail, turret)
from ship_plates import close_stem, plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "ww1_destroyer", (0.183, 0.432, 1.008))
hull = Hull(
    stern=-0.50, bow=0.50,
    half=[(-0.50, .055), (-0.40, .076), (-0.15, .085), (0.12, .084), (0.30, .066), (0.42, .036), (0.50, .004)],
    keel=[(-0.50, .050), (-0.38, .008), (-0.20, .000), (0.30, .000), (0.44, .012), (0.50, .045)],
    sheer=[(-0.50, .114), (-0.20, .112), (0.10, .115), (0.32, .124), (0.50, .143)],
    section=[(0, .12), (.14, .68), (.34, .90), (.62, .98), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "orange", 0.0, 0.26, n=40, steps=3)
hull.band(ship, "paint", 0.26, 1.0, n=40, steps=4)
hull.close_end(ship, "orange", hull.stern, [0, .14, .26], -1)
hull.close_end(ship, "paint", hull.stern, [.26, .62, 1.0], -1)
# the stem, closed: the two sides stop short of each other
close_stem(ship, hull, ("orange", 0, 0.26), ("paint", 0.26, 1))
patch(ship, hull, "blue", .30, .98, (-0.13, -0.09), (0.17, 0.20))
patch(ship, hull, "yellow", .30, .98, (0.176, 0.206), (0.190, 0.220), out=.003, n=3)
hull.strip(ship, "yellow", 1.0, .0045, z0=-.50, z1=-.40, n=6)
hull.strip(ship, "yellow", 1.0, .0045, z0=.40, z1=.50, n=8)
hull.strip(ship, "paint", 1.0, .0035, z0=-.40, z1=.40, n=30)
hull.strip(ship, "steel", 0.62, .0022, n=30)
rod(ship, "yellow", (-.055, .097, -.502), (.055, .097, -.502), .0045)
rod(ship, "yellow", (0, .03, -.502), (0, .097, -.502), .004)
lid(ship, hull, "deck", n=40, inset=.002)
for z in np.linspace(-.42, .34, 20):
    porthole(ship, hull, z, .66, .007)
side_rail(ship, hull, -.49, .47, n=22, height=.020, spacing=.034)
rail(ship, [hull.point(-.49, 1, 1, -.006), hull.point(-.49, 1, -1, -.006)], .020)


def deck(z):
    return hull.sheer(z)


# torpedo rack aft
y = deck(-.37)
for x in (-.034, 0, .034):
    ship.tube("steel", [V(x, y + .028, -.425), V(x, y + .028, -.325)], .0145, 9, (True, True))
    for z in (-.405, -.350):
        ship.tube("yellow", [V(x, y + .028, z), V(x, y + .028, z + .014)], .0153, 9)
    ship.tube("iron", [V(x, y + .028, -.438), V(x, y + .028, -.425)], .010, 8, (True, False))
for z in (-.415, -.335):
    ship.box("paint", (0, y + .008, z), (.108, .016, .012))
    for x in (-.053, .053):
        ship.box("paint", (x, y + .026, z), (.008, .048, .008))
for x, z in [(-.028, -.465), (.0, -.475)]:
    ship.box("orange", (x, deck(z) + .009, z), (.022, .018, .016))

# the aft guns, larger than drawn
turret(ship, "turret_1", (0, deck(-.215), -.215), -1, s=1.15, length=.10)

# funnels on their casings
for z in (-.075, .060):
    y = deck(z)
    prism(ship, "paint", rect(0, z, .082, .095), y, y + .026, lid_cell="deck")
    for x in (.038, -.038):
        rail(ship, [V(x, y + .026, z - .044), V(x, y + .026, z + .044)], .014)
    funnel(ship, 0, z, y + .026, y + .215, .033, .035, rake=.014)
    for side in (1, -1):
        ship.rope(V(side * .03, y + .17, z - .01), V(side * .065, y, z - .045), .0012)
for x, z in [(.052, -.135), (-.052, -.01), (.055, .000), (-.05, -.145)]:
    y = deck(z)
    prism(ship, "steel", rect(x, z, .022, .028), y, y + .018)
    rod(ship, "paint", (x, y + .018, z - .012), (x, y + .030, z + .014), .006)
ship.box("orange", (-.05, deck(.11) + .009, .11), (.024, .018, .02))

# bridge
y = deck(.16)
low = prism(ship, "wood", octagon(0, .165, .100, .085, .2), y, y + .046)
panes(ship, low, "dark", .1, .8, .016)
prism(ship, "deck", octagon(0, .165, .118, .105, .2), y + .046, y + .052)
rail(ship, [V(x, y + .052, z) for x, z in octagon(0, .165, .114, .101, .2)], .016, closed=True, cell="paint")
up = prism(ship, "paint", octagon(0, .170, .086, .070, .2), y + .052, y + .092)
panes(ship, up, "glass", .35, .8, .015, frame="wood")
prism(ship, "white", octagon(0, .172, .098, .082, .25), y + .092, y + .103, inset=.004)
for x, z in [(.04, .13), (-.04, .13), (.04, .2), (-.04, .2)]:
    rod(ship, "paint", (x, y, z), (x, y + .05, z), .004)
boat(ship, .072, y + .012, .125, .062, .026)
boat(ship, -.072, y + .012, .125, .062, .026)

# mast with two orange pennants
pole_mast(ship, 0, .122, y + .052, .43, .0055, .058, stays=[(0, deck(.47), .47), (0, .33, -.075)])
disc(ship, "steel", 0, y + .12, .122, .015, .012, 8)
flag(ship, (0, .428, .120), .045, .020, cell="orange")
for side in (1, -1):
    ship.poly("orange", [V(side * .058, .362, .121), V(side * .058, .338, .117), V(side * .058, .353, .09)][::side])

# the bow turret, small and far enough aft to stay within the deck as it turns
turret(ship, "turret_2", (0, deck(.31), .31), 1, s=.95, barrels=1, length=.10, ring_cell="paint")
for x, z in [(.01, .44), (0, .455), (-.01, .43)]:
    ship.box("yellow", (x, deck(z) + .004, z), (.007, .008, .022))
ship.box("orange", (-.018, deck(.40) + .006, .395), (.020, .012, .018))

propeller(ship, "propeller_1", (.032, .026, -.475), .022)
propeller(ship, "propeller_2", (-.032, .026, -.475), .022)

ship.part("hull")
ship.searchlight((.036, deck(.16) + .103, .170), (.7, 0, .7), cell="steel")
ship.write(output("ww1_destroyer"))
