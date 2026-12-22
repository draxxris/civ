"""Rocks of the stylised rock pack "Rocks1 (AssetPack2)" for the town kit, arranged, trimmed and given a small page of their own texture.

The pack is not part of the repository, only what is made of it here. Its archive is read from the folder that the environment
variable ARIEL_ART_PACKS names, or ~/.local/share/ariel/art-packs. Without it a model made of it cannot be built (Missing) and keeps
the GLB it has.

The pack: 17 rocks, each at three levels of detail, all on one texture. 1 to 4 are single blocks, 5 to 11 blocks with smaller ones at
their feet, 12 to 17 clusters of upright columns. This kit uses level 1, whose edges are plain creases."""
from __future__ import annotations

import functools
import math
import os
import zipfile
from pathlib import Path

import bmesh
import bpy
import numpy as np

from . import surface, textured
from .atlas import fill, pack
from .kit_town import PLAIN, SCALE, Part, _linear, _object
from .rocks import DEEP

ARCHIVE = "Rocks1_(AssetPack2).zip"
UNPACKED = Path("/var/tmp/ariel/art-packs/Rocks1_AssetPack2")
FINER = 3  # samples across a texel


class Missing(Exception):
    """An art source a model needs is not on this machine."""


def _file(name) -> Path:
    """A file of the pack, by its bare name."""
    out = UNPACKED / name
    if not out.exists():
        folder = Path(os.environ.get("ARIEL_ART_PACKS") or Path.home() / ".local/share/ariel/art-packs")
        archive = folder / ARCHIVE
        if not archive.is_file():
            raise Missing(f"the rock pack {ARCHIVE} is not in {folder} (ARIEL_ART_PACKS names the folder)")
        with zipfile.ZipFile(archive) as packed:
            member = next((m for m in packed.namelist() if m.endswith("/" + name) and "/FBX_Textures/" in m), None)
            if member is None:
                raise Missing(f"{archive} holds no {name}")
            UNPACKED.mkdir(parents=True, exist_ok=True)
            part = out.with_name(name + ".part")
            part.write_bytes(packed.read(member))
            part.replace(out)
    return out


@functools.cache
def _rock(number, detail):
    """A rock's triangles in the game's axes, standing on the ground at y = 0 at its own size: corners, UVs (v counting up) and normals, each triangles x 3 x n."""
    before = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=str(_file(f"AP2_Rock{number}_LOD{detail}.fbx")))
    bpy.context.view_layer.update()
    made = [ob for ob in bpy.data.objects if ob not in before]
    ob = next(ob for ob in made if ob.type == "MESH")
    mesh = ob.data
    mesh.calc_loop_triangles()
    turn = np.array(ob.matrix_world)
    co = np.array([v.co for v in mesh.vertices]) @ turn[:3, :3].T + turn[:3, 3]
    loops = np.array([t.loops for t in mesh.loop_triangles])
    verts = np.array([t.vertices for t in mesh.loop_triangles])
    normals = np.array([n.vector for n in mesh.corner_normals])[loops] @ np.linalg.inv(turn[:3, :3])
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    uvs = np.array([d.uv for d in mesh.uv_layers[0].data])[loops]
    for other in made:
        bpy.data.objects.remove(other)
    axes = lambda v: np.stack([v[..., 0], v[..., 2], -v[..., 1]], axis=-1)
    return axes(co[verts]), uvs, axes(normals)


class PackRocks(Part):
    """Rocks of the pack standing in one another. The model's parts of the same colouring share one page, page texels wide."""

    def __init__(self, name, seed=1, page=1024, tone=0x8C7B68, foot=0x6B5138):
        super().__init__(name, seed)
        self.standing = []
        self.deep = DEEP  # how far down the rocks' feet reach
        self.hollow = None  # a box (x0, x1, y0, y1, z0, z1) kept free of rock
        self.paler = 0.0  # the height at which the rock is at its palest, if it grows paler as it rises
        self.page, self.tone, self.foot = page, tone, foot
        self.skin = skin

    def stand(self, number, x, z, top, yaw=0.0, wide=1.0, sunk=0.0, on=0.0):
        """Stand a rock at (x, z), so large that it reaches the height top, wide times as broad as it is; sunk is how much of its own height is in
        the ground. A rock may stand on something of the height on instead of the ground."""
        co, uvs, normals = _rock(number, 1)
        top -= on
        size = top / (co[..., 1].max() * (1 - sunk))
        c, s = math.cos(yaw), math.sin(yaw)
        turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        middle = (co.reshape(-1, 3).min(axis=0) + co.reshape(-1, 3).max(axis=0)) / 2 * (1, 0, 1)
        across = size * wide
        q = ((co - middle) * (across, size, across)) @ turn.T
        q += (x, on - top / (1 - sunk) * sunk, z)
        n = (normals / (across, size, across)) @ turn.T
        self.standing.append((q, uvs, n / np.linalg.norm(n, axis=2, keepdims=True)))

    def finish(self):
        bm = self.bm
        place, out = bm.loops.layers.uv.new("Pack"), bm.loops.layers.float_vector.new("Normal")
        for q, uvs, normals in self.standing:
            self._add(q, uvs, normals, place, out)
        if self.hollow:
            self._hollow_out(*self.hollow)
        for face in bm.faces:
            for loop in face.loops:
                # The front of a dug hill stands in the shade: it is a little lighter, and the texture that much brighter.
                self.paint_corner(loop, PLAIN, (1.0, 1.0, 1.0))
                light = (1 + 0.55 * max(loop[out].z, 0.0)) / 1.55
                if self.paler:
                    light *= 0.62 + 0.38 * min(max(loop.vert.co.z / (self.paler * SCALE), 0.0), 1.0)
                loop[self.colour] = (light, light, light, 1.0)
        ob = _object(self.name, bm)
        self.bm = bmesh.new()
        self._done(ob)
        mesh = ob.data
        shading = [_blender_way(d.vector) for d in mesh.attributes["Normal"].data]
        mesh.attributes.remove(mesh.attributes["Normal"])
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        mesh.normals_split_custom_set(shading)
        surface.drop_unseen([ob])
        return ob

    def _add(self, q, uvs, normals, place, out):
        """Add one rock less what lies under it, its foot carried down into the ground."""
        bm = self.bm
        corners = {}

        def vert(p):
            key = tuple(np.round(p, 6))
            if key not in corners:
                corners[key] = self._v(p)
            return corners[key]

        foot, top = q[..., 1].min(), q[..., 1].max()
        lifted = foot + (top - foot) * 0.15
        grounded = foot < 0.01
        faces = []
        for tri, uv, n in zip(q, uvs, normals):
            flat = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            if flat[1] < -0.5 * np.linalg.norm(flat) and tri[:, 1].max() < lifted:
                continue
            verts = [vert(p) for p in tri]
            if len(set(verts)) < 3 or bm.faces.get(verts):
                continue
            face = bm.faces.new(verts)
            faces.append(face)
            for loop, u, m in zip(face.loops, uv, n):
                loop[place].uv, loop[out] = u, m
        low = {}
        for edge in [e for f in faces if grounded for e in f.edges if len(e.link_faces) == 1 and max(v.co.z for v in e.verts) < lifted * SCALE]:
            loop = edge.link_loops[0]
            a, b = loop, loop.link_loop_next
            for corner in (a, b):
                if corner.vert not in low:
                    deep = corner.vert.co.copy()
                    deep.z = min(deep.z, self.deep * SCALE)
                    low[corner.vert] = bm.verts.new(deep)
            face = bm.faces.new((b.vert, a.vert, low[a.vert], low[b.vert]))
            for new, old in zip(face.loops, (b, a, a, b)):
                new[place].uv, new[out] = old[place].uv, old[out]

    def _hollow_out(self, x0, x1, y0, y1, z0, z1):
        bm = self.bm
        lo = np.array([x0, -z1, y0]) * SCALE
        hi = np.array([x1, -z0, y1]) * SCALE

        def meeting():
            return [f for f in bm.faces if all(max(v.co[k] for v in f.verts) > lo[k] + 1e-6 and min(v.co[k] for v in f.verts) < hi[k] - 1e-6 for k in range(3))]
        for k in range(3):
            for at in (lo[k], hi[k]):
                faces = meeting()
                around = list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
                way = tuple(float(i == k) for i in range(3))
                bmesh.ops.bisect_plane(bm, geom=faces + around, dist=1e-6, plane_co=tuple(at * w for w in way), plane_no=way)
        bmesh.ops.delete(bm, geom=meeting(), context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")


def _blender_way(n):
    return (n[0], -n[2], n[1])


# --- the page -------------------------------------------------------------------------------------------------------

@functools.cache
def _texture(name):
    """A texture of the pack as stored, first row on top."""
    image = bpy.data.images.load(str(_file(name)))
    image.colorspace_settings.name = "Non-Color"
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    wide, high = image.size
    bpy.data.images.remove(image)
    return pixels.reshape(high, wide, 4)[::-1, :, :3].astype(float)


class _Chart:
    """A connected piece of the pack's texture that a model uses, in the texture's own pixels."""

    def __init__(self, places):
        self.low = places.min(axis=0)
        self.wide, self.high = places.max(axis=0) - self.low
        self.at = (0, 0)


def _charts(uvs):
    """Which corners (triangles x 3 x 2) belong together, as a number for each triangle: those whose triangles share corners."""
    root = {}

    def find(k):
        while root.setdefault(k, k) != k:
            root[k] = root[root[k]]
            k = root[k]
        return k
    keys = [[tuple(k) for k in tri] for tri in np.round(uvs * 1e4).astype(int)]
    for a, b, c in keys:
        root[find(a)] = find(b)
        root[find(b)] = find(c)
    names = {}
    return np.array([names.setdefault(find(tri[0]), len(names)) for tri in keys])


def _sample(texture, x, y):
    """A texture between its pixels."""
    high, wide = texture.shape[:2]
    x, y = np.clip(x - 0.5, 0, wide - 1.001), np.clip(y - 0.5, 0, high - 1.001)
    i, j = x.astype(int), y.astype(int)
    f, g = (x - i)[..., None], (y - j)[..., None]
    return (texture[j, i] * (1 - f) + texture[j, i + 1] * f) * (1 - g) + (texture[j + 1, i] * (1 - f) + texture[j + 1, i + 1] * f) * g


def _coloured(tone, foot):
    """The pack's clean stone in another tone (sRGB hex), its contrast raised for the game's distance, going over to foot towards the ground."""
    clean = np.where((c := _texture("AP2_Rocks_Clean_BaseColor.png")) <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    clean = clean / np.median(clean.reshape(-1, 3), axis=0)
    down = np.clip(_texture("AP2_Rocks_GradientColorMask.png")[..., :1] / 0.55, 0, 1) ** 2
    dirt = _texture("AP2_Rocks_DirtColorMask.png")[..., :1]
    stone, soil = (np.array([_linear(((h >> s) & 255) / 255) for s in (16, 8, 0)]) for h in (tone, foot))
    share = np.clip(0.45 * down + 0.4 * dirt * down, 0, 0.8)
    return 1.55 * clean ** 1.45 * (stone * (1 - share) + soil * share)


def skin(rocks):
    """Give the pack rocks of a model, (part, its finished object) each, one page with only the pieces of the pack's texture they use."""
    first = rocks[0][0]
    size = len(_texture("AP2_Rocks_Normal_GL.png"))
    laid = []
    for _, ob in rocks:
        source = np.array([d.uv for d in ob.data.uv_layers["Pack"].data])
        ob.data.uv_layers.remove(ob.data.uv_layers["Pack"])
        laid.append((ob, np.stack([source[:, 0], 1 - source[:, 1]], axis=1) * size))
    tris = [[p.loop_indices[0], *p.loop_indices[i:i + 2]] for ob, _ in laid for p in ob.data.polygons for i in range(1, len(p.vertices) - 1)]
    owner = [k for k, (ob, _) in enumerate(laid) for p in ob.data.polygons for _ in range(len(p.vertices) - 2)]
    corners = np.array([laid[k][1][tri] for k, tri in zip(owner, tris)])
    number = _charts(corners / size)
    charts = [_Chart(corners[number == k].reshape(-1, 2)) for k in range(number.max() + 1)]
    page, gap = first.page, 4
    scale = pack(charts, page, gap, most=1.0)
    colour, normal, known = np.zeros((page, page, 3)), np.zeros((page, page, 3)), np.zeros((page, page), dtype=bool)
    stone, bumps = _coloured(first.tone, first.foot), _texture("AP2_Rocks_Normal_GL.png") * 2 - 1
    for chart in charts:
        x, y = chart.at
        w, h = (int(np.ceil(k * scale)) + 1 + 2 * gap for k in (chart.wide, chart.high))
        u, v = np.meshgrid(*(((np.arange(n * FINER) + 0.5) / FINER - gap - 0.5) / scale + k for n, k in zip((w, h), chart.low)))
        shrink = lambda a: a.reshape(h, FINER, w, FINER, 3).mean(axis=(1, 3))
        box = np.s_[y - gap:y - gap + h, x - gap:x - gap + w]
        colour[box], normal[box], known[box] = shrink(_sample(stone, u, v)), shrink(_sample(bumps, u, v)), True
    colour = np.clip(fill(colour, known), 0, 1)
    colour = np.where(colour <= 0.0031308, colour * 12.92, 1.055 * colour ** (1 / 2.4) - 0.055)
    normal = np.where(known[..., None], normal, (0.0, 0.0, 1.0))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    places = [np.zeros((len(ob.data.loops), 2)) for ob, _ in laid]
    for k, tri, which, at in zip(owner, tris, number, corners):
        places[k][tri] = (np.array(charts[which].at) + 0.5 + (at - charts[which].low) * scale) / page
    made = textured.material("Pack rock", colour, normal * 0.5 + 0.5)
    for (ob, _), uvs in zip(laid, places):
        textured.lay(ob, made, uvs)
    print(f"  {len(tris)} triangles of pack rock on {len(charts)} pieces of texture, at {scale:.2f} of their size")
