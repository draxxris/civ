"""Ambient occlusion baked into vertex shade: rays from each vertex over its hemisphere, against every triangle of the
model and the ground plane (y = 0, where the renderer seats each part's origin), within a reach of the model's scale.
The shade multiplies the material's colour, so creases between rocks, the foot of a crystal and the ground side of a
boulder darken as they do under the sky."""
from __future__ import annotations

import numpy as np

from .geometry import Mesh


def _directions(count: int, seed: int) -> np.ndarray:
    """Cosine-weighted unit directions about +Z (rotated per vertex)."""
    rng = np.random.default_rng(seed)
    u, v = rng.random(count), rng.random(count)
    r, a = np.sqrt(u), np.tau * v if hasattr(np, "tau") else 2 * np.pi * v
    return np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - u)], axis=1)


def _frames(normals: np.ndarray):
    helper = np.where(np.abs(normals[:, 1:2]) < 0.9, np.array([[0, 1.0, 0]]), np.array([[1.0, 0, 0]]))
    t = np.cross(helper, normals)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    b = np.cross(normals, t)
    return t, b


def bake(meshes: list[tuple[Mesh, np.ndarray]], reach: float, rays: int = 24, strength: float = 0.85,
         ground: bool = True, seed: int = 7) -> None:
    """Set the shade of each mesh without one from occlusion. meshes are (mesh, offset of its part in the model); all
    of them occlude each other. strength is how dark a fully enclosed vertex gets."""
    tris = []
    for mesh, offset in meshes:
        p = mesh.positions + offset
        tris.append(p[mesh.triangles])
    tri = np.concatenate(tris).astype(np.float64)
    lo_t, hi_t = tri.min(axis=1), tri.max(axis=1)
    directions = _directions(rays, seed)
    for mesh, offset in meshes:
        if mesh.shade is not None:
            continue
        p = mesh.positions + offset
        n = mesh.normals
        origin = p + n * reach * 0.02
        t, b = _frames(n)
        hit = np.zeros(len(p))
        # Vertices in spatial batches (sorted along the longest axis), each tested only against the triangles within
        # reach of the batch's box.
        order = np.argsort(p[:, int(np.argmax(np.ptp(p, axis=0)))])
        for start in range(0, len(p), 128):
            idx = order[start:start + 128]
            lo, hi = origin[idx].min(axis=0) - reach, origin[idx].max(axis=0) + reach
            near = np.all((hi_t >= lo) & (lo_t <= hi), axis=1)
            if not near.any():
                if ground:
                    for d in directions:
                        ray = t[idx] * d[0] + b[idx] * d[1] + n[idx] * d[2]
                        hit[idx] += (ray[:, 1] < 0) & (origin[idx, 1] + ray[:, 1] * reach < 0)
                continue
            near_tri = tri[near]
            v0, e1, e2 = near_tri[:, 0], near_tri[:, 1] - near_tri[:, 0], near_tri[:, 2] - near_tri[:, 0]
            o = origin[idx, None, :]
            tvec = o - v0[None]
            qvec = np.cross(tvec, np.broadcast_to(e1[None], tvec.shape))
            dist_num = np.einsum("jk,ijk->ij", e2, qvec)
            for d in directions:
                ray = t[idx] * d[0] + b[idx] * d[1] + n[idx] * d[2]
                blocked = np.zeros(len(idx), bool)
                if ground:
                    blocked |= (ray[:, 1] < 0) & (origin[idx, 1] + ray[:, 1] * reach < 0)
                # Moller-Trumbore against the nearby triangles.
                r = ray[:, None, :]
                pvec = np.cross(r, e2[None])
                det = np.einsum("jk,ijk->ij", e1, pvec)
                ok = np.abs(det) > 1e-12
                inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
                u = np.einsum("ijk,ijk->ij", tvec, pvec) * inv
                v = np.einsum("ijk,ijk->ij", np.broadcast_to(r, qvec.shape), qvec) * inv
                dist = dist_num * inv
                inside = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (dist > 1e-6) & (dist < reach)
                blocked |= inside.any(axis=1)
                hit[idx] += blocked
        occlusion = hit / len(directions)
        shade = 1 - strength * occlusion
        mesh.shade = shade
