"""The privateer: a lean fast cutter, one tall mast carrying a great raked sail and three headsails on a long bowsprit,
blue bows, a gilded sterncastle and a few light guns."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, loose_foot, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.46, bow=0.48,
    half=[(-0.46, .092), (-0.32, .122), (-0.06, .136), (0.16, .122), (0.34, .076), (0.48, .010)],
    keel=[(-0.46, .072), (-0.34, .016), (-0.18, .000), (0.16, .000), (0.34, .030), (0.48, .140)],
    sheer=[(-0.46, .190), (-0.28, .170), (-0.08, .158), (0.14, .165), (0.32, .188), (0.48, .235)],
    section=[(0, .06), (.16, .54), (.40, .86), (.68, 1.0), (1.0, .95)])

ship.part("hull")
K.strakes(ship, hull, [(0, .14, "wood"), (.14, .28, "wood")], n=26, lap=.004)
K.strakes(ship, hull, [(.28, .46, "paint"), (.46, .64, "paint"), (.64, .82, "paint"), (.82, 1.0, "cream")], n=26, lap=.0035)
hull.close_end(ship, "paint", hull.stern, [0, .14, .40, .68, 1.0], -1)
hull.strip(ship, "gold", .34, .0060, n=26, out=.004)
hull.strip(ship, "gold", .80, .0045, n=26, out=.004)
hull.strip(ship, "gold", 1.0, .0085, n=26, lift=.002)

# blue bows, edged in gold
for side in (1, -1):
    zs = np.linspace(.17, .468, 14)
    low = lambda z: float(np.interp(z, [.17, .24, .34, .47], [.66, .34, .28, .32]))
    pts = [[hull.point(z, low(z) + (.99 - low(z)) * k / 4, side, .0055) for z in zs] for k in range(5)]
    ship.grid("blue", pts, [[((z - .17) / .3, k / 4) for z in zs] for k in range(5)], flip=side > 0)
    ship.tube("gold", [hull.point(z, low(z), side, .008) for z in zs], .0062, 4, (True, True))
    ship.tube("gold", [hull.point(.17, t, side, .009) for t in (.78, .90, 1.0)], .0062, 4, (True, True))

hull.deck(ship, "deck", .14, z0=-.45, z1=.46, n=26, inset=.008)


def dy(z):
    return K.deck_height(hull, z, .86)


for side in (1, -1):
    zs = hull.stations(24, -.45, .46)
    pts = [[V(side * max(K.half_at(hull, z, t) - .010, .002), K.deck_height(hull, z, t), z) for z in zs] for t in (.84, 1.0)]
    ship.grid("wood", pts, [[(i / 23, t) for i in range(24)] for t in (0, .4)], flip=side < 0)
    hull_zs = np.linspace(-.24, .40, 15)
    for z in hull_zs:  # gilded timberheads along the rail
        ship.box("gold" if z > .22 else "wood", hull.point(z, 1.0, side, -.006) + V(0, .012, 0), (.012, .020, .018))

# ---- the sterncastle
S0, S1, SY = -.462, -.25, .255
zs = np.linspace(S0, S1, 7)
wid = lambda z: hull.half(z) * .93
ship.grid("deck", [[V(x * wid(z), SY, z) for z in zs] for x in np.linspace(1, -1, 5)],
          [[(i / 4, j / 6 * .5) for j in range(7)] for i in range(5)], flip=True)
for side in (1, -1):
    ship.grid("paint", [[V(side * wid(z), y(z), z) for z in zs] for y in (lambda z: hull.sheer(z) - .006, lambda z: SY)],
              [[(i / 6, t) for i in range(7)] for t in (0, .5)], flip=side > 0)
    ship.tube("gold", [V(side * wid(z), SY, z) for z in zs], .0085, 4, (True, True))
    ship.tube("gold", [V(side * wid(z), SY + .040, z) for z in zs], .0075, 4, (True, True))
    for z in np.linspace(S0, S1, 9):
        ship.box("blade", (side * wid(z), SY + .020, z), (.011, .040, .012))
    x = side * (wid(-.31) + .006)
    ship.box("gold", (x, .208, -.31), (.006, .086, .052))
    ship.box("blue", (x + side * .003, .208, -.31), (.005, .072, .038))
    for z in (-.435, -.375):
        ship.box("wood", (side * (wid(z) + .003), .215, z), (.006, .032, .026))
w = wid(S0)
ship.poly("paint", [(w, hull.sheer(S0) - .006, S0), (-w, hull.sheer(S0) - .006, S0), (-w, SY, S0), (w, SY, S0)])
for y in (SY, SY + .040):
    ship.tube("gold", [V(-w, y, S0), V(w, y, S0)], .0080, 4, (True, True))
for x in np.linspace(-w, w, 7):
    ship.box("blade", (x, SY + .020, S0), (.012, .040, .011))
for x in (-.045, .045):
    ship.box("gold", (x, .200, S0 - .003), (.050, .048, .005))
    ship.box("dark", (x, .200, S0 - .006), (.038, .036, .003))
ship.poly("wood", [(-wid(S1), dy(S1), S1), (wid(S1), dy(S1), S1), (wid(S1), SY, S1), (-wid(S1), SY, S1)])
for x in (-.062, 0, .062):
    ship.box("gold", (x, (dy(S1) + SY) / 2, S1 + .003), (.040, SY - dy(S1), .005))
    ship.box("dark", (x, (dy(S1) + SY) / 2 - .004, S1 + .006), (.028, SY - dy(S1) - .016, .003))
ship.tube("mast", [V(-.070, SY + .022, -.375), V(.070, SY + .022, -.375)], .022, 10, (True, True))
for x in (-.045, .045):
    ship.tube("iron", [V(x - .006, SY + .022, -.375), V(x + .006, SY + .022, -.375)], .024, 10, (True, True))

# ---- guns, deck gear
for side in (1, -1):
    for z in (-.135, -.065, .145):
        y = hull.sheer(z) - .006
        ship.box("wood", (side * (K.half_at(hull, z, .96) - .028), y - .004, z), (.040, .022, .036))
        ship.cannon((side * (K.half_at(hull, z, .96) - .040), y + .014, z), (side, .02, 0), length=.088, radius=.0125, sides=7)
for x, z, w_, h, l in [(.020, -.19, .070, .034, .058), (-.060, -.10, .046, .028, .050), (.000, .215, .056, .018, .056),
                       (-.045, -.215, .040, .040, .036)]:
    K.crate(ship, x, dy(z), z, w_, h, l, "wood", "mast")
K.coil(ship, -.010, dy(.36), .355, .036, 3, .0050)
K.coil(ship, .068, dy(-.01), -.01, .022, 2, .0042)
for x, z in [(.070, -.19), (-.075, .06)]:
    K.barrel(ship, x, dy(z), z, .022, .046, lid="wood")

# ---- stem, bowsprit, rudder
ship.tube("paint", [V(0, hull.keel(.36), .36), V(0, .105, .445), V(0, .180, .482), V(0, .240, .488)], .011, 6, (True, True))
ship.tube("gold", [V(0, .06, .415), V(0, .110, .458), V(0, .180, .496), V(0, .240, .502)], .0065, 4, (True, True))
SPRIT0, SPRIT1 = V(0, .215, .40), V(0, .305, .775)
K.spar(ship, SPRIT0, SPRIT1, .0125, cell="wood", tips="gold", wraps=3, wrap_cell="gold")
ship.box("wood", (0, .075, -.480), (.016, .130, .045))
ship.tube("mast", [V(0, .14, -.474), V(0, .20, -.468)], .010, 5, (True, True))

# ---- mast
MZ = .045
foot = dy(MZ)
K.pole(ship, 0, MZ, foot, 1.09, .020, cell="wood", bands=(foot + .03, .34, .46, .60, .92), band_cell="gold")
ship.tube("gold", [V(0, foot, MZ), V(0, foot + .016, MZ)], .034, 9, (True, True))
ship.box("blade", (0, .885, MZ), (.090, .018, .070))
ship.tube("rope", [V(0, foot + .02, MZ), V(0, foot + .045, MZ)], .025, 8, (True, True))
K.pennant(ship, (0, 1.095, MZ), (0, -.05, -1), .095, .040)

# ---- the great raked mainsail: yard low at the mast and peaking high aft, boom out over the stern
YA, YB = V(0, .640, .085), V(0, 1.140, -.475)
BA, BB = V(0, .345, .000), V(0, .375, -.610)
ship.part("sail_1", pivot=(0, .6, MZ))
K.spar(ship, YA + (YA - YB) * .06, YB + (YB - YA) * .04, .0105, cell="wood", tips="gold", wraps=5, wrap_cell="gold")


def foot_blue(u):
    return .30 + .20 * u


K.sail(ship, [YA + V(0, -.012, 0), YB + V(0, -.012, 0), BB + V(0, .012, 0), BA + V(0, .012, -.035)], V(.085, 0, 0),
       bands=[(foot_blue, "bluecloth"), (lambda u: 1.0, "sail")], nu=12, rows=6)
K.spar(ship, BA, BB + (BB - BA) * .05, .0095, cell="wood", tips="gold", wraps=3, wrap_cell="gold")

# ---- three headsails
for i, (head, tack, clew) in enumerate([(.985, .96, V(.040, .385, .545)), (.885, .66, V(.038, .360, .385)),
                                        (.780, .36, V(.036, .335, .205))]):
    h = V(0, head, MZ + .030)
    t = SPRIT0 + (SPRIT1 - SPRIT0) * tack
    if i == 2:
        t = V(0, .255, .430)
    ship.part(f"sail_{i + 2}", pivot=(h + t) / 2)
    K.sail(ship, [h, h, clew, t + V(0, .012, 0)], V(.040, 0, 0), nu=6, rows=8, hem="rope", pin=loose_foot)
    ship.part("hull")
    ship.rope(h, t, .0026)
    ship.rope(clew, hull.point(clew[2] - .12, 1.0, 1, -.01), .0018)

# ---- standing rigging
for side in (1, -1):
    for dz in (-.090, -.055, -.020, .015):
        b = hull.point(dz, 1.0, side, -.004) + V(0, .02, 0)
        ship.rope(V(side * .006, .88, MZ), b, .0022)
        K.block(ship, b + (V(side * .006, .88, MZ) - b) * .10, .011, "cream")
    ship.rope(BB, hull.point(-.44, 1.0, side, -.01), .0020)
ship.rope(V(0, 1.09, MZ), YB, .0024)
ship.rope(V(0, 1.09, MZ), SPRIT1, .0024)
ship.rope(YB, BB, .0018)
ship.rope(SPRIT1, V(0, .09, .44), .0024)

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [V(side * (K.half_at(hull, z, .96) + .048), hull.sheer(z) + .010, z) for z in (-.135, -.065, .145)])

ship.part("hull")
# On the port corner of the sterncastle rail, under the boom. `stern_lantern` would hang it from the rigging at the
# mainsail's peak, the highest thing over the stern.
rail = SY + .040
ship.lantern((wid(S0) - .004, rail + .030, S0 + .006), foot=rail - .004, s=1.3)
ship.write(output("privateer"))
