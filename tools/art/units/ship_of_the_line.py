"""The ship of the line: a tall timber hull with three rows of guns and blue strakes between them, a gilded stern with two
galleries, three full masts of gold-edged canvas, a driver and two jibs."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403

repaint("wood", (164, 88, 36))
repaint("sail", (240, 236, 224))
repaint("gold", (232, 180, 44))
repaint("deck", (166, 90, 46))

ship = Ship()
hull = Hull(
    stern=-0.48, bow=0.46,
    half=[(-0.48, .122), (-0.34, .150), (-0.05, .162), (0.22, .152), (0.36, .116), (0.46, .022)],
    keel=[(-0.48, .060), (-0.38, .010), (-0.22, .000), (0.20, .000), (0.36, .026), (0.46, .130)],
    sheer=[(-0.48, .455), (-0.30, .400), (-0.05, .370), (0.20, .372), (0.46, .405)],
    section=[(0, .08), (.12, .66), (.30, .93), (.50, 1.0), (.74, .97), (1.0, .88)])

BANDS = [(0, .43, "wood"), (.43, .56, "blue"), (.56, .64, "wood"), (.64, .77, "blue"), (.77, .85, "wood"),
         (.85, 1.0, "blue")]
ship.part("hull")
hull.band(ship, "wood", 0, .43, steps=4)
hull_bands(ship, hull, BANDS[1:])
hull.band(ship, "wood", .85, 1.0, z0=.04, n=12, out=.0015)
transom(ship, hull, [(0, .43, "wood"), (.43, 1.0, "gold")])
for t, r, c in ((.34, .0045, "dark"), (.43, .004, "wood"), (.64, .004, "gold"),
                (.85, .004, "gold"), (1.0, .006, "wood")):
    hull.strip(ship, c, t, r)
hull.deck(ship, "deck", .06)
bulwark(ship, hull, "wood", .06)
stem_and_rudder(ship, hull)
head_rails(ship, hull, .09, levels=2)
rail(ship, hull, -.48, -.18, lift=.026, posts=9)
for t, z0, z1, count in ((.385, -.34, .28, 12), (.60, -.37, .30, 13), (.81, -.35, .31, 12)):
    gun_row(ship, hull, t, z0, z1, count, size=.027, length=.024, light=True)


def dy(z):
    return deck_y(hull, z, .06)


# the gilded stern: two galleries, their windows and balconies, a carved crest and lanterns
s = hull.stern
for y0, y1, h, d in ((.245, .325, .134, .050), (.340, .420, .128, .040)):
    block(ship, "gold", s - d, s + .006, h - .008, h, y0, y1)
    ship.box("wood", (0, y0 - .006, s - d / 2 - .012), (h * 2 + .030, .012, d + .028))
    ship.box("gold", (0, y0 + .022, s - d - .022), (h * 2 + .026, .007, .007))
    for x in np.linspace(-h - .010, h + .010, 11):
        ship.box("gold", (x, y0 + .009, s - d - .022), (.006, .022, .006), skip={(1, 1), (1, -1)})
    for x in np.linspace(-h + .030, h - .030, 6):
        window(ship, (x, y0 + .046, s - d - .002), "aft", .017, .032, frame="cream", pane="dark")
    for side in (1, -1):
        for z in (s - d * .5, s + .040):
            window(ship, (side * (hull.half(s) * .93 + .006), y0 + .046, z), side, .018, .030, frame="gold")
ship.box("gold", (0, .428, s - .022), (.272, .016, .060))
ship.box("gold", (0, .465, s - .006), (.226, .060, .016))
ship.tube("gold", [V(-.085, .495, s - .006), V(-.045, .524, s - .006), V(0, .536, s - .006), V(.045, .524, s - .006),
                   V(.085, .495, s - .006)], .010, 5, (True, True))
ship.box("blue", (0, .462, s - .016), (.120, .034, .004))
for x in (-.120, 0, .120):
    y = .525 if x == 0 else .472
    ship.tube("gold", [V(x, y, s - .012), V(x, y + .024, s - .012), V(x, y + .040, s - .012)], [.008, .016, .006], 6,
              (True, True))
for side in (1, -1):
    ship.tube("gold", [V(side * .130, .19, s - .014), V(side * .142, .34, s - .03), V(side * .122, .48, s - .012)],
              .012, 5, (True, True))

for x, z, w, l in [(0, -.34, .06, .05), (0, -.19, .06, .06), (0, .00, .07, .08), (0, .15, .06, .05),
                   (0, .30, .05, .05)]:
    hatch(ship, x, dy(z), z, w, l, frame="wood")
for z in (-.38, -.15, .09, .19):
    for side in (1, -1):
        deck_gun(ship, side * (hull.half(z) - .052), dy(z), z, side, .046)

# rig
RIG = [
    (-.29, 1.25, [(.690, .860, .34, .28), (.890, 1.085, .28, .21)]),
    (-.04, 1.48, [(.515, .810, .48, .42), (.845, 1.110, .41, .32), (1.140, 1.335, .28, .21)]),
    (.21, 1.39, [(.505, .770, .43, .37), (.805, 1.045, .36, .29), (1.075, 1.245, .25, .19)]),
]
for i, (z, top, sails) in enumerate(RIG):
    ship.part("hull")
    mast(ship, z, dy(z), top, .0175, tops=[sails[-2 if i else 0][1] + .010])
    shrouds(ship, hull, z, sails[-2 if i else 0][1], rungs=6)
    ship.part(f"sail_{i + 1}", pivot=(0, .8, z))
    for bot, high, wb, wt in sails:
        square_sail(ship, z, bot, high, wb, wt, belly=.050, lower=0, trim="gold", brace=-8, fine=False)
    if i == 0:
        lateen(ship, z - .012, .790, .590, .470, length=.24, lower=0, trim="gold")

tip = V(0, .66, .72)
ship.part("hull")
bowsprit(ship, hull, tip, root_z=.34, radius=.016)
ship.part("sail_4", pivot=(0, .8, .42))
jib(ship, V(0, 1.06, .24), V(0, .635, .66), V(-.05, .66, .46), lower=0, trim="gold")
jib(ship, V(0, .92, .235), V(0, .57, .56), V(-.07, .56, .36), lower=0)
ship.part("hull")
ship.rope(V(0, 1.45, -.04), V(0, 1.24, .21))
ship.rope(V(0, 1.37, .21), tip)
ship.rope(V(0, 1.45, -.04), V(0, 1.23, -.29))
ship.rope(V(0, 1.22, -.29), V(0, .52, -.49))

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [hull.point(z, t, side) + V(side * .026, 0, 0)
                           for t, z0, z1, count in ((.385, -.34, .28, 6), (.60, -.37, .30, 7), (.81, -.35, .31, 6))
                           for z in np.linspace(z0, z1, count)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("ship_of_the_line"))
