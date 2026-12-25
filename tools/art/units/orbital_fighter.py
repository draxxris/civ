"""Needle-nosed orbital fighter: long white spike, framed canopy, small endplated wings and one great glowing nozzle."""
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
plate_up(ship, matched("orbital_fighter", (0.75, 0.22, 1.22)))  # the built model's extents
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

canopy(ship, body, 0, Y)
engine(ship, 0, Y)

# wings with upright endplates
wings = pair([(.07, .045, -.335, 0, .012), (.20, -.085, -.338, 0, .008), (.345, -.230, -.345, 0, .005)], origin=(0, Y - .020, 0))
for s, wing in zip((1, -1), wings):
    endplate_wing(ship, s, wing, 0, Y)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", wing.point(.345, .15) + V(0, 0, .078))

# intakes and fairings under the root
for s in (1, -1):
    fairing(ship, s * .070, Y)
ship.exhaust("plume", V(0, Y, -.50), .072, .55)
write(ship, "orbital_fighter")
