"""Armed drone: bulb nose, long slender wings with a missile under each, V tail and a pusher propeller."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("uav", (1.4, 0.32, 1.09)))  # the built model's extents
Y = .16
body = Body([(-.45, .026), (-.34, .044), (-.18, .058), (.05, .066), (.22, .064), (.32, .068), (.40, .074), (.47, .066),
             (.52, .046), (.55, .004)], centre=[(-.45, Y + .012), (-.18, Y), (.32, Y), (.55, Y - .016)],
            power=lambda z: float(np.interp(z, [-.45, -.1, .2, .4], [2.0, 2.3, 2.3, 2.0])))
body.skin(ship, [-.45, -.37, -.27, -.17, -.06, .05, .16, .25, .33], cells="white", sectors=8, nz=1)
# the sensor nose: a grey glazed dome in yellow frames
body.skin(ship, [.33, .40, .47, .52, .55], cells=lambda i, z, a: "grey" if .25 < a < math.pi - .25 else "white",
          arcs=[-math.pi / 2, .25, math.pi / 2, math.pi - .25, 1.5 * math.pi], seg=7, nz=1, w=.0015, caps=(False, False))
body.seam_ring(ship, .335, .0085, "yellow")
body.seam_ring(ship, .305, .004, "yellow")
for a in (.22, math.pi - .22):
    line(ship, [body.point(z, a, .002) for z in (.34, .41, .48, .52)], .007, "yellow")
line(ship, [body.point(.525, a, .002) for a in np.linspace(.2, math.pi - .2, 9)], .0035, "iron")
for a in (-.25, math.pi + .25):
    line(ship, [body.point(z, a, .002) for z in (.36, .44, .50, .535)], .010, "yellow")
    line(ship, [body.point(z, a - .05, .002) for z in (-.34, -.25, -.16)], .0075, "orange")
    line(ship, [body.point(z, a + .3 if a < 0 else a - .3, .002) for z in (-.04, .08, .2)], .0048, "iron")
body.stripe(ship, .48, .53, -math.pi / 2, .8, "orange", n=3)
for s in (1, -1):
    a = lambda v: v if s > 0 else math.pi - v
    for z, ang, dz, da, c in ((-.23, .35, .09, .22, "yellow"), (-.34, .55, .05, .3, "orange"), (.02, .75, .09, .3, "grey"),
                              (.20, .5, .07, .3, "white"), (-.14, .9, .06, .25, "grey")):
        body.hatch(ship, z, a(ang), dz, da, c)
    for z in (.22, .25, .28):
        bolt(ship, body.point(z, a(.35), .001), V(s, .4, 0), .0065)
for z in (.05, .09):
    ball(ship, body.point(z, math.pi / 2, -.002), .012, .008, .012, "steel", 12, 4, top_only=True, panels=1)
body.hatch(ship, .27, math.pi / 2, .055, .6, "grey")
body.hatch(ship, .14, math.pi / 2, .035, .3, "orange", out=.003)
# dorsal blade aerial and tail hump
plate(ship, "grey", [V(.004, Y + .055, -.045), V(.004, Y + .145, -.125), V(.004, Y + .145, -.155), V(.004, Y + .055, -.14)],
      V(.008, 0, 0))
Body([(-.33, .006), (-.26, .024), (-.19, .010)], centre=Y + .050, power=2.5).skin(
    ship, [-.33, -.26, -.19], cells="white", sectors=4, seg=4, nz=2, caps=(False, False))

# wings
wings = pair([(.052, .095, -.155, 0, .012), (.20, .045, -.150, .006, .010), (.42, -.028, -.165, .014, .008),
              (.66, -.108, -.187, .024, .005), (.70, -.135, -.180, .025, .003)], origin=(0, Y - .006, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.052, .16, .29, .42, .54, .645, .70], chords=(0, .16, .48, .78, 1),
              cells=lambda i, j, side: "grey" if j == 0 or i == 5 or (j == 3 and i >= 3) or side < 0 else "blue",
              caps=(False, True))
    wing.edge(ship, 0, .06, .69, .0048, "steel")
    wing.edge(ship, .78, .08, .42, .002, "iron", out=.0004)
    wing.band(ship, .058, .085, .0, .9, "yellow")
    wing.band(ship, .12, .18, .08, .15, "orange")
    for x, c in ((.26, .5), (.48, .42)):
        bolt(ship, wing.point(x, c, 1, .001), V(0, 1, 0), .007)
    # pylon and missile
    x = s * .29
    plate(ship, "grey", [V(x - .006, Y - .004, -.005), V(x + .006, Y - .004, -.005), V(x + .006, Y - .004, -.115),
                         V(x - .006, Y - .004, -.115)], V(0, .040, 0), w=.003)
    rod(ship, (x, Y - .040, .03), (x, Y - .040, -.14), .010, "steel", 8)
    pod(ship, (x, Y - .068, -.015), .27, .027, nose="iron", body="white", band="orange", sides=14, fins=4, fin_cell="iron")
    ship.marker(f"muzzle_{1 if s > 0 else 2}", V(x, Y - .068, .122))

# V tail
for s, t in zip((1, -1), pair([(.030, -.285, -.42, 0, .007), (.12, -.335, -.43, 0, .005), (.215, -.385, -.44, 0, .004),
                               (.245, -.405, -.437, 0, .003)], origin=(0, Y + .025, 0), span=(.66, .75, 0), up=(-.75, .66, 0))):
    t.skin(ship, spans=[.03, .12, .205, .245], chords=(0, .62, 1),
           cells=lambda i, j, side: "yellow" if i == 2 else ("white" if side < 0 else "grey"), caps=(False, True))
    t.band(ship, .045, .075, 0, 1, "orange")
    t.edge(ship, .62, .07, .2, .002, "iron", out=.0004)
# ventral fin and exhaust collar
plate(ship, "grey", [V(.004, Y - .03, -.33), V(.004, Y - .105, -.39), V(.004, Y - .105, -.42), V(.004, Y - .02, -.40)], V(.008, 0, 0))
revolve(ship, (0, Y + .012, -.445), (0, 0, -1), [(0, .030, "yellow"), (.012, .032, "orange"), (.022, .030, "dark"),
                                                 (.038, .026, None)], 20, 1)
propeller(ship, "propeller_1", (0, Y + .012, -.492), .15, 3, "iron", "iron", "orange", spin_r=.028, spin_len=.02,
          width=.038, phase=.35)
# the tail cone behind the propeller
ship.part("propeller_1")
revolve(ship, (0, Y + .012, -.492), (0, 0, -1), [(0, .026, "orange"), (.025, .020, "orange"), (.045, .001, None)], 16, 1)
write(ship, "uav")
