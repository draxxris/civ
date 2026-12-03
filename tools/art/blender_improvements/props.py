"""Paints and small props shared by the Blender improvement groups (farming, forestry): log piles, barrels, fences,
haystacks, crates, timber frames. Sizes are world units (see improvement_kit)."""
from __future__ import annotations

import math
import random

from improvement_kit import (BOARDS, CLOTH, DOOR, FOLIAGE, FOOT, GLASS, HAY, LOGS, METAL, PLAIN, PLASTER, SHINGLE, STONE,
                             THATCH, TILE, Part, paint)

WHITEWASH = paint(0xEEE6D2, PLASTER)
LIMEWASH = paint(0xE4D3B0, PLASTER)
TIMBER = paint(0x5A3D25, BOARDS)
TIMBER_LIGHT = paint(0x8A6440, BOARDS)
WEATHERED = paint(0x7B6550, BOARDS)
PLANKS = paint(0xA77B4C, BOARDS)
LOG = paint(0x87613D, LOGS)
LOG_END = paint(0xD2A86E, PLAIN)
BARK = paint(0x5E4129, BOARDS)
THATCH_GOLD = paint(0xCDA455, THATCH)
THATCH_DARK = paint(0x9E7B3A, THATCH)
SHINGLES = paint(0x7A6552, SHINGLE)
SHINGLES_DARK = paint(0x5C4C3E, SHINGLE)
SLATES = paint(0x5C6470, SHINGLE)
CLAY_TILES = paint(0xB5573A, TILE)
FIELDSTONE = paint(0x9B9387, STONE)
FIELDSTONE_DARK = paint(0x7A7368, STONE)
LIMESTONE = paint(0xD5C49F, STONE)
DOOR_OAK = paint(0x6E4B2B, DOOR)
DOOR_GREEN = paint(0x3F5A3A, DOOR)
PANE = paint(0x2A3038, GLASS)
SHUTTER_BROWN = paint(0x6A4628, BOARDS)
SHUTTER_GREEN = paint(0x45633F, BOARDS)
DARK = paint(0x1A1410)
IRON = paint(0x3E3E40, METAL)
HAY_GOLD = paint(0xD8B65A, HAY)
HAY_DARK = paint(0xB6953F, HAY)
LEAVES = paint(0x4F8231, FOLIAGE)
LEAVES_DARK = paint(0x3B6627, FOLIAGE)
LEAVES_LIGHT = paint(0x6E9E3C, FOLIAGE)
EMBER = paint(0xF08A2A)
ASH = paint(0x4A4440)
HIDE = paint(0xC9A777, CLOTH)
HIDE_DARK = paint(0x9B7A50, CLOTH)


def log_pile(p: Part, x, z, length=0.12, r=0.012, rows=(4, 3, 2), along_x=True, end=LOG_END, bark=LOG):
    """Logs stacked in a pyramid, lying along X (or Z), their sawn ends showing."""
    for row, count in enumerate(rows):
        for k in range(count):
            off = (k - (count - 1) / 2) * 2.05 * r
            y = r + row * 1.75 * r
            if along_x:
                a, b = (x - length / 2, y, z + off), (x + length / 2, y, z + off)
            else:
                a, b = (x + off, y, z - length / 2), (x + off, y, z + length / 2)
            log(p, a, b, r, bark, end)


def log(p: Part, a, b, r, bark=LOG, end=LOG_END, sides=7):
    """A log from a to b: bark round the side and pale sawn ends."""
    p.rod(a, b, r, bark, sides=sides, ends=end)


def barrel(p: Part, x, z, r=0.02, h=0.05, y=0.0, wood=paint(0x8E5C32, BOARDS), hoop=IRON):
    """An upright barrel: bulging staves, two iron hoops, a pale head."""
    p.cyl(x, z, r * 0.88, r, y, y + h * 0.5, wood, sides=8, caps=False)
    p.cyl(x, z, r, r * 0.88, y + h * 0.5, y + h, wood, sides=8, top=paint(0xB07A46, PLAIN))
    for t in (0.18, 0.82):
        yy = y + h * t
        rr = r * (0.88 + 0.12 * (1 - abs(t - 0.5) * 2)) + 0.0015
        p.cyl(x, z, rr, rr, yy - 0.002, yy + 0.002, hoop, sides=8, caps=False)


def barrel_lying(p: Part, x, y, z, r=0.02, length=0.05, along_x=True, wood=paint(0x8E5C32, BOARDS)):
    d = (length / 2, 0, 0) if along_x else (0, 0, length / 2)
    p.rod((x - d[0], y, z - d[2]), (x + d[0], y, z + d[2]), r, wood, sides=10)
    for s in (-0.7, 0.7):
        c = (x + d[0] * s, y, z + d[2] * s)
        e = (0.002, 0, 0) if along_x else (0, 0, 0.002)
        p.rod((c[0] - e[0], y, c[2] - e[2]), (c[0] + e[0], y, c[2] + e[2]), r + 0.0015, IRON, sides=10)


def haystack(p: Part, x, z, r=0.045, h=0.09, seed=0):
    """A beehive rick: a bulging drum of hay under a thatched cap."""
    p.blob((x, h * 0.32, z), r, HAY_GOLD, seed=seed, squash=0.75, jitter=0.08)
    p.cyl(x, z, r * 0.95, r * 0.95, FOOT * 0.3, h * 0.3, HAY_GOLD, sides=10)
    p.cyl(x, z, r * 0.98, 0.0, h * 0.5, h, HAY_DARK, sides=10)


def bale(p: Part, x, z, w=0.04, d=0.026, h=0.024, yaw=0.0, y=0.0):
    c, s = math.cos(yaw), math.sin(yaw)
    pts = []
    for u in (-w / 2, w / 2):
        for v in (-d / 2, d / 2):
            for yy in (y, y + h):
                pts.append((x + c * u + s * v, yy, z - s * u + c * v))
    p.hull(pts, HAY_GOLD)


def crate(p: Part, x, z, s=0.03, y=0.0, wood=PLANKS):
    p.box(x - s / 2, x + s / 2, y, y + s * 0.8, z - s / 2, z + s / 2, wood, bevel=0.002)


def fence_run(p: Part, a, b, posts, h=0.05, post=TIMBER_LIGHT, rail=TIMBER_LIGHT, rails=2):
    """Posts from point a to b (x, z) with rails between them."""
    pts = [(a[0] + (b[0] - a[0]) * t / (posts - 1), a[1] + (b[1] - a[1]) * t / (posts - 1)) for t in range(posts)]
    for x, z in pts:
        p.box(x - 0.004, x + 0.004, FOOT * 0.4, h, z - 0.004, z + 0.004, post)
    for k in range(rails):
        y = h * (0.45 + 0.4 * k)
        p.beam((a[0], y, a[1]), (b[0], y, b[1]), 0.005, rail, h=0.007)


def stone_ring(p: Part, x, z, r, count, size, paint_=FIELDSTONE, seed=0):
    rng = random.Random(seed)
    for k in range(count):
        a = k * math.tau / count + rng.uniform(-0.1, 0.1)
        p.blob((x + math.cos(a) * r, size * 0.25, z + math.sin(a) * r), size, paint_, seed=seed * 31 + k, squash=0.7,
               subdiv=0, jitter=0.15)


def chimney(p: Part, x, z, y0, y1, w=0.03, stone=FIELDSTONE, cap=FIELDSTONE_DARK):
    p.box(x - w / 2, x + w / 2, y0, y1, z - w / 2, z + w / 2, stone, bevel=0.003)
    p.box(x - w / 2 - 0.004, x + w / 2 + 0.004, y1, y1 + 0.008, z - w / 2 - 0.004, z + w / 2 + 0.004, cap, bevel=0.002)
    p.box(x - w / 4, x + w / 4, y1 + 0.008, y1 + 0.016, z - w / 4, z + w / 4, paint(0x2A2420), skip=())


def tree(p: Part, x, z, h, r, crown=LEAVES, crown_dark=LEAVES_DARK, trunk=BARK, seed=0, lobes=3, fruit=None):
    """A broadleaf tree: a tapering trunk and a crown of overlapping lumpy balls (fruit dots optional)."""
    rng = random.Random(seed)
    p.cyl(x, z, r * 0.16, r * 0.1, FOOT * 0.3, h * 0.62, trunk, sides=6)
    for k in range(lobes):
        a = k * math.tau / lobes + rng.uniform(0, 1)
        d = r * 0.45 if k else 0.0
        cy = h - r * (0.85 if k else 0.7)
        rr = r * (0.78 if k else 0.95)
        p.blob((x + math.cos(a) * d, cy - (0.2 * r if k else 0), z + math.sin(a) * d), rr,
               crown if k % 2 == 0 else crown_dark, seed=seed * 7 + k, squash=0.85)
    if fruit:
        for k in range(7):
            a = rng.uniform(0, math.tau)
            t = rng.uniform(0.3, 1.1)
            fx, fz = x + math.cos(a) * r * 0.85, z + math.sin(a) * r * 0.85
            p.blob((fx, h - r * 0.9 + 0.35 * r * math.sin(t * 2), fz), r * 0.13, fruit, seed=k, subdiv=0, jitter=0.05)
