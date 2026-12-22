"""The elephant, for the ivory resource: an African bull walking, his ears half spread and his long tusks forward."""
from __future__ import annotations

import math

import numpy as np

from ..bodies import curve
from ..brush import Strokes
from ..hide import Marking, dress, ramp, rgb, smooth
from ..noise import fbm
from ..sculpt import Body, Frame, ball, loft
from .footing import SIDES, Standing, beast, eyes, made_of, plain, within

STANDS = Standing(0.32325, 180 - 26, 0.215, ((0.30, 0.175), (0.50, -0.175), (-0.36, 0.18), (-0.52, -0.18)), 0.125, 0.50, 0.572)
HEAD = Frame((0.62, 0.86, -0.02), yaw=-10, pitch=0, scale=1.0)
EYES = [Frame(tuple(HEAD.out((0.165, 0.005, 0.166 * s))), HEAD.yaw - 28 * s, 0, 0, 1.0) for s in SIDES]
# An ear hangs from the side of the skull, spread from it and its lower edge held further out, so its face shows from above:
# +X runs back along it, +Y up, +Z to its outer face on the left ear and its inner one on the right.
EARS = [Frame(tuple(HEAD.out((0.015, 0.010, 0.165 * s))), 180 + HEAD.yaw - 34 * s, 0, 20 * s, 1.0) for s in SIDES]
# A fan: level with the crown at its top (0), widest a third of the way down, drawn to a point by the jaw (1). Half its width
# at even steps between.
EAR_TOP, EAR_TALL = 0.210, 0.620
EAR_HALF = (0.130, 0.232, 0.266, 0.246, 0.180, 0.098, 0.030)
# The trunk hangs from the brow and curls back at its tip.
TRUNK = ((0.175, 0.03, 0), (0.285, -0.13, 0), (0.335, -0.31, 0), (0.345, -0.49, 0), (0.340, -0.62, 0), (0.318, -0.715, 0), (0.262, -0.765, 0), (0.200, -0.745, 0))
GIRTH = (0.135, 0.108, 0.086, 0.070, 0.058, 0.050, 0.046, 0.046)
RINGS = 13


def _hide_body() -> Body:
    body = Body()
    # A saddled back: high over the hips and the shoulders.
    body.add(loft([(-0.60, 0.68, 0), (-0.42, 0.70, 0), (-0.12, 0.685, 0), (0.18, 0.675, 0), (0.40, 0.68, 0)],
                  [0.17, 0.285, 0.325, 0.300, 0.215], [0.20, 0.325, 0.300, 0.290, 0.27], [0.20, 0.30, 0.325, 0.300, 0.25],
                  power=2.25, wedge=0.10, cap=0.65), 0.06)
    body.add(ball((-0.36, 0.955, 0), (0.17, 0.06, 0.10)), 0.16)
    body.add(ball((0.26, 0.935, 0), (0.13, 0.05, 0.09)), 0.14)
    # Neck.
    body.add(loft([(0.32, 0.76, 0), (0.46, 0.80, -0.006), (0.58, 0.83, -0.014)], [0.215, 0.185, 0.165], [0.20, 0.175, 0.165], [0.25, 0.225, 0.20]), 0.10)
    for s, step in zip(SIDES, (0.12, -0.08)):
        _foreleg(body, s, step)
    for s, step in zip(SIDES, (-0.08, 0.08)):
        _hindleg(body, s, step)
    for s in SIDES:
        body.carve(ball((-0.18, 0.60, 0.36 * s), (0.055, 0.17, 0.06)), 0.10)
        body.carve(ball((0.17, 0.62, 0.35 * s), (0.04, 0.18, 0.05)), 0.09)
    _head(body)
    body.add(loft([(-0.61, 0.86, 0), (-0.690, 0.76, 0), (-0.705, 0.60, -0.005), (-0.705, 0.44, -0.01)], [0.036, 0.026, 0.019, 0.018],
                  [0.036, 0.026, 0.019, 0.018]), 0.04)
    return body


def _foreleg(body: Body, s: int, step: float) -> None:
    z = 0.175 * s
    body.add(loft([(0.30, 0.78, 0.17 * s), (0.34 + step * 0.2, 0.58, 0.185 * s), (0.36 + step * 0.45, 0.40, z), (0.37 + step * 0.75, 0.24, z), (0.38 + step, 0.10, z)],
                  [0.11, 0.122, 0.106, 0.092, 0.100], [0.15, 0.150, 0.122, 0.100, 0.106]), 0.08)
    _foot(body, 0.38 + step, z)


def _hindleg(body: Body, s: int, step: float) -> None:
    z = 0.18 * s
    body.add(loft([(-0.42, 0.78, 0.16 * s), (-0.41 + step * 0.2, 0.56, 0.185 * s), (-0.42 + step * 0.45, 0.40, z), (-0.455 + step * 0.8, 0.24, z), (-0.44 + step, 0.10, z)],
                  [0.13, 0.135, 0.108, 0.090, 0.098], [0.19, 0.185, 0.135, 0.100, 0.104]), 0.08)
    _foot(body, -0.44 + step, z)


def _foot(body: Body, x: float, z: float) -> None:
    """A round pad, flat below, a little wider than the leg."""
    body.add(loft([(x, 0.12, z), (x + 0.010, 0.05, z), (x + 0.014, -0.05, z)], [0.098, 0.114, 0.118], [0.104, 0.122, 0.126], power=2.2, cap=0.3), 0.03)


def _head(body: Body) -> None:
    f = HEAD
    # A tall skull, domed on both sides of the crown, running down into the trunk.
    body.add(loft([(-0.10, 0.02, 0), (0.02, 0.035, 0), (0.12, 0.01, 0), (0.20, -0.06, 0)], [0.150, 0.180, 0.165, 0.125],
                  [0.15, 0.185, 0.155, 0.10], [0.18, 0.225, 0.215, 0.165], power=2.3, wedge=0.12, cap=0.6, frame=f), 0.08)
    for s in SIDES:
        body.add(ball((0.02, 0.180, 0.065 * s), (0.09, 0.05, 0.06), frame=f), 0.07)  # dome
        body.add(ball((0.130, 0.060, 0.128 * s), (0.065, 0.026, 0.028), frame=f), 0.05)  # brow
        body.add(ball((0.155, 0.004, 0.140 * s), (0.034, 0.026, 0.020), frame=f), 0.03)  # eye
        body.carve(ball((0.055, 0.075, 0.195 * s), (0.055, 0.05, 0.030), frame=f), 0.05)  # temple
        # The sheath a tusk comes out of, and the cheek behind.
        body.add(loft([(0.13, -0.05, 0.105 * s), (0.195, -0.17, 0.115 * s), (0.225, -0.245, 0.122 * s)], [0.060, 0.062, 0.056], [0.070, 0.066, 0.058], frame=f), 0.05)
        body.add(ball((0.05, -0.13, 0.10 * s), (0.09, 0.09, 0.06), frame=f), 0.06)
    # The trunk, ringed.
    steps = 64
    girth = curve(GIRTH, steps)[:, 0]
    along = np.linspace(0, 1, steps)
    ripple = 1 + 0.045 * np.sin(along * RINGS * math.tau) * smooth(0.04, 0.16, along) * (1 - smooth(0.85, 1, along))
    body.add(loft(TRUNK, girth * ripple, girth * ripple, frame=f, steps=steps, cap=0.5), 0.05)
    body.add(ball((0.190, -0.728, 0.0), (0.028, 0.026, 0.044), frame=f), 0.02)
    # Lower lip.
    body.add(loft([(0.09, -0.19, 0), (0.17, -0.255, 0), (0.205, -0.315, 0)], [0.085, 0.055, 0.022], [0.06, 0.045, 0.020], frame=f), 0.05)
    for s, ear in zip(SIDES, EARS):
        # Its spine is straight, for a wide thin section swept along a bend would fold over itself.
        body.add(loft([_ear(t, 0) for t in (0, 0.5, 1)], EAR_HALF, [0.040, 0.038, 0.035, 0.032, 0.030, 0.027, 0.022],
                      side=(1, 0, 0), power=3.2, cap=0.5, frame=ear), 0.03)
        # Its outer face dished, so the rim and the fold along the top stand out.
        body.carve(loft([_ear(t, -0.070 * s) for t in (0.13, 0.46, 0.80)], [0.120, 0.205, 0.182, 0.066], [0.046, 0.046, 0.044, 0.040],
                        side=(1, 0, 0), frame=ear), 0.02)


def _ear(t: float, out: float) -> tuple[float, float, float]:
    """A point on the middle line of an ear, in its frame, from its top (0) to its lower tip (1)."""
    return 0.232 - 0.172 * t, EAR_TOP - EAR_TALL * t, out


def _tusks() -> Body:
    body = Body()
    for s in SIDES:
        body.add(loft([(0.205, -0.20, 0.118 * s), (0.255, -0.325, 0.142 * s), (0.375, -0.435, 0.180 * s), (0.540, -0.465, 0.205 * s), (0.710, -0.405, 0.200 * s)],
                      [0.044, 0.044, 0.038, 0.025, 0.003], [0.044, 0.044, 0.038, 0.025, 0.003], frame=HEAD), 0.010)
    return body


TOP, MID, LOW, WARM = 0xACA294, 0x958C81, 0x7F7770, 0xA49382


def _grey(p):
    coat = ramp(p[:, 1], (0.0, LOW), (0.35, 0x867D74), (0.65, MID), (1.0, TOP))
    # Dust and wear in broad patches.
    dust = (0.55 * smooth(0.50, 0.72, fbm(p * 4.2 + 3.1, octaves=2)))[:, None]
    return coat * (1 - dust) + rgb(WARM) * dust


def build() -> list:
    f = HEAD
    tusks, hide = _tusks(), _hide_body()
    line = f.out(curve(TRUNK, 80))

    def rings(p):
        # Thin dark creases over the front and sides of the trunk, up to the brow.
        gap = np.linalg.norm(p[:, None] - line[None], axis=2)
        k = gap.argmin(axis=1)
        way = np.gradient(line, axis=0)[k]
        along = np.clip(k + np.einsum("ij,ij->i", p - line[k], way) / np.einsum("ij,ij->i", way, way), 0, 79) / 79
        q = f.into(p)
        ahead = q[:, 0] - f.into(line[k])[:, 0] + 0.35 * np.maximum(along - 0.6, 0)
        beat = np.abs((along * RINGS + 0.25) % 1 - 0.5) * 2
        return np.minimum.reduce([(0.17 * np.clip((ahead + 0.035) / 0.06, 0, 1) - beat) * 0.6, (ahead + 0.030) * 3, (along - 0.17) * 4, (0.90 - along) * 4, (np.interp(along, [0, 0.35, 0.5], [0.24, 0.17, 0.12]) - gap.min(axis=1)) * 9])

    def nails(p):
        best = np.full(len(p), -9.0)
        for x, z in STANDS.feet:
            for turn in (-52, 0, 52):
                a = math.radians(turn)
                centre = np.array((x + 0.014 + 0.120 * math.cos(a), 0.012, z + 0.116 * math.sin(a)))
                best = np.maximum(best, 1 - np.linalg.norm((p - centre) / (0.037, 0.040, 0.037), axis=1))
        return best

    def ear_face(p):
        best = np.full(len(p), -9.0)
        for s, ear in zip(SIDES, EARS):
            q = ear.into(p)
            t = (EAR_TOP - q[:, 1]) / EAR_TALL
            middle = _ear(t, 0)[0]
            # Short of the rim all round.
            half = np.interp(t, np.linspace(0, 1, len(EAR_HALF)), EAR_HALF) - 0.040 - 0.25 * np.maximum(0.16 - t, 0)
            best = np.maximum(best, np.minimum((half - np.abs(q[:, 0] - middle)) * 5, np.minimum(q[:, 2] * -s * 20, (0.09 - np.abs(q[:, 2])) * 20)))
        return best

    def ear_paint(p):
        best = np.zeros(len(p))
        for ear in EARS:
            q = ear.into(p)
            # Folds fan out from where the ear is hung.
            fan = 0.75 + 0.25 * np.sin(np.arctan2(q[:, 1] - 0.10, q[:, 0] + 0.06) * 17)
            best = np.where(np.linalg.norm(q, axis=1) < 0.55, fan, best)
        return rgb(0x927F72) + (rgb(0xAC998A) - rgb(0x927F72)) * best[:, None]

    def tuft(p):
        return 1 - np.linalg.norm((p - (-0.705, 0.38, -0.01)) / (0.07, 0.115, 0.07), axis=1)

    markings = [
        Marking(rings, plain(0x7D7167), 0), Marking(ear_face, ear_paint, 0.6, 0.4), Marking(nails, plain(0xC3B196), edge=0.15), Marking(tuft, plain(0x4A423D), 1.8),
        *(Marking(within(eye, (0, 0.002, 0), (0.044, 0.034, 0.05), mirror=False), plain(0x877A6E)) for eye in EYES),
        *eyes(EYES, 0.0225, 0.0115, lid=0x92847A, iris=0x3E2C20),
        Marking(made_of(tusks, hide), _ivory, 0.6, 0.15),
    ]

    body = hide.join(tusks).join(_tuft())
    skin = body.surface(0.0120, *((eye.origin, 0.09) for eye in EYES), *((HEAD.out((0.685, -0.415, 0.200 * s)), 0.07) for s in SIDES))
    # Folds of the hide run across the legs, most of them where they bend.
    folds = Strokes(0.12, 0.009, 0.30, 0.06, 0.75, where=lambda p: (0.25 + 0.75 * smooth(0.10, 0.04, np.abs(p[:, 1] - 0.33))) * (p[:, 1] < 0.52)
                    * (p[:, 0] < 0.62), across=True, swing=8, bend=0.7, lean=-0.17)
    return beast("elephant", STANDS, dress(body, skin, _grey, markings, 6500, head=(f.out((0.15, 0, 0)), 0.25), strokes=[folds], seed=53, shaded=0.16))


def _tuft() -> Body:
    return Body().add(loft([(-0.705, 0.47, -0.01), (-0.708, 0.40, -0.01), (-0.705, 0.33, -0.012), (-0.700, 0.275, -0.012)],
                           [0.016, 0.036, 0.030, 0.005], [0.016, 0.036, 0.030, 0.005]), 0.02)


def _ivory(p):
    forward = HEAD.into(p)[:, 0]
    return ramp(forward, (0.22, 0xD2B57E), (0.40, 0xEAD5A6), (0.66, 0xF3E6C6))
