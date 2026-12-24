"""The cannon: a bronze barrel on a wooden field carriage with blue yellow-edged cheeks, a split trail joined at its end
and two iron-tyred eight-spoked wheels."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_guns import Gun, V, circle_box, fit, frame, unit  # noqa: E402


def seen(q, cam):
    r, face = q["r"], q["face"]
    pairs = [(V(-face - q["cap"], r, 0), (666, 466))]
    pairs += circle_box(cam, V(-face, r, 0), (1, 0, 0), r, (513, 311, 756, 596))
    pairs += circle_box(cam, V(face, r, 0), (1, 0, 0), r, (267, 190, None, None))
    pairs += [(V(-q["footx"], 0, q["footz"]), (124, 733)), (V(q["footx"], 0, q["footz"]), (49, 650)),
              (V(-q["footx"], q["footh"], q["footz"]), (145, 665)), (V(q["footx"], q["footh"], q["footz"]), (68, 588)),
              (V(-q["trx"], q["try_"], q["trz"]), (569, 328)), (V(q["trx"], q["try_"], q["trz"]), (485, 264))]
    return pairs


cam, q = fit(seen, {"face": .5, "cap": .08, "r": .45, "footx": .3, "footz": -1.2, "footh": .15, "trx": .25,
                    "try_": .55, "trz": .1}, yaw=38, pitch=36)

gun = Gun()
R, face, trx = q["r"], q["face"], q["trx"]
width = R * .17
wx = face - width / 2
cheek = trx * .98


def size(at, pixels):
    return cam.px(at, pixels)


def near(u, v, x=None):
    """(z, y) of a pixel on the starboard side plane."""
    p = cam.x(u, v, -cheek if x is None else x)
    return (p[2], p[1])


# ------------------------------------------------------------ wheels
for i, s in enumerate((-1, 1)):
    centre = V(s * wx, R, 0)
    gun.part(f"wheel_{i}", centre)
    gun.spoked_wheel(centre, (s, 0, 0), R, width, 8, tyre="grey", rim="wood", spoke="wood", hub="yellow", tyre_depth=.08,
                     rim_depth=.14, hub_radius=.17, spoke_width=.095, studs=12, sides=28, turn=-math.tau * .25 / 8)
    gun.ring("grey", centre + V(s * width * .66, 0, 0), (1, 0, 0), R * .235, R * .09, width * .34, 16)
    gun.cyl("yellow", centre + V(s * width * .5, 0, 0), V(s * (face + q["cap"]), R, 0), R * .125, 14, .012)
    gun.ring("yellow", centre - V(s * width * .75, 0, 0), (1, 0, 0), R * .2, R * .07, width * .4, 14)

gun.part("hull")
gun.cyl("iron", (-wx, R, 0), (wx, R, 0), R * .07, 10)

# ------------------------------------------------------------ cheeks: blue boards in a yellow edge, a pale cap on top
outline = [near(*p) for p in [(340, 522), (378, 483), (411, 465), (482, 414), (490, 389), (567, 349), (640, 307),
                              (660, 318), (660, 384), (544, 471), (482, 505), (414, 562), (377, 586)]]
top = outline[:8]
for s in (-1, 1):
    x0, x1 = sorted((s * (cheek - .045), s * (cheek + .035)))
    gun.side_plate("yellow", outline, x0, x1)
    mid = np.mean(outline, 0)
    inner = [tuple(np.array(p) + unit(mid - np.array(p)) * .034) for p in outline]
    gun.side_plate("blue", inner, s * (cheek + .030), s * (cheek + .044))
    for a, b in zip(top[:-1], top[1:]):
        p, e = V(s * (cheek - .006), a[1] + .012, a[0]), V(s * (cheek - .006), b[1] + .012, b[0])
        gun.beam("white", p, e + unit(e - p) * .008, .085, .032, bevel=.008)
    out = s * (cheek + .05)
    boss = cam.x(402, 525, -cheek - .06)
    gun.ring("yellow", (out, boss[1], boss[2]), (1, 0, 0), size(boss, 17), size(boss, 8), .045, 14)
    gun.cyl("yellow", (out - s * .02, boss[1], boss[2]), (out + s * .035, boss[1], boss[2]), size(boss, 7), 10, .008)
    gun.rivets("grey", [V(out, y, z) for z, y in [near(*p) for p in [(361, 529), (384, 564), (439, 465), (450, 508),
                                                                    (505, 428), (600, 362)]]], (s, 0, 0), .017)
    latch = cam.x(505, 415, -cheek - .05)
    gun.slab("iron", (out, latch[1], latch[2]), (.025, .09, .06))
    # the trunnion cap
    at = V(s * trx, q["try_"], q["trz"])
    gun.cyl("grey", at - V(.06, 0, 0), at + V(.06, 0, 0), size(at, 22), 14, .012, "bronze")
    for dz in (-.095, .095):
        strap = V(s * (cheek - .005), at[1] - .035 - dz * .5, at[2] + dz)
        gun.beam("grey", strap - V(0, -dz * .25, dz * .5), strap + V(0, -dz * .25, dz * .5), .095, .035)
        gun.rivets("iron", [strap + V(0, .02, 0)], (0, 1, 0), .018)

# ------------------------------------------------------------ split trail
rear = near(362, 520)
for i, s in enumerate((-1, 1)):
    head = V(s * (cheek - .005), rear[1] - .01, rear[0] + .02)
    foot = V(s * q["footx"], .085, q["footz"] + .05)
    knee = head + (foot - head) * .55 + V(0, .030, 0)
    gun.beam("wood", head, knee, .085, .15, bevel=.012)
    gun.beam("wood", knee - unit(foot - head) * .02, foot, .084, .14, bevel=.012)
    for a, b in ((head, knee), (knee, foot)):
        # the groove between the two planks
        for o in (-.044, .044):
            gun.beam("rope", a + V(o, .0, 0), b + V(o, 0, 0), .002, .008, bevel=0)
    tip = V(foot[0], .075, q["footz"] - .005)
    gun.cyl("wood", tip - V(.043, 0, 0), tip + V(.043, 0, 0), .075, 14, .01)
    band = V(foot[0], .088, q["footz"] + .065)
    side, up, along = frame(foot - knee)
    gun.slab("yellow", band, (.108, .175, .075), (side, up, along), bevel=.012)
    gun.rivets("grey", [band + up * .09], up, .022)
    gun.rivets("grey", [band + side * s * .056 + up * d for d in (-.03, .035)], side * s, .018)
    for t, big in ((.80, .12), (.22, .085)):
        at = head + (foot - head) * t
        at = at + V(0, .030 * min(t, 1 - t) / .45, 0)
        if big > .1:
            gun.slab("grey", at + side * s * .046 - up * .025, (.014, .055, big), (side, up, along))
        else:
            gun.slab("grey", at + up * .078, (.092, .02, big), (side, up, along))
        gun.rivets("iron", [at + up * .09], up, .016)
    # the iron strap where trail meets cheek
    gun.beam("grey", head - along * .03, head + along * .045, .10, .172)
    gun.rivets("iron", [head + up * .09], up, .02)
tail = q["footz"] + .075
gun.beam("wood", (-q["footx"], .10, tail), (q["footx"], .10, tail), .09, .075)
gun.beam("yellow", (-q["footx"] * .7, .10, tail + .05), (q["footx"] * .7, .10, tail + .05), .02, .08)

# transoms and the quoin bed
step = near(378, 483)
rear_y = step[1] - .12
for z, y in [(step[0] + .06, rear_y), (q["trz"] + .12, R - .06)]:
    gun.beam("wood", (-cheek + .03, y, z), (cheek - .03, y, z), .12, .10)
    gun.beam("yellow", (-cheek + .03, y - .058, z), (cheek - .03, y - .058, z), .124, .018)
for k in (-1, 0, 1):
    gun.beam("wood", (k * cheek * .56, rear_y - .05, step[0]), (k * cheek * .56, R - .10, q["trz"]), cheek * .53, .05)

# ------------------------------------------------------------ barrel
muzzle = cam.x(806, 150, 0)
breech = cam.x(372, 388, 0)
axis = unit(muzzle - breech)
trunnion = breech + axis * float((V(0, q["try_"], q["trz"]) - breech) @ axis)
gun.part("barrel_0", trunnion)
L = float(np.linalg.norm(muzzle - breech))


def along(u, v):
    return float((cam.x(u, v, 0) - breech) @ axis)


r0, r1, r2 = size(breech, 46), size(trunnion, 38), size(muzzle, 27)


def taper(s):
    return r0 * .97 + (r2 - r0 * .97) * s / L


profile = [(0, 0.0), (0, r0 * .72), (.012, r0 * .88), (.035, r0 * 1.02), (.085, r0 * 1.02), (.085, r0 * .94)]


def astragal(s, grow=1.13, half=.017):
    profile.extend([(s - half - .012, taper(s)), (s - half, taper(s) * grow), (s + half, taper(s) * grow),
                    (s + half + .012, taper(s))])


astragal(along(452, 350), 1.09, .022)
astragal(along(510, 315), 1.11)
astragal(along(577, 280), 1.13)
astragal(along(625, 254), 1.15)
astragal(along(760, 176), 1.14, .014)
profile += [(L - .12, r2 * 1.0), (L - .08, r2 * 1.14), (L - .045, r2 * 1.27), (L - .025, r2 * 1.29), (L - .02, r2 * 1.17),
            (L, r2 * 1.17), (L, r2 * .66, "dark"), (L - .08, r2 * .62, "dark"), (L - .08, 0.0)]
gun.turned("bronze", breech, axis, profile, 22)
# cascabel
gun.turned("bronze", breech, -axis, [(0, r0 * .55), (.035, r0 * .28), (.065, r0 * .22), (.075, r0 * .33),
                                     (.09, r0 * .33), (.095, r0 * .2)], 14)
ball = breech - axis * (.095 + r0 * .24)
br = r0 * .34
gun.turned("bronze", ball + axis * br, -axis, [(br - br * math.cos(t), br * math.sin(t)) for t in np.linspace(0, math.pi, 8)], 14)
gun.cyl("bronze", (-trx, trunnion[1], trunnion[2]), (trx, trunnion[1], trunnion[2]), size(trunnion, 14), 10)
side, up, _ = frame(axis)
gun.slab("iron", breech + axis * .06 + up * r0 * 1.03, (.016, .014, .05), (side, up, axis), bevel=.004)
gun.marker("muzzle_0", muzzle)

gun.finish("cannon", cam)
