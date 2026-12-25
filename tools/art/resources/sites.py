"""Sites: resources that are a place on the map rather than a crop, an ore or a creature.

- oil: a pit of black tar in a bank of dry, cracked earth, fat bubbles swelling and bursting on it; at sea the pit and
  its rocks are left out (ASHORE) and the oil spreads over the water as a slick;
- methane: steel-blue chunks of gas ice in the sea, bubbles coming up from the depths between them;
- thermal vent: a swell of dark basalt cracked into slabs, the cracks glowing and steam pouring out of them;
- fossils: the skeleton of a great reptile, ribs and skull, weathering out of dark rock;
- ancient temple: a stepped shrine going back to the wild, bushes on its ledges and columns fallen round it.

The bubbles and the steam move: they are the game's own effects (EFFECTS), not meshes.
They show the site as found: no derrick, pipes, string fences or tools, which belong to what is built there. Oil lies on
land and at sea, methane only at sea; the rest lie on land, the vent and the fossils on hills too, so whatever stands
there has a deep foot.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from .bodies import curve, loft, tube
from .foliage import at, bush, foliage, lit
from .geometry import Mesh, blob, box_uvs, chisel, cuboid, finish, merge, orient, turned
from .ground import Plot, surface
from .noise import fbm, periodic
from .sea import ball
from .textures import SIZE, _cracks, _grain, _image, _mix, _rgb
from .writer import Material, Part


def _smooth(low: float, high: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def boulder(size, seed: int, top: float, material: Material, name: str, cuts: int = 10, foot: float = 0.05) -> Part:
    """A chiselled rock whose top stands top above the ground, its foot sunk foot deeper than it is."""
    m = finish(chisel(blob(size, seed, subdivisions=4, lumps=0.25), seed + 1, cuts, 0.25, upward=0.3))
    m.positions[:, 1] += top - m.positions[:, 1].max()
    m.positions[m.positions[:, 1] < -0.01, 1] -= foot
    return Part(name, (0, 0, 0)).add(material, m)


# --- oil ----------------------------------------------------------------------------------------------------------

def tar_skin() -> Image.Image:
    """Tar: black, with a faint oily sheen in slow swirls."""
    n = periodic((SIZE, SIZE), 34, 1001) + 0.35 * periodic((SIZE, SIZE), 12, 1002)
    colour = 0.5 + 0.5 * np.cos(math.tau * (n[..., None] * 3 + np.array([0.0, 0.33, 0.67])))
    veil = _smooth(0.55, 0.85, periodic((SIZE, SIZE), 26, 1003))
    return _image(_mix(_rgb(0x100E0F)[None, None], 34 + colour * 46, veil * 0.6))


def dry_earth() -> Image.Image:
    """Dried-out brown earth, cracked into plates."""
    base = _mix(_rgb(0x94724E)[None, None], _rgb(0x6E5238)[None, None], periodic((SIZE, SIZE), 14, 1011))
    return _image(_mix(base, _rgb(0x38281C)[None, None], _cracks(1012, 9, 0.03) * 0.8) * _grain(1013, 0.12))


def pit_rock() -> Image.Image:
    """Grey-buff sandstone in soft bands."""
    base = _mix(_rgb(0xAEA08C)[None, None], _rgb(0x80766A)[None, None], periodic((SIZE, SIZE), 8, 1014, stretch=4))
    return _image(base * _grain(1015, 0.14))


TAR = Material("Tar", texture=tar_skin(), roughness=0.1, metallic=0.1, tile=0.6)
EARTH = Material("DryEarth", texture=dry_earth(), roughness=0.95, tile=0.36)
PIT_ROCK = Material("PitRock", texture=pit_rock(), roughness=0.9, tile=0.4)
# The bank is the pit's own outline, this much larger.
PIT, BANK = Plot(0.36, 0.3, 1020), 1.4


def oil() -> list[Part]:
    def bank(x, z):
        # From the pit's lip, highest just outside it, down to the ground at the bank's edge: low, broken and lumpy.
        out = (PIT.reach(x, z) - 1) / (BANK - 1)
        lumps = fbm(np.stack([x.ravel() * 9, z.ravel() * 9, 0 * x.ravel()], 1), 4).reshape(x.shape)
        clods = fbm(np.stack([x.ravel() * 34, z.ravel() * 34, 0 * x.ravel() + 5], 1), 3).reshape(x.shape)
        return 0.004 + (0.055 * np.clip(lumps * 2 - 0.5, 0.1, 1) + 0.022 * clods) * _smooth(-0.1, 0.05, out) * (1 - _smooth(0.05, 1.0, out)) ** 0.8

    def skin(x, z):
        # Slow folds, as thick tar lies, so its gloss breaks up.
        return 0.016 + 0.007 * folded(x, z) * (1 - _smooth(0.75, 1.0, PIT.reach(x, z)))

    def folded(x, z):
        warp = fbm(np.stack([x.ravel() * 5, z.ravel() * 5, 0 * x.ravel() + 3], 1), 2).reshape(x.shape)
        return np.sin(x * 26 + warp * 12) * np.cos(z * 17 + warp * 9)

    rim = Plot(PIT.half_x * BANK, PIT.half_z * BANK, PIT.seed)
    earth = surface(rim, bank, tile=EARTH.tile, step=0.013, skirt=0.04, keep=lambda x, z: PIT.reach(x, z) > 0.86)
    # Stained dark where the tar has lapped at it.
    earth.shade = 0.25 + 0.75 * _smooth(1.0, 1.24, PIT.reach(earth.positions[:, 0], earth.positions[:, 2]))
    tar = lit(surface(PIT, skin, tile=TAR.tile, step=0.011, skirt=0.0))
    rocks = [at(boulder(size, 1030 + 2 * k, top, PIT_ROCK, "rock"), x, z, f"nodecal_rock_{k}") for k, (x, z, size, top) in enumerate((
        (-0.38, -0.2, (0.14, 0.12, 0.11), 0.15), (-0.22, -0.35, (0.1, 0.09, 0.09), 0.1), (0.42, 0.13, (0.12, 0.1, 0.1), 0.12), (0.3, -0.31, (0.07, 0.06, 0.06), 0.06),
        (-0.3, 0.33, (0.08, 0.07, 0.07), 0.07)))]
    return [Part("contour_pit", (0, 0, 0)).add(EARTH, earth).add(TAR, tar), *rocks]


# --- methane ------------------------------------------------------------------------------------------------------

def hydrate() -> Image.Image:
    """Gas ice: steel blue, frosted paler in patches, with fine white cracks."""
    base = _mix(_rgb(0x7FA3BF)[None, None], _rgb(0x4C7393)[None, None], _smooth(0.35, 0.7, periodic((SIZE, SIZE), 13, 1041)))
    base = _mix(base, _rgb(0xC2D8E6)[None, None], _smooth(0.66, 0.8, periodic((SIZE, SIZE), 9, 1044)) * 0.8)
    return _image(_mix(base, _rgb(0xE4F0F6)[None, None], _cracks(1042, 9, 0.02) * 0.45) * _grain(1043, 0.06))


HYDRATE = Material("MethaneIce", texture=hydrate(), roughness=0.22, metallic=0.1, tile=0.3)


def methane() -> list[Part]:
    """Chunks of ice ring the middle, where the gas comes up."""
    chunks = []
    for k, (x, z, size, top) in enumerate(((-0.27, -0.16, (0.19, 0.16, 0.16), 0.17), (0.24, -0.25, (0.15, 0.13, 0.13), 0.12),
                                           (0.36, 0.11, (0.14, 0.12, 0.12), 0.1), (-0.3, 0.22, (0.13, 0.1, 0.11), 0.08),
                                           (0.08, 0.38, (0.11, 0.08, 0.09), 0.06))):
        chunk = boulder(size, 1060 + 2 * k, top, HYDRATE, "chunk", cuts=16, foot=0.0)
        for _, mesh in chunk.surfaces:
            mesh.shade = 0.7 + 0.3 * np.clip(mesh.positions[:, 1] / top, 0, 1)
        chunk.surfaces = [(m, box_uvs(mesh, HYDRATE.tile)) for m, mesh in chunk.surfaces]
        chunks.append(at(chunk, x, z, f"nodecal_chunk_{k}"))
    return chunks


# --- thermal vent -------------------------------------------------------------------------------------------------

def molten() -> Image.Image:
    """What glows in the cracks: orange, yellower in patches."""
    return _image(_mix(_rgb(0xF0601A)[None, None], _rgb(0xFFC040)[None, None], _smooth(0.4, 0.7, periodic((SIZE, SIZE), 16, 1081))))


def vent_rock() -> Image.Image:
    """Dark basalt, broadly mottled in warm and cool greys."""
    base = _mix(_rgb(0x6A6462)[None, None], _rgb(0x484648)[None, None], _smooth(0.3, 0.7, periodic((SIZE, SIZE), 18, 1084)))
    return _image(base * _grain(1086, 0.16))


EMBER = Material("VentEmber", texture=molten(), roughness=0.9, emissive=(0.5, 0.14, 0.02), tile=0.3)
VENT_ROCK = Material("VentRock", texture=vent_rock(), roughness=0.9, tile=0.4)


def _clip(poly: np.ndarray, normal: np.ndarray, limit: float) -> np.ndarray:
    """The part of a convex polygon where normal . p <= limit."""
    kept = []
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        da, db = a @ normal - limit, b @ normal - limit
        if da <= 0:
            kept.append(a)
        if da * db < 0:
            kept.append(a + (b - a) * da / (da - db))
    return np.array(kept).reshape(-1, 2)


def slab_of(outline: np.ndarray, high: float, tip, bevel: float) -> Mesh:
    """A slab of rock on a convex outline round the origin, high at its middle, its top leaning by tip, its edge
    broken down by bevel."""
    def ring(points, y):
        return np.stack([points[:, 0], np.broadcast_to(y, len(points)), points[:, 1]], 1)
    lean = outline @ np.asarray(tip)
    inner = outline * (1 - bevel / np.linalg.norm(outline, axis=1, keepdims=True))
    inner = inner * np.random.default_rng(len(outline) + int(abs(high) * 1e5)).uniform(0.86, 1.0, (len(inner), 1))
    rings = [ring(outline * 1.02, -0.06), ring(outline, high - bevel * 0.7 + lean), ring(inner, high + inner @ np.asarray(tip))]
    faces = []
    for low, top in zip(rings, rings[1:]):
        for k in range(len(outline)):
            n = (k + 1) % len(outline)
            faces += [(low[k], top[n], low[n]), (low[k], top[k], top[n])]
    middle = np.array([0.0, high + bevel * 0.15, 0.0])
    faces += [(rings[-1][k], middle, rings[-1][(k + 1) % len(outline)]) for k in range(len(outline))]
    # Every face has corners of its own, so the rock keeps its hard edges.
    p = np.array(faces).reshape(-1, 3)
    t = np.arange(len(p)).reshape(-1, 3)
    n = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    m = Mesh(p, t, np.repeat(n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12), 3, axis=0))
    m.shade = 0.55 + 0.45 * np.clip((p[:, 1] + 0.01) / max(high, 1e-6), 0, 1)
    return m


def thermal_vent() -> list[Part]:
    """A low dome of rock split into slabs (the cells round scattered points), higher toward the middle."""
    plot = Plot(0.42, 0.37, 1090)
    glow = surface(Plot(0.36, 0.31, 1090), lambda x, z: np.full(x.shape, 0.012), tile=0.3, step=0.014, skirt=0.03)
    parts = [Part("contour_cracks", (0, 0, 0)).add(EMBER, lit(glow))]
    rng = np.random.default_rng(1093)
    seeds = [np.array([math.cos(a), math.sin(a)]) * out * rng.uniform(0.75, 1.2) for ring, out, turn in ((5, 0.13, 0.5), (9, 0.33, 0.1))
             for a in (np.arange(ring) + rng.uniform(-0.38, 0.38, ring)) * math.tau / ring + turn]
    rim = plot.boundary(28)
    for k, seed in enumerate(seeds):
        cell = rim
        for other in seeds:
            if other is not seed:
                toward = (other - seed) / np.linalg.norm(other - seed)
                # Cracks gape in the middle and close toward the edge.
                gap = 0.022 - 0.03 * min(0.4, np.linalg.norm(seed + other) / 2)
                cell = _clip(cell, toward, (seed + other) / 2 @ toward - gap)
        middle = cell.mean(axis=0)
        out = np.linalg.norm(middle)
        high = 0.045 + 0.14 * max(0.0, 1 - out / 0.36) + rng.uniform(-0.01, 0.07)
        mesh = slab_of(cell - middle, high, -middle * 0.35 + rng.uniform(-0.3, 0.3, 2), 0.026)
        parts.append(Part(f"nodecal_slab_{k}", (float(middle[0]), 0.0, float(middle[1]))).add(VENT_ROCK, mesh))
    # Broken blocks tumbled round the edge.
    for k in range(9):
        a, r = k * 2.4 + 0.3, float(rng.uniform(0.035, 0.075))
        parts.append(at(boulder((r * 1.2, r, r), 1100 + 2 * k, r, VENT_ROCK, "rock"), math.cos(a) * 0.44, math.sin(a) * 0.4, f"nodecal_block_{k}"))
    return parts


# --- fossils ------------------------------------------------------------------------------------------------------

def bone_skin() -> Image.Image:
    """Old bone: warm cream, stained brown in patches, with hairline cracks."""
    base = _mix(_rgb(0xF6EBD0)[None, None], _rgb(0xD8BE92)[None, None], _smooth(0.45, 0.8, periodic((SIZE, SIZE), 12, 1121)))
    return _image(_mix(base, _rgb(0x8E6E48)[None, None], _cracks(1122, 12, 0.02) * 0.6) * _grain(1123, 0.08))


def matrix_rock() -> Image.Image:
    """The rock the bones lie in: bedded red-brown mudstone, much darker than they are."""
    y = np.arange(SIZE)[:, None] / SIZE + 0.05 * periodic((SIZE, SIZE), 20, 1131)
    bands = 0.5 + 0.5 * np.sin(y * math.tau * 5)
    base = _mix(_rgb(0x9C7450)[None, None], _rgb(0x785038)[None, None], bands * 0.7)
    base = _mix(base, _rgb(0xC08A58)[None, None], _smooth(0.6, 0.8, periodic((SIZE, SIZE), 9, 1132)) * 0.6)
    return _image(base * (1 - 0.35 * _cracks(1133, 16, 0.025))[..., None] * _grain(1134, 0.16))


BONE = Material("FossilBone", texture=bone_skin(), roughness=0.7, emissive=(0.04, 0.035, 0.025), tile=0.2)
SOCKET = Material("FossilSocket", colour=(0.09, 0.05, 0.03), roughness=1.0)
MATRIX = Material("Mudstone", texture=matrix_rock(), roughness=0.95, tile=0.34)


def skull(s: float) -> list[tuple[Material, Mesh]]:
    """The skull of a great meat-eater, s long, its snout toward +X and its jaw on the ground, mouth open."""
    upper = loft([(0.5 * s, 0.26 * s, 0), (0.3 * s, 0.33 * s, 0), (0.05 * s, 0.4 * s, 0), (-0.2 * s, 0.47 * s, 0), (-0.42 * s, 0.42 * s, 0)],
                 np.array([0.1, 0.13, 0.15, 0.22, 0.13]) * s, np.array([0.08, 0.12, 0.15, 0.19, 0.13]) * s, rows=30, sides=20, blunt=0.1)
    jaw = loft([(0.44 * s, 0.03 * s, 0), (0.2 * s, 0.05 * s, 0), (-0.1 * s, 0.1 * s, 0), (-0.36 * s, 0.24 * s, 0)],
               np.array([0.08, 0.1, 0.13, 0.11]) * s, np.array([0.04, 0.05, 0.06, 0.07]) * s, rows=22, sides=16, blunt=0.1)
    bones, dark = [upper, jaw], []
    for side in (1, -1):
        dark.append(ball(0.085 * s, (-0.19 * s, 0.53 * s, side * 0.17 * s), (1.0, 1.0, 0.7)))
        dark.append(ball(0.075 * s, (0.06 * s, 0.42 * s, side * 0.125 * s), (1.5, 0.9, 0.55)))
        dark.append(ball(0.03 * s, (0.42 * s, 0.33 * s, side * 0.075 * s), (1.3, 0.9, 0.8)))
        # A brow ridge over each eye.
        bones.append(tube([(-0.08 * s, 0.6 * s, side * 0.13 * s), (-0.2 * s, 0.655 * s, side * 0.16 * s), (-0.32 * s, 0.6 * s, side * 0.13 * s)],
                          np.array([0.02, 0.045, 0.02]) * s))
        for k in range(7):
            x, long = (0.44 - 0.085 * k) * s, (0.12 - 0.008 * abs(k - 2)) * s
            y, wide = (0.21 + 0.018 * k) * s, (0.085 + 0.007 * k) * s
            tooth = turned([(0.0, 0.0), (0.017 * s, long * 0.5), (0.024 * s, long)], 7)
            bones.append(tooth.transformed(np.eye(3), (x, y - long * 0.8, side * wide)))
            if k < 6:
                bones.append(tooth.transformed(np.diag([0.8, -0.7, 0.8]), (x - 0.03 * s, 0.075 * s + 0.012 * s * k + long * 0.6, side * wide * 0.9)))
    return [(BONE, box_uvs(merge(bones), BONE.tile)), (SOCKET, lit(merge(dark)))]


# The skeleton is laid out at full size below and shown at this share of it, leaving open ground round it.
FOSSIL_SIZE = 0.64


def fossils() -> list[Part]:
    """The skeleton lies along X, head to the right and turned to the camera, sunk to its lower ribs in the rock."""
    slab = Plot(0.52, 0.36, 1141)
    # Hummocky, highest along the backbone.
    rock = surface(slab, lambda x, z: 0.004 + (0.03 * fbm(np.stack([x.ravel() * 9, z.ravel() * 9, 0 * x.ravel()], 1), 3).reshape(x.shape)
                                               + 0.02 * np.exp(-(z / 0.12) ** 2)) * np.clip((1 - slab.reach(x, z)) / 0.14, 0, 1) ** 0.6,
                   tile=MATRIX.tile, step=0.013, skirt=0.03)
    backbone = np.array([(0.27, 0.15, -0.02), (0.16, 0.2, -0.05), (0.02, 0.225, -0.07), (-0.12, 0.2, -0.07), (-0.25, 0.13, -0.04),
                         (-0.36, 0.065, 0.02), (-0.44, 0.03, 0.09), (-0.49, 0.015, 0.16)])
    line = curve(backbone, 26)
    bones = []
    for k, p in enumerate(line):
        t = k / 25
        r = 0.026 * (1 - 0.62 * max(0.0, t - 0.35) / 0.65)
        bones.append(ball(r, p, (0.95, 1.0, 1.15)))
        if t < 0.75:
            bones.append(tube([p, p + (-0.012, r * 2.3, 0)], [r * 0.5, r * 0.22], rows=6, sides=7))
    # Ribs arch out from the backbone and down into the rock.
    for k in range(8):
        p = line[2 + 2 * k]
        big = math.sin(math.pi * (0.22 + 0.7 * k / 7))
        for side in (1, -1):
            wide = 0.155 * big
            bones.append(tube([p, p + (-0.005, -0.005, side * wide * 0.75), p + (-0.018, -p[1] * 0.5, side * wide * 1.12),
                               (p[0] - 0.01, -0.05, p[2] + side * wide * 0.8)], [0.012, 0.0135, 0.012, 0.009], rows=16, sides=8))
    # A thigh and shin on the near side, folded, with its foot in the rock.
    hip, knee, heel = np.array([-0.2, 0.13, 0.03]), np.array([-0.1, 0.08, 0.17]), np.array([-0.25, 0.03, 0.22])
    bones += [tube([hip, (hip + knee) / 2 + (0, 0.012, 0), knee], [0.026, 0.016, 0.026]), tube([knee, (knee + heel) / 2, heel], [0.022, 0.013, 0.02])]
    bones += [ball(0.028, hip), ball(0.026, knee), ball(0.02, heel)]
    bones += [tube([heel, heel + (-0.05 + 0.03 * k, -0.005, 0.045 + 0.012 * k)], [0.012, 0.005], rows=6, sides=7) for k in range(3)]
    c, s = math.cos(-0.45), math.sin(-0.45)
    turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    head = Part("skull", (0, 0, 0))
    for material, mesh in skull(0.27):
        head.add(material, mesh.transformed(turn, (0, 0.012, 0)))
    parts = [Part("contour_rock", (0, 0, 0)).add(MATRIX, lit(rock)),
            at(Part("skeleton", (0, 0, 0)).add(BONE, box_uvs(merge(bones), BONE.tile)), 0, 0, "nodecal_skeleton"),
            at(head, 0.38, 0.05, "nodecal_skull"),
            at(boulder((0.12, 0.09, 0.08), 1150, 0.09, MATRIX, "rock"), 0.12, -0.27, "nodecal_rock_a"),
            at(boulder((0.08, 0.07, 0.07), 1152, 0.06, MATRIX, "rock"), -0.38, -0.17, "nodecal_rock_b"),
            at(boulder((0.07, 0.05, 0.05), 1154, 0.04, MATRIX, "rock"), 0.13, 0.28, "nodecal_rock_c")]
    for part in parts:
        part.offset = tuple(v * FOSSIL_SIZE for v in part.offset)
        for _, mesh in part.surfaces:
            mesh.positions = mesh.positions * FOSSIL_SIZE
    return parts


# --- ancient temple -----------------------------------------------------------------------------------------------

def masonry() -> Image.Image:
    """Courses of worn, fitted blocks, honey-grey, with dark joints, lichen and damp stains."""
    v, u = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    rows, columns = 4, 3
    row = np.floor(v * rows)
    across = u * columns + 0.5 * (row % 2)
    edge = np.minimum(np.minimum(across % 1, 1 - across % 1) / columns, np.minimum(v * rows % 1, 1 - v * rows % 1) / rows)
    tone = np.random.default_rng(1161).uniform(0, 1, (rows, columns))[row.astype(int), np.floor(across).astype(int) % columns]
    base = _mix(_rgb(0xE6D2A2)[None, None], _rgb(0xBCA67A)[None, None], tone)
    base = _mix(base, _rgb(0x7E8A4C)[None, None], _smooth(0.6, 0.78, periodic((SIZE, SIZE), 11, 1162)) * 0.65)
    joint = 1 - _smooth(0.004, 0.018, edge + 0.008 * (periodic((SIZE, SIZE), 5, 1163) - 0.5))
    return _image(_mix(base, _rgb(0x4A4030)[None, None], joint * 0.8) * _grain(1164, 0.18))


def weathered_slab() -> Image.Image:
    """The pale stone of ledges, steps and columns, with moss spreading over it in soft-edged patches."""
    base = _mix(_rgb(0xE4D6B2)[None, None], _rgb(0xBCA880)[None, None], periodic((SIZE, SIZE), 10, 1165))
    moss = periodic((SIZE, SIZE), 24, 1166) + 0.25 * (periodic((SIZE, SIZE), 3, 1167) - 0.5)
    base = _mix(base, _rgb(0x6E8C34)[None, None], _smooth(0.62, 0.74, moss) * 0.85)
    return _image(_mix(base, _rgb(0x4E7026)[None, None], _smooth(0.76, 0.9, moss) * 0.8) * _grain(1168, 0.16))


STONE = Material("TempleStone", texture=masonry(), roughness=0.9, tile=0.2)
CARVED = Material("TempleCarved", texture=weathered_slab(), roughness=0.85, tile=0.42)
DOORWAY = Material("TempleDoorway", colour=(0.02, 0.017, 0.015), roughness=1.0)
VINE_GREEN = (0x2F6A2A, 0x458A34, 0x68AC42, 0x9CCB5E)


def slab(x0, x1, y0, y1, z0, z1) -> Mesh:
    m = cuboid(((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2))
    return m.transformed(np.eye(3), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def column(r: float, height: float, whole: bool) -> Mesh:
    """A fluted column on a round base, with a capital when whole and broken off aslant when not."""
    shaft = turned([(r * 1.45, -0.03), (r * 1.45, r * 0.5), (r * 1.05, r * 0.62), (r, height * 0.5), (r * 0.92, height), (0.0, height)], 24)
    p = shaft.positions
    a = np.arctan2(p[:, 2], p[:, 0])
    on = (p[:, 1] > r * 0.6) & (np.hypot(p[:, 0], p[:, 2]) > r * 0.5)
    p[on, 0] *= 1 + 0.05 * np.cos(a[on] * 12)
    p[on, 2] *= 1 + 0.05 * np.cos(a[on] * 12)
    if not whole:
        top = p[:, 1] > height * 0.9
        p[top, 1] += p[top, 0] * 0.9
        return finish(Mesh(p, shaft.triangles))
    capital = slab(-r * 1.4, r * 1.4, height, height + r * 0.7, -r * 1.4, r * 1.4)
    return merge([finish(Mesh(p, shaft.triangles)), capital])


def ancienttemple() -> list[Part]:
    walls, trim, dark = [], [], []
    tiers, base, rise = 4, 0.27, 0.07
    halves = [base * (1 - 0.2 * k) for k in range(tiers)]
    for k, half in enumerate(halves):
        y0, y1 = rise * k, rise * (k + 1)
        walls.append(slab(-half, half, y0 - (0.06 if k == 0 else 0), y1 - 0.012, -half, half))
        trim.append(slab(-half - 0.009, half + 0.009, y1 - 0.014, y1, -half - 0.009, half + 0.009))
    top = rise * tiers
    # The stair up the front, between two low walls.
    steps = 14
    run = base + 0.075
    for k in range(steps):
        t0 = k / steps
        z0 = run - (run - halves[-1] + 0.02) * (k + 1) / steps
        trim.append(slab(-0.055, 0.055, -0.03, top * (k + 1) / steps, z0, run - (run - halves[-1] + 0.02) * t0))
    for side in (1, -1):
        for k in range(tiers):
            z1 = halves[k] + 0.07 * (1 if k == 0 else 0.8)
            walls.append(slab(side * 0.055 - (0.024 if side < 0 else 0), side * 0.055 + (0.024 if side > 0 else 0), -0.03, rise * (k + 1) + 0.012,
                              halves[-1] - 0.02, z1))
    # The shrine on top: a dark doorway, a heavy lintel, a roof and a broken crest.
    h = 0.082
    walls.append(slab(-h, h, top, top + 0.085, -h * 0.95, h * 0.75))
    dark.append(slab(-0.028, 0.028, top, top + 0.06, h * 0.7, h * 0.75 + 0.003))
    trim += [slab(-0.042, -0.028, top, top + 0.066, h * 0.7, h * 0.75 + 0.012), slab(0.028, 0.042, top, top + 0.066, h * 0.7, h * 0.75 + 0.012),
             slab(-0.05, 0.05, top + 0.06, top + 0.074, h * 0.7, h * 0.75 + 0.014),
             slab(-h - 0.014, h + 0.014, top + 0.083, top + 0.1, -h * 0.95 - 0.014, h * 0.75 + 0.014)]
    for x0, x1, high in ((-0.06, -0.025, 0.05), (-0.022, 0.02, 0.065), (0.024, 0.05, 0.028)):
        walls.append(slab(x0, x1, top + 0.1, top + 0.1 + high, -0.03, 0.008))
    # Shaded by hand, each wall darker toward its foot: the occlusion bake blackens walls behind ledges this narrow.
    wall, ledge = box_uvs(merge(walls), STONE.tile), box_uvs(merge(trim), CARVED.tile)
    wall.shade = 0.68 + 0.32 * np.clip((wall.positions[:, 1] % rise) / rise * 1.3, 0, 1)
    temple = (Part("temple", (0, 0, 0)).add(STONE, wall).add(CARVED, lit(ledge)).add(DOORWAY, lit(merge(dark))))
    # Bushes rooted on the ledges and at the foot.
    greens = []
    for k, (x, y, z, high, wide) in enumerate(((-0.21, rise, 0.19, 0.07, 0.1), (0.2, rise * 2, -0.02, 0.06, 0.085), (-0.13, rise * 3, -0.1, 0.06, 0.08),
                                               (0.27, 0.0, 0.25, 0.09, 0.14), (-0.31, 0.0, -0.05, 0.08, 0.12), (0.06, top + 0.1, -0.05, 0.05, 0.07))):
        greens.append(bush(1180 + k, high, wide, 1).transformed(np.eye(3), (x, y - 0.006, z)))
    temple.add(foliage("TempleVines", VINE_GREEN), lit(merge(greens)))
    parts = [at(temple, 0, -0.06, "temple")]
    for k, (x, z, high, whole) in enumerate(((-0.2, 0.36, 0.17, True), (0.17, 0.38, 0.1, False), (-0.4, 0.2, 0.07, False))):
        parts.append(at(Part("column", (0, 0, 0)).add(CARVED, box_uvs(column(0.026, high, whole), CARVED.tile)), x, z, f"column_{k}"))
    # One lies where it fell, in two drums.
    drums = []
    for z, long in ((0.0, 0.1), (0.13, 0.07)):
        drum = turned([(0.0, 0.0), (0.026, 0.0), (0.025, long), (0.0, long)], 20)
        drums.append(finish(orient(drum, (0.15, 0, 1))).transformed(np.eye(3), (z * 0.2, 0.024, z)))
    parts.append(at(Part("drums", (0, 0, 0)).add(CARVED, box_uvs(merge(drums), CARVED.tile)), 0.41, 0.05, "fallen_column"))
    return parts


# Trees would hide a low site or crowd a tall one.
CLEARINGS = {"oil": 0.56, "thermal_vent": 0.56, "ancienttemple": 0.57}

# Parts drawn on land only; a contoured part always is.
ASHORE = {"oil": ",".join(f"nodecal_rock_{k}" for k in range(5))}

# The game's moving effects (ImprovementRenderer.Effects.cs), each at a place in the model, in its units.
EFFECTS = {
    "oil": [{"kind": "tar", "at": [0, 0.014, 0], "radius": 0.23, "height": 0.23, "where": "land"},
            {"kind": "slick", "at": [0, 0.005, 0], "radius": 0.56, "height": 1, "where": "sea"},
            {"kind": "tar", "at": [0, 0.005, 0], "radius": 0.24, "height": 0.24, "where": "sea"}],
    "methane": [{"kind": "bubbles", "at": [0.02, 0, 0.02], "radius": 0.27, "height": 0.3}],
    "thermal_vent": [{"kind": "steam", "at": [0, 0.06, 0], "radius": 0.17, "height": 0.6, "thin": 0.93},
                     {"kind": "steam", "at": [0.24, 0.03, 0.1], "radius": 0.09, "height": 0.34, "thin": 0.92},
                     {"kind": "steam", "at": [-0.22, 0.03, 0.14], "radius": 0.08, "height": 0.28, "thin": 0.92}],
}

MODELS = {
    "oil": oil,
    "methane": methane,
    "thermal_vent": thermal_vent,
    "fossils": fossils,
    "ancienttemple": ancienttemple,
}
