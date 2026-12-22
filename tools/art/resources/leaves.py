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
from .geometry import Mesh, fewer, finish, merge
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
          rows: int = 9, teeth: float = 0.0, narrow: bool = False) -> Mesh:
    """One leaf from the origin, setting out along heading at an angle rise above level and bending down by droop
    (radians) on its way to a pointed tip. fold is how far its halves stand up from the rib, a share of their width;
    widest is where along it the blade is broadest; teeth cuts every other row in by that share, for a toothed edge. A
    narrow blade is flat on each side of its rib, at half the triangles."""
    narrow, rows = narrow or fewer(4, 2) < 4, fewer(rows, 5)
    across = np.array([-1.0, 0.0, 1.0] if narrow else [-1.0, -0.55, 0.0, 0.55, 1.0])
    t = np.linspace(0, 1, rows)
    angle = rise - droop * t ** 1.3
    step = length / (rows - 1)
    along = np.concatenate([[0], np.cumsum(np.cos(angle[:-1]) * step)])
    up = np.concatenate([[0], np.cumsum(np.sin(angle[:-1]) * step)])
    # Rises from a narrow stalk to its broadest, then runs in to the tip.
    share = np.where(t < widest, 0.1 + 0.9 * np.sin(np.minimum(t / widest, 1) * math.pi / 2) ** 1.4,
                     np.cos(np.clip((t - widest) / (1 - widest), 0, 1) * math.pi / 2) ** 0.85)
    half = np.maximum(share, 0.0) * width / 2 * np.where(np.arange(rows) % 2, 1.0, 1 - teeth)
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


def lobed(length: float, lobes: list[tuple[float, float]], heading: float, rise: float, droop: float, sinus: float = 0.5,
          teeth: float = 0.0, steps: int = 6, rows: int = 5) -> Mesh:
    """One hand-shaped leaf (cotton, vine) from the origin: lobes are (angle from the heading, share of length), in order
    of angle, each with a rib of its own from the foot to its tip. sinus is how far out the cuts between them reach, a
    share of the shorter neighbour; teeth notches the rim. rise and droop bend it as they do a blade."""
    steps, rows = fewer(steps, 2), fewer(rows, 4)
    angles, shares = np.array([a for a, _ in lobes]), np.array([s for _, s in lobes])
    cuts = np.concatenate([[1.5 * angles[0] - 0.5 * angles[1]], (angles[1:] + angles[:-1]) / 2, [1.5 * angles[-1] - 0.5 * angles[-2]]])
    deep = np.concatenate([[0.3 * shares[0]], sinus * np.minimum(shares[1:], shares[:-1]), [0.3 * shares[-1]]])
    around, reach, off = [], [], []
    for k in range(len(lobes)):
        for i in range(-steps, steps + (k == len(lobes) - 1)):
            x, side = abs(i) / steps, k if i < 0 else k + 1
            around.append(angles[k] + (cuts[side] - angles[k]) * x)
            notch = 1 - teeth * (i % 2)
            reach.append((deep[side] + (shares[k] - deep[side]) * (1 - x) ** 1.25) * notch)
            off.append(i / steps)
    around, reach, off = np.array(around), np.array(reach), np.array(off)
    t = np.linspace(0, 1, rows)[:, None]
    out = t * reach[None]
    along, side = out * np.cos(around)[None], out * np.sin(around)[None]
    # The bend runs along the leaf; what lies behind its foot carries on straight.
    fine = np.linspace(0, 1, 40)
    bend = rise - droop * fine ** 1.3
    run = np.concatenate([[0], np.cumsum(np.cos(bend[:-1]))]) / 39
    lift = np.concatenate([[0], np.cumsum(np.sin(bend[:-1]))]) / 39
    ahead = np.clip(along, 0, 1)
    behind = np.minimum(along, 0)
    x = np.interp(ahead, fine, run) + behind * math.cos(rise)
    # Ribs lie lower than the blade between them, and the sides hang a little.
    y = np.interp(ahead, fine, lift) + behind * math.sin(rise) + 0.09 * np.abs(off)[None] * out - 0.18 * side ** 2
    c, s = math.cos(heading), math.sin(heading)
    p = np.stack([x * c - side * s, y, x * s + side * c], -1).reshape(-1, 3) * length
    n = len(around)
    a = (np.arange(rows - 1)[:, None] * n + np.arange(n - 1)).reshape(-1)
    triangles = np.concatenate([np.stack([a, a + n, a + 1], 1), np.stack([a + 1, a + n, a + n + 1], 1)])
    m = finish(Mesh(p, triangles))
    if m.normals[:, 1].sum() < 0:
        m = finish(Mesh(p, triangles[:, ::-1]))
    # Near the foot the lobes are one blade, so only toward the rim does a cut take the paint of an edge.
    u = 0.5 + 0.5 * off[None] * (0.3 + 0.7 * t)
    m.uvs = np.stack([u, np.broadcast_to(1 - t, u.shape)], -1).reshape(-1, 2)
    m.shade = np.broadcast_to(0.66 + 0.34 * _smooth(0.0, 0.6, t), u.shape).reshape(-1).copy()
    return m


def rosette(seed: int, whorls: list[tuple[int, float, float, float, float, float]], jitter: float = 0.12,
            widest: float = 0.42) -> Mesh:
    """Leaves fanning out round a stem. Each whorl is (leaves, height on the stem, length, width, rise, droop); a leaf
    varies a little from its whorl, and each whorl sits over the gaps of the one below. Shaded darker inward and down, as
    leaves shade each other. widest is as in blade."""
    rng = np.random.default_rng(seed)
    turn = rng.uniform(0, math.tau)
    found = []
    top = max(w[1] for w in whorls)
    for k, (count, height, length, width, rise, droop) in enumerate(whorls):
        for i in range(count):
            vary = 1 + rng.uniform(-jitter, jitter, 3)
            m = blade(length * vary[0], width * vary[1], turn + (i + rng.uniform(-0.15, 0.15)) * math.tau / count, rise * vary[2], droop,
                      widest=widest)
            m.positions[:, 1] += height
            out = np.hypot(m.positions[:, 0], m.positions[:, 2]) / (length * vary[0])
            m.shade = (0.62 + 0.38 * _smooth(0.0, 0.5, out)) * (0.8 + 0.2 * height / max(top, 1e-9))
            found.append(m)
        turn += GOLDEN_ANGLE
    return merge(found)
