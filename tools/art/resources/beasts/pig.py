"""The pig: a grown pink pig standing, big ears up, a short disc of a snout and a curled tail."""
from __future__ import annotations

import math

import numpy as np

from ..hide import Marking, dress, ramp, rgb, smooth
from ..noise import fbm
from ..sculpt import Body, Frame, ball, loft
from .footing import HERD, SIDES, Standing, beast, cloven, eyes, plain, within

STANDS = Standing(0.24225, 20, 0.12, ((0.52, 0.185), (0.44, -0.185), (-0.62, 0.19), (-0.50, -0.19)), 0.085, 0.44, HERD)
HEAD = Frame((0.85, 0.735, 0.03), yaw=16, pitch=-13, scale=1.10)
EYES = [Frame(tuple(HEAD.out((0.140, 0.055, 0.150 * s))), HEAD.yaw - 24 * s, HEAD.pitch - 4, 0, HEAD.scale) for s in SIDES]
# Each ear, in the head's frame: its root, its tip, and the way its cup opens.
EARS = [(np.array((-0.005, 0.130, 0.115 * s)), np.array((-0.075, 0.325, 0.255 * s)), np.array((0.84, 0.36, 0.40 * s))) for s in SIDES]


def _body() -> Body:
    body = Body()
    # A long barrel: the back a low arch, the belly close to the ground.
    body.add(loft([(-0.72, 0.685, 0), (-0.50, 0.70, 0), (-0.15, 0.685, 0), (0.20, 0.665, 0), (0.46, 0.675, 0), (0.66, 0.70, 0)],
                  [0.17, 0.275, 0.300, 0.290, 0.260, 0.205], [0.19, 0.285, 0.325, 0.315, 0.275, 0.215], [0.19, 0.27, 0.310, 0.310, 0.285, 0.23],
                  power=2.25, wedge=0.06, cap=0.7), 0.05)
    body.add(loft([(0.52, 0.72, 0), (0.70, 0.745, 0.01), (0.84, 0.755, 0.025)], [0.235, 0.21, 0.185], [0.22, 0.195, 0.175], [0.27, 0.25, 0.215]), 0.10)
    for s in SIDES:
        _foreleg(body, s, 0.04 if s > 0 else -0.04)
        _hindleg(body, s, -0.06 if s > 0 else 0.06)
        body.carve(ball((-0.27, 0.56, 0.357 * s), (0.06, 0.14, 0.06)), 0.10)
        body.carve(ball((0.25, 0.60, 0.352 * s), (0.04, 0.15, 0.05)), 0.10)
    _head(body)
    # The tail: one full curl, then its tip straight out behind.
    turn = np.linspace(0, 1, 13)
    curl = [(-0.86 - 0.075 * t - 0.058 * math.sin(t * 1.12 * math.tau), 0.885 + 0.06 * t + 0.062 * (1 - math.cos(t * 1.12 * math.tau)), 0.075 * t - 0.03) for t in turn]
    body.add(loft([(-0.80, 0.83, -0.02), *curl, (-1.02, 0.965, 0.06)], np.linspace(0.042, 0.014, 15), np.linspace(0.042, 0.014, 15), steps=48), 0.012)
    return body


def _foreleg(body: Body, s: int, step: float) -> None:
    z = 0.185 * s
    body.add(loft([(0.45, 0.74, 0.17 * s), (0.50, 0.54, 0.205 * s), (0.46 + step * 0.3, 0.38, 0.195 * s)], [0.10, 0.105, 0.080], [0.14, 0.155, 0.110]), 0.10)
    body.add(loft([(0.46 + step * 0.3, 0.42, 0.195 * s), (0.465 + step * 0.65, 0.27, z), (0.455 + step, 0.10, z)], [0.084, 0.062, 0.056], [0.105, 0.070, 0.060]), 0.06)
    cloven(body, 0.455 + step, z, 1.10)
    _dewclaws(body, 0.455 + step, z)


def _hindleg(body: Body, s: int, step: float) -> None:
    z = 0.19 * s
    body.add(loft([(-0.55, 0.76, 0.15 * s), (-0.52, 0.58, 0.195 * s), (-0.48 + step * 0.2, 0.43, 0.200 * s)], [0.12, 0.125, 0.085], [0.19, 0.205, 0.145]), 0.10)
    body.add(loft([(-0.48 + step * 0.2, 0.46, 0.200 * s), (-0.555 + step * 0.5, 0.35, z), (-0.605 + step * 0.7, 0.27, z)], [0.090, 0.070, 0.056], [0.14, 0.098, 0.070]), 0.06)
    body.add(loft([(-0.605 + step * 0.7, 0.28, z), (-0.590 + step * 0.85, 0.18, z), (-0.575 + step, 0.10, z)], [0.056, 0.052, 0.055], [0.070, 0.058, 0.060]), 0.03)
    cloven(body, -0.575 + step, z, 1.10)
    _dewclaws(body, -0.575 + step, z)


def _dewclaws(body: Body, x: float, z: float) -> None:
    for toe in SIDES:
        body.add(loft([(x - 0.040, 0.125, z + 0.028 * toe), (x - 0.066, 0.070, z + 0.032 * toe)], [0.022, 0.010], [0.022, 0.012]), 0.014)


def _square(way: np.ndarray, out: np.ndarray) -> np.ndarray:
    """out turned to stand square on way, of length 1."""
    out = out - way * (out @ way) / (way @ way)
    return out / np.linalg.norm(out)


def _head(body: Body) -> None:
    f = HEAD
    # Heavy jowls, a dished face, and a straight thick snout cut off flat.
    body.add(loft([(-0.10, 0.01, 0), (0.03, 0.010, 0), (0.15, -0.020, 0), (0.26, -0.050, 0), (0.355, -0.060, 0)], [0.175, 0.185, 0.145, 0.096, 0.084],
                  [0.165, 0.165, 0.125, 0.078, 0.070], [0.20, 0.195, 0.150, 0.095, 0.070], power=2.3, wedge=0.06, cap=0.45, frame=f), 0.08)
    body.add(loft([(0.350, -0.052, 0), (0.392, -0.050, 0), (0.402, -0.050, 0)], [0.088, 0.094, 0.090], [0.076, 0.084, 0.080], power=2.2, cap=0.22, frame=f), 0.012)
    for s in SIDES:
        body.add(ball((0.06, -0.090, 0.125 * s), (0.12, 0.085, 0.060), frame=f), 0.06)  # jowl
        body.add(ball((0.120, 0.098, 0.112 * s), (0.060, 0.009, 0.034), frame=f), 0.08)  # brow
        body.add(ball((0.138, 0.052, 0.128 * s), (0.036, 0.024, 0.022), frame=f), 0.02)  # eye
        body.carve(ball((0.418, -0.046, 0.034 * s), (0.026, 0.027, 0.015), frame=f), 0.006)  # nostril
        root, tip, out = EARS[s > 0]
        out = _square(tip - root, out)
        side = np.cross(tip - root, out)
        body.add(loft([root + (tip - root) * t for t in (-0.05, 0.30, 0.65, 1)], [0.072, 0.094, 0.076, 0.008], [0.036, 0.032, 0.026, 0.008],
                      side=side, power=2.6, frame=f), 0.03)
        body.carve(loft([root + (tip - root) * t + out * d for t, d in ((0.14, 0.066), (0.40, 0.056), (0.68, 0.044), (0.88, 0.030))],
                        [0.036, 0.062, 0.046, 0.010], [0.040, 0.040, 0.034, 0.020], side=side, frame=f), 0.012)


PINK, LIGHT, HOOF = 0xEBA898, 0xF5BFAE, 0xA88072


def _pink(p):
    coat = ramp(p[:, 1], (0.05, 0xCB8A7C), (0.35, 0xDA9788), (0.62, PINK), (0.98, LIGHT))
    # Warmer and rosier in broad patches.
    warm = (0.50 * smooth(0.48, 0.70, fbm(p * 5.0 + 7.7, octaves=2)))[:, None]
    cream = (0.30 * smooth(0.50, 0.72, fbm(p * 4.0 + 1.3, octaves=2)) * smooth(0.55, 0.8, p[:, 1]))[:, None]
    coat = coat * (1 - warm) + rgb(0xDD9081) * warm
    return coat * (1 - cream) + rgb(0xF2D2BA) * cream


def build() -> list:
    f = HEAD

    def snout(p):
        q = f.into(p)
        return np.minimum(q[:, 0] - 0.340, 0.6 - np.linalg.norm(q, axis=1)) * 10

    def creases(p):
        q = f.into(p)
        best = np.maximum(0.0045 - np.abs(q[:, 0] - 0.318), 0.0045 - np.abs(q[:, 0] - 0.288))
        return np.minimum(best, (q[:, 1] + 0.010) * 0.2) * 100

    def mouth(p):
        q = f.into(p)
        line = np.interp(q[:, 0], [0.13, 0.17, 0.24, 0.34], [-0.070, -0.092, -0.106, -0.112])
        return np.minimum(np.minimum(0.0050 - np.abs(q[:, 1] - line), (q[:, 0] - 0.145) * 0.1), (0.345 - q[:, 0]) * 0.1) * 100

    def cup(root, tip, out):
        out = _square(tip - root, out)

        def inside(p):
            q = f.into(p) - root
            way = tip - root
            along = q @ way / (way @ way)
            across = np.cross(way, out) / np.linalg.norm(np.cross(way, out))
            half = np.interp(along, [0.12, 0.25, 0.42, 0.70, 0.92], [0.0, 0.054, 0.064, 0.046, 0.0])
            return np.minimum(np.minimum(half - np.abs(q @ across), (q - along[:, None] * way) @ out - 0.002), 0.1 - np.abs((q - along[:, None] * way) @ out)) * 12
        return inside

    markings = [
        Marking(snout, plain(0xCF7F72), edge=0.2), Marking(creases, plain(0xC58476), 0), Marking(mouth, plain(0x7E463E), 0),
        Marking(within(f, (0.408, -0.046, 0.034), (0.034, 0.028, 0.017)), plain(0x5A2E2A), 0),
        *(Marking(cup(*ear), plain(0xBC786B), edge=0.4) for ear in EARS),
        *eyes(EYES, 0.033, 0.021, lid=0xB87C6E, iris=0x4A2E26),
        Marking(lambda p: (0.085 - p[:, 1]) * 10, plain(HOOF), edge=0.3),
    ]

    body = _body()
    skin = body.surface(0.0130, (f.out((0.14, 0.06, 0)), 0.36), (f.out((0.25, -0.02, 0)), 0.20), ((-0.93, 0.95, 0), 0.15))
    return beast("pig", STANDS, dress(body, skin, _pink, markings, 6000, head=(f.out((0.16, 0, 0)), 0.30), seed=61))
