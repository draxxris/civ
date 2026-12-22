"""Sculpting one continuous body, for the animals: limbs, trunk and head are solids lofted along curves, melted into each
other as clay is (a signed distance field), and the surface where the field is zero is taken as one closed mesh. There is
no seam where a leg joins the body, only a muscle's hollow.

    body = Body()
    body.add(loft(...), blend=0.1)     # joined on, its edge melted over about that distance
    body.carve(loft(...), blend=0.05)  # pressed in
    mesh = body.surface(cell)

A Frame poses what is built in its own space (a head about its skull). The surface is then thinned and painted: see hide.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .bodies import curve
from .geometry import Mesh

# Grid points to a block, and how much of a block's size a field value must exceed for its block to be skipped. Lofts
# overstate the distance to a flat limb, so the margin is wide.
BLOCK, SKIP = 6, 2.2
# Steps along the spine of a ball, and the reach over which a normal is taken, which rounds what is finer.
BALL, ROUND = 3, 0.008


@dataclass(frozen=True)
class Frame:
    """A place and a turn: what is built with +X forward, +Y up in the frame stands in the model at origin, turned by yaw
    (about Y, positive toward +Z), pitch (nose up) and roll (degrees), and scale times its size."""
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0)
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    scale: float = 1.0

    @property
    def axes(self) -> np.ndarray:
        y, p, r = (math.radians(a) for a in (self.yaw, self.pitch, self.roll))
        turn = np.array([[math.cos(y), 0, -math.sin(y)], [0, 1, 0], [math.sin(y), 0, math.cos(y)]])
        nod = np.array([[math.cos(p), -math.sin(p), 0], [math.sin(p), math.cos(p), 0], [0, 0, 1]])
        tip = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
        return turn @ nod @ tip

    def out(self, points) -> np.ndarray:
        """Points of the frame, in the model."""
        return np.asarray(points, float) @ self.axes.T * self.scale + self.origin

    def into(self, points) -> np.ndarray:
        """Points of the model, in the frame."""
        return (np.asarray(points, float) - self.origin) @ self.axes / self.scale


WORLD = Frame()


@dataclass(frozen=True)
class Loft:
    """A solid along a curve: at every step the section is an oval, across wide to either side, up high and down deep,
    squarer as power rises above 2, and narrower above than below as wedge rises above 0. Its ends are round."""
    spine: np.ndarray
    across: np.ndarray
    up: np.ndarray
    down: np.ndarray
    side: np.ndarray
    power: float
    wedge: float
    cap: float

    @property
    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        reach = np.maximum(np.maximum(self.up, self.down), self.across * (1 + abs(self.wedge)))[:, None] * 1.1
        return (self.spine - reach).min(axis=0), (self.spine + reach).max(axis=0)

    def along(self, p: np.ndarray) -> np.ndarray:
        """How far along the spine, in its steps, each point lies: where the point is square to the spine's run. That is found
        on the smooth curve, not on its steps, for they would show as hoops round the limb."""
        s = self.spine
        middle, way = s.mean(axis=0), np.gradient(s, axis=0)
        found = (((s - middle) ** 2).sum(axis=1) - 2 * np.einsum("ij,kj->ik", p - middle, s - middle)).argmin(axis=1).astype(float)
        for _ in range(3):
            place, run = self._at(found, s, way)
            off = np.einsum("ij,ij->i", p - place, run) / np.einsum("ij,ij->i", run, run)
            found = np.clip(found + np.clip(off, -1, 1), 0, len(s) - 1)
        return found

    def _at(self, along: np.ndarray, *values: np.ndarray) -> list[np.ndarray]:
        """Values given at the spine's steps, at places along it, running on without a break in their slope."""
        k = np.floor(along + 0.5).astype(int)
        t = along + 0.5 - k
        near = [np.clip(k + i, 0, len(self.spine) - 1) for i in (-1, 0, 1)]
        share = 0.5 * (1 - t) ** 2, 0.5 + t * (1 - t), 0.5 * t * t
        return [sum(v[i] * (w[:, None] if v.ndim > 1 else w) for i, w in zip(near, share)) for v in values]

    def distance(self, p: np.ndarray) -> np.ndarray:
        place, way, up, down, across = self._at(self.along(p), self.spine, np.gradient(self.spine, axis=0), self.up, self.down, self.across)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        side = self.side - way * (way @ self.side)[:, None]
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        top = np.cross(side, way)
        gap = p - place
        x, y, z = (np.einsum("ij,ij->i", gap, axis) for axis in (side, top, way))
        tall = np.where(y > 0, up, down)
        wide = across * (1 - self.wedge * np.clip(y / tall, -1, 1))
        oval = (np.abs(x / wide) ** self.power + np.abs(y / tall) ** self.power) ** (2 / self.power)
        rho = np.sqrt(oval + (z / (self.cap * np.minimum(wide, tall))) ** 2)
        length = np.linalg.norm(gap, axis=1)
        middle = -np.minimum(wide, tall)
        return np.where(rho > 0.05, np.maximum(length * (1 - 1 / np.maximum(rho, 0.05)), middle), middle)


def loft(spine, across, up, down=None, *, side=(0.0, 0.0, 1.0), power: float = 2.0, wedge: float = 0.0, cap: float = 1.0,
         frame: Frame = WORLD, steps: int = 36) -> Loft:
    """A Loft through the points of spine in a frame, its sizes given at even steps along it. up points to the left of the way from side
    to spine: for a body whose spine runs toward +X with side +Z, the sky."""
    down = up if down is None else down
    even = max(2, steps)
    sizes = [np.maximum(curve(r, even)[:, 0], 1e-3) if len(np.atleast_1d(r)) > 1 else np.full(even, float(np.atleast_1d(r)[0]))
             for r in (across, up, down)]
    return Loft(frame.out(curve(spine, even)), *(size * frame.scale for size in sizes), frame.axes @ np.asarray(side, float), power, wedge, cap)


def ball(centre, size, *, power: float = 2.0, frame: Frame = WORLD) -> Loft:
    """An oval solid of half extents size (along X, Y, Z of the frame)."""
    c, (a, b, w) = np.asarray(centre, float), size
    core = max(a - min(b, w), 1e-3)
    return loft([c - (core, 0, 0), c, c + (core, 0, 0)], w, b, power=power, frame=frame, steps=BALL)


@dataclass
class Body:
    parts: list[tuple[Loft, float, bool]] = field(default_factory=list)

    def add(self, solid: Loft, blend: float) -> "Body":
        self.parts.append((solid, blend, False))
        return self

    def carve(self, solid: Loft, blend: float) -> "Body":
        self.parts.append((solid, blend, True))
        return self

    def join(self, other: "Body") -> "Body":
        """This body with all of another added to it."""
        return Body(self.parts + other.parts)

    def field(self, p: np.ndarray, margin: float = 0.0) -> np.ndarray:
        """The distance to the surface, negative inside: near the surface only, and always of the right sign. margin is
        how far from a part its value must still hold."""
        value = np.full(len(p), 10.0)
        for solid, blend, hollow in self.parts:
            low, high = solid.bounds
            near = np.flatnonzero(np.all((p > low - blend - margin) & (p < high + blend + margin), axis=1))
            if not len(near):
                continue
            here, there = value[near], solid.distance(p[near])
            if hollow:
                here = -here
            joined = np.minimum(here, there) - np.maximum(blend - np.abs(here - there), 0) ** 2 / (4 * blend)
            value[near] = -joined if hollow else joined
        return value

    def grain(self, p: np.ndarray) -> np.ndarray:
        """The way the hair runs at points near the surface: along the limb or lock each belongs to."""
        nearest, way = np.full(len(p), np.inf), np.zeros((len(p), 3))
        way[:, 0] = 1
        for solid, blend, hollow in self.parts:
            # A muscle or a bone under the skin does not turn the hair over it.
            if hollow or len(solid.spine) <= BALL:
                continue
            low, high = solid.bounds
            near = np.flatnonzero(np.all((p > low - blend) & (p < high + blend), axis=1))
            if not len(near):
                continue
            d = solid.distance(p[near])
            closer = d < nearest[near]
            near = near[closer]
            nearest[near] = d[closer]
            way[near], = solid._at(solid.along(p[near]), np.gradient(solid.spine, axis=0))
        return way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)

    def normals(self, p: np.ndarray) -> np.ndarray:
        """The surface's outward normals at points on it."""
        slope = self._slope(p, ROUND)
        return slope / np.maximum(np.linalg.norm(slope, axis=1, keepdims=True), 1e-9)

    def settle(self, p: np.ndarray) -> np.ndarray:
        """Points a little off the surface moved onto it."""
        return self._settle(self._settle(p, 0.03), 0.03)

    def bounds(self, room: float) -> tuple[np.ndarray, np.ndarray]:
        found = [solid.bounds for solid, _, hollow in self.parts if not hollow]
        return np.min([b[0] for b in found], axis=0) - room, np.max([b[1] for b in found], axis=0) + room

    def surface(self, cell: float, *finer) -> Mesh:
        """The body's skin as one closed mesh of even triangles about cell across, its points lying on the surface. Each of
        finer, a (centre, radius), halves the triangles near that place once more, for an eye or a lip."""
        low, high = self.bounds(2 * cell)
        blocks = np.ceil((high - low) / (cell * BLOCK)).astype(int)
        shape = blocks * BLOCK
        size = cell * BLOCK
        corner = np.stack(np.meshgrid(*(np.arange(n) for n in blocks), indexing="ij"), -1).reshape(-1, 3)
        centre = self.field(low + (corner + 0.5) * size, margin=size * SKIP)
        values = np.repeat(np.repeat(np.repeat(centre.reshape(blocks), BLOCK, 0), BLOCK, 1), BLOCK, 2)
        busy = corner[np.abs(centre) < size * SKIP]
        inner = np.stack(np.meshgrid(*(np.arange(BLOCK),) * 3, indexing="ij"), -1).reshape(-1, 3)
        index = (busy[:, None] * BLOCK + inner[None]).reshape(-1, 3)
        for start in range(0, len(index), 400_000):
            some = index[start:start + 400_000]
            values[tuple(some.T)] = self.field(low + some * cell)
        mesh = _net(values, shape)
        mesh.positions = low + mesh.positions * cell
        for _ in range(3):
            mesh.positions = self._settle(mesh.positions, cell)
        for centre, radius in finer:
            whole = len(mesh.positions)
            mesh = _halve(mesh, np.linalg.norm(mesh.positions - centre, axis=1) < radius)
            mesh.positions[whole:] = self._settle(self._settle(mesh.positions[whole:], cell / 2), cell / 2)
        return mesh

    def _settle(self, p: np.ndarray, cell: float) -> np.ndarray:
        """Points moved onto the surface, along the field's slope, by no more than half a cell."""
        value, slope = self.field(p), self._slope(p, cell * 0.25)
        move = value[:, None] * slope / np.maximum(np.einsum("ij,ij->i", slope, slope), 0.05)[:, None]
        far = np.linalg.norm(move, axis=1, keepdims=True)
        return p - move * np.minimum(1, 0.5 * cell / np.maximum(far, 1e-12))

    def _slope(self, p: np.ndarray, h: float) -> np.ndarray:
        return np.stack([(self.field(p + d) - self.field(p - d)) / (2 * h) for d in np.eye(3) * h], 1)


def _halve(mesh: Mesh, near: np.ndarray) -> Mesh:
    """The mesh with every edge between two near points cut in half; the triangles beside stay joined to it."""
    t = mesh.triangles
    ends = np.stack([t, np.roll(t, -1, axis=1)], 2)
    chosen = near[ends].all(axis=2)
    keys = np.sort(ends[chosen], axis=1)
    edges, back = np.unique(keys, axis=0, return_inverse=True)
    middle = np.full(t.shape, -1)
    middle[chosen] = len(mesh.positions) + back.reshape(-1)
    found = [t[~chosen.any(axis=1)]]
    for corners, mids in zip(t[chosen.any(axis=1)], middle[chosen.any(axis=1)]):
        # Turned so that the cut edges come first.
        k = next(k for k in range(3) if mids[k] >= 0 and (mids[k - 1] < 0 or (mids >= 0).all()))
        (a, b, c), (m, n, o) = np.roll(corners, -k), np.roll(mids, -k)
        found.append(np.array([(a, m, o), (m, b, n), (o, n, c), (m, n, o)] if o >= 0 else
                              [(a, m, n), (m, b, n), (a, n, c)] if n >= 0 else [(a, m, c), (m, b, c)]))
    return Mesh(np.concatenate([mesh.positions, mesh.positions[edges].mean(axis=1)]), np.concatenate(found))


def _net(values: np.ndarray, shape) -> Mesh:
    """The zero surface of a grid as a surface net: a vertex in every cell the surface crosses, at the mean of its
    crossings, and a quad round every grid edge it crosses."""
    inside = values < 0
    corners = [np.array(c) for c in np.ndindex(2, 2, 2)]
    cells = tuple(n - 1 for n in shape)

    def corner(array, c):
        return array[c[0]:c[0] + cells[0], c[1]:c[1] + cells[1], c[2]:c[2] + cells[2]]
    count = sum(corner(inside, c).astype(np.int8) for c in corners)
    active = (count > 0) & (count < 8)
    where = np.argwhere(active)
    total, crossings = np.zeros((len(where), 3)), np.zeros(len(where))
    for c in corners:
        for axis in range(3):
            if c[axis]:
                continue
            e = c + np.eye(3, dtype=int)[axis]
            a, b = values[tuple((where + c).T)], values[tuple((where + e).T)]
            cut = (a < 0) != (b < 0)
            t = np.where(cut, a / np.where(cut, a - b, 1), 0)
            total[cut] += (where + c)[cut] + t[cut, None] * np.eye(3)[axis]
            crossings[cut] += 1
    number = np.full(cells, -1)
    number[tuple(where.T)] = np.arange(len(where))
    triangles = []
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        step = np.eye(3, dtype=int)
        lower = tuple(slice(0, -1) if k == axis else slice(None) for k in range(3))
        upper = tuple(slice(1, None) if k == axis else slice(None) for k in range(3))
        cut = np.argwhere(inside[lower] != inside[upper])
        cut = cut[(cut[:, u] > 0) & (cut[:, v] > 0) & (cut[:, u] < cells[u]) & (cut[:, v] < cells[v])]
        ring = [number[tuple((cut - s).T)] for s in (step[u] + step[v], step[v], 0 * step[u], step[u])]
        leaving = inside[tuple(cut.T)]
        quad = np.stack(ring, 1)
        quad[~leaving] = quad[~leaving][:, ::-1]
        triangles += [quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]
    return Mesh(total / crossings[:, None], np.concatenate(triangles))
