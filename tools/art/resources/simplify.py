"""Fewer triangles for a finished mesh: edges are collapsed one at a time, always the one whose loss moves the surface least
(quadric error), so flat and gently curved stretches thin out while outlines and tips stay. A collapse moves one end onto the
other, never to a new place, so the vertices left keep their own normals, texture coordinates and baked shade."""
from __future__ import annotations

import heapq

import numpy as np

from .geometry import Mesh

# How much an open edge (a leaf's rim) counts against the faces beside it, and how far a face may turn in a collapse.
RIM_WEIGHT, LEAST_FACING = 6.0, 0.3


def simplify(mesh: Mesh, target: int, weight: np.ndarray | None = None) -> Mesh:
    """The mesh with about target triangles, or as few as it can lose without folding over. weight, per vertex, is how much
    an error there counts (1 when not given), so the triangles go where it is high."""
    if len(mesh.triangles) <= target:
        return mesh
    # Vertices split along a texture seam are one point of the surface.
    _, first, point = np.unique(np.round(mesh.positions, 6), axis=0, return_index=True, return_inverse=True)
    point = point.reshape(-1)
    at = mesh.positions[first]
    worth = np.ones(len(at)) if weight is None else weight[first]
    corners = [list(t) for t in mesh.triangles]
    faces = [[int(point[v]) for v in t] for t in mesh.triangles]
    alive = [len(set(f)) == 3 for f in faces]
    around: list[set[int]] = [set() for _ in at]
    members: list[set[int]] = [set() for _ in at]
    quadric = np.zeros((len(at), 4, 4))
    edges: dict[tuple[int, int], list[int]] = {}

    def normal(f, moved=None, to=None):
        a, b, c = (at[to if v == moved else v] for v in f)
        return np.cross(b - a, c - a)

    for v, p in enumerate(point):
        members[p].add(v)
    for k, f in enumerate(faces):
        if not alive[k]:
            continue
        n = normal(f)
        size = np.linalg.norm(n)
        plane = np.append(n / size, -(n / size) @ at[f[0]]) if size > 1e-14 else np.zeros(4)
        for v in f:
            around[v].add(k)
            quadric[v] += np.outer(plane, plane) * size * worth[v]
        for i in range(3):
            edges.setdefault(tuple(sorted((f[i], f[(i + 1) % 3]))), []).append(k)
    for (a, b), beside in edges.items():
        if len(beside) == 1:
            way = at[b] - at[a]
            n = np.cross(way, normal(faces[beside[0]]))
            size = np.linalg.norm(n)
            if size > 1e-14:
                plane = np.append(n / size, -(n / size) @ at[a])
                for v in (a, b):
                    quadric[v] += np.outer(plane, plane) * (way @ way) * RIM_WEIGHT

    stamp = [0] * len(at)
    heap: list[tuple[float, int, int, int, int]] = []

    def offer(v, u):
        p = np.append(at[u], 1.0)
        # The length term breaks ties on flat ground toward even triangles.
        cost = p @ (quadric[v] + quadric[u]) @ p + 1e-7 * float(np.sum((at[v] - at[u]) ** 2))
        heapq.heappush(heap, (float(cost), v, u, stamp[v], stamp[u]))

    for a, b in edges:
        offer(a, b)
        offer(b, a)
    count = sum(alive)
    while count > target and heap:
        _, v, u, sv, su = heapq.heappop(heap)
        if stamp[v] != sv or stamp[u] != su or not around[v] or not around[u]:
            continue
        shared = around[v] & around[u]
        near_v = {w for k in around[v] for w in faces[k]} - {v, u}
        near_u = {w for k in around[u] for w in faces[k]} - {v, u}
        if not shared or len(near_v & near_u) > len(shared):
            continue
        rest = around[v] - shared
        turned = False
        for k in rest:
            before, after = normal(faces[k]), normal(faces[k], v, u)
            if before @ after <= LEAST_FACING * np.linalg.norm(before) * np.linalg.norm(after):
                turned = True
                break
        if turned:
            continue
        for k in shared:
            alive[k] = False
            for w in faces[k]:
                around[w].discard(k)
        count -= len(shared)
        choices = sorted(members[u])
        for k in rest:
            i = faces[k].index(v)
            faces[k][i] = u
            corners[k][i] = _nearest(mesh, corners[k][i], choices)
            around[u].add(k)
        around[v] = set()
        quadric[u] += quadric[v]
        stamp[u] += 1
        for w in {w for k in around[u] for w in faces[k]} - {u}:
            offer(w, u)
            offer(u, w)
    kept = np.array([c for c, live in zip(corners, alive) if live])
    used, triangles = np.unique(kept, return_inverse=True)

    def pick(values):
        return None if values is None else values[used]
    return Mesh(mesh.positions[used], triangles.reshape(-1, 3), pick(mesh.normals), pick(mesh.uvs), pick(mesh.shade))


def _nearest(mesh: Mesh, vertex: int, choices: list[int]) -> int:
    """Of the vertices at one point, the one on the same side of a seam as vertex."""
    if len(choices) == 1:
        return choices[0]

    def apart(other):
        d = np.sum((mesh.normals[other] - mesh.normals[vertex]) ** 2) if mesh.normals is not None else 0.0
        return d * 0.1 + (np.sum((mesh.uvs[other] - mesh.uvs[vertex]) ** 2) if mesh.uvs is not None else 0.0)
    return min(choices, key=apart)
