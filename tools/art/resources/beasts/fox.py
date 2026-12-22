"""The red fox, for the fur resource: standing alert, its brush held out behind."""
from __future__ import annotations

import math

import numpy as np

from ..brush import Strokes
from ..hide import Marking, dress, ramp, rgb, smooth, spots
from ..sculpt import Body, Frame, ball, loft
from .footing import SIDES, Standing, beast, eyes, plain, within


STANDS = Standing(0.2329, 180 - 20, -0.08, ((0.36, 0.095), (0.425, -0.095), (-0.47, 0.10), (-0.57, -0.10)), 0.065, 0.5, 0.422)
FOX_HEAD = Frame((0.74, 1.09, -0.03), yaw=-14, pitch=-14, scale=1.14)

# The eyes slant down toward the nose.
FOX_EYES = [Frame(tuple(FOX_HEAD.out((0.116, 0.014, 0.095 * s))), yaw=FOX_HEAD.yaw - 38 * s, pitch=FOX_HEAD.pitch - 14, scale=FOX_HEAD.scale) for s in SIDES]


def fox_body() -> Body:
    body = Body()
    body.add(loft([(-0.56, 0.81, 0), (-0.40, 0.805, 0), (-0.14, 0.765, 0), (0.12, 0.75, 0), (0.36, 0.745, 0), (0.50, 0.73, 0)],
                  [0.105, 0.16, 0.155, 0.175, 0.17, 0.12], [0.14, 0.225, 0.215, 0.215, 0.235, 0.17],
                  [0.15, 0.215, 0.215, 0.27, 0.30, 0.215], wedge=0.12, cap=0.6), 0.05)
    # Neck, full in the ruff.
    body.add(loft([(0.36, 0.82, 0), (0.52, 0.92, 0.005), (0.68, 1.04, 0.03)], [0.15, 0.132, 0.115], [0.16, 0.135, 0.10],
                  [0.26, 0.25, 0.16]), 0.12)
    for s in SIDES:
        _fox_foreleg(body, s, 0.035 if s > 0 else -0.03)
        _fox_hindleg(body, s, -0.06 if s > 0 else 0.04)
        body.carve(ball((-0.20, 0.70, 0.224 * s), (0.09, 0.12, 0.06)), 0.10)
    _fox_head(body)
    # Brush: thin at the root, full below the middle, drawn to a point.
    body.add(loft([(-0.50, 0.90, 0), (-0.64, 0.88, -0.02), (-0.80, 0.74, -0.08), (-0.94, 0.57, -0.17), (-1.06, 0.45, -0.28), (-1.16, 0.40, -0.40)],
                  [0.07, 0.105, 0.150, 0.170, 0.138, 0.012], [0.07, 0.105, 0.150, 0.170, 0.138, 0.012], cap=0.5), 0.05)
    return body


def _fox_foreleg(body: Body, s: int, step: float) -> None:
    z = 0.095 * s
    body.add(loft([(0.36, 0.86, 0.09 * s), (0.42, 0.70, 0.115 * s), (0.33 + step * 0.2, 0.53, 0.105 * s)],
                  [0.06, 0.07, 0.056], [0.09, 0.115, 0.08]), 0.08)
    body.add(loft([(0.335 + step * 0.2, 0.58, 0.103 * s), (0.345 + step * 0.5, 0.40, z), (0.35 + step * 0.8, 0.22, z), (0.355 + step, 0.07, z)],
                  [0.062, 0.053, 0.046, 0.047], [0.08, 0.060, 0.050, 0.050]), 0.05)
    _fox_paw(body, 0.355 + step, z)


def _fox_hindleg(body: Body, s: int, step: float) -> None:
    z = 0.10 * s
    body.add(loft([(-0.43, 0.88, 0.075 * s), (-0.40, 0.70, 0.10 * s), (-0.355 + step * 0.2, 0.55, 0.108 * s)],
                  [0.07, 0.078, 0.056], [0.13, 0.155, 0.10]), 0.08)
    body.add(loft([(-0.35 + step * 0.2, 0.585, 0.107 * s), (-0.45 + step * 0.5, 0.45, 0.103 * s), (-0.55 + step * 0.7, 0.335, z)],
                  [0.060, 0.054, 0.043], [0.10, 0.076, 0.054]), 0.06)
    body.add(loft([(-0.572 + step * 0.7, 0.355, z), (-0.555 + step * 0.8, 0.20, z), (-0.54 + step, 0.07, z)],
                  [0.043, 0.041, 0.045], [0.052, 0.047, 0.049]), 0.04)
    _fox_paw(body, -0.54 + step, z)


def _fox_paw(body: Body, x: float, z: float) -> None:
    body.add(loft([(x - 0.01, 0.045, z), (x + 0.04, 0.038, z), (x + 0.075, 0.025, z)], [0.054, 0.063, 0.056], [0.044, 0.040, 0.027],
                  [0.075, 0.068, 0.055], power=2.4, cap=0.7), 0.03)
    for toe in (-0.027, 0.0, 0.027):
        body.carve(loft([(x + 0.075, 0.07, z + toe), (x + 0.125, 0.03, z + toe), (x + 0.13, -0.03, z + toe)], [0.005] * 3, [0.022] * 3), 0.012)


def _fox_head(body: Body) -> None:
    f = FOX_HEAD
    # Broad skull, a stop at the brow, then the narrow muzzle.
    body.add(loft([(-0.10, 0.0, 0), (0.0, 0.0, 0), (0.09, -0.022, 0), (0.165, -0.046, 0), (0.24, -0.060, 0), (0.285, -0.064, 0)],
                  [0.115, 0.160, 0.126, 0.082, 0.062, 0.048], [0.080, 0.105, 0.086, 0.056, 0.045, 0.034],
                  [0.10, 0.115, 0.100, 0.080, 0.062, 0.046], power=2.2, cap=0.6, frame=f), 0.06)
    body.add(ball((0.292, -0.044, 0), (0.022, 0.020, 0.026), power=2.6, frame=f), 0.012)  # nose
    for s in SIDES:
        # Cheek ruff, drawn back to a point.
        body.add(loft([(0.07, -0.055, 0.085 * s), (-0.02, -0.075, 0.13 * s), (-0.10, -0.095, 0.165 * s), (-0.165, -0.12, 0.19 * s)],
                      [0.035, 0.042, 0.032, 0.006], [0.05, 0.062, 0.045, 0.008], frame=f), 0.05)
        body.add(ball((0.085, 0.040, 0.070 * s), (0.05, 0.014, 0.022), frame=f), 0.05)  # brow
        # Ear, cupped forward and out.
        side = np.array([0.75 * s, 0, -0.66])
        out = np.array([0.66, 0, 0.75 * s])
        root, tip = np.array([-0.05, 0.065, 0.100 * s]), np.array([-0.085, 0.265, 0.165 * s])
        shape = [root + (tip - root) * t for t in (0, 0.35, 0.7, 1)]
        body.add(loft(shape, [0.092, 0.088, 0.054, 0.006], [0.036, 0.028, 0.018, 0.006], side=side, frame=f), 0.03)
        cup = [root + (tip - root) * t + out * d for t, d in ((0.12, 0.05), (0.4, 0.036), (0.7, 0.022), (0.9, 0.012))]
        body.carve(loft(cup, [0.052, 0.062, 0.036, 0.004], [0.036, 0.030, 0.016, 0.003], side=side, frame=f), 0.012)


FOX_RED, FOX_LIGHT, FOX_DEEP = 0xC2784A, 0xD48E56, 0xAC6C48
FOX_SOCK, FOX_WHITE = 0x5E4C40, 0xEFE9E0


def _fox_red(p):
    coat = ramp(p[:, 1], (0.45, FOX_DEEP), (0.72, FOX_RED), (1.02, FOX_LIGHT))
    sock = np.where(p[:, 0] > -0.72, 1 - smooth(0.27, 0.47, p[:, 1]), 0)[:, None]
    return coat * (1 - sock) + rgb(FOX_SOCK) * sock


def _fox_deep(p):
    return _fox_red(p) * (0.90, 0.84, 0.78)


def _fox_white(p):
    return ramp(p[:, 1], (0.45, 0xB9B0A6), (0.75, 0xD8D1C8), (1.0, FOX_WHITE))


def _fox_white_tip(p):
    return ramp(p[:, 1], (0.3, 0xD6D0C8), (0.5, 0xEFEBE4))


def build() -> list:
    f = FOX_HEAD

    def muzzle(p):
        q = f.into(p)
        side = np.abs(q[:, 2])
        # Under a line from the nose, back and down over the cheek to the ruff's point.
        line = np.interp(q[:, 0], [-0.2, -0.12, 0.0, 0.08, 0.16, 0.24, 0.36], [-0.12, -0.075, -0.035, -0.032, -0.036, -0.045, -0.05])
        near = 0.42 - np.linalg.norm(q - (0.12, -0.1, 0), axis=1)
        return np.minimum(np.minimum(line - q[:, 1] + 0.012 * np.sin(side * 60), q[:, 0] + 0.175), near) * 10

    def bib(p):
        # A shield of few straight edges, from the cheeks down to a point between the forelegs.
        back = np.interp(p[:, 1], [0.44, 0.60, 0.70, 0.80, 0.90, 1.05], [0.52, 0.475, 0.535, 0.500, 0.565, 0.60])
        half = np.interp(p[:, 1], [0.47, 0.64, 0.74, 1.05], [0.0, 0.115, 0.20, 0.24])
        return np.minimum(np.minimum(p[:, 0] - back, half - np.abs(p[:, 2] + 0.01)), -0.075 - f.into(p)[:, 1]) * 10

    def ear_back(p):
        q = f.into(p)
        return np.minimum(q[:, 1] - 0.165 - 0.02 * np.sin(q[:, 2] * 90), 0.5 - np.linalg.norm(q, axis=1)) * 10

    def ear_cup(p):
        q = f.into(p)
        q[:, 2] = np.abs(q[:, 2])
        root, tip = np.array([-0.05, 0.065, 0.100]), np.array([-0.085, 0.265, 0.165])
        out, side = np.array([0.66, 0, 0.75]), np.array([0.75, 0, -0.66])
        along = (q - root) @ (tip - root) / ((tip - root) @ (tip - root))
        off = q - root - along[:, None] * (tip - root)
        width = np.interp(along, [0, 0.12, 0.4, 0.7, 0.9], [0.0, 0.050, 0.060, 0.035, 0.004])
        return np.minimum(np.minimum(width - np.abs(off @ side), off @ out - 0.001), np.minimum(along - 0.1, 0.9 - along)) * 12

    def mouth(p):
        q = f.into(p)
        line = np.interp(q[:, 0], [0.09, 0.14, 0.22, 0.31], [-0.066, -0.084, -0.091, -0.085])
        return np.minimum(np.minimum(0.0045 - np.abs(q[:, 1] - line), (q[:, 0] - 0.10) * 0.1), (0.35 - q[:, 0]) * 0.1) * 100

    def tail_tip(p):
        way = np.array([-0.60, -0.42, -0.68])
        way = way / np.linalg.norm(way)
        r = p - (-1.00, 0.50, -0.22)
        round_ = np.arctan2(r @ np.cross(way, (0, 1, 0)), r[:, 1])
        return np.where(p[:, 0] < -0.75, (r @ way + 0.035 * np.abs((round_ * 5 / math.tau) % 1 * 2 - 1) - 0.02) * 10, -1)

    markings = [
        Marking(bib, _fox_white),
        Marking(spots(((-0.06, 0.50, 0.0), (0.36, 0.085, 0.12))), _fox_white),
        Marking(muzzle, _fox_white), Marking(ear_back, plain(0x54443A), 1.8), Marking(ear_cup, plain(0xB9AEA4)), Marking(tail_tip, _fox_white_tip),
        Marking(within(f, (0.304, -0.038, 0), (0.028, 0.026, 0.045)), plain(0x1E1A1A), 0),
        Marking(mouth, plain(0x2A201C), 0),
        *(Marking(within(eye, (0, -0.004, 0), (0.056, 0.026, 0.05), mirror=False), _fox_deep) for eye in FOX_EYES),
        *eyes(FOX_EYES, 0.034, 0.0165, lid=0x2C1E18, iris=0x8A5E38),
    ]

    def shaggy(p):
        brush = 1 - smooth(-0.70, -0.60, p[:, 0])
        return np.maximum(brush, smooth(-0.02, 0.02, bib(p)))

    body = fox_body()
    skin = body.surface(0.0115, (f.out((0.13, -0.03, 0)), 0.24), (f.out((0.2, -0.05, 0)), 0.17))
    return beast("fox", STANDS, dress(body, skin, _fox_red, markings, 6000, head=(f.out((0.12, 0, 0)), 0.28),
                                      strokes=[Strokes(0.11, 0.015, 1.8, 0.15, where=shaggy)], seed=23))
