"""Ground plots for the resource models: an irregular oval Plot, a surface over it closed by a skirt into the ground
(a field's crop, a paddy's water, a salt crust), and shading by height for meshes the occlusion bake skips."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .geometry import Mesh, finish, merge


@dataclass(frozen=True)
class Plot:
    """An irregular oval plot half_x by half_z, its edge wobbling with seed."""
    half_x: float
    half_z: float
    seed: int
    # How deep small bites break up the outline, as a share of the plot's size: crumbled earth rather than a pond's shore.
    ragged: float = 0.0

    def edge(self, angle):
        phase = np.random.default_rng(self.seed).uniform(0, 10, 2)
        smooth = 1 + 0.12 * np.sin(3 * angle + phase[0]) + 0.07 * np.sin(5 * angle + phase[1])
        if not self.ragged:
            return smooth
        bites = np.sin(11 * angle + phase[1]) + 0.8 * np.sin(17 * angle + 2 * phase[0]) + 0.7 * np.sin(29 * angle + 3 * phase[1])
        return smooth + self.ragged * bites

    def reach(self, x, z):
        """How far out a point is: 1 on the edge, less inside."""
        x, z = np.asarray(x, float), np.asarray(z, float)
        u, v = x / self.half_x, z / self.half_z
        return np.sqrt(u * u + v * v) / self.edge(np.arctan2(v, u))

    def boundary(self, count: int = 48) -> np.ndarray:
        a = np.linspace(0, math.tau, count, endpoint=False)
        e = self.edge(a)
        return np.stack([np.cos(a) * self.half_x * e, np.sin(a) * self.half_z * e], 1)


def surface(plot: Plot, height, tile: float, step: float = 0.008, skirt: float = 0.04, keep=None) -> Mesh:
    """A surface over the plot at height(x, z) (arrays in, heights out), closed by a skirt down into the ground on
    every boundary edge so no gap shows on a slope. Texture coordinates are planar, tile world units a repeat. keep(x,
    z), when given, says which points of the plot the surface covers (a pan's pools)."""
    span_x, span_z = plot.half_x * 1.2, plot.half_z * 1.2
    nx, nz = int(2 * span_x / step) + 1, int(2 * span_z / step) + 1
    gx, gz = np.meshgrid(np.linspace(-span_x, span_x, nx), np.linspace(-span_z, span_z, nz))
    # Points a step past the edge are pulled in onto it, so the outline is the plot's curve, not the grid's staircase.
    reach = plot.reach(gx, gz)
    inside = reach <= 0.98 + 1.5 * step / min(plot.half_x, plot.half_z)
    pull = np.minimum(1.0, 0.98 / np.maximum(reach, 1e-9))
    gx, gz = gx * pull, gz * pull
    if keep is not None:
        inside &= keep(gx, gz)
    top = height(gx, gz)
    index = -np.ones(gx.shape, int)
    index[inside] = np.arange(inside.sum())
    positions = np.stack([gx[inside], top[inside], gz[inside]], 1)
    triangles = []
    for i in range(nz - 1):
        for j in range(nx - 1):
            a, b, c, d = index[i, j], index[i, j + 1], index[i + 1, j + 1], index[i + 1, j]
            if min(a, b, c, d) >= 0:
                triangles += [(a, c, b), (a, d, c)]
    top_mesh = finish(Mesh(positions, np.array(triangles)))
    top_mesh.uvs = np.stack([positions[:, 0] / tile, positions[:, 2] / tile], 1)
    edges = {}
    for t in triangles:
        for k in range(3):
            e = (int(t[k]), int(t[(k + 1) % 3]))
            if (e[1], e[0]) in edges:
                del edges[(e[1], e[0])]
            else:
                edges[e] = True
    skirt_p, skirt_t, skirt_uv = [], [], []
    for a, b in edges:
        pa, pb = positions[a], positions[b]
        base = len(skirt_p)
        skirt_p += [pa, pb, pb * [1, 0, 1] - [0, skirt, 0], pa * [1, 0, 1] - [0, skirt, 0]]
        u0, u1 = (pa[0] + pa[2]) / tile, (pb[0] + pb[2]) / tile
        skirt_uv += [(u0, pa[1] / tile), (u1, pb[1] / tile), (u1, 0.5), (u0, 0.5)]
        skirt_t += [(base, base + 2, base + 1), (base, base + 3, base + 2)]
    side = finish(Mesh(np.array(skirt_p, float), np.array(skirt_t)))
    side.uvs = np.array(skirt_uv, float)
    return merge([top_mesh, side])


def by_height(mesh: Mesh, low: float, high: float, dark: float) -> Mesh:
    """Shade a mesh from dark at height low to full at height high."""
    mesh.shade = dark + (1 - dark) * np.clip((mesh.positions[:, 1] - low) / (high - low), 0, 1)
    return mesh
