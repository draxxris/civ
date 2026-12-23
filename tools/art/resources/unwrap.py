"""A square texture page for a rounded mesh: its triangles are gathered into charts that each face roughly one way, every
chart is laid flat along that way, and the charts are packed on the page with a gap between. Baking into the page starts
from texels(): the mesh point under each texel, a little past a chart's edge too, so what is painted there runs on over the
seam."""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import numpy as np

from .geometry import Mesh

# How far a triangle may turn from its chart's facing (cosines, of its smoothed normal and of its flat one), and how much
# distance counts beside facing when a triangle chooses its chart.
SMOOTH_FACING, FLAT_FACING, NEARNESS = 0.35, 0.12, 0.6
# How many charts a mesh is first divided into.
CHARTS = 60
# Packing works on cells this many texels across, with one empty cell round every chart.
CELL = 4
# How many texels past its edge a chart is painted.
SPILL = 1.8


@dataclass
class Texels:
    """Every painted texel of a page: its row and column, and where on the mesh it lies: the triangle and the share of each of
    its corners (a little under 0 past a chart's edge)."""
    page: int
    rows: np.ndarray
    columns: np.ndarray
    triangles: np.ndarray
    shares: np.ndarray

    def of(self, mesh: Mesh, values: np.ndarray) -> np.ndarray:
        """Values given at the mesh's vertices, at the texels."""
        return np.einsum("ij,ijk->ik", self.shares, values[mesh.triangles[self.triangles]])

    def image(self, values: np.ndarray) -> np.ndarray:
        """The page (page x page x 3) with the texels' values, and in every gap the soft mean of what is painted round it, so a
        distant view, which blends neighbouring texels, takes nothing foreign from a gap."""
        page = np.zeros((self.page, self.page, values.shape[1]))
        known = np.zeros((self.page, self.page))
        page[self.rows, self.columns] = values
        known[self.rows, self.columns] = 1
        return _fill(page, known)


def _fill(page: np.ndarray, known: np.ndarray) -> np.ndarray:
    if len(page) == 1 or known.min() > 0:
        return page
    n = len(page) // 2
    weight = known.reshape(n, 2, n, 2).sum((1, 3))
    total = (page * known[..., None]).reshape(n, 2, n, 2, -1).sum((1, 3))
    small = _fill(total / np.maximum(weight, 1e-9)[..., None], np.minimum(weight, 1))
    return np.where(known[..., None] > 0, page, np.repeat(np.repeat(small, 2, 0), 2, 1))


def unwrap(mesh: Mesh, page: int, density: np.ndarray | None = None, chart_of: np.ndarray | None = None) -> Mesh:
    """The mesh with texture coordinates on a page of its own, its vertices split between charts, and tangents along the page's
    rows. It must have normals. density, per vertex, is how many times finer than the rest a place is to be drawn; a chart
    takes the mean over it. chart_of, per triangle, is the chart it is on (charts), found here when not given."""
    if chart_of is None:
        chart_of = charts(mesh)
    count = chart_of.max() + 1
    p, t = mesh.positions, mesh.triangles
    flats, axes, scales = [], [], []
    for k in range(count):
        mine = t[chart_of == k]
        right, up = _lay(mesh, mine)
        flats.append(np.stack([p @ right, -(p @ up)], 1)[mine])
        axes.append(right)
        scales.append(1.0 if density is None else float(density[mine].mean()))
    flats = [f * s for f, s in zip(flats, scales)]
    flats = [f - f.min(axis=(0, 1)) for f in flats]
    area = sum(np.abs(_twice(f)).sum() / 2 for f in flats)
    scale = math.sqrt(0.86 / area) * page
    while (places := _pack([f * scale for f in flats], page)) is None:
        scale *= 0.97
    corners, owners = t.reshape(-1), np.repeat(chart_of, 3)
    pixels = np.empty((len(t), 3, 2))
    for k in range(count):
        pixels[chart_of == k] = flats[k] * scale + places[k]
    # One vertex for each pair of a point and a chart.
    keys = corners.astype(np.int64) * count + owners
    _, first, triangles = np.unique(keys, return_index=True, return_inverse=True)
    source, chart = corners[first], owners[first]
    normals = mesh.normals[source]
    tangents = np.array(axes)[chart]
    tangents = tangents - normals * np.einsum("ij,ij->i", tangents, normals)[:, None]
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True)
    return Mesh(p[source], triangles.reshape(-1, 3), normals, pixels.reshape(-1, 2)[first] / page,
                None if mesh.shade is None else mesh.shade[source], tangents)


def texels(mesh: Mesh, page: int) -> Texels:
    """The texels the mesh's triangles cover on its page, and those just past the charts' edges."""
    corners = mesh.uvs[mesh.triangles] * page - 0.5
    away = np.full((page, page), SPILL)
    owner = np.full((page, page), -1)
    shares = np.zeros((page, page, 3))
    for k, c in enumerate(corners):
        found = _under(c, page, SPILL)
        if found is None:
            continue
        window, share, out = found
        better = out < away[window]
        away[window][better] = out[better]
        owner[window][better] = k
        shares[window][better] = share[better]
    rows, columns = np.nonzero(owner >= 0)
    # A texel beside a sliver is held near it, for the sliver's own slope means nothing.
    shares = np.clip(shares, -0.5, 1.5)
    shares /= np.where(owner >= 0, shares.sum(axis=2), 1)[..., None]
    return Texels(page, rows, columns, owner[rows, columns], shares[rows, columns])


def _under(c: np.ndarray, page: int, spill: float):
    """The window of the page round a triangle (corners as x, y in texels), each texel's shares of its corners and how far
    outside the triangle it lies (0 inside)."""
    low = np.maximum(np.floor(c.min(axis=0) - spill), 0).astype(int)
    high = np.minimum(np.ceil(c.max(axis=0) + spill), page - 1).astype(int)
    twice = _twice(c[None])[0]
    if (high < low).any() or abs(twice) < 1e-9:
        return None
    y, x = np.mgrid[low[1]:high[1] + 1, low[0]:high[0] + 1]
    share, out = np.empty((*x.shape, 3)), np.zeros(x.shape)
    for k in range(3):
        a, b = c[(k + 1) % 3], c[(k + 2) % 3]
        edge = b - a
        cross = ((x - a[0]) * edge[1] - (y - a[1]) * edge[0])
        share[..., k] = -cross / twice
        out = np.maximum(out, cross * np.sign(twice) / max(np.hypot(*edge), 1e-9))
    return (slice(low[1], high[1] + 1), slice(low[0], high[0] + 1)), share, out


def _twice(c: np.ndarray) -> np.ndarray:
    """Twice the signed area of triangles with corners in the plane."""
    a, b = c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]
    return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]


def _lay(mesh: Mesh, triangles: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The page's right and up for a chart, in the mesh's space: square on its mean facing, turned so it fits the smallest
    upright box, no wider than tall."""
    facing = _facing(mesh, triangles).sum(axis=0)
    facing /= np.linalg.norm(facing)
    a = np.cross(np.eye(3)[np.argmin(np.abs(facing))], facing)
    a /= np.linalg.norm(a)
    b = np.cross(facing, a)
    p = mesh.positions[np.unique(triangles)]
    best = None
    for angle in np.radians(np.arange(0, 180, 6)):
        right, up = a * math.cos(angle) + b * math.sin(angle), b * math.cos(angle) - a * math.sin(angle)
        wide, tall = np.ptp(p @ right), np.ptp(p @ up)
        if wide <= tall and (best is None or wide * tall < best[0]):
            best = (wide * tall, right, up)
    return best[1], best[2]


def _facing(mesh: Mesh, triangles: np.ndarray) -> np.ndarray:
    """Each triangle's smoothed facing, as long as its area."""
    a, b, c = (mesh.positions[triangles[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    n = mesh.normals[triangles].sum(axis=1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12) * area[:, None]


def charts(mesh: Mesh, first: int = CHARTS) -> np.ndarray:
    """The chart of every triangle, from about first of them: patches grown side by side from seeds, each triangle going
    to the one it faces along with most and lies nearest to."""
    t = mesh.triangles
    heavy = _facing(mesh, t)
    area = np.linalg.norm(heavy, axis=1)
    smooth = heavy / np.maximum(area, 1e-12)[:, None]
    a, b, c = (mesh.positions[t[:, k]] for k in range(3))
    flat = np.cross(b - a, c - a)
    flat /= np.maximum(np.linalg.norm(flat, axis=1), 1e-12)[:, None]
    middle = (a + b + c) / 3
    reach = np.linalg.norm(np.ptp(mesh.positions, axis=0)) / 4
    _, point = np.unique(np.round(mesh.positions, 6), axis=0, return_inverse=True)
    edges: dict[tuple[int, int], list[int]] = {}
    for k, f in enumerate(point.reshape(-1)[t].tolist()):
        for i in range(3):
            edges.setdefault(tuple(sorted((f[i], f[(i + 1) % 3]))), []).append(k)
    beside: list[list[int]] = [[] for _ in t]
    for some in edges.values():
        for k in some:
            beside[k] += [other for other in some if other != k]

    def cost(k, facing, centre):
        return (1 - smooth[k] @ facing) + NEARNESS * np.linalg.norm(middle[k] - centre, axis=-1) / reach

    def grow(seeds):
        facings, centres = smooth[seeds], middle[seeds]
        for _ in range(8):
            prices = np.stack([cost(np.arange(len(t)), f, m) for f, m in zip(facings, centres)], 1).tolist()
            owner = [-1] * len(t)
            heap = [(0.0, k, chart) for chart, k in enumerate(seeds)]
            while heap:
                _, k, chart = heapq.heappop(heap)
                if owner[k] >= 0:
                    continue
                owner[k] = chart
                for other in beside[k]:
                    if owner[other] < 0:
                        heapq.heappush(heap, (prices[other][chart], other, chart))
            # A piece that stands apart from the rest is not reached, and goes to the charts it suits best.
            owner = np.array([o if o >= 0 else int(np.argmin(prices[k])) for k, o in enumerate(owner)])
            sums = np.stack([np.bincount(owner, heavy[:, i], len(seeds)) for i in range(3)], 1)
            facings = sums / np.maximum(np.linalg.norm(sums, axis=1, keepdims=True), 1e-12)
            weight = np.maximum(np.bincount(owner, area, len(seeds)), 1e-12)
            centres = np.stack([np.bincount(owner, middle[:, i] * area, len(seeds)) for i in range(3)], 1) / weight[:, None]
            for chart in range(len(seeds)):
                mine = np.flatnonzero(owner == chart)
                if len(mine):
                    seeds[chart] = int(mine[cost(mine, facings[chart], centres[chart]).argmin()])
        return owner, facings

    def misfits(owner, facings):
        turned = np.minimum(np.einsum("ij,ij->i", smooth, facings[owner]) - SMOOTH_FACING, np.einsum("ij,ij->i", flat, facings[owner]) - FLAT_FACING) < 0
        for chart in range(len(facings)):
            mine = np.flatnonzero((owner == chart) & ~turned)
            if len(mine):
                turned[mine[_overlapping(mesh, t[mine])]] = True
        return np.flatnonzero(turned)

    seeds = [int(np.argmax(area))]
    apart = np.full(len(t), np.inf)
    for _ in range(first - 1):
        apart = np.minimum(apart, cost(np.arange(len(t)), smooth[seeds[-1]], middle[seeds[-1]]))
        seeds.append(int(apart.argmax()))
    owner, facings = grow(seeds)
    # The few triangles that fit their chart badly, in a fold or on a thin edge, get small ones of their own.
    count = len(seeds)
    left = set(misfits(owner, facings).tolist())
    while left:
        start = min(left)
        patch, wave = [], [start]
        left.discard(start)
        while wave:
            k = wave.pop()
            patch.append(k)
            near = [o for o in beside[k] if o in left and smooth[o] @ smooth[start] > 0.75 and flat[o] @ smooth[start] > 0.3]
            left.difference_update(near)
            wave += near
        owner[patch] = count
        count += 1
    return np.unique(owner, return_inverse=True)[1]


def _overlapping(mesh: Mesh, triangles: np.ndarray) -> list[int]:
    """The triangles that would lie over earlier ones when their chart is laid flat."""
    right, up = _lay(mesh, triangles)
    flat = np.stack([mesh.positions @ right, -(mesh.positions @ up)], 1)[triangles]
    flat -= flat.min(axis=(0, 1))
    size = 256
    flat *= (size - 1) / max(flat.max(), 1e-9)
    taken, found = np.zeros((size, size), bool), []
    for k, c in enumerate(flat):
        under = _under(c, size, 0.0)
        if under is None:
            continue
        window, share, _ = under
        inside = share.min(axis=-1) > 0.02
        # A texel or two at a crowded edge does no harm.
        if (inside & taken[window]).sum() > 2:
            found.append(k)
        else:
            taken[window] |= inside
    return found


def _pack(flats: list[np.ndarray], page: int) -> list[np.ndarray] | None:
    """Where each chart (its triangles' corners in texels, from 0) goes on the page, or None if they do not all fit: the largest
    first, each as near the page's corner as its outline lets it, in the hollows between the others too."""
    size = page // CELL
    taken = np.zeros((size, size))
    places: list[np.ndarray | None] = [None] * len(flats)
    for k in sorted(range(len(flats)), key=lambda k: -np.prod(flats[k].max(axis=(0, 1)))):
        shape = np.ceil(flats[k].max(axis=(0, 1)) / CELL).astype(int)[::-1] + 3
        if (shape > size).any():
            return None
        mask = np.zeros((size, size))
        # One cell in from the corner; the spill round every triangle is the empty rim.
        for c in flats[k] / CELL + 1:
            window, _, out = _under(c - 0.5, size, 1.2) or (None, None, None)
            if window is not None:
                mask[window][out <= 1.2] = 1
        clash = np.fft.irfft2(np.fft.rfft2(taken) * np.conj(np.fft.rfft2(mask)), (size, size))
        clash = clash[:size - shape[0] + 1, :size - shape[1] + 1] < 0.5
        if not clash.any():
            return None
        y, x = np.nonzero(clash)
        best = np.lexsort((x, y, np.maximum(y + shape[0], x + shape[1])))[0]
        taken += np.roll(mask, (y[best], x[best]), (0, 1))
        places[k] = np.array((x[best] + 1, y[best] + 1), float) * CELL
    return places
