"""The caravel: a slim pale hull with a railed quarterdeck and blue quarter panels, three masts of tall raked sails
painted blue across the foot."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.46, bow=0.47,
    half=[(-0.46, .100), (-0.32, .128), (-0.08, .140), (0.16, .132), (0.32, .094), (0.47, .014)],
    keel=[(-0.46, .085), (-0.36, .020), (-0.22, .000), (0.20, .000), (0.34, .024), (0.47, .130)],
    sheer=[(-0.46, .255), (-0.30, .232), (-0.12, .196), (0.08, .186), (0.28, .208), (0.47, .275)],
    section=[(0, .07), (.14, .55), (.34, .85), (.60, 1.0), (1.0, .94)])

ship.part("hull")
K.strakes(ship, hull, [(0, .11, "wood"), (.11, .22, "blade"), (.22, .33, "wood"), (.33, .54, "blade")], n=24, lap=.004)
hull.band(ship, "paint", .54, .84, steps=3, n=24)
hull.band(ship, "cream", .84, 1.0, steps=1, n=24)
hull.close_end(ship, "paint", hull.stern, [0, .14, .34, .45, .60, .84, 1.0], -1)
hull.strip(ship, "gold", .54, .0070, n=24)
hull.strip(ship, "gold", .84, .0050, n=24)
hull.strip(ship, "wood", 1.0, .0085, n=24, lift=.002)
hull.strip(ship, "gold", .28, .0035, n=24)


def panel(side):
    """The blue quarter panel, rounded off towards the waist, edged in gold."""
    zs = np.linspace(hull.stern + .02, -.02, 16)
    top = lambda z: float(np.interp(z, [-.46, -.30, -.17, -.10, -.02], [.80, .84, .98, .99, .72]))
    low = lambda z: float(np.interp(z, [-.46, -.34, -.26, -.05, -.02], [.62, .60, .50, .50, .70]))
    pts = [[hull.point(z, low(z) + (top(z) - low(z)) * k / 3, side, .0042) for z in zs] for k in range(4)]
    ship.grid("blue", pts, [[((z + .46) / .45, k / 3) for z in zs] for k in range(4)], flip=side > 0)
    for f in (low, top):
        ship.tube("gold", [hull.point(z, f(z), side, .007) for z in zs], .0052, 4, (True, True))


for side in (1, -1):
    panel(side)
    for z in (-.20,):
        p = hull.point(z, .70, side, .006)
        ship.box("cream", p, (.008, .040, .040))
        ship.box("dark", p + V(side * .003, 0, 0), (.006, .022, .022))
    for z in (-.355, .03, .24):
        ship.box("gold", hull.point(z, .84, side, .006), (.010, .024, .026))
    # blue flash and gilded eye at the bow
    zs = np.linspace(.33, .455, 8)
    pts = [[hull.point(z, t, side, .004) for z in zs] for t in (.62, .83)]
    ship.grid("blue", pts, [[(i / 7, t) for i in range(8)] for t in (0, .5)], flip=side > 0)
    ship.tube("gold", [hull.point(z, t, side, .006) for z, t in [(.29, .50), (.36, .58), (.42, .72), (.462, .92)]],
              .0058, 4, (True, True))

hull.deck(ship, "deck", .12, z0=-.445, z1=.45, n=26, inset=.008)


def dy(z):
    return K.deck_height(hull, z, .88)


# waist rails: a low bulwark inside the sheer
for side in (1, -1):
    zs = hull.stations(24, -.44, .45)
    pts = [[V(side * max(K.half_at(hull, z, t) - .010, .002), K.deck_height(hull, z, t), z) for z in zs] for t in (.86, 1.0)]
    ship.grid("wood", pts, [[(i / 23, t) for i in range(24)] for t in (0, .4)], flip=side < 0)

# the quarterdeck, railed all round, with a companion of pale steps
Q0, Q1, QY = -.455, -.27, .283
zs = np.linspace(Q0, Q1, 8)
width = lambda z: hull.half(z) * .96
pts = [[V(x * width(z), QY, z) for z in zs] for x in np.linspace(1, -1, 5)]
ship.grid("deck", pts, [[(i / 4, j / 7 * .5) for j in range(8)] for i in range(5)], flip=True)
for side in (1, -1):
    wall = [[V(side * width(z), y(z), z) for z in zs] for y in (lambda z: hull.sheer(z) - .006, lambda z: QY)]
    ship.grid("paint", wall, [[(i / 7, t) for i in range(8)] for t in (0, .5)], flip=side > 0)
    ship.tube("gold", [V(side * width(z), QY, z) for z in zs], .0062, 4, (True, True))
    ship.tube("wood", [V(side * width(z), QY + .044, z) for z in zs], .0062, 4, (True, True))
    for z in np.linspace(Q0, Q1, 8):
        ship.box("wood", (side * width(z), QY + .022, z), (.009, .044, .009))
for z in (Q0,):
    w = width(z)
    ship.poly("paint", [(w, hull.sheer(z) - .006, z), (-w, hull.sheer(z) - .006, z), (-w, QY, z), (w, QY, z)])
    ship.tube("gold", [V(-w, QY, z), V(w, QY, z)], .0062, 4)
    ship.tube("wood", [V(-w, QY + .044, z), V(w, QY + .044, z)], .0062, 4)
    for x in np.linspace(-w, w, 9):
        ship.box("wood", (x, QY + .022, z), (.009, .044, .009))
ship.poly("wood", [(-width(Q1), dy(Q1), Q1), (width(Q1), dy(Q1), Q1), (width(Q1), QY, Q1), (-width(Q1), QY, Q1)])
for side in (1, -1):
    ship.box("dark", (side * .082, dy(Q1) + .032, Q1 + .002), (.034, .058, .004))
for i in range(5):
    y = QY - i * (QY - dy(Q1)) / 5
    ship.box("cream", (0, (y + dy(Q1)) / 2, Q1 + .012 + i * .022), (.098, y - dy(Q1), .022))
ship.box("cream", (0, QY + .016, -.305), (.105, .032, .060))
ship.box("blade", (0, QY + .034, -.305), (.085, .008, .044))
ship.box("gold", (0, QY + .006, -.305), (.111, .010, .066))

# the rudder hanging low under the counter, and the stem with its bowsprit
ship.box("wood", (0, .078, -.485), (.018, .156, .050))
ship.box("blade", (0, .070, -.522), (.014, .120, .026))
ship.tube("mast", [V(0, .150, -.470), V(0, .235, -.462)], .011, 6, (True, True))
for y in (.035, .110):
    ship.box("iron", (0, y, -.490), (.022, .012, .068))
stem = [V(0, .030, .355), V(0, .100, .436), V(0, .190, .470), V(0, .265, .476)]
ship.tube("blade", stem, .012, 6, (True, True))
K.spar(ship, (0, .245, .425), (0, .345, .610), .012, cell="blade", tips="gold", wraps=2, wrap_cell="gold")

# the pale runway down the middle with its hatches and gear
for a, b in zip(np.linspace(-.17, .36, 9)[:-1], np.linspace(-.17, .36, 9)[1:]):
    ship.box("iron" if False else "paint", (0, (dy(a) + dy(b)) / 2 + .002, (a + b) / 2), (.064, .008, b - a))
for x, z, w, l, cell in [(-.070, .300, .050, .045, "blade"), (.000, -.105, .032, .036, "gold"), (.022, .075, .038, .030, "wood"),
                         (.078, -.15, .030, .050, "wood"), (-.082, -.02, .028, .030, "gold"), (.074, .12, .026, .030, "gold"),
                         (-.072, .15, .030, .040, "wood"), (.000, .375, .040, .028, "wood")]:
    K.crate(ship, x, dy(z) + .004, z, w, .022, l, cell, "mast")

# masts, raked sails and rigging: (z, top, port yard y, starboard yard y, port half, starboard half, foot)
MASTS = [(-.235, .800, .780, .610, .200, .105, .345), (.020, 1.000, .975, .775, .205, .115, .405),
         (.255, .945, .915, .735, .185, .105, .405)]
BRACE = math.radians(36)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def blue_top(u):
    return .50 - .43 * u


for i, (z, top, high, lowtop, port, star, low) in enumerate(MASTS):
    def at(x, y, ahead=0.0, z=z):
        return V(0, y, z) + ACROSS * x + FORE * ahead

    foot = QY if z < Q1 else dy(z)
    ship.part("hull")
    K.pole(ship, 0, z, foot, top, .0145, cell="blade", bands=(foot + .03, foot + (top - foot) * .34, foot + (top - foot) * .68))
    ship.tube("gold", [V(0, foot, z), V(0, foot + .022, z)], .026, 8, (True, True))
    ship.part(f"sail_{i + 1}", pivot=(0, (high + low) / 2, z))
    a, b = at(port, high, .022), at(-star, lowtop, .022)
    K.spar(ship, a + (a - b) * .09, b + (b - a) * .09, .0080, cell="blade", tips="gold", wraps=4)
    c0, c1 = at(port * 1.14, low - .025, .03), at(-star * .95, low + .012, .03)
    K.sail(ship, [a, b, c1, c0], FORE * .060, bands=[(blue_top, "bluecloth"), (lambda u: 1.0, "sail")], nu=8, rows=4)
    K.spar(ship, c0 + (c0 - c1) * .08, c1 + (c1 - c0) * .08, .0062, cell="blade", tips=None, wraps=2)
    ship.part("hull")
    for side in (1, -1):
        for dz in (-.070, -.030):
            ship.rope(V(side * .006, top - .08, z), hull.point(max(z + dz, -.44), 1.0, side, -.008), .0022)
    if i != 1:
        ship.poly("gold", [(0, top - .012, z), (.052, top - .004, z - .012), (0, top + .006, z)])
        ship.poly("gold", [(0, top + .006, z), (.052, top - .004, z - .012), (0, top - .012, z)])
ship.rope(V(0, .79, -.235), V(0, .98, .020))
ship.rope(V(0, .99, .020), V(0, .935, .255))
ship.rope(V(0, .935, .255), V(0, .342, .606))
ship.rope(V(0, .80, .255), V(0, .315, .560))
K.pennant(ship, (0, 1.005, .020), (.8, 0, -.6), .070, .026, cell="gold")

ship.part("hull")  # where the archers stand, for the game's arrows
ship.muzzles(lambda side: [hull.point(z, 1.0, side, -.02) + V(0, 0.035, 0) for z in np.linspace(-0.28, 0.28, 6)])

ship.write(output("caravel"))
