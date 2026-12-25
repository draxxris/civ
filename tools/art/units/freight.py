"""A six-wheeled open stake-bed truck: owner-colour hood, pale cab, wooden bed with a bench and strapped crates."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output  # noqa: E402

v = Vehicle()
v.part("hull")
v.plated(matched("freight", (1.368, 1.629, 3.93), "grey"), flush=True)  # the built model's extents
WR, WZ = 0.31, (1.10, -0.40, -0.98)

# chassis rails, cross members, axles and the fuel tank
for s in (1, -1):
    v.block("iron", s * .16, s * .24, .42, .56, -1.44, 1.45)
    v.block("iron", s * .42, s * .46, .46, .62, -1.55, -1.45)
for z in (-1.42, -.69, .30, .80):
    v.block("iron", -.20, .20, .44, .53, z - .04, z + .04)
for z in WZ:
    v.rod("iron", V(-.36, WR, z), V(.36, WR, z), .05, 8)
    v.block("iron", -.12, .12, WR - .09, WR + .09, z - .09, z + .09)
v.rod("steel", V(.34, .46, .16), V(.34, .46, .46), .11, 10)
v.block("red", .38, .44, .50, .56, -1.57, -1.54)
v.block("red", -.44, -.38, .50, .56, -1.57, -1.54)

# the wooden bed
B0, B1, BW = -1.52, 0.55, 0.53
FLOOR = 0.74
v.block("wood", -BW, BW, FLOOR - .08, FLOOR, B0, B1)
for x in (-.32, -.11, .11, .32):
    v.block("dark", x - .004, x + .004, FLOOR, FLOOR + .002, B0 + .05, B1 - .05)
for s in (1, -1):
    v.block("orange", s * (BW - .02), s * (BW + .012), FLOOR - .09, FLOOR - .02, B0, B1)
    v.block("wood", s * (BW - .045), s * BW, FLOOR, FLOOR + .19, B0, B1)
    v.block("dark", s * BW, s * (BW + .004), FLOOR + .09, FLOOR + .10, B0, B1)
    for y in (FLOOR + .26, FLOOR + .43, FLOOR + .58):
        v.block("wood", s * (BW - .03), s * (BW + .008), y, y + .085, B0, B1)
    for z in (B1 - .04, B1 - .55, -.49, -1.00, B0 + .04):
        v.block("wood", s * (BW - .005), s * (BW + .045), FLOOR - .14, FLOOR + .70, z - .035, z + .035)
        for y in (FLOOR - .08, FLOOR + .10, FLOOR + .62):
            v.box("steel", V(s * (BW + .05), y, z), (.012, .028, .028), skip=((0, -s),))
# head and tail boards
for z, far in ((B1, False), (B0, True)):
    v.block("wood", -BW + .04, BW - .04, FLOOR, FLOOR + .30, z - .025, z + .025)
    for y in (FLOOR + .36, FLOOR + .50):
        v.block("wood", -BW + .04, BW - .04, y, y + .08, z - .022, z + .022)
    for x in (-.17, .17):
        v.block("wood", x - .03, x + .03, FLOOR, FLOOR + .62, z - .032, z + .032)

# bench along the right side (-x)
v.block("wood", -.42, -.20, FLOOR + .17, FLOOR + .21, -1.02, .45)
v.block("wood", -.49, -.44, FLOOR + .24, FLOOR + .44, -1.02, .45)
for z in (-.95, -.60, -.25, .10, .38):
    v.block("wood", -.40, -.24, FLOOR, FLOOR + .17, z - .025, z + .025)


def parcel(cell, x, y, z, w, h, l):
    """A strapped bundle sitting with its foot at y, its corners eased."""
    c = .025

    def ring(yy, inset):
        return [V(x - w / 2 + inset, yy, z - l / 2 + inset), V(x + w / 2 - inset, yy, z - l / 2 + inset),
                V(x + w / 2 - inset, yy, z + l / 2 - inset), V(x - w / 2 + inset, yy, z + l / 2 - inset)]

    v.hexa(cell, ring(y, c), ring(y + c, 0))
    v.hexa(cell, ring(y + c, 0), ring(y + h - c, 0))
    v.hexa(cell, ring(y + h - c, 0), ring(y + h, c))
    for f in (-.24, .24):
        v.block("steel", x + f * w - .012, x + f * w + .012, y + .004, y + h + .006, z - l / 2 - .006, z + l / 2 + .006)
    v.block("steel", x - w / 2 - .006, x + w / 2 + .006, y + .004, y + h + .005, z - .012, z + .012)


# the load: a stack in the far rear corner, a row down the left side
parcel("steel", -.29, FLOOR, -1.32, .40, .22, .32)
parcel("orange", -.29, FLOOR + .22, -1.32, .40, .19, .32)
parcel("olive", -.28, FLOOR + .41, -1.33, .38, .19, .31)
parcel("wood", .27, FLOOR, -1.29, .42, .30, .38)
parcel("yellow", .27, FLOOR, -.82, .42, .34, .48)
parcel("yellow", .28, FLOOR, -.30, .40, .27, .42)
parcel("orange", .27, FLOOR + .30, -1.29, .42, .24, .38)
parcel("yellow", .27, FLOOR + .54, -1.14, .40, .15, .60)
parcel("orange", .27, FLOOR + .34, -.78, .38, .22, .32)
parcel("olive", .28, FLOOR + .27, -.30, .38, .24, .42)

# cab
C = 0.40
v.loft([(.64, [(0, .66), (C - .04, .66), (C, .72), (C, 1.20), (C - .02, 1.24), (0, 1.24)]),
        (1.16, [(0, .66), (C - .04, .66), (C, .72), (C, 1.20), (C - .02, 1.24), (0, 1.24)])],
       ["iron", "cream", "cream", "cream", "cream"], caps=("cream", "cream"))
# pillars, raked screen and roof
for s in (1, -1):
    v.hexa("cream", [V(s * (C - .05), 1.22, .64), V(s * C, 1.22, .64), V(s * C, 1.22, .75), V(s * (C - .05), 1.22, .75)],
           [V(s * (C - .08), 1.55, .66), V(s * (C - .03), 1.55, .66), V(s * (C - .03), 1.55, .75), V(s * (C - .08), 1.55, .75)])
    v.beam("cream", V(s * (C - .025), 1.22, 1.145), V(s * (C - .055), 1.55, 1.035), .05, .05, up=(0, 0, 1))
    # side window, door handle and seam
    v.face("glass", [V(s * (C - .015), y, z) for z, y in ((.75, 1.22), (1.12, 1.22), (1.02, 1.53), (.75, 1.53))], V(s, 0, 0))
    v.block("steel", s * C, s * (C + .016), 1.09, 1.12, .70, .80)
    for z in (.69, 1.12):
        v.block("iron", s * C, s * (C + .003), .72, 1.19, z, z + .008)
    # mirrors on tube arms
    v.path("iron", [V(s * C, 1.20, 1.12), V(s * .55, 1.25, 1.21), V(s * .55, 1.52, 1.20), V(s * (C - .04), 1.50, 1.08)], .011, 4)
    v.block("iron", s * .52, s * .60, 1.27, 1.49, 1.19, 1.23)
    # orange step box and treads
    v.block("orange", s * .37, s * .54, .53, .70, .62, 1.00)
    v.block("orange", s * .40, s * .60, .42, .47, .60, 1.00)
    for x in (.46, .54):
        v.block("iron", s * (x - .012), s * (x + .012), .47, .477, .62, .98)
v.face("glass", [V(-C + .06, 1.24, .655), V(C - .06, 1.24, .655), V(C - .10, 1.50, .665), V(-C + .10, 1.50, .665)], V(0, 0, -1))
v.block("cream", -C + .05, C - .05, 1.22, 1.55, .66, .70, cells={})
v.face("glass", [V(-C + .03, 1.245, 1.146), V(C - .03, 1.245, 1.146), V(C - .06, 1.53, 1.05), V(-C + .06, 1.53, 1.05)], V(0, .4, 1))
v.beam("cream", V(0, 1.23, 1.158), V(0, 1.54, 1.055), .045, .03, up=(0, 0, 1))
for x in (-.19, .17):
    v.beam("steel", V(x, 1.25, 1.17), V(x + .15, 1.33, 1.14), .012, .012, up=(0, 0, 1))


def roof(y, w, z0, z1, cut=.05):
    return [V(x, y, z) for x, z in ((-w + cut, z0), (w - cut, z0), (w, z0 + cut), (w, z1 - cut), (w - cut, z1),
                                    (-w + cut, z1), (-w, z1 - cut), (-w, z0 + cut))]


levels = [roof(1.53, C, .63, 1.09), roof(1.59, C - .005, .635, 1.085), roof(1.63, C - .06, .68, 1.04)]
for a, b in zip(levels[:-1], levels[1:]):
    for i in range(8):
        q = [a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]]
        v.face("cream", q, sum(q) / 4 - V(0, 1.5, .86))
v.face("cream", levels[-1], V(0, 1, 0))
v.face("cream", levels[0], V(0, -1, 0))

# hood: a tapering nose with the owner panel over it
v.loft([(1.16, [(0, .66), (.31, .66), (.33, .72), (.33, 1.08), (.27, 1.19), (0, 1.23)]),
        (1.60, [(0, .60), (.23, .60), (.25, .66), (.25, .94), (.20, 1.02), (0, 1.055)])],
       ["iron", "cream", "cream", "blue", "blue"], caps=("cream", "cream"))
v.beam("blue", V(0, 1.232, 1.17), V(0, 1.058, 1.58), .022, .018)
for s in (1, -1):
    for k in range(5):
        z = 1.22 + k * .055
        v.block("grey", s * (.29 - k * .014), s * (.335 - k * .018), .86, .98, z, z + .018)

# yellow grille, lamps on the wings and the bumper
v.block("yellow", -.265, .265, .60, .99, 1.59, 1.65)
v.block("yellow", -.21, .21, .99, 1.035, 1.59, 1.645)
v.block("iron", -.20, .20, .66, .93, 1.645, 1.655)
for k in range(4):
    v.block("yellow", -.215, .215, .69 + k * .062, .715 + k * .062, 1.65, 1.668)
for s in (1, -1):
    v.block("cream", s * .26, s * .47, .66, .85, 1.42, 1.56)
    v.lathe(V(s * .37, .755, 1.56), (0, 0, 1), [(0, .09, None), (.035, .085, "yellow"), (.04, .062, "yellow"),
                                                (.03, .055, "steel"), (.045, 0, "lens")], 12)
    v.lathe(V(s * .41, .85, 1.50), (0, 1, 0), [(0, .03, None), (.025, .028, "orange"), (.04, 0, "orange")], 8)
    # front wings arching over the wheels
    arch = [(1.56, .66), (1.42, .73), (1.24, .76), (.96, .75), (.80, .64), (.70, .50)]
    for (z0, y0), (z1, y1) in zip(arch[:-1], arch[1:]):
        v.hexa("cream", [V(s * .26, y0, z0), V(s * .54, y0, z0), V(s * .54, y1, z1), V(s * .26, y1, z1)],
               [V(s * .26, y0 + .085, z0), V(s * .53, y0 + .055, z0), V(s * .53, y1 + .055, z1), V(s * .26, y1 + .085, z1)])
    v.beam("yellow", V(0, .55, 1.74), V(s * .46, .55, 1.74), .075, .12)
    v.beam("yellow", V(s * .46, .55, 1.74), V(s * .60, .55, 1.64), .075, .12)
    v.path("iron", [V(s * .17, .60, 1.77), V(s * .17, .59, 1.82), V(s * .17, .52, 1.82), V(s * .17, .52, 1.78)], .018, 5)
    v.block("iron", s * .18, s * .24, .48, .56, 1.45, 1.72)
v.block("iron", -.13, .13, .52, .575, 1.775, 1.782)

# yellow mudguards over the rear pair
for s in (1, -1):
    for zc in WZ[1:]:
        arch = [(zc + .36, .40), (zc + .27, .62), (zc + .12, .69), (zc - .12, .69), (zc - .27, .62), (zc - .36, .40)]
        for (z0, y0), (z1, y1) in zip(arch[:-1], arch[1:]):
            if abs(z0 - zc) > .29 and z0 < zc:
                continue
            v.hexa("yellow", [V(s * .30, y0, z0), V(s * .57, y0, z0), V(s * .57, y1, z1), V(s * .30, y1, z1)],
                   [V(s * .30, y0 + .05, z0), V(s * .57, y0 + .05, z0), V(s * .57, y1 + .05, z1), V(s * .30, y1 + .05, z1)])

# where the idling truck's exhaust puffs out (src/Ariel.Godot/Idle/TruckExhaust.cs); draws nothing
v.part("hull")
v.marker("puff_1", V(-.32, .40, -1.58))

for i, z in enumerate(WZ):
    for k, s in enumerate((1, -1)):
        v.wheel(f"wheel_{i * 2 + k}", V(s * .42, WR, z), WR, .21, treads=14, sides=16)



# the concept's nose is long: draw out everything ahead of the windscreen, carrying the front axle with it
def longer(z):
    return np.where(z > 1.0, 1.0 + (z - 1.0) * 1.28, z)


for name, surfaces in v.parts.items():
    for store in surfaces.values():
        if name.startswith("wheel_"):
            move = float(longer(v.pivots[name][2])) - v.pivots[name][2]
            store[0] = [p + (0, 0, move) for p in store[0]]
        else:
            store[0] = [np.column_stack([p[:, 0], p[:, 1], longer(p[:, 2])]) for p in store[0]]
for name, pivot in v.pivots.items():
    pivot[2] = float(longer(pivot[2]))
v.stretch(1.08, 1.10)
v.write(output("freight"))
