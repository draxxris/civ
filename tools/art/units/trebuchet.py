"""The trebuchet: two braced timber A-frames on a base with iron-shod corners, the arm on its axle with a blue middle and
yellow bands, a chained counterweight box at the short end and a roped stone at the tip; the base rolls on four wheels."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from kit_guns import Gun, V, fit, frame, unit  # noqa: E402

# this engine's timber is darker than the gun carriages'
shipkit.CELLS["wood"] = (*shipkit.CELLS["wood"][:2], (170, 98, 42), "grain")


def seen(q, cam):
    bx, h, zr, zf = q["bx"], q["h"], q["zr"], q["zf"]
    w, y0, y1, z0, z1 = q["cw"], q["y0"], q["y1"], q["z0"], q["z1"]
    return [(V(-bx, h, zr), (243, 727)), (V(bx, h, zr), (104, 651)), (V(-bx, h, zf), (550, 583)),
            (V(-q["cap"], q["ay"], q["az"]), (413, 293)), (V(q["cap"], q["ay"], q["az"]), (288, 259)),
            (V(w, y1, z0), (73, 501)), (V(-w, y1, z0), (163, 543)), (V(-w, y1, z1), (267, 503)),
            (V(w, y1, z1), (173, 470)), (V(-w, y0, z0), (163, 657)), (V(w, y0, z0), (77, 600)),
            (V(-w, y0, z1), (270, 608)),
            # the near corner block's foot stands on the ground
            (V(-bx - h * .54, 0, zr - h * .54), (237, 770))]


cam, q = fit(seen, {"bx": .4, "h": .15, "zr": -.7, "zf": .7, "cap": .3, "ay": 1.1, "az": 0, "cw": .2, "y0": .2,
                    "y1": .6, "z0": -.9, "z1": -.5}, yaw=40, pitch=33)

gun = Gun()
bx, h, zr, zf = q["bx"], q["h"], q["zr"], q["zf"]
cap, ay, az = q["cap"], q["ay"], q["az"]
corner = V(-bx, h * .5, zr)
beam = cam.px(corner, 44)
h = cam.px(corner, 62)  # the iron corner blocks
RW = cam.px(corner, 60)  # wheel radius
LIFT = RW - h * .5  # the frame stands on its axles rather than on the ground


def up_(p):
    return np.asarray(p, float) + V(0, LIFT, 0)


def bolt(at, out, r=.028):
    out = unit(np.asarray(out, float))
    gun.cyl("iron", at - out * .004, at + out * .022, r, 8, .008)


def plate(at, out, w=.075, hgt=.085):
    side, top, n = frame(out)
    gun.slab("iron", at, (w, hgt, .014), (side, top, n), bevel=.004)
    bolt(at + n * .006, n, min(w, hgt) * .3)


# ------------------------------------------------------------ base
for s in (-1, 1):
    gun.beam("wood", up_((s * bx, h * .46, zr)), up_((s * bx, h * .46, zf)), beam, beam, bevel=.014)
for z in (zr, zf, az + .05):
    gun.beam("wood", up_((-bx, h * .40, z)), up_((bx, h * .40, z)), beam * .8, beam * .78, bevel=.012)
for s in (-1, 1):
    for z in (zr, zf):
        c = up_((s * bx, h * .50, z))
        gun.slab("iron", c, (h * 1.08, h * 1.02, h * 1.08), bevel=.014)
        gun.rivets("grey", [c + V(dx, h * .51, dz) * 1 for dx in (-h * .3, h * .3) for dz in (-h * .3, h * .3)], (0, 1, 0), .018)
        gun.rivets("grey", [c + V(s * h * .54, dy, dz) for dy in (-h * .24, h * .24) for dz in (-h * .24, h * .24)],
                   (s, 0, 0), .016)
        out = 1 if z > 0 else -1
        a = c + V(0, -h * .08, out * h * .54)
        gun.cyl("white", a, a + V(0, -h * .12, out * h * .26), h * .17, 6, h * .08)
        gun.slab("white", a, (h * .5, h * .42, h * .10), bevel=.01)

# ------------------------------------------------------------ wheels on the base
tread_w = h * .5
for i, (s, z) in enumerate(((-1, zr), (1, zr), (-1, zf), (1, zf))):
    z = z + (h * .5 + RW * 1.05 if z == zr else -h * .5 - RW * 1.05)
    centre = V(s * (bx + beam / 2 + tread_w * .68), RW, z)
    gun.part("hull")
    gun.cyl("iron", (s * bx, RW, z), centre, h * .2, 10, .008)
    gun.part(f"wheel_{i}", centre)
    gun.spoked_wheel(centre, (s, 0, 0), RW, tread_w, 8, tyre="iron", rim="wood", spoke="wood", hub="grey",
                     tyre_depth=.11, rim_depth=.2, hub_radius=.23, spoke_width=.13, studs=8, sides=20)
gun.part("hull")

# ------------------------------------------------------------ the two A-frames
top_y = ay - .02
for s in (-1, 1):
    x = s * bx
    apex = s * cap * .93

    def lerp(foot, head, y):
        t = (y - foot[1]) / (head[1] - foot[1])
        return foot + (head - foot) * t

    foot_r = up_(cam.x(297, 690, -bx) * V(0, 1, 1)) * V(0, 0, 1) + V(x, h * .85 + LIFT, 0)
    foot_m = V(x, h * .85 + LIFT, cam.x(405, 640, -bx)[2])
    foot_f = V(x, h * .85 + LIFT, cam.x(503, 597, -bx)[2])
    legs = [(foot_r, V(apex, top_y - .06 + LIFT, az - .07)), (foot_m, V(apex, top_y - .06 + LIFT, az)),
            (foot_f, V(apex, top_y - .06 + LIFT, az + .07))]
    for foot, head in legs:
        gun.beam("wood", foot - unit(head - foot) * .03, head, .085, .10, bevel=.012)
        plate(foot + unit(head - foot) * .06 + V(s * .048, 0, 0), (s, 0, 0))
    # the head block that carries the axle
    gun.beam("wood", (apex, top_y - .14 + LIFT, az), (apex, top_y + .05 + LIFT, az), .115, .23, up=(0, 0, 1), bevel=.016)
    gun.cyl("wood", (apex - .058, ay + LIFT + .018, az), (apex + .058, ay + LIFT + .018, az), .105, 16, .012)
    gun.slab("iron", (apex, top_y - .075 + LIFT, az), (.125, .034, .245), bevel=.005)
    gun.cyl("iron", (apex + s * .055, ay + LIFT, az), (apex + s * .095, ay + LIFT, az), .062, 12, .012)
    gun.cyl("dark", (apex + s * .09, ay + LIFT, az), (apex + s * .12, ay + LIFT, az), .032, 8, .008)
    for dz in (-.08, .08):
        bolt(V(apex + s * .06, top_y - .12 + LIFT, az + dz), (s, 0, 0), .024)
    # cross brace
    by = cam.x(353, 507, -bx)[1] * .55 + cam.x(465, 467, -bx)[1] * .45 + LIFT
    a, b = lerp(*legs[0], by), lerp(*legs[2], by)
    out = V(s * .052, 0, 0)
    gun.beam("wood", a + out - V(0, 0, .05), b + out + V(0, 0, .05), .045, .085, bevel=.01)
    for p in (a, (a + b) / 2, b):
        plate(p + V(s * .08, 0, 0), (s, 0, 0), .06, .068)
    gun.slab("grey", foot_m + V(s * .062, -h * .40, 0), (.035, h * .95, .10), bevel=.008)
    gun.rivets("iron", [foot_m + V(s * .082, -h * .4 + dy, 0) for dy in (-.035, .035)], (s, 0, 0), .015)
# the tie rod between the frames and the axle
ty = cam.x(440, 440, 0)
gun.cyl("iron", (-bx, ty[1] * .75 + LIFT, az - .1), (bx, ty[1] * .75 + LIFT, az - .1), .022, 8)
gun.cyl("iron", (-cap, ay + LIFT, az), (cap, ay + LIFT, az), .038, 10)

# ------------------------------------------------------------ the arm
pivot = V(0, ay + LIFT, az)


def on(u, v):
    """A pixel of the concept in the arm's plane."""
    return up_(cam.x(u, v, 0))


butt, tip = on(166, 420), on(624, 48)
axis = unit(tip - butt)
side, top, _ = frame(axis)
gun.part("throwing_arm", pivot)
S = float(np.linalg.norm(tip - butt))


def station(u, v):
    return float((on(u, v) - butt) @ axis)


mid = float((pivot - butt) @ axis)
low, high = station(258, 333), station(427, 203)
# (distance, width, height) along the arm
sections = [(-.03, .11, .12, "wood"), (station(196, 388), .13, .15, "wood"), (low, .15, .17, "blue"),
            (high, .14, .155, "wood"), (S, .068, .075, None)]


def section(s):
    ss = [p[0] for p in sections]
    return float(np.interp(s, ss, [p[1] for p in sections])), float(np.interp(s, ss, [p[2] for p in sections]))


def ring_of(s, grow=1.0):
    w, ht = section(s)
    c = butt + axis * s
    return [c + side * a * w * grow / 2 + top * b * ht * grow / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


for p0, p1 in zip(sections[:-1], sections[1:]):
    gun.hexa(p0[3], ring_of(p0[0]), ring_of(p1[0]))
    if p0[3] == "blue":
        for k in (-.17, .17):
            for face_axis, other, i in ((top, side, 1), (side, top, 0)):
                for sign in (-1, 1):
                    w0, w1 = section(p0[0]), section(p1[0])
                    a = butt + axis * p0[0] + face_axis * sign * w0[i] * .502 + other * k * w0[1 - i]
                    b = butt + axis * p1[0] + face_axis * sign * w1[i] * .502 + other * k * w1[1 - i]
                    gun.beam("dark", a, b, .0022, .0022, bevel=0)
for u, v, wide in [(193, 388, .05), (258, 334, .058), (343, 271, .095), (427, 202, .055), (592, 78, .045)]:
    s = station(u, v)
    gun.hexa("yellow", ring_of(s - wide / 2, 1.17), ring_of(s + wide / 2, 1.17))
    w, ht = section(s)
    for sign in (-1, 1):
        gun.rivets("grey", [butt + axis * s + side * sign * w * .59 + top * d * ht for d in (-.3, .3)], side * sign, .013)
    gun.rivets("grey", [butt + axis * s + top * ht * .59 + side * d * w for d in (-.3, .3)], top, .013)
# the butt fitting and the tip's iron point
gun.slab("grey", butt - axis * .045, (.10, .10, .045), (side, top, axis), bevel=.02)
gun.hexa("iron", ring_of(S, 1.25), [tip + axis * .06 + side * a * .012 + top * b * .012
                                     for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
gun.hexa("iron", ring_of(S - .045, 1.3), ring_of(S + .002, 1.3))
pin = butt + axis * station(172, 416)
gun.cyl("iron", pin - side * .105, pin + side * .105, .038, 10, .01)
gun.ring("grey", pin - side * .085, side, .058, .025, .02, 12)
gun.ring("grey", pin + side * .085, side, .058, .025, .02, 12)


def chain(a, b, link=.026):
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = float(np.linalg.norm(b - a))
    count = max(int(round(length / (link * 1.45))), 1)
    side_, top_, d = frame(b - a)
    for k in range(count):
        c = a + d * length * (k + .5) / count
        e = side_ if k % 2 else top_
        half = length / count * .78
        pts = [c + d * math.cos(t) * half + e * math.sin(t) * link * .62 for t in np.linspace(0, math.tau, 6)]
        gun.tube("iron", pts, link * .22, 3)


# ------------------------------------------------------------ counterweight
w, y0, y1, z0, z1 = q["cw"], q["y0"] + LIFT, q["y1"] + LIFT, q["z0"], q["z1"]
gun.part("counterweight", pin)
cz, cy = (z0 + z1) / 2, (y0 + y1) / 2
dz, dy = z1 - z0, y1 - y0
gun.slab("grey", (0, cy, cz), (w * 1.9, dy * .96, dz * .94), bevel=.006)
for s in (-1, 1):
    # blue boards on the flanks
    gun.slab("blue", (s * w * .96, cy, cz), (.012, dy * .74, dz * .72), bevel=.002)
    for k in (-.14, .14):
        gun.box("dark", (s * w * .97, cy + k * dy, cz), (.003, .0035, dz * .72))
        gun.box("dark", (0, cy + k * dy, cz + s * dz * .472), (w * 1.6, .0035, .003))
    for k in (-.3, .3):
        gun.box("dark", (k * w, cy, cz + s * dz * .472), (.003, dy * .9, .003))
    for t in (-1, 1):
        gun.slab("grey", (s * w * .93, cy, cz + t * dz * .44), (w * .2, dy, dz * .15), bevel=.008)
        gun.rivets("iron", [V(s * w * 1.035, cy + k * dy, cz + t * dz * .44) for k in (-.27, 0, .27)], (s, 0, 0), .013)
        gun.rivets("iron", [V(s * w * .93, cy + k * dy, cz + t * dz * .52) for k in (-.27, 0, .27)], (0, 0, t), .013)
for y in (y0 + dy * .07, y1 - dy * .07):
    for s in (-1, 1):
        gun.slab("yellow", (s * w * .95, y, cz), (w * .17, dy * .16, dz * 1.03), bevel=.008)
        gun.slab("yellow", (0, y, cz + s * dz * .465), (w * 2.06, dy * .16, dz * .10), bevel=.008)
        gun.rivets("grey", [V(k * w, y, cz + s * dz * .517) for k in (-.75, -.3, .3, .75)], (0, 0, s), .012)
        gun.rivets("grey", [V(s * w * 1.035, y, cz + k * dz) for k in (-.3, .3)], (s, 0, 0), .012)
for k in (-.62, -.21, .21, .62):
    gun.slab("plank", (k * w, y1 - dy * .02, cz), (w * .39, .022, dz * .84), bevel=.004)
for s in (-1, 1):
    ring = pin + side * s * .09 - V(0, .03, 0)
    eye = V(s * w * 1.07, y1 - dy * .05, cz + dz * .04)
    over = V(s * w * 1.02, y1 + .03, cz + dz * .04)
    chain(ring, over)
    chain(over, V(s * w * 1.09, y0 + dy * .28, cz + dz * .04))
    gun.cyl("iron", V(s * w * .97, y0 + dy * .22, cz + dz * .04), V(s * w * 1.14, y0 + dy * .22, cz + dz * .04), .042, 8, .012)
    gun.slab("iron", eye, (.02, .05, .05), bevel=.006)

# ------------------------------------------------------------ sling and stone
hook = tip - top * .07 - axis * .01
gun.part("sling", hook)
gun.loop("iron", hook, side, .027, .008, 8, 3)
gun.loop("iron", hook - V(0, .045, 0), (0, 0, 1), .025, .008, 8, 3)
x_plane = hook[0]
stone_at = cam.x(620, 253, 0) + V(0, LIFT, 0)
stone_at = V(x_plane, stone_at[1], hook[2] + .01)
rs = cam.px(stone_at, 27)
knot = V(x_plane, hook[1] + (stone_at[1] - hook[1]) * .42, hook[2] + .006)
gun.tube("rope", [hook - V(0, .06, 0), knot], .011, 5)
gun.tube("rope", [knot + V(0, .02, 0), knot - V(0, .025, 0)], .024, 6, (True, True))
cam_side = unit(V(-math.sin(math.radians(cam.yaw)), 0, math.cos(math.radians(cam.yaw))))
loop = [knot]
for t in np.linspace(-1.35, math.pi + 1.35, 11)[::-1]:
    loop.append(stone_at + cam_side * math.cos(t) * rs * 1.12 - V(0, math.sin(t) * rs * 1.02, 0))
loop.append(knot)
gun.tube("rope", loop, .012, 5)
gun.part("projectile", stone_at)
rng = np.random.default_rng(3)
g = (1 + 5 ** .5) / 2
ico = [unit(V(*p)) for p in [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g),
                             (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]]
faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7),
         (9, 8, 1)]
jitter = {}


def at(p):
    key = tuple(np.round(p, 4))
    if key not in jitter:
        jitter[key] = stone_at + p * rs * (1 + (rng.random() - .5) * .16)
    return jitter[key]


for f in faces:
    a, b, c = (ico[i] for i in f)
    ab, bc, ca = unit(a + b), unit(b + c), unit(c + a)
    for tri in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)):
        gun.face("iron", [at(p) for p in tri], sum(tri))
gun.marker("muzzle_0", stone_at)

gun.finish("trebuchet", cam)
# the weight and the sling hang from the arm, and the stone lies in the sling
shipkit.nest(shipkit.output("trebuchet"), {"counterweight": "throwing_arm", "sling": "throwing_arm", "projectile": "sling"})
