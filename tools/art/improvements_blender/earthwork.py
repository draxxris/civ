"""Dug and heaped earth in one skin: closed rings of points, one outside the other, each at its own height, joined into a surface with a
colour and a normal map of its own. The maps are painted from the shape itself (which strip of it a texel lies on, how high it is, how much sky
it sees), so steps, edges and the shade in a pit stay sharp on a light mesh.

The part is named "contour*": it bends over the ground vertex by vertex, takes no earth patch, which would be drawn over a pit's floor,
and is drawn with improvement_baked.gdshader. Lengths are world units: x right, y up, z to the front."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from resources.noise import fbm, value3  # noqa: E402

from . import textured  # noqa: E402
from .kit_town import CARRIED  # noqa: E402

GRID, HALF = 400, 1.0  # the height map the shade is reckoned on: cells, and how far it reaches from the origin


def linear(hex_colour):
    c = np.array([((hex_colour >> s) & 255) / 255 for s in (16, 8, 0)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def stored(rgb):
    rgb = np.clip(rgb, 0, 1)
    return np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)


def ease(lo, hi, v):
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def square(count, power):
    """Points round a square of half width 1, evenly spaced along its sides, its corners rounded the more the lower power is."""
    s = (np.arange(count) + 0.5) / count * 4
    side, f = s.astype(int), (s % 1) * 2 - 1
    x = np.choose(side, (f, 1.0, -f, -1.0))
    z = np.choose(side, (1.0, -f, -1.0, f))
    return np.stack([x, z], axis=1) / ((np.abs(x) ** power + np.abs(z) ** power) ** (1 / power))[:, None]


class Rings:
    """A patch of earth: rings, innermost first, count points each as (x, y, z), closed in the middle by a floor over the points inside, or by an
    apex; page is where its middle lies on the texture and how far it reaches there (texels), and marks numbers each ring for the painter."""

    def __init__(self, rings, inside, middle, reach, spread):
        self.rings = [np.asarray(ring, float) for ring in rings]
        count = len(self.rings[0])
        out = square(count, 5)
        # Each ring lies as far out on the page as the way to it is long over the surface, so steep faces get their share.
        far = [spread]
        for a, b in zip(self.rings, self.rings[1:]):
            far.append(far[-1] + max(float(np.linalg.norm(b - a, axis=1).mean()), 1e-3))
        unit = reach / far[-1]
        inside = np.asarray(inside, float).reshape(-1, 3)
        wide = np.abs(self.rings[0][:, [0, 2]]).max(axis=0)
        self.points = np.vstack([*self.rings, inside])
        self.page = np.vstack([out * f * unit for f in far] + [inside[:, [0, 2]] / wide * spread * unit]) + middle
        self.strip = []  # for each triangle, the strip it belongs to: 0 the floor, k the one that ends at ring k
        self.triangles = []
        self.along = np.concatenate([np.full(count, float(k)) for k in range(len(rings))] + [np.zeros(len(inside))])
        flat = [Vector(q) for q in self.rings[0][:, [0, 2]]] + [Vector(q) for q in inside[:, [0, 2]]]
        points, _, faces, *_ = delaunay_2d_cdt(flat, [], [list(range(count))], 1, 1e-7)
        if len(points) != len(flat):
            raise ValueError("points of a floor coincide")
        first = len(self.rings) * count
        for face in faces:
            self._add([i if i < count else first + i - count for i in face], 0)
        for k in range(1, len(rings)):
            for i in range(count):
                j = (i + 1) % count
                a, b, c, d = ((k - 1) * count + i, (k - 1) * count + j, k * count + j, k * count + i)
                # Split along the shorter diagonal.
                if np.linalg.norm(self.points[a] - self.points[c]) < np.linalg.norm(self.points[b] - self.points[d]):
                    self._add((a, b, c), k), self._add((a, c, d), k)
                else:
                    self._add((a, b, d), k), self._add((b, c, d), k)

    def _add(self, tri, strip):
        a, b, c = (self.points[i] for i in tri)
        up = np.cross(b - a, c - a)[1]
        self.triangles.append(tuple(tri) if up >= 0 else (tri[0], tri[2], tri[1]))
        self.strip.append(strip)


def _filled(size, places, values, triangles, out, depth=None):
    """Draw triangles on a square of size cells: values interpolated over them, written to out (highest first value wins when depth is set)."""
    for tri in triangles:
        (ax, ay), (bx, by), (cx, cy) = p = places[list(tri)]
        # A little past the edges, so neighbouring texels are covered when the texture is drawn small.
        lo, hi = np.maximum(np.floor(p.min(0) - 1.5).astype(int), 0), np.minimum(np.ceil(p.max(0) + 1.5).astype(int), size - 1)
        if (hi < lo).any():
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
        area = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(area) < 1e-9:
            continue
        u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / area
        v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / area
        w = 1 - u - v
        least = np.minimum(np.minimum(u, v), w)
        spill = 1.5 * max(np.linalg.norm(p[0] - p[1]), np.linalg.norm(p[1] - p[2]), np.linalg.norm(p[2] - p[0])) / abs(area) if depth is None else 1e-6
        rows, columns = np.nonzero(least >= -spill)
        a, b, c = values[list(tri)]
        found = u[rows, columns, None] * a + v[rows, columns, None] * b + w[rows, columns, None] * c
        rows, columns = rows + lo[1], columns + lo[0]
        if depth is None:
            nearer = np.maximum(-least[least >= -spill], 0) <= out[1][rows, columns]
            rows, columns, found = rows[nearer], columns[nearer], found[nearer]
            out[0][rows, columns], out[1][rows, columns] = found, np.maximum(-least[least >= -spill], 0)[nearer]
        else:
            np.maximum.at(out, (rows, columns), found[:, 0])


def openness(points, heights, reach=0.34, ways=16, steps=11):
    """The share of the sky each point (n x 3) sees over a height map."""
    seen = np.zeros(len(points))
    far = 0.008 * (reach / 0.008) ** (np.arange(steps) / (steps - 1))
    for k in range(ways):
        a = (k + 0.5) * math.tau / ways
        steepest = np.zeros(len(points))
        for d in far:
            i = np.clip(((points[:, 0] + math.cos(a) * d) / HALF + 1) / 2 * GRID, 0, GRID - 1).astype(int)
            j = np.clip(((points[:, 2] + math.sin(a) * d) / HALF + 1) / 2 * GRID, 0, GRID - 1).astype(int)
            steepest = np.maximum(steepest, (heights[j, i] - points[:, 1] - 0.002) / d)
        seen += 1 / (1 + steepest ** 2)
    return seen / ways


class Earthwork:
    """The part: patches (Rings) on one page, painted by paint(points, along, sky), which gives each texel its colour (linear light) and its
    height as relief. standing lists what else hides the sky, as boxes (x0, x1, top, z0, z1)."""

    skin = None

    def __init__(self, name, patches, paint, standing=(), page=1024):
        self.name, self.patches, self.paint, self.standing, self.page = name, patches, paint, standing, page
        self.offset, self.yaw, self.seat = (0.0, 0.0, 0.0), 0.0, 0.0

    def heights(self):
        grid = np.zeros((GRID, GRID))
        for patch in self.patches:
            _filled(GRID, (patch.points[:, [0, 2]] / HALF + 1) / 2 * GRID, patch.points[:, 1:2], patch.triangles, grid, depth=True)
        for x0, x1, top, z0, z1 in self.standing:
            i0, i1, j0, j1 = (int((v / HALF + 1) / 2 * GRID) for v in (x0, x1, z0, z1))
            grid[j0:j1, i0:i1] = np.maximum(grid[j0:j1, i0:i1], top)
        return grid

    def maps(self):
        size = self.page
        found, away = np.zeros((size, size, 4)), np.full((size, size), np.inf)
        for patch in self.patches:
            _filled(size, patch.page, np.hstack([patch.points, patch.along[:, None]]), patch.triangles, (found, away))
        known = np.isfinite(away)
        at = found[known]
        sky = openness(at[:, :3], self.heights())
        rgb, relief = self.paint(at[:, :3], at[:, 3], sky)
        colour, bumps = np.zeros((size, size, 3)), np.zeros((size, size))
        colour[:] = rgb.mean(axis=0)
        colour[known], bumps[known] = rgb, relief
        dx = np.zeros_like(bumps)
        dy = np.zeros_like(bumps)
        dx[:, 1:-1] = np.where(known[:, 2:] & known[:, :-2], bumps[:, 2:] - bumps[:, :-2], 0) / 2
        dy[1:-1] = np.where(known[2:] & known[:-2], bumps[2:] - bumps[:-2], 0) / 2
        n = np.stack([-dx, dy, np.ones_like(dx)], axis=2)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        return stored(colour), n * 0.5 + 0.5

    def finish(self):
        points, normals, uvs, faces = [], [], [], []
        for patch in self.patches:
            p, tris, strips = patch.points, np.array(patch.triangles), np.array(patch.strip)
            n = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
            # Smooth along each strip, with an edge between a strip and the next, unless they run on into each other.
            sums = {}
            for tri, strip, m in zip(tris, strips, n):
                for i in tri:
                    sums[i, strip] = sums.get((i, strip), 0) + m
            turned = {key: m / np.linalg.norm(m) for key, m in sums.items()}
            numbers = {}
            for tri, strip in zip(tris, strips):
                face = []
                for i in tri:
                    own = turned[i, strip]
                    near = [turned[i, s] for s in (strip - 1, strip, strip + 1) if (i, s) in turned and turned[i, s] @ own > 0.88]
                    m = np.sum(near, axis=0)
                    m = m / np.linalg.norm(m)
                    key = (i, tuple(np.round(m, 5)))
                    if key not in numbers:
                        numbers[key] = len(points)
                        points.append(p[i])
                        normals.append(m)
                        uvs.append(patch.page[i] / self.page)
                    face.append(numbers[key])
                faces.append(face)
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(float(x), float(-z), float(y)) for x, y, z in points], [], faces)
        order = [v for polygon in mesh.polygons for v in polygon.vertices]
        light = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        for d in light.data:
            d.color = (1.0, 1.0, 1.0, 1.0)
        # What improvement_baked.gdshader reads of a part without an earth patch: its height above the ground, and no disrepair.
        layer = mesh.uv_layers.new(name=CARRIED)
        for d, v in zip(layer.data, order):
            d.uv = (points[v][1], 1.0)
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        mesh.normals_split_custom_set([(float(normals[v][0]), float(-normals[v][2]), float(normals[v][1])) for v in order])
        colour, normal = self.maps()
        textured.lay(ob, textured.material("Earth", colour, normal, 0.95), [uvs[v] for v in order])
        ob.location = Vector((self.offset[0], -self.offset[2], self.offset[1]))
        ob.rotation_euler = (0.0, 0.0, self.yaw)
        return ob


class Apron:
    """Loose earth strewn over the ground round an outline (points as (x, z)), as a cover part (ImprovementRenderer.Covers.cs): full along
    the outline, gone within inwards and beyond outwards. picture() paints it, as large as the cover: half either way."""

    skin = None

    def __init__(self, texture, outline, within, beyond, tone, half=1.0):
        self.name, self.texture = f"cover_{texture}", texture
        self.outline, self.within, self.beyond, self.tone, self.half = np.asarray(outline, float), within, beyond, tone, half
        self.offset, self.yaw, self.seat = (0.0, 0.0, 0.0), 0.0, 0.0

    def finish(self):
        rows = []
        for out, alpha in ((-self.within, 0.0), (-self.within / 2, 1.0), (0.0, 1.0), (self.beyond / 2, 1.0), (self.beyond, 1.0)):
            r = np.linalg.norm(self.outline, axis=1, keepdims=True)
            rows.append((self.outline * (1 + out / r), alpha))
        n = len(self.outline)
        points = np.vstack([row for row, _ in rows])
        mesh = bpy.data.meshes.new(self.name)
        faces = [(k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n) for k in range(len(rows) - 1) for i in range(n)]
        mesh.from_pydata([(float(x), float(-z), 0.0) for x, z in points], [], faces)
        if mesh.polygons[0].normal.z < 0:
            mesh.flip_normals()
        light = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        layer = mesh.uv_layers.new(name="Place")
        for loop in mesh.loops:
            x, z = points[loop.vertex_index]
            light.data[loop.index].color = (1.0, 1.0, 1.0, rows[loop.vertex_index // n][1])
            layer.data[loop.index].uv = (x / self.half / 2 + 0.5, 1 - (z / self.half / 2 + 0.5))
        mesh.color_attributes.active_color = light
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = Vector((self.offset[0], -self.offset[2], self.offset[1]))
        ob.rotation_euler = (0.0, 0.0, self.yaw)
        return ob

    def picture(self, size=1024):
        """The cover's picture, sRGB and alpha, first row on top: earth whose edge breaks up into crumbs and thins out."""
        z, x = (np.mgrid[0:size, 0:size] + 0.5) / size * 2 * self.half - self.half
        flat = np.stack([x.ravel(), np.zeros(size * size), z.ravel()], axis=1)
        r, a = np.hypot(flat[:, 0], flat[:, 2]), np.arctan2(flat[:, 2], flat[:, 0])
        angles = np.arctan2(self.outline[:, 1], self.outline[:, 0])
        order = np.argsort(angles)
        edge = np.interp(a, angles[order], np.linalg.norm(self.outline, axis=1)[order], period=math.tau)
        out = np.clip((r - edge) / self.beyond, 0, 1)
        broken = 0.6 * fbm(flat * 9 + 3.1, 3) + 0.4 * value3(flat * 55)
        alpha = 0.9 * ease(0.0, 0.5, (1 - out) ** 1.1 - 0.95 * broken + 0.12) * ease(1.0, 0.8, out)
        return np.concatenate([stored(self.tone(flat)), alpha[:, None]], axis=1).reshape(size, size, 4)
