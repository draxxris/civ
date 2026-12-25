"""The drekar: a long low clinker hull with a dragon's head, a curled stern, a striped square sail and a row of shields."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.48, bow=0.48,
    half=[(-0.48, .010), (-0.40, .066), (-0.25, .122), (0.00, .140), (0.25, .122), (0.40, .066), (0.48, .010)],
    keel=[(-0.48, .105), (-0.38, .028), (-0.22, .000), (0.22, .000), (0.38, .028), (0.48, .105)],
    sheer=[(-0.48, .235), (-0.34, .158), (-0.15, .122), (0.00, .116), (0.15, .122), (0.34, .158), (0.48, .235)],
    section=[(0, .05), (.20, .56), (.45, .86), (.72, .98), (1.0, 1.0)])

ship.part("hull")
K.strakes(ship, hull, [(0, .15, "wood"), (.15, .30, "wood"), (.30, .43, "wood"), (.43, .575, "blue"),
                       (.575, .70, "blue"), (.70, .82, "blue"), (.82, 1.0, "wood")], n=28)
K.inside(ship, hull, "wood", .30, n=28)
K.cap_rail(ship, hull, "gold", thick=.016, n=28)
hull.strip(ship, "gold", .82, .0048, n=28, out=.004)
hull.strip(ship, "gold", 1.0, .0060, n=28, out=.002)
hull.deck(ship, "deck", .42, z0=-.44, z1=.44, n=26, inset=.011)


def dy(z):
    return K.deck_height(hull, z, .58)


# ribs, thwarts and clutter
for z in np.linspace(-.33, .33, 12):
    for side in (1, -1):
        a = V(side * (K.half_at(hull, z, .95) - .020), K.deck_height(hull, z, .95), z)
        b = V(side * (K.half_at(hull, z, .60) - .030), dy(z) + .008, z)
        ship.tube("mast", [a, b], .0055, 4, (True, True))
for x, z, yaw in [(-.050, -.030, .1), (.048, .052, -.05), (-.02, -.27, .3), (.025, .25, -.2)]:
    ship.box("blade", (x, dy(z) + .015, z), (.050, .030, .066))
    ship.box("gold", (x, dy(z) + .016, z), (.054, .033, .010))
    ship.box("wood", (x, dy(z) + .032, z), (.040, .004, .052))
for x, z, l in [(.06, -.19, .05), (-.07, .17, .06), (.02, .31, .04), (-.045, -.35, .045)]:
    ship.box("wood", (x, dy(z) + .006, z), (.018, .008, l))

# the posts: both sweep up out of the keel
bow = [V(0, hull.keel(.38) + .006, .39), V(0, .075, .462), V(0, .165, .500), V(0, .265, .505), V(0, .345, .486),
       V(0, .405, .486), V(0, .438, .505)]
ship.tube("gold", bow, [.012, .019, .024, .022, .019, .019, .022], 7, (True, True))
ship.tube("wood", [p + V(0, 0, .012) for p in bow[:4]], .010, 5, (True, True))
# the dragon's head: brow, long snout, open jaw, horns and mane
head = V(0, .445, .505)
ship.tube("gold", [head, head + V(0, .016, .030), head + V(0, .008, .070), head + V(0, -.002, .092)],
          [.028, .031, .017, .011], 7, (True, True))
ship.tube("gold", [head + V(0, -.014, .012), head + V(0, -.040, .045), head + V(0, -.040, .072)], [.017, .012, .006], 5, (True, True))
ship.box("red", head + V(0, -.020, .050), (.016, .008, .040))
for side in (1, -1):
    ship.cone("gold", head + V(side * .014, .022, .006), head + V(side * .030, .072, -.028), .010, 5)
    ship.box("dark", head + V(side * .027, .018, .036), (.006, .010, .012))
    ship.cone("cream", head + V(side * .008, -.008, .078), head + V(side * .008, -.028, .080), .004, 4)
for y, z in [(.315, .470), (.365, .462), (.415, .462)]:
    ship.cone("gold", V(0, y, z), V(0, y + .022, z - .038), .010, 4)

stern = [V(0, hull.keel(-.38) + .006, -.39), V(0, .075, -.462), V(0, .165, -.500), V(0, .255, -.505), V(0, .320, -.490), V(0, .385, -.492)]
ship.tube("gold", stern, [.012, .019, .024, .022, .019, .019], 7, (True, False))
ship.tube("wood", [p + V(0, 0, -.012) for p in stern[:4]], .010, 5, (True, True))
# the curl starts where the post ends and rolls over aft, away from the deck
K.scroll(ship, stern[-1] + V(0, 0, -.038), .038, .019, turn=-1)

# shields down both sides
FACES = [("paint", "red"), ("gold", None), ("sailred", "cream"), ("paint", "red"), ("sailred", "cream")]
for side in (1, -1):
    for i, z in enumerate(np.linspace(-.285, .285, 10)):
        face, ring = FACES[(i + (side < 0)) % len(FACES)]
        normal = unit(V(side, .12, (hull.half(z - .02) - hull.half(z + .02)) / .04))
        p = hull.point(z, .95, side, .008 + .002 * (i % 2))
        K.shield(ship, p, normal, .047, face, ring=ring, sides=11)

# mast and sail
MZ = .015
foot = dy(MZ)
K.pole(ship, 0, MZ, foot, .715, .017, bands=(foot + .03, foot + .09, .655), tip=None)
ship.tube("gold", [V(0, foot, MZ), V(0, foot + .075, MZ)], .024, 8, (False, True))
ship.tube("iron", [V(0, .700, MZ), V(0, .722, MZ)], .019, 8, (True, True))
ship.tube("iron", [V(0, .72, MZ), V(0, .82, MZ)], [.004, .004], 5)
ship.cone("iron", V(0, .82, MZ), V(0, .86, MZ), .008, 4)
# the wind vane: a gilded arrow with a red flag
ship.tube("gold", [V(-.075, .752, MZ), V(.080, .776, MZ)], .0045, 4, (True, True))
ship.cone("gold", V(-.072, .752, MZ), V(-.125, .744, MZ), .015, 4)
K.pennant(ship, (.028, .780, MZ), (1, .10, 0), .095, .048)

YARD, LOW, W = .665, .295, .250
AHEAD = V(0, 0, 1)
BRACE = math.radians(-30)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def at(x, y, ahead=0.0):
    return V(0, y, MZ) + ACROSS * x + FORE * ahead


ship.part("sail_1", pivot=(0, YARD, MZ))
K.spar(ship, at(-W - .035, YARD, .026), at(W + .035, YARD, .026), .0105, wraps=6, wrap_cell="iron")
STRIPES = 7
bands = [(lambda u, k=k: (k + 1) / STRIPES, "sailred" if k % 2 == 0 else "sail") for k in range(STRIPES)]
K.sail(ship, [at(W, YARD - .008, .03), at(-W, YARD - .008, .03), at(-W, LOW, .035), at(W, LOW, .035)],
       FORE * .08, bands=bands, nu=12, rows=2)
K.spar(ship, at(-W - .02, LOW - .004, .04), at(W + .02, LOW - .004, .04), .0075, wraps=3, wrap_cell="iron")
ship.part("hull")
for side in (1, -1):
    ship.rope(V(0, .71, MZ), V(side * .006, .355, .470), .0028)
    ship.rope(V(0, .71, MZ), V(side * .060, .160, -.385), .0028)
    ship.rope(at(side * W, LOW, .035), hull.point(-.15, 1.0, side, -.01), .0022)
    ship.rope(at(side * (W + .02), YARD, .026), hull.point(-.24, 1.0, side, -.01), .0022)

# oars: at rest the blades hang clear of the water (the draft in unit.json), and dip only at the stroke
OAR_REST = .055
for side, name in ((1, "oar_left"), (-1, "oar_right")):
    zs = np.linspace(-.245, .265, 11)
    for i, z in enumerate(zs):  # one node each, pivoting at its own oarlock, so the game can row them
        root = hull.point(z, .66, side, -.012)
        ship.part(f"{name}_{i + 1}", pivot=root)
        K.oar(ship, root, root + V(side * .185, OAR_REST - root[1], -.012), width=.024, inboard=.01)
    ship.part("hull")
    for z in zs:
        ship.box("dark", hull.point(z, .66, side, .005), (.006, .014, .018))

ship.part("hull")  # where the archers stand, for the game's arrows
ship.muzzles(lambda side: [hull.point(z, 1.0, side, -.02) + V(0, 0.035, 0) for z in np.linspace(-0.24, 0.24, 6)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("drekar"))
