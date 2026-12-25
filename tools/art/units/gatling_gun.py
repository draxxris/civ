"""The Gatling gun: six dark barrels bound by yellow rings, turning out of an armoured blue-plated breech with a yellow
drum behind, on two cream cheeks over iron-tyred wheels and a box trail ending in a spade."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from panel_plates import matched  # noqa: E402
from kit_guns import Gun, V, circle_box, fit, frame, unit  # noqa: E402

shipkit.CELLS["wood"] = (*shipkit.CELLS["wood"][:2], (158, 86, 40), "grain")


def seen(q, cam):
    r, face = q["r"], q["face"]
    pairs = [(V(-face - q["cap"], r, 0), (556, 505))]
    pairs += circle_box(cam, V(-face, r, 0), (1, 0, 0), r, (425, 357, 627, 620))
    pairs += circle_box(cam, V(face, r, 0), (1, 0, 0), r, (174, 248, None, None))
    pairs += [(V(-q["fx"], q["fy"], q["fz"]), (123, 720)), (V(q["fx"], q["fy"], q["fz"]), (63, 678)),
              (V(0, q["by"], q["bz"]), (708, 138)), (V(0, q["ky"], q["kz"]), (238, 431))]
    return pairs


cam, q = fit(seen, {"face": .5, "cap": .1, "r": .45, "fx": .12, "fy": .08, "fz": -1.4, "by": .9, "bz": 1.0, "ky": .65,
                    "kz": -.55}, yaw=40, pitch=33)

gun = Gun().plated(matched("gatling_gun", (1.381, 1.066, 3.036), "grey"))  # the built model's extents
R, face = q["r"], q["face"]
width = R * .17
wx = face - width / 2


def px(n, at=None):
    return cam.px(V(-.2, R, 0) if at is None else at, n)


# ------------------------------------------------------------ wheels
for i, s in enumerate((-1, 1)):
    centre = V(s * wx, R, 0)
    gun.part(f"wheel_{i}", centre)
    gun.spoked_wheel(centre, (s, 0, 0), R, width, 12, tyre="iron", rim="wood", spoke="cream", hub="wood", tyre_depth=.085,
                     rim_depth=.15, hub_radius=.2, spoke_width=.075, studs=12, sides=26)
    gun.ring("iron", centre + V(s * width * .75, 0, 0), (1, 0, 0), R * .17, R * .07, width * .4, 14)
    gun.cyl("iron", centre + V(s * width * .5, 0, 0), V(s * (face + q["cap"]), R, 0), R * .1, 12, .012)
gun.part("hull")
gun.cyl("iron", (-wx, R, 0), (wx, R, 0), R * .065, 10)

# ------------------------------------------------------------ the gun's axis
front = V(0, q["by"], q["bz"])
knob = V(0, q["ky"], q["kz"])
axis = unit(front - knob)
side, up, _ = frame(axis)
L = float(np.linalg.norm(front - knob))


def along(u, v):
    return float((cam.x(u, v, 0) - knob) @ axis)


def at(s, x=0.0, y=0.0):
    return knob + axis * s + side * x + up * y


u1 = cam.px(at(L * .4), 1)
collar = along(557, 282)
half = 56 * u1  # half the breech casing's width
drum0, case0, case1 = 22 * u1, 70 * u1, along(510, 303)
trunnion = V(0, *cam.x(482, 361, -half - 16 * u1)[1:])

# ------------------------------------------------------------ the split trail: two cheeked beams closing on the spade
tail = V(0, q["fy"], q["fz"])
x_head = half + 2 * u1
for s in (-1, 1):
    head = V(s * x_head, R - 6 * u1, 6 * u1)
    end = V(s * q["fx"], q["fy"], q["fz"])
    s_, up_, fwd = frame(head - end)
    gun.beam("wood", end, head, 24 * u1, 50 * u1, bevel=.008)
    gun.beam("cream", end + up_ * 28 * u1, head + up_ * 28 * u1, 28 * u1, 11 * u1, bevel=.004)
    gun.beam("cream", end - up_ * 26 * u1, head - up_ * 26 * u1, 28 * u1, 7 * u1, bevel=.002)
    for t, ln in ((.08, 62), (.50, 70), (.9, 36)):
        p = end + (head - end) * t
        gun.slab("iron", p + up_ * 33 * u1, (31 * u1, 8 * u1, ln * u1), (s_, up_, fwd), bevel=.003)
        gun.slab("iron", p + s_ * s * 13.5 * u1, (5 * u1, 46 * u1, ln * u1 * .5), (s_, up_, fwd), bevel=.002)
        gun.rivets("grey", [p + up_ * 37 * u1 + fwd * d * u1 for d in (-ln * .34, 0, ln * .34)], up_, 5 * u1)
        gun.rivets("grey", [p + s_ * s * 16.5 * u1 + up_ * d * u1 for d in (-13, 13)], s_ * s, 4.5 * u1)
    wheel = end + up_ * 1 * u1
    gun.cyl("cream", wheel - V(14 * u1, 0, 0), wheel + V(14 * u1, 0, 0), 31 * u1, 14, 6 * u1, "grey")
    gun.cyl("iron", wheel - V(18 * u1, 0, 0), wheel + V(18 * u1, 0, 0), 11 * u1, 8, 2 * u1, "grey")
# transoms, the chain and the spade
for t, ww, cell in ((.11, 10, "iron"), (.52, 26, "iron"), (.93, 30, "cream")):
    head = V(x_head, R - 6 * u1, 6 * u1)
    end = V(q["fx"], q["fy"], q["fz"])
    p = end + (head - end) * t
    gun.beam(cell, (-p[0], p[1] + 14 * u1, p[2]), (p[0], p[1] + 14 * u1, p[2]), ww * u1, 20 * u1, bevel=.006)
prev = V(-q["fx"] * 1.0, q["fy"] + 45 * u1, q["fz"] + 120 * u1)
for k in range(1, 9):
    t = k / 8
    p = V(-q["fx"] + 2 * q["fx"] * t, q["fy"] + 45 * u1 - 24 * u1 * math.sin(math.pi * t), q["fz"] + (120 - 40 * t) * u1)
    gun.loop("grey", (prev + p) / 2, (0, 1, 0) if k % 2 else (0, 0, 1), np.linalg.norm(p - prev) * .55, 2.6 * u1, 6, 3)
    prev = p
tz = q["fz"]
spade_w = q["fx"] + 4 * u1
low = [V(x, 0, z) for x, z in ((-spade_w * .72, tz - 62 * u1), (spade_w * .72, tz - 62 * u1), (spade_w * .94, tz - 6 * u1),
                               (-spade_w * .94, tz - 6 * u1))]
gun.hexa("cream", low, [p + V(0, 16 * u1, 0) for p in low])
gun.beam("cream", (0, 10 * u1, tz - 20 * u1), (0, q["fy"], tz + 6 * u1), 2 * q["fx"] - 26 * u1, 16 * u1, bevel=.006)
gun.cyl("iron", (-q["fx"], q["fy"], tz), (q["fx"], q["fy"], tz), 9 * u1, 8)

# ------------------------------------------------------------ cheeks, saddle and crank
for s in (-1, 1):
    x = s * (half + 12 * u1)
    outline = []
    for u, v in [(336, 437), (360, 396), (420, 354), (449, 336), (484, 338), (502, 356), (500, 396), (462, 432), (385, 472),
                 (340, 470)]:
        p = cam.x(u, v, -abs(x))
        outline.append((p[2], p[1]))
    gun.side_plate("cream", outline, x - 8 * u1, x + 8 * u1)
    boss = V(x, trunnion[1], trunnion[2])
    gun.ring("yellow", boss + V(s * 11 * u1, 0, 0), (1, 0, 0), 27 * u1, 12 * u1, 10 * u1, 14)
    gun.cyl("cream", boss, boss + V(s * 18 * u1, 0, 0), 15 * u1, 10, 3 * u1)
    gun.cyl("grey", boss + V(s * 14 * u1, 0, 0), boss + V(s * 36 * u1, 0, 0), 10 * u1, 6, 2 * u1)
    p = cam.x(398, 455, -abs(x) - 10 * u1)
    gun.cyl("grey", (x, p[1], p[2]), (x + s * 15 * u1, p[1], p[2]), 13 * u1, 12, 3 * u1, "orange")
    gun.rivets("grey", [V(x + s * 9 * u1, o[1], o[0]) for o in
                        [(cam.x(u, v, -abs(x))[2], cam.x(u, v, -abs(x))[1]) for u, v in
                         ((360, 430), (428, 366), (480, 350), (415, 440), (352, 462))]], (s, 0, 0), 4.5 * u1)
# the hand crank on the starboard side
c = cam.x(370, 471, -half - 26 * u1)
gun.cyl("grey", (-half, c[1], c[2]), c + V(-6 * u1, 0, 0), 11 * u1, 10, 2 * u1)
knee = c + V(-4 * u1, -52 * u1, 6 * u1)
gun.beam("grey", c + V(-8 * u1, 0, 0), knee, 11 * u1, 13 * u1, up=(0, 0, 1), bevel=.003)
gun.cyl("wood", knee, knee + V(-44 * u1, -6 * u1, 0), 10 * u1, 8, 3 * u1)
gun.cyl("iron", knee + V(-44 * u1, -6 * u1, 0), knee + V(-52 * u1, -7 * u1, 0), 8 * u1, 8)
mid = at((case0 + case1) / 2)
gun.slab("cream", (0, mid[1] - 74 * u1, mid[2] - 16 * u1), (half * 1.7, 22 * u1, 90 * u1), bevel=.01)
for s in (-1, 1):
    gun.slab("yellow", (s * half * .66, mid[1] - 72 * u1, mid[2] - 60 * u1), (18 * u1, 27 * u1, 26 * u1), bevel=.006)
gun.slab("iron", (0, mid[1] - 54 * u1, mid[2]), (half * 1.3, 24 * u1, 60 * u1), bevel=.008)

# ------------------------------------------------------------ the breech casing
gun.part("turret_0", trunnion)


def octagon(s, w, h):
    return [at(s, x * w, y * h) for x, y in ((1, .5), (.55, 1), (-.55, 1), (-1, .5), (-1, -.6), (-.6, -1), (.6, -1), (1, -.6))]


stations = [(case0, half * .86, 62 * u1), (case0 + 36 * u1, half, 70 * u1), (case1, half, 70 * u1)]
for (s0, w0, h0), (s1, w1, h1) in zip(stations[:-1], stations[1:]):
    ra, rb = octagon(s0, w0, h0), octagon(s1, w1, h1)
    for i in range(8):
        j = (i + 1) % 8
        quad = [ra[i], ra[j], rb[j], rb[i]]
        out = sum(quad) / 4 - at((s0 + s1) / 2)
        gun.face("cream", quad, out)
gun.face("cream", octagon(*stations[0]), -axis)
gun.face("cream", octagon(*stations[-1]), axis)
mid_s = (case0 + case1) / 2
length = case1 - case0
for s in (-1, 1):
    for t0, t1, y, h in ((.12, .62, -2, 108), (.64, .97, 6, 96)):
        c = at(case0 + length * (t0 + t1) / 2, s * (half + 3 * u1), y * u1)
        gun.slab("blue", c, (8 * u1, h * u1, length * (t1 - t0)), (side, up, axis), bevel=.004)
        gun.rivets("grey", [c + side * s * 4 * u1 + up * a * h * u1 * .4 + axis * b * length * (t1 - t0) * .38
                            for a in (-1, 0, 1) for b in (-1, 1)], side * s, 4 * u1)
top = at(case0 + length * .76, 0, 73 * u1)
gun.slab("blue", top, (half * 1.3, 11 * u1, length * .44), (side, up, axis), bevel=.006)
gun.slab("wood", top - up * 5 * u1, (half * 1.36, 5 * u1, length * .47), (side, up, axis), bevel=.002)
gun.rivets("grey", [top + up * 6 * u1 + side * a * half * .52 + axis * b * length * .16 for a in (-1, 1) for b in (-1, 0, 1)],
           up, 4.5 * u1)
# the sear bar on top
bar = at(case0 + 26 * u1, 0, 74 * u1)
gun.slab("orange", bar, (16 * u1, 14 * u1, 48 * u1), (side, up, axis), bevel=.004)
gun.beam("grey", bar + axis * 20 * u1, bar + axis * 72 * u1 - up * 2 * u1, 8 * u1, 7 * u1, up=up, bevel=.002)
gun.beam("yellow", bar - axis * 20 * u1, bar - axis * 46 * u1 - up * 30 * u1, 9 * u1, 9 * u1, up=up, bevel=.002)
gun.cyl("yellow", bar - axis * 46 * u1 - up * 40 * u1, bar - axis * 46 * u1 - up * 20 * u1, 9 * u1, 8, 2 * u1)
# the yellow drum on the back
gun.turned("yellow", at(0), axis, [(0, 0.0), (0, 10 * u1), (8 * u1, 13 * u1, "cream"), (16 * u1, 18 * u1, "yellow"),
                                   (drum0, 20 * u1), (drum0, 45 * u1), (drum0 + 5 * u1, 50 * u1),
                                   (case0 - 8 * u1, 50 * u1, "iron"), (case0 - 8 * u1, 56 * u1, "iron"),
                                   (case0 + 2 * u1, 56 * u1), (case0 + 2 * u1, 0.0)], 18)
# the cream nose and its yellow collar
gun.turned("cream", at(case1 - 4 * u1), axis, [
    (0, 56 * u1), (collar - case1 - 12 * u1, 56 * u1, "yellow"), (collar - case1 - 12 * u1, 64 * u1, "yellow"),
    (collar - case1 + 16 * u1, 64 * u1, "yellow"), (collar - case1 + 16 * u1, 50 * u1, "iron"),
    (collar - case1 + 16 * u1, 0.0)], 20)
gun.rivets("grey", [at(collar + 2 * u1, 64 * u1 * math.sin(t), 64 * u1 * math.cos(t)) for t in (-1.6, -.8, 0, .8, 1.6)], up,
           4 * u1)
for s in (-1, 1):
    c = V(s * (half + 20 * u1), trunnion[1] + 14 * u1, trunnion[2] + 52 * u1)
    gun.slab("yellow", c, (18 * u1, 26 * u1, 26 * u1), bevel=.008)
    gun.cyl("grey", c - V(0, 34 * u1, 0), c - V(0, 8 * u1, 0), 7 * u1, 6)

# ------------------------------------------------------------ the six barrels
gun.part("barrel_0", at(collar))
tip = L + 8 * u1
for k in range(6):
    t = math.tau * k / 6 + math.pi / 6
    x, y = 30 * u1 * math.cos(t), 30 * u1 * math.sin(t)
    gun.turned("iron", at(collar, x, y), axis, [
        (0, 12.5 * u1), (tip - collar - 6 * u1, 12.5 * u1, "dark"), (tip - collar - 6 * u1, 14 * u1, "iron"),
        (tip - collar + 6 * u1, 14 * u1), (tip - collar + 6 * u1, 7 * u1, "dark"), (tip - collar, 0.0)], 9)
gun.cyl("dark", at(collar), at(tip - 8 * u1), 15 * u1, 8)
for u, v in ((657, 169), (694, 144)):
    s = along(u, v)
    gun.ring("yellow", at(s), axis, 49 * u1, 14 * u1, 17 * u1, 18, .004)
    gun.rivets("grey", [at(s, 49 * u1 * math.sin(t), 49 * u1 * math.cos(t)) for t in (-1.2, -.4, .4, 1.2)], up, 3.5 * u1)
gun.marker("muzzle_0", at(tip + 6 * u1, 0, 30 * u1 * math.sin(math.pi / 2)))

gun.finish("gatling_gun", cam)
