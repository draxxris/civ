"""Roof slopes laid shingle by shingle, for every kit: the geometry only, each kit draws it in its own paints."""
from __future__ import annotations

import random

from mathutils import Vector


def laid(eave, ridge, tones, courses, width, thick=0.004, seed=1):
    """The shingles of a roof slope, one by one, as (tone, faces, out): eave and ridge are the slope's lower and upper edges,
    each a pair of points in the same direction along the roof, and out points off the slope. Each course overlaps the one
    above it with a lip that catches the light, its joints staggered, every shingle a little longer or shorter and in one of
    tones. They are far larger than life, so the courses read from the strategy camera, where a slate texture blurs to bare
    grey."""
    rng = random.Random(seed)
    e0, e1, r0, r1 = (Vector(q) for q in (*eave, *ridge))
    out = (e1 - e0).cross((r0 + r1 - e0 - e1) / 2).normalized()
    out = out if out.y > 0 else -out

    def at(u, t):
        """The point u along the eave (world units) and t of the way up, kept between the slope's two hips."""
        left, right = e0.lerp(r0, t), e1.lerp(r1, t)
        way = (e1 - e0).normalized()
        a, b = (left - e0).dot(way), (right - e0).dot(way)
        return left + way * (min(max(u, a), b) - a)

    span = (e1 - e0).length
    for c in range(courses):
        low, high = c / courses, min(1.0, (c + 1.25) / courses)
        u = -width * (0.5 if c % 2 else 0.0) + rng.uniform(-0.1, 0.1) * width
        while u < span:
            wide = width * rng.uniform(0.85, 1.15)
            foot = max(low - rng.uniform(0.0, 0.12) / courses, -0.02)
            q = [at(u, foot), at(u + wide, foot), at(u + wide, high), at(u, high)]
            u += wide
            if (q[1] - q[0]).length < width * 0.12:
                continue
            up = [q[0] + out * thick, q[1] + out * thick, q[2] + out * 0.0008, q[3] + out * 0.0008]
            top = up if (q[2] - q[3]).length > 0.001 else up[:3]
            yield rng.choice(tones), ([tuple(v) for v in top], [tuple(v) for v in (q[0], q[1], up[1], up[0])]), out
