"""Needle-nosed orbital fighter: long white spike, framed canopy, small endplated wings and one great glowing nozzle."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_air import *  # noqa: E402,F403

kit_air.LIGHT_SEAM = .66

ship = Ship()
ship.part("airframe")
Y = .14
body = Body([(-.37, .092), (-.26, .116), (-.12, .108), (.03, .082), (.20, .058), (.40, .043), (.58, .032), (.68, .020), (.72, .004)],
            top=[(-.37, .092), (-.26, .098), (-.12, .086), (.03, .070), (.20, .052), (.40, .041), (.58, .031), (.68, .019), (.72, .004)],
            bottom=[(-.37, .088), (-.20, .078), (.03, .058), (.20, .046), (.40, .036), (.58, .028), (.68, .018), (.72, .004)],
            power=lambda z: float(np.interp(z, [-.4, -.26, .2, .6], [2.0, 2.9, 3.2, 2.2])))
body.centre = lambda z: Y
body.skin(ship, [-.37, -.29, -.20, -.10, 0, .09, .19, .30, .43, .58], cells="white", sectors=8, nz=1)
body.skin(ship, [.58, .65, .69, .72], cells="cream", sectors=4, seg=6, nz=1, w=.0012, caps=(False, False))
body.seam_ring(ship, .58, .0035, "iron")
# yellow spine strips fore and aft of the canopy
body.stripe(ship, .23, .56, math.pi / 2, .42, "yellow", out=.004, n=8)
body.stripe(ship, -.24, .0, math.pi / 2, .20, "yellow", out=.006, n=6)
for s in (1, -1):
    a = lambda v: v if s > 0 else math.pi - v
    body.stripe(ship, -.30, .20, a(.36), .06, "grey", n=8)
    body.stripe(ship, .42, .47, a(.75), .28, "orange", n=2)
    for z, ang, dz, da, c in ((.04, .55, .05, .2, "yellow"), (-.04, .75, .03, .25, "orange"), (-.15, .62, .07, .22, "grey"),
                              (-.25, .42, .03, .14, "orange"), (.14, .25, .06, .2, "grey"), (-.10, 1.05, .06, .2, "iron"),
                              (.27, .55, .08, .2, "grey"), (-.32, .8, .04, .3, "grey")):
        body.hatch(ship, z, a(ang), dz, da, c)
    for z in np.linspace(-.30, .16, 8):
        bolt(ship, body.point(z, a(.95), .001), V(s * .5, 1, 0), .0055)

# canopy: two glass bulges in a yellow frame
cy, cz = Y + .044, .10
ball(ship, (0, cy, cz), .045, .060, .140, "glass", n=20, m=8, top_only=True, panels=1, seam=1.0)
def hoop(z, r=.006):
    f = math.sqrt(max(1 - ((z - cz) / .140) ** 2, 0))
    line(ship, [V(.0465 * f * math.cos(t), cy + .0615 * f * math.sin(t), z) for t in np.linspace(0, math.pi, 11)], r, "yellow")
for z in (.155, .075):
    hoop(z)
line(ship, [V(0, cy + .061 * math.sqrt(max(1 - ((z - cz) / .14) ** 2, 0)), z) for z in np.linspace(-.035, .235, 11)], .006, "yellow")
for s in (1, -1):
    line(ship, [V(s * .047 * math.cos(t), cy + .010, cz + .142 * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 15)],
         .008, "yellow")
body.hatch(ship, -.06, math.pi / 2, .05, .5, "yellow", out=.009)

# the engine
at = V(0, Y, -.355)
revolve(ship, at, (0, 0, -1), [(0, .098, "steel"), (.022, .103, "iron"), (.034, .103, "cream"), (.052, .100, "yellow"),
                               (.100, .098, "cream"), (.112, .101, "steel"), (.140, .094, "steel"), (.142, .083, "iron"),
                               (.128, .079, None)], 32, 6)
revolve(ship, at, (0, 0, -1), [(.128, .080, "glow"), (.140, .048, "glow"), (.146, .001, None)], 32, 1, seam=1.0)

# wings with upright endplates
wings = pair([(.07, .045, -.335, 0, .012), (.20, -.085, -.338, 0, .008), (.345, -.230, -.345, 0, .005)], origin=(0, Y - .020, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.07, .15, .25, .345], chords=(0, .2, .76, 1),
              cells=lambda i, j, side: "blue" if j == 1 and side > 0 else "grey", caps=(False, False))
    wing.rib(ship, .19, .2, .76, .0022, "iron")
    wing.edge(ship, 0, .08, .345, .0045, "steel")
    bolts_at = [wing.point(x, .88, 1) for x in (.12, .18, .24, .30)]
    for p in bolts_at:
        bolt(ship, p, V(0, 1, 0), .005)
    x = s * .352
    outline = [(-.155, -.045), (-.285, .135), (-.385, .135), (-.375, -.045)]
    pts = [V(x + s * (y * .12), Y - .020 + y, z) for z, y in outline]
    plate(ship, "blue", [p + V(s * .007, 0, 0) for p in pts], V(s * .014, 0, 0), w=.01)
    line(ship, pts + pts[:1], .0095, "yellow")
    line(ship, [(pts[0] + pts[3]) / 2, (pts[1] + pts[2]) / 2], .0022, "iron")
    rod(ship, wing.point(.345, .15) , wing.point(.345, .15) + V(0, 0, .075), .006, "steel", 8, .003)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", wing.point(.345, .15) + V(0, 0, .078))

# intakes and fairings under the root
for s in (1, -1):
    Body([(-.30, .006), (-.20, .026), (-.05, .022), (.02, .004)], centre=Y - .060, x=s * .070, power=3).skin(
        ship, [-.30, -.20, -.10, .02], cells="orange", sectors=4, seg=4, nz=1, caps=(False, False))
write(ship, "orbital_fighter")
