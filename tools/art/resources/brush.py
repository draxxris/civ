"""Brushwork for painted skins. Strokes are laid on the surface itself, not on its texture page, so none is cut at a seam:
each has a place, runs along the hair there, and carries one tone, the way a loaded brush does."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

from .noise import value3


@dataclass(frozen=True)
class Strokes:
    """One pass of a brush: strokes length by width across, enough of them to cover the skin cover times over, each up to depth
    lighter or darker than the tone under its middle, and hiding share of what it covers. where(points), from 0 to 1, is how
    thickly they lie (everywhere alike when not given). swing is how far (degrees) they stray from the hair's run (or from square
    to it, for those that run across), bend how much each curls to a side,
    and lean how much lighter (below 0, darker) than the tone they are on the whole."""
    length: float
    width: float
    cover: float
    depth: float
    share: float = 0.7
    where: Callable[[np.ndarray], np.ndarray] | None = None
    swing: float = 14.0
    bend: float = 0.0
    across: bool = False
    lean: float = 0.0


def lay(p: np.ndarray, n: np.ndarray, area: np.ndarray, grain: Callable[[np.ndarray], np.ndarray], tone: np.ndarray,
        passes: list[Strokes], seed: int) -> np.ndarray:
    """The tone at each point p of a skin (normals n, each standing for area of it) after some passes of the brush over tone;
    grain(points) is the way the hair runs."""
    rng = np.random.default_rng(seed)
    tone = tone.copy()
    for some in passes:
        likely = area if some.where is None else area * some.where(p)
        count = int(some.cover * likely.sum() / (some.length * some.width))
        if count == 0:
            continue
        chosen = np.sort(rng.choice(len(p), count, p=likely / likely.sum()))
        rng.shuffle(chosen)
        run = _along(grain(p[chosen]), n[chosen])
        if some.across:
            run = np.cross(n[chosen], run)
        side = np.cross(n[chosen], run)
        swing = np.radians(some.swing) * rng.standard_normal(count)
        run, side = (run * np.cos(swing)[:, None] + side * np.sin(swing)[:, None], side * np.cos(swing)[:, None] - run * np.sin(swing)[:, None])
        carried = tone[chosen] + some.lean + some.depth * np.clip(rng.standard_normal(count) * 0.6, -1, 1)
        size = 0.8 + 0.4 * rng.random(count)
        bend = some.bend * np.where(rng.random(count) < 0.5, -1, 1) * (0.6 + 0.8 * rng.random(count))
        near = Cells(p, some.length * 0.6)
        for k in range(count):
            at = near.around(p[chosen[k]])
            gap = p[at] - p[chosen[k]]
            u = gap @ run[k] / (some.length * 0.5 * size[k])
            v = gap @ side[k] / (some.width * 0.5 * size[k]) - bend[k] * (u * u - 0.3)
            on = np.flatnonzero((np.abs(u) < 1) & (np.abs(v) < 1) & (n[at] @ n[chosen[k]] > 0.35))
            if not len(on):
                continue
            u, v, at = u[on], v[on], at[on]
            # Full in the middle, drawn out at its ends, with the marks of the bristles in it.
            body = np.sqrt(1 - u * u) - np.abs(v)
            bristle = value3(np.stack([u * 1.3, v * 3.1, np.full(len(u), k * 7.7 + 0.5)], 1))
            cover = np.clip(body * 3.0, 0, 1) * (0.55 + 0.45 * bristle) * some.share
            tone[at] += (carried[k] - tone[at]) * cover
    return tone


def _along(way: np.ndarray, n: np.ndarray) -> np.ndarray:
    way = way - n * np.einsum("ij,ij->i", way, n)[:, None]
    length = np.linalg.norm(way, axis=1, keepdims=True)
    # Where the hair runs straight out of the skin, any way along it will do.
    other = np.cross(n, (0.31, 0.22, 0.92))
    way = np.where(length > 0.05, way, other)
    return way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)


class Cells:
    """Points sorted into cubes, to find those near a place."""

    def __init__(self, p: np.ndarray, size: float):
        self._low, self._size = p.min(axis=0) - size, size
        cell = self._cell(p)
        self._shape = cell.max(axis=0) + 2
        number = np.ravel_multi_index(tuple(cell.T), tuple(self._shape))
        self._order = np.argsort(number, kind="stable")
        self._starts = np.searchsorted(number[self._order], np.arange(np.prod(self._shape) + 1))

    def _cell(self, p: np.ndarray) -> np.ndarray:
        return np.floor((p - self._low) / self._size).astype(int)

    def around(self, place: np.ndarray, reach: int = 1) -> np.ndarray:
        """The indices of all points within reach cubes of a place's own, and so of all closer to it than reach times the size."""
        x, y, z = np.clip(self._cell(place), 0, np.array(self._shape) - 1)
        found = []
        for i in range(max(x - reach, 0), min(x + reach + 1, self._shape[0])):
            for j in range(max(y - reach, 0), min(y + reach + 1, self._shape[1])):
                row = (i * self._shape[1] + j) * self._shape[2]
                first = self._starts[row + max(z - reach, 0)]
                last = self._starts[row + min(z + reach, self._shape[2] - 1) + 1]
                if last > first:
                    found.append(self._order[first:last])
        return np.concatenate(found) if found else np.empty(0, int)

    def blocks(self) -> list[np.ndarray]:
        """The indices of the points, one array for each cube that holds any."""
        ends = np.flatnonzero(np.diff(self._starts))
        return [self._order[self._starts[k]:self._starts[k + 1]] for k in ends]
