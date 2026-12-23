"""The battleship: a long grey hull with a blue lens on each flank, a red bottom, four owner-coloured triple turrets on a
pale plank deck and a tall fire-control mast. No funnels, by request."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, aa_mount, boat, disc, lattice, lid, octagon, output, oval, panes, patch,  # noqa: E402
                        porthole, prism, propeller, radar, rail, rect, rod, side_rail, turret)

ship = Ship()
hull = Hull(
    stern=-0.50, bow=0.52,
    half=[(-0.50, .044), (-0.40, .078), (-0.18, .096), (0.10, .095), (0.30, .078), (0.42, .048), (0.52, .004)],
    keel=[(-0.50, .060), (-0.38, .008), (-0.20, .000), (0.30, .000), (0.45, .012), (0.52, .055)],
    sheer=[(-0.50, .122), (0.10, .122), (0.32, .132), (0.52, .165)],
    section=[(0, .14), (.14, .70), (.34, .93), (.62, 1.0), (1.0, .99)])

ship.part("hull")
hull.band(ship, "wood", 0.0, 0.34, n=40, steps=3)
hull.band(ship, "paint", 0.34, 1.0, n=40, steps=4)
hull.close_end(ship, "wood", hull.stern, [0, .14, .34], -1)
hull.close_end(ship, "paint", hull.stern, [.34, .62, 1.0], -1)


def lens(cell, t0, t1, z0, z1, out):
    """A long pointed-oval plate, widest half way up."""
    mid = (t0 + t1) / 2
    patch(ship, hull, cell, t0, mid, (z0 + .09, z0), (z1 - .09, z1), out=out, n=18)
    patch(ship, hull, cell, mid, t1, (z0, z0 + .09), (z1, z1 - .09), out=out, n=18)


lens("blue", .38, .90, -.22, .20, .005)
hull.strip(ship, "iron", .34, .003, n=40)
hull.strip(ship, "steel", 1.0, .0032, n=40)
hull.strip(ship, "yellow", 1.0, .0055, z0=.36, z1=.52, n=10, lift=.002)
hull.strip(ship, "yellow", 1.0, .0055, z0=-.50, z1=-.42, n=5, lift=.002)
lid(ship, hull, "teak", n=40, inset=.002)
for z in np.linspace(-.42, .40, 28):
    porthole(ship, hull, z, .75, .0068)
for side in (1, -1):
    p = hull.point(.44, .72, side, .006)
    rod(ship, "iron", p + V(0, .016, 0), p - V(0, .018, 0), .004)
    rod(ship, "iron", p - V(0, .016, .014), p - V(0, .016, -.014), .004)
side_rail(ship, hull, -.49, .49, n=24, height=.016, spacing=.036)


def deck(z):
    return hull.sheer(z)


# four triple turrets, the inner pair raised to fire over the outer
for name, z, facing, lift in (("turret_1", .335, 1, 0), ("turret_2", .195, 1, .030),
                              ("turret_3", -.230, -1, .030), ("turret_4", -.370, -1, 0)):
    y = deck(z)
    ship.part("hull")
    if lift:
        prism(ship, "paint", oval(0, z, .048, .048, 14), y, y + lift)
    ring_y = y + lift
    prism(ship, "yellow", oval(0, z, .057, .057, 16), ring_y, ring_y + .004)
    turret(ship, name, (0, ring_y + .002, z), facing, s=1.15, barrels=3, cell="blue", ring_cell="steel", length=.105,
           elevate=.05)

# superstructure: stacked decks, narrowing
y = .124
ship.part("hull")
base = prism(ship, "paint", octagon(0, -.030, .140, .250, .14), y, y + .050, lid_cell="light")
panes(ship, base, "dark", .35, .72, .012, .018)
rail(ship, [V(x, y + .050, z) for x, z in octagon(0, -.030, .136, .246, .14)], .015, closed=True)
second = prism(ship, "light", octagon(0, .015, .112, .135, .22), y + .050, y + .092)
panes(ship, second, "dark", .3, .7, .011, .012)
rail(ship, [V(x, y + .092, z) for x, z in octagon(0, .015, .108, .131, .22)], .014, closed=True)
third = prism(ship, "paint", octagon(0, .035, .084, .078, .25), y + .092, y + .128, inset=.005)
panes(ship, third, "glass", .4, .8, .013, .004, frame="steel")
prism(ship, "light", octagon(0, .035, .092, .086, .25), y + .128, y + .135)
rail(ship, [V(x, y + .135, z) for x, z in octagon(0, .035, .088, .082, .25)], .013, closed=True)
# aft director block where the funnels would have stood
block = prism(ship, "light", octagon(0, -.095, .078, .080, .25), y + .050, y + .082)
panes(ship, block, "dark", .3, .7, .010, .010)
disc(ship, "paint", 0, y + .082, -.095, .026, .022, 12)
rod(ship, "iron", (-.045, y + .097, -.095), (.045, y + .097, -.095), .005, 7, (True, True))
disc(ship, "steel", 0, y + .104, -.095, .014, .012, 10)
for side in (1, -1):
    for z in (-.035, -.135):
        aa_mount(ship, side * .050, y + .050, z, 1 if z > -.1 else -1, 1.1)
    aa_mount(ship, side * .040, y + .092, -.03, 1)
    boat(ship, side * .088, y + .008, -.095, .080, .026)

# the fire-control mast
top = y + .135
lattice(ship, 0, .028, top, top + .105, .028, .013, bays=4)
rod(ship, "paint", (0, top, .028), (0, top + .115, .028), .010, 8)
prism(ship, "paint", octagon(0, .028, .070, .058, .3), top + .058, top + .072, bottom=True)
rail(ship, [V(x, top + .072, z) for x, z in octagon(0, .028, .068, .056, .3)], .012, closed=True, mid=False)
head = prism(ship, "light", octagon(0, .028, .050, .048, .3), top + .105, top + .138, bottom=True)
panes(ship, head, "dark", .45, .8, .010, .004)
disc(ship, "paint", 0, top + .138, .028, .018, .016, 10)
for dy, w in ((.088, .075), (.125, .055)):
    rod(ship, "steel", (-w, top + dy, .028), (w, top + dy, .028), .0028, 5, (True, True))
radar(ship, "radar_1", (0, top + .170, .028), .072, .024)
rod(ship, "iron", (0, top + .154, .016), (0, top + .235, .016), .002, 4)
disc(ship, "orange", 0, top + .235, .016, .006, .012, 8)

# deck fittings
for x, z, w, l in [(.022, .43, .014, .022), (-.024, .41, .018, .014), (0, .47, .012, .028), (.06, -.45, .016, .016),
                   (-.04, -.46, .022, .014), (.082, .14, .014, .026), (-.082, .14, .014, .026), (.07, .27, .014, .018),
                   (-.07, .27, .014, .018), (.075, -.29, .014, .02), (-.075, -.29, .014, .02)]:
    ship.box("steel", (x, deck(z) + .006, z), (w, .012, l))
for x in (-.018, .018):
    rod(ship, "iron", (x, deck(.42) + .004, .42), (x * .4, deck(.49) + .004, .49), .0024)
rod(ship, "steel", (0, deck(.51), .51), (0, deck(.51) + .06, .51), .002, 4)

propeller(ship, "propeller_1", (.040, .030, -.472), .028)
propeller(ship, "propeller_2", (-.040, .030, -.472), .028)

ship.write(output("battleship"))
