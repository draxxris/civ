"""Canard delta strike fighter as the concept draws it: long framed canopy, one big nozzle, one fin, two tanks."""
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
plate_up(ship, matched("f15", (0.95, 0.51, 1.16)))  # the built model's extents
Y = .16
body = Body([(-.45, .070), (-.32, .098), (-.12, .108), (.05, .100), (.17, .072), (.28, .056), (.40, .038), (.50, .028), (.62, .004)],
            top=[(-.45, .058), (-.30, .064), (-.10, .062), (.10, .060), (.28, .052), (.40, .038), (.50, .028), (.62, .004)],
            bottom=[(-.45, .058), (-.20, .064), (.10, .070), (.28, .052), (.40, .034), (.50, .026), (.62, .004)],
            centre=[(-.45, Y + .008), (-.10, Y), (.28, Y), (.50, Y - .012), (.62, Y - .022)],
            power=lambda z: float(np.interp(z, [-.45, -.3, .1, .3, .6], [2.0, 2.7, 2.8, 2.2, 2.0])))
body.skin(ship, [-.45, -.37, -.27, -.16, -.05, .06, .17, .27, .35, .44], cells="cream", sectors=8, nz=1)
body.skin(ship, [.44, .50, .56, .62], cells="white", sectors=4, seg=6, nz=1, w=.0015, caps=(False, False))
body.seam_ring(ship, .44, .004, "yellow")
rod(ship, (0, Y - .022, .615), (0, Y - .022, .65), .003, "steel", 6, .001)
nozzle(ship, (0, Y + .006, -.45), .074, .065, sides=28, cell="iron", petals=14)
revolve(ship, (0, Y + .006, -.448), (0, 0, -1), [(0, .078, "steel"), (.016, .078, "steel"), (.016, .070, None)], 28, 8)
# raised spine behind the canopy
spine = Body([(-.33, .012), (-.20, .036), (.02, .044), (.12, .034)], top=[(-.33, .010), (-.20, .026), (.02, .032), (.12, .040)],
             centre=Y + .050, power=2.6)
spine.skin(ship, [-.33, -.22, -.11, .01, .12], cells="cream", sectors=6, seg=3, nz=1, caps=(True, False))
for side in (1, -1):
    for z, a, dz, da, c in ((-.33, .72, .06, .16, "orange"), (-.22, .95, .07, .2, "grey"), (-.02, .80, .09, .12, "orange"),
                            (.10, .55, .13, .08, "orange"), (-.12, .45, .05, .25, "grey"), (.36, .2, .09, .1, "orange")):
        body.hatch(ship, z, a if side > 0 else math.pi - a, dz, da, c)
    body.stripe(ship, .14, .43, .42 if side > 0 else math.pi - .42, .13, "yellow", n=8)

# canopy with its yellow frames
cy, cz = Y + .036, .215
ball(ship, (0, cy, cz), .044, .060, .145, "glass", n=20, m=8, top_only=True, panels=1, seam=1.0)
def hoop(z, r=.0055):
    f = math.sqrt(max(1 - ((z - cz) / .145) ** 2, 0))
    line(ship, [V(.0455 * f * math.cos(t), cy + .0615 * f * math.sin(t), z) for t in np.linspace(0, math.pi, 11)], r, "yellow")
for z in (.275, .19, .125):
    hoop(z)
line(ship, [V(0, cy + .061 * math.sqrt(1 - ((z - cz) / .145) ** 2), z) for z in np.linspace(.08, .19, 6)], .0045, "yellow")
for s in (1, -1):
    line(ship, [V(s * .045 * math.cos(t), cy + .016, cz + .146 * math.sin(t)) for t in np.linspace(-1.5, 1.5, 15)], .007, "yellow")

# chin intake
duct = Body([(-.08, .030), (.05, .060), (.19, .062)], top=.03, bottom=[(-.08, .022), (.05, .045), (.19, .048)],
            centre=Y - .062, power=3.4)
duct.skin(ship, [-.08, .03, .11, .19], cells="cream", sectors=6, seg=3, nz=1, caps=(False, False))
duct.seam_ring(ship, .188, .007, "orange", n=24)
oriented(ship, "dark", [duct.point(.18, TAU * k / 20, -.006) for k in range(20)], V(0, 0, 1))

# delta wings
wings = pair([(.075, .105, -.345, 0, .011), (.20, -.028, -.338, 0, .008), (.37, -.176, -.324, 0, .006),
              (.47, -.272, -.314, 0, .004)], origin=(0, Y - .006, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.075, .16, .29, .40, .47], chords=(0, .09, .42, .76, 1),
              cells=lambda i, j, side: "yellow" if i == 3 else ("cream" if side < 0 else "blue"), caps=(False, True))
    wing.edge(ship, 0, .08, .47, .0055, "blue")
    wing.edge(ship, 1, .08, .39, .004, "steel")
    wing.edge(ship, .76, .10, .385, .002, "iron", out=.0004)
    rod(ship, wing.point(.32, .5) + V(0, .008, -.035), wing.point(.32, .5) + V(0, .008, .035), .006, "steel", 8, .003)
    x = s * .265
    pod(ship, (x, Y - .070, -.125), .34, .032, nose="red", body="white", band="yellow", sides=14, fins=0)
    plate(ship, "grey", [V(x - .006, Y - .008, -.07), V(x + .006, Y - .008, -.07), V(x + .006, Y - .008, -.22),
                         V(x - .006, Y - .008, -.22)], V(0, .034, 0), w=.003)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", V(x, Y - .070, .057))

# canards
for t in pair([(.055, .285, .150, 0, .007), (.15, .220, .140, .004, .005), (.235, .160, .130, .007, .003)],
              origin=(0, Y + .012, 0)):
    t.skin(ship, spans=[.055, .15, .205, .235], chords=(0, .55, 1),
           cells=lambda i, j, side: "yellow" if i == 2 else "white", caps=(False, True))

fin = Wing([(0, -.085, -.435, 0, .011), (.07, -.20, -.430, 0, .008), (.26, -.395, -.475, 0, .004),
            (.30, -.425, -.478, 0, .003)], origin=(0, Y + .055, 0), span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .07, .165, .26, .30], chords=(0, .2, .68, 1),
         cells=lambda i, j, side: "yellow" if i == 3 else ("grey" if j != 1 else "white"), caps=(False, True))
pod(ship, (0, Y + .085, -.45), .11, .016, nose="grey", body="white", band="yellow", sides=10)

# wheels
for x, z, r in ((0, .20, .026), (.085, -.17, .030), (-.085, -.17, .030)):
    rod(ship, (x, Y - .05, z), (x, r, z), .007, "steel", 8)
    wheel(ship, (x + (.012 if x >= 0 else -.012), r, z), r, .016, sides=12)
ship.exhaust("jet", V(0, Y + .006, -.508), .052, .34)
write(ship, "f15")
