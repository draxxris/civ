"""The mobile SAM: a six-wheeled truck with a forward cab, a radar dish on a pedestal behind it, equipment boxes and a blue
tank amidships, and four square missile canisters raised over the cab on a tilting cradle."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_guns import Gun, V, fit, frame, panel_box, plate, truck_cab, unit  # noqa: E402


def pack(q):
    e = q["elev"]
    axis = V(0, math.sin(e), math.cos(e))
    side = V(1, 0, 0)
    up = V(0, math.cos(e), -math.sin(e))
    return V(0, q["fy"], q["fz"]), axis, side, up


def seen(q, cam):
    hx, r, cw, ch = q["hx"], q["r"], q["cw"], q["ch"]
    F, axis, side, up = pack(q)
    s = q["sp"]
    return [(V(hx, r, q["zf"]), (340, 703)), (V(hx, r, q["zm"]), (559, 567)), (V(hx, r, q["zr"]), (637, 519)),
            (V(hx, 0, q["zf"]), (335, 760)),
            (V(cw, ch, q["c1"]), (207, 580)), (V(-cw, ch, q["c1"]), (67, 500)), (V(cw, ch, q["c0"]), (317, 533)),
            (V(-cw, ch, q["c0"]), (187, 444)),
            (F - side * s + up * s, (467, 93)), (F + side * s + up * s, (565, 123)), (F - side * s - up * s, (419, 190)),
            (F + side * s - up * s, (510, 222))]


cam, q = fit(seen, {"hx": .45, "r": .2, "zf": .8, "zm": -.3, "zr": -.75, "cw": .42, "ch": .85, "c1": .95, "c0": .5,
                    "elev": .6, "fy": 1.4, "fz": -.2, "sp": .15}, yaw=216, pitch=37)

gun = Gun().plated(matched("mobile_sam", (0.936, 1.594, 2.205), "grey"))  # the built model's extents
hx, r, cw, ch = q["hx"], q["r"], q["cw"], q["ch"]
zf, zm, zr = q["zf"], q["zm"], q["zr"]
ww = r * .72


def zy(u, v, x):
    p = cam.x(u, v, x)
    return p[2], p[1]


# ------------------------------------------------------------ wheels
n = 0
for z in (zf, zm, zr):
    for s in (1, -1):
        centre = V(s * (hx - ww * .5), r, z)
        gun.part(f"wheel_{n}", centre)
        gun.truck_wheel(centre, (s, 0, 0), r, ww, hub="cream", treads=12, sides=14)
        n += 1
gun.part("hull")
for z in (zf, zm, zr):
    gun.cyl("iron", (-hx + ww, r, z), (hx - ww, r, z), .04, 8)

# ------------------------------------------------------------ chassis, fenders, deck
cab_front = q["c1"] + .07
cab_back = q["c0"]
sill_y = r + (ch - r) * .47
bottom = r + .03
end = zr - r - .05
for s in (-1, 1):
    gun.beam("iron", (s * cw * .45, r + .075, end + .05), (s * cw * .45, r + .075, cab_front - .08), .07, .11)


def cab_roof(back, front):
    """The blue roof as separate armour panels: three across and two deep, a hatch, a brow over the windscreen and a
    strip down each side above the windows."""
    half = cw * .955
    xs = (-half, -half * .40, half * .40, half)
    split_z = back + (front - back) * .52
    for x0, x1 in zip(xs[:-1], xs[1:]):
        for z0, z1 in ((back + .012, split_z), (split_z, front - .008)):
            plate(gun, "blue", [V(x0, ch + .008, z0), V(x1, ch + .008, z0), V(x1, ch + .008, z1), V(x0, ch + .008, z1)],
                  (0, 1, 0), width=.018, radius=.007)
    panel_box(gun, "blue", (0, ch + .026, split_z - .02), (half * .66, .024, (front - back) * .40),
              faces=("x", "-x", "y", "z", "-z"), width=.014, radius=.006)
    gun.slab("iron", (0, ch + .045, split_z - .02 - (front - back) * .12), (half * .24, .012, .018), bevel=.003)
    for a, b in ((-1, -1 / 3), (-1 / 3, 1 / 3), (1 / 3, 1)):
        plate(gun, "blue", [V(a * cw * .985, ch - .062, front + .006), V(b * cw * .985, ch - .062, front + .006),
                            V(b * cw * .95, ch - .002, front - .016), V(a * cw * .95, ch - .002, front - .016)],
              (0, .4, 1), width=.012, radius=.006)
    for s in (-1, 1):
        for z0, z1 in ((back + .03, split_z), (split_z, front - .03)):
            plate(gun, "blue", [V(s * (cw + .01), ch - .085, z0), V(s * (cw + .01), ch - .085, z1),
                                V(s * (cw * .968 + .008), ch - .006, z1), V(s * (cw * .968 + .008), ch - .006, z0)],
                  (s, .2, 0), width=.012, radius=.006)


truck_cab(gun, cw, cab_back, cab_front, bottom + .03, sill_y, ch, rake=.075, lamps=5, roof_fn=cab_roof)
fw = hx - cw * .55


def fender(z0, z1, y, s):
    """A flat guard over the wheels with sloped ends and a yellow lip."""
    x = s * (hx - ww * .55)
    pts = [(z0 - .07, y - .09), (z0 + .03, y), (z1 - .03, y), (z1 + .07, y - .09)]
    for (a, b), (c, d) in zip(pts[:-1], pts[1:]):
        gun.beam("white", (x, b, a), (x, d, c), ww * 1.2, .028)
        gun.beam("yellow", (s * (hx + ww * .06), b - .012, a), (s * (hx + ww * .06), d - .012, c), .022, .032)


fy_ = r * 2 + .045
for s in (-1, 1):
    fender(zf - r * .85, zf + r * .75, fy_, s)
    fender(zr - r * .85, zm + r * .85, fy_, s)
    gun.slab("orange", (s * (cw + .01), bottom + .02, cab_back + .08), (.05, .025, .12), bevel=.004)
    gun.slab("grey", (s * (cw + .01), bottom - .07, cab_back + .08), (.06, .02, .12), bevel=.004)
    # the marker lamp panel on the cab's rear quarter
    gun.slab("orange", (s * (cw + .008), sill_y - .08, cab_back + .07), (.016, .075, .06), bevel=.006)
deck = fy_ + .02
# rear bed
gun.slab("white", (0, deck - .045, (end + zm + r) / 2), (cw * 1.55, .09, zm + r - end), bevel=.012)
for s in (-1, 1):
    gun.beam("yellow", (s * cw * .80, deck + .005, end), (s * cw * .80, deck + .005, zm + r), .035, .035)
    gun.beam("white", (s * cw * .88, deck - .06, end + .02), (s * cw * .88, deck - .06, zm + r), .06, .10)
gun.slab("iron", (0, deck + .005, (end + zm + r) / 2), (cw * .8, .012, (zm + r - end) * .85), bevel=.003)
for x in (-.12, .12):
    gun.box("plank", (x, deck + .016, (end + zm) / 2 + .1), (.08, .012, (zm - end) * .9))
gun.slab("white", (0, deck - .1, end), (cw * 1.7, .12, .07), bevel=.016)
for s in (-1, 1):
    gun.slab("orange", (s * cw * .7, deck - .1, end - .04), (.09, .05, .02), bevel=.006)
    gun.slab("yellow", (s * cw * .86, deck - .15, end), (.05, .14, .06), bevel=.012)

# ------------------------------------------------------------ amidships: louvred generator, boxes, tank
mid0 = zm + r + .02
mid1 = cab_back - .02
length = mid1 - mid0
gen_z = mid1 - length * .24
top = sill_y + (ch - sill_y) * .98
gun.slab("white", (cw * .38, (deck - .02 + top) / 2, gen_z), (cw * 1.1, top - deck + .02, length * .42), bevel=.022)
x_face = cw * .38 + cw * .55
for k in range(6):
    gun.box("iron", (x_face + .004, deck + .05 + k * (top - deck - .11) / 5, gen_z), (.008, .02, length * .28))
for z in (gen_z - length * .21, gen_z + length * .21):
    for x in (-cw * .17, x_face):
        gun.beam("yellow", (x, deck - .03, z), (x, top, z), .026, .026, bevel=.004)
    gun.beam("yellow", (-cw * .17, top, z), (x_face, top, z), .026, .026, bevel=.004)
for x in (-cw * .17, x_face):
    gun.beam("yellow", (x, top, gen_z - length * .21), (x, top, gen_z + length * .21), .026, .026, bevel=.004)
gun.slab("white", (0, deck - .06, (mid0 + mid1) / 2), (cw * 1.6, .1, length), bevel=.016)
box_z = mid0 + length * .24
gun.slab("white", (cw * .45, deck + .055, box_z), (cw * .85, .13, length * .42), bevel=.016)
for k in (-.1, .1):
    gun.slab("grey", (cw * .885, deck + .055, box_z + k * length), (.012, .05, .025), bevel=.003)
gun.slab("yellow", (cw * .6, deck + .165, box_z + length * .05), (cw * .42, .09, length * .2), bevel=.018)
gun.slab("iron", (cw * .6, deck + .214, box_z + length * .05), (cw * .2, .012, .025), bevel=.003)
gun.slab("white", (-cw * .1, deck + .075, box_z), (cw * 1.05, .17, length * .34), bevel=.02)
gun.slab("yellow", (-cw * .1, deck + .165, box_z), (cw * 1.08, .022, length * .09), bevel=.006)
gun.slab("white", (-cw * .5, deck + .14, box_z + length * .16), (cw * .5, .1, length * .2), bevel=.016)
for s in (-1, 1):
    a, b = V(s * cw * .80, deck - .17, mid0 + .01), V(s * cw * .80, deck - .17, mid0 + length * .72)
    gun.slab("dark", (a + b) / 2, (cw * .36, .15, b[2] - a[2] - .01), bevel=.03)
    cuts = [a[2] + (b[2] - a[2]) * t for t in (0, 1 / 3, 2 / 3, 1)]
    for z0, z1 in zip(cuts[:-1], cuts[1:]):
        panel_box(gun, "blue", (a[0], a[1], (z0 + z1) / 2), (cw * .42, .17, z1 - z0),
                  faces=("x" if s > 0 else "-x", "y", "z", "-z"), width=.016, radius=.007)
    for z in cuts[1:-1]:
        gun.slab("yellow", (a[0], a[1], z), (cw * .455, .186, .024), bevel=.03)
    gun.cyl("cream", (s * cw * 1.02, deck - .12, b[2] - .05), (s * cw * 1.05, deck - .12, b[2] - .05), .022, 8)

# ------------------------------------------------------------ radar: a yawing pedestal and a dish
base = cam.above(267, 455, (0, 0, cab_back - .14))
base_z = cab_back - .15
base_y = top + .01
gun.cyl("white", (0, deck - .02, base_z), (0, base_y, base_z), .11, 10, .01)
gun.part("radar_0", (0, base_y, base_z))  # sweeps (src/Ariel.Godot/PartSpinner.cs)
gun.turned("white", (0, base_y, base_z), (0, 1, 0), [
    (0, 0.0), (0, .17), (.075, .16), (.08, .13), (.15, .10), (.17, .085), (.17, 0.0)], 18)
# the turntable's blue collar, in bolted segments
for k in range(10):
    t0, t1 = math.tau * k / 10, math.tau * (k + 1) / 10
    ring_ = [V(math.sin(t) * rad, base_y + y, base_z + math.cos(t) * rad) for t, y, rad in
             ((t0, .012, .188), (t1, .012, .188), (t1, .072, .178), (t0, .072, .178))]
    plate(gun, "blue", ring_, (math.sin((t0 + t1) / 2), .2, math.cos((t0 + t1) / 2)), width=.012, radius=.006,
          stud_step=2)
dish = cam.z(230, 325, base_z + .06)
dr = cam.px(dish, 90)
gun.turned("iron", (0, base_y + .16, base_z), (0, 1, 0), [(0, 0), (0, .05), (.07, .045), (.07, 0)], 8)
# the yoke: up behind the dish to its trunnion at the side
trunnion = V(dr * .98, dish[1] + .02, dish[2] - .09)
gun.beam("white", (.06, base_y + .14, base_z - .02), (trunnion[0] * .75, trunnion[1], trunnion[2] - .03), .085, .09, bevel=.02)
gun.beam("blue", (.14, base_y + .06, base_z - .02), (trunnion[0] * .72, (base_y + trunnion[1]) / 2, trunnion[2] - .03),
         .03, .04, bevel=.008)
gun.cyl("white", trunnion - V(.07, 0, 0), trunnion + V(.035, 0, 0), .07, 12, .014)
gun.ring("yellow", trunnion + V(.04, 0, 0), (1, 0, 0), .062, .02, .016, 12)
gun.cyl("blue", trunnion + V(.03, 0, 0), trunnion + V(.052, 0, 0), .044, 10, .01)
face = unit(V(.36, .34, 1.0))
back = dish - face * dr * .30
gun.beam("grey", trunnion - V(.07, 0, 0), back, .05, .05)
# the dish: a shallow bowl, grey behind, white in front, a feed on a stalk
gun.turned("grey", back, face, [(0, 0.0), (0, dr * .22), (dr * .04, dr * .5), (dr * .12, dr * .78), (dr * .26, dr * .99),
                                (dr * .31, dr * 1.02, "iron"), (dr * .34, dr * .97)], 24)
gun.turned("white", back, face, [(dr * .34, dr * .97), (dr * .22, dr * .76), (dr * .13, dr * .48), (dr * .09, dr * .2),
                                 (dr * .085, 0.0)], 24)
side_, up_, _ = frame(face)
for k in range(8):
    t = math.tau * k / 8
    out = side_ * math.cos(t) + up_ * math.sin(t)
    gun.tube("grey", [back + face * dr * .10 + out * dr * .08, back + face * dr * .145 + out * dr * .5,
                      back + face * dr * .235 + out * dr * .76, back + face * dr * .345 + out * dr * .955], .004, 3)
gun.cyl("cream", back + face * dr * .08, back + face * dr * .52, .022, 8)
gun.cyl("cream", back + face * dr * .50, back + face * dr * .60, .036, 8, .01)

# ------------------------------------------------------------ the launcher
F, axis, side, up = pack(q)
sp = q["sp"]
box = sp * 1.86
L = cam.px(F, 215)
centre = F - axis * L * .5
hinge = V(0, deck + .06, end + .14)
gun.part("launcher", hinge)


def octa(c, w, cut=.2):
    a = w / 2
    k = a - w * cut
    return [c + side * x + up * y for x, y in ((a, k), (k, a), (-k, a), (-a, k), (-a, -k), (-k, -a), (k, -a), (a, -k))]


def band(cell, t0, t1, w0, w1, at, caps=(False, False)):
    a, b = octa(at + axis * t0, w0), octa(at + axis * t1, w1)
    for i in range(8):
        j = (i + 1) % 8
        quad = [a[i], a[j], b[j], b[i]]
        gun.face(cell, quad, sum(quad) / 4 - (at + axis * (t0 + t1) / 2))
    for flag, ring, out in ((caps[0], a, -axis), (caps[1], b, axis)):
        if flag:
            gun.face(cell, ring, out)


n = 0
for sx in (-1, 1):
    for sy in (-1, 1):
        a = F + side * sx * sp + up * sy * sp
        band("white", -L, -.07, box * .9, box * .9, a, (True, False))
        band("yellow", -.10, -.055, box * 1.04, box * 1.04, a)
        for t in (-.10, -.055):
            o, i_ = octa(a + axis * t, box * 1.04), octa(a + axis * t, box * .9)
            for i in range(8):
                j = (i + 1) % 8
                gun.face("yellow", [o[i], o[j], i_[j], i_[i]], axis if t > -.08 else -axis)
        band("yellow", -L * .55, -L * .55 + .045, box * .99, box * .99, a, (True, True))
        band("yellow", -L + .01, -L + .06, box * .99, box * .99, a, (True, True))
        # the mouth: a thick pale lip round a dark bore with a rusty lining
        band("white", -.055, 0, box * .98, box * .92, a)
        outer, inner, deep = octa(a, box * .92), octa(a, box * .62, .12), octa(a - axis * .05, box * .58, .1)
        floor = octa(a - axis * .22, box * .52, .1)
        for i in range(8):
            j = (i + 1) % 8
            gun.face("cream", [outer[i], outer[j], inner[j], inner[i]], axis)
            for cell, p, r_ in (("orange", inner, deep), ("dark", deep, floor)):
                quad = [p[i], p[j], r_[j], r_[i]]
                gun.face(cell, quad, a - sum(quad) / 4 + axis * ((sum(quad) / 4 - a) @ axis))
        gun.face("dark", floor, axis)
        gun.marker(f"muzzle_{n}", a)
        n += 1
    # side ribs
    for k in (.30, .72):
        gun.beam("grey", a - axis * L * k + side * sx * box * .47 - up * sp * 1.5,
                 a - axis * L * k + side * sx * box * .47 - up * sp * .5, .016, .05, up=axis, bevel=.004)
# the cradle under the pack
under = F - axis * L * .55 - up * (sp + box * .5 + .02)
for sx in (-1, 1):
    x = side * sx * sp * 1.25
    a, b = F - axis * L * .96 - up * (sp + box * .52), F - axis * .12 - up * (sp + box * .52)
    gun.beam("yellow", a + x * 1.3, b + x * 1.3, .05, .045, up=up)
    gun.beam("grey", a + x, b + x, .06, .05, up=up)
    low = V(sx * cw * .5, deck + .03, hinge[2] + .06)
    mid_pt = under + x * .9 - axis * .02
    gun.beam("grey", low, a + x + axis * .08, .05, .06)
    gun.beam("grey", V(sx * cw * .5, deck + .03, hinge[2] + .46), mid_pt, .05, .05)
    gun.cyl("iron", low - V(.035, 0, 0), low + V(.035, 0, 0), .05, 10, .008)
    gun.cyl("grey", mid_pt - V(.03, 0, 0), mid_pt + V(.03, 0, 0), .04, 8, .006)
gun.cyl("grey", under - side * sp * 1.4, under + side * sp * 1.4, .032, 10)
gun.cyl("iron", (-cw * .6, hinge[1], hinge[2] + .06), (cw * .6, hinge[1], hinge[2] + .06), .04, 10)
for t in (.08, .5, .9):
    a = F - axis * L * t - up * (sp + box * .5)
    gun.beam("grey", a - side * sp * 1.9, a + side * sp * 1.9, .045, .04, up=up)

# where the idling truck's exhaust puffs out (src/Ariel.Godot/Idle/TruckExhaust.cs); draws nothing
gun.part("hull")
gun.marker("puff_1", (-cw * .5, deck - .17, end - .05))

gun.finish("mobile_sam", cam)
