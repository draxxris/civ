"""Checks that a built rock holds together: every foot stone leans into something and overlaps it, and the columns of a group touch
along their height, with no open gap between them. Done by sampling points, so a rock that fails is passed over, not repaired."""
from __future__ import annotations

import numpy as np

from .solid import Piece, Solid, faces

GRIP = 0.2  # the least share of a foot stone's volume that must lie inside the pieces already standing
TOUCH = 0.02  # the widest gap, at any height, between a column and the nearest column before it
LEVELS = (0.25, 0.5, 0.75, 0.95)  # the shares of the lower column's height at which touching is checked


def _depth(piece: Piece, points: np.ndarray) -> np.ndarray:
    """Negative inside the piece, positive outside: the largest distance beyond any of its planes."""
    return (points @ piece.normals.T - piece.far).max(axis=1)


def _box(piece: Piece) -> tuple[np.ndarray, np.ndarray]:
    corners = np.vstack([f.corners for f in faces(piece, 0)])
    return corners.min(axis=0), corners.max(axis=0)


def _volume(piece: Piece, n: int = 14) -> np.ndarray:
    """Points spread through the piece."""
    lo, hi = _box(piece)
    grid = np.stack(np.meshgrid(*[np.linspace(a, b, n) for a, b in zip(lo, hi)]), axis=-1).reshape(-1, 3)
    return grid[_depth(piece, grid) <= 0]


def _gap(a: Piece, b: Piece, z: float, n: int = 28) -> float:
    """How far apart the horizontal slices of two pieces are at height z: negative when they overlap."""
    lo, hi = _box(a)
    grid = np.stack(np.meshgrid(np.linspace(lo[0], hi[0], n), np.linspace(lo[1], hi[1], n)), axis=-1).reshape(-1, 2)
    points = np.column_stack([grid, np.full(len(grid), z)])
    inside = points[_depth(a, points) <= 0]
    return float(_depth(b, inside).min()) if len(inside) else np.inf


def holds(solid: Solid) -> bool:
    """True when each foot overlaps the pieces before it enough, and each column touches an earlier one all the way up."""
    pieces = solid.pieces
    for i in range(solid.columns, len(pieces)):
        samples = _volume(pieces[i])
        if len(samples) == 0:
            return False
        held = np.any([_depth(pieces[j], samples) <= 0 for j in range(i)], axis=0)
        if held.mean() < GRIP:
            return False
    for i in range(1, solid.columns):
        top_i = _box(pieces[i])[1][2]
        ok = False
        for j in range(i):
            top = min(top_i, _box(pieces[j])[1][2])
            if all(min(_gap(pieces[i], pieces[j], z * top), _gap(pieces[j], pieces[i], z * top)) <= TOUCH for z in LEVELS):
                ok = True
                break
        if not ok:
            return False
    return True
