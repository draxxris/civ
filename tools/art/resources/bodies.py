"""Shapes animals are made of: a body lofted along a curved spine, a thin fin or fluke between two edges, and a ribbed
shell valve. All are smooth closed solids whose texture coordinates follow the body, so a skin painted from back to
belly stays on it however the body bends."""
from __future__ import annotations

import math

import numpy as np

from .geometry import Mesh, fewer, finish, merge


def curve(points, count: int) -> np.ndarray:
    """count points evenly spread (by parameter) along a smooth curve through the given ones, of any dimension."""
    p = np.asarray(points, float)
    if p.ndim == 1:
        p = p[:, None]
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, len(p) - 3, count)
    k = np.minimum(t.astype(int), len(p) - 4)
    f = (t - k)[:, None]
    a, b, c, d = p[k], p[k + 1], p[k + 2], p[k + 3]
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def _grid_normals(p: np.ndarray, around: bool) -> np.ndarray:
    """Normals of a grid of points (rows along, columns across), the columns wrapping round when around is set."""
    along = np.gradient(p, axis=0)
    if around:
        ring = p[:, :-1]
        across = np.roll(ring, -1, axis=1) - np.roll(ring, 1, axis=1)
        across = np.concatenate([across, across[:, :1]], axis=1)
    else:
        across = np.gradient(p, axis=1)
    n = np.cross(along, across)
    length = np.linalg.norm(n, axis=2, keepdims=True)
    return n / np.where(length > 1e-12, length, 1)


def _grid(rows: int, columns: int) -> np.ndarray:
    """The triangles of a grid of points, wound so the normal is along x across."""
    k, j = (a.reshape(-1) for a in np.mgrid[0:rows - 1, 0:columns - 1])
    a, b = k * columns + j, (k + 1) * columns + j
    return np.concatenate([np.stack([a, b, b + 1], 1), np.stack([a, b + 1, a + 1], 1)])


def loft(spine, half_width, half_height, side=(0.0, 0.0, 1.0), rows: int = 28, sides: int = 18,
         blunt: float = 0.0) -> Mesh:
    """A body along a spine (points from head to tail), oval in section: half_width toward side, half_height across
    both, each given at even steps along the spine and smoothed. Over its first blunt share the body rounds up to that
    size from a point, as a ball does. Texture v runs from head (0) to tail (1); u runs
    round the body from its back (0) down one flank to the belly (0.5) and up the other."""
    rows, sides = fewer(rows, 3), fewer(sides, 5)
    # Rows crowd toward both ends, so a blunt nose stays round.
    t = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, rows))
    even = np.linspace(0, 1, 200)
    fine = curve(spine, 200)
    s = np.stack([np.interp(t, even, fine[:, k]) for k in range(3)], axis=1)
    w, h = (np.maximum(np.interp(t, even, curve(r, 200)[:, 0]), 0.0) for r in (half_width, half_height))
    if blunt:
        round_ = np.sqrt(np.clip(1 - (1 - np.minimum(t / blunt, 1)) ** 2, 0, 1))
        w, h = w * round_, h * round_
    way = np.gradient(s, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    across = np.asarray(side, float) - way * (way @ np.asarray(side, float))[:, None]
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    up = np.cross(across, way)
    up *= 1 if up[:, 1].sum() >= 0 else -1
    a = np.linspace(0, math.tau, sides + 1)
    p = s[:, None] + up[:, None] * (np.cos(a)[None, :, None] * h[:, None, None]) \
        + across[:, None] * (np.sin(a)[None, :, None] * w[:, None, None])
    n = _grid_normals(p, around=True)
    outward = np.sum(n[1:-1] * (p - s[:, None])[1:-1]) > 0
    n = n if outward else -n
    # The ends close to a point, where the grid has no normal: they face along the spine.
    for end, sign in ((0, -1), (-1, 1)):
        if max(w[end], h[end]) < 1e-6:
            n[end] = way[end] * sign
    tris = _grid(rows, sides + 1)
    uv = np.stack(np.broadcast_arrays(a[None] / math.tau, t[:, None]), axis=2)
    return Mesh(p.reshape(-1, 3), tris if outward else tris[:, ::-1].copy(), n.reshape(-1, 3), uv.reshape(-1, 2).copy())


def tube(points, radii, rows: int = 12, sides: int = 8) -> Mesh:
    """A round limb along a curve through points, its radii given at even steps."""
    p = np.asarray(points, float)
    way = p[-1] - p[0]
    side = np.cross(way, (0.0, 1.0, 0.0))
    if np.linalg.norm(side) < 1e-6 * np.linalg.norm(way) + 1e-12:
        side = np.array([0.0, 0.0, 1.0])
    return loft(p, radii, radii, side=side, rows=rows, sides=sides)


def fin(front, back, thick: float, rows: int = 12, columns: int = 7) -> Mesh:
    """A thin blade between two edges, each a list of points from root to tip: thick through its middle and sharp at
    both edges. Texture u runs from the front edge to the back one and v from root (0) to tip (1)."""
    f, b = curve(front, rows), curve(back, rows)
    c = np.linspace(0, 1, columns)
    flat = f[:, None] * (1 - c)[None, :, None] + b[:, None] * c[None, :, None]
    n = _grid_normals(flat, around=False)
    n = np.where(np.linalg.norm(n, axis=2, keepdims=True) > 0.5, n, n[rows // 2, columns // 2])
    swell = thick * np.sin(np.pi * c)[None, :, None] * np.linspace(1, 0.35, rows)[:, None, None]
    faces = []
    for sign in (1, -1):
        p = flat + n * swell * sign
        tris = _grid(rows, columns)
        # Shaded as nearly flat, with the edges turned out a little so they catch light.
        normal = n * sign
        uv = np.stack(np.broadcast_arrays(c[None], np.linspace(0, 1, rows)[:, None]), axis=2)
        faces.append(Mesh(p.reshape(-1, 3), tris if sign > 0 else tris[:, ::-1].copy(), normal.reshape(-1, 3).copy(),
                          uv.reshape(-1, 2).copy()))
    return merge(faces)


def valve(radius: float, dome: float, ribs: int, rib: float, spread: float = 1.3, long: float = 1.0,
          rows: int = 14, columns: int = 60) -> tuple[Mesh, Mesh]:
    """One valve of a bivalve lying dome up on y = 0, hinged at the origin and fanning out toward +Z: (outside,
    inside). ribs radiate from the hinge, standing rib high, and scallop the lip. Texture u runs across the fan and v
    from the hinge (0) to the lip (1)."""
    a = np.linspace(-1, 1, columns)
    r = np.linspace(0.02, 1, rows)[:, None]
    wave = np.cos(np.pi * ribs * a)[None]
    # The fan's two sides round in toward the hinge.
    reach = radius * (0.72 + 0.28 * np.cos(a * math.pi / 2) ** 0.6)[None] * (1 + rib / radius * 0.7 * wave * r ** 2)
    x, z = reach * r * np.sin(a * spread)[None], reach * r * np.cos(a * spread)[None] * long
    rise = np.sqrt(np.clip(1 - ((r - 0.38) / 0.62) ** 2, 0, 1)) * np.cos(a * math.pi / 2)[None] ** 0.55
    y = dome * rise + rib * wave * r * np.minimum(1, rise * 3)
    outer = np.stack([x, y, z], axis=2)
    inner = np.stack([x * 0.985, y * 0.86, z * 0.985], axis=2)
    inner[-1] = outer[-1]
    uv = np.stack(np.broadcast_arrays((a[None] + 1) / 2, r), axis=2).reshape(-1, 2).copy()
    tris = _grid(rows, columns)
    found = []
    for p, up in ((outer, 1), (inner, -1)):
        flat = p.reshape(-1, 3)
        n = np.cross(flat[tris[:, 1]] - flat[tris[:, 0]], flat[tris[:, 2]] - flat[tris[:, 0]])
        m = finish(Mesh(flat, tris if n[:, 1].sum() * up > 0 else tris[:, ::-1].copy()))
        m.uvs = uv.copy()
        found.append(m)
    return found[0], found[1]


def clam_valve(width: float, deep: float, dome: float, ridges: int, ridge: float, rows: int = 34, columns: int = 32) -> Mesh:
    """One valve of a clam lying dome up on y = 0, an oval width by deep in half extents with its lip toward +Z. It
    grows as a shell does, each growth line the same oval swollen out from the beak near the hinge (-Z), so the dome is
    highest and steepest there and slopes to the lip; ridges growth lines stand ridge high. Texture u runs round the
    oval and v from the beak (0) to the edge (1)."""
    r = np.linspace(0, 1, rows)[:, None]
    a = np.linspace(0, math.tau, columns + 1)[None]
    beak = np.array([0.12 * width, -0.5 * deep])
    x = beak[0] + r * (width * np.cos(a) - beak[0])
    z = beak[1] + r * (deep * np.sin(a) * (1 - 0.1 * np.cos(a)) - beak[1])
    y = dome * (1 - r ** 2.3) ** (1 / 1.9) * np.ones_like(a)
    p = np.stack([x, y, z], axis=2)

    def outward(points: np.ndarray) -> np.ndarray:
        n = _grid_normals(points, around=True)
        n *= 1 if n[..., 1].sum() > 0 else -1
        n[0] = (0.0, 1.0, 0.0)
        return n

    # Each growth line rises slowly and drops sharply to the next.
    saw = (r * ridges) % 1
    p += outward(p) * (ridge * saw ** 1.5 * np.sin(np.pi * np.clip(r, 0.05, 1)) ** 0.5)[..., None]
    n = outward(p)
    tris = _grid(rows, columns + 1)
    flat = p.reshape(-1, 3)
    face = np.cross(flat[tris[:, 1]] - flat[tris[:, 0]], flat[tris[:, 2]] - flat[tris[:, 0]])
    uv = np.stack(np.broadcast_arrays(a / math.tau, r), axis=2).reshape(-1, 2).copy()
    return Mesh(flat, tris if face[:, 1].sum() > 0 else tris[:, ::-1].copy(), n.reshape(-1, 3), uv)
