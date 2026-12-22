"""Meshes for the resource models: smooth-shaded solids built as numpy arrays, shaped by noise and cut planes.

A Mesh is shared vertices (positions, normals) and outward-wound triangles in a part's own space, +Y up, its foot at
y = 0. Shaping happens on shared vertices so the surface stays smooth; texture coordinates come last (box_uvs), when
each triangle takes the planar projection its face is closest to and vertices on a seam are split.
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, field

import numpy as np

from .noise import fbm


@dataclass
class Mesh:
    positions: np.ndarray
    triangles: np.ndarray
    normals: np.ndarray | None = None
    uvs: np.ndarray | None = None
    # Per-vertex shade (baked occlusion and tint), multiplied into the material's colour by the renderer.
    shade: np.ndarray | None = None
    # Per-vertex tangents (N x 3), the way the normal map's x runs, for a mesh with its own texture coordinates; its y runs
    # along normal x tangent.
    tangents: np.ndarray | None = None
    extra: dict = field(default_factory=dict)

    def copy(self) -> "Mesh":
        return Mesh(self.positions.copy(), self.triangles.copy(),
                    None if self.normals is None else self.normals.copy(),
                    None if self.uvs is None else self.uvs.copy(),
                    None if self.shade is None else self.shade.copy(),
                    None if self.tangents is None else self.tangents.copy())

    def transformed(self, matrix: np.ndarray, offset=(0.0, 0.0, 0.0)) -> "Mesh":
        """The mesh moved by a 3x3 matrix, then an offset. Normals follow the inverse transpose."""
        out = self.copy()
        out.positions = self.positions @ matrix.T + np.asarray(offset, float)
        if self.normals is not None:
            n = self.normals @ np.linalg.inv(matrix)
            out.normals = n / np.linalg.norm(n, axis=1, keepdims=True)
        if self.tangents is not None:
            t = self.tangents @ matrix.T
            out.tangents = t / np.linalg.norm(t, axis=1, keepdims=True)
        if np.linalg.det(matrix) < 0:
            out.triangles = out.triangles[:, ::-1].copy()
        return out


def merge(meshes: list[Mesh]) -> Mesh:
    """One mesh of several, each keeping its normals (computed where missing) and its shade: unshaded meshes take
    full shade beside shaded ones, and a merge of unshaded meshes stays unshaded, for the occlusion bake."""
    positions, triangles, normals, shades, uvs = [], [], [], [], []
    base = 0
    for m in meshes:
        positions.append(m.positions)
        triangles.append(m.triangles + base)
        normals.append(m.normals if m.normals is not None else vertex_normals(m.positions, m.triangles))
        shades.append(m.shade if m.shade is not None else np.ones(len(m.positions)))
        if uvs is not None:
            uvs = uvs + [m.uvs] if m.uvs is not None else None
        base += len(m.positions)
    shaded = any(m.shade is not None for m in meshes)
    return Mesh(np.concatenate(positions), np.concatenate(triangles), np.concatenate(normals),
                np.concatenate(uvs) if uvs else None, np.concatenate(shades) if shaded else None,
                np.concatenate([m.tangents for m in meshes]) if all(m.tangents is not None for m in meshes) else None)


def vertex_normals(positions: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    """Area-weighted smooth normals; straight up where the faces round a vertex cancel out (or it has none)."""
    a, b, c = (positions[triangles[:, k]] for k in range(3))
    face = np.cross(b - a, c - a)
    normals = np.zeros_like(positions)
    for k in range(3):
        np.add.at(normals, triangles[:, k], face)
    length = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.where(length > 1e-12, normals / np.where(length > 1e-12, length, 1), np.array([0.0, 1.0, 0.0]))
    return normals


# The share of their full detail that shapes are built with: less inside coarse().
_detail = 1.0


@contextmanager
def coarse(share: float):
    """Build shapes (turned solids, limbs, leaves, lumps) with share of their rows and sides: the same plant with fewer
    triangles, for one drawn small and many times over (rows.py)."""
    global _detail
    before, _detail = _detail, share
    try:
        yield
    finally:
        _detail = before


def fewer(count: int, least: int) -> int:
    """A count of rows or sides at the detail in force, never under least (nor raised to it)."""
    return min(count, max(least, round(count * _detail)))


_SPHERES: dict[int, tuple[np.ndarray, np.ndarray]] = {}


def icosphere(subdivisions: int) -> tuple[np.ndarray, np.ndarray]:
    """A unit icosphere: (points, triangles), wound outward."""
    if subdivisions in _SPHERES:
        return _SPHERES[subdivisions]
    t = (1 + 5 ** 0.5) / 2
    points = [np.array(p, float) for p in ((-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
                                           (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1))]
    points = [p / np.linalg.norm(p) for p in points]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
             (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
             (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(subdivisions):
        middle: dict = {}

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in middle:
                p = points[a] + points[b]
                points.append(p / np.linalg.norm(p))
                middle[key] = len(points) - 1
            return middle[key]

        split = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            split += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = split
    _SPHERES[subdivisions] = (np.array(points), np.array(faces))
    return _SPHERES[subdivisions]


def blob(size, seed: int, *, subdivisions: int = 3, lumps: float = 0.18, scale: float = 1.6) -> Mesh:
    """A noise-displaced sphere of size (x, y, z) half extents, centred on the origin."""
    points, faces = icosphere(fewer(subdivisions, 1))
    rng = np.random.default_rng(seed)
    shift = rng.uniform(-50, 50, 3)
    n = fbm(points * scale + shift, octaves=4)
    p = points * (1 + lumps * (n - 0.5) * 2)[:, None] * np.asarray(size, float)
    return Mesh(p, faces.copy())


def cuboid(size) -> Mesh:
    """A box of size (x, y, z) half extents centred on the origin, with hard edges: each face its own four vertices
    and flat normal (a crystal's cube)."""
    sx, sy, sz = size
    positions, normals, triangles = [], [], []
    for axis in range(3):
        for sign in (-1.0, 1.0):
            n = np.zeros(3)
            n[axis] = sign
            u, v = np.eye(3)[(axis + 1) % 3], np.eye(3)[(axis + 2) % 3]
            if np.cross(u, v) @ n < 0:
                u, v = v, u
            base = len(positions)
            for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                positions.append((n + u * du + v * dv) * (sx, sy, sz))
                normals.append(n)
            triangles += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return Mesh(np.array(positions, float), np.array(triangles), np.array(normals, float))


def chisel(mesh: Mesh, seed: int, cuts: int, depth: float = 0.25, *, upward: float = 0.0) -> Mesh:
    """Shave the solid with random planes, each cutting off the cap beyond depth of its reach in that direction, so
    the rock breaks into flat faces with rounded edges once normals are smoothed. upward biases the cut directions
    toward the sky (a weathered top); cuts never face down, where the rock meets the ground."""
    rng = np.random.default_rng(seed)
    p = mesh.positions.copy()
    for _ in range(cuts):
        d = rng.normal(size=3)
        d[1] = abs(d[1]) * (1 - upward) + upward + 0.15
        d /= np.linalg.norm(d)
        reach = (p @ d).max()
        plane = reach * (1 - depth * rng.uniform(0.5, 1.0))
        over = p @ d - plane
        p -= np.maximum(over, 0)[:, None] * d
    out = mesh.copy()
    out.positions = p
    return out


def seat(mesh: Mesh, bury: float = 0.0, foot: float = 0.0) -> Mesh:
    """Stand the mesh on y = 0 with bury of its height below ground, then drop what lies below ground a further foot
    deep: the renderer seats a part on the ground under its origin, so on a hillside the downhill side of a wide rock
    would otherwise show a gap under it."""
    out = mesh.copy()
    p = out.positions
    low, high = p[:, 1].min(), p[:, 1].max()
    p[:, 1] -= low + bury * (high - low)
    if foot:
        under = p[:, 1] < 0
        p[under, 1] -= foot * np.minimum(1, -p[under, 1] / 0.008)
    return out


def tilt(mesh: Mesh, pitch: float, yaw: float) -> Mesh:
    """Lean the mesh by pitch (radians, about X) and turn it by yaw (about Y)."""
    cp, sp, cy, sy = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    return mesh.transformed(ry @ rx)


def finish(mesh: Mesh) -> Mesh:
    out = mesh.copy()
    out.normals = vertex_normals(out.positions, out.triangles)
    return out


def box_uvs(mesh: Mesh, tile: float) -> Mesh:
    """Planar texture coordinates, world units over tile, each triangle projected along the axis its face is closest
    to; vertices shared by triangles of different projections are split, so each keeps one coordinate."""
    p, t = mesh.positions, mesh.triangles
    a, b, c = (p[t[:, k]] for k in range(3))
    face = np.cross(b - a, c - a)
    axis = np.argmax(np.abs(face), axis=1)
    keys: dict[tuple[int, int], int] = {}
    order, new_tris = [], np.empty_like(t)
    for i, tri in enumerate(t):
        for k, v in enumerate(tri):
            key = (int(v), int(axis[i]))
            if key not in keys:
                keys[key] = len(order)
                order.append(key)
            new_tris[i, k] = keys[key]
    src = np.array([v for v, _ in order])
    ax = np.array([a_ for _, a_ in order])
    pos = p[src]
    u = np.where(ax == 0, pos[:, 2], pos[:, 0])
    v = np.where(ax == 1, pos[:, 2], pos[:, 1])
    out = Mesh(pos, new_tris, None if mesh.normals is None else mesh.normals[src],
               np.stack([u / tile, -v / tile], axis=1), None if mesh.shade is None else mesh.shade[src])
    return out


def band(mesh: Mesh, normal, offset: float, width: float, lift: float, seed: int, wobble: float = 0.3) -> Mesh | None:
    """A vein: the triangles of a smoothed solid that lie within width of a wavering plane, copied and lifted off the
    surface along the normals, so it follows the rock like a seam of ore standing proud of it."""
    if mesh.normals is None:
        mesh = finish(mesh)
    n = np.asarray(normal, float)
    n /= np.linalg.norm(n)
    p = mesh.positions
    rng = np.random.default_rng(seed)
    warp = (fbm(p * 18 + rng.uniform(-40, 40, 3), octaves=2) - 0.5) * wobble * width * 6
    d = p @ n - offset + warp
    keep = np.all(np.abs(d[mesh.triangles]) < width, axis=1)
    if not keep.any():
        return None
    used = np.unique(mesh.triangles[keep])
    remap = -np.ones(len(p), int)
    remap[used] = np.arange(len(used))
    # Thicker in the middle of the seam than at its edges.
    swell = lift * (1.2 - 0.7 * np.clip(np.abs(d[used]) / width, 0, 1))
    pos = p[used] + mesh.normals[used] * swell[:, None]
    return Mesh(pos, remap[mesh.triangles[keep]], mesh.normals[used].copy())


def prism(radius: float, length: float, sides: int = 6, tip: float = 0.35, taper: float = 0.9) -> Mesh:
    """A crystal: a prism along +Y from its base at the origin, closed below and pointed at the top (tip: share of
    the length in the point). Hard edges: each face has its own vertices."""
    ring = [np.array([math.cos(math.tau * k / sides) * radius, 0, math.sin(math.tau * k / sides) * radius])
            for k in range(sides)]
    body = length * (1 - tip)
    top = [r * taper + np.array([0, body, 0]) for r in ring]
    apex = np.array([0, length, 0.0])
    floor = np.array([0, 0, 0.0])
    quads, tris = [], []
    for k in range(sides):
        j = (k + 1) % sides
        quads.append((ring[k], ring[j], top[j], top[k]))
        tris.append((top[k], top[j], apex))
        tris.append((ring[j], ring[k], floor))
    positions, triangles = [], []
    for q in quads:
        base = len(positions)
        positions += list(q)
        triangles += [(base, base + 2, base + 1), (base, base + 3, base + 2)]
    for tri in tris:
        base = len(positions)
        positions += list(tri)
        triangles.append((base, base + 2, base + 1))
    m = Mesh(np.array(positions), np.array(triangles))
    # Facets read as crystal: flat normals per face.
    a, b, c = (m.positions[m.triangles[:, k]] for k in range(3))
    face = np.cross(b - a, c - a)
    face /= np.linalg.norm(face, axis=1, keepdims=True)
    normals = np.zeros_like(m.positions)
    for k in range(3):
        normals[m.triangles[:, k]] = face
    m.normals = normals
    return m


def orient(mesh: Mesh, direction, spin: float = 0.0) -> Mesh:
    """Turn a mesh built along +Y to point along direction, spun about its own axis first."""
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    cs, sn = math.cos(spin), math.sin(spin)
    spin_m = np.array([[cs, 0, sn], [0, 1, 0], [-sn, 0, cs]])
    y = np.array([0, 1.0, 0])
    v = np.cross(y, d)
    c = float(y @ d)
    if np.linalg.norm(v) < 1e-9:
        rot = np.eye(3) if c > 0 else np.diag([1, -1, -1.0])
    else:
        vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        rot = np.eye(3) + vx + vx @ vx * (1 / (1 + c))
    return mesh.transformed(rot @ spin_m)


def cards(quads: list[tuple], tile=(0.0, 0.0, 1.0, 1.0), lit=(0.0, 1.0, 0.0)) -> Mesh:
    """Upright alpha-cut cards, each quad (centre x, z, width, height, yaw[, lean]) standing on y = 0 and leaning lean
    radians off the vertical. Each card is written twice, once per winding, rather than double-sided: every face takes
    the normal lit (straight up by default), as a crop seen from above is lit, so a card is as bright from behind as
    from in front, where a double-sided card's back would take its normal reversed and go dark. The texture's top
    (v = 0) is the card's top. Shade runs from dark at the foot to full at the top."""
    u0, v0, u1, v1 = tile
    positions, uvs, triangles = [], [], []
    for quad in quads:
        x, z, width, height, yaw = quad[:5]
        lean = quad[5] if len(quad) > 5 else 0.0
        along = np.array([math.cos(yaw), 0.0, math.sin(yaw)]) * width / 2
        up = np.array([-math.sin(yaw) * math.sin(lean), math.cos(lean), math.cos(yaw) * math.sin(lean)]) * height
        foot = np.array([x, 0.0, z])
        base = len(positions)
        positions += [foot - along, foot + along, foot + along + up, foot - along + up]
        uvs += [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        triangles += [(base, base + 1, base + 2), (base, base + 2, base + 3),
                      (base, base + 2, base + 1), (base, base + 3, base + 2)]
    p = np.array(positions, float)
    n = np.tile(np.asarray(lit, float) / np.linalg.norm(lit), (len(p), 1))
    top = p[:, 1].max() or 1.0
    return Mesh(p, np.array(triangles), n, np.array(uvs, float), 0.55 + 0.45 * np.clip(p[:, 1] / top, 0, 1))


def turned(profile: list[tuple[float, float]], sides: int = 16) -> Mesh:
    """A smooth solid spun round +Y from (radius, height) pairs, foot up, that may close to a point at either end.
    Normals come from the profile's slope, so neither the seam nor the ends show. Texture u runs once round it and v
    from its top (0) to its foot (1), by the row."""
    rows, sides = len(profile), fewer(sides, 5)
    curve = np.array(profile, float)
    slope = np.gradient(curve, axis=0)
    positions, normals, uvs, triangles = [], [], [], []
    for k in range(sides + 1):
        c, s = math.cos(math.tau * k / sides), math.sin(math.tau * k / sides)
        for j, ((r, y), (dr, dy)) in enumerate(zip(curve, slope)):
            n = np.array([c * dy, -dr, s * dy])
            positions.append((c * r, y, s * r))
            normals.append(n / (np.linalg.norm(n) or 1.0))
            uvs.append((k / sides, 1 - j / (rows - 1)))
    for k in range(sides):
        for j in range(rows - 1):
            a, b = k * rows + j, (k + 1) * rows + j
            triangles += [(a, a + 1, b + 1), (a, b + 1, b)]
    return Mesh(np.array(positions, float), np.array(triangles), np.array(normals, float), np.array(uvs, float))


def lathe(profile: list[tuple[float, float]], sides: int = 16, close: bool = True) -> Mesh:
    """A turned solid (a jar, a barrel): profile is (radius, height) pairs from the foot up, spun round +Y. Texture
    u runs once round it and v up the profile; the top is closed with a cap when close is set."""
    rows, sides = len(profile), fewer(sides, 5)
    positions, uvs, triangles = [], [], []
    for k in range(sides + 1):
        a = math.tau * k / sides
        for j, (r, y) in enumerate(profile):
            positions.append((math.cos(a) * r, y, math.sin(a) * r))
            uvs.append((k / sides, 1 - j / (rows - 1)))
    for k in range(sides):
        for j in range(rows - 1):
            a, b = k * rows + j, (k + 1) * rows + j
            triangles += [(a, a + 1, b + 1), (a, b + 1, b)]
    if close:
        centre = len(positions)
        positions.append((0.0, profile[-1][1], 0.0))
        uvs.append((0.5, 0.0))
        for k in range(sides):
            triangles.append((centre, (k + 1) * rows + rows - 1, k * rows + rows - 1))
    m = finish(Mesh(np.array(positions, float), np.array(triangles)))
    m.uvs = np.array(uvs, float)
    return m
