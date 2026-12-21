"""What the plant builders share: painted foliage, shading toward the foot, and finding a crown's surface to set fruit on.

Plants come from the scatter trees' generator (tools/art/trees), whose geometry arrives as a Group; mesh_of turns it into
this package's Mesh."""
from __future__ import annotations

import math
from functools import cache

import numpy as np

from trees import textures as tree_textures
from trees.mesh import Group, broadleaf_puffs

from .geometry import Mesh
from .writer import Material, Part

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


def mesh_of(group: Group) -> Mesh:
    return Mesh(np.array(group.positions, float), np.array(group.indices).reshape(-1, 3),
                np.array(group.normals, float), np.array(group.uvs, float))


def darken_base(meshes: list[Mesh], height: float) -> None:
    for m in meshes:
        t = np.clip(m.positions[:, 1] / height / BASE_REACH, 0, 1)
        m.shade = BASE_SHADE + (1 - BASE_SHADE) * t * t * (3 - 2 * t)


def lit(m: Mesh, shade: float = 1.0) -> Mesh:
    """A mesh that keeps its own shade, so the occlusion bake leaves it be (fruit standing proud of a crown)."""
    m.shade = np.full(len(m.positions), shade)
    return m


def at(part: Part, x: float, z: float, name: str) -> Part:
    part.offset = (x, 0.0, z)
    part.name = name
    return part


def bush(seed: int, height: float, width: float, tiers: int) -> Mesh:
    """A bush of painted leaf clusters, height tall and about width across: one mass, or several stacked and
    narrowing upward."""
    rng = np.random.default_rng(seed)
    group = Group()
    for k in range(tiers):
        t = k / max(tiers - 1, 1)
        r = 1.0 - 0.42 * t if tiers > 1 else 1.0
        rise = 0.62 * k
        centres = [(0.0, rise, 0.0)] + [(math.cos(a) * 0.5 * r, rise - 0.1, math.sin(a) * 0.5 * r)
                                           for a in rng.uniform(0, math.tau) + np.arange(3) * math.tau / 3]
        broadleaf_puffs(group, np.array(centres), np.array([r] + [r * 0.7] * 3), seed + k, squash=0.75)
    crown = mesh_of(group)
    p = crown.positions
    p[:, 1] -= p[:, 1].min()
    p[:, 1] *= height / p[:, 1].max()
    p[:, [0, 2]] *= width / 2 / np.percentile(np.hypot(p[:, 0], p[:, 2]), 96)
    darken_base([crown], height)
    return crown
