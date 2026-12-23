"""Stones and heaps for the town kit: single stones and rough blocks;
Parts whose name begins with "bank" bend over the ground vertex by vertex."""
from __future__ import annotations

import math

from .kit_town import PLAIN, Part

DEEP = -0.13  # what is dug into a hill reaches this far below its foot, so no slope shows a gap under it


def stone(p: Part, x, y, z, size, tones, squash=0.8, corners=16, rough=0.13, spread=0.07, worn=0.08, kind=PLAIN):
    """An irregular, chunky stone of 20 to 30 facets, turned any way, longer one way than the other."""
    r = p.random
    turn, long = r.uniform(0, math.tau), r.uniform(1.0, 1.25)
    c, s = math.cos(turn), math.sin(turn)
    points = []
    for i in range(corners):
        # Spread evenly over a ball, then pushed in or out and aside.
        v = 1 - 2 * (i + 0.5) / corners
        a = i * 2.39996 + r.uniform(-0.25, 0.25)
        k = size * r.uniform(1 - rough, 1 + rough)
        u, w = math.cos(a) * math.sqrt(1 - v * v) * k * long, math.sin(a) * math.sqrt(1 - v * v) * k
        points.append((x + u * c - w * s, y + v * k * squash, z + u * s + w * c))
    return p.weather(p.hull(points, kind, tones[0]), kind, r.choice(tones), spread, worn)


def block(p: Part, x, z, y0, y1, w, d, tones, yaw=0.0, rough=0.08, chip=0.12, spread=0.04, lean=0.0, worn=0.0, kind=PLAIN, whole=0.0):
    """A rough squared block, all its edges and corners worn off by about chip of its size, each corner a little out of true.
    whole is the share of its corners left plain. lean pushes its top back; worn makes what faces up lighter, or, below 0, darker."""
    r = p.random
    h = y1 - y0
    cut = min(w, d, h) * chip
    points = []
    with p.place(x, z, yaw):
        for sx in (-1, 1):
            for sz in (-1, 1):
                for top in (0, 1):
                    j = lambda s: s * r.uniform(-rough, rough) / 2
                    cx, cz = sx * w / 2 + j(w), sz * d / 2 + j(d) - lean * top
                    cy, sy = (y1 + j(min(h, 0.05)), -1) if top else (y0, 1)
                    if whole and r.random() < whole:
                        points.append((cx, cy, cz))
                        continue
                    a, b, e = (cut * r.uniform(0.6, 1.5) for _ in range(3))
                    points += [(cx, cy + sy * e, cz - sz * b), (cx - sx * a, cy, cz - sz * b), (cx - sx * a, cy + sy * e, cz)]
        faces = p.hull(points, kind, tones[0])
    return p.weather(faces, kind, r.choice(tones), spread, worn)
