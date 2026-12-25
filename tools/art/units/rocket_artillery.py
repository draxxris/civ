"""The rocket artillery: a six-wheeled truck with a forward cab, orange stowage and fuel tanks, and a raised launcher of
eighteen red-nosed rockets in three rows on two hydraulic rams, with stabiliser jacks."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_guns  # noqa: E402
from panel_plates import matched, plate  # noqa: E402
from kit_guns import Gun, V, fit, frame, truck_cab, unit  # noqa: E402

kit_guns.THIN = .051


def rack(q):
    e = q["elev"]
    axis = V(0, math.sin(e), math.cos(e))
    up = V(0, math.cos(e), -math.sin(e))
    return V(0, q["fy"], q["fz"]), axis, V(1, 0, 0), up


def seen(q, cam):
    hx, r, cw, ch = q["hx"], q["r"], q["cw"], q["ch"]
    F, axis, side, up = rack(q)
    w, h, L = q["sw"], q["sh"], q["len"]
    return [(V(hx, r, q["zf"]), (351, 669)), (V(hx, r, q["zm"]), (589, 500)), (V(hx, r, q["zr"]), (669, 451)),
            (V(hx, 0, q["zf"]), (336, 722)),
            (V(cw, ch, q["c1"]), (244, 527)), (V(-cw, ch, q["c1"]), (91, 437)), (V(cw, ch, q["c0"]), (357, 462)),
            (V(-cw, ch, q["c0"]), (210, 374)),
            (F - side * w + up * h, (357, 94)), (F + side * w + up * h, (521, 162)), (F - side * w - up * h, (331, 173)),
            (F + side * w - up * h, (493, 243)), (F + side * w - up * h - axis * L, (714, 299)),
            (F + side * w + up * h - axis * L, (748, 211))]


cam, q = fit(seen, {"hx": .45, "r": .2, "zf": .8, "zm": -.3, "zr": -.75, "cw": .4, "ch": .85, "c1": 1.0, "c0": .55,
                    "elev": .25, "fy": 1.35, "fz": .1, "sw": .35, "sh": .13, "len": 1.2}, yaw=216, pitch=37)

gun = Gun().plated(matched("rocket_artillery", (0.956, 1.461, 2.376), "grey"))  # the built model's extents
hx, r, cw, ch = q["hx"], q["r"], q["cw"], q["ch"]
zf, zm, zr = q["zf"], q["zm"], q["zr"]
ww = r * .72

# ------------------------------------------------------------ wheels
n = 0
for z in (zf, zm, zr):
    for s in (1, -1):
        centre = V(s * (hx - ww * .5), r, z)
        gun.part(f"wheel_{n}", centre)
        gun.truck_wheel(centre, (s, 0, 0), r, ww, hub="grey", treads=10, sides=14)
        n += 1
gun.part("hull")
for z in (zf, zm, zr):
    gun.cyl("iron", (-hx + ww, r, z), (hx - ww, r, z), .04, 8)

# ------------------------------------------------------------ cab and chassis
cab_front, cab_back = q["c1"] + .06, q["c0"]
sill_y = r + (ch - r) * .46
bottom = r + .03
end = zr - r - .04
deck = r * 2 + .06
truck_cab(gun, cw, cab_back, cab_front, bottom + .03, sill_y, ch, door="blue", roof_mid="cream", rake=.07, lamps=2, paint="cream")
for k in (-.12, .0, .12):
    gun.cyl("orange", (k * cw, ch + .02, cab_back + (cab_front - cab_back) * .68),
            (k * cw, ch + .05, cab_back + (cab_front - cab_back) * .68), .015, 6, .005)
gun.tube("grey", [V(-cw * .86, ch, cab_front - .16), V(-cw * .88, ch + .3, cab_front - .17)], .008, 4)
gun.cyl("blue", (-cw * .88, ch + .29, cab_front - .17), (-cw * .88, ch + .33, cab_front - .17), .016, 6, .005)
gun.tube("grey", [V(cw * .8, ch, cab_front - .12), V(cw * .82, ch + .2, cab_front - .13)], .006, 3)
for s in (-1, 1):
    gun.beam("iron", (s * cw * .42, r + .075, end + .05), (s * cw * .42, r + .075, cab_front - .08), .07, .11)


def fender(z0, z1, y, s, lip):
    x = s * (hx - ww * .55)
    pts = [(z0 - .06, y - .09), (z0 + .04, y), (z1 - .04, y), (z1 + .06, y - .09)]
    for (a, b), (c, d) in zip(pts[:-1], pts[1:]):
        gun.beam("cream", (x, b, a), (x, d, c), ww * 1.2, .028)
        gun.beam(lip, (s * (hx + ww * .06), b - .012, a), (s * (hx + ww * .06), d - .012, c), .022, .028)
    # one riveted panel along the flat top of the wheel well
    half, top, low, high = ww * .6 - .008, y + .0145, z0 + .05, z1 - .05
    plate(gun, "cream", [V(x - half, top, low), V(x + half, top, low), V(x + half, top, high), V(x - half, top, high)],
          (0, 1, 0), grain=gun.look.grain, **gun.look.skin)


for s in (-1, 1):
    fender(zf - r * .85, zf + r * .75, r * 2 + .012, s, "white")
    fender(zr - r * .85, zm + r * .85, r * 2 + .06, s, "cream")
# the long girders of the bed, open between
for s in (-1, 1):
    gun.beam("cream", (s * cw * .72, deck, end), (s * cw * .72, deck, cab_back - .03), .10, .09, bevel=.012)
    gun.beam("cream", (s * cw * .42, deck - .11, end), (s * cw * .42, deck - .11, cab_back - .03), .06, .09)
    gun.beam("yellow", (s * cw * .8, deck - .07, zm + .03), (s * cw * .8, deck + .02, zm - (zm - end) * .6), .03, .035)
for z in np.linspace(end + .04, cab_back - .2, 5):
    gun.beam("grey", (-cw * .72, deck - .03, z), (cw * .72, deck - .03, z), .07, .045)
gun.slab("iron", (0, deck - .14, (end + cab_back) / 2), (cw * .66, .05, cab_back - end - .1), bevel=.012)
gun.slab("cream", (-cw * .42, deck + .05, cab_back - .3), (cw * .4, .07, .34), bevel=.012)
# the yellow frame and hose reel behind the cab
for s in (-1, 1):
    gun.beam("yellow", (s * cw * .75, deck, cab_back - .06), (s * cw * .75, ch - .08, cab_back - .08), .045, .045)
    gun.beam("yellow", (s * cw * .75, ch - .08, cab_back - .08), (s * cw * .75, deck, cab_back - .3), .04, .04)
gun.beam("yellow", (-cw * .77, ch - .08, cab_back - .08), (cw * .77, ch - .08, cab_back - .08), .045, .045)
gun.cyl("cream", (-cw * .55, deck + .11, cab_back - .11), (cw * .55, deck + .11, cab_back - .11), .09, 12, .015)
for x in (-.3, .3):
    gun.ring("yellow", (x * cw, deck + .11, cab_back - .11), (1, 0, 0), .098, .02, .04, 12)
gun.slab("orange", (-cw * .5, ch - .03, cab_back - .1), (cw * .6, .07, .16), bevel=.018)
gun.cyl("dark", (cw * .72, deck - .1, cab_back - .03), (cw * .72, ch - .06, cab_back - .03), .04, 8, .01)

# ------------------------------------------------------------ side stowage: orange boxes, tanks, jack legs
mid0, mid1 = zm + r + .03, cab_back - .04
length = mid1 - mid0
for s in (-1, 1):
    gun.slab("cream", (s * cw * .85, deck - .055, mid0 + length * .45), (cw * .62, .045, length * .92), bevel=.01)
    z = mid1 - length * .24
    for k in (-.11, .11):
        gun.slab("orange", (s * cw * .9, deck + .04, z + k * length), (cw * .48, .14, length * .21), bevel=.022)
    for k in (-.22, 0, .22):
        gun.box("yellow", (s * cw * .9, deck + .04, z + k * length * 1.0), (cw * .5, .145, .018))
    for k in (.06, .13, .2, .27):
        gun.box("grey", (s * (cw * 1.06), deck - .03 + .01, mid0 + length * k), (.04, .02, .022))
    for k0, k1, cell in ((.02, .46, "orange"), (.48, .70, "iron")):
        a, b = mid0 + length * k0, mid0 + length * k1
        gun.slab(cell, (s * cw * .86, deck - .18, (a + b) / 2), (cw * .42, .17, b - a), bevel=.04)
        for t in (.22, .78):
            gun.slab("grey", (s * cw * .86, deck - .18, a + (b - a) * t), (cw * .44, .182, .025), bevel=.04)
    for jz, top in ((mid1 - length * .2, deck - .04), (end - .0, deck + .12)):
        x = s * (cw * 1.14 if jz > 0 else cw * 1.0)
        gun.beam("iron", (x * .7, deck - .1, jz), (x, deck - .1, jz), .05, .05)
        gun.cyl("iron", (x, r * .8, jz), (x, top, jz), .035, 8, .008)
        gun.cyl("grey", (x, .02, jz), (x, r * .85, jz), .018, 6)
        gun.cyl("dark", (x, 0, jz), (x, .028, jz), .06, 10, .008)
        gun.cyl("orange", (x, top - .06, jz), (x, top - .025, jz), .042, 8, .006)
    gun.slab("orange", (s * cw * .7, deck - .1, end - .045), (.09, .05, .025), bevel=.006)
gun.slab("cream", (0, deck - .1, end), (cw * 1.7, .11, .07), bevel=.016)

# ------------------------------------------------------------ the launcher and its rockets
F, axis, side, up = rack(q)
w, h, L = q["sw"], q["sh"], q["len"]
hinge = V(0, deck + .1, end + .16)
gun.part("launcher", hinge)
R = min(h * .33, w / 6.2)
col = w * 2 / 5 * 1.0
k_ = 0
for row in range(3):
    for i in range(6):
        nose = F + side * (-w + col * i) + up * (h - h * row)
        a = nose - axis * L * .98
        length_ = L * .98
        nl = L * .17
        gun.turned("white", a, axis, [(0, 0.0, "dark"), (0, R * .85, "white"), (length_ - nl - .02, R * .85, "grey"),
                                      (length_ - nl, R * .98, "red"), (length_ - nl * .45, R * .86, "red"),
                                      (length_, 0.0)], 7)
        for t in (math.pi / 4, 3 * math.pi / 4, -math.pi / 4, -3 * math.pi / 4):
            out = side * math.cos(t) + up * math.sin(t)
            for t0, t1, span in ((.01, .17, 2.0), (.36, .46, 1.6)):
                if span < 1.8 and row != 0 and i != 5:
                    continue
                q_ = [a + axis * L * t0 + out * R * .8, a + axis * L * t1 + out * R * .8,
                      a + axis * L * (t0 + (t1 - t0) * .45) + out * R * span, a + axis * L * t0 + out * R * span]
                normal = np.cross(axis, out)
                gun.face("grey", q_, normal)
                gun.face("grey", q_, -normal)
        gun.marker(f"muzzle_{k_}", nose)
        k_ += 1
# rails under each row, with yellow clamps
for row in range(3):
    base = F + up * (h - h * row - R * 1.15)
    for t in (.30, .66, .95):
        gun.beam("yellow", base - axis * L * t - side * (w + R), base - axis * L * t + side * (w + R), R * .9, R * .7, up=up)
    for i in range(6):
        x = side * (-w + col * i)
        gun.beam("grey", base + x - axis * L * .96, base + x - axis * L * .22, R * .8, R * .45, up=up, bevel=.003)
# the yellow end plate and side arms
for s in (-1, 1):
    x = side * s * (w + R * 1.5)
    a = F - axis * L * 1.02 - up * (h + R * 1.6) + x
    b = F - axis * L * 1.02 + up * (h + R * 1.3) + x
    gun.beam("yellow", a, b, .045, .05, up=axis)
    gun.beam("yellow", a, F - axis * L * .42 - up * (h + R * 1.8) + x, .05, .07, up=up)
    gun.beam("cream", F - axis * L * .9 - up * (h + R * 2.6) + x * .8, F - axis * L * .25 - up * (h + R * 2.2) + x * .8, .05,
             .06, up=up)
for d in (-h - R * 1.6, h + R * 1.3):
    gun.beam("yellow", F - axis * L * 1.02 + up * d - side * (w + R * 1.7), F - axis * L * 1.02 + up * d + side * (w + R * 1.7),
             .045, .045, up=up)
for s in (-1, 1):
    x = s * cw * .5
    pivot = V(x, hinge[1], hinge[2])
    under = F - axis * L * .78 - up * (h + R * 2.6) + V(x, 0, 0)
    gun.beam("cream", pivot, under, .06, .07)
    # the hydraulic ram: sleeve and bright rod
    low = V(x, deck + .05, hinge[2] + (cab_back - hinge[2]) * .46)
    high = F - axis * L * .36 - up * (h + R * 2.0) + V(x, 0, 0)
    gun.cyl("grey", low, low + (high - low) * .62, .046, 8, .008)
    gun.cyl("white", low + (high - low) * .55, high, .022, 8)
    gun.cyl("iron", low - V(.05, 0, 0), low + V(.05, 0, 0), .045, 8, .008)
gun.cyl("iron", (-cw * .68, hinge[1], hinge[2]), (cw * .68, hinge[1], hinge[2]), .045, 10)
gun.cyl("grey", (-cw * .62, deck + .05, hinge[2] + (cab_back - hinge[2]) * .46),
        (cw * .62, deck + .05, hinge[2] + (cab_back - hinge[2]) * .46), .038, 10)

gun.finish("rocket_artillery", cam)
