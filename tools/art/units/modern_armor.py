"""Modern armour: a long low light hull behind segmented side skirts, a wide wedge-faced turret with an owner-colour roof
and slashes, twin rows of missile cells on its rear flanks and a very long gun."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, bolt, bolts, box, cyl, flat, gun, loft, mirrored, panel, ring_at, track,  # noqa: E402
                       unit, wheel, write)

TAU = math.tau
ship = Ship()
ship.part("hull")

TX = .262
for side, name in ((1, "track_left"), (-1, "track_right")):
    x = side * TX
    track(ship, name, x, .10, [(-.495, .115, .058), (-.39, .070, .074), (.37, .070, .074), (.48, .115, .060)],
          thick=.015, step=.034)
    base = 0 if side > 0 else 8
    xw = x + side * .030
    wheel(ship, f"wheel_{base + 1}", xw, .115, -.495, .055, .075, side, teeth=12, face="gun", hub="light", sides=12)
    for k, z in enumerate(np.linspace(-.375, .360, 6)):
        wheel(ship, f"wheel_{base + 2 + k}", xw, .070, z, .073, .075, side, face="steel", hub="light", sides=12)
    wheel(ship, f"wheel_{base + 8}", xw, .115, .48, .056, .075, side, teeth=12, face="light", hub="light", sides=12)

# hull tub, deck and glacis
across(ship, "light", [(-.53, .10), (-.48, .045), (.44, .045), (.54, .14), (.46, .20), (-.53, .20)], -.20, .20)
across(ship, "paint", [(-.54, .165), (.555, .150), (.565, .170), (.30, .245), (-.54, .245)], -.212, .212)

for side in (1, -1):
    # the fender shelf over the track, falling away at the nose
    x0, x1 = side * .20, side * .325
    across(ship, "paint", [(-.54, .185), (.34, .185), (.34, .238), (-.54, .238)], x0, x1)
    across(ship, "paint", [(.34, .170), (.565, .150), (.565, .170), (.34, .238)], x0, x1)
    # segmented skirt with its yellow lower edge
    edges = [-.54, -.385, -.215, -.045, .125, .295, .46]
    for i, (za, zb) in enumerate(zip(edges[:-1], edges[1:])):
        low = .170 if i == 0 else .140
        zz = [(za + .004, low), (zb - .004, .140), (zb - .004, .212), (za + .004, .212)]
        across(ship, "light" if i % 2 else "paint", zz, side * .318, side * .340)
        cyl(ship, "yellow", (side * .338, low + .004, za + .006), (side * .338, .144, zb - .006), .0055, 4)
        for z in (za + .03, zb - .03):
            bolt(ship, (side * .340, .192, z), (side, 0, 0), .007)
    across(ship, "paint", [(.46, .140), (.53, .148), (.565, .170), (.46, .212)], side * .300, side * .340)
    # mud flaps, front and back
    box(ship, "iron", (side * .268, .118, .562), (.105, .058, .014), pitch=.15)
    box(ship, "iron", (side * .268, .135, -.555), (.105, .070, .012))
    for z in (-.36, -.17, .08, .30):
        box(ship, "orange", (side * .342, .200, z), (.008, .016, .030))
    # front lamps and stowage blocks
    box(ship, "amber", (side * .235, .214, .44), (.070, .040, .045), pitch=.27)
    for dx in (-.018, .018):
        box(ship, "orange", (side * .235 + dx, .220, .465), (.024, .022, .012), pitch=.27)
    for k in range(3):
        box(ship, "orange" if k != 1 else "gun", (side * (.225 + k * .030), .246, .345), (.026, .018, .050), pitch=.27)
    # tow hooks
    cyl(ship, "light", (side * .12, .125, .52), (side * .12, .125, .575), .018, 8)
    cyl(ship, "orange", (side * .12, .130, .575), (side * .12, .085, .580), .010, 6)
    bolts(ship, (side * .315, .238, -.50), (side * .315, .238, .30), 14, (0, 1, 0), .0055)

# glacis plates, driver's hatch and engine deck
box(ship, "light", (0, .212, .43), (.20, .010, .13), pitch=.29)
cyl(ship, "gun", (0, .235, .33), (0, .250, .335), .040, 10)
box(ship, "amber", (.0, .252, .315), (.070, .022, .028))
box(ship, "orange", (.0, .258, .315), (.035, .022, .030))
for x in (-.11, .11):
    box(ship, "light", (x, .250, -.40), (.17, .012, .19))
    for k in range(6):
        box(ship, "gun", (x, .258, -.47 + k * .028), (.14, .005, .010))
    box(ship, "amber", (x * 1.5, .19, -.548), (.05, .03, .014))
box(ship, "paint", (0, .252, -.28), (.34, .016, .05))
for x in np.linspace(-.18, .18, 7):
    bolt(ship, (x, .215, -.541), (0, 0, -1), .006)

# the turret
CZ = -.055
cyl(ship, "gun", (0, .235, CZ), (0, .258, CZ), .20, 18)
ship.part("turret_1", pivot=(0, .258, CZ))


WIDE = 1.07  # the gun house spreads nearly to the fenders


def tz(outline):
    return [(x * WIDE, z + CZ) for x, z in outline]


base = tz(mirrored([(.215, -.285), (.262, -.07), (.262, .075), (.105, .285)]))
mid = tz(mirrored([(.215, -.285), (.265, -.07), (.262, .080), (.110, .292)]))
roof = tz(mirrored([(.185, -.275), (.205, -.08), (.200, .055), (.092, .205)]))
rings = [ring_at(base, .258), ring_at(mid, .315), ring_at(roof, .412)]
loft(ship, "paint", rings)

# the owner-colour roof over the front half, and a slash down each flank
TOP = .414


def top_poly(cell, pts, y=TOP):
    flat(ship, cell, [V(x * WIDE, y, z + CZ) for x, z in pts], V(0, 1, 0))


top_poly("blue", [(-.196, -.055), (.196, -.055), (.194, .052), (.090, .198), (-.090, .198), (-.194, .052)], .4155)
for side in (1, -1):
    def wall(z, v, side=side):
        """The sloping upper flank, v from its foot to the roof."""
        zm, zr = [(-.285 + CZ, -.07 + CZ, .08 + CZ), (-.275 + CZ, -.08 + CZ, .055 + CZ)]
        xm = float(np.interp(z, zm, (.215, .265, .262)))
        xr = float(np.interp(z, zr, (.185, .205, .200)))
        return V(side * ((xm + (xr - xm) * v) * WIDE + .006), .315 + (.412 - .315) * v + .004, z)

    flat(ship, "blue", [wall(-.048, 0), wall(.070, 0), wall(.052, 1), wall(-.060, 1)], V(side, 1, 0))
    flat(ship, "blue", [V(side * .286, y, z + CZ) for z, y in ((-.038, .260), (.078, .260), (.074, .317), (-.048, .317))],
         V(side, 0, 0))
    for z in np.linspace(-.22, .10, 7):
        p = V(side * .283, .300, z + CZ)
        bolt(ship, p, (side, .1, 0), .0055)
    for z in np.linspace(-.10, .085, 5):
        bolt(ship, (side * .190, .416, z + CZ), (0, 1, 0), .0055, "blue")

    # two missile boxes in a row on the rear flank, their cells facing forward
    for za, zb in ((-.305, -.170), (-.155, -.005)):
        xa, xb = side * .228, side * .368
        mid_x, mid_z = (xa + xb) / 2, (za + zb) / 2 + CZ
        length, wide = zb - za, abs(xb - xa)
        box(ship, "paint", (mid_x, .444, mid_z), (wide, .092, length))
        box(ship, "light", (mid_x, .494, mid_z), (wide * .80, .012, length * .80))
        for z in (za + CZ + .010, zb + CZ - .010):
            box(ship, "yellow", (mid_x, .444, z), (wide + .010, .102, .018))
        for i in (-1, 1):
            for j in (-1, 1):
                x, y, z = mid_x + i * wide * .23, .444 + j * .023, zb + CZ - .002
                cyl(ship, "gun", (x, y, z), (x, y, z + .016), .022, 8)
                cyl(ship, "orange", (x, y, z + .014), (x, y, z + .019), .012, 7)
    box(ship, "gun", (side * .235, .370, -.155 + CZ), (.07, .05, .26))

# mantlet, sight box, hatches and aerials
front = .285 + CZ
box(ship, "paint", (0, .328, front - .012), (.115, .085, .055))
box(ship, "light", (0, .335, front + .022), (.075, .060, .022))
for x in (-.022, .022):
    bolt(ship, (x, .358, front + .034), (0, 0, 1), .008)
box(ship, "light", (-.125, .439, -.075 + CZ), (.085, .055, .070))
box(ship, "dark", (-.125, .442, -.037 + CZ), (.060, .028, .008))
box(ship, "paint", (-.125, .472, -.085 + CZ), (.095, .012, .085))
box(ship, "amber", (.075, .424, -.135 + CZ), (.085, .022, .060))
box(ship, "orange", (.075, .438, -.135 + CZ), (.050, .012, .034))
for x, z in ((-.07, -.20), (.09, -.23)):
    cyl(ship, "light", (x, .410, z + CZ), (x, .424, z + CZ), .045, 12)
    cyl(ship, "gun", (x - .02, .428, z + CZ), (x + .02, .428, z + CZ), .007, 6)
box(ship, "paint", (0, .345, -.292 + CZ), (.30, .065, .040))
box(ship, "amber", (-.09, .385, -.30 + CZ), (.07, .022, .022))
for i, x in enumerate((-.165, .160)):
    z = -.262 + CZ
    ship.part("turret_1")
    cyl(ship, "gun", (x, .39, z), (x, .43, z), .010, 6)
    ship.part(f"whip_{i + 1}", pivot=(x, .43, z))  # lashes while driving (src/Ariel.Godot/Ride)
    cyl(ship, "iron", (x, .43, z), (x, .59, z), .0042, 5)

ship.part("barrel_1", pivot=(0, .333, front + .02))
tip = gun(ship, (0, .333, front + .025), (0, .012, 1),
          [("gun", .000, .060, .040), ("gun", .055, .215, .027), ("iron", .212, .235, .040), ("gun", .235, .345, .046),
           ("iron", .345, .370, .038), ("gun", .368, .385, .044), ("gun", .385, .700, .025),
           ("iron", .695, .775, .034)], sides=12, bore=.017)
box(ship, "iron", (0, .333 + .012 * .73 + .034, front + .025 + .73), (.020, .016, .060))
ship.marker("muzzle_1", tip)

write(ship, "modern_armor", {"barrel_1": "turret_1", "whip_1": "turret_1", "whip_2": "turret_1"})
