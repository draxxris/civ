"""The frigate: a long low hull banded blue and yellow with one gun deck, three square-rigged masts, plain cream canvas."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403
from shipkit import driver  # noqa: E402

repaint("paint", (186, 192, 198))
repaint("sailred", (238, 128, 40))
repaint("gold", (245, 194, 30))
repaint("wood", (148, 80, 40))
repaint("sail", (255, 240, 208))

ship = Ship()
hull = Hull(
    stern=-0.50, bow=0.46,
    half=[(-0.50, .108), (-0.34, .138), (-0.05, .148), (0.20, .140), (0.34, .106), (0.46, .014)],
    keel=[(-0.50, .050), (-0.40, .008), (-0.24, .000), (0.20, .000), (0.36, .024), (0.46, .110)],
    sheer=[(-0.50, .330), (-0.30, .295), (-0.05, .272), (0.20, .274), (0.46, .300)],
    section=[(0, .10), (.12, .68), (.30, .92), (.52, 1.0), (.75, .99), (1.0, .93)])

BANDS = [(0, .22, "wood"), (.22, .34, "paint"), (.34, .64, "blue"), (.64, .87, "gold"), (.87, 1.0, "blue")]
ship.part("hull")
hull_bands(ship, hull, BANDS)
transom(ship, hull, BANDS)
for t, r, c in ((.22, .0035, "wood"), (.64, .004, "wood"), (.87, .0038, "wood"), (1.0, .0058, "gold")):
    hull.strip(ship, c, t, r)
hull.deck(ship, "deck", .07)
bulwark(ship, hull, "wood")
stem_and_rudder(ship, hull)
head_rails(ship, hull, .12, levels=3)
rail(ship, hull, -.50, .30, lift=.022, posts=20)
gun_row(ship, hull, .755, -.37, .28, 10, frame="wood", size=.030, length=.024)
for side, name in ((1, "port"), (-1, "starboard")):
    for i, z in enumerate(np.linspace(-.37, .28, 10)):
        ship.marker(f"muzzle_{name}_{i + 1}", hull.point(z, .755, side) + V(side * .026, 0, 0))

# stern gallery
s = hull.stern
block(ship, "cream", s - .034, s + .004, .092, .100, .210, .285)
ship.box("gold", (0, .207, s - .020), (.212, .012, .048))
ship.box("gold", (0, .290, s - .020), (.216, .012, .048))
ship.box("blue", (0, .320, s - .008), (.196, .044, .016))
ship.box("gold", (0, .348, s - .008), (.210, .012, .024))
for x in np.linspace(-.064, .064, 4):
    window(ship, (x, .248, s - .036), "aft", .018, .034)
for side in (1, -1):
    for z in (s - .018, s + .03):
        window(ship, (side * (hull.half(s) + (.004 if z > s else .001)), .248, z), side, .018, .030)
for x in (-.07, .07):
    ship.tube("gold", [V(x, .349, s - .01), V(x, .376, s - .01)], [.009, .004], 6, (False, True))


def dy(z):
    return deck_y(hull, z)


for x, z, w, l in [(0, -.34, .06, .05), (0, -.20, .07, .08), (0, .02, .08, .09), (0, .27, .05, .05)]:
    hatch(ship, x, dy(z), z, w, l, frame="wood")
for x, z, size, turn in [(-.065, -.40, .036, .2), (.06, -.27, .032, 0), (-.06, -.08, .040, .4), (-.022, -.08, .030, 0),
                         (.07, .10, .034, .3), (-.066, .24, .032, 0)]:
    crate(ship, x, dy(z), z, size, band="wood", turn=turn)
for z in (-.30, -.13, .06, .22):
    for side in (1, -1):
        deck_gun(ship, side * (hull.half(z) - .030), dy(z), z, side, .05)
for x, z in ((-.03, .33), (.03, .34)):
    ship.cannon((x, dy(z) + .022, z), (x, 0, .09), length=.06, radius=.009, sides=6)

# rig: (foot, top of the mast), sails as (bottom, top, bottom width, top width)
RIG = [
    (-.30, .98, [(.545, .735, .31, .26), (.760, .900, .24, .18)]),
    (-.04, 1.23, [(.445, .750, .52, .44), (.780, 1.070, .42, .33)]),
    (.24, 1.13, [(.420, .680, .46, .39), (.710, .975, .37, .29)]),
]
for i, (z, top, sails) in enumerate(RIG):
    ship.part("hull")
    mast(ship, z, dy(z), top, .016, tops=[sails[-1][0] - .018])
    shrouds(ship, hull, z, sails[-1][0] - .02)
    ship.part(f"sail_{i + 1}", pivot=(0, sails[0][1], z))
    for bot, high, wb, wt in (sails if i else sails[1:]):
        square_sail(ship, z, bot, high, wb, wt, belly=.06, lower=0, brace=38)
    if i == 0:
        # the mizzen carries a gaff driver behind it in place of a course
        ship.sail([V(.004, .68, z - .018), V(.05, .75, z - .22), V(.045, .40, z - .20), V(.004, .40, z - .018)],
                  V(-.03, 0, 0), nu=8, nv=8, pin=driver)
        ship.rope(V(0, .67, z - .012), V(.05, .755, z - .225), .006)
        ship.tube("mast", [V(0, .398, z), V(.047, .398, z - .22)], .006, 5, (True, True))
    ship.part("hull")
    pennant(ship, 0, top + .012, z, length=.07, height=.026, pole=.03, node="flag" if i == 1 else "hull")

tip = V(0, .47, .76)
bowsprit(ship, hull, tip)
ship.rope(V(0, 1.21, -.04), V(0, .98, .24))
ship.rope(V(0, 1.11, .24), tip)
ship.rope(V(0, .84, .24), V(0, .42, .66))
ship.rope(V(0, .96, -.30), V(0, .36, -.50))
ship.rope(V(0, 1.20, -.04), V(0, .96, -.30))

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("frigate"))
