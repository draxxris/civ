"""Crops drawn plant by plant rather than as a field of cards (crops.py), because what they bear is what tells them
apart: a few big plants, each with a few pieces far bigger than life, in plain colours.

- corn: tall stalks under arching blades, with fat golden cobs half out of their husks and a tassel on top;
- cotton: three low plants of broad lobed leaves under huge open white bolls;
- coffee: three plants of broad dark leaves, a mound of dark red cherries at the heart of each;
- tobacco: tall plants of very broad, dark leaves under a head of pink flowers;
- cannabis: tall plants of fingered leaves, each topped by a fat bud;
- dye: one big indigo plant crowned with spikes of blue-violet flowers;
- tea: three low plants of broad leaves with bright new shoots and big white flowers;
- potato: big potatoes breaking out of low mounds of dark earth;
- sugar: clumps of thick, jointed cane, golden green and purple, under a spray of long blades.

Like every resource, they show what grows there before anyone works it: no rows, sacks or cut stalks.
"""
from __future__ import annotations

import math
from functools import cache

import numpy as np
from PIL import Image

from trees import textures as tree_textures
from trees.mesh import Atlas, Group, frond

from . import bodies
from .foliage import GOLDEN_ANGLE, at, darken_base, lit, mesh_of
from .geometry import Mesh, blob, box_uvs, finish, lathe, merge, orient, turned
from .leaves import blade, leaf_skin, lobed, rosette
from .textures import SIZE, _image, _mix, _rgb, potato_skin, soil
from .writer import Material, Part

CORN_GREEN = (0x3C7A2A, 0x549A34, 0x74B840, 0x9CD25C)
HUSK_GREEN = (0x7C9A3C, 0x9CB84E, 0xBCD468, 0xDCEA96)
TOBACCO_GREEN = (0x1E4420, 0x2A5828, 0x3A7032, 0x568C42)
CANNABIS_GREEN = (0x2E6A34, 0x3E8A40, 0x5CAA50, 0x8CCC6C)
CANE_GREEN = (0x4A8230, 0x66A03A, 0x8ABE4A, 0xB4D868)


@cache
def blades(name: str, tones: tuple[int, ...]) -> Material:
    """Long leaves cut from the banana plant's painted leaf, in the given tones, darkest first."""
    return Material(name, texture=tree_textures.banana_atlas(list(tones), seed=67), roughness=0.9, cutout=0.5,
                    double_sided=True)


def corn_kernels() -> Image.Image:
    """Golden kernels in soft rows round the cob, no more than a shade between a kernel and its joint."""
    v, u = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    row = np.floor(v * 14)
    joint = np.maximum(np.abs(np.cos(np.pi * (u * 12 + 0.5 * (row % 2)))) ** 8, np.abs(np.cos(np.pi * v * 14)) ** 8)
    return _image(_mix(_rgb(0xFFCE3A)[None, None], _rgb(0xD8921C)[None, None], joint * 0.4))


KERNELS = Material("CornKernels", texture=corn_kernels(), roughness=0.4, emissive=(0.08, 0.05, 0.0))
TASSEL = Material("CornTassel", colour=(0.86, 0.6, 0.2), roughness=0.9)
STALK = Material("CornStalk", colour=(0.26, 0.42, 0.1), roughness=0.8)
COTTON = Material("Cotton", colour=(0.96, 0.95, 0.92), roughness=1.0, emissive=(0.05, 0.05, 0.05))
BOLL = Material("CottonBoll", colour=(0.3, 0.15, 0.06), roughness=0.9)
CHERRY = Material("CoffeeCherry", colour=(0.2, 0.008, 0.004), roughness=0.55)
CHERRY_RED = Material("CoffeeCherryRed", colour=(0.36, 0.014, 0.006), roughness=0.55)
CANE = Material("SugarCane", colour=(0.66, 0.6, 0.08), roughness=0.45)
CANE_PURPLE = Material("SugarCanePurple", colour=(0.42, 0.08, 0.2), roughness=0.45)
CANE_JOINT = Material("SugarCaneJoint", colour=(0.3, 0.2, 0.06), roughness=0.7)


def _spray(foot, count: int, length: float, width: float, rise: tuple[float, float], droop: tuple[float, float],
           rng: np.random.Generator, turn: float = 0.0, climb: float = 0.0) -> Mesh:
    """Blades arching out round a stalk from foot, each climb higher than the last."""
    group = Group()
    foot = np.asarray(foot, float)
    for k in range(count):
        frond(group, foot + np.array([0, climb * k, 0]), turn + k * GOLDEN_ANGLE + rng.uniform(-0.2, 0.2),
              rng.uniform(*rise), length * rng.uniform(0.85, 1.1), width, rng.uniform(*droop), Atlas(2, 1).tile(k),
              segments=5, fold=0.3, roll=rng.uniform(-0.2, 0.2), crown_centre=foot, crown_scale=length)
    return mesh_of(group)


def _ball(r: float, tall: float = 1.0, rows: int = 8, sides: int = 10) -> Mesh:
    """A smooth ball of radius r, tall times as high, centred on the origin."""
    return turned([(r * math.sin(a), -r * tall * math.cos(a)) for a in np.linspace(0, math.pi, rows)], sides)


# --- corn -------------------------------------------------------------------------------------------------------

def cob(length: float) -> list[tuple[Material, Mesh]]:
    """A cob along +Y from its foot, its lower part wrapped in husk leaves that fold away from it."""
    r = length * 0.23
    ear = turned([(r * 0.7, 0.0), (r * 0.95, length * 0.2), (r, length * 0.45), (r * 0.86, length * 0.72),
                  (r * 0.5, length * 0.93), (0.0, length)], 12)
    # Slim leaves springing from round the cob's foot and folding away from it halfway up.
    group = Group()
    for k in range(5):
        a = math.tau * k / 5
        foot = np.array([math.cos(a) * r * 0.75, -length * 0.05, math.sin(a) * r * 0.75])
        frond(group, foot, a, 1.5, length * (0.62 if k % 2 else 0.74), r * 1.5, 1.1, Atlas(2, 1).tile(k), segments=5,
              fold=-0.3, crown_centre=np.zeros(3), crown_scale=length)
    return [(KERNELS, ear), (blades("CornHusk", HUSK_GREEN), mesh_of(group))]


def corn_plant(seed: int, height: float, cobs: int) -> Part:
    rng = np.random.default_rng(seed)
    stalk = turned([(height * 0.036, -0.02), (height * 0.032, height * 0.4), (height * 0.018, height * 0.86),
                    (0.0, height * 0.9)], 7)
    leaves = _spray((0, height * 0.14, 0), 6, height * 0.4, height * 0.12, (0.75, 1.15), (1.5, 2.1), rng,
                    turn=rng.uniform(0, math.tau), climb=height * 0.1)
    darken_base([stalk, leaves], height)
    tassel = []
    for k in range(6):
        a = math.tau * k / 6
        spike = turned([(0.0, 0.0), (height * 0.016, height * 0.06), (height * 0.013, height * 0.15), (0.0, height * 0.2)], 5)
        lean = 0.0 if k == 0 else 0.55
        tassel.append(orient(spike, (math.cos(a) * lean, 1, math.sin(a) * lean)).transformed(np.eye(3), (0, height * 0.86, 0)))
    part = (Part(f"corn_{seed}", (0, 0, 0)).add(STALK, stalk).add(blades("CornLeaves", CORN_GREEN), leaves)
            .add(TASSEL, lit(merge(tassel))))
    for k in range(cobs):
        # The first cob faces +z, the camera; the next is on the other side, higher up.
        a = math.pi / 2 + k * 2.4 + rng.uniform(-0.5, 0.5)
        out = np.array([math.cos(a), 0, math.sin(a)])
        for material, mesh in cob(height * 0.34):
            mesh = orient(mesh, out * 0.5 + np.array([0, 1, 0]), rng.uniform(0, math.tau))
            part.add(material, lit(mesh.transformed(np.eye(3), out * height * 0.09 + np.array([0, height * (0.42 + 0.12 * k), 0]))))
    return part


def corn() -> list[Part]:
    spots = [(-0.18, -0.12, 0.3, 2), (0.02, -0.16, 0.31, 2), (0.2, -0.09, 0.28, 2), (-0.09, 0.07, 0.28, 2),
             (0.11, 0.1, 0.27, 2)]
    return [at(corn_plant(5101 + k, h, n), x, z, f"plant_{k}") for k, (x, z, h, n) in enumerate(spots)]


# --- cotton and coffee --------------------------------------------------------------------------------------------

COTTON_LEAF = leaf_skin("CottonLeaf", 0x24521F, 0x3A6E26, 0x5A8C32, 0x8EAE58, veins=4)
COFFEE_LEAF = leaf_skin("CoffeeLeaf", 0x1A4A24, 0x2A6630, 0x46843A, 0x7CA65C, veins=6)
TWIG = Material("Twig", colour=(0.2, 0.13, 0.06), roughness=0.9)


def boll(r: float, seed: int, big: bool) -> list[tuple[Material, Mesh]]:
    """An open cotton boll, facing +Y: four fat tufts of lint in a brown star of split husk."""
    rng = np.random.default_rng(seed)
    tufts = [finish(blob((r * 0.54, r * 0.52, r * 0.54), seed + k, subdivisions=2 if big else 1, lumps=0.12))
             .transformed(np.eye(3), (math.cos(a) * r * 0.58, r * 0.35, math.sin(a) * r * 0.58))
             for k, a in enumerate(rng.uniform(0, 1) + np.arange(4) * math.tau / 4)]
    star = []
    for k in range(5):
        a = math.tau * (k + 0.5) / 5
        point = turned([(0.0, 0.0), (r * 0.3, r * 0.5), (r * 0.22, r * 1.1), (0.0, r * 1.75)], 5)
        star.append(orient(point, (math.cos(a), 0.1, math.sin(a))))
    return [(COTTON, merge(tufts)), (BOLL, merge(star))]


def cotton_plant(seed: int, size: float, bolls: int) -> Part:
    """A skirt of lobed leaves, about size long, under one huge boll with smaller ones round it."""
    rng = np.random.default_rng(seed)
    turn = rng.uniform(0, math.tau)
    leaves = []
    for k in range(4):
        leaf = lobed(size * rng.uniform(1.04, 1.14), [(-0.72, 0.8), (0.0, 1.0), (0.72, 0.8)], turn + k * math.tau / 4,
                     0.3, 0.75, sinus=0.7)
        leaves.append(leaf.transformed(np.eye(3), (0, size * (0.16 + 0.07 * (k % 2)), 0)))
    part = Part(f"cotton_{seed}", (0, 0, 0)).add(COTTON_LEAF, merge(leaves))
    stems = [turned([(size * 0.06, -0.03), (size * 0.05, size * 0.5), (0.0, size * 0.52)], 7)]
    for k in range(bolls):
        # The ring's first faces +z, the camera.
        a = math.pi / 2 + (k - 1) * math.tau / (bolls - 1) + rng.uniform(-0.15, 0.15)
        way = np.array([0, 1.0, 0.12]) if k == 0 else np.array([math.cos(a), 0.42, math.sin(a)])
        way /= np.linalg.norm(way)
        spot = np.array([0, size * 0.3, 0]) + way * size * (0.4 if k == 0 else 0.52)
        stems.append(bodies.tube([(0, size * 0.28, 0), spot], np.array([0.035, 0.03]) * size, rows=3, sides=6))
        for material, mesh in boll(size * (0.36 if k == 0 else rng.uniform(0.22, 0.24)), seed * 7 + k * 20, k == 0):
            part.add(material, lit(orient(mesh, way, rng.uniform(0, math.tau)).transformed(np.eye(3), spot)))
    return part.add(TWIG, lit(merge(stems), 0.85))


def cotton() -> list[Part]:
    spots = [(-0.22, -0.13, 0.26, 4), (0.21, -0.16, 0.25, 4), (0.02, 0.21, 0.27, 4)]
    return [at(cotton_plant(5201 + k, s, n), x, z, f"plant_{k}") for k, (x, z, s, n) in enumerate(spots)]


def cherries(r: float, berry: float, seed: int, count: int) -> tuple[Mesh, Mesh]:
    """A tight round cluster of cherries, r to their middles, centred on the origin: the dark ones and the brighter ones."""
    ball = _ball(berry, 1.05, rows=7, sides=9)
    dark, red = [], []
    for k in range(count):
        y = 1 - 2 * (k + 0.5) / count
        a, flat = seed + k * GOLDEN_ANGLE, math.sqrt(1 - y * y)
        (red if k % 3 == 1 else dark).append(ball.transformed(np.eye(3), np.array([math.cos(a) * flat, y, math.sin(a) * flat]) * r))
    return merge(dark), merge(red)


def coffee_plant(seed: int, size: float) -> Part:
    """Two tiers of broad glossy leaves, about size long, on a bare stem: a mound of cherries sits in the upper one,
    facing up, and smaller clusters hang between the two."""
    rng = np.random.default_rng(seed)
    leaves = rosette(seed, [(6, size * 0.3, size, size * 0.5, 0.35, 1.0), (6, size * 0.78, size * 0.86, size * 0.44, 0.5, 0.95)],
                     widest=0.5)
    stem = turned([(size * 0.065, -0.03), (size * 0.05, size * 0.8), (0.0, size * 0.84)], 7)
    dark, red = [], []
    turn = math.pi / 2 + rng.uniform(-0.3, 0.3)
    for k in range(4):
        a = turn + (k - 1) * math.tau / 3
        spot = (0, size * 0.98, 0) if k == 0 else (math.cos(a) * size * 0.34, size * 0.6, math.sin(a) * size * 0.34)
        found = cherries(size * (0.21 if k == 0 else 0.1), size * 0.088, seed + k, 20 if k == 0 else 8)
        for mesh, kept in zip(found, (dark, red)):
            kept.append(mesh.transformed(np.eye(3), spot))
    return (Part(f"coffee_{seed}", (0, 0, 0)).add(COFFEE_LEAF, leaves).add(TWIG, lit(stem, 0.85))
            .add(CHERRY, lit(merge(dark))).add(CHERRY_RED, lit(merge(red))))


def coffee() -> list[Part]:
    spots = [(-0.22, -0.13, 0.27), (0.21, -0.16, 0.26), (0.02, 0.21, 0.28)]
    return [at(coffee_plant(5301 + k, s), x, z, f"plant_{k}") for k, (x, z, s) in enumerate(spots)]


# --- sugar --------------------------------------------------------------------------------------------------------

def cane_clump(seed: int, height: float, canes: int) -> Part:
    """Canes leaning out of one root, each in five jointed lengths, with long blades springing from its top."""
    rng = np.random.default_rng(seed)
    golden, purple, joints, leaves = [], [], [], []
    r = height * 0.056
    for k in range(canes):
        a = k * GOLDEN_ANGLE + rng.uniform(-0.2, 0.2)
        spread = 0.0 if k == 0 else rng.uniform(0.2, 0.34)
        way = np.array([math.cos(a) * spread, 1.0, math.sin(a) * spread])
        way /= np.linalg.norm(way)
        root = np.array([math.cos(a), 0, math.sin(a)]) * (0.0 if k == 0 else height * 0.12)
        tall = height * rng.uniform(0.6, 0.72)
        count = 5
        # Each length is a little slimmer than the joints it runs between; the top is closed.
        shape = [(r * (0.88 if i % 2 else 1.04), -0.02 + (tall + 0.02) * i / (count * 2)) for i in range(count * 2 + 1)]
        stem = turned([*shape, (0.0, tall + r * 0.4)], 10)
        rings = [lathe([(r * 1.1, tall * i / count - r * 0.09), (r * 1.1, tall * i / count + r * 0.09)], sides=10)
                 for i in range(1, count)]
        (purple if k % 3 == 1 else golden).append(orient(stem, way).transformed(np.eye(3), root))
        ring = merge(rings)
        ring.uvs = None
        joints.append(orient(ring, way).transformed(np.eye(3), root))
        leaves.append(_spray(root + way * tall, 4, height * 0.5, height * 0.085, (0.7, 1.3), (1.4, 2.2), rng, turn=a))
    parts = [merge(golden), merge(purple), merge(joints), merge(leaves)]
    darken_base(parts, height * 0.7)
    return (Part(f"cane_{seed}", (0, 0, 0)).add(CANE, parts[0]).add(CANE_PURPLE, parts[1]).add(CANE_JOINT, parts[2])
            .add(blades("CaneLeaves", CANE_GREEN), parts[3]))


def sugar() -> list[Part]:
    return [at(cane_clump(5401, 0.34, 6), -0.13, -0.09, "clump_a"), at(cane_clump(5402, 0.31, 5), 0.15, -0.05, "clump_b"),
            at(cane_clump(5403, 0.28, 5), -0.01, 0.14, "clump_c")]


# --- tobacco ------------------------------------------------------------------------------------------------------

TOBACCO_FLOWER = Material("TobaccoFlower", colour=(0.92, 0.36, 0.52), roughness=0.7, emissive=(0.06, 0.02, 0.03))


def tobacco_plant(seed: int, height: float) -> Part:
    """A stout stalk ringed by huge drooping leaves, smaller toward the top, under a head of pink trumpets."""
    rng = np.random.default_rng(seed)
    stalk = turned([(height * 0.035, -0.02), (height * 0.03, height * 0.5), (height * 0.018, height * 0.88), (0.0, height * 0.9)], 7)
    turn = rng.uniform(0, math.tau)
    tiers = [_spray((0, height * y, 0), n, height * long, height * wide, rise, (1.2, 1.7), rng, turn=turn + y * 9)
             for y, n, long, wide, rise in ((0.12, 5, 0.6, 0.34, (0.55, 0.8)), (0.36, 4, 0.5, 0.29, (0.7, 0.95)),
                                            (0.58, 3, 0.36, 0.2, (0.85, 1.1)))]
    leaves = merge(tiers)
    darken_base([stalk, leaves], height)
    flowers = []
    for k in range(7):
        a = k * GOLDEN_ANGLE
        way = np.array([math.cos(a) * (0.0 if k == 0 else 0.8), 1.0, math.sin(a) * (0.0 if k == 0 else 0.8)])
        trumpet = turned([(0.0, 0.0), (height * 0.014, height * 0.03), (height * 0.02, height * 0.09),
                          (height * 0.055, height * 0.13), (0.0, height * 0.115)], 7)
        flowers.append(orient(trumpet, way).transformed(np.eye(3), (0, height * 0.86, 0)))
    return (Part(f"tobacco_{seed}", (0, 0, 0)).add(STALK, stalk).add(blades("TobaccoLeaves", TOBACCO_GREEN), leaves)
            .add(TOBACCO_FLOWER, lit(merge(flowers))))


def tobacco() -> list[Part]:
    spots = [(-0.17, -0.11, 0.27), (0.05, -0.16, 0.28), (0.21, -0.03, 0.25), (-0.06, 0.09, 0.25), (0.13, 0.15, 0.23)]
    return [at(tobacco_plant(5501 + k, h), x, z, f"plant_{k}") for k, (x, z, h) in enumerate(spots)]


# --- cannabis -----------------------------------------------------------------------------------------------------

BUD = Material("CannabisBud", colour=(0.56, 0.68, 0.14), roughness=0.9, emissive=(0.05, 0.06, 0.01))


def fingered_leaf(group: Group, foot, heading: float, rise: float, length: float, crown_centre, crown_scale: float) -> None:
    """A leaf of seven narrow fingers fanning from the end of its stalk, the middle one longest."""
    foot = np.asarray(foot, float)
    out = np.array([math.cos(heading) * math.cos(rise), math.sin(rise), math.sin(heading) * math.cos(rise)])
    palm = foot + out * length * 0.35
    for k in range(-3, 4):
        reach = length * (1.0, 0.86, 0.64, 0.4)[abs(k)]
        frond(group, palm, heading + k * 0.5, rise * (1 - 0.12 * abs(k)), reach, length * 0.2, 0.7, Atlas(2, 1).tile(abs(k)),
              segments=3, fold=0.2, crown_centre=crown_centre, crown_scale=crown_scale)


def cannabis_plant(seed: int, height: float) -> Part:
    rng = np.random.default_rng(seed)
    stalk = turned([(height * 0.028, -0.02), (height * 0.022, height * 0.5), (0.0, height * 0.86)], 7)
    group = Group()
    turn = rng.uniform(0, math.tau)
    for k in range(11):
        t = k / 10
        fingered_leaf(group, (0, height * (0.16 + 0.6 * t), 0), turn + k * GOLDEN_ANGLE, 0.35 + 0.5 * t,
                      height * (0.4 - 0.2 * t), np.array([0, height * 0.4, 0]), height * 0.5)
    leaves = mesh_of(group)
    darken_base([stalk, leaves], height)
    # The bud: small swellings packed round a cone, so it tapers evenly to its tip.
    bud = []
    for k in range(22):
        t = k / 21
        a, across = k * GOLDEN_ANGLE, height * 0.05 * (1 - t) ** 0.8
        spot = np.array([math.cos(a) * across, height * (0.7 + 0.28 * t), math.sin(a) * across])
        bud.append(_ball(height * (0.036 - 0.014 * t), 1.4, rows=6, sides=7).transformed(np.eye(3), spot))
    return (Part(f"cannabis_{seed}", (0, 0, 0)).add(STALK, stalk).add(blades("CannabisLeaves", CANNABIS_GREEN), leaves)
            .add(BUD, lit(merge(bud))))


def cannabis() -> list[Part]:
    spots = [(-0.17, -0.11, 0.29), (0.05, -0.16, 0.3), (0.21, -0.02, 0.27), (-0.06, 0.09, 0.27), (0.13, 0.15, 0.24)]
    return [at(cannabis_plant(5601 + k, h), x, z, f"plant_{k}") for k, (x, z, h) in enumerate(spots)]


# --- dye ----------------------------------------------------------------------------------------------------------

INDIGO = Material("IndigoFlower", colour=(0.07, 0.055, 0.56), roughness=0.6, emissive=(0.015, 0.012, 0.1))
INDIGO_PALE = Material("IndigoFlowerPale", colour=(0.17, 0.22, 0.86), roughness=0.6, emissive=(0.04, 0.03, 0.12))


INDIGO_LEAF = leaf_skin("IndigoLeaf", 0x24552C, 0x367238, 0x569046, 0x8AB068)


def flower_spike(length: float, r: float) -> tuple[Mesh, Mesh]:
    """A flower spike along +Y from its foot: rings of fat florets, smaller and paler toward the tip. Returns the deep
    ones and the pale ones."""
    deep, pale = [], []
    levels = 6
    for level in range(levels):
        t = level / (levels - 1)
        count = 5 if level < 4 else 4 if level == 4 else 1
        size = r * (1 - 0.42 * t)
        across = 0.0 if count == 1 else size * 1.15
        for j in range(count):
            a = math.tau * j / count + level * 0.7
            floret = _ball(size, 1.15, rows=5, sides=6).transformed(np.eye(3), (math.cos(a) * across, length * (0.1 + 0.8 * t ** 0.88),
                                                                              math.sin(a) * across))
            (pale if level >= 4 else deep).append(floret)
    return merge(deep), merge(pale)


def dye() -> list[Part]:
    """One big plant: a dome of leafy shoots, each bearing a flower spike, the tallest in the middle."""
    rng = np.random.default_rng(5701)
    leaves, stems, deep, pale = [], [], [], []
    rings = [(1, 0.0, 0.2, 0.0, 0.34), (4, 0.13, 0.17, 0.2, 0.29), (6, 0.27, 0.1, 0.5, 0.23)]
    for ring, (count, out, high, lean, spike) in enumerate(rings):
        for k in range(count):
            a = math.pi / 2 + math.tau * (k + 0.5 * (ring % 2)) / count + rng.uniform(-0.12, 0.12)
            way = np.array([math.cos(a) * lean, 1.0, math.sin(a) * lean])
            foot = np.array([math.cos(a) * out, high, math.sin(a) * out])
            shoot = rosette(5710 + ring * 10 + k, [(7, 0.0, 0.19, 0.095, 0.15, 0.9), (5, 0.05, 0.13, 0.07, 0.6, 0.9)], widest=0.55)
            # Leaves low on the plant lie in the shade of those above.
            shoot.shade = shoot.shade * (0.9 + 0.1 * high / 0.2)
            leaves.append(orient(shoot, way * (1, 1.6, 1)).transformed(np.eye(3), foot))
            stems.append(bodies.tube([(foot[0] * 0.2, -0.03, foot[2] * 0.2), foot, foot + way * 0.08], [0.014, 0.012, 0.01], rows=5, sides=6))
            length = spike * rng.uniform(0.93, 1.07)
            for mesh, kept in zip(flower_spike(length, 0.031 if ring < 2 else 0.028), (deep, pale)):
                kept.append(lit(orient(mesh, way, rng.uniform(0, math.tau)).transformed(np.eye(3), foot + way * 0.05)))
    return [Part("plant", (0, 0, 0)).add(INDIGO_LEAF, merge(leaves)).add(STALK, lit(merge(stems), 0.7))
            .add(INDIGO, merge(deep)).add(INDIGO_PALE, merge(pale))]


# --- tea ----------------------------------------------------------------------------------------------------------

TEA_LEAF = leaf_skin("TeaLeaf", 0x20501F, 0x34702A, 0x529036, 0x88B05A, veins=6)
TEA_SHOOT = leaf_skin("TeaShoot", 0x6E9E30, 0x8EBC3C, 0xB4D858, 0xD2E88C, veins=3)
TEA_PETAL = Material("TeaPetal", colour=(0.95, 0.94, 0.88), roughness=0.7, emissive=(0.05, 0.05, 0.04), double_sided=True)
TEA_HEART = Material("TeaHeart", colour=(0.95, 0.55, 0.05), roughness=0.8, emissive=(0.06, 0.03, 0.0))


def tea_flower(r: float) -> tuple[Mesh, Mesh]:
    """An open tea flower facing +Y, r in radius: six broad cupped petals round a golden heart. Returns both."""
    petals = [_ball(r * 0.4, 1.35, rows=6, sides=9).transformed(np.diag([1.0, 1.0, 0.22])) for _ in range(6)]
    found = []
    for k, petal in enumerate(petals):
        a = math.tau * k / 6
        # The petal's flat side faces up: it is turned round its own length to match its heading.
        way = np.array([math.cos(a), 0.0, math.sin(a)])
        side = np.array([-math.sin(a), 0.0, math.cos(a)])
        lean = way * math.cos(0.3) + np.array([0, math.sin(0.3), 0])
        found.append(petal.transformed(np.stack([side, lean, np.cross(side, lean)], 1), way * r * 0.55 + np.array([0, r * (0.12 + 0.03 * (k % 2)), 0])))
    return merge(found), _ball(r * 0.3, 0.8, rows=7, sides=10).transformed(np.eye(3), (0, r * 0.2, 0))


def tea_plant(seed: int, size: float) -> Part:
    """A low plant of broad leaves, about size long, with the fresh growth tea is known by standing out of its middle, two
    leaves and a bud, and three big white flowers round it."""
    rng = np.random.default_rng(seed)
    leaves = rosette(seed, [(7, size * 0.18, size, size * 0.44, 0.4, 1.05), (6, size * 0.4, size * 0.76, size * 0.36, 0.7, 1.0)], widest=0.48)
    stems = [turned([(size * 0.06, -0.03), (size * 0.045, size * 0.6), (0.0, size * 0.64)], 7)]
    turn = rng.uniform(0, math.tau)
    shoot = [blade(size * long, size * wide, turn + a, rise, droop, fold=0.5)
             for a, long, wide, rise, droop in ((0.0, 0.78, 0.34, 1.1, 0.7), (math.pi, 0.72, 0.32, 1.1, 0.7), (1.6, 0.68, 0.24, 1.5, 0.1))]
    shoot = merge([lit(m).transformed(np.eye(3), (0, size * 0.55, 0)) for m in shoot])
    petals, hearts = [], []
    for k in range(3):
        # The first faces +z, the camera.
        a = math.pi / 2 + k * math.tau / 3 + rng.uniform(-0.2, 0.2)
        spot = np.array([math.cos(a) * size * 0.55, size * 0.7, math.sin(a) * size * 0.55])
        stems.append(bodies.tube([(0, size * 0.3, 0), spot], np.array([0.03, 0.025]) * size, rows=3, sides=6))
        for mesh, kept in zip(tea_flower(size * 0.29), (petals, hearts)):
            kept.append(lit(orient(mesh, (math.cos(a) * 0.55, 1.0, math.sin(a) * 0.55 + 0.15), rng.uniform(0, 1)).transformed(np.eye(3), spot)))
    return (Part(f"tea_{seed}", (0, 0, 0)).add(TEA_LEAF, leaves).add(STALK, lit(merge(stems), 0.7)).add(TEA_SHOOT, shoot)
            .add(TEA_PETAL, merge(petals)).add(TEA_HEART, merge(hearts)))


def tea() -> list[Part]:
    spots = [(-0.22, -0.13, 0.27), (0.21, -0.16, 0.26), (0.02, 0.21, 0.28)]
    return [at(tea_plant(5801 + k, s), x, z, f"plant_{k}") for k, (x, z, s) in enumerate(spots)]


# --- potato -------------------------------------------------------------------------------------------------------

EARTH = Material("PotatoEarth", texture=soil(), roughness=0.95)
POTATO = Material("Potato", texture=potato_skin(), roughness=0.85)


def potato_mound(seed: int, wide: float, potatoes: int) -> Part:
    """A low mound of dark earth, wide in radius, with potatoes breaking out of it: one on top, the rest round it."""
    rng = np.random.default_rng(seed)
    tall = wide * 0.42
    mound = finish(blob((wide, tall, wide * 0.92), seed, subdivisions=3, lumps=0.12))
    found = []
    for k in range(potatoes):
        # The ring starts on the side facing the camera (+z).
        a = math.pi / 2 + math.tau * k / max(potatoes - 1, 1) + rng.uniform(-0.15, 0.15)
        out = 0.0 if k == potatoes - 1 else rng.uniform(0.6, 0.72)
        r = wide * rng.uniform(0.19, 0.24)
        lump = box_uvs(finish(blob((r * 1.45, r * 0.85, r), seed * 3 + k, subdivisions=2, lumps=0.22)), r * 2.6)
        lump = orient(lump, (math.cos(a) * out * 0.7, 1, math.sin(a) * out * 0.7), rng.uniform(0, math.tau))
        found.append(lump.transformed(np.eye(3), (math.cos(a) * wide * out, tall * math.sqrt(1 - out * out) + r * 0.05,
                                                  math.sin(a) * wide * out * 0.92)))
    return Part(f"potato_{seed}", (0, 0, 0)).add(EARTH, lit(mound)).add(POTATO, lit(merge(found)))


def potato() -> list[Part]:
    spots = [(-0.16, -0.11, 0.2, 6), (0.18, -0.12, 0.17, 5), (0.04, 0.17, 0.18, 5)]
    return [at(potato_mound(5901 + k, wide, n), x, z, f"mound_{k}") for k, (x, z, wide, n) in enumerate(spots)]


MODELS = {
    "corn": corn,
    "cotton": cotton,
    "coffee": coffee,
    "sugar": sugar,
    "tobacco": tobacco,
    "cannabis": cannabis,
    "dye": dye,
    "tea": tea,
    "potato": potato,
}
