"""Atomic bomber: a long tubular four-engined bomber with a glazed nose, gun domes and one great yellow bomb slung under it."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("atomic", (1.7, 0.64, 1.29)))  # the built model's extents
Y = .27
body = Body([(-.66, .008), (-.55, .030), (-.40, .058), (-.20, .080), (.05, .088), (.30, .090), (.42, .086), (.50, .070),
             (.55, .048), (.58, .010)], centre=[(-.66, Y + .045), (-.40, Y + .020), (-.20, Y), (.42, Y), (.58, Y - .014)])
body.skin(ship, [-.66, -.55, -.45, -.34, -.22, -.10, .02, .14, .27, .40], cells="white", sectors=8, seg=2, nz=1, caps=(False, False))
nose = [.40, .46, .51, .55, .58]
body.skin(ship, nose, cells=lambda i, z, a: "sky" if .5 < a < 2.6 else "glass", sectors=10, seg=2, nz=1, w=.001, seam=1.0,
          caps=(False, True))
for z in nose[:-1]:
    body.seam_ring(ship, z, .0045, "steel", out=0, n=14)
for k in range(10):
    a = -math.pi / 2 + TAU * k / 10
    line(ship, [body.point(z, a, 0) for z in nose], .004, "steel", 3)
body.seam_ring(ship, .395, .008, "white", n=24)
body.seam_ring(ship, -.45, .0085, "yellow", n=24)
body.seam_ring(ship, -.415, .0035, "iron", n=16)
rod(ship, (0, Y - .014, .575), (0, Y - .014, .615), .006, "steel", 8, .002)
for a in (-.55, math.pi + .55):
    line(ship, [body.point(z, a, .002) for z in (-.44, -.28, -.1, .08, .26, .40)], .0042, "yellow")
for s in (1, -1):
    a = lambda v: v if s > 0 else math.pi - v
    p = body.point(.27, a(.05), .002)
    revolve(ship, p - V(s * .006, 0, 0), (s, 0, 0), [(0, .030, "yellow"), (.010, .028, "iron"), (.012, .020, "glass"),
                                                    (.020, .001, None)], 12, 1)
    ball(ship, body.point(-.40, a(.10), -.004), .016, .016, .016, "yellow", 8, 4, panels=1)
    for z, ang, dz, da, c in ((-.29, .25, .08, .22, "grey"), (.34, .6, .04, .2, "yellow"), (.08, .9, .05, .2, "grey")):
        body.hatch(ship, z, a(ang), dz, da, c)
for z in (.21, -.16, -.27):
    body.hatch(ship, z, math.pi / 2, .03, .25, "yellow" if z > 0 else "grey")
for z, h in ((.00, .075), (-.19, .06)):
    plate(ship, "iron", [V(.002, Y + .08, z), V(.002, Y + .08 + h, z - .012), V(.002, Y + .08 + h, z - .02),
                         V(.002, Y + .08, z - .025)], V(.004, 0, 0), w=.001)

# gun domes on the back
def dome(name, z, r, guns):
    y = Y + body.top(z) - .010
    ship.part(name, pivot=(0, y, z))
    revolve(ship, (0, y, z), (0, 1, 0), [(0, r * 1.22, "yellow"), (.016, r * 1.15, "yellow"), (.018, r, None)], 16, 4)
    ball(ship, (0, y + .016, z), r, r * .85, r, "glass", 12, 4, top_only=True, panels=4, seam=.9)
    line(ship, [V(0, y + .016 + r * .86 * math.sin(t), z + r * 1.02 * math.cos(t)) for t in np.linspace(0, math.pi, 9)], .0042, "yellow")
    line(ship, [V(r * 1.02 * math.cos(t), y + .016 + r * .86 * math.sin(t), z) for t in np.linspace(0, math.pi, 9)], .0042, "yellow")
    ship.part("airframe")


dome("turret_1", .30, .034, 0)
dome("turret_2", -.04, .052, 0)

# chin guns
ship.part("turret_3", pivot=(0, Y - .075, .46))
ball(ship, (0, Y - .070, .46), .030, .024, .036, "iron", 12, 8, panels=2)
for i, s in enumerate((1, -1)):
    rod(ship, (s * .014, Y - .082, .47), (s * .022, Y - .098, .60), .006, "dark", 7)
    ship.marker(f"muzzle_{i + 1}", V(s * .022, Y - .099, .603))
ship.part("airframe")

# the open bay, the shackles and the bomb
BY, BZ = Y - .17, .21
for s in (1, -1):
    plate(ship, "grey", [V(s * .060, Y - .055, .30), V(s * .060, Y - .055, .05), V(s * .105, Y - .115, .06), V(s * .105, Y - .115, .29)],
          V(s * -.004, -.006, 0), w=.004)
for z in (.11, .23):
    rod(ship, (0, Y - .06, z), (0, BY + .07, z), .012, "iron", 8)
    for x in (-.04, .04):
        rod(ship, (x, Y - .07, z), (x * .5, BY + .07, z), .005, "steel", 6)
def aft(p):
    """Turned end for end about the bomb's middle: the nose forward, the fins to the tail."""
    return V(-p[0], p[1], 2 * BZ - p[2])


revolve(ship, (0, BY, BZ + .165), (0, 0, -1),
        [(0, .001, "yellow"), (.012, .050, "yellow"), (.045, .083, "yellow"), (.095, .098, "iron"), (.115, .099, "yellow"),
         (.21, .098, "iron"), (.23, .094, "yellow"), (.275, .072, "yellow"), (.305, .040, "iron"), (.33, .032, None)], 20, 2)
for k in range(4):
    a = TAU * k / 4 + TAU / 8
    d, n = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
    o = V(0, BY, BZ)
    fin = [o + d * .02 + V(0, 0, .15) + n * .004, o + d * .085 + V(0, 0, .17) + n * .004,
           o + d * .085 + V(0, 0, .23) + n * .004, o + d * .02 + V(0, 0, .22) + n * .004]
    plate(ship, "cream", [aft(p) for p in fin], V(-n[0], n[1], -n[2]) * .008, w=.004)
revolve(ship, (0, BY, BZ - .165), (0, 0, -1), [(0, .030, "orange"), (.05, .034, "orange"), (.052, .001, None)], 12, 1)

# wings
WY = Y - .005
wings = pair([(.075, .175, -.075, 0, .018), (.27, .140, -.080, .012, .013), (.49, .100, -.080, .028, .010),
              (.81, .040, -.078, .050, .006), (.85, .015, -.064, .053, .004)], origin=(0, WY, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.075, .17, .27, .38, .49, .65, .805, .85], chords=(0, .15, .47, .78, 1), nv=1,
              cells=lambda i, j, side: "grey" if j == 0 or side < 0 else ("yellow" if i == 6 else "blue"),
              caps=(False, True))
    wing.edge(ship, 0, .09, .83, .0052, "steel")
    wing.edge(ship, .78, .10, .79, .002, "iron", out=.0004)
    for x in (.175, .36):
        p, q = wing.point(x - .02, .25, 1, .004), wing.point(x + .025, .25, 1, .004)
        line(ship, [p, q, wing.point(x + .025, .45, 1, .004), wing.point(x - .02, .45, 1, .004), p], .005, "yellow", 3)

# four engines
for k, x in enumerate((.48, .245, -.245, -.48)):
    w = wings[0 if x > 0 else 1]
    ax = abs(x)
    y = WY + w.lift(ax) - .008
    front = w.le(ax) + .115
    revolve(ship, (x, y, front), (0, 0, -1),
            [(0, .036, "steel"), (.010, .048, "white"), (.055, .052, "grey"), (.075, .050, "white"), (.16, .044, "white"),
             (.24, .028, "grey"), (.29, .006, None)], 14, 2)
    plate(ship, "grey", [V(x - .012, y + .050, front - .07), V(x + .012, y + .050, front - .07), V(x + .012, y + .040, front - .20),
                         V(x - .012, y + .040, front - .20)], V(0, .008, 0), w=.003)
    airscrew(ship, f"propeller_{k + 1}", (x, y, front + .012), .14, 4, "iron", "steel", .030, .058, .040,
             phase=.5 + k * .2)
    ship.part("airframe")

# tail
for t in pair([(.025, -.475, -.60, 0, .010), (.17, -.53, -.62, .006, .007), (.285, -.575, -.632, .010, .004),
               (.31, -.592, -.628, .011, .003)], origin=(0, Y + .055, 0)):
    t.skin(ship, spans=[.025, .15, .27, .31], chords=(0, .5, 1), nv=2,
           cells=lambda i, j, side: "grey" if side < 0 or i == 2 else "white", caps=(False, True))
    t.edge(ship, .66, .05, .28, .007, "yellow", out=-.001)
    t.edge(ship, 0, .04, .30, .004, "steel")
fin = Wing([(0, -.39, -.65, 0, .013), (.07, -.49, -.65, 0, .010), (.27, -.59, -.675, 0, .005), (.31, -.617, -.668, 0, .003)],
           origin=(0, Y + .065, 0), span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .07, .17, .27, .31], chords=(0, .2, .65, 1), nv=2,
         cells=lambda i, j, side: "yellow" if i == 3 else "white", caps=(False, True))
fin.edge(ship, 0, .0, .30, .009, "yellow")
for side in (1, -1):
    fin.edge(ship, .65, .02, .27, .0025, "iron", side, .0005)
write(ship, "atomic")
