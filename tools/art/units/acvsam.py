"""The air-defence carrier: an eight-wheeled cab with an owner-colour flank, a flat radar and two tilted rocket pods aft."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output  # noqa: E402

v = Vehicle()
v.part("hull")
v.plated(matched("acvsam", (1.15, 1.735, 3.064), "grey"), flush=True)  # the built model's extents
W, DECK, ROOF, BED = 0.45, 0.98, 1.04, 0.80


def ring(bottom, low, belly, chine, roof_x, roof, wide=W):
    return [(0, bottom), (wide - .14, bottom), (wide - .03, low), (wide, belly), (wide, chine), (roof_x, roof), (0, roof)]


# the armoured body: tall box amidships, cab, windshield, nose
body = [
    (-0.20, ring(.34, .40, .46, .76, .34, DECK)),
    (0.66, ring(.30, .36, .43, .76, .34, DECK)),
    (1.02, ring(.30, .36, .43, .76, .35, ROOF)),
    (1.34, ring(.28, .34, .42, .76, .34, ROOF)),
    (1.52, ring(.28, .34, .42, .70, .34, .745)),
    (1.72, ring(.34, .36, .42, .56, .36, .60, .43)),
]
v.loft(body, ["iron", "iron", "iron", "white", "white", "white"])

side_x = lambda y: W if y <= .76 else W - (y - .76) / (DECK - .76) * (W - .34)
# owner flank: from the bumper up behind the cab door to the roof edge
v.paint_side("blue", [(1.72, .36), (1.72, .50), (1.35, .62), (1.04, DECK), (.66, DECK), (.62, .36), (1.02, .33)],
             side_x, [.30, .76, DECK], .004)
# raised side plates
for s in (1, -1):
    v.block("cream", s * W, s * (W + .014), .48, .74, .24, .60)
    v.block("grey", s * W, s * (W + .016), .46, .76, -.18, .19)

# rear flatbed on a narrow frame, with side lockers and the tail
v.block("grey", -.40, .40, .62, BED, -1.14, -.20)
v.block("iron", -.26, .26, .30, .62, -1.08, -.20)
for s in (1, -1):
    v.block("grey", s * .38, s * W, .60, BED + .04, -.66, -.22)
    v.block("grey", s * .38, s * W, .64, BED + .04, -.94, -.68)
    v.hexa("grey", [V(s * .38, .48, -1.14), V(s * .45, .48, -1.14), V(s * .45, .48, -1.02), V(s * .38, .48, -1.02)],
           [V(s * .38, BED + .06, -1.18), V(s * .45, BED + .06, -1.18), V(s * .45, BED + .06, -.96), V(s * .38, BED + .06, -.96)])
    v.block("orange", s * .36, s * .47, .43, .48, -1.17, -1.02)
    # orange suspension struts between the axles
    for z in (.71, -.31):
        v.block("orange", s * .29, s * .37, .24, .62, z - .03, z + .03)
        v.beam("orange", V(s * .33, .30, z), V(s * .33, .44, z + .16), .04, .04)
    v.block("iron", s * .20, s * .30, .18, .34, -.70, 1.20)

# front: bumper rail, lamp housings, hooks and the step
v.block("orange", -.45, .45, .295, .365, 1.70, 1.78)
for s in (1, -1):
    v.block("white", s * .27, s * .455, .42, .59, 1.64, 1.775)
    for x in (.315, .405):
        v.lathe(V(s * x, .505, 1.775), (0, 0, 1), [(0, .045, None), (.008, .042, "iron"), (.01, 0, "lens")], 10)
    v.rod("orange", V(s * .22, .30, 1.76), V(s * .22, .25, 1.80), .022)
    v.path("orange", [V(s * .43, .40, 1.14), V(s * .50, .17, 1.15), V(s * .50, .17, 1.31), V(s * .43, .40, 1.32)], .018, 4)
    # mirrors on arms
    v.path("steel", [V(s * .44, .74, 1.46), V(s * .55, .80, 1.50), V(s * .55, .95, 1.50)], .012, 4)
    v.block("iron", s * .525, s * .575, .86, 1.04, 1.48, 1.52)
    v.block("orange", s * .535, s * .565, .80, .85, 1.49, 1.53)
    v.block("orange", s * .40, s * .43, .90, .97, 1.08, 1.13)
    v.block("cream", s * .405, s * .425, .84, .875, .92, 1.02)
    # side windows lying on the cab's sloping shoulders
    zy = [(1.20, .80), (1.43, .78), (1.34, .96), (1.20, .96)]
    v.face("iron", [V(s * (side_x(y) + .004) if z <= 1.34 else s * .452, y, z) for z, y in zy], V(s, .4, .2))
    v.face("glass", [V(s * (side_x(y) + .010) if z <= 1.34 else s * .457, y, z)
                     for z, y in [(1.215, .815), (1.40, .80), (1.325, .94), (1.215, .94)]], V(s, .4, .2))

# windshield across the sloped front
front = lambda y: 1.34 + (ROOF - y) / (ROOF - .745) * .18
v.face("iron", [V(x, y, front(y) + .005) for x, y in ((-.34, .76), (.34, .76), (.325, 1.01), (-.325, 1.01))], V(0, .6, 1))
for s in (1, -1):
    v.face("glass", [V(s * x, y, front(y) + .012) for x, y in ((.01, .78), (.315, .78), (.30, .99), (.01, .99))],
           V(0, .6, 1))
v.block("white", -.27, .27, .60, .655, 1.62, 1.67)
v.rod("grey", V(-.17, .67, 1.645), V(.17, .67, 1.645), .016)

# cab roof: hump over the windshield, louvred vent, hatches, aerials
v.hexa("white", [V(-.30, ROOF, 1.12), V(.30, ROOF, 1.12), V(.30, ROOF, 1.37), V(-.30, ROOF, 1.37)],
       [V(-.27, ROOF + .09, 1.14), V(.27, ROOF + .09, 1.14), V(.27, ROOF + .09, 1.31), V(-.27, ROOF + .09, 1.31)])
for x in (-.22, -.15):
    v.block("glass", x - .025, x + .025, ROOF + .02, ROOF + .07, 1.342, 1.368)
v.block("cream", -.02, .26, ROOF, ROOF + .035, .92, 1.10)
for k in range(5):
    v.block("iron", .0 + k * .05, .022 + k * .05, ROOF + .035, ROOF + .045, .94, 1.08)
v.block("cream", -.28, .28, ROOF - .02, ROOF + .02, .74, .90)
v.block("white", -.24, .24, DECK, DECK + .03, -.16, .18)
v.block("grey", -.30, .30, DECK, DECK + .018, .22, .34)
for i, s in enumerate((1, -1)):
    v.part(f"whip_{i + 1}", pivot=V(s * .33, DECK, .72))  # lashes while driving (src/Ariel.Godot/Ride)
    v.rod("iron", V(s * .33, DECK, .72), V(s * .34, DECK + .26, .70), .012, 4)
    v.part("hull")
    v.path("grey", [V(s * .30, DECK + .02, .30), V(s * .30, DECK + .05, .42), V(s * .30, DECK + .02, .54)], .01, 4)

# radar: a flat panel on a ribbed pedestal
R = V(0, DECK, .54)
v.part("hull")
v.lathe(R, (0, 1, 0), [(0, .22, None), (.04, .21, "cream"), (.05, .16, "grey"), (.07, .15, "cream"), (.07, 0, "cream")], 16)
v.part("radar_0", pivot=R + V(0, .07, 0))
v.lathe(R, (0, 1, 0), [(.07, .09, None), (.10, .09, "steel"), (.11, .065, "grey"), (.14, .08, "steel"),
                       (.16, .055, "grey"), (.26, .055, "steel")], 10)
tilt = math.radians(10)
up = V(0, math.cos(tilt), -math.sin(tilt))
face = V(0, math.sin(tilt), math.cos(tilt))
C = V(0, DECK + .42, .55)


def panel(cell, w, h, d0, d1, cut=.035):
    outline = [(-w / 2 + cut, -h / 2), (w / 2 - cut, -h / 2), (w / 2, -h / 2 + cut), (w / 2, h / 2 - cut),
               (w / 2 - cut, h / 2), (-w / 2 + cut, h / 2), (-w / 2, h / 2 - cut), (-w / 2, -h / 2 + cut)]
    v.slab(cell, [C + V(x, 0, 0) + up * y + face * d0 for x, y in outline], face * (d1 - d0))


panel("cream", .58, .42, 0, .06)
panel("white", .44, .30, .058, .068, .02)
panel("grey", .42, .28, -.035, .002, .02)
for s in (1, -1):
    v.path("steel", [C + V(s * .29, -.1, 0) , C + V(s * .33, -.09, -.02), C + V(s * .33, .08, -.02), C + V(s * .29, .10, 0)], .012, 4)
v.block("yellow", .10, .18, DECK + .08, DECK + .16, .66, .73)
v.part("hull")

# launcher cradle on the bed
P = V(0, 1.02, -.66)
v.lathe(V(0, BED, -.62), (0, 1, 0), [(0, .26, None), (.05, .25, "steel"), (.05, 0, "grey")], 14)
for s in (1, -1):
    v.hexa("grey", [V(s * .15, BED, -.80), V(s * .25, BED, -.80), V(s * .25, BED, -.42), V(s * .15, BED, -.42)],
           [V(s * .15, P[1] + .05, -.72), V(s * .25, P[1] + .05, -.72), V(s * .25, P[1] + .05, -.56), V(s * .15, P[1] + .05, -.56)])
    v.path("orange", [V(s * .265, BED + .04, -.50), V(s * .265, P[1] + .07, -.56), V(s * .265, P[1] + .07, -.70),
                      V(s * .265, BED + .04, -.78)], .022, 4)

v.part("launcher", pivot=P)
el = math.radians(36)
ax = V(0, math.sin(el), math.cos(el))
up = V(0, math.cos(el), -math.sin(el))
x = V(1, 0, 0)
M = V(0, 1.22, -.70)  # middle of the pods
LEN, WIDE, HIGH = .98, .52, .52


def at(cx, a, b, c):
    """a across, b up, c along, from the middle of the pod at cx"""
    return M + x * (cx + a) + up * b + ax * c


def pod_box(cell, cx, a0, a1, b0, b1, c0, c1):
    v.hexa(cell, [at(cx, a0, b0, c0), at(cx, a1, b0, c0), at(cx, a1, b0, c1), at(cx, a0, b0, c1)],
           [at(cx, a0, b1, c0), at(cx, a1, b1, c0), at(cx, a1, b1, c1), at(cx, a0, b1, c1)])


front = LEN / 2
v.block("steel", -.10, .10, P[1] - .05, P[1] + .05, P[2] - .05, P[2] + .05)
v.beam("steel", P, M + up * (-.16), .22, .10)
v.beam("grey", M + up * (-.05) - ax * .2, M + up * (-.05) + ax * .2, .10, .24)
for s in (1, -1):
    cx = s * .29
    w, h = WIDE / 2, HIGH / 2
    pod_box("grey", cx, -w + .02, w - .02, -h + .02, h - .02, -front + .03, front - .08)
    # ribbed casing
    for k in range(3):
        c0 = -front + .09 + k * .22
        for b0, b1 in ((-h + .035, -.008), (.008, h - .035)):
            pod_box("cream", cx, -w + .005, w - .005, b0, b1, c0, c0 + .20)
        for a0, a1 in ((-w + .035, -.008), (.008, w - .035)):
            pod_box("cream", cx, a0, a1, h - .03, h - .005, c0, c0 + .20)
    # yellow frames at both ends
    for c0, c1 in ((-front, -front + .07), (front - .10, front + .03)):
        pod_box("yellow", cx, -w, w, h - .055, h, c0, c1)
        pod_box("yellow", cx, -w, w, -h, -h + .055, c0, c1)
        pod_box("yellow", cx, -w, -w + .055, -h + .055, h - .055, c0, c1)
        pod_box("yellow", cx, w - .055, w, -h + .055, h - .055, c0, c1)
    pod_box("steel", cx, -w + .05, w - .05, -h + .05, h - .05, front - .09, front - .07)
    for row, b in enumerate((.12, -.005, -.13)):
        for col, a in enumerate((-.135, 0, .135)):
            if row == 0 and col < 2:
                continue
            v.lathe(at(cx, a, b, front - .07), ax, [(0, .05, None), (.07, .05, "grey"), (.085, .043, "iron"),
                                                    (.17, 0, "red")], 8)
    pod_box("yellow", cx, -.17, .07, .065, h - .02, front + .005, front + .04)
    v.marker(f"muzzle_{1 if s > 0 else 2}", at(cx, 0, 0, front + .10))

for i, z in enumerate((.98, .55, -.05, -.55)):
    for k, s in enumerate((1, -1)):
        v.wheel(f"wheel_{i * 2 + k}", V(s * .45, .215, z), .215, .17)

v.write(output("acvsam"))
