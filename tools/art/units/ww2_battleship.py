"""The WW2 battleship, on Iowa lines: two grey triple turrets forward and one aft, a blue band along each flank, a lattice
tower over a blue-sided bridge, two yellow-banded funnels, secondary mounts, boats and stern cranes."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, aa_mount, boat, disc, funnel, lattice, lid, octagon, output, oval, panes,  # noqa: E402
                        patch, porthole, prism, propeller, radar, rail, rect, rod, side_rail, turret)
from ship_plates import close_stem, plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "ww2_battleship", (0.22, 0.506, 1.403))
hull = Hull(
    stern=-0.68, bow=0.72,
    half=[(-0.68, .052), (-0.55, .084), (-0.30, .100), (0.22, .100), (0.46, .078), (0.61, .042), (0.72, .004)],
    keel=[(-0.68, .060), (-0.54, .008), (-0.34, .000), (0.48, .000), (0.65, .012), (0.72, .055)],
    sheer=[(-0.68, .125), (0.20, .125), (0.50, .140), (0.72, .180)],
    section=[(0, .14), (.14, .70), (.34, .93), (.62, 1.0), (1.0, .99)])

ship.part("hull")
hull.band(ship, "iron", 0.0, 0.34, n=40, steps=3)
hull.band(ship, "paint", 0.34, 1.0, n=40, steps=4)
hull.close_end(ship, "iron", hull.stern, [0, .14, .34], -1)
hull.close_end(ship, "paint", hull.stern, [.34, .62, 1.0], -1)
# the stem, closed: the two sides stop short of each other
close_stem(ship, hull, ("iron", 0, 0.34), ("paint", 0.34, 1))
patch(ship, hull, "blue", .36, .72, (-0.54, -0.48), (0.36, 0.46), n=40)
patch(ship, hull, "blue", .72, .97, (-0.48, -0.44), (-0.10, -0.16), n=18)
patch(ship, hull, "blue", .72, .90, (0.14, 0.20), (0.46, 0.50), n=18)
hull.strip(ship, "steel", 1.0, .0032, n=40)
hull.strip(ship, "yellow", 1.0, .0058, z0=.56, z1=.72, n=10, lift=.002)
lid(ship, hull, "light", n=40, inset=.002)
for z in np.linspace(-.60, .58, 28):
    porthole(ship, hull, z, .76, .0065)
side_rail(ship, hull, -.67, .70, n=25, height=.018, spacing=.048)


def deck(z):
    return hull.sheer(z)


# Iowa layout: two triple turrets forward, the second raised, and one aft
for name, z, facing, lift in (("turret_1", .455, 1, 0), ("turret_2", .200, 1, .032), ("turret_3", -.400, -1, 0)):
    y = deck(z)
    ship.part("hull")
    if lift:
        prism(ship, "paint", oval(0, z, .050, .050, 14), y, y + lift)
    prism(ship, "orange", oval(0, z, .058, .058, 16), y + lift, y + lift + .004)
    turret(ship, name, (0, y + lift + .002, z), facing, s=1.18, barrels=3, ring_cell="steel", length=.105, elevate=.05)

# superstructure
y = .127
ship.part("hull")
base = prism(ship, "paint", octagon(0, -.045, .146, .285, .12), y, y + .040, lid_cell="light")
panes(ship, base, "dark", .3, .7, .010, .018)
rail(ship, [V(x, y + .040, z) for x, z in octagon(0, -.045, .142, .281, .12)], .014, closed=True)
for side in (1, -1):
    rod(ship, "orange", (side * .072, y + .040, .055), (side * .055, y + .040, .096), .004, 4)
# bridge: blue-sided
low = prism(ship, "blue", octagon(0, .045, .112, .098, .24), y + .040, y + .085)
panes(ship, low, "dark", .4, .72, .011, .010)
prism(ship, "light", octagon(0, .045, .122, .108, .24), y + .085, y + .091)
rail(ship, [V(x, y + .091, z) for x, z in octagon(0, .045, .118, .104, .24)], .013, closed=True)
up = prism(ship, "paint", octagon(0, .050, .094, .074, .25), y + .091, y + .128)
panes(ship, up, "glass", .4, .8, .012, .004, frame="steel")
prism(ship, "light", octagon(0, .050, .104, .084, .25), y + .128, y + .135)
rail(ship, [V(x, y + .135, z) for x, z in octagon(0, .050, .100, .080, .25)], .012, closed=True)

# the lattice tower and its director
top = y + .135
lattice(ship, 0, .050, top, top + .135, .028, .018, bays=4)
prism(ship, "light", octagon(0, .050, .072, .062, .3), top + .135, top + .145, bottom=True)
rail(ship, [V(x, top + .145, z) for x, z in octagon(0, .050, .070, .060, .3)], .012, closed=True, mid=False)
head = prism(ship, "paint", octagon(0, .050, .048, .046, .3), top + .145, top + .175)
panes(ship, head, "dark", .45, .8, .010, .004)
disc(ship, "orange", 0, top + .175, .050, .014, .014, 10)
rod(ship, "steel", (-.064, top + .162, .050), (.064, top + .162, .050), .0028, 5, (True, True))
radar(ship, "radar_1", (0, top + .208, .050), .058, .022)

# funnels
for z, h in ((-.030, .200), (-.105, .215)):
    prism(ship, "light", octagon(0, z, .078, .068, .25), y + .040, y + .078)
    funnel(ship, 0, z, y + .078, y + h + .03, .030, .030, rake=.006, band="orange")
    for side in (1, -1):
        ship.box("steel", (side * .032, y + .14, z), (.005, .10, .006))

# after director, secondary mounts and boats
aft = prism(ship, "paint", octagon(0, -.170, .070, .060, .25), y + .040, y + .095)
panes(ship, aft, "dark", .55, .8, .009, .006)
disc(ship, "steel", 0, y + .095, -.170, .020, .016, 12)
rod(ship, "iron", (-.038, y + .106, -.170), (.038, y + .106, -.170), .0045, 7, (True, True))
rod(ship, "steel", (0, y + .111, -.170), (0, y + .175, -.170), .0028, 5)
for side in (1, -1):
    for z in (.000, -.062, -.140):
        aa_mount(ship, side * .054, y + .040, z, side, 1.05)
    aa_mount(ship, side * .078, deck(.10), .112, 1, 1.25)
    aa_mount(ship, side * .066, deck(-.23), -.228, -1, 1.15)
    boat(ship, side * .086, y + .030, .050, .066, .026, inner="orange")
    boat(ship, side * .088, y + .030, -.060, .072, .026, inner="orange")
    for z in (.030, .072, -.082, -.035):
        rod(ship, "steel", (side * .078, y, z), (side * .086, y + .032, z), .0028, 4)

# stern cranes
for side, name in ((1, "crane"), (-1, "crane")):
    ship.part("hull")
    x = side * .040
    rod(ship, "paint", (x, deck(-.625), -.625), (x, deck(-.625) + .045, -.625), .009, 8)
    ship.part(name, pivot=(0, deck(-.625) + .045, -.625))
    tip = V(x * 1.5, deck(-.625) + .085, -.677)
    rod(ship, "steel", (x, deck(-.625) + .045, -.625), tip, .0048, 6, (True, True))
    ship.rope((x, deck(-.625) + .07, -.625), tip, .0015)
    ship.rope(tip, tip - V(0, .04, 0), .0015)

# deck fittings
ship.part("hull")
for x, z, w, l, c in [(.020, .62, .014, .022, "steel"), (-.022, .59, .018, .014, "steel"), (0, .66, .012, .028, "steel"),
                      (.030, .57, .040, .010, "orange"), (.050, -.59, .016, .016, "steel"),
                      (-.070, .150, .014, .026, "steel"), (.070, .150, .014, .026, "steel"),
                      (.072, .32, .012, .016, "orange"), (-.072, .32, .012, .016, "steel"),
                      (.070, -.30, .014, .02, "steel"), (-.070, -.30, .014, .02, "steel")]:
    ship.box(c, (x, deck(z) + .006, z), (w, .012, l))
for x in (-.016, .016):
    rod(ship, "iron", (x, deck(.61) + .004, .61), (x * .4, deck(.69) + .004, .69), .0024)
rod(ship, "steel", (0, deck(.71), .71), (0, deck(.71) + .06, .71), .002, 4)
rod(ship, "steel", (0, deck(-.67), -.67), (0, deck(-.67) + .09, -.67), .0024, 5)

propeller(ship, "propeller_1", (.038, .030, -.652), .028)
propeller(ship, "propeller_2", (-.038, .030, -.652), .028)

ship.part("hull")
ship.searchlight((.050, .127 + .091, .046), (1, 0, .3), cell="steel")
ship.write(output("ww2_battleship"))
