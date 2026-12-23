"""Foam on the sea round what stands in it or floats on it (water.py, sea_town.py)."""
from __future__ import annotations

import math

from .kit_works import PAINT, srgb, tone

FOAM = srgb(0xC9E0E6)
FOAM_SOFT = tone(0xBFD6DF)
FOAM_Y = 0.006  # foam lies this far above the sea, clear of its surface


def foam(p, outline, gap=0.012, width=0.03, arcs=((0.02, 0.3), (0.38, 0.6), (0.7, 0.94)), kind=PAINT, rgb=FOAM):
    """Broken crescents of foam lying on the sea round a closed outline of (x, z) points: each of arcs, a from-to share of
    the way round, is a strip gap away from the outline, widest in its middle and running out at both ends."""
    n = len(outline)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    turn = 1 if area > 0 else -1

    def at(t, d):
        i = t % 1.0 * n
        k, f = int(i) % n, i % 1.0
        (ax, az), (bx, bz) = outline[k], outline[(k + 1) % n]
        (px, pz), (qx, qz) = outline[k - 1], outline[(k + 2) % n]
        ex, ez = (bx - px) * (1 - f) + (qx - ax) * f, (bz - pz) * (1 - f) + (qz - az) * f
        e = math.hypot(ex, ez) or 1.0
        return ax + (bx - ax) * f + ez / e * turn * d, FOAM_Y, az + (bz - az) * f - ex / e * turn * d

    for t0, t1 in arcs:
        steps = max(4, round((t1 - t0) * n))
        ts = [t0 + (t1 - t0) * k / steps for k in range(steps + 1)]
        spread = [width * math.sin(math.pi * k / steps) ** 0.7 for k in range(steps + 1)]
        for k in range(steps):
            quad = [at(ts[k], gap), at(ts[k + 1], gap), at(ts[k + 1], gap + spread[k + 1]), at(ts[k], gap + spread[k])]
            if k == 0:
                quad.pop()
            elif k == steps - 1:
                quad.pop(2)
            p.d.facet(quad, (0, 1, 0), kind, rgb)


def circle(x, z, r, n=16):
    return [(x + math.cos(i * math.tau / n) * r, z + math.sin(i * math.tau / n) * r) for i in range(n)]
