"""The construction ship: a catamaran with a deck across it, an orange lattice gantry carrying two yellow robot arms, a grey
girder across the bows, a blue cab and glowing lamps."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import (OffsetHull, Ship, V, disc, lid, octagon, output, panes, patch, prism, rail, rect, rod,  # noqa: E402
                        unit)
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "construct_ship", (0.763, 0.627, 1.001))
ship.plating.sheet = (.32, 1)  # the decks are laid in big sheets
PX = .235  # pontoon centres
pontoons = []
for side in (1, -1):
    pontoon = OffsetHull(
        side * PX, 0, stern=-0.45, bow=0.50,
        half=[(-0.45, .070), (-0.38, .100), (0.22, .100), (0.38, .082), (0.50, .022)],
        keel=[(-0.45, .040), (-0.36, .000), (0.34, .000), (0.50, .050)],
        sheer=[(-0.45, .135), (-0.36, .155), (0.20, .155), (0.34, .145), (0.50, .100)],
        section=[(0, .45), (.20, .86), (.45, 1.0), (.66, .98), (1.0, .66)])
    pontoons.append((side, pontoon))
    ship.part("hull")
    pontoon.band(ship, "iron", 0.0, 0.62, n=26, steps=3)
    pontoon.band(ship, "yellow", 0.62, 0.66, n=26, steps=1, out=.001)
    pontoon.band(ship, "paint", 0.62, 1.0, n=26, steps=3)
    for z, facing in ((pontoon.stern, -1), (pontoon.bow, 1)):
        pontoon.close_end(ship, "iron", z, [0, .20, .62], facing)
        pontoon.close_end(ship, "paint", z, [.62, .66, 1.0], facing)
    lid(ship, pontoon, "light", n=26)
    # blue armour plates on the outer flank
    patch(ship, pontoon, "blue", .60, .99, (-0.26, -0.22), (0.17, 0.11), out=.008, sides=(side,))
    for z in (-.13, -.02, .08):
        ship.tube("steel", [pontoon.point(z, t, side, .009) for t in (.63, .80, .97)], .0022, 3)
    pontoon.strip(ship, "yellow", 1.0, .0038, n=26, out=0)
    pontoon.strip(ship, "steel", .62, .0044, n=26)
    cx = side * PX
    # bow hatch, yellow chevrons and cleats
    prism(ship, "paint", octagon(cx, .355, .086, .095, .3), .140, .162, inset=.012)
    for dx in (-.008, .010):
        rod(ship, "yellow", (cx + dx - .022, .156, .405), (cx + dx + .002, .140, .452), .0038, 4)
    for dx in (-.026, .026):
        for z in (.39, .425):
            y = float(np.interp(z, [.34, .50], [.147, .102]))
            rod(ship, "iron", (cx + dx, y - .004, z), (cx + dx, y + .018, z), .006, 7)
            rod(ship, "iron", (cx + dx, y + .016, z - .012), (cx + dx, y + .016, z + .016), .0055, 7, (True, True))
    # lamps at the bow and jets astern
    rod(ship, "iron", (cx, .072, .488), (cx, .072, .508), .022, 10)
    rod(ship, "glow", (cx, .072, .506), (cx, .072, .512), .017, 10)
    rod(ship, "iron", (cx, .085, -.44), (cx, .085, -.485), .040, 14)
    rod(ship, "steel", (cx, .085, -.455), (cx, .085, -.47), .045, 14, (True, True))
    rod(ship, "glow", (cx, .085, -.484), (cx, .085, -.489), .028, 14)
    for z in np.linspace(-.34, .22, 9):
        disc(ship, "iron", cx + side * .052, .155, z, .0055, .006, 6)
        disc(ship, "iron", cx - side * .052, .155, z, .0055, .006, 6)
    for z in (-.29, -.05, .24):
        p = pontoon.point(z, .70, side, .009)
        ship.box("iron", p, (.010, .020, .044))


def plate(x, z, w, l, cell="paint", y=.168, h=.006):
    prism(ship, cell, rect(x, z, w, l), y - h, y)


# the bridging deck
ship.part("hull")
prism(ship, "light", rect(0, -.10, .40, .50), .092, .162, bottom=True)
prism(ship, "steel", rect(0, .165, .38, .030), .105, .150, bottom=True)
for x in () if ship.plating else (-.135, -.045, .045, .135):
    for z in (-.29, -.19, -.08, .03, .11):
        plate(x, z, .084, .094, "paint" if (int(round(x * 100)) + int(round(z * 100))) % 2 else "light", .1665)
if ship.plating:
    for x in (-.0875, .0875):
        for z in (-.2625, -.09, .0825):
            ship.plating.face("paint", [V(x + a, .1665, z + b) for a, b in
                                        ((-.085, -.084), (-.085, .084), (.085, .084), (.085, -.084))], V(0, 1, 0))
for x, z, w, l in [(.11, -.25, .05, .07), (-.12, -.30, .07, .04), (.14, .07, .03, .09), (-.14, -.03, .035, .08)]:
    plate(x, z, w, l, "orange", .170)
for x in (-.08, .08):
    rod(ship, "iron", (x, .09, .17), (x, .09, .19), .018, 9, (True, True))
ship.box("orange", (.0, .130, .184), (.085, .022, .012))
ship.box("yellow", (.0, .130, .190), (.040, .008, .006))


def beam(a, b, size, cell="orange"):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    u = unit(np.cross(d, V(0, 0, 1) if abs(d[2]) < .9 else V(0, 1, 0)))
    ship.box(cell, (a + b) / 2, (np.linalg.norm(b - a), size, size), axes=[d, u, np.cross(d, u)])


# the gantry: two lattice legs and a twin rail on top
GZ, TOP = -.015, .545
for side in (1, -1):
    x = side * .205
    for dz in (-.052, .052):
        beam((x, .162, GZ + dz), (x, TOP, GZ + dz * .78), .022)
        prism(ship, "yellow", rect(x, GZ + dz, .046, .040), .162, .192, inset=.012)
    levels = np.linspace(.20, TOP - .045, 6)
    for k, (y0, y1) in enumerate(zip(levels[:-1], levels[1:])):
        w0 = .052 - .011 * (y0 - .16) / .385
        w1 = .052 - .011 * (y1 - .16) / .385
        s = 1 if k % 2 else -1
        beam((x, y0, GZ - w0 * s), (x, y1, GZ + w1 * s), .010)
        beam((x, y1, GZ - w1), (x, y1, GZ + w1), .010)
    prism(ship, "orange", rect(x, GZ, .042, .126), TOP - .045, TOP)
    prism(ship, "yellow", rect(x, GZ, .050, .134), TOP - .008, TOP + .006)
    prism(ship, "yellow", rect(x + side * .010, GZ, .038, .100), TOP - .046, TOP - .036)
    for dz in (-.025, .025):
        ship.box("orange", (x + side * .024, TOP - .022, GZ + dz), (.012, .012, .028))
    rod(ship, "iron", (x, TOP, GZ - .045), (x, TOP + .07, GZ - .045), .0025, 5)
    disc(ship, "orange", x, TOP + .07, GZ - .045, .006, .012, 7)
for dz in (-.042, .042):
    beam((-.20, TOP - .012, GZ + dz), (.20, TOP - .012, GZ + dz), .030)
    beam((-.19, TOP + .006, GZ + dz), (.19, TOP + .006, GZ + dz), .008, "iron")
    for x in (-.11, .11):
        ship.box("yellow", (x, TOP - .012, GZ + dz), (.022, .036, .036))
for x in np.linspace(-.17, .17, 8):
    beam((x, TOP - .018, GZ - .04), (x, TOP - .018, GZ + .04), .008, "iron")

# the two arms, hanging from trolleys on the gantry
ship.part("crane", pivot=(0, TOP - .03, GZ))
for side in (1, -1):
    s = side
    mount = V(s * .095, TOP - .020, GZ + .01)
    shoulder = mount + V(0, -.075, .012)
    elbow = V(s * .045, .335, GZ + .075) if s > 0 else V(s * .125, .345, GZ + .055)
    wrist = V(s * .082, .262, GZ + .115) if s > 0 else V(s * .075, .275, GZ + .095)
    prism(ship, "yellow", rect(mount[0], mount[2], .060, .11), TOP - .042, TOP - .024, bottom=True)
    for k, (r0, r1, cell) in enumerate(((.030, .030, "iron"), (.026, .024, "dark"), (.029, .027, "iron"))):
        rod(ship, cell, mount + V(0, -.022 - k * .014, .004), mount + V(0, -.036 - k * .014, .006), r0, 12,
            (True, True))
    for a, b, r in ((shoulder, elbow, .022), (elbow, wrist, .018)):
        d = unit(b - a)
        flat = unit(np.cross(d, V(0, 0, 1)))
        ship.box("yellow", (a + b) / 2, (np.linalg.norm(b - a) * .86, r * 1.7, r * 1.7),
                 axes=[d, flat, np.cross(d, flat)])
        for off in (-r, r):
            rod(ship, "steel", a + flat * off, b + flat * off * .7, .0042, 6, (True, True))
        ship.box("dark", (a + b) / 2, (.022, r * 1.9, r * 1.9), axes=[d, flat, np.cross(d, flat)])
    for joint, r in ((shoulder, .030), (elbow, .028), (wrist, .020)):
        rod(ship, "yellow", joint - V(.022, 0, 0), joint + V(.022, 0, 0), r, 14, (True, True))
        rod(ship, "iron", joint - V(.027, 0, 0), joint + V(.027, 0, 0), r * .55, 12, (True, True))
    hand = wrist + V(0, -.030, .008)
    beam(wrist, hand, .026, "iron")
    ship.box("yellow", hand, (.040, .014, .030))
    for dx in (-1, 1):
        k0 = hand + V(dx * .016, -.004, 0)
        k1 = k0 + V(dx * .014, -.026, 0)
        k2 = k1 + V(-dx * .012, -.022, 0)
        rod(ship, "iron", k0, k1, .0068, 6, (True, True))
        rod(ship, "iron", k1, k2, .0055, 6, (True, True))
    ship.tube("dark", [mount + V(s * .02, -.03, -.02), shoulder + V(s * .035, 0, -.02), elbow + V(s * .032, .02, -.01),
                       wrist + V(s * .02, .015, 0)], .0045, 6)

# the girder across the bows
ship.part("hull")
GY, BZ = .185, .235
prism(ship, "steel", rect(0, BZ, .50, .060), GY, GY + .012, bottom=True)
prism(ship, "steel", rect(0, BZ, .50, .016), GY + .012, GY + .042)
prism(ship, "light", rect(0, BZ, .50, .052), GY + .042, GY + .054, bottom=True)
for x in np.linspace(-.18, .18, 7):
    for dz in (-.016, .016):
        ship.box("steel", (x, GY + .027, BZ + dz), (.006, .032, .018))
for side in (1, -1):
    x = side * .248
    prism(ship, "yellow", octagon(x, BZ, .072, .082, .25), .150, .168)
    prism(ship, "orange", rect(x, BZ, .040, .072), .165, GY + .062, inset=.004)
    ship.box("iron", (x + side * .021, GY + .030, BZ), (.004, .040, .040))
    disc(ship, "yellow", x, GY + .062, BZ, .011, .008, 8)

# the blue cab amidships
cab = prism(ship, "blue", octagon(-.01, -.085, .150, .125, .2), .168, .235)
prism(ship, "blue", octagon(-.01, -.085, .150, .125, .2), .235, .272, inset=.030, lid_cell="light")
panes(ship, cab, "dark", .42, .82, .026, .007, frame="orange")
prism(ship, "steel", rect(-.02, -.095, .060, .045), .270, .284)
for x in (-.045, .02):
    rod(ship, "iron", (x, .270, -.065), (x, .285, -.065), .012, 9)
for z in (-.06, -.11):
    rod(ship, "steel", (-.085, .20, z), (-.115, .20, z), .016, 10, (True, True))
    rod(ship, "glow", (-.114, .20, z), (-.118, .20, z), .009, 8)
rod(ship, "iron", (.066, .20, -.12), (.115, .175, -.135), .008, 8)


def crate(x, y, z, s, cell="yellow", turn=0.0):
    axes = [V(math.cos(turn), 0, -math.sin(turn)), V(0, 1, 0), V(math.sin(turn), 0, math.cos(turn))]
    c = V(x, y + s / 2, z)
    ship.box("wood" if cell == "yellow" else "steel", c, (s * .9, s * .9, s * .9), axes=axes)
    for a in (-1, 1):
        for b in (-1, 1):
            ship.box(cell, c + axes[0] * a * s * .43 + axes[2] * b * s * .43, (s * .14, s, s * .14), axes=axes)
            ship.box(cell, c + axes[0] * a * s * .43 + V(0, b * s * .43, 0), (s * .14, s * .14, s), axes=axes)


for x, z, s, c, t in [(.02, .05, .042, "yellow", .2), (.068, .075, .038, "yellow", -.3), (-.06, .02, .036, "iron", .1),
                      (-.11, .06, .030, "iron", .6), (-.15, -.28, .045, "yellow", .1), (-.095, -.31, .040, "yellow", -.2)]:
    crate(x, .166, z, s, c, t)
# the power unit astern
prism(ship, "iron", rect(.09, -.31, .09, .06), .166, .195)
for x in (.068, .112):
    rod(ship, "glow", (x, .207, -.33), (x, .207, -.29), .013, 8, (True, True))
    for z in (-.33, -.29):
        rod(ship, "iron", (x, .207, z - .005), (x, .207, z + .005), .017, 8, (True, True))
for x, z in [(.15, -.16), (-.16, -.14), (.12, .13), (-.13, .13)]:
    disc(ship, "yellow", x, .166, z, .012, .014, 8)
    disc(ship, "dark", x, .180, z, .006, .004, 8)
for side in (1, -1):
    rail(ship, [V(side * .175, .166, z) for z in (-.34, -.22, -.11)], .022, .03, cell="iron")

ship.write(output("construct_ship"))
