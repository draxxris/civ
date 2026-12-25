"""Heavy jet bomber: long swept wings, eight engines in four twin pods, a tall fin and an orange line down the side."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

kit_air.LIGHT_SEAM = .66

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("b52", (1.55, 0.5, 1.51)), spine=True)  # the built model's extents
Y = .17
body = Body([(-.74, .012), (-.62, .030), (-.45, .052), (-.25, .068), (.35, .074), (.55, .070), (.64, .055), (.69, .035),
             (.71, .006)], top=[(-.74, .012), (-.62, .032), (-.45, .056), (-.25, .070), (.35, .074), (.55, .076), (.62, .066),
                                (.66, .040), (.71, .008)],
            centre=[(-.74, Y + .045), (-.45, Y + .014), (-.25, Y), (.55, Y), (.71, Y - .030)], power=2.3)
body.skin(ship, [-.74, -.60, -.47, -.34, -.21, -.08, .06, .20, .32, .44, .55], cells="white", sectors=8, seg=2, nz=1,
          caps=(False, False))
body.skin(ship, [.55, .63, .69, .71], cells="white", sectors=8, seg=2, nz=1, w=.003, caps=(False, False))
for a in (-.38, math.pi + .38):
    body.stripe(ship, -.60, .55, a, .34, "orange", out=.0025, n=14)
    body.stripe(ship, .55, .68, a, .34, "orange", out=.0025, n=4)
for z in (-.33, .23, .50):
    body.seam_ring(ship, z, .0065, "yellow", n=16)
# cockpit glazing: two rows of panes and the yellow chin, clear of the plates and fine enough not to cut into the nose
L = lift_of(ship)
for a0, a1 in ((.45, 1.02), (1.06, 1.54), (1.60, 2.08), (2.12, 2.69)):
    for z0, z1 in ((.575, .615), (.622, .660)):
        patch(ship, "glass", lambda z, a: body.point(z, a, .0035 + L), z0, z1, a0, a1, nu=4, nv=4,
              hint=lambda p: V(p[0], p[1] - Y, .02), seam=1.0)
    line(ship, [body.point(z, a0, .005 + L) for z in (.570, .618, .664)], .0032, "steel", 3)
line(ship, [body.point(.618, a, .005 + L) for a in np.linspace(.45, 2.69, 6)], .0032, "steel", 3)
body.stripe(ship, .66, .705, -math.pi / 2, 1.8, "yellow", out=.003, n=3)
for s in (1, -1):
    a = lambda v: v if s > 0 else math.pi - v
    for z, ang, dz, da, c in ((.36, .12, .085, .30, "shade"), (-.40, .20, .07, .28, "shade"), (.30, .65, .04, .2, "grey"),
                              (.05, .10, .035, .2, "grey"), (-.20, .5, .05, .15, "grey")):
        body.hatch(ship, z, a(ang), dz, da, c)
for z, c in ((.34, "grey"), (.14, "white"), (-.04, "grey"), (-.19, "shade")):
    body.hatch(ship, z, math.pi / 2, .045, .26, c, out=.005)

# swept wings
WY = Y + .020
wings = pair([(.060, .225, -.085, 0, .016), (.30, .080, -.125, .006, .011), (.52, -.065, -.215, .012, .008),
              (.73, -.205, -.300, .020, .005), (.775, -.245, -.305, .022, .004)], origin=(0, WY, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.060, .17, .30, .41, .52, .63, .735, .775], chords=(0, .14, .48, .80, 1), nv=1,
              cells=lambda i, j, side: "yellow" if i == 6 and side > 0 else ("grey" if j == 0 or side < 0 or (j == 3 and i in (2, 3, 5)) else "blue"),
              caps=(False, True))
    wing.edge(ship, 0, .07, .76, .0058, "grey")
    wing.edge(ship, .80, .08, .73, .002, "iron", out=.0004)
    wing.band(ship, .066, .115, .0, .55, "orange")
    wing.edge(ship, 0, .07, .13, .009, "yellow")
    for x, c in ((.16, .42), (.33, .35), (.55, .5)):
        p = wing.point(x, c, 1, .002)
        plate(ship, "iron", [p + V(-.018, .005, .010), p + V(.018, .005, -.006), p + V(.018, .005, -.020), p + V(-.018, .005, -.004)],
              V(0, .007, 0), w=.002)

    # twin engine pods
    for x in (.265, .485):
        front = wing.le(x) + .105
        y = WY + wing.lift(x) - .063
        for d in (-.038, .038):
            cx = s * x + d
            revolve(ship, (cx, y, front), (0, 0, -1),
                    [(.008, .030, "dark"), (0, .032, "steel"), (.004, .035, "white"), (.050, .037, "grey"),
                     (.066, .036, "white"), (.135, .030, "iron"), (.165, .022, "dark"), (.155, .001, None)], 14, 2, w=.0025)
            oriented(ship, "dark", [V(cx + .030 * math.cos(TAU * k / 14), y + .030 * math.sin(TAU * k / 14), front - .007)
                                    for k in range(14)], V(0, 0, 1))
            revolve(ship, (cx, y, front - .008), (0, 0, 1), [(0, .010, "steel"), (.018, .001, None)], 8, 1)
        plate(ship, "grey", [V(s * x - .045, y + .012, front - .05), V(s * x + .045, y + .012, front - .05),
                             V(s * x + .045, y + .012, front - .10), V(s * x - .045, y + .012, front - .10)], V(0, .012, 0), w=.003)
        le = wing.le(x)
        y1 = WY + wing.lift(x)
        plate(ship, "grey", [V(s * x - .008, y + .012, front - .045), V(s * x - .008, y1 + .012, le - .015),
                             V(s * x - .008, y1 - .004, le - .09), V(s * x - .008, y + .012, front - .11)], V(s * -.0 - .016, 0, 0), w=.003)

# tail
for s, t in zip((1, -1), pair([(.030, -.50, -.66, 0, .010), (.17, -.60, -.70, .006, .007), (.285, -.68, -.735, .010, .004)],
                              origin=(0, Y + .045, 0))):
    t.skin(ship, spans=[.030, .16, .25, .285], chords=(0, .22, .72, 1), nv=1,
           cells=lambda i, j, side: "grey" if side < 0 or i == 2 or j != 1 else "blue", caps=(False, True))
    t.edge(ship, 0, .04, .28, .004, "grey")
fin = Wing([(0, -.44, -.70, 0, .013), (.08, -.545, -.705, 0, .010), (.34, -.70, -.775, 0, .004)],
           origin=(0, Y + .055, 0), span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .08, .21, .30, .34], chords=(0, .2, .70, 1), nv=1,
         cells=lambda i, j, side: "blue" if j == 2 and i >= 1 else "white", caps=(False, True))
fin.edge(ship, 0, .0, .34, .008, "yellow")
for side in (1, -1):
    fin.edge(ship, .70, .02, .33, .0025, "iron", side, .0005)
rod(ship, (0, Y + .39, -.73), (0, Y + .425, -.73), .005, "orange", 6, .002)
rod(ship, (0, Y + .372, -.70), (0, Y + .372, -.80), .007, "grey", 8, .003)
for s in (1, -1):
    for x in (.265, .485):
        for d in (-.038, .038):
            ship.exhaust("jet", V(s * x + d, WY + wings[0].lift(x) - .063, wings[0].le(x) + .105 - .165), .030, .28)
write(ship, "b52")
