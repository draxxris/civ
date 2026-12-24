"""The nuclear carrier, on Nimitz lines: a huge grey angled flight deck over a blue-banded hull, a small starboard island
aft of midships with a lattice mast and domes, and six parked jets. No funnel."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, disc, dome, lattice, lid, octagon, output, panes, patch, porthole, prism,  # noqa: E402
                        propeller, radar, raft, rail, rect, rod, stripe, unit)

ship = Ship()
hull = Hull(
    stern=-0.49, bow=0.49,
    half=[(-0.49, .084), (-0.34, .095), (0.10, .095), (0.26, .078), (0.40, .044), (0.49, .004)],
    keel=[(-0.49, .060), (-0.36, .006), (-0.20, .000), (0.28, .000), (0.42, .016), (0.49, .060)],
    sheer=[(-0.49, .140), (0.49, .140)],
    section=[(0, .20), (.14, .72), (.34, .92), (.62, 1.0), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "iron", 0.0, 0.26, n=34, steps=2)
hull.band(ship, "paint", 0.26, 1.0, n=34, steps=4)
hull.close_end(ship, "iron", hull.stern, [0, .14, .26], -1)
hull.close_end(ship, "paint", hull.stern, [.26, .62, 1.0], -1)
patch(ship, hull, "blue", .40, .97, (-0.47, -0.45), (0.24, 0.34), n=30)
hull.strip(ship, "steel", .40, .003, n=34)
for z in np.linspace(-.42, .34, 22):
    porthole(ship, hull, z, .66, .008)

# the flight deck: convex slabs running between a port and a starboard edge (+X is port)
DECK = 0.205
#        z     starboard  port
EDGE = [(-.505, -.108, .092), (-.42, -.122, .112), (-.26, -.140, .128), (-.20, -.140, .172), (.02, -.140, .176),
        (.10, -.116, .176), (.18, -.102, .150), (.22, -.098, .096), (.36, -.082, .080), (.505, -.054, .054)]


def width(z, side):
    return float(np.interp(z, [e[0] for e in EDGE], [e[2 if side > 0 else 1] for e in EDGE]))


for (z0, s0, p0), (z1, s1, p1) in zip(EDGE[:-1], EDGE[1:]):
    prism(ship, "iron", [(s0, z0), (s1, z1), (p1, z1), (p0, z0)], DECK - .018, DECK, lid_cell="steel")
for side in (1, -1):
    path = [V(width(z, side), DECK - .003, z) for z, *_ in EDGE]
    ship.tube("light", path, .0042, 4, (True, True))
    rail(ship, [p + V(-side * .005, 0, 0) for p in path], .008, .04, cell="iron", r=.0011, mid=False)
    # the gallery below the deck: a set-in wall, braces, boats' bays and sponsons
    prism(ship, "light", rect(side * .082, -.05, .030, .72), .138, .188)
    for z in np.linspace(-.44, .34, 16):
        w = abs(width(z, side))
        rod(ship, "steel", (side * .094, .140, z), (side * (w - .008), .188, z), .0032, 4)
        ship.box("dark", (side * .0975, .162, z + .024), (.002, .024, .026))
    for z, l in ((-.33, .07), (-.10, .09), (.13, .06)):
        x = side * (abs(width(z, side)) - .012)
        prism(ship, "light", octagon(x, z, .040, l, .25), .160, .178, bottom=True)
        rail(ship, [V(x + side * .018, .178, z - l * .4), V(x + side * .018, .178, z + l * .4)], .012, .02, cell="iron")
    for z in (-.24, .02, .22):
        for k in range(3):
            raft(ship, (side * .104, .168, z + k * .022), .018, .008, cell="white")
# the stern gallery
prism(ship, "light", rect(0, -.50, .13, .026), .110, .150, bottom=True)
for x in (-.04, 0, .04):
    ship.box("dark", (x, .132, -.514), (.024, .020, .002))
    rod(ship, "steel", (x, .150, -.495), (x, .188, -.495), .004, 4)

# markings
Y = DECK + .0008
AFT, FORE = V(.030, Y, -.495), V(.140, Y, .060)  # the angled landing strip runs out to port
along = unit(FORE - AFT)
across = V(along[2], 0, -along[0])
length = float(np.linalg.norm(FORE - AFT))
for off in (-.040, .036):
    stripe(ship, "white", AFT + across * off, FORE + across * off, .005)
for k in range(9):
    a = AFT + along * (length * k / 9 + .008)
    stripe(ship, "white", a, a + along * .034, .004)
for x in (-.036, .006):  # bow catapults
    stripe(ship, "white", (x, Y + .0002, .13), (x * .6, Y + .0002, .485), .0035)
    stripe(ship, "iron", (x + .009, Y, .13), (x * .6 + .008, Y, .48), .003)
for z in np.linspace(.16, .46, 5):
    stripe(ship, "white", (-.015, Y, z), (-.015, Y, z + .032), .004)
for k, z in enumerate((-.40, -.37, -.34, -.31)):
    stripe(ship, "iron", AFT + along * (.05 + .03 * k) - across * .04, AFT + along * (.05 + .03 * k) + across * .036,
           .0024)
stripe(ship, "yellow", (-.064, Y, -.05), (-.040, Y, .20), .004)
stripe(ship, "white", (-.05, Y, .25), (.05, Y, .25), .005)


def jet(x, z, heading=0.0):
    """A parked twin-tail jet, nose toward +Z turned by heading."""
    c, s = math.cos(heading), math.sin(heading)
    K = 1.12

    def p(px, py, pz):
        return V(x + (px * c + pz * s) * K, DECK + py * K, z + (pz * c - px * s) * K)

    def slab(cell, pts, y0, y1):
        prism(ship, cell, [(p(a, 0, b)[0], p(a, 0, b)[2]) for a, b in pts], DECK + y0 * K, DECK + y1 * K, bottom=True)

    ship.tube("paint", [p(0, .022, -.034), p(0, .023, -.008), p(0, .022, .026), p(0, .020, .058)],
              [.008, .010, .008, .001], 7, (True, False))
    ship.tube("glass", [p(0, .030, .010), p(0, .036, .022), p(0, .028, .036)], [.002, .0062, .002], 6)
    for side in (1, -1):
        slab("light", [(side * .006, .022), (side * .040, -.012), (side * .040, -.024), (side * .006, -.022)],
             .020, .023)
        slab("light", [(side * .006, -.028), (side * .025, -.046), (side * .025, -.054), (side * .006, -.046)],
             .020, .023)
        fin = [p(side * .009, .028, -.018), p(side * .018, .050, -.044), p(side * .016, .050, -.053),
               p(side * .008, .028, -.040)]
        ship.poly("steel", fin)
        ship.poly("steel", fin[::-1])
        ship.tube("iron", [p(side * .005, .021, -.034), p(side * .005, .021, -.046)], .005, 7, (False, True))
        rod(ship, "iron", p(side * .010, .018, -.006), p(side * .013, .003, -.006), .0022, 4)
    rod(ship, "iron", p(0, .016, .032), p(0, .003, .034), .0022, 4)


jet(-.030, -.425, .15)
jet(.042, -.440, .15)
jet(-.065, -.330, .35)
jet(.070, -.255, .30)
jet(.085, .175, -.55)
jet(-.050, .300, .55)

# the island, on the starboard edge and aft of midships
ship.part("hull")
ix, iz = -.096, -.135
y = DECK
low = prism(ship, "paint", octagon(ix, iz, .066, .150, .14), y, y + .062)
panes(ship, low, "dark", .55, .80, .010, .006)
prism(ship, "light", octagon(ix, iz + .004, .078, .136, .16), y + .062, y + .068, bottom=True)
bridge = prism(ship, "paint", octagon(ix, iz + .012, .064, .106, .2), y + .068, y + .096)
panes(ship, bridge, "glass", .3, .82, .012, .004)
prism(ship, "yellow", octagon(ix, iz + .012, .080, .122, .2), y + .096, y + .103, bottom=True, lid_cell="light")
rail(ship, [V(x, y + .103, z) for x, z in octagon(ix, iz + .012, .076, .118, .2)], .012, closed=True, cell="yellow")
flyco = prism(ship, "paint", octagon(ix, iz + .030, .052, .060, .22), y + .103, y + .128)
panes(ship, flyco, "glass", .3, .82, .010, .004)
prism(ship, "yellow", octagon(ix, iz + .030, .062, .070, .22), y + .128, y + .134, lid_cell="light")
for px, py, pz, r in [(ix, .157, iz + .050, .019), (ix + .002, .122, iz - .048, .015), (ix - .016, .147, iz + .012, .009)]:
    rod(ship, "steel", (px, y + .10, pz), (px, y + py - r * .7, pz), .005, 6)
    dome(ship, "white", (px, y + py, pz), r, 7, 12)
# mast
lattice(ship, ix, iz - .016, y + .103, y + .225, .022, .008, bays=4, r=.0032)
for dy, w in ((.165, .040), (.198, .030)):
    rod(ship, "steel", (ix - w, y + dy, iz - .016), (ix + w, y + dy, iz - .016), .0028, 5, (True, True))
prism(ship, "paint", rect(ix, iz - .016, .032, .032), y + .225, y + .232, bottom=True)
radar(ship, "radar_1", (ix, y + .247, iz - .016), .048, .016)
dome(ship, "white", (ix, y + .288, iz - .016), .010, 6, 10)
rod(ship, "iron", (ix, y + .26, iz - .03), (ix, y + .31, iz - .03), .0016, 3)
radar(ship, "radar_2", (ix, y + .148, iz - .050), .046, .024)
for z, py in [(iz - .045, .022), (iz - .008, .022), (iz + .030, .022), (iz - .026, .044), (iz + .045, .044)]:
    for side in (1, -1):
        ship.box("orange", (ix + side * .035, y + py, z), (.008, .012, .026))
# deck tractors by the island
for x, z in [(-.104, -.030), (-.104, .002), (-.090, -.245), (.150, -.11)]:
    prism(ship, "orange", rect(x, z, .020, .026), DECK + .004, DECK + .015, inset=.002)
    ship.box("iron", (x, DECK + .004, z), (.024, .008, .018))

for k, x in enumerate((-.055, -.022, .022, .055)):
    propeller(ship, f"propeller_{k + 1}", (x, .028, -.462), .022)

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [V(side * (abs(width(z, side)) + .012), .182, z) for z in (-.33, -.10, .13)])

ship.write(output("nuclear_carrier"))
