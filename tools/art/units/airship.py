"""Airship: a riveted envelope with blue upper panels, a wooden gondola slung below and an engine pod on each side."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_air import *  # noqa: E402,F403

ship = Ship()
ship.part("airframe")
Y = .50
body = Body([(-.74, .030), (-.66, .062), (-.54, .112), (-.40, .160), (-.20, .196), (.05, .208), (.28, .202), (.46, .178),
             (.58, .138), (.66, .086), (.70, .030)], centre=Y)
body.skin(ship, [-.74, -.63, -.52, -.40, -.26, -.10, .08, .25, .40, .50, .59, .66, .70], cells="white", sectors=8,
          seg=3, nz=2, caps=(True, True))
ball(ship, (0, Y, .695), .030, .030, .022, "steel", 16, 6, panels=1)
revolve(ship, (0, Y, -.735), (0, 0, -1), [(0, .036, "yellow"), (.035, .030, "steel"), (.075, .001, None)], 20, 1)

# the blue back, in separate panels with rounded ends
ZA, ZB = -.34, .47


def half(z):
    u = max(min((z - ZA) / .16, (ZB - z) / .16, 1.0), 0.0)
    return .80 * math.sqrt(1 - (1 - u) ** 2) + .24


for z0, z1 in ((ZA, -.08), (-.08, .20), (.20, ZB)):
    for t0, t1 in ((-1, 0), (0, 1)):
        patch(ship, "blue", lambda z, t: body.point(z, math.pi / 2 + t * half(z), .0075), z0, z1, t0, t1, nu=4, nv=3,
              hint=lambda p: V(p[0], p[1] - Y, 0), w=.0065, seam=.22, domain=(ZA, ZB, -1, 1))
# the steel edge: points crowd toward the ends, where the outline turns fastest
zs = (ZA + ZB) / 2 - (ZB - ZA) / 2 * np.cos(np.linspace(0, math.pi, 22))
edge = [body.point(z, math.pi / 2 - half(z), .0075) for z in zs]
edge += [body.point(ZB, math.pi / 2 + t * half(ZB), .0075) for t in np.linspace(-1, 1, 5)]
edge += [body.point(z, math.pi / 2 + half(z), .0075) for z in zs[::-1]]
edge += [body.point(ZA, math.pi / 2 - t * half(ZA), .0075) for t in np.linspace(-1, 1, 5)]
line(ship, edge, .0052, "steel", 3)
for z, r in ((-.415, .0125), (.49, .0095), (.585, .0095)):
    body.seam_ring(ship, z, r, "yellow", n=32, out=.001)
for s in (1, -1):
    a = lambda v: v if s > 0 else math.pi - v
    for z, ang in ((-.42, .65), (.50, .45), (.60, .05)):
        ball(ship, body.point(z, a(ang), .006), .018, .018, .018, "red", 10, 6, panels=1)
    body.stripe(ship, -.05, .25, a(-.35), .07, "grey", n=8)
    for z in np.linspace(-.34, .42, 9):
        bolt(ship, body.point(z, a(-.05), .001), V(s, 0, 0), .007)

# tail fins: a cross, each blue behind a white leading strip
for up in ((0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0)):
    u = V(*up)
    side = V(u[1], -u[0], 0)
    at = lambda h, z: V(0, Y, z) + u * h
    lead = lambda h: float(np.interp(h, [.06, .30], [-.47, -.64]))
    trail = lambda h: float(np.interp(h, [.06, .30], [-.72, -.77]))
    hs = [.050, .175, .30]
    for i in range(2):
        h0, h1 = hs[i], hs[i + 1]
        for f0, f1, cell in ((0, .42, "white"), (.42, 1, "blue")):
            z = lambda h, f: lead(h) + (trail(h) - lead(h)) * f
            plate(ship, cell, [at(h0, z(h0, f0)) + side * .008, at(h1, z(h1, f0)) + side * .008,
                               at(h1, z(h1, f1)) + side * .008, at(h0, z(h0, f1)) + side * .008], side * .016, w=.006)
    line(ship, [at(.10, lead(.10) + .006), at(.30, lead(.30) + .004)], .0085, "yellow")
    line(ship, [at(.30, lead(.30)), at(.30, trail(.30))], .0095, "steel")
    ball(ship, at(.285, trail(.285) + .03) + side * .008, .009, .009, .012, "red", 8, 4, panels=1)

# gondola: a wooden hull, chamfered at both ends
PLAN = [(.050, -.335), (.095, -.265), (.100, .200), (.082, .310), (.030, .375)]
outline = PLAN + [(-x, z) for x, z in PLAN[::-1]]


def ring(y, k=1.0):
    return [V(x * k, y, z) for x, z in outline]


levels = [(.000, .78, None), (.022, .92, "orange"), (.040, 1.02, "yellow"), (.130, 1.0, "wood"), (.146, 1.05, "yellow")]
for (y0, k0, _), (y1, k1, cell) in zip(levels[:-1], levels[1:]):
    a, b = ring(y0, k0), ring(y1, k1)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        q = [a[i], a[j], b[j], b[i]]
        mid = sum(q) / 4
        face(ship, cell, q, V(mid[0], 0, mid[2] * .3), w=.004)
face(ship, "wood", ring(.000, .78), V(0, -1, 0))
face(ship, "wood", ring(.138, .96), V(0, 1, 0))
for x in np.linspace(-.06, .06, 5):
    line(ship, [V(x, .139, -.27), V(x, .139, .26)], .0018, "iron", 3)
line(ship, ring(.146, 1.05) + ring(.146, 1.05)[:1], .0065, "yellow")


def window(p, q, t0, t1, out):
    a, b = V(p[0], .065, p[1]), V(q[0], .065, q[1])
    pts = [a + (b - a) * t0, a + (b - a) * t1, a + (b - a) * t1 + V(0, .046, 0), a + (b - a) * t0 + V(0, .046, 0)]
    pts = [v + out * .006 for v in pts]
    face(ship, "glass", pts, out, w=.003, seam=.7)
    line(ship, pts + pts[:1], .0048, "cream")


for s in (1, -1):
    out = V(s, 0, 0)
    for k in range(6):
        window((s * .0975, -.25 + k * .075), (s * .0995, -.25 + (k + 1) * .075), .18, .80, out)
    window((s * .098, .205), (s * .084, .30), .1, .9, unit(V(s, 0, .18)))
    window((s * .094, -.265), (s * .052, -.333), .15, .85, unit(V(s, 0, -.6)))
window((.040, -.338), (-.040, -.338), .08, .46, V(0, 0, -1))
window((.040, -.338), (-.040, -.338), .54, .92, V(0, 0, -1))
window((.028, .378), (-.028, .378), .1, .9, V(0, 0, 1))
# cabin roof forward, cargo on the open deck aft
for cell, x, z, sx, sy, sz in (("wood", 0, .17, .13, .06, .18), ("grey", .035, -.01, .05, .045, .10),
                               ("wood", -.04, -.16, .055, .055, .055), ("yellow", .03, -.19, .045, .035, .045),
                               ("wood", .02, -.11, .04, .04, .04)):
    top = [V(x - sx / 2, .138 + sy, z - sz / 2), V(x + sx / 2, .138 + sy, z - sz / 2), V(x + sx / 2, .138 + sy, z + sz / 2),
           V(x - sx / 2, .138 + sy, z + sz / 2)]
    plate(ship, cell, top, V(0, sy, 0), w=.004)
# struts and the pipework up to the envelope
for s in (1, -1):
    for z0, z1 in ((-.23, -.16), (.24, .33)):
        a, b = V(s * .085, .145, z0), body.point(z1, -math.pi / 2 + s * .65, -.004)
        rod(ship, a, b, .009, "steel", 8)
        ball(ship, a, .016, .016, .016, "iron", 8, 4, panels=1)
        ball(ship, b, .019, .019, .019, "steel", 8, 4, panels=1)
    rod(ship, (s * .06, .14, .05), body.point(.05, -math.pi / 2 + s * .30, -.004), .007, "iron", 8)
    rod(ship, body.point(-.06, -math.pi / 2 + s * 1.05, .008), body.point(.20, -math.pi / 2 + s * 1.05, .008), .012, "steel", 8)

# engine pods on their outriggers
for k, s in enumerate((-1, 1)):
    ship.part("airframe")
    x, y, z = s * .355, .36, .09
    for z0, z1, angle in ((.00, .04, .95), (.14, .12, .95), (.07, .09, None)):
        a = V(s * .09, .15, z0) if angle is None else body.point(z0, -math.pi / 2 + s * angle, -.004)
        rod(ship, a, (x - s * .045, y, z1), .010, "steel", 8)
        ball(ship, a, .017, .017, .017, "iron", 8, 4, panels=1)
    revolve(ship, (x, y, z - .15), (0, 0, 1),
            [(0, .022, "iron"), (.022, .046, "yellow"), (.050, .068, "yellow"), (.072, .070, "white"), (.235, .068, "yellow"),
             (.262, .060, "yellow"), (.272, .034, "iron"), (.29, .026, None)], 22, 2)
    revolve(ship, (x, y, z - .15), (0, 0, -1), [(0, .022, "steel"), (.02, .012, "red"), (.028, .001, None)], 10, 1)
    plate(ship, "iron", [V(x + s * .067, y + .03, z - .03), V(x + s * .070, y - .015, z - .03), V(x + s * .070, y - .015, z + .02),
                         V(x + s * .067, y + .03, z + .02)], V(s * .006, 0, 0), w=.003)
    propeller(ship, f"propeller_{k + 1}", (x, y, z + .148), .165, 3, "iron", "yellow", "steel", spin_r=.028, spin_len=.045,
              width=.045, phase=.25 + k * .4)
write(ship, "airship")
