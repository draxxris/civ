"""The NLOS cannon: a six-legged walking mortar with a faceted hexagonal hull carrying blue plates, a ring of spare rounds
round the turntable and a dark mortar tube raised between two yellow cheeks."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_guns  # noqa: E402
from panel_plates import matched  # noqa: E402
from kit_guns import Gun, V, fit, frame, panel_box, plate, stud, unit  # noqa: E402
from shipkit import nest, output  # noqa: E402

kit_guns.THIN = .065
ANGLES = [math.radians(a) for a in (120, 180, 240, 300)]  # the four legs the concept shows, from +Z towards +X


def radial(angle):
    return V(math.sin(angle), 0, math.cos(angle))


def seen(q, cam):
    pairs = []
    for name, y, pixels in [("k", q["hk"], [(123, 501), (308, 618), (478, 584), (610, 498)]),
                            ("a", q["ha"], [(84, 584), (287, 744), (510, 698), (654, 578)]),
                            ("h", q["hh"], [(197, 553), (336, 618), (444, 609), (535, 550)]),
                            ("a", 0.0, [(92, 618), (290, 792), (518, 743), (648, 610)])]:
        for i, (angle, pixel) in enumerate(zip(ANGLES, pixels)):
            pairs.append((radial(angle + q[f"t{i}"]) * q["r" + name] + V(0, y, 0), pixel))
    return pairs


cam, q = fit(seen, {"t0": .45, "t1": .5, "t2": .6, "t3": .6, "rk": .9, "hk": .5, "ra": 1.0, "ha": .15, "rh": .45, "hh": .35}, yaw=38, pitch=34)

gun = Gun().plated(matched("nlos_cannon", (2.065, 1.489, 1.799), "grey"))  # the built model's extents
rk, hk, ra, ha, rh, hh = (q[k] for k in ("rk", "hk", "ra", "ha", "rh", "hh"))
turns = [q[f"t{i}"] for i in range(4)]
turn = sum(turns) / 4  # the hull's corners
# leg headings from +Z towards +X, every 60 degrees round from the bow
HEADINGS = [turns[1], math.radians(60) + turns[2], *(a + t for a, t in zip(ANGLES, turns))]


def size(at, pixels):
    return cam.px(at, pixels)


unit_px = size((0, hh, 0), 1)

# ------------------------------------------------------------ legs
disc = 22 * unit_px
for n in range(6):
    angle = HEADINGS[n]
    out, across = radial(angle), radial(angle + math.pi / 2)
    hip = out * rh + V(0, hh, 0)
    knee = out * rk + V(0, hk, 0)
    ankle = out * ra + V(0, ha, 0)
    gun.part(f"leg_{n}", hip)

    def joint(c, r, half):
        for s in (-1, 1):
            a = c + across * s * half * .35
            d = half * .65
            gun.turned("yellow", a, across * s, [(0, r * .82), (d * .25, r), (d, r), (d, r * .45, "grey"),
                                                 (d * 1.35, r * .25, "iron"), (d * 1.35, 0.0)], 9)
        gun.cyl("iron", c - across * half * .5, c + across * half * .5, r * .6, 6)

    joint(hip, disc * .95, disc * 1.15)
    side, up, along = frame(knee - hip)
    mid = hip + (knee - hip) * .5
    gun.beam("cream", hip + along * disc * .4, knee - along * disc * .5, disc * 1.6, disc * 1.25, bevel=disc * .25)
    low = -up * disc * .95
    gun.cyl("iron", hip + along * disc + low, hip + (knee - hip) * .55 + low, disc * .34, 8, .006)
    gun.cyl("grey", hip + (knee - hip) * .5 + low, knee - along * disc * .6 + low * .7, disc * .22, 8)
    joint(knee, disc * 1.25, disc * 1.2)
    gun.part(f"shin_{n}", knee)
    side, up, along = frame(ankle - knee, out)
    gun.beam("cream", knee + along * disc * .5 + out * disc * .25, knee + (ankle - knee) * .72 + out * disc * .25,
             disc * 1.55, disc * 1.35, up=out, bevel=disc * .28)
    gun.beam("yellow", knee + along * disc * .2 + out * disc * .55, knee + along * disc * 1.3 + out * disc * .85,
             disc * 1.2, disc * .7, up=out, bevel=disc * .18)
    shin = knee + (ankle - knee) * .36 + out * disc * .98
    gun.slab("grey", shin, (disc * .55, disc * .1, disc * .5), (side, up, along), bevel=.004)
    for t in (-.45, .45):
        gun.box("orange", knee + (ankle - knee) * .66 + out * disc * .95 + side * t * disc, (disc * .3, disc * .1, disc * .3),
                (side, up, along))
    gun.beam("iron", knee + (ankle - knee) * .6, ankle, disc * .7, disc * .7, up=out, bevel=disc * .12)
    gun.cyl("grey", knee + (ankle - knee) * .7 - out * disc * .45, ankle - out * disc * .45, disc * .16, 6)
    joint(ankle, disc * 1.02, disc * .95)
    # the foot: a dark wedge with a toe
    gun.part(f"foot_{n}", ankle)
    foot = out * (ra + disc * .3)
    base = [foot + across * a * disc * 1.15 + out * b * disc for a, b in ((-1, -1.25), (1, -1.25), (.8, 1.7), (-.8, 1.7))]
    top = [foot + across * a * disc * .8 + out * b * disc + V(0, max(ha - disc * .55, disc * .5), 0)
           for a, b in ((-1, -1.0), (1, -1.0), (.8, .7), (-.8, .7))]
    gun.hexa("iron", base, top, {"bottom": "dark"})
    gun.slab("dark", foot + out * disc * 1.25 + V(0, disc * .22, 0), (disc * 1.3, disc * .4, disc * .9),
             (across, V(0, 1, 0), out), bevel=.008)

# ------------------------------------------------------------ hull
gun.part("hull")


def ring_at(radius, y, inset=0.0):
    return [radial(math.radians(60 * n) + turn + inset * d) * radius + V(0, y, 0) for n in range(6) for d in (-1, 1)]


def radius_of(u, v, angle, y):
    p = cam.y(u, v, y)
    return float(p @ radial(angle))


y_low = hh - 26 * unit_px
y_belt = hh + 22 * unit_px
y_top = float(cam.above(600, 455, radial(math.radians(240) + turn) * rh).__getitem__(1)) if False else hh + 82 * unit_px
r_belt = rh + 36 * unit_px
r_top = r_belt - 34 * unit_px
layers = [(rh * .55, y_low - 20 * unit_px), (rh + 6 * unit_px, y_low), (r_belt, y_belt - 12 * unit_px),
          (r_belt, y_belt + 14 * unit_px), (r_top, y_top)]
for k, ((r0, y0), (r1, y1)) in enumerate(zip(layers[:-1], layers[1:])):
    a, b = ring_at(r0, y0, .09), ring_at(r1, y1, .09)
    for i in range(12):
        j = (i + 1) % 12
        quad = [a[i], a[j], b[j], b[i]]
        gun.face("iron" if k == 0 else "cream", quad, sum(quad) / 4 - V(0, (y0 + y1) / 2, 0))
gun.face("cream", ring_at(r_top, y_top, .09), (0, 1, 0))
gun.face("iron", ring_at(rh * .55, y_low - 20 * unit_px, .09), (0, -1, 0))

apothem = math.cos(math.radians(30))


def on_face(n, x, t, out=.004):
    """A place on hull face n (between legs n and n + 1): x across it in radii, t from the belt (0) to the top (1)."""
    angle = math.radians(60 * n + 30) + turn
    normal, across = radial(angle), radial(angle + math.pi / 2)
    y = y_belt + 14 * unit_px + (y_top - y_belt - 14 * unit_px) * t
    r = r_belt + (r_top - r_belt) * t
    lean = unit((normal * (r_top - r_belt) * apothem + V(0, y_top - y_belt - 14 * unit_px, 0)))
    up = lean
    nrm = unit(np.cross(across, up))
    if nrm @ normal < 0:
        nrm = -nrm
    return normal * r * apothem + across * x * r_belt + V(0, y, 0) + nrm * out, (across, up, nrm)


def panel(n, x, t, w, h, cell, thick=.02, studs=True):
    at, axes = on_face(n, x, t, thick / 2)
    gun.slab(cell, at, (w, h, thick), axes, bevel=.008)
    if studs:
        gun.rivets("grey", [at + axes[0] * a * w * .4 + axes[1] * b * h * .36 + axes[2] * thick / 2
                            for a in (-1, 1) for b in (-1, 1)], axes[2], 4.5 * unit_px)


face_h = math.hypot(y_top - y_belt, (r_belt - r_top) * apothem)
# which faces: 2 is the tail (between the legs at 120 and 180), 3 and 4 the starboard quarters


def armour(n):
    """A blue side of the hull: a dark backing showing in the gaps between four bolted plates, a raised hatch with its
    handle on the big one and vent slots on the small one."""
    w, h = r_belt * .74, face_h * .98
    at, (across, up, out) = on_face(n, 0, .34, .008)
    gun.slab("dark", at, (w, h, .016), (across, up, out), bevel=.004)

    def P(x, y, lift):
        return at + across * x * w + up * y * h + out * lift

    def sheet(x0, x1, y0, y1):
        plate(gun, "blue", [P(x0, y0, .022), P(x1, y0, .022), P(x1, y1, .022), P(x0, y1, .022)], out, width=.017,
              lift=.008, radius=.0085)
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            mid = P((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, .011)
            along_ = across if a[1] == b[1] else up
            length = abs(b[0] - a[0]) * w if a[1] == b[1] else abs(b[1] - a[1]) * h
            gun.box("blue", mid, (length, .006, .022), (along_, unit(np.cross(out, along_)), out))

    sheet(-.49, .09, -.48, .48)
    sheet(.13, .49, .06, .48)
    sheet(.13, .49, -.48, .02)
    panel_box(gun, "blue", P(-.20, -.02, .042), (w * .34, h * .46, .018), (across, up, out),
              faces=("x", "-x", "y", "-y", "z"), width=.009, lift=.003, seam=.004, studs=False)
    gun.slab("grey", P(-.20, .09, .062), (w * .18, h * .07, .014), (across, up, out), bevel=.004)
    for k in range(3):
        gun.box("dark", P(.31, -.11 - k * .11, .032), (w * .22, h * .045, .006), (across, up, out))
    for y in (-.3, .3):
        gun.slab("grey", P(-.49, y, .03), (w * .06, h * .16, .022), (across, up, out), bevel=.006)


for n in (1, 3, 4, 0):
    armour(n)
panel(3, .43, .72, 34 * unit_px, 22 * unit_px, "orange", .03, False)
panel(3, .43, .18, 34 * unit_px, 10 * unit_px, "orange", .026, False)
for n in (3, 5):
    panel(n, -.40, .10, 26 * unit_px, 18 * unit_px, "orange", .035, False)
# the tail face: a stepped equipment box with lamps and a lens
panel(2, 0, .45, r_belt * .74, face_h * .9, "cream", .05)
panel(2, -.05, .28, r_belt * .5, face_h * .14, "orange", .075, False)
panel(2, -.05, -.02, r_belt * .42, face_h * .2, "cream", .09)
for x, t in [(.18, .76), (-.02, .66), (-.20, .80)]:
    at, axes = on_face(2, x, t, .05)
    gun.cyl("grey", at, at + axes[2] * .045, 8 * unit_px, 8, .006, "iron")
    gun.cyl("glass", at + axes[2] * .04, at + axes[2] * .055, 4.5 * unit_px, 8)
panel(5, 0, .45, r_belt * .6, face_h * .7, "grey", .03)
# the belly boxes between the hips
for n in range(6):
    angle = math.radians(60 * n + 30) + turn
    gun.slab("grey", radial(angle) * rh * .78 + V(0, y_low - 8 * unit_px, 0), (rh * .42, 40 * unit_px, rh * .35),
             (radial(angle + math.pi / 2), V(0, 1, 0), radial(angle)), bevel=.02)
    a = math.radians(60 * n) + turn
    gun.cyl("iron", radial(a) * r_belt * .5 + V(0, hh, 0), radial(a) * (rh - disc * .3) + V(0, hh, 0), disc * .7, 8, .008)
    corner = radial(a) * r_top * .96 + V(0, y_top - .004, 0)
    gun.slab("yellow" if n % 2 else "grey", corner, (30 * unit_px, 10 * unit_px, 24 * unit_px),
             (radial(a + math.pi / 2), V(0, 1, 0), radial(a)), bevel=.006)

# the aerial with its orange bead
base = radial(math.radians(285) + turn) * r_top * .92 + V(0, y_top, 0)
gun.cyl("grey", base, base + V(0, 22 * unit_px, 0), 10 * unit_px, 8, .006)
gun.tube("iron", [base + V(0, 20 * unit_px, 0), base + V(0, 56 * unit_px, 0)], 3 * unit_px, 4)
gun.cyl("orange", base + V(0, 52 * unit_px, 0), base + V(0, 66 * unit_px, 0), 6 * unit_px, 8, .006)

# ------------------------------------------------------------ turntable and the ring of rounds
rc = r_top * .80
cr = 25 * unit_px
y_ring = y_top + cr * 1.12
gun.cyl("cream", (0, y_top - .01, 0), (0, y_top + 8 * unit_px, 0), rc * .80, 24, .008)
gun.loop("yellow", (0, y_top + 10 * unit_px, 0), (0, 1, 0), rc + cr * .75, 3.5 * unit_px, 24, 3)
for n in range(16):
    p = radial(math.tau * n / 16) * (rc + cr * .75)
    gun.box("yellow", p + V(0, y_top + 5 * unit_px, 0), (6 * unit_px, 14 * unit_px, 6 * unit_px))
chord = 2 * rc * math.sin(math.pi / 8) * .97
for n in range(8):
    angle = math.tau * (n + .5) / 8 + math.radians(cam.yaw * 0) + math.radians(212)
    c = radial(angle) * rc + V(0, y_ring, 0)
    t = radial(angle + math.pi / 2)
    L = chord
    gun.turned("white", c - t * L / 2, t, [
        (0, 0.0, "grey"), (0, cr * .66, "grey"), (L * .04, cr, "orange"), (L * .2, cr * 1.07, "yellow"),
        (L * .27, cr, "white"), (L * .73, cr * 1.07, "yellow"), (L * .8, cr, "orange"), (L * .96, cr * .66, "grey"),
        (L, cr * .6, "grey"), (L, 0.0)], 8)

# ------------------------------------------------------------ the mortar
muzzle = cam.x(566, 120, 0)
breech = cam.x(322, 418, 0)
axis = unit(muzzle - breech)
L = float(np.linalg.norm(muzzle - breech))


def along(u, v):
    return float((cam.x(u, v, 0) - breech) @ axis)


trunnion = breech + axis * along(375, 370)
rb = size(trunnion, 33)
rm = size(muzzle, 30)
collar = along(422, 288)
u1 = size(trunnion, 1)
gun.part("barrel_0", trunnion)
gun.turned("iron", breech, axis, [
    (0, 0.0, "dark"), (0, rb * .8, "grey"), (7 * u1, rb * 1.12, "grey"), (19 * u1, rb * 1.12, "iron"),
    (19 * u1, rb * .95, "grey"), (26 * u1, rb * 1.1, "yellow"), (56 * u1, rb * 1.1, "yellow"), (60 * u1, rb, "iron"),
    (collar - 22 * u1, rb * .96), (collar - 22 * u1, rb * 1.18, "yellow"), (collar - 12 * u1, rb * 1.18, "iron"),
    (collar - 8 * u1, rb * 1.12, "yellow"), (collar + 4 * u1, rb * 1.16, "yellow"), (collar + 6 * u1, rb * 1.1, "grey"),
    (collar + 24 * u1, rb * 1.1, "grey"), (collar + 24 * u1, rm * .93, "iron"), (L - 44 * u1, rm * .93),
    (L - 44 * u1, rm * 1.14, "grey"), (L - 14 * u1, rm * 1.14, "iron"), (L - 14 * u1, rm * 1.07, "grey"),
    (L - 8 * u1, rm * 1.18, "grey"), (L, rm * 1.18, "grey"), (L, rm * .78, "dark"), (L - 40 * u1, rm * .75, "dark"),
    (L - 40 * u1, 0.0)], 24)
side, up, _ = frame(axis)
for t in range(5):
    a = math.tau * (t + .25) / 5
    out = side * math.cos(a) + up * math.sin(a)
    gun.box("yellow", muzzle - axis * 29 * u1 + out * rm * 1.15, (8 * u1, 5 * u1, 24 * u1),
            (unit(np.cross(out, axis)), out, axis))
gun.marker("muzzle_0", muzzle)

# the two cheeks: rounded yellow plates on the trunnions
gun.part("turret_0", (0, y_top, 0))
mx = rb * 1.35
for s in (-1, 1):
    pivot = V(s * mx, trunnion[1], trunnion[2])
    r = 27 * u1
    foot_y = y_top + 4 * u1
    outline = [(trunnion[2] - 40 * u1, foot_y), (trunnion[2] + 44 * u1, foot_y)]
    for a in np.linspace(.15, math.pi - .15, 7):
        outline.append((trunnion[2] + r * math.cos(a), trunnion[1] + r * math.sin(a)))
    gun.side_plate("yellow", outline, s * (mx - 11 * u1), s * (mx + 11 * u1))
    inner = [(trunnion[2] - 17 * u1, trunnion[1] - 56 * u1), (trunnion[2] + 19 * u1, trunnion[1] - 56 * u1),
             (trunnion[2] + 13 * u1, trunnion[1] - 16 * u1), (trunnion[2] - 13 * u1, trunnion[1] - 16 * u1)]
    gun.side_plate("cream" if s > 0 else "orange", inner, s * (mx + 10 * u1), s * (mx + 15 * u1))
    for dy in (-25, -33, -41):
        gun.box("iron", (s * (mx + 16 * u1), trunnion[1] + dy * u1, trunnion[2]), (3 * u1, 3.5 * u1, 20 * u1))
    gun.cyl("grey", pivot - V(14 * u1, 0, 0), pivot + V(14 * u1, 0, 0) + V(s * 3 * u1, 0, 0), 14 * u1, 12, 3 * u1, "iron")
    gun.cyl("iron", pivot, pivot + V(s * 21 * u1, 0, 0), 6 * u1, 8)
    low = V(s * (mx + 14 * u1), trunnion[1] - 50 * u1, trunnion[2])
    gun.cyl("iron", low - V(5 * u1, 0, 0), low + V(5 * u1, 0, 0), 8 * u1, 10, 2 * u1, "grey")
    # the recoil drum behind each cheek
    a = V(s * mx * .7, trunnion[1] + 6 * u1, trunnion[2] + 30 * u1)
    gun.cyl("grey", a - V(13 * u1, 0, 0), a + V(13 * u1, 0, 0), 21 * u1, 12, 4 * u1, "iron")
    gun.beam("iron", (s * mx * .7, foot_y, trunnion[2] + 30 * u1), (a[0], a[1], a[2]), 16 * u1, 22 * u1, up=(0, 0, 1))
gun.cyl("iron", (-mx, trunnion[1], trunnion[2]), (mx, trunnion[1], trunnion[2]), 10 * u1, 10)
gun.cyl("iron", (0, y_top, 0), (0, y_top + 22 * u1, 0), rc * .46, 12, .012)

gun.finish("nlos_cannon", cam)
# the mortar rides in its mount, so that what turns the cheeks turns the tube
parents = {"barrel_0": "turret_0"}
for n in range(6):
    parents.update({f"shin_{n}": f"leg_{n}", f"foot_{n}": f"shin_{n}"})
nest(output("nlos_cannon"), parents)
