"""The horse: a chestnut mare standing, with a cream mane and tail in thick locks, a white blaze and four white socks."""
from __future__ import annotations

import numpy as np

from ..bodies import curve
from ..brush import Strokes
from ..hide import Marking, dress, ramp, rgb, smooth
from ..sculpt import Body, Frame, ball, loft
from .footing import HERD, SIDES, Standing, beast, eyes, made_of, plain, within

STANDS = Standing(0.31875, 180 - 22, 0.10, ((0.33, 0.125), (0.42, -0.125), (-0.44, 0.13), (-0.58, -0.13)), 0.065, 0.56, HERD)
HEAD = Frame((0.785, 1.235, -0.045), yaw=-18, pitch=-44, scale=1.08)
EYES = [Frame(tuple(HEAD.out((0.085, 0.022, 0.082 * s))), HEAD.yaw + 6 * s, HEAD.pitch + 22, 0, HEAD.scale) for s in SIDES]
EARS = [Frame(tuple(HEAD.out((-0.080, 0.050, 0.050 * s))), HEAD.yaw + 8 * s, 78, 0, HEAD.scale) for s in SIDES]
# The camera's side, over which the mane falls.
NEAR = -1
CREST = ((0.34, 1.020, 0), (0.45, 1.095, 0), (0.56, 1.185, -0.008), (0.66, 1.275, -0.022), (0.72, 1.325, -0.034))


def _trunk() -> Body:
    body = Body()
    body.add(loft([(-0.56, 0.82, 0), (-0.40, 0.80, 0), (-0.15, 0.755, 0), (0.10, 0.75, 0), (0.33, 0.765, 0), (0.47, 0.745, 0)],
                  [0.135, 0.205, 0.215, 0.215, 0.185, 0.125], [0.155, 0.230, 0.232, 0.232, 0.240, 0.17],
                  [0.155, 0.235, 0.235, 0.245, 0.255, 0.20], power=2.2, wedge=0.08, cap=0.65), 0.05)
    for s in SIDES:
        body.add(ball((-0.40, 0.915, 0.10 * s), (0.14, 0.085, 0.08)), 0.12)  # croup
        body.add(ball((0.47, 0.74, 0.075 * s), (0.075, 0.11, 0.065)), 0.08)  # breast
    # Neck: a clean arch, deep where it leaves the shoulder and lean at the throat.
    body.add(loft([(0.32, 0.86, 0), (0.46, 0.965, 0), (0.59, 1.085, -0.01), (0.69, 1.19, -0.026), (0.750, 1.250, -0.036)],
                  [0.150, 0.116, 0.094, 0.080, 0.070], [0.17, 0.140, 0.115, 0.092, 0.074], [0.250, 0.215, 0.165, 0.118, 0.085]), 0.10)
    for s in SIDES:
        _foreleg(body, s, -0.045 if s > 0 else 0.045)
        _hindleg(body, s, 0.07 if s > 0 else -0.07)
        body.carve(ball((-0.21, 0.70, 0.264 * s), (0.08, 0.12, 0.06)), 0.10)
        body.carve(ball((0.19, 0.83, 0.250 * s), (0.04, 0.14, 0.05)), 0.10)
    _head(body)
    return body


def _foreleg(body: Body, s: int, step: float) -> None:
    z = 0.125 * s
    body.add(loft([(0.34, 0.90, 0.11 * s), (0.40, 0.72, 0.135 * s), (0.345 + step * 0.2, 0.565, 0.130 * s)],
                  [0.070, 0.080, 0.062], [0.11, 0.135, 0.088]), 0.10)
    body.add(loft([(0.35 + step * 0.2, 0.61, 0.130 * s), (0.355 + step * 0.45, 0.46, z), (0.36 + step * 0.65, 0.345, z)],
                  [0.066, 0.053, 0.045], [0.086, 0.062, 0.052]), 0.05)
    body.add(ball((0.367 + step * 0.65, 0.335, z), (0.049, 0.048, 0.046)), 0.03)
    body.add(loft([(0.358 + step * 0.65, 0.33, z), (0.352 + step * 0.85, 0.22, z), (0.35 + step, 0.13, z)],
                  [0.040, 0.034, 0.041], [0.044, 0.037, 0.046]), 0.025)
    _hoof(body, 0.35 + step, z)


def _hindleg(body: Body, s: int, step: float) -> None:
    z = 0.13 * s
    body.add(loft([(-0.46, 0.90, 0.10 * s), (-0.44, 0.72, 0.140 * s), (-0.39 + step * 0.2, 0.585, 0.142 * s)],
                  [0.09, 0.098, 0.064], [0.155, 0.175, 0.115]), 0.10)
    body.add(loft([(-0.385 + step * 0.2, 0.62, 0.142 * s), (-0.47 + step * 0.5, 0.49, 0.135 * s), (-0.555 + step * 0.7, 0.39, z)],
                  [0.070, 0.056, 0.042], [0.118, 0.084, 0.058]), 0.06)
    body.add(loft([(-0.585 + step * 0.7, 0.42, z), (-0.555 + step * 0.72, 0.35, z)], [0.028, 0.041], [0.026, 0.050]), 0.03)
    body.add(loft([(-0.555 + step * 0.7, 0.37, z), (-0.535 + step * 0.85, 0.24, z), (-0.52 + step, 0.13, z)],
                  [0.041, 0.036, 0.042], [0.050, 0.041, 0.047]), 0.03)
    _hoof(body, -0.52 + step, z)


def _hoof(body: Body, x: float, z: float) -> None:
    """A fetlock, the pastern sloping forward from it, and a single hoof widening to the ground."""
    body.add(ball((x - 0.004, 0.125, z), (0.048, 0.040, 0.043)), 0.02)
    body.add(loft([(x, 0.125, z), (x + 0.030, 0.070, z)], [0.038, 0.042], [0.040, 0.044]), 0.02)
    body.add(loft([(x + 0.026, 0.075, z), (x + 0.042, 0.03, z), (x + 0.052, -0.035, z)], [0.044, 0.052, 0.058], [0.047, 0.058, 0.066],
                  power=2.4, cap=0.35), 0.010)


def _head(body: Body) -> None:
    f = HEAD
    # Long and dry: broad at the brow, tapering, then a soft square muzzle.
    body.add(loft([(-0.09, 0.0, 0), (0.0, 0.002, 0), (0.11, -0.008, 0), (0.22, -0.020, 0), (0.32, -0.028, 0), (0.375, -0.034, 0)],
                  [0.066, 0.086, 0.070, 0.052, 0.054, 0.045], [0.056, 0.068, 0.060, 0.047, 0.045, 0.035],
                  [0.085, 0.112, 0.098, 0.068, 0.060, 0.044], power=2.4, cap=0.5, frame=f), 0.06)
    for s in SIDES:
        body.add(ball((0.0, -0.070, 0.044 * s), (0.080, 0.068, 0.030), frame=f), 0.04)  # cheek
        body.add(ball((0.075, 0.044, 0.062 * s), (0.045, 0.015, 0.020), frame=f), 0.03)  # brow
        body.add(ball((0.084, 0.020, 0.066 * s), (0.030, 0.021, 0.018), frame=f), 0.02)  # eye
        body.add(ball((0.345, -0.012, 0.036 * s), (0.030, 0.024, 0.018), frame=f), 0.02)  # nostril
        body.carve(ball((0.362, -0.010, 0.050 * s), (0.016, 0.012, 0.012), frame=f), 0.010)
        ear = EARS[s > 0]
        # Pricked, its cup open forward and a little out.
        side = (0, 0.45 * s, 0.89)
        out = np.array([0.0, -0.89, 0.45 * s])
        body.add(loft([(-0.02, 0, 0), (0.040, 0, 0), (0.09, -0.004, 0), (0.145, -0.012, -0.004 * s)], [0.030, 0.043, 0.034, 0.005],
                      [0.024, 0.025, 0.019, 0.005], side=side, frame=ear), 0.02)
        body.carve(loft([np.array((x, 0, 0)) + out * d for x, d in ((0.03, 0.026), (0.07, 0.024), (0.120, 0.012))], [0.018, 0.026, 0.010],
                        [0.018, 0.018, 0.008], side=side, frame=ear), 0.008)


def _lock(body: Body, points, wide: float, thick: float, side, blend: float = 0.006) -> None:
    """A lock of hair along points, wide along side, full at first and drawn to a point."""
    body.add(loft(points, [wide * 0.80, wide, wide * 0.66, 0.004], [thick * 0.8, thick, thick * 0.80, 0.004], side=side, cap=0.7), blend)


def _hair() -> Body:
    body = Body()
    # The crest the mane grows from.
    body.add(loft(CREST, [0.034, 0.040, 0.040, 0.040, 0.036], [0.030, 0.036, 0.038, 0.038, 0.030]), 0.02)
    # Locks over the near side, long and short in turn, and a shorter fall on the far one.
    roots = curve(CREST, 9)
    flow = np.gradient(roots, axis=0)
    flow /= np.linalg.norm(flow, axis=1, keepdims=True)
    long = (0.10, 0.24, 0.20, 0.38, 0.26, 0.40, 0.26, 0.33, 0.20)
    for k, (root, way) in enumerate(zip(roots, flow)):
        for side, share in ((NEAR, 1.0), (-NEAR, 0.62)):
            fall = long[k] * share
            # Out over the crest, then down the neck, swept back.
            girth = np.interp(k, [0, 4, 8], [0.150, 0.118, 0.096]) + (0.012 if k % 2 else -0.004)
            points = [root + (0, 0.012, 0.012 * side), root + (-0.018, -0.045, girth * 0.72 * side),
                      root + (-0.030, -0.045 - fall * 0.5, girth * 1.08 * side), root + (-0.050, -0.045 - fall, girth * 1.12 * side)]
            _lock(body, points, 0.042, 0.027, way)
    # Forelock, parted over the brow.
    f = HEAD
    for z, reach, swing in ((0.0, 0.17, -0.012), (0.034, 0.13, 0.030), (-0.034, 0.145, -0.030)):
        points = f.out([(-0.10, 0.075, z * 0.6), (-0.03, 0.088, z), (0.04, 0.078, z + swing * 0.5), (reach - 0.03, 0.060, z + swing)])
        _lock(body, points, 0.036, 0.020, f.axes @ np.array([0.0, 0, 1.0]))
    # Tail: a full fall from the dock in overlapping locks.
    body.add(loft([(-0.60, 0.955, 0), (-0.675, 0.955, -0.006), (-0.735, 0.86, -0.012), (-0.755, 0.68, -0.02), (-0.755, 0.52, -0.028)],
                  [0.040, 0.050, 0.062, 0.066, 0.040], [0.040, 0.050, 0.058, 0.056, 0.030]), 0.02)
    for x, z, length, lean in ((-0.045, 0.0, 0.60, -0.06), (0.0, 0.050, 0.52, 0.0), (0.0, -0.055, 0.66, -0.02), (-0.045, 0.045, 0.50, -0.05),
                               (-0.050, -0.045, 0.54, -0.075), (0.030, 0.0, 0.58, 0.02)):
        points = [(-0.690 + x * 0.4, 0.93, z * 0.5), (-0.755 + x, 0.80, -0.012 + z), (-0.765 + x + lean * 0.4, 0.80 - length * 0.5, -0.022 + z * 1.1),
                  (-0.745 + x + lean, 0.86 - length, -0.034 + z * 0.8)]
        _lock(body, points, 0.044, 0.034, (0.3, 0, 1))
    return body


RED, LIGHT, DEEP = 0xAE6A4A, 0xB8704A, 0xA0644A
CREAM, SOCK, HOOF = 0xECCF94, 0xE2D6C2, 0x6E655E


def _chestnut(p):
    coat = ramp(p[:, 1], (0.45, DEEP), (0.75, RED), (1.02, LIGHT), (1.35, RED))
    dusk = (0.45 * (1 - smooth(0.30, 0.55, p[:, 1])))[:, None]
    return coat * (1 - dusk) + rgb(0x8A563F) * dusk


def _cream(p):
    return ramp(p[:, 1], (0.3, 0xCDAA6C), (0.75, 0xE2C284), (1.1, CREAM), (1.4, 0xF2DCA6))


def build() -> list:
    f = HEAD
    hair, trunk = _hair(), _trunk()

    def blaze(p):
        q = f.into(p)
        half = np.interp(q[:, 0], [-0.04, 0.03, 0.10, 0.22, 0.32, 0.40], [0.010, 0.030, 0.026, 0.021, 0.030, 0.030])
        return np.minimum((half - np.abs(q[:, 2] + 0.003 * np.sin(q[:, 0] * 50))) * 4, np.minimum(q[:, 1] + 0.006, q[:, 0] + 0.05) * 4)

    def muzzle(p):
        q = f.into(p)
        return np.minimum(q[:, 0] - 0.275 - 0.25 * (q[:, 1] + 0.03) + 0.010 * np.sin(q[:, 1] * 70), 0.45 - np.linalg.norm(q, axis=1)) * 10

    def mouth(p):
        q = f.into(p)
        return np.minimum(0.0045 - np.abs(q[:, 1] + 0.058), (q[:, 0] - 0.30) * 0.1) * 100

    def socks(p):
        around = np.arctan2(p[:, 2] - np.where(p[:, 2] > 0, 0.128, -0.128), p[:, 0] - np.where(p[:, 0] > 0, 0.36, -0.53))
        return (0.265 + 0.030 * np.sin(around * 3) - p[:, 1]) * 8

    markings = [
        Marking(muzzle, plain(0x857A74)), Marking(blaze, plain(0xF0E6DA)), Marking(mouth, plain(0x463C38), 0),
        Marking(within(f, (0.364, -0.010, 0.052), (0.020, 0.015, 0.020)), plain(0x3A2E2C), 0),
        *(Marking(within(ear, (0.08, -0.035, 0.014 * s), (0.062, 0.030, 0.030), mirror=False), plain(0x6E3E2C)) for s, ear in zip(SIDES, EARS)),
        *eyes(EYES, 0.030, 0.0185, lid=0x7A4630, iris=0x3A241A),
        Marking(socks, plain(SOCK)), Marking(lambda p: (0.066 - p[:, 1]) * 10, plain(HOOF), 1.8, edge=0.3),
        Marking(made_of(hair, trunk), _cream),
    ]

    def locks(p):
        return 1.0 * (made_of(hair, trunk)(p) > 0)

    body = trunk.join(hair)
    skin = body.surface(0.0115, (f.out((0.15, -0.01, 0)), 0.28), (f.out((0.18, -0.02, 0)), 0.22))
    return beast("horse", STANDS, dress(body, skin, _chestnut, markings, 7000, head=(f.out((0.16, -0.02, 0)), 0.26),
                                        strokes=[Strokes(0.17, 0.013, 2.4, 0.22, 0.75, where=locks, swing=6)], seed=41))
