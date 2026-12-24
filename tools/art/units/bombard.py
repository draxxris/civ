"""The bombard: a great wrought-iron gun lashed on a timber sledge, its stepped cheeks on two upturned runners, a bound
timber recoil block behind the breech and a blue cloth hung on the tail rail."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
import kit_guns  # noqa: E402
from kit_guns import Gun, V, fit, frame, unit  # noqa: E402

# weathered oak and black iron
shipkit.CELLS["wood"] = (*shipkit.CELLS["wood"][:2], (146, 98, 52), "grain")
shipkit.CELLS["plank"] = (*shipkit.CELLS["plank"][:2], (188, 134, 74), "grain")  # worn, paler end grain
shipkit.CELLS["iron"] = (*shipkit.CELLS["iron"][:2], (82, 80, 82), "metal")


def seen(q, cam):
    a, hr, z0, z1 = q["a"], q["hr"], q["z0"], q["z1"]
    w, hp, p0, p1 = q["w"], q["hp"], q["p0"], q["p1"]
    return [(V(-a, 0, z0), (191, 752)), (V(-a, hr, z0), (168, 716)), (V(a, hr, z0), (16, 586)),
            (V(-a, hr * 1.4, z1), (724, 441)), (V(-a, hr, q["b0"]), (292, 663)), (V(-a, hr, q["b1"]), (628, 486)),
            (V(w, hp, p0), (103, 376)), (V(-w, hp, p0), (196, 429)), (V(-w, hp, p1), (243, 416)), (V(w, hp, p1), (150, 358)),
            (V(q["f"], q["hf"], q["fz"]), (36, 437)), (V(-q["f"], q["hf"], q["fz"]), (236, 588))]


cam, q = fit(seen, {"a": .45, "hr": .14, "z0": -1.1, "z1": 1.1, "b0": -.8, "b1": .7, "w": .15, "hp": .65, "p0": -.75,
                    "p1": -.55, "f": .4, "hf": .45, "fz": -.95}, yaw=40, pitch=33)

gun = Gun()
a, hr, z0, z1 = q["a"], q["hr"], q["z0"], q["z1"]
w, hp, p0, p1 = q["w"], q["hp"], q["p0"], q["p1"]
f, hf, fz = q["f"], q["hf"], q["fz"]


def px(n, at=(-.3, .3, 0)):
    return cam.px(at, n)


beam_w = px(40)


def strap(centre, size, axes=None):
    gun.slab("iron", centre, size, axes, bevel=.006)


def lash(centre, axis, radius, turns=3, gap=None, sides=10):
    """Rope wound round a timber."""
    side, top, d = frame(axis)
    gap = gap or px(9)
    for k in range(turns):
        c = np.asarray(centre, float) + d * (k - (turns - 1) / 2) * gap
        pts = [c + (side * math.cos(t) + top * math.sin(t)) * radius for t in np.linspace(0, math.tau, sides + 1)]
        gun.tube("rope", pts, px(5), 4)


# ------------------------------------------------------------ the runners
for s in (-1, 1):
    x = s * a
    tip = px(34)
    profile = [(z0 - px(4), tip * .9), (z0 + px(18), 0), (z1 - px(48), 0), (z1 + px(6), hr * .8), (z1 - px(2), hr * 1.45),
               (z1 - px(58), hr), (z0 + px(20), hr), (z0 - px(8), hr * .72)]
    gun.side_plate("wood", profile, x - beam_w / 2, x + beam_w / 2)
    for y in (hr * .34, hr * .68):
        gun.box("dark", (x + s * beam_w * .505, y, (z0 + z1) / 2), (.002, .004, (z1 - z0) * .84))
    for z in (q["b0"], q["b1"]):
        strap((x, hr * .52, z), (beam_w * 1.12, hr * 1.08, px(30)))
        gun.rivets("grey", [V(x, hr * 1.07, z + dz) for dz in (-px(8), px(8))], (0, 1, 0), px(5))
        gun.rivets("grey", [V(x + s * beam_w * .56, y, z) for y in (hr * .3, hr * .75)], (s, 0, 0), px(5))
    hook = V(x + s * beam_w * .56, hr * .8, (q["b0"] + q["b1"]) * .5)
    gun.slab("iron", hook, (.02, px(24), px(20)), bevel=.004)
    gun.loop("iron", hook + V(s * .012, -px(12), 0), (1, 0, 0), px(10), px(3), 8, 3)
for z in (z0 + px(70), (q["b0"] + q["b1"]) * .5, q["b1"]):
    gun.beam("wood", (-a, hr * .5, z), (a, hr * .5, z), px(36), hr * .7, bevel=.012)

# ------------------------------------------------------------ the barrel
muzzle = cam.x(695, 217, 0)
breech = cam.x(274, 447, 0)
axis = unit(muzzle - breech)
L = float(np.linalg.norm(muzzle - breech))


def along(u, v):
    return float((cam.x(u, v, 0) - breech) @ axis)


r0 = cam.px(breech + axis * L * .15, 79)
r1 = cam.px(breech + axis * L * .55, 66)
r2 = cam.px(breech + axis * L * .85, 46)
rm = cam.px(muzzle, 57)
step = along(505, 318)  # where the powder chamber's body gives way to the chase
u1 = cam.px(breech + axis * L * .5, 1)
gun.part("barrel_0", breech + axis * step * .7)
profile = [(0, 0.0), (0, r0 * .62), (10 * u1, r0 * .66), (12 * u1, r0 * .92), (26 * u1, r0 * .95), (28 * u1, r0 * 1.1),
           (52 * u1, r0 * 1.1), (54 * u1, r0), (78 * u1, r0), (80 * u1, r0 * 1.04), (92 * u1, r0 * 1.04), (94 * u1, r0 * .97),
           (step - 14 * u1, r1), (step - 12 * u1, r1 * 1.08), (step + 8 * u1, r1 * 1.08), (step + 10 * u1, r1 * .9),
           (step + 30 * u1, r2 * 1.16), (step + 32 * u1, r2 * 1.26), (step + 50 * u1, r2 * 1.26), (step + 52 * u1, r2),
           (L - 90 * u1, r2 * .96), (L - 88 * u1, r2 * 1.14), (L - 68 * u1, r2 * 1.14), (L - 66 * u1, r2 * 1.02),
           (L - 36 * u1, rm * .84), (L - 14 * u1, rm), (L - 4 * u1, rm), (L, rm * .94), (L, rm * .6, "dark"),
           (L - 70 * u1, rm * .56, "dark"), (L - 70 * u1, 0.0)]
gun.turned("iron", breech, axis, profile, 22)
side, up, _ = frame(axis)
# the bolted straps over the breech
for t in (.9, -.9, 2.25, -2.25):
    out = side * math.sin(t) + up * math.cos(t)
    gun.beam("iron", breech + axis * 90 * u1 + out * r0 * 1.0, breech + axis * (step - 14 * u1) + out * r1 * 1.0, 20 * u1,
             7 * u1, up=out, bevel=.002)
    gun.rivets("grey", [breech + axis * s + out * (r0 + (r1 - r0) * s / step + 5 * u1) for s in (115 * u1, step - 40 * u1)],
               out, 5 * u1)
gun.ring("iron", breech + axis * (step * .62), axis, (r0 + r1) / 2 * 1.06, r0 * .1, 17 * u1, 22)
for s0, rad in ((40 * u1, r0 * 1.1), (step - 2 * u1, r1 * 1.08), (step + 41 * u1, r2 * 1.26)):
    pts = [side * math.sin(t) + up * math.cos(t) for t in (-1.9, -1.1, -.35, .35, 1.1, 1.9)]
    gun.rivets("grey", [breech + axis * s0 + o * rad for o in pts], up, 3.5 * u1) if False else None
    for o in pts:
        gun.rivets("grey", [breech + axis * s0 + o * rad * .995], o, 4.5 * u1)
# cascabel
gun.turned("iron", breech, -axis, [(0, r0 * .36), (8 * u1, r0 * .24), (22 * u1, r0 * .18), (24 * u1, r0 * .3),
                                   (40 * u1, r0 * .28), (44 * u1, r0 * .14), (44 * u1, 0.0)], 12)
gun.marker("muzzle_0", muzzle)

# ------------------------------------------------------------ the stepped cheeks
cx = r0 * .98
thick = px(34)


def zy(u, v):
    p = cam.x(u, v, -cx - thick / 2)
    return p[2], p[1]


gun.part("hull")
outline = [zy(*p) for p in [(305, 630), (305, 590), (340, 565), (330, 537), (362, 527), (362, 505), (400, 485), (400, 455),
                            (437, 443), (448, 404), (486, 394), (596, 346), (609, 352), (611, 395), (617, 424), (598, 486),
                            (360, 615), (322, 634)]]
outline = [(z, max(y, hr * .9)) for z, y in outline]
foot = hr * 1.25  # nothing dressed on the cheeks reaches below the runners
for s in (-1, 1):
    x0, x1 = sorted((s * (cx - thick / 2), s * (cx + thick / 2)))
    gun.side_plate("wood", outline, x0, x1)
    face_x = s * (cx + thick / 2 + .004)

    def P(u, v, out=0.0):
        z, y = zy(u, v)
        return V(face_x + s * out, max(y, foot), z)

    # the dressed timbers laid on the cheek: the sloping brace, the upper rail and the uprights
    # a squared baulk caps each tooth of the stepped top
    for a, b in (((303, 596), (338, 566)), ((330, 540), (362, 527)), ((362, 508), (398, 486)), ((400, 460), (436, 445))):
        gun.beam("plank", P(a[0], a[1] + 9, -thick * .45), P(b[0], b[1] + 9, -thick * .45), thick * 1.35, px(21), up=(0, 1, 0),
                 bevel=.012)
    gun.beam("wood", P(322, 620), P(470, 490), px(14), px(30), up=(1, 0, 0), bevel=.005)
    gun.beam("wood", P(450, 425), P(598, 366), px(16), px(34), up=(1, 0, 0), bevel=.006)
    gun.beam("wood", P(425, 500), P(425, 576, .004), px(24), px(16), up=(1, 0, 0), bevel=.005)
    gun.beam("wood", P(553, 405, .006), P(545, 520, .006), px(30), px(20), up=(1, 0, 0), bevel=.005)
    z, y = zy(590, 448)
    strap((face_x + s * .012, y, z), (.022, px(84), px(22)))
    gun.rivets("grey", [V(face_x + s * .024, y + dy, z) for dy in (-px(30), 0, px(30))], (s, 0, 0), px(5))
    for u, v, ww, hh in [(510, 440, 13, 28), (600, 360, 26, 20), (608, 384, 12, 34)]:
        z, y = zy(u, v)
        strap((face_x + s * .012, y, z), (.016, px(hh), px(ww)))
    top_z, top_y = zy(522, 375)
    strap((s * cx, top_y + .008, top_z), (thick * 1.1, .018, px(34)))
    lash(P(338, 596, -thick / 2), P(470, 490) - P(322, 620), px(27))
    # the breeching lashing on the cheek
    z, y = zy(560, 372)
    lash((s * cx, y - px(8), z), (0, 1, .2), thick * .7, 4)
    gun.tube("rope", [V(face_x, y + px(4), z), V(face_x + s * px(8), y + px(22), z + px(4)),
                      V(face_x, y + px(26), z - px(12))], px(7), 5)
    lash((face_x, y - px(36), z - px(4)), (0, 1, 0), px(9), 2, sides=8)
# the rope thrown over the barrel between the two lashings
cross = along(500, 300)
rad = float(np.interp(cross, [p[0] for p in profile], [p[1] for p in profile])) + px(6)
side, up, _ = frame(axis)
_, top_y = zy(560, 372)
for o in (-px(5), px(5)):
    centre = breech + axis * (cross + o)
    path = [V(cx + .01, top_y, zy(560, 372)[0] + o)]
    path += [centre + (side * math.sin(t) + up * math.cos(t)) * rad for t in np.linspace(1.6, -1.6, 9)]
    if path[1][0] < 0:
        path = [path[0]] + path[1:][::-1]
    path.append(V(-cx - .01, top_y, zy(560, 372)[0] + o))
    gun.tube("rope", path, px(6), 5)
for z_, y_ in (zy(330, 610), zy(480, 500), zy(590, 420)):
    y_ = max(y_ - px(26), hr * .8)
    gun.beam("wood", (-cx, y_, z_), (cx, y_, z_), px(30), px(30), bevel=.01)
for s in (-1, 0, 1):
    gun.beam("wood", (s * cx * .55, hr * 1.02, q["b0"] + px(20)), (s * cx * .55, hr * 1.02, q["b1"]), cx * .5, px(16),
             bevel=.004)

# ------------------------------------------------------------ the recoil block: bound baulks standing behind the breech
mid_z = (p0 + p1) / 2
dz = p1 - p0
for i, (x, dh) in enumerate(((-w * .5, -px(8)), (w * .5, 0))):
    for j, (zz, dh2) in enumerate(((p0 + dz * .25, 0), (p0 + dz * .75, -px(5)))):
        gun.beam("wood", (x, hr * .5, zz), (x, hp + dh + dh2, zz), w * .98, dz * .49, up=(0, 0, 1), bevel=.012)
for y in (hp - px(48), hp - px(112)):
    for zz in (p0 - .006, p1 + .006):
        strap((0, y, zz), (w * 2.08, px(19), .018))
    for x in (-w - .006, w + .006):
        strap((x, y, mid_z), (.018, px(19), dz + .02))
    gun.rivets("grey", [V(x, y, p0 - .016) for x in (-w * .8, -w * .25, w * .25, w * .8)], (0, 0, -1), px(5))
    gun.rivets("grey", [V(s * (w + .016), y, mid_z + k * dz) for s in (-1, 1) for k in (-.3, .3)], (1, 0, 0), px(5))
for x in (-w * .55, w * .55):
    strap((x, hp + .004, mid_z), (px(17), .016, dz + .03))
    strap((x, hp - px(26), p0 - .008), (px(17), px(56), .014))
gun.tube("rope", [V(0, hp + .002, p0 - .012), V(.012, hp - px(60), p0 - .016), V(0, hr, p0 - .012)], px(5), 5)

# ------------------------------------------------------------ the tail rail and its cloth
for s in (-1, 1):
    gun.beam("wood", (s * (f - px(30)), hr * .4, fz), (s * (f - px(30)), hf, fz), px(30), px(30), up=(0, 0, 1), bevel=.01)
    gun.slab("wood", (s * (f - px(30)), hr * 1.15, fz), (px(44), px(34), px(44)), bevel=.008)
    lash((s * (f - px(30)), hf - px(2), fz), (1, 0, .0), px(24), 3)
    gun.tube("rope", [V(s * (f - px(17)), hf - px(14), fz - px(12)), V(s * (f - px(12)), hf * .55, fz - px(18)),
                      V(s * (f - px(17)), hr * 1.3, fz - px(12))], px(6), 5)
    lash((s * (f - px(30)), hr * 1.5, fz), (0, 1, 0), px(21), 2, sides=8)
gun.beam("wood", (-f - px(6), hf, fz), (f + px(6), hf, fz), px(30), px(30), bevel=.01)
lash((f * .28, hf, fz), (1, 0, 0), px(22), 2)
gun.beam("wood", (-f + px(30), hr * 1.0, fz + px(8)), (f - px(30), hr * 1.0, fz + px(8)), px(26), px(30), bevel=.01)

gun.part("cloth_0", (0, hf, fz - px(17)))
us = np.linspace(-1, 1, 13)
vs = np.linspace(0, 1, 7)
half = f - px(50)


def cloth(u, v):
    drop = hf - px(10) - (hf - hr * 1.15) * v * (1 - .16 * u * u)
    sag = px(10) * (1 - u * u) * (1 - v)
    fold = px(5) * math.sin(u * 7 + v * 2) * min(v * 2, 1)
    return V(u * half * (1 - .18 * v * v), drop - sag, fz - px(17) - fold - px(8) * v)


for back in (0, 1):
    sheet = [[cloth(u, v) + V(0, 0, .006 * back) for u in us] for v in vs]
    gun.grid("blue", sheet, [[((u + 1) / 2, 1 - v) for u in us] for v in vs], flip=not back)
gun.tube("rope", [cloth(u, 1) - V(0, 0, .006) for u in us], px(5), 4)

gun.finish("bombard", cam)
