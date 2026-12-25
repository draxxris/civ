"""The galley: a small open double-ender of bare timber, a blue-footed square sail on yellow yards, round shields and two
long sweeps stowed over the stern."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.46, bow=0.45,
    half=[(-0.46, .008), (-0.38, .064), (-0.22, .128), (0.00, .150), (0.20, .136), (0.36, .082), (0.45, .008)],
    keel=[(-0.46, .120), (-0.36, .032), (-0.20, .000), (0.20, .000), (0.35, .030), (0.45, .100)],
    sheer=[(-0.46, .310), (-0.34, .200), (-0.16, .132), (0.00, .120), (0.16, .128), (0.32, .165), (0.45, .235)],
    section=[(0, .06), (.20, .58), (.45, .87), (.72, .98), (1.0, 1.0)])

ship.part("hull")
K.strakes(ship, hull, [(0, .14, "wood"), (.14, .28, "blade"), (.28, .42, "wood"), (.42, .56, "blade"),
                       (.56, .66, "wood"), (.66, .86, "blue"), (.86, 1.0, "blade")], n=30, lap=.006)
K.inside(ship, hull, "wood", .10, n=30, thick=.012, steps=6)
K.cap_rail(ship, hull, "blade", thick=.017, n=30)
hull.strip(ship, "gold", .86, .0035, n=28, out=.005)
for side in (1, -1):  # gilded knees at both quarters
    for z in (-.33, .34):
        ship.tube("gold", [hull.point(z, t, side, .006) for t in (.56, .70, .86, 1.02)], .0075, 4, (True, True))


def floor(z):
    return K.deck_height(hull, z, .22)


# floor boards, the walkway and its pale seam
hull.deck(ship, "wood", .78, z0=-.34, z1=.34, n=22, inset=.010)
ship.box("blade", (0, floor(0) + .012, -.005), (.050, .012, .60))
ship.box("paint", (0, floor(0) + .019, -.005), (.014, .004, .60))
for z in (-.25, .015, .25):  # thwarts
    w = K.half_at(hull, z, .72) * 2 - .014
    ship.box("blade" if z else "wood", (0, K.deck_height(hull, z, .72), z), (w, .016, .042 if z == .015 else .028))
for z in np.linspace(-.30, .30, 9):  # ribs
    for side in (1, -1):
        ship.tube("mast", [V(side * (K.half_at(hull, z, t) - .016), K.deck_height(hull, z, t), z)
                           for t in (.20, .45, .70, .92)], .005, 4)

# stem and stern posts, each ending in a gilded curl
for end, pts, head, turn, r in [
        (1, [V(0, .020, .355), V(0, .075, .425), V(0, .160, .462), V(0, .240, .468), V(0, .288, .462)],
         V(0, .300, .448), -1, .033),
        (-1, [V(0, .022, -.365), V(0, .085, -.440), V(0, .190, -.475), V(0, .300, -.478), V(0, .385, -.462)],
         V(0, .400, -.446), 1, .036)]:
    ship.tube("blade", pts, [.012, .018, .022, .020, .018], 7, (True, True))
    ship.tube("wood", [p + V(0, 0, end * .014) for p in pts[:4]], .008, 5, (True, True))
    ship.tube("gold", [pts[-1] - V(0, .022, 0), pts[-1] + V(0, .012, 0)], .024, 8, (True, True))
    K.scroll(ship, head, r, .019, turn=turn)
    ship.tube("iron", [pts[-2] + V(0, .020, 0), pts[-2] + V(0, .034, 0)], .025, 8, (True, True))

# shields amidships
for side in (1, -1):
    for z in np.linspace(-.165, .185, 5):
        normal = unit(V(side, .16, (hull.half(z - .02) - hull.half(z + .02)) / .04))
        K.shield(ship, hull.point(z, .95, side, .008), normal, .047, "blade", rim="paint", boss="gold", sides=14)

# mast and sail
MZ = .015
foot = floor(MZ)
K.pole(ship, 0, MZ, foot, .580, .015, cell="blade", bands=(foot + .085,), band_cell="iron")
ship.box("wood", (0, foot + .04, MZ), (.040, .08, .040))
YARD, LOW, W = .545, .235, .180
BRACE = math.radians(30)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def at(x, y, ahead=0.0):
    return V(0, y, MZ) + ACROSS * x + FORE * ahead


def peak(u):
    return max(0.0, 0.70 - abs(u - .48) * 1.30)


ship.part("sail_1", pivot=(0, YARD, MZ))
K.spar(ship, at(-W - .04, YARD, .022), at(W + .04, YARD, .022), .0095, cell="gold", tips="gold", wraps=5)
K.sail(ship, [at(W, YARD - .008, .024), at(-W * .96, YARD - .008, .024), at(-W * .96, LOW, .03), at(W, LOW, .03)],
       FORE * .055, bands=[(peak, "bluecloth"), (lambda u: 1.0, "sail")], nu=14, edges=[.48], rows=4)
K.spar(ship, at(-W - .025, LOW - .006, .034), at(W + .025, LOW - .006, .034), .0078, cell="gold", tips="gold", wraps=4)
ship.part("hull")
for side in (1, -1):
    ship.rope(V(0, .570, MZ), hull.point(.31, 1.0, side, -.012), .0027)
    ship.rope(at(side * W, YARD, .022), hull.point(-.26, 1.0, side, -.012), .0027)
    ship.rope(at(side * W, LOW, .03), hull.point(-.12, 1.0, side, -.012), .002)
ship.rope(V(0, .577, MZ), V(0, .378, -.45), .0027)

# two long sweeps lashed in the stern, blades high
for side in (1, -1):
    root = V(side * .045, floor(-.22) + .030, -.20)
    K.oar(ship, root, V(side * .215, .480, -.520), width=.042, radius=.0085, grip="gold")
    ship.tube("iron", [root + V(-.022, .006, 0), root + V(.022, .006, 0)], .009, 6, (True, True))

# oars
for side, name in ((1, "oar_left"), (-1, "oar_right")):
    zs = np.linspace(-.225, .235, 6)
    for i, z in enumerate(zs):  # one node each, pivoting at its own oarlock, so the game can row them
        root = hull.point(z, .66, side, -.014)
        ship.part(f"{name}_{i + 1}", pivot=root)
        K.oar(ship, root, root + V(side * .205, .012 - root[1], -.028), width=.040, radius=.0062, inboard=.012)
    ship.part("hull")
    for z in zs:
        ship.box("dark", hull.point(z, .66, side, .006), (.008, .018, .022))

ship.part("hull")  # where the archers stand, for the game's arrows
ship.muzzles(lambda side: [hull.point(z, 1.0, side, -.02) + V(0, 0.035, 0) for z in np.linspace(-0.2, 0.2, 5)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("galley"))
