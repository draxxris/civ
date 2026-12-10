"""Solid, untextured trees from the same skeletons as the scatter trees (growth.py), for models painted by surface kind
rather than textures, such as the modern city's park trees (tools/art/city_towers.py).

A broadleaf crown becomes a handful of faceted blobs, one round each cluster of the skeleton's leaves; a conifer becomes
tiers of cones, each as wide as the branches it stands for reach. Both stand on branch tubes up to a chosen level. The
result is a list of faces (points, kind, inside): points in the game's axes (+Y up), kind "wood" or "foliage", and a
point inside the solid the face belongs to, so the caller can wind it outward (city_kit.Mesh.poly).

numpy only: Blender's Python imports this module.
"""
from __future__ import annotations

import math

import numpy as np

from .growth import Rng, Shape, Skeleton, grow
from .mesh import clusters, icosphere

Face = tuple[list[tuple[float, float, float]], str, tuple[float, float, float]]

_OCTA_POINTS = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
_OCTA_FACES = [(2, 4, 0), (2, 0, 5), (2, 5, 1), (2, 1, 4), (3, 0, 4), (3, 5, 0), (3, 1, 5), (3, 4, 1)]


def _scale(skeleton: Skeleton, height: float, reach: float) -> float:
    """The factor that brings the skeleton's top, leaves included at reach of their size, to height."""
    top = max(float(s.origin[1]) for b in skeleton.branches for s in b.sections)
    if skeleton.leaves:
        top = max(top, max(float(leaf.origin[1]) + reach * leaf.size for leaf in skeleton.leaves))
    return height / top


def _tubes(skeleton: Skeleton, levels: int, sides: int, factor: float, girth: float) -> list[Face]:
    faces = []
    for branch in skeleton.branches:
        if branch.level > levels:
            continue
        rings = []
        for s in branch.sections:
            x, z = s.frame[:, 0], s.frame[:, 2]
            r = s.radius * girth
            rings.append([tuple((s.origin + (x * math.cos(a) + z * math.sin(a)) * r) * factor)
                          for a in (math.tau * k / sides for k in range(sides))])
        for k in range(len(rings) - 1):
            inside = tuple((branch.sections[k].origin + branch.sections[k + 1].origin) / 2 * factor)
            for j in range(sides):
                faces.append(([rings[k][j], rings[k][(j + 1) % sides], rings[k + 1][(j + 1) % sides],
                               rings[k + 1][j]], "wood", inside))
    return faces


def broadleaf(shape: Shape, seed: int, height: float, *, blobs: int = 7, branch_levels: int = 1, sides: int = 5,
              far: bool = False, girth: float = 1.0) -> list[Face]:
    """A broadleaf tree: branch tubes under a crown of blobs round the clusters of its leaves. far drops the branches
    and draws each blob as an octahedron, for distant views."""
    skeleton = grow(shape, seed)
    rng = Rng(seed * 31 + 5)
    # A leaf card stands up from its origin, so a cluster's foliage is centred half a card above its leaves.
    tips = np.array([leaf.origin + leaf.frame[:, 1] * leaf.size * 0.5 for leaf in skeleton.leaves])
    size = float(np.mean([leaf.size for leaf in skeleton.leaves]))
    factor = _scale(skeleton, height, 0.9)
    faces = [] if far else _tubes(skeleton, branch_levels, sides, factor, girth)
    if far:
        trunk = [b for b in skeleton.branches if b.level == 0]
        faces += _tubes(Skeleton(trunk, []), 0, 4, factor, girth)
    points, polys = (_OCTA_POINTS, _OCTA_FACES) if far else icosphere(0)
    owner = clusters(tips, blobs, rng)
    for cluster in (tips[owner == k] for k in sorted(set(owner.tolist()))):
        centre = cluster.mean(axis=0)
        spread = np.sqrt(((cluster - centre) ** 2).sum(axis=1).mean()) if len(cluster) > 1 else 0.0
        radius = max(spread * 1.6, size * 0.85)
        # Blobs are a little flattened and turned at random, so the facets do not line up from blob to blob.
        turn = rng.random() * math.tau
        c, s = math.cos(turn), math.sin(turn)
        spin = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        corners = (points @ spin.T) * np.array([1.0, 0.8, 1.0]) * radius + centre
        inside = tuple(centre * factor)
        for face in polys:
            faces.append(([tuple(corners[i] * factor) for i in face], "foliage", inside))
    return _above_ground(faces)


def conifer(shape: Shape, seed: int, height: float, *, tiers: int = 3, sides: int = 8, far: bool = False,
            girth: float = 1.0) -> list[Face]:
    """A conifer: its trunk under tiers of cones. Each tier spans a band of the trunk's height, as wide as the branches
    springing from that band reach, and overlaps the tier above."""
    skeleton = grow(shape, seed)
    trunk = next(b for b in skeleton.branches if b.level == 0)
    factor = _scale(skeleton, height, 0.0)
    top = float(trunk.sections[-1].origin[1])
    limbs = [b for b in skeleton.branches if b.level == 1]
    foot = min(float(b.sections[0].origin[1]) for b in limbs)
    faces = _tubes(Skeleton([trunk], []), 0, 4 if far else 5, factor, girth)
    sides = 5 if far else sides
    band = (top - foot) / tiers
    for t in range(tiers):
        low, high = foot + t * band, foot + (t + 1) * band
        reach = [float(np.linalg.norm((s.origin - b.sections[0].origin)[[0, 2]]))
                 for b in limbs if low <= float(b.sections[0].origin[1]) < high for s in b.sections]
        radius = max(reach, default=band * 0.4)
        # A tier's skirt hangs a little below the lowest branch and its point rises into the next tier.
        y0, y1 = low - band * 0.25, high + band * (0.9 if t < tiers - 1 else 0.6)
        ring = [(math.cos(math.tau * k / sides) * radius, y0, math.sin(math.tau * k / sides) * radius)
                for k in range(sides)]
        apex = (0.0, y1, 0.0)
        inside = (0.0, (y0 + y1) / 2 * factor, 0.0)
        scaled = [tuple(np.array(p) * factor) for p in ring]
        for k in range(sides):
            faces.append(([scaled[k], scaled[(k + 1) % sides], tuple(np.array(apex) * factor)], "foliage", inside))
        faces.append((list(reversed(scaled)), "foliage", (0.0, y1 * factor, 0.0)))
    return _above_ground(faces)


def _above_ground(faces: list[Face]) -> list[Face]:
    """Faces with every point raised to the ground at least: a sagging blob or skirt rests on it instead."""
    return [([(x, max(y, 0.0), z) for x, y, z in points], kind, inside) for points, kind, inside in faces]
