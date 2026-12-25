"""Tiltrotor gunship as the concept draws it: framed canopy, chin twin guns, blue high wing, two drum nacelles with
three-blade rotors, side sponsons with door guns, twin end fins on the tailplane."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_flight import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

ship = Ship()
plate_up(ship, matched("hybrid_gunship", (1.27, 0.45, 1.18)))  # the built model's extents
ship.part("airframe")

hull = [
    (.50, [(0, .118), (.022, .120), (.034, .135), (.032, .155), (.020, .166), (0, .168)]),
    (.42, [(0, .085), (.050, .090), (.072, .120), (.070, .170), (.050, .190), (0, .193)]),
    (.30, [(0, .070), (.066, .076), (.096, .115), (.092, .195), (.062, .220), (0, .224)]),
    (.19, [(0, .066), (.072, .072), (.104, .115), (.100, .210), (.070, .250), (0, .256)]),
    (.07, [(0, .066), (.074, .072), (.106, .115), (.100, .215), (.070, .272), (0, .280)]),
    (-.06, [(0, .075), (.070, .080), (.100, .122), (.094, .215), (.064, .272), (0, .280)]),
    (-.17, [(0, .110), (.050, .114), (.072, .145), (.070, .215), (.048, .250), (0, .255)]),
    (-.30, [(0, .160), (.032, .163), (.048, .185), (.048, .225), (.032, .248), (0, .252)]),
    (-.43, [(0, .180), (.026, .182), (.038, .200), (.038, .230), (.026, .246), (0, .250)]),
    (-.50, [(0, .196), (.014, .198), (.020, .208), (.020, .226), (.014, .236), (0, .238)]),
]
loft(ship, hull, lambda i, j, s: "grey" if j == 0 else "white", axis_y=.17, caps=("white", "white"))
seam_line(ship, hull, 3, .0055, "orange", i0=2, i1=6)
seam_line(ship, hull, 1, .0035, "steel", i1=8)
# doors, hatches, handles and rivet rows
for s in (1, -1):
    for z, y, dz, dy, c, x in ((.235, .150, .060, .085, "white", .098), (.235, .150, .036, .060, "yellow", .103),
                               (.115, .172, .085, .055, "white", .104), (.115, .172, .022, .024, "yellow", .110),
                               (-.005, .185, .070, .045, "white", .100), (-.245, .205, .060, .030, "grey", .056),
                               (.375, .130, .050, .030, "grey", .080), (.36, .175, .020, .014, "yellow", .082)):
        block(ship, c, (s * x, y, z), (.012, dy, dz), c=.004)
    for z, dz in ((.155, .07), (.035, .05), (-.10, .06)):
        block(ship, "orange", (s * .099, .222, z), (.014, .016, dz), c=.004)
    for z in (.30, .25, .20, .15, .10, .05, .0, -.05):
        bolt(ship, (s * .100, .198, z), (s, .2, 0), .0042)
for z, y in ((-.20, .262), (-.32, .256), (-.42, .254)):
    block(ship, "yellow" if z < -.25 else "grey", (0, y - .004, z), (.040, .014, .050), c=.004)
block(ship, "steel", (0, .258, -.37), (.030, .014, .030), c=.004)

# canopy
canopy = [
    (.435, [(.050, .187), (.040, .200), (.024, .208), (0, .210)]),
    (.355, [(.066, .200), (.056, .250), (.034, .272), (0, .275)]),
    (.270, [(.074, .212), (.064, .272), (.040, .296), (0, .299)]),
    (.205, [(.076, .225), (.064, .275), (.040, .297), (0, .300)]),
]
loft(ship, canopy, "glass", axis_y=.20, w=.0028, caps=(None, "white"))
for j in (0, 1, 2):
    seam_line(ship, canopy, j, .0055, "grey", out=0)
for z, sec in canopy:
    line(ship, [V(x, y, z) for x, y in sec] + [V(-x, y, z) for x, y in sec[::-1][1:]], .0058, "grey")
line(ship, [V(0, sec[-1][1], z) for z, sec in canopy], .004, "grey")
rod(ship, (0, .187, .452), (0, .212, .462), .006, "yellow", 8)
knob(ship, (0, .178, .455), (0, 1, .4), .015, .012, "orange", "steel")
for s in (1, -1):
    knob(ship, (s * .074, .150, .405), (s, 0, .2), .012, .008, "yellow", "steel")

# the hump that carries the wing
hump = [(.215, [(.060, .230), (.052, .295), (.030, .312), (0, .315)]),
        (.11, [(.084, .250), (.074, .325), (.046, .350), (0, .354)]),
        (-.09, [(.080, .250), (.070, .315), (.044, .338), (0, .340)]),
        (-.17, [(.056, .232), (.046, .262), (.028, .272), (0, .274)])]
loft(ship, hump, "white", axis_y=.24, caps=("white", "white"), rivets=False)
block(ship, "white", (0, .345, .155), (.060, .024, .060), c=.008)
block(ship, "yellow", (0, .360, .155), (.020, .012, .036), c=.003)

# blue wing, orange edges, small pylons beneath
WY = .322
for s in (1, -1):
    spans = [0, .115, .225, .335]
    le = lambda x: .105 - x * .10
    te = lambda x: -.095 + x * .06
    top = lambda x: WY + .030 - x * .02
    for a, b in zip(spans[:-1], spans[1:]):
        P = lambda x, z, y: V(s * x, top(x) + y, z)
        mid_a, mid_b = le(a) * .45 + te(a) * .55, le(b) * .45 + te(b) * .55
        for za0, zb0, za1, zb1, h0, h1 in ((le(a), le(b), mid_a, mid_b, -.008, .006), (mid_a, mid_b, te(a), te(b), .006, -.012)):
            q = [P(a, za0, h0), P(b, zb0, h0), P(b, zb1, h1), P(a, za1, h1)]
            face(ship, "blue", q, V(0, 1, 0), w=.005, rivets=True)
        q = [P(a, le(a), -.008), P(b, le(b), -.008), P(b, mid_b, -.030), P(a, mid_a, -.030)]
        face(ship, "white", q, V(0, -1, 0))
        face(ship, "white", [P(a, mid_a, -.030), P(b, mid_b, -.030), P(b, te(b), -.012), P(a, te(a), -.012)], V(0, -1, 0))
        line(ship, [P(a, le(a), -.008), P(b, le(b), -.008)], .011, "orange")
        line(ship, [P(a, te(a), -.012), P(b, te(b), -.012)], .007, "orange")
    for x in (.16, .24):
        fin(ship, "grey", [V(s * x, top(x) - .03, .01), V(s * x, top(x) - .075, -.04), V(s * x, top(x) - .075, -.075),
                           V(s * x, top(x) - .02, -.07)], (1, 0, 0), .008)
for x in (-.012, .012):
    line(ship, [V(x, .358, .08), V(x, .352, -.04)], .003, "grey")


def lathe(cx, cz, profile, cell_of, n=12):
    """A turned body about an upright axis whose plates can differ round it: profile of (y, r)."""
    for i in range(len(profile) - 1):
        (y0, r0), (y1, r1) = profile[i], profile[i + 1]
        for k in range(n):
            a0, a1 = TAU * k / n, TAU * (k + 1) / n
            q = [V(cx + r * math.sin(a), y, cz + r * math.cos(a)) for r, y, a in ((r0, y0, a0), (r0, y0, a1), (r1, y1, a1),
                                                                                  (r1, y1, a0))]
            am = (a0 + a1) / 2
            face(ship, cell_of(i, k), q, V(math.sin(am), (r0 - r1) / max(y1 - y0, .02), math.cos(am)), w=.0038)


# drum nacelles
NX, NZ = .40, -.005
for n, s in enumerate((1, -1)):
    x = s * NX
    lathe(x, NZ, [(.150, .050), (.188, .088), (.232, .112), (.335, .116), (.375, .094), (.392, .056)],
          lambda i, k: "grey" if i == 0 else ("yellow" if i in (1, 2, 3) and math.cos(TAU * (k + .5) / 18 - s * math.pi / 2)
                                             * (1 if i > 1 else .8) > .35 or i in (2, 3) and
                                             math.cos(TAU * (k + .5) / 18 + s * math.pi / 2) > .65 else "white"), 18)
    face(ship, "dark", [V(x + .050 * math.sin(-TAU * k / 12), .150, NZ + .050 * math.cos(-TAU * k / 12)) for k in range(12)],
         V(0, -1, 0))
    for y, r in ((.232, .113), (.335, .117)):
        line(ship, [V(x + r * math.sin(TAU * k / 18), y, NZ + r * math.cos(TAU * k / 18)) for k in range(19)], .0065, "orange")
    for a in (0, math.pi):  # the split between the two cowl halves
        line(ship, [V(x + (r + .002) * math.sin(a + s * .5), y, NZ + (r + .002) * math.cos(a + s * .5))
                    for y, r in ((.19, .090), (.232, .113), (.335, .117), (.375, .095))], .006, "dark")
    for a, c in ((s * 1.6, "yellow"), (s * .1, "grey")):
        d = V(math.sin(a), 0, math.cos(a))
        block(ship, c, V(x, .283, NZ) + d * .118, (.042, .045, .012), c=.004, axes=[np.cross(V(0, 1, 0), d), V(0, 1, 0), d])
    revolve(ship, (x, .385, NZ), (0, 1, 0), [(0, .060, "iron"), (.020, .056, "iron"), (.024, .030, "iron"),
                                             (.045, .028, None)], 16, 4)
    hub = V(x, .445, NZ)
    ship.part(f"rotor_{n + 1}", pivot=hub)
    revolve(ship, hub, (0, 1, 0), [(-.022, .034, "iron"), (.004, .042, "grey"), (.026, .034, "grey"), (.040, .018, "grey"),
                                   (.044, .0005, None)], 16, 4)
    for k in range(3):
        a = math.radians((20, 10)[n] + 120 * k)
        d, c = V(math.sin(a), 0, math.cos(a)), V(math.cos(a), 0, -math.sin(a))
        rod(ship, hub + d * .030, hub + d * .085, .012, "iron", 8)
        rotor_blade(ship, hub, d, c, .070, .275, .058, "dark", tip=None, edge="iron", thick=.004)
        rotor_blade(ship, hub + V(0, .0008, 0), d, c, .245, .282, .054, "yellow", edge="yellow", thick=.0048, plain=False,
                    pitch=.14)
    ship.part("airframe")

# side sponsons with a door gun each
m = 3
for s in (1, -1):
    pod_ = [(.14, [(0, .085), (.020, .088), (.028, .105), (.020, .122), (0, .125)]),
            (.06, [(0, .062), (.045, .068), (.060, .100), (.045, .140), (0, .146)]),
            (-.09, [(0, .062), (.045, .068), (.060, .100), (.045, .140), (0, .146)]),
            (-.17, [(0, .090), (.020, .093), (.028, .110), (.020, .126), (0, .130)])]
    loft(ship, pod_, "white", axis_y=.10, x0=s * .105, caps=("white", "white"))
    for z in (.02, -.055):
        block(ship, "orange", (s * .158, .122, z), (.020, .016, .040), c=.004)
    block(ship, "iron", (s * .165, .093, -.03), (.030, .040, .085), c=.008)
    for dz in (-.008, -.052):
        a = V(s * .17, .090, dz)
        barrel(ship, a, a + V(s * .095, -.012, .020), .0085, sides=8)
        ship.marker(f"muzzle_{m}", a + V(s * .097, -.0125, .0204))
        m += 1

# chin turret and twin guns
block(ship, "steel", (0, .080, .435), (.070, .040, .075), c=.012)
block(ship, "orange", (0, .098, .43), (.085, .012, .030), c=.003)
for n, x in enumerate((-.022, .022)):
    rod(ship, (x, .072, .45), (x, .066, .52), .013, "iron", 10)
    barrel(ship, (x, .066, .515), (x, .055, .625), .0085, sides=8)
    ship.marker(f"muzzle_{n + 1}", V(x, .055, .627))

# tailplane and the twin end fins
for s in (1, -1):
    fin(ship, "white", [V(s * .015, .238, -.385), V(s * .200, .268, -.415), V(s * .200, .268, -.495), V(s * .015, .238, -.495)],
        (0, 1, 0), .016, rivets=True)
    x = s * .208
    out = [V(x, .225, -.405), V(x, .410, -.490), V(x, .410, -.545), V(x, .225, -.505)]
    fin(ship, "white", out, (1, 0, 0), .022, rivets=True)
    line(ship, [out[0], out[1]], .0135, "yellow")
    line(ship, [out[2], out[3]], .009, "yellow")
    fin(ship, "red", [V(x, .405, -.487), V(x, .440, -.503), V(x, .440, -.550), V(x, .405, -.546)], (1, 0, 0), .028)
    fin(ship, "orange", [V(x, .212, -.400), V(x, .235, -.410), V(x, .235, -.505), V(x, .212, -.500)], (1, 0, 0), .028)

write(ship, "hybrid_gunship")
