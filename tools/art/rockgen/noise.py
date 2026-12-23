"""Seeded lattice noise in three dimensions, the same on every run and machine."""
from __future__ import annotations

import numpy as np


def _lattice(i: np.ndarray, seed: int) -> np.ndarray:
    """A number in 0..1 for each row of whole numbers."""
    h = i.astype(np.int64).astype(np.uint64) & np.uint64(0xFFFFFFFF)
    x = (h[..., 0] * np.uint64(73856093)) ^ (h[..., 1] * np.uint64(19349663)) ^ (h[..., 2] * np.uint64(83492791)) ^ np.uint64(seed * 2654435761 & 0xFFFFFFFF)
    x = (x ^ (x >> np.uint64(13))) * np.uint64(0x5BD1E995) & np.uint64(0xFFFFFFFF)
    x = (x ^ (x >> np.uint64(15))) * np.uint64(0x2C1B3C6D) & np.uint64(0xFFFFFFFF)
    x ^= x >> np.uint64(12)
    return x.astype(np.float64) / 4294967296.0


def nearest(p: np.ndarray, seed: int = 0, blend: float = 0.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points strewn through space, one in each unit cell: for each row of p, the way from the nearest one, how far it is, and a number
    in 0..1 of that point's own, which runs over into the next point's within blend of the border between them."""
    cell = np.floor(p)
    away, first, own = np.zeros_like(p), np.full(len(p), np.inf), np.zeros(len(p))
    second, other = first.copy(), own.copy()
    for step in np.ndindex(3, 3, 3):
        there = cell + np.array(step) - 1
        way = p - there - np.stack([_lattice(there, seed + k) for k in range(3)], axis=1)
        far = np.linalg.norm(way, axis=1)
        mine = _lattice(there, seed + 3)
        closer = far < first
        next_ = ~closer & (far < second)
        second[closer], other[closer] = first[closer], own[closer]
        second[next_], other[next_] = far[next_], mine[next_]
        away[closer], first[closer], own[closer] = way[closer], far[closer], mine[closer]
    if blend:
        own += (other - own) * 0.5 * (1 - smoothstep(0.0, blend, second - first))
    return away, first, own


def value(p: np.ndarray, seed: int = 0) -> np.ndarray:
    """Smooth noise from -1 to 1 whose swells are about 1 across, at each row of p (n, 3)."""
    cell = np.floor(p)
    f = p - cell
    f = f * f * (3 - 2 * f)
    out = 0.0
    for corner in range(8):
        step = np.array([(corner >> k) & 1 for k in range(3)])
        weight = np.prod(np.where(step, f, 1 - f), axis=1)
        out = out + weight * _lattice(cell + step, seed)
    return out * 2 - 1


def fbm(p: np.ndarray, size: float, octaves: int = 3, seed: int = 0) -> np.ndarray:
    """Noise from about -1 to 1 whose largest swells are size across, finer ones adding half as much each time."""
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * value(p * (2 ** o / size), seed + 17 * o)
        norm += amp
        amp *= 0.5
    return total / norm


def smoothstep(lo: float, hi: float, v):
    t = np.clip((v - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def unit_axes(seed: int):
    """A random direction and two more that are perpendicular to it and to each other, from a seed."""
    rng = np.random.default_rng(seed + 77)
    a = rng.normal(size=3)
    a /= np.linalg.norm(a)
    b = np.cross(a, rng.normal(size=3))
    b /= np.linalg.norm(b)
    return a, (b, np.cross(a, b))
