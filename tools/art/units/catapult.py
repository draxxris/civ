"""The catapult: a low four-wheeled cart with iron-rimmed blue sides, two A-frames carrying the axle, a throwing arm with
its spoon and stone, and a rope winch across the back to draw it down."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_siege import (Ship, V, X, Y, Z, band, disc, face, flat, lashing, lathe, plate, pole, shipkit, stud,  # noqa
                       timber, torus, unit, v3, wheel, write)

TAU = math.tau
shipkit.CELLS["brown"] = (*shipkit.CELLS["brown"][:2], (172, 104, 50), "grain")
shipkit.CELLS["amber"] = (*shipkit.CELLS["amber"][:2], (208, 140, 66), "grain")
shipkit.CELLS["orange"] = (*shipkit.CELLS["orange"][:2], (232, 120, 34), "metal")
shipkit.CELLS["steel"] = (*shipkit.CELLS["steel"][:2], (170, 174, 180), "metal")
ship = Ship()

# ---------------------------------------------------------------------- the cart's sides
ship.part("hull", pivot=(0, 0, 0))
# (z, y) round the side wall, counter-clockwise from the back foot
WALL = [(-.405, .092), (.395, .092), (.425, .150), (.425, .262), (.380, .300), (.250, .300), (.170, .285),
        (-.245, .285), (-.325, .268), (-.385, .225), (-.420, .160)]
MID = (0.0, .19)


def inset(k):
    return [(z + (MID[0] - z) * min(k / max(abs(MID[0] - z), .001) * abs(MID[0] - z) / math.hypot(z, y - MID[1]), .5),
             y + (MID[1] - y) * min(k / math.hypot(z, y - MID[1]), .5)) for z, y in WALL]


for s in (1, -1):
    def side(z, y, x):
        return V(s * x, y, z)

    for x, out in ((.205, -1), (.245, 1)):
        flat(ship, "brown", [side(z, y, x) for z, y in WALL], V(s * out, 0, 0))
    for i in range(len(WALL)):
        (z0, y0), (z1, y1) = WALL[i], WALL[(i + 1) % len(WALL)]
        # the iron rim, a bar round the whole edge
        timber(ship, "steel", side(z0, y0, .232), side(z1, y1, .232), .052, .030, up=(0, z1 - z0, y0 - y1),
               ends="steel")
        if i % 2 == 0:
            stud(ship, side((z0 + z1) / 2, (y0 + y1) / 2, .260), X * s, .0085, "gun")
    # blue boards in three lengths and two courses
    for z0, z1, top0, top1 in ((-.340, -.120, .258, .268), (-.114, .150, .268, .268), (.156, .392, .268, .280)):
        for lo0, lo1, hi0, hi1 in ((.118, .118, .188, .188), (.193, .193, top0 - .005, top1 - .005)):
            q = [side(z0, lo0, .250), side(z1, lo1, .250), side(z1, hi1, .250), side(z0, hi0, .250)]
            plate(ship, "blue", q, V(s, 0, 0), width=.008, lift=.004, seam=.0028, edge=.16)
            for z, y in ((z0 + .022, (lo0 + hi0) / 2), (z1 - .022, (lo1 + hi1) / 2)):
                stud(ship, side(z, y, .256), X * s, .0075, "steel")
    # the orange cap on the front shoulder and a brass clip amidships
    cap = [(.185, .292), (.245, .322), (.385, .322), (.438, .272)]
    for (z0, y0), (z1, y1) in zip(cap, cap[1:]):
        timber(ship, "orange", side(z0, y0, .230), side(z1, y1, .230), .068, .030, up=(0, z1 - z0, y0 - y1),
               ends="yellow")
    timber(ship, "yellow", side(-.040, .245, .256), side(-.040, .310, .256), .016, .046, up=(0, 0, 1), ends="yellow")
    for z in (-.405, .405):
        timber(ship, "orange", side(z - .034, .128, .232), side(z + .034, .128, .232), .070, .074, ends="yellow")
        stud(ship, side(z, .128, .270), X * s, .011, "steel")

# the end beams, the floor and the cross timbers
for z in (-.385, .375):
    timber(ship, "brown", (-.210, .130, z), (.210, .130, z), .056, .066)
for x in (-.150, -.075, .000, .075, .150):
    timber(ship, "amber", (x, .128, -.350), (x, .128, .340), .070, .022)
for z, y in ((-.215, .215), (.215, .215)):
    timber(ship, "brown", (-.205, y, z), (.205, y, z), .052, .056)

# ---------------------------------------------------------------------- the A-frames and the axle
HUB = V(0, .505, .000)
for s in (1, -1):
    x = s * .172
    for z in (-.205, .185):
        timber(ship, "amber", (x, .170, z), (x, .495, z * .13), .046, .050, up=(1, 0, 0), ends=None)
    timber(ship, "brown", (x, .170, .000), (x, .480, .000), .040, .044, up=(0, 0, 1), ends=None)
    # the iron strap down the outer face, and the capped bearing
    timber(ship, "gun", (x + s * .030, .250, .000), (x + s * .030, .470, .000), .034, .012, up=(1, 0, 0), ends="gun")
    for y in (.280, .340, .400):
        stud(ship, V(x + s * .037, y, .000), X * s, .0080, "steel")
    cap = [(-.062, .478), (-.052, .535), (-.022, .562), (.022, .562), (.052, .535), (.062, .478)]
    for a, b in zip(cap, cap[1:]):
        timber(ship, "orange", (x, a[1], a[0]), (x, b[1], b[0]), .070, .026, up=(0, b[0] - a[0], a[1] - b[1]),
               ends="yellow")
    lathe(ship, "brown", (x - .030, HUB[1], 0), X, [(0, .050), (.060, .050)], 14, shades=[.6, 1])
    lathe(ship, "gun", (x + s * .030, HUB[1], 0), (s, 0, 0), [(0, .034), (.008, .032), (.012, .018)], 12,
          shades=[.5, 1, .8])
    disc(ship, "steel", (x + s * .042, HUB[1], 0), (s, 0, 0), .017, 10)
pole(ship, "brown", HUB - X * .175, HUB + X * .175, .030, sides=12)
for s in (1, -1):
    band(ship, HUB + X * s * .128, X, .040, .014, sides=14, studs=0)

# ---------------------------------------------------------------------- the winches
for z, y, half, r, turns in ((-.320, .262, .150, .056, 13), (-.085, .222, .062, .040, 7)):
    pole(ship, "brown", (-half - .050, y, z), (half + .050, y, z), r * .45, sides=8)
    lathe(ship, "tan", (-half, y, z), X, [(0, r - .006), (2 * half, r - .006)], 14, shades=[.55, .55],
          caps=(False, False))
    for k in range(turns):
        torus(ship, "tan", (-half + (k + .5) * 2 * half / turns, y, z), X, r - .005, half / turns * 1.04, 11, 3,
              shade=lambda t: .88 + .12 * math.sin(t * 7))
    for s in (1, -1):
        band(ship, (s * (half + .016), y, z), X, r + .014, .017, sides=14, studs=4, turn=.5)
        lathe(ship, "yellow", (s * (half + .034), y, z), (s, 0, 0), [(0, r + .004), (.012, r), (.014, r * .5)], 10,
              shades=[.5, 1, .8])
        # the post under each bearing
        timber(ship, "gun" if z < -.2 else "brown", (s * (half + .016), .130, z),
               (s * (half + .016), y - r * .7, z), .034, .050, up=(0, 0, 1), ends=None)
timber(ship, "orange", (-.050, .278, -.066), (.050, .278, -.066), .030, .014, ends="yellow")

# ---------------------------------------------------------------------- the wheels
for name, z in (("wheel_f", .262), ("wheel_b", -.262)):
    for s, sfx in ((1, "l"), (-1, "r")):
        c = (s * .298, .104, z)
        ship.part(f"{name}{sfx}", pivot=c)
        wheel(ship, c, .104, .062, s, spokes=6, sides=18, shoes=0, light=True)
        # a broad iron tyre with its bolts
        lathe(ship, "gun", c, X, [(-.034, .090), (-.033, .104), (.033, .104), (.034, .090), (.034, .078)], 20,
              shades=[.4, .9, 1, 1, .5], caps=(False, False))
        for k in range(6):
            a = TAU * k / 6 + .3
            stud(ship, V(c[0] + s * .035, c[1] + math.sin(a) * .090, c[2] + math.cos(a) * .090), X * s, .0075, "steel")
    ship.part("hull")
    pole(ship, "brown", (-.285, .104, z), (.285, .104, z), .018, sides=8)

# ---------------------------------------------------------------------- the throwing arm
# The model rests cocked, leaning back over the winch; the game draws it a little further and swings it forward. The
# hollow is on the arm's forward side, so it opens upward while loaded and faces the target as the arm comes up.
LEAN = math.radians(55)  # back of upright
AIM = V(0, math.cos(LEAN), -math.sin(LEAN))
FACE = V(0, math.sin(LEAN), math.cos(LEAN))  # the spoon's hollow, up and forward
ship.part("throwing_arm", pivot=HUB)


def along(t, out=0.0):
    return HUB + AIM * t + FACE * out


timber(ship, "amber", along(-.215), along(.060), .066, .056, up=FACE)
timber(ship, "amber", along(.040), along(.360), .060, .046, up=FACE, taper=.82)
# the hub block round the axle, between two iron collars
lathe(ship, "brown", HUB - X * .062, X, [(0, .050), (.012, .064), (.112, .064), (.124, .050)], 14,
      shades=[.45, 1, 1, .45])
for s in (1, -1):
    band(ship, HUB + X * s * .068, X, .062, .012, sides=14, studs=0)
for t, turns in ((-.150, 5), (.090, 3), (.285, 4)):
    lashing(ship, along(t), AIM, .045 if t < .2 else .040, turns, .0095, 8, 3)
# the spoon
bowl = along(.442)
lathe(ship, "brown", bowl, FACE, [(-.034, .030), (-.024, .066), (.004, .088), (.036, .086), (.040, .071),
                                  (.016, .061), (.000, .036), (-.002, .001)], 16,
      shades=[.6, .85, 1, 1, .9, .6, .5, .5])
torus(ship, "amber", bowl + FACE * .038, FACE, .078, .0085, 18, 5)
stone = bowl + FACE * .032
# its own part, so the game can throw it
ship.part("projectile", pivot=stone)
lathe(ship, "steel", stone, unit(FACE + X * .25), [(-.048, .010), (-.034, .036), (-.008, .051), (.022, .046),
                                                   (.042, .028), (.050, .001)], 9,
      shades=[.55, .8, 1, 1, 1, 1])
ship.marker("muzzle_1", stone)

write(ship, "catapult", {"projectile": "throwing_arm"})
