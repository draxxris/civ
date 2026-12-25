"""The cruiser: a broad deep hull, one twin turret forward and one aft, two yellow-capped funnels, a blue-sided midships
house, a tiered bridge and boats along the deck. No aircraft: the catapult space holds boats under a crane."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, boat, disc, flag, funnel, lid, octagon, output, oval, panes, patch,  # noqa: E402
                        pole_mast, porthole, prism, propeller, rail, rect, rod, side_rail, turret)
from ship_plates import close_stem, plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "cruiser", (.233, .462, 1.009))  # the built model's extents
hull = Hull(
    stern=-0.50, bow=0.50,
    half=[(-0.50, .060), (-0.40, .092), (-0.15, .108), (0.12, .105), (0.30, .082), (0.42, .046), (0.50, .004)],
    keel=[(-0.50, .060), (-0.38, .008), (-0.20, .000), (0.30, .000), (0.44, .012), (0.50, .050)],
    sheer=[(-0.50, .135), (-0.20, .128), (0.10, .132), (0.32, .146), (0.50, .172)],
    section=[(0, .14), (.14, .70), (.34, .92), (.62, .99), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "wood", 0.0, 0.30, n=40, steps=2)
hull.band(ship, "iron", 0.30, 0.52, n=40, steps=1)
hull.band(ship, "paint", 0.52, 1.0, n=40, steps=4)
hull.close_end(ship, "wood", hull.stern, [0, .14, .30], -1)
hull.close_end(ship, "iron", hull.stern, [.30, .52], -1)
hull.close_end(ship, "paint", hull.stern, [.52, .75, 1.0], -1)
# the stem, closed: the two sides stop short of each other
close_stem(ship, hull, ("wood", 0, 0.3), ("iron", 0.3, 0.52), ("paint", 0.52, 1))
patch(ship, hull, "blue", .53, .98, (-0.17, -0.09), (0.10, 0.17))
hull.strip(ship, "orange", .52, .0032, n=36)
hull.strip(ship, "orange", 1.0, .0058, n=36, lift=.002)
rod(ship, "orange", (-.06, .136, -.502), (.06, .136, -.502), .005)
lid(ship, hull, "deck", n=40, inset=.002)
for z in np.linspace(-.42, .36, 22):
    porthole(ship, hull, z, .74, .0075)
side_rail(ship, hull, -.49, .47, n=22, height=.018, spacing=.036, cell="yellow")


def deck(z):
    return hull.sheer(z)


turret(ship, "turret_1", (0, deck(-.34), -.34), -1, s=1.15, length=.095)
turret(ship, "turret_2", (0, deck(.265), .265), 1, s=1.10, length=.085)

# midships house with blue walls
y = .130
house = prism(ship, "paint", octagon(0, -.045, .150, .235, .12), y, y + .052, lid_cell="deck")
panes(ship, house, "dark", .35, .75, .012, .016)
for side in (1, -1):
    prism(ship, "blue", rect(side * .0757, -.02, .004, .15), y, y + .052)
    rail(ship, [V(side * .068, y + .052, -.14), V(side * .068, y + .052, .05)], .016, cell="yellow")
    prism(ship, "steel", rect(side * .056, -.06, .012, .11), y + .052, y + .060)

# funnels on drum casings, their mouths oval and yellow
for z in (-.105, -.005):
    drum = prism(ship, "paint", oval(0, z, .055, .047, 14), y + .052, y + .082, lid_cell="deck")
    rail(ship, [V(x, y + .082, zz) for x, zz in oval(0, z, .052, .044, 10)], .014, closed=True, cell="yellow", mid=False)
    funnel(ship, 0, z, y + .082, y + .205, .036, .032, rake=.008, lip="yellow")
    for side in (1, -1):
        ship.box("steel", (side * .037, y + .13, z), (.006, .09, .008))

# bridge tower
base = prism(ship, "blue", octagon(0, .095, .130, .095, .22), y, y + .060, lid_cell="deck")
panes(ship, base, "dark", .35, .72, .012, .014)
rail(ship, [V(x, y + .060, z) for x, z in octagon(0, .095, .128, .093, .22)], .015, closed=True, cell="yellow")
mid = prism(ship, "paint", octagon(0, .095, .098, .072, .25), y + .060, y + .100)
panes(ship, mid, "glass", .35, .8, .014)
prism(ship, "deck", octagon(0, .095, .112, .086, .25), y + .100, y + .106)
rail(ship, [V(x, y + .106, z) for x, z in octagon(0, .095, .108, .082, .25)], .014, closed=True, cell="yellow")
top = prism(ship, "steel", octagon(0, .11, .056, .044, .25), y + .106, y + .136, inset=.004)
panes(ship, top, "dark", .45, .8, .010)
disc(ship, "paint", 0, y + .136, .11, .018, .012, 10)
rod(ship, "iron", (-.038, y + .146, .11), (.038, y + .146, .11), .006, 7, (True, True))

pole_mast(ship, 0, .062, y + .106, .46, .007, .075,
          stays=[(0, deck(.48), .48), (0, deck(-.48) + .02, -.48), (0, .30, -.105)])
for side in (1, -1):
    rod(ship, "steel", (side * .03, y + .106, .045), (0, .33, .062), .003)
    ship.poly("orange", [V(side * .07, .383, .063), V(side * .07, .36, .06), V(side * .07, .375, .036)][::side])
flag(ship, (0, .458, .060), .045, .024)

# boats along the deck and on the old catapult bed
for side in (1, -1):
    boat(ship, side * .074, .142, -.225, .085, .030, inner="orange")
    boat(ship, side * .085, .139, .175, .066, .024, inner="orange")
for x in (-.028, .028):
    ship.box("orange", (x, .135, -.215), (.008, .014, .11))
    ship.box("iron", (x, .144, -.215), (.012, .004, .11))
boat(ship, 0, .150, -.215, .09, .032, inner="orange")
for z in (-.25, -.18):
    ship.box("iron", (0, .143, z), (.074, .012, .008))

ship.part("hull")
rod(ship, "paint", (.052, y, -.175), (.052, y + .075, -.175), .009, 8)
ship.part("crane", pivot=(.052, y + .075, -.175))
tip = V(.004, y + .105, -.235)
rod(ship, "yellow", (.052, y + .075, -.175), tip, .0048, 6, (True, True))
ship.rope((.052, y + .095, -.175), tip, .0015)
ship.rope(tip, tip - V(0, .05, 0), .0015)
disc(ship, "iron", .052, y + .075, -.175, .012, .02, 8)

# deck fittings
ship.part("hull")
for x, z, w, l in [(.055, .345, .016, .016), (-.055, .34, .016, .02), (.028, .43, .014, .022), (-.025, .41, .02, .012),
                   (.06, -.41, .02, .018), (-.055, -.42, .016, .024), (0, -.44, .034, .016)]:
    ship.box("steel", (x, deck(z) + .007, z), (w, .014, l))
for x in (-.02, .02):
    rod(ship, "iron", (x, deck(.40) + .004, .40), (x * .6, deck(.46) + .004, .46), .0026)
for x, z in [(.085, .14), (-.085, .14), (.088, -.14), (-.088, -.14)]:
    disc(ship, "yellow", x * .9, deck(z), z, .009, .018, 8)

propeller(ship, "propeller_1", (.04, .030, -.472), .026)
propeller(ship, "propeller_2", (-.04, .030, -.472), .026)

ship.part("hull")
ship.searchlight((.046, .130 + .106, .095), (.7, 0, .7), cell="steel")
ship.write(output("cruiser"))
