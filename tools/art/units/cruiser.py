"""The cruiser: a broad deep hull, one twin turret forward and one aft, two yellow-capped funnels, a blue-sided midships
house, a tiered bridge and boats along the deck. No aircraft: the catapult space holds boats under a crane."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from kit_modern import (Hull, Ship, V, boat, disc, flag, funnel, lid, octagon, output, oval, panes,  # noqa: E402
                        pole_mast, porthole, prism, propeller, rail, rect, rod, side_rail, turret)
from panel_plates import face, matched, plate  # noqa: E402

LOOK = matched("cruiser", (.233, .462, 1.009))  # the built model's extents
L = LOOK.lift
shipkit.CELLS["wood"] = (*shipkit.CELLS["wood"][:3], "metal")  # the bottom is red-painted steel, not planking

ship = Ship()
hull = Hull(
    stern=-0.50, bow=0.50,
    half=[(-0.50, .060), (-0.40, .092), (-0.15, .108), (0.12, .105), (0.30, .082), (0.42, .046), (0.50, .004)],
    keel=[(-0.50, .060), (-0.38, .008), (-0.20, .000), (0.30, .000), (0.44, .012), (0.50, .050)],
    sheer=[(-0.50, .135), (-0.20, .128), (0.10, .132), (0.32, .146), (0.50, .172)],
    section=[(0, .14), (.14, .70), (.34, .92), (.62, .99), (1.0, 1.0)])

ship.part("hull")


def columns(*breaks):
    """Plate boundaries along the hull as (z at the foot, z at the top), each stretch between `breaks` cut into panels."""
    out = [breaks[0]]
    for a, b in zip(breaks[:-1], breaks[1:]):
        n = max(int((b[0] + b[1] - a[0] - a[1]) / 2 / LOOK.panel + .75), 1)
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


def strake(cell, t0, t1, cols, style, owner=()):
    """A row of plates on both sides; owner is the slanting stretch painted in the player's colour."""
    shade = 0.62 + 0.38 * min((t0 + t1) / 2 / .55, 1)
    for side in (1, -1):
        for a, b in zip(cols[:-1], cols[1:]):
            mid = (a[0] + b[0]) / 2
            name = "blue" if owner and owner[0][0] < mid < owner[1][0] else cell
            plate(ship, name, [hull.point(a[0], t0, side), hull.point(b[0], t0, side), hull.point(b[1], t1, side),
                               hull.point(a[1], t1, side)], V(side, 0, 0), shade=shade, grain=LOOK.grain, **style)


ends = [(hull.stern, hull.stern), (hull.bow, hull.bow)]
owner = [(-0.17, -0.09), (0.10, 0.17)]
strake("paint", .52, 1.0, columns(ends[0], *owner, ends[1]), LOOK.skin, owner)
# below the belt the plates are narrow: seams without rivets
for cell, t0, t1 in (("wood", 0.0, .14), ("wood", .14, .30), ("iron", .30, .52)):
    strake(cell, t0, t1, columns(*ends), {**LOOK.block, "rivets": 0, "edge": None})
for cell, a, b in (("wood", 0, .14), ("wood", .14, .30), ("iron", .30, .52), ("paint", .52, 1.0)):
    # flat: a raised transom would show edge-on past the ends of the side plates
    face(ship, cell, [hull.point(hull.stern, a, 1), hull.point(hull.stern, a, -1), hull.point(hull.stern, b, -1),
                      hull.point(hull.stern, b, 1)], V(0, 0, -1), small_area=LOOK.small_area, bevel=LOOK.bevel, lift=0.0,
         shade=0.62 + 0.38 * min(a / .55, 1))
hull.strip(ship, "orange", .52, .0032, n=36)
hull.strip(ship, "orange", 1.0, .0058, n=36, lift=.002)
rod(ship, "orange", (-.06, .136, -.502), (.06, .136, -.502), .005)
lid(ship, hull, "deck", n=40, inset=.002)
for z in np.linspace(-.42, .36, 22):
    porthole(ship, hull, z, .74, .0075, lift=L)
side_rail(ship, hull, -.49, .47, n=22, height=.018, spacing=.036, cell="yellow")


def deck(z):
    return hull.sheer(z)


turret(ship, "turret_1", (0, deck(-.34), -.34), -1, s=1.15, length=.095, look=LOOK)
turret(ship, "turret_2", (0, deck(.265), .265), 1, s=1.10, length=.085, look=LOOK)

# midships house with blue walls
y = .130
house = prism(ship, "paint", octagon(0, -.045, .150, .235, .12), y, y + .052, lid_cell="deck",
              look=LOOK)
panes(ship, house, "dark", .35, .75, .012, .016, lift=L)
for side in (1, -1):
    prism(ship, "blue", rect(side * (.0757 + L), -.02, .004, .15), y, y + .052, look=LOOK)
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
base = prism(ship, "blue", octagon(0, .095, .130, .095, .22), y, y + .060, lid_cell="deck", look=LOOK)
panes(ship, base, "dark", .35, .72, .012, .014, lift=L)
rail(ship, [V(x, y + .060, z) for x, z in octagon(0, .095, .128, .093, .22)], .015, closed=True, cell="yellow")
mid = prism(ship, "paint", octagon(0, .095, .098, .072, .25), y + .060, y + .100, look=LOOK)
panes(ship, mid, "glass", .35, .8, .014, lift=L)
prism(ship, "deck", octagon(0, .095, .112, .086, .25), y + .100, y + .106)
rail(ship, [V(x, y + .106, z) for x, z in octagon(0, .095, .108, .082, .25)], .014, closed=True, cell="yellow")
top = prism(ship, "steel", octagon(0, .11, .056, .044, .25), y + .106, y + .136, inset=.004, look=LOOK)
panes(ship, top, "dark", .45, .8, .010, lift=L)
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
