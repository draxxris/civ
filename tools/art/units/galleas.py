"""The great galleass: three masts of red-striped square sails, a white gilded hull with a blue gun deck, stern lanterns."""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shipkit import Hull, Ship, V, output, unit  # noqa: E402

ship = Ship()
hull = Hull(
    stern=-0.45, bow=0.43,
    half=[(-0.45, .118), (-0.30, .148), (-0.05, .156), (0.18, .144), (0.32, .100), (0.43, .016)],
    keel=[(-0.45, .070), (-0.34, .012), (-0.20, .000), (0.18, .000), (0.32, .022), (0.43, .120)],
    sheer=[(-0.45, .390), (-0.33, .308), (-0.18, .262), (-0.02, .240), (0.20, .250), (0.43, .320)],
    section=[(0, .06), (.10, .54), (.28, .84), (.50, .99), (.68, 1.0), (1.0, .95)])

# ---- hull: white, with the owner's blue along the gun deck
ship.part("hull")
hull.band(ship, "paint", 0.0, 0.58, steps=5, n=22)
hull.band(ship, "blue", 0.58, 0.89, z0=-0.27, z1=0.31, shade=1.0, n=20)
hull.band(ship, "paint", 0.58, 0.89, z1=-0.27, n=8)
hull.band(ship, "paint", 0.58, 0.89, z0=0.31, n=8)
hull.band(ship, "paint", 0.89, 1.0, n=22, steps=1)
hull.band(ship, "red", 0.34, 0.55, z1=-0.28, n=8, out=.0025, shade=1.0)
hull.band(ship, "red", 0.66, 0.82, z0=0.34, z1=0.42, n=6, out=.0025, shade=1.0)
hull.close_end(ship, "paint", hull.stern, [0, .10, .28, .50, .68, .89, 1.0], -1)
hull.strip(ship, "gold", 0.58, .0058)
hull.strip(ship, "gold", 0.89, .0058)
hull.strip(ship, "gold", 1.0, .0085, lift=.004)
hull.strip(ship, "gold", 0.31, .0050)
for t in (.34, .55):
    hull.strip(ship, "gold", t, .0040, z1=-0.28, n=8, out=.004)
hull.deck(ship, "deck", 0.10, n=22)
for side in (1, -1):
    zs = hull.stations(22)
    pts = [[V(side * max(hull.point(z, t, 1)[0] - .008, 0), hull.point(z, t, 1)[1], z) for z in zs] for t in (.90, 1.0)]
    ship.grid("wood", pts, [[(i / 21, t) for i in range(22)] for t in (0, .4)], flip=side < 0)


def deck_y(z):
    return hull.point(z, .90, 1)[1]


def on_side(z, t, side, out=0.0):
    return hull.point(z, t, side, out)


# rail posts and a second rail over the waist
hull.strip(ship, "gold", 1.0, .0042, z0=-.20, z1=.34, n=16, lift=.030, out=-.004)
for side in (1, -1):
    for z in np.linspace(-.20, .34, 15):
        ship.box("gold", on_side(z, 1.0, side, -.004) + V(0, .018, 0), (.007, .030, .007))

# two tiers of guns
for side in (1, -1):
    for z in np.linspace(-.20, .25, 8):
        p = on_side(z, .735, side)
        ship.box("cream", p + V(side * .001, 0, 0), (.008, .034, .032))
        ship.box("dark", p + V(side * .0048, 0, 0), (.004, .023, .022))
        ship.cannon(p, (side, 0, 0), length=.048, radius=.0105, sides=5)
    for z in np.linspace(-.225, .225, 7):
        p = on_side(z, .45, side)
        ship.box("iron", p + V(side * .001, 0, 0), (.008, .030, .030))
        ship.cannon(p, (side, -.05, 0), length=.042, radius=.010, sides=5)
# bow chasers
for x, z, d in [(-.068, .345, (-.8, 0, .6)), (.068, .345, (.8, 0, .6)), (-.03, .40, (-.5, 0, .9))]:
    ship.cannon((x, hull.sheer(z) - .004, z), d, length=.065, radius=.011)


def scroll(centre, side, r, turn=1):
    """A gilded curl lying on the ship's side."""
    pts = []
    for i in range(10):
        a = i / 9 * math.tau * 1.35
        k = r * (1 - i / 12.5)
        pts.append(np.asarray(centre) + V(0, math.sin(a) * k, turn * math.cos(a) * k))
    ship.tube("gold", pts, .0045, 4, (True, True))


for side in (1, -1):
    scroll(on_side(-.385, .73, side, .004), side, .030)
    scroll(on_side(-.30, .93, side, .004), side, .016, -1)
    scroll(on_side(-.41, .20, side, .004), side, .020)
    scroll(on_side(.345, .48, side, .004), side, .018, -1)
    # a sweeping moulding from the stern down into the waist
    ship.tube("gold", [on_side(z, t, side, .004) for z, t in
                       [(-.45, .93), (-.40, .86), (-.35, .80), (-.30, .66), (-.24, .60)]], .0055, 4)
    for z, t in [(-.41, .62), (-.33, .72), (.36, .40), (-.18, .22), (.0, .20), (.18, .22)]:
        ship.box("gold" if t > .3 else "iron", on_side(z, t, side, .002), (.006, .012, .012))
    for z in (-.40, -.35):
        ship.box("dark", on_side(z, .86, side, .001), (.006, .022, .020))

# stern post with its gilded curl and the rudder
post = [V(0, hull.keel(-.34), -.36), V(0, .055, -.43), V(0, .13, -.47), V(0, .23, -.462), V(0, .36, -.462)]
ship.tube("paint", post, [.012, .016, .019, .017, .014], 6, (True, True))
ship.tube("gold", [p + V(0, 0, -.017) for p in post[1:]], .0055, 4, (True, True))
ship.box("red", (0, .095, -.452), (.012, .085, .040))
ship.cone("gold", V(0, .065, -.485), V(0, .015, -.47), .018, 4)
ship.box("gold", (0, .388, -.453), (.245, .014, .022))
ship.box("gold", (0, .300, -.456), (.236, .010, .010))
ship.box("red", (0, .345, -.454), (.110, .040, .006))
for x in (-.085, .085):
    ship.box("glow", (x, .345, -.456), (.022, .030, .004))

# stem: gilded cutwater rising into the beak
stem = [V(0, hull.keel(.32), .33), V(0, .065, .40), V(0, .16, .445), V(0, .26, .452), V(0, .335, .455)]
ship.tube("paint", stem, .014, 6, (True, True))
ship.tube("gold", [p + V(0, 0, .014) for p in stem], .006, 4, (True, True))

# beak: a long iron-grey spar with gilded collars and spikes
beak = [V(0, .292, .40), V(0, .335, .49), V(0, .390, .60), V(0, .428, .69)]
ship.tube("paint", [beak[0], beak[1]], [.036, .028], 6, (True, True))
ship.tube("paint", [beak[1], beak[2]], [.024, .014], 6)
ship.cone("paint", beak[2], beak[3], .014)
for i, r in ((1, .036), (2, .022)):
    d = unit(beak[i] - beak[i - 1])
    ship.tube("gold", [beak[i] - d * .012, beak[i] + d * .012], r, 8, (True, True))
for i, h in ((1, .085), (2, .065), (0, .075)):
    ship.cone("iron", beak[i] + V(0, .02, 0), beak[i] + V(0, h, .012), .009, 5)
for side in (1, -1):
    ship.cone("iron", beak[1] + V(side * .02, 0, 0), beak[1] + V(side * .065, -.004, .014), .008, 5)


def lantern(x, y, z, s=1.0):
    ship.tube("iron", [V(x, y, z), V(x, y + .012 * s, z)], .016 * s, 6, (False, True))
    ship.tube("iron", [V(x, y + .012 * s, z), V(x, y + .032 * s, z)], .005 * s, 5)
    ship.tube("gold", [V(x, y + .032 * s, z), V(x, y + .040 * s, z)], [.012 * s, .019 * s], 6, (True, True))
    ship.tube("glow", [V(x, y + .040 * s, z), V(x, y + .085 * s, z)], [.018 * s, .028 * s], 6)
    for k in range(6):
        a = math.tau * k / 6
        c = V(math.cos(a), 0, -math.sin(a))
        ship.tube("iron", [V(x, y + .040 * s, z) + c * .019 * s, V(x, y + .085 * s, z) + c * .029 * s], .0028 * s, 3)
    ship.tube("gold", [V(x, y + .085 * s, z), V(x, y + .092 * s, z), V(x, y + .115 * s, z)],
              [.035 * s, .030 * s, .008 * s], 6, (True, True))
    ship.tube("gold", [V(x, y + .115 * s, z), V(x, y + .127 * s, z)], [.010 * s, .006 * s], 6, (False, True))
    ship.cone("gold", V(x, y + .127 * s, z), V(x, y + .150 * s, z), .004 * s, 4)


for at in ((0, .394, -.458), (.096, .394, -.452), (-.096, .394, -.452)):
    ship.lantern_flame(at)
lantern(0, .394, -.458, 1.08)
lantern(.096, .394, -.452, .96)
lantern(-.096, .394, -.452, .96)

# deck clutter
for x, z, w, h, l, cell in [(0, -.34, .07, .030, .05, "wood"), (-.07, -.30, .04, .035, .04, "red"),
                            (.06, -.16, .05, .030, .05, "wood"), (-.05, -.13, .04, .040, .04, "cream"),
                            (0, .08, .085, .022, .07, "gold"), (.07, .09, .035, .040, .035, "wood"),
                            (-.07, .14, .04, .030, .05, "red"), (0, .31, .05, .024, .04, "wood")]:
    y = deck_y(z)
    ship.box(cell, (x, y + h / 2, z), (w, h, l))
    ship.box("dark", (x, y + h + .001, z), (w - .016, .003, l - .016))
for x, z in [(.08, -.29), (-.09, -.05), (.085, .02), (-.06, .27), (.065, .26), (.095, -.09)]:
    ship.tube("wood", [V(x, deck_y(z), z), V(x, deck_y(z) + .036, z)], .017, 7, (False, True))
    ship.tube("iron", [V(x, deck_y(z) + .012, z), V(x, deck_y(z) + .019, z)], .0178, 7)
for x, z, d in [(.09, .20, (1, 0, .1)), (-.09, -.22, (-1, 0, 0))]:
    ship.box("wood", (x, deck_y(z) + .010, z), (.040, .018, .030))
    ship.cannon((x - d[0] * .02, deck_y(z) + .026, z), d, length=.05, radius=.011, sides=6)

# masts, square sails, rigging.  (z, top, nest, [(yard height, foot height, width)])
MASTS = [(-0.245, 0.800, 0.705, [(.655, .375, .270)]),
         (-0.020, 1.010, 0.685, [(.640, .325, .340), (.875, .715, .245)]),
         (0.195, 0.920, 0.625, [(.585, .325, .300), (.800, .655, .215)])]
number = 0
BRACE = math.radians(24)
ACROSS = V(math.cos(BRACE), 0, -math.sin(BRACE))
AHEAD = V(math.sin(BRACE), 0, math.cos(BRACE))
for z, top, nest, sails in MASTS:
    foot = deck_y(z)
    ship.part("hull")
    ship.mast(0, z, foot, top, .0158, nest)
    ship.box("red", (0, foot + .025, z), (.042, .050, .042))
    ship.box("gold", (0, foot + .053, z), (.050, .010, .050))
    if len(sails) > 1:
        y = sails[1][0] + .012
        ship.tube("gold", [V(0, y, z), V(0, y + .022, z)], .020, 8, (True, True))
    for side in (1, -1):
        rail = lambda dz: on_side(z + dz, 1.0, side, -.006)
        ship.ratlines(V(side * .012, nest - .01, z - .004), rail(-.070), rail(-.012), rungs=5)
    for yard, low, width in sails:
        number += 1
        w = width * 1.10 / 2
        mid = V(0, 0, z + .022)
        ship.part(f"sail_{number}", pivot=(0, yard, z + .022))

        def at(x, y, ahead=0.0):
            """x along the braced yard (+ to port), ahead of it."""
            return mid + ACROSS * x + AHEAD * ahead + V(0, y, 0)

        ship.tube("mast", [at(w + .022, yard), at(0, yard, .003), at(-w - .022, yard)], [.0048, .0085, .0048], 6, (True, True))
        for x in (w + .022, -w - .022):
            ship.box("gold", at(x, yard), (.012, .013, .013))
        ship.sail([at(w, yard - .006, .006), at(-w, yard - .006, .006), at(-w * 1.06, low, .012), at(w * 1.06, low, .012)],
                  AHEAD * .058, stripes=(.36, .64, "sailred"), nu=6)
        ship.part("hull")
        for side in (1, -1):
            ship.rope(at(side * w * 1.06, low, .012), on_side(z - .05, 1.0, side, -.006), .0017)

ship.part("hull")
ship.rope(V(0, .80, -.245), V(0, .96, -.02))
ship.rope(V(0, 1.00, -.02), V(0, .91, .195))
ship.rope(V(0, .91, .195), V(0, .43, .68))
ship.rope(V(0, .63, .195), V(0, .39, .59))
ship.rope(V(0, .76, -.245), V(0, .50, -.455))

# oars
for side, name in ((1, "oar_left"), (-1, "oar_right")):
    zs_ = np.linspace(-0.27, 0.25, 11)
    for i, z in enumerate(zs_):  # one node each, pivoting at its own oarlock, so the game can row them
        root = on_side(z, 0.24, side, -.006)
        ship.part(f"{name}_{i + 1}", pivot=root)
        tip = root + V(side * .165, -(root[1] - .014), -.014)
        mid = root + (tip - root) * .70
        ship.tube("blade", [root, mid], .0048, 4)
        d = unit(tip - root)
        flat = unit(np.cross(d, V(0, 0, 1)))
        wide = unit(np.cross(d, flat))
        ship.box("blade", (mid + tip) / 2, (np.linalg.norm(tip - mid), .005, .019), axes=[d, flat, wide])
    ship.part("hull")
    for z in zs_:
        ship.box("dark", on_side(z, 0.24, side), (.006, .020, .017))

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [on_side(z, .735, side) + V(side * .048, 0, 0) for z in np.linspace(-.20, .25, 8)]
             + [on_side(z, .45, side) + V(side * .042, -.002, 0) for z in np.linspace(-.225, .225, 7)])

ship.write(output("galleas"))
