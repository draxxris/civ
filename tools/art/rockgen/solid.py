"""A rock as a solid: convex pieces given by the planes that bound them, joined and cut, and the low mesh that is left of their faces."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

EPS = 1e-7
HELD = 0.02  # how deep in the solid that holds it a face lies that is not built
FLOOR = 0.03  # the lowest plane lies this far under the ground, so a rock sits slightly in the soil


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


@dataclass
class Piece:
    """What lies on the inner side of every plane: normals (m, 3) pointing out and far (m), the distance of each plane from the origin
    along its normal. floor is the index of the plane that lies on the ground (its face is never built), or -1; bevel marks the planes that
    are narrow chamfers on edges."""
    normals: np.ndarray
    far: np.ndarray
    floor: int = -1
    bevel: np.ndarray | None = None

    def __post_init__(self):
        self.normals, self.far = unit(self.normals), np.asarray(self.far, dtype=float)
        self.bevel = np.zeros(len(self.far), bool) if self.bevel is None else np.asarray(self.bevel, bool)


@dataclass
class Solid:
    pieces: list[Piece]
    edge: float = 0.0008  # how far the edges between planes soften: hardly at all, so faces stay flat up to their edges
    seed: int = 0
    tooled: bool = False  # the vertical faces carry faint tool marks
    columns: int = 1  # how many of the first pieces are the main bodies; the rest are feet that must hold on to something
    held: list[Piece] = field(default_factory=list)  # pieces of another solid it is stuck in: no face that lies wholly inside one is built


@dataclass
class Polygon:
    """A convex flat face of the low mesh: corners (m, 3) in order seen from outside, its outward normal, and where it comes from."""
    corners: np.ndarray
    normal: np.ndarray
    piece: int
    plane: int

    @property
    def area(self) -> float:
        c = self.corners
        return float(np.linalg.norm(np.cross(c[1:-1] - c[0], c[2:] - c[0]), axis=1).sum() / 2)


def _clip(corners: np.ndarray, n: np.ndarray, far: float, sign: float):
    """The part of a convex polygon on one side of a plane: outside it (n @ q > far) for sign 1, inside for -1; None when nothing is left."""
    d = sign * (corners @ n - far)
    out = []
    for k in range(len(corners)):
        q, r = corners[k], corners[(k + 1) % len(corners)]
        a, b = d[k], d[(k + 1) % len(corners)]
        if a >= 0:
            out.append(q)
        if (a > 0 and b < 0) or (a < 0 and b > 0):
            out.append(q + (r - q) * (a / (a - b)))
    if len(out) < 3:
        return None
    out = np.array(out)
    return out if np.linalg.norm(np.cross(out[1:-1] - out[0], out[2:] - out[0]), axis=1).sum() > 1e-9 else None


def _split(corners: np.ndarray, n: np.ndarray, far: float):
    """The parts of a convex polygon outside a plane and inside it."""
    return _clip(corners, n, far, 1.0), _clip(corners, n, far, -1.0)


def _order(points: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Points of a convex polygon in a plane, in order round it seen from along n."""
    mid = points.mean(axis=0)
    side = unit(np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0)))
    up = np.cross(n, side)
    ang = np.arctan2((points - mid) @ up, (points - mid) @ side)
    return points[np.argsort(ang, kind="stable")]


def faces(piece: Piece, index: int) -> list[Polygon]:
    """The polygons that bound a convex piece."""
    out = []
    reach = 8.0
    for i, (n, d) in enumerate(zip(piece.normals, piece.far)):
        side = unit(np.cross(n, (0, 1, 0) if abs(n[1]) < 0.9 else (1, 0, 0)))
        up = np.cross(n, side)
        face = np.array([n * d + (side * a + up * b) * reach for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for j, (m, e) in enumerate(zip(piece.normals, piece.far)):
            if j != i and face is not None:
                _, face = _split(face, m, e)
        if face is not None and len(face) >= 3:
            out.append(Polygon(_order(face, n), n, index, i))
    return out


def _outside(polygon: Polygon, other: Piece) -> list[np.ndarray]:
    """The parts of a polygon that lie outside a convex piece."""
    parts, rest = [], polygon.corners
    if any((rest @ n - d).min() >= 0 for n, d in zip(other.normals, other.far)):
        return [rest]  # wholly beyond one plane of the piece
    for n, d in zip(other.normals, other.far):
        out, rest = _split(rest, n, d)
        if out is not None:
            parts.append(out)
        if rest is None:
            return parts
    return parts  # what remained lies inside the piece


def low_polygons(solid: Solid, min_area: float = 4e-5) -> list[Polygon]:
    """The faces of the low mesh: every face of every piece that lies outside the others, and no face under the ground. Fragments of
    one face come out as separate polygons."""
    result = []
    for i, piece in enumerate(solid.pieces):
        for polygon in faces(piece, i):
            if polygon.plane == piece.floor:
                continue
            parts = [polygon.corners]
            for j, other in enumerate(solid.pieces):
                if j == i:
                    continue
                parts = [q for part in parts for q in _outside(Polygon(part, polygon.normal, i, polygon.plane), other)]
            result += [Polygon(_order(q, polygon.normal), polygon.normal, i, polygon.plane) for q in parts]
    return [p for p in result if p.area > min_area and not any((p.corners @ other.normals.T < other.far - HELD).all() for other in solid.held)]
