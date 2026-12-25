"""High-wing floatplane: strutted wing, glazed cockpit, portholes and two floats on a truss."""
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
plate_up(ship, matched("seaplane", (1.4, 0.61, 1.09)))  # the built model's extents
Y = .30
body = Body([(-.52, .010), (-.40, .030), (-.24, .054), (-.06, .078), (.12, .084), (.22, .078), (.32, .062), (.40, .056)],
            top=[(-.52, .022), (-.40, .046), (-.24, .068), (-.06, .090), (.12, .090), (.18, .070), (.25, .056), (.40, .054)],
            bottom=[(-.52, .006), (-.40, .026), (-.24, .050), (-.06, .078), (.22, .078), (.40, .056)],
            centre=[(-.52, Y + .045), (-.24, Y + .018), (-.06, Y), (.40, Y)],
            power=lambda z: float(np.interp(z, [-.5, -.2, .25, .4], [2.2, 3.0, 3.0, 2.0])))
body.skin(ship, [-.52, -.43, -.33, -.22, -.11, 0, .11, .22, .31, .40], cells="cream", sectors=8, nz=1,
          caps=(True, False))
revolve(ship, (0, Y, .398), (0, 0, 1), [(0, .060, "cream"), (.020, .064, "grey"), (.048, .061, "grey"), (.060, .048, "dark"),
                                        (.060, .001, None)], 24, 4)
body.stripe(ship, -.50, -.26, -math.pi / 2, .9, "orange", n=6)
# cockpit cabin: a raised glasshouse
def cab(z, w, h):
    base = Y + body.top(z) - .016
    return [V(-w, base, z), V(-w * .82, base + h, z), V(w * .82, base + h, z), V(w, base, z)]


front, mid, back, tail = cab(.255, .052, .012), cab(.205, .056, .070), cab(.105, .060, .082), cab(.04, .050, .026)
for r0, r1, roof in ((front, mid, "sky"), (mid, back, "sky"), (back, tail, "cream")):
    for k in range(3):
        q = [r0[k], r0[k + 1], r1[k + 1], r1[k]]
        c = sum(q) / 4
        glazed = roof == "sky"
        face(ship, ("sky" if k == 1 else "glass") if glazed else "cream", q, V(c[0], .06 if k == 1 else .01, .03 if r0 is front else 0),
             w=.004, seam=.6 if glazed else .25)
        line(ship, q + q[:1], .0046, "steel")
for a, b in ((front[1], front[2]),):
    line(ship, [(a + b) / 2, (mid[1] + mid[2]) / 2, (back[1] + back[2]) / 2], .004, "steel")
# portholes and hatches
for s in (1, -1):
    for z in (.085, .020, -.075):
        p = body.point(z, .30 if s > 0 else math.pi - .30, 0)
        revolve(ship, p - V(s * .006, 0, 0), (s, .15, 0), [(0, .022, "steel"), (.010, .020, "iron"), (.011, .015, "glass"),
                                                          (.014, .001, None)], 12, 1)
    a = lambda v: v if s > 0 else math.pi - v
    body.stripe(ship, .25, .38, a(.02), .42, "dark", n=4)
    for k in range(4):
        p = body.point(.33 - k * .028, a(.02 + .06 * (k % 2)), .006)
        rod(ship, p + V(0, .004, .016), p + V(s * .022, -.008, -.03), .010, "iron", 7)
    for z, ang, c in ((-.13, .15, "orange"), (-.19, .5, "grey"), (.16, -.2, "orange"), (-.30, .3, "grey")):
        body.hatch(ship, z, a(ang), .035, .22, c)
    for z in np.linspace(-.40, .18, 7):
        bolt(ship, body.point(z, a(.72), .001), V(s * .7, 1, 0), .0045)
ball(ship, (0, Y + .09, -.02), .012, .012, .016, "steel", 12, 4, top_only=True, panels=1)

# high wing
WY = Y + .085
wings = pair([(.035, .145, -.065, 0, .014), (.45, .130, -.062, .012, .012), (.66, .118, -.055, .018, .009),
              (.70, .100, -.040, .019, .006)], origin=(0, WY, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.035, .155, .28, .40, .53, .645, .70], chords=(0, .09, .50, .90, 1), nv=2,
              cells=lambda i, j, side: "orange" if i == 5 else ("grey" if side < 0 else ("yellow" if j in (0, 3) else "blue")),
              caps=(False, True))
    wing.edge(ship, 0, .06, .645, .0058, "yellow")
    wing.edge(ship, .68, .15, .60, .0022, "iron", out=.0004)
    wing.band(ship, .385, .41, 0, .5, "yellow")
    for x, c in ((.40, .28), (.40, .5), (.21, .62), (.52, .75)):
        p = wing.point(x, c, 1, .004)
        rod(ship, p - V(.022, 0, 0), p + V(.022, 0, 0), .0065, "orange", 7)
    rod(ship, (s * .065, Y - .055, .06), wing.point(.37, .35, -1), .011, "steel", 8)
    rod(ship, wing.point(.37, .35, -1), wing.point(.37, .35, -1) + V(-s * .035, -.042, 0), .006, "iron", 6)

# tail
for t in pair([(.012, -.355, -.515, 0, .009), (.15, -.40, -.525, 0, .006), (.225, -.425, -.52, 0, .004),
               (.245, -.450, -.50, 0, .003)], origin=(0, Y + .072, 0)):
    t.skin(ship, spans=[.012, .12, .205, .245], chords=(0, .62, 1), nv=2,
           cells=lambda i, j, side: "grey" if side < 0 else "white", caps=(False, True))
    t.edge(ship, .62, .03, .23, .0022, "iron", out=.0004)
fin = Wing([(0, -.28, -.53, 0, .011), (.05, -.36, -.535, 0, .009), (.19, -.43, -.53, 0, .005), (.225, -.452, -.522, 0, .004),
            (.245, -.475, -.505, 0, .003)], origin=(0, Y + .070, 0), span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .05, .12, .19, .225, .245], chords=(0, .65, 1), nv=2,
         cells=lambda i, j, side: "yellow" if i >= 3 else "white", caps=(False, True))
for side in (1, -1):
    fin.edge(ship, .65, .02, .185, .0025, "iron", side, .0005)

# floats and their truss
FY, FX = .065, .185
for s in (1, -1):
    hull = Body([(-.37, .008), (-.28, .034), (-.10, .056), (.20, .058), (.38, .050), (.49, .028), (.54, .006)],
                top=[(-.37, .006), (-.28, .022), (-.10, .034), (.20, .036), (.38, .032), (.54, .006)],
                bottom=[(-.37, .006), (-.28, .030), (-.10, .062), (.03, .064), (.05, .046), (.38, .044), (.54, .004)],
                centre=[(-.37, FY + .025), (-.10, FY), (.38, FY), (.54, FY + .012)], x=s * FX, power=3.2)
    arcs = [-math.pi, -math.pi / 2, 0, .62, math.pi - .62, math.pi]
    hull.skin(ship, [-.37, -.26, -.10, .04, .22, .38, .48, .54],
              cells=lambda i, z, a: "orange" if a > math.pi + .1 or i == 6 else ("grey" if .62 < a < math.pi - .62 else "white"),
              arcs=arcs, seg=3, nz=1, shade_below=.95)
    for z in (-.26, .20):
        hull.seam_ring(ship, z, .0075, "yellow", n=20)
    for a in (0, math.pi):
        line(ship, [hull.point(z, a, .002) for z in (-.36, -.26, -.10, .05, .2, .38, .49, .537)], .0055, "orange")
    for z in np.linspace(-.20, .34, 6):
        ball(ship, hull.point(z, math.pi / 2, -.002), .010, .007, .010, "steel", 8, 2, top_only=True, panels=1)
    revolve(ship, (s * FX, FY + .012, .537), (0, 0, 1), [(0, .014, "iron"), (.012, .010, "iron"), (.016, .001, None)], 10, 1)
    for z0, z1 in ((.20, .16), (-.06, -.02)):
        a, b = V(s * FX, FY + .030, z0), V(s * .060, Y - .060, z1)
        rod(ship, a, b, .012, "steel", 8)
        rod(ship, a, a + unit(b - a) * .035, .019, "grey", 8)
    rod(ship, (s * FX, FY + .032, .20), (s * .060, Y - .065, -.02), .008, "steel", 8)
    rod(ship, (s * FX, FY + .032, .32), (s * .040, Y - .050, .28), .008, "steel", 8)
for z, y in ((.18, .5), (-.04, .5)):
    rod(ship, (-(FX + .06) * .62, FY + .11, z), ((FX + .06) * .62, FY + .11, z), .008, "steel", 8)

propeller(ship, "propeller_1", (0, Y, .462), .19, 3, "dark", "yellow", "yellow", spin_r=.040, spin_len=.065, width=.048,
          phase=-.45)
write(ship, "seaplane")
