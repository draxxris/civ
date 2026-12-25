"""The mobile artillery: a tracked self-propelled howitzer, its faceted casemate turret set aft with blue rear flanks, a long
barrel with a slotted muzzle brake and a recuperator drum on top, seven road wheels a side."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_guns import Gun, V, fit, frame, panel_box, panels, plate, stud, unit  # noqa: E402


def seen(q, cam):
    tx, yr, za, zb = q["tx"], q["yr"], q["za"], q["zb"]
    wr, yt, zr = q["wr"], q["yt"], q["zr"]
    return [(V(-tx, q["ys"], q["zs"]), (295, 686)), (V(-tx, yr, za), (356, 670)), (V(-tx, yr, (za + zb) / 2), (513, 567)),
            (V(-tx, yr, zb), (653, 476)), (V(-tx, q["yf"], q["zf"]), (700, 422)),
            (V(-wr, yt, zr), (221, 464)), (V(wr, yt, zr), (96, 352)),
            (V(-wr, yt, q["zm"]), (449, 347)), (V(wr, yt, q["zm2"]), (373, 262)),
            # the bottom of the near track on the ground
            (V(-tx, 0, za), (362, 701))]


cam, q = fit(seen, {"tx": .55, "yr": .15, "za": -.8, "zb": .8, "ys": .2, "zs": -1.1, "yf": .25, "zf": 1.1, "wr": .35,
                    "yt": 1.0, "zr": -1.0, "zm": 0.0, "zm2": .1}, yaw=38, pitch=38)

gun = Gun().plated(matched("mobile_artillery", (1.065, 1.198, 2.865), "grey"))  # the built model's extents
tx, yr, za, zb = q["tx"], q["yr"], q["za"], q["zb"]
wr, yt, zr, zm = q["wr"], q["yt"], q["zr"], q["zm"]
TW = cam.px((-tx, yr, 0), 44)  # track width
RR = yr - .03  # road wheel radius, the track under it


def on(u, v, x):
    return cam.x(u, v, x)


# ------------------------------------------------------------ running gear
step = (zb - za) / 6
count = 0
for side_name, s in (("track_right", -1), ("track_left", 1)):
    x_out = s * tx
    mid = s * (tx - TW / 2)
    run = [(q["zs"], q["ys"], RR * .82), (za, yr, RR), (zb, yr, RR), (q["zf"], q["yf"], RR * .82),
           (zb - step * .5, max(q["yf"], yr) + RR * .65, .03), (za + step * .5, max(q["ys"], yr) + RR * .65, .03)]
    gun.part(side_name)
    gun.track(mid - TW / 2, mid + TW / 2, run, .032, pitch=.104)
    wheels = [(q["zs"], q["ys"], RR * .80)] + [(za + step * k, yr, min(RR * .98, step * .49)) for k in range(7)] + [
        (q["zf"], q["yf"], RR * .80)]
    for k, (z, y, r) in enumerate(wheels):
        centre = V(mid + s * TW * .12, y, z)
        gun.part(f"wheel_{count}", centre)
        count += 1
        half = TW * .42
        gun.turned("rubber", centre - V(s * half, 0, 0), (s, 0, 0), [
            (0, 0.0, "dark"), (0, r * .8), (half * .5, r), (half * 1.7, r), (half * 2, r * .9), (half * 2, r * .66, "grey"),
            (half * 1.6, r * .58, "iron"), (half * 1.66, r * .28, "iron"), (half * 2.15, r * .24), (half * 2.15, 0.0)], 10)
        if k in (0, 8):
            for t in range(8):
                a = math.tau * t / 8
                gun.box("iron", centre + V(s * half * .5, math.sin(a) * r * 1.04, math.cos(a) * r * 1.04),
                        (half * .8, r * .2, r * .2))
    gun.part("hull")
    gun.cyl("dark", (s * (tx - TW), yr, za), (s * (tx - TW), yr, zb), .03, 6)

# ------------------------------------------------------------ hull
gun.part("hull")


def zy(u, v, x=-tx):
    p = on(u, v, x)
    return (p[2], p[1])


shoulder = tx - TW * .02
low_y = max(q["ys"], yr) + RR * .72 + .02
tail_top = zy(268, 578)
tail_bottom = zy(226, 628)
step_top = zy(578, 410)
nose = zy(735, 376)
chin = zy(744, 394)
deck = (tail_top[1] + step_top[1]) / 2
outline = [(tail_bottom[0], low_y), (tail_top[0], deck), (step_top[0], deck), (step_top[0] + .08, deck + .015),
           (nose[0], nose[1]), (chin[0] + .02, chin[1] - .02), (q["zf"] - .12, low_y)]
# The front edge has depth: the middle third runs out to the nose, and from halfway down the glacis the outer thirds
# turn down to a lower one.
middle = (shoulder - .006) / 3
hinge = ((outline[3][0] + nose[0]) / 2, (outline[3][1] + nose[1]) / 2)
drop = (nose[0], chin[1] + .012)  # the outer nose
cheek = outline[:4] + [hinge, drop] + outline[5:]
gun.side_plate("white", outline, -middle, middle)
for s in (-1, 1):
    gun.side_plate("white", cheek, s * middle, s * shoulder)
    plate(gun, "white", [V(s * x, y + .001, z) for x, z, y in
                         ((middle, hinge[0], hinge[1]), (shoulder - .004, hinge[0], hinge[1]),
                          (shoulder - .004, drop[0], drop[1]), (middle, drop[0], drop[1]))], (0, 1, .5))


def cheek_y(z):
    """The height of the outer glacis's front slope at z."""
    return hinge[1] + (drop[1] - hinge[1]) * (z - hinge[0]) / (drop[0] - hinge[0])


# two yellow rectangles on the turned-down corners
slant = unit(V(0, drop[1] - hinge[1], drop[0] - hinge[0]))
rise = np.cross(slant, V(1, 0, 0))
rise = rise if rise[1] > 0 else -rise
for s in (-1, 1):
    z = hinge[0] + (drop[0] - hinge[0]) * .45
    gun.slab("yellow", V(s * .31, cheek_y(z), z) + rise * .018, (.13, .012, .085), (V(1, 0, 0), rise, slant))
gun.side_plate("cream", [(za - .12, yr * .55), (tail_bottom[0], low_y + .01), (q["zf"] - .1, low_y + .01),
                         (zb + .05, yr * .55)], -(tx - TW * 1.06), tx - TW * 1.06)
rear_z = tail_bottom[0]
for s in (-1, 1):
    # the rear fenders that drop over the track ends (the outer glacis covers the front ones)
    lip = (s * (tx - TW * .45), max(q["ys"], yr) + RR * .9, q["zs"] - RR * .55)
    gun.beam("white", (s * (tx - TW * .45), deck - .02, tail_top[0] + .02), lip, TW * 1.08, .024)
    # side skirt panels and their yellow dashes
    # the sponson side as a row of separate plates, a lower and an upper course
    x = s * (shoulder + .002)
    edges = np.linspace(tail_bottom[0] + .05, q["zf"] - .14, 6)
    for z0, z1 in zip(edges[:-1], edges[1:]):
        # the upper course stays under the outer glacis where that slopes away
        top0, top1 = (deck - .004 if z < step_top[0] else
                      min(deck - .02, float(np.interp(z, (outline[3][0], hinge[0]), (outline[3][1], hinge[1]))) - .008)
                      for z in (z0, z1))
        mid_y = low_y + (deck - low_y) * .52
        plate(gun, "white", [V(x, low_y + .006, z0), V(x, low_y + .006, z1), V(x, mid_y, z1), V(x, mid_y, z0)], (s, 0, 0), stud_step=2)
        plate(gun, "white", [V(x, mid_y, z0), V(x, mid_y, z1), V(x, top1, z1), V(x, top0, z0)], (s, 0, 0), stud_step=2)
    # the fender strip over the track, in lengths
    for z0, z1 in zip(edges[:-1], edges[1:]):
        panel_box(gun, "white", (s * (tx - TW * .5), low_y - .012, (z0 + z1) / 2), (TW * 1.0, .024, z1 - z0 - .004),
                  faces=("x" if s > 0 else "-x", "y"), width=.012, studs=False)
    gun.slab("yellow", (s * (shoulder + .022), low_y + .025, -.3), (.012, .025, .26), bevel=.003)
    # lamps and tow hooks
    gun.slab("orange", (s * (tx - TW * .9), deck - .07, rear_z - .0), (.07, .045, .05), bevel=.008)
    gun.loop("iron", (s * tx * .45, low_y - .05, rear_z - .03), (1, 0, 0), .035, .012, 8)
    gun.slab("iron", (s * (tx - TW * .45), cheek_y(nose[0] - .1) + .02, nose[0] - .1), (.10, .06, .045), bevel=.008)
    gun.loop("grey", (s * (tx - TW * .45), cheek_y(nose[0] - .1) + .065, nose[0] - .1), (0, 0, 1), .032, .007, 8)
gun.slab("orange", (-tx * .2, deck - .08, rear_z + .0), (.16, .025, .04), bevel=.004)
gun.slab("grey", (0, low_y + .04, rear_z - .0), (tx * .8, .12, .06), bevel=.012)
# stowage boxes on the rear deck corners and the doors on the tail plate
for s in (-1, 1):
    c = V(s * (shoulder - .12), deck, tail_top[0] + .11)
    panel_box(gun, "cream", c + V(0, .035, 0), (.2, .07, .18), width=.014)
    gun.slab("iron", c + V(0, .078, 0), (.09, .012, .022), bevel=.003)
    gun.slab("yellow", c + V(s * .11, .02, 0), (.012, .024, .08), bevel=.003)
slope_a, slope_b = V(0, low_y + .01, tail_bottom[0] - .004), V(0, deck - .006, tail_top[0] - .004)
for k in range(4):
    x0, x1 = -shoulder + .01 + (2 * shoulder - .02) * k / 4, -shoulder + .01 + (2 * shoulder - .02) * (k + 1) / 4
    plate(gun, "white", [V(x0, slope_a[1], slope_a[2]), V(x1, slope_a[1], slope_a[2]), V(x1, slope_b[1], slope_b[2]),
                         V(x0, slope_b[1], slope_b[2])], (0, .3, -1))
# the rear deck plates either side of the turret
for s in (-1, 1):
    for z0, z1 in ((tail_top[0] + .22, -.62), (-.62, -.22), (-.22, .18), (.18, step_top[0])):
        x0, x1 = sorted((s * (shoulder - .004), s * (shoulder * .55)))
        plate(gun, "white", [V(x0, deck, z0), V(x1, deck, z0), V(x1, deck, z1), V(x0, deck, z1)], (0, 1, 0))
gun.tube("grey", [V(-shoulder + .05, deck, tail_top[0] + .05), V(-shoulder + .05, deck + .2, tail_top[0] + .04)], .008, 4)

# glacis hatches
slope = V(0, nose[1] - deck, nose[0] - step_top[0])
along = unit(slope)
up = unit(np.cross(along, V(1, 0, 0)))
if up[1] < 0:
    up = -up
run = np.linalg.norm(slope)
nose_w = shoulder - .006
glacis = [V(-nose_w, deck, step_top[0]) + up * .002, V(nose_w, deck, step_top[0]) + up * .002,
          V(nose_w, nose[1], nose[0]) + up * .002, V(-nose_w, nose[1], nose[0]) + up * .002]
panels(gun, "white", [V(math.copysign(middle, p[0]), p[1], p[2]) for p in glacis], up, 1, 2, width=.024)
for x, t, w, l in [(-.22, .3, .2, .17), (0, .72, .24, .15)]:
    c = V(x, deck, step_top[0]) + along * run * t + up * .022
    panel_box(gun, "cream", c, (w, .024, l), (V(1, 0, 0), up, along), faces=("x", "-x", "y", "z", "-z"), width=.014)
    gun.slab("iron", c + up * .022, (w * .4, .012, .022), (V(1, 0, 0), up, along), bevel=.003)

# ------------------------------------------------------------ turret
ws = min(wr * 1.22, tx * .99)
base = on(262, 572, -ws)[1]
base = max(min(base, deck + .05), deck - .06)
mid_y = base + (yt - base) * .62
blue_z = zr + (zm - zr) * .70
gun.part("turret_0", (0, deck, (zr + zm) / 2))
front = on(528, 408, -ws * .92)[2]
C = wr * .40
# stations: z, half widths (bottom, shoulder, roof), heights (bottom, shoulder, roof)
stations = [(zr - .15, wr * .80, ws * .86, wr * .86, base + .10, mid_y - .045, yt - .10),
            (zr, wr * 1.04, ws, wr, base, mid_y, yt),
            (blue_z, wr * 1.06, ws, wr, base, mid_y, yt),
            (zm, wr * 1.04, ws, wr * .98, base, mid_y, yt),
            (front, wr * .92, ws * .88, wr * .70, deck - .01, deck + (mid_y - deck) * .72, deck + (yt - deck) * .68)]


def ring(st):
    z, wb, wm, wt, yb, ym, y = st
    return [V(-wb, yb, z), V(-wm, ym, z), V(-wt, y, z), V(-C, y, z), V(C, y, z), V(wt, y, z), V(wm, ym, z), V(wb, yb, z)]


for k, (a, b) in enumerate(zip(stations[:-1], stations[1:])):
    ra, rb = ring(a), ring(b)
    for i in range(8):
        j = (i + 1) % 8
        quad = [ra[i], ra[j], rb[j], rb[i]]
        mid = sum(quad) / 4
        out = mid - V(0, (base + yt) / 2, mid[2])
        cell = "iron" if i == 7 else "white" if i == 3 or k >= 2 else "blue"
        if i == 7:
            gun.face(cell, quad, out)
            continue
        # long faces are cut in two along the hull
        pieces = 2 if np.linalg.norm(rb[i] - ra[i]) > .30 else 1
        for p in range(pieces):
            t0, t1 = p / pieces, (p + 1) / pieces
            part = [ra[i] + (rb[i] - ra[i]) * t0, ra[j] + (rb[j] - ra[j]) * t0, ra[j] + (rb[j] - ra[j]) * t1,
                    ra[i] + (rb[i] - ra[i]) * t1]
            plate(gun, cell, part, out)
rear = ring(stations[0])
# the rear face: blue outer thirds round a white middle
lo, hi = base + .10, yt - .10
for cell, pts in [("blue", [rear[0], rear[1], rear[2], rear[3], V(-C, lo, zr - .15)]),
                  ("white", [V(-C, lo, zr - .15), rear[3], rear[4], V(C, lo, zr - .15)]),
                  ("blue", [V(C, lo, zr - .15), rear[4], rear[5], rear[6], rear[7]])]:
    plate(gun, cell, pts, (0, 0, -1))
nose_ring = ring(stations[-1])
plate(gun, "white", [nose_ring[i] for i in (0, 1, 2, 5, 6, 7)], (0, 0, 1))


def hatch(cell, x, z, w, l, y):
    panel_box(gun, cell, (x, y + .016, z), (w, .024, l), width=.014)
    gun.slab("grey", (x, y + .036, z - l * .3), (w * .28, .012, .018), bevel=.003)


# roof plates
length = blue_z - zr
for x in (-(wr + C) / 2, (wr + C) / 2):
    hatch("blue", x, zr + length * .54, (wr - C) * .86, length * .78, yt)
hatch("white", 0, zr + length * .45, C * 1.75, length * .66, yt)
span = front - blue_z
for x, z, w, l in [(-wr * .45, zm - .14, wr * .72, .2), (-wr * .45, zm + .09, wr * .66, .2), (wr * .5, blue_z + .11, wr * .6, .17)]:
    y = yt if z < zm else yt - (z - zm) / (front - zm) * (yt - stations[-1][6]) + .004
    hatch("white", x, z, w, l, y)
for s in (-1, 1):
    # the yellow trim along the flank, doors and handles
    a, b, c = on(380, 528, -ws), on(487, 468, -ws), on(530, 405, -ws * .93)
    ylow = base + .055
    gun.beam("yellow", (s * (ws * .995), ylow, blue_z + .02), (s * (ws * .995), ylow, zm + .02), .02, .032, bevel=.003)
    gun.beam("yellow", (s * (ws * .995), ylow, zm + .02), (s * (ws * .93), deck + (mid_y - deck) * .55, front - .02), .02, .032,
             bevel=.003)
    gun.beam("yellow", (s * (ws * .995), ylow, zr + .06), (s * (ws * .995), ylow, zr + .2), .022, .032, bevel=.003)
    door = (s * (ws * .93), (base + mid_y) / 2 + .02, zr + (blue_z - zr) * .68)
    panel_box(gun, "blue", (s * (ws - .004), (base + mid_y) / 2 + .02, door[2]), (.028, (mid_y - base) * .66, .2), faces=("x" if s > 0 else "-x", "y", "z", "-z"), width=.016)
    for dy in (.06, -.02):
        gun.slab("grey", (s * (ws + .008), (base + mid_y) / 2 + dy, door[2]), (.02, .022, .09), bevel=.004)
    panel_box(gun, "white", (s * (ws - .006), (base + mid_y) / 2 + .03, zm - .05), (.03, (mid_y - base) * .66, .24), faces=("x" if s > 0 else "-x", "y", "z", "-z"), width=.016)
# the sight head and its aerial
sx, sz = wr * .42, on(268, 290, wr * .42)[2]
sz = float(np.clip(sz, zr + .2, zm))
gun.cyl("white", (sx, yt, sz), (sx, yt + .035, sz), .095, 14, .008)
gun.cyl("iron", (sx, yt + .03, sz), (sx, yt + .10, sz), .055, 10)
gun.slab("grey", (sx, yt + .15, sz), (.12, .095, .12), bevel=.02)
for dy in (-.052, .052):
    gun.slab("yellow", (sx, yt + .15 + dy, sz), (.13, .022, .13), bevel=.01)
gun.slab("glass", (sx, yt + .15, sz + .072), (.085, .06, .012), bevel=.003)
gun.tube("grey", [V(sx - .14, yt, sz + .02), V(sx - .14, yt + .24, sz + .02)], .009, 5)
gun.cyl("white", (sx - .14, yt + .22, sz + .02), (sx - .14, yt + .27, sz + .02), .017, 6, .006)

# ------------------------------------------------------------ the gun
muzzle = on(795, 90, 0)
root = on(452, 302, 0)
axis = unit(muzzle - root)


def at(u, v):
    return float((on(u, v, 0) - root) @ axis)


L = float(np.linalg.norm(muzzle - root))
collar = at(566, 236)
r_big, r_thin, r_brake = cam.px(root + axis * collar * .5, 23), cam.px(root + axis * L * .75, 12), cam.px(muzzle, 25)
brake = L - cam.px(muzzle, 56)
gun.part("barrel_0", root + axis * .05)
gun.turned("iron", root, axis, [
    (-.22, 0.0, "iron"), (-.22, r_big * 1.2), (collar * .38, r_big * 1.2), (collar * .38, r_big * 1.04, "grey"),
    (collar - .07, r_big), (collar - .07, r_big * 1.1, "yellow"), (collar - .015, r_big * 1.1), (collar, r_big * .98, "yellow"),
    (collar + .012, r_big * 1.08, "yellow"), (collar + .045, r_big * 1.08, "yellow"), (collar + .045, r_thin * 1.2, "iron"),
    (collar + .08, r_thin), (brake - .12, r_thin), (brake - .12, r_thin * 1.3, "yellow"), (brake - .065, r_thin * 1.3, "iron"),
    (brake - .065, r_thin), (brake - .02, r_thin), (brake + .04, r_brake * .8), (brake + .06, r_brake), (L - .02, r_brake),
    (L, r_brake * .78), (L, r_thin * .9, "dark"), (L - .1, r_thin * .85, "dark"), (L - .1, 0.0)], 24)
side, up, _ = frame(axis)
for s in (-1, 1):
    for k in (.36, .72):
        c = root + axis * (brake + (L - brake) * k)
        gun.box("dark", c + side * s * r_brake * .93, (r_brake * .2, r_brake * 1.0, (L - brake) * .22), (side, up, axis))
gun.box("dark", root + axis * (brake + (L - brake) * .55) + up * r_brake * .93, (r_brake * .75, r_brake * .2, (L - brake) * .4),
        (side, up, axis))
a, b = on(397, 297, 0), on(497, 240, 0)
drum = cam.px(a, 15)
gun.cyl("grey", a, b, drum, 18, drum * .35, "iron")
gun.ring("iron", a + (b - a) * .62, b - a, drum * 1.06, drum * .2, .02, 12)
gun.beam("iron", a + (b - a) * .3 - up * drum, a + (b - a) * .8 - up * drum, .06, .06, up)
gun.marker("muzzle_0", muzzle)
# the mantlet cradle the barrel rides in
gun.part("turret_0")
m = root - axis * .02
gun.slab("grey", (0, m[1] - .06, m[2]), (.30, .16, .24), bevel=.04)
for s in (-1, 1):
    gun.slab("orange", (s * .165, m[1] - .09, m[2] + .1), (.04, .035, .14), bevel=.006)

gun.finish("mobile_artillery", cam)
