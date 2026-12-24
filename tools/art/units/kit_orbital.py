"""The pieces the orbital craft share: framed canopy, great glowing engine, endplated wing and belly fairing.

Each is placed at x across the craft and Y, the height of its hull's centre line.
"""
import math

import numpy as np

from kit_air import *  # noqa: F403


def canopy(ship, body, x, Y):
    """Two glass bulges in a yellow frame."""
    cy, cz = Y + .044, .10
    ball(ship, (x, cy, cz), .045, .060, .140, "glass", n=20, m=8, top_only=True, panels=1, seam=1.0)

    def hoop(z, r=.006):
        f = math.sqrt(max(1 - ((z - cz) / .140) ** 2, 0))
        line(ship, [V(x + .0465 * f * math.cos(t), cy + .0615 * f * math.sin(t), z) for t in np.linspace(0, math.pi, 11)],
             r, "yellow")

    for z in (.155, .075):
        hoop(z)
    line(ship, [V(x, cy + .061 * math.sqrt(max(1 - ((z - cz) / .14) ** 2, 0)), z) for z in np.linspace(-.035, .235, 11)],
         .006, "yellow")
    for s in (1, -1):
        line(ship, [V(x + s * .047 * math.cos(t), cy + .010, cz + .142 * math.sin(t))
                    for t in np.linspace(-math.pi / 2, math.pi / 2, 15)], .008, "yellow")
    body.hatch(ship, -.06, math.pi / 2, .05, .5, "yellow", out=.009)


def engine(ship, x, Y):
    at = V(x, Y, -.355)
    revolve(ship, at, (0, 0, -1), [(0, .098, "steel"), (.022, .103, "iron"), (.034, .103, "cream"), (.052, .100, "yellow"),
                                   (.100, .098, "cream"), (.112, .101, "steel"), (.140, .094, "steel"), (.142, .083, "iron"),
                                   (.128, .079, None)], 32, 6)
    revolve(ship, at, (0, 0, -1), [(.128, .080, "glow"), (.140, .048, "glow"), (.146, .001, None)], 32, 1, seam=1.0)


def endplate_wing(ship, s, wing, x0, Y):
    """One wing (s = +1 left, -1 right) of the hull at x0, with its upright endplate and tip gun."""
    wing.skin(ship, spans=[.07, .15, .25, .345], chords=(0, .2, .76, 1),
              cells=lambda i, j, side: "blue" if j == 1 and side > 0 else "grey", caps=(False, False))
    wing.rib(ship, .19, .2, .76, .0022, "iron")
    wing.edge(ship, 0, .08, .345, .0045, "steel")
    bolts_at = [wing.point(x, .88, 1) for x in (.12, .18, .24, .30)]
    for p in bolts_at:
        bolt(ship, p, V(0, 1, 0), .005)
    x = x0 + s * .352
    outline = [(-.155, -.045), (-.285, .135), (-.385, .135), (-.375, -.045)]
    pts = [V(x + s * (y * .12), Y - .020 + y, z) for z, y in outline]
    plate(ship, "blue", [p + V(s * .007, 0, 0) for p in pts], V(s * .014, 0, 0), w=.01)
    line(ship, pts + pts[:1], .0095, "yellow")
    line(ship, [(pts[0] + pts[3]) / 2, (pts[1] + pts[2]) / 2], .0022, "iron")
    rod(ship, wing.point(.345, .15), wing.point(.345, .15) + V(0, 0, .075), .006, "steel", 8, .003)


def fairing(ship, x, Y):
    Body([(-.30, .006), (-.20, .026), (-.05, .022), (.02, .004)], centre=Y - .060, x=x, power=3).skin(
        ship, [-.30, -.20, -.10, .02], cells="orange", sectors=4, seg=4, nz=1, caps=(False, False))
