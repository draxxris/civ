"""The sheep: a ewe standing in a full fleece of rounded locks, her face, ears and legs black."""
from __future__ import annotations

import math

import numpy as np

from ..brush import Strokes
from ..hide import Marking, dress, ramp, rgb, smooth
from ..noise import fbm
from ..sculpt import Body, Frame, ball, loft
from .footing import HERD, SIDES, Standing, beast, cloven, eyes, made_of, plain, within

STANDS = Standing(0.26775, 22, 0.08, ((0.36, 0.135), (0.28, -0.135), (-0.48, 0.14), (-0.38, -0.14)), 0.065, 0.40, HERD)
HEAD = Frame((0.66, 1.03, 0.06), yaw=24, pitch=-40, scale=1.16)
EYES = [Frame(tuple(HEAD.out((0.085, 0.012, 0.091 * s))), HEAD.yaw - 8 * s, HEAD.pitch + 20, 0, HEAD.scale) for s in SIDES]
EARS = [Frame(tuple(HEAD.out((-0.030, 0.012, 0.080 * s))), HEAD.yaw + 98 * s, -4, -52 * s, HEAD.scale) for s in SIDES]


def _skin() -> Body:
    """What shows below and before the fleece."""
    body = Body()
    for s in SIDES:
        x, z = 0.30 + (0.04 if s > 0 else -0.04), 0.135 * s
        body.add(loft([(x, 0.50, z), (x + 0.005, 0.34, z), (x, 0.22, z), (x - 0.005, 0.09, z)], [0.066, 0.052, 0.043, 0.046], [0.070, 0.058, 0.047, 0.049]), 0.02)
        body.add(ball((x + 0.006, 0.27, z), (0.054, 0.045, 0.050)), 0.03)
        cloven(body, x - 0.005, z, 0.98)
        x, z = -0.45 + (-0.05 if s > 0 else 0.05), 0.14 * s
        body.add(loft([(x + 0.06, 0.52, z), (x + 0.01, 0.38, z), (x - 0.032, 0.30, z)], [0.080, 0.060, 0.047], [0.095, 0.074, 0.058]), 0.02)
        body.add(loft([(x - 0.036, 0.32, z), (x - 0.018, 0.20, z), (x, 0.09, z)], [0.046, 0.042, 0.046], [0.056, 0.047, 0.049]), 0.02)
        cloven(body, x, z, 0.98)
    _head(body)
    return body


def _head(body: Body) -> None:
    f = HEAD
    body.add(loft([(-0.08, 0.0, 0), (0.0, 0.0, 0), (0.10, -0.008, 0), (0.19, -0.022, 0), (0.265, -0.030, 0)], [0.075, 0.097, 0.083, 0.067, 0.062],
                  [0.066, 0.080, 0.072, 0.058, 0.050], [0.090, 0.112, 0.102, 0.082, 0.062], power=2.4, wedge=-0.04, cap=0.5, frame=f), 0.06)
    for s in SIDES:
        body.add(ball((0.0, -0.062, 0.050 * s), (0.075, 0.056, 0.032), frame=f), 0.04)  # cheek
        body.add(ball((0.075, 0.042, 0.070 * s), (0.045, 0.016, 0.022), frame=f), 0.03)  # brow
        body.add(ball((0.084, 0.010, 0.076 * s), (0.032, 0.022, 0.018), frame=f), 0.02)  # eye
        body.carve(ball((0.306, -0.004, 0.030 * s), (0.016, 0.008, 0.014), frame=f), 0.008)  # nostril
        ear = EARS[s > 0]
        body.add(loft([(0, 0, 0), (0.06, 0.004, 0), (0.13, 0.0, 0), (0.205, -0.016, 0)], [0.028, 0.062, 0.054, 0.007], [0.022, 0.022, 0.017, 0.007], frame=ear), 0.02)
        body.carve(loft([(0.04, 0.024, 0), (0.095, 0.025, 0), (0.150, 0.016, 0)], [0.020, 0.038, 0.014], [0.016, 0.019, 0.010], frame=ear), 0.010)


def _fleece() -> Body:
    body = Body()
    barrel = loft([(-0.46, 0.70, 0), (-0.30, 0.70, 0), (-0.05, 0.685, 0), (0.18, 0.685, 0), (0.36, 0.71, 0)], [0.185, 0.245, 0.265, 0.255, 0.215],
                  [0.205, 0.265, 0.265, 0.255, 0.225], [0.21, 0.26, 0.275, 0.27, 0.25], power=2.2, cap=0.7)
    neck = loft([(0.30, 0.78, 0), (0.45, 0.88, 0.015), (0.57, 0.985, 0.04)], [0.195, 0.165, 0.125], [0.18, 0.15, 0.115], [0.27, 0.235, 0.155])
    body.add(barrel, 0.05).add(neck, 0.08)
    for s in SIDES:
        body.add(loft([(0.32, 0.66, 0.14 * s), (0.32 + 0.03 * s, 0.50, 0.150 * s), (0.31 + 0.04 * s, 0.42, 0.140 * s)], [0.105, 0.098, 0.074], [0.135, 0.115, 0.080]), 0.06)
        body.add(loft([(-0.40, 0.68, 0.15 * s), (-0.40 - 0.03 * s, 0.52, 0.170 * s), (-0.41 - 0.05 * s, 0.42, 0.150 * s)], [0.115, 0.110, 0.080], [0.165, 0.150, 0.100]), 0.06)
    body.add(loft([(-0.58, 0.84, 0), (-0.640, 0.75, 0), (-0.655, 0.61, 0)], [0.055, 0.062, 0.035], [0.05, 0.055, 0.03]), 0.07)  # tail
    # The cap over her brow.
    f = HEAD
    body.add(ball((-0.055, 0.062, 0), (0.085, 0.050, 0.082), frame=f), 0.03)
    for x, y, z, r in ((0.030, 0.082, 0.0, 0.040), (0.018, 0.078, 0.048, 0.036), (0.018, 0.078, -0.048, 0.036), (-0.05, 0.115, 0.030, 0.045), (-0.05, 0.115, -0.034, 0.045)):
        body.add(ball((x, y, z), (r, r * 0.8, r), frame=f), 0.015)
    # Locks: rounded lumps spread evenly over the fleece, in rows round it, each a little out of line.
    for row, (x, count) in enumerate(((-0.56, 6), (-0.44, 10), (-0.30, 12), (-0.16, 13), (-0.02, 13), (0.12, 13), (0.25, 12), (0.38, 11))):
        k = np.interp(x, barrel.spine[:, 0], np.arange(len(barrel.spine)))
        middle, wide, up, down = (np.interp(k, np.arange(len(barrel.spine)), v) for v in (barrel.spine[:, 1], barrel.across, barrel.up, barrel.down))
        shrink = 0.72 if x < -0.5 else 1.0
        for n in range(count):
            a = math.tau * (n + 0.5 * (row % 2)) / count + 0.22 * math.sin(n * 2.4 + row * 1.7)
            y, z = math.sin(a), math.cos(a)
            _lump(body, (x + 0.030 * math.sin(n * 3.1 + row), middle + 0.95 * y * (up if y > 0 else down) * shrink, 0.95 * z * wide * shrink), 0.078 + 0.012 * math.sin(n * 1.9 + row * 2.3))
    for row, (t, count) in enumerate(((0.30, 9), (0.62, 9), (0.92, 8))):
        k = t * (len(neck.spine) - 1)
        spine = np.array([np.interp(k, np.arange(len(neck.spine)), neck.spine[:, i]) for i in range(3)])
        wide, up, down = (np.interp(k, np.arange(len(neck.spine)), v) for v in (neck.across, neck.up, neck.down))
        for n in range(count):
            a = math.tau * (n + 0.5 * (row % 2)) / count + 0.2 * math.sin(n * 2.1 + row)
            y, z = math.sin(a), math.cos(a)
            tall = y * (up if y > 0 else down)
            _lump(body, spine + (-0.6 * tall, 0.8 * tall, z * wide), 0.066 + 0.010 * math.sin(n * 1.7 + row))
    for s in SIDES:
        for x, y, z in ((0.40, 0.50, 0.20), (0.27, 0.49, 0.215), (0.38, 0.62, 0.225), (-0.30, 0.52, 0.235), (-0.45, 0.50, 0.225), (-0.52, 0.60, 0.20), (-0.36, 0.63, 0.265)):
            _lump(body, (x + 0.03 * s * np.sign(x), y, z * s), 0.066)
    return body


def _lump(body: Body, at, size: float) -> None:
    """A lock of wool, half sunk in the fleece."""
    body.add(ball(at, (size, size * 1.05, size)), 0.060)


WOOL, WARM, SHADE = 0xF5EAD0, 0xEBDCBE, 0xD3C1A0
BLACK, SHEEN = 0x5A5857, 0x545251


def _wool(p):
    coat = ramp(p[:, 1], (0.38, SHADE), (0.62, WARM), (0.92, WOOL))
    fleck = (0.40 * smooth(0.52, 0.74, fbm(p * 11.0 + 5.5, octaves=2)))[:, None]
    return coat * (1 - fleck) + rgb(0xDBC8A6) * fleck


def _black(p):
    return ramp(p[:, 1], (0.0, BLACK), (0.5, BLACK), (1.1, SHEEN))


def build() -> list:
    f = HEAD
    skin, fleece = _skin(), _fleece()

    def mouth(p):
        q = f.into(p)
        line = np.interp(q[:, 0], [0.20, 0.25, 0.33], [-0.072, -0.068, -0.060])
        return np.minimum(0.0050 - np.abs(q[:, 1] - line), (q[:, 0] - 0.215) * 0.1) * 100

    markings = [
        Marking(made_of(skin, fleece), _black, 1.8),
        *(Marking(within(ear, (0.10, 0.032, 0), (0.086, 0.034, 0.045), mirror=False), plain(0x7A5850)) for ear in EARS),
        Marking(mouth, plain(0x2E2826), 0), Marking(within(f, (0.302, -0.002, 0.030), (0.022, 0.010, 0.018)), plain(0x2A2422), 0),
        *eyes(EYES, 0.034, 0.021, lid=0x78706A, iris=0x55382A),
        Marking(lambda p: (0.066 - p[:, 1]) * 10, plain(0x62605F), 1.8, edge=0.3),
    ]

    def wool(p):
        return 1.0 * (made_of(skin, fleece)(p) < 0)

    body = fleece.join(skin)
    fine = body.surface(0.0125, (f.out((0.13, -0.01, 0)), 0.26), (f.out((0.17, -0.02, 0)), 0.20))
    # Locks hang down the fleece, each with a shaded side.
    curls = Strokes(0.110, 0.030, 2.2, 0.17, 0.75, where=wool, across=True, swing=26, bend=0.8, lean=-0.02)
    return beast("sheep", STANDS, dress(body, fine, _wool, markings, 7000, head=(f.out((0.13, -0.01, 0)), 0.24), strokes=[curls], seed=71, shaded=0.10))
