"""The minerals that stand in an outcrop (outcrop.py): how a chunk of each is shaped, and how it is painted. A chunk is either Cut, a few
flat-faced bodies grown together (iron, lead, coal, uranium, gems), or Lumpy, a ball with knobs melted onto it (silver, gold, copper, bauxite).
Both are built round the origin in the generator's axes (tools/art/rockgen: z is up, here the way out of the rock) at a radius of about 1."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from rockgen import noise
from rockgen.solid import Piece, Solid, faces, unit

from .geometry import Mesh, icosphere
from .simplify import simplify


@dataclass
class Surface:
    """What a mineral is painted from, for each texel: the place (in the outcrop's own measure) and the place in the chunk (its radius is about 1),
    the normal, how much of the surface is a bevel, the tone of its face (-1 to 1), how far it stands proud of the surface about it (-1 in a
    hollow, 1 on a knob), how far it is from the rock that holds it, and which of the outcrop's chunks it is on."""
    at: np.ndarray
    own: np.ndarray
    normal: np.ndarray
    bevel: np.ndarray
    tone: np.ndarray
    proud: np.ndarray
    rock: np.ndarray
    chunk: int = 0


# --- places ---------------------------------------------------------------------------------------------------------

def outside_of(pieces, p: np.ndarray) -> np.ndarray:
    """About how far each point is from the nearest piece; negative inside one."""
    return np.min([(p @ piece.normals.T - piece.far).max(axis=1) for piece in pieces], axis=0)


def shut_in(outside, p: np.ndarray, n: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """0 where a place lies open, to 1 deep in the corner between things. scale is the size of an outcrop's measure in that of p."""
    reaches = ((0.05 * scale, 0.8), (0.13 * scale, 1.0), (0.26 * scale, 0.7))
    return sum(weight * np.clip((r - outside(p + n * r)) / r, 0, 1) for r, weight in reaches) / 2.5


# --- shapes ---------------------------------------------------------------------------------------------------------

def _body(normals, far, at=(0.0, 0.0, 0.0), bevel: float = 0.0, rng=None) -> Piece:
    """A convex body round at. bevel is how deep every edge between two of its faces is cut away."""
    piece = Piece(np.array(normals, float), np.array(far, float))
    if bevel:
        edges: dict = {}
        for polygon in faces(piece, 0):
            c = polygon.corners
            for a, b in zip(c, np.roll(c, -1, axis=0)):
                edges.setdefault(tuple(sorted((tuple(np.round(a, 5)), tuple(np.round(b, 5))))), []).append((polygon.plane, a, b))
        n, d, flags = list(piece.normals), list(piece.far), list(piece.bevel)
        for pair in edges.values():
            if len(pair) == 2 and np.linalg.norm(pair[0][1] - pair[0][2]) > 0.1 and piece.normals[pair[0][0]] @ piece.normals[pair[1][0]] < 0.97:
                (i, a, b), (j, _, _) = pair
                m = unit(piece.normals[i] + piece.normals[j])
                n.append(m)
                d.append(float(m @ (a + b) / 2) - bevel * rng.uniform(0.6, 1.3))
                flags.append(True)
        piece = Piece(np.array(n), np.array(d), bevel=np.array(flags))
    return Piece(piece.normals, piece.far + piece.normals @ np.asarray(at, float), bevel=piece.bevel)


def _spread(count: int, rng, stray: float) -> np.ndarray:
    """Directions spread evenly over the ball, each strayed a little."""
    k = np.arange(count) + 0.5
    z, a = 1 - 2 * k / count, np.pi * (1 + 5 ** 0.5) * k + rng.uniform(0, 2 * np.pi)
    r = np.sqrt(1 - z * z)
    return unit(np.stack([r * np.cos(a), r * np.sin(a), z], 1) + rng.normal(0, stray, (count, 3)))


def _turn(axis, angle: float) -> np.ndarray:
    x, y, z = unit(np.asarray(axis, float))
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k


def _box(size, turn: np.ndarray, at, rng, bevel: float, askew: float = 0.0) -> Piece:
    """A squared body of half extents, turned, whose faces are up to askew radians out of square."""
    n = np.vstack([np.eye(3), -np.eye(3)])
    far = np.tile(np.asarray(size, float), 2)
    if askew:
        n = unit(n + rng.normal(0, askew, n.shape))
    return _body(n @ turn.T, far, at, bevel, rng)


def blocks(rng) -> list[Piece]:
    """Sharp angular blocks: a big one with broad flat faces, and a smaller one grown into its side."""
    found = []
    for at, size, count in (((0, 0, 0), 1.0, 11), (rng.choice((-1, 1)) * np.array((0.62, 0.2, 0)) + (0, 0, -0.1), 0.62, 9)):
        n = _spread(count, rng, 0.2)
        far = size * rng.uniform(0.72, 0.95, count)
        stretch = np.array([1.05, 0.8, 1.1]) if size == 1 else np.array([0.9, 0.9, 1.0])
        far = far * np.linalg.norm(n * stretch, axis=1)
        found.append(_body(n, far, at, 0.03, rng))
    return found


def cubes(rng) -> list[Piece]:
    """Cubes grown together, all but one way round, a big one in the middle and lower ones at its corners like steps."""
    turn = _turn((0, 0, 1), rng.uniform(0.3, 1.2)) @ _turn((1, 0.3, 0), rng.uniform(0.12, 0.3))
    found = [_box(np.full(3, 0.66), turn, (0, 0, 0.12), rng, 0.045)]
    corners = [(1, 1), (1, -1), (-1, -1), (-1, 1)]
    rng.shuffle(corners)
    for k, (x, y) in enumerate(corners):
        size = rng.uniform(0.4, 0.54)
        up = (0.42, 0.05, -0.12, -0.38)[k]
        found.append(_box(np.full(3, size), turn, turn @ np.array([x * rng.uniform(0.5, 0.62), y * rng.uniform(0.5, 0.62), up]), rng, 0.04))
    for k in range(3):
        a = rng.uniform(0, 2 * np.pi)
        found.append(_box(np.full(3, rng.uniform(0.2, 0.3)), turn, turn @ np.array([0.85 * np.cos(a), 0.85 * np.sin(a), rng.uniform(-0.1, 0.4)]), rng, 0.03))
    return found


def lumps(rng) -> list[Piece]:
    """A lump of coal: a thick, crooked body broken all round into flat faces of every size, with two smaller ones grown into it."""
    found = []
    a = rng.uniform(0, 2 * np.pi)
    for at, size, count in (((0, 0, 0), 0.95, 21), ((0.5 * np.cos(a), 0.5 * np.sin(a), 0.12), 0.66, 16), ((-0.5 * np.cos(a + 0.6), -0.5 * np.sin(a + 0.6), 0.05), 0.6, 15)):
        n = _spread(count, rng, 0.3)
        far = size * rng.uniform(0.76, 1.0, count) * np.linalg.norm(n * (1.05, 0.9, 0.95), axis=1)
        found.append(_body(n, far, at))
    return found


def crystals(rng) -> list[Piece]:
    """Three or four thick pointed prisms from one root, the biggest nearly upright and the others leaning away from it."""
    found = []
    start = rng.uniform(0, 2 * np.pi)
    for k, (radius, length, lean) in enumerate(((0.41, 1.95, 0.06), (0.32, 1.45, 0.42), (0.3, 1.2, 0.52), (0.26, 0.95, 0.65))):
        a = start + 2.1 * k + rng.uniform(-0.25, 0.25)
        axis = np.array([np.cos(a) * np.sin(lean), np.sin(a) * np.sin(lean), np.cos(lean)])
        turn = _turn(np.cross((0, 0, 1), axis), lean) @ _turn((0, 0, 1), rng.uniform(0, 1))
        around = 2 * np.pi * np.arange(6) / 6 + rng.uniform(-0.08, 0.08, 6)
        side = np.stack([np.cos(around), np.sin(around), np.full(6, -0.05)], 1)
        far = radius * rng.uniform(0.88, 1.06, 6)
        steep = rng.uniform(0.75, 1.05, 6)
        tip = unit(np.stack([np.cos(around), np.sin(around), steep], 1))
        ends = tip[:, 2] * length * rng.uniform(0.97, 1.03, 6)
        n = np.vstack([unit(side), tip, (0, 0, -1)])
        root = np.array([np.cos(a), np.sin(a), 0]) * (0.0 if k == 0 else 0.3)
        found.append(_body(n @ turn.T, np.concatenate([far, ends, [0.8]]), root, 0.022, rng))
    return found


class Cut:
    """A chunk of flat-faced bodies."""

    def __init__(self, make, seed: int):
        self.solid = Solid(make(np.random.default_rng([seed, 5])), edge=0.0008, seed=seed)

    def placed(self, turn: np.ndarray, radius: float, at: np.ndarray) -> Solid:
        """Its bodies in the outcrop, out of the rock along turn's z."""
        moved = [Piece(p.normals @ turn.T, p.far * radius + p.normals @ turn.T @ at, bevel=p.bevel) for p in self.solid.pieces]
        return Solid(moved, seed=self.solid.seed)


@dataclass
class Knobs:
    """What a Lumpy chunk is made of: how many knobs, how large they are and how far out they stand, how softly they run into each other
    and the ball in the middle, that ball's size, and its proportions."""
    count: int
    size: tuple[float, float]
    out: float
    melt: float
    core: float
    shape: tuple[float, float, float] = (1.0, 0.85, 0.95)


class Lumpy:
    """A ball with knobs, that every ray from its middle leaves once."""

    def __init__(self, knobs: Knobs, seed: int):
        rng = np.random.default_rng([seed, 6])
        self.knobs, self.shape = knobs, np.array(knobs.shape)
        self.middles = np.vstack([np.zeros(3), _spread(knobs.count, rng, 0.22) * knobs.out * rng.uniform(0.88, 1.08, (knobs.count, 1))])
        self.radii = np.concatenate([[knobs.core], rng.uniform(*knobs.size, knobs.count)])

    def _field(self, q: np.ndarray) -> np.ndarray:
        d = np.linalg.norm(q[:, None] - self.middles, axis=2) - self.radii
        low = d.min(axis=1)
        return low - self.knobs.melt * np.log(np.exp((low[:, None] - d) / self.knobs.melt).sum(axis=1))

    def depth(self, own: np.ndarray) -> np.ndarray:
        """Negative inside it, positive outside: about how far off its surface is."""
        return self._field(own / self.shape) * self.shape.min()

    def out(self, ways: np.ndarray) -> np.ndarray:
        """Where rays from the middle in the directions leave it."""
        near, far = np.zeros(len(ways)), np.full(len(ways), 2.5)
        for _ in range(24):
            middle = (near + far) / 2
            inside = self._field(ways * middle[:, None]) < 0
            near, far = np.where(inside, middle, near), np.where(inside, far, middle)
        return ways * near[:, None] * self.shape

    def normal(self, own: np.ndarray) -> np.ndarray:
        h = 1e-3
        return unit(np.stack([self.depth(own + e * h) - self.depth(own - e * h) for e in np.eye(3)], 1))

    def proud(self, own: np.ndarray) -> np.ndarray:
        """-1 in a hollow between knobs to 1 on top of one."""
        q = own / self.shape
        reach = 0.75 * float(self.radii[1:].mean())
        around = np.stack([self._field(q + e * reach) for e in np.vstack([np.eye(3), -np.eye(3)])], 1).mean(axis=1)
        return np.clip((around / reach - 0.22) / 0.2, -1, 1)

    def mesh(self, triangles: int, keep: Callable[[np.ndarray], np.ndarray]) -> Mesh:
        """It in about so many triangles, without those whose corners all fail keep."""
        ways, corners = icosphere(4)
        p = self.out(ways)
        corners = corners[keep(p)[corners].any(axis=1)]
        used, corners = np.unique(corners, return_inverse=True)
        low = simplify(Mesh(p[used], corners.reshape(-1, 3)), triangles)
        low.normals = self.normal(low.positions)
        return low


# --- paint ----------------------------------------------------------------------------------------------------------

def _mix(a, b, t):
    return np.asarray(a) * (1 - t[:, None]) + np.asarray(b) * t[:, None]


def _patches(p, size, seed, edge=0.14):
    """Noise as patches with brushed edges, 0 to 1."""
    return noise.smoothstep(-edge, edge, noise.fbm(p, size, 2, seed))


def _strokes(s: Surface, seed: int, along: float = 3.0, across: float = 26.0) -> np.ndarray:
    """Short brush strokes that run one way over each face, 0 to 1."""
    a, (b, c) = noise.unit_axes(seed)
    p = s.own + s.tone[:, None] * 7
    return noise.smoothstep(-0.2, 0.7, noise.value(np.stack([p @ a * along, p @ b * across, p @ c * across], 1), seed)) * _patches(s.own, 0.8, seed + 1, 0.3)


def _lit(s: Surface) -> np.ndarray:
    """How far a place looks up, 0 to 1: painted light."""
    return s.normal[:, 2] * 0.5 + 0.5


def paint_iron(s: Surface) -> np.ndarray:
    col = _mix((0.52, 0.54, 0.57), (0.76, 0.78, 0.81), np.clip(0.5 + 0.5 * s.tone, 0, 1) * 0.6 + 0.4 * _lit(s))
    col = _mix(col, (0.88, 0.9, 0.93), 0.4 * _strokes(s, 11))
    col = _mix(col, (0.44, 0.46, 0.5), 0.3 * _patches(s.own + s.tone[:, None] * 5, 0.7, 12))
    col = _mix(col, (0.94, 0.95, 0.98), 0.75 * s.bevel)
    rust = noise.smoothstep(0.03, 0.0, s.rock + 0.018 * noise.fbm(s.at, 0.07, 2, 13))
    return _mix(col, _mix((0.4, 0.21, 0.1), (0.58, 0.31, 0.15), _patches(s.at, 0.05, 14)), 0.75 * rust)


def paint_silver(s: Surface) -> np.ndarray:
    col = _mix((0.72, 0.74, 0.79), (0.98, 0.985, 0.99), noise.smoothstep(-0.95, 0.0, s.proud))
    return _mix(col, (1.0, 1.0, 1.0), 0.8 * noise.smoothstep(0.2, 0.9, s.proud) * noise.smoothstep(0.35, 0.8, _lit(s)))


def paint_lead(s: Surface) -> np.ndarray:
    col = _mix((0.345, 0.305, 0.56), (0.675, 0.635, 0.9), np.clip(0.5 + 0.5 * s.tone, 0, 1) * 0.35 + 0.65 * _lit(s) ** 2)
    col = _mix(col, (0.365, 0.325, 0.57), 0.35 * _patches(s.own + s.tone[:, None] * 5, 0.5, 32))
    col = _mix(col, (0.6, 0.575, 0.87), 0.25 * _strokes(s, 33, 2.0, 18.0))
    return _mix(col, (0.765, 0.745, 0.945), 0.5 * s.bevel)


def paint_coal(s: Surface) -> np.ndarray:
    chips = noise.nearest(s.own * np.array([4.5, 4.5, 5.5]) + 20, 41, 0.12)[2]  # small broken facets, each its own shade
    col = _mix((0.09, 0.09, 0.095), (0.25, 0.25, 0.26), np.clip(0.4 + 0.4 * s.tone, 0, 1) * 0.4 + 0.6 * chips)
    return _mix(col, (0.32, 0.325, 0.34), 0.4 * noise.smoothstep(0.75, 0.95, chips) * _lit(s))


def paint_gold(s: Surface) -> np.ndarray:
    col = _mix((0.8, 0.5, 0.06), (1.0, 0.77, 0.14), noise.smoothstep(-0.9, 0.3, s.proud))
    col = _mix(col, (1.0, 0.91, 0.42), 0.75 * noise.smoothstep(0.1, 0.9, s.proud) * noise.smoothstep(0.35, 0.85, _lit(s)))
    return _mix(col, (0.93, 0.64, 0.08), 0.35 * _patches(s.own, 0.6, 52))


def paint_copper(s: Surface) -> np.ndarray:
    col = _mix((0.74, 0.38, 0.17), (0.97, 0.58, 0.27), noise.smoothstep(-0.9, 0.3, s.proud))
    col = _mix(col, (1.0, 0.74, 0.47), 0.6 * noise.smoothstep(0.2, 0.95, s.proud) * noise.smoothstep(0.35, 0.8, _lit(s)))
    grown = noise.fbm(s.own + 3 + 4 * s.chunk, 0.95, 2, 62) - 0.12 * s.proud
    green = noise.smoothstep(0.16, 0.26, grown + 0.07 * noise.fbm(s.own, 0.18, 2, 63))
    patina = _mix((0.27, 0.54, 0.44), (0.45, 0.72, 0.6), 0.6 * _patches(s.own, 0.25, 64) + 0.4 * _lit(s))
    return _mix(col, patina, 0.92 * green)


def paint_bauxite(s: Surface) -> np.ndarray:
    col = _mix((0.8, 0.805, 0.81), (0.97, 0.972, 0.97), noise.smoothstep(-1.0, 0.1, s.proud))
    col = _mix(col, (0.86, 0.865, 0.87), 0.45 * _patches(s.own, 0.6, 72))
    pits = noise.nearest(s.own * 5 + 9, 73)[1]  # it is a chalk full of small pores
    col = _mix(col, (0.66, 0.665, 0.67), 0.5 * noise.smoothstep(0.26, 0.12, pits) * _patches(s.own, 0.9, 74, 0.4))
    stain = _mix((0.5, 0.28, 0.2), (0.67, 0.4, 0.29), 0.5 * noise.smoothstep(-0.8, 0.4, s.proud) + 0.5 * _patches(s.own, 0.3, 77))
    return _mix(col, stain, 0.9 * _streaks(s, 87))


def _streaks(s: Surface, seed: int) -> np.ndarray:
    """Bands of iron staining through a chunk, 0 to 1, which tell bauxite from silver: beds that all lie one tilted way, each chunk's own, a
    very broad one, two less so and a few thin, some fainter than others, each swelling, pinching out and bleeding into the white."""
    rng = np.random.default_rng([seed, s.chunk])
    lean, a = rng.uniform(0.85, 1.25), rng.uniform(0, 2 * np.pi)
    across = s.own @ np.array([np.sin(lean) * np.cos(a), np.sin(lean) * np.sin(a), np.cos(lean)])
    across = across + 0.24 * noise.fbm(s.own + 9 * s.chunk, 1.1, 2, seed) + 0.035 * noise.fbm(s.own, 0.2, 2, seed + 1)
    # (where, half as wide as, how strong, how seldom broken off)
    beds = [(middle + rng.uniform(-0.12, 0.12), rng.uniform(*wide), strong, 0.4)
            for middle, wide, strong in zip(rng.permutation((-0.5, 0.0, 0.52)), ((0.19, 0.24), (0.09, 0.13), (0.07, 0.1)), (1.0, 0.95, 0.85))]
    beds += [(rng.uniform(-0.9, 0.9), rng.uniform(0.025, 0.045), rng.uniform(0.5, 0.8), 0.0) for _ in range(3)]
    found = np.zeros(len(across))
    for k, (middle, wide, strong, whole) in enumerate(beds):
        there = s.own + 5 * k + 11 * s.chunk
        swell = np.maximum(1 + 1.2 * noise.fbm(there, 0.9, 2, seed + 2), 0.15)
        lasting = noise.smoothstep(-whole - 0.3, -whole + 0.1, noise.fbm(there, 0.9, 1, seed + 3))
        off = np.abs(across - middle) / (wide * swell)
        found = np.maximum(found, (0.8 * noise.smoothstep(1.15, 0.45, off) + 0.2 * noise.smoothstep(2.0, 0.6, off)) * strong * lasting)
    return found


def _crystal(s: Surface, deep, clear, tip, edge) -> np.ndarray:
    """A clear crystal: deep at its root, clearer toward its point, each face its own shade, its edges bright."""
    high = noise.smoothstep(-0.1, 1.7, s.own[:, 2])
    col = _mix(deep, clear, np.clip(0.35 + 0.65 * high + 0.35 * s.tone, 0, 1))
    col = _mix(col, tip, 0.55 * high * np.clip(s.tone, 0, 1))
    col = _mix(col, 0.5 * (np.array(deep) + clear), 0.4 * _patches(s.own + s.tone[:, None] * 5, 0.5, 82))
    return _mix(col, edge, 0.45 * s.bevel)


def paint_uranium(s: Surface) -> np.ndarray:
    return _crystal(s, (0.06, 0.42, 0.13), (0.26, 0.8, 0.26), (0.54, 0.95, 0.46), (0.74, 1.0, 0.64))


GEMS = (  # deep, clear, tip, edge
    ((0.52, 0.03, 0.08), (0.92, 0.13, 0.18), (1.0, 0.45, 0.45), (1.0, 0.66, 0.66)),  # ruby
    ((0.06, 0.16, 0.6), (0.15, 0.42, 0.98), (0.45, 0.7, 1.0), (0.68, 0.84, 1.0)),  # sapphire
    ((0.34, 0.09, 0.5), (0.66, 0.27, 0.88), (0.86, 0.6, 1.0), (0.92, 0.76, 1.0)),  # amethyst
)


def paint_gems(s: Surface) -> np.ndarray:
    return _crystal(s, *GEMS[s.chunk % len(GEMS)])


# --- the minerals ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Ore:
    """A mineral: the shape of a chunk from a seed, its paint, how it shines, and how large and how far out of the rock its chunks stand,
    and how far they turn upright (0 is square to the rock).
    glossy is the share of its flat faces that shine on their own, stain the colour it leaves on the rock round it, and
    facets in how many flat faces a Lumpy chunk is cut (0 is smooth)."""
    shape: Callable[[int], Cut | Lumpy]
    paint: Callable[[Surface], np.ndarray]
    metallic: float
    roughness: float
    size: float = 1.0
    out: float = 0.0
    upright: float = 0.35
    glossy: float = 0.0
    facets: int = 0
    stain: tuple | None = None
    emissive: tuple = field(default=(0.0, 0.0, 0.0))


ORES = {
    "iron": Ore(lambda k: Cut(blocks, k), paint_iron, 0.35, 0.32, size=1.2, out=-0.2, stain=(0.55, 0.36, 0.22)),
    "lead": Ore(lambda k: Cut(cubes, k), paint_lead, 0.1, 0.5, size=1.1, out=-0.05, upright=2.2),
    "silver": Ore(lambda k: Lumpy(Knobs(22, (0.28, 0.42), 0.7, 0.045, 0.74), k), paint_silver, 0.3, 0.22, size=1.15, out=-0.15, facets=320),
    "copper": Ore(lambda k: Lumpy(Knobs(15, (0.34, 0.5), 0.6, 0.06, 0.72), k), paint_copper, 0.2, 0.36, size=1.25, out=-0.15, facets=240),
    "gold": Ore(lambda k: Lumpy(Knobs(8, (0.42, 0.62), 0.5, 0.09, 0.66, (1.1, 0.85, 0.9)), k), paint_gold, 0.35, 0.22, size=1.15, out=-0.2),
    "coal": Ore(lambda k: Cut(lumps, k), paint_coal, 0.0, 0.8, size=1.2, out=-0.15, glossy=0.14),
    "bauxite": Ore(lambda k: Lumpy(Knobs(30, (0.22, 0.36), 0.74, 0.08, 0.84), k), paint_bauxite, 0.0, 0.95, size=1.28, out=-0.15),
    "uranium": Ore(lambda k: Cut(crystals, k), paint_uranium, 0.0, 0.2, size=1.1, out=-0.05, upright=4.0),
    "gems": Ore(lambda k: Cut(crystals, k), paint_gems, 0.0, 0.15, size=1.1, out=-0.05, upright=4.0),
}
