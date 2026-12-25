"""The Blackbird: a long chined needle with blue back panels, two spiked nacelles mid-wing and canted fins ahead of the
exhausts."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402
from kit_air import armour, cuts, plated, runs  # noqa: E402

kit_air.LIGHT = ("white", "cream", "grey")
kit_air.LIGHT_SEAM = .68

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("sr71", (0.78, 0.25, 1.22)))  # the built model's extents
Y = .10
EDGE = .0045  # half the thickness of the chine's edge
NX, NR = .215, .063  # nacelle centre line and radius

width = line_curve([(-.50, .003), (-.41, .048), (-.34, .150), (-.22, .178), (-.10, .170), (0, .148), (.10, .112), (.20, .074),
                    (.30, .056), (.42, .044), (.55, .027), (.66, .002)])
spine_h = curve([(-.50, .004), (-.36, .022), (-.15, .034), (.10, .040), (.30, .040), (.42, .037), (.55, .022), (.66, .002)])
belly_h = curve([(-.50, .004), (-.30, .030), (.0, .040), (.30, .036), (.55, .020), (.66, .002)])


def spine_r(z):
    return max(min(width(z) * .86, .052), 1e-4)


def top(z, x, lift=0.0):
    w = max(width(z), 1e-4)
    bump = max(1 - (x / spine_r(z)) ** 2, 0) ** .8
    flat = max(1 - abs(x) / w, 0) * .010
    return V(x, Y + EDGE + flat + spine_h(z) * bump + lift, z)


def under(z, x):
    w = max(width(z), 1e-4)
    bump = max(1 - (x / spine_r(z)) ** 2, 0) ** .8
    return V(x, Y - EDGE - max(1 - abs(x) / w, 0) * .008 - belly_h(z) * bump, z)


# the back's columns, from the chine inward: (half width of the blue) and (half width of the middle strip)
blue_out = line_curve([(-.33, .120), (-.29, .136), (-.12, .142), (.02, .118), (.14, .066), (.15, .001)])
middle = line_curve([(-.50, .030), (.02, .044), (.14, .048), (.20, .038), (.27, .007), (.66, .007)])


def inner(z):
    return min(middle(z), width(z) * .8)


def outer(z):
    b = blue_out(z) if -.335 <= z <= .145 else 0
    return min(max(b, inner(z)), width(z) * .92)


ZS = [-.50, -.41, -.33, -.22, -.11, .02, .14, .20, .27, .36, .46, .55, .66]
UP = lambda p: V(0, 1, 0)


NOSE = .27


def back_plates():
    """The back as shared panels: each stretch of one paint down a column, cut at the mech's panel length."""
    paints = [(lambda zm: "blue" if .02 <= zm <= .27 else "grey" if zm < .02 else "white", lambda z: 0.0, inner),
              (lambda zm: "blue" if -.33 <= zm <= .14 else "white", inner, outer),
              (lambda zm: "white", outer, width)]
    for paint, a, b in paints:
        for first, past, cell in runs([paint((z0 + z1) / 2) for z0, z1 in zip(ZS[:-1], ZS[1:]) if z1 <= NOSE]):
            z_cuts = cuts(lambda z: top(z, 0), ZS[first], ZS[past], ship.look.panel)
            for z0, z1 in zip(z_cuts[:-1], z_cuts[1:]):
                for s in (1, -1):
                    armour(ship, cell, lambda z, t, a=a, b=b, s=s: top(z, s * (a(z) + (b(z) - a(z)) * t)), (z0, z1),
                           (0.0, 1.0), V(0, 1, 0))


    # ahead of the blue the columns are slivers of one paint: one panel across the chine
    for z0, z1 in zip(*(lambda c: (c[:-1], c[1:]))(cuts(lambda z: top(z, 0), NOSE, ZS[-1], ship.look.panel))):
        armour(ship, "white", lambda z, t: top(z, width(z) * t), (z0, z1), (-1.0, 1.0), V(0, 1, 0))


if plated(ship):
    back_plates()
for z0, z1 in zip(ZS[:-1], ZS[1:]):
    zm = (z0 + z1) / 2
    side_blue = -.33 <= zm <= .14
    front_blue = .02 <= zm <= .27
    for s in (1, -1):
        cols = [(lambda z: 0.0, inner, "blue" if front_blue else "grey" if zm < .02 else "white", 4),
                (inner, outer, "blue" if side_blue else "white", 3),
                (outer, width, "white", 2)]
        for a, b, cell, nv in [] if plated(ship) else cols:
            patch(ship, cell, lambda z, t, a=a, b=b, s=s: top(z, s * (a(z) + (b(z) - a(z)) * t)), z0, z1, 0, 1,
                  nu=3, nv=nv, hint=UP, w=.003)
        patch(ship, "grey", lambda z, t, s=s: under(z, s * width(z) * t), z0, z1, 0, 1, nu=2, nv=5,
              hint=lambda p: V(0, -1, 0), shade=.85)
        # the chine's thin edge
        q = [top(z0, s * width(z0)), top(z1, s * width(z1)), under(z1, s * width(z1)), under(z0, s * width(z0))]
        oriented(ship, "steel", q, V(s, 0, 0))


def bead(fn, z0, z1, cell="yellow", r=.0046, n=18, lift=.002):
    for s in (1, -1):
        line(ship, [top(z, s * fn(z), lift) for z in np.linspace(z0, z1, n)], r, cell)


bead(inner, .02, .27)                  # round the front blue panel
bead(inner, -.33, .02, r=.0042)        # between the silver spine and the side panels
bead(outer, -.33, .145)                # outside the side panels
for s in (1, -1):
    for z in (.02, -.33):
        line(ship, [top(z, s * x, .002) for x in np.linspace(0 if z > 0 else inner(z), outer(z), 8)], .0046, "yellow")
    line(ship, [top(-.15, s * x, .002) for x in np.linspace(inner(-.15), outer(-.15), 8)], .0026, "iron")
    # nose flashes
    line(ship, [top(z, s * width(z), .001) for z in (.36, .42, .48)], .0048, "yellow")
# black intake slots on the spine, an orange hatch behind the canopy
for k in range(4):
    z = -.02 - k * .016
    line(ship, [top(z, -.016, .002), top(z, .016, .002)], .0032, "iron")
patch(ship, "orange", lambda z, x: top(z, x, .004), .285, .335, -.018, .018, nu=2, nv=3, hint=UP, w=.003)
for z, x in ((.36, .030), (.24, .056), (.17, .070), (-.40, .026)):
    for s in (1, -1):
        patch(ship, "steel", lambda u, v: top(u, v, .0022), z - .012, z + .012, s * x - .008, s * x + .008, nu=1, nv=1,
              hint=UP, w=.002)
# the pitot probe
rod(ship, V(0, Y, .652), V(0, Y, .72), .0035, "iron", 6, .0012)

# canopy: a long dark glass blister with steel frames
CZ, CL, CW, CH = .435, .070, .025, .027
base = lambda z: top(z, 0)[1] - .010
glass = lambda lon, lat: V(CW * math.cos(lat) * math.cos(lon),
                           base(CZ + CL * math.cos(lat) * math.sin(lon)) + CH * math.sin(lat),
                           CZ + CL * math.cos(lat) * math.sin(lon))
for k in range(2):
    patch(ship, "glass", glass, math.pi * k, math.pi * (k + 1), 0, math.pi / 2, nu=10, nv=5,
          hint=lambda p: p - V(0, base(p[2]), CZ), seam=1.0, rim=(False, False, False, False))
for t in (-.25, .42):
    lat = math.acos(abs(t))
    lon = math.pi / 2 if t >= 0 else -math.pi / 2
    z = CZ + CL * t
    f = math.sqrt(1 - t * t)
    line(ship, [V(CW * f * math.cos(a), base(z) + CH * f * math.sin(a) + .001, z) for a in np.linspace(0, math.pi, 9)],
         .0035, "steel")
for s in (1, -1):
    line(ship, [glass(t, .03) for t in np.linspace(-math.pi / 2, math.pi / 2, 15)] if s > 0 else
         [glass(t, .03) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 15)], .0042, "steel")

# the nacelles
for s in (1, -1):
    x = s * NX
    front = V(x, Y, .045)
    back = (0, 0, -1)
    revolve(ship, front, back, [(0, .056, "yellow"), (.028, NR, "white"), (.115, NR + .001, "white"), (.20, NR + .001, "white"),
                                (.29, NR, "white"), (.385, NR - .002, "yellow"), (.412, NR - .003, "iron"),
                                (.452, .050, "iron"), (.455, .044, None)], 28, 4)
    # intake face and spike
    revolve(ship, front + V(0, 0, -.004), (0, 0, 1), [(0, .056, "dark"), (0, .001, None)], 28, 1)
    revolve(ship, front + V(0, 0, .004), (0, 0, 1), [(-.009, .056, "yellow"), (0, .050, "yellow"), (-.006, .045, None)], 28, 1)
    revolve(ship, front + V(0, 0, -.006), (0, 0, 1), [(0, .037, "grey"), (.035, .032, "white"), (.125, .001, None)], 24, 1)
    # the exhaust: a lipped hole, dark inside, with its small centre cone
    at = front + V(0, 0, -.455)
    ship.exhaust("jet", at, .036, .30)
    revolve(ship, at, (0, 0, 1), [(0, .044, "dark"), (.040, .036, "dark"), (.040, .001, None)], 28, 1)
    revolve(ship, at + V(0, 0, .040), back, [(0, .020, "iron"), (.048, .001, None)], 14, 1)
    # bands and round hatches
    for z in (-.075, -.245):
        revolve(ship, V(x, Y, z), back, [(0, NR + .0018, "steel"), (.007, NR + .0018, None)], 28, 1)
    for z, ang in ((-.035, 1.05), (-.285, 1.05), (-.285, 2.09)):
        a = ang if s > 0 else math.pi - ang
        n = V(math.cos(a), math.sin(a), 0)
        c = V(x, Y, z) + n * (NR - .002)
        revolve(ship, c, n, [(0, .017, "orange"), (.0055, .017, "orange"), (.0055, .010, "white"), (.007, .010, "white"),
                             (.007, .005, "red"), (.0085, .001, None)], 16, 1)
    for k in range(10):
        a = TAU * k / 10
        for z in (.005, -.33):
            bolt(ship, V(x + NR * math.cos(a), Y + NR * math.sin(a), z), V(math.cos(a), math.sin(a), 0), .0045)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", V(x, Y, .175))

    # fin: canted inward, its whole outline well ahead of the nozzle (which opens at z = -0.41)
    root_y, tip_y = Y + NR - .004, Y + NR + .112
    pts = [V(x, root_y, -.085), V(x - s * .050, tip_y, -.215), V(x - s * .050, tip_y, -.305), V(x, root_y, -.300)]
    across = unit(V(s * (tip_y - root_y), .050, 0))
    plate(ship, "grey", [p + across * .006 for p in pts], across * .012, w=.005)
    line(ship, [pts[1], pts[2]], .0085, "orange")
    line(ship, [pts[0], pts[1]], .0066, "steel")
    line(ship, [pts[2], pts[3]], .0066, "yellow")
    line(ship, [pts[0], pts[3]], .0085, "iron")

# outer wings: rounded delta tips past the nacelles
wings = pair([(.255, .060, -.342, 0, .009), (.30, -.085, -.342, 0, .007), (.345, -.190, -.340, 0, .005),
              (.385, -.265, -.335, 0, .004)], origin=(0, Y, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.255, .30, .345, .385], chords=(0, .16, .72, 1), cells="white", caps=(False, True))
    wing.edge(ship, 0, .255, .385, .0062, "yellow")
    wing.edge(ship, 1, .255, .385, .0042, "steel")
    wing.rib(ship, .385, 0, 1, .0058, "yellow")
    wing.rib(ship, .325, .16, .95, .0022, "iron")
    wing.band(ship, .275, .320, .46, .74, "orange", out=.004)

write(ship, "sr71")
