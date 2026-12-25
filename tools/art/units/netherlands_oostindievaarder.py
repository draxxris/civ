"""The East Indiaman: a round-bellied pale merchant with white and gold wales, blue bow cheeks and stern board, sails half
painted in the owner colour, two jibs and a deck stacked with chests and casks."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403

repaint("paint", (182, 184, 182))
repaint("cream", (240, 232, 212))
repaint("sail", (248, 234, 202))
repaint("gold", (242, 186, 30))

ship = Ship()
hull = Hull(
    stern=-0.49, bow=0.47,
    half=[(-0.49, .130), (-0.35, .174), (-0.07, .194), (0.21, .180), (0.36, .140), (0.47, .030)],
    keel=[(-0.49, .060), (-0.38, .008), (-0.21, .000), (0.20, .000), (0.36, .024), (0.47, .100)],
    sheer=[(-0.49, .360), (-0.34, .328), (-0.17, .262), (0.09, .248), (0.29, .256), (0.47, .290)],
    section=[(0, .12), (.12, .72), (.30, .96), (.52, 1.0), (.76, .94), (1.0, .87)])

BANDS = [(0, .48, "paint"), (.48, .66, "cream"), (.66, .83, "gold"), (.83, 1.0, "paint")]
ship.part("hull")
hull_bands(ship, hull, BANDS)
transom(ship, hull, BANDS)
for t, r, c in ((.30, .004, "paint"), (.48, .0045, "cream"), (.66, .004, "wood"), (.83, .004, "wood"),
                (1.0, .0062, "gold")):
    hull.strip(ship, c, t, r)
hull.band(ship, "blue", .66, .985, z0=.27, z1=.465, n=9, out=.004, shade=1.0)
hull.strip(ship, "gold", .66, .0045, z0=.27, z1=.47, n=8, out=.006)
hull.strip(ship, "gold", .84, .0038, z0=.29, z1=.46, n=7, out=.006)
hull.deck(ship, "deck", .09)
bulwark(ship, hull, "wood", .09)
stem_and_rudder(ship, hull)
head_rails(ship, hull, .10, levels=2)
rail(ship, hull, -.49, -.26, lift=.026, posts=7)
# the gun ports, one deck up on the gold wale, each with its muzzle run out
GUNS_Z = np.linspace(-.31, .25, 9)
gun_row(ship, hull, .745, GUNS_Z[0], GUNS_Z[-1], len(GUNS_Z), frame="cream", size=.025, length=.022)


def dy(z):
    return deck_y(hull, z, .09)


# raised poop with its windowed stern
s = hull.stern
block(ship, "cream", s - .040, s + .14, .130, .162, .322, .420, top="deck")
ship.box("gold", (0, .318, s - .030), (.290, .014, .036))
ship.box("gold", (0, .424, s - .020), (.292, .012, .052))
for x in np.linspace(-.096, .096, 6):
    window(ship, (x, .372, s - .042), "aft", .017, .036)
for side in (1, -1):
    for z in (s - .012, s + .032, s + .076, s + .118):
        f = (z - (s - .040)) / .18
        window(ship, (side * (.130 + .032 * f + .002), .372, z), side, .017, .032, pane="dark")
    ship.tube("gold", [V(side * .132, .424, s - .040), V(side * .164, .424, s + .14)], .006, 4, (True, True))
box_rail(ship, s - .038, s + .135, .130, .158, .430, lift=.032, posts=6, ends=(True, True))
# the blue stern board, gold framed, hung under the windows
ship.box("gold", (0, .252, s - .030), (.236, .120, .020))
ship.box("blue", (0, .252, s - .042), (.208, .096, .008))
for side in (1, -1):
    ship.box("gold", (side * .146, .262, s + .020), (.014, .128, .100))
    ship.box("blue", (side * .156, .262, s + .020), (.008, .100, .074))
    ship.tube("gold", [V(side * .166, .355, s + .085), V(side * .174, .355, s + .085)], .022, 8, (False, True))

# cargo
for x, z, s_ in [(0, .325, .046), (-.05, .285, .042), (.05, .283, .036), (-.01, .040, .052), (.050, .030, .050),
                 (.02, -.02, .046), (-.065, -.02, .04), (0, -.42, .046)]:
    y = .430 if z < -.35 else dy(z)
    crate(ship, x, y, z, s_)
for x, z, s_ in [(-.012, .040, .040), (.036, .016, .038)]:
    crate(ship, x, dy(z) + .052, z, s_, turn=.2)
for x, z in [(.085, -.13), (.085, -.175), (.04, -.165), (.11, -.095), (.035, -.12), (-.10, -.14), (-.11, .17),
             (-.065, .17), (.11, .12), (-.12, -.19)]:
    barrel(ship, x, dy(z), z, r=.022, h=.054, cell="blade")
for x, z, w, l in [(0, .17, .07, .06), (-.02, -.14, .07, .07)]:
    hatch(ship, x, dy(z), z, w, l, frame="wood")

# rig: the mizzen stands on the main deck, clear of the poop, its shrouds too
RIG = [
    (-.23, .91, []),
    (.01, 1.14, [(.455, .725, .48, .41), (.765, .975, .36, .28)]),
    (.26, 1.02, [(.420, .655, .42, .36), (.690, .885, .32, .24)]),
]
for i, (z, top, sails) in enumerate(RIG):
    ship.part("hull")
    mast(ship, z, dy(z), top, .0175, tops=[sails[-1][0] - .022] if sails else [.74])
    shrouds(ship, hull, z, (sails[-1][0] - .025) if sails else .73)
    ship.part(f"sail_{i + 1}", pivot=(0, .6, z))
    for bot, high, wb, wt in sails:
        square_sail(ship, z, bot, high, wb, wt, belly=.062, lower=.45, brace=-34)
    if not sails:
        lateen(ship, z, .965, .60, .54, length=.22, lower=.22)

# bowsprit and two jibs
tip = V(0, .47, .80)
ship.part("hull")
bowsprit(ship, hull, tip, root_z=.37)
ship.part("sail_4", pivot=(0, .5, .48))
jib(ship, V(0, .80, .295), tip + V(0, -.006, -.015), V(-.07, .42, .55), lower=.24)
jib(ship, V(0, .76, .29), V(0, .415, .65), V(-.10, .40, .39), lower=.30)
ship.part("hull")
ship.rope(V(0, 1.12, .01), V(0, .88, .26))
ship.rope(V(0, 1.00, .26), tip)
ship.rope(V(0, 1.12, .01), V(0, .90, -.23))  # no backstay from the mizzen: it would cut through its sail
pennant(ship, 0, 1.152, .01, cell="sailred", length=.06, height=.022, pole=.03)

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [hull.point(z, .745, side) + V(side * .022, 0, 0) for z in GUNS_Z])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("netherlands_oostindievaarder"))
