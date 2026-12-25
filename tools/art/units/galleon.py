"""The galleon: a deep cargo hull, pale below a blue sheer that sweeps up to a tall windowed stern castle, orange-banded
sails, big gratings on deck and cargo booms swung out over both sides."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403

repaint("paint", (214, 204, 186))
repaint("sailred", (240, 122, 30))
repaint("sail", (255, 238, 204))
repaint("gold", (240, 180, 36))

ship = Ship()
hull = Hull(
    stern=-0.44, bow=0.44,
    half=[(-0.44, .128), (-0.30, .160), (-0.05, .175), (0.20, .162), (0.34, .120), (0.44, .016)],
    keel=[(-0.44, .060), (-0.34, .010), (-0.20, .000), (0.18, .000), (0.34, .030), (0.44, .120)],
    sheer=[(-0.44, .435), (-0.28, .385), (-0.15, .290), (0.05, .262), (0.24, .275), (0.44, .325)],
    section=[(0, .10), (.12, .66), (.30, .91), (.52, 1.0), (.75, .98), (1.0, .90)])

BANDS = [(0, .12, "wood"), (.12, .58, "paint"), (.58, .91, "blue"), (.91, 1.0, "paint")]
ship.part("hull")
hull_bands(ship, hull, BANDS)
transom(ship, hull, [(0, .12, "wood"), (.12, 1.0, "paint")])
for t, r, c in ((.22, .0035, "wood"), (.40, .0045, "wood"), (.58, .0055, "gold"), (.91, .0045, "gold"),
                (1.0, .0065, "gold")):
    hull.strip(ship, c, t, r)
hull.deck(ship, "deck", .08)
bulwark(ship, hull, "wood", .08)
stem_and_rudder(ship, hull)
head_rails(ship, hull, .09, levels=2)
rail(ship, hull, -.44, -.16, lift=.028, posts=8)
rail(ship, hull, .16, .38, lift=.020, posts=7)


def dy(z):
    return deck_y(hull, z, .08)


# poop deck and the two-storied stern
s = hull.stern
block(ship, "cream", s - .050, s + .012, .122, .130, .235, .345, top="deck")
block(ship, "cream", s - .022, s + .012, .128, .134, .345, .440, top="deck")
for y in (.232, .345, .442):
    ship.box("gold", (0, y, s - .034 if y < .4 else s - .012), (.282, .012, .056 if y < .4 else .04))
for x in np.linspace(-.092, .092, 5):
    window(ship, (x, .290, s - .052), "aft", .020, .040)
    window(ship, (x, .392, s - .024), "aft", .018, .034)
for side in (1, -1):
    for z in (s - .030, s + .000):
        window(ship, (side * .129, .290, z), side, .016, .038)
    for z in (-.40, -.34, -.28):
        window(ship, (side * (hull.point(z, .80, 1)[0] + .002), hull.point(z, .80, 1)[1], z), side, .020, .028,
               frame="cream", pane="dark")
box_rail(ship, s - .035, s + .10, .124, .140, .448, lift=.030, posts=5)
for z in np.linspace(-.20, .20, 5):
    for side in (1, -1):
        p = hull.point(z, .74, side)
        ship.box("dark", p, (.008, .016, .016))

# cargo gratings, casks and coils
for x, z, w, l in [(0, -.155, .11, .085), (0, .045, .14, .12), (0, .235, .09, .075), (0, -.34, .06, .05)]:
    hatch(ship, x, dy(z), z, w, l, frame="gold", bars=5)
for x, z in [(.105, -.05), (.11, -.005), (-.11, .13), (-.10, -.19), (.085, .17), (-.07, .30)]:
    barrel(ship, x, dy(z), z, r=.017, h=.04)
for x, z, size in [(-.11, -.06, .038), (.10, -.15, .034), (.05, .32, .036), (.09, -.36, .030)]:
    crate(ship, x, dy(z), z, size, turn=.3)

# cargo booms out over the sides
for side in (1, -1):
    for z, y_off, reach in ((-.06, .0, .17), (.27, .02, .13)):
        root = hull.point(z, 1.0, side, -.02) + V(0, .012, 0)
        tip = root + V(side * reach, .030 + y_off, .012)
        ship.tube("mast", [root, tip], [.010, .0065], 6, (True, True))
        ship.tube("gold", [tip - V(side * .012, .002, 0), tip + V(side * .004, 0, 0)], .010, 6, (True, True))
        ship.rope(tip, tip + V(0, -.12, 0))
        ship.box("wood", tip + V(0, -.125, 0), (.014, .022, .014))
        ship.tube("mast", [root + V(side * .02, -.02, 0), root + V(side * .09, -.085, 0)], .007, 5, (True, True))

# rig
RIG = [
    (-.30, .93, []),
    (-.05, 1.16, [(.480, .735, .47, .40), (.775, .975, .34, .27)]),
    (.20, 1.03, [(.435, .655, .42, .36), (.690, .880, .30, .23)]),
]
for i, (z, top, sails) in enumerate(RIG):
    ship.part("hull")
    mast(ship, z, dy(z), top, .0175, tops=[sails[-1][0] - .022] if sails else [.73])
    shrouds(ship, hull, z, (sails[-1][0] - .025) if sails else .72)
    ship.part(f"sail_{i + 1}", pivot=(0, .6, z))
    for bot, high, wb, wt in sails:
        square_sail(ship, z, bot, high, wb, wt, belly=.065, lower=0, stripes=(.30, .64, "sailred"), brace=-36)
    if not sails:
        lateen(ship, z, .985, .56, .50, length=.28, lower=0)
    ship.part("hull")
    pennant(ship, 0, top + .012, z, length=.07, height=.028, pole=.03, node="flag" if i == 1 else "hull")

tip = V(0, .46, .72)
bowsprit(ship, hull, tip, root_z=.33)
ship.rope(V(0, 1.14, -.05), V(0, .88, .20))
ship.rope(V(0, 1.01, .20), tip)
ship.rope(V(0, .72, .20), V(0, .40, .62))
ship.rope(V(0, 1.14, -.05), V(0, .91, -.30))
ship.rope(V(0, .91, -.30), V(0, .45, -.47))

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [hull.point(z, .74, side) + V(side * .012, 0, 0) for z in np.linspace(-.20, .20, 5)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("galleon"))
