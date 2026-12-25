"""The artillery: a heavy field howitzer with one stubby barrel between two recuperator tubes, a blue breech block, two
spoked wheels on ground pads and two split trail legs ending in rollers and spades."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_guns import Gun, V, circle_box, fit, frame, unit  # noqa: E402


def seen(q, cam):
    face = V(-q["face"], q["r"] + .03, 0)
    pairs = [(face, (546, 531))]
    pairs += circle_box(cam, face, (1, 0, 0), q["r"], (428, 402, 626, 627))
    for x, name, pixel in [(-1, "foot", (170, 757)), (1, "foot", (50, 652))]:
        pairs.append((V(x * q["footx"], .03, q["footz"]), pixel))
    pairs += [(V(-q["rollx"], q["rolly"], q["rollz"]), (200, 721)), (V(q["rollx"], q["rolly"], q["rollz"]), (79, 620)),
              (V(-q["pivx"], q["pivy"], q["pivz"]), (348, 597)), (V(q["pivx"], q["pivy"], q["pivz"]), (215, 523))]
    pairs += circle_box(cam, V(q["face"], q["r"] + .03, 0), (1, 0, 0), q["r"], (193, 302, None, None))
    return pairs


cam, q = fit(seen, {"face": .55, "r": .4, "footx": .5, "footz": -1.1, "rollx": .45, "rolly": .15, "rollz": -1.0,
                    "pivx": .35, "pivy": .3, "pivz": -.4}, yaw=30, pitch=45)

gun = Gun().plated(matched("artillery", (1.316, 1.574, 2.268), "grey"))  # the built model's extents
R = q["r"]
face = q["face"]
tw = R * .36
wx = face - tw / 2
axle = R + .03


def on(u, v, x=0.0):
    return cam.x(u, v, x)


def size(at, pixels):
    return cam.px(at, pixels)


# ------------------------------------------------------------ wheels and their pads
for i, s in enumerate((-1, 1)):
    centre = V(s * wx, axle, 0)
    gun.part(f"wheel_{i}", centre)
    gun.spoked_wheel(centre, (s, 0, 0), R, tw, 14, treads=20, studs=12, spoke_width=.085, tyre_depth=.15,
                     rim_depth=.12, hub_radius=.21)
    gun.part("hull")
    gun.slab("orange", (s * wx, .024, .0), (tw * 1.25, .048, R * 1.0), bevel=.018)
    gun.slab("grey", (s * wx, .006, .0), (tw * 1.45, .014, R * 1.16), bevel=.004)
    gun.loop("grey", (s * (wx + tw * .2), .028, -R * .56), (0, 1, 0), .028, .007, 8)

# ------------------------------------------------------------ carriage
pivy, pivz, pivx = q["pivy"], q["pivz"], q["pivx"]
gun.cyl("iron", (-wx, axle, 0), (wx, axle, 0), .036, 10)
ringz = pivz * .42
ringr = pivx * 1.02
gun.ring("cream", (0, pivy - .01, ringz), (0, 1, 0), ringr, .05, .095, sides=20)
gun.ring("yellow", (0, pivy + .042, ringz), (0, 1, 0), ringr * .985, .02, .012, sides=20)
gun.cyl("iron", (0, pivy - .11, ringz), (0, pivy - .03, ringz), ringr * .72, 16, .01)
for k in range(12):
    t = math.tau * k / 12
    at = V(math.cos(t) * ringr, pivy - .01, ringz + math.sin(t) * ringr)
    gun.rivets("yellow", [at], (math.cos(t), 0, math.sin(t)), .016)
# the two cheeks that hold the trunnions
muzzle = on(627, 41)
breech = on(318, 445)
axis = unit(muzzle - breech)
trunnion = breech + axis * size(breech, 62)
for s in (-1, 1):
    x = s * pivx * .74
    gun.side_plate("cream", [(ringz - .16, pivy - .04), (ringz + .22, pivy - .04), (.14, axle - .03),
                             (trunnion[2] + .085, trunnion[1] + .02), (trunnion[2] + .02, trunnion[1] + .085),
                             (trunnion[2] - .07, trunnion[1] + .03), (ringz - .10, pivy + .12)], x - .028, x + .028)
    gun.cyl("grey", (x - .045, trunnion[1], trunnion[2]), (x + .045, trunnion[1], trunnion[2]), .058, 12, .01, "iron")
    gun.rivets("grey", [V(x + s * .03, pivy + .02 + .07 * k, ringz - .02 + .045 * k) for k in range(4)], (s, 0, 0), .012)
    # the axle box out to the wheel
    gun.beam("cream", (x, pivy + .02, ringz + .1), (s * (wx - tw * .6), axle - .02, 0), .075, .09)
    gun.beam("yellow", (x, pivy + .075, ringz + .1), (s * (wx - tw * .6), axle + .033, 0), .03, .018)
    gun.cyl("iron", (s * (wx - tw * .9), axle, 0), (s * (wx - tw * .45), axle, 0), R * .2, 12, .01)
# the elevating hand wheel and quadrant on the near side
wheel_at = on(467, 420, -pivx * .98)
gun.cyl("grey", (-pivx * .74, wheel_at[1], wheel_at[2]), wheel_at, .028, 8)
gun.valve(wheel_at + V(-.012, 0, 0), (1, 0, 0), size(wheel_at, 20))
gun.loop("cream", (-pivx * .82, wheel_at[1], wheel_at[2]), (1, 0, 0), size(wheel_at, 31), .012, 14)

# ------------------------------------------------------------ split trail
for i, s in enumerate((-1, 1)):
    pivot = V(s * pivx, pivy, pivz)
    end = V(s * q["rollx"], q["rolly"], q["rollz"])
    gun.part(f"leg_{i}", pivot)
    side, up, along = frame(end - pivot)
    gun.beam("cream", pivot + along * .02, end - along * .04, .105, .10, bevel=.014)
    # the white top flange and the orange web
    gun.beam("white", pivot + along * .06 + up * .056, end - along * .09 + up * .056, .085, .016)
    gun.beam("orange", pivot + along * .2 - up * .008, end - along * .15 - up * .008, .122, .07)
    gun.beam("cream", pivot + along * .1 - up * .05, end - along * .1 - up * .05, .12, .02)
    gun.rivets("grey", [pivot + along * t + up * .066 + side * o for t in np.linspace(.12, np.linalg.norm(end - pivot) - .14, 5)
                        for o in (-.028, .028)], up, .010)
    gun.slab("grey", pivot + along * .15 + up * .078, (.066, .026, .13), (side, up, along))
    gun.loop("iron", pivot + along * .15 + up * .096, up, .022, .006, 8)
    # the hinge
    gun.cyl("grey", pivot - side * .075, pivot + side * .075, .062, 14, .012, "iron")
    gun.ring("yellow", pivot + V(s * .076, 0, 0), (1, 0, 0), .040, .014, .014, 12)
    gun.cyl("iron", pivot, pivot + V(s * .095, 0, 0), .018, 8)
    gun.beam("cream", (s * pivx * .8, pivy - .01, ringz - .09), pivot, .09, .085)
    # roller and spade
    gun.cyl("cream", end - side * .062, end + side * .062, .078, 16, .012, "grey")
    gun.cyl("yellow", end - side * .070, end + side * .070, .048, 14, .008)
    gun.cyl("iron", end - side * .082, end + side * .082, .024, 8, .004, "grey")
    gun.beam("orange", end - along * .11 + up * .05, end + along * .02 + up * .082, .075, .034)
    gun.beam("yellow", end + along * .02 + up * .082, end + along * .085 + up * .01, .075, .03)
    foot = V(s * q["footx"], 0, q["footz"])
    gun.beam("iron", end - up * .04, foot + V(0, .05, 0), .045, .045)
    low = [foot + side * a * .085 + along * V(1, 0, 1) * b for a, b in ((-1, -.07), (1, -.07), (1, .075), (-1, .075))]
    for p in low:
        p[1] = 0
    top = [foot + (p - foot) * .68 + V(0, .055, 0) for p in low]
    gun.hexa("cream", low, top, {"bottom": "iron"})
    gun.slab("grey", foot + V(0, .064, 0), (.07, .02, .05), (side, V(0, 1, 0), unit(np.cross(side, V(0, 1, 0)))))

# ------------------------------------------------------------ barrel, cradle and breech
gun.part("barrel_0", trunnion)
length = float(np.linalg.norm(muzzle - breech))
band = float((on(481, 230) - breech) @ axis)
collar = float((on(385, 345) - breech) @ axis)
r0 = size(on(410, 310), 45)
r1 = size(on(481, 230), 40)
r2 = size(muzzle, 32)
gun.turned("grey", breech, axis, [
    (0, 0.0, "iron"), (0, r0 * .9, "iron"), (collar - .02, r0 * .9, "grey"), (collar - .02, r0), (collar + .11, r0),
    (collar + .11, r0 * 1.06, "iron"), (collar + .135, r0 * 1.06, "grey"), (collar + .135, r1 * 1.0), (band - .03, r1 * .99),
    (band - .03, r1 * 1.12, "yellow"), (band + .035, r1 * 1.12, "yellow"), (band + .035, r1 * .86, "grey"),
    (band + .07, r1 * .80), (length - .12, r2 * .92), (length - .07, r2 * 1.06, "iron"), (length, r2 * 1.1, "iron"),
    (length, r2 * .72, "dark"), (length - .06, r2 * .70, "dark"), (length - .06, 0.0)], 22)
gun.marker("muzzle_0", muzzle)
# recuperator tubes either side, and their saddle plates
cx = size(breech, 63)
for s, a, b in [(-1, (372, 458), (481, 309)), (1, (268, 388), (374, 253))]:
    p, e = on(*a, s * cx), on(*b, s * cx)
    d = unit(e - p)
    n = float(np.linalg.norm(e - p))
    rr = size((p + e) / 2, 27)
    gun.turned("white", p, d, [(0, 0.0, "iron"), (0, rr * .7, "iron"), (.02, rr * 1.12, "yellow"), (.075, rr * 1.12, "yellow"),
                               (.075, rr * .95, "white"), (.10, rr), (n - .07, rr), (n - .07, rr * 1.12, "yellow"),
                               (n - .015, rr * 1.12, "yellow"), (n - .015, rr * .8, "cream"), (n, rr * .6, "iron"),
                               (n, 0.0)], 14)
    for t in (.14, n - .11):
        gun.ring("grey", p + d * t, d, rr * 1.04, rr * .2, .016, 12)
    gun.beam("iron", p + d * .12 - V(s * rr, 0, 0), p + d * (n - .12) - V(s * rr, 0, 0), .06, .06)
    gun.cyl("cream", e, e + d * .025, rr * .3, 8)
side, up, along = frame(axis)
# the cradle under the barrel, running up to the blue sight box
top = on(522, 232)
gun.beam("cream", breech + axis * .1 - up * r0 * .9, breech + axis * band * .97 - up * r1 * 1.0, .12, .07, up)
gun.slab("cream", on(521, 268), (.07, .055, size(top, 70)), (side, up, along))
gun.slab("blue", on(540, 250, -.015), (.095, .075, .12), (side, up, along), bevel=.016)
# the breech block: a chamfered blue housing wrapped round the barrel's foot
low, high = 0.0, collar - .015
mid = breech + axis * (low + high) / 2
gun.slab("blue", mid + up * r0 * .28, (cx * 1.45, r0 * 2.1, high - low), (side, up, along), bevel=r0 * .5)
gun.slab("blue", breech + axis * .035 + up * r0 * .3, (cx * 1.62, r0 * 1.8, .09), (side, up, along), bevel=r0 * .4)
gun.ring("iron", breech + axis * (high + .01), axis, r0 * 1.12, r0 * .2, .03, 18)
gun.cyl("iron", breech - axis * .075, breech + axis * .0, r0 * .8, 14, .012)
gun.cyl("grey", breech - axis * .10, breech - axis * .075, r0 * .45, 10, .006)
face_y = r0 * 1.36
for t, x, rad in [(.06, cx * .42, 19), (collar * .7, cx * .02, 11)]:
    at = breech + axis * t + up * (face_y + .025) + side * x
    gun.valve(at, up, size(at, rad))
gun.slab("iron", breech + axis * .06 - side * cx * .25 + up * face_y, (.05, .03, .07), (side, up, along))
gun.slab("yellow", breech + axis * .06 - side * cx * .25 + up * (face_y + .02), (.02, .014, .04), (side, up, along))
gun.slab("grey", breech + axis * collar * .8 - side * cx * .3 + up * face_y, (.05, .025, .03), (side, up, along))
gun.rivets("grey", [breech + axis * t + up * face_y + side * x for t in (.02, collar - .06) for x in (-cx * .55, cx * .55)],
           up, .012)
gun.valve(on(262, 488, .02), up, size(breech, 12))

gun.finish("artillery", cam)
