"""The Portuguese carrack: a blue-sided hull over a pale bottom, a towering three-storied stern castle with balconies, three
sails to each square mast, a lateen mizzen and one great jib."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403

repaint("paint", (188, 186, 180))
repaint("cream", (238, 224, 192))
repaint("sail", (252, 244, 222))
repaint("sailred", (216, 62, 36))
repaint("gold", (242, 176, 34))
repaint("wood", (172, 96, 42))

ship = Ship()
hull = Hull(
    stern=-0.52, bow=0.48,
    half=[(-0.52, .120), (-0.37, .160), (-0.08, .176), (0.21, .164), (0.37, .124), (0.48, .024)],
    keel=[(-0.52, .060), (-0.41, .008), (-0.25, .000), (0.20, .000), (0.37, .030), (0.48, .115)],
    sheer=[(-0.52, .350), (-0.36, .308), (-0.12, .270), (0.17, .270), (0.35, .295), (0.48, .332)],
    section=[(0, .12), (.12, .70), (.30, .93), (.52, 1.0), (.76, .97), (1.0, .90)])

BANDS = [(0, .50, "paint"), (.50, .88, "blue"), (.88, 1.0, "wood")]
ship.part("hull")
hull_bands(ship, hull, BANDS)
transom(ship, hull, [(0, .44, "paint"), (.44, 1.0, "cream")])
for t, r, c in ((.24, .0035, "paint"), (.50, .0055, "wood"), (.66, .0035, "wood"), (.88, .0045, "gold"),
                (1.0, .006, "wood")):
    hull.strip(ship, c, t, r)
hull.deck(ship, "deck", .08)
bulwark(ship, hull, "wood", .08)
stem_and_rudder(ship, hull)
head_rails(ship, hull, .15, levels=3)
rail(ship, hull, .20, .42, lift=.026, posts=7)
rail(ship, hull, -.14, .16, lift=.018, posts=9)
gun_row(ship, hull, .69, -.30, .31, 9, frame="gold", size=.027, length=.008)


def dy(z):
    return deck_y(hull, z, .08)


# the stern castle, three storeys
s = hull.stern
STOREYS = [(s - .055, s + .22, .140, .168, .285, .385), (s - .075, s + .12, .136, .152, .385, .480),
           (s - .060, s + .07, .124, .134, .480, .560)]
for n, (z0, z1, h0, h1, y0, y1) in enumerate(STOREYS):
    block(ship, "cream", z0, z1, h0, h1, y0, y1, top="deck")
    # floor mouldings and the balcony that runs round the storey
    block(ship, "gold", z0 - .024, z1 + .006, h0 + .020, h1 + .010, y0 - .008, y0 + .006, top="wood")
    if n < 2:
        box_rail(ship, z0 - .022, z0 + .10, h0 + .017, h0 + .019, y0 + .006, lift=.032, posts=6)
    for x in np.linspace(-.090, .090, 5):
        window(ship, (x, y0 + .052, z0 - .003), "aft", .018, .038)
    for side in (1, -1):
        for f in np.linspace(.14, .88, 4 if n == 0 else 3):
            window(ship, (side * (h0 + (h1 - h0) * f + .002), y0 + .054, z0 + (z1 - z0) * f), side, .017, .034)
    for x in (-h0, h0):
        ship.box("wood", (x, (y0 + y1) / 2, z0), (.012, y1 - y0, .012))
top0, top1 = STOREYS[2][0], STOREYS[2][1]
box_rail(ship, top0, top1, .124, .134, .560, lift=.034, posts=5, ends=(True, True))
box_rail(ship, STOREYS[1][1] - .06, STOREYS[1][1], .146, .150, .480, lift=.030, posts=3, ends=(False, True))
box_rail(ship, STOREYS[0][1] - .10, STOREYS[0][1], .156, .166, .385, lift=.030, posts=4, ends=(False, True))
hatch(ship, 0, .560, s - .01, .06, .05)

for x, z, w, l in [(0, -.08, .08, .07), (0, .14, .08, .07), (0, .35, .05, .05)]:
    hatch(ship, x, dy(z), z, w, l, frame="wood")
crate(ship, .03, dy(-.08) + .02, -.08, .04)
for x, z in [(.09, .05), (-.11, -.12), (.11, -.14), (-.09, .18), (.055, .38), (-.055, .37)]:
    barrel(ship, x, dy(z), z, r=.017, h=.038)

# rig: the mizzen stands on the main deck, clear of the castle's front balconies, its shrouds too
RIG = [
    (-.22, 1.02, []),
    (.04, 1.36, [(.475, .745, .50, .43), (.780, .995, .40, .33), (1.035, 1.190, .28, .22)]),
    (.29, 1.24, [(.440, .670, .43, .37), (.705, .900, .35, .29), (.940, 1.085, .25, .19)]),
]
for i, (z, top, sails) in enumerate(RIG):
    foot = dy(z)
    ship.part("hull")
    mast(ship, z, foot, top, .0175 if sails else .014, tops=[sails[1][0] - .022] if sails else [.86])
    shrouds(ship, hull, z, (sails[1][0] - .025) if sails else .84, channels=True, spread=.085 if sails else .062)
    ship.part(f"sail_{i + 1}", pivot=(0, .7, z))
    for bot, high, wb, wt in sails:
        square_sail(ship, z, bot, high, wb, wt, belly=.058, lower=.40, brace=36)
    if not sails:
        lateen(ship, z, 1.04, .66, .62, length=.24, lower=.30)

tip = V(0, .50, .82)
ship.part("hull")
bowsprit(ship, hull, tip, root_z=.38)
ship.part("sail_4", pivot=(0, .6, .50))
jib(ship, V(0, .90, .34), tip + V(0, -.004, -.02), V(-.11, .46, .49), lower=.28)
ship.part("hull")
ship.rope(V(0, 1.33, .04), V(0, 1.10, .29))
ship.rope(V(0, 1.22, .29), tip)
ship.rope(V(0, 1.33, .04), V(0, 1.01, -.22))  # no backstay from the mizzen: it would cut through its sail
pennant(ship, 0, 1.375, .04, length=.11, height=.036, pole=.03)
pennant(ship, .11, .63, s + .03, cell="sailred", length=.05, height=.026, pole=.07, node="hull")

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [hull.point(z, .69, side) + V(side * .010, 0, 0) for z in np.linspace(-.30, .31, 9)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("portugal_carrack"))
