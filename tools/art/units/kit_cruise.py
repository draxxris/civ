"""The cruise missile airframe shared by the guided missile and the precision attack missile: a long round body,
straight blue wings, a boxed intake slung below, a cross of tail vanes and a dark nozzle. +z is the nose."""
from __future__ import annotations

import math

from kit_missiles import *  # noqa: F401,F403
from kit_flight import block
from kit_missiles import TAU, V, bolt, collar, curved, line, nozzle_bell, plate, radial, rivets, seam_along, section

R = .080


def wing(ship, stations, origin, span, panel_spans, blue_from=1):
    """A wing whose upper face is blue between grey edge strips, cut into panels."""
    w = Wing(stations, origin, span, (0, 1, 0))
    last = len(panel_spans) - 2
    w.skin(ship, spans=panel_spans, chords=(0, .17, .50, .80, 1),
           cells=lambda i, j, side: "blue" if j in (1, 2) and i < last else "grey", under="white", nu=1, nv=2,
           caps=(False, True))
    return w


def airframe(ship):
    ship.part("airframe")
    # the body: z runs from the nozzle (-.80) to the nose (+.80)
    for z0, z1 in ((.47, .63), (.35, .47), (.20, .35), (-.04, .20), (-.20, -.04), (-.40, -.20), (-.55, -.40)):
        section(ship, z0, z1, R)
    section(ship, -.67, -.55, R * .66, R)
    collar(ship, .615, .032, R, .007, bolts=8)
    collar(ship, .345, .030, R, .007, bolts=8)
    collar(ship, -.215, .032, R, .007)
    for z, n in ((.575, 18), (.455, 16), (.215, 16), (-.025, 16), (-.385, 16), (-.545, 16)):
        rivets(ship, z, R - .001, n)
    for a in (math.pi / 2 + .5, math.pi / 2 - .5):
        seam_along(ship, -.19, .19, R, a)
        seam_along(ship, -.53, -.23, R, a)
        seam_along(ship, .36, .59, R, a)
    skin = Body(R)
    skin.hatch(ship, -.145, math.pi / 2 + .05, .055, .34, "white")
    skin.hatch(ship, .09, math.pi / 2 - .62, .11, .42, "white")
    skin.hatch(ship, .43, math.pi / 2 + .75, .06, .34, "grey")
    for z, a in ((.555, 1.55), (.47, 2.5), (.325 - .05, 1.15), (.56, .5), (-.02, 2.35)):
        d = radial(a)
        knob_at = d * R + V(0, 0, z)
        revolve(ship, knob_at, d, [(-.004, .015, "yellow"), (.007, .014, "yellow"), (.007, .006, "iron"),
                                    (.009, .001, None)], 10, 1)
    d = radial(1.95)
    revolve(ship, d * R + V(0, 0, .52), d, [(-.004, .009, "iron"), (.008, .007, "iron"), (.011, .001, None)], 8, 1)

    # tail collar and nozzle
    collar(ship, -.675, .034, R * .68, .008, bolts=8)
    nozzle_bell(ship, -.69, R * .62, R * .70, .11, "iron")
    ship.exhaust("rocket", V(0, 0, -.80), .048, .32)
    for a in (.6, math.pi / 2, 2.5):
        d = radial(a)
        plate(ship, "steel", [d * R * .69 + V(0, 0, z) + radial(a + math.pi / 2) * s * .012
                              for z, s in ((-.735, 1), (-.735, -1), (-.765, -1), (-.765, 1))], d * .007, w=.002)

    # the wings, low on the body
    spans = [.05, .20, .34, .49, .525]
    for s in (1, -1):
        stations = [(.05, .125, -.095, 0, .011), (.525, .045, -.080, 0, .005)]
        w = wing(ship, stations, (0, -.022, 0), (s, 0, 0), spans)
        line(ship, [w.point(t, .0) for t in (.07, .525)], .0055, "grey")
        line(ship, [w.point(t, 1.0) for t in (.07, .525)], .0035, "grey")
        # the aileron's break
        w.rib(ship, .33, .80, 1.0, .0026, "dark")
        line(ship, [w.point(t, .80, 1, .0012) for t in (.33, .49)], .0022, "iron", 3)
        for t in (.12, .22, .32, .42):
            bolt(ship, w.point(t, .09, 1, .001), V(0, 1, 0), .0042)
    # the wing roots' fairing
    for s in (1, -1):
        block(ship, "white", (s * R * .92, -.022, .01), (.03, .036, .235), c=.012)

    # the intake box below, open at both ends
    w_, h_, yc = .200, .122, -R - .072
    z0, z1 = -.215, .13
    top, bot, x = yc + h_ / 2, yc - h_ / 2, w_ / 2
    cut = .022
    ring = [(x - cut, bot), (x, bot + cut), (x, top), (-x, top), (-x, bot + cut), (-x + cut, bot)]
    for i in range(len(ring)):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % len(ring)]
        mid = V((ax + bx) / 2, (ay + by) / 2 - yc, 0)
        for za, zb in ((z0, -.04), (-.04, z1)):
            face(ship, "white", [V(ax, ay, za), V(bx, by, za), V(bx, by, zb), V(ax, ay, zb)], mid, w=.004)
    for z, f in ((z0, -1), (z1, 1)):
        inner = [(px * .74, yc + (py - yc) * .68) for px, py in ring]
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            face(ship, "yellow", [V(*ring[i], z), V(*ring[j], z), V(*inner[j], z), V(*inner[i], z)], V(0, 0, f), w=.002)
            mx, my = (inner[i][0] + inner[j][0]) / 2, (inner[i][1] + inner[j][1]) / 2 - yc
            face(ship, "iron", [V(*inner[i], z), V(*inner[j], z), V(*inner[j], z - f * .06), V(*inner[i], z - f * .06)],
                 V(-mx, -my, 0), w=.003)
        face(ship, "dark", [V(*p, z - f * .06) for p in inner], V(0, 0, f), w=.002)
        line(ship, [V(*p, z - f * .002) for p in ring + ring[:1]], .0055, "yellow")
    block(ship, "white", (0, -R - .006, -.04), (.075, .045, .28), c=.012)  # the neck it hangs from
    for s in (1, -1):
        line(ship, [V(s * x, bot + cut, z0), V(s * x, bot + cut, z1)], .004, "yellow")
        for z in (-.17, -.10, .02, .08):
            bolt(ship, V(s * x, yc + .02, z), V(s, 0, 0), .0042)

    # the tail vanes: level, upright and below
    for k, a in enumerate((0, math.pi / 2, math.pi, -math.pi / 2)):
        d = radial(a)
        n = unit(np.cross(V(0, 0, 1), d))
        span = .215 if a in (0, math.pi) else .185
        pts = [d * R * .65 + V(0, 0, -.505), d * span + V(0, 0, -.575), d * span + V(0, 0, -.665),
               d * R * .55 + V(0, 0, -.655)]
        plate(ship, "white", [p + n * .006 for p in pts], n * .012, w=.004)
        out = d * .0025
        tip = [pts[1] + unit(pts[0] - pts[1]) * .03, pts[1] + out, pts[2] + out, pts[2] + unit(pts[3] - pts[2]) * .03]
        plate(ship, "yellow", [p + n * .0078 for p in tip], n * .0156, w=.001)
        for side in (1, -1):
            line(ship, [pts[3] + unit(pts[0] - pts[3]) * .05 + n * side * .0065,
                        pts[2] + unit(pts[1] - pts[2]) * .022 + n * side * .0065], .002, "iron", 3)
            bolt(ship, (pts[0] + pts[2]) / 2 + n * side * .006, n * side, .0042)
