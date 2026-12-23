"""The ore carts at the mines, after the chosen concepts in docs/resource-concepts/mine-carts/: the mine's two-wheeled wooden hand cart,
the shaft mine's long iron trough on timber sills, and the modern mine's squat steel wagon. Each stands loaded with the mineral of its
tile, one load (loads.py) for each mineral the mine can work and one of plain rock for any other resource or none (the scene extra beside).

A cart and its loads are banks (named bank_*) with one origin and no carrier of their own, so every point of both follows the ground
under it by the same rule: they lean with a slope together and never part (ImprovementRenderer.Contours.cs). A cart's own axes: +X along
it, +Z one of its long sides."""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import surface
from .kit_town import PLAIN, Part, at, ngon, shade, srgb
from .loads import Load, Tub

CART, LOAD = "bank_cart", "bank_load"
# What each mine can work that has a load of its own.
ANCIENT = ("iron", "lead", "silver", "copper", "gold", "coal", "gems")
MODERN = (*ANCIENT, "bauxite", "uranium")


def tones(*hexes):
    return [srgb(c) for c in hexes]


OAK = tones(0x8F6C4C, 0x84613F, 0x9A7653, 0x7C5C3E)
HANDLE = tones(0x9A7653, 0x8F6C4C)
IRON = tones(0x55504E, 0x4C4846, 0x5E5956)
TROUGH = tones(0x5F5650, 0x574F4A, 0x685F58)
RIM = tones(0x857363, 0x7A6959)
SILL = tones(0x7E5F45, 0x73563E)
STEEL = tones(0x64757F, 0x5B6B75, 0x6D7E88)
LIP = tones(0x8496A0, 0x7B8D97)
ORANGE = tones(0xB9643A, 0xAD5B34)
FRAME = tones(0x4A4644, 0x54504D)


class Cart(Part):
    """A cart, less the faces nobody can see."""

    def finish(self):
        ob = super().finish()
        surface.drop_unseen([ob])
        return ob


@dataclass(frozen=True)
class Box(Tub):
    """The open box of a cart, and its boards."""

    def at(self, t):
        """Half length, half width and height at the share t of the way up."""
        return tuple(a + (b - a) * t for a, b in (self.length, self.width, self.height))

    def wall(self, p: Part, end: bool, side, lo, hi, of, thick=0.005, out=0.0, near=-1.0, far=1.0, spread=0.05):
        """A board of the wall from lo to hi of the way up, on a long side or an end; near and far bound it along the wall, in shares of
        its half length. out stands it proud of the wall."""
        points = []
        for t in (lo, hi):
            u, w, y = self.at(t)
            along, across = (w, u) if end else (u, w)
            for a in (near * along, far * along):
                for b in (across + out, across - thick):
                    points.append((side * b, y, a) if end else (a, y, side * b))
        return p.weather(p.hull(points, PLAIN, of[0]), PLAIN, p.random.choice(of), spread, 0.06)

    def corner(self, p: Part, sx, sz, lo, hi, of, out=0.0025, back=0.009):
        """An iron up a corner."""
        points = [(sx * (u + a), y, sz * (w + b)) for u, w, y in (self.at(lo), self.at(hi)) for a in (out, -back) for b in (out, -back)]
        return p.weather(p.hull(points, PLAIN, of[0]), PLAIN, p.random.choice(of), 0.05, 0.08)

    def floor(self, p: Part, rgb):
        u, w, y = self.at(0.0)
        p.box(-u, u, y - 0.004, y + 0.001, -w, w, PLAIN, rgb)


def bar(p: Part, x0, x1, y0, y1, z0, z1, tone, worn=0.08):
    return p.weather(p.box(x0, x1, y0, y1, z0, z1, PLAIN, tone), PLAIN, tone, 0.06, worn)


def wheel(p: Part, x, y, z, side, r, wide, rim, face, n=12, hub=0.34, dish=0.8):
    """A wheel with its middle at (x, y) and its inner face at side * z, turning about Z: a rim, a face of another tone in it, and a hub."""
    def disc(r0, r1, z0, z1, tone, count):
        return p.hull([(x + u * k, y + v * k, side * d) for u, v in ngon(1.0, count, math.pi / count) for k, d in ((r0, z0), (r1, z1))], PLAIN, tone)
    disc(r, r, z, z + wide, rim, n)
    p.sheet([(x + u, y + v, side * (z + wide + 0.0004)) for u, v in ngon(r * dish, n, math.pi / n)], PLAIN, face, (0, 0, side))
    disc(r * hub, r * hub * 0.8, z, z + wide + 0.004, shade(rim, 1.15), 6)


def stud(p: Part, x, y, z, rgb, r=0.0024, up=0.002):
    p.cone(x, z, r, y, y + up, PLAIN, rgb, n=4)


def rivet(p: Part, box: Box, u, t, side, rgb, out=0.0006, r=0.0016):
    """A rivet head on a long side: a small square a little proud of it."""
    half, w, y = box.at(t)
    p.sheet([(u * half + a * r, y + b * r, side * (w + out)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], PLAIN, rgb, (0, 0, side))


# --- the mine's hand cart -------------------------------------------------------------------------------------------

HAND = Box((0.046, 0.066), (0.032, 0.052), (0.027, 0.086))


def hand_cart(name, seed=61):
    p = Cart(name, seed)
    box = HAND
    box.floor(p, shade(OAK[1], 0.6))
    for end in (False, True):
        for side in (-1, 1):
            for k in range(3):
                box.wall(p, end, side, k / 3 + (0.012 if k else 0.0), (k + 1) / 3, OAK, out=p.random.uniform(-0.0006, 0.0008), spread=0.09)
    u, w, y = box.at(1.0)
    for side in (-1, 1):
        # The rim's boards, and an iron up each corner with a cap on it.
        bar(p, -u - 0.001, u + 0.001, y - 0.001, y + 0.0045, side * w - 0.0042, side * w + 0.0042, OAK[2])
        bar(p, side * u - 0.0042, side * u + 0.0042, y - 0.001, y + 0.004, -w, w, OAK[2])
        for sz in (-1, 1):
            box.corner(p, side, sz, 0.0, 1.0, IRON)
            bar(p, side * u - 0.0088, side * u + 0.0088, y - 0.006, y + 0.0062, sz * w - 0.0088, sz * w + 0.0088, IRON[2], 0.2)
            stud(p, side * u, y + 0.0062, sz * w, shade(IRON[2], 1.35))
    for side in (-1, 1):
        # The handles run under the body and rest on the ground before it.
        p.weather(p.beam((0.074, 0.0285, side * 0.024), (-0.104, 0.006, side * 0.026), 0.0075, PLAIN, HANDLE[0]), PLAIN, p.random.choice(HANDLE), 0.07, 0.08)
        wheel(p, 0.004, 0.0295, 0.0455, side, 0.031, 0.0075, IRON[0], OAK[2], n=14)
        p.box(-0.0205, 0.0285, 0.0265, 0.0325, side * 0.0525 - 0.0012, side * 0.0525 + 0.0022, PLAIN, IRON[1])  # the iron across its boards
    p.beam((0.004, 0.0295, -0.047), (0.004, 0.0295, 0.047), 0.006, PLAIN, IRON[1])
    return p


# --- the shaft mine's trough ----------------------------------------------------------------------------------------

TROUGH_BOX = Box((0.058, 0.08), (0.03, 0.049), (0.0285, 0.08))


def trough_cart(name, seed=62):
    p = Cart(name, seed)
    box = TROUGH_BOX
    box.floor(p, shade(TROUGH[1], 0.6))
    for end in (False, True):
        for side in (-1, 1):
            box.wall(p, end, side, 0.0, 1.0, TROUGH, spread=0.04)
            box.wall(p, end, side, 0.0, 0.17, IRON, out=0.002)  # a strap round its foot
    u, w, y = box.at(1.0)
    for side in (-1, 1):
        bar(p, -u - 0.004, u + 0.004, y - 0.002, y + 0.0045, side * w - 0.0045, side * w + 0.0045, RIM[0], 0.12)
        bar(p, side * u - 0.0045, side * u + 0.0045, y - 0.002, y + 0.0042, -w, w, RIM[1], 0.12)
        for sz in (-1, 1):
            box.corner(p, side, sz, 0.0, 0.98, IRON, back=0.007)
            stud(p, side * u, y + 0.0045, sz * w, shade(IRON[2], 1.3))
        for k in (-0.62, -0.21, 0.21, 0.62):
            rivet(p, box, k, 0.86, side, shade(IRON[2], 1.4))
            rivet(p, box, k, 0.085, side, shade(IRON[2], 1.4), out=0.0026)
        # The timber sills it stands on, and the beams across them.
        bar(p, -0.066, 0.066, 0.0165, 0.0285, side * 0.0245 - 0.0055, side * 0.0245 + 0.0055, SILL[0])
        bar(p, side * 0.06 - 0.006, side * 0.06 + 0.006, 0.0175, 0.0278, -0.033, 0.033, SILL[1])
        for x in (-0.039, 0.039):
            wheel(p, x, 0.0178, 0.0325, side, 0.0193, 0.0065, IRON[1], shade(IRON[2], 1.25), n=10, hub=0.4, dish=0.72)
    return p


# --- the modern mine's wagon ----------------------------------------------------------------------------------------

WAGON = Box((0.051, 0.058), (0.036, 0.043), (0.0285, 0.076))


def steel_wagon(name, seed=63):
    p = Cart(name, seed)
    box = WAGON
    box.floor(p, shade(STEEL[1], 0.6))
    u, w, y = box.at(1.0)
    for end in (False, True):
        for side in (-1, 1):
            box.wall(p, end, side, 0.0, 1.0, STEEL, spread=0.03, thick=0.004)
            box.wall(p, end, side, 0.16, 0.8, ORANGE, out=0.0012, near=-0.66, far=0.66)
            # The lip leans out all round.
            along, across = (w, u) if end else (u, w)
            points = [(a * (along + out), y + up, side * (across + out)) for a in (-1, 1) for out, up in ((-0.004, -0.002), (0.001, -0.003), (0.0125, 0.0085), (0.0085, 0.0105))]
            if end:
                points = [(b, h, a) for a, h, b in points]
            p.weather(p.hull(points, PLAIN, LIP[0]), PLAIN, LIP[0] if side > 0 else LIP[1], 0.04, 0.1)
    for side in (-1, 1):
        for sz in (-1, 1):
            box.corner(p, side, sz, 0.0, 1.0, STEEL, out=0.0022, back=0.008)
        # The frame: rails along it, beams at its ends, orange where the wagons knock.
        bar(p, -0.068, 0.068, 0.019, 0.0265, side * 0.0325 - 0.004, side * 0.0325 + 0.004, FRAME[0], 0.12)
        bar(p, side * 0.069 - 0.0035, side * 0.069 + 0.0035, 0.018, 0.0275, -0.0385, 0.0385, FRAME[1], 0.12)
        for sz in (-1, 1):
            p.box(side * 0.0725 - 0.0012, side * 0.0725 + 0.0012, 0.019, 0.0265, sz * 0.031 - 0.006, sz * 0.031 + 0.006, PLAIN, ORANGE[0])
            wheel(p, side * 0.041, 0.0165, 0.0285, sz, 0.018, 0.0062, FRAME[0], shade(FRAME[1], 1.35), n=10, hub=0.4, dish=0.72)
        p.beam((side * 0.072, 0.0215, 0.0), (side * 0.084, 0.0205, 0.0), 0.0045, PLAIN, FRAME[1])  # the coupling
        p.beam((side * 0.0825, 0.0205, 0.0), (side * 0.0825, 0.0125, 0.0), 0.0035, PLAIN, FRAME[1])
    return p


# --- cart and loads -------------------------------------------------------------------------------------------------

def _loads(minerals):
    """The load for each resource by its content id, as (part, mineral); "" is every other resource, or none."""
    return {"": (f"{LOAD}_rock", ""), **{f"world:{mineral}": (f"{LOAD}_{mineral}", mineral) for mineral in minerals}}


def loaded(cart: Part, box: Box, minerals, x, z, yaw):
    """A cart with every load it can have, at (x, z) on the tile."""
    return [at(cart, x, z, yaw), *(at(Load(part, mineral, box), x, z, yaw) for part, mineral in _loads(minerals).values())]


def extras(minerals):
    """The scene extras of a mine whose cart carries these: which load stands beside which resource, and which parts are left out of the
    model's occlusion bake, for only one load is ever there."""
    loads = {resource: part for resource, (part, _) in _loads(minerals).items()}
    return {"beside": loads, "apart": {CART: True, **{part: False for part in loads.values()}}}
