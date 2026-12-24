"""The M60: a long light hull on five road wheels, a big rounded egg of a turret with a broad owner-colour band round its
back, an orange-ringed cupola and a long gun with a fat fume extractor."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, across_p, barrel, block, bolt, box, curved, cyl, lathe, plate, round_bar, stud, flat, gun, loft, mirrored, oval, ring_at, track, unit,  # noqa: E402
                       wheel, write)

TAU = math.tau
ship = Ship()
ship.part("hull")

TX = .250
for side, name in ((1, "track_left"), (-1, "track_right")):
    x = side * TX
    track(ship, name, x, .105, [(-.475, .115, .068), (-.33, .088, .090), (.33, .088, .090), (.475, .125, .066)],
          thick=.016, step=.033)
    base = 0 if side > 0 else 7
    xw = x + side * .022
    wheel(ship, f"wheel_{base + 1}", xw, .115, -.475, .066, .08, side, teeth=14, face="amber", hub="orange")
    for k, z in enumerate((-.33, -.165, 0.0, .165, .33)):
        wheel(ship, f"wheel_{base + 2 + k}", xw, .088, z, .088, .08, side, face="gun", hub="orange", sides=14)
    wheel(ship, f"wheel_{base + 7}", xw, .125, .475, .064, .08, side, teeth=14, face="amber", hub="orange")
    box(ship, "gun", (side * .19, .13, 0), (.03, .06, .84))

# hull: low sides, sloped nose and tail
across(ship, "paint", [(-.50, .13), (-.45, .06), (.40, .06), (.53, .165), (.42, .245), (-.50, .245)], -.19, .19)
across_p(ship, "paint", [(-.50, .196), (.45, .196), (.39, .258), (-.49, .258)], -.232, .232, width=.012, rivets=.06)

for side in (1, -1):
    # fenders
    x0, x1 = side * .20, side * .322
    across(ship, "light", [(-.47, .212), (.43, .212), (.43, .230), (-.47, .230)], x0, x1)
    across(ship, "paint", [(.43, .212), (.555, .165), (.562, .185), (.43, .230)], x0, x1)
    across(ship, "paint", [(-.555, .150), (-.47, .212), (-.47, .230), (-.566, .168)], x0, x1)
    for k in range(5):
        z = .455 + k * .022
        cyl(ship, "light", (x0 + side * .02, .230 - (z - .43) * .36, z), (x1 - side * .006, .230 - (z - .43) * .36, z),
            .0045, 4)
    # stowage bins along the fender
    for za, zb in ((-.33, -.17), (-.14, .03), (.06, .18)):
        block(ship, "paint", (side * .275, .250, (za + zb) / 2), (.080, .042, zb - za - .008), width=.009)
        box(ship, "gun", (side * .316, .256, (za + zb) / 2), (.008, .012, .03))
    cyl(ship, "orange", (side * .288, .245, .20), (side * .288, .245, .25), .012, 8)
    # head lamps, tail lamps and tow hooks
    cyl(ship, "gun", (side * .16, .255, .415), (side * .16, .270, .455), .024, 8)
    cyl(ship, "glass", (side * .16, .270, .455), (side * .16, .272, .462), .018, 8)
    box(ship, "orange", (side * .19, .192, -.515), (.05, .030, .035))
    cyl(ship, "amber", (side * .10, .115, -.50), (side * .10, .115, -.535), .014, 7)
    cyl(ship, "amber", (side * .10, .115, .50), (side * .10, .12, .535), .014, 7)

# rear deck grilles
for x, z, w, l in ((-.135, -.365, .12, .15), (0.0, -.385, .11, .12), (.13, -.365, .12, .15), (-.07, -.255, .10, .06),
                   (.08, -.255, .10, .06)):
    box(ship, "light", (x, .262, z), (w + .012, .010, l + .012))
    box(ship, "gun", (x, .267, z), (w, .006, l))
    for k in range(int(l / .022)):
        box(ship, "dark", (x, .271, z - l / 2 + .015 + k * .022), (w * .9, .004, .008))
for x, z in ((.18, -.28), (-.17, -.44), (.0, -.20)):
    cyl(ship, "amber", (x, .256, z), (x, .268, z), .028, 10)
    cyl(ship, "paint", (x, .268, z), (x, .276, z), .018, 8)
# glacis fittings and hatches
for x, z in ((-.11, .31), (.11, .31)):
    cyl(ship, "light", (x, .255, z), (x, .274, z), .045, 10)
    cyl(ship, "paint", (x, .274, z), (x, .282, z), .022, 8)
box(ship, "light", (0, .262, .35), (.09, .016, .05))
for x in np.linspace(-.18, .18, 8):
    bolt(ship, (x, .258, .375), (0, 1, 0), .006)
    bolt(ship, (x, .218, -.502), (0, 0, -1), .006)
# antenna with a pennant at the left rear
cyl(ship, "gun", (.235, .23, -.47), (.235, .27, -.47), .018, 8)
ship.part("whip_1", pivot=(.235, .27, -.47))  # lashes while driving (src/Ariel.Godot/Ride)
cyl(ship, "iron", (.235, .27, -.47), (.245, .44, -.485), .005, 5)
flag = [V(.245, .44, -.485), V(.242, .40, -.478), V(.243, .425, -.535)]
ship.poly("gun", flag)
ship.poly("gun", flag[::-1])
ship.part("hull")

# turret ring and the rounded turret
CZ = .03
cyl(ship, "gun", (0, .255, CZ), (0, .285, CZ), .21, 18)
ship.part("turret_1", pivot=(0, .285, CZ))

# (height, half width, half length, centre z) up the dome
PROFILE = [(.283, .180, .200, .000), (.320, .232, .262, -.006), (.368, .244, .272, -.008), (.418, .230, .252, -.008),
           (.462, .196, .210, -.008), (.492, .152, .162, -.010), (.508, .095, .105, -.012), (.514, .001, .001, -.012)]
PROFILE = [(y, a * 1.10, b * 1.09, c) for y, a, b, c in PROFILE]


def skin(deg, level, out=0.0):
    """deg is measured from the back (-z) toward +x."""
    y, a, b, c = PROFILE[level]
    t = math.radians(deg)
    # the nose draws to a blunter point than a true oval
    s, co = math.sin(t), -math.cos(t)
    z = co * b * (1.0 if co < 0 else 1.0 + .10 * co ** 6)
    return V(s * (a + out), y, CZ + c + z + out * co)


HEIGHTS = [p[0] for p in PROFILE]


def dome(deg, y):
    """The turret's skin as a smooth surface: deg from the back toward +x, y the height."""
    ys = np.array(HEIGHTS)
    i = int(np.clip(np.searchsorted(ys, y) - 1, 0, len(ys) - 2))
    t = float(np.clip((y - ys[i]) / (ys[i + 1] - ys[i]), 0, 1))

    def spline(k):
        v = [p[k] for p in PROFILE]
        slope = np.gradient(v, ys)
        h = ys[i + 1] - ys[i]
        return ((2 * t**3 - 3 * t**2 + 1) * v[i] + (t**3 - 2 * t**2 + t) * h * slope[i]
                + (-2 * t**3 + 3 * t**2) * v[i + 1] + (t**3 - t**2) * h * slope[i + 1])

    a, b, c = spline(1), spline(2), spline(3)
    r = math.radians(deg)
    s, co = math.sin(r), -math.cos(r)
    z = co * b * (1.0 if co < 0 else 1.0 + .10 * co ** 6)
    return V(s * max(a, .001), y, CZ + c + z)


LOW, SEAM, TOP = PROFILE[0][0], .456, HEIGHTS[-1] - .0005
MID = V(0, .37, CZ)
def seam(d):
    """The height of the roof's edge at azimuth d: it climbs round the back, over the band."""
    d = (d + 60) % 360 - 60
    return float(np.interp(d, [-60, -40, 10, 24, 40, 66, 82, 300], [SEAM, .470, .478, .490, .498, .486, SEAM, SEAM]))


def walls(d, s):
    return dome(d, LOW + (seam(d) - LOW) * s)


def roof(d, s):
    y = seam(d)
    return dome(d, y + (TOP - y) * s)


# the owner-colour band round the back: two plates, each edged by an orange one; the far plate climbs higher
for cell, d0, d1, n in (("amber", -52, -40, 2), ("blue", -40, 10, 8), ("amber", 10, 24, 2), ("blue", 24, 66, 7),
                        ("amber", 66, 80, 2)):
    curved(ship, cell, walls, (d0, d1), (0, 1), MID, nu=n, nv=6, width=.014, lift=.005,
           rivets=.042 if cell == "blue" else 0, rivet=.0072)
for d0, d1, n in ((80, 132, 7), (132, 180, 6), (180, 248, 9), (248, 308, 7)):
    curved(ship, "paint", walls, (d0, d1), (0, 1), MID, nu=n, nv=6, width=.014, rivets=.090)
# the roof is one plate
curved(ship, "paint", roof, (-60, 300), (0, 1), MID, nu=32, nv=4, width=.012, edges=(0, 0, 1, 0))
# rivets just above the roof seam
for d in range(82, 306, 20):
    p = dome(d, SEAM + .012)
    stud(ship, p, p - V(p[0] * .5, .30, CZ + (p[2] - CZ) * .5), .0062, "paint")


def skin(deg, level, out=0.0):
    p = dome(deg, HEIGHTS[level])
    return p + unit(V(p[0], 0, p[2] - CZ)) * out


# the commander's cupola with its orange ring, set off to the right of the roof
cx, cz = -.078, CZ - .040
lathe(ship, "paint", (cx, .47, cz), (0, 1, 0), [(0, .096), (.022, .094), (.026, .086), (.072, .082), (.078, .074)], 22,
      shades=[.4, .8, .5, 1.0, .6])
for k in range(8):
    a = TAU * k / 8
    box(ship, "glass", (cx + math.sin(a) * .083, .522, cz + math.cos(a) * .083), (.030, .016, .006), yaw=a)


def ring_torus(cell, x, y, z, r, tube_r):
    from kit_tanks import torus
    torus(ship, cell, (x, y, z), (0, 1, 0), r, tube_r, 28, 8)


ring_torus("amber", cx, .553, cz, .064, .015)
lathe(ship, "light", (cx, .545, cz), (0, 1, 0), [(0, .052), (.014, .050), (.020, .030), (.021, .001)], 20,
      shades=[.45, 1.0, 1.0, 1.0])
for k in range(4):
    a = TAU * k / 4 + .6
    box(ship, "orange", (cx + math.cos(a) * .065, .566, cz + math.sin(a) * .065), (.020, .012, .020))
# roof fittings
for x, z, r in ((.105, CZ - .11, .040), (.075, CZ + .095, .034)):
    lathe(ship, "light", (x, .465, z), (0, 1, 0), [(0, r), (.046, r * .95), (.056, r * .6), (.058, .001)], 18,
          shades=[.3, .8, 1.0, 1.0])
block(ship, "light", (-.07, .505, CZ + .095), (.07, .018, .04), yaw=.4, width=.007)
# grab rails on the cheeks
for side in (1, -1):
    a, b = skin(side * 118, 3, .022), skin(side * 142, 3, .022)
    round_bar(ship, "gun", a, b, .0075, 8)
    for p, d in ((a, side * 118), (b, side * 142)):
        round_bar(ship, "gun", skin(d, 3, -.01), p, .0075, 8)
    q = skin(side * 100, 2, .006)
    box(ship, "orange", q, (.016, .022, .034))
# the mantlet collar
front = CZ + .286
round_bar(ship, "paint", (0, .385, front - .075), (0, .385, front + .005), .112, 28)
barrel(ship, (0, .385, front - .012), (0, 0, 1), [("amber", 0, .016, .116), ("orange", .016, .032, .119),
                                                ("amber", .032, .046, .116)], sides=28)
round_bar(ship, "gun", (0, .385, front + .030), (0, .385, front + .055), .085, 24)

ship.part("barrel_1", pivot=(0, .385, front + .03))
tip = barrel(ship, (0, .385, front + .04), (0, .055, 1),
             [("gun", .000, .100, .052), ("gun", .095, .215, .040), ("gun", .210, .365, .058), ("amber", .362, .385, .048),
              ("gun", .383, .680, .034), ("gun", .675, .745, .043)], sides=22, bore=.022, chamfer=.006)
ship.marker("muzzle_1", tip)

write(ship, "armor_m60", {"barrel_1": "turret_1"})
