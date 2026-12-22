"""Stones and heaps for the town kit: single stones, rough blocks and slumped heaps of what was dug out;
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


def heap(name, r, h, core, tones, odd=(), lumps=150, strays=34, size=0.017, seed=7, corners=14, rough=0.07, bare=0.0, kind=PLAIN):
    """A slumped heap of loose stone: lumps of many sizes lying over and half in one another on a core that shows only as
    the dark between them, the bigger ones rolled to its foot, and strays thinning outward, sunk in the soil. tones are the
    lumps' colours; every so often one takes a colour of odd. corners and rough shape the lumps: more corners and less rough
    are rounder; kind is the lumps' surface. bare is the share of the slope left as smooth loose earth, the core showing between the lumps."""
    p = Part(name, seed)
    p.rigid = size * 5  # every lump keeps its shape on a slope; the core bends
    n = 18
    wave = [p.random.uniform(-1, 1) for _ in range(5)]

    def reach(a):
        """The heap's foot is no circle."""
        return r * (1 + 0.09 * math.sin(2 * a + wave[0] * 3) + 0.06 * math.sin(3 * a + wave[1] * 3) + 0.03 * math.sin(5 * a + wave[2] * 3))

    def slope(t):
        """The height at t of the way out: rounded on top, steep, then slumped at the foot."""
        return h * (1 - t) ** 1.15 * (1 + 0.55 * t)

    rings = []
    for k, t in enumerate((1.06, 0.98, 0.72, 0.45, 0.2)):
        rings.append([(math.cos(a) * reach(a) * t, DEEP if k == 0 else slope(min(t, 1.0)) - size * 0.35 * (1 - bare), math.sin(a) * reach(a) * t)
                      for a in ((i + k / 2) * math.tau / n for i in range(n))])
    p.shell(rings, (0.0, h - size * 0.4 * (1 - bare), 0.0), PLAIN, core)

    def tone():
        return odd if odd and p.random.random() < 0.16 else tones

    for i in range(lumps):
        a, t = i * 2.39996 + p.random.uniform(-0.2, 0.2), math.sqrt((i + 0.5) / lumps)
        big = size * (0.62 + 0.55 * t) * p.random.choice((0.6, 0.75, 0.9, 1.0, 1.15, 1.4))
        out = reach(a) * t * 0.98
        stone(p, math.cos(a) * out, slope(t) + big * 0.12, math.sin(a) * out, big, tone(), 0.82, corners=corners, rough=rough, kind=kind)
    for i in range(strays):
        a = i * 2.39996 + p.random.uniform(-0.5, 0.5)
        far = p.random.random() ** 1.7
        big = size * p.random.uniform(0.45, 0.85) * (1 - 0.4 * far)
        out = reach(a) * (1.05 + 0.5 * far)
        stone(p, math.cos(a) * out, big * 0.55, math.sin(a) * out, big, tone(), 0.8, corners=corners - 2, rough=rough, kind=kind)
    return p
