"""The cog: a tubby high-sided merchant in dark timber with a blue sheer band, one broad sail striped up and down, a
timber-framed house under a red roof aft and barrels in the waist."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.38, bow=0.38,
    half=[(-0.38, .140), (-0.26, .178), (-0.04, .198), (0.16, .184), (0.29, .128), (0.38, .020)],
    keel=[(-0.38, .085), (-0.28, .022), (-0.16, .000), (0.16, .000), (0.28, .032), (0.38, .150)],
    sheer=[(-0.38, .335), (-0.22, .292), (-0.04, .258), (0.12, .262), (0.26, .292), (0.38, .355)],
    section=[(0, .10), (.14, .60), (.34, .90), (.56, 1.0), (1.0, .95)])

ship.part("hull")
K.strakes(ship, hull, [(0, .12, "wood"), (.12, .24, "mast"), (.24, .36, "wood"), (.36, .48, "mast"), (.48, .60, "wood")], n=26)
K.strakes(ship, hull, [(.60, .73, "blue"), (.73, .86, "blue"), (.86, .98, "blue")], n=26, lap=.004)
hull.band(ship, "cream", .98, 1.0, steps=1, n=26)
hull.close_end(ship, "wood", hull.stern, [0, .14, .34, .60], -1)
hull.close_end(ship, "cream", hull.stern, [.60, .80, 1.0], -1)
hull.strip(ship, "gold", .60, .0075, n=26, out=.004)
hull.strip(ship, "gold", 1.0, .0100, n=26, lift=.003)
for side in (1, -1):  # the wales' upright timbers
    for z in (-.25, -.12, .02, .16, .27):
        ship.tube("mast", [hull.point(z, t, side, .008) for t in (.26, .42, .60)], .0085, 4, (True, True))
        ship.box("iron", hull.point(z, .45, side, .016), (.008, .020, .012))
    ship.tube("gold", [hull.point(-.13, t, side, .009) for t in (.60, .80, 1.01)], .007, 4, (True, True))
    ship.tube("gold", [hull.point(.22, t, side, .009) for t in (.60, .80, 1.01)], .007, 4, (True, True))
w = hull.half(hull.stern)
for t in (.60, 1.0):
    y = K.deck_height(hull, hull.stern, t)
    ship.tube("gold", [V(-w * .97, y, -.385), V(w * .97, y, -.385)], .0085, 4, (True, True))
for x0, x1 in [(-.11, -.06), (-.02, -.06), (.02, .06), (.11, .06)]:  # framing across the transom
    ship.tube("mast", [V(x0, hull.sheer(-.38) - .007, -.386), V(x1, K.deck_height(hull, -.38, .62), -.386)], .0065, 4)

hull.deck(ship, "deck", .22, z0=-.37, z1=.355, n=24, inset=.010)


def dy(z):
    return K.deck_height(hull, z, .78)


for side in (1, -1):  # inner bulwark
    zs = hull.stations(22, -.37, .36)
    pts = [[V(side * max(K.half_at(hull, z, t) - .012, .002), K.deck_height(hull, z, t), z) for z in zs] for t in (.76, 1.0)]
    ship.grid("blade", pts, [[(i / 21, t) for i in range(22)] for t in (0, .5)], flip=side < 0)
    for z in (-.05, .09, .24):
        ship.tube("gold", [hull.point(z, 1.0, side, -.008), hull.point(z, 1.0, side, -.008) + V(0, .030, 0)], .010, 5, (True, True))

# ---- the house: cream plaster in dark framing, a red roof swept up at the eaves
H0, H1, HW = -.362, -.180, .118
base, wall = dy(-.27) - .005, dy(-.27) + .112
ridge = wall + .102
ship.box("cream", (0, (base + wall) / 2, (H0 + H1) / 2), (HW * 2, wall - base, H1 - H0))


def beam(a, b, r=.0070, cell="mast"):
    ship.tube(cell, [V(*a), V(*b)], r, 4, (True, True))


for side in (1, -1):
    x = side * (HW + .002)
    for z in (H0, H0 + .066, H0 + .133, H1):
        beam((x, base, z), (x, wall, z))
    beam((x, wall, H0), (x, wall, H1))
    beam((x, base + .022, H0), (x, base + .022, H1))
    ship.box("gold", (x, base + .048, -.230), (.008, .050, .036))
    ship.box("dark", (x + side * .004, base + .048, -.230), (.003, .036, .004))
for z, out in ((H0 - .002, -1), (H1 + .002, 1)):
    tri = [(HW, wall, z), (0, ridge - .012, z), (-HW, wall, z)]
    ship.poly("cream", tri if out > 0 else tri[::-1])
    zf = z + out * .002
    for x in (-HW, -.048, .048, HW):
        beam((x, base, zf), (x, wall + (ridge - wall) * (1 - abs(x) / HW) * .9, zf))
    beam((-HW, wall, zf), (HW, wall, zf))
    beam((-HW, base, zf), (-.048, wall, zf), .0055)
    beam((HW, base, zf), (.048, wall, zf), .0055)
    ship.box("gold", (0, base + .050, z + out * .004), (.056, .092, .006))
    ship.box("blade", (0, base + .050, z + out * .008), (.006, .084, .002))
# roof: planks running from ridge to eaves, with a flare at the foot
PROFILE = [(0.0, ridge), (.040, ridge - .050), (.090, wall + .026), (.125, wall - .006), (.162, wall - .006)]
R0, R1, PLANKS = H0 - .030, H1 + .030, 7
for side in (1, -1):
    for i in range(PLANKS):
        za, zb = R0 + (R1 - R0) * i / PLANKS, R0 + (R1 - R0) * (i + 1) / PLANKS
        lift = .006 if i % 2 == 0 else 0.0
        cell = "red" if i % 3 else "sailred"
        pts = [[V(side * x, y + lift, z) for x, y in PROFILE] for z in (za, zb)]
        ship.grid(cell, pts, [[((i % 3) * .3 + j * .3, k / 4) for k in range(5)] for j in (0, 1)], flip=side < 0, smooth=False)
        ship.grid("wood", [[p - V(0, .012, 0) for p in row] for row in pts], [[(j, k / 4) for k in range(5)] for j in (0, 1)],
                  flip=side > 0, smooth=False)
    for z in (R0, R1):
        ship.tube("red", [V(side * x, y - .001, z) for x, y in PROFILE], .011, 4, (True, True))
beam((0, ridge + .006, R0), (0, ridge + .006, R1), .011, "red")
for z, d in ((R0, -1), (R1, 1)):
    ship.tube("gold", [V(0, ridge, z), V(0, ridge + .028, z + d * .006), V(0, ridge + .050, z - d * .004)],
              [.013, .010, .004], 5, (True, True))

# ---- stem, sternpost, rudder and tiller
stem = [V(0, hull.keel(.29), .29), V(0, .090, .350), V(0, .210, .385), V(0, .340, .388), V(0, .385, .383)]
ship.tube("wood", stem, .016, 6, (True, True))
K.scroll(ship, (0, .365, .400), .026, .012, turn=1)
ship.tube("wood", [V(0, .020, -.300), V(0, .085, -.385), V(0, .200, -.394)], .014, 6, (True, True))
for i, (y, l) in enumerate([(.030, .075), (.088, .064), (.146, .050)]):
    ship.box("wood" if i % 2 else "mast", (0, y, -.408 - l / 2 + .014), (.026, .058, l))
    ship.box("iron", (0, y + .022, -.412), (.032, .010, .045))
ship.tube("mast", [V(0, .165, -.440), V(0, .200, -.495)], .010, 6, (True, True))
ship.tube("iron", [V(0, .200, -.495), V(0, .209, -.509)], .013, 6, (True, True))

# ---- barrels and crates in the waist
for x, z, r, h in [(.075, .080, .032, .070), (.012, .095, .032, .070), (.108, .020, .030, .066), (.048, .020, .033, .072),
                   (.090, .140, .028, .060)]:
    K.barrel(ship, x, dy(z), z, r, h)
K.barrel(ship, .045, dy(.05) + .072, .056, .030, .064)
K.barrel(ship, -.085, dy(.12), .120, .028, .060)
K.crate(ship, .075, dy(-.11), -.108, .060, .040, .052, "wood", "mast", .25)
K.crate(ship, -.085, dy(-.09), -.095, .044, .034, .044, "blade", "mast", -.3)
K.crate(ship, -.070, dy(-.03), -.030, .040, .028, .040, "wood", "mast", .1)

# ---- mast, yards, striped sail
MZ = -.025
foot = dy(MZ)
K.pole(ship, 0, MZ, foot, .925, .0195, cell="wood", bands=(foot + .05, .40, .70), band_cell="iron", tip=None)
ship.tube("iron", [V(0, .805, MZ), V(0, .826, MZ)], [.026, .048], 9, (True, False))
ship.tube("iron", [V(0, .826, MZ), V(0, .836, MZ)], .050, 9, (True, True))
YARD, LOW, W = .765, .380, .290
BRACE = math.radians(-34)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def at(x, y, ahead=0.0):
    return V(0, y, MZ) + ACROSS * x + FORE * ahead


ship.part("sail_1", pivot=(0, YARD, MZ))
K.spar(ship, at(-W - .045, YARD, .032), at(W + .045, YARD, .032), .0105, cell="wood", tips="blade", wraps=8)
STRIPES = 13
K.sail(ship, [at(W, YARD - .008, .034), at(-W, YARD - .008, .034), at(-W * .93, LOW, .060), at(W * .93, LOW, .060)],
       FORE * .115, bands=[(lambda u: 1.0, lambda u: "sail" if int(u * STRIPES) % 2 == 0 else "sailred")], nu=STRIPES,
       edges=[i / STRIPES for i in range(1, STRIPES)], rows=7, hem="gold", droop=.012)
K.spar(ship, at(-W - .02, LOW - .024, .060), at(W + .02, LOW - .024, .060), .0085, cell="wood", tips=None, wraps=4)
ship.part("hull")
K.spar(ship, (0, .330, .335), (0, .455, .535), .012, cell="wood", tips="blade", wraps=2)
for side in (1, -1):
    for dz in (-.13, -.09):
        ship.rope(V(side * .008, .80, MZ), hull.point(dz, 1.0, side, -.008), .0026)
    for i in range(1, 8):
        t = i / 8
        a, b = (V(side * .008, .80, MZ) * t + hull.point(dz, 1.0, side, -.008) * (1 - t) for dz in (-.13, -.09))
        ship.rope(a, b, .0018)
    ship.rope(at(side * W, YARD, .032), V(side * .008, .89, MZ), .0022)
    ship.rope(at(side * W, YARD, .032), hull.point(-.16, 1.0, side, -.01), .0022)
    ship.rope(at(side * W * .93, LOW, .060), hull.point(.20, 1.0, side, -.01), .0022)
ship.rope(V(0, .90, MZ), V(0, .455, .535), .0028)
ship.rope(V(0, .90, MZ), V(0, ridge + .02, H1 + .03), .0028)
ship.rope(V(0, .455, .535), V(0, .20, .39), .0022)

ship.part("hull")  # where the archers stand, for the game's arrows
ship.muzzles(lambda side: [hull.point(z, 1.0, side, -.02) + V(0, 0.035, 0) for z in np.linspace(-0.24, 0.24, 6)])

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("cog"))
