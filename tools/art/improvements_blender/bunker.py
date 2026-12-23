"""The bunker: a ring of field works that closes round the unit on its tile.

Reference: docs/resource-concepts/improvement_improvement_bunker (muse3, bottom right). Two round pillboxes of poured
concrete stand at the back, joined by a wall of sandbags with one narrow way in; from one to the other a zigzag trench
runs round the front, its plank walls held between two banks of sandbags; a radar mast stands behind and dragon's teeth
in front. The middle is left empty: a tank needs a clear radius of about 0.43.

The game's terrain cannot be cut, so the trench is a dark, boarded strip on the ground between its banks. Everything is
made of pieces (Works.piece) with places on one page of texture painted here (Page), and lies on the ground as bank parts do
(ImprovementRenderer.Contours.cs): sandbags, planks and floor bend with the slope, and what is stiff (a pillbox, a
tooth, a post) is carried whole by the ground at its middle. All lengths are world units, all axes the game's.
"""
from __future__ import annotations

import functools
import math

import bpy
import numpy as np

from rockgen import noise

from . import surface, textured
from .kit_town import CARRIED, OCCLUSION, Part

PAGE = 1024
DEEP = -0.17  # how far down what is stiff reaches, so its foot stays in the ground on a slope

# The page: each region's left, top, width and height in texels.
REGIONS = {
    "wall": (0, 0, 1024, 256),  # once round a pillbox, from DEEP up to WALL_TOP
    **{f"bag{k}": (256 * k, 256, 256, 192) for k in range(4)},  # along a bag and over it from side to side
    "roof": (0, 448, 384, 384),
    **{f"plank{k}": (384, 448 + 64 * k, 640, 64) for k in range(6)},
    "floor": (0, 832, 512, 192),
    "block": (512, 832, 256, 192),
    "steel": (768, 832, 256, 192),
}
BAGS, PLANKS = 4, 6

WALL_TOP = 0.225
RADIUS = 0.155  # of a pillbox
SIDES = 20
BLOCK = 0.25  # how much of a small concrete block the "block" region is wide


# --- the page ---------------------------------------------------------------------------------------------------------

def _mix(a, b, t):
    return a + (np.asarray(b) - a) * np.asarray(t)[..., None]


def _grid(name):
    """The places on a region, 0..1 to the right and down, by texel."""
    _, _, w, h = REGIONS[name]
    v, u = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    return u, v


def _fbm(x, y, z, size, octaves=3, seed=0):
    p = np.stack(np.broadcast_arrays(x, y, z), axis=-1)
    return noise.fbm(p.reshape(-1, 3).astype(float), size, octaves, seed).reshape(p.shape[:-1])


def _line(x, at, wide):
    """1 on a line at x = at, falling to 0 within wide on both sides."""
    return np.clip(1 - np.abs(x - at) / wide, 0, 1)


def _concrete(x, y, z, seed):
    """Bare concrete at points in space, without its boards: colour and height."""
    broad, fine = _fbm(x, y, z, 0.11, 3, seed), _fbm(x, y, z, 0.012, 2, seed + 5)
    colour = _mix(np.array((0.72, 0.69, 0.625)), (0.83, 0.805, 0.745), np.clip(0.5 + 0.8 * broad, 0, 1))
    pits = noise.smoothstep(0.42, 0.62, _fbm(x, y, z, 0.009, 1, seed + 9))
    return colour * (1 + 0.05 * fine - 0.09 * pits)[..., None], 0.35 * fine - 0.6 * pits


def _paint_wall():
    """Concrete poured behind boards: each board left its own tone and grain, and a thin ridge where it met the next."""
    u, v = _grid("wall")
    a = u * math.tau
    x, z, y = np.cos(a) * RADIUS, np.sin(a) * RADIUS, WALL_TOP + (DEEP - WALL_TOP) * v
    colour, height = _concrete(x, y, z, 11)
    course = y / 0.034 + 0.04 * _fbm(x, y, z, 0.2, 1, 3)
    row = np.floor(course)
    # Boards 7 round the drum in each course, each course begun elsewhere.
    along = u * 7 + np.mod(row * 0.37, 1)
    board = np.mod(np.floor(along), 7)
    tone = noise._lattice(np.stack([row, board, np.zeros_like(row)], -1), 21) - 0.5
    grain = _fbm(a * 0.5, y * 14, np.sin(a), 0.05, 3, 31)
    colour = colour * (1 + 0.15 * tone + 0.05 * grain)[..., None]
    joint = np.maximum(_line(np.mod(course, 1), 0.5, 0.07), 0.8 * _line(np.mod(along, 1), 0.5, 0.012))
    colour = _mix(colour, (0.47, 0.445, 0.395), 0.5 * joint)
    height = height + 1.6 * joint + 0.5 * tone + 0.35 * grain
    # Rain stains running down from under the roof, and earth thrown up round the foot.
    run = noise.smoothstep(0.05, 0.55, _fbm(np.cos(a), np.zeros_like(a), np.sin(a), 0.13, 3, 41))
    down = np.clip((WALL_TOP - y) / WALL_TOP, 0, 1)
    colour = _mix(colour, (0.36, 0.335, 0.285), 0.55 * run * (1 - 0.65 * down))
    colour = _mix(colour, (0.42, 0.34, 0.235), 0.5 * noise.smoothstep(0.08, -0.06, y + 0.06 * _fbm(x, y, z, 0.06, 3, 43)))
    # Spalled patches along the top, where the coarse stone shows.
    chip = noise.smoothstep(0.34, 0.42, _fbm(x, y, z, 0.03, 3, 47) - 2.6 * np.maximum(WALL_TOP - 0.03 - y, 0))
    colour = _mix(colour, np.array((0.56, 0.52, 0.45)), 0.6 * chip)
    return colour, height - 1.0 * chip


def _paint_roof():
    """A slab laid in four pours, with stains that gather inside the ring of bags."""
    u, v = _grid("roof")
    x, z = (u - 0.5) * 0.4, (v - 0.5) * 0.4
    r = np.hypot(x, z)
    colour, height = _concrete(x, np.full_like(x, 0.7), z, 61)
    joint = np.maximum(_line(x, 0.004, 0.0024), _line(z, -0.003, 0.0024))
    colour = _mix(colour, (0.4, 0.375, 0.33), 0.75 * joint)
    pool = noise.smoothstep(0.0, 0.45, _fbm(x, x * 0, z, 0.09, 3, 63) + 0.22) * noise.smoothstep(0.15, 0.09, r)
    colour = _mix(colour, (0.47, 0.44, 0.375), 0.6 * pool)
    chip = noise.smoothstep(0.3, 0.4, _fbm(x, x * 0, z, 0.05, 3, 67) - 9 * np.maximum(RADIUS + 0.008 - r, 0))
    colour = _mix(colour, (0.5, 0.455, 0.385), 0.8 * chip)
    return colour, height - 1.8 * joint - 1.8 * chip


def _paint_block():
    u, v = _grid("block")
    x, y = u * BLOCK, v * BLOCK * 0.75
    colour, height = _concrete(x, y, x * 0, 71)
    stain = noise.smoothstep(0.1, 0.6, _fbm(x, y * 0.25, x * 0, 0.05, 3, 73))
    return _mix(colour, (0.42, 0.39, 0.33), 0.45 * stain), height


def _paint_bag(k):
    """Sacking filled with earth: a slack skin with a coarse weave, gathered into folds at its tied ends, a stitched seam, and
    earth rubbed into its sides."""
    u, v = _grid(f"bag{k}")
    x, y = u * 0.17, v * 0.13
    end = np.minimum(u, 1 - u)
    lump = _fbm(x, y, x * 0 + k, 0.05, 3, 81)
    bend = _fbm(x, y, x * 0 + k, 0.035, 2, 83)
    folds = np.sin((v * (8 + k % 3) + 0.35 * bend) * math.tau) * np.exp(-end / 0.1)
    slack = np.sin((u * 3.1 + 0.9 * v + 0.9 * bend + 0.23 * k) * math.tau) * np.clip(np.abs(v - 0.5) * 2.4 - 0.25, 0, 1)
    weave = np.sin(u * 256 * math.tau / 5) * np.sin(v * 192 * math.tau / 5)
    seam = _line(v, 0.66 + 0.012 * np.sin(u * 5 + k), 0.014)
    stitch = seam * (np.mod(u * 26, 1) < 0.55)
    base = np.array(((0.80, 0.655, 0.43), (0.76, 0.615, 0.40), (0.83, 0.695, 0.475), (0.74, 0.61, 0.415))[k])
    colour = base * (1 + 0.12 * lump + 0.1 * folds + 0.06 * slack + 0.035 * weave)[..., None]
    colour = _mix(colour, (0.36, 0.27, 0.165), 0.6 * seam * 0.6 + 0.3 * stitch)
    under = noise.smoothstep(0.33, 0.5, np.abs(v - 0.5) + 0.05 * lump)
    colour = _mix(colour, (0.42, 0.315, 0.195), 0.62 * under)
    colour = _mix(colour, (0.40, 0.30, 0.18), 0.55 * noise.smoothstep(0.055, 0.0, end))
    spots = noise.smoothstep(0.25, 0.5, _fbm(x, y, x * 0 + k, 0.03, 3, 87))
    colour = _mix(colour, (0.50, 0.39, 0.25), 0.4 * spots)
    return colour, 2.6 * folds + 2.0 * slack + 1.6 * lump + 0.5 * weave - 1.8 * seam + 1.4 * stitch


def _paint_plank(k):
    u, v = _grid(f"plank{k}")
    x, y = u * 0.62, v * 0.06
    warp = _fbm(x, y * 2, x * 0 + k * 3, 0.16, 2, 91)
    grain = _fbm(x * 0.16, y + 0.012 * warp, x * 0 + k * 3, 0.0065, 3, 93)
    tone = (0.0, 0.1, -0.1, 0.05, -0.05, 0.14)[k]
    colour = _mix(np.array((0.36, 0.25, 0.155)), (0.60, 0.445, 0.29), np.clip(0.5 + 0.75 * grain + 0.3 * warp + tone, 0, 1))
    knot_u, knot_v = 0.2 + 0.11 * k, 0.35 + 0.05 * k
    knot = np.exp(-(((u - knot_u) / 0.016) ** 2 + ((v - knot_v) / 0.13) ** 2))
    colour = _mix(colour, (0.2, 0.13, 0.08), 0.8 * knot)
    edge = np.minimum(v, 1 - v)
    colour = _mix(colour, (0.72, 0.57, 0.40), 0.4 * _line(edge, 0.1, 0.07))
    colour = _mix(colour, (0.2, 0.14, 0.09), 0.7 * noise.smoothstep(0.06, 0.0, edge))
    return colour, 1.3 * grain - 1.5 * knot - 3.0 * noise.smoothstep(0.09, 0.0, edge)


def _paint_floor():
    """Duckboards over mud, sunk in shadow at both walls."""
    u, v = _grid("floor")
    x, y = u * 0.5, v * 0.19
    mud = _mix(np.array((0.105, 0.075, 0.05)), (0.17, 0.125, 0.085), np.clip(0.5 + _fbm(x, y, x * 0, 0.03, 3, 101), 0, 1))
    slat = np.floor(u * 16)
    skew = (noise._lattice(np.stack([slat, slat * 0, slat * 0], -1), 103) - 0.5)
    across = np.mod(u * 16, 1) + skew * 0.5 * (v - 0.5)
    on = noise.smoothstep(0.2, 0.26, across) * noise.smoothstep(0.86, 0.8, across) * noise.smoothstep(0.255 + 0.03 * skew, 0.235, np.abs(v - 0.5))
    grain = _fbm(x, y * 0.15, x * 0, 0.006, 2, 105)
    wood = np.array((0.36, 0.265, 0.175)) * (1 + 0.2 * grain + 0.35 * skew)[..., None]
    colour = _mix(mud, wood, on) * (1 - 0.55 * noise.smoothstep(0.17, 0.3, np.abs(v - 0.5)))[..., None]
    return colour, 4 * on


def _paint_steel():
    u, v = _grid("steel")
    x, y = u * 0.25, v * 0.19
    colour = np.array((0.44, 0.47, 0.475)) * (1 + 0.14 * _fbm(x, y, x * 0, 0.04, 3, 111))[..., None]
    rust = noise.smoothstep(0.16, 0.5, _fbm(x, y * 0.6, x * 0, 0.035, 3, 113))
    return _mix(colour, (0.50, 0.33, 0.22), 0.6 * rust), 0.8 * rust


@functools.cache
def _page():
    """The colour and the normal map of the page."""
    colour, height = np.zeros((PAGE, PAGE, 3)), np.zeros((PAGE, PAGE))
    paints = {"wall": _paint_wall, "roof": _paint_roof, "block": _paint_block, "floor": _paint_floor, "steel": _paint_steel,
              **{f"bag{k}": functools.partial(_paint_bag, k) for k in range(BAGS)},
              **{f"plank{k}": functools.partial(_paint_plank, k) for k in range(PLANKS)}}
    normal = np.zeros((PAGE, PAGE, 3))
    for name, paint in paints.items():
        x, y, w, h = REGIONS[name]
        colour[y:y + h, x:x + w], tall = paint()
        down, right = np.gradient(tall)
        tilt = np.stack([-right, down, np.full_like(tall, 1 / 0.28)], -1)  # the green of a normal map points up the picture
        normal[y:y + h, x:x + w] = tilt / np.linalg.norm(tilt, axis=-1, keepdims=True)
    return np.clip(colour, 0, 1), normal * 0.5 + 0.5


def on_page(name, u, v, inset=5):
    """The place on the page of a place (0..1, right and down) in a region, kept off its rim, where small mips mix in the next one."""
    x, y, w, h = REGIONS[name]
    u, v = np.clip(u, 0, 1), np.clip(v, 0, 1)
    return np.stack(np.broadcast_arrays((x + inset + u * (w - 2 * inset)) / PAGE, (y + inset + v * (h - 2 * inset)) / PAGE), -1)


# --- pieces -----------------------------------------------------------------------------------------------------------

class Works(Part):
    """A part of the bunker standing at (x, z), its pieces given where they lie on the tile."""

    def __init__(self, name, x, z, seed=1):
        super().__init__(name, seed)
        self.offset = (x, 0.0, z)
        self.pieces = []
        self.skin = finish_page

    def piece(self, points, faces, uvs, normals=None, light=1.0, carried=None):
        """Add a piece: its points, its triangles, the places of its points on the page and its normals, or None to round it
        off by those of its triangles. carried is the place (x, z) whose ground carries all of it, or one
        for each point; without any the ground under each point does."""
        points, faces = np.asarray(points, float), np.asarray(faces, int)
        if normals is None:
            flat = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
            normals = np.zeros_like(points)
            for corner in range(3):
                np.add.at(normals, faces[:, corner], flat)
        normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        places = points[:, [0, 2]] if carried is None else np.broadcast_to(np.asarray(carried, float), (len(points), 2))
        self.pieces.append((points, faces, np.asarray(uvs, float), normals, places, np.broadcast_to(light, len(points))))

    def polygon(self, points, uvs, light=1.0, carried=None):
        """A flat convex face, its corners counterclockwise from outside."""
        points = np.asarray(points, float)
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        self.piece(points, [(0, k, k + 1) for k in range(1, len(points) - 1)], uvs, np.tile(normal, (len(points), 1)), light, carried)

    def finish(self):
        base = np.array(self.offset)
        count, faces = 0, []
        for points, tris, *_ in self.pieces:
            faces.append(tris + count)
            count += len(points)
        points, uvs, normals, places = (np.concatenate([piece[i] for piece in self.pieces]) for i in (0, 2, 3, 4))
        light = np.concatenate([piece[5] for piece in self.pieces])
        points, places = points - base, places - base[[0, 2]]
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(np.stack([points[:, 0], -points[:, 2], points[:, 1]], -1).tolist(), [], np.concatenate(faces).tolist())
        corners = np.empty(len(mesh.loops), int)
        mesh.loops.foreach_get("vertex_index", corners)
        colour = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        colour.data.foreach_set("color", np.c_[np.repeat(light[:, None], 3, 1), np.ones(count)][corners].astype(np.float32).ravel())
        for name, at in ((textured.PLACES, np.stack([uvs[:, 0], 1 - uvs[:, 1]], -1)), (CARRIED, np.stack([places[:, 0], 1 - places[:, 1]], -1))):
            mesh.uv_layers.new(name=name).data.foreach_set("uv", at[corners].astype(np.float32).ravel())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
        mesh.normals_split_custom_set(np.stack([normals[:, 0], -normals[:, 2], normals[:, 1]], -1)[corners].tolist())
        mesh.color_attributes.active_color = mesh.color_attributes["Color"]
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        surface.drop_unseen([ob])
        self._stand(ob)
        return ob


def finish_page(made):
    """Give the parts their page, and shade them: the shared bake darkens each corner by its own flat face, which would show the
    facets of a round bag, so every point takes the mean of its corners."""
    colour, normal = _page()
    page = textured.material("Bunker", colour, normal, 0.9)
    objects = [ob for _, ob in made]
    for ob in objects:
        ob.data.materials.append(page)
    surface.bake_occlusion(objects, **{**OCCLUSION, "strength": 0.72, "floor": 0.2, "buried": "foot", "reach": 0.2})
    for ob in objects:
        mesh = ob.data
        corners = np.empty(len(mesh.loops), int)
        mesh.loops.foreach_get("vertex_index", corners)
        shades = np.empty(len(corners) * 4, np.float32)
        mesh.color_attributes["Color"].data.foreach_get("color", shades)
        shades = shades.reshape(-1, 4).astype(float)
        total, count = np.zeros((len(mesh.vertices), 4)), np.bincount(corners, minlength=len(mesh.vertices))
        np.add.at(total, corners, shades)
        mesh.color_attributes["Color"].data.foreach_set("color", (total / np.maximum(count, 1)[:, None])[corners].astype(np.float32).ravel())


class Path:
    """A line over the ground, walked by its length."""

    def __init__(self, points, rounds=2):
        points = np.asarray(points, float)
        for _ in range(rounds):  # cut the corners
            a, b = points[:-1], points[1:]
            points = np.concatenate([points[:1], np.stack([a * 0.75 + b * 0.25, a * 0.25 + b * 0.75], 1).reshape(-1, 2), points[-1:]])
        self.points = points
        self.far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
        self.length = float(self.far[-1])

    def at(self, s, aside=0.0):
        """The point at length s, aside to the right of the way."""
        s = np.asarray(s, float)
        place = lambda t: np.stack([np.interp(t, self.far, self.points[:, k]) for k in (0, 1)], -1)
        way = place(np.clip(s + 0.02, 0, self.length)) - place(np.clip(s - 0.02, 0, self.length))
        way = way / np.linalg.norm(way, axis=-1, keepdims=True)
        # Beyond its ends the line runs straight on.
        over = s - np.clip(s, 0, self.length)
        return place(s) + way * over[..., None] + np.stack([-way[..., 1], way[..., 0]], -1) * np.asarray(aside)[..., None]


# A bag's outline across: how far aside and how high, as shares of its width and height; and along it: the place of each
# ring, and how wide and how high the bag is there.
ACROSS = np.array([(0.4, 0.0), (0.5, 0.36), (0.44, 0.7), (0.22, 0.97), (-0.22, 0.97), (-0.44, 0.7), (-0.5, 0.36), (-0.4, 0.0)])
ALONG = np.array([(-1.0, 0.5, 0.46), (-0.84, 0.9, 0.87), (0.0, 1.0, 1.0), (0.84, 0.9, 0.87), (1.0, 0.5, 0.46)])


def bag(p: Works, path: Path, s, long, wide, high, y, aside=0.0, carried=None):
    """A filled bag lying along a path, its middle at length s, its underside at y. The ground under its middle line carries it, so it
    bends along a slope and stays round across one; one that lies on the ground reaches into it."""
    r = p.random
    slope, lean, turn = r.uniform(-0.006, 0.006), r.uniform(-0.12, 0.12), r.uniform(-0.05, 0.05)
    points, uvs, places = [], [], []
    flip, kind = r.random() < 0.5, f"bag{r.randrange(BAGS)}"
    for along, w, h in ALONG:
        middle = path.at(s + along * long / 2, aside)
        for k, (side, up) in enumerate(ACROSS):
            top = y + up * h * high + (1 - h) * high * 0.42 + slope * along
            off = aside + side * w * wide + lean * up * high + turn * along * long / 2
            x, z = path.at(s + along * long / 2, off)
            points.append((x, DEEP / 2 if y < 0 and up == 0 else top, z))
            places.append(middle)
            v = k / (len(ACROSS) - 1)
            uvs.append(((along + 1) / 2, 1 - v if flip else v))
    n = len(ACROSS)
    faces = []
    for i in range(len(ALONG) - 1):
        for k in range(n - 1):
            a, b, c, d = i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k
            faces += [(a, d, c), (a, c, b)]
    for ring, out in ((0, 1), (len(ALONG) - 1, -1)):  # the tied ends
        for k in range(1, n - 1):
            tri = (ring * n, ring * n + k, ring * n + k + 1)
            faces.append(tri if out > 0 else tri[::-1])
    u, v = np.array(uvs).T
    p.piece(points, faces, on_page(kind, u, v), light=r.uniform(0.86, 1.06), carried=places if carried is None else carried)


def courses(works, path: Path, rows, wide, aside=0.0, start=0.0, stop=None, long=0.155, rise=0.054, step=0.004):
    """A wall of bags along a path between two lengths of it, each course half a bag on from the last and a little further in. works gives the
    part a bag at a place belongs to."""
    stop = path.length if stop is None else stop
    n = max(1, round((stop - start) / long))
    pitch = (stop - start) / n
    for row in range(rows):
        for k in range(n + row % 2):
            s = start + (k + (0.5 if row % 2 == 0 else 0.0)) * pitch
            half = row % 2 and k in (0, n)  # short bags close the ends of every other course
            if half:
                s += pitch * (0.22 if k == 0 else -0.22)
            p = works(path.at(s, aside))
            r = p.random
            bag(p, path, s + r.uniform(-0.006, 0.006), pitch * (0.56 if half else 1.0) * r.uniform(1.03, 1.12), (wide - row * step) * r.uniform(0.94, 1.07),
                0.063 * r.uniform(0.95, 1.07), row * rise - (0.02 if row == 0 else 0.0) + r.uniform(-0.003, 0.003), aside + r.uniform(-0.005, 0.005))


def beam(p: Works, a, b, wide, deep, region, light=1.0, carried=None, up=(0, 1, 0), ends=True, start=0.0):
    """A straight timber or bar from a to b, wide to the side and deep the way of up."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = b - a
    long = np.linalg.norm(way)
    way = way / long
    side = np.cross(way, up)
    side /= np.linalg.norm(side)
    top = np.cross(side, way)
    x, y, w, h = REGIONS[region]
    reach = min(1.0, start + long * (1.65 if region.startswith("plank") else 4.0))
    begin = max(0.0, reach - long * (1.65 if region.startswith("plank") else 4.0))
    for out, across, size, far in ((top, side, wide, deep), (-top, -side, wide, deep), (side, -top, deep, wide), (-side, top, deep, wide)):
        c = out * far / 2
        q = [a + c - across * size / 2, a + c + across * size / 2, b + c + across * size / 2, b + c - across * size / 2]
        if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), out) < 0:
            q = q[::-1]
            uv = [(reach, 0), (reach, 1), (begin, 1), (begin, 0)]
        else:
            uv = [(begin, 0), (begin, 1), (reach, 1), (reach, 0)]
        p.polygon(q, on_page(region, *np.array(uv, float).T), light, carried)
    if ends:
        for at, out in ((a, -way), (b, way)):
            q = [at + side * i * wide / 2 + top * j * deep / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), out) < 0:
                q = q[::-1]
            p.polygon(q, on_page(region, np.array([0.02, 0.05, 0.05, 0.02]), np.array([0.1, 0.1, 0.9, 0.9])), light * 0.9, carried)


def block(p: Works, x, z, foot, head, high, worn, yaw=0.0, deep=DEEP, light=1.0):
    """A block of poured concrete, half as wide as foot at the ground and head at the top, its edges worn off."""
    corner = lambda half, cut: [(half, -half + cut), (half, half - cut), (half - cut, half), (-half + cut, half), (-half, half - cut),
                                (-half, -half + cut), (-half + cut, -half), (half - cut, -half)]
    spread = foot + (foot - head) * -deep / high
    neck = head + (foot - head) * worn / high
    c, s = math.cos(yaw), math.sin(yaw)
    shift = p.random.uniform(0, 0.4)
    rings = []
    for half, cut, y in ((spread, worn * 1.3, deep), (foot, worn * 1.2, 0.0), (neck, worn, high - worn), (head - worn * 0.8, worn * 0.6, high)):
        rings.append([(x + u * c + w * s, y, z - u * s + w * c) for u, w in corner(half, cut)])
    for low, top in zip(rings, rings[1:]):
        for k in range(8):
            m = (k + 1) % 8
            q = [low[m], low[k], top[k], top[m]]
            across = [shift + (0.32 if k % 2 else 0.0) + t for t in (0.0, 0.28, 0.28, 0.0)]
            p.polygon(q, on_page("block", np.array(across), np.array([1 - (pt[1] - deep) / (high - deep) for pt in q])), light, (x, z))
    lid = np.array(rings[-1][::-1])
    p.polygon(lid, on_page("block", 0.5 + (lid[:, 0] - x) / BLOCK, 0.5 + (lid[:, 2] - z) / BLOCK), light * 1.05, (x, z))


# --- the pillboxes ----------------------------------------------------------------------------------------------------

def pillbox(name, x, z, slits, door, seed):
    """A drum of poured concrete under a thick slab with a ring of bags. slits are the sides (counted from +X toward +Z) where an
    embrasure two sides wide begins, splayed into the wall to a dark slot; door is where a steel door begins."""
    p = Works(name, x, z, seed)
    here = (x, z)
    ang = lambda k: k * math.tau / SIDES
    rim = lambda k, r, y: np.array((x + math.cos(ang(k)) * r, y, z + math.sin(ang(k)) * r))
    out = lambda k: np.array((math.cos(ang(k)), 0.0, math.sin(ang(k))))
    down = lambda y: (WALL_TOP - y) / (WALL_TOP - DEEP)
    radius = lambda y: RADIUS + 0.012 * (1 - y / WALL_TOP)  # a slight batter

    def wall(k, y0, y1):
        q = [rim(k + 1, radius(y0), y0), rim(k, radius(y0), y0), rim(k, radius(y1), y1), rim(k + 1, radius(y1), y1)]
        uv = on_page("wall", np.array([k + 1, k, k, k + 1]) / SIDES, np.array([down(y0), down(y0), down(y1), down(y1)]))
        p.piece(q, [(0, 1, 2), (0, 2, 3)], uv, np.array([out(k + 1), out(k), out(k), out(k + 1)]), carried=here)

    holes = {**{k % SIDES: (0.082, 0.138) for k in slits}, door % SIDES: (0.01, 0.135)}
    open_ = {side % SIDES: hole for k, hole in holes.items() for side in (k, k + 1)}
    for k in range(SIDES):
        if k in open_:
            y0, y1 = open_[k]
            wall(k, DEEP, y0)
            wall(k, y1, WALL_TOP)
        else:
            wall(k, DEEP, WALL_TOP)
    for k, (y0, y1) in holes.items():
        is_door = k == door % SIDES
        mouth = [[rim(j, radius(y), y) for j in (k, k + 1, k + 2)] for y in (y0, y1)]
        mid = out(k + 1)
        along = np.array((-mid[2], 0.0, mid[0]))
        depth, half = (0.02, 0.034) if is_door else (0.05, 0.03)
        back = np.array((x, 0.0, z)) + mid * (RADIUS - depth)
        lo, hi = (0.01, 0.125) if is_door else (0.092, 0.128)
        slot = [[back + along * half * j + np.array((0, y, 0)) for j in (-1, 0, 1)] for y in (lo, hi)]
        concrete = lambda q, light: p.polygon(q, on_page("block", np.array([0.1, 0.5, 0.5, 0.1]), np.array([0.8, 0.8, 0.3, 0.3])), light, here)
        for j in (0, 1):
            concrete([mouth[0][j + 1], mouth[0][j], slot[0][j], slot[0][j + 1]], 0.95 if is_door else np.array((0.85, 0.85, 0.12, 0.12)))
            concrete([mouth[1][j], mouth[1][j + 1], slot[1][j + 1], slot[1][j]], 0.55)
        concrete([mouth[0][0], mouth[1][0], slot[1][0], slot[0][0]], 0.7 if is_door else np.array((0.75, 0.75, 0.15, 0.15)))
        concrete([mouth[1][2], mouth[0][2], slot[0][2], slot[1][2]], 0.7 if is_door else np.array((0.75, 0.75, 0.15, 0.15)))
        plate = [slot[0][2], slot[0][0], slot[1][0], slot[1][2]]
        p.polygon(plate, on_page("steel", np.array([0.6, 0.1, 0.1, 0.6]), np.array([0.9, 0.9, 0.1, 0.1])), 0.9 if is_door else 0.06, here)
        if is_door:
            for y in (0.04, 0.09):  # its straps
                beam(p, back + mid * 0.004 - along * 0.03 + (0, y, 0), back + mid * 0.004 + along * 0.03 + (0, y, 0), 0.008, 0.01, "steel", 0.65, here, ends=False)
    # The slab, its rim chipped here and there.
    r0, r1 = RADIUS + 0.022, RADIUS + 0.009
    chip = [p.random.uniform(0.0, 0.003) + (p.random.uniform(0.004, 0.008) if p.random.random() < 0.25 else 0.0) for _ in range(SIDES)]
    chip.append(chip[0])
    flat = lambda q: on_page("roof", 0.5 + (q[:, 0] - x) / 0.4, 0.5 + (q[:, 2] - z) / 0.4)
    for k in range(SIDES):
        low, high = WALL_TOP - 0.004, WALL_TOP + 0.024
        q = np.array([rim(k + 1, r0, low), rim(k, r0, low), rim(k, r0 - chip[k], high), rim(k + 1, r0 - chip[k + 1], high)])
        p.piece(q, [(0, 1, 2), (0, 2, 3)], on_page("wall", np.array([k + 1, k, k, k + 1]) / SIDES, np.array([0.2, 0.2, 0.09, 0.09])),
                np.array([out(k + 1), out(k), out(k), out(k + 1)]), carried=here)
        lip = np.array([q[3], q[2], rim(k, r1 - chip[k], high + 0.011), rim(k + 1, r1 - chip[k + 1], high + 0.011)])
        p.piece(lip, [(0, 1, 2), (0, 2, 3)], flat(lip), np.array([out(j) + (0, 1, 0) for j in (k + 1, k, k, k + 1)]), 1.12, here)
        under = np.array([rim(k, r0, low), rim(k + 1, r0, low), rim(k + 1, RADIUS - 0.004, low), rim(k, RADIUS - 0.004, low)])
        p.polygon(under, flat(under), 0.5, here)
    roof = WALL_TOP + 0.035
    top = np.array([rim(k, r1 - chip[k], roof) for k in range(SIDES)][::-1])
    p.polygon(top, flat(top), 1.0, here)
    # The ring of bags, and a hatch with a periscope inside it.
    ring = Path([(x + math.cos(a) * (RADIUS - 0.027), z + math.sin(a) * (RADIUS - 0.027)) for a in np.linspace(0, math.tau, 41)], 0)
    n = 7
    for k in range(n):
        s = (k + 0.5) * ring.length / n
        bag(p, ring, s, ring.length / n * p.random.uniform(0.98, 1.05), 0.062, 0.052, roof - 0.006, carried=here)
    hatch = [np.array((x + math.cos(a) * 0.04, 0.0, z + 0.012 + math.sin(a) * 0.04)) for a in np.linspace(0, math.tau, 11)[:-1]]
    lid = np.array([q + (0, roof + 0.014, 0) for q in hatch[::-1]])
    p.polygon(lid, on_page("steel", 0.3 + (lid[:, 0] - x) * 3, 0.5 + (lid[:, 2] - z) * 3), 1.15, here)
    for a, b in zip(hatch, hatch[1:] + hatch[:1]):
        p.polygon([b + (0, roof, 0), a + (0, roof, 0), a + (0, roof + 0.014, 0), b + (0, roof + 0.014, 0)],
                  on_page("steel", np.array([0.3, 0.2, 0.2, 0.3]), np.array([0.6, 0.6, 0.5, 0.5])), 0.7, here)
    beam(p, (x + 0.012, roof, z - 0.05), (x + 0.012, roof + 0.075, z - 0.05), 0.022, 0.022, "steel", 0.9, here, up=(0, 0, 1))
    beam(p, (x + 0.012, roof + 0.068, z - 0.058), (x + 0.012, roof + 0.068, z - 0.022), 0.03, 0.022, "steel", 0.8, here)
    return p


# --- the mast ---------------------------------------------------------------------------------------------------------

def radar(name, x, z, yaw):
    """A lattice mast of thick bars on a concrete foot, with a slatted screen."""
    p = Works(name, x, z, 13)
    here = (x, z)
    block(p, x, z, 0.074, 0.068, 0.035, 0.009, yaw)
    c, s = math.cos(yaw), math.sin(yaw)
    place = lambda u, y, w: np.array((x + u * c + w * s, y, z - u * s + w * c))
    top = 0.62
    half = lambda y: 0.05 - 0.031 * y / top
    leg = lambda i, j, y: place(i * half(y), y, j * half(y))
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for i, j in corners:
        beam(p, leg(i, j, 0.03), leg(i, j, top), 0.0145, 0.0145, "steel", 1.0, here, up=(1, 0, 0), ends=False)
    levels = (0.05, 0.2, 0.34, 0.47, 0.6)
    for n, (y0, y1) in enumerate(zip(levels, levels[1:])):
        for k in range(4):
            a, b = corners[k], corners[(k + 1) % 4]
            if n % 2 == 0 and n:
                a, b = b, a
            beam(p, leg(*a, y0), leg(*b, y1), 0.0095, 0.0095, "steel", 0.88, here, ends=False)
            beam(p, leg(*a, y1), leg(*b, y1), 0.0095, 0.0095, "steel", 0.88, here, ends=False)
    beam(p, place(0, top - 0.02, 0), place(0, top + 0.06, 0), 0.034, 0.034, "steel", 0.8, here, up=(1, 0, 0))
    lean = lambda u, h: place(u, top + 0.03 + h, 0.026 - h * 0.25)
    for h in (0.0, 0.04, 0.08, 0.12, 0.16):
        beam(p, lean(-0.14, h), lean(0.14, h), 0.0105, 0.0105, "steel", 0.95, here)
    for u in (-0.135, -0.045, 0.045, 0.135):
        beam(p, lean(u, -0.005), lean(u, 0.165), 0.0105, 0.0105, "steel", 0.95, here, up=(1, 0, 0), ends=False)
    return p


# --- the ring ---------------------------------------------------------------------------------------------------------

def polar(degrees, r):
    """The place on the tile r from its middle, degrees round from +X toward the front."""
    a = math.radians(degrees)
    return math.cos(a) * r, math.sin(a) * r


PILLBOXES = ((225.0, 0.6), (-22.0, 0.6))
# The middle of the trench, from the left pillbox round the front to the right one.
TRENCH = [polar(*q) for q in ((208, 0.6), (190, 0.625), (168, 0.65), (142, 0.58), (117, 0.67), (90, 0.615), (63, 0.67), (38, 0.58),
                              (12, 0.65), (-7, 0.61))]
HALF_FLOOR = 0.052
SECTORS = 4  # parts the trench is made in: the game lays one patch of trodden earth under each, which would else cover the middle


def trench():
    middle = Path(TRENCH, 0)
    parts = [Works(f"bank_trench_{k}", *polar(207 - (k + 0.5) * 212 / SECTORS, 0.6), 30 + k) for k in range(SECTORS)]

    def works(place):
        turn = (207 - math.degrees(math.atan2(place[1], place[0])) + 90) % 360 - 90
        return parts[min(SECTORS - 1, max(0, int(turn / (212 / SECTORS))))]

    # Walked this way the middle of the tile is on the left: aside is outward when negative.
    way = -1 if np.dot(middle.at(1.0, 0.1), middle.at(1.0, 0.1)) < np.dot(middle.at(1.0), middle.at(1.0)) else 1
    beside = lambda aside: Path([middle.at(s, aside) for s in middle.far], 1)
    courses(works, beside(way * 0.12), 3, 0.1)
    courses(works, beside(way * -0.106), 2, 0.088)
    stations = np.sort(np.concatenate([middle.far, (middle.far[1:] + middle.far[:-1]) / 2]))  # at every corner and between
    # The floor, sunk in shade, its joints mitred at the corners. It runs on under the bags, so no grass shows behind the
    # planks. The ground a hair beside each of its points carries it: so the game takes it for something loose, and lifts
    # it over the patch of earth as it does small stones.
    joints = np.sort(np.concatenate([stations, (stations[1:] + stations[:-1]) / 2]))
    for k, (s0, s1) in enumerate(zip(joints, joints[1:])):
        q = [(*middle.at(s, side * 0.095),) for s in (s0, s1) for side in (-1, 1)]
        q = np.array([(a, 0.026, b) for a, b in q])
        u0 = (k % 4) / 4
        faces = [(0, 2, 1), (1, 2, 3)]
        if np.cross(q[2] - q[0], q[1] - q[0])[1] < 0:
            faces = [f[::-1] for f in faces]
        works(middle.at((s0 + s1) / 2)).piece(q, faces, on_page("floor", np.array([u0, u0, u0 + 0.25, u0 + 0.25]), np.array([0, 1, 0, 1.0])),
                                              np.tile((0.0, 1.0, 0.0), (4, 1)), carried=q[:, [0, 2]] + 3e-4)
    # Planks on edge along both walls, a post at every joint, and a few struts across.
    for side, rows in ((way, 3), (-way, 2)):
        for n, (s0, s1) in enumerate(zip(stations, stations[1:])):
            p = works(middle.at((s0 + s1) / 2))
            for row in range(rows):
                y = 0.026 + row * 0.044
                a, b = (middle.at(s, side * (HALF_FLOOR + 0.004)) for s in (s0 - 0.006, s1 + 0.006))
                rise = p.random.uniform(-0.004, 0.004)
                beam(p, (a[0], y + rise, a[1]), (b[0], y - rise, b[1]), 0.013, 0.042, f"plank{p.random.randrange(PLANKS)}", p.random.uniform(0.85, 1.1),
                     ends=n in (0, len(stations) - 2), start=p.random.uniform(0, 0.6))
            if n % 2 == 0 and n:
                x, z = middle.at(s0, side * (HALF_FLOOR - 0.008))
                beam(p, (x, -0.03, z), (x, 0.044 * rows + 0.022, z), 0.02, 0.02, f"plank{n % PLANKS}", 0.8, up=(1, 0, 0), start=0.3)
    for n in (3, 7, 11, 15):
        s = stations[n]
        p = works(middle.at(s))
        a, b = middle.at(s + 0.012, way * 0.085), middle.at(s - 0.012, -way * 0.08)
        beam(p, (a[0], 0.105, a[1]), (b[0], 0.1, b[1]), 0.03, 0.014, f"plank{n % PLANKS}", 1.12)
    return parts


GATE = (262.0, 275.0)  # the way in, at the back


def back_wall():
    """The wall of bags between the pillboxes, open only at the gate, whose two concrete posts hold the ends."""
    parts = []
    for name, a, b in (("bank_back_l", 239.0, GATE[0]), ("bank_back_r", GATE[1], 324.0)):
        p = Works(name, *polar((a + b) / 2, 0.61), 50 + len(parts))
        path = Path([polar(t, 0.61) for t in np.linspace(a, b, 9)], 0)
        courses(lambda place: p, path, 3, 0.1)
        parts.append(p)
    for k, t in enumerate((GATE[0] + 1.5, GATE[1] - 1.5)):
        x, z = polar(t, 0.61)
        p = Works(f"bank_post_{k}", x, z, 55 + k)
        block(p, x, z, 0.036, 0.033, 0.2, 0.008, math.radians(90 - t))
        parts.append(p)
    return parts


def teeth():
    """Dragon's teeth before the trench."""
    parts = []
    for k, (t, r) in enumerate(((77, 0.885), (83.5, 0.935), (90, 0.875), (96.5, 0.935), (103, 0.885))):
        x, z = polar(t, r)
        p = Works(f"bank_tooth_{k}", x, z, 60 + k)
        block(p, x, z, 0.043, 0.019, 0.105, 0.009, math.radians(8 * (k - 2)), deep=-0.12)
        parts.append(p)
    return parts


def bunker():
    (left, right) = (polar(*q) for q in PILLBOXES)
    # Sides are counted from +X toward the front: 5 looks to the front, 10 to the left, 15 to the back.
    return [
        pillbox("bank_pillbox_l", *left, slits=(4, 7, 10, 13), door=1, seed=7),
        pillbox("bank_pillbox_r", *right, slits=(2, 5, 16, 19), door=8, seed=8),
        radar("bank_radar", *polar(287.0, 0.74), 0.25),
        *trench(), *back_wall(), *teeth(),
    ]


PARTS = ["bank_pillbox_l", "bank_pillbox_r", "bank_radar", *(f"bank_trench_{k}" for k in range(SECTORS)), "bank_back_l", "bank_back_r",
         "bank_post_0", "bank_post_1", *(f"bank_tooth_{k}" for k in range(5))]
# Their shade is baked in finish_page.
EXTRAS = {"apart": {name: False for name in PARTS}}
