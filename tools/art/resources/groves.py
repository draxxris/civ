"""Trees whose resource is not a fruit but what the tree gives: resin, latex and the cocoons spun on it.

- incense: gnarled, wide-armed desert trees with small tufts of leaves, big drops of amber resin hung round the outside
  of them;
- rubber: stout trunks under small, high crowns, thick white latex running down the bark into a pool at the foot;
- silk: mulberry trees hung with white cocoons.
"""
from __future__ import annotations

import math
import random

import numpy as np

from trees.growth import grow
from trees.mesh import Surfaces, bark, broadleaf_puffs, clearance, crown_masses
from trees.species import _jitter

from .foliage import GOLDEN_ANGLE, at, bush, crown_point, darken_base, foliage, lit, mesh_of
from .geometry import Mesh, merge, orient, turned
from .plants import OLIVE_SHAPE, fruit_tree
from .textures import cocoon_silk
from .writer import Material, Part

INCENSE_GREEN = (0x56743A, 0x6E9048, 0x8EB05C, 0xB4CE80)
RUBBER_GREEN = (0x246030, 0x348240, 0x52A250, 0x80C46C)
MULBERRY_GREEN = [0x3C7A34, 0x549A40, 0x74B850, 0xA0D670]

RESIN = Material("Resin", colour=(0.9, 0.34, 0.015), roughness=0.12, emissive=(0.16, 0.06, 0.0))
LATEX = Material("Latex", colour=(0.95, 0.94, 0.9), roughness=0.25, emissive=(0.08, 0.08, 0.07))
COCOON = Material("Cocoon", texture=cocoon_silk(), roughness=0.8, emissive=(0.05, 0.04, 0.01))
RUBBER_BARK = Material("RubberBark", colour=(0.4, 0.24, 0.12), roughness=0.85)
INCENSE_BARK = Material("IncenseBark", colour=(0.56, 0.4, 0.25), roughness=0.9)


def _drop(r: float, long: float) -> Mesh:
    """A hanging drop, its point at the origin and its round end long below."""
    round_end = [(r * math.sin(a), -long + r * (1 - math.cos(a))) for a in np.linspace(0, math.pi * 0.55, 6)]
    y = round_end[-1][1]
    return turned([*round_end, (r * 0.62, y * 0.6), (r * 0.25, y * 0.25), (0.0, 0.0)], 12)


# --- incense ------------------------------------------------------------------------------------------------------

def incense_tree(seed: int, height: float, drops: int) -> Part:
    rng = np.random.default_rng(seed)
    skeleton = grow(_jitter(OLIVE_SHAPE, random.Random(seed), 0.12), seed)
    surfaces = Surfaces()
    bark(surfaces, skeleton, 1, flare=1.5, floor=clearance(skeleton))
    centres, radii = crown_masses(skeleton, 5, seed, spread=1.0, minimum=0.4)
    # One small tuft at each limb's end, so the limbs between them stay bare.
    starts = []
    for k, (centre, radius) in enumerate(zip(centres, radii)):
        starts.append(len(surfaces.leaves.positions))
        broadleaf_puffs(surfaces.leaves, centre[None], np.array([radius * 0.52]), seed + k, squash=0.5)
    wood, leaves = mesh_of(surfaces.bark), mesh_of(surfaces.leaves)
    factor = height / max(wood.positions[:, 1].max(), leaves.positions[:, 1].max())
    for m in (wood, leaves):
        m.positions *= factor
    # Stouter than it grew: a frankincense tree stores water in its trunk.
    wood.positions[:, [0, 2]] += wood.normals[:, [0, 2]] * height * 0.028
    darken_base([wood, leaves], height)
    # Drops hang on the outside of the tufts, dealt round them in turn, each tuft's first toward +z, the camera.
    tufts = [Mesh(p, np.zeros((0, 3), int)) for p in np.split(leaves.positions, starts[1:])]
    found = []
    for k in range(drops):
        tuft, turn = tufts[k % len(tufts)], k // len(tufts)
        spot, way = crown_point(tuft, math.pi / 2 + (turn + 0.5) * 2.2 * (-1) ** k * 0.6, 0.1, sink=-0.1)
        r = height * rng.uniform(0.085, 0.1)
        found.append(_drop(r, r * 2.5).transformed(np.eye(3), spot + np.array([0, r * 0.9, 0])))
    return (Part(f"incense_{seed}", (0, 0, 0)).add(INCENSE_BARK, wood).add(foliage("IncenseLeaves", INCENSE_GREEN), leaves)
            .add(RESIN, lit(merge(found))))


def incense() -> list[Part]:
    return [at(incense_tree(6101, 0.29, 7), -0.13, -0.09, "tree_a"), at(incense_tree(6102, 0.26, 6), 0.16, -0.08, "tree_b"),
            at(incense_tree(6103, 0.24, 6), 0.01, 0.15, "tree_c")]


# --- rubber -------------------------------------------------------------------------------------------------------

def rubber_tree(seed: int, height: float) -> Part:
    """A stout trunk, bare to two thirds of its height so the camera sees it under a small crown, with thick latex
    running down it into a pool at its foot."""
    rng = np.random.default_rng(seed)
    r = height * 0.115
    shape = [(r * 1.5, -0.02), (r * 1.2, height * 0.05), (r, height * 0.16), (r * 0.9, height * 0.5), (r * 0.6, height * 0.75),
             (0.0, height * 0.78)]
    trunk = turned(shape, 14)
    crown = bush(seed, height * 0.34, height * 0.56, 1).transformed(np.eye(3), (0, height * 0.66, 0))
    darken_base([trunk, crown], height)
    latex = []
    heights, radii = [p[1] for p in shape], [p[0] for p in shape]
    # One long run into the pool, and a shorter one either side ending in a fat drop.
    for turn, top, foot, wide in ((0.05, 0.64, 0.0, 0.3), (-0.85, 0.6, 0.36, 0.24), (0.9, 0.52, 0.2, 0.24)):
        a = math.pi / 2 + turn + rng.uniform(-0.08, 0.08)
        out = np.array([math.cos(a), 0, math.sin(a)])
        half = r * wide
        run = turned([(0.0, foot * height - half * 1.5), (half * 1.0, foot * height - half * 1.0), (half * 1.35, foot * height),
                      (half * 1.05, foot * height + half * 1.8)]
                     + [(half * (0.8 - 0.25 * t), height * (foot + (top - foot) * t)) for t in np.linspace(0.35, 1, 6)]
                     + [(0.0, height * top + half)], 10)
        # Follow the trunk's swell down the bark.
        run.positions += out * np.interp(run.positions[:, 1], heights, radii)[:, None] * 0.98
        latex.append(run)
    pool = turned([(r * 1.0, -0.01), (r * 0.95, height * 0.018), (r * 0.6, height * 0.03), (0.0, height * 0.034)], 16)
    latex.append(pool.transformed(np.diag([1.25, 1.0, 0.8]), (0, 0, r * 1.7)))
    return (Part(f"rubber_{seed}", (0, 0, 0)).add(RUBBER_BARK, trunk).add(foliage("RubberLeaves", RUBBER_GREEN), crown)
            .add(LATEX, lit(merge(latex))))


def rubber() -> list[Part]:
    return [at(rubber_tree(6201, 0.38), -0.14, -0.09, "tree_a"), at(rubber_tree(6202, 0.35), 0.13, -0.1, "tree_b"),
            at(rubber_tree(6203, 0.32), 0.0, 0.14, "tree_c")]


# --- silk ---------------------------------------------------------------------------------------------------------

def cocoon(r: float, seed: int) -> list[tuple[Material, Mesh]]:
    """A cocoon: a fat oval drawn in a little at its waist, wound in silk thread."""
    angles = np.linspace(math.pi, 0, 12)
    return [(COCOON, turned([(r * 0.8 * math.sin(a) ** 0.9 * (1 - 0.1 * math.exp(-(math.cos(a) / 0.3) ** 2)) if 0 < a < math.pi else 0.0,
                              r * 1.2 * math.cos(a)) for a in angles], 14))]


def silk() -> list[Part]:
    kwargs = dict(squash=0.7, clumps=5, lying=True)
    return [at(fruit_tree(6301, 0.3, MULBERRY_GREEN, cocoon, 0.032, 6, "Mulberry", **kwargs), -0.13, -0.09, "tree_a"),
            at(fruit_tree(6302, 0.27, MULBERRY_GREEN, cocoon, 0.031, 5, "Mulberry", **kwargs), 0.13, -0.11, "tree_b"),
            at(fruit_tree(6303, 0.25, MULBERRY_GREEN, cocoon, 0.03, 5, "Mulberry", **kwargs), -0.03, 0.14, "tree_c")]


MODELS = {
    "incense": incense,
    "rubber": rubber,
    "silk": silk,
}

# Rubber grows in forest, whose trees would hide the trunks its latex runs down.
CLEARINGS = {"rubber": 0.56}
