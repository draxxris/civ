"""The orbital fighter's big sister: two of its hulls joined by a deck, with one outer wing each and a great bomb pod
slung between them."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_air import *  # noqa: E402,F403
from kit_orbital import canopy, endplate_wing, engine, fairing  # noqa: E402
from panel_plates import matched  # noqa: E402

kit_air.LIGHT_SEAM = .66

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("orbital_bomber", (1.18, 0.22, 1.1)))  # the built model's extents
Y = .14
HX = .212  # each hull's centre line


def roundel(at, normal, r=.030):
    n = unit(np.asarray(normal, float))
    revolve(ship, at, n, [(0, r, "red"), (.004, r, "red"), (.004, r * .68, "white"), (.0055, r * .68, "white"),
                          (.0055, r * .34, "red"), (.007, r * .34, "red"), (.007, .001, None)], 20, 1)


for s in (1, -1):
    x = s * HX
    body = Body([(-.37, .094), (-.26, .112), (-.12, .110), (.03, .094), (.20, .066), (.36, .044), (.48, .032), (.56, .022),
                 (.60, .004)],
                top=[(-.37, .094), (-.26, .098), (-.12, .090), (.03, .075), (.20, .055), (.36, .042), (.48, .031), (.56, .021),
                     (.60, .004)],
                bottom=[(-.37, .090), (-.20, .080), (.03, .064), (.20, .052), (.36, .038), (.48, .029), (.56, .020),
                        (.60, .004)],
                x=x, power=lambda z: float(np.interp(z, [-.4, -.26, .2, .5], [2.0, 3.0, 3.2, 2.2])))
    body.centre = lambda z: Y
    body.skin(ship, [-.37, -.29, -.20, -.10, 0, .09, .19, .30, .40, .50], cells="white", sectors=8, nz=1)
    body.skin(ship, [.50, .56, .60], cells="cream", sectors=4, seg=6, nz=1, w=.0012, caps=(False, False))
    body.seam_ring(ship, .50, .004, "iron")
    body.stripe(ship, .23, .48, math.pi / 2, .42, "yellow", out=.004, n=8)
    body.stripe(ship, -.24, .0, math.pi / 2, .20, "yellow", out=.006, n=6)
    for m in (1, -1):
        a = lambda v: v if m > 0 else math.pi - v
        body.stripe(ship, -.30, .20, a(.36), .06, "grey", n=8)
        body.stripe(ship, .36, .41, a(.75), .28, "orange", n=2)
        for z, ang, dz, da, c in ((.04, .55, .05, .2, "yellow"), (-.04, .75, .03, .25, "orange"),
                                  (-.15, .62, .07, .22, "grey"), (-.25, .42, .03, .14, "orange"),
                                  (.14, .25, .06, .2, "grey"), (-.10, 1.05, .06, .2, "iron"), (.27, .55, .08, .2, "grey"),
                                  (-.32, .8, .04, .3, "grey")):
            body.hatch(ship, z, a(ang), dz, da, c)
        for z in np.linspace(-.30, .16, 8):
            bolt(ship, body.point(z, a(.95), .001), V(m * .5, 1, 0), .0055)
    # a roundel high on each hull's outer flank
    a = .80 if s > 0 else math.pi - .80
    p = body.point(-.13, a, .001)
    roundel(p, V(s * .72, .70, 0))

    canopy(ship, body, x, Y)
    engine(ship, x, Y)
    ship.exhaust("plume", V(x, Y, -.50), .072, .55)

    # the one outer wing
    stations = [(.07, .095, -.335, 0, .012), (.20, -.045, -.338, 0, .008), (.345, -.195, -.345, 0, .005)]
    wing = Wing(stations, origin=(x, Y - .020, 0), span=(s, 0, 0), up=(0, 1, 0))
    endplate_wing(ship, s, wing, x, Y)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", wing.point(.345, .15) + V(0, 0, .078))
    roundel(wing.point(.195, .50, 1, .001), V(0, 1, 0))
    fairing(ship, x + s * .070, Y)

# the deck joining the hulls, ahead of the pod
IN = HX - .062  # inside each hull's skin
deck = [V(-IN, Y + .040, .048), V(IN, Y + .040, .048), V(IN, Y + .040, .158), V(-IN, Y + .040, .158)]
plate(ship, "grey", deck, V(0, .045, 0), w=.006)
for cell, x0, x1, z0, z1 in (("white", -.085, -.010, .085, .145), ("steel", .012, .060, .100, .145),
                             ("orange", .030, .075, .060, .090), ("cream", -.070, -.020, .055, .078)):
    plate(ship, cell, [V(x0, Y + .050, z0), V(x1, Y + .050, z0), V(x1, Y + .050, z1), V(x0, Y + .050, z1)],
          V(0, .011, 0), w=.004)
for x in np.linspace(-.11, .11, 6):
    for z in (.056, .150):
        bolt(ship, V(x, Y + .041, z), V(0, 1, 0), .006)
rod(ship, V(-IN, Y + .042, .160), V(IN, Y + .042, .160), .007, "yellow", 10)

# the bomb pod: a fat round tank with banded ends
PY, PR = Y - .005, .068
revolve(ship, V(0, PY, .045), (0, 0, -1),
        [(0, .030, "iron"), (.018, .058, "yellow"), (.046, PR, "white"), (.170, PR, "white"), (.285, PR, "yellow"),
         (.320, PR - .001, "white"), (.362, .060, "white"), (.392, .046, "white"), (.412, .026, "white"),
         (.422, .001, None)], 32, 4)
revolve(ship, V(0, PY, .045), (0, 0, 1), [(0, .030, "iron"), (.022, .001, None)], 32, 1)
for z in (-.075, -.175):
    revolve(ship, V(0, PY, z), (0, 0, -1), [(0, PR + .0022, "steel"), (.008, PR + .0022, None)], 32, 1)
for k in range(8):
    a = TAU * k / 8 + TAU / 16
    d = V(math.cos(a), math.sin(a), 0)
    line(ship, [V(0, PY, z) + d * (r + .001) for z, r in ((-.275, PR - .001), (-.317, .060), (-.347, .046))], .0055, "orange")
# struts from the pod to each hull
for s in (1, -1):
    for z in (-.035, -.245):
        rod(ship, V(s * (PR - .004), PY + .012, z), V(s * (HX - .085), Y + .020, z), .011, "orange", 10)
        rod(ship, V(s * (PR - .002), PY + .010, z), V(s * (PR + .012), PY + .013, z), .017, "iron", 10)

write(ship, "orbital_bomber")
