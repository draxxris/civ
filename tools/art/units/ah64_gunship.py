"""Attack helicopter as the concept draws it: stepped tandem canopy, blue armour flanks, yellow square intakes, stub
wings with three missiles each, chin gun, mast sensor ball, tail with end-plated stabilisers."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air  # noqa: E402
import shipkit  # noqa: E402
from kit_flight import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

kit_air.LIGHT_SEAM = .66
# the concept's glass is a dark slate blue: lighter on the roof panes, nearly navy on the flanks
kit_air._CELLS["glass"] = (3, 2, (66, 96, 120), "glass")
kit_air._CELLS["sky"] = shipkit.CELLS["sky"] = (0, 3, (40, 60, 80), "glass")

ship = Ship()
plate_up(ship, matched("ah64_gunship", (1.26, 0.59, 1.5)))  # the built model's extents
ship.part("airframe")


def between(stations, extra):
    """The stations with more added by interpolation, so that the plating has more joints."""
    zs = [z for z, _ in stations]
    out = dict(stations)
    for z in extra:
        i = next(i for i in range(len(zs) - 1) if zs[i] >= z >= zs[i + 1])
        f = (zs[i] - z) / (zs[i] - zs[i + 1])
        out[z] = [(a + (c - a) * f, b + (d - b) * f) for (a, b), (c, d) in zip(stations[i][1], stations[i + 1][1])]
    return sorted(out.items(), reverse=True)


hull = between([
    (.50, [(0, .150), (.032, .152), (.048, .172), (.048, .192), (.032, .207), (0, .210)]),
    (.43, [(0, .128), (.058, .132), (.080, .165), (.076, .208), (.052, .230), (0, .234)]),
    (.27, [(0, .116), (.072, .120), (.102, .162), (.098, .228), (.068, .258), (0, .262)]),
    (.11, [(0, .112), (.078, .116), (.110, .162), (.105, .245), (.072, .290), (0, .296)]),
    (-.05, [(0, .118), (.076, .122), (.108, .168), (.102, .256), (.066, .308), (0, .314)]),
    (-.18, [(0, .165), (.046, .168), (.062, .195), (.062, .250), (.040, .285), (0, .290)]),
], (.355, .19, .03, -.11))
WIDE = 1.14
hull = [(z, [(x * WIDE, y) for x, y in sec]) for z, sec in hull]
loft(ship, hull, lambda i, j, s: "blue" if j in (1, 2) else ("grey" if j == 0 else "white"), axis_y=.21, rivets=False,
     caps=("white", "white"))
seam_line(ship, hull, 3, .0045, "yellow")
seam_line(ship, hull, 1, .0035, "yellow", i1=3)
# raised armour plates on the flanks, hatches and rivets
for s in (1, -1):
    for z, y, dz, dy, c in ((.265, .190, .085, .050, "blue"), (.165, .197, .085, .062, "blue"),
                            (.055, .200, .100, .070, "blue"), (-.075, .210, .085, .060, "blue")):
        x = s * (.118 if z < .2 else .111)
        block(ship, c, (x, y, z), (.020, dy, dz), c=.006)
        rivet_row(ship, (x + s * .010, y + dy * .32, z - dz * .4), (x + s * .010, y + dy * .32, z + dz * .4), (s, 0, 0), 2)
    knob(ship, (s * .112, .185, .345), (s, 0, 0), .010, .008, "steel", "grey")
    block(ship, "yellow", (s * .131, .182, .055), (.006, .008, .028), c=.002)
    block(ship, "steel", (s * .074, .180, .455), (.008, .020, .030), c=.003)
block(ship, "white", (0, .216, .505), (.045, .016, .020), c=.005)
for x in (-.012, .012):
    knob(ship, (x, .200, .515), (0, 0, 1), .008, .006, "steel", "dark")

# the stepped canopy: two cockpits, each pane set in its own thin frame, and a solid roof over the rear seat
# (z, sill half width, sill height, eave half width, eave height)
canopy = [
    (.492, .046, .196, .034, .217),  # nose
    (.420, .072, .214, .050, .272),  # top of the front windscreen
    (.300, .087, .240, .056, .312),  # top of the gunner's roof pane
    (.272, .090, .246, .060, .324),  # foot of the pilot's windscreen
    (.168, .095, .266, .062, .388),  # its top
    (.062, .090, .282, .056, .390),  # end of the roof, against the engine deck
]
FRAME, SHADE = .0050, .86


def pane(cell, quad, out, glass, inner=None, shape=None):
    """A facet of the canopy: a frame in hull colour and, inside it, one pane (none when glass is None). shape lists
    the pane's corners as (along, up) fractions of the facet, when it is not the facet inset by the frame."""
    q = [np.asarray(p, float) for p in quad]
    if glass is None:
        face(ship, cell, q, out, w=.004, shade=SHADE)
        return
    n = unit(np.cross(q[2] - q[0], q[3] - q[1]))
    if np.dot(n, out) < 0:
        n = -n

    def at(u, v):
        return (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v

    fu = min(FRAME / np.linalg.norm((q[1] + q[2]) / 2 - (q[0] + q[3]) / 2), .2)
    fv = min(FRAME / np.linalg.norm((q[3] + q[2]) / 2 - (q[0] + q[1]) / 2), .2)
    oriented(ship, cell, [q[0], q[1], q[2], q[3]], n, shade=SHADE)
    corners = shape or [(0, 0), (1, 0), (1, 1), (0, 1)]
    uv = [(fu + u * (1 - 2 * fu), fv + v * (1 - 2 * fv)) for u, v in corners]
    pts = [at(u, v) + n * .0014 for u, v in uv]
    # a dark reveal round the pane, then the glass
    mid = sum(pts) / len(pts)
    oriented(ship, "iron", [p + unit(p - mid) * .0022 - n * .0006 for p in pts], n)
    oriented(ship, glass, pts, n, uvs=[(.08 + .84 * u, .08 + .84 * v) for u, v in corners])


for i in range(len(canopy) - 1):
    (z0, xb0, yb0, xe0, ye0), (z1, xb1, yb1, xe1, ye1) = canopy[i], canopy[i + 1]
    top = [V(-xe0, ye0, z0), V(xe0, ye0, z0), V(xe1, ye1, z1), V(-xe1, ye1, z1)]
    pane("white", top, V(0, 1, .4), "glass" if i in (0, 1, 3) else None)
    for s in (1, -1):
        q = [V(s * xb0, yb0, z0), V(s * xb1, yb1, z1), V(s * xe1, ye1, z1), V(s * xe0, ye0, z0)]
        shape = {0: [(.30, .12), (1, 0), (1, 1)],  # the sliver beside the front windscreen
                 4: [(0, 0), (.62, 0), (.72, .55), (.52, 1), (0, 1)]}.get(i)  # the pilot's rear side window
        pane("white", q, V(s, .3, 0), None if i == 2 else "sky", shape=shape)
z, xb, yb, xe, ye = canopy[0]
face(ship, "white", [V(-xb, yb, z), V(xb, yb, z), V(xe, ye, z), V(-xe, ye, z)], V(0, 0, 1), shade=SHADE)
z, xb, yb, xe, ye = canopy[-1]
face(ship, "white", [V(-xb, yb, z), V(xb, yb, z), V(xe, ye, z), V(-xe, ye, z)], V(0, 0, -1), shade=SHADE)
for s in (1, -1):
    line(ship, [V(s * (xb + .004), yb + .001, z) for z, xb, yb, _, _ in canopy], .0050, "yellow")
    line(ship, [V(s * xe, ye, z) for z, _, _, xe, ye in canopy[4:]], .0032, "yellow")
    line(ship, [V(s * canopy[-1][1], canopy[-1][2], .066), V(s * canopy[-1][3], canopy[-1][4], .066)], .0038, "yellow")
# the marking on the rear roof
line(ship, [V(x, .392, z) for x, z in ((.020, .085), (.016, .125), (-.016, .125), (-.020, .085))], .0030, "yellow")
for x in (-.014, .014):  # the two sensor studs on the nose
    knob(ship, (x, .212, .489), (0, .5, 1), .009, .010, "steel", "grey")

# engine deck under the rotor
deck = [(.085, [(.060, .285), (.060, .335), (.040, .366), (0, .368)]),
        (-.02, [(.064, .290), (.064, .352), (.044, .382), (0, .384)]),
        (-.13, [(.050, .270), (.050, .325), (.032, .350), (0, .352)])]
loft(ship, deck, "white", axis_y=.30, caps=("white", "white"))
for x, z in ((.040, .060), (-.040, .060), (.035, -.085), (-.035, -.085)):
    knob(ship, (x, .370, z), (0, 1, 0), .010, .010, "steel", "yellow" if z < 0 else "grey")
block(ship, "grey", (0, .366, -.105), (.045, .016, .050), c=.004)

# engines with square yellow intakes
for s in (1, -1):
    x = s * .140
    nac = [(.075, [(.0, .262), (.040, .262), (.046, .275), (.046, .325), (.034, .340), (0, .340)]),
           (-.035, [(.0, .262), (.040, .262), (.046, .275), (.046, .325), (.034, .340), (0, .340)]),
           (-.150, [(.0, .272), (.028, .272), (.034, .282), (.034, .315), (.024, .326), (0, .326)])]
    loft(ship, nac, lambda i, j, side: "blue" if side == s and j in (1, 2) and i == 1 else "white", axis_y=.30,
         x0=x, caps=("white", None))
    for dy, dx, sx, sy in ((.046, 0, .108, .016), (-.046, 0, .108, .016), (0, .046, .016, .080), (0, -.046, .016, .080)):
        ship.box("yellow", (x + dx, .301 + dy, .090), (sx, sy, .034))
    face(ship, "dark", [V(x - .040, .262, .080), V(x + .040, .262, .080), V(x + .040, .340, .080), V(x - .040, .340, .080)],
         V(0, 0, 1))
    block(ship, "iron", (x, .301, .088), (.008, .074, .006), c=.002)
    revolve(ship, (x, .299, -.148), (0, 0, -1), [(0, .027, "iron"), (.035, .025, "dark"), (.035, .019, "dark"),
                                                 (.005, .0005, None)], 12, 1)
    block(ship, "yellow", (x, .343, -.02), (.040, .006, .014), c=.002)
    block(ship, "grey", (s * .112, .295, -.01), (.030, .040, .12), c=.006)

# stub wings, their pylons and missiles
for s in (1, -1):
    def W_(x, z, y=0.0):
        return V(s * (.11 + (x - .10) * 1.18), .212 - (x - .10) * .16 + y, z * 1.25)

    for x0, x1, a, b, c, d, cell in ((.098, .175, .050, .035, -.065, -.070, "white"), (.175, .262, .035, .018, -.070, -.076, "white"),
                                     (.262, .285, .018, .013, -.076, -.078, "yellow"), (.285, .315, .013, .006, -.078, -.080, "white")):
        plate(ship, cell, [W_(x0, a), W_(x1, b), W_(x1, d), W_(x0, c)], V(0, .020, 0), w=.004)
    line(ship, [W_(.10, .050, -.010), W_(.315, .006, -.010)], .006, "steel")
    rod(ship, W_(.315, .02, -.012), W_(.315, -.085, -.012), .012, "grey", 12)
    for z in (.022, -.087):
        knob(ship, W_(.315, z, -.012), (0, 0, 1 if z > 0 else -1), .009, .008, "steel", "red")
    for k, x in enumerate((.150, .220, .290)):
        wx = W_(x, 0)[0]
        y = W_(x, 0)[1] - .070
        z = .045 - k * .022
        plate(ship, "grey", [V(wx - .005, y + .06, z - .01), V(wx + .005, y + .06, z - .01),
                             V(wx + .005, y + .06, z - .07), V(wx - .005, y + .06, z - .07)], V(0, .048, 0), w=.003)
        rod(ship, V(wx, y + .020, z - .09), V(wx, y + .020, z + .04), .005, "steel", 8)
        revolve(ship, V(wx, y, z - .085), (0, 0, 1),
                [(0, .012, "iron"), (.010, .019, "white"), (.150, .019, "orange"), (.182, .013, "orange"), (.197, .0005, None)],
                10, 1, w=.0025)
        oriented(ship, "dark", [V(wx + .012 * math.cos(TAU * i / 12), y + .012 * math.sin(TAU * i / 12), z - .085)
                                for i in range(10)], V(0, 0, -1))
        for dx, dy in ((1, 0), (-1, 0), (0, -1)):
            d, n = V(dx, dy, 0), V(dy, dx, 0)
            root = V(wx, y, z - .082)
            plate(ship, "grey", [root + d * .016, root + d * .034, root + d * .034 + V(0, 0, .016),
                                 root + d * .016 + V(0, 0, .042)], n * .003, w=.0015)

# chin sensor and twin gun
revolve(ship, (0, .140, .425), (0, -1, 0), [(-.010, .040, "white"), (.022, .040, "white"), (.036, .028, "grey"),
                                            (.042, .0005, None)], 16, 4)
block(ship, "iron", (0, .095, .475), (.050, .034, .050), c=.010)
knob(ship, (.028, .095, .475), (1, 0, 0), .016, .006, "iron", "steel")
rod(ship, (0, .135, .465), (0, .100, .475), .012, "iron", 10)
for x in (-.013, .013):
    barrel(ship, (x, .093, .49), (x, .078, .665), .0075, sides=10)
block(ship, "iron", (0, .085, .575), (.040, .012, .012), c=.003)
ship.marker("muzzle_1", V(0, .078, .667))

# landing gear: splayed struts on short skids
for s in (1, -1):
    top, foot = V(s * .080, .135, .110), V(s * .142, .022, .125)
    rod(ship, top, foot, .011, "iron", 10)
    rod(ship, V(s * .085, .130, .020), foot + V(0, .025, -.012), .007, "steel", 8)
    knob(ship, foot + V(s * .004, .012, 0), (s, 0, 0), .014, .010, "iron", "steel")
    line(ship, [V(s * .142, .048, .215), V(s * .142, .016, .190), V(s * .142, .012, .150), V(s * .142, .012, .075),
                V(s * .142, .022, .050)], .012, "iron", 8)
    rod(ship, foot, V(s * .142, .012, .125), .009, "steel", 8)

# tail boom
boom = [(z, [(0, y - r), (r * .72, y - r * .7), (r, y), (r * .72, y + r * .75), (0, y + r)])
        for z, y, r in ((-.17, .232, .056), (-.29, .248, .047), (-.41, .262, .040), (-.53, .275, .033), (-.66, .288, .025),
                        (-.71, .292, .018))]
loft(ship, boom, lambda i, j, s: "blue" if j in (1, 2) and i in (0, 1, 2) else "white", axis_y=.26, w=.004,
     caps=(None, "white"), rivets=False)
seam_line(ship, boom, 3, .004, "steel")
for z, y, r in ((-.29, .248, .047), (-.53, .275, .033)):
    line(ship, [V(r * 1.06 * math.sin(TAU * k / 16), y + r * 1.06 * math.cos(TAU * k / 16), z) for k in range(17)], .006,
         "yellow")
rod(ship, (0, .295, -.14), (0, .318, -.56), .012, "steel", 10)
for z in (-.24, -.36, -.48):
    block(ship, "grey", (0, .303 - (z + .14) * .05, z), (.030, .020, .030), c=.004)
    for s in (1, -1):
        bolt(ship, (s * .050, .250 - (z + .17) * .08, z), (s, 0, 0), .006)

# fin, lower fin, stabilisers with end plates
fin(ship, "white", [V(0, .295, -.585), V(0, .505, -.700), V(0, .505, -.758), V(0, .295, -.715)], (1, 0, 0), .020,
    trim="yellow", trim_edges=(0, 2), r=.009, rivets=True)
fin(ship, "orange", [V(0, .503, -.697), V(0, .545, -.722), V(0, .545, -.765), V(0, .503, -.760)], (1, 0, 0), .024)
for dz in (-.725, -.745):
    rod(ship, (0, .54, dz), (0, .57, dz), .003, "steel", 6)
fin(ship, "white", [V(0, .285, -.62), V(0, .185, -.685), V(0, .185, -.715), V(0, .285, -.70)], (1, 0, 0), .014,
    trim="yellow", trim_edges=(1,))
for s in (1, -1):
    fin(ship, "yellow", [V(s * .012, .283, -.565), V(s * .175, .283, -.605), V(s * .175, .283, -.665), V(s * .012, .283, -.655)],
        (0, 1, 0), .012, rivets=True)
    x = s * .183
    fin(ship, "white", [V(x, .245, -.615), V(x, .350, -.655), V(x, .350, -.690), V(x, .245, -.665)], (1, 0, 0), .014)
    fin(ship, "orange", [V(x, .350, -.655), V(x, .378, -.667), V(x, .378, -.692), V(x, .350, -.690)], (1, 0, 0), .016)
    fin(ship, "orange", [V(x, .225, -.607), V(x, .245, -.615), V(x, .245, -.665), V(x, .225, -.660)], (1, 0, 0), .016)

# main rotor mast, hub and the sensor ball
revolve(ship, (0, .375, 0), (0, 1, 0), [(0, .040, "iron"), (.018, .040, "steel"), (.022, .020, "iron"),
                                        (.075, .020, "iron"), (.075, .0005, None)], 12, 4)
for k in range(6):
    a = TAU * k / 6
    rod(ship, (.033 * math.sin(a), .385, .033 * math.cos(a)), (.018 * math.sin(a + .5), .445, .018 * math.cos(a + .5)),
        .004, "steel", 6)
hub = V(0, .455, 0)
ship.part("rotor_1", pivot=hub)
revolve(ship, hub, (0, 1, 0), [(-.014, .030, "iron"), (-.008, .052, "steel"), (.008, .052, "yellow"), (.018, .046, "white"),
                               (.032, .024, "grey"), (.036, .0005, None)], 16, 4)
for k in range(4):
    a = math.radians(8 + 90 * k)
    d, c = V(math.sin(a), 0, math.cos(a)), V(math.cos(a), 0, -math.sin(a))
    rod(ship, hub + d * .035, hub + d * .12, .009, "steel", 8)
    block(ship, "iron", hub + d * .085, (.034, .018, .040), c=.004, axes=[c, V(0, 1, 0), d])
    knob(ship, hub + d * .085 + V(0, .009, 0), (0, 1, 0), .010, .008, "steel", "yellow")
    rod(ship, hub + d * .12 - c * .016, hub + d * .15, .006, "iron", 6)
    rod(ship, hub + d * .12 + c * .016, hub + d * .15, .006, "iron", 6)
    rotor_blade(ship, hub, d, c, .135, .625, .074, "iron", tip=None, edge="steel", droop=.008)
    rotor_blade(ship, hub + V(0, .0006, 0), d, c, .585, .635, .068, "steel", droop=.009, pitch=.14, thick=.0046)
ship.part("airframe")
rod(ship, hub + V(0, .03, 0), hub + V(0, .070, 0), .011, "steel", 10)
eye = hub + V(0, .100, 0)
ball(ship, eye, .040, .040, .040, "white", n=12, m=6, panels=4)
revolve(ship, eye, (0, 0, 1), [(.024, .023, "steel"), (.038, .022, "steel"), (.039, .017, "glass"), (.044, .008, "glass"),
                               (.045, .0005, None)], 20, 1)
revolve(ship, eye + V(0, -.034, 0), (0, 1, 0), [(0, .018, "grey"), (.010, .018, None)], 16, 1)

# tail rotor, on the far side of the fin
hub2 = V(-.038, .455, -.718)
rod(ship, (0, .455, -.718), hub2, .012, "iron", 10)
ship.part("rotor_2", pivot=hub2)
revolve(ship, hub2, (-1, 0, 0), [(-.008, .018, "iron"), (.012, .018, "steel"), (.022, .0005, None)], 14, 1)
for k in range(4):
    a = math.radians(25 + 90 * k)
    d = V(0, math.cos(a), math.sin(a))
    rotor_blade(ship, hub2, d, np.cross(V(1, 0, 0), d), .016, .128, .030, "iron", tip=None, edge="steel", thick=.0025, plain=True)

write(ship, "ah64_gunship")
