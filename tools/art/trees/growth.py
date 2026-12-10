"""Tree skeletons: recursive branch growth, ported from ez-tree (https://github.com/dgreenheck/ez-tree).

ez-tree is Copyright (c) 2024 Daniel Greenheck and is released under the MIT License:

    Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
    documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
    rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to
    permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright
    notice and this permission notice shall be included in all copies or substantial portions of the Software.
    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.

The port keeps ez-tree's model: a trunk (level 0) grows in sections, each bent by random "gnarliness", a twist and a
growth force toward (or away from) a direction; children sprout along their parent at stratified heights and angles;
the last level carries leaves. A deciduous branch also continues from its own tip as the next level, and an evergreen's
children shorten toward the top, which gives a conifer its cone. Orientations are rotation matrices (columns are the
branch's local x, up and z) rather than three.js Euler angles, so the code is plain numpy; a seed still always grows the
same tree. The skeleton is free of geometry: tools/art/trees/mesh.py turns it into bark tubes and, from where its
leaves grow, the foliage: toon crowns, cone tiers or frond cards.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

DECIDUOUS, EVERGREEN = "deciduous", "evergreen"


class Rng:
    """ez-tree's multiply-with-carry generator, so a seed is stable across platforms and Python versions."""

    def __init__(self, seed: int):
        self.w = (123456789 + seed) & 0xFFFFFFFF
        self.z = (987654321 - seed) & 0xFFFFFFFF

    def random(self, high: float = 1.0, low: float = 0.0) -> float:
        self.z = (36969 * (self.z & 65535) + (self.z >> 16)) & 0xFFFFFFFF
        self.w = (18000 * (self.w & 65535) + (self.w >> 16)) & 0xFFFFFFFF
        value = (((self.z << 16) + (self.w & 65535)) & 0xFFFFFFFF) / 4294967296
        return (high - low) * value + low

    def shuffled(self, count: int) -> list[int]:
        order = list(range(count))
        for i in range(count - 1, 0, -1):
            j = int(self.random() * (i + 1))
            order[i], order[j] = order[j], order[i]
        return order


def rotation(axis, angle: float) -> np.ndarray:
    """The rotation matrix of angle radians about a unit axis."""
    x, y, z = axis
    c, s, t = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
                     [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
                     [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])


X_AXIS, Y_AXIS, Z_AXIS = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])


@dataclass
class Level:
    """One branch level's shape. angle (degrees from the parent), start (share of the parent's length below the first
    child) and children (how many the parent of this level grows) do not apply to the trunk."""
    length: float
    radius: float
    sections: int = 6
    segments: int = 5
    taper: float = 0.7
    gnarliness: float = 0.1
    twist: float = 0.0
    angle: float = 60.0
    start: float = 0.3
    children: int = 0


@dataclass
class Leaves:
    """Leaves on the last level: count per branch from start along it, tipped angle degrees off the branch. With
    relative, size is a share of the length of the branch a card grows on, so a conifer's spray spans its branch; an
    evergreen then also gets a leader, one card standing up from its trunk's top. Otherwise size is in shape units."""
    count: int = 6
    start: float = 0.2
    angle: float = 30.0
    size: float = 3.0
    size_variance: float = 0.3
    relative: bool = False


@dataclass
class Shape:
    """A whole tree's growth parameters, in ez-tree's units (a trunk some tens long); the mesh is scaled afterwards.
    levels[0] is the trunk; children of levels[k] are counted by levels[k + 1].children. force pulls sections toward
    force_direction (negative pushes away), more strongly on thin branches."""
    kind: str
    levels: list[Level]
    leaves: Leaves | None = None
    force_direction: tuple[float, float, float] = (0.0, 1.0, 0.0)
    force: float = 0.0


@dataclass
class Section:
    origin: np.ndarray
    frame: np.ndarray
    radius: float


@dataclass
class Branch:
    level: int
    sections: list[Section]
    segments: int


@dataclass
class Leaf:
    origin: np.ndarray
    frame: np.ndarray
    size: float
    level: int


@dataclass
class Skeleton:
    branches: list[Branch] = field(default_factory=list)
    leaves: list[Leaf] = field(default_factory=list)


@dataclass
class _Bud:
    origin: np.ndarray
    frame: np.ndarray
    length: float
    radius: float
    level: int
    sections: int
    segments: int


def grow(shape: Shape, seed: int) -> Skeleton:
    """Grow the skeleton of shape from seed, breadth first as ez-tree does."""
    rng = Rng(seed)
    skeleton = Skeleton()
    trunk = shape.levels[0]
    queue = deque([_Bud(np.zeros(3), np.eye(3), trunk.length, trunk.radius, 0, trunk.sections, trunk.segments)])
    while queue:
        _grow_branch(shape, rng, skeleton, queue, queue.popleft())
    return skeleton


def _grow_branch(shape: Shape, rng: Rng, skeleton: Skeleton, queue: deque, bud: _Bud):
    last = len(shape.levels) - 1
    spec = shape.levels[bud.level]
    origin, frame = bud.origin.copy(), bud.frame.copy()
    step = bud.length / bud.sections
    target = np.array(shape.force_direction, dtype=float)
    target /= np.linalg.norm(target)
    sections = []
    for i in range(bud.sections + 1):
        radius = bud.radius
        if i == bud.sections and bud.level == last:
            radius = 0.001
        elif shape.kind == DECIDUOUS:
            radius *= 1 - spec.taper * (i / bud.sections)
        else:
            # An evergreen has no terminal branch, so each branch tapers to a point.
            radius *= 1 - i / bud.sections
        radius = max(radius, 0.001)
        sections.append(Section(origin.copy(), frame.copy(), radius))
        origin = origin + frame[:, 1] * step
        # Thin branches wander more than thick ones.
        gnarl = max(1.0, 1.0 / math.sqrt(radius)) * spec.gnarliness
        frame = frame @ rotation(X_AXIS, rng.random(gnarl, -gnarl)) @ rotation(Z_AXIS, rng.random(gnarl, -gnarl))
        if spec.twist:
            frame = frame @ rotation(Y_AXIS, spec.twist)
        up = frame[:, 1]
        axis = np.cross(up, target)
        sin_full = float(np.linalg.norm(axis))
        if sin_full > 1e-6 and shape.force:
            full = math.atan2(sin_full, float(up @ target))
            turn = max(-full, min(full, shape.force / radius))
            frame = rotation(axis / sin_full, turn) @ frame
    skeleton.branches.append(Branch(bud.level, sections, bud.segments))

    if shape.kind == EVERGREEN and bud.level == 0 and shape.leaves and shape.leaves.relative and last > 0:
        # The leader: the spray that tops the cone, as long as the branches just below the top.
        top = sections[max(0, len(sections) - 3)]
        reach = shape.levels[1].length * (1 - (len(sections) - 3) / (len(sections) - 1))
        _record_leaf(shape, rng, skeleton, top.origin, np.eye(3), 0, max(reach, 0.12 * bud.length) * 1.6)

    if shape.kind == DECIDUOUS:
        tip = sections[-1]
        if bud.level < last:
            following = shape.levels[bud.level + 1]
            queue.append(_Bud(tip.origin, tip.frame, following.length, tip.radius, bud.level + 1, bud.sections,
                              bud.segments))
        elif shape.leaves:
            _record_leaf(shape, rng, skeleton, tip.origin, tip.frame, bud.level)

    if bud.level == last:
        if shape.leaves:
            _grow_leaves(shape, rng, skeleton, sections, bud.level, bud.length)
    else:
        _grow_children(shape, rng, queue, sections, bud.level + 1)


def _along(sections: list[Section], at: float):
    """The interpolated origin, frame and radius at share at of a branch's length."""
    index = min(int(at * (len(sections) - 1)), len(sections) - 1)
    a = sections[index]
    b = sections[min(index + 1, len(sections) - 1)]
    alpha = at * (len(sections) - 1) - index
    origin = a.origin * (1 - alpha) + b.origin * alpha
    frame = a.frame if alpha < 0.5 else b.frame
    return origin, frame, a.radius * (1 - alpha) + b.radius * alpha


def _grow_children(shape: Shape, rng: Rng, queue: deque, sections: list[Section], level: int):
    spec = shape.levels[level]
    count = spec.children
    if count <= 0:
        return
    offset = rng.random()
    height_step = (1.0 - spec.start) / count
    slots = rng.shuffled(count)
    for i in range(count):
        at = spec.start + (i + rng.random()) * height_step
        origin, frame, radius = _along(sections, at)
        # Height and angle slots are permuted independently, so an evergreen's long low branches don't spiral one way.
        radial = math.tau * (offset + (slots[i] + rng.random(0.5, -0.5)) / count)
        child = frame @ rotation(Y_AXIS, radial) @ rotation(X_AXIS, math.radians(spec.angle))
        length = spec.length * (1.0 - at if shape.kind == EVERGREEN else 1.0)
        queue.append(_Bud(origin, child, length, spec.radius * radius, level, spec.sections, spec.segments))


def _grow_leaves(shape: Shape, rng: Rng, skeleton: Skeleton, sections: list[Section], level: int, length: float):
    leaves = shape.leaves
    scale = length if leaves.relative else 1.0
    offset = rng.random()
    height_step = (1.0 - leaves.start) / leaves.count
    slots = rng.shuffled(leaves.count)
    for i in range(leaves.count):
        at = leaves.start + (i + rng.random()) * height_step
        origin, frame, _ = _along(sections, at)
        radial = math.tau * (offset + (slots[i] + rng.random(0.5, -0.5)) / leaves.count)
        _record_leaf(shape, rng, skeleton, origin,
                     frame @ rotation(Y_AXIS, radial) @ rotation(X_AXIS, math.radians(leaves.angle)), level,
                     scale * (1 - 0.5 * at) if leaves.relative else 1.0)


def _record_leaf(shape: Shape, rng: Rng, skeleton: Skeleton, origin, frame, level: int, scale: float = 1.0):
    leaves = shape.leaves
    size = scale * leaves.size * (1 + rng.random(leaves.size_variance, -leaves.size_variance))
    skeleton.leaves.append(Leaf(origin.copy(), frame.copy(), size, level))
