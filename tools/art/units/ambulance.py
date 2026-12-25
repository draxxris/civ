"""A boxy ambulance: owner-colour hood and skirt, a red side stripe and two roof beacons (no cross or badge)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output  # noqa: E402

v = Vehicle()
v.part("hull")
v.plated(matched("ambulance", (1.056, 1.364, 2.304), "grey"), flush=True)  # the built model's extents
W = 0.40  # half width of the box

v.block("iron", -.26, .26, .22, .40, -.98, .98)
for z in (.64, -.72):
    v.rod("iron", V(-.36, .26, z), V(.36, .26, z), .04, 8)

LOW, BLUE, R0, R1, HIGH = .36, .57, .73, .83, 1.24
WHEEL_R = .235


def panel(cell, s, x, y0, y1, z0, z1, d=.003):
    """A flat painted rectangle on a side at half width x."""
    v.face(cell, [V(s * (x + d), y, z) for y, z in ((y0, z0), (y0, z1), (y1, z1), (y1, z0))], V(s, 0, 0))


def arch(z, r, top):
    """The underside of a side wall over a wheel: (z, y) from aft to fore."""
    return [(z - r, LOW), (z - r * .72, top - .06), (z - r * .34, top), (z + r * .34, top), (z + r * .72, top - .06), (z + r, LOW)]


# the patient box, in two lengths with the rear wheel well between
def box_ring(top):
    return [(0, .60), (W - .14, .60), (W, .60), (W, top - .07), (W - .07, top), (0, top)]


v.loft([(-1.03, box_ring(HIGH - .02)), (-.99, box_ring(HIGH)), (.14, box_ring(HIGH))],
       ["iron", "iron", "white", "white", "white"])
edge = arch(-.72, .33, .60)
for s in (1, -1):
    pts = [(-1.03, LOW)] + edge + [(.16, LOW)]
    for (z0, y0), (z1, y1) in zip(pts[:-1], pts[1:]):
        v.slab("white", [V(s * (W - .06), y0, z0), V(s * (W - .06), y1, z1), V(s * (W - .06), .60, z1), V(s * (W - .06), .60, z0)],
               V(s * .06, 0, 0))
    # blue skirt, red stripe
    panel("blue", s, W, LOW, BLUE, -1.03, -1.05 + .02)
    panel("blue", s, W, LOW, BLUE, -.39, .16)
    panel("blue", s, W, BLUE - .02, BLUE + .03, -1.03, -.39, .002)
    panel("red", s, W, R0, R1, -1.03, .16, .004)
    # wheel arch flare
    flare = [(-.72 - .34, .42), (-.72 - .24, .60), (-.72 - .11, .65), (-.72 + .11, .65), (-.72 + .24, .60), (-.72 + .34, .42)]
    for (z0, y0), (z1, y1) in zip(flare[:-1], flare[1:]):
        v.beam("grey", V(s * (W + .015), y0, z0), V(s * (W + .015), y1, z1), .07, .05, up=(0, 1, 0))
    # corner marker lamps and the locker hatches
    v.block("white", s * W, s * (W + .02), 1.05, 1.14, .02, .11)
    v.block("white", s * W, s * (W + .02), 1.07, 1.16, -.99, -.91)
    v.block("grey", s * W, s * (W + .014), .72, .84, -1.00, -.91)
    v.block("grey", s * W, s * (W + .016), .54, .63, -.39, -.30)
    # running boards
    for z0, z1 in ((-.38, -.12), (-.07, .22), (.26, .43)):
        v.block("grey", s * .34, s * (W + .09), .27, .32, z0, z1)
        for k in (.34, .66):
            v.block("steel", s * (W + .005), s * (W + .09), .32, .327, z0 + (z1 - z0) * k - .012, z0 + (z1 - z0) * k + .012)
    v.block("red", s * .30, s * .38, .66, .78, -1.045, -1.03)

# the side door of the box, on the left (+x) and right
for s in (1, -1):
    v.block("grey", s * W, s * (W + .010), .44, 1.10, -.25, .09)
    v.block("white", s * W, s * (W + .016), .46, 1.08, -.235, .075)
    panel("blue", s, W + .016, .46, BLUE, -.235, .075, .002)
    panel("red", s, W + .016, R0, R1, -.235, .075, .003)
    v.block("grey", s * (W + .015), s * (W + .028), .87, 1.04, -.19, .03)
    v.block("sky", s * (W + .027), s * (W + .032), .895, 1.015, -.165, .005)
    v.block("iron", s * (W + .015), s * (W + .035), .73, .755, -.20, -.12)

# rear doors and bumper
v.block("grey", -.008, .008, .46, 1.14, -1.045, -1.03)
for x in (-.19, .19):
    v.block("sky", x - .11, x + .11, .88, 1.05, -1.04, -1.033)
v.block("iron", -.42, .42, .32, .44, -1.11, -1.02)
for s in (1, -1):
    v.block("yellow", s * .34, s * .44, .34, .39, -1.13, -1.07)

# cab: doors up to the window line, then pillars and roof
C = 0.385
WAIST = .90
cab_edge = arch(.64, .34, .62)
for s in (1, -1):
    pts = [(.14, LOW)] + [p for p in cab_edge if p[0] < .78] + [(.78, LOW + .24)]
    pts = [(.14, LOW), (.30, LOW), (.39, .56), (.52, .62), (.76, .62)]
    for (z0, y0), (z1, y1) in zip(pts[:-1], pts[1:]):
        v.slab("white", [V(s * (C - .05), y0, z0), V(s * (C - .05), y1, z1), V(s * (C - .05), WAIST, z1), V(s * (C - .05), WAIST, z0)],
               V(s * .05, 0, 0))
    v.face("blue", [V(s * (C + .003), y, z) for z, y in ((.14, LOW), (.30, LOW), (.39, .56), (.39, BLUE), (.14, BLUE))], V(s, 0, 0))
    v.face("blue", [V(s * (C + .003), y, z) for z, y in ((.39, .56), (.52, .62), (.76, .62), (.76, .66), (.39, BLUE + .03))], V(s, 0, 0))
    panel("red", s, C, R0, R1, .14, .72, .004)
    v.block("iron", s * C, s * (C + .012), .84, .865, .22, .32)
    # window with its frame, the leading edge raked with the windscreen
    v.face("white", [V(s * C, y, z) for z, y in ((.14, WAIST), (.76, WAIST), (.53, 1.16), (.14, 1.16))], V(s, 0, 0))
    v.face("iron", [V(s * (C + .004), y, z) for z, y in ((.215, .92), (.70, .92), (.515, 1.13), (.215, 1.13))], V(s, 0, 0))
    v.face("sky", [V(s * (C + .008), y, z) for z, y in ((.23, .935), (.675, .935), (.51, 1.115), (.23, 1.115))], V(s, 0, 0))
    # mirrors
    v.rod("iron", V(s * C, .92, .66), V(s * .47, .96, .69), .016, 5)
    v.block("iron", s * .44, s * .525, .90, 1.10, .66, .72)
    v.block("yellow", s * .50, s * .528, .93, .98, .65, .73)
    v.rod("yellow", V(s * .36, .84, .76), V(s * .46, .84, .76), .022, 8)

v.block("iron", -C + .05, C - .05, .40, .62, .14, .76)
# windscreen
v.face("white", [V(-C, .93, .775), V(C, .93, .775), V(C - .02, 1.17, .525), V(-C + .02, 1.17, .525)], V(0, 1, 1))
v.face("iron", [V(-.355, .945, .772), V(.355, .945, .772), V(.34, 1.155, .553), V(-.34, 1.155, .553)], V(0, 1, 1))
v.face("sky", [V(x, y, z + .006) for x, y, z in ((-.34, .958, .758), (.34, .958, .758), (.325, 1.14, .569), (-.325, 1.14, .569))],
       V(0, 1, 1))
for x in (-.14, .12):
    v.beam("iron", V(x, .975, .75), V(x + .17, 1.0, .725), .012, .012)
v.face("white", [V(-C, WAIST, .76), V(C, WAIST, .76), V(C, .93, .775), V(-C, .93, .775)], V(0, 0, 1))


# cab roof: a hump rising from the screen head to the box
def roof_ring(low, top, half):
    return [(0, low), (half - .02, low), (half, low + .02), (half - .08, top), (0, top)]


v.loft([(.14, roof_ring(1.14, HIGH + .005, C + .01)), (.34, roof_ring(1.14, HIGH + .005, C + .005)),
        (.55, roof_ring(1.14, 1.20, C - .01))], ["white", "white", "white", "white"])

for s in (1, -1):
    x, z = s * .15, .37
    v.block("grey", x - .07, x + .07, HIGH - .005, HIGH + .022, z - .065, z + .065)
    v.hexa("red", [V(x - .057, HIGH + .02, z - .052), V(x + .057, HIGH + .02, z - .052), V(x + .057, HIGH + .02, z + .052), V(x - .057, HIGH + .02, z + .052)],
           [V(x - .044, HIGH + .125, z - .038), V(x + .044, HIGH + .125, z - .038), V(x + .044, HIGH + .125, z + .030), V(x - .044, HIGH + .125, z + .030)])
# roof vent
v.hexa("grey", [V(-.08, HIGH, -.02), V(.08, HIGH, -.02), V(.08, HIGH, .09), V(-.08, HIGH, .09)],
       [V(-.065, HIGH + .045, -.01), V(.065, HIGH + .045, -.01), V(.065, HIGH + .03, .08), V(-.065, HIGH + .03, .08)])
for x in (-.035, .005, .045):
    v.block("steel", x - .012, x + .012, HIGH + .04, HIGH + .052, -.01, .06)


# hood and front wings
def hood_ring(top, half, low=.60):
    return [(0, low), (half - .06, low), (half, low + .02), (half, top - .09), (half - .09, top - .012), (0, top)]


v.loft([(.76, hood_ring(.935, C)), (.96, hood_ring(.86, C - .03)), (1.04, hood_ring(.78, C - .05, .50))],
       ["iron", "iron", "blue", "blue", "blue"], caps=("blue", "blue"))
v.hexa("blue", [V(-.14, .88, .77), V(.14, .88, .77), V(.11, .84, .99), V(-.11, .84, .99)],
       [V(-.14, .945, .78), V(.14, .945, .78), V(.11, .875, .99), V(-.11, .875, .99)])
for s in (1, -1):
    v.block("blue", s * .28, s * .355, .44, .62, .96, 1.04)
    flare = [(.64 - .35, .40), (.64 - .25, .60), (.64 - .11, .66), (.64 + .12, .66), (.64 + .27, .60), (.64 + .37, .46)]
    for (z0, y0), (z1, y1) in zip(flare[:-1], flare[1:]):
        run = V(0, y1 - y0, z1 - z0) * (.028 / ((y1 - y0) ** 2 + (z1 - z0) ** 2) ** .5)  # overlap the joints
        v.beam("blue", V(s * .385, y0, z0) - run, V(s * .385, y1, z1) + run, .09, .055)
    v.block("white", s * .383, s * .395, .70, .735, .84, .93)

# grille, lamps, bumper and tow hooks
v.block("iron", -.21, .21, .50, .755, 1.03, 1.065)
for k in range(4):
    v.block("steel", -.19, .19, .535 + k * .052, .55 + k * .052, 1.063, 1.072)
v.block("blue", -C + .05, C - .05, .46, .52, .98, 1.045)
for s in (1, -1):
    v.block("orange", s * .215, s * .375, .52, .73, 1.02, 1.07)
    v.block("iron", s * .24, s * .35, .55, .70, 1.068, 1.075)
    v.lathe(V(s * .295, .625, 1.075), (0, 0, 1), [(0, .058, None), (.012, .05, "grey"), (.014, .032, "steel"), (.016, 0, "lens")], 12)
v.block("iron", -.42, .42, .37, .50, .99, 1.10)
v.block("orange", -.40, .40, .34, .375, 1.0, 1.11)
for s in (1, -1):
    v.block("orange", s * .38, s * .43, .37, .50, .99, 1.07)
    v.block("iron", s * .385, s * .43, .37, .49, .90, 1.0)
    v.lathe(V(s * .30, .43, 1.10), (0, 0, 1), [(0, .022, None), (.008, .018, "grey"), (.009, 0, "lens")], 8)
    v.path("yellow", [V(s * .15, .46, 1.10), V(s * .15, .45, 1.15), V(s * .15, .39, 1.16), V(s * .15, .38, 1.11)], .017, 5)

# where the idling truck's exhaust puffs out (src/Ariel.Godot/Idle/TruckExhaust.cs); draws nothing
v.part("hull")
v.marker("puff_1", V(-.30, .29, -1.12))

for i, z in enumerate((.64, -.72)):
    for k, s in enumerate((1, -1)):
        v.wheel(f"wheel_{i * 2 + k}", V(s * .36, WHEEL_R, z), WHEEL_R, .17, hub="iron", rim="steel", treads=16, sides=18)

v.write(output("ambulance"))
