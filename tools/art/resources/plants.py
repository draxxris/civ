"""Fruiting plants grown with the scatter trees' generator (tools/art/trees: ez-tree branch growth, bark, painted
leaf-puff crowns and leaves), so they share the forest's look, in their own greens, hung with fruit far bigger than life, so a resource
reads from the strategy camera as what it bears.

- apple: three yellow-green apple trees heavy with red apples;
- lemon: three dark, glossy-green trees hung with big yellow lemons;
- olives: three low, broad, gnarled olive trees with grey-green crowns, black and yellow-green olives;
- banana: three banana plants, each under great paddle leaves with a hanging bunch of yellow fingers and a purple bud;
- spices: three low chili plants, big red pods standing up out of a rosette of broad leaves;
- wine: wild grapevines, gnarled stems under sprawling mounds of leaves hung with big purple bunches (the raw
  resource; the trellised vineyard is the improvement built on it).

A crown and its bark keep the generator's own textures (the painted leaf clusters and the bark); they are shaded
toward the foot as the scatter trees are (ScatterRenderer.DarkenBase), not by the occlusion bake, which the crown's
overlapping cards would blacken. Fruit sits half out of the foliage, on the crown's top and the sides facing out
(crown_point): the cards' normals are blended over the whole crown, so they do not tell a side from a top.

A resource shows what grows wild, before anyone works it: no baskets, jars or other harvest, which belong to the
improvement built on the tile.
"""
from __future__ import annotations

import math
import random
from functools import cache

import numpy as np

from trees import textures as tree_textures
from trees.growth import DECIDUOUS, Leaves, Level, Shape, grow
from trees.mesh import Group, Surfaces, bark, broadleaf_puffs, clearance, crown_masses, tube
from trees.shapes import MAPLE_SHAPE
from trees.species import _banana, _jitter

from . import bodies, fruit
from .fruit import BANANA, BANANA_BUD, GRAPE, bunch, chili, grapes
from .foliage import GOLDEN_ANGLE, at, crown_point, darken_base, foliage, lit, mesh_of
from .geometry import merge, orient, turned
from .leaves import leaf_skin, rosette
from .writer import Material, Part

# Warmer and yellower than any forest green, so an orchard stands out among a forest's trees.
APPLE_GREEN = [0x5A8228, 0x7AA032, 0x9CBC3E, 0xC4D660]
# Deep and blue-green, like a citrus's glossy leaves, so lemons pop against it.
LEMON_GREEN = [0x2A6A30, 0x3A8640, 0x52A24C, 0x7CC062]
# Olive foliage is silvery grey-green, which is what lets the dark and the yellow-green olives stand out on it.
OLIVE_GREY = [0x5C6C40, 0x788A54, 0x96A66E, 0xB4C08C]
VINE_GREEN = [0x3A6E24, 0x52902C, 0x74AE38, 0xA0CA4E]

# An olive: a short, thick, twisting trunk splitting low into wide-flung limbs under a broad, flat crown.
OLIVE_SHAPE = Shape(DECIDUOUS, [
    Level(length=9, radius=2.0, sections=6, segments=6, gnarliness=0.3),
    Level(length=12, radius=0.6, sections=4, segments=5, angle=62, start=0.35, children=5, gnarliness=0.3),
    Level(length=6, radius=0.6, sections=3, segments=3, angle=50, start=0.2, children=3, gnarliness=0.35),
], Leaves(count=3, start=0.25, angle=30, size=12, size_variance=0.2), force=0.004)


@cache
def bark_of(kind: str, seed: int) -> Material:
    return Material(f"Bark{kind.capitalize()}", texture=tree_textures.bark(kind, seed=seed), roughness=0.95)


CHILI = Material("Chili", colour=(0.9, 0.06, 0.04), roughness=0.25, emissive=(0.14, 0.0, 0.0))
CHILI_ORANGE = Material("ChiliOrange", colour=(1.0, 0.42, 0.04), roughness=0.25, emissive=(0.14, 0.04, 0.0))
CHILI_CAP = Material("ChiliCap", colour=(0.16, 0.4, 0.07), roughness=0.6)
TIMBER = Material("Timber", colour=(0.42, 0.3, 0.18), roughness=0.9)

def fruit_tree(seed: int, height: float, tones: list[int], grown, fruit_size: float, fruits: int, crown: str, *,
               shape: Shape = MAPLE_SHAPE, squash: float = 0.6, spread: float = 1.5, clumps: int = 4,
               bark_kind: str = "furrowed", lying: bool = False) -> Part:
    """A broadleaf tree of the given height (world units) with fruits on its crown, as one part. grown builds one fruit
    from its radius and number (fruit.py); lying fruit lies along the crown instead of hanging stem up."""
    skeleton = grow(_jitter(shape, random.Random(seed), 0.15), seed)
    surfaces = Surfaces()
    bark(surfaces, skeleton, 1, flare=1.25, floor=clearance(skeleton))
    centres, radii = crown_masses(skeleton, clumps, seed, spread=spread)
    broadleaf_puffs(surfaces.leaves, centres, radii, seed, squash=squash)
    wood, leaves = mesh_of(surfaces.bark), mesh_of(surfaces.leaves)
    # Scale to height and stand on the ground (Surfaces.scale_to and rest_on_ground).
    top = max(wood.positions[:, 1].max(), leaves.positions[:, 1].max())
    factor = height / top
    for m in (wood, leaves):
        m.positions = m.positions * factor
    low = min(wood.positions[:, 1].min(), 0.0)
    for m in (wood, leaves):
        m.positions[:, 1] -= low
    darken_base([wood, leaves], height)
    part = Part(f"tree_{seed}", (0, 0, 0)).add(bark_of(bark_kind, 11), wood)
    part.add(foliage(f"{crown}Crown", tuple(tones)), leaves)
    # Fruit spread evenly round the crown, from its shoulders to near its top; the first faces +z, the camera.
    rng = np.random.default_rng(seed)
    for k in range(fruits):
        heading = math.pi / 2 + k * GOLDEN_ANGLE + rng.uniform(-0.25, 0.25)
        spot, way = crown_point(leaves, heading, 0.25 + 0.6 * (k + 0.5) / fruits, sink=0.02)
        up = (np.array([-math.sin(heading), 0.35, math.cos(heading)]) if lying
              else np.array([0, 1.0, 0]) + 0.45 * way)
        for material, mesh in grown(fruit_size * rng.uniform(0.92, 1.08), k):
            mesh = orient(mesh, up, rng.uniform(0, math.tau))
            part.add(material, lit(mesh.transformed(np.eye(3), spot)))
    return part


def apple() -> list[Part]:
    return [
        at(fruit_tree(4101, 0.3, APPLE_GREEN, fruit.apple, 0.05, 4, "Apple"), -0.12, -0.08, "tree_a"),
        at(fruit_tree(4102, 0.27, APPLE_GREEN, fruit.apple, 0.048, 3, "Apple"), 0.11, -0.11, "tree_b"),
        at(fruit_tree(4103, 0.25, APPLE_GREEN, fruit.apple, 0.046, 3, "Apple"), -0.05, 0.12, "tree_c"),
    ]


def lemon() -> list[Part]:
    kwargs = dict(squash=0.75, clumps=5, lying=True)
    return [
        at(fruit_tree(4201, 0.29, LEMON_GREEN, fruit.lemon, 0.05, 4, "Lemon", **kwargs), -0.12, -0.08, "tree_a"),
        at(fruit_tree(4202, 0.26, LEMON_GREEN, fruit.lemon, 0.048, 3, "Lemon", **kwargs), 0.11, -0.11, "tree_b"),
        at(fruit_tree(4203, 0.24, LEMON_GREEN, fruit.lemon, 0.046, 3, "Lemon", **kwargs), -0.05, 0.12, "tree_c"),
    ]


def olives() -> list[Part]:
    """Silvery olive trees hung with black and yellow-green olives: black and green on silver, where dark green olives
    were lost on the leaves and purple ones would read as grapes."""
    def olive(r: float, k: int):
        return fruit.olive(r, k, ripe=k % 2 == 0)
    kwargs = dict(shape=OLIVE_SHAPE, squash=0.45, spread=1.5, clumps=5, bark_kind="weathered", lying=True)
    return [
        at(fruit_tree(4301, 0.23, OLIVE_GREY, olive, 0.044, 5, "Olive", **kwargs), -0.09, -0.06, "tree_a"),
        at(fruit_tree(4302, 0.2, OLIVE_GREY, olive, 0.042, 4, "Olive", **kwargs), 0.11, -0.07, "tree_b"),
        at(fruit_tree(4303, 0.19, OLIVE_GREY, olive, 0.04, 4, "Olive", **kwargs), -0.02, 0.12, "tree_c"),
    ]


# --- banana ------------------------------------------------------------------------------------------------------

def _widest_gap(p: np.ndarray, height: float) -> float:
    """The heading (radians in the xz plane) of the widest gap between a banana plant's leaves, favouring gaps toward
    +z (the camera): the leaves are the plant's points well out from its stem."""
    out = np.hypot(p[:, 0], p[:, 2]) > height * 0.18
    bins = 72
    hit = np.zeros(bins, bool)
    hit[(np.arctan2(p[out, 2], p[out, 0]) % math.tau / math.tau * bins).astype(int) % bins] = True
    best, best_score = math.pi / 2, -1.0
    for start in range(bins):
        if hit[start]:
            continue
        run = 0
        while run < bins and not hit[(start + run) % bins]:
            run += 1
        heading = (start + run / 2) / bins * math.tau
        score = run * (1.5 + math.sin(heading))
        if score > best_score:
            best, best_score = heading, score
    return best


def banana_plant(seed: int, height: float, with_bunch: bool = True) -> Part:
    model = _banana(height=height, leaves=6, seed_base=seed)(0)
    plant, stem = mesh_of(model.surfaces.leaves), mesh_of(model.surfaces.bark)
    darken_base([plant, stem], height)
    leaf = Material("BananaLeaves", texture=model.textures["leaves"], roughness=0.9, cutout=0.5, double_sided=True)
    trunk = Material("BananaStem", texture=model.textures["bark"], roughness=0.95)
    part = Part(f"plant_{seed}", (0, 0, 0)).add(leaf, plant).add(trunk, stem)
    if with_bunch:
        # The stem's top, where the leaves spring from.
        p = plant.positions
        top = stem.positions[:, 1].max()
        fingers, stalk, bud = bunch(seed + 1, height * 0.72)
        # Hung at the crown, out in the widest gap between the leaves (toward the camera where there is one), so no leaf
        # covers it from above.
        a = _widest_gap(p, height)
        hang = np.array([math.cos(a) * height * 0.2, top + height * 0.04, math.sin(a) * height * 0.2])
        part.add(BANANA, lit(fingers.transformed(np.eye(3), hang)))
        part.add(TIMBER, lit(stalk.transformed(np.eye(3), hang), 0.8))
        part.add(BANANA_BUD, lit(bud.transformed(np.eye(3), hang)))
    return part


def banana() -> list[Part]:
    return [
        at(banana_plant(4401, 0.26), -0.08, -0.06, "plant_a"),
        at(banana_plant(4402, 0.24), 0.09, -0.07, "plant_b"),
        at(banana_plant(4403, 0.21), -0.03, 0.09, "plant_c"),
    ]


# --- spices ------------------------------------------------------------------------------------------------------

CHILI_LEAF = leaf_skin("ChiliLeaf", 0x24521F, 0x3A6E26, 0x5A8C32, 0x8EAE58)
CHILI_STEM = Material("ChiliStem", colour=(0.12, 0.3, 0.06), roughness=0.7)


def chili_plant(seed: int, size: float, pods: int) -> Part:
    """A low plant, its leaves about size long, with a bouquet of big pods standing up out of its middle, where the
    camera sees them from above."""
    rng = np.random.default_rng(seed)
    leaves = rosette(seed, [(7, size * 0.2, size, size * 0.46, 0.5, 1.15), (5, size * 0.36, size * 0.72, size * 0.36, 0.8, 1.1)])
    stems = [turned([(size * 0.07, -0.03), (size * 0.055, size * 0.4), (0.0, size * 0.42)], 7)]
    red, orange, caps = [], [], []
    turn = rng.uniform(0, math.tau)
    for k in range(pods):
        # The tallest in the middle; the rest lean out round it, every third one small and still orange.
        a, young = turn + k * math.tau / (pods - 1), k % 3 == 2
        lean = 0.08 if k == 0 else rng.uniform(0.6, 0.78)
        up = np.array([math.cos(a) * math.sin(lean), math.cos(lean), math.sin(a) * math.sin(lean)])
        foot = np.array([0, size * 0.36, 0]) + up * size * (0.42 if k == 0 else 0.3)
        stems.append(bodies.tube([(0, size * 0.32, 0), foot], np.array([0.03, 0.03]) * size, rows=3, sides=6))
        # The pod runs along -Y from its stalk, so it stands up when -Y is turned to up.
        for mesh, kept in zip(chili(size * (0.4 if young else 0.66 if k == 0 else 0.56), 0.2), (orange if young else red, caps)):
            kept.append(lit(orient(mesh, -up, rng.uniform(0, math.tau)).transformed(np.eye(3), foot)))
    return (Part(f"plant_{seed}", (0, 0, 0)).add(CHILI_LEAF, leaves).add(CHILI_STEM, lit(merge(stems), 0.8))
            .add(CHILI, merge(red)).add(CHILI_ORANGE, merge(orange)).add(CHILI_CAP, merge(caps)))


def spices() -> list[Part]:
    return [at(chili_plant(4501 + k, size, pods), x, z, f"plant_{k}") for k, (x, z, size, pods) in enumerate((
        (-0.23, -0.13, 0.27, 5), (0.22, -0.17, 0.26, 5), (0.02, 0.22, 0.28, 6)))]


# --- wine --------------------------------------------------------------------------------------------------------

def vine_clump(seed: int, height: float, bunches: int) -> Part:
    """A wild grapevine: a few gnarled stems twisting up into a sprawling, lumpy mound of leaves, with big bunches
    hanging from its sides, most on the side facing the camera."""
    rng = np.random.default_rng(seed)
    stems = []
    for k in range(3):
        a = math.tau * k / 3 + rng.uniform(-0.5, 0.5)
        reach = height * rng.uniform(0.25, 0.45)
        rings = []
        for i in range(5):
            t = i / 4
            twist = a + t * rng.uniform(1.5, 2.5)
            rings.append((np.array([math.cos(twist) * reach * t, -0.02 + (height * 0.6 + 0.02) * t,
                                    math.sin(twist) * reach * t]), np.eye(3), height * (0.07 - 0.035 * t)))
        g = Group()
        tube(g, rings, 6)
        stems.append(mesh_of(g))
    count = int(rng.integers(5, 8))
    centres, radii = [], []
    for k in range(count):
        a, d = rng.uniform(0, math.tau), (0.0 if k == 0 else rng.uniform(0.35, 0.8)) * height
        centres.append((math.cos(a) * d, height * rng.uniform(0.45, 0.7), math.sin(a) * d * 0.8))
        radii.append(height * (0.5 if k == 0 else rng.uniform(0.3, 0.42)))
    group = Group()
    broadleaf_puffs(group, np.array(centres), np.array(radii), seed, squash=0.6)
    # Spread sideways, so the vine sprawls instead of standing as a round bush.
    leaves = mesh_of(group).transformed(np.diag([1.45, 1.0, 1.3]))
    darken_base([leaves] + stems, height)
    # Bunches hang from the mound's sides, under its rim; the side toward +z (the camera) gets most of them.
    hung = []
    for k in range(bunches):
        # Two in three toward the camera (heading pi/2 is +z), the rest anywhere round the mound.
        a = math.pi / 2 + rng.uniform(-1.3, 1.3) if k % 3 != 2 else rng.uniform(0, math.tau)
        p, n = crown_point(leaves, a, rng.uniform(0.0, 0.35))
        g = grapes(seed + 20 + k, height * rng.uniform(0.78, 0.88))
        hung.append(g.transformed(np.eye(3), p + n * height * 0.03 + (0, height * 0.04, 0)))
    # More bunches lie on the mound's top, sprawled over the leaves, so the vine shows grapes from above too.
    for k in range(max(1, bunches // 2)):
        p, n = crown_point(leaves, k * GOLDEN_ANGLE + seed, rng.uniform(0.6, 0.95))
        length = height * rng.uniform(0.72, 0.8)
        a = rng.uniform(0, math.tau)
        # The bunch runs along -Y from its stem: laid along the slope, its tip a little down.
        g = orient(grapes(seed + 60 + k, length), (math.cos(a), 0.3, math.sin(a)), rng.uniform(0, math.tau))
        hung.append(g.transformed(np.eye(3), p + n * length * 0.15))
    return (Part(f"vine_{seed}", (0, 0, 0)).add(bark_of("furrowed", 11), merge(stems))
            .add(foliage("VineLeaves", tuple(VINE_GREEN)), leaves)
            .add(GRAPE, lit(merge(hung))))


def wine() -> list[Part]:
    return [
        at(vine_clump(4601, 0.17, 2), -0.09, -0.06, "vine_a"),
        at(vine_clump(4602, 0.15, 2), 0.11, -0.06, "vine_b"),
        at(vine_clump(4603, 0.14, 2), 0.0, 0.11, "vine_c"),
    ]


# Radius (authored units) kept free of trees round a resource they would hide: the jungle stands far taller than a
# banana plant, and its round crowns would cover the bunches from the camera.
CLEARINGS = {"banana": 0.56}

MODELS = {
    "apple": apple,
    "lemon": lemon,
    "olives": olives,
    "banana": banana,
    "spices": spices,
    "wine": wine,
}
