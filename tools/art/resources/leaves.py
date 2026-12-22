"""Leaves for small plants (a pepper, a shrub, a herb): few, big and solid, each a curved blade of its own with one bold
painted gradient, so the plant reads by its outline and colours from any zoom.

The forest's trees are covered in cards of many small leaves (tools/art/trees). That suits a crown as large as a tile; on
a plant knee-high to it the same cards shrink to noise, so a small plant is built from these instead.
"""
from __future__ import annotations

import math
from functools import cache

import numpy as np

from .foliage import GOLDEN_ANGLE
from .geometry import Mesh, finish, merge
from .textures import SIZE, _image, _mix, _rgb
from .writer import Material


def _smooth(low: float, high: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


@cache
def leaf_skin(name: str, deep: int, body: int, edge: int, rib: int, veins: int = 5) -> Material:
    """A leaf's paint: deep along the midrib and at the foot, body over the blade and edge at its rim and tip, with a
    pale rib and veins faint pairs of side veins. u runs across the blade, v from its tip (0) to its foot (1)."""
    v, u = (np.mgrid[0:SIZE, 0:SIZE] + 0.5) / SIZE
    out, along = np.abs(u * 2 - 1), 1 - v
    base = _mix(_rgb(deep)[None, None], _rgb(body)[None, None], _smooth(0.05, 0.6, out * 0.7 + along * 0.45))
    base = _mix(base, _rgb(edge)[None, None], _smooth(0.6, 1.15, out * 0.75 + along * 0.45))
    # Side veins leave the rib slanting toward the tip.
    slant = (along * (veins + 1) - out * 0.9) % 1
    side = (1 - _smooth(0.02, 0.09, np.abs(slant - 0.5))) * _smooth(0.0, 0.1, out) * (1 - _smooth(0.55, 0.95, out))
    base = _mix(base, _rgb(rib)[None, None], side * 0.16)
    return Material(name, texture=_image(_mix(base, _rgb(rib)[None, None], (1 - _smooth(0.03, 0.09, out)) * 0.6)),
                    roughness=0.5, double_sided=True)


def blade(length: float, width: float, heading: float, rise: float, droop: float, fold: float = 0.35, widest: float = 0.42,
          rows: int = 9) -> Mesh:
    """One leaf from the origin, setting out along heading at an angle rise above level and bending down by droop
    (radians) on its way to a pointed tip. fold is how far its halves stand up from the rib, a share of their width;
    widest is where along it the blade is broadest."""
    across = np.array([-1.0, -0.55, 0.0, 0.55, 1.0])
    t = np.linspace(0, 1, rows)
    angle = rise - droop * t ** 1.3
    step = length / (rows - 1)
    along = np.concatenate([[0], np.cumsum(np.cos(angle[:-1]) * step)])
    up = np.concatenate([[0], np.cumsum(np.sin(angle[:-1]) * step)])
    # Rises from a narrow stalk to its broadest, then runs in to the tip.
    share = np.where(t < widest, 0.1 + 0.9 * np.sin(np.minimum(t / widest, 1) * math.pi / 2) ** 1.4,
                     np.cos(np.clip((t - widest) / (1 - widest), 0, 1) * math.pi / 2) ** 0.85)
    half = np.maximum(share, 0.0) * width / 2
    c, s = math.cos(heading), math.sin(heading)
    side = across[None, :] * half[:, None]
    lift = np.abs(side) * fold
    x = along[:, None] - np.sin(angle)[:, None] * lift
    y = up[:, None] + np.cos(angle)[:, None] * lift
    p = np.stack([x * c - side * s, y, x * s + side * c], -1).reshape(-1, 3)
    n = len(across)
    a = (np.arange(rows - 1)[:, None] * n + np.arange(n - 1)).reshape(-1)
    m = finish(Mesh(p, np.concatenate([np.stack([a, a + 1, a + n], 1), np.stack([a + 1, a + n + 1, a + n], 1)])))
    if m.normals[:, 1].sum() < 0:
        m = finish(Mesh(p, m.triangles[:, ::-1]))
    m.uvs = np.stack([np.tile((across + 1) / 2, rows), np.repeat(1 - t, n)], 1)
    return m


def rosette(seed: int, whorls: list[tuple[int, float, float, float, float, float]], jitter: float = 0.12) -> Mesh:
    """Leaves fanning out round a stem. Each whorl is (leaves, height on the stem, length, width, rise, droop); a leaf
    varies a little from its whorl, and each whorl sits over the gaps of the one below. Shaded darker inward and down, as
    leaves shade each other."""
    rng = np.random.default_rng(seed)
    turn = rng.uniform(0, math.tau)
    found = []
    top = max(w[1] for w in whorls)
    for k, (count, height, length, width, rise, droop) in enumerate(whorls):
        for i in range(count):
            vary = 1 + rng.uniform(-jitter, jitter, 3)
            m = blade(length * vary[0], width * vary[1], turn + (i + rng.uniform(-0.15, 0.15)) * math.tau / count, rise * vary[2], droop)
            m.positions[:, 1] += height
            out = np.hypot(m.positions[:, 0], m.positions[:, 2]) / (length * vary[0])
            m.shade = (0.62 + 0.38 * _smooth(0.0, 0.5, out)) * (0.8 + 0.2 * height / max(top, 1e-9))
            found.append(m)
        turn += GOLDEN_ANGLE
    return merge(found)
