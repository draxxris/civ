"""Lays the faces of a set of rocks out in one atlas, and bakes onto it, for every texel, the normal of the finished surface in the
face's own frame and the measures a material paints from. Everything is evaluated from the rock's field at the texel's place, so the
result is exact at any resolution, needs no ray casting, and is the same on every run."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .field import Field
from .solid import Polygon, Solid, low_polygons, unit

MARGIN = 3  # texels of each island that lie beyond its face, the same surface continued, so filtering never meets another island


@dataclass
class Island:
    """One face of a rock: the polygons of the low mesh that lie in one plane of one piece (a face is split where another piece stands
    against it), sharing one frame so the paint runs on across the joins."""
    rock: int
    polygons: list[Polygon]
    t: np.ndarray
    b: np.ndarray
    origin: np.ndarray  # the face's point at u = v = 0
    flats: list[np.ndarray]  # corners of each polygon in the face's own (u, v)
    box: tuple = (0, 0)  # lower left texel of the island's box once placed

    @property
    def flat(self) -> np.ndarray:
        return np.vstack(self.flats)


@dataclass
class Maps:
    """Everything baked, per texel of an atlas of size x size; rock is 255 where nothing lies."""
    size: int
    density: float
    rock: np.ndarray
    normal: np.ndarray  # tangent space, 0..1, OpenGL convention
    position: np.ndarray
    bevel: np.ndarray  # 0..1, how much of the surface there is a bevel strip
    occlusion: np.ndarray
    tone: np.ndarray  # -1..1, the random tone of the face
    nz: np.ndarray  # the finished surface's normal, up
    piece: np.ndarray  # which piece of its rock the point lies on
    world: np.ndarray  # the finished surface's normal
    along: np.ndarray  # the way u runs on the face
    up: np.ndarray  # the way v runs on the face
    meshes: list  # per rock: (corners (n,3), uv (n,2), triangles (m,3)) of the low mesh, and its normals (n,3) where it is not flat-faced
    breaks: np.ndarray | None = None  # for glass whose shape has its scars: the way out from the blow (3), how far out (about 0..1), the scar's tone


def _frame(n: np.ndarray):
    up = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.95 else np.array([0.0, 1.0, 0.0])
    b = unit(up - (up @ n) * n)  # upright faces have the sky toward +v, so a painting of the atlas reads the right way up
    return np.cross(b, n), b


def islands(solids: list[Solid]) -> list[Island]:
    out = []
    for r, solid in enumerate(solids):
        groups: dict = {}
        for polygon in low_polygons(solid):
            groups.setdefault((polygon.piece, polygon.plane), []).append(polygon)
        for polygons in groups.values():
            t, b = _frame(polygons[0].normal)
            origin = polygons[0].corners[0]
            out.append(Island(r, polygons, t, b, origin, [np.stack([(p.corners - origin) @ t, (p.corners - origin) @ b], axis=1) for p in polygons]))
    return out


EDGE_HOLD = 0.004  # how far inside a face's edge its border texels are sampled, a little more than the softening of the edge


def _pack(items: list[Island], size: int, density: float) -> bool:
    """Shelf packing, tallest first; sets each island's box and says whether they all fit."""
    order = sorted(items, key=lambda i: -(np.ptp(i.flat[:, 1])))
    x = y = row = 0
    for i in order:
        w = int(np.ceil(np.ptp(i.flat[:, 0]) * density)) + 2 * MARGIN + 1
        h = int(np.ceil(np.ptp(i.flat[:, 1]) * density)) + 2 * MARGIN + 1
        if x + w > size:
            x, y, row = 0, y + row, 0
        if y + h > size or w > size:
            return False
        i.box = (x, y)
        x, row = x + w, max(row, h)
    return True


def layout(items: list[Island], size: int) -> float:
    """The texels per unit length at which the islands just fit the atlas."""
    lo, hi = 20.0, 2000.0
    for _ in range(18):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _pack(items, size, mid) else (lo, mid)
    _pack(items, size, lo)
    return lo


def uvs(island: Island, flat: np.ndarray, density: float, size: int) -> np.ndarray:
    lo = island.flat.min(axis=0)
    return (np.array(island.box) + MARGIN + (flat - lo) * density) / size


def _inward(flat: np.ndarray) -> np.ndarray:
    """Unit vectors pointing into a convex polygon from each of its edges."""
    ends = np.roll(flat, -1, axis=0)
    inward = np.stack([-(ends - flat)[:, 1], (ends - flat)[:, 0]], axis=1)
    return inward / np.linalg.norm(inward, axis=1, keepdims=True)


def _depths(q: np.ndarray, edges: list) -> np.ndarray:
    """(n, polygons): how far inside the polygon each point lies (negative outside), the least over its edges."""
    return np.stack([((q[:, None, :] - flat) * inward).sum(2).min(axis=1) for flat, inward in edges], axis=1)


def _hold(q: np.ndarray, edges: list) -> np.ndarray:
    """Points on or just beyond the outline of the face, moved to a hair inside the nearest polygon, so the face's border texels never
    take another face's surface. Points well inside the face, or along a join between two of its polygons, stay where they are."""
    step = np.array([[EDGE_HOLD, 0], [-EDGE_HOLD, 0], [0, EDGE_HOLD], [0, -EDGE_HOLD]])
    near = ~np.all([_depths(q + d, edges).max(axis=1) >= 0 for d in step], axis=0)
    q = q.copy()
    for _ in range(2):
        nearest = _depths(q, edges).argmax(axis=1)
        for k, (flat, inward) in enumerate(edges):
            rows = near & (nearest == k)
            depth = ((q[rows][:, None, :] - flat) * inward).sum(2)
            q[rows] += (inward * np.clip(EDGE_HOLD - depth, 0, None)[:, :, None]).sum(axis=1)
    return q


def bake(solids: list[Solid], size: int = 2048) -> Maps:
    items = islands(solids)
    density = layout(items, size)
    fields = [Field(s) for s in solids]
    maps = Maps(size, density, np.full((size, size), 255, np.uint8), np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32),
                *[np.zeros((size, size), np.float32) for _ in range(4)], np.zeros((size, size), np.uint8),
                *[np.zeros((size, size, 3), np.float32) for _ in range(3)], [])
    maps.normal[..., 2] = 1.0
    texels = {r: [] for r in range(len(solids))}  # per rock: (x, y, point, island)
    for k, island in enumerate(items):
        lo = island.flat.min(axis=0)
        w = int(np.ceil(np.ptp(island.flat[:, 0]) * density)) + 2 * MARGIN + 1
        h = int(np.ceil(np.ptp(island.flat[:, 1]) * density)) + 2 * MARGIN + 1
        gx, gy = np.meshgrid(np.arange(w), np.arange(h))
        q = (np.stack([gx, gy], axis=-1).reshape(-1, 2) + 0.5 - MARGIN) / density + lo
        edges = [(flat, _inward(flat)) for flat in island.flats]
        inside = _depths(q, edges).max(axis=1) >= -(MARGIN - 0.5) / density
        q = _hold(q, edges)
        x = gx.reshape(-1)[inside] + island.box[0]
        y = gy.reshape(-1)[inside] + island.box[1]
        point = island.origin + q[inside, :1] * island.t + q[inside, 1:] * island.b
        texels[island.rock].append((x, y, point, np.full(len(x), k)))
        maps.rock[y, x] = island.rock
    for r, field in enumerate(fields):
        x, y, point, k = (np.concatenate(c) for c in zip(*texels[r]))
        for lo in range(0, len(x), 120_000):
            s = slice(lo, lo + 120_000)
            _bake_chunk(maps, field, x[s], y[s], point[s], k[s], items)
    for r, solid in enumerate(solids):
        mine = [i for i in items if i.rock == r]
        corners, uv, tris = [], [], []
        for i in mine:
            for polygon, flat in zip(i.polygons, i.flats):
                base = len(corners)
                corners += list(polygon.corners)
                uv += list(uvs(i, flat, density, size))
                tris += [(base, base + j, base + j + 1) for j in range(1, len(polygon.corners) - 1)]
        maps.meshes.append((np.array(corners), np.array(uv), np.array(tris)))
    return maps


def _bake_chunk(maps: Maps, field: Field, x, y, point, k, items) -> None:
    p, n, tone, piece, _ = field.project(point.copy())
    t = np.array([items[i].t for i in k])
    b = np.array([items[i].b for i in k])
    low = np.array([items[i].polygons[0].normal for i in k])
    maps.normal[y, x] = np.stack([(n * t).sum(1), (n * b).sum(1), (n * low).sum(1)], axis=1) * 0.5 + 0.5
    maps.position[y, x] = p
    maps.occlusion[y, x] = field.occlusion(p, n)
    maps.piece[y, x] = piece.argmax(axis=1)
    maps.tone[y, x], maps.bevel[y, x] = tone[:, 0], tone[:, 1]
    maps.nz[y, x] = n[:, 2]
    maps.world[y, x] = n
    maps.along[y, x], maps.up[y, x] = t, b
