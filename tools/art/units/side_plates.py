"""Raised side plates with soft, bevelled edges that follow a hull, for any surface given as point(z, t, side, out)."""
import numpy as np

from shipkit import V


def plate(ship, cell, point, z0, z1, t0, t1, knots=(), lift=.005, bevel=.007, slant=0.0, edge=.84, sides=(1, -1)):
    """A plate on both sides of a hull from z0 to z1 and profile height t0 to t1. Its rim lies on the hull and rounds up to
    a face `lift` proud of it, a little shaded toward the rim, so no edge draws a hard line. slant moves the top edge
    along z. knots are the hull profile's t breakpoints, so the plate bends where the hull does."""
    plating = ship.plating
    if plating and plating.takes(cell):
        def at(u, f, side):
            return point(z0 + slant * f + (z1 - z0) * u, t0 + (t1 - t0) * f, side, lift)

        count = max(round((z1 - z0) / (plating.look.panel * 1.15)), 1)
        for side in sides:
            for i in range(count):
                plating.patch(cell, lambda u, f: at(u, f, side), (i / count, (i + 1) / count), (0, 1), V(side, 0, 0),
                              sink=max(lift - .0006, 0), lift=max(lift - .0006, 0))
        return
    inset = min((t1 - t0) * .18, .06)
    ts = sorted({t0, t0 + inset, t1 - inset, t1, (t0 + t1) / 2, *[k for k in knots if t0 < k < t1]})
    fs = [0.0, bevel / (z1 - z0), *np.linspace(.2, .8, 7), 1 - bevel / (z1 - z0), 1.0]
    for side in sides:
        pts, uvs, shade = [], [], []
        for r, t in enumerate(ts):
            lean = slant * (t - t0) / (t1 - t0)
            rim_t = r in (0, len(ts) - 1)
            row, sh = [], []
            for c, f in enumerate(fs):
                rim = rim_t or c in (0, len(fs) - 1)
                row.append(point(z0 + lean + (z1 - z0) * f, t, side, .0006 if rim else lift))
                sh.append(edge if rim else 1.0)
            pts.append(row)
            shade.append(sh)
            uvs.append([(.05 + .2 * f, .05 + .1 * r / len(ts)) for f in fs])
        ship.grid(cell, pts, uvs, shade, flip=side > 0)
