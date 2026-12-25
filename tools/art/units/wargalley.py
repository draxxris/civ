"""The war galley: a broad pale hull banded in gold, an iron ram under a square fighting platform with a bolt thrower, one
great square sail and a full bank of short oars."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.46, bow=0.42,
    half=[(-0.46, .012), (-0.38, .100), (-0.22, .162), (0.00, .180), (0.20, .166), (0.34, .116), (0.42, .045)],
    keel=[(-0.46, .130), (-0.36, .034), (-0.20, .000), (0.20, .000), (0.34, .016), (0.42, .050)],
    sheer=[(-0.46, .340), (-0.34, .235), (-0.18, .180), (0.00, .172), (0.18, .176), (0.32, .188), (0.42, .200)],
    section=[(0, .08), (.18, .62), (.42, .90), (.68, 1.0), (1.0, .97)])

ship.part("hull")
K.strakes(ship, hull, [(a, a + .14, "paint") for a in (0, .14, .28, .42, .56, .70)] + [(.84, 1.0, "cream")], n=28)
hull.close_end(ship, "paint", hull.bow, [0, .18, .42, .68, 1.0], 1)
K.inside(ship, hull, "cream", .55, n=28)
K.cap_rail(ship, hull, "gold", thick=.022, n=28, lift=.004)
hull.strip(ship, "gold", 1.0, .0100, n=28, out=.003)
hull.strip(ship, "gold", .70, .0050, n=28, out=.006)
for side in (1, -1):  # gilded straps round the belly
    for z in (-.34, -.17, .20, .33):
        ship.tube("gold", [hull.point(z, t, side, .008) for t in (.10, .28, .50, .70, .86, 1.03)], .012, 4, (True, True))
hull.deck(ship, "deck", .20, z0=-.40, z1=.41, n=26, inset=.012)


def dy(z):
    return K.deck_height(hull, z, .80)


# hatches, chests and coiled gear
for x, z, w, l, yaw in [(-.075, -.02, .075, .070, .1), (-.02, .13, .085, .055, -.05), (.085, .10, .045, .045, .3),
                        (.070, -.19, .050, .065, 0), (-.085, -.24, .040, .050, -.3), (.090, -.06, .030, .045, .2),
                        (-.095, .19, .040, .035, 0), (-.074, -.315, .050, .042, .15)]:
    K.crate(ship, x, dy(z), z, w, .026, l, "wood", "mast", yaw)
    ship.box("blade", (x, dy(z) + .029, z), (w * .5, .006, l * .4))
for x, z in [(.075, .19), (-.065, -.15)]:
    K.coil(ship, x, dy(z), z, .030, 2, .0055)


def bolt_thrower(x, y, z, facing, s=1.0):
    """A part of its own, `ballista_N`, turning on its stock: the game trains it round now and then."""
    ship.part(f"ballista_{ship._number('ballista_')}", pivot=(x, y, z))
    ship.box("wood", (x, y + .016 * s, z), (.040 * s, .032 * s, .055 * s))
    ship.box("iron", (x, y + .040 * s, z + facing * .012 * s), (.020 * s, .018 * s, .140 * s))
    ship.tube("iron", [V(x - .090 * s, y + .052 * s, z + facing * .026 * s), V(x - .045 * s, y + .048 * s, z + facing * .060 * s),
                       V(x, y + .048 * s, z + facing * .068 * s), V(x + .045 * s, y + .048 * s, z + facing * .060 * s),
                       V(x + .090 * s, y + .052 * s, z + facing * .026 * s)], .0062 * s, 5, (True, True))
    for k in (1, -1):
        ship.rope(V(x + k * .090 * s, y + .052 * s, z + facing * .026 * s), V(x, y + .050 * s, z - facing * .03 * s), .0018)
    ship.cone("paint", V(x, y + .052 * s, z + facing * .06 * s), V(x, y + .052 * s, z + facing * .115 * s), .008 * s, 5)


# the fighting platform over the bow
PY = .236
ship.box("wood", (0, PY - .012, .355), (.235, .024, .200))
ship.box("deck", (0, PY + .002, .355), (.215, .006, .180))
for x in (-.114, .114):
    ship.box("gold", (x, PY + .005, .355), (.022, .022, .214))
for z in (.254, .456):
    ship.box("gold", (0, PY + .005, z), (.250, .018, .022))
for side in (1, -1):
    ship.tube("wood", [hull.point(.33, .9, side, -.01), V(side * .100, PY - .02, .42)], .013, 5)
bolt_thrower(0, PY + .004, .365, 1, 1.05)
bolt_thrower(.02, dy(-.28), -.27, -1, .72)
ship.part("hull")

# the ram
ship.tube("iron", [V(0, .052, .395), V(0, .062, .475)], [.040, .036], 8, (True, True))
ship.tube("gold", [V(0, .062, .450), V(0, .064, .490)], .045, 8, (True, True))
ship.tube("iron", [V(0, .064, .488), V(0, .066, .505)], .037, 8, (True, True))
ship.tube("paint", [V(0, .066, .503), V(0, .070, .560), V(0, .072, .605)], [.028, .024, .001], 8, (True, False))

# the stern post and its curl, with a cutwater keel strip
post = [V(0, .020, -.355), V(0, .095, -.440), V(0, .215, -.478), V(0, .330, -.478), V(0, .415, -.466)]
ship.tube("paint", post, [.014, .022, .027, .026, .024], 7, (True, True))
ship.tube("gold", [p + V(0, 0, -.022) for p in post[1:]], .010, 5, (True, True))
ship.box("gold", (0, .425, -.462), (.052, .050, .050))
K.scroll(ship, (0, .452, -.448), .036, .022, turn=1)
ship.tube("wood", [V(0, .375, -.468), V(0, .398, -.466)], .030, 8, (True, True))

# mast, yard and sail
MZ = .0
foot = dy(MZ)
ship.box("gold", (0, foot + .012, MZ), (.085, .024, .085))
ship.box("wood", (0, foot + .028, MZ), (.060, .012, .060))
K.pole(ship, 0, MZ, foot, .810, .019, cell="blade", bands=(.750,), band_cell="rope", tip=None)
ship.box("red", (0, .820, MZ), (.028, .036, .028))
YARD, LOW, W = .735, .345, .285
BRACE = math.radians(22)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def at(x, y, ahead=0.0):
    return V(0, y, MZ) + ACROSS * x + FORE * ahead


def blue_top(u):
    return float(np.interp(u, [0, .34, .66, 1.0], [.12, .93, .93, .55]))


ship.part("sail_1", pivot=(0, YARD, MZ))
K.spar(ship, at(-W - .035, YARD, .028), at(W + .035, YARD, .028), .0095, cell="wood", tips=None, wraps=9)
K.sail(ship, [at(W, YARD - .008, .03), at(-W, YARD - .008, .03), at(-W * .97, LOW, .045), at(W * .97, LOW, .045)],
       FORE * .095, bands=[(blue_top, "bluecloth"), (lambda u: 1.0, "sail")], nu=12, edges=[.34, .66], rows=5)
ship.part("hull")
for side in (1, -1):
    ship.rope(V(0, .795, MZ), V(side * .070, PY + .01, .29), .0038)
    ship.rope(V(0, .795, MZ), at(side * W * .8, YARD, .028), .0022)
    ship.rope(at(side * W * .97, LOW, .045), hull.point(-.16, 1.0, side, -.012), .0026)
    K.block(ship, V(side * .070, PY + .04, .29), .013)
ship.rope(V(0, .795, MZ), V(0, .40, -.45), .0030)

# the oars, run out through gilded ports
for side, name in ((1, "oar_left"), (-1, "oar_right")):
    zs = np.linspace(-.245, .150, 11)
    for i, z in enumerate(zs):  # one node each, pivoting at its own oarlock, so the game can row them
        root = hull.point(z, .62, side, -.014)
        ship.part(f"{name}_{i + 1}", pivot=root)
        K.oar(ship, root, root + V(side * .160, -.055, -.012), width=.018, shaft="cream", blade="cream",
              radius=.0064, inboard=.008)
    ship.part("hull")
    for z in zs:
        ship.box("gold", hull.point(z, .62, side, .006), (.008, .022, .024))
        ship.box("dark", hull.point(z, .62, side, .0095), (.006, .012, .014))

ship.part("hull")  # where the archers stand, for the game's arrows
ship.muzzles(lambda side: [hull.point(z, 1.0, side, -.02) + V(0, 0.035, 0) for z in np.linspace(-0.22, 0.18, 6)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("wargalley"))
