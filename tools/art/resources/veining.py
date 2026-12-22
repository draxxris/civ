"""Veins for tileable stone textures. A vein is a line that wanders about one heading, fades in and out along its length, swells and
thins as it goes, and sends finer branches off at a narrow angle. It is sharp along one side and lost in smoke on the other. Veins
wrap round the image's edges; none closes on itself."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

STEP = 1.0  # pixels between the points of a vein


@dataclass(frozen=True)
class Vein:
    """points are (x, y) in pixels, STEP apart; width (pixels) and strength (0..1) go with each; smoke is how many widths the soft
    side reaches out, on the left of the way the vein runs, or, below 0, on its right."""
    points: np.ndarray
    width: np.ndarray
    strength: np.ndarray
    smoke: float


def _wander(rng: np.random.Generator, count: int, reach: float) -> np.ndarray:
    """A smooth random line of count values within about -1..1, turning every reach values."""
    knots = rng.uniform(-1, 1, int(count / reach) + 4)
    t = np.arange(count) / reach + rng.uniform(0, 1)
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    return knots[i] * (1 - f) + knots[i + 1] * f


def grow(rng: np.random.Generator, start, heading: float, length: float, width: float, strength: float, smoke: float,
         bend: float = 0.35, forks: int = 2) -> list[Vein]:
    """A vein from start along heading (radians), length pixels long, and its branches, each finer than what it leaves."""
    count = max(int(length / STEP), 8)
    # Broad swings with short jogs on them: rock breaks, it does not flow.
    turn = heading + bend * _wander(rng, count, 140) + bend * 0.8 * _wander(rng, count, 32) + bend * 0.5 * _wander(rng, count, 10)
    points = np.asarray(start, float) + np.cumsum(np.stack([np.cos(turn), np.sin(turn)], axis=1) * STEP, axis=0)
    along = np.linspace(0, 1, count)
    ends = np.clip(np.minimum(along / 0.22, (1 - along) / 0.35), 0, 1)
    ends = ends * ends * (3 - 2 * ends)
    swell = np.exp(0.75 * _wander(rng, count, 90) + 0.35 * _wander(rng, count, 24))
    fade = np.clip(0.72 + 0.6 * _wander(rng, count, 76), 0.12, 1.0)
    veins = [Vein(points, np.maximum(width * swell * (0.3 + 0.7 * ends), 0.6), strength * fade * ends, smoke)]
    for _ in range(forks):
        k = int(rng.uniform(0.15, 0.75) * count)
        aside = rng.choice((-1, 1)) * rng.uniform(0.28, 0.6)
        veins += grow(rng, points[k], turn[k] * 0.4 + heading * 0.6 + aside, length * rng.uniform(0.3, 0.6), width * rng.uniform(0.25, 0.5),
                      strength * rng.uniform(0.6, 0.95), smoke * rng.choice((-1, 1)), bend, forks - 1)
    return veins


def draw(size: int, veins: list[Vein], ragged: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How dark each pixel of a size x size image is with veins, 0..1: their lines, and the smoke beside them. ragged (0..1 per pixel)
    breaks the smoke up."""
    lines, smokes = np.zeros((size, size)), np.zeros((size, size))
    for vein in veins:
        far = np.full((size, size), 1e9)
        side, wide, strong = np.zeros((size, size)), np.ones((size, size)), np.zeros((size, size))
        ways = np.gradient(vein.points, axis=0)
        ways /= np.linalg.norm(ways, axis=1, keepdims=True)
        for (x, y), (wx, wy), w, s in zip(vein.points, ways, vein.width, vein.strength):
            r = int(math.ceil(w * abs(vein.smoke) * 4 + 3))
            ix, iy = np.arange(int(x) - r, int(x) + r + 1), np.arange(int(y) - r, int(y) + r + 1)
            dx, dy = ix[None, :] - x, iy[:, None] - y
            at = np.ix_(iy % size, ix % size)
            d = dx * dx + dy * dy
            near = d < far[at]
            for held, value in ((far, d), (side, dx * wy - dy * wx), (wide, w), (strong, s)):
                held[at] = np.where(near, value, held[at])
        d = np.sqrt(far)
        soft = side * np.sign(vein.smoke) > 0
        line = strong * np.exp(-(d / np.where(soft, wide * 1.3, wide * 0.7)) ** 2)
        smoke = strong * np.where(soft, np.exp(-d / (wide * abs(vein.smoke))) * np.clip(2 - d / (wide * abs(vein.smoke) * 2), 0, 1), np.exp(-(d / wide) ** 2)) * (0.25 + 0.75 * ragged)
        lines = 1 - (1 - lines) * (1 - line)
        smokes = 1 - (1 - smokes) * (1 - smoke)
    return lines, smokes
