"""Tactical nuke: a short fat missile with a red-tipped cone, yellow bands, two sets of blue fins and a wide nozzle.
+z is the nose."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_flight import block  # noqa: E402
from kit_missiles import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

ship = Ship()
plate_up(ship, matched("tactical_nuke", (0.5, 0.5, 1.72)))  # the built model's extents
ship.part("airframe")
R = .144
body = Body(R)

# nose, z from the back (-.72) to the tip (+.90)
curved(ship, [(.775, R * .30), (.90, .001)], "red", 1)
curved(ship, [(.64, R * .66), (.71, R * .48), (.775, R * .30)], "grey", 2)
curved(ship, [(.50, R * .93), (.57, R * .81), (.64, R * .66)], "grey", 2)
rivets(ship, .515, R * .90, 14)
collar(ship, .485, .034, R * .93, .006, "red")
for z0, z1 in ((.37, .47), (.17, .37), (-.05, .17), (-.27, -.05), (-.47, -.27), (-.56, -.47)):
    section(ship, z0, z1, R, cell="cream")
collar(ship, .370, .044, R, .007)
collar(ship, .040, .046, R, .007)
collar(ship, -.470, .044, R, .007, bolts=8)
for z, n in ((.447, 20), (.318, 20), (.092, 20), (-.012, 20), (-.245, 20), (-.29, 20), (-.525, 18)):
    rivets(ship, z, R - .001, n)
for a in (math.pi / 2 + .55, math.pi / 2 - .55, math.pi + .25, -.25):
    seam_along(ship, .07, .34, R, a)
    seam_along(ship, -.44, .01, R, a)

# the access hatch on top: a raised frame, a dark window and an orange latch
body.hatch(ship, .225, math.pi / 2 + .12, .135, .54, "cream", .005)
body.hatch(ship, .215, math.pi / 2 + .12, .082, .26, "dark", .0075)
body.hatch(ship, .268, math.pi / 2 + .12, .024, .23, "orange", .010)
for a, z in ((math.pi / 2 - .12, .175), (math.pi / 2 + .36, .175), (math.pi / 2 - .12, .29), (math.pi / 2 + .36, .29)):
    bolt(ship, body.point(z, a, .006), radial(a), .0055)
# the two orange tabs and a small service plate
for a, z in ((math.pi / 2 - .70, -.14), (math.pi / 2 - .75, .42)):
    body.hatch(ship, z, a, .062, .16, "orange", .008)
body.hatch(ship, -.34, math.pi / 2 + .82, .11, .34, "grey")
body.hatch(ship, -.17, math.pi / 2 - .95, .085, .34, "cream")

# the tail: a grey end collar, a neck and the wide nozzle
collar(ship, -.575, .040, R * .96, .007, "cream", bolts=10)
section(ship, -.63, -.595, R * .76, R * .84, "iron", 4)
collar(ship, -.635, .024, R * .74, .007, "iron")
nozzle_bell(ship, -.645, R * .70, R * .83, .175, "iron", 28)
for k in range(12):
    seam_along(ship, -.81, -.73, R * .80, TAU * k / 12, size=.0022, cell="dark")

# fins in an X, a small set forward and a larger set aft, each on two hinge lugs
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    framed_fin(ship, a, [(R * .9, .215), (R + .135, .100), (R + .135, -.005), (R * .9, .020)], .013, "grey", "blue", .017)
    framed_fin(ship, a, [(R * .9, -.225), (R + .200, -.385), (R + .200, -.520), (R * .9, -.505)], .015, "grey", "blue", .020)
    d = radial(a)
    for z, h in ((.175, .012), (.065, .012), (-.29, .014), (-.45, .014)):
        block(ship, "grey", d * (R + .008) + V(0, 0, z), (.030, .030, .040), c=.006,
              axes=[d, unit(np.cross(V(0, 0, 1), d)), V(0, 0, 1)])
ship.exhaust("rocket", V(0, 0, -.82), .090, .48)
write(ship, "tactical_nuke")
