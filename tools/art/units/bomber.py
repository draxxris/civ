"""Twin-jet bomber: glazed greenhouse nose, engines buried mid-wing, tanks on the wing tips."""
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
plate_up(ship, matched("bomber", (1.48, 0.39, 1.13)), spine=True)  # the built model's extents
Y = .17
body = Body([(-.55, .006), (-.45, .030), (-.30, .058), (-.12, .082), (.10, .090), (.28, .090), (.40, .084), (.49, .068),
             (.55, .044), (.58, .006)], centre=[(-.55, Y + .045), (-.30, Y + .020), (-.12, Y), (.40, Y), (.58, Y - .018)])
body.skin(ship, [-.55, -.45, -.36, -.26, -.15, -.04, .08, .19, .29, .38], cells="white", sectors=8, nz=1,
          caps=(False, False))
# glazing over the whole nose, framed
nose = [.38, .44, .495, .54, .565, .58]
body.skin(ship, nose, cells=lambda i, z, a: "white" if math.pi + .5 < a < TAU - .5 else ("sky" if .6 < a < 2.5 else "glass"),
          sectors=10, seg=2, nz=1, w=.0012, seam=1.0, caps=(False, False))
for z in nose[:-1]:
    body.seam_ring(ship, z, .0048, "steel", out=.0, n=18)
for k in range(10):
    a = -math.pi / 2 + TAU * k / 10
    line(ship, [body.point(z, a, 0) for z in nose], 
         .0042, "steel", 3)
body.seam_ring(ship, .372, .0085, "white")
body.seam_ring(ship, .10, .0028, "iron")
body.seam_ring(ship, -.26, .0028, "iron")
# the pilot's blister and the hatches
ball(ship, (0, Y + .082, .24), .030, .026, .075, "shade", 14, 4, top_only=True, panels=1)
line(ship, [V(0, Y + .098, .20), V(0, Y + .110, .24), V(0, Y + .098, .29)], .006, "steel")
for s in (1, -1):
    a = lambda v: v if s > 0 else math.pi - v
    for z, ang, dz, da, c in ((.31, .25, .05, .12, "orange"), (.06, .55, .06, .25, "grey"), (-.20, .2, .09, .14, "grey"),
                              (-.30, -.05, .07, .14, "orange"), (-.10, .95, .05, .25, "white")):
        body.hatch(ship, z, a(ang), dz, da, c)
    body.stripe(ship, .14, .25, a(.05), .09, "orange", n=3)
    for z in np.linspace(-.24, .30, 5):
        bolt(ship, body.point(z, a(.9), .001), V(s * .6, 1, 0), .005)
    revolve(ship, (s * .035, Y - .075, .34), (0, 0, 1), [(-.05, .006, "grey"), (0, .024, "grey"), (.05, .006, None)], 12, 1)

# wings
wings = pair([(.07, .135, -.180, 0, .015), (.26, .100, -.180, .006, .011), (.42, .045, -.178, .012, .008),
              (.57, -.012, -.172, .018, .006)], origin=(0, Y - .012, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.07, .17, .30, .42, .46, .56, .66], chords=(0, .16, .48, .78, 1), nv=2,
              cells=lambda i, j, side: "grey" if j == 0 or side < 0 or (j == 3 and i >= 3) else
              ("yellow" if i == 3 else "blue"), caps=(False, False))
    wing.edge(ship, 0, .08, .66, .0052, "steel")
    wing.edge(ship, .78, .09, .42, .002, "iron", out=.0004)
    wing.band(ship, .48, .56, .74, .84, "orange")
    for x, c in ((.36, .3), (.52, .35), (.60, .55)):
        bolt(ship, wing.point(x, c, 1, .001), V(0, 1, 0), .006)

    # nacelle
    x, y = s * .23, Y - .004
    revolve(ship, (x, y, .215), (0, 0, -1),
            [(0, .068, "yellow"), (.008, .078, "yellow"), (.035, .081, "white"), (.11, .082, "white"), (.22, .078, "white"),
             (.33, .062, "white"), (.40, .052, "orange"), (.44, .047, "orange"), (.455, .044, "dark"), (.455, .034, None)], 20, 4)
    intake(ship, (x, y, .212), .068, depth=.06, lip="steel", sides=18)
    revolve(ship, (x, y, -.24), (0, 0, -1), [(0, .035, "dark"), (-.01, .001, None)], 16, 1)
    revolve(ship, (x, y, .11), (0, 0, -1), [(0, .0835, "grey"), (.012, .0835, None)], 20, 4)
    for z, c in ((.06, "grey"), (-.06, "grey")):
        plate(ship, c, [V(x - .014, y + .082, z + .03), V(x + .014, y + .082, z + .03), V(x + .014, y + .080, z - .045),
                        V(x - .014, y + .080, z - .045)], V(0, .008, 0), w=.003)
    rod(ship, (x + s * .076, y + .012, .10), (x + s * .076, y + .012, .04), .010, "orange", 8)

    # tip tank
    x = s * .695
    ty = Y + .008
    revolve(ship, (x, ty, -.26), (0, 0, 1),
            [(0, .001, "orange"), (.028, .018, "orange"), (.045, .028, "white"), (.10, .045, "white"), (.20, .048, "white"),
             (.245, .046, "yellow"), (.275, .044, "white"), (.325, .033, "orange"), (.345, .025, "orange"), (.385, .001, None)],
            14, 2)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", V(s * .05, Y - .06, .50))

# tail
for t in pair([(.015, -.33, -.475, 0, .009), (.14, -.395, -.49, .006, .006), (.215, -.435, -.50, .009, .004),
               (.235, -.458, -.49, .010, .003)], origin=(0, Y + .06, 0)):
    t.skin(ship, spans=[.015, .11, .18, .235], chords=(0, .62, 1), nv=2,
           cells=lambda i, j, side: "grey" if side < 0 else "white", caps=(False, True))
    t.edge(ship, .62, .05, .22, .0022, "iron", out=.0004)
    t.edge(ship, 0, .03, .23, .0038, "steel")
fin = Wing([(0, -.27, -.52, 0, .011), (.06, -.37, -.515, 0, .009), (.20, -.455, -.545, 0, .005),
            (.235, -.478, -.543, 0, .003)], origin=(0, Y + .060, 0), span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .06, .13, .195, .235], chords=(0, .24, .70, 1),
         cells=lambda i, j, side: "yellow" if i == 3 else ("blue" if i >= 1 and j < 2 else "white"), caps=(False, True))
for side in (1, -1):
    fin.edge(ship, .70, .02, .19, .0025, "iron", side, .0005)
for s in (1, -1):
    ship.exhaust("jet", V(s * .23, Y - .004, -.24), .044, .34)
write(ship, "bomber")
