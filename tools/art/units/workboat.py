"""The workboat: a square-ended open boat of honey timber with decked ends, a blue patch on the bows, one small sail,
a coil of line, a basket of catch and a sweep over the stern."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

ship = Ship()
# hard-chined: a narrow flat bottom, a flared plank and straight topsides
hull = Hull(
    stern=-0.42, bow=0.42,
    half=[(-0.42, .134), (-0.24, .172), (0.00, .186), (0.22, .162), (0.42, .098)],
    keel=[(-0.42, .048), (-0.28, .006), (-0.10, .000), (0.14, .000), (0.30, .012), (0.42, .066)],
    sheer=[(-0.42, .178), (-0.20, .140), (0.02, .130), (0.22, .140), (0.42, .172)],
    section=[(0, .70), (.34, .91), (1.0, 1.0)])

ship.part("hull")
K.strakes(ship, hull, [(0, .34, "blade"), (.34, .56, "wood"), (.56, .78, "blade"), (.78, 1.0, "blade")], n=22, lap=.005)
for z, facing in ((hull.stern, -1), (hull.bow, 1)):
    hull.close_end(ship, "blade", z, [0, .34, .67, 1.0], facing)
    w, y = hull.half(z), K.deck_height(hull, z, 1.0)
    ship.tube("wood", [V(-w - .008, y, z), V(w + .008, y, z)], .016, 4, (True, True), turn=math.pi / 4)
    for t in (.34, .67):
        ship.tube("mast", [V(-hull.point(z, t, 1)[0], K.deck_height(hull, z, t), z + facing * .003),
                           V(hull.point(z, t, 1)[0], K.deck_height(hull, z, t), z + facing * .003)], .0045, 4)
    for side in (1, -1):
        ship.tube("wood", [hull.point(z, t, side, .004) for t in (0, .34, 1.0)], .012, 4, (True, True))
# the blue patch: both bows, forward of amidships
zs = np.linspace(.02, .398, 14)
for side in (1, -1):
    pts = [[hull.point(z, t, side, .0075) for z in zs] for t in (.05, .34, .56, .78, 1.02)]
    ship.grid("blue", pts, [[((z - .02) / .38, t) for z in zs] for t in (0, .25, .5, .75, 1)], flip=side > 0, smooth=False)
    for t in (.34, .56, .78):
        ship.tube("dark", [hull.point(z, t, side, .0078) for z in zs], .0018, 3)

K.inside(ship, hull, "wood", 0.20, thick=.017, n=22, steps=3)
K.cap_rail(ship, hull, "blade", thick=.022, n=22, lift=.004)
hull.strip(ship, "blade", 1.0, .0100, z1=.03, n=18, out=.002, lift=.002)
hull.strip(ship, "wood", .78, .0050, z1=.06, n=16, out=.006)


def height(z, t):
    return K.deck_height(hull, z, t)


def planking(z0, z1, t, cell, inset=.015, n=8):
    zs = np.linspace(z0, z1, n)
    pts = [[V(x * (K.half_at(hull, z, t) - inset), height(z, t), z) for z in zs] for x in np.linspace(1, -1, 5)]
    ship.grid(cell, pts, [[(i / 4, j / (n - 1) * .6) for j in range(n)] for i in range(5)], flip=True)


# floor, the foredeck and the stern bench
planking(-.405, .405, .24, "cream", .024, 14)
planking(.095, .405, .74, "cream", .015)
ship.box("wood", (0, height(.095, .50), .095), (K.half_at(hull, .095, .74) * 2 - .040, height(.095, .74) - height(.095, .24), .012))
planking(-.405, -.305, .72, "cream", .015, 4)
for z in (-.215, -.04):
    w = K.half_at(hull, z, .80) * 2 - .026
    ship.box("blade", (0, height(z, .72), z), (w, .018, .060))
    ship.box("cream", (0, height(z, .72) + .0105, z), (w - .03, .004, .044))
for z in (-.30, -.13, .03):  # frames
    for side in (1, -1):
        ship.tube("wood", [V(side * (K.half_at(hull, z, t) - .022), height(z, t), z) for t in (.24, .60, .94)], .0085, 4, (True, True))

# coil on the foredeck, a block and tackle at the stem
top = height(.25, .74)
for i in range(1):
    pts = []
    for k in range(3 * 22 + 1):
        a = math.tau * k / 22
        r = .078 * (1 - .55 * k / 66)
        pts.append(V(-.030 + math.cos(a) * r, top + .009 + .004 * k / 66, .235 + math.sin(a) * r))
    ship.tube("deck", pts, .0065, 6, (True, True))
ship.tube("rope", [V(.035, top + .010, .255), V(.052, top + .010, .310), V(.048, top + .008, .355)], .0085, 4, (True, True))
ship.tube("wood", [V(.085, top + .018, .315), V(.077, top + .040, .340), V(.069, top + .058, .362)], [.014, .030, .012], 7, (True, True))
ship.tube("iron", [V(.079, top + .036, .334), V(.075, top + .048, .346)], .032, 7, (True, True))
ship.tube("iron", [V(0, .165, .40), V(0, .185, .485)], .009, 6, (True, True))

# the basket of catch in the stern
bx, bz = .020, -.315
by = height(bz, .72) + .002
ship.tube("blade", [V(bx, by, bz), V(bx, by + .035, bz), V(bx, by + .066, bz)], [.040, .054, .050], 10, (True, False))
for dy_ in (.022, .046, .064):
    ship.tube("mast", [V(bx, by + dy_, bz), V(bx, by + dy_ + .007, bz)], .056, 10)
ship.tube("dark", [V(bx, by + .050, bz), V(bx, by + .054, bz)], .048, 10, (False, True))
for k in range(7):
    a = k * 2.4
    x, z = bx + math.cos(a) * .026 * (k > 0), bz + math.sin(a) * .026 * (k > 0)
    ship.tube("iron", [V(x - .018, by + .060, z), V(x, by + .066 + .002 * k, z + .004), V(x + .018, by + .060, z)],
              [.003, .011, .002], 5)
ship.tube("blade", [V(bx + math.cos(a) * .050, by + .064 + math.sin(a) * .055, bz) for a in np.linspace(0, math.pi, 9)],
          .0065, 5)

# the sweep resting over the starboard quarter
K.oar(ship, (.055, .185, -.085), (-.175, .285, -.455), width=.022, shaft="blade", blade="iron", radius=.0085, grip="iron")
ship.box("wood", (-K.half_at(hull, -.30, 1.0) + .012, height(-.30, 1.0) + .018, -.30), (.022, .030, .032))

# mast, step, yard and sail
MZ = .02
foot = height(MZ, .24)
ship.box("wood", (0, foot + .045, MZ), (.082, .090, .082))
ship.box("blade", (0, foot + .097, MZ), (.060, .016, .060))
K.pole(ship, 0, MZ, foot, .620, .0150, cell="blade", bands=(), tip=None)
YARD, LOW, W = .580, .265, .178
BRACE = math.radians(33)
ACROSS, FORE = V(math.cos(BRACE), 0, -math.sin(BRACE)), V(math.sin(BRACE), 0, math.cos(BRACE))


def at(x, y, ahead=0.0):
    return V(0, y, MZ) + ACROSS * x + FORE * ahead


def patch(u):  # u = 0 the port leech
    return float(np.interp(u, [0, .2, .45, .7, .76, .80, 1.0], [.46, .40, .48, .44, .62, 1.0, 1.0]))


ship.part("sail_1", pivot=(0, YARD, MZ))
K.spar(ship, at(-W - .032, YARD, .022), at(W + .032, YARD, .022), .0092, cell="wood", tips=None, wraps=6)
K.sail(ship, [at(W, YARD - .008, .024), at(-W, YARD - .008, .024), at(-W * .94, LOW, .03), at(W * .94, LOW, .03)],
       FORE * .060, bands=[(patch, "sail"), (lambda u: 1.0, "bluecloth")], nu=15, edges=[.7, .76, .8], rows=4, hem="rope")
K.spar(ship, at(-W - .012, LOW - .005, .034), at(W + .012, LOW - .005, .034), .0070, cell="wood", tips=None, wraps=2)
ship.part("hull")
ship.rope(V(0, .585, MZ), V(.060, top + .045, .350), .0045)
for side in (1, -1):
    ship.rope(V(0, .585, MZ), hull.point(-.10, 1.0, side, -.014), .0022)
ship.tube("rope", [V(0, .575, MZ + .002), V(0, .605, MZ + .002)], .019, 8, (True, True))
# cleats on the rail
for side in (1, -1):
    for z in (-.27, .02, .30):
        ship.box("wood", hull.point(z, 1.0, side, -.008) + V(0, .016, 0), (.016, .018, .040))

# treenails along the planks, lashings on the mast, staves round the basket and seams on the decks
for side in (1, -1):
    for t in (.45, .67, .89):
        for z in np.linspace(-.39, .05 if t < .9 else .39, 12):
            ship.box("dark" if t < .9 else "iron", hull.point(z, t, side, .006), (.006, .009, .009))
for y in (foot + .115, foot + .135, .555):
    ship.tube("rope", [V(0, y, MZ), V(0, y + .012, MZ)], .020, 8, (True, True))
for k in range(16):
    a = math.tau * k / 16
    c = V(math.cos(a), 0, math.sin(a))
    ship.tube("wood", [V(bx, by, bz) + c * .042, V(bx, by + .035, bz) + c * .056, V(bx, by + .068, bz) + c * .052], .0032, 4)
for x in (-.075, -.038, 0, .038, .075):
    ship.box("wood", (x, height(-.355, .72) + .002, -.355), (.0025, .003, .095))
    ship.box("wood", (x, height(.19, .74) + .002, .125), (.0025, .003, .055))
for x in (-.09, -.045, 0, .045, .09):
    ship.box("wood", (x, height(-.10, .24) + .002, -.12), (.003, .003, .33))
# a second small coil and a float line by the sweep
K.coil(ship, -.070, height(-.13, .24), -.13, .034, 2, .0058)

ship.part("hull")
ship.stern_lantern(hull.stern)
ship.write(output("workboat"))
