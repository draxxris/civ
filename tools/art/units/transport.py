"""The transport: a long slab-sided carrier with square bow doors, owner-colour bows and bridge band, a barrel-roofed hold
along the deck and the bridge, mast and funnel aft."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403
from ship_plates import plate_ship  # noqa: E402

repaint("paint", (198, 200, 200), "metal")    # hull plate
repaint("cream", (230, 226, 210), "metal")    # houses and hold roof
repaint("red", (214, 90, 30), "metal")        # boot topping
repaint("blade", (230, 112, 32))              # crates
repaint("iron", (90, 96, 108))
repaint("dark", (40, 42, 50))
repaint("gold", (232, 176, 40))

ship = Ship()
plate_ship(ship, "transport", (0.402, 0.658, 1.101)).flatten("iron")
BOW = 0.53
hull = Hull(
    stern=-0.55, bow=BOW,
    half=[(-0.55, .070), (-0.50, .135), (-0.38, .178), (-0.15, .190), (0.20, .190), (0.40, .170), (BOW, .128)],
    keel=[(-0.55, .085), (-0.44, .010), (-0.30, .000), (0.34, .000), (0.45, .012), (BOW, .048)],
    sheer=[(-0.55, .275), (-0.30, .255), (0.20, .255), (BOW, .268)],
    section=[(0, .55), (.14, .86), (.34, .98), (.55, 1.0), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "red", 0, .16, steps=2)


def edge(t):
    """Where the blue bows begin: further aft the lower it is."""
    return 0.34 - 0.20 * (1 - (t - .16) / .84)


ts = np.linspace(.16, 1.0, 7)
for side in (1, -1):
    for cell, lo, hi, n in (("paint", lambda t: hull.stern, edge, 24), ("blue", edge, lambda t: BOW, 9)):
        def at(u, t):
            return hull.point(lo(t) + (hi(t) - lo(t)) * u, t, side)

        count = max(round(np.linalg.norm(at(1, .6) - at(0, .6)) / (ship.plating.look.panel * 1.15)), 1)
        rows = np.linspace(.16, 1.0, 3)
        for i in range(count):
            for low, high in zip(rows[:-1], rows[1:]):
                ship.plating.patch(cell, at, (i / count, (i + 1) / count), (low, high), V(side, 0, 0),
                                   shade=1.0 if cell == "blue" else lambda u, t: .66 + .34 * min(t / .55, 1))
    ship.tube("gold", [hull.point(edge(t), t, side, .002) for t in ts], .0055, 4)
transom(ship, hull, [(0, .16, "red"), (.16, 1.0, "paint")])
hull.close_end(ship, "red", BOW, [0, .14, .16], 1)
hull.close_end(ship, "blue", BOW, [.16, .34, .55, 1.0], 1)
hull.strip(ship, "gold", .16, .0055, n=28)
hull.strip(ship, "red", .09, .0050, n=20)
hull.strip(ship, "paint", .58, .0040, z0=-.52, z1=.20, n=14)
hull.strip(ship, "gold", 1.0, .0068, z1=.30, n=20, lift=.002)
hull.strip(ship, "blue", 1.0, .0068, z0=.30, n=10, lift=.004)
hull.deck(ship, "deck", .03, inset=.004)


def dy(z):
    return hull.point(z, .97, 1)[1]


# the bow doors, shut
w, top, foot = hull.half(BOW), hull.sheer(BOW), hull.point(BOW, .16, 1)[1]
for x in (-w * .47, w * .47):
    ship.box("gold", (x, (top + foot) / 2, BOW + .004), (w * .90, top - foot - .004, .008))
    ship.box("blue", (x, (top + foot) / 2, BOW + .010), (w * .76, top - foot - .030, .006))
    for dx in (-w * .17, w * .17):
        ship.box("dark", (x + dx, top - .045, BOW + .014), (.022, .034, .003))
    ship.box("gold", (x, foot + .070, BOW + .015), (w * .76, .007, .004))
ship.box("gold", (0, (top + foot) / 2, BOW + .013), (.012, top - foot, .008))
for side in (1, -1):
    ship.tube("gold", [V(side * w, foot, BOW), V(side * w, top, BOW)], .0075, 4, (True, True))
ship.tube("gold", [V(-w, top, BOW), V(w, top, BOW)], .0065, 4, (True, True))

# scuttles and louvres
for side in (1, -1):
    def plate(z, t, h, l, cell="dark", frame="cream"):
        x = hull.point(z, t, 1)[0]
        nose = unit(V(side * (hull.point(z + .02, t, 1)[0] - hull.point(z - .02, t, 1)[0]), 0, .04))
        out = unit(np.cross(V(0, 1, 0), nose)) * -side
        out = out if out[0] * side > 0 else -out
        axes = [out, V(0, 1, 0), unit(np.cross(out, V(0, 1, 0)))]
        p = V(side * x, hull.point(z, t, 1)[1], z)
        ship.box(frame, p + out * .001, (.006, h + .008, l + .008), axes=axes)
        ship.box(cell, p + out * .005, (.003, h, l), axes=axes)

    for z, t in [(.45, .74), (.40, .74), (.35, .74), (.31, .52), (.25, .52), (.06, .74), (-.07, .74), (-.19, .74),
                 (-.29, .74), (-.33, .74), (-.37, .74)]:
        plate(z, t, .016, .014, frame="cream" if z < .2 else "paint")
    for z, t in [(-.12, .80), (-.445, .80)]:
        plate(z, t, .030, .058, frame="paint")
        for k in (-2, -1, 0, 1, 2):
            plate(z + k * .011, t, .028, .002, cell="paint", frame="paint")
    # deck rails: a low yellow coaming forward, open rails aft
    zs = np.linspace(-.48, .30, 27)
    for lift, r in ((.036, .0038), (.020, .0025)):
        ship.tube("gold", [hull.point(z, 1.0, side, -.008) + V(0, lift, 0) for z in zs], r, 4)
    for z in zs[::2]:
        ship.box("gold", hull.point(z, 1.0, side, -.008) + V(0, .018, 0), (.006, .036, .006), skip={(1, 1), (1, -1)})

# the barrel roof over the hold
HZ0, HZ1, R = -.135, .375, .100
y0 = dy(.1) + .012
angles = np.linspace(0, math.pi, 13)
arch = lambda z, r: [V(r * math.cos(a), y0 + r * .92 * math.sin(a), z) for a in angles]
zs = np.linspace(HZ0, HZ1, 8)
plates = np.linspace(HZ0, HZ1, 5)
for a, b in zip(plates[:-1], plates[1:]):
    for i in range(4):
        turn = math.pi * (i + .5) / 4
        ship.plating.patch("cream", lambda z, a: V(R * math.cos(a), y0 + R * .92 * math.sin(a), z), (a, b),
                           (math.pi * i / 4, math.pi * (i + 1) / 4), V(math.cos(turn), math.sin(turn), 0),
                           shade=lambda z, a: .80 + .20 * math.sin(a), nu=3, nv=4)
for k, z in enumerate(zs):
    end = k in (0, len(zs) - 1)
    ship.tube("gold" if end or k % 2 else "paint", arch(z, R + .003), .0085 if end else .0052, 4, (True, True))
for z, face in ((HZ0, -1), (HZ1, 1)):
    ring = arch(z, R)
    ship.plating.face("cream", ring, V(0, 0, face), .9)
    ship.tube("gold", [ring[0], ring[-1]], .0075, 4, (True, True))
    ship.box("iron", (0, y0 + .030, z + face * .004), (.040, .050, .006))
for side in (1, -1):
    ship.box("gold", (side * (R + .012), y0 + .002, (HZ0 + HZ1) / 2), (.022, .026, HZ1 - HZ0 + .02))
    ship.tube("paint", [arch(z, R)[3 if side > 0 else 9] for z in (HZ0, HZ1)], .0035, 4)
    for z in zs[1:-1:2]:
        ship.box("gold", (side * (R + .014), y0 + .022, z), (.018, .020, .022))

# bridge aft: two white storeys, the glazed wing with its blue band, and the open top
base = dy(-.27)
block(ship, "cream", -.345, -.190, .112, .112, base, base + .100, top="deck")
block(ship, "cream", -.350, -.182, .135, .135, base + .100, base + .116, top="deck")
for x in np.linspace(-.084, .084, 5):
    for h in (.035, .072):
        ship.box("dark", (x, base + h, -.188), (.018, .022, .004))
for side in (1, -1):
    for z in (-.32, -.27, -.22):
        ship.box("dark", (side * .113, base + .055, z), (.004, .026, .020))
y = base + .116
block(ship, "cream", -.318, -.200, .100, .100, y, y + .030)
block(ship, "dark", -.320, -.196, .103, .103, y + .030, y + .058)
block(ship, "blue", -.325, -.188, .110, .110, y + .058, y + .078, top="deck")
for x in np.linspace(-.103, .103, 8):
    ship.box("cream", (x, y + .044, -.195), (.006, .028, .004))
for side in (1, -1):
    for z in np.linspace(-.318, -.200, 6):
        ship.box("cream", (side * .104, y + .044, z), (.004, .028, .006))
box_rail(ship, -.318, -.194, .104, .104, y + .078, lift=.030, posts=5, ends=(True, True))
box_rail(ship, -.345, -.186, .130, .130, y, lift=.028, posts=5, ends=(True, False))
for side in (1, -1):
    box_rail(ship, -.345, -.200, .130 * side, .130 * side, base + .116, lift=.028, posts=3, ends=(False, False))

# mast with a turning radar
roof = y + .078
ship.tube("cream", [V(0, roof, -.235), V(0, roof + .200, -.235)], [.012, .005], 7, (False, True))
ship.box("cream", (0, roof + .125, -.235), (.090, .006, .008))
ship.tube("cream", [V(0, roof + .06, -.215), V(0, roof + .085, -.215), V(0, roof + .098, -.215)], [.020, .020, .006], 8,
          (True, True))
ship.box("cream", (0, roof + .052, -.224), (.016, .010, .034))
for x in (-.045, .045, -.085):
    ship.tube("iron", [V(x, roof, -.29), V(x, roof + .085, -.29)], .0022, 4)
ship.part("radar_1", pivot=(0, roof + .202, -.235))
ship.box("cream", (0, roof + .212, -.235), (.066, .012, .012))
ship.tube("iron", [V(0, roof + .198, -.235), V(0, roof + .208, -.235)], .006, 6)
ship.part("hull")

# funnel
fz = -.385
ship.box("cream", (0, base + .045, fz), (.096, .090, .080), skip={(1, -1)})
for cell, h0, h1, r in (("dark", .090, .175, .036), ("blade", .175, .197, .0375), ("dark", .197, .250, .036),
                        ("iron", .250, .262, .039)):
    ship.tube(cell, [V(0, base + h0, fz), V(0, base + h1, fz)], r, 14, (False, cell == "iron"))
ship.tube("dark", [V(0, base + .262, fz), V(0, base + .2635, fz)], .028, 14, (False, True))
ship.funnel_mouth((0, base + .264, fz))

# crates, winches, vents and bitts
for x, z, sx, sz in [(.030, .430, .075, .042), (.135, -.165, .048, .036), (.085, -.435, .055, .040),
                     (.050, -.475, .045, .034), (-.090, -.430, .040, .040)]:
    ship.box("blade", (x, dy(z) + .018, z), (sx, .036, sz), skip={(1, -1)})
    for dx in (-sx * .3, sx * .3):
        ship.box("gold", (x + dx, dy(z) + .019, z), (.006, .038, sz + .004), skip={(1, -1)})
for side in (1, -1):
    x = side * .070
    ship.tube("iron", [V(x - .022, dy(-.50) + .020, -.505), V(x + .022, dy(-.50) + .020, -.505)], .016, 8, (True, True))
    for z in (-.40, .46, .40):
        xx = side * (hull.half(z) - .032)
        ship.tube("iron", [V(xx, dy(z), z), V(xx, dy(z) + .024, z)], .007, 6, (False, True))

for side, name in ((1, "propeller_1"), (-1, "propeller_2")):
    at = V(side * .060, .040, -.515)
    ship.part(name, pivot=at)
    ship.tube("gold", [at + V(0, 0, .02), at + V(0, 0, -.016)], [.012, .006], 7, (True, True))
    for k in range(3):
        a = math.tau * k / 3
        d, e = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        ship.box("gold", at + V(0, 0, -.008) + d * .022, (.034, .018, .005), axes=[d, e, V(0, 0, 1)])
    ship.part("hull")
    ship.tube("iron", [at + V(0, 0, .015), at + V(0, .02, .08)], .006, 5)

ship.part("hull")
ship.searchlight((.075, dy(-.27) + .116, -.20), (1, 0, .2), cell="steel")
ship.write(output("transport"))
