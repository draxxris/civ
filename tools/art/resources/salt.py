"""Salt, after its concept in docs/resource-concepts/salt/ (ridges-ref.jpg, and the left column of muse2): three low ridges of pink salt
crystals in a loose arc, sunk in a white crust strewn with pink grains.

The crust is not a mesh with a thickness but paint on the ground: a flat "cover_salt" patch, which the game drapes over the terrain
(ImprovementRenderer.Covers.cs) and paints with crust(), a picture as large as the model. Its alpha gives the crust its broken, thinning
edge, and the ridges' contact shadows are painted into it, since it knows where they stand.

The crystals are cut and painted by the rock generator (tools/art/rockgen) in the salt of the salt quarry, so the two are one stone."""
from __future__ import annotations

import math
from functools import cache

import numpy as np
from PIL import Image, ImageDraw

from rockgen import bake, materials, noise
from rockgen.solid import Piece, Solid, faces, unit

from .geometry import Mesh
from .writer import Material, Part

STONE = materials.MATERIALS["salt"]
GLOW = (0.045, 0.02, 0.024)  # light comes through salt, so its shaded side is not dull
PAGE = 512  # the crystals' page
SIZE, HALF = 1024, 0.56  # the crust's picture: texels, and how far it reaches either way from the origin (authored units)
OUTER = 0.535  # how far the crust's outline reaches

# Where things lie in the concept, in its pixels (x to the right, y toward the camera on the ground), seen from about 48 degrees up .
MIDDLE, FORESHORTENED = (478, 425), 0.74
SHORE = [(150, 292), (228, 325), (205, 365), (130, 385), (150, 412), (62, 436), (100, 455), (52, 494), (97, 535), (98, 580), (136, 596), (188, 582), (240, 622),
         (335, 644), (296, 602), (308, 575), (268, 545), (325, 520), (388, 494), (442, 535), (482, 590), (424, 624), (408, 664), (500, 655), (612, 634),
         (566, 572), (622, 540), (720, 540), (800, 528), (792, 488), (768, 440), (782, 392), (850, 412), (905, 424), (850, 384), (742, 350), (662, 300),
         (652, 284), (720, 268), (704, 214), (655, 182), (590, 186), (632, 216), (598, 250), (520, 235), (442, 186), (390, 182), (330, 196), (262, 214), (212, 240)]
ISLAND = [(762, 322), (822, 302), (856, 312), (832, 336), (866, 380), (802, 346)]
# The crystals of each ridge: where its foot stands, half its width, and how far it leans (degrees).
RIDGES = ([(238, 236, 37, 16), (281, 249, 34, 30), (327, 243, 40, 22), (369, 262, 35, 14)],
          [(338, 368, 41, 24), (383, 347, 37, 14), (429, 331, 39, 28), (481, 327, 42, 18), (529, 349, 40, 32)],
          [(571, 440, 41, 26), (622, 424, 46, 36), (675, 450, 43, 20), (716, 484, 41, 30)])


def _seen(points) -> np.ndarray:
    """Places of the concept as they lie on the ground, still in its pixels."""
    return (np.asarray(points, float) - MIDDLE) / (1, FORESHORTENED)


SCALE = OUTER / float(np.hypot(*_seen(SHORE).T).max())  # authored units to a pixel


def _ground(points) -> np.ndarray:
    """Places of the concept as (x, z) on the ground, authored units."""
    return _seen(points) * SCALE


def crystal(rng, half: float, lean: float) -> Piece:
    """A block of salt half its width across, z up, its foot at the origin: a cube grown a little askew, with two or three of its upper corners broken
    off flat and a narrow bevel along its edges. lean is how far it leans off the upright, in degrees."""
    turn, way, lean = rng.uniform(0, math.pi / 2), rng.uniform(0, math.tau), math.radians(lean)
    c, s = math.cos(turn), math.sin(turn)
    axis = np.array([math.cos(way), math.sin(way), 0.0])
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    turned = (np.eye(3) + math.sin(lean) * k + (1 - math.cos(lean)) * k @ k) @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    skew = turned + rng.normal(0, 0.055, (3, 3))  # not quite square
    reach = half * rng.uniform(0.86, 1.1, 3)
    normals, far = np.vstack([skew.T, -skew.T]), np.concatenate([reach, reach])
    piece = Piece(normals, far)
    corners = np.unique(np.round(np.vstack([f.corners for f in faces(piece, 0)]), 9), axis=0)
    upper = corners[np.argsort(-corners[:, 2])[:4]]
    for corner in upper[rng.permutation(4)[:rng.integers(2, 4)]]:
        n = unit(corner + rng.normal(0, 0.18 * half, 3))
        piece = Piece(np.vstack([piece.normals, n]), np.append(piece.far, n @ corner - half * rng.uniform(0.28, 0.62)))
    piece = _bevelled(rng, piece, 0.05 * half)
    raised = half * rng.uniform(0.38, 0.6)
    return Piece(np.vstack([piece.normals, (0, 0, -1)]), np.append(piece.far + piece.normals[:, 2] * raised, 0.35 * half), len(piece.far),
                 np.append(piece.bevel, False))


def _bevelled(rng, piece: Piece, depth: float) -> Piece:
    """The piece with a flat, narrow bevel along each edge."""
    edges: dict = {}
    for face in faces(piece, 0):
        for a, b in zip(face.corners, np.roll(face.corners, -1, axis=0)):
            key = tuple(sorted((tuple(np.round(a, 5) + 0.0), tuple(np.round(b, 5) + 0.0))))
            edges.setdefault(key, []).append((face.plane, (a + b) / 2))
    normals, far = list(piece.normals), list(piece.far)
    for pair in edges.values():
        if len(pair) == 2 and piece.normals[pair[0][0]] @ piece.normals[pair[1][0]] < 0.95:
            n = unit(piece.normals[pair[0][0]] + piece.normals[pair[1][0]])
            normals.append(n)
            far.append(n @ pair[0][1] - depth * rng.uniform(0.7, 1.3))
    return Piece(np.array(normals), np.array(far), -1, np.arange(len(far)) >= len(piece.far))


def _moved(piece: Piece, x: float, z: float) -> Piece:
    return Piece(piece.normals, piece.far + piece.normals @ np.array([x, -z, 0.0]), piece.floor, piece.bevel)


def _near_ridges(p: np.ndarray) -> np.ndarray:
    """How far each (x, z) lies outside the nearest crystal's foot (negative within it)."""
    feet = np.vstack([np.column_stack([_ground([c[:2] for c in ridge]), [c[2] * SCALE for c in ridge]]) for ridge in RIDGES])
    return np.min([np.hypot(p[..., 0] - x, p[..., 1] - z) - r * 1.05 for x, z, r in feet], axis=0)


# The larger chips, that stand up from the crust: how many, and half how wide they are.
CHIPS, CHIP = 18, (0.0065, 0.0135)


@cache
def _chips() -> list[tuple[float, float, float]]:
    """Where the larger chips lie, and half their width: most of them close by the ridges."""
    rng, found = np.random.default_rng(3107), []
    while len(found) < CHIPS:
        at, half = rng.uniform(-HALF, HALF, 2), CHIP[0] + (CHIP[1] - CHIP[0]) * rng.random() ** 2
        off = float(_near_ridges(at))
        if off < half * 1.4 or _inside(at[None])[0] < 0.03 or rng.random() > math.exp(-off / 0.055):
            continue
        if all(math.hypot(at[0] - x, at[1] - z) > 2.2 * (half + r) for x, z, r in found):
            found.append((float(at[0]), float(at[1]), float(half)))
    return found


def salt() -> list[Part]:
    rng = np.random.default_rng(3101)
    grown = 1 / (2 * 40 * SCALE)  # the generator's rocks are about one unit wide: here, one crystal is
    solids, places = [], []
    for ridge in RIDGES:
        feet = _ground([c[:2] for c in ridge])
        middle = feet.mean(axis=0)
        places.append(middle)
        solids.append(Solid([_moved(crystal(rng, half * SCALE * grown, lean), *((foot - middle) * grown)) for foot, (_, _, half, lean) in zip(feet, ridge)],
                            seed=len(solids) + 5, columns=len(ridge)))
    for x, z, half in _chips():
        places.append(np.array([x, z]))
        solids.append(Solid([crystal(rng, half * grown, rng.uniform(5, 40))], seed=len(solids) + 5))
    maps = bake.bake(solids, PAGE)
    colour = materials.paint(maps, STONE, 1, [0.0] * len(solids), [0.05] * len(RIDGES) + [0.0] * CHIPS)
    skin = Material("Salt", texture=Image.fromarray((np.clip(colour[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)), roughness=0.65, emissive=GLOW)
    meshes = [_stood(corners, uv, triangles, 1 / grown) for corners, uv, triangles in maps.meshes]
    # A ridge is a "ground" part, which leans with the crust it stands in and keeps its shape. The chips are a "contour" part, bent over the ground, or
    # those far from its middle would float or sink. Neither leaves a patch of brown earth on the salt.
    ridges = [Part(f"ground_ridge_{name}", (x, 0, z)).add(skin, mesh) for name, mesh, (x, z) in zip("abc", meshes, places)]
    chips = Part("contour_chips", (0.0, 0, 0.0))
    for mesh, (x, z) in zip(meshes[len(RIDGES):], places[len(RIDGES):]):
        mesh.positions = mesh.positions + (x, 0, z)
        chips.add(skin, mesh)
    return [Part("cover_salt", (0.0, 0, 0.0)).add(Material("SaltCrust"), _patch()), *ridges, chips]


def _stood(corners, uv, triangles, size: float) -> Mesh:
    """A rock of the generator (z up, flat faces) as a mesh of the model."""
    p = np.stack([corners[:, 0], corners[:, 2], -corners[:, 1]], axis=1) * size
    normals = np.zeros_like(p)
    across = unit(np.cross(p[triangles[:, 1]] - p[triangles[:, 0]], p[triangles[:, 2]] - p[triangles[:, 0]]))
    for k in range(3):
        normals[triangles[:, k]] = across
    # The foot is darker, where the crust hides the sky from it.
    shade = 0.74 + 0.26 * noise.smoothstep(-0.004, 0.036, p[:, 1])
    return Mesh(p, triangles, normals, np.column_stack([uv[:, 0], 1 - uv[:, 1]]), shade)


# --- the crust ----------------------------------------------------------------------------------------------------------------------

STEP = 0.04  # the patch's grid, fine enough to follow the ground
FARTHEST = 0.57  # no resource reaches farther from its tile's middle (BonusSpot.OpenReach)
WHITE, HOLLOW = np.array([0.985, 0.96, 0.95]), np.array([0.885, 0.845, 0.865])
BLUSH = np.array([0.96, 0.69, 0.705])
SHADOW = np.array([0.7, 0.5, 0.56])
GRAINS = 2600
GRAIN = np.array([0.9, 0.52, 0.55])  # a stronger pink than the crystals', to show from afar


def _polygon_depth(p: np.ndarray, polygon: np.ndarray) -> np.ndarray:
    """How far inside a polygon each (x, z) lies, negative outside."""
    best, inside = np.full(len(p), np.inf), np.zeros(len(p), bool)
    for a, b in zip(polygon, np.roll(polygon, -1, axis=0)):
        along = b - a
        t = np.clip(((p - a) @ along) / (along @ along), 0, 1)
        best = np.minimum(best, np.hypot(*(p - a - t[:, None] * along).T))
        if a[1] != b[1]:
            inside ^= ((p[:, 1] < a[1]) != (p[:, 1] < b[1])) & (p[:, 0] < a[0] + (p[:, 1] - a[1]) / (b[1] - a[1]) * along[0])
    return np.where(inside, best, -best)


def _inside(p: np.ndarray) -> np.ndarray:
    """How far inside the crust's smooth outline each (x, z) lies."""
    return np.maximum(_polygon_depth(p, _ground(SHORE)), _polygon_depth(p, _ground(ISLAND)))


def _fbm(p: np.ndarray, size: float, octaves: int, seed: int, stretch: float = 1.0) -> np.ndarray:
    """The generator's noise over the ground, stretched along a slant."""
    c, s = math.cos(0.5), math.sin(0.5)
    return noise.fbm(np.column_stack([(p[:, 0] * c + p[:, 1] * s) / stretch, p[:, 1] * c - p[:, 0] * s, np.full(len(p), 0.37)]), size, octaves, seed)


def _coverage(p: np.ndarray) -> np.ndarray:
    """How fully the crust covers the ground at each (x, z), 0 to 1: whole in the middle, broken and thin toward its edge."""
    bent = p + 0.016 * np.column_stack([_fbm(p, 0.11, 3, 11), _fbm(p, 0.11, 3, 12)])
    depth = _inside(bent) + 0.01 + 0.026 * _fbm(p, 0.05, 4, 13, 2.2) + 0.012 * _fbm(p, 0.012, 2, 14, 1.8)
    thin = noise.smoothstep(-0.004, 0.036, depth)
    broken = noise.smoothstep(-0.55, 0.15, _fbm(p, 0.03, 3, 15, 2.0) + 2.4 * thin - 1.0)
    return np.clip(0.97 * thin ** 0.55 * broken, 0, 1)


def crust() -> Image.Image:
    """The crust from above, with the ground showing through its alpha: white salt in soft patches of light and shade, a blush of pink and a
    scatter of broken pink grains, thickest by the ridges, whose contact shadows lie on it."""
    axis = (np.arange(SIZE) + 0.5) / SIZE * 2 * HALF - HALF
    x, z = np.meshgrid(axis, axis)
    p = np.column_stack([x.ravel(), z.ravel()])
    alpha = _coverage(p)
    off = _near_ridges(p)
    patches = noise.smoothstep(-0.12, 0.12, _fbm(p, 0.16, 2, 21, 1.6)) * 0.55 + 0.45 * noise.smoothstep(-0.1, 0.1, _fbm(p, 0.06, 2, 22, 1.4))
    colour = WHITE + (HOLLOW - WHITE) * (0.55 * patches)[:, None]
    blush = np.exp(-np.maximum(off, 0) / 0.05) * 0.55 + 0.6 * noise.smoothstep(-0.05, 0.45, _fbm(p, 0.1, 3, 23, 2.0))
    colour += (BLUSH - colour) * np.clip(blush, 0, 0.75)[:, None]
    picture = Image.fromarray((np.column_stack([colour, alpha]).reshape(SIZE, SIZE, 4) * 255 + 0.5).astype(np.uint8), "RGBA")
    picture = np.asarray(_strewn(picture), dtype=np.float64).reshape(-1, 4) / 255
    # The dark of the crevice at a ridge's foot, and a softer shade about it; the same, smaller, under the chips.
    dark = 0.62 * np.exp(-np.maximum(off, 0) / 0.009) + 0.3 * np.exp(-np.maximum(off, 0) / 0.035)
    for cx, cz, half in _chips():
        dark = np.maximum(dark, 0.6 * np.exp(-np.maximum(np.hypot(p[:, 0] - cx, p[:, 1] - cz) - half, 0) / 0.006))
    picture[:, :3] *= 1 - dark[:, None] * (1 - SHADOW)
    return Image.fromarray((np.clip(picture, 0, 1).reshape(SIZE, SIZE, 4) * 255 + 0.5).astype(np.uint8), "RGBA")


def _strewn(picture: Image.Image) -> Image.Image:
    """The picture with the grains lying on it: angular chips from dust to pebbles, in drifts, each with a lit and a shaded face."""
    rng, over = np.random.default_rng(3111), 3
    sheet = Image.new("RGBA", (SIZE * over, SIZE * over), (0, 0, 0, 0))
    draw = ImageDraw.Draw(sheet)
    at = rng.uniform(-HALF, HALF, (GRAINS * 14, 2))
    off = _near_ridges(at)
    drift = noise.smoothstep(-0.25, 0.45, _fbm(at, 0.09, 3, 31, 1.5))
    likely = (np.exp(-np.maximum(off, 0) / 0.085) + 0.16) * (0.25 + 0.75 * drift) * (noise.smoothstep(-0.012, 0.03, _inside(at) + 0.02 * _fbm(at, 0.05, 2, 13)))
    chosen = at[(rng.random(len(at)) < likely) & (off > -0.01)][:GRAINS]
    pale = np.array(STONE.bands)
    for cx, cz in chosen:
        size = 0.0023 + 0.0105 * rng.random() ** 3.6
        corners = int(rng.integers(4, 7))
        turn, squash = rng.uniform(0, math.tau), rng.uniform(0.55, 0.95)
        around = turn + (np.arange(corners) + rng.uniform(-0.3, 0.3, corners)) * math.tau / corners
        shape = np.column_stack([np.cos(around), np.sin(around) * squash]) * (size * rng.uniform(0.75, 1.15, corners))[:, None]
        lean = rng.uniform(0, math.tau)
        shape = shape @ np.array([[math.cos(lean), -math.sin(lean)], [math.sin(lean), math.cos(lean)]]) + (cx, cz)
        dots = (shape + HALF) / (2 * HALF) * SIZE * over
        tone = GRAIN * rng.uniform(0.88, 1.04) + (pale - GRAIN) * rng.uniform(0, 0.4)
        fill = lambda c: tuple(int(255 * v) for v in np.clip(c, 0, 1)) + (255,)
        draw.polygon([tuple(d) for d in dots + size * 0.2 / HALF * SIZE * over], fill=fill(np.array([0.78, 0.6, 0.63])))  # its own small shadow
        draw.polygon([tuple(d) for d in dots], fill=fill(tone * 0.96))
        if size > 0.003:  # a face turned to the light
            heart = dots.mean(axis=0) + rng.normal(0, 0.12, 2) * size / HALF * SIZE
            lit = int(rng.integers(corners))
            draw.polygon([tuple(heart), *(tuple(dots[(lit + k) % corners]) for k in range(3))], fill=fill(tone + (1 - tone) * 0.3))
    small = np.asarray(sheet, dtype=np.float64).reshape(SIZE, over, SIZE, over, 4) / 255
    lain = small[..., 3:].mean(axis=(1, 3))
    paint = (small[..., :3] * small[..., 3:]).sum(axis=(1, 3)) / np.maximum(small[..., 3:].sum(axis=(1, 3)), 1e-9)
    under = np.asarray(picture, dtype=np.float64) / 255
    alpha = lain + under[..., 3:] * (1 - lain)
    colour = (paint * lain + under[..., :3] * under[..., 3:] * (1 - lain)) / np.maximum(alpha, 1e-9)
    colour = np.where(alpha > 1e-3, colour, under[..., :3])  # clear texels keep the crust's colour, or a dark fringe would show from afar
    return Image.fromarray((np.concatenate([colour, alpha], axis=2) * 255 + 0.5).astype(np.uint8), "RGBA")


def _patch() -> Mesh:
    """The flat patch the crust is painted on: a grid of the cells that have any crust in them."""
    cells = math.ceil(2 * HALF / STEP)
    line = np.linspace(-HALF, HALF, cells + 1)
    x, z = np.meshgrid(line, line)
    points = np.column_stack([x.ravel(), z.ravel()])
    corner = (np.arange(cells)[:, None] * (cells + 1) + np.arange(cells)[None]).ravel()
    middle = points[corner] + HALF / cells
    corner = corner[_inside(middle) > -(STEP + 0.03)]
    quads = np.column_stack([corner, corner + cells + 1, corner + cells + 2, corner + 1])
    used, triangles = np.unique(np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]), return_inverse=True)
    at = points[used]
    at = at * np.minimum(1, FARTHEST / np.maximum(np.hypot(*at.T), 1e-9))[:, None]
    return Mesh(np.column_stack([at[:, 0], np.zeros(len(at)), at[:, 1]]), triangles.reshape(-1, 3), np.tile([0.0, 1.0, 0.0], (len(at), 1)),
                (at + HALF) / (2 * HALF), np.ones(len(at)))


MODELS = {"salt": salt}
# Pictures the game paints covers with (src/Ariel.Godot/Improvements/<name>.png), by the model they belong to.
COVERS = {"salt": {"salt": crust}}
