"""An animal's hide: a simple smooth mesh whose painted texture and normal map carry the detail of the sculpted body
(sculpt.py) it was made from.

The body's skin is thinned to a few thousand triangles and unwrapped onto one page. Every texel is then traced back to the
sculpted surface under it and takes from there its normal, so light plays over muscles and folds the mesh no longer has, and
its colour: the coat's, the markings that lie over it, darker in creases and lighter along ridges, all laid on in brush
strokes that follow the hair (brush.py). The body's field gives all of this directly at any point, so nothing is cast from
one mesh to another. Every colour here is sRGB."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import Callable

import numpy as np
from PIL import Image

from .brush import Cells, Strokes, lay
from .geometry import Mesh
from .noise import fbm, value3
from .occlusion import bake
from .sculpt import Body
from .simplify import simplify
from .unwrap import texels, unwrap
from .writer import Material

# The sun is warm and the sky blue, and on a black coat, which returns little of either, one hue would look brown in the
# first or navy in the second. A trace of warm light of its own evens the shade; on a lit or pale coat it is lost.
COAT = Material("coat", roughness=0.95, emissive=(0.007, 0.004, 0.0))
PAGE = 1024
# How much finer the head is drawn than the rest, and how much more an error there counts when triangles are dropped.
HEAD_DETAIL, HEAD_WEIGHT = 1.7, 5.0
# How much more an error counts where the body is no thicker than THIN (an ear), whose two faces would else cut through each other.
THIN, THIN_WEIGHT = 0.045, 12.0
# Broad strokes first, then finer ones over them.
BROAD = (Strokes(0.20, 0.060, 1.6, 0.10, 0.75), Strokes(0.11, 0.030, 1.6, 0.09, 0.65), Strokes(0.055, 0.014, 0.9, 0.08, 0.55))
# How much darker a crease and lighter a ridge is painted, over a fine and a wide reach, and how much the top of the body is
# lightened against its underside.
FORM = ((0.028, 1.5, 0.9), (0.075, 0.3, 0.7))
SKYWARD = 0.05
# The spacing of the points that broad shading is worked out at.
COARSE = 0.034
# How far a marking's edge follows the brush, and how much warmer or cooler single strokes are.
FRAY, WARMTH = 0.011, 0.035


def smooth(low: float, high: float, x) -> np.ndarray:
    t = np.clip((np.asarray(x, float) - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(colour: int) -> np.ndarray:
    return np.array([colour >> 16 & 255, colour >> 8 & 255, colour & 255], float) / 255


def ramp(x, *stops: tuple[float, int]) -> np.ndarray:
    """Colours at x along (place, colour) stops."""
    places = [s[0] for s in stops]
    return np.stack([np.interp(x, places, [rgb(s[1])[k] for s in stops]) for k in range(3)], 1)


Paint = Callable[[np.ndarray], np.ndarray]


@dataclass(frozen=True)
class Marking:
    """A region of the skin, where inside(points) is above 0, and its colours at points. brush is how strongly brush strokes
    show in it: 1 as in the coat, more on a dark patch, which would otherwise look flat, and 0 for what is drawn with a fine
    point (an eye, a mouth). edge is how far its outline is frayed along the hair: 1 between two colours of a coat, less
    where hair meets horn or bare skin; with a brush of 0 it is always clean."""
    inside: Callable[[np.ndarray], np.ndarray]
    colour: Paint
    brush: float = 1.0
    edge: float = 1.0


def spots(*ovals, ragged: float = 0.0, scale: float = 6.0) -> Callable[[np.ndarray], np.ndarray]:
    """Points within any of some ovals ((centre), (half extents)), melted together, their outline ragged by noise."""
    def inside(p):
        best = np.full(len(p), 9.0)
        for centre, size in ovals:
            d = np.linalg.norm((p - centre) / size, axis=1)
            k = np.maximum(0.35 - np.abs(best - d), 0)
            best = np.minimum(best, d) - k * k / 1.4
        return 1 - best + (ragged * 2 * (fbm(p * scale + 31.7, octaves=2) - 0.5) if ragged else 0)
    return inside


def dress(body: Body, skin: Mesh, base: Paint, markings: list[Marking], triangles: int, *, head, strokes=(),
          shaded: float = 0.14, seed: int = 1) -> tuple[Material, Mesh]:
    """The finished hide of body, whose fine surface is skin: a mesh of about triangles, and the material painted for it. The
    markings lie over the base coat, a later one over an earlier. head, a (centre, radius), is drawn finer than the rest.
    strokes are passes of the brush over the broad ones all animals have (a mane, a fleece). What the sky does not reach
    within shaded of it is darkened."""
    skin.normals = _spread(body.normals, skin.positions)
    centre, radius = head

    def finer(p, times):
        """times over the head, falling to 1 at almost twice its radius."""
        return 1 + (times - 1) * (1 - smooth(1.0, 1.8, np.linalg.norm(p - centre, axis=1) / radius))
    depth = -_spread(body.field, skin.positions - skin.normals * THIN / 2) / (THIN / 2)
    low = simplify(skin, triangles, finer(skin.positions, HEAD_WEIGHT) * (1 + (THIN_WEIGHT - 1) * (1 - smooth(0.2, 0.8, depth))))
    low = unwrap(low, PAGE, finer(low.positions, HEAD_DETAIL))
    low.shade = np.ones(len(low.positions))
    sheet = texels(low, PAGE)
    p = _spread(body.settle, sheet.of(low, low.positions))
    n = _spread(body.normals, p)
    # In the narrowest fold a texel may land on the far side; there the mesh's own normal serves.
    astray = np.einsum("ij,ij->i", n, sheet.of(low, low.normals)) < 0
    n[astray] = _unit(sheet.of(low, low.normals)[astray])
    colour = _paint(body, skin, p, n, _area(low)[sheet.triangles], base, markings, [*BROAD, *strokes], shaded, seed)
    # The surface's normal as the renderer will rebuild it, from the mesh's own normal and tangent under the texel.
    up, right = (_unit(sheet.of(low, v)) for v in (low.normals, low.tangents))
    over = _unit(sheet.of(low, np.cross(low.normals, low.tangents)))
    turned = np.linalg.solve(np.stack([right, over, up], 2), n[..., None])[..., 0]
    turned = _unit(np.maximum(turned, (-1, -1, 0.05)))
    return replace(COAT, texture=_image(sheet.image(colour)), normal=_image(sheet.image(turned * 0.5 + 0.5))), low


def _image(values: np.ndarray) -> Image.Image:
    return Image.fromarray(np.round(np.clip(values, 0, 1) * 255).astype(np.uint8), "RGB")


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


def _area(mesh: Mesh) -> np.ndarray:
    """The skin one texel of each triangle stands for."""
    def twice(c):
        return np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]).reshape(len(c), -1), axis=1)
    return twice(mesh.positions[mesh.triangles]) / np.maximum(twice(np.pad(mesh.uvs, ((0, 0), (0, 1)))[mesh.triangles]) * PAGE ** 2, 1e-9)


def _spread(work, *arrays) -> np.ndarray:
    """work done over long arrays in stretches, side by side."""
    cuts = range(0, len(arrays[0]), 20_000)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        return np.concatenate(list(pool.map(lambda start: work(*(a[start:start + 20_000] for a in arrays)), cuts)))


def _paint(body: Body, skin: Mesh, p, n, area, base: Paint, markings: list[Marking], passes, shaded: float, seed: int) -> np.ndarray:
    colour, brush = _patches(body, p, n, base, markings)
    even = body.surface(COARSE)
    even.normals = body.normals(even.positions)
    tone = _form(skin, even, p, n)
    tone = lay(p, n, area, body.grain, tone, passes, seed)
    warm = lay(p, n, area, body.grain, np.zeros(len(p)), [Strokes(0.16, 0.05, 1.5, WARMTH)], seed + 1)
    colour = colour * (1 + brush * tone)[:, None] * (1 + (brush * warm)[:, None] * (1.0, 0.0, -1.4))
    colour = np.clip(colour, 0, 1)
    light = np.where(colour <= 0.04045, colour / 12.92, ((colour + 0.055) / 1.055) ** 2.4)
    # A shallow hollow is left to the light; only what is truly hidden is darkened, and warmly, as skin and hair are.
    dim = 1 - _open(even, p, n, shaded, seed)
    light = light * (1 - (dim * smooth(0.0, 0.42, dim))[:, None] * (0.92, 1.0, 1.05))
    return np.where(light <= 0.0031308, light * 12.92, 1.055 * np.maximum(light, 1e-9) ** (1 / 2.4) - 0.055)


def _patches(body: Body, p, n, base: Paint, markings: list[Marking]) -> tuple[np.ndarray, np.ndarray]:
    """The coat and markings at each point, and how strongly the brush shows there. An edge is frayed along the hair, and
    softened over about a texel."""
    way = _spread(body.grain, p)
    # Noise drawn out along the hair, so the edge ends in tongues of it.
    drawn = p - way * (np.einsum("ij,ij->i", p, way) * 0.85)[:, None]
    fray = way * (FRAY * (2.2 * (value3(drawn / 0.010 + 3.3) - 0.5) + 1.8 * (value3(drawn / 0.026 + 8.1) - 0.5)))[:, None]
    right = _unit(np.cross(n, (0.31, 0.22, 0.92)))
    over = np.cross(n, right)
    colour, brush = base(p), np.ones(len(p))
    for marking in markings:
        at = p + fray * marking.edge if marking.brush else p
        inside = np.zeros(len(p))
        for x, y in ((-0.0012, -0.0005), (0.0005, -0.0012), (0.0012, 0.0005), (-0.0005, 0.0012)):
            inside += _spread(marking.inside, at + right * x + over * y) > 0
        on = np.flatnonzero(inside)
        share = inside[on] / 4
        colour[on] += (marking.colour(p[on]) - colour[on]) * share[:, None]
        brush[on] += (marking.brush - brush[on]) * share
    return colour, brush


def _form(skin: Mesh, even: Mesh, p, n) -> np.ndarray:
    """How much lighter or darker the form alone is painted: below 0 in creases, above on ridges and toward the sky."""
    tone = SKYWARD * n[:, 1]
    for reach, dark, light in FORM:
        source = skin if reach < COARSE * 1.5 else even

        def bend(at, far, height, facing, some):
            weight = np.exp(far / (-0.5 * reach * reach)) * (facing > -0.2)
            hollow = (weight * height).sum(axis=1) / np.maximum(weight.sum(axis=1), 1e-9) / reach
            return np.where(hollow > 0, -dark, -light) * hollow
        tone += _gather(p, n, source, reach * 1.8, bend)
    return np.clip(tone, -0.38, 0.22)


def _open(even: Mesh, p, n, reach: float, seed: int) -> np.ndarray:
    """How much of the sky reaches each point: baked at the points of an even mesh of the body and blended between them."""
    bake([(even, np.zeros(3))], reach=reach, rays=64, strength=0.75, seed=seed)

    def blend(at, far, height, facing, some):
        weight = np.exp(far / (-COARSE * COARSE)) * np.maximum(facing, 0.001) ** 2
        # A tip too thin for the even mesh to have stands in the open.
        return (weight @ even.shade[some] + 1e-6) / (weight.sum(axis=1) + 1e-6)
    return _gather(p, n, even, COARSE * 3, blend)


def _gather(p, n, source: Mesh, reach: float, blend) -> np.ndarray:
    """At each point, blend of the source's points within reach (and some beyond): blend takes the points' indices, and for
    each pair the square of their distance, the source point's height over the skin here and how alike the two face, then
    the source points' indices. A few thousand points at a time, so it stays small in memory."""
    places, facings = source.positions.astype(np.float32), source.normals.astype(np.float32)
    here, up = p.astype(np.float32), n.astype(np.float32)
    from_, found = Cells(source.positions, reach), np.empty(len(p))

    def work(at):
        some = from_.around(p[at].mean(axis=0), 2)
        low, high = here[at].min(axis=0) - reach, here[at].max(axis=0) + reach
        some = some[np.all((places[some] > low) & (places[some] < high), axis=1)]
        q, r = places[some], here[at]
        far = np.maximum((r * r).sum(axis=1)[:, None] + (q * q).sum(axis=1) - 2 * r @ q.T, 0)
        height = up[at] @ q.T - (up[at] * r).sum(axis=1)[:, None]
        return at, blend(at, far, height, up[at] @ facings[some].T, some)
    pieces = [b[k:k + 2000] for b in Cells(p, reach).blocks() for k in range(0, len(b), 2000)]
    with ThreadPoolExecutor(6) as pool:
        for at, value in pool.map(work, pieces):
            found[at] = value
    return found
