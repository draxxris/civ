"""Fusion nova: a missile whose warhead is a glowing orb held in an open cage amidships, with four broad blue fins and
an octagonal engine collar. +z is the nose."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_flight import block, knob  # noqa: E402
from kit_missiles import *  # noqa: E402,F403
from kit_air import ball  # noqa: E402
import kit_air  # noqa: E402
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

# a blue-white orb, paler than the kit's cyan lamp
kit_air._CELLS["glow"] = (2, 3, (128, 184, 255), "glow")

ship = Ship()
plate_up(ship, matched("fusion_nova", (0.58, 0.58, 1.65)))  # the built model's extents
ship.part("airframe")
R = .132
body = Body(R)


def band(z, width, r, lift=.006, cell="yellow", bolts=0):
    """A collar with fewer sides: this model carries a dozen of them."""
    collar(ship, z, width, r, lift, cell, 18, bolts=bolts)


# nose cone, z from the back (-.80) to the tip (+.85)
curved(ship, [(.66, R * .95), (.71, R * .84), (.76, R * .66), (.81, R * .42), (.84, R * .22), (.855, .001)], "cream", 4)
band(.805, .016, R * .44, .005)
band(.66, .034, R * .95, .007)
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2 + .35
    line(ship, [radial(a) * (r + .002) + V(0, 0, z) for z, r in ((.675, R * .93), (.71, R * .84), (.76, R * .66),
                                                                  (.805, R * .45))], .0038, "yellow", 4)
# forward stage
for z0, z1 in ((.47, .645), (.32, .47)):
    section(ship, z0, z1, R, cell="cream")
band(.465, .014, R, .003, "grey")
band(.315, .040, R, .009, bolts=8)
band(.265, .050, R * 1.02, .012, bolts=8)
for z, n in ((.625, 16), (.49, 16), (.44, 16), (.35, 16)):
    rivets(ship, z, R - .001, n)
for z, a in ((.575, 2.1), (.40, 1.9), (.56, 1.05)):
    body.hatch(ship, z, a, .07, .16, "cream", .006)
for z, a in ((.40, 2.6), (.42, .75)):
    knob(ship, radial(a) * R + V(0, 0, z), radial(a), .018, .020, "steel", "steel")

# the orb, seated in a yellow cup at each end
ZF, ZB = .24, -.20
ZC = (ZF + ZB) / 2
ball(ship, (0, 0, ZC), .138, .138, .180, "glow", 20, 10, panels=4, seam=1.0)
for z, d in ((ZC + .150, 1), (ZC - .150, -1)):
    band(z, .042, .092, .008)
    section(ship, *sorted((z, z + d * .085)), .072, cell="iron", panels=4)
    band(z + d * .030, .016, .074, .006, "steel")

# the cage: six bars bowed out round the orb, tied by a hoop near each end
RC = .192


def bar(a, b, angle, cell, w=.040, t=.028):
    d = b - a
    length = np.linalg.norm(d)
    f = d / length
    side = unit(np.cross(radial(angle), f))
    block(ship, cell, (a + b) / 2, (w, t, length + .006), c=.006, axes=[side, unit(np.cross(f, side)), f])


angles = [math.pi / 2 - .30 + k * math.pi / 3 for k in range(6)]


def node(angle, z, r):
    return radial(angle) * r + V(0, 0, z)


for i, a in enumerate(angles):
    path = [(ZF + .01, R * .92), (ZF - .055, RC), (ZB + .055, RC), (ZB - .01, R * .92)]
    cells = ("yellow", "white" if i % 2 else "cream", "yellow")
    for k in range(3):
        bar(node(a, *path[k]), node(a, *path[k + 1]), a, cells[k])
    for z in (ZF - .055, ZB + .055):
        block(ship, "yellow", node(a, z, RC + .002), (.054, .040, .048), c=.008,
              axes=[unit(np.cross(radial(a), V(0, 0, 1))), radial(a), V(0, 0, 1)])
        bolt(ship, node(a, z, RC + .019), radial(a), .0075)
    b = angles[(i + 1) % 6]
    for z in (ZF - .055, ZB + .055):
        m = (a + (b if b > a else b + TAU)) / 2
        bar(node(a, z, RC - .004), node(b, z, RC - .004), m, "white", .028, .022)

# rear stage
band(-.215, .050, R * 1.02, .012, bolts=8)
band(-.268, .040, R, .009, bolts=8)
for z0, z1 in ((-.44, -.285), (-.66, -.44)):
    section(ship, z0, z1, R, cell="cream")
band(-.44, .012, R, .002, "grey")
for z, n in ((-.31, 16), (-.415, 16), (-.465, 16), (-.63, 16)):
    rivets(ship, z, R - .001, n)
for a in (math.pi / 2 + .42, math.pi / 2 - .42):
    seam_along(ship, -.62, -.46, R, a)
body.hatch(ship, -.365, math.pi / 2 + .14, .085, .46, "cream", .006)
for a, z in ((math.pi / 2 - .03, -.34), (math.pi / 2 + .31, -.39)):
    bolt(ship, body.point(z, a, .007), radial(a), .007)
body.hatch(ship, -.545, math.pi / 2 - .10, .045, .70, "grey", .008)
for a in (math.pi / 2 - .5, math.pi / 2 + .28):
    body.hatch(ship, -.615, a, .068, .30, "steel", .010)
    body.hatch(ship, -.615, a, .040, .16, "iron", .013)
knob(ship, radial(2.85) * R + V(0, 0, -.60), radial(2.85), .030, .038, "iron", "dark")

# the octagonal collar, the engine block inside it and its two lamps
OCT = [math.pi / 8 + k * math.pi / 4 for k in range(8)]


def octagon(z, r):
    return [radial(a) * r + V(0, 0, z) for a in OCT]


for (z0, r0), (z1, r1), cell in (((-.650, R * 1.05), (-.665, R * 1.20), "yellow"),
                                 ((-.665, R * 1.20), (-.725, R * 1.20), "yellow"),
                                 ((-.725, R * 1.20), (-.745, R * 1.08), "orange"),
                                 ((-.745, R * 1.08), (-.745, R * .82), "yellow"),
                                 ((-.745, R * .82), (-.705, R * .78), "iron")):
    a, b = octagon(z0, r0), octagon(z1, r1)
    for i in range(8):
        j = (i + 1) % 8
        mid = (a[i] + a[j] + b[i] + b[j]) / 4
        outward = V(mid[0], mid[1], 0) * (-1 if cell == "iron" else 1) + V(0, 0, -.5 if z0 - z1 < .02 else 0)
        face(ship, cell, [a[i], a[j], b[j], b[i]], outward, w=.004)
face(ship, "dark", octagon(-.705, R * .80), V(0, 0, -1))
block(ship, "iron", (0, 0, -.735), (.105, .085, .075), c=.012)
for x, y_, sx, sy in ((-.035, .058, .048, .030), (.035, .058, .048, .030), (-.06, -.02, .030, .060),
                      (.06, -.02, .030, .060), (0, -.062, .070, .030)):
    block(ship, "iron", (x, y_, -.745), (sx, sy, .06), c=.007)
for x in (-.028, .028):
    revolve(ship, (x, 0, -.77), (0, 0, -1), [(0, .022, "steel"), (.028, .020, "dark"), (.028, .013, "dark"),
                                              (.012, .001, None)], 12, 1)
for a in (math.pi - .05, .25):
    at = radial(a) * R * .98 + V(0, 0, -.757)
    revolve(ship, at, (0, 0, -1), [(-.03, .028, "yellow"), (.012, .028, "yellow"), (.022, .019, "steel"),
                                    (.030, .001, None)], 12, 1)

# four broad fins in an X
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    framed_fin(ship, a, [(R * .9, -.335), (R + .255, -.570), (R + .255, -.705), (R * .9, -.650)], .018, "yellow",
               "blue", .024, 2, trim="yellow", trim_edges=(0, 1, 2))
    d = radial(a)
    for r, z in ((R + .255, -.700), (R + .255, -.575), (R * 1.08, -.345)):
        block(ship, "orange", d * r + V(0, 0, z), (.030, .030, .045), c=.006,
              axes=[d, unit(np.cross(V(0, 0, 1), d)), V(0, 0, 1)])
for x in (-.028, .028):
    ship.exhaust("fusion", V(x, 0, -.80), .034, .46)
write(ship, "fusion_nova")
