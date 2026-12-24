"""The light artillery: a long field gun over recoil cylinders behind a notched blue shield, on two orange-rimmed wheels
and two split trail legs with yellow bands and spades."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from kit_guns import Gun, V, circle_box, fit, frame, unit  # noqa: E402

shipkit.CELLS["wood"] = (*shipkit.CELLS["wood"][:2], (200, 116, 36), "grain")


def seen(q, cam):
    r, face = q["r"], q["face"]
    pairs = [(V(-face - q["cap"], r, 0), (651, 501))]
    pairs += circle_box(cam, V(-face, r, 0), (1, 0, 0), r, (532, 376, 719, 593))
    pairs += circle_box(cam, V(face, r, 0), (1, 0, 0), r, (298, 236, None, None))
    pairs += [(V(-q["fx"], 0, q["fz"]), (265, 744)), (V(q["fx"], 0, q["fz"]), (99, 602)),
              (V(q["sw"], q["sy"], q["sz"]), (393, 183)), (V(-q["sw"], q["sy"], q["sz"]), (592, 302)),
              (V(0, q["my"], q["mz"]), (871, 103)), (V(0, q["ky"], q["kz"]), (384, 393))]
    return pairs


cam, q = fit(seen, {"face": .55, "cap": .1, "r": .4, "fx": .5, "fz": -1.2, "sw": .45, "sy": .95, "sz": .15, "my": 1.2,
                    "mz": 1.4, "ky": .6, "kz": -.4}, yaw=40, pitch=33)

gun = Gun()
R, face = q["r"], q["face"]
width = R * .17
wx = face - width / 2
u1 = cam.px((-.2, R, 0), 1)

# ------------------------------------------------------------ wheels
for i, s in enumerate((-1, 1)):
    centre = V(s * wx, R, 0)
    gun.part(f"wheel_{i}", centre)
    gun.spoked_wheel(centre, (s, 0, 0), R, width, 12, tyre="grey", rim="wood", spoke="grey", hub="wood", tyre_depth=.08,
                     rim_depth=.17, hub_radius=.21, spoke_width=.09, studs=12, sides=28)
    gun.cyl("yellow", centre + V(s * width * .5, 0, 0), V(s * (face + q["cap"]), R, 0), R * .11, 12, .012)
    gun.ring("yellow", centre - V(s * width * .7, 0, 0), (1, 0, 0), R * .22, R * .08, width * .4, 14)
gun.part("hull")
gun.cyl("iron", (-wx, R, 0), (wx, R, 0), R * .07, 10)

# ------------------------------------------------------------ the barrel line
muzzle = V(0, q["my"], q["mz"])
knob = V(0, q["ky"], q["kz"])
axis = unit(muzzle - knob)
side, up, _ = frame(axis)
L = float(np.linalg.norm(muzzle - knob))


def along(u, v):
    return float((cam.x(u, v, 0) - knob) @ axis)


def at(s, x=0.0, y=0.0):
    return knob + axis * s + side * x + up * y


ub = cam.px(at(L * .35), 1)
jacket = along(632, 243)
trunnion = at(along(500, 340))

# ------------------------------------------------------------ split trail
hinge_y = R - 14 * u1
for i, s in enumerate((-1, 1)):
    pivot = V(s * 62 * u1, hinge_y, -30 * u1)
    end = V(s * q["fx"], 62 * u1, q["fz"] + 36 * u1)
    gun.part(f"leg_{i}", pivot)
    s_, up_, fwd = frame(end - pivot)
    run = float(np.linalg.norm(end - pivot))
    mid = pivot + (end - pivot) * .5
    gun.hexa("cream", [pivot + s_ * a * 19 * u1 + up_ * b * 25 * u1 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
             [end + s_ * a * 13 * u1 + up_ * b * 15 * u1 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for t in (.53, .77):
        p = pivot + (end - pivot) * t
        w = 38 - 12 * t
        gun.slab("yellow", p, (w * u1 + 4 * u1, (50 - 20 * t) * u1 + 4 * u1, 24 * u1), (s_, up_, fwd), bevel=.006)
        gun.rivets("grey", [p + up_ * ((25 - 10 * t) * u1 + 2 * u1)], up_, 5 * u1)
    # the lifting bracket, hinge strap and locking handle
    p = pivot + (end - pivot) * .25
    gun.slab("grey", p + up_ * 29 * u1, (30 * u1, 10 * u1, 80 * u1), (s_, up_, fwd), bevel=.003)
    gun.beam("wood", p + up_ * 34 * u1 - fwd * 12 * u1, p + up_ * 52 * u1 + fwd * 14 * u1, 9 * u1, 9 * u1, up=up_, bevel=.002)
    gun.rivets("orange", [p + up_ * 35 * u1 + fwd * d * u1 for d in (-30, 32)], up_, 8 * u1)
    gun.slab("grey", pivot + (end - pivot) * .13 + s_ * s * 26 * u1, (7 * u1, 26 * u1, 70 * u1), (s_, up_, fwd), bevel=.002)
    if s < 0:
        r = pivot + (end - pivot) * .2 + s_ * s * 27 * u1
        gun.loop("red", r + s_ * s * 6 * u1, s_, 12 * u1, 4.5 * u1, 10, 4)
    gun.cyl("grey", pivot - s_ * 30 * u1, pivot + s_ * 30 * u1, 25 * u1, 12, 5 * u1, "iron")
    tail = end - fwd * 36 * u1
    gun.slab("grey", tail, (32 * u1, 38 * u1, 60 * u1), (s_, up_, fwd), bevel=.01)
    for o in (-1, 1):
        gun.cyl("iron", tail + s_ * o * 18 * u1, tail + s_ * o * 29 * u1, 12 * u1, 8, 2 * u1, "grey")
    gun.cyl("grey", tail + up_ * 20 * u1, tail + up_ * 52 * u1 - fwd * 6 * u1, 6 * u1, 6)
    gun.cyl("iron", tail + up_ * 50 * u1 - fwd * 6 * u1, tail + up_ * 76 * u1 + fwd * 10 * u1, 8 * u1, 6, 2 * u1)
    gun.beam("orange", tail + up_ * 16 * u1 + s_ * s * 24 * u1, tail + up_ * 36 * u1 + s_ * s * 24 * u1 + fwd * 30 * u1,
             8 * u1, 9 * u1, bevel=.002)
    # the spade
    foot = V(s * q["fx"], 0, q["fz"])
    flat = unit(V(fwd[0], 0, fwd[2]))
    cross = V(flat[2], 0, -flat[0])
    base = [foot + cross * a * 40 * u1 + flat * b * u1 for a, b in ((-.8, -34), (.8, -34), (.65, 22), (-.65, 22))]
    cell = "cream" if s < 0 else "orange"
    gun.hexa(cell, base, [p + V(0, 8 * u1 if k > 1 else 18 * u1, 0) for k, p in enumerate(base)])
    gun.beam(cell, foot + V(0, 12 * u1, 0) - flat * 6 * u1, tail - up_ * 8 * u1, 24 * u1, 18 * u1, bevel=.006)

# ------------------------------------------------------------ carriage, elevating gear
gun.part("hull")
for s in (-1, 1):
    x = s * 44 * u1
    gun.side_plate("cream", [(-70 * u1, hinge_y - 18 * u1), (40 * u1, R - 26 * u1), (trunnion[2] + 18 * u1, trunnion[1] - 6 * u1),
                             (trunnion[2] - 30 * u1, trunnion[1] - 2 * u1), (-40 * u1, hinge_y + 22 * u1)],
                   x - 7 * u1, x + 7 * u1)
    gun.beam("wood", (x * 1.3, hinge_y - 6 * u1, -48 * u1), (x * 1.3, trunnion[1] - 30 * u1, trunnion[2] - 20 * u1), 10 * u1,
             22 * u1, bevel=.004)
    gun.cyl("grey", (x - s * 10 * u1, trunnion[1], trunnion[2]), (x + s * 16 * u1, trunnion[1], trunnion[2]), 18 * u1, 12,
            4 * u1, "iron")
    gun.ring("wood", (s * 80 * u1, R - 4 * u1, -12 * u1), (1, 0, 0), 32 * u1, 14 * u1, 10 * u1, 14)
    gun.cyl("iron", (s * 66 * u1, R - 4 * u1, -12 * u1), (s * 92 * u1, R - 4 * u1, -12 * u1), 14 * u1, 10, 3 * u1, "grey")
    gun.beam("cream", (s * 44 * u1, R, -6 * u1), (s * 66 * u1, hinge_y, -30 * u1), 40 * u1, 44 * u1, bevel=.008)
gun.beam("grey", (-62 * u1, hinge_y - 8 * u1, -74 * u1), (62 * u1, hinge_y - 8 * u1, -74 * u1), 20 * u1, 20 * u1)
c = V(0, hinge_y + 2 * u1, -92 * u1)
gun.slab("cream", c, (58 * u1, 26 * u1, 34 * u1), bevel=.008)
for x in (-18, 0, 18):
    gun.cyl("yellow", c + V(x * u1, 12 * u1, -18 * u1), c + V(x * u1, 12 * u1, 18 * u1), 8 * u1, 8, 2 * u1)
# the hand wheel on the gunner's side
w = cam.x(497, 418, -80 * u1)
gun.loop("grey", w, (1, 0, 0), 20 * u1, 4 * u1, 10, 4)
gun.cyl("iron", (-44 * u1, w[1], w[2]), w, 6 * u1, 8)

# ------------------------------------------------------------ the shield: two cheeks, a notch for the gun, braces
gun.part("shield_0", (0, trunnion[1], q["sz"]))
sw, sy, sz = q["sw"], q["sy"], q["sz"]
low = cam.x(628, 385, -sw)[1]
low = min(max(low, R - 10 * u1), sy - 100 * u1)
notch = 42 * u1
floor = max(at((sz - knob[2]) / axis[2])[1] + 34 * u1, low + 30 * u1)
# the barrel runs through the plate under an unbroken top edge
outline = [V(sw * .88, low, sz), V(sw, low + 40 * u1, sz), V(sw, sy + 8 * u1, sz), V(notch, sy - 6 * u1, sz),
           V(0, sy - 16 * u1, sz), V(-notch, sy - 6 * u1, sz), V(-sw, sy + 8 * u1, sz), V(-sw, low + 40 * u1, sz),
           V(-sw * .88, low, sz), V(-52 * u1, low, sz), V(-52 * u1, low + 24 * u1, sz), V(52 * u1, low + 24 * u1, sz),
           V(52 * u1, low, sz)]
gun.extrude("blue", outline, V(0, 0, 9 * u1))
for s in (-1, 1):
    gun.rivets("grey", [V(s * x, sy + (8 - 16 * (sw - x) / (sw - notch)) * u1 - 9 * u1, sz - .001) for x in
                        np.linspace(notch + 10 * u1, sw - 10 * u1, 7)], (0, 0, -1), 3.5 * u1)
    gun.rivets("grey", [V(s * (sw - 9 * u1), y, sz - .001) for y in np.linspace(low + 45 * u1, sy - 8 * u1, 5)], (0, 0, -1),
               3.5 * u1)
    gun.slab("cream", (s * (sw + 2 * u1), (low + sy) / 2 + 20 * u1, sz + 4 * u1), (8 * u1, sy - low - 40 * u1, 13 * u1),
             bevel=.002)
    gun.slab("wood", (s * (notch + 28 * u1), floor + 22 * u1, sz - 4 * u1), (26 * u1, 56 * u1, 7 * u1), bevel=.002)
    a, b = V(s * (notch + 40 * u1), floor + 36 * u1, sz - 10 * u1), V(s * 50 * u1, trunnion[1] - 6 * u1, sz - 66 * u1)
    gun.tube("grey", [a, a + V(0, -34 * u1, -26 * u1), b], 5.5 * u1, 5)
    gun.cyl("grey", a - V(0, 0, -4 * u1), a - V(0, 0, 10 * u1), 9 * u1, 8)

# ------------------------------------------------------------ the gun itself
gun.part("barrel_0", trunnion)
gun.turned("cream", at(0), axis, [
    (0, 0.0), (0, 15 * ub), (20 * ub, 18 * ub), (22 * ub, 40 * ub), (30 * ub, 45 * ub, "cream"), (40 * ub, 47 * ub, "yellow"),
    (40 * ub, 50 * ub, "yellow"), (64 * ub, 50 * ub, "cream"), (64 * ub, 43 * ub), (jacket - 126 * ub, 41 * ub),
    (jacket - 124 * ub, 36 * ub), (jacket - 18 * ub, 34 * ub, "yellow"), (jacket - 18 * ub, 39 * ub, "yellow"),
    (jacket + 6 * ub, 39 * ub, "yellow"), (jacket + 6 * ub, 25 * ub, "iron"), (jacket + 12 * ub, 23 * ub, "iron"),
    (L - 36 * ub, 17 * ub, "iron"), (L - 34 * ub, 22 * ub, "iron"), (L - 20 * ub, 20 * ub, "iron"), (L - 18 * ub, 23 * ub, "iron"),
    (L, 23 * ub), (L, 14 * ub, "dark"), (L - 40 * ub, 13 * ub, "dark"), (L - 40 * ub, 0.0)], 18)
gun.marker("muzzle_0", muzzle)
# the recuperator under the barrel
s0, s1 = 90 * ub, along(755, 172) + 6 * ub
gun.turned("cream", at(s0, 0, -50 * ub), axis, [
    (0, 0.0), (0, 24 * ub), (jacket - s0 + 30 * ub, 23 * ub, "yellow"), (jacket - s0 + 30 * ub, 27 * ub, "yellow"),
    (jacket - s0 + 52 * ub, 27 * ub, "cream"), (jacket - s0 + 52 * ub, 21 * ub), (s1 - s0 - 34 * ub, 21 * ub, "grey"),
    (s1 - s0 - 34 * ub, 25 * ub, "grey"), (s1 - s0 - 16 * ub, 25 * ub, "cream"), (s1 - s0 - 16 * ub, 21 * ub),
    (s1 - s0, 19 * ub, "iron"), (s1 - s0, 0.0)], 14)
gun.slab("wood", at(jacket - 36 * ub, 0, -34 * ub), (50 * ub, 34 * ub, 56 * ub), (side, up, axis), bevel=.006)
gun.beam("grey", at(70 * ub, 0, -52 * ub), at(jacket - 50 * ub, 0, -52 * ub), 56 * ub, 22 * ub, up=up, bevel=.006)
for x in (-34, 34):
    gun.cyl("grey", at(80 * ub, x * ub, -36 * ub), at(jacket - 80 * ub, x * ub, -36 * ub), 7 * ub, 6)
# the breech lever
gun.slab("yellow", at(46 * ub, -48 * ub, -20 * ub), (16 * ub, 34 * ub, 34 * ub), (side, up, axis), bevel=.006)
gun.slab("red", at(46 * ub, -58 * ub, -14 * ub), (9 * ub, 20 * ub, 20 * ub), (side, up, axis), bevel=.004)
gun.cyl("cream", at(-4 * ub), at(20 * ub), 16 * ub, 10, 3 * ub, "yellow")
gun.rivets("grey", [at(52 * ub, 50 * ub * math.sin(t), 50 * ub * math.cos(t)) for t in (-1.4, -.5, .5, 1.4)], up, 4 * ub)

gun.finish("light_artillery", cam)
