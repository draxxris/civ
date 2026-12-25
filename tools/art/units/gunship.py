"""Light gunship as the concept draws it: bubble cockpit in a round white pod, blue engine cowl, open lattice tail boom,
four-blade rotor, twin-barrelled gun pods on outriggers, long skids."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_flight import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

kit_air.LIGHT_SEAM = .66

ship = Ship()
plate_up(ship, matched("gunship", (1.31, 0.69, 1.57)))  # the built model's extents
ship.part("airframe")
Y = .265

cab = Body([(-.14, .070), (-.08, .120), (.04, .158), (.17, .165), (.28, .148), (.36, .105), (.41, .030)],
           top=[(-.14, .060), (-.08, .105), (.04, .140), (.17, .155), (.28, .140), (.36, .098), (.41, .028)],
           bottom=[(-.14, .060), (-.08, .110), (.04, .148), (.17, .155), (.28, .136), (.36, .092), (.41, .026)],
           centre=Y, power=2.3)
ARCS = [-math.pi / 2 + TAU * k / 12 for k in range(13)]
cab.skin(ship, [-.14, -.08, -.01, .06, .13, .195], cells="white", arcs=ARCS, seg=2, nz=1, caps=(True, False))
cab.skin(ship, [.195, .28, .355, .41], cells=lambda i, z, a: "white" if math.sin(a) < -.45 else "glass", arcs=ARCS, seg=2,
         nz=2, caps=(False, True), seam=.75)
cab.seam_ring(ship, .197, .012, "yellow", n=28, out=.002)
cab.seam_ring(ship, .183, .006, "steel", n=28)
for a in (math.pi / 2, math.pi / 2 - 1.05, math.pi / 2 + 1.05):  # the mullions
    line(ship, [cab.point(z, a, .002) for z in (.197, .245, .295, .34, .38, .41)], .0065, "white")
for a in (-.02, math.pi + .02):
    line(ship, [cab.point(z, a, .002) for z in (.197, .245, .295, .34, .38, .41)], .0065, "white")
for a in (-math.asin(.45), math.pi + math.asin(.45)):
    line(ship, [cab.point(z, a, .003) for z in (.197, .245, .295, .34, .38, .41)], .008, "yellow")
# the small round window in the chin
revolve(ship, (0, Y - .062, .385), (0, -.25, 1), [(-.02, .046, "white"), (.022, .046, "steel"), (.030, .038, "glass"),
                                                 (.038, .020, "glass"), (.040, .0005, None)], 12, 4)

# doors, hatches, orange handles and rivets on the pod
for s in (1, -1):
    m = lambda a: a if s > 0 else math.pi - a
    cab.hatch(ship, .085, m(-.02), .085, .62, "white", out=.006)
    cab.hatch(ship, -.04, m(.30), .060, .45, "grey", out=.005)
    for z, a, dz, da, c in ((.13, .52, .055, .10, "orange"), (-.055, -.42, .050, .34, "orange"), (.05, -.62, .09, .12, "orange"),
                            (.14, -.20, .022, .16, "steel"), (.02, .55, .03, .14, "steel")):
        cab.hatch(ship, z, m(a), dz, da, c, out=.010)
    for z in (-.10, -.02, .07, .15):
        for a in (.82, -.85):
            p = cab.point(z, m(a))
            bolt(ship, p, p - V(0, Y, z), .0045)
# nose fittings under the glass
for x in (-.04, .04):
    block(ship, "grey", (x, .132, .345), (.028, .018, .030), c=.004)
block(ship, "steel", (0, .112, .28), (.075, .022, .070), c=.006)

# blue engine cowl with louvres, and the white mast housing
cowl = Body([(-.20, .040), (-.14, .080), (-.02, .100), (.05, .095), (.085, .070)],
            top=[(-.20, .030), (-.14, .058), (-.02, .075), (.05, .070), (.085, .040)], bottom=.05, centre=Y + .120, power=2.8)
cowl.skin(ship, [-.20, -.14, -.075, -.01, .05, .085], cells="blue", sectors=8, seg=2, nz=1, start=-math.pi / 2)
for s in (1, -1):
    for z in (-.035, -.005, .025):
        line(ship, [cowl.point(z - .008, math.pi / 2 - s * a, .003) for a in (.95, 1.25, 1.5)], .0055, "dark")
    for z in (-.14, -.02):
        p = cowl.point(z, math.pi / 2 - s * .55, .004)
        bolt(ship, p, p - V(0, Y + .12, z), .009)
block(ship, "white", (0, Y + .165, .105), (.11, .048, .085), c=.018, rivets=True)
rod(ship, (0, Y + .19, .12), (0, Y + .215, .135), .004, "iron", 6)
# rear bulkhead and exhaust
block(ship, "orange", (0, Y - .035, -.14), (.12, .10, .030), c=.010)
for x in (-.035, .035):
    revolve(ship, (x, Y + .045, -.14), (0, 0, -1), [(0, .026, "iron"), (.055, .023, "dark"), (.055, .016, "dark"),
                                                    (.02, .0005, None)], 12, 1)

# the lattice boom
ring = lambda w, h, y, z: [V(w, y + h, z), V(-w, y + h, z), V(-w, y - h, z), V(w, y - h, z)]
truss(ship, ring(.066, .062, .315, -.135), ring(.026, .028, .385, -.715), 7, r=.0075)
block(ship, "steel", (0, .385, -.725), (.066, .072, .034), c=.010)

# tail fin, ventral fin and the one stabiliser
fin(ship, "white", [V(0, .405, -.685), V(0, .635, -.790), V(0, .640, -.850), V(0, .405, -.760)], (1, 0, 0), .020,
    rivets=True)
for a, b, c in (((.400, -.685), (.637, -.792), "yellow"), ((.405, -.766), (.625, -.850), "orange")):
    line(ship, [V(0, *a), V(0, *b)], .014, c)
fin(ship, "orange", [V(0, .625, -.785), V(0, .662, -.805), V(0, .662, -.858), V(0, .625, -.850)], (1, 0, 0), .028)
rod(ship, (0, .655, -.82), (0, .690, -.82), .0045, "steel", 6)
fin(ship, "white", [V(0, .365, -.690), V(0, .255, -.755), V(0, .255, -.790), V(0, .365, -.760)], (1, 0, 0), .018,
    trim="yellow", trim_edges=(0,), r=.012)
line(ship, [V(0, .255, -.79), V(0, .365, -.76)], .011, "orange")
fin(ship, "white", [V(-.02, .375, -.630), V(-.205, .375, -.675), V(-.205, .375, -.735), V(-.02, .375, -.710)], (0, 1, 0),
    .014, rivets=True)

# tail rotor on a gearbox
hub2 = V(.062, .435, -.742)
rod(ship, (0, .435, -.742), hub2, .017, "grey", 12)
block(ship, "steel", (.022, .435, -.742), (.030, .050, .050), c=.008)
ship.part("rotor_2", pivot=hub2)
revolve(ship, hub2, (1, 0, 0), [(-.012, .022, "iron"), (.008, .022, "yellow"), (.022, .012, "yellow"), (.026, .0005, None)],
        14, 1)
for k in range(2):
    d = V(0, math.cos(k * math.pi + .55), -math.sin(k * math.pi + .55))
    rod(ship, hub2, hub2 + d * .045, .007, "steel", 8)
    rotor_blade(ship, hub2, d, np.cross(V(1, 0, 0), d), .035, .195, .046, "iron", edge="iron", thick=.003)
ship.part("airframe")

# mast, swashplate and four-blade rotor
mz = .06
revolve(ship, (0, Y + .165, mz), (0, 1, 0), [(0, .058, "steel"), (.014, .058, "iron"), (.020, .030, "iron"),
                                             (.085, .022, "steel"), (.085, .0005, None)], 12, 4)
for k in range(6):
    a = TAU * k / 6
    rod(ship, (.046 * math.sin(a), Y + .18, mz + .046 * math.cos(a)),
        (.030 * math.sin(a + .4), Y + .25, mz + .030 * math.cos(a + .4)), .0055, "iron", 6)
hub = V(0, Y + .265, mz)
revolve(ship, hub + V(0, -.032, 0), (0, 1, 0), [(0, .042, "iron"), (.012, .042, None)], 14, 1)
ship.part("rotor_1", pivot=hub)
revolve(ship, hub, (0, 1, 0), [(-.020, .040, "steel"), (.012, .046, "white"), (.022, .038, "yellow"), (.038, .026, "yellow"),
                               (.044, .0005, None)], 12, 4)
rod(ship, hub + V(0, .04, 0), hub + V(0, .115, 0), .0045, "steel", 8)
knob(ship, hub + V(0, .115, 0), (0, 1, 0), .008, .012, "steel", "white")
for k in range(4):
    a = math.radians(12 + 90 * k)
    d, c = V(math.sin(a), 0, math.cos(a)), V(math.cos(a), 0, -math.sin(a))
    block(ship, "white", hub + d * .075, (.040, .022, .080), c=.006, axes=[c, V(0, 1, 0), d])
    knob(ship, hub + d * .088 + V(0, .011, 0), (0, 1, 0), .015, .012, "yellow", "yellow")
    rod(ship, hub + d * .10, hub + d * .165, .011, "steel", 8)
    rotor_blade(ship, hub, d, c, .155, .665, .090, "iron", edge="iron", droop=.006, thick=.006)

ship.part("airframe")

# gun pods on braced outriggers
n = 0
for s in (1, -1):
    x, y = s * .265, .190
    for z0, z1 in ((.10, .09), (-.02, .01)):
        rod(ship, (s * .125, .215, z0), (x - s * .04, y + .02, z1), .012, "steel", 8)
        rod(ship, (s * .10, .155, z0), (x - s * .04, y - .025, z1), .009, "steel", 8)
    rod(ship, (s * .10, .155, .10), (x - s * .04, y + .02, .01), .006, "steel", 6)
    revolve(ship, (x, y, -.09), (0, 0, 1), [(0, .040, "iron"), (.020, .056, "white"), (.040, .064, "white"),
                                            (.130, .064, "white"), (.205, .064, None)], 16, 4)
    for k in range(3):  # ammunition tubes along the outer side
        a = -.5 + k * .62
        p = V(x + s * .058 * math.cos(a), y + .058 * math.sin(a), 0)
        rod(ship, p + V(0, 0, -.06), p + V(0, 0, .11), .017, "white", 10)
    block(ship, "orange", (x, y, .130), (.135, .135, .040), c=.028)
    block(ship, "steel", (x, y, .156), (.095, .095, .018), c=.022)
    block(ship, "orange", (x, y, -.080), (.090, .090, .022), c=.022)
    block(ship, "grey", (x, y + .067, .03), (.050, .014, .095), c=.004, rivets=True)
    for dx in (-.026, .026):
        rod(ship, (x + dx, y, .16), (x + dx, y, .22), .019, "iron", 10)
        barrel(ship, (x + dx, y, .215), (x + dx, y, .365), .010, sides=10)
        n += 1
        ship.marker(f"muzzle_{n}", V(x + dx, y, .367))

# skids with upturned toes
for s in (1, -1):
    x = s * .185
    line(ship, [V(x, .016, -.17), V(x, .016, .30), V(x, .022, .365), V(x, .045, .41), V(x, .078, .435)], .016, "steel", 10)
    for z, bz in ((.215, .20), (-.05, -.04)):
        line(ship, [V(s * .075, .135, bz), V(s * .135, .100, z), V(x, .022, z)], .014, "steel", 8)
        block(ship, "grey", (x, .026, z), (.038, .026, .036), c=.006)

write(ship, "gunship")
