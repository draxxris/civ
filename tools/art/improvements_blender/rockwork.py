"""What the mines dug into a hill share: smooth outlines, the way their rock follows the ground, and broken stone at a face's foot.
Places are in the kit's authoring units: x right, y up, z to the front."""
from __future__ import annotations

import math

import numpy as np

from .kit_town import PLAIN, Part
from .rocks import stone


def smoothstep(lo, hi, v):
    t = np.clip((v - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def rounded(points, per=8):
    """A smooth closed line through points, as an array."""
    pts = np.asarray(points, dtype=float)
    a, b, c, d = (np.roll(pts, k, axis=0) for k in (1, 0, -1, -2))
    out = []
    for f in np.arange(per) / per:
        out.append(b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a))))
    return np.stack(out, axis=1).reshape(-1, 2)


PORTAL = -0.012  # a portal and the rock round it stand on the ground here, just inside the mouth, so the ground does not rise through its sill


def into_the_hill(x, z):
    """Whose ground carries a point of a body with a portal in its front: the rock about the mouth goes with the portal, whatever the slope, and
    the flanks go down with the ground beside them; behind the portal it hardly climbs, so a hill closes over it."""
    def ease(t):
        t = min(max(t, 0.0), 1.0)
        return t * t * (3 - 2 * t)
    own = ease((abs(x) - 0.1) / 0.12)
    return x * own, PORTAL + (z - PORTAL) * own * (1.0 if z > PORTAL else 0.3)


def scree(name, places, beds, seed, count, size=0.0075, kind=PLAIN):
    """Broken stone at a face's foot: count chips strewn round places, (x, z, how far), most of them small."""
    p = Part(name, seed)
    p.rigid = 0.1
    r = p.random
    for k in range(count):
        x, z, far = places[k % len(places)]
        a, out = r.uniform(0, math.tau), far * r.random() ** 0.7
        big = size * r.choice((0.5, 0.6, 0.75, 0.9, 1.3))
        stone(p, x + math.cos(a) * out * 1.6, big * 0.3, z + math.sin(a) * out * 0.7, big, beds, 0.7, corners=9, rough=0.12, kind=kind)
    return p
