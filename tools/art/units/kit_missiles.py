"""Missile pieces on top of kit_air: banded round sections along any axis, collars, rivet rings and framed fins."""
from __future__ import annotations

import math

import numpy as np

from kit_air import *  # noqa: F401,F403
from kit_air import TAU, V, bolt, face, lift_of, line, plate, plated, revolve, unit

Z = (0.0, 0.0, 1.0)


def axes(d):
    """The two cross axes revolve() uses about d."""
    d = unit(np.asarray(d, float))
    a = unit(np.cross(V(0, 1, 0) if abs(d[1]) < .95 else V(0, 0, 1), d))
    return a, np.cross(d, a)


def radial(angle, d=Z):
    a, b = axes(d)
    return a * math.cos(angle) + b * math.sin(angle)


def section(ship, z0, z1, r0, r1=None, cell="white", panels=4, sides=24, axis=Z):
    """One ring of skin panels between two places on the axis through the origin."""
    revolve(ship, (0, 0, 0), axis, [(z0, r0, cell), (z1, r0 if r1 is None else r1, None)], sides, panels)


def curved(ship, profile, cell, panels=4, sides=24, axis=Z):
    """A smooth nose or flare through (place, radius) points."""
    revolve(ship, (0, 0, 0), axis, [(t, r, cell) for t, r in profile], sides, panels)


def collar(ship, z, width, r, lift=.006, cell="yellow", sides=24, axis=Z, bolts=0, panels=1):
    """A raised band, chamfered at both edges."""
    h, c = width / 2, min(width * .2, lift)
    r = r + lift_of(ship)  # a band stands on the plates
    revolve(ship, (0, 0, 0), axis, [(z - h, r - .002, cell), (z - h + c, r + lift, cell), (z + h - c, r + lift, cell),
                                     (z + h, r - .002, None)], sides, panels, seam=.75, w=.0025)
    for k in range(bolts):
        d = radial(TAU * (k + .5) / bolts, axis)
        bolt(ship, unit(np.asarray(axis, float)) * z + d * (r + lift), d, .0055)


def rivets(ship, z, r, n=16, size=.0042, axis=Z, phase=0.0):
    for k in range(n):
        d = radial(TAU * (k + .5) / n + phase, axis)
        bolt(ship, unit(np.asarray(axis, float)) * z + d * r, d, size)


def seam_along(ship, z0, z1, r, angle, axis=Z, size=.0017, cell="iron"):
    if plated(ship):  # the plates have their own seams
        return
    d = radial(angle, axis) * (r + .0006)
    a = unit(np.asarray(axis, float))
    line(ship, [a * z0 + d, a * z1 + d], size, cell, 3)


def framed_fin(ship, angle, outline, thick=.012, frame="grey", cell="blue", border=.016, split=2, axis=Z,
               trim=None, trim_edges=(1,), bolts=True):
    """A fin standing out at angle. outline is (radius, place along the axis) for root front, tip front, tip back and
    root back. Both faces carry the owner colour inside a frame, cut into split panels along the span."""
    d, a = radial(angle, axis), unit(np.asarray(axis, float))
    n = unit(np.cross(a, d))
    pts = [d * r + a * z for r, z in outline]
    plate(ship, frame, [p + n * thick / 2 for p in pts], n * thick, w=.004)
    mid = sum(pts) / 4

    def inset(p, k):
        # pull each corner in by the border, both along the span and along the chord
        q = pts[[3, 2, 1, 0][k]]  # the other end of the chord
        s = pts[[1, 0, 3, 2][k]]  # the other end of the span
        return p + unit(q - p) * border + unit(s - p) * border

    c = [inset(p, k) for k, p in enumerate(pts)]
    for side in (1, -1):
        off = n * side * (thick / 2 + .0018)
        for i in range(split):
            f0, f1 = i / split, (i + 1) / split
            gap = .0022
            g0 = gap if i else 0.0
            g1 = gap if i < split - 1 else 0.0
            lead = unit(c[1] - c[0])
            back = unit(c[2] - c[3])
            q = [c[0] + (c[1] - c[0]) * f0 + lead * g0, c[0] + (c[1] - c[0]) * f1 - lead * g1,
                 c[3] + (c[2] - c[3]) * f1 - back * g1, c[3] + (c[2] - c[3]) * f0 + back * g0]
            face(ship, cell, [p + off for p in q], n * side, w=.0045)
        if bolts:
            for p in c:
                bolt(ship, p + unit(mid - p) * .012 + off, n * side, .0045, "steel")
    if trim:
        for i in trim_edges:
            line(ship, [pts[i], pts[(i + 1) % 4]], thick * .7, trim, 4)


def nozzle_bell(ship, z, r0, r1, length, cell="iron", sides=24, axis=Z):
    """An open exhaust running backward from z: a flared wall with a lip and a dark throat."""
    back = tuple(-v for v in axis)
    revolve(ship, (0, 0, 0), back, [(-z, r0, cell), (-z + length * .3, r0, "dark"), (-z + length * .36, r0 * .94, cell),
                                     (-z + length * .42, r0 * 1.02, cell), (-z + length, r1, "steel"),
                                     (-z + length, r1 * .82, "dark"), (-z + length * .35, r0 * .7, "dark"),
                                     (-z + length * .35, .001, None)], sides, 1)
