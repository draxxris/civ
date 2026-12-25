"""The hover tank: a wedge hull drawn out to a low prow, owner-colour flanks edged in yellow, four ducted fans glowing
underneath on jointed struts, and a small faceted turret with a long thin gun."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, barrel, block, bolt, box, curved, cyl, flat, lathe, loft, mirrored, plate, ring_at,  # noqa: E402
                       round_bar, shell, torus, unit, write)
from kit_tanks import soften  # noqa: E402
from panel_plates import hold  # noqa: E402

# many small plates: lighter seams, and (below) a lighter skin under the plates where it shows through them
soften(edge=.55, near=.80, foot=.70)

TAU = math.tau
hold("future_armor", (.963, .605, 1.086))  # the built model's extents: the mech's rivets
ship = Ship()

# ---------------------------------------------------------------------- the four fans
PODS = [(1, .325, .170), (2, -.325, .170), (3, .325, -.325), (4, -.325, -.325)]
R = .150
SEG = 22
LOW = -.035  # the fans ride below the belly so their struts show
for n, px, pz in PODS:
    ship.part("hull")

    def ring(r, y):
        return [V(px + r * math.cos(TAU * k / SEG), y + LOW, pz + r * math.sin(TAU * k / SEG)) for k in range(SEG)]

    # the duct, as a closed section turned round the axis: (cell, radius, height, which way it faces)
    section = [(R * .80, .012), (R * .92, .006), (R, .030), (R * 1.0, .050), (R * .95, .078), (R * .86, .092),
               (R * .74, .086), (R * .72, .020)]
    cells = ["glow", "yellow", "paint", "paint", "yellow", "steel", "dark", "gun"]
    facing = [(0, -1), (.6, -1), (1, 0), (1, .2), (1, 1), (0, 1), (-1, .3), (-1, -.2)]
    for i, cell in enumerate(cells):
        (r0, y0), (r1, y1) = section[i], section[(i + 1) % len(section)]
        lathe(ship, cell, (px, LOW, pz), (0, 1, 0), [(y0, r0), (y1, r1)], SEG, shades=[.75, 1.0] if i < 3 else None,
              caps=(False, False))
    for k in range(6):
        t = TAU * (k + .12) / 6

        def casing(u, v, px=px, pz=pz):
            r = R * 1.0 + (R * .95 - R) * max(v - .050, 0) / .028 + .003
            return V(px + r * math.cos(u), v + LOW, pz + r * math.sin(u))

        # no rivets round the fans' cylindrical edges
        curved(ship, "paint", casing, (t, t + TAU / 6), (.031, .076), V(px, .05 + LOW, pz), nu=3, nv=2,
               width=.011, seam=.004, lift=.002)
        a = TAU * (k + .06) / 6
        box(ship, "yellow", (px + math.cos(a) * R * .93, .090 + LOW, pz + math.sin(a) * R * .93), (.026, .012, .018),
            yaw=-a)
    torus(ship, "yellow", (px, .030 + LOW, pz), (0, 1, 0), R * 1.0, .0065, SEG, 4)
    torus(ship, "yellow", (px, .081 + LOW, pz), (0, 1, 0), R * .945, .0075, SEG, 5)
    # the glow under the blades
    flat(ship, "glow", ring(R * .72, .022), V(0, 1, 0))
    flat(ship, "dark", ring(R * .80, .012), V(0, -1, 0))
    flat(ship, "dark", ring(R * .42, .0235), V(0, 1, 0))
    ship.part(f"rotor_{n}", pivot=(px, .055 + LOW, pz))
    for k in range(9):
        a = TAU * k / 9
        d, w = V(math.cos(a), 0, math.sin(a)), V(-math.sin(a), 0, math.cos(a))
        root, tip = V(px, .055 + LOW, pz) + d * R * .15, V(px, .055 + LOW, pz) + d * R * .70
        blade = [root - w * .012 + V(0, .008, 0), root + w * .012 - V(0, .008, 0), tip + w * .026 - V(0, .011, 0),
                 tip - w * .012 + V(0, .011, 0)]
        flat(ship, "gun", blade, V(0, 1, 0))
        flat(ship, "iron", blade, V(0, -1, 0))
    lathe(ship, "iron", (px, LOW, pz), (0, 1, 0), [(.040, R * .27), (.078, R * .25), (.087, R * .18)], 16, shades=[.5, 1.0, .6])
    lathe(ship, "gun", (px, LOW, pz), (0, 1, 0), [(.085, R * .15), (.098, R * .12), (.102, R * .05)], 14)
    ship.part("hull")
    # two jointed struts from the belly to the duct's inner shoulder
    side = math.copysign(1, px)
    for dz in (-.075, .075):
        foot = V(px - side * R * .72, .098 + LOW, pz + dz)
        head = V(side * .13, .175, pz + dz * .45)
        round_bar(ship, "gun", head, foot, .017, 10, caps=(False, False))
        round_bar(ship, "steel", head + V(0, .03, 0), (head + foot) / 2 + V(0, .012, 0), .009, 8, caps=(False, False))
        for p, r in ((foot, .028), (head, .022)):
            round_bar(ship, "yellow", p - V(0, 0, .018), p + V(0, 0, .018), r, 12)
            round_bar(ship, "gun", p - V(0, 0, .022), p + V(0, 0, .022), r * .45, 8)

# ---------------------------------------------------------------------- the wedge hull
# (z, belly half, belly y, shoulder half, shoulder y, deck half, deck y)
STATIONS = [(-.470, .120, .175, .185, .220, .150, .285), (-.400, .150, .135, .232, .200, .165, .305),
            (-.150, .165, .120, .262, .185, .170, .305), (.080, .155, .120, .235, .180, .150, .290),
            (.330, .095, .120, .135, .165, .095, .240), (.550, .035, .125, .055, .147, .040, .175)]


def section(z):
    _, bh, by, sh, sy, dh, dy = z
    z = z[0]
    return [V(-bh, by, z), V(bh, by, z), V(sh, sy, z), V(dh, dy, z), V(-dh, dy, z), V(-sh, sy, z)]


def at(z, k):
    return float(np.interp(z, [s[0] for s in STATIONS], [s[k] for s in STATIONS]))


CUTS = [-.470, -.400, -.275, -.150, -.035, .080, .330, .550]
rings = [section((z,) + tuple(at(z, k) for k in range(1, 7))) for z in CUTS]
loft(ship, "paint", rings, top=True, bottom=True, shade=.8)
for i in range(len(CUTS) - 1):
    a, b = rings[i], rings[i + 1]
    middle = V(0, (a[0][1] + a[3][1]) / 2, (CUTS[i] + CUTS[i + 1]) / 2)
    for k in (1, 2, 4, 5):
        m = (k + 1) % 6
        q = [a[k], a[m], b[m], b[k]]
        out = sum(q) / 4 - middle
        plate(ship, "paint", q, V(out[0], out[1] + .02, 0), width=.012, lift=.004, seam=.0045,
              rivets=.12 if k in (2, 4) else 0, rivet=.0055)
    # the deck: a middle plate and a strip down each side
    for u0, u1 in ((0, .22), (.22, .78), (.78, 1.0)):
        q = [a[3] + (a[4] - a[3]) * u0, a[3] + (a[4] - a[3]) * u1, b[3] + (b[4] - b[3]) * u1,
             b[3] + (b[4] - b[3]) * u0]
        plate(ship, "paint", q, V(0, 1, 0), width=.012, lift=.004, seam=.0045, rivets=.15 if u0 else 0, rivet=.0055)
for ring_, away in ((rings[0], V(0, 0, -1)), (rings[-1], V(0, 0, 1))):
    plate(ship, "paint", ring_, away, width=.012)


def slope(side, z, v, out=.005):
    """A point of the upper flank, v from the shoulder to the deck."""
    sh, sy, dh, dy = (at(z, k) for k in (3, 4, 5, 6))
    return V(side * (sh + (dh - sh) * v + out * .8), sy + (dy - sy) * v + out * .7, z)


def band(cell, side, z0, z1, z2, z3, v0=.06, v1=.94, out=.008):
    """A riveted plate on the flank from z0..z1 at its foot to z2..z3 at the top."""
    pts = [slope(side, z0, v0, out), slope(side, z1, v0, out), slope(side, z3, v1, out), slope(side, z2, v1, out)]
    plate(ship, cell, pts, V(side, 1, 0), width=.015, lift=.004, seam=.0055, rivets=.075, rivet=.0066)


def edge(cell, side, a, b, r=.0075, out=.006):
    """A trim bar on the flank from (z, v) to (z, v)."""
    steps = 4
    path = [slope(side, a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps, out)
            for i in range(steps + 1)]
    ship.tube(cell, path, r, 6, (True, True))


for side in (1, -1):
    # two owner-colour plates, the rear one raked, each edged in yellow
    band("blue", side, -.400, -.300, -.425, -.265)
    band("blue", side, -.245, -.145, -.230, -.140)
    band("blue", side, -.145, -.035, -.140, -.050)
    band("blue", side, -.035, .098, -.050, .014)
    edge("yellow", side, (-.245, .04), (.100, .04))
    edge("yellow", side, (.100, .04), (.012, .97))
    edge("yellow", side, (-.245, .04), (-.232, .97))
    edge("yellow", side, (-.232, .97), (.012, .97))
    edge("orange", side, (-.465, 0), (-.245, 0), .009)
    edge("orange", side, (.230, 0), (.545, 0), .009)
    edge("orange", side, (-.470, .0), (-.455, .97), .007)
    # intakes low on the shoulder
    for z0, z1 in ((-.135, .025), (.245, .345)):
        sh = at((z0 + z1) / 2, 3)
        yaw = math.atan2(side * (at(z1, 3) - at(z0, 3)), z1 - z0)
        box(ship, "orange", (side * (sh - .010), at((z0 + z1) / 2, 4) - .022, (z0 + z1) / 2), (.030, .042, z1 - z0),
            yaw=yaw)
        for k in range(5):
            z = z0 + (z1 - z0) * (k + .5) / 5
            box(ship, "dark", (side * (at(z, 3) + .006), at(z, 4) - .022, z), (.008, .030, .010), yaw=yaw)
    box(ship, "yellow", (side * .14, .312, -.405), (.045, .022, .075))
# raised hatches down the glacis
for z0, z1, half in ((.09, .195, .070), (.215, .320, .055), (.345, .425, .040)):
    pts = [V(x, at(z, 6) + .011, z) for x, z in ((-half, z0), (half, z0), (half * .84, z1), (-half * .84, z1))]
    plate(ship, "paint", pts, V(0, 1, 0), width=.012, lift=.005, seam=.005, rivets=.07, rivet=.0055)
# nose grille and the stern plate
box(ship, "dark", (0, .146, .548), (.070, .024, .010))
for k in range(3):
    box(ship, "steel", (0, .138 + k * .008, .554), (.060, .003, .004))
box(ship, "gun", (0, .235, -.472), (.20, .055, .012))
for x in (-.11, .11):
    round_bar(ship, "iron", (x, .200, -.45), (x, .200, -.500), .028, 16)
    round_bar(ship, "glow", (x, .200, -.498), (x, .200, -.504), .019, 14)
box(ship, "gun", (0, .312, -.39), (.12, .014, .08))

# ---------------------------------------------------------------------- the turret
CZ = -.135
round_bar(ship, "paint", (0, .295, CZ), (0, .318, CZ), .150, 28)
round_bar(ship, "gun", (0, .318, CZ), (0, .338, CZ), .115, 28)
ship.part("turret_1", pivot=(0, .338, CZ))


def tz(outline):
    return [(x, z + CZ) for x, z in outline]


base = tz(mirrored([(.085, -.165), (.140, -.060), (.128, .050), (.055, .140)]))
mid = tz(mirrored([(.085, -.165), (.135, -.060), (.122, .048), (.052, .135)]))
top = tz(mirrored([(.060, -.150), (.082, -.060), (.074, .025), (.038, .085)]))
trings = [ring_at(base, .338), ring_at(mid, .375), ring_at(top, .440)]
loft(ship, "paint", trings, shade=.8)
shell(ship, "paint", trings, width=.012, lift=.004, seam=.005, rivets=.075, rivet=.0055)
# the owner-colour cap on the roof
cap = tz(mirrored([(.062, -.160), (.076, -.050), (.072, .055), (.050, .085)]))
capt = tz(mirrored([(.052, -.150), (.066, -.050), (.062, .048), (.042, .075)]))
crings = [ring_at(cap, .436), ring_at(capt, .476)]
loft(ship, "blue", crings, top=False, shade=.8)
shell(ship, "blue", crings, top=False, width=.010, lift=.003, seam=.004)
# the cap's roof in two riveted sections
for z0, z1, w0, w1 in ((-.150, -.050, .052, .066), (-.050, .075, .066, .042)):
    roof = [V(-w0, .477, CZ + z0), V(w0, .477, CZ + z0), V(w1, .477, CZ + z1), V(-w1, .477, CZ + z1)]
    plate(ship, "blue", roof, V(0, 1, 0), width=.012, lift=.004, seam=.005, rivets=.05, rivet=.0055)
box(ship, "yellow", (0, .462, CZ + .083), (.075, .024, .014))
box(ship, "amber", (0, .485, CZ + .02), (.045, .010, .045))
for x in (-.050, .050):
    box(ship, "yellow", (x, .484, CZ - .055), (.010, .008, .12))
# side sight and fittings
block(ship, "amber", (-.135, .392, CZ + .005), (.045, .040, .075), width=.008)
round_bar(ship, "gun", (-.138, .392, CZ + .04), (-.138, .392, CZ + .085), .018, 14)
box(ship, "yellow", (.130, .385, CZ - .03), (.030, .032, .060))
lathe(ship, "steel", (-.070, .385, CZ - .145), (-1, 0, 0), [(0, .045), (.035, .045), (.040, .032), (.042, .001)], 20, shades=[.5, 1.0, .5, 1.0])
for x in (-.10, .10):
    bolt(ship, (x, .392, CZ - .08), (math.copysign(1, x), .6, 0), .012, "yellow")
round_bar(ship, "gun", (.055, .43, CZ - .15), (.055, .47, CZ - .15), .014, 10)
round_bar(ship, "iron", (.055, .47, CZ - .15), (.070, .575, CZ - .17), .0055, 8)
# mantlet
front = CZ + .140
for x in (-.045, .045):
    box(ship, "yellow", (x, .378, front - .005), (.030, .066, .055))
box(ship, "gun", (0, .376, front), (.060, .055, .055))

ship.part("barrel_1", pivot=(0, .376, front + .02))
tip = barrel(ship, (0, .376, front + .02), (0, -.012, 1),
             [("steel", .000, .060, .034), ("gun", .055, .085, .040), ("steel", .085, .120, .030),
              ("steel", .115, .430, .019), ("yellow", .425, .465, .027), ("gun", .465, .555, .028)], sides=22)
for x in (-.011, .011):
    flat(ship, "dark", [tip + V(x + math.cos(TAU * k / 10) * .009, math.sin(TAU * k / 10) * .009, .002) for k in range(10)],
         V(0, 0, 1))
ship.marker("muzzle_1", tip)

write(ship, "future_armor", {"barrel_1": "turret_1"})
