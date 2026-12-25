"""Dropship as the concept draws it: a faceted carrier hull with a two-leaf loading hatch on its sloped nose, a blue
tail section, and two large ducted fans with seven blades each on stub mounts."""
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
plate_up(ship, matched("dropship", (1.37, 0.42, 1.01)))  # the built model's extents
ship.part("airframe")


TALL, BELLY = 1.55, .018  # how much deeper than first drawn the carrier is, measured up from its belly


def sec(belly, w0, y0, w1, y1, w2, y2, w3, top):
    w0 *= 1.12  # a fuller keel
    return [(0, belly), (w0, belly + .002), (w1, y0), (w2, y1), (w3, y2), (0, top)]


hull = [
    (.50, sec(.050, .085, .078, .128, .100, .122, .112, .095, .114)),
    (.43, sec(.035, .105, .074, .165, .116, .150, .140, .100, .143)),
    (.25, sec(.020, .135, .085, .208, .170, .188, .216, .112, .220)),
    (.06, sec(.018, .148, .090, .222, .188, .202, .242, .122, .246)),
    (-.17, sec(.020, .148, .090, .222, .190, .204, .246, .125, .250)),
    (-.34, sec(.030, .148, .095, .218, .200, .202, .258, .128, .262)),
    (-.48, sec(.060, .110, .105, .175, .192, .165, .236, .112, .240)),
]
loft(ship, hull, lambda i, j, s: "grey" if j == 0 else ("blue" if i >= 4 else "white"), axis_y=.13,
     caps=("white", "blue"), w=.006)
# the yellow frame round the nose and round the tail
for s in (1, -1):
    line(ship, [V(s * a[2][0] * 1.01, a[2][1], z) for z, a in hull[:2]], .016, "yellow")
    line(ship, [V(s * a[3][0] * 1.01, a[3][1] + .002, z) for z, a in hull[:3]], .012, "yellow")
    line(ship, [V(s * x * 1.01, y, -.483) for x, y in hull[-1][1][1:5]], .012, "yellow")
line(ship, [V(-.128, .100, .503), V(-.085, .052, .503), V(.085, .052, .503), V(.128, .100, .503)], .014, "yellow")
line(ship, [V(-.112, .240, -.485), V(.112, .240, -.485)], .010, "yellow")
line(ship, [V(-.11, .060, -.485), V(.11, .060, -.485)], .010, "yellow")


def top_at(z):
    zs = [h[0] for h in hull][::-1]
    return float(np.interp(z, zs, [h[1][5][1] for h in hull][::-1]))


# the loading hatch: two leaves down the sloped nose, hinged across
def slope(z, x, lift):
    return V(x, top_at(z) + lift, z)


for z0, z1, w0, w1 in ((.492, .375, .078, .090), (.366, .250, .092, .104)):
    face(ship, "white", [slope(z0, -w0, .012), slope(z0, w0, .012), slope(z1, w1, .012), slope(z1, -w1, .012)], V(0, 1, .4),
         w=.006, rivets=True)
    for s in (1, -1):
        oriented(ship, "grey", [slope(z0, s * w0, .012), slope(z1, s * w1, .012), slope(z1, s * w1, -.006),
                                slope(z0, s * w0, -.006)], V(s, 0, 0), shade=.7)
    for z, w in ((z0, w0), (z1, w1)):
        oriented(ship, "grey", [slope(z, -w, .012), slope(z, w, .012), slope(z, w, -.006), slope(z, -w, -.006)],
                 V(0, 0, 1 if z == z0 else -1), shade=.7)
for x in (-.045, .045):
    rod(ship, slope(.392, x, .018), slope(.350, x, .018), .007, "steel", 8)
    for z in (.395, .347):
        block(ship, "steel", slope(z, x, .014), (.024, .010, .014), c=.002)
rod(ship, slope(.497, -.075, .006), slope(.497, .075, .006), .010, "iron", 10)
for s in (1, -1):
    line(ship, [slope(z, s * w, .012) for z, w in ((.50, .098), (.375, .106), (.25, .122), (.215, .122))], .011, "yellow")
    for z in (.455, .34, .27):
        block(ship, "orange", slope(z, s * (.128 if z < .3 else .118 if z < .4 else .11), -.002 - (.006 if z < .4 else 0)),
              (.018, .014, .028), c=.003)
    # the orange mark on each nose cheek
    for k, (dz, ln) in enumerate(((0, .050), (-.026, .034))):
        a = V(s * (.149 + k * .014), .128 + k * .012, .43 + dz - .012)
        block(ship, "orange", a, (.008, .012, ln), c=.002,
              axes=[V(1, 0, 0), V(0, 1, 0), unit(V(s * -.22, 0, .97))])
    block(ship, "orange", (s * .118, .064, .47), (.030, .016, .014), c=.003)

# raised white deck house with its hatches
house = [(.215, [(.078, .200), (.074, .226), (.055, .234), (0, .236)]),
         (.16, [(.098, .220), (.092, .264), (.064, .274), (0, .276)]),
         (-.10, [(.102, .230), (.096, .270), (.068, .280), (0, .282)]),
         (-.15, [(.096, .225), (.090, .256), (.064, .262), (0, .264)])]
loft(ship, house, "white", axis_y=.22, caps=("white", "white"))
block(ship, "white", (0, .283, -.015), (.085, .016, .11), c=.005)
block(ship, "white", (0, .281, .105), (.060, .014, .060), c=.004)
for x, z in ((.055, .15), (-.055, .15), (.022, .105), (-.022, .105)):
    block(ship, "orange" if z < .12 else "grey", (x, .284, z), (.018, .010, .022), c=.003)
for s in (1, -1):
    for z, ln in ((.11, .055), (.035, .055), (-.085, .055)):
        block(ship, "yellow", (s * .078, .281, z), (.016, .012, ln), c=.003)
    # deck vents and side boxes
    block(ship, "white", (s * .155, .236, .03), (.052, .022, .11), c=.008)
    block(ship, "yellow", (s * .158, .249, .03), (.014, .008, .08), c=.002)
    block(ship, "white", (s * .214, .155, .12), (.022, .065, .075), c=.008, rivets=True)
    block(ship, "steel", (s * .226, .150, .12), (.008, .024, .034), c=.002)
    block(ship, "white", (s * .160, .212, .175), (.040, .020, .085), c=.006)
    block(ship, "orange", (s * .216, .192, .03), (.012, .020, .036), c=.003)
    block(ship, "steel", (s * .190, .085, .24), (.022, .050, .045), c=.006)
    for z in (.21, .09):
        bolt(ship, (s * .215, .110, z), (s, -.2, 0), .006)

# blue tail deck: two raised hatches, gold stripes and bars
for z, ln in ((-.235, .085), (-.345, .10)):
    y = top_at(z) + .006
    block(ship, "blue", (0, y, z), (.135, .016, ln), c=.005, rivets=True)
    for x in (-.010, .014):
        block(ship, "yellow", (x, y + .009, z), (.008, .004, ln * .92), c=.001)
for s in (1, -1):
    for z, ln in ((-.22, .045), (-.32, .045), (-.425, .065)):
        block(ship, "yellow", (s * .098, top_at(z) + .004, z), (.022, .012, ln), c=.003)
    block(ship, "yellow", (s * .216, .158, -.31), (.010, .024, .085), c=.003)
    block(ship, "blue", (s * .207, .150, -.38), (.022, .075, .050), c=.008)
    block(ship, "orange", (s * .220, .150, -.385), (.008, .026, .030), c=.002)
    block(ship, "orange", (s * .186, .228, -.33), (.020, .012, .060), c=.003)
    block(ship, "orange", (s * .060, .110, -.492), (.040, .016, .014), c=.003)



def deepen(k, base):
    """Stretch everything built so far (the hull and what is fixed to it) upward from base, which lands on y = 0."""
    for surfaces in ship.parts.values():
        for store in surfaces.values():
            store[0] = [np.column_stack([p[:, 0], (p[:, 1] - base) * k, p[:, 2]]) for p in store[0]]
            normals = [n / np.array([1, k, 1]) for n in store[1]]
            store[1] = [n / np.linalg.norm(n, axis=1, keepdims=True) for n in normals]


deepen(TALL, BELLY)

# ducted fans
FY, FZ, R = .100, -.055, .228
DUCT = 1.22  # the ducts are deepened with the hull
for n, s in enumerate((1, -1)):
    x = s * .456
    profile = [(0, R * .74, "grey"), (0, R * .91, "yellow"), (.020, R * .99, "white"), (.040, R, "yellow"),
               (.058, R, "white"), (.104, R * .975, "yellow"), (.120, R * .91, "white"), (.122, R * .83, "grey"),
               (.098, R * .76, "iron"), (0, R * .74, None)]
    revolve(ship, (x, FY, FZ), (0, 1, 0), [(t * DUCT, r, cell) for t, r, cell in profile], 24, 6, w=.0035)
    for a in (math.pi * .5 * s + .75, math.pi * .5 * s - .75, -math.pi * .5 * s):
        d = V(math.sin(a), 0, math.cos(a))
        axes = [np.cross(V(0, 1, 0), d), V(0, 1, 0), d]
        block(ship, "grey", V(x, FY + .070 * DUCT, FZ) + d * R * .995, (.040, .042, .016), c=.004, axes=axes)
        block(ship, "yellow", V(x, FY + .070 * DUCT, FZ) + d * R * 1.04, (.018, .016, .006), c=.001, axes=axes)
    # motor on three stators, so the rotor is carried
    revolve(ship, (x, FY + .004, FZ), (0, 1, 0), [(0, .030, "iron"), (.012, .046, "iron"), (.045, .044, "steel"),
                                                  (.056, .022, None)], 12, 4)
    for k in range(3):
        a = TAU * k / 3 + .5
        d = V(math.sin(a), 0, math.cos(a))
        rod(ship, V(x, FY + .022, FZ) + d * .035, V(x, FY + .022, FZ) + d * R * .76, .012, "iron", 6)
    hub = V(x, FY + .092, FZ)
    ship.part(f"rotor_{n + 1}", pivot=hub)
    revolve(ship, hub, (0, 1, 0), [(-.022, .040, "iron"), (.004, .054, "iron"), (.012, .046, "yellow"), (.032, .040, "yellow"),
                                   (.050, .022, "yellow"), (.056, .0005, None)], 16, 4)
    for k in range(7):
        a = TAU * k / 7 + .25 * s
        d, c = V(math.sin(a), 0, math.cos(a)), V(math.cos(a), 0, -math.sin(a))
        rotor_blade(ship, hub, d, c, .045, R * .735, .064, "grey", edge="steel", pitch=.32, thick=.004)
    ship.part("airframe")
    # stub mount
    block(ship, "steel", (s * .224, FY + .060, FZ), (.056, .090, .120), c=.012)
    for dz in (-.038, .038):
        rod(ship, (s * .19, FY + .070, FZ + dz), (s * .265, FY + .060, FZ + dz), .020, "grey", 10)
    block(ship, "grey", (s * .212, FY + .106, FZ), (.050, .022, .070), c=.005)
    block(ship, "orange", (s * .214, FY + .030, FZ + .085), (.024, .018, .030), c=.003)

write(ship, "dropship")
