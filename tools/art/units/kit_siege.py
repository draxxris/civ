"""Timber siege pieces on top of kit_mechs: grained beams, spoked wheels, rope lashings and studded iron bands.

Importing this repaints the atlas for wood, rope, hide and old metal (in this process only). +Z is the front.
"""
from __future__ import annotations

import math

import numpy as np

from kit_mechs import (Ship, V, X, Y, Z, barrel, basis, disc, face, flat, lathe, plate, rod, stud, torus, unit, v3,  # noqa
                       write, shipkit)

TAU = math.tau

for _name, _colour, _pattern in (("brown", (192, 118, 52), "grain"),      # warm timber
                                 ("amber", (226, 154, 66), "grain"),      # fresh, lighter timber
                                 ("tan", (206, 174, 118), "grain"),       # rope
                                 ("cream", (252, 236, 200), "cloth"),     # hide and feathers
                                 ("yellow", (244, 186, 44), "metal"),     # brass
                                 ("orange", (188, 70, 40), "grain"),      # red lacquer
                                 ("gun", (112, 114, 120), "metal"),       # iron
                                 ("iron", (76, 78, 86), "metal"),
                                 ("steel", (160, 162, 166), "metal"),
                                 ("dark", (52, 34, 22), "metal")):
    shipkit.CELLS[_name] = (*shipkit.CELLS[_name][:2], _colour, _pattern)

WOOD = dict(width=.009, lift=.0025, seam=.0026, edge=.22)


def timber(ship, cell, a, b, w, h=None, up=(0, 1, 0), ends="amber", taper=1.0):
    """A squared beam from a to b, w across and h up, its grain running along it."""
    a, b = v3(a), v3(b)
    h = w if h is None else h
    d = unit(b - a)
    n = v3(up) - d * np.dot(d, v3(up))
    if np.linalg.norm(n) < 1e-4:
        n = Z - d * d[2]
    n = unit(n)
    s = np.cross(n, d)

    def ring(at, k):
        return [at + (s * sx * w + n * sy * h) * k / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    lo, hi = ring(a, 1.0), ring(b, taper)
    for i in range(4):
        j = (i + 1) % 4
        q = [lo[i], lo[j], hi[j], hi[i]]  # crosswise first, so the grain follows the length
        face(ship, cell, q, sum(q) / 4 - (a + b) / 2, **WOOD)
    plate(ship, ends or cell, lo, -d, width=.006, lift=.0015, edge=.4)
    plate(ship, ends or cell, hi, d, width=.006, lift=.0015, edge=.4)


def pole(ship, cell, a, b, r, r2=None, sides=10, caps=True):
    """A round timber."""
    a, b = v3(a), v3(b)
    d = b - a
    n = float(np.linalg.norm(d))
    r2 = r if r2 is None else r2
    lathe(ship, cell, a, d, [(0, r * .82), (.006, r), (n - .006, r2), (n, r2 * .82)], sides,
          shades=[.45, 1, 1, .45], caps=(caps, caps))


def band(ship, at, axis, r, half=.014, cell="gun", sides=12, studs=4, turn=0.0):
    """An iron collar with studs."""
    c, d = v3(at), unit(v3(axis))
    lathe(ship, cell, c, d, [(-half, r * .93), (-half * .7, r), (half * .7, r), (half, r * .93)], sides,
          shades=[.4, 1, 1, .4], caps=(False, False))
    u, w = basis(d)
    for k in range(studs):
        t = TAU * k / studs + turn
        out = u * math.cos(t) + w * math.sin(t)
        stud(ship, c + out * r * .985, out, min(half * .6, .0085), "steel")


def lashing(ship, at, axis, r, turns=4, thick=.0075, sides=12, around=4):
    """Rope wound round a beam, turn beside turn."""
    c, d = v3(at), unit(v3(axis))
    for k in range(turns):
        torus(ship, "tan", c + d * ((k - (turns - 1) / 2) * thick * 1.7), d, r, thick, sides, around,
              shade=lambda t: .86 + .14 * math.sin(t * 3))


def rope_line(ship, a, b, r=.005, cell="tan", sides=5):
    a, b = v3(a), v3(b)
    d = b - a
    lathe(ship, cell, a, d, [(0, r), (float(np.linalg.norm(d)), r)], sides, caps=(False, False))


def wheel(ship, centre, r, width, side, spokes=8, sides=24, shoes=6, shoe="gun", light=False):
    """A spoked wooden wheel about the x axis: felloes, iron clamps, hub and a cap on the outer face (side +1 = +X)."""
    c = v3(centre)
    w = width / 2
    lathe(ship, "brown", c, X, [(-w, r * .76), (-w, r * .93), (-w * .7, r * .965), (w * .7, r * .965), (w, r * .93),
                                (w, r * .76), (-w, r * .76)], sides, shades=[.55, .95, 1, 1, .95, .55, .55],
          caps=(False, False))
    # the tread
    lathe(ship, "amber", c, X, [(-w * .66, r * .962), (-w * .6, r * .985), (w * .6, r * .985), (w * .66, r * .962)],
          sides, shades=[.4, 1, 1, .4], caps=(False, False))
    for k in range(shoes):
        t = TAU * (k + .5) / shoes
        out, along = V(0, math.cos(t), math.sin(t)), V(0, -math.sin(t), math.cos(t))
        for s in ((side,) if light else (1, -1)):
            q = [c + X * s * (w + .004) + out * r * m + along * r * n
                 for m, n in ((.77, -.07), (.98, -.08), (.98, .08), (.77, .07))]
            plate(ship, shoe, q, X * s, width=.006, lift=.002, edge=.3)
            stud(ship, c + X * s * (w + .006) + out * r * .875, X * s, .0075, "steel")
        q = [c + out * r * .995 + X * a * (w + .004) + along * r * b for a, b in ((-1, -.07), (1, -.07), (1, .07),
                                                                                  (-1, .07))]
        plate(ship, shoe, q, out, width=.005, lift=.001, edge=.3)
    for k in range(spokes):
        t = TAU * k / spokes
        out = V(0, math.cos(t), math.sin(t))
        pole(ship, "amber", c + out * r * .18, c + out * r * .79, r * .068, r * .055, sides=5 if light else 7, caps=False)
    lathe(ship, "brown", c, X * side, [(-w * 1.15, r * .17), (-w, r * .22), (w * 1.1, r * .22), (w * 1.25, r * .17)],
          10 if light else 16, shades=[.45, 1, 1, .5])
    lathe(ship, "gun", c, X * side, [(w * 1.2, r * .15), (w * 1.45, r * .14), (w * 1.5, r * .09)], 12,
          shades=[.4, 1, .8])
    lathe(ship, "iron", c, X * side, [(w * 1.45, r * .07), (w * 2.0, r * .06), (w * 2.05, r * .03)], 8,
          shades=[.45, 1, .8])
    if not light:
        band(ship, c + X * side * w * 1.02, X, r * .235, .007, sides=16, studs=0)
