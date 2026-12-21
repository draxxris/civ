"""Fruiting plants grown with the scatter trees' generator (tools/art/trees: ez-tree branch growth, bark, painted
leaf-puff crowns and leaves), so they share the forest's look, in their own greens, hung with fruit far bigger than life, so a resource
reads from the strategy camera as what it bears.

- apple: three yellow-green apple trees heavy with red apples;
- lemon: three dark, glossy-green trees hung with big yellow lemons;
- olives: three low, broad, gnarled olive trees with grey-green crowns, black and yellow-green olives;
- banana: three banana plants, each under great paddle leaves with a hanging bunch of yellow fingers and a purple bud;
- spices: four bushes hung with red and orange chilies;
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
from trees.species import _banana, _jitter, _shrub

from . import fruit
from .fruit import BANANA, BANANA_BUD, GRAPE, bunch, chili, grapes
from .geometry import Mesh, finish, merge, orient
from .writer import Material, Part

# Warmer and yellower than any forest green, so an orchard stands out among a forest's trees.
APPLE_GREEN = [0x5A8228, 0x7AA032, 0x9CBC3E, 0xC4D660]
# Deep and blue-green, like a citrus's glossy leaves, so lemons pop against it.
LEMON_GREEN = [0x2A6A30, 0x3A8640, 0x52A24C, 0x7CC062]
# Olive foliage is silvery grey-green, which is what lets the dark and the yellow-green olives stand out on it.
OLIVE_GREY = [0x5C6C40, 0x788A54, 0x96A66E, 0xB4C08C]
VINE_GREEN = [0x3A6E24, 0x52902C, 0x74AE38, 0xA0CA4E]
CHILI_GREEN = [0x2E6A34, 0x40863E, 0x5CA248, 0x88C05C]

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

# Share of a tree's height its trunk and lower crown darken over toward the ground, and how dark its foot is
# (ScatterRenderer.DarkenBase's numbers).
BASE_REACH, BASE_SHADE = 0.55, 0.70
GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))


@cache
def foliage(name: str, tones: tuple[int, ...]) -> Material:
    """A crown's leaf-puff cards in the given tones, darkest first."""
    return Material(name, texture=tree_textures.broadleaf_puff_atlas(list(tones), seed=53), roughness=0.95,
                    cutout=0.5, double_sided=True)


def crown_point(crown: Mesh, heading: float, rise: float, sink: float = 0.12) -> tuple[np.ndarray, np.ndarray]:
    """The point on a crown's foliage seen from its middle along a heading (radians in the xz plane) and a rise (the
    direction's y, -1 to 1), sunk by a share of its distance from the middle, and that direction. The foliage's
    surface is taken from the points near the direction, since the crown is loose cards and not a closed solid."""
    p = crown.positions
    middle = (p.min(axis=0) + p.max(axis=0)) / 2
    flat = math.sqrt(max(0.0, 1 - rise * rise))
    way = np.array([math.cos(heading) * flat, rise, math.sin(heading) * flat])
    out = p - middle
    distance = np.linalg.norm(out, axis=1)
    facing = out @ way / np.maximum(distance, 1e-9)
    near = np.argsort(-facing)[:12]
    return middle + way * float(np.percentile(distance[near], 75)) * (1 - sink), way


def _mesh(group: Group) -> Mesh:
    return Mesh(np.array(group.positions, float), np.array(group.indices).reshape(-1, 3),
                np.array(group.normals, float), np.array(group.uvs, float))


def _darken_base(meshes: list[Mesh], height: float) -> None:
    for m in meshes:
        t = np.clip(m.positions[:, 1] / height / BASE_REACH, 0, 1)
        m.shade = BASE_SHADE + (1 - BASE_SHADE) * t * t * (3 - 2 * t)


def _lit(m: Mesh, shade: float = 1.0) -> Mesh:
    """A mesh that keeps its own shade, so the occlusion bake leaves it be (fruit standing proud of a crown)."""
    m.shade = np.full(len(m.positions), shade)
    return m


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
    wood, leaves = _mesh(surfaces.bark), _mesh(surfaces.leaves)
    # Scale to height and stand on the ground (Surfaces.scale_to and rest_on_ground).
    top = max(wood.positions[:, 1].max(), leaves.positions[:, 1].max())
    factor = height / top
    for m in (wood, leaves):
        m.positions = m.positions * factor
    low = min(wood.positions[:, 1].min(), 0.0)
    for m in (wood, leaves):
        m.positions[:, 1] -= low
    _darken_base([wood, leaves], height)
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
            part.add(material, _lit(mesh.transformed(np.eye(3), spot)))
    return part


def at(part: Part, x: float, z: float, name: str) -> Part:
    part.offset = (x, 0.0, z)
    part.name = name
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
    plant, stem = _mesh(model.surfaces.leaves), _mesh(model.surfaces.bark)
    _darken_base([plant, stem], height)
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
        part.add(BANANA, _lit(fingers.transformed(np.eye(3), hang)))
        part.add(TIMBER, _lit(stalk.transformed(np.eye(3), hang), 0.8))
        part.add(BANANA_BUD, _lit(bud.transformed(np.eye(3), hang)))
    return part


def banana() -> list[Part]:
    return [
        at(banana_plant(4401, 0.26), -0.08, -0.06, "plant_a"),
        at(banana_plant(4402, 0.24), 0.09, -0.07, "plant_b"),
        at(banana_plant(4403, 0.21), -0.03, 0.09, "plant_c"),
    ]


# --- spices ------------------------------------------------------------------------------------------------------

def chili_bush(seed: int, height: float, pods: int) -> Part:
    model = _shrub(height=height, palettes=(CHILI_GREEN,), seed_base=seed, masses=(3, 4))(0)
    crown = _mesh(model.surfaces.leaves).transformed(np.diag([1.1, 1.0, 1.1]))
    _darken_base([crown], height)
    # Pods hang from the crown's sides, half out of the foliage.
    rng = np.random.default_rng(seed)
    red, orange, caps = [], [], []
    for k in range(pods):
        on_top = k % 2 == 1
        heading = k * GOLDEN_ANGLE + rng.uniform(-0.3, 0.3)
        p, n = crown_point(crown, heading, rng.uniform(0.6, 0.9) if on_top else rng.uniform(0.1, 0.45))
        pod, cap = chili(height * rng.uniform(0.62, 0.72))
        spin = rng.uniform(0, math.tau)
        if on_top:
            # Draped over the crown, its tip pointing out and down the slope, so the bush shows pods from above too.
            # The pod runs along -Y, so way points back at its stalk.
            a = heading + rng.uniform(-0.6, 0.6)
            way = (-math.cos(a), rng.uniform(0.25, 0.45), -math.sin(a))
            lift = height * 0.1
        else:
            way = (rng.normal() * 0.15 - 0.3 * n[0], 1, rng.normal() * 0.15 - 0.3 * n[2])
            lift = height * 0.12
        for mesh, kept in ((pod, red if k % 3 else orange), (cap, caps)):
            kept.append(_lit(orient(mesh, way, spin).transformed(np.eye(3), p + n * lift)))
    return (Part(f"bush_{seed}", (0, 0, 0)).add(foliage("ChiliCrown", tuple(CHILI_GREEN)), crown).add(CHILI, merge(red))
            .add(CHILI_ORANGE, merge(orange)).add(CHILI_CAP, merge(caps)))


def spices() -> list[Part]:
    return [
        at(chili_bush(4501, 0.16, 11), -0.1, -0.07, "bush_a"),
        at(chili_bush(4502, 0.14, 10), 0.11, -0.08, "bush_b"),
        at(chili_bush(4503, 0.13, 9), -0.08, 0.11, "bush_c"),
        at(chili_bush(4504, 0.12, 8), 0.11, 0.1, "bush_d"),
    ]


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
        stems.append(_mesh(g))
    count = int(rng.integers(5, 8))
    centres, radii = [], []
    for k in range(count):
        a, d = rng.uniform(0, math.tau), (0.0 if k == 0 else rng.uniform(0.35, 0.8)) * height
        centres.append((math.cos(a) * d, height * rng.uniform(0.45, 0.7), math.sin(a) * d * 0.8))
        radii.append(height * (0.5 if k == 0 else rng.uniform(0.3, 0.42)))
    group = Group()
    broadleaf_puffs(group, np.array(centres), np.array(radii), seed, squash=0.6)
    # Spread sideways, so the vine sprawls instead of standing as a round bush.
    leaves = _mesh(group).transformed(np.diag([1.45, 1.0, 1.3]))
    _darken_base([leaves] + stems, height)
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
            .add(GRAPE, _lit(merge(hung))))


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
