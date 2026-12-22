"""The cow: black and white, standing with her head up and turned a little to the camera."""
from __future__ import annotations

import numpy as np

from ..hide import Marking, dress, ramp, spots
from ..sculpt import Body, Frame, ball, loft
from .footing import HERD, SIDES, Standing, beast, cloven, eyes, plain, within


STANDS = Standing(0.306, 16, 0.15, ((0.41, 0.135), (0.36, -0.135), (-0.58, 0.14), (-0.50, -0.14)), 0.07, 0.45, HERD)
COW_HEAD = Frame((0.81, 1.01, 0.06), yaw=24, pitch=-38, scale=1.05)


COW_EARS = [Frame(tuple(COW_HEAD.out((-0.075, 0.035, 0.075 * s))), COW_HEAD.yaw + 102 * s, -9, -48 * s, COW_HEAD.scale) for s in SIDES]
COW_EYES = [Frame(tuple(COW_HEAD.out((0.076, 0.004, 0.10 * s))), COW_HEAD.yaw - 10 * s, COW_HEAD.pitch + 14, 0, COW_HEAD.scale) for s in SIDES]


def cow_body() -> Body:
    body = Body()
    # Barrel: hip to brisket, deep in the belly, narrower along the back than below.
    body.add(loft([(-0.62, 0.80, 0), (-0.42, 0.77, 0), (-0.18, 0.72, 0), (0.08, 0.70, 0), (0.32, 0.72, 0), (0.50, 0.70, 0)],
                  [0.135, 0.225, 0.29, 0.295, 0.24, 0.15], [0.14, 0.225, 0.255, 0.255, 0.275, 0.20],
                  [0.14, 0.26, 0.345, 0.34, 0.31, 0.23], power=2.3, wedge=0.16, cap=0.6), 0.05)
    # Hip bones, the tail's root, the withers and the ridge of the back between.
    for s in SIDES:
        body.add(ball((-0.40, 0.945, 0.175 * s), (0.07, 0.04, 0.05)), 0.12)
        body.add(ball((-0.62, 0.885, 0.085 * s), (0.05, 0.05, 0.035)), 0.10)
    body.add(loft([(-0.66, 0.95, 0), (-0.40, 0.985, 0), (0.0, 0.955, 0), (0.34, 0.99, 0)], [0.035] * 4, [0.03] * 4), 0.12)
    # Neck and dewlap.
    body.add(loft([(0.34, 0.80, 0), (0.51, 0.865, 0.005), (0.65, 0.945, 0.03), (0.74, 0.985, 0.05)],
                  [0.16, 0.135, 0.11, 0.085], [0.17, 0.15, 0.115, 0.075], [0.27, 0.23, 0.165, 0.12]), 0.12)
    body.add(loft([(0.52, 0.52, 0), (0.60, 0.62, 0.005), (0.68, 0.76, 0.02)], [0.045, 0.032, 0.025], [0.07, 0.055, 0.05]), 0.12)
    for s in SIDES:
        _cow_foreleg(body, s, 0.03 if s > 0 else -0.02)
        _cow_hindleg(body, s, -0.05 if s > 0 else 0.03)
    # The hollow of the flank before the thigh, and the one behind the shoulder.
    for s in SIDES:
        body.carve(ball((-0.245, 0.80, 0.315 * s), (0.10, 0.09, 0.07)), 0.12)
        body.carve(ball((0.185, 0.80, 0.335 * s), (0.045, 0.17, 0.07)), 0.12)
    # Udder and teats.
    body.add(ball((-0.30, 0.41, 0), (0.15, 0.125, 0.135)), 0.04)
    for x in (-0.375, -0.25):
        for s in SIDES:
            body.add(loft([(x, 0.33, 0.06 * s), (x - 0.005, 0.235, 0.066 * s)], [0.024, 0.016], [0.024, 0.016]), 0.03)
    _cow_head(body)
    # Tail, with its switch.
    body.add(loft([(-0.64, 0.945, 0), (-0.735, 0.90, 0.01), (-0.79, 0.72, 0.04), (-0.80, 0.52, 0.06)],
                  [0.038, 0.032, 0.025, 0.022], [0.038, 0.032, 0.025, 0.022]), 0.05)
    body.add(loft([(-0.80, 0.53, 0.06), (-0.81, 0.42, 0.07), (-0.80, 0.31, 0.075), (-0.79, 0.21, 0.08)],
                  [0.021, 0.046, 0.042, 0.006], [0.021, 0.046, 0.042, 0.006]), 0.02)
    return body


def _cow_foreleg(body: Body, s: int, step: float) -> None:
    x, z = 0.36, 0.135 * s
    body.add(loft([(0.37, 0.86, 0.125 * s), (0.42, 0.68, 0.155 * s), (0.355 + step * 0.2, 0.52, 0.145 * s)],
                  [0.075, 0.085, 0.07], [0.10, 0.135, 0.095]), 0.10)
    body.add(loft([(0.36 + step * 0.2, 0.58, 0.14 * s), (x + step * 0.45, 0.42, z), (x + step * 0.7 + 0.005, 0.30, z)],
                  [0.075, 0.062, 0.053], [0.095, 0.070, 0.058]), 0.05)
    body.add(ball((x + step * 0.7 + 0.008, 0.285, z), (0.056, 0.052, 0.055)), 0.04)
    body.add(loft([(x + step * 0.7 + 0.002, 0.28, z), (x + step * 0.85, 0.18, z), (x + step, 0.09, z)],
                  [0.049, 0.042, 0.047], [0.052, 0.044, 0.049]), 0.03)
    cloven(body, x + step, z)


def _cow_hindleg(body: Body, s: int, step: float) -> None:
    z = 0.14 * s
    body.add(loft([(-0.47, 0.88, 0.11 * s), (-0.47, 0.68, 0.145 * s), (-0.45 + step * 0.2, 0.52, 0.15 * s)],
                  [0.09, 0.10, 0.07], [0.15, 0.175, 0.13]), 0.10)
    body.add(loft([(-0.44 + step * 0.2, 0.56, 0.148 * s), (-0.50 + step * 0.4, 0.43, z), (-0.565 + step * 0.6, 0.335, z)],
                  [0.08, 0.064, 0.05], [0.13, 0.095, 0.066]), 0.06)
    # The hock's point stands out behind.
    body.add(loft([(-0.61 + step * 0.6, 0.375, z), (-0.572 + step * 0.65, 0.30, z)], [0.034, 0.047], [0.034, 0.056]), 0.05)
    body.add(loft([(-0.572 + step * 0.65, 0.31, z), (-0.560 + step * 0.85, 0.19, z), (-0.55 + step, 0.09, z)],
                  [0.047, 0.041, 0.048], [0.056, 0.047, 0.050]), 0.03)
    cloven(body, -0.55 + step, z)


def _cow_head(body: Body) -> None:
    f = COW_HEAD
    # Skull to muzzle: broad and flat across the brow, narrow over the nose, square at the lips.
    body.add(loft([(-0.09, 0.0, 0), (0.0, 0.0, 0), (0.115, -0.012, 0), (0.22, -0.022, 0), (0.30, -0.028, 0)],
                  [0.082, 0.102, 0.080, 0.064, 0.070], [0.066, 0.078, 0.066, 0.052, 0.050], [0.09, 0.122, 0.112, 0.090, 0.074],
                  power=2.7, wedge=-0.06, cap=0.45, frame=f), 0.10)
    # Cheeks and jaw.
    for s in SIDES:
        body.add(ball((0.0, -0.075, 0.058 * s), (0.085, 0.065, 0.034), frame=f), 0.05)
        body.add(ball((0.055, 0.038, 0.083 * s), (0.045, 0.022, 0.02), frame=f), 0.03)  # brow
        body.add(ball((0.074, 0.003, 0.086 * s), (0.034, 0.024, 0.018), frame=f), 0.02)  # eye
        body.carve(ball((0.347, -0.012, 0.050 * s), (0.016, 0.012, 0.015), frame=f), 0.01)  # nostril
        ear = COW_EARS[s > 0]
        body.add(loft([(0, 0, 0), (0.07, 0.004, 0), (0.15, -0.002, 0), (0.215, -0.012, 0)], [0.030, 0.072, 0.066, 0.010],
                      [0.022, 0.022, 0.018, 0.008], frame=ear), 0.02)
        # The ear's cup opens forward.
        body.carve(loft([(0.05, 0.022, 0), (0.11, 0.024, 0), (0.18, 0.012, 0)], [0.024, 0.045, 0.018],
                        [0.018, 0.020, 0.012], frame=ear), 0.012)
    body.add(ball((0.315, -0.030, 0), (0.032, 0.054, 0.076), power=3.4, frame=f), 0.03)
    # The poll's tuft.
    body.add(ball((-0.085, 0.062, 0), (0.05, 0.028, 0.045), frame=f), 0.03)
    body.add(ball((-0.02, 0.080, 0.012), (0.045, 0.016, 0.026), frame=f), 0.02)


COW_WHITE, COW_WARM, COW_SHADE = 0xEADFCC, 0xE9DBC4, 0xE0CDB2
COW_BLACK, COW_SHEEN = 0x4B4B4D, 0x414142


def _cow_white(p):
    return ramp(p[:, 1], (0.05, 0xD2BFA6), (0.35, COW_SHADE), (0.6, COW_WARM), (0.95, COW_WHITE))


def _cow_black(p):
    return ramp(p[:, 1], (0.45, 0x515152), (0.7, COW_BLACK), (0.98, COW_SHEEN))


def _pink(p):
    return ramp(p[:, 1], (0.28, 0xD08E82), (0.45, 0xE2A99C), (0.9, 0xDDA99C))


def build() -> list:
    f = COW_HEAD
    patches = spots(
        # The rump, down the back of the thighs, and round the tail's root.
        ((-0.66, 0.96, 0.02), (0.15, 0.13, 0.20)), ((-0.68, 0.74, 0.10), (0.10, 0.22, 0.12)), ((-0.68, 0.76, -0.12), (0.10, 0.18, 0.12)),
        # The spot on the thigh.
        ((-0.475, 0.70, 0.26), (0.065, 0.10, 0.12)),
        # The barrel patch, over the back.
        ((-0.10, 0.78, 0.26), (0.19, 0.22, 0.20)), ((-0.05, 0.60, 0.28), (0.15, 0.15, 0.16)), ((-0.24, 0.86, 0.20), (0.10, 0.08, 0.12)),
        ((-0.02, 0.98, 0.0), (0.26, 0.14, 0.24)),
        ((-0.16, 0.74, -0.26), (0.22, 0.25, 0.22)), ((0.02, 0.60, -0.26), (0.11, 0.12, 0.14)),
        ragged=0.34, scale=13)
    shoulder = spots(
        ((0.64, 0.86, 0.02), (0.20, 0.30, 0.30)), ((0.47, 0.76, 0.20), (0.115, 0.17, 0.17)), ((0.395, 0.60, 0.20), (0.062, 0.18, 0.12)), ((0.53, 0.66, 0.13), (0.085, 0.13, 0.11)),
        ((0.48, 0.72, -0.20), (0.13, 0.22, 0.17)), ((0.42, 0.52, -0.19), (0.05, 0.10, 0.10)), ragged=0.22, scale=13)

    def head(p):
        q = f.into(p)
        near = 0.24 - np.linalg.norm(q - (0.05, -0.03, 0), axis=1)
        return np.minimum(np.minimum(q[:, 0] + 0.13, 0.215 - q[:, 0]), near) * 8

    def blaze(p):
        q = f.into(p)
        half = np.interp(q[:, 0], [-0.17, -0.05, 0.05, 0.13, 0.20, 0.25], [0.035, 0.062, 0.034, 0.030, 0.055, 0.14])
        front = np.minimum(q[:, 1] + 0.02 + 4 * np.maximum(q[:, 0] - 0.16, 0), q[:, 0] + 0.17)
        return np.minimum((half - np.abs(q[:, 2] + 0.004 * np.sin(q[:, 0] * 60))) * 4, front * 4)

    def ears(p):
        return np.max([np.minimum(q[:, 0] - 0.004, 0.10 - np.abs(q[:, 1:]).max(axis=1)) for q in (ear.into(p) for ear in COW_EARS)], axis=0) * 8

    def lips(p):
        q = f.into(p)
        return np.minimum(0.0035 - np.abs(q[:, 1] + 0.072 + 0.12 * np.maximum(0.33 - q[:, 0], 0)), (q[:, 0] - 0.26) * 0.1) * 100

    def udder(p):
        return 1 - np.linalg.norm((p - (-0.30, 0.35, 0)) / (0.18, 0.15, 0.165), axis=1)

    def hooves(p):
        return (0.066 - p[:, 1]) * 10

    markings = [
        Marking(patches, _cow_black, 1.8), Marking(shoulder, _cow_black, 1.8), Marking(head, _cow_black, 1.8), Marking(blaze, _cow_white),
        Marking(ears, plain(0x4C4B4D), 1.8),
        Marking(within(f, (0.345, 0.000, 0), (0.062, 0.062, 0.13)), _pink, edge=0.4),
        Marking(within(f, (0.342, -0.008, 0.057), (0.030, 0.0135, 0.021)), plain(0x4A2A28), 0),
        Marking(lips, plain(0x6B4A44), 0),
        # Lids lighter than the coat, so a dark eye still shows on a black face.
        *eyes(COW_EYES, 0.036, 0.022, lid=0x746A62, iris=0x352622),
        *(Marking(within(ear, (0.10, 0.03, 0), (0.085, 0.035, 0.050), mirror=False), plain(0x6E554B), edge=0.5) for ear in COW_EARS),
        Marking(udder, _pink), Marking(hooves, lambda p: ramp(p[:, 1], (0.0, 0x6E5B4B), (0.066, 0x978067)), edge=0.3),
    ]

    body = cow_body()
    skin = body.surface(0.0125, (f.out((0.12, 0, 0)), 0.28), (f.out((0.2, -0.02, 0)), 0.21))
    return beast("cow", STANDS, dress(body, skin, _cow_white, markings, 6000, head=(f.out((0.12, 0, 0)), 0.26), seed=11))
