"""ICBM: a standing white missile with a blunt ogive warhead, a slimmer upper stage, a broad blue band, yellow rings,
four swept fins it stands on and a cluster of nozzles. +y is up, the marked face is +z."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_missiles import *  # noqa: E402,F403
from kit_air import patch, oriented, rod  # noqa: E402
from kit_flight import block, knob  # noqa: E402
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

ship = Ship()
plate_up(ship, matched("icbm", (0.53, 1.71, 0.53)))  # the built model's extents
ship.part("airframe")
UP = (0, 1, 0)
R = .170
H = 1.70
S = 28


def y(f):
    return f * H


def at(angle, h, r):
    """A point round the missile, angle 0 facing +z."""
    return V(math.sin(angle) * r, h, math.cos(angle) * r)


def out(angle):
    return V(math.sin(angle), 0, math.cos(angle))


def skin_patch(cell, a0, a1, y0, y1, r, nu=3, w=.003):
    patch(ship, cell, lambda a, h: at(a, h, r), a0, a1, y0, y1, nu=nu, nv=2, hint=lambda p: V(p[0], 0, p[2]), w=w)


# warhead
curved(ship, [(y(.962), R * .25), (y(.985), R * .13), (y(1.0), .001)], "white", 1, S, UP)
collar(ship, y(.955), y(.016), R * .29, .006, "yellow", S, UP)
curved(ship, [(y(.800), R * .85), (y(.845), R * .82), (y(.890), R * .70), (y(.925), R * .53), (y(.950), R * .33)],
       "white", 4, S, UP)
collar(ship, y(.795), y(.017), R * .85, .006, "yellow", S, UP)
# upper stage and the flare down to the main body
section(ship, y(.715), y(.787), R * .84, cell="white", sides=S, axis=UP)
section(ship, y(.635), y(.715), R * .84, cell="white", sides=S, axis=UP)
collar(ship, y(.632), y(.008), R * .84, .003, "grey", S, UP)
curved(ship, [(y(.565), R), (y(.595), R * .95), (y(.628), R * .84)], "white", 4, S, UP)
collar(ship, y(.557), y(.018), R, .006, "yellow", S, UP)
# the blue band, two courses of panels
section(ship, y(.470), y(.548), R, cell="blue", panels=4, sides=S, axis=UP)
section(ship, y(.382), y(.470), R, cell="blue", panels=4, sides=S, axis=UP)
collar(ship, y(.373), y(.018), R, .006, "yellow", S, UP)
# lower stage
section(ship, y(.253), y(.364), R, cell="white", sides=S, axis=UP)
collar(ship, y(.232), y(.038), R, .007, "yellow", S, UP)
section(ship, y(.115), y(.213), R * .96, R * .98, "white", 4, S, UP)
collar(ship, y(.110), y(.012), R * .95, .004, "grey", S, UP)
for f, r, n in ((.812, .84, 18), (.772, .84, 18), (.648, .84, 18), (.540, 1, 0), (.357, 1, 22), (.262, 1, 22),
                (.200, .975, 22), (.126, .96, 22)):
    if n:
        rivets(ship, y(f), R * r - .001, n, axis=UP)
for a in (-.52, .52, 1.9, -1.9):
    seam_along(ship, y(.262), y(.362), R, a + math.pi / 2, UP)
    seam_along(ship, y(.643), y(.780), R * .84, a + math.pi / 2, UP)
    seam_along(ship, y(.125), y(.205), R * .975, a + math.pi / 2, UP)

for a in (-.52, .52, 1.9, -1.9, 3.14):
    line(ship, [at(a, y(f), R * r + .001) for f, r in ((.803, .85), (.845, .82), (.890, .70), (.925, .53), (.945, .37))],
         .0017, "iron", 3)

# front fittings: the sensor knob, hatches, the warning mark and latches
for r, z0, z1, cell in ((.024, .835, .855, "grey"), (.017, .855, .880, "steel"), (.009, .880, .897, "iron")):
    rod(ship, V(0, y(.705), R * z0), V(0, y(.705), R * z1), r, cell, 10)
revolve(ship, V(0, y(.705), R * .84), (0, -.35, 1), [(.025, .012, "steel"), (.055, .011, "steel"), (.062, .001, None)], 10, 1)
skin_patch("grey", -.62, -.28, y(.650), y(.697), R * .84 + .003)
for cell, a, b, f0, f1, r in (("grey", -.30, .30, .262, .343, R + .0025), ("white", -.26, .26, .268, .337, R + .0045)):
    skin_patch(cell, a, b, y(f0), y(f1), r, 4)
for a in (-.22, .22):
    for f in (.276, .329):
        bolt(ship, at(a, y(f), R + .005), out(a), .0052)
c = V(0, y(.302), R + .009)
ring = [c + V(math.cos(TAU * k / 16) * .024, math.sin(TAU * k / 16) * .024, 0) for k in range(17)]
line(ship, ring, .0042, "red", 4)
for k in range(5):
    t = TAU * k / 5 + math.pi / 2
    line(ship, [c, c + V(math.cos(t) * .014, math.sin(t) * .014, 0)], .003, "red", 3)
line(ship, [c + V(-.016, .016, .002), c + V(.016, -.016, .002)], .0032, "red", 3)
knob(ship, at(0, y(.356), R), out(0), .010, .012, "steel", "iron")
block(ship, "yellow", (0, y(.371), R + .010), (.040, .034, .016), c=.004)
block(ship, "grey", (0, y(.556), R + .006), (.075, .016, .012), c=.003)
block(ship, "steel", (0, y(.175), R * .975 + .006), (.020, .060, .016), c=.004)
for x in (-.058, .058):
    a = math.asin(x / R)
    skin_patch("grey", a - .13, a + .13, y(.130), y(.176), R * .975 + .003)
    bolt(ship, at(a, y(.153), R * .975 + .004), out(a), .007)
for s in (1, -1):
    for f, r in ((.690, .84), (.470, 1.0)):
        a = s * 1.42
        axes3 = [V(math.cos(a), 0, -math.sin(a)), V(0, 1, 0), out(a)]
        block(ship, "grey" if f > .5 else "blue", at(a, y(f), R * r + .004), (.022, .070, .016), c=.005, axes=axes3)
        for d in (-.026, .026):
            bolt(ship, at(a, y(f) + d, R * r + .012), out(a), .0055)

# the engine: a base plate, a middle bell and four small ones
curved(ship, [(y(.085), R * .66), (y(.115), R * .90)], "iron", 4, S, UP)
oriented(ship, "dark", [at(TAU * k / S, y(.085), R * .66) for k in range(S)], V(0, -1, 0))


def bell(x, z, top, r0, r1, length):
    revolve(ship, (x, top, z), (0, -1, 0), [(0, r0 * .7, "steel"), (length * .25, r0, "iron"), (length, r1, "steel"),
                                             (length, r1 * .8, "dark"), (length * .35, r0 * .6, "dark"),
                                             (length * .35, .001, None)], 14, 1)


bell(0, 0, y(.085), .060, .082, .085)
for k in range(4):
    a = TAU * k / 4
    bell(math.sin(a) * .094, math.cos(a) * .094, y(.090), .025, .039, .060)

# the four fins, set on the diagonals: white with a yellow frame and a blue plate low down
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    d = out(a)
    n = unit(np.cross(V(0, 1, 0), d))
    pts = [d * R * .93 + V(0, y(.232), 0), d * R * 2.10 + V(0, y(.130), 0), d * R * 2.10 + V(0, 0, 0),
           d * R * .93 + V(0, y(.070), 0)]
    plate(ship, "white", [p + n * .009 for p in pts], n * .018, w=.004)
    for i in (0, 1, 2):
        line(ship, [pts[i], pts[i + 1]], .0125, "yellow", 4)
    line(ship, [pts[3], pts[0]], .006, "grey", 4)
    for side in (1, -1):
        def P(r, f, lift=0.0, side=side):
            return d * R * r + V(0, y(f), 0) + n * side * (.0108 + lift)

        q = [P(1.45, .098), P(1.95, .098), P(1.95, .038), P(1.45, .038)]
        face(ship, "blue", q, n * side, w=.004)
        line(ship, q + q[:1], .0036, "yellow", 4)
        line(ship, [P(1.70, .082, .003), P(1.70, .054, .003)], .0045, "steel", 4)
        for r, f in ((1.05, .200), (1.05, .095), (1.90, .122)):
            bolt(ship, P(r, f), n * side, .0055)
    knob(ship, pts[0] + d * .006, d + V(0, .8, 0), .012, .016, "steel", "yellow")
ship.exhaust("rocket", V(0, y(.085) - .085, 0), .070, .30, (0, -1, 0))
write(ship, "icbm")
