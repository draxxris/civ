"""A despatch motorcycle: fat knobbed tyres, owner-colour tank, headlamp shield, saddle, panniers and a slung rifle."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output, unit  # noqa: E402

v = Vehicle()
v.part("hull")
v.plated(matched("motorcycle", (1.422, 1.988, 3.783), "grey"), flush=True)  # the built model's extents
R, ZF, ZR = 0.55, 1.12, -1.10


def plate(cell, pts, th):
    v.slab(cell, pts, th)


def guard(zc, radius, angles, half, cell="cream", edge="yellow", thick=.05):
    """A mudguard round the wheel at zc; angles in degrees from straight up, positive forward."""
    pts = [(zc + radius * math.sin(math.radians(a)), R + radius * math.cos(math.radians(a)), a) for a in angles]
    for (z0, y0, a0), (z1, y1, a1) in zip(pts[:-1], pts[1:]):
        n0 = V(0, math.cos(math.radians(a0)), math.sin(math.radians(a0)))
        n1 = V(0, math.cos(math.radians(a1)), math.sin(math.radians(a1)))
        inner, outer = half * .62, half
        ring0 = [V(-outer, y0, z0) - n0 * .07, V(-inner, y0, z0) + n0 * thick, V(inner, y0, z0) + n0 * thick,
                 V(outer, y0, z0) - n0 * .07]
        ring1 = [V(-outer, y1, z1) - n1 * .07, V(-inner, y1, z1) + n1 * thick, V(inner, y1, z1) + n1 * thick,
                 V(outer, y1, z1) - n1 * .07]
        for k in range(3):
            v.face(cell, [ring0[k], ring0[k + 1], ring1[k + 1], ring1[k]], (n0 + n1) / 2 + V((k - 1) * .6, 0, 0))
            v.face(cell, [ring0[k] - n0 * .025, ring0[k + 1] - n0 * .025, ring1[k + 1] - n1 * .025, ring1[k] - n1 * .025],
                   -(n0 + n1) / 2)
        for k in (0, 3):
            v.rod(edge, ring0[k], ring1[k], .024, 5)


# front and rear guards
guard(ZF, .63, [-72, -50, -28, -6, 16, 38], .25)
guard(ZR, .64, [-92, -68, -44, -20, 4, 28, 52, 72], .27)
v.block("red", -.07, .07, .60, .70, -1.80, -1.72)
v.block("iron", -.09, .09, .57, .73, -1.74, -1.66)

# frame: rails, cradle, headstock and swing arm
for s in (1, -1):
    v.path("iron", [V(s * .10, 1.55, .68), V(s * .15, 1.06, -.10), V(s * .24, .95, -.80), V(s * .24, .92, -1.55)], .035, 6)
    v.path("iron", [V(s * .08, 1.42, .72), V(s * .17, .72, .66), V(s * .17, .34, .36), V(s * .17, .36, -.42),
                    V(s * .14, 1.08, -.14)], .038, 6)
    v.rod("iron", V(s * .23, R, ZR), V(s * .15, .52, -.25), .05, 6)
    v.rod("iron", V(s * .23, R, ZR), V(s * .23, .95, -.80), .032, 6)
v.beam("iron", V(0, 1.42, .72), V(0, 1.68, .62), .14, .14)

# fork legs, yellow collars and the guard stays
for s in (1, -1):
    top, axle = V(s * .235, 1.70, .63), V(s * .235, R, ZF)
    d = axle - top
    v.rod("iron", top, top + d * .56, .068, 8)
    v.rod("yellow", top + d * .38, top + d * .47, .084, 8)
    v.rod("steel", top + d * .56, axle, .046, 8)
    v.rod("iron", axle + V(-.03, 0, 0), axle + V(.03, 0, 0), .10, 10)
    v.rod("grey", V(s * .26, R, ZF), V(s * .25, 1.11, 1.45), .022, 5)
v.block("iron", -.24, .24, 1.60, 1.68, .56, .72)

# handlebar, grips and levers
before = {m: len(st[0]) for m, st in v.parts["hull"].items()}
bar = [V(-.34, 1.78, .50), V(-.25, 1.76, .60), V(-.13, 1.88, .66), V(.13, 1.88, .66), V(.25, 1.76, .60), V(.34, 1.78, .50)]
v.path("steel", bar, .034, 6)
for s in (1, -1):
    v.rod("dark", V(s * .33, 1.78, .50), V(s * .60, 1.78, .46), .055, 8)
    v.rod("iron", V(s * .33, 1.78, .50), V(s * .37, 1.78, .495), .072, 8)
    v.path("grey", [V(s * .33, 1.80, .55), V(s * .44, 1.80, .66), V(s * .60, 1.76, .62)], .015, 5)
    v.path("dark", [V(s * .28, 1.77, .58), V(s * .20, 1.62, .75), V(s * .12, 1.30, .80)], .010, 4)

# raise the bar just added
for m, st in v.parts["hull"].items():
    for i in range(before.get(m, 0), len(st[0])):
        st[0][i] = st[0][i] + (0, .08, 0)
v.rod("iron", V(0, 1.66, .64), V(0, 1.95, .66), .05, 8)

# headlamp shield: one pale plate from above the lamp down over the front tyre, rimmed in yellow
outline = [  # (half width, y, z) from the top down
    (.20, 1.90, .88), (.29, 1.80, .91), (.30, 1.45, 1.10), (.20, 1.29, 1.27), (.22, 1.20, 1.55), (.17, 1.11, 1.72)]
for (w0, y0, z0), (w1, y1, z1) in zip(outline[:-1], outline[1:]):
    q = [V(-w0, y0, z0), V(w0, y0, z0), V(w1, y1, z1), V(-w1, y1, z1)]
    out = unit(V(0, z1 - z0, y0 - y1))
    v.slab("cream", q, out * -.05)
    for s in (1, -1):
        v.rod("yellow", V(s * w0, y0, z0), V(s * w1, y1, z1), .033, 6)
for w, y, z in (outline[0], outline[-1]):
    v.rod("yellow", V(-w, y, z), V(w, y, z), .033, 6)
for s in (1, -1):
    v.rod("red", V(s * .22, 1.76, .93), V(s * .22, 1.775, .965), .022, 6)
v.lathe(V(0, 1.52, 1.06), (0, 0, 1), [(0, .14, None), (.10, .19, "yellow"), (.20, .215, "orange"), (.27, .21, "yellow"),
                                      (.28, .165, "yellow"), (.27, .15, "steel"), (.31, 0, "lens")], 14)

# tank: a rounded owner-colour drop with yellow straps, cap and knee pads


def tank_ring(low, mid, top, half):
    half, top = half * 1.14, top + .03
    return [(0, low), (half * .6, low), (half, low + .10), (half * 1.02, mid), (half * .72, top - .05), (0, top)]


tank = [(-.16, tank_ring(1.24, 1.30, 1.40, .10)), (.00, tank_ring(1.14, 1.32, 1.50, .23)),
        (.24, tank_ring(1.11, 1.36, 1.59, .29)), (.46, tank_ring(1.14, 1.40, 1.62, .27)),
        (.63, tank_ring(1.24, 1.44, 1.59, .17))]
v.loft(tank, ["blue"] * 5, caps=("blue", "blue"))


def strap(z):
    for (z0, r0), (z1, r1) in zip(tank[:-1], tank[1:]):
        if z0 <= z <= z1:
            f = (z - z0) / (z1 - z0)
            ring = [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f) for a, b in zip(r0, r1)]
            pts = [V(x * 1.04, y, z) for x, y in ring[1:]] + [V(-x * 1.04, y, z) for x, y in ring[1:-1][::-1]]
            v.path("yellow", pts, .018, 4)


strap(.33)
for s in (1, -1):
    v.path("yellow", [V(s * .12, 1.33, -.13), V(s * .275, 1.33, .02), V(s * .35, 1.35, .24), V(s * .33, 1.38, .46),
                      V(s * .21, 1.43, .63)], .018, 4)
    v.block("iron", s * .28, s * .36, 1.30, 1.45, .01, .22)
    v.block("orange", s * .29, s * .33, 1.19, 1.30, .31, .36)
v.lathe(V(0, 1.625, .32), (0, 1, 0), [(0, .11, None), (.035, .105, "yellow"), (.04, .06, "cream"), (.05, 0, "orange")], 10)

# saddle: broad behind, a narrow nose, on a spring
seat = [(-.80, 1.45, .17, .07), (-.70, 1.47, .29, .10), (-.48, 1.42, .28, .11), (-.30, 1.37, .15, .09),
        (-.10, 1.40, .07, .07)]
v.loft([(z, [(0, y - d), (w * .8, y - d), (w, y - d * .4), (w * .92, y + .02), (w * .5, y + .045), (0, y + .035)])
        for z, y, w, d in seat], ["wood"] * 5, caps=("wood", "wood"))
v.rod("iron", V(0, 1.10, -.50), V(0, 1.33, -.52), .05, 8)
v.block("wood", -.17, .17, .92, 1.17, -.42, -.16)

# panniers on racks
for s in (1, -1):
    x0, x1 = s * .30, s * .66
    v.rod("iron", V(s * .22, .96, -.55), V(s * .32, .96, -1.25), .035, 6)
    v.block("cream", x0, x1, .74, 1.10, -1.72, -1.05)
    v.block("orange", s * .29, s * .675, 1.08, 1.23, -1.735, -1.035)
    v.block("cream", s * .33, s * .63, 1.23, 1.245, -1.70, -1.07)
    for y in (.74, 1.08):
        v.block("yellow", s * .29, s * .683, y - .02, y + .02, -1.745, -1.025)
    for z in (-1.60, -1.19):
        v.block("yellow", s * .285, s * .692, .73, 1.255, z - .035, z + .035)
        for y in (.82, 1.00, 1.14):
            v.box("steel", V(s * .695, y, z), (.014, .032, .032), skip=((0, -s),))

# engine: crankcase, two finned barrels in a vee, side covers
v.hexa("iron", [V(-.22, .42, -.22), V(.22, .42, -.22), V(.22, .42, .42), V(-.22, .42, .42)],
       [V(-.22, .82, -.34), V(.22, .82, -.34), V(.22, .82, .50), V(-.22, .82, .50)])
for base, tip in ((V(0, .74, .25), V(0, 1.14, .56)), (V(0, .76, -.02), V(0, 1.21, -.14))):
    d = unit(tip - base)
    v.rod("iron", base, tip, .12, 10)
    for k in range(6):
        c = base + d * (.11 + k * .058)
        v.lathe(c, d, [(0, .11, None), (0, .215, "steel"), (.022, .215, "steel"), (.022, .11, "steel")], 10)
    v.rod("steel", tip, tip + d * .06, .11, 10)
for s in (1, -1):
    v.lathe(V(s * .22, .66, .20), (s, 0, 0), [(0, .23, None), (.07, .22, "steel"), (.08, .15, "iron"), (.12, .135, "steel"),
                                             (.13, .05, "grey"), (.15, 0, "steel")], 14)
    v.block("steel", s * .22, s * .30, .52, .80, -.30, .06)
    for k in range(4):
        v.block("grey", s * .30, s * .325, .55 + k * .065, .575 + k * .065, -.20, .00)
    v.rod("iron", V(s * .2, .40, .02), V(s * .40, .40, .02), .045, 8)
v.path("grey", [V(-.33, .82, -.20), V(-.36, 1.02, -.34)], .022, 6)
v.lathe(V(-.36, 1.02, -.34), (1, 0, 0), [(-.04, 0, None), (-.04, .04, "grey"), (.04, .04, "grey"), (.04, 0, "grey")], 8)

# exhaust down from the front barrel and aft into the silencer (right side)
v.path("grey", [V(-.12, 1.02, .60), V(-.30, .97, .72), V(-.38, .80, .76), V(-.41, .55, .68), V(-.42, .43, .48),
                V(-.43, .45, .10), V(-.45, .56, -.70)], .072, 8)
v.path("grey", [V(-.45, .56, -.68), V(-.46, .59, -.90)], .095, 10)
v.path("grey", [V(-.46, .59, -.90), V(-.47, .68, -1.86)], .13, 10)
v.rod("dark", V(-.47, .68, -1.86), V(-.47, .684, -1.90), .09, 10)

# side stand
v.rod("grey", V(-.20, .50, -.02), V(-.62, .04, -.36), .033, 6)
v.block("grey", -.72, -.56, 0.0, .04, -.45, -.30)

# rifle slung down the right of the fork: stock up and aft, muzzle down and forward
a, b = V(-.37, 1.20, .60), V(-.47, .17, 1.82)
d = unit(b - a)


def at(t):
    return a + d * t


side = V(-1, 0, 0)
v.beam("wood", at(.00), at(.42), .07, .15, up=(0, 1, .8))
v.beam("wood", at(.40), at(.72), .07, .09, up=(0, 1, .8))
v.beam("iron", at(.62), at(.98), .085, .14, up=(0, 1, .8))
v.beam("wood", at(.94), at(1.38), .09, .12, up=(0, 1, .8))
for t in (1.05, 1.32):
    v.beam("orange", at(t), at(t + .04), .105, .135, up=(0, 1, .8))
v.rod("iron", at(1.36), at(1.62), .028, 6)
v.beam("iron", at(1.55), at(1.60) + V(0, .06, .05), .025, .025)
v.beam("iron", at(-.02), at(-.14), .03, .05)
v.marker("muzzle_1", at(1.625))

for i, z in enumerate((ZF, ZR)):
    v.wheel(f"wheel_{i}", V(0, R, z), R, .40, hub="iron", rim="iron", treads=18, sides=20, dish=.6)

v.write(output("motorcycle"))
