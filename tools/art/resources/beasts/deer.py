"""The deer: a red stag standing alert, a shaggy ruff on his neck, under a branching pair of antlers."""
from __future__ import annotations

import numpy as np

from ..brush import Strokes
from ..hide import Marking, dress, ramp, rgb, smooth
from ..noise import fbm
from ..sculpt import Body, Frame, ball, loft
from .footing import SIDES, Standing, beast, cloven, eyes, made_of, plain, within

STANDS = Standing(0.2869, 20, 0.12, ((0.36, 0.105), (0.30, -0.105), (-0.52, 0.11), (-0.40, -0.11)), 0.05, 0.56, 0.381)
HEAD = Frame((0.665, 1.285, 0.035), yaw=20, pitch=-17, scale=1.04)
EYES = [Frame(tuple(HEAD.out((0.075, 0.012, 0.083 * s))), HEAD.yaw - 14 * s, HEAD.pitch + 2, 0, HEAD.scale) for s in SIDES]
EARS = [Frame(tuple(HEAD.out((-0.065, 0.028, 0.066 * s))), HEAD.yaw + 112 * s, 14, -40 * s, HEAD.scale) for s in SIDES]


def _trunk() -> Body:
    body = Body()
    body.add(loft([(-0.50, 0.85, 0), (-0.36, 0.835, 0), (-0.12, 0.80, 0), (0.12, 0.785, 0), (0.34, 0.80, 0), (0.46, 0.78, 0)],
                  [0.110, 0.168, 0.188, 0.200, 0.178, 0.120], [0.13, 0.195, 0.185, 0.185, 0.205, 0.15],
                  [0.13, 0.200, 0.230, 0.270, 0.290, 0.215], power=2.2, wedge=0.12, cap=0.6), 0.05)
    # Neck: deep at the shoulder, drawn up to the skull, with the ruff hanging before it.
    body.add(loft([(0.33, 0.85, 0), (0.46, 0.96, 0.0), (0.565, 1.10, 0.012), (0.625, 1.235, 0.022)],
                  [0.155, 0.145, 0.122, 0.090], [0.175, 0.150, 0.118, 0.083], [0.255, 0.255, 0.200, 0.115]), 0.10)
    for x, y, z, size in ((0.690, 0.99, 0.0, 1.1), (0.655, 0.95, 0.090, 1.1), (0.655, 0.95, -0.090, 1.1), (0.655, 0.83, 0.0, 1.25), (0.580, 0.87, 0.130, 1.15),
                          (0.580, 0.87, -0.130, 1.15), (0.605, 0.75, 0.065, 1.05), (0.605, 0.75, -0.065, 1.05), (0.690, 1.09, 0.055, 0.9), (0.690, 1.09, -0.045, 0.9),
                          (0.500, 0.95, 0.138, 0.85), (0.500, 0.95, -0.138, 0.85)):
        body.add(loft([(x - 0.045, y + 0.09, z * 0.9), (x, y, z), (x + 0.012, y - 0.10 * size, z * 1.02), (x - 0.004, y - 0.20 * size, z)],
                      [0.050 * size, 0.056 * size, 0.040 * size, 0.004], [0.045 * size, 0.046 * size, 0.030 * size, 0.004]), 0.022)
    for s in SIDES:
        _foreleg(body, s, 0.03 if s > 0 else -0.03)
        _hindleg(body, s, -0.07 if s > 0 else 0.05)
        body.carve(ball((-0.21, 0.70, 0.234 * s), (0.08, 0.11, 0.06)), 0.10)
    body.add(loft([(-0.57, 0.95, 0), (-0.635, 0.90, 0), (-0.655, 0.81, 0)], [0.035, 0.038, 0.010], [0.030, 0.030, 0.008]), 0.03)
    _head(body)
    return body


def _foreleg(body: Body, s: int, step: float) -> None:
    z = 0.105 * s
    body.add(loft([(0.33, 0.90, 0.095 * s), (0.39, 0.74, 0.118 * s), (0.325 + step * 0.2, 0.575, 0.112 * s)],
                  [0.060, 0.070, 0.050], [0.10, 0.125, 0.075]), 0.08)
    body.add(loft([(0.33 + step * 0.2, 0.62, 0.112 * s), (0.335 + step * 0.45, 0.46, z), (0.34 + step * 0.65, 0.345, z)],
                  [0.054, 0.041, 0.035], [0.075, 0.050, 0.041]), 0.05)
    body.add(ball((0.345 + step * 0.65, 0.335, z), (0.040, 0.040, 0.036)), 0.03)
    body.add(loft([(0.337 + step * 0.65, 0.33, z), (0.333 + step * 0.85, 0.20, z), (0.33 + step, 0.085, z)],
                  [0.032, 0.027, 0.032], [0.035, 0.029, 0.035]), 0.025)
    cloven(body, 0.33 + step, z, 0.72)


def _hindleg(body: Body, s: int, step: float) -> None:
    z = 0.11 * s
    body.add(loft([(-0.42, 0.91, 0.08 * s), (-0.40, 0.73, 0.112 * s), (-0.355 + step * 0.2, 0.595, 0.118 * s)],
                  [0.075, 0.082, 0.054], [0.14, 0.155, 0.10]), 0.08)
    body.add(loft([(-0.35 + step * 0.2, 0.63, 0.117 * s), (-0.44 + step * 0.5, 0.50, 0.112 * s), (-0.525 + step * 0.7, 0.40, z)],
                  [0.058, 0.046, 0.034], [0.105, 0.072, 0.048]), 0.06)
    body.add(loft([(-0.548 + step * 0.7, 0.425, z), (-0.525 + step * 0.72, 0.36, z)], [0.024, 0.034], [0.022, 0.040]), 0.03)
    body.add(loft([(-0.525 + step * 0.7, 0.38, z), (-0.505 + step * 0.85, 0.22, z), (-0.485 + step, 0.085, z)],
                  [0.034, 0.029, 0.033], [0.042, 0.032, 0.036]), 0.03)
    cloven(body, -0.485 + step, z, 0.72)


def _head(body: Body) -> None:
    f = HEAD
    body.add(loft([(-0.09, 0.0, 0), (0.0, 0.0, 0), (0.10, -0.022, 0), (0.20, -0.045, 0), (0.285, -0.058, 0)],
                  [0.072, 0.092, 0.070, 0.049, 0.044], [0.062, 0.074, 0.058, 0.040, 0.034], [0.085, 0.100, 0.086, 0.062, 0.046],
                  power=2.4, cap=0.5, frame=f), 0.06)
    body.add(ball((0.292, -0.036, 0), (0.026, 0.026, 0.036), power=2.8, frame=f), 0.014)  # nose
    for s in SIDES:
        body.add(ball((0.0, -0.060, 0.050 * s), (0.075, 0.052, 0.028), frame=f), 0.04)  # cheek
        body.add(ball((0.065, 0.040, 0.066 * s), (0.045, 0.015, 0.020), frame=f), 0.03)  # brow
        body.add(ball((0.074, 0.010, 0.068 * s), (0.030, 0.021, 0.016), frame=f), 0.02)  # eye
        ear = EARS[s > 0]
        body.add(loft([(0, 0, 0), (0.06, 0.004, 0), (0.13, 0.0, 0), (0.205, -0.01, 0)], [0.026, 0.056, 0.050, 0.006],
                      [0.020, 0.020, 0.016, 0.006], frame=ear), 0.02)
        body.carve(loft([(0.04, 0.020, 0), (0.10, 0.020, 0), (0.17, 0.008, 0)], [0.018, 0.036, 0.014],
                        [0.014, 0.018, 0.010], frame=ear), 0.010)


# One antler, in the head's frame with its side as +Z: the beam, then each tine from a place on it to its point. The beam
# sweeps back and wide, then up and in again; brow, bez and trez tines reach forward, and a crown of three opens at the top.
BEAM = ((-0.035, 0.055, 0.045), (-0.085, 0.150, 0.110), (-0.170, 0.265, 0.225), (-0.205, 0.410, 0.315), (-0.165, 0.560, 0.345))
TINES = (((-0.055, 0.095, 0.070), (0.060, 0.115, 0.120), (0.130, 0.235, 0.140)),
         ((-0.105, 0.180, 0.140), (-0.005, 0.235, 0.205), (0.050, 0.360, 0.220)),
         ((-0.190, 0.320, 0.265), (-0.085, 0.375, 0.345), (-0.035, 0.510, 0.365)),
         ((-0.175, 0.530, 0.340), (-0.240, 0.625, 0.410), (-0.255, 0.755, 0.415)),
         ((-0.165, 0.545, 0.342), (-0.090, 0.645, 0.345), (-0.065, 0.770, 0.310)),
         ((-0.185, 0.500, 0.335), (-0.185, 0.565, 0.250), (-0.195, 0.690, 0.200)))


def _antlers() -> Body:
    body = Body()
    for s in SIDES:
        side = (1, 1, s)
        body.add(loft(np.array(BEAM) * side, [0.040, 0.034, 0.031, 0.030, 0.030], [0.040, 0.034, 0.031, 0.030, 0.030], frame=HEAD), 0.012)
        for tine in TINES:
            body.add(loft(np.array(tine) * side, [0.026, 0.023, 0.005], [0.026, 0.023, 0.005], frame=HEAD), 0.018)
    return body


RED, LIGHT, DEEP, DARK, PALE = 0xA46A44, 0xAE744B, 0x905C3F, 0x67503F, 0xE0CBA6


def _red(p):
    coat = ramp(p[:, 1], (0.55, DEEP), (0.78, RED), (1.0, LIGHT), (1.4, RED))
    # Legs darken downward, and the ruff's points toward the chest.
    leg = 0.85 * (1 - smooth(0.30, 0.60, p[:, 1]))
    ruff = 0.75 * smooth(0.52, 0.66, p[:, 0]) * (1 - smooth(0.80, 1.08, p[:, 1])) * smooth(0.5, 0.6, p[:, 1])
    dark = np.maximum(leg, ruff)[:, None]
    return coat * (1 - dark) + rgb(DARK) * dark


def _antler(p):
    height = HEAD.into(p)[:, 1]
    return ramp(height + 0.10 * (fbm(p * 14, octaves=2) - 0.5), (0.05, 0x7E664C), (0.30, 0x9C8260), (0.55, 0xC2A87E), (0.72, 0xEBDCBC))


def build() -> list:
    f = HEAD
    antlers, trunk = _antlers(), _trunk()

    def rump(p):
        r = 1 - np.linalg.norm((p - (-0.66, 0.84, 0)) / (0.200, 0.24, 0.150), axis=1)
        return r + 0.10 * np.sin(p[:, 1] * 55)

    def belly(p):
        return np.minimum(1 - np.linalg.norm((p - (-0.08, 0.545, 0)) / (0.38, 0.07, 0.125), axis=1), 0.62 - p[:, 1])

    def throat(p):
        q = f.into(p)
        return 1 - np.linalg.norm((q - (0.05, -0.165, 0)) / (0.075, 0.12, 0.060), axis=1)

    def muzzle(p):
        q = f.into(p)
        line = np.interp(q[:, 0], [-0.10, 0.02, 0.12, 0.20, 0.23, 0.35], [-0.13, -0.060, -0.045, -0.035, 0.02, 0.05])
        return np.minimum.reduce([line - q[:, 1], q[:, 0] - 0.05, 0.30 - np.linalg.norm(q - (0.12, 0, 0), axis=1), q[:, 1] + 0.125]) * 10

    def mouth(p):
        q = f.into(p)
        line = np.interp(q[:, 0], [0.17, 0.22, 0.30], [-0.078, -0.075, -0.070])
        return np.minimum(0.0045 - np.abs(q[:, 1] - line), (q[:, 0] - 0.185) * 0.1) * 100

    markings = [
        Marking(rump, plain(PALE)), Marking(belly, plain(0xA08468)), Marking(throat, plain(0xA98A68)),
        Marking(muzzle, plain(0xAE8560)),
        *(Marking(within(eye, (0, 0, 0), (0.052, 0.036, 0.05), mirror=False), plain(0xBE9C72)) for eye in EYES),
        *(Marking(within(ear, (0.10, 0.03, 0), (0.090, 0.034, 0.040), mirror=False), plain(0xCDB79C)) for ear in EARS),
        Marking(within(f, (0.300, -0.030, 0), (0.034, 0.033, 0.050)), plain(0x3A3230), 1.8, 0.3),
        Marking(mouth, plain(0x3C2C24), 0),
        *eyes(EYES, 0.026, 0.0145, lid=0x5A4030, iris=0x3A281E),
        Marking(made_of(antlers, trunk), _antler, edge=0.3),
        Marking(lambda p: (0.050 - p[:, 1]) * 10, plain(0x4E4540), 1.8, 0.3),
    ]

    def ruff(p):
        return smooth(0.42, 0.52, p[:, 0]) * smooth(0.55, 0.65, p[:, 1]) * (1 - smooth(1.10, 1.20, p[:, 1]))

    body = trunk.join(antlers)
    skin = body.surface(0.0115, (f.out((0.12, -0.01, 0)), 0.25), (f.out((0.17, -0.02, 0)), 0.17))
    return beast("deer", STANDS, dress(body, skin, _red, markings, 6500, head=(f.out((0.12, -0.02, 0)), 0.23),
                                       strokes=[Strokes(0.10, 0.014, 1.6, 0.17, where=ruff)], seed=31))
