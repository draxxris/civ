"""Plasma armour: a broad heavy hull skirted in chunky blocks, its tracks bare at the nose under great fender housings, an
eight-sided turret trimmed in yellow, and a gun ringed with glowing coils ending in a pronged muzzle. The barrel is shorter
than the concept's, as asked."""
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from kit_tanks import (Ship, V, across, across_p, barrel, block, bolt, box, cyl, flat, lathe, loft, mirrored,  # noqa: E402
                       output, plate, ring_at, round_bar, shell, torus, track, unit, wheel, write)
from panel_plates import hold  # noqa: E402

TAU = math.tau
# this gun's glow is plasma blue, not lantern orange (in this process only)
shipkit.CELLS["glow"] = (*shipkit.CELLS["glow"][:2], (84, 214, 255), "glow")
hold("plasma_armor", (.776, .702, 1.245), seams=True)  # the built model's extents: the mech's rivets and no heavier seams
ship = Ship()
ship.part("hull")

TX = .268
for side, name in ((1, "track_left"), (-1, "track_right")):
    x = side * TX
    track(ship, name, x, .14, [(-.445, .115, .068), (-.33, .078, .078), (.34, .078, .078), (.485, .122, .096)],
          thick=.022, step=.055)
    base = 0 if side > 0 else 7
    xw = x + side * .020
    wheel(ship, f"wheel_{base + 1}", xw, .115, -.445, .064, .11, side, teeth=12, face="gun", hub="steel", sides=12)
    for k, z in enumerate((-.31, -.155, .0, .155, .31)):
        wheel(ship, f"wheel_{base + 2 + k}", xw, .078, z, .075, .11, side, face="steel", hub="gun", sides=10)
    wheel(ship, f"wheel_{base + 7}", xw, .122, .485, .090, .11, side, face="gun", hub="steel", sides=14, lugs=6)

# hull tub, rear deck and the sloped nose between the tracks
across(ship, "light", [(-.49, .14), (-.44, .08), (.38, .08), (.47, .16), (.38, .22), (-.49, .22)], -.19, .19)
across(ship, "paint", [(-.50, .17), (.47, .15), (.49, .175), (.14, .305), (-.50, .305)], -.205, .205, shade=.45)
# the deck in riveted plates, a middle row and one down each side
for z0, z1 in ((-.50, -.33), (-.33, -.12), (-.12, .14)):
    for x0, x1 in ((-.205, -.09), (-.09, .09), (.09, .205)):
        plate(ship, "light", [V(x0, .306, z0), V(x1, .306, z0), V(x1, .306, z1), V(x0, .306, z1)], V(0, 1, 0),
              width=.012, lift=.003, seam=.0045, rivets=0, rivet=.0065)
for side in (1, -1):
    # tow lugs
    cyl(ship, "light", (side * .12, .13, .44), (side * .12, .13, .505), .024, 8)
    cyl(ship, "gun", (side * .09, .115, .505), (side * .15, .115, .505), .012, 6)
    cyl(ship, "gun", (side * .19, .10, .46), (side * .23, .10, .47), .022, 8)

    # the skirt: three heavy blocks, each a panel of its own with rounded shoes under it (the fender makes the fourth)
    for i, (za, zb) in enumerate(((-.50, -.275), (-.275, -.015), (-.015, .245))):
        a, b = za + .008, zb - .008
        x0, x1 = side * .275, side * (.378 if i == 2 else .366)
        cell = "light" if i == 1 else "paint"
        body = [(a, .160), (b, .160), (b, .258), (b - .028, .290), (a + .028, .290), (a, .258)]
        across(ship, cell, body, x0, x1, shade=.4)
        across_p(ship, cell, body, x0, x1, ends=False, skip=(0,), width=.018, lift=.005, seam=.006, rivets=.24,
                 rivet=.0078)
        plate(ship, cell, [V(x1, y, z) for z, y in body], V(side, 0, 0), width=.018, lift=.005, seam=.006,
              rivets=.10, rivet=.0075)
        low = .115 if i == 0 else .092
        half = (b - a) / 4
        for c in (a + half, b - half):
            w = half - .006
            shoe = [(c - w, .160), (c - w, low + .035), (c - w + .03, low), (c + w - .03, low), (c + w, low + .035),
                    (c + w, .160)]
            across(ship, "steel", shoe, side * .28, side * .356, shade=.55)
    # the lit windows on the forward block
    for z in (.060, .160):
        box(ship, "gun", (side * .325, .297, z), (.078, .020, .084))
        box(ship, "glow", (side * .325, .310, z), (.056, .006, .062))
    box(ship, "orange", (side * .384, .252, .115), (.008, .018, .085))
    for z in (-.16, -.39):
        box(ship, "orange", (side * .325, .297, z), (.022, .014, .11))

    # the great fender housing over the nose of the track
    x0, x1 = side * .190, side * .370
    for profile in ([(.250, .130), (.320, .120), (.385, .225), (.385, .305), (.270, .305), (.250, .285)],
                    [(.385, .225), (.510, .228), (.513, .250), (.430, .300), (.385, .305)]):
        across(ship, "cream", profile, x0, x1, shade=.4)
        across_p(ship, "cream", profile, x0, x1, width=.014, lift=.004, seam=.0055, rivets=.30, rivet=.0078)
    # its orange rim along the front edge
    for x in (x0 + side * .006, x1):
        ship.tube("orange", [V(x, .306, .275), V(x, .306, .385), V(x, .302, .430), V(x, .252, .515),
                             V(x, .228, .512)], .011, 6, (True, True))
    round_bar(ship, "orange", (x0, .230, .513), (x1, .230, .513), .012, 10)
    cyl(ship, "amber", (x1, .135, .265), (x1, .128, .325), .010, 6)
    cyl(ship, "amber", (x1, .130, .325), (x1, .222, .385), .010, 6)
    box(ship, "light", (side * .285, .308, .332), (.125, .012, .070))
    plate(ship, "light", [V(side * x, .3145, z) for x, z in ((.2225, .297), (.3475, .297), (.3475, .367), (.2225, .367))],
          V(0, 1, 0), width=.009, rivets=.06, rivet=.0065)
    box(ship, "orange", (side * .373, .222, .33), (.006, .030, .014))

# rear plate
box(ship, "paint", (0, .245, -.505), (.36, .09, .03))
for x in (-.11, .11):
    box(ship, "gun", (x, .24, -.524), (.09, .045, .012))
    box(ship, "orange", (x, .295, -.512), (.07, .016, .016))
box(ship, "light", (0, .312, -.40), (.28, .016, .13))
for k in range(4):
    box(ship, "gun", (0, .322, -.445 + k * .030), (.22, .005, .010))


def deck_y(z):
    return .305 if z <= .14 else .305 + (z - .14) * (.175 - .305) / (.49 - .14)


def glacis(cell, pts, lift=.004):
    flat(ship, cell, [V(x, deck_y(z) + lift, z) for x, z in pts], V(0, 1, .3))


# the owner-colour field down the deck and nose, in six riveted sections
STEPS = ((.060, .135), (.140, .170), (.228, .1425), (.315, .115))
for (z0, w0), (z1, w1) in zip(STEPS[:-1], STEPS[1:]):
    for side in (1, -1):
        pts = [V(x, deck_y(z) + .006, z) for x, z in ((0, z0), (side * w0, z0), (side * w1, z1), (0, z1))]
        plate(ship, "blue", pts, V(0, 1, .3), width=.014, lift=.005, seam=.0055, rivets=.085, rivet=.007)
glacis("light", [(-.15, .33), (.15, .33), (.155, .345), (-.155, .345)], .006)
for x in (-.13, 0.0, .13):
    block(ship, "light", (x, deck_y(.40) + .008, .40), (.112, .014, .090), pitch=.355, width=.009)
for x in (-.15, .15):
    box(ship, "orange", (x, deck_y(.33) + .016, .33), (.055, .020, .018), pitch=.355)
box(ship, "orange", (0, deck_y(.40) + .018, .40), (.030, .012, .016), pitch=.355)

# ---------------------------------------------------------------------- the turret
CZ = -.095
round_bar(ship, "gun", (0, .300, CZ), (0, .335, CZ), .205, 32)
ship.part("turret_1", pivot=(0, .335, CZ))


def tz(outline):
    return [(x, z + CZ) for x, z in outline]


base = tz(mirrored([(.135, -.225), (.245, -.110), (.245, .085), (.120, .225)]))
mid = base
roof = tz(mirrored([(.095, -.180), (.170, -.085), (.170, .060), (.085, .155)]))
rings = [ring_at(base, .335), ring_at(mid, .392), ring_at(roof, .488)]
loft(ship, "paint", rings, shade=.45)
shell(ship, "paint", rings, cells={(0, i): "light" for i in range(8)}, width=.016, lift=.004, seam=.0055,
      rivets=.18, rivet=.0075)
count = len(base)
for i in range(count):
    j = (i + 1) % count
    # yellow trim round the foot of the slopes, round the roof and down the corners
    cyl(ship, "yellow", rings[1][i], rings[1][j], .0115, 6)
    cyl(ship, "yellow", rings[2][i], rings[2][j], .0095, 6)
    cyl(ship, "yellow", rings[0][i], rings[0][j], .0085, 4)
    cyl(ship, "yellow", rings[1][i], rings[2][i], .0085, 6)
for side in (1, -1):
    for z, w in ((-.055, .085), (.045, .035)):
        box(ship, "orange", (side * .236, .412, z + CZ), (.022, .026, w))
    box(ship, "orange", (side * .250, .362, -.06 + CZ), (.012, .045, .016))
# owner-colour roof in four riveted sections, hatches and the beacon
for pts in ([(0, -.070), (.105, -.070), (.134, .030), (0, .030)], [(0, .030), (.134, .030), (.140, .050),
                                                                   (.075, .140), (0, .140)]):
    for side in (1, -1):
        plate(ship, "blue", [V(x * side, .494, z + CZ) for x, z in pts], V(0, 1, 0), width=.015, lift=.005,
              seam=.0055, rivets=.08, rivet=.0072)
for x, z, w, l in ((-.075, -.110, .075, .050), (.050, -.125, .060, .045)):
    block(ship, "yellow", (x, .498, z + CZ), (w, .016, l), width=.007)
    box(ship, "gun", (x, .508, z + CZ), (w * .6, .006, l * .5))
block(ship, "paint", (0, .43, -.215 + CZ), (.20, .095, .075), rivets=.3)
block(ship, "light", (0, .482, -.215 + CZ), (.17, .014, .060), width=.008)
bx, bz = .115, -.195 + CZ
round_bar(ship, "yellow", (bx, .47, bz), (bx, .505, bz), .050, 20)
lathe(ship, "orange", (bx, .505, bz), (0, 1, 0), [(0, .037), (.018, .036), (.029, .029), (.037, .018), (.040, .001)],
      20, shades=[.5, 1.0, 1.0, 1.0, 1.0])
round_bar(ship, "iron", (bx + .045, .50, bz - .02), (bx + .062, .585, bz - .03), .005, 8)
round_bar(ship, "orange", (bx + .060, .578, bz - .029), (bx + .065, .600, bz - .031), .012, 10)
round_bar(ship, "gun", (-.19, .405, -.175 + CZ), (-.235, .405, -.200 + CZ), .032, 18)

# ---------------------------------------------------------------------- the gun
front = CZ + .185
Y = .425
block(ship, "paint", (0, Y, front + .005), (.135, .105, .085), rivets=.3)
box(ship, "yellow", (0, Y + .057, front + .010), (.100, .012, .070))
ELEVATE = .36
root = V(0, Y, front + .02)
ship.part("barrel_1", pivot=root)
d = unit(V(0, ELEVATE, 1))
tip = barrel(ship, root, d, [("paint", .000, .095, .056), ("gun", .095, .112, .046), ("light", .110, .165, .057),
                          ("gun", .165, .185, .050), ("iron", .185, .205, .045), ("gun", .200, .455, .031),
                          ("light", .450, .475, .049), ("paint", .475, .550, .055)], sides=18)
# three plasma coils standing clear of the barrel
side_axis = V(1, 0, 0)
up_axis = np.cross(d, side_axis)
for s in (.245, .315, .385):
    centre = root + d * s
    torus(ship, "glow", centre, d, .068, .0095, 24, 6)
    for a in (0, math.pi):
        round_bar(ship, "gun", centre, centre + (side_axis * math.cos(a) + up_axis * math.sin(a)) * .062, .0045, 6)
# the pronged muzzle round a glowing bore
flat(ship, "glow", [tip + d * .001 + (side_axis * math.cos(TAU * k / 20) + up_axis * math.sin(TAU * k / 20)) * .022
                    for k in range(20)], d)
for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6):
    off = side_axis * math.cos(a) + up_axis * math.sin(a)
    round_bar(ship, "light", tip + off * .040 - d * .01, tip + off * .040 + d * .045, .016, 10)
    round_bar(ship, "gun", tip + off * .040 + d * .045, tip + off * .030 + d * .085, .012, 10, r2=.005)
muzzle = tip + d * .085
ship.marker("muzzle_1", muzzle)

write(ship, "plasma_armor", {"barrel_1": "turret_1"})

# the shared writer's lamps glow warm; these glow blue
path = output("plasma_armor")
data = path.read_bytes()
size = struct.unpack_from("<I", data, 12)[0]
doc = json.loads(data[20:20 + size])
for material in doc["materials"]:
    if material["name"] == "lantern":
        material["emissiveFactor"] = [0.15, 0.65, 0.85]
body = json.dumps(doc, separators=(",", ":")).encode()
body += b" " * (-len(body) % 4)
rest = data[20 + size:]
path.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(body) + len(rest)) + struct.pack("<I4s", len(body), b"JSON")
                 + body + rest)
