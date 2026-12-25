"""The Danish workboat: a beamy clinker lighter with blue quarters, a small banded square sail and a timber loading crane
over the stern with a cask on its hook."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.40, bow=0.45,
    half=[(-0.40, .085), (-0.30, .150), (-0.10, .180), (0.10, .172), (0.28, .128), (0.45, .014)],
    keel=[(-0.40, .075), (-0.30, .016), (-0.16, .000), (0.16, .000), (0.32, .030), (0.45, .140)],
    sheer=[(-0.40, .255), (-0.26, .215), (-0.06, .193), (0.14, .198), (0.30, .225), (0.45, .292)],
    section=[(0, .08), (.16, .66), (.40, .95), (.66, 1.02), (1.0, .96)])

ship.part("hull")
K.strakes(ship, hull, [(0, .14, "mast"), (.14, .28, "paint"), (.28, .42, "paint"), (.42, .56, "paint"),
                       (.56, .70, "paint"), (.70, .84, "paint"), (.84, 1.0, "blade")], n=26)
hull.close_end(ship, "wood", hull.stern, [0, .16, .42, .70, 1.0], -1)
hull.strip(ship, "blade", .70, .0060, n=26, out=.006)
hull.strip(ship, "blade", 1.0, .0100, n=26, lift=.003)

for side in (1, -1):
    # the blue quarter, rounded off towards amidships, inside a gilded strap
    zs = np.linspace(-.375, .03, 15)
    low = lambda z: float(np.interp(z, [-.375, -.30, -.10, -.01, .03], [.55, .34, .30, .44, .64]))
    pts = [[hull.point(z, low(z) + (.98 - low(z)) * k / 4, side, .008) for z in zs] for k in range(5)]
    ship.grid("blue", pts, [[((z + .375) / .41, k / 4) for z in zs] for k in range(5)], flip=side > 0, smooth=False)
    for k in (1, 2, 3):
        ship.tube("dark", [hull.point(z, low(z) + (.98 - low(z)) * k / 4, side, .0085) for z in zs], .0017, 3)
    ship.tube("gold", [hull.point(.038, t, side, .011) for t in (.14, .34, .56, .78, 1.02)], .0095, 4, (True, True))
    for i, t in enumerate((.55, .67, .79)):  # red fashion pieces at the counter
        ship.tube("red" if i != 1 else "blade", [hull.point(z, t, side, .010) for z in (-.398, -.36, -.325 + .02 * i)],
                  .0080, 4, (True, True))
    ship.tube("blade", [hull.point(-.385, t, side, .012) for t in (.45, .70, 1.04)], .0110, 4, (True, True))
    # fender on the bow quarter
    p = hull.point(.19, .50, side, .012)
    ship.tube("iron", [p - V(side * .010, 0, 0), p + V(side * .008, 0, 0)], .026, 9, (True, True))
    ship.tube("dark", [p + V(side * .008, 0, 0), p + V(side * .010, 0, 0)], .011, 8, (False, True))

K.inside(ship, hull, "wood", .45, n=26, steps=3)
K.cap_rail(ship, hull, "wood", thick=.016, n=26, lift=.004)
hull.deck(ship, "deck", .24, z0=-.39, z1=.42, n=26, inset=.012)


def dy(z):
    return K.deck_height(hull, z, .76)


for side in (1, -1):  # timberheads
    for z in np.linspace(-.33, .33, 11):
        ship.box("blade", hull.point(z, 1.0, side, -.012) + V(0, .014, 0), (.014, .022, .022))
for z in np.linspace(-.30, .30, 7):  # deck seams across
    ship.box("mast", (0, dy(z) + .0015, z), (K.half_at(hull, z, .76) * 2 - .034, .003, .004))

# ---- stem and stern posts
stem = [V(0, hull.keel(.34), .34), V(0, .100, .420), V(0, .200, .462), V(0, .318, .478), V(0, .362, .500)]
ship.tube("wood", stem, [.012, .016, .018, .017, .013], 6, (True, True))
ship.tube("blade", [stem[-2], stem[-1] + V(0, .006, .008)], .020, 6, (True, True))
ship.tube("wood", [V(0, .025, -.315), V(0, .100, -.400), V(0, .200, -.420), V(0, .262, -.418)], .015, 6, (True, True))
ship.box("wood", (0, .072, -.428), (.016, .110, .045))

# ---- casks
for x, z in [(.055, .010), (.078, -.075), (.092, -.155)]:
    K.barrel(ship, x, dy(z), z, .033, .078, hoop="gold", lid="wood", sides=10)
K.barrel(ship, -.060, dy(-.305), -.305, .034, .080, hoop="gold", lid="wood", sides=10)
K.barrel(ship, -.090, dy(-.07), -.07, .028, .062, hoop="iron", lid="wood")
K.crate(ship, -.080, dy(.11), .11, .052, .034, .060, "wood", "mast", .2)
K.crate(ship, .070, dy(.15), .15, .040, .028, .040, "blade", "mast", -.3)
K.coil(ship, -.010, dy(.25), .25, .042, 3, .0058)
K.coil(ship, .085, dy(.07), .07, .026, 2, .0048)

# ---- mast and banded sail
MZ = .115
foot = dy(MZ)
ship.box("blade", (0, foot + .008, MZ), (.110, .016, .100))
ship.box("wood", (0, foot + .020, MZ), (.070, .012, .064))
K.pole(ship, 0, MZ, foot, .775, .0170, cell="wood", bands=(foot + .03,), band_cell="iron", tip=None)
YARD, LOW, W = .710, .315, .215
BRACE = math.radians(-42)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def at(x, y, ahead=0.0):
    return V(0, y, MZ) + ACROSS * x + FORE * ahead


ship.part("sail_1", pivot=(0, YARD, MZ))
K.spar(ship, at(-W - .040, YARD, .024), at(W + .040, YARD, .024), .0100, cell="blade", tips=None, wraps=9)
K.sail(ship, [at(W, YARD - .008, .026), at(-W, YARD - .008, .026), at(-W * .95, LOW, .035), at(W * .95, LOW, .035)],
       FORE * .070, bands=[(lambda u: .44, "bluecloth"), (lambda u: .86, "sail"), (lambda u: 1.0, "gold")], nu=10, rows=4)
K.spar(ship, at(-W - .02, LOW - .006, .040), at(W + .02, LOW - .006, .040), .0080, cell="wood", tips=None, wraps=4)
ship.part("hull")
ship.rope(V(0, .765, MZ), V(0, .362, .495), .0026)
ship.rope(V(0, .765, MZ), V(0, dy(-.06) + .02, -.06), .0030)
for side in (1, -1):
    ship.rope(V(0, .765, MZ), at(side * W, YARD, .024), .0022)
    ship.rope(at(side * W, YARD, .024), hull.point(.20, 1.0, side, -.012), .0024)
    K.block(ship, hull.point(.20, 1.0, side, -.012) + V(0, .035, 0), .012)

# ---- the crane, slewing about the middle of its two posts
CZ = -.225
base = dy(CZ)
TOP = .560
ship.part("crane", pivot=(0, base, CZ))
ship.box("wood", (0, base + .012, CZ), (.135, .024, .095))


def beam(a, b, w, h, cell="wood"):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    across = V(1, 0, 0) if abs(d[0]) < .9 else V(0, 0, 1)
    up = unit(np.cross(d, across))
    across = np.cross(up, d)
    ship.box(cell, (a + b) / 2, (np.linalg.norm(b - a), h, w), axes=[d, up, across])


def strap(y, z, x, sx, sy, sz):
    ship.box("gold", (x, y, z), (sx, sy, sz))
    for k in (1, -1):
        ship.box("iron", (x + k * (sx / 2 + .002), y, z), (.004, .012, .012))


for x in (-.038, .038):
    beam((x, base, CZ), (x, TOP, CZ), .030, .030)
    strap(base + .060, CZ, x, .038, .048, .040)
    strap(TOP - .022, CZ, x, .038, .050, .040)
    beam((x, base, CZ + .080), (x, base + .120, CZ + .012), .022, .022)
beam((-.052, TOP + .004, CZ), (.052, TOP + .004, CZ), .028, .028)
beam((-.040, base + .150, CZ), (.040, base + .150, CZ), .022, .022)
TIP = V(0, TOP - .040, -.555)
beam((0, TOP - .006, CZ + .045), TIP, .036, .034)
beam((0, base + .135, CZ - .010), (0, TOP - .050, -.445), .030, .030)
strap(TOP - .048, -.440, 0, .046, .030, .040)
strap(base + .140, CZ - .016, 0, .046, .040, .034)
strap(TOP - .036, -.525, 0, .046, .048, .042)
for z, y, r in [(TIP[2], TIP[1] + .022, .026), (CZ + .040, TOP + .026, .022)]:
    ship.tube("iron", [V(-.014, y, z), V(.014, y, z)], r, 10, (True, True))
    ship.tube("gold", [V(-.020, y, z), V(.020, y, z)], r * .35, 8, (True, True))
ship.rope(V(0, TOP + .048, CZ + .040), V(0, TIP[1] + .048, TIP[2]), .0036)
ship.rope(V(0, TOP + .030, CZ + .058), V(0, base + .03, CZ + .075), .0036)
# the fall, hook and cask
HZ = TIP[2] - .022
ship.rope(V(0, TIP[1] + .018, HZ), V(0, .345, HZ), .0030)
ship.tube("red", [V(-.009, .328, HZ), V(.009, .328, HZ)], .020, 10, (True, True))
ship.tube("iron", [V(0, .310, HZ), V(0, .288, HZ), V(0, .272, HZ + .012), V(0, .278, HZ + .024)], .0052, 5, (True, True))
K.barrel(ship, 0, .150, HZ, .048, .100, hoop="gold", lid="wood", sides=12)
for k in (1, -1):
    ship.rope(V(0, .282, HZ), V(k * .036, .252, HZ), .0026)

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("danish_workboat"))
