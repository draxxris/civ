"""The first tank: a riveted rhomboid with the tracks running right round its flanks, a gun sponson on each side, a raised
middle deck with owner-colour slopes, and (added to the drawing) a small gun turret on the roof."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, across_p, barrel, block, bolt, bolts, box, cyl, lathe, plate, round_bar, shell, split, flat, gun, loft, mirrored, on_quad, ring_at, track,  # noqa: E402
                       unit, wheel, write)
from panel_plates import hold  # noqa: E402

TAU = math.tau
hold("early_tank", (.962, .645, 1.386), seams=True)  # the built model's extents: the mech's rivets and no heavier seams
ship = Ship()
ship.part("hull")

TX, TW = .272, .125
# the belt's path, (z, y, r): along the ground, up the long nose, back over the top and down the tail
PATH = [(-.33, .085, .075), (.27, .085, .075), (.535, .215, .038), (.27, .362, .045), (-.43, .345, .045),
        (-.565, .262, .036)]
# the side plating that fills the loop
FRAME = [(-.340, .040), (.280, .040), (.530, .215), (.275, .372), (-.430, .355), (-.562, .262)]

for side, name in ((1, "track_left"), (-1, "track_right")):
    track(ship, name, side * TX, TW, PATH, thick=.022, step=.044, cell="gun", tread="iron")
    x0, x1 = side * .185, side * (TX + .035)
    across(ship, "paint", FRAME, x0, x1, shade=.4)
    face = x1 + side * .002
    # the flank in upright plates between the two belt runs, the band toward the tail in owner colour
    def top_at(z):
        return float(np.interp(z, [p[0] for p in FRAME[2:][::-1]], [p[1] for p in FRAME[2:][::-1]]))

    def foot_at(z):
        return .040 if z < .28 else .040 + (z - .28) * .70

    cuts = (-.48, -.350, -.235, -.110, .060, .210, .310, .470)
    for za, zb in zip(cuts, cuts[1:]):
        top_line = [(z, top_at(z)) for z in (zb, .275, za) if za <= z <= zb]
        outline = [(za, foot_at(za))] + ([(.28, .040)] if za < .28 < zb else []) + [(zb, foot_at(zb))] + top_line
        cell = "blue" if za == -.350 else "paint"
        plate(ship, cell, [V(face, y, z) for z, y in outline], V(side, 0, 0), width=.012, lift=.004,
              rivets=.052, rivet=.0068)
    # towing plates at the horns, a runner and yellow strip along the foot
    for z, y in ((.455, .215), (-.505, .265)):
        box(ship, "light", (face, y, z), (.012, .036, .070))
        for dz in (-.022, .022):
            bolt(ship, (face + side * .006, y, z + dz), (side, 0, 0), .010, "amber")
    box(ship, "yellow", (face, .050, .16), (.008, .014, .20))
    for z, y in ((.36, .14), (-.05, .325), (.12, .09)):
        cyl(ship, "amber", (face - side * .002, y, z), (face + side * .008, y, z), .014, 8)
    # small rollers along the foot
    base = 0 if side > 0 else 4
    for k, z in enumerate((-.20, -.075, .05, .175)):
        wheel(ship, f"wheel_{base + k + 1}", side * (TX + .048), .070, z, .034, .030, side, face="steel", hub="light",
              sides=10)
    box(ship, "light", (side * (TX + .045), .092, -.01), (.012, .022, .45))

# ---------------------------------------------------------------------- the middle hull


def section(z, wide, shoulder, top, roof):
    return [V(-wide, .085, z), V(wide, .085, z), V(wide, shoulder, z), V(top, roof, z), V(-top, roof, z),
            V(-wide, shoulder, z)]


HULL = [(-.52, .19, .285, .120, .340), (-.40, .19, .355, .120, .428), (.19, .19, .355, .120, .445),
        (.33, .19, .300, .128, .385), (.47, .19, .170, .150, .215)]
loft(ship, "paint", [section(*s) for s in HULL], top=True, bottom=True, shade=.4,
     cells={(i, k): "blue" for i in (0, 1, 2) for k in (2, 4)})
for i, (a, b) in enumerate(zip(HULL[:-1], HULL[1:])):
    ra, rb = section(*a), section(*b)
    for k in (2, 3, 4):
        q = [ra[k], ra[(k + 1) % 6], rb[(k + 1) % 6], rb[k]]
        out = sum(q) / 4 - V(0, .25, (a[0] + b[0]) / 2)
        # the long middle run is two plates end to end
        for u0, u1 in (((0, .5), (.5, 1)) if i == 1 else ((0, 1),)):
            part = [q[0] + (q[3] - q[0]) * u0, q[1] + (q[2] - q[1]) * u0, q[1] + (q[2] - q[1]) * u1,
                    q[0] + (q[3] - q[0]) * u1]
            plate(ship, "blue" if i < 3 and k != 3 else "paint", part, out, width=.013, lift=.004,
                  rivets=.055, rivet=.0065)
# the nose plate with its vision boxes
for x in (-.075, .075):
    box(ship, "light", (x, .338, .415), (.055, .042, .050), pitch=.62)
    box(ship, "dark", (x, .322, .438), (.032, .010, .012), pitch=.62)
for y, z in ((.300, .375), (.215, .470), (.120, .470)):
    bolts(ship, (-.17, y, z), (.17, y, z), 9, (0, .5, 1), .0075)
box(ship, "light", (0, .452, .185), (.10, .016, .06))
# roof hatches and yellow caps
cyl(ship, "light", (0, .428, -.33), (0, .446, -.33), .060, 12)
cyl(ship, "paint", (0, .446, -.33), (0, .454, -.33), .040, 10)
for x, z in ((.075, -.24), (-.08, .22), (.04, .27)):
    cyl(ship, "amber", (x, .43, z), (x, .456, z), .020, 8)
box(ship, "light", (-.065, .442, -.39), (.05, .020, .035))


# ---------------------------------------------------------------------- the sponsons and their guns
def sponson_outline(side, grow=0.0):
    """(x, z) of a sponson: flat against the flank, its outer corners cut."""
    x0 = TX + .030
    pts = [(x0, -.155 - grow), (x0 + .070, -.140 - grow), (x0 + .118 + grow, -.070), (x0 + .118 + grow, .050),
           (x0 + .060, .120 + grow), (x0, .140 + grow)]
    return [(side * x, z) for x, z in pts]


for n, side in ((2, 1), (3, -1)):
    ship.part("hull")
    out = sponson_outline(side)
    loft(ship, "paint", [ring_at(out, .150), ring_at(out, .315), ring_at(sponson_outline(side, -.022), .362)],
         bottom=True, cells={(1, i): "light" for i in range(6)}, shade=.4)
    shell(ship, "paint", [ring_at(out, .150), ring_at(out, .315), ring_at(sponson_outline(side, -.022), .362)],
          cells={(1, i): "light" for i in range(6)}, width=.011, lift=.003)
    for y in (.150, .315):
        ring = ring_at(sponson_outline(side, .004), y)
        for a, b in zip(ring[:-1], ring[1:]):
            cyl(ship, "yellow", a, b, .0105, 5)
    ring = ring_at(out, .232)
    for a, b in zip(ring[:-1], ring[1:]):
        m = (a + b) / 2
        bolts(ship, a + V(0, .055, 0), b + V(0, .055, 0), 3, (m[0], 0, m[2]), .0072)
    for k in (1, 2, 3, 4):
        cyl(ship, "yellow", V(out[k][0], .150, out[k][1]), V(out[k][0], .315, out[k][1]), .0075, 5)
    # the gun in the forward corner
    pivot = V(side * (TX + .112), .235, .078)
    ship.part(f"turret_{n}", pivot=pivot)
    aim = unit(V(side * .22, 0, 1))
    round_bar(ship, "iron", pivot - aim * .03, pivot + aim * .045, .052, 20)
    round_bar(ship, "gun", pivot + aim * .040, pivot + aim * .065, .040, 18)
    ship.part(f"barrel_{n}", pivot=pivot + aim * .05)
    tip = barrel(ship, pivot + aim * .05, aim, [("iron", .000, .050, .026), ("gun", .045, .285, .0175),
                                              ("iron", .275, .300, .023)], sides=18, bore=.012)
    ship.marker(f"muzzle_{n}", tip)
ship.part("hull")

# ---------------------------------------------------------------------- the added roof turret
CZ = -.055
cyl(ship, "steel", (0, .425, CZ), (0, .462, CZ), .140, 14)
ship.part("turret_1", pivot=(0, .462, CZ))


def plan(rx, rz):
    return [(x * .93, z * .93 + CZ) for x, z in mirrored([(.45 * rx, -rz), (rx, -.45 * rz), (rx, .42 * rz), (.50 * rx, rz)])]


rings = [ring_at(plan(.142, .162), .462), ring_at(plan(.138, .158), .560), ring_at(plan(.102, .118), .598)]
loft(ship, "paint", rings, cells={(0, i): "blue" for i in (0, 2, 4, 6)}, shade=.4)
shell(ship, "paint", rings, cells={(0, i): "blue" for i in (0, 2, 4, 6)}, top_cell="paint", width=.013, lift=.004,
      rivets=.050, rivet=.0062)
for i in range(8):
    j = (i + 1) % 8
    round_bar(ship, "yellow", rings[0][i], rings[0][j], .0095, 8)
cyl(ship, "light", (0, .595, CZ - .040), (0, .620, CZ - .040), .052, 12)
cyl(ship, "paint", (0, .620, CZ - .040), (0, .632, CZ - .040), .034, 10)
box(ship, "light", (.052, .604, CZ + .048), (.034, .020, .034))
cyl(ship, "amber", (-.055, .595, CZ + .040), (-.055, .612, CZ + .040), .018, 8)
# a mantlet bedded in the front plate carries the barrel
front = CZ + .147
block(ship, "yellow", (0, .515, front - .004), (.100, .080, .034))
round_bar(ship, "iron", (0, .515, front - .02), (0, .515, front + .040), .038, 20)
ship.part("barrel_1", pivot=(0, .515, front + .02))
tip = barrel(ship, (0, .515, front + .02), (0, .02, 1),
             [("iron", .000, .075, .029), ("gun", .070, .300, .020), ("iron", .288, .322, .027)], sides=20, bore=.013)
ship.marker("muzzle_1", tip)

# the hull and belts are drawn long: stretch them; the round things only move
LONG = 1.17
drawn = dict(ship.pivots)
for part, surfaces in ship.parts.items():
    for store in surfaces.values():
        if part == "hull" or part.startswith("track"):
            store[0] = [p * (1, 1, LONG) for p in store[0]]
        else:
            move = V(0, 0, ship.pivots[part.replace("barrel", "turret")][2] * (LONG - 1))
            store[0] = [p + move for p in store[0]]
for part, pivot in list(ship.pivots.items()):
    move = V(0, 0, drawn.get(part.replace("barrel", "turret"), pivot)[2] * (LONG - 1))
    ship.pivots[part] = pivot + move
    ship.markers[part] = [(name, at + move) for name, at in ship.markers.get(part, [])]

write(ship, "early_tank", {f"barrel_{n}": f"turret_{n}" for n in (1, 2, 3)})
