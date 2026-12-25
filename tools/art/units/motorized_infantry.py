"""A wartime six-wheeled troop truck: owner-colour cab, pale nose, wooden bed under a hooped canvas tilt."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output, recolour  # noqa: E402
import kit_vehicles_ww2 as ww2  # noqa: E402

recolour("sky", (192, 160, 114), "cloth")  # canvas: no metal sheen
recolour("white", (206, 205, 190))
recolour("wood", (196, 122, 44), "grain")

v = Vehicle()
v.part("hull")
v.plated(matched("motorized_infantry", (1.359, 1.991, 3.785), "grey"), flush=True)  # the built model's extents
REAR = (-.42, -1.09)
ww2.chassis(v, -1.56, (ww2.FRONT_Z,) + REAR)
ww2.nose(v, "white", "white", "white", "orange", "iron", "iron", grille="white")

# cab, all in the owner colour
C = .45
v.loft([(.64, [(0, .66), (C - .04, .66), (C, .72), (C, 1.20), (C - .02, 1.24), (0, 1.24)]),
        (1.20, [(0, .66), (C - .04, .66), (C, .72), (C, 1.20), (C - .02, 1.24), (0, 1.24)])],
       ["iron", "blue", "blue", "blue", "blue"], caps=("blue", "blue"))
v.block("blue", -C + .02, C - .02, 1.22, 1.58, .645, .72)
for s in (1, -1):
    v.hexa("blue", [V(s * (C - .06), 1.22, .65), V(s * C, 1.22, .65), V(s * C, 1.22, .80), V(s * (C - .06), 1.22, .80)],
           [V(s * (C - .09), 1.56, .66), V(s * (C - .03), 1.56, .66), V(s * (C - .03), 1.56, .80), V(s * (C - .09), 1.56, .80)])
    v.beam("blue", V(s * (C - .028), 1.22, 1.175), V(s * (C - .055), 1.56, 1.075), .055, .055, up=(0, 0, 1))
    # side window in a pale frame, door seams, handle, mirror
    v.face("white", [V(s * (C - .020), y, z) for z, y in ((.80, 1.22), (1.155, 1.22), (1.06, 1.54), (.80, 1.54))], V(s, 0, 0))
    v.face("glass", [V(s * (C - .014), y, z) for z, y in ((.825, 1.245), (1.12, 1.245), (1.04, 1.515), (.825, 1.515))], V(s, 0, 0))
    for z in (.74, 1.17):
        v.block("iron", s * C, s * (C + .003), .72, 1.20, z, z + .008)
    v.block("steel", s * C, s * (C + .018), 1.08, 1.11, .76, .86)
    v.path("cream", [V(s * C, 1.14, 1.14), V(s * .59, 1.24, 1.24)], .014, 5)
    v.lathe(V(s * .60, 1.26, 1.23), (0, 0, 1), [(0, 0, None), (0, .065, "cream"), (.035, .06, "cream"), (.035, 0, "grey")], 10)
# split windscreen
v.face("white", [V(-C + .03, 1.245, 1.178), V(C - .03, 1.245, 1.178), V(C - .06, 1.55, 1.088), V(-C + .06, 1.55, 1.088)], V(0, .4, 1))
for s in (1, -1):
    v.face("glass", [V(s * x, y, z + .007) for x, y, z in ((.035, 1.27, 1.171), (C - .065, 1.27, 1.171),
                                                           (C - .09, 1.525, 1.096), (.035, 1.525, 1.096))], V(0, .4, 1))
    v.beam("steel", V(s * .20, 1.53, 1.105), V(s * .24, 1.36, 1.16), .012, .012, up=(0, 0, 1))


def roof(y, w, z0, z1, cut=.06):
    return [V(x, y, z) for x, z in ((-w + cut, z0), (w - cut, z0), (w, z0 + cut), (w, z1 - cut), (w - cut, z1),
                                    (-w + cut, z1), (-w, z1 - cut), (-w, z0 + cut))]


levels = [roof(1.55, C - .01, .64, 1.13), roof(1.63, C - .02, .645, 1.12), roof(1.69, C - .09, .70, 1.06)]
for a, b in zip(levels[:-1], levels[1:]):
    for i in range(8):
        q = [a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]]
        v.face("blue", q, sum(q) / 4 - V(0, 1.55, .88))
v.face("blue", levels[-1], V(0, 1, 0))

# the wooden bed: plank sides with an orange sill, pale stakes and lashings
B0, B1, BW, FLOOR = -1.58, .56, .58, .74
v.block("wood", -BW + .03, BW - .03, FLOOR - .08, FLOOR, B0, B1)
for z in (B0 + .025, B1 - .025):
    v.block("wood", -BW + .03, BW - .03, FLOOR, 1.04, z - .025, z + .025)
for s in (1, -1):
    v.block("wood", s * (BW - .045), s * BW, FLOOR, 1.06, B0, B1)
    v.block("orange", s * (BW - .02), s * (BW + .014), FLOOR - .09, FLOOR - .01, B0, B1)
    v.block("dark", s * BW, s * (BW + .004), FLOOR + .14, FLOOR + .152, B0, B1)
    stakes = (B1 - .03, .04, -.50, -1.04, B0 + .03)
    for z in stakes:
        v.block("yellow", s * BW, s * (BW + .028), FLOOR - .08, 1.06, z - .026, z + .026)
    for z in (stakes[0] - .03, stakes[2], stakes[4] + .03):
        for dz in (-.13, .13):
            if B0 < z + dz < B1:
                v.rod("steel", V(s * (BW + .022), 1.09, z), V(s * (BW + .022), .80, z + dz), .009, 4)
    v.block("red", s * .42, s * .50, .52, .58, B0 - .02, B0 + .01)

# canvas over its hoops: proud seamed ribs, sagging bays with creases, a hem laced to the bed, seams and tied flaps
prof = [(BW + .02, 1.02), (BW + .024, 1.32), (BW + .022, 1.56), (BW, 1.70), (BW - .05, 1.81), (BW - .14, 1.89),
        (.30, 1.945), (.15, 1.97), (0, 1.98)]
prof = prof + [(-x, y) for x, y in prof[-2::-1]]
hoops = [B0 + .05, -1.07, -.55, -.03, .50]


def at(k, z, d=0.0):
    """Profile point k at z, drawn in by d (negative stands proud)."""
    x, y = prof[k]
    return V(x - d * np.sign(x), y - d * (y > 1.1), z)


def sheet(z0, z1, rows, depth, tone):
    """Canvas between z0 and z1: depth(f, k) draws it in, tone(f, k) shades it."""
    fs = np.linspace(0, 1, rows)
    pts = [[at(k, z0 + (z1 - z0) * f, depth(f, k)) for k in range(len(prof))] for f in fs]
    uvs = [[(k / (len(prof) - 1), f) for k in range(len(prof))] for f in fs]
    v.grid("sky", pts, uvs, [[tone(f, k) for k in range(len(prof))] for f in fs], flip=False)


def crease(f, k):
    """Slack folds: the cloth draws in between hoops and wrinkles down the sides."""
    side = prof[k][1] < 1.75
    return .045 * math.sin(math.pi * f) + (.014 * math.sin(math.pi * 4 * f) if side and 0 < k < len(prof) - 1 else 0)


def folds(f, k):
    side = prof[k][1] < 1.75
    wave = math.sin(math.pi * 4 * f + (0 if k < len(prof) // 2 else 1.6))
    tone = 1.0 - .16 * math.sin(math.pi * f) * (not side) + (.18 * wave - .06 if side else 0)
    if f in (0.0, 1.0):
        tone = .6
    return min(max(tone * (.72 if prof[k][1] < 1.1 else 1.0), .3), 1.0)


for z0, z1 in zip(hoops[:-1], hoops[1:]):
    sheet(z0 + .03, z1 - .03, 9, crease, folds)
for z in hoops:
    # the rib: a proud band with a dark stitch line either side
    sheet(z - .03, z - .018, 2, lambda f, k: -.012 * f, lambda f, k: .42)
    sheet(z - .018, z + .018, 2, lambda f, k: -.012, lambda f, k: 1.0)
    sheet(z + .018, z + .03, 2, lambda f, k: -.012 * (1 - f), lambda f, k: .42)
sheet(B0 - .02, hoops[0] - .03, 2, lambda f, k: .02 * (1 - f), lambda f, k: .8)
sheet(hoops[-1] + .03, .56, 2, lambda f, k: .02 * f, lambda f, k: .8)
# long seams along the shoulders and ridge, and the doubled hem
for k in (3, 8, len(prof) - 4):
    v.path("wood" if k == 8 else "iron", [at(k, z, -.004 if i % 2 == 0 else .034) for i, z in enumerate(
        np.ravel([[a, (a + b) / 2] for a, b in zip(hoops[:-1], hoops[1:])]).tolist() + [hoops[-1]])], .006, 3)
for s, k in ((1, 0), (-1, len(prof) - 1)):
    v.beam("sky", at(k, B0 - .02, -.012) + V(0, .02, 0), at(k, .56, -.012) + V(0, .02, 0), .022, .055)
    # lacing: a cord zigzagging from eyelets in the hem down to cleats on the bed
    zs = np.linspace(B0 + .06, .50, 17)
    cord = [V(s * (BW + .045), 1.065 if i % 2 == 0 else .93, z) for i, z in enumerate(zs)]
    v.path("cream", cord, .007, 3)
    for p in cord:
        v.box("steel" if p[1] > 1 else "iron", p, (.022, .026, .03))
    # short tie straps with buckles at each hoop
    for z in hoops:
        v.beam("wood", V(s * (BW + .045), 1.20, z), V(s * (BW + .05), 1.02, z), .012, .035, up=(0, 0, 1))
        v.box("cream", V(s * (BW + .058), 1.14, z), (.014, .03, .042))

# the two end curtains, with their stitched panels and flaps
for z, facing in ((.56, 1), (B0 - .02, -1)):
    half = [at(k, z, .02) for k in range(len(prof))]
    v.face("sky", half, V(0, 0, facing), .86)
    out = V(0, 0, facing * .006)
    for k in (1, 5, 8, 11, 15):
        v.rod("iron", half[k] * (.94, 1, 1) + out, V(half[k][0] * .94, 1.05, z) + out, .005, 3)
    for y in (1.10, 1.72):
        v.beam("sky", V(-.54, y, z) + out, V(.54, y, z) + out, .016, .04)
        v.beam("iron", V(-.54, y - .026, z) + out, V(.54, y - .026, z) + out, .008, .008)
# rear flap: parted curtain with rolled edges, a rolled-up upper flap and its straps
z = B0 - .045
v.face("dark", [V(-.015, 1.06, z + .012), V(.015, 1.06, z + .012), V(.015, 1.56, z + .012), V(-.015, 1.56, z + .012)], V(0, 0, -1))
for x in (-.04, .04):
    v.rod("sky", V(x * 1.6, 1.06, z), V(x, 1.60, z), .02, 6)
v.rod("sky", V(-.34, 1.66, z - .015), V(.34, 1.66, z - .015), .055, 10)
for x in (-.24, 0, .24):
    v.box("wood", V(x, 1.66, z - .015), (.035, .125, .125))
    v.box("cream", V(x, 1.66, z - .082), (.045, .035, .012))
# front flap: a small buttoned window cover toward the cab
v.block("sky", -.19, .19, 1.62, 1.82, .56, .575)
for x in (-.16, 0, .16):
    v.box("iron", V(x, 1.645, .578), (.024, .024, .01))

# mud flaps and the fuel tank
for s in (1, -1):
    v.block("grey", s * .36, s * .58, .34, .66, -.05, -.02)
v.rod("iron", V(.36, .46, .12), V(.36, .46, .48), .12, 10)

v.wheel("wheel_0", V(ww2.WHEEL_X, ww2.WHEEL_R, ww2.FRONT_Z), ww2.WHEEL_R, .21, treads=14)
v.wheel("wheel_1", V(-ww2.WHEEL_X, ww2.WHEEL_R, ww2.FRONT_Z), ww2.WHEEL_R, .21, treads=14)
# doubled rear tyres, each pair one node
for i, z in enumerate(REAR):
    for k, s in enumerate((1, -1)):
        name = f"wheel_{2 + i * 2 + k}"
        v.wheel(name, V(s * .50, ww2.WHEEL_R, z), ww2.WHEEL_R, .18, treads=12, sides=14)
        v.part(name)
        v.lathe(V(s * .33, ww2.WHEEL_R, z), (1, 0, 0), [(-.07, 0, None), (-.07, .24, "iron"), (-.075, .30, "rubber"),
                                                       (.075, .30, "rubber"), (.07, .24, "rubber"), (.07, 0, "iron")], 14)
        v.part("hull")

# where the idling truck's exhaust puffs out (src/Ariel.Godot/Idle/TruckExhaust.cs); draws nothing
v.part("hull")
v.marker("puff_1", V(-.34, .40, -1.60))

v.write(output("motorized_infantry"))
