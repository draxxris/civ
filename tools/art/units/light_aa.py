"""The light anti-aircraft gun: a four-wheeled field carriage with screw-jack outriggers, a turntable carrying two curved
owner-colour shields, and twin elevated barrels ending in flared flash hiders."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, bolt, bolts, box, cyl, flat, loft, unit, wheel, write)  # noqa: E402

TAU = math.tau
ship = Ship()
AXLE = .130

# ---------------------------------------------------------------------- wheels
for n, (side, z) in enumerate(((1, .345), (-1, .345), (1, -.325), (-1, -.325)), 1):
    x = side * .295
    wheel(ship, f"wheel_{n}", x, AXLE, z, AXLE - .008, .085, side, face="cream", hub="amber", sides=18, lugs=6)
    ship.part(f"wheel_{n}")
    for k in range(18):
        a = TAU * (k + .5) / 18
        box(ship, "iron", (x, AXLE + math.sin(a) * (AXLE - .006), z + math.cos(a) * (AXLE - .006)), (.094, .014, .024),
            pitch=math.pi / 2 - a)
    ship.part("hull")

# ---------------------------------------------------------------------- the carriage
for side in (1, -1):
    box(ship, "light", (side * .135, .175, -.015), (.055, .060, .94))
    bolts(ship, (side * .163, .175, -.45), (side * .163, .175, .43), 15, (side, 0, 0), .009)
    box(ship, "amber", (side * .168, .165, .06), (.010, .075, .045))
    cyl(ship, "gun", (side * .14, .175, .44), (side * .14, .26, .44), .014, 6)
    cyl(ship, "iron", (side * .14, .262, .425), (side * .14, .262, .455), .034, 8)
    # the end blocks at the back
    box(ship, "light", (side * .135, .175, -.505), (.085, .085, .065))
    box(ship, "orange", (side * .135, .222, -.505), (.070, .012, .050))
    box(ship, "orange", (side * .135, .170, -.542), (.060, .050, .012))
    box(ship, "amber", (side * .135, .128, -.505), (.090, .014, .070))
for z in (-.325, .345):
    cyl(ship, "gun", (-.25, AXLE, z), (.25, AXLE, z), .022, 8)
    box(ship, "light", (0, .165, z), (.30, .055, .075))
for z, w in ((-.47, .26), (.44, .26)):
    box(ship, "light", (0, .175, z), (w, .048, .050))
box(ship, "light", (0, .17, -.02), (.25, .070, .30))
box(ship, "cream", (-.10, .150, .09), (.16, .095, .15))
box(ship, "orange", (-.182, .125, .09), (.010, .022, .10))
cyl(ship, "gun", (0, .175, -.51), (0, .175, -.57), .016, 6)

# ---------------------------------------------------------------------- outriggers and their screw jacks
for side in (1, -1):
    for za, zp in ((-.04, -.14), (.23, .50)):
        root = V(side * .165, .185, za)
        pad = V(side * .575, 0, zp)
        head = pad + V(0, .125, 0)
        d = head - root
        yaw, run = math.atan2(d[0], d[2]), np.linalg.norm(d)
        box(ship, "light", (root + head) / 2, (.050, .050, run), yaw=yaw, pitch=math.asin(d[1] / run))
        cyl(ship, "gun", root + V(0, -.07, 0), (root + head) / 2 + V(0, -.012, 0), .014, 6)
        cyl(ship, "amber", root + V(0, -.065, 0), root + V(0, .040, 0), .027, 8)
        cyl(ship, "light", pad + V(0, .085, 0), pad + V(0, .175, 0), .028, 8)
        cyl(ship, "gun", pad + V(0, .025, 0), pad + V(0, .09, 0), .016, 6)
        cyl(ship, "steel", pad + V(0, .175, 0), pad + V(0, .235, 0), .009, 5)
        cyl(ship, "iron", pad + V(0, .228, 0), pad + V(0, .258, 0), .019, 8)
        cyl(ship, "iron", pad + V(0, .15, 0), pad + V(side * .065, .15, 0), .007, 5)
        cyl(ship, "cream", pad, pad + V(0, .018, 0), .062, 8)
        cyl(ship, "orange", pad + V(0, .018, 0), pad + V(0, .030, 0), .050, 8)

# ---------------------------------------------------------------------- the turntable and its shields
CZ = -.005
cyl(ship, "gun", (0, .195, CZ), (0, .228, CZ), .175, 16)
ship.part("turret_1", pivot=(0, .228, CZ))
cyl(ship, "light", (0, .228, CZ), (0, .262, CZ), .165, 16)
box(ship, "light", (0, .295, CZ - .01), (.27, .075, .22))
# (z, y): a round back, a top climbing to a shoulder and an upright front
SHIELD = [(-.155, .235), (.150, .235), (.200, .300), (.205, .530), (.165, .575), (.060, .555), (-.140, .450),
          (-.215, .385), (-.228, .310), (-.205, .262)]
SHIELD = [(z * .92, .235 + (y - .235) * .88) for z, y in SHIELD]
INNER = [(z * .82 + .001, .367 + (y - .367) * .74) for z, y in SHIELD]
for side in (1, -1):
    x0, x1 = side * .178, side * .218
    across(ship, "blue", SHIELD, x0, x1)
    # a raised owner-colour rim with its rivets
    rim = [V(x1 + side * .008, y, z) for z, y in SHIELD]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        cyl(ship, "blue", a, b, .016, 5)
    for z, y in INNER:
        bolt(ship, (x1 + side * .001, y, z), (side, 0, 0), .011, "blue")
    face = x1 + side * .006
    box(ship, "cream", (face, .385, .070), (.012, .155, .135))
    box(ship, "orange", (face + side * .012, .448, .046), (.022, .034, .130), pitch=.12)
    box(ship, "amber", (face + side * .008, .365, .010), (.014, .110, .030))
    for z in (.028, .122):
        for y in (.325, .440):
            bolt(ship, (face + side * .007, y, z), (side, 0, 0), .009, "gun")
    # the laying handwheel
    hub = V(face + side * .045, .348, .050)
    ship.tube("iron", [hub + V(0, math.sin(TAU * k / 14) * .055, math.cos(TAU * k / 14) * .055) for k in range(15)],
              .011, 5)
    for k in range(4):
        a = TAU * k / 4 + .4
        cyl(ship, "iron", hub, hub + V(0, math.sin(a) * .055, math.cos(a) * .055), .006, 4)
    cyl(ship, "gun", hub - V(side * .045, 0, 0), hub + V(side * .012, 0, 0), .017, 8)
    # ammunition and recoil gear hung inside the shields, orange pads on top
    box(ship, "cream", (side * .130, .375, -.145), (.075, .135, .110), pitch=-.45)
    box(ship, "orange", (side * .140, .385, -.208), (.050, .085, .016), pitch=-.45)
    box(ship, "orange", (side * .185, .470, -.050), (.045, .016, .070), pitch=-.48)
# the far-side traverse wheel on its stalk
hub = V(.275, .425, -.08)
ship.tube("iron", [hub + V(0, math.sin(TAU * k / 12) * .048, math.cos(TAU * k / 12) * .048) for k in range(13)],
          .010, 5)
cyl(ship, "gun", (.21, .40, -.08), hub, .012, 6)

# ---------------------------------------------------------------------- the two guns
ELEVATE = math.radians(31)
d = V(0, math.sin(ELEVATE), math.cos(ELEVATE))
up = V(0, math.cos(ELEVATE), -math.sin(ELEVATE))
for n, side in ((1, 1), (2, -1)):
    root = V(side * .072, .405, CZ - .03)
    ship.part(f"barrel_{n}", pivot=root)

    def at(s, lift=0.0):
        return root + d * s + up * lift

    box(ship, "cream", at(-.085), (.085, .100, .175), pitch=ELEVATE)
    box(ship, "light", at(-.182), (.064, .078, .036), pitch=ELEVATE)
    cyl(ship, "cream", at(0), at(.20), .054, 12, r2=.048)
    cyl(ship, "cream", at(.20), at(.235), .054, 12, r2=.040)
    cyl(ship, "iron", at(.225), at(.350), .039, 12)
    cyl(ship, "steel", at(.345), at(.368), .050, 12)
    cyl(ship, "gun", at(.368), at(.385), .039, 12)
    cyl(ship, "steel", at(.385), at(.405), .048, 12)
    cyl(ship, "iron", at(.400), at(.740), .030, 12, r2=.026)
    cyl(ship, "steel", at(.735), at(.760), .036, 10)
    cyl(ship, "gun", at(.760), at(.875), .026, 12, r2=.056)
    cyl(ship, "iron", at(.870), at(.888), .058, 12)
    tip = at(.888)
    flat(ship, "dark", [tip + d * .002 + (V(1, 0, 0) * math.cos(TAU * k / 12) + up * math.sin(TAU * k / 12)) * .042
                        for k in range(12)], d)
    ship.marker(f"muzzle_{n}", tip)

write(ship, "light_aa", {"barrel_1": "turret_1", "barrel_2": "turret_1"})
