"""Deterministic 3D value noise for shaping meshes, and tileable 2D noise for painting textures (numpy only)."""
from __future__ import annotations

import numpy as np


def _hash(ix, iy, iz):
    h = (ix * 374761393 + iy * 668265263 + iz * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def value3(points: np.ndarray) -> np.ndarray:
    """Smooth value noise in 0..1 at each point (N x 3)."""
    p = np.asarray(points, float)
    i = np.floor(p).astype(np.int64)
    f = p - i
    u = f * f * (3 - 2 * f)
    result = np.zeros(len(p))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (np.where(dx, u[:, 0], 1 - u[:, 0]) * np.where(dy, u[:, 1], 1 - u[:, 1])
                     * np.where(dz, u[:, 2], 1 - u[:, 2]))
                result += w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return result


def fbm(points: np.ndarray, octaves: int = 4, gain: float = 0.5) -> np.ndarray:
    """Fractal value noise in about 0..1."""
    total, amplitude, norm = np.zeros(len(points)), 1.0, 0.0
    p = np.asarray(points, float)
    for k in range(octaves):
        total += amplitude * value3(p * (2 ** k) + k * 17.3)
        norm += amplitude
        amplitude *= gain
    return total / norm


def periodic(shape, scale: float, seed: int, stretch: float = 1.0) -> np.ndarray:
    """Tileable noise in 0..1: white noise low-passed in Fourier space, its features about twice scale pixels across
    (stretch above 1 draws them out along x, below 1 down the image, for streaks)."""
    rng = np.random.default_rng(seed)
    h, w = shape
    noise = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None] * scale
    fx = np.fft.fftfreq(w)[None, :] * scale * stretch
    filtered = np.real(np.fft.ifft2(np.fft.fft2(noise) * np.exp(-(fx ** 2 + fy ** 2) * 4)))
    return (filtered - filtered.min()) / (np.ptp(filtered) or 1.0)


def blurred(image: np.ndarray, scale: float) -> np.ndarray:
    """A tileable image low-passed as periodic() is, keeping features about twice scale pixels across."""
    fy, fx = np.fft.fftfreq(image.shape[0])[:, None] * scale, np.fft.fftfreq(image.shape[1])[None, :] * scale
    return np.real(np.fft.ifft2(np.fft.fft2(image) * np.exp(-(fx ** 2 + fy ** 2) * 4)))
