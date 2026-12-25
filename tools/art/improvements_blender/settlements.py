"""Cottage, hamlet, village and town: the commerce settlement chain, after the top left cells of their concepts in
docs/resource-concepts/improvement_improvement_{cottage,hamlet,village,town}/. One house language (townhouses.py) grows from
stage to stage: a farmhouse with its fenced garden, three houses round a well, four about a dark timber church, and
houses round an open green under a great plastered church, with a timber gate, a stall and a rail for horses. The steep red roofs are what reads from afar."""
from __future__ import annotations

import math

from . import kit_town as KIT
from .kit_town import PLAIN, at, shade, srgb
from .rocks import DEEP
from .townhouses import (CRIMSON, GREEN, IRON, OCHRE, REDS, RUST, SLATES, STONE, TIMBER, Built, Gable, boards, check_apart, door, footing,
                         gable_end, house, lancet, plaster, spire, tiles, weathervane)

OAK = [srgb(c) for c in (0x8C6A4A, 0x7E5E42, 0x9A7856)]  # fences, stalls
SOIL = [srgb(c) for c in (0x745338, 0x694A32, 0x7F5D41)]
LEAF = [srgb(c) for c in (0x6FA544, 0x5E9238, 0x83B552)]
LEEK = [srgb(c) for c in (0x5C9440, 0x6EA64B, 0x508638)]
PLANKS = [srgb(c) for c in (0x8C6543, 0x805B3B, 0x98704C)]  # the timber church
WINDOWS = [srgb(0xC9AA80)]  # the pale oak round its windows
SAND = [srgb(c) for c in (0xB3A083, 0xA69377, 0xBFAD90, 0x9C8A70)]  # paving
WATER = srgb(0x2F5A72)
RED_CLOTH, CANVAS = srgb(0xC8372B), srgb(0xF4ECDA)
FRUIT = [srgb(0xD04A30), srgb(0xE8A534), srgb(0x78A53C), srgb(0xB8743C)]


def built(name, seed, x, z, yaw, *args, **kw):
    """One house as a part of its own, so it stands upright on its own ground."""
    p = Built(name, seed)
    house(p, *args, **kw)
    return at(p, x, z, yaw)


# --- yards ------------------------------------------------------------------------------------------------------------

def fence(p: Built, a, b, pitch=0.0165, tall=0.036):
    """Palings from (x, z) a to b on two rails between stouter posts."""
    length, yaw = math.dist(a, b), math.atan2(-(b[1] - a[1]), b[0] - a[0])
    n = max(2, round(length / pitch))
    with p.place(a[0], a[1], yaw):
        for i in range(n + 1):
            post = i % 5 == 0 or i == n
            x, w = length * i / n, 0.0045 if post else 0.0036
            h = tall * (1.18 if post else p.random.uniform(0.88, 1.04))
            p.block(x - w, x + w, -0.02, h, -0.0035 if post else 0.0018, 0.0035 if post else 0.0048, p.tone(OAK, 0.09), top=1.2)
        spans = max(1, round(length / 0.06))
        for i in range(spans):
            for y in (tall * 0.34, tall * 0.74):
                p.block(length * i / spans, length * (i + 1) / spans, y - 0.0025, y + 0.0025, -0.0014, 0.0016, p.tone(OAK))


def cabbage(p: Built, x, y, z, r):
    turn = p.random.uniform(0, 1)
    for ring, (n, reach, rise, tones) in enumerate(((6, 1.0, 0.42, LEEK), (5, 0.62, 0.72, LEAF))):
        for i in range(n):
            a, w = turn + ring * 0.5 + i * math.tau / n, 3.4 / n
            tip = [(x + math.cos(a + q) * r * k, y + r * h, z + math.sin(a + q) * r * k) for q, k, h in ((-w / 2, reach * 0.8, rise), (0, reach, rise * 0.8), (w / 2, reach * 0.8, rise))]
            tone = p.tone(tones, 0.08)
            p.sheet([(x, y + r * 0.12, z), tip[0], tip[1], tip[2]], PLAIN, [shade(tone, 0.6), shade(tone, 1.05), shade(tone, 1.15), shade(tone, 1.05)], (0, 1, 0))
    p.cone(x, z, r * 0.42, y + r * 0.2, y + r * 0.95, PLAIN, LEAF[2], n=5)


def leek(p: Built, x, y, z, h):
    turn = p.random.uniform(0, 1)
    for i in range(5):
        a = turn + i * math.tau / 5
        c, s, w = math.cos(a), math.sin(a), h * 0.17
        tone, reach = p.tone(LEEK, 0.1), h * p.random.uniform(0.45, 0.7)
        q = [(x - s * w * 0.6, y, z + c * w * 0.6), (x + s * w * 0.6, y, z - c * w * 0.6),
             (x + c * reach * 0.6 + s * w, y + h * 0.75, z + s * reach * 0.6 - c * w), (x + c * reach, y + h * 0.95, z + s * reach), (x + c * reach * 0.6 - s * w, y + h * 0.75, z + s * reach * 0.6 + c * w)]
        shades = [shade(tone, 0.6)] * 2 + [shade(tone, 1.0), shade(tone, 1.25), shade(tone, 1.0)]
        for out in (1, -1):
            p.sheet(q, PLAIN, shades, (-c * out, 0.5 * out, -s * out))


def garden(name, w, d, rows, columns, seed=5, open_side=None):
    """A vegetable plot: raised beds of dark soil, cabbages in some rows and leeks in the others, palings round it, but for the side
    against the house (left, right or back). It bends over the ground it lies on."""
    p = Built(name, seed)
    p.rigid = 0.03
    hw, hd = w / 2, d / 2
    # The dug soil: it dips under the ground at the fence, so it has no edge.
    nx, nz = 6, 6
    high = [[-0.008 if i in (0, nx) or k in (0, nz) else 0.004 for i in range(nx + 1)] for k in range(nz + 1)]
    for k in range(nz):
        for i in range(nx):
            q = [((i + a) * w / nx - hw, high[k + b][i + a], (k + b) * d / nz - hd) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            p.sheet(q, PLAIN, p.tone(SOIL, 0.06), (0, 1, 0))
    for row in range(rows):
        x = -hw + w * (row + 0.5) / rows
        half, wide = hd - 0.012, w / rows * 0.34
        for i in range(4):
            z0, z1 = -half + half * i / 2, -half + half * (i + 1) / 2
            tone = shade(p.tone(SOIL, 0.05), 0.82)
            for s in (-1, 1):
                p.sheet([(x + s * wide, 0.002, z0), (x + s * wide, 0.002, z1), (x + s * wide * 0.4, 0.0105, z1), (x + s * wide * 0.4, 0.0105, z0)], PLAIN, tone, (s, 1, 0))
            p.sheet([(x - wide * 0.4, 0.0105, z0), (x + wide * 0.4, 0.0105, z0), (x + wide * 0.4, 0.0105, z1), (x - wide * 0.4, 0.0105, z1)], PLAIN, shade(tone, 1.12), (0, 1, 0))
        for k in range(columns):
            z = -half + 2 * half * (k + 0.5) / columns
            if row % 2 == 0:
                cabbage(p, x, 0.0095, z, 0.019 * p.random.uniform(0.9, 1.12))
            else:
                leek(p, x, 0.0095, z, 0.036 * p.random.uniform(0.85, 1.15))
    corner = {"nw": (-hw, -hd), "ne": (hw, -hd), "se": (hw, hd), "sw": (-hw, hd)}
    for side, (a, b) in {"back": ("nw", "ne"), "right": ("ne", "se"), "front": ("se", "sw"), "left": ("sw", "nw")}.items():
        if side != open_side:
            fence(p, corner[a], corner[b])
    return p


def well(name, seed=13, r=0.032):
    """A round stone well under a little tiled roof on two posts, a bucket on its rope."""
    p = Built(name, seed)
    n, top = 10, 0.034
    ring = [(math.cos(i * math.tau / n), math.sin(i * math.tau / n)) for i in range(n)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        mid = ((a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2)
        for y0, y1 in ((DEEP, 0.017), (0.017, top)):
            tone = p.tone(STONE, 0.07)
            low = shade(tone, 1.45) if y0 < 0 else tone
            p.sheet([(a[0] * r, y0, a[1] * r), (b[0] * r, y0, b[1] * r), (b[0] * r, y1, b[1] * r), (a[0] * r, y1, a[1] * r)], PLAIN, [low, low, tone, tone], mid)
        k = r * 0.66
        p.sheet([(a[0] * r, top, a[1] * r), (b[0] * r, top, b[1] * r), (b[0] * k, top, b[1] * k), (a[0] * k, top, a[1] * k)], PLAIN, shade(p.tone(STONE, 0.05), 1.15), (0, 1, 0))
        p.sheet([(a[0] * k, top, a[1] * k), (b[0] * k, top, b[1] * k), (b[0] * k, 0.012, b[1] * k), (a[0] * k, 0.012, a[1] * k)], PLAIN, shade(STONE[3], 0.5), (-mid[0], 0, -mid[2]))
    p.sheet([(x * r * 0.7, 0.014, z * r * 0.7) for x, z in ring], PLAIN, WATER, (0, 1, 0))
    for s in (-1, 1):
        p.beam((s * r * 0.86, 0.02, 0), (s * r * 0.86, 0.092, 0), 0.0072, PLAIN, TIMBER[2])
    p.log((-r, 0.07, 0), (r, 0.07, 0), 0.0042, PLAIN, OAK[1])
    p.beam((0, 0.056, 0), (0, 0.07, 0), 0.0026, PLAIN, OAK[2])
    p.drum(0, 0, 0.011, 0.013, 0.035, 0.056, PLAIN, OAK[0], n=6)
    tiles(p, Gable(r + 0.004, r * 0.8, 0.087, 0.03, over=0.008, lean=0.002, sag=0.0, ends=0.005), RUST, 3, 5, thick=0.0035, spans=1)
    p.eaves.append((-r - 0.013, r + 0.013, -r * 0.8 - 0.008, r * 0.8 + 0.008))
    return p


def paving(name, reach, seed, size=0.034):
    """Worn paving: flat stones of all shapes laid close together, their edge ragged, a few missing toward it."""
    p = Built(name, seed)
    p.rigid = size * 2
    r = p.random
    nx, nz = math.ceil(reach[0] / size) + 1, math.ceil(reach[1] / size) + 1
    joints = {(i, k): ((i + 0.5 * (k % 2) + r.uniform(-0.2, 0.2)) * size, (k + r.uniform(-0.2, 0.2)) * size * 0.8) for i in range(-nx, nx + 2) for k in range(-nz * 2, nz * 2 + 1)}
    for i in range(-nx, nx + 1):
        for k in range(-nz * 2, nz * 2):
            corners = [joints[i, k], joints[i + 1, k], joints[i + 1, k + 1], joints[i, k + 1]]
            x, z = (sum(q[c] for q in corners) / 4 for c in (0, 1))
            far = math.hypot(x / reach[0], z / reach[1])
            if far > 1.0 or r.random() < (far - 0.6) * 1.2:
                continue
            top = [(x + (u - x) * 0.93, 0.004, z + (v - z) * 0.93) for u, v in corners]
            p.stones.append([(u, v) for u, _, v in top])
            tone = p.tone(SAND, 0.06)
            p.sheet(top, PLAIN, tone, (0, 1, 0))
            for q, w in zip(top, top[1:] + top[:1]):
                p.sheet([q, w, (w[0], -0.008, w[2]), (q[0], -0.008, q[2])], PLAIN, shade(tone, 0.72), ((q[0] + w[0]) / 2 - x, 0, (q[2] + w[2]) / 2 - z))
    return p


def stall(name, cloth, seed, w=0.115, d=0.08):
    """A market stall: a striped awning with a scalloped edge on four posts, over a counter heaped with goods."""
    p = Built(name, seed)
    hw, hd, low, high = w / 2, d / 2, 0.066, 0.094
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.block(sx * hw * 0.9 - 0.004, sx * hw * 0.9 + 0.004, DEEP, low + 0.004, sz * hd * 0.84 - 0.0034, sz * hd * 0.84 + 0.0034, p.tone(TIMBER))
    p.block(-hw * 0.86, hw * 0.86, -0.06, 0.03, hd * 0.1, hd * 0.78, p.tone(OAK), top=1.15)
    for k in range(4):
        p.mound(-hw * 0.63 + k * hw * 0.42, hd * 0.44, hw * 0.19, hd * 0.27, 0.043, PLAIN, FRUIT[(k + seed) % 4], rings=2, n=6, y0=0.028)
    p.eaves.append((-hw * 1.06, hw * 1.06, -hd * 1.1, hd * 1.22))
    stripes = 7
    for k in range(stripes):
        a, b = -hw * 1.06 + 2.12 * hw * k / stripes, -hw * 1.06 + 2.12 * hw * (k + 1) / stripes
        tone = cloth if k % 2 == 0 else CANVAS
        rows = [(-hd * 1.1, low), (-hd * 0.5, high - 0.008), (0.0, high), (hd * 0.6, high - 0.012), (hd * 1.22, low)]
        for (z0, y0), (z1, y1) in zip(rows, rows[1:]):
            p.sheet([(a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1)], PLAIN, tone, (0, 1, 0))
        for z, y, out in ((rows[0][0], low, -1), (rows[-1][0], low, 1)):
            p.sheet([(a, y, z), (b, y, z), (b, y - 0.009, z), ((a + b) / 2, y - 0.014, z), (a, y - 0.009, z)], PLAIN, shade(tone, 0.92), (0, 0, out))
    for s in (-1, 1):
        p.sheet([(s * hw * 1.055, y, z) for z, y in rows], PLAIN, shade(CANVAS, 0.8), (s, 0, 0))
    return p


def pergola(name, seed=4, r=0.054, high=0.088):
    """A square timber gate, open overhead: four stout posts braced to two beams, bars across them. Its posts go deep, to reach
    the ground down a slope."""
    p = Built(name, seed)
    w = 0.0058
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * r, sz * r
            p.block(x - w * 1.5, x + w * 1.5, DEEP, 0.009, z - w * 1.5, z + w * 1.5, p.tone(STONE), top=1.15)
            p.block(x - w, x + w, 0.009, high, z - w, z + w, p.tone(TIMBER))
            p.beam((x, high - 0.03, z), (x - sx * 0.026, high + 0.002, z), 0.0062, PLAIN, TIMBER[2])
            p.beam((x, high - 0.03, z), (x, high + 0.002, z - sz * 0.026), 0.0062, PLAIN, TIMBER[2])
    out = r + 0.017
    for s in (-1, 1):
        p.beam((-out, high + 0.004, s * r), (out, high + 0.004, s * r), 0.0105, PLAIN, TIMBER[0])
    for k in range(5):
        x = -r + 2 * r * k / 4
        p.beam((x, high + 0.0125, -out), (x, high + 0.0125, out), 0.0088, PLAIN, p.tone(OAK))
    for s in (-1, 1):
        p.beam((-out, high + 0.0195, s * r * 0.42), (out, high + 0.0195, s * r * 0.42), 0.0062, PLAIN, p.tone(OAK))
    p.eaves.append((-out, out, -out, out))
    return p


def hitching_rail(name, seed=6, half=0.052, high=0.046):
    """A rail to tie horses to: a stout pole through the heads of two deep posts, with irons to take the reins."""
    p = Built(name, seed)
    for s in (-1, 1):
        x = s * half
        p.block(x - 0.0058, x + 0.0058, DEEP, high + 0.009, -0.0058, 0.0058, p.tone(TIMBER), top=1.3)
        p.beam((s * half * 0.45, high - 0.014, 0.0052), (s * half * 0.45, high + 0.003, 0.0052), 0.0036, PLAIN, IRON)
    p.log((-half - 0.012, high, 0), (half + 0.012, high, 0), 0.0052, PLAIN, OAK[2])
    p.eaves.append((-half - 0.013, half + 0.013, -0.007, 0.009))
    return p


def trough(name, seed=7, w=0.056, d=0.026, tall=0.021):
    """A plank trough full of water on two deep feet."""
    p = Built(name, seed)
    a, b, t = w / 2, d / 2, 0.0042
    for s in (-1, 1):
        p.block(s * a * 0.62 - 0.005, s * a * 0.62 + 0.005, DEEP, 0.007, -b * 0.8, b * 0.8, p.tone(STONE))
    p.block(-a, a, 0.006, tall - 0.004, -b, b, OAK[1])
    for x0, x1, z0, z1 in ((-a, a, -b, t - b), (-a, a, b - t, b), (-a, t - a, t - b, b - t), (a - t, a, t - b, b - t)):
        p.block(x0, x1, tall - 0.004, tall, z0, z1, p.tone(OAK), top=1.25)
    p.sheet([(t - a, tall - 0.0032, t - b), (a - t, tall - 0.0032, t - b), (a - t, tall - 0.0032, b - t), (t - a, tall - 0.0032, b - t)], PLAIN, WATER, (0, 1, 0))
    p.eaves.append((-a, a, -b, b))
    return p


# --- churches ---------------------------------------------------------------------------------------------------------

def timber_church(name, seed=3, size=0.78):
    """The village's church: dark boards under slate-dark shingles, a tower with a flared spire at its left gable, and a porch
    before the tower's door. size makes it larger or smaller as a whole."""
    p = Built(name, seed)
    with p.sized(size):
        hw, hd, base, tall, rise = 0.105, 0.064, 0.02, 0.088, 0.108
        footing(p, hw, hd, base)
        for k in range(4):
            with p.side(k, hw, hd) as half:
                boards(p, half, base, base + tall, 10 if k % 2 == 0 else 6, PLANKS)
                p.strip((-half - 0.004, base + 0.004), (half + 0.004, base + 0.004), 0.009, 0.0056, TIMBER[1])
                p.strip((-half - 0.004, base + tall - 0.0155), (half + 0.004, base + tall - 0.0155), 0.009, 0.0052, TIMBER[1])
                if k % 2 == 0:
                    for i in range(3):
                        lancet(p, -half * 0.42 + i * half * 0.52, base + 0.022, 0.017, 0.05, WINDOWS, thick=0.0042)
        for sx in (-1, 1):
            for sz in (-1, 1):
                p.block(*sorted((sx * (hw - 0.005), sx * (hw + 0.0062))), base, base + tall - 0.012, *sorted((sz * (hd - 0.005), sz * (hd + 0.0062))), TIMBER[1])
        roof = Gable(hw, hd, base + tall, rise, sag=0.003)
        with p.side(1, hw, hd):
            gable_end(p, roof, 1, base + tall, "K", 0.62)
            lancet(p, 0, base + tall + 0.012, 0.015, 0.034, WINDOWS)
        tiles(p, roof, SLATES, 6, 9)
        p.eaves.append(roof.outline())
        # The tower: two stages, louvred openings at the top, then the spire.
        t, tx, mid, top = 0.046, -hw - 0.034, 0.14, 0.286
        p.eaves += [(tx - t - 0.012, tx + t + 0.012, -t - 0.012, t + 0.012), (tx - t - 0.05, tx, -0.042, 0.042)]  # the spire and the porch
        with p.place(tx, 0):
            footing(p, t, t, base + 0.002, out=0.01)
            for k in range(4):
                with p.side(k, t, t) as half:
                    boards(p, half, base, mid, 5, PLANKS)
                with p.side(k, t - 0.004, t - 0.004) as half:
                    boards(p, half, mid, top, 5, PLANKS)
                    lancet(p, 0, mid + 0.05, 0.026, 0.058, WINDOWS, thick=0.005, louvres=3)
                    p.strip((-half - 0.006, mid + 0.003), (half + 0.006, mid + 0.003), 0.011, 0.0085, TIMBER[0])
                    p.strip((-half - 0.004, top - 0.004), (half + 0.004, top - 0.004), 0.01, 0.0062, TIMBER[0])
            for sx in (-1, 1):
                for sz in (-1, 1):
                    for y0, y1, r in ((base, mid, t), (mid, top, t - 0.004)):
                        p.block(*sorted((sx * (r - 0.006), sx * (r + 0.0055))), y0, y1, *sorted((sz * (r - 0.006), sz * (r + 0.0055))), TIMBER[1])
            spire(p, 0, 0, t, top, 0.474, 4, SLATES, 8, 0.028, flare=0.012, skirt=0.03, turn=math.pi / 4)
            weathervane(p, 0, 0, 0.472)
            # The porch, its gable to the left.
            with p.place(-t - 0.018, 0, -math.pi / 2):
                pw, pd, high = 0.031, 0.02, 0.055
                footing(p, pw, pd, base - 0.004)
                for k in (0, 1, 3):
                    with p.side(k, pw, pd) as half:
                        boards(p, half, base - 0.004, base + high, 3, PLANKS)
                with p.side(0, pw, pd):
                    p.sheet([(-pw, base + high, 0), (pw, base + high, 0), (0, base + high + 0.036, 0)], PLAIN, PLANKS[0], (0, 0, 1))
                    door(p, 0, base - 0.004, 0.026, 0.044)
                    for s in (-1, 1):
                        p.strip((s * 0.0145, base + 0.04), (0, base + 0.058), 0.006, 0.0075, WINDOWS[0])
                with p.place(yaw=math.pi / 2):
                    tiles(p, Gable(pd, pw, base + high, 0.042, over=0.009, sag=0.0, ends=0.006, lean=0.003), SLATES, 4, 4, spans=1)
    return p


def quoins(p: Built, r, y0, y1, step=0.023):
    """Dressed stones up the corners of a tower 2 r square, long and short by turns."""
    n = round((y1 - y0) / step)
    for sx in (-1, 1):
        for sz in (-1, 1):
            for i in range(n):
                a, b = (0.017, 0.01) if i % 2 else (0.01, 0.017)
                y = y0 + (y1 - y0) * i / n
                p.block(*sorted((sx * (r - a), sx * (r + 0.0035))), y, y + (y1 - y0) / n - 0.0008, *sorted((sz * (r - b), sz * (r + 0.0035))), p.tone(STONE, 0.05))


def town_church(name, seed=3, size=0.86):
    """The town's church: a long plastered nave with stone buttresses under a red roof, and a tall tower with stone corners
    and a dark spire over a broad cornice at its right end. size makes it larger or smaller as a whole."""
    p = Built(name, seed)
    with p.sized(size):
        hw, hd, base, tall, rise = 0.135, 0.07, 0.022, 0.118, 0.112
        footing(p, hw, hd, base, stone=0.04)
        for k in range(4):
            with p.side(k, hw, hd) as half:
                bays = 4 if k % 2 == 0 else 2
                for i in range(bays):
                    a, b = -half + 2 * half * i / bays, -half + 2 * half * (i + 1) / bays
                    plaster(p, [(a, base), (b, base), (b, base + tall), (a, base + tall)])
                    if k % 2 == 0:
                        if k == 0 and i == 0:
                            door(p, (a + b) / 2, base, 0.03, 0.05)
                            for s in (-1, 1):
                                p.strip(((a + b) / 2 + s * 0.02, base + 0.047), ((a + b) / 2, base + 0.075), 0.009, 0.008, STONE[2])
                        else:
                            lancet(p, (a + b) / 2, base + 0.03, 0.022, 0.066, STONE, thick=0.0062)
                        if i:
                            p.block(a - 0.0075, a + 0.0075, DEEP, base + tall * 0.55, 0, 0.018, p.tone(STONE, 0.04))
                            p.block(a - 0.0065, a + 0.0065, base + tall * 0.55, base + tall * 0.86, 0, 0.009, p.tone(STONE, 0.04))
                p.strip((-half - 0.003, base + tall - 0.0165), (half + 0.003, base + tall - 0.0165), 0.011, 0.006, STONE[2])
        for sx in (-1, 1):
            for sz in (-1, 1):
                p.block(*sorted((sx * (hw - 0.01), sx * (hw + 0.005))), DEEP, base + tall - 0.0095, *sorted((sz * (hd - 0.01), sz * (hd + 0.005))), STONE[0])
        roof = Gable(hw, hd, base + tall, rise, sag=0.002, over=0.016)
        with p.side(3, hw, hd):
            y0, peak = base + tall, roof.at(0.04, 1, 1).y - 0.004
            for s in (-1, 1):
                plaster(p, [(0, y0), (s * hd, y0), (0, peak)])
            lancet(p, 0, base + 0.024, 0.032, 0.074, STONE, thick=0.0075)
        tiles(p, roof, REDS, 7, 11)
        p.eaves.append(roof.outline())
        t, tx, top = 0.05, hw + 0.036, 0.325
        back = -0.016  # it stands a little behind the middle of the nave
        p.eaves.append((tx - t - 0.014, tx + t + 0.014, back - t - 0.014, back + t + 0.014))
        with p.place(tx, back):
            footing(p, t, t, base + 0.006, out=0.011)
            for k in range(4):
                with p.side(k, t, t) as half:
                    stages = (base, 0.145, 0.225, top)
                    for y0, y1 in zip(stages, stages[1:]):
                        plaster(p, [(-half, y0), (half, y0), (half, y1), (-half, y1)])
                    for y in (stages[1], stages[2]):
                        p.strip((-half - 0.005, y), (half + 0.005, y), 0.008, 0.0075, STONE[2])
                    p.strip((-half - 0.007, top - 0.014), (half + 0.007, top - 0.014), 0.009, 0.0075, STONE[1])
                    p.strip((-half - 0.013, top - 0.004), (half + 0.013, top - 0.004), 0.013, 0.0135, STONE[2])
                    lancet(p, 0, stages[2] + 0.018, 0.03, 0.066, STONE, thick=0.0075, louvres=3)
                    lancet(p, 0, stages[1] + 0.022, 0.013, 0.034, STONE, thick=0.006)
            quoins(p, t, base + 0.006, top - 0.009)
            p.sheet([(x * (t + 0.0135), top + 0.0022, z * (t + 0.0135)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], PLAIN, STONE[0], (0, 1, 0))
            spire(p, 0, 0, t * 0.96, top, 0.55, 8, SLATES, 9, 0.026, turn=math.pi / 8)
            weathervane(p, 0, 0, 0.548, tall=0.056)
    return p


# --- the settlements ------------------------------------------------------------------------------------------------

SMALL = {"over": 0.012, "verge": 0.01, "base": 0.016, "jetty": 0.006}  # the eaves and footing of the small houses


def cottage():
    yaw = 0.5
    x, z = 0.24, -0.04
    c, s = math.cos(yaw), math.sin(yaw)
    gx, gz = -0.465, 0.06  # the garden from the house, along its gable
    return check_apart([
        built("house", 1, x, z, yaw, 0.235, 0.162, [0.1], 0.118, ["/DS\\"], back=["\\W./"], left=["/N\\"], right=["/W\\"], ends="WK",
              courses=8, across=12, stack=(-0.045, -0.026, 0.024, 0.028), shutters=GREEN, sag=0.008, over=0.013),
        at(garden("bank_garden", 0.13, 0.16, 3, 3, open_side="right"), x + gx * c + gz * s, z - gx * s + gz * c, yaw),
    ])


def hamlet():
    """Three small houses far apart on the grass, about a well on a little paving of its own. As in the village, the back left is
    left open: there the game puts the tile's resource."""
    return check_apart([
        built("house_a", 2, 0.2, -0.5, 0.4, 0.155, 0.112, [0.062, 0.058], 0.094, ["\\DW", "/WW\\"], left=["/W", "/N\\"], right=["/\\", "\\N/"], ends="WK",
              courses=6, across=8, stack=(0.022, -0.02, 0.022, 0.022), tones=CRIMSON, sag=0.005, **SMALL),
        built("house_b", 3, -0.42, 0.498, -0.6, 0.146, 0.116, [0.066], 0.094, ["/WW\\"], left=["/\\"], right=["/D\\"], back=["/W\\"], ends="KV",
              courses=6, across=8, stack=(-0.032, 0.022, 0.002, 0.022), tones=RUST, sag=0.006, **SMALL),
        built("house_c", 4, 0.56, 0.14, 0.6, 0.15, 0.106, [0.064], 0.084, ["/W-W\\"], left=["\\D/"], right=["/\\"], ends="VK",
              courses=6, across=8, stack=(0.036, 0.02, 0.004, 0.021), tones=REDS, sag=0.005, **SMALL),
        at(well("well"), 0.02, 0.14, 0.35),
        at(paving("bank_yard", (0.068, 0.062), 25, size=0.028), 0.02, 0.16),
        at(garden("bank_garden", 0.11, 0.094, 2, 2, seed=8), 0.36, 0.62, 0.3),
    ], lawn=0.08)


def village():
    return check_apart([
        at(timber_church("church"), 0.218, -0.339, 0.803),
        built("house_a", 6, -0.616, 0.226, -0.602, 0.128, 0.1, [0.06], 0.086, ["\\WD"], right=["/W\\"], ends="KV", courses=5, across=7, stack=(-0.028, 0.018, 0.002, 0.02), tones=RUST, sag=0.004, **SMALL),
        built("house_b", 7, -0.2, 0.581, 0.181, 0.138, 0.098, [0.062], 0.08, ["W-DW"], left=["/N\\"], ends="VK", courses=5, across=7, stack=(0.038, 0.016, 0.004, 0.02), tones=CRIMSON, shutters=GREEN, sag=0.004, **SMALL),
        built("house_c", 8, 0.354, 0.512, -0.403, 0.1, 0.104, [0.056, 0.054], 0.084, ["DW", "/W\\"], right=["/W\\", "\\N/"], left=["/\\", "/\\"], ends="KW", courses=5, across=5, stack=(-0.016, -0.022, 0.016, 0.02), tones=REDS, sag=0.004, **SMALL),
        built("house_d", 9, 0.638, 0.02, -1.054, 0.126, 0.096, [0.06], 0.082, ["/WW\\"], right=["/D\\"], ends="KV", courses=5, across=7, stack=(0.024, -0.018, 0.018, 0.02), tones=RUST, sag=0.004, **SMALL),
    ])


def town():
    """Three houses and a great church round a wide green, which the gate and the hitching rail lead to at the front."""
    return check_apart([
        at(town_church("church"), -0.03, -0.585, 0.06),
        built("house_a", 10, 0.576, -0.128, 0.7, 0.15, 0.112, [0.062, 0.058], 0.094, ["\\DW", "/WW\\"], left=["\\D/", "/N\\"], right=["/\\", "\\N/"], ends="WK",
              courses=6, across=8, stack=(0.024, -0.02, 0.022, 0.022), tones=REDS, sag=0.005, **SMALL),
        built("house_b", 11, 0.575, 0.445, 0.605, 0.15, 0.11, [0.064], 0.09, ["W/DW"], left=["/W\\"], right=["/\\"], ends="VK",
              courses=6, across=8, stack=(0.034, 0.02, 0.004, 0.022), tones=RUST, sag=0.005, **SMALL),
        built("house_c", 12, -0.575, 0.325, -0.515, 0.146, 0.114, [0.066], 0.092, ["\\WW/"], left=["/\\"], right=["/D\\"], ends="KV",
              courses=6, across=8, stack=(-0.034, 0.022, 0.002, 0.022), tones=CRIMSON, shutters=OCHRE, sag=0.005, **SMALL),
        at(stall("stall", RED_CLOTH, 1, w=0.1, d=0.07), 0.06, 0.12, 0.2),
        at(pergola("pergola"), -0.105, 0.67, 0.345),
        at(hitching_rail("rail"), 0.255, 0.69, 0.36),
        at(trough("trough"), 0.279, 0.757, 0.36),
    ])


# Softer than the kit's: the eaves shade the walls enough, and the plaster must stay pale.
OCCLUSION = {**KIT.OCCLUSION, "strength": 0.2}
LEAN = {"lean": 0.0}  # leave out the faces nobody sees
MODELS = {
    "improvement_improvement_cottage": (cottage, "tile", {**LEAN, "scale": 0.96}),
    "improvement_improvement_hamlet": (hamlet, "tile", LEAN),
    "improvement_improvement_village": (village, "tile", LEAN),
    "improvement_improvement_town": (town, "tile", {**LEAN, "scale": 0.9}),
}
