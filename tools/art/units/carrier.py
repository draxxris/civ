"""The carrier: a grey hull with a blue flank under an overhanging planked flight deck, a starboard island with blue walls
and one funnel, and six parked propeller planes."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (Hull, Ship, V, dome, lid, octagon, output, oval, panes, patch, porthole, prism, propeller,  # noqa: E402
                        radar, raft, rail, rect, ring, rod, funnel, stripe, unit)

ship = Ship()
hull = Hull(
    stern=-0.48, bow=0.50,
    half=[(-0.48, .070), (-0.38, .098), (-0.15, .112), (0.15, .110), (0.32, .090), (0.43, .052), (0.50, .004)],
    keel=[(-0.48, .060), (-0.36, .008), (-0.20, .000), (0.30, .000), (0.44, .014), (0.50, .060)],
    sheer=[(-0.48, .155), (0.20, .155), (0.50, .175)],
    section=[(0, .16), (.14, .72), (.34, .93), (.62, 1.0), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "orange", 0.0, 0.26, n=34, steps=2)
hull.band(ship, "paint", 0.26, 1.0, n=34, steps=4)
hull.close_end(ship, "orange", hull.stern, [0, .14, .26], -1)
hull.close_end(ship, "paint", hull.stern, [.26, .62, 1.0], -1)
patch(ship, hull, "blue", .30, .97, (-0.30, -0.30), (0.10, 0.14))
hull.strip(ship, "orange", .28, .003, n=34)
hull.strip(ship, "yellow", .99, .003, n=34)
for z in np.linspace(-.40, .38, 24):
    porthole(ship, hull, z, .52, .008)
for z in np.linspace(.16, .36, 7):
    porthole(ship, hull, z, .76, .007)
for side in (1, -1):
    p = hull.point(.44, .72, side, .006)
    rod(ship, "yellow", p + V(0, .016, 0), p - V(0, .018, 0), .004)
    rod(ship, "yellow", p - V(0, .016, .014), p - V(0, .016, -.014), .004)

# the flight deck, a notched outline built of convex strips
DECK = 0.215
EDGE = [(-.50, .100), (-.46, .122), (-.27, .132), (-.22, .116), (-.14, .116), (-.09, .140), (.20, .140), (.25, .122),
        (.36, .122), (.46, .098), (.505, .058)]
for (z0, w0), (z1, w1) in zip(EDGE[:-1], EDGE[1:]):
    prism(ship, "steel", [(-w0, z0), (-w1, z1), (w1, z1), (w0, z0)], DECK - .016, DECK, lid_cell="deck")
for side in (1, -1):
    path = [V(side * w, DECK - .002, z) for z, w in EDGE]
    ship.tube("yellow", path, .0042, 4, (True, True))
    rail(ship, [p + V(-side * .004, 0, 0) for p in path], .012, .028, cell="yellow", r=.0012, mid=False)
    # the open hangar gallery under the deck, with its posts
    prism(ship, "paint", rect(side * .082, -.03, .030, .72), .153, .199)
    for z in np.linspace(-.42, .38, 17):
        w = float(np.interp(z, [e[0] for e in EDGE], [e[1] for e in EDGE]))
        rod(ship, "steel", (side * (w - .012), .153, z), (side * (w - .006), .201, z), .0032, 4)
        ship.box("dark", (side * .0975, .175, z + .022), (.002, .024, .022))
    rail(ship, [hull.point(z, 1.0, side) for z in np.linspace(-.42, .34, 8)], .018, .04, cell="steel")
    for z in (-.34, -.15, .02):
        prism(ship, "steel", rect(side * .108, z, .030, .042), .153, .171)
        rod(ship, "iron", (side * .112, .175, z), (side * .146, .185, z + .012), .004)
    for z0 in (.27, -.38):
        for k in range(4):
            w = float(np.interp(z0 + k * .026, [e[0] for e in EDGE], [e[1] for e in EDGE]))
            raft(ship, (side * (w - .004), .171, z0 + k * .026), .022, .014)
for z in (.50, -.49):
    for x in (-.04, .04):
        rod(ship, "steel", (x, .155, z * .95), (x, .201, z * .97), .004, 4)

# markings
Y = DECK + .0008
for z in (.40, -.40):
    ring(ship, "white", .0, Y, z, .058, .005, 22)
for x in (-.035, .035):
    for z in np.arange(-.30, .30, .12):
        stripe(ship, "white", (x, Y, z), (x, Y, z + .075), .004)


K = 1.18


def plane(x, z, heading=0.0):
    """A parked fighter, its nose toward the bow."""
    c, s = math.cos(heading), math.sin(heading)

    def p(px, py, pz):
        return V(x + (px * c + pz * s) * K, DECK + py * K, z + (pz * c - px * s) * K)

    def slab(cell, pts, y0, y1):
        prism(ship, cell, [(p(a, 0, b)[0], p(a, 0, b)[2]) for a, b in pts], DECK + y0 * K, DECK + y1 * K, bottom=True)

    ship.tube("paint", [p(0, .030, -.050), p(0, .028, -.015), p(0, .028, .022), p(0, .028, .040)],
              [.004, .012, .014, .011], 8, (True, True))
    ship.tube("iron", [p(0, .028, .040), p(0, .028, .048)], [.009, .006], 8, (False, True))
    ship.tube("glass", [p(0, .037, -.012), p(0, .042, .002), p(0, .037, .016)], [.002, .007, .003], 6)
    for side in (1, -1):
        slab("blue", [(side * .008, -.004), (side * .046, 0), (side * .046, .018), (side * .008, .024)], .022, .026)
        slab("yellow", [(side * .046, 0), (side * .058, .004), (side * .058, .015), (side * .046, .018)], .022, .026)
        slab("blue", [(side * .004, -.050), (side * .024, -.047), (side * .024, -.038), (side * .004, -.033)],
             .029, .032)
        rod(ship, "iron", p(side * .016, .024, .012), p(side * .018, .004, .014), .0022, 4)
        ship.tube("dark", [p(side * .015, .005, .014), p(side * .021, .005, .014)], .005, 7, (True, True))
    ship.poly("paint", [p(0, .033, -.050), p(0, .060, -.052), p(0, .058, -.040), p(0, .035, -.028)])
    ship.poly("yellow", [p(0, .035, -.028), p(0, .058, -.040), p(0, .060, -.052), p(0, .033, -.050)])
    for a in (0.3, math.pi / 2 + .3):
        d = V(math.cos(a), math.sin(a), 0)
        ship.box("iron", p(0, .028, .0495), (.040, .0045, .002),
                 axes=[V(d[0] * c, d[1], -d[0] * s), V(-d[1] * c, d[0], d[1] * s), V(s, 0, c)])


for x, z in [(.066, .385), (.005, .29), (.055, .17), (.040, .045), (.042, -.085), (.038, -.215)]:
    plane(x, z, .10)

# the island on the starboard side
ship.part("hull")
ix = -.085
low = prism(ship, "paint", octagon(ix, -.035, .082, .215, .14), DECK, DECK + .066, lid_cell="deck")
for q in (low[i] for i in (0, 2, 4, 6)):
    a, b, c, d = q
    if np.linalg.norm(b - a) > .08:
        n = unit(np.cross(b - a, d - a)) * .0015
        for u0, u1 in ((.04, .34), (.37, .66)):
            ship.poly("blue", [a + (b - a) * u0 + n, a + (b - a) * u1 + n, d + (c - d) * u1 + n, d + (c - d) * u0 + n])
rail(ship, [V(x, DECK + .066, z) for x, z in octagon(ix, -.035, .078, .21, .14)], .015, closed=True, cell="yellow")
mid = prism(ship, "light", octagon(ix, .02, .068, .092, .22), DECK + .066, DECK + .106)
panes(ship, mid, "glass", .35, .8, .011, .005)
prism(ship, "yellow", octagon(ix, .02, .080, .104, .22), DECK + .106, DECK + .111)
rail(ship, [V(x, DECK + .111, z) for x, z in octagon(ix, .02, .077, .101, .22)], .013, closed=True, cell="yellow")
top = prism(ship, "light", octagon(ix, .025, .048, .058, .25), DECK + .111, DECK + .142, inset=.003)
panes(ship, top, "dark", .4, .8, .009, .004)
prism(ship, "yellow", octagon(ix, .025, .054, .064, .25), DECK + .142, DECK + .148)
# ladder
for k in range(8):
    ship.box("yellow", (ix + .002, DECK + .006 + k * .008, .078 + .010 - k * .001), (.026, .003, .006))
for x in (-.012, .016):
    rod(ship, "yellow", (ix + x, DECK, .09), (ix + x, DECK + .068, .083), .002, 4)
funnel(ship, ix, -.085, DECK + .066, DECK + .215, .028, .032)
# mast, antenna and dish
mx, mz = ix, .012
rod(ship, "steel", (mx, DECK + .148, mz), (mx, DECK + .235, mz), .0065, 7)
for dy in (.17, .20):
    rod(ship, "steel", (mx - .022, DECK + dy, mz), (mx + .022, DECK + dy, mz), .0026, 4, (True, True))
rod(ship, "iron", (mx, DECK + .235, mz), (mx, DECK + .285, mz), .0018, 3)
radar(ship, "radar_1", (mx, DECK + .246, mz), .055, .022)
ship.part("radar_2", pivot=(ix, DECK + .18, .052))
rim = [V(ix + .024 * math.cos(a), DECK + .186 + .024 * math.sin(a), .058) for a in np.linspace(0, math.tau, 15)[:-1]]
ship.poly("white", rim)
ship.poly("steel", rim[::-1])
rod(ship, "iron", (ix, DECK + .186, .058), (ix, DECK + .186, .072), .002, 4)
rod(ship, "steel", (ix, DECK + .186, .058), (ix, DECK + .178, .046), .004, 5)
ship.part("hull")
rod(ship, "steel", (ix, DECK + .148, .046), (ix, DECK + .18, .046), .004)

propeller(ship, "propeller_1", (.045, .030, -.452), .028)
propeller(ship, "propeller_2", (-.045, .030, -.452), .028)

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [V(side * .147, .185, z + .012) for z in (-.34, -.15, .02)])

ship.write(output("carrier"))
