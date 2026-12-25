"""A wartime halftrack with twin guns: truck nose, owner-colour cab under a tan soft top, a steel bed behind on tracks."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import curved, matched  # noqa: E402
from kit_vehicles import V, Vehicle, output, recolour, unit  # noqa: E402
import kit_vehicles_ww2 as ww2  # noqa: E402

recolour("sky", (212, 166, 104), "cloth")  # canvas: no metal sheen
recolour("white", (208, 206, 194))

v = Vehicle()
v.part("hull")
LOOK = matched("halftrack", (1.359, 1.975, 3.438), "grey")
v.plated(LOOK, flush=True)  # the built model's extents
ww2.chassis(v, -1.05, (ww2.FRONT_Z,))
ww2.nose(v, "white", "blue", "yellow", "yellow", "yellow", "cream")

# open-windowed cab
C, FLOOR = .45, .66
v.block("iron", -C + .02, C - .02, FLOOR - .08, FLOOR, .64, 1.20)
for s in (1, -1):
    v.block("blue", s * (C - .05), s * C, FLOOR, 1.22, .64, 1.20)
    for z in (.73, 1.14):
        v.block("iron", s * C, s * (C + .003), .72, 1.21, z, z + .008)
    v.block("cream", s * C, s * (C + .018), 1.09, 1.12, .76, .86)
    # windscreen posts, mirror, the canvas quarter behind the door
    v.beam("white", V(s * (C - .03), 1.22, 1.17), V(s * (C - .045), 1.58, 1.10), .05, .05, up=(0, 0, 1))
    v.block("sky", s * (C - .04), s * (C + .004), 1.22, 1.58, .63, .80)
    v.path("cream", [V(s * C, 1.10, 1.14), V(s * .56, 1.265, 1.22), V(s * .57, 1.35, 1.22)], .013, 5)
    v.block("cream", s * .52, s * .62, 1.30, 1.42, 1.20, 1.235)
    # seats
    v.block("dark", s * .08, s * .38, FLOOR, .92, .74, 1.02)
    v.block("dark", s * .08, s * .38, .92, 1.265, .70, .79)
v.block("blue", -C + .05, C - .05, FLOOR, 1.22, .64, .69)
v.block("blue", -C + .05, C - .05, 1.12, 1.24, 1.15, 1.20)
v.block("sky", -C + .02, C - .02, 1.22, 1.58, .63, .68)
for y0, y1 in ((1.24, 1.265), (1.42, 1.58)):
    z = 1.17 if y0 < 1.3 else 1.108
    v.block("white", -C + .03, C - .03, y0, y1, z - .02, z + .02)
v.beam("white", V(0, 1.24, 1.167), V(0, 1.56, 1.104), .03, .03, up=(0, 0, 1))
v.face("glass", [V(-C + .06, 1.265, 1.150), V(C - .06, 1.265, 1.150), V(C - .07, 1.42, 1.10), V(-C + .07, 1.42, 1.10)], V(0, 0, -1))
tilt = lambda y: [(0, y - .04), (C - .02, y - .04), (C + .02, y), (C - .02, y + .09), (C * .62, y + .14), (0, y + .15)]
v.loft([(.62, tilt(1.42)), (.72, tilt(1.57)), (.96, tilt(1.55)), (1.13, tilt(1.58))],
       ["sky"] * 5, caps=("sky", "sky"))
wheel_hub = V(.22, 1.10, .98)
rim = [wheel_hub + V(math.cos(math.tau * k / 12) * .13, math.sin(math.tau * k / 12) * .10, -math.sin(math.tau * k / 12) * .07)
       for k in range(13)]
v.tube("iron", rim, .018, 4)
v.rod("iron", wheel_hub, V(.22, .92, 1.14), .022, 5)

# the steel bed
B0, B1, BW, BED, TOP = -1.06, .56, .58, .76, 1.18
v.block("cream", -BW + .02, BW - .02, BED - .09, BED, B0, B1)
for x in (-.30, 0, .30):
    v.block("steel", x - .006, x + .006, BED, BED + .003, B0 + .05, B1 - .05)
for z in (B0 + .022, B1 - .022):
    v.block("white", -BW + .04, BW - .04, BED - .06, TOP, z - .022, z + .022)
    v.block("yellow", -BW, BW, TOP, TOP + .035, z - .028, z + .028)
for s in (1, -1):
    v.block("white", s * (BW - .04), s * BW, BED - .09, TOP, B0, B1)
    v.block("yellow", s * (BW - .052), s * (BW + .012), TOP, TOP + .035, B0, B1)
    for z in (B1 - .03, .22, -.18, -.58, B0 + .03):
        v.block("grey", s * BW, s * (BW + .016), BED - .08, TOP, z - .014, z + .014)
        v.box("steel", V(s * (BW + .022), TOP - .08, z), (.014, .03, .03), skip=((0, -s),))
    # the fender arching over the track
    arch = [(.56, .52), (.36, .71), (.10, .80), (-.70, .80), (-.95, .75), (-1.07, .62)]
    for (z0, y0), (z1, y1) in zip(arch[:-1], arch[1:]):
        v.beam("yellow", V(s * (BW + .012), y0, z0), V(s * (BW + .012), y1, z1), .06, .045)
    v.block("red", s * .42, s * .50, .62, .68, B0 - .015, B0 + .01)
    # ammunition boxes on the bed
    for z0, y1 in ((.36, 1.29), (-1.01, 1.31), (-.82, 1.27)):
        v.block("olive", s * .34, s * .52, BED, y1, z0, z0 + .17)
        v.block("yellow", s * .34, s * .52, y1, y1 + .018, z0, z0 + .17)

# tracks: a big wheel fore and aft, two small bogie wheels between
ROAD = [(.10, .33, .27), (-.22, .20, .15), (-.52, .22, .15), (-.84, .36, .25)]
for s in (1, -1):
    side = "left" if s > 0 else "right"
    v.track(f"track_{side}", s * .48, .22, ROAD, links=.08, thick=.035)
    for k, (z, y, r) in enumerate(ROAD):
        name = f"wheel_{2 + k * 2 + (s < 0)}"
        v.part(name, pivot=V(s * .48, y, z))
        v.disc_wheel(V(s * .545, y, z), r - .005, .09, "grey", "steel")
    v.part("hull")
    v.rod("iron", V(s * .20, .34, -.37), V(s * .56, .34, -.37), .045, 8)
    v.beam("grey", V(s * .60, .34, -.37), V(s * .60, .20, -.22), .035, .06)
    v.beam("grey", V(s * .60, .34, -.37), V(s * .60, .22, -.52), .035, .06)
    v.beam("steel", V(s * .60, .30, -.60), V(s * .60, .46, -.14), .03, .05)
    v.block("steel", s * .57, s * .63, .29, .40, -.43, -.31)

# turntable, cradle and shields
T = V(0, BED, -.22)
v.lathe(T, (0, 1, 0), [(0, .38, None), (.07, .37, "steel"), (.08, .31, "grey"), (.13, .29, "steel"), (.13, 0, "grey")], 16)
v.part("turret_0", pivot=T + V(0, .13, 0))
v.lathe(T + V(0, .13, 0), (0, 1, 0), [(0, .20, None), (.08, .15, "grey"), (.08, 0, "grey")], 12)
for s in (1, -1):
    v.hexa("grey", [V(s * .12, .97, -.36), V(s * .17, .97, -.36), V(s * .17, .97, -.02), V(s * .12, .97, -.02)],
           [V(s * .12, 1.36, -.24), V(s * .17, 1.36, -.24), V(s * .17, 1.36, -.06), V(s * .12, 1.36, -.06)])
    # curved shield in three facets, rimmed in yellow
    cols = [(.20, -.06), (.31, -.02), (.43, -.03), (.53, -.09)]
    xs, zs = zip(*cols)

    def shield(x, t, off):
        """The shield's surface: x across, t up, `off` forward of its back."""
        y = .98 + (np.interp(x, xs, (1.76, 1.72, 1.72, 1.72)) - .98) * t
        return V(s * x, y, np.interp(x, xs, zs) - .03 * t + off)

    for off, forward in ((.022 - LOOK.lift, 1), (LOOK.lift, -1)):  # one panel a face, with no seam at the bends
        curved(v, "white", lambda x, t: shield(x, t, off), (xs[0], xs[-1]), (0, 1), hint=V(0, 0, forward), nu=12, nv=4,
               width=LOOK.skin["width"], seam=LOOK.skin["seam"], edge=LOOK.skin["edge"], lift=LOOK.lift, bevelled=True,
               rivets=.22, rivet=LOOK.skin["rivet"], rivet_cell="grey")
    for (x0, z0), (x1, z1) in zip(cols[:-1], cols[1:]):
        v.beam("yellow", V(s * x0, 1.76 if x0 < .25 else 1.73, z0 - .02), V(s * x1, 1.72, z1 - .02), .04, .035)
    for x, z in (cols[0], cols[-1]):
        v.beam("yellow", V(s * x, .98, z + .01), V(s * x, 1.75, z - .02), .032, .032, up=(0, 0, 1))
    v.rod("steel", V(s * .36, 1.36, .0), V(s * .36, 1.36, .05), .02, 6)
    v.lathe(V(s * .19, 1.17, -.12), (s, 0, 0), [(0, .09, None), (.04, .085, "yellow"), (.045, .04, "orange"), (.05, 0, "iron")], 10)
v.block("iron", .16, .30, .95, 1.18, -.52, -.36)

# the guns, laid aft and up; the muzzles are over the tail
el = math.radians(31)
d = V(0, math.sin(el), -math.cos(el))
up = V(0, math.cos(el), math.sin(el))
for i, s in enumerate((1, -1)):
    a = V(s * .095, 1.18, .22)
    v.part(f"barrel_{i}", pivot=a + d * .38)
    v.parents[f"barrel_{i}"] = "turret_0"

    def at(t, h=0.0):
        return a + d * t + up * h

    v.beam("iron", at(0), at(.46), .09, .14, up=up)
    v.beam("steel", at(.08, .085), at(.36, .085), .06, .04, up=up)
    v.rod("iron", at(.06, -.09), at(.60, -.09), .032, 6)
    v.rod("iron", at(.44), at(.78), .060, 10)
    v.rod("steel", at(.76), at(1.28), .034, 8)
    v.rod("iron", at(.72), at(.77), .068, 10)
    v.rod("iron", at(1.28), at(1.45), .050, 10)
    v.rod("iron", at(1.45), at(1.48), .040, 8)
    v.marker(f"muzzle_{i + 1}", at(1.485))

# a longer cab: everything from the windscreen's foot forward moves ahead, the bed and tracks stay put
CAB_EXTRA = .24
for name, surfaces in v.parts.items():
    for store in surfaces.values():
        store[0] = [p + np.outer(p[:, 2] > .90, (0, 0, CAB_EXTRA)) for p in store[0]]
v.wheel("wheel_0", V(ww2.WHEEL_X, ww2.WHEEL_R, ww2.FRONT_Z + CAB_EXTRA), ww2.WHEEL_R, .21, treads=14)
v.wheel("wheel_1", V(-ww2.WHEEL_X, ww2.WHEEL_R, ww2.FRONT_Z + CAB_EXTRA), ww2.WHEEL_R, .21, treads=14)

# where the idling truck's exhaust puffs out (src/Ariel.Godot/Idle/TruckExhaust.cs); draws nothing
v.part("hull")
v.marker("puff_1", V(-.32, .42, -1.12))

v.write(output("halftrack"))
