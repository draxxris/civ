"""The dig site, after its concept in docs/resource-concepts/improvement_improvement_exploretemple/ (the top left cell): a square pit cut in
steps, with the front of a buried temple coming out of its back wall, a ladder, a tent and the finds at its rim.

The game's ground is one mesh that nothing can be cut into, so the pit is not below it: its floor lies on the ground, deep in shade, and
wide banks of earth rise round it, steep and stepped inside, running out gently into the grass outside. The near bank is the lowest, so the
camera looks over it at the far steps. Lengths are world units."""
from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix

from . import rocks
from .earthwork import Apron, Earthwork, Rings, ease, fbm, linear, square
from .kit_town import ASHLAR, PLAIN, SCALE, Part, at, shade, srgb

PLACE = -0.03, -0.075, 0.27  # the pit's middle on the tile, and its turn
FLOOR = 0.02
HX, HZ = 0.295, 0.25  # half the pit's floor
COUNT = 96  # points round the pit
STEP, TREAD = 0.013, 0.036  # how far a step's face leans back, and how deep its tread is
DEEP = -0.12

STONE = [srgb(c) for c in (0xE8BC7C, 0xDDAE6C, 0xF0CA8E, 0xD6A566)]
WORN = [srgb(c) for c in (0xD8AC6E, 0xCA9C60, 0xE2B87C)]
ROOF = [srgb(c) for c in (0xE2B272, 0xD4A262, 0xECC088, 0xCA965A)]
WALL = srgb(0xFFD79A)  # a tint on the ashlar texture
GLOOM = srgb(0x2A1C12)
OAK = [srgb(c) for c in (0xA0744A, 0x906640, 0xAE8256)]
CANVAS = [srgb(c) for c in (0xE8C284, 0xDEB676, 0xF0CE94)]
IRON = srgb(0x4C4643)


# --- the earth ------------------------------------------------------------------------------------------------------

def noise(points, size, seed=0.0, octaves=3):
    """Smooth noise about 0, within -1..1, its features about size across."""
    return fbm(np.asarray(points, float) / size + 31.7 * seed + 50, octaves) * 2 - 1


def rim(way):
    """How high the bank is at a place round the pit, given on a square of half width 1: low toward the camera, highest behind the temple, with a
    worn dip in front where people go in."""
    x, z = way[:, 0], way[:, 1]
    high = 0.1 - 0.053 * ease(-0.1, 1.0, z) + 0.05 * ease(0.2, 1.0, -z)
    high += 0.045 * np.exp(-((x + 0.1) / 0.5) ** 2) * ease(0.6, 1.0, -z)
    high -= 0.01 * np.exp(-((x + 0.35) / 0.3) ** 2) * ease(0.7, 1.0, z)
    return high


def pit():
    way = square(COUNT, 14)
    flat = np.stack([way[:, 0], np.zeros(COUNT), way[:, 1]], axis=1)
    top = rim(way) + 0.012 * noise(flat, 0.35, 1)
    rise = (top - FLOOR) / 3

    def ring(power, wide, deep, y, k, rough):
        """The ring wide and deep half across, at height y, its line broken by up to about rough."""
        q = square(COUNT, power)
        jag = 1.0 * noise(flat, 0.5, k) + 0.6 * noise(flat, 0.12, k + 0.5, 2)
        out = q / np.linalg.norm(q, axis=1, keepdims=True)
        p = q * np.stack([np.broadcast_to(wide, COUNT), np.broadcast_to(deep, COUNT)], axis=1) + out * (jag * rough)[:, None]
        return np.stack([p[:, 0], np.broadcast_to(y, COUNT), p[:, 1]], axis=1)

    rings, x = [ring(14, HX, HZ, FLOOR, 1, 0.006)], 0.0
    for k in range(3):
        foot = rings[-1]
        # The top edge of a step goes with its foot: only the lean differs.
        lean = STEP * (1 + 0.5 * noise(flat, 0.15, 20 + k))
        out = way / np.linalg.norm(way, axis=1, keepdims=True)
        face = foot + np.stack([out[:, 0] * lean, rise * (1 + 0.1 * noise(flat, 0.2, 30 + k)) if k < 2 else top - foot[:, 1], out[:, 1] * lean], axis=1)
        rings.append(face)
        x += STEP + TREAD
        if k < 2:
            tread = ring(12 - 3 * k, HX + x, HZ + x, face[:, 1] + 0.003, 2 + k, 0.011)
            rings.append(tread)
    # Over the crest and out into the grass, ever flatter, as a heap of earth runs out, further in some places than in others.
    far = (1 - 0.08 * ease(0.3, 1.0, way[:, 1])) * (0.95 + 0.34 * noise(flat, 0.7, 9, 2))
    for power, out, share, rough in ((6, 0.03, 1.0, 0.008), (4.5, 0.08, 0.72, 0.01), (3.8, 0.14, 0.34, 0.014), (3.3, 0.2, 0.08, 0.02), (3.0, 0.25, 0.0, 0.026)):
        lump = 0.007 * noise(flat, 0.12, 40 + out) if 0.1 < share < 1 else 0.0
        rings.append(ring(power, HX + x + out * far, HZ + x + out * far, top * share + lump, 6, rough))
    skirt = rings[-1].copy()
    skirt[:, [0, 2]] *= 1.02
    skirt[:, 1] = -0.03
    rings.append(skirt)
    xs, zs = np.linspace(-0.8, 0.8, 6) * HX, np.linspace(-0.8, 0.8, 5) * HZ
    inside = np.array([(a, 0.0, b) for a in xs for b in zs])
    inside[:, [0, 2]] += 0.012 * np.stack([noise(inside, 0.05, 3), noise(inside, 0.05, 4)], axis=1)
    inside[:, 1] = FLOOR + 0.003 * noise(inside, 0.1, 5)
    return Rings(rings, inside, (512, 512), 430, 0.24)


RISERS = ((0, 1), (2, 3), (4, 5))  # between which rings a step's face lies
CREST, TOE = 6, 10


def heap(x, z, wide, deep, y, h, middle, seed):
    """A heap of spoil at (x, z), y above the ground at its foot and y + h at its top."""
    count = 24
    a = np.arctan2(*square(count, 5).T[::-1])  # its rings run round as the page's do
    rings = []
    for k, (out, up) in enumerate(((0.22, 0.95), (0.5, 0.66), (0.8, 0.27), (1.0, 0.0), (1.02, -0.3))):
        ring = np.stack([np.cos(a), np.full(count, k * 0.3), np.sin(a)], axis=1)
        far = out * (1 + 0.2 * noise(ring + seed, 0.6, seed))
        rings.append(np.stack([np.cos(a) * far * wide, np.full(count, y + h * up), np.sin(a) * far * deep], axis=1))
    made = Rings(rings, [(0.0, y + h, 0.0)], middle, 58, 0.2 * wide)
    made.points += (x, 0, z)
    made.along = made.along * 0 + 7.2  # painted as the outside of the bank
    return made


SOIL = {name: linear(c) for name, c in dict(floor=0x7B5532, tread=0xC2925A, face=0x9A683C, pale=0xD0A46C, bank=0xB08250, toe=0x92703F, red=0x8A5530, stone=0xD6B98C).items()}


def ground_tone(p):
    """The loose earth of the bank's foot, wherever it lies."""
    broad, fine = noise(p, 0.16, 7), noise(p, 0.03, 8)
    return SOIL["toe"] * (1 + 0.16 * broad + 0.14 * fine - 0.12 * ease(0.2, 0.6, noise(p, 0.075, 9)))[:, None]


def pebbles(p, cell=0.05, share=0.26):
    """Small stones strewn over the ground: how far each place is one, and how high it stands."""
    here, rng = np.floor(p[:, [0, 2]] / cell).astype(int), np.random.default_rng(4)
    table = rng.random((64, 64, 4))
    dome = np.zeros(len(p))
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            at_ = here + (i, j)
            u, v, size, there = table[at_[:, 0] % 64, at_[:, 1] % 64].T
            r = (0.0035 + 0.0075 * size ** 3) * (there < share)
            d = np.hypot(p[:, 0] - (at_[:, 0] + u) * cell, (p[:, 2] - (at_[:, 1] + v) * cell) * 1.25)
            dome = np.maximum(dome, np.where(r > 0, 1 - (d / np.maximum(r, 1e-6)) ** 2, 0))
    return ease(0.0, 0.35, dome), np.sqrt(np.clip(dome, 0, 1))


def paint(p, along, sky):
    """The pit's colours: layers of earth on the steps' faces, paler edges and treads, all darker the less sky it sees and the deeper it lies."""
    on = lambda name: SOIL[name][None, :]
    broad, clods, fine = noise(p, 0.17, 1), noise(p, 0.05, 2), noise(p, 0.016, 3, 2)
    rgb = np.repeat(on("floor"), len(p), axis=0)

    def lay(name, share):
        nonlocal rgb
        rgb = rgb * (1 - share[:, None]) + on(name) * share[:, None]
    lay("tread", ease(0.9, 1.3, along))
    face = sum(ease(a - 0.02, a + 0.05, along) * ease(b + 0.0, b - 0.12, along) for a, b in RISERS)
    lay("face", face)
    # Layers in the faces, a little wavy.
    height = p.copy() * (0.25, 1.0, 0.25)
    layers = noise(height, 0.022, 4, 2)
    lay("red", face * ease(0.05, 0.4, layers) * 0.75)
    lay("pale", face * ease(-0.15, -0.5, layers) * 0.5)
    # The worn upper edges.
    for _, b in RISERS:
        lay("pale", ease(b - 0.2, b, along) * ease(b + 0.55, b + 0.05, along) * (0.55 + 0.3 * clods))
    outside = ease(CREST - 0.6, CREST + 1.5, along)
    lay("bank", outside)
    low = ease(CREST + 0.6, TOE - 1.2, along)
    rgb = rgb * (1 - low[:, None]) + ground_tone(p * (1, 0, 1)) * low[:, None]
    rgb *= (1 + 0.15 * broad + 0.13 * clods + 0.08 * fine)[:, None]
    stone, dome = pebbles(p)
    stone *= 1 - face
    rgb = rgb * (1 - 0.4 * stone[:, None]) + on("stone") * 0.4 * stone[:, None]
    # Rills washed down the outer slopes.
    a = np.arctan2(p[:, 2], p[:, 0])
    rills = noise(np.stack([a * 0.5, np.hypot(p[:, 0], p[:, 2]) * 0.12, 0 * a], axis=1), 0.022, 12, 2) * outside * (1 - low)
    rgb *= (1 + 0.14 * rills)[:, None]
    # The near bank turns its back to the sun: paler earth keeps it from standing out as a dark wall.
    near = ease(0.12, 0.3, p[:, 2]) * ease(CREST + 0.2, CREST + 1.2, along) * ease(TOE, TOE - 2.0, along)
    rgb *= (1 + 0.24 * near)[:, None]
    inside = ease(CREST, CREST - 1.5, along)
    depth = np.clip(1 - (p[:, 1] - FLOOR) / 0.11, 0, 1)
    shade_ = (0.3 + 0.7 * np.clip(sky, 0, 1) ** 1.25) * (1 - 0.34 * inside * depth)
    # Shade in earth is warm: the blue goes first.
    rgb = rgb * np.stack([shade_ ** 0.9, shade_, shade_ ** 1.12], axis=1)
    relief = 1.8 * clods + 0.7 * fine + 2.6 * dome * (1 - face) + 1.8 * face * layers + 2.2 * rills
    return rgb, relief


# --- what stands in it ----------------------------------------------------------------------------------------------

def made(name, seed=1):
    """A part built in world units."""
    p = Part(name, seed)
    p._frames = [Matrix.Scale(1 / SCALE, 4)]
    return p


def tone(p, tones, spread=0.05):
    return shade(p.random.choice(tones), p.random.uniform(1 - spread, 1 + spread))


def block(p, x0, x1, y0, y1, z0, z1, tones=STONE, worn=0.003):
    """A dressed stone, its edges worn off and paler."""
    faces = p.box(x0, x1, y0, y1, z0, z1, PLAIN, tones[0], bevel=worn / 2)
    return p.weather(faces, PLAIN, tone(p, tones), 0.04, 0.05)


def column(p, x, z, y0, y1, r):
    """A fluted column with its base and capital."""
    p.weather(p.drum(x * 1.0, z, r * 1.32, r * 1.22, y0, y0 + 0.01, PLAIN, STONE[1], n=12), PLAIN, tone(p, WORN), 0.04)
    sides = 12
    shaft = p.drum(x, z, r, r * 0.84, y0 + 0.01, y1 - 0.02, PLAIN, STONE[0], n=sides)
    base = tone(p, STONE, 0.03)
    for face in shaft:
        middle = face.calc_center_median()
        k = round(math.atan2(-middle.y - z, middle.x - x) / math.tau * sides - 0.5)
        for loop in face.loops:
            low = 0.72 + 0.28 * min(max((loop.vert.co.z - y0) / 0.09, 0), 1)
            p.paint_corner(loop, PLAIN, shade(base, (0.82 if k % 2 else 1.06) * low))
    p.weather(p.drum(x, z, r * 0.9, r * 1.35, y1 - 0.02, y1 - 0.009, PLAIN, STONE[2], n=12), PLAIN, tone(p, STONE), 0.03)
    block(p, x - r * 1.45, x + r * 1.45, y1 - 0.009, y1, z - r * 1.45, z + r * 1.45)


def temple(name, seed=5):
    """The temple's front: steps, four columns, the beam and frieze on them and the gable, and as much of its roof as has been dug free. Its origin is
    on the pit's floor under the middle of its columns."""
    p = made(name, seed)
    r = p.random
    base, head, beam, frieze, cornice = 0.058, 0.182, 0.204, 0.224, 0.235
    back = -0.225
    for half, y0, y1, front in ((0.222, DEEP, 0.028, 0.07), (0.211, 0.02, 0.043, 0.05), (0.2, 0.035, base, 0.031)):  # the steps, in slabs
        cuts = [-half, -half * 0.45 + r.uniform(-0.02, 0.02), half * 0.1 + r.uniform(-0.02, 0.02), half * 0.55, half]
        for a, b in zip(cuts, cuts[1:]):
            block(p, a + 0.0008, b - 0.0008, y0, y1 - r.uniform(0, 0.0015), back, front, WORN)
    # The house behind the columns, and its dark door.
    p.box(-0.17, 0.17, DEEP, cornice, back, -0.075, ASHLAR, WALL)
    p.box(-0.034, 0.034, base, 0.15, -0.08, -0.0738, PLAIN, GLOOM)
    for x0, x1, y0, y1 in ((-0.045, -0.032, base, 0.162), (0.032, 0.045, base, 0.162), (-0.052, 0.052, 0.15, 0.165)):
        block(p, x0, x1, y0, y1, -0.08, -0.066, WORN, 0.002)
    for x in (-0.168, -0.057, 0.057, 0.168):
        column(p, x, 0.0, base, head, 0.0195)
    # The beam in three stones, the frieze with its carved blocks, and the cornice.
    for a, b in ((-0.198, -0.057), (-0.057, 0.057), (0.057, 0.198)):
        block(p, a + 0.0007, b - 0.0007, head, beam, -0.08, 0.026)
    for side in (-1, 1):
        block(p, *sorted((side * 0.198, side * 0.16)), head, beam, back, -0.075)
    p.box(-0.192, 0.192, beam, frieze, back, 0.019, PLAIN, shade(STONE[1], 0.85))
    for k in range(9):
        x = -0.18 + k * 0.045
        p.weather(p.box(x - 0.0115, x + 0.0115, beam + 0.001, frieze, 0.012, 0.0265, PLAIN, STONE[0]), PLAIN, tone(p, STONE), 0.04)
    for a, b in ((-0.215, -0.07), (-0.07, 0.085), (0.085, 0.215)):
        block(p, a + 0.0007, b - 0.0007, frieze, cornice, back, 0.038, STONE, 0.0025)
    # The gable.
    peak, eave = 0.314, 0.215
    rise = (peak - cornice) / eave
    p.hull([(x, y, z) for z in (back, 0.018) for x, y in ((-0.2, cornice), (0.2, cornice), (0.0, peak - 0.006))], PLAIN, shade(STONE[1], 0.95))
    for side in (-1, 1):
        for k in range(3):  # the sloping cornice, in three stones
            a, b = k / 3, (k + 1) / 3 - 0.004
            pts = []
            for t in (a, b):
                x, y = side * eave * (1 - t), cornice + rise * eave * t
                pts += [(x, y + up, z) for up in (0.0, 0.02) for z in (0.012, 0.04)]
            p.weather(p.hull(pts, PLAIN, STONE[0], bevel=0.0012), PLAIN, tone(p, STONE), 0.04)
        # Broad roof slabs, each row lying on the one below it.
        rows, along = 3, 5
        for j in range(rows):
            for i in range(along):
                if (side, j, i) in ((1, 0, 1), (1, 0, 4), (-1, 2, 4), (1, 1, 4)):
                    continue  # lost
                z1 = 0.014 - i * (0.014 - back) / along
                z0 = z1 - (0.014 - back) / along + 0.0015
                t0, t1 = j / rows - 0.02, (j + 1) / rows + 0.02
                lift = 0.012 + r.uniform(0, 0.003)
                pts = [(side * eave * (1 - t), cornice + rise * eave * t + up + lean, z) for t, lean in ((t0, 0.006), (t1, 0.0)) for z in (z0, z1) for up in (0.0, lift)]
                p.weather(p.hull(pts, PLAIN, ROOF[0]), PLAIN, tone(p, ROOF, 0.07), 0.04, 0.0)
    p.weather(p.beam((0, peak + 0.013, 0.042), (0, peak + 0.013, back), 0.022, PLAIN, STONE[0], t2=0.012), PLAIN, tone(p, STONE), 0.05)
    # A stump of the side wall still half in the earth, its stones tumbled.
    for x, z, y0, w, h, turn in ((0.245, -0.02, 0.0, 0.055, 0.05, 0.1), (0.25, -0.022, 0.05, 0.05, 0.045, -0.15), (0.248, 0.035, 0.0, 0.05, 0.042, 0.3), (0.252, -0.075, 0.06, 0.055, 0.075, 0.0),
                                 (0.2, 0.085, 0.0, 0.034, 0.026, 0.7)):
        rocks.block(p, x, z, y0 - (0.06 if y0 == 0 else 0.0), y0 + h, w, w * 0.95, WORN, turn, chip=0.14, worn=0.08)
    return p


def ladder(name, foot, head, wide=0.056, seed=7):
    """A stout ladder from foot to head, (x, y, z) each."""
    p = made(name, seed)
    foot, head = np.array(foot, float), np.array(head, float)
    way = head - foot
    side = np.array([-way[2], 0, way[0]]) / math.hypot(way[0], way[2]) * wide / 2
    for s in (-1, 1):
        p.weather(p.beam(foot + side * s, head + side * s, 0.0115, PLAIN, OAK[0]), PLAIN, tone(p, OAK), 0.08, 0.1)
    for k in range(6):
        q = foot + way * (0.1 + 0.155 * k)
        p.weather(p.beam(q - side * 1.18, q + side * 1.18, 0.0085, PLAIN, OAK[2]), PLAIN, tone(p, OAK), 0.08, 0.1)
    return p


def tent(name, seed=9):
    """A ridge tent of heavy canvas on two poles, open toward its front."""
    p = made(name, seed)
    w, d, h = 0.082, 0.1, 0.13
    sag = 0.006
    for side in (-1, 1):
        rows, across = 3, 3
        spot = {}
        for i in range(rows + 1):
            for j in range(across + 1):
                t, v = i / rows, j / across
                dip = sag * math.sin(math.pi * v) * (0.4 + math.sin(math.pi * t))
                spot[i, j] = (side * (w * (1 - t) ** 0.92 - dip * 0.6), h * t - dip - (0.05 if i == 0 else 0.0), d * (1 - 2 * v))
        for i in range(rows):
            for j in range(across):
                quad = [spot[i, j], spot[i + 1, j], spot[i + 1, j + 1], spot[i, j + 1]]
                colour = shade(CANVAS[(i + j) % 3], (0.8, 0.98, 1.08)[i] * p.random.uniform(0.97, 1.03))
                p.sheet(quad, PLAIN, colour, (side, 0.6, 0))
                p.sheet([(x - side * 0.002, y - 0.002, z) for x, y, z in quad], PLAIN, shade(CANVAS[1], 0.35), (-side, -0.6, 0))
        p.beam((side * 0.024, h * 0.72, d + 0.003), (side * (w + 0.05), -0.02, d + 0.03), 0.0035, PLAIN, CANVAS[2])
        p.beam((side * 0.024, h * 0.72, -d - 0.003), (side * (w + 0.05), -0.02, -d - 0.03), 0.0035, PLAIN, CANVAS[2])
        # The flap folded back.
        p.panel([(side * 0.002, h * 0.93, d + 0.002), (side * w * 0.93, 0.004, d + 0.002), (side * w * 0.42, 0.004, d + 0.014)], PLAIN, shade(CANVAS[0], 0.93), thick=0.004)
    p.sheet([(-w, -0.05, -d), (w, -0.05, -d), (0, h, -d)], PLAIN, shade(CANVAS[1], 0.86), (0, 0, -1))
    p.sheet([(-w, -0.05, -d + 0.003), (w, -0.05, -d + 0.003), (0, h, -d + 0.003)], PLAIN, GLOOM, (0, 0, 1))
    for z in (d, -d):
        p.weather(p.beam((0, -0.05, z), (0, h + 0.016, z), 0.009, PLAIN, OAK[0]), PLAIN, OAK[1])
    return p


def finds(name, stones, seed):
    """Dressed stones brought up from the pit, stacked: (x, z, bottom, width, height, turn) each."""
    p = made(name, seed)
    for x, z, y0, w, h, turn in stones:
        rocks.block(p, x, z, y0 if y0 else -0.06, y0 + h, w, w * 0.72, STONE, turn, rough=0.06, chip=0.12, worn=0.06)
    return p


def table(name, seed=15):
    """A trestle table with a pot and a carved head on it."""
    p = made(name, seed)
    for k in range(3):
        z = -0.026 + k * 0.026
        p.weather(p.box(-0.062, 0.062, 0.05, 0.057, z - 0.0125, z + 0.0125, PLAIN, OAK[2], bevel=0.0008), PLAIN, tone(p, OAK), 0.06, 0.15)
    for x in (-0.046, 0.046):
        for s in (-1, 1):
            p.weather(p.beam((x, -0.05, s * 0.052), (x, 0.05, s * 0.008), 0.0085, PLAIN, OAK[0]), PLAIN, tone(p, OAK), 0.06)
    clay = srgb(0xB5623C)
    p.drum(-0.03, 0.0, 0.011, 0.019, 0.057, 0.076, PLAIN, clay, n=10)
    p.drum(-0.03, 0.0, 0.019, 0.009, 0.076, 0.089, PLAIN, shade(clay, 1.12), n=10)
    p.drum(-0.03, 0.0, 0.0125, 0.0125, 0.089, 0.094, PLAIN, shade(clay, 0.9), n=10)
    rocks.block(p, 0.026, 0.0, 0.057, 0.087, 0.034, 0.03, STONE, 0.4, chip=0.25, worn=0.08)
    return p


def buckets(name, seed=17):
    p = made(name, seed)
    for x, z in ((0.0, 0.0), (0.052, -0.022)):
        p.weather(p.drum(x, z, 0.017, 0.023, -0.04, 0.036, PLAIN, OAK[1], n=10), PLAIN, OAK[1], 0.12)
        p.drum(x, z, 0.0225, 0.0238, 0.024, 0.029, PLAIN, IRON, n=10)
        p.drum(x, z, 0.019, 0.013, 0.036, 0.042, PLAIN, srgb(0xA8794A), n=10)
    return p


TEMPLE_AT = -0.15  # how far behind the pit's middle its columns stand


def dig_site():
    x, z, yaw = PLACE
    c, s = math.cos(yaw), math.sin(yaw)

    def put(part, u, v, turn=0.0):
        """Stand a part at (u, v) of the pit's own ground: right of its middle, and before it."""
        return at(part, x + u * c + v * s, z + v * c - u * s, yaw + turn)
    ground = pit()
    earth = Earthwork("contour_dig", [ground, heap(0.53, 0.4, 0.125, 0.105, 0.0, 0.085, (68, 68), 3), heap(-0.06, -0.385, 0.27, 0.125, 0.1, 0.19, (956, 68), 5)], paint, standing=[(-0.21, 0.21, 0.24, -0.37, -0.24)])
    return [
        put(earth, 0, 0),
        put(apron(), 0, 0),
        put(temple("nodecal_temple"), 0.0, TEMPLE_AT),
        put(ladder("nodecal_ladder", (-0.08, 0.0, 0.03), (0.13, 0.16, -0.03)), 0.31, 0.09),
        put(tent("tent"), 0.6, -0.33, 0.62),
        put(table("table"), 0.67, 0.0, 1.0),
        put(finds("finds", ((0.0, 0.0, 0.0, 0.075, 0.042, 0.2), (-0.004, 0.002, 0.041, 0.06, 0.036, -0.3), (0.055, 0.045, 0.0, 0.05, 0.034, 0.9)), 19), 0.63, 0.2, 0.3),
        put(buckets("buckets"), 0.4, 0.53),
    ]


def apron():
    toe = pit().rings[TOE][::2, [0, 2]]
    return Apron("dig", toe, 0.07, 0.13, ground_tone)


# What the game makes of the resource on the tile: the temple dug out is the ruin that stood there, and fossils lie on the pit's floor.
EXTRAS = {"faceDownhill": True, "apart": {"contour_dig": False}, "covers": {"dig": lambda: apron().picture()},
          "resources": {"world:ancienttemple": {"hidden": True}, "world:fossils": {"room": 0.21}}}
