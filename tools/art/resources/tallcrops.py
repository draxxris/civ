"""Crops drawn plant by plant rather than as a field of cards (crops.py), because what they bear is what tells them
apart: a few big plants, each with a few pieces far bigger than life, in plain colours.

- corn: tall stalks under arching blades, with fat golden cobs half out of their husks and a tassel on top;
- cotton: low bushes covered in open white bolls;
- coffee: upright, dark bushes with tight bunches of dark red cherries;
- tobacco: tall plants of very broad, dark leaves under a head of pink flowers;
- cannabis: tall plants of fingered leaves, each topped by a fat bud;
- dye: indigo, low bushes under spikes of blue-violet flowers;
- tea: low, dense bushes with bright new tips and white flowers;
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

from .foliage import GOLDEN_ANGLE, at, bush, crown_point, darken_base, foliage, lit, mesh_of
from .geometry import Mesh, blob, box_uvs, finish, lathe, merge, orient, turned
from .textures import SIZE, _image, _mix, _rgb, potato_skin, soil
from .writer import Material, Part

CORN_GREEN = (0x3C7A2A, 0x549A34, 0x74B840, 0x9CD25C)
HUSK_GREEN = (0x7C9A3C, 0x9CB84E, 0xBCD468, 0xDCEA96)
COTTON_GREEN = (0x3E6430, 0x56803C, 0x74A04C, 0x9CC068)
COFFEE_GREEN = (0x1E5A30, 0x2C7440, 0x449252, 0x6CB46C)
TOBACCO_GREEN = (0x1E4420, 0x2A5828, 0x3A7032, 0x568C42)
CANNABIS_GREEN = (0x2E6A34, 0x3E8A40, 0x5CAA50, 0x8CCC6C)
INDIGO_GREEN = (0x34704A, 0x4A8C5A, 0x6CAC72, 0x9CCC94)
TEA_GREEN = (0x2E6E2A, 0x448E34, 0x66AE42, 0x98CE5C)
TEA_TIP = (0x8CB83C, 0xB0D24C, 0xCCE468, 0xE8F694)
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
BOLL = Material("CottonBoll", colour=(0.2, 0.11, 0.05), roughness=0.9)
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


def _petals(r: float, count: int, open_: float) -> Mesh:
    """A flower facing +Y: count rounded petals round its middle, tipped open_ up from flat."""
    found = []
    for k in range(count):
        a = math.tau * k / count
        petal = _ball(r * 0.5, 1.0, rows=5, sides=6).transformed(np.diag([0.8, 1.15, 0.35]))
        way = np.array([math.cos(a), open_, math.sin(a)])
        found.append(orient(petal, way).transformed(np.eye(3), way / np.linalg.norm(way) * r * 0.55))
    return merge(found)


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


# --- bushes: cotton and coffee ------------------------------------------------------------------------------------

def boll(r: float, seed: int) -> list[tuple[Material, Mesh]]:
    """An open cotton boll, facing +Y: four fat tufts of lint in a brown star of split husk."""
    rng = np.random.default_rng(seed)
    tufts = [finish(blob((r * 0.62, r * 0.6, r * 0.62), seed + k, subdivisions=1, lumps=0.1))
             .transformed(np.eye(3), (math.cos(a) * r * 0.48, r * 0.3, math.sin(a) * r * 0.48))
             for k, a in enumerate(rng.uniform(0, 1) + np.arange(4) * math.tau / 4)]
    tufts.append(finish(blob((r * 0.5,) * 3, seed + 9, subdivisions=1, lumps=0.1)).transformed(np.eye(3), (0, r * 0.62, 0)))
    star = []
    for k in range(4):
        a = math.tau * (k + 0.5) / 4
        point = turned([(0.0, 0.0), (r * 0.24, r * 0.35), (0.0, r * 1.15)], 4)
        star.append(orient(point, (math.cos(a), 0.12, math.sin(a))))
    return [(COTTON, merge(tufts)), (BOLL, merge(star))]


def cotton_bush(seed: int, height: float, bolls: int) -> Part:
    rng = np.random.default_rng(seed)
    crown = bush(seed, height, height * 1.35, 1)
    part = Part(f"cotton_{seed}", (0, 0, 0)).add(foliage("CottonLeaves", COTTON_GREEN), crown)
    for k in range(bolls):
        heading = math.pi / 2 + k * GOLDEN_ANGLE + rng.uniform(-0.2, 0.2)
        spot, way = crown_point(crown, heading, 0.1 + 0.82 * k / max(bolls - 1, 1), sink=0.03)
        for material, mesh in boll(height * 0.25 * rng.uniform(0.9, 1.1), seed * 7 + k * 20):
            mesh = orient(mesh, way + np.array([0, 0.35, 0]), rng.uniform(0, math.tau))
            part.add(material, lit(mesh.transformed(np.eye(3), spot)))
    return part


def cotton() -> list[Part]:
    spots = [(-0.17, -0.11, 0.17, 6), (0.05, -0.16, 0.16, 5), (0.22, -0.02, 0.15, 5), (-0.07, 0.08, 0.16, 5),
             (0.12, 0.15, 0.14, 5)]
    return [at(cotton_bush(5201 + k, h, n), x, z, f"bush_{k}") for k, (x, z, h, n) in enumerate(spots)]


def coffee_bush(seed: int, height: float, clusters: int) -> Part:
    """An upright bush of three tiers, hung with tight bunches of dark red cherries, a few of them brighter."""
    rng = np.random.default_rng(seed)
    crown = bush(seed, height, height * 0.95, 3)
    dark, red = [], []
    r = height * 0.054
    berry = _ball(r, 1.08, rows=6, sides=8)
    for k in range(clusters):
        heading = math.pi / 2 + k * GOLDEN_ANGLE + rng.uniform(-0.2, 0.2)
        spot, way = crown_point(crown, heading, -0.45 + 1.25 * (k + 0.5) / clusters, sink=0.0)
        # Rings of berries round the twig, widest in the middle.
        for ring, (count, across) in enumerate(((1, 0.0), (4, 1.45), (5, 1.75), (3, 1.15))):
            for j in range(count):
                a = math.tau * j / count + ring * 0.6
                centre = spot + way * r * 0.6 + r * np.array([math.cos(a) * across, (ring - 1.5) * 1.5, math.sin(a) * across])
                (red if (k + j + ring) % 5 == 2 else dark).append(berry.transformed(np.eye(3), centre))
    return (Part(f"coffee_{seed}", (0, 0, 0)).add(foliage("CoffeeLeaves", COFFEE_GREEN), crown)
            .add(CHERRY, lit(merge(dark))).add(CHERRY_RED, lit(merge(red))))


def coffee() -> list[Part]:
    spots = [(-0.16, -0.11, 0.24, 7), (0.09, -0.15, 0.22, 6), (-0.05, 0.11, 0.21, 6), (0.19, 0.07, 0.19, 5)]
    return [at(coffee_bush(5301 + k, h, n), x, z, f"bush_{k}") for k, (x, z, h, n) in enumerate(spots)]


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

INDIGO = Material("IndigoFlower", colour=(0.1, 0.1, 0.72), roughness=0.6, emissive=(0.02, 0.02, 0.12))
INDIGO_PALE = Material("IndigoFlowerPale", colour=(0.34, 0.24, 0.9), roughness=0.6, emissive=(0.04, 0.03, 0.12))


def indigo_bush(seed: int, height: float, spikes: int) -> Part:
    """A low bush with flower spikes standing up out of it: florets packed round a stem, paler toward the tip."""
    rng = np.random.default_rng(seed)
    crown = bush(seed, height, height * 1.5, 1)
    deep, pale = [], []
    for k in range(spikes):
        spot, way = crown_point(crown, math.pi / 2 + k * GOLDEN_ANGLE, 0.95 - 0.6 * k / max(spikes - 1, 1), sink=0.1)
        lean = way * 0.6 + np.array([0, 1.0, 0])
        lean /= np.linalg.norm(lean)
        tall, r = height * rng.uniform(0.75, 0.9), height * 0.085
        for level in range(6):
            t = level / 5
            for j in range(4 if level < 5 else 1):
                a = math.tau * j / 4 + level * 0.8
                across = r * 1.05 * (1 - 0.75 * t) if level < 5 else 0.0
                floret = _ball(r * (1.0 - 0.45 * t), 0.9, rows=5, sides=6)
                spike = orient(floret.transformed(np.eye(3), (math.cos(a) * across, tall * (0.15 + 0.8 * t), math.sin(a) * across)), lean)
                (pale if level >= 4 else deep).append(spike.transformed(np.eye(3), spot))
    return (Part(f"indigo_{seed}", (0, 0, 0)).add(foliage("IndigoLeaves", INDIGO_GREEN), crown)
            .add(INDIGO, lit(merge(deep))).add(INDIGO_PALE, lit(merge(pale))))


def dye() -> list[Part]:
    spots = [(-0.17, -0.1, 0.13, 6), (0.05, -0.15, 0.125, 5), (0.21, 0.0, 0.12, 5), (-0.05, 0.1, 0.12, 5), (0.14, 0.16, 0.11, 4)]
    return [at(indigo_bush(5701 + k, h, n), x, z, f"bush_{k}") for k, (x, z, h, n) in enumerate(spots)]


# --- tea ----------------------------------------------------------------------------------------------------------

TEA_PETAL = Material("TeaPetal", colour=(0.95, 0.94, 0.86), roughness=0.8, emissive=(0.04, 0.04, 0.03))
TEA_HEART = Material("TeaHeart", colour=(0.95, 0.62, 0.08), roughness=0.8)


def tea_bush(seed: int, height: float, tips: int, flowers: int) -> Part:
    """A dense, low bush. Its new growth stands out of the top in tips of two leaves and a bud, the part that is
    picked, with a few white flowers among them."""
    rng = np.random.default_rng(seed)
    crown = bush(seed, height, height * 1.6, 1)
    group = Group()
    for k in range(tips):
        spot, way = crown_point(crown, k * GOLDEN_ANGLE, 0.97 - 0.6 * k / tips, sink=0.06)
        turn = rng.uniform(0, math.tau)
        for j, (rise, long) in enumerate(((0.75, 0.42), (0.75, 0.42), (1.45, 0.36))):
            frond(group, spot, turn + j * math.pi, rise, height * long, height * 0.17, 0.5, Atlas(2, 1).tile(j), segments=3,
                  fold=0.3, crown_centre=spot - way * height * 0.3, crown_scale=height * 0.6)
    part = (Part(f"tea_{seed}", (0, 0, 0)).add(foliage("TeaLeaves", TEA_GREEN), crown)
            .add(blades("TeaTips", TEA_TIP), lit(mesh_of(group))))
    for k in range(flowers):
        spot, way = crown_point(crown, math.pi / 2 + k * 2.1 + rng.uniform(-0.3, 0.3), 0.3, sink=0.0)
        place = lambda m: lit(orient(m, way + np.array([0, 0.2, 0])).transformed(np.eye(3), spot))  # noqa: E731
        part.add(TEA_PETAL, place(_petals(height * 0.17, 5, 0.35))).add(TEA_HEART, place(_ball(height * 0.07)))
    return part


def tea() -> list[Part]:
    spots = [(-0.16, -0.11, 0.15, 11, 3), (0.06, -0.15, 0.14, 10, 3), (0.2, 0.01, 0.13, 9, 2), (-0.06, 0.09, 0.14, 10, 3),
             (0.13, 0.16, 0.12, 8, 2)]
    return [at(tea_bush(5801 + k, h, n, f), x, z, f"bush_{k}") for k, (x, z, h, n, f) in enumerate(spots)]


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
