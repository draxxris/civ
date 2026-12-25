"""The V-1 flying bomb as the concept draws it: a riveted cigar of a fuselage with a blue waist, straight mid wings,
the pulsejet carried above the after body on a saddle, and a tailplane with a fin at each end (none under the jet)."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_flight import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

kit_air.LIGHT_SEAM = .66
ship = Ship()
plate_up(ship, matched("v1", (0.91, 0.31, 1.0)))  # the built model's extents
ship.part("airframe")

CY = .090  # the fuselage's axis; its belly is the lowest point
body = Body(width=[(-.50, .004), (-.45, .022), (-.36, .048), (-.24, .072), (-.08, .089), (.10, .090), (.24, .084),
                   (.36, .068), (.43, .048), (.48, .024), (.50, .002)], centre=CY)
ZS = [-.50, -.43, -.34, -.265, -.215, -.09, .01, .11, .22, .295, .345, .385, .45, .50]


def skin_cell(i, z, a):
    if -.09 < z < .11:
        return "blue"
    if -.265 < z < -.215 or .345 < z < .385:
        return "yellow"
    return "white"


body.skin(ship, ZS, skin_cell, sectors=8, seg=3, caps=(True, False), shade_below=.86)
# rows of rivets beside the joints
for z in (-.34, -.285, -.195, -.075, -.005, .025, .095, .205, .280, .40):
    for k in range(20):
        a = TAU * (k + .5) / 20
        p = body.point(z, a)
        bolt(ship, p, V(p[0], p[1] - CY, 0), .0036, "grey")
for z, a, r in ((.315, math.pi / 2, .017), (.415, math.pi / 2 + .35, .011), (.25, math.pi / 2 - .5, .012),
                (.415, math.pi / 2 - .8, .009)):
    p = body.point(z, a)
    n = unit(V(p[0], p[1] - CY, .012))
    revolve(ship, p, n, [(-.006, r, "grey"), (.0025, r, "white"), (.0035, r * .8, "white"), (.004, .0005, None)], 14, 1)

# wings: blue inboard, white outboard, a yellow band and an orange rounded tip
for side, wing in zip((1, -1), pair([(.05, .095, -.095, 0, .013), (.19, .080, -.085, .004, .010),
                                     (.40, .050, -.070, .010, .006), (.43, .042, -.064, .011, .005),
                                     (.447, .024, -.050, .012, .0035), (.455, .002, -.030, .012, .002)],
                                    origin=(0, CY - .012, 0))):
    wing.skin(ship, spans=[.05, .19, .40, .43, .447, .455], chords=(0, .2, .68, 1),
              cells=lambda i, j, s: ("blue", "white", "yellow", "orange", "orange")[i], under="white",
              caps=(False, True))
    wing.edge(ship, .68, .09, .39, r=.0022, cell="iron")
    for s in (.19, .30):
        wing.rib(ship, s, .02, .98, r=.0018, cell="steel")
    for s in np.linspace(.10, .38, 9):
        for c in (.14, .62):
            bolt(ship, wing.point(s, c, 1), V(0, 1, 0), .0032, "grey")

# the pulsejet: rounded cap, yellow collar, a long tapering pipe and an open mouth aft
JY = CY + .160
revolve(ship, (0, JY, .155), (0, 0, -1),
        [(0, .001, "steel"), (.008, .022, "steel"), (.022, .037, "steel"), (.045, .046, "yellow"), (.080, .049, "white"),
         (.200, .045, "white"), (.330, .037, "white"), (.405, .033, "steel"), (.455, .035, "dark"),
         (.455, .026, "dark"), (.400, .023, "dark"), (.398, .001, None)], 24, 4)
revolve(ship, (0, JY, .102), (0, 0, -1), [(0, .046, "yellow"), (.003, .054, "yellow"), (.027, .054, "yellow"),
                                          (.030, .046, None)], 24, 1)
for z in (.02, -.10, -.18):
    r = float(np.interp(.155 - z, [.08, .20, .33], [.049, .045, .037]))
    line(ship, [V(r * math.sin(TAU * k / 24), JY + r * math.cos(TAU * k / 24), z) for k in range(25)], .0017, "steel")
# the saddle that carries it, forward, and a thin strut aft
block(ship, "steel", (0, CY + .100, .020), (.030, .040, .075), c=.008)
revolve(ship, (0, CY + .078, .020), (0, 1, 0), [(0, .044, "yellow"), (.020, .038, "yellow"), (.028, .022, None)], 16, 1)
rod(ship, (0, CY + .055, -.215), (0, JY - .025, -.215), .008, "steel", 10)

# tailplane with a rounded-top fin at each end
TZ, TY = -.415, CY + .006
for s in (1, -1):
    fin(ship, "white", [V(s * .012, TY, TZ + .050), V(s * .165, TY, TZ + .018), V(s * .165, TY, TZ - .055),
                        V(s * .012, TY, TZ - .060)], (0, 1, 0), .012, rivets=True)
    line(ship, [V(s * .03, TY + .0075, TZ - .030), V(s * .160, TY + .0075, TZ - .030)], .0018, "steel")
    x = s * .170
    fin(ship, "white", [V(x, TY - .040, TZ + .028), V(x, TY + .072, TZ - .012), V(x, TY + .072, TZ - .070),
                        V(x, TY - .040, TZ - .070)], (1, 0, 0), .014)
    fin(ship, "yellow", [V(x, TY + .072, TZ - .012), V(x, TY + .090, TZ - .026), V(x, TY + .094, TZ - .044),
                         V(x, TY + .088, TZ - .062), V(x, TY + .072, TZ - .070)], (1, 0, 0), .016)
    fin(ship, "yellow", [V(x, TY - .040, TZ + .028), V(x, TY - .040, TZ - .070), V(x, TY - .056, TZ - .052),
                         V(x, TY - .056, TZ + .006)], (1, 0, 0), .016)
    line(ship, [V(x + s * .008, TY - .036, TZ - .040), V(x + s * .008, TY + .068, TZ - .040)], .0018, "steel")

ship.exhaust("early", V(0, JY, -.30), .028, .20)
write(ship, "v1")
