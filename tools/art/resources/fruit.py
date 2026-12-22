"""Fruit for the plants of plants.py: turned solids (geometry.turned) with stems and leaves.

Every fruit is far bigger than life, so it reads from the strategy camera. Skins are plain, glossy colours, which is
what reads best against the painted leaves; only the lemon (a faint wrinkle) and the banana (ridges, faint freckles,
green stalk ends) are painted. A painted skin's u runs once round the fruit and v from its stem end (0) to its far end
(1); u tiles.

A fruit builder takes a radius and a seed and returns (material, mesh) pairs, stem end up, centred on the origin.
"""
from __future__ import annotations

import math
from functools import cache

import numpy as np
from PIL import Image

from .geometry import Mesh, blob, finish, lathe, merge, orient, turned
from .noise import periodic
from .textures import SIZE, _image, _mix, _rgb
from .writer import Material


def _grid() -> tuple[np.ndarray, np.ndarray]:
    """Each pixel's u and v."""
    v, u = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    return u, v


def _spots(seed: int, count: int, size: tuple[float, float], low: float = 0.12, high: float = 0.88) -> np.ndarray:
    """Soft round spots at random between two values of v: 1 inside a spot, 0 outside. size is their radius in u; a
    spot is drawn narrower in v, since a skin is about twice as wide round as it is long."""
    u, v = _grid()
    rng = np.random.default_rng(seed)
    out = np.zeros((SIZE, SIZE))
    for _ in range(count):
        cu, cv, r = rng.uniform(), rng.uniform(low, high), rng.uniform(*size)
        du = np.abs(u - cu)
        d = np.hypot(np.minimum(du, 1 - du), (v - cv) * 0.5) / r
        out = np.maximum(out, np.clip((1 - d) * 3, 0, 1))
    return out


def _smooth(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0, 1)
    return t * t * (3 - 2 * t)


def lemon_skin() -> Image.Image:
    """Even yellow with a faint wrinkle: fine wandering creases a shade deeper than the peel."""
    n = periodic((SIZE, SIZE), 9, 711)
    crease = np.clip(1 - np.abs(n - 0.5) / 0.07, 0, 1)
    n = periodic((SIZE, SIZE), 6, 712)
    crease = np.maximum(crease, 0.7 * np.clip(1 - np.abs(n - 0.5) / 0.07, 0, 1))
    return _image(_mix(_rgb(0xFFE040)[None, None], _rgb(0xE6B422)[None, None], crease * 0.45))


def banana_skin() -> Image.Image:
    """Yellow with darker ridges along its length, faint brown freckles and dashes, green toward the stalk and a dark tip."""
    u, v = _grid()
    ridge = 0.5 + 0.5 * np.cos(u * math.tau * 5)
    base = _mix(_rgb(0xFFDA38)[None, None], _rgb(0xDE9E1C)[None, None], _smooth(0.8, 1.0, ridge) * 0.8)
    dashes = _smooth(0.7, 0.78, periodic((SIZE, SIZE), 5, 741, stretch=0.4))
    base = _mix(base, _rgb(0xA86A24)[None, None], np.maximum(dashes, _spots(742, 22, (0.014, 0.03), 0.25, 0.85)) * 0.22)
    base = _mix(base, _rgb(0x8FB03A)[None, None], 1 - _smooth(0.06, 0.24, v))
    return _image(_mix(base, _rgb(0x4A3018)[None, None], _smooth(0.9, 0.95, v)))


# A little light of their own keeps fruit bright on the side away from the sun.
APPLE = Material("Apple", colour=(0.78, 0.04, 0.03), roughness=0.35, emissive=(0.06, 0.0, 0.0))
LEMON = Material("Lemon", texture=lemon_skin(), roughness=0.5, emissive=(0.1, 0.07, 0.0))
OLIVE_RIPE = Material("OliveRipe", colour=(0.03, 0.03, 0.025), roughness=0.15)
OLIVE_GREEN = Material("OliveGreen", colour=(0.5, 0.58, 0.08), roughness=0.2, emissive=(0.05, 0.06, 0.0))
BANANA = Material("Banana", texture=banana_skin(), roughness=0.55, emissive=(0.1, 0.07, 0.0))
GRAPE = Material("Grape", colour=(0.34, 0.08, 0.42), roughness=0.25, emissive=(0.06, 0.0, 0.08))
STEM = Material("FruitStem", colour=(0.16, 0.09, 0.04), roughness=0.9)
LEAF = Material("FruitLeaf", colour=(0.13, 0.36, 0.06), roughness=0.7, double_sided=True)
BANANA_BUD = Material("BananaBud", colour=(0.5, 0.1, 0.26), roughness=0.5, emissive=(0.05, 0.0, 0.02))

ROWS, SIDES = 12, 16


def _polar(radius, height, rows: int = ROWS, sides: int = SIDES) -> Mesh:
    """A turned solid from its radius and height as functions of the angle from its stem end (0 to pi)."""
    angles = np.linspace(math.pi, 0, rows + 1)
    return turned([(max(0.0, float(radius(a))), float(height(a))) for a in angles], sides)


def _leaf(length: float, heading: float, foot: np.ndarray) -> Mesh:
    """A pointed leaf folded along its midrib, rising from foot and arching out along heading."""
    out, side = np.array([math.cos(heading), 0, math.sin(heading)]), np.array([-math.sin(heading), 0, math.cos(heading)])
    middle = [foot + out * length * t + np.array([0, length * (0.55 * t - 0.6 * t * t), 0]) for t in (0, 0.35, 0.7, 1)]
    points = list(middle)
    for k, width in ((1, 0.26), (2, 0.2)):
        lift = np.array([0, length * 0.08, 0])
        points += [middle[k] + side * length * width + lift, middle[k] - side * length * width + lift]
    a, b = (4, 6), (5, 7)
    triangles = []
    for near, far in (a, b):
        triangles += [(0, near, 1), (1, near, far), (1, far, 2), (2, far, 3)]
    # The right side is wound the other way, so both sides face up.
    triangles = [t if k < 4 else t[::-1] for k, t in enumerate(triangles)]
    m = finish(Mesh(np.array(points), np.array(triangles)))
    if m.normals[:, 1].sum() < 0:
        m = finish(Mesh(m.positions, m.triangles[:, ::-1].copy()))
    return m


def apple(r: float, seed: int) -> list[tuple[Material, Mesh]]:
    """An apple, broad at the shoulders, with a stem standing in its hollow and one leaf."""
    body = _polar(lambda a: r * math.sin(a) * (1 + 0.12 * math.cos(a)),
                  lambda a: r * (0.92 * math.cos(a) - 0.34 * math.exp(-(a / 0.42) ** 2)
                                 + 0.14 * math.exp(-((math.pi - a) / 0.35) ** 2)))
    stem = orient(lathe([(r * 0.07, 0.0), (r * 0.06, r * 0.5), (r * 0.1, r * 0.62)], sides=6), (0.25, 1, 0.1))
    stem.positions[:, 1] += r * 0.5
    heading = float(np.random.default_rng(seed).uniform(0, math.tau))
    return [(APPLE, body), (STEM, stem), (LEAF, _leaf(r * 1.15, heading, np.array([0, r * 0.75, 0])))]


def lemon(r: float, seed: int) -> list[tuple[Material, Mesh]]:
    """A lemon: longer than wide, drawn out to a nipple at its far end, with a leaf at its stem."""
    body = _polar(lambda a: r * 0.86 * math.sin(a) ** 0.9 if 0 < a < math.pi else 0.0,
                  lambda a: r * (1.12 * math.cos(a) + 0.1 * math.exp(-(a / 0.3) ** 2)
                                 - 0.3 * math.exp(-((math.pi - a) / 0.36) ** 2)))
    heading = float(np.random.default_rng(seed).uniform(0, math.tau))
    return [(LEMON, body), (LEAF, _leaf(r * 1.1, heading, np.array([0, r * 1.15, 0])))]


def olive(r: float, seed: int, ripe: bool) -> list[tuple[Material, Mesh]]:
    """An olive: a plain oval on a short stem."""
    body = _polar(lambda a: r * 0.8 * math.sin(a), lambda a: r * 1.1 * math.cos(a), rows=10, sides=14)
    stem = lathe([(r * 0.07, r * 1.0), (r * 0.06, r * 1.45)], sides=5)
    return [(OLIVE_RIPE if ripe else OLIVE_GREEN, body), (STEM, stem)]


def grapes(seed: int, length: float, berries: int = 9) -> Mesh:
    """A bunch of big grapes hanging from the origin, packed in rings that narrow from its shoulders to one last berry."""
    rng = np.random.default_rng(seed)
    r = length * 0.23
    berry = _polar(lambda a: r * math.sin(a), lambda a: r * 1.08 * math.cos(a), rows=7, sides=9)
    rings = [(0, 1), (1, 3), (2, max(berries - 5, 3)), (3, 1)][::-1]
    found = []
    for level, (_, count) in enumerate(sorted(rings, reverse=True)):
        across = 0.0 if count == 1 else r * 1.12 / math.sin(math.pi / max(count, 3)) * 0.92
        # The lowest ring is one berry; the top one closes over the stalk.
        y = -length * (0.92 - 0.26 * level)
        for k in range(count):
            a = math.tau * k / count + level * 0.7 + rng.uniform(-0.1, 0.1)
            b = orient(berry, (rng.normal() * 0.3, 1, rng.normal() * 0.3), rng.uniform(0, math.tau))
            found.append(b.transformed(np.eye(3), (math.cos(a) * across, y + rng.uniform(-0.1, 0.1) * r,
                                                   math.sin(a) * across)))
    return merge(found)


def chili(length: float, plump: float = 0.17) -> tuple[Mesh, Mesh]:
    """A plump chili pod hanging along -Y from its stalk end at the origin, bending a little, with a rounded tip.
    plump is its radius as a share of its length. Returns the pod and its green cap and stalk."""
    radius = length * plump
    shape = [(0.0, 0.0), (0.3, 0.014), (0.46, 0.05), (0.57, 0.13), (0.73, 0.34), (0.89, 0.58), (1.0, 0.8),
             (0.97, 0.91), (0.7, 0.98), (0.0, 1.0)]
    pod = turned([(x * radius, (y - 1) * length) for x, y in shape], 14)
    pod.positions[:, 0] += 0.32 * length * (pod.positions[:, 1] / length) ** 2
    cap = turned([(radius * 1.12, -length * 0.13), (radius * 1.02, -length * 0.02), (radius * 0.5, length * 0.05),
                  (radius * 0.26, length * 0.1), (radius * 0.24, length * 0.22), (0.0, length * 0.23)], 12)
    return pod, cap


def banana(length: float, radius: float, curve: float) -> Mesh:
    """A banana along +Y from its stalk end, blunt at its tip, curving toward +X."""
    shape = [(0.0, 0.0), (0.42, 0.0), (0.4, 0.1), (0.85, 0.24), (1.0, 0.45), (0.97, 0.66), (0.72, 0.86), (0.36, 0.95),
             (0.3, 1.0), (0.0, 1.0)]
    m = turned([(r * radius, y * length) for r, y in shape], 10)
    # turned() puts v = 0 at the top of the profile; a banana's stalk is at its foot.
    m.uvs[:, 1] = 1 - m.uvs[:, 1]
    m.positions[:, 0] += curve * length * (m.positions[:, 1] / length) ** 2
    return m


def bunch(seed: int, length: float, hands: int = 2, per_hand: int = 4) -> tuple[Mesh, Mesh, Mesh]:
    """A hanging banana bunch from its stalk's top at the origin: hands of fingers round a stalk, pointing up and out,
    the stalk running on below to a purple bud. Returns the fingers, the stalk and the bud."""
    rng = np.random.default_rng(seed)
    fingers = []
    for h in range(hands):
        y = -length * (0.3 + 0.55 * h / max(hands - 1, 1))
        size = length * (0.66 - 0.1 * h)
        for k in range(per_hand):
            a = math.tau * (k + 0.5 * (h % 2)) / per_hand + rng.uniform(-0.12, 0.12)
            out = np.array([math.cos(a), 0, math.sin(a)])
            # Out and up, the curve bending further up.
            f = orient(banana(size, size * 0.17, -0.3), out * 1.1 + np.array([0, 0.75, 0]), -a)
            fingers.append(f.transformed(np.eye(3), out * length * 0.05 + np.array([0, y, 0])))
    stalk = lathe([(length * 0.05, -length * 1.05), (length * 0.06, 0.0), (length * 0.05, length * 0.1)], sides=6)
    bud = blob((length * 0.12, length * 0.2, length * 0.12), seed + 99, subdivisions=2, lumps=0.05)
    bud.positions[:, 1] -= length * 1.2
    return merge(fingers), stalk, finish(bud)
