"""Crops drawn plant by plant rather than as a field of cards (crops.py), because what they bear is what tells them
apart: a few big plants, each with a few pieces far bigger than life, in plain colours.

- corn: three tall stalks with broad arching leaves, golden cobs high on them half out of their husks, and a tassel on top;
- cotton: three low plants of broad lobed leaves under huge open white bolls;
- coffee: three plants of broad dark leaves, a mound of dark red cherries at the heart of each;
- tobacco: one big plant of huge, dark leaves under a few very big pink trumpets;
- cannabis: three low plants of big seven-fingered leaves held open to the sky, a fat bud in each;
- dye: one big indigo plant crowned with spikes of blue-violet flowers;
- tea: three low plants of broad leaves with bright new shoots and big white flowers;
- potato: big potatoes half sunk in a thin patch of dark earth that bends over the ground;
- sugar: one clump of very thick, jointed canes arching outward, golden, green and purple, with a few blades at each tip.

Like every resource, they show what grows there before anyone works it: no rows, sacks or cut stalks.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from . import bodies
from .foliage import GOLDEN_ANGLE, at, lit
from .geometry import Mesh, blob, box_uvs, fewer, finish, merge, orient, turned
from .ground import Plot, surface
from .leaves import blade, leaf_skin, lobed, rosette
from .noise import fbm
from .textures import SIZE, _image, _mix, _rgb, potato_skin, soil
from .writer import Material, Part



def corn_kernels() -> Image.Image:
    """Golden kernels in soft rows round the cob, no more than a shade between a kernel and its joint."""
    v, u = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    row = np.floor(v * 14)
    joint = np.maximum(np.abs(np.cos(np.pi * (u * 12 + 0.5 * (row % 2)))) ** 8, np.abs(np.cos(np.pi * v * 14)) ** 8)
    return _image(_mix(_rgb(0xFFCE3A)[None, None], _rgb(0xD8921C)[None, None], joint * 0.4))


KERNELS = Material("CornKernels", texture=corn_kernels(), roughness=0.4, emissive=(0.08, 0.05, 0.0))
TASSEL = Material("CornTassel", colour=(0.86, 0.6, 0.2), roughness=0.9)
STALK = Material("CornStalk", colour=(0.26, 0.42, 0.1), roughness=0.8)
COTTON = Material("Cotton", colour=(0.96, 0.95, 0.92), roughness=1.0, emissive=(0.05, 0.05, 0.05))
BOLL = Material("CottonBoll", colour=(0.3, 0.15, 0.06), roughness=0.9)
CHERRY = Material("CoffeeCherry", colour=(0.2, 0.008, 0.004), roughness=0.55)
CHERRY_RED = Material("CoffeeCherryRed", colour=(0.36, 0.014, 0.006), roughness=0.55)
CANE = Material("SugarCane", colour=(0.66, 0.6, 0.08), roughness=0.45)
CANE_PURPLE = Material("SugarCanePurple", colour=(0.27, 0.055, 0.13), roughness=0.45)
CANE_YOUNG = Material("SugarCaneYoung", colour=(0.36, 0.5, 0.08), roughness=0.45)
CANE_JOINT = Material("SugarCaneJoint", colour=(0.66, 0.5, 0.2), roughness=0.8)


def _ball(r: float, tall: float = 1.0, rows: int = 8, sides: int = 10) -> Mesh:
    """A smooth ball of radius r, tall times as high, centred on the origin."""
    return turned([(r * math.sin(a), -r * tall * math.cos(a)) for a in np.linspace(0, math.pi, fewer(rows, 4))], sides)


# --- corn -------------------------------------------------------------------------------------------------------

CORN_LEAF = leaf_skin("CornLeaf", 0x24521F, 0x3A6E26, 0x5A8C32, 0x9AB860, veins=1)
HUSK = leaf_skin("CornHusk", 0x4C7A2C, 0x6E9A3A, 0x9CBC58, 0xB8CC7C, veins=1)


def cob(length: float) -> list[tuple[Material, Mesh]]:
    """A plump cob along +Y from its foot, its lower half in husk leaves that open away from it."""
    r = length * 0.2
    ear = turned([(r * 0.6, 0.0), (r * 0.94, length * 0.2), (r, length * 0.42), (r * 0.92, length * 0.66),
                  (r * 0.66, length * 0.87), (r * 0.34, length * 0.97), (0.0, length)], 14)
    husk = []
    for k in range(5):
        a = math.tau * k / 5
        leaf = blade(length * (0.74 if k % 2 else 0.6), r * 1.9, a, 1.42, 0.8, fold=0.35, widest=0.4, rows=7)
        husk.append(lit(leaf).transformed(np.eye(3), (math.cos(a) * r * 0.85, -length * 0.05, math.sin(a) * r * 0.85)))
    return [(KERNELS, lit(ear)), (HUSK, merge(husk))]


def corn_plant(seed: int, height: float, cobs: int) -> Part:
    """A sturdy stalk with a few broad arching leaves, cobs high on it and a plain golden tassel on top."""
    rng = np.random.default_rng(seed)
    stalk = turned([(height * 0.04, -0.03), (height * 0.036, height * 0.4), (height * 0.022, height * 0.84),
                    (0.0, height * 0.87)], 8)
    turn = rng.uniform(-0.2, 0.2)
    leaves = []
    # Headings leave the two cobs clear, which stand to the left and right of the camera (+z, a quarter turn).
    for a, y, long, wide, rise, droop in ((0.1, 0.12, 0.6, 0.2, 0.75, 1.75), (3.1, 0.18, 0.6, 0.2, 0.8, 1.8), (1.57, 0.2, 0.52, 0.18, 0.8, 1.8),
                                          (-0.8, 0.38, 0.58, 0.19, 0.9, 1.8), (-2.3, 0.44, 0.56, 0.19, 0.9, 1.8),
                                          (3.6, 0.68, 0.42, 0.15, 1.0, 1.7), (-0.45, 0.72, 0.42, 0.15, 1.0, 1.7), (1.57, 0.76, 0.27, 0.11, 1.1, 1.5)):
        a += turn + rng.uniform(-0.12, 0.12)
        leaf = blade(height * long, height * wide, a, rise, droop, fold=0.4, widest=0.38, rows=9)
        leaf.positions[:, 1] += height * y
        out = np.hypot(leaf.positions[:, 0], leaf.positions[:, 2]) / (height * long)
        leaf.shade = (0.66 + 0.34 * np.clip(out / 0.4, 0, 1)) * (0.82 + 0.18 * y / 0.78)
        leaves.append(leaf)
    tassel = []
    for k in range(6):
        a = turn + math.tau * k / 5
        lean = 0.0 if k == 5 else 0.75
        spike = turned([(0.0, 0.0), (height * 0.007, height * 0.04), (height * 0.012, height * 0.09), (height * 0.011, height * 0.19), (0.0, height * 0.23)], 6)
        tassel.append(orient(spike, (math.cos(a) * lean, 1, math.sin(a) * lean)).transformed(np.eye(3), (0, height * 0.83, 0)))
    part = (Part(f"corn_{seed}", (0, 0, 0)).add(STALK, lit(stalk, 0.9)).add(CORN_LEAF, merge(leaves))
            .add(TASSEL, lit(merge(tassel))))
    for k in range(cobs):
        # Out to the left and right of the camera (+z), so cobs show their length, the second a little higher.
        a = math.pi / 2 + (1 if k % 2 else -1) * rng.uniform(0.9, 1.1)
        way = np.array([math.cos(a), 0, math.sin(a)])
        for material, mesh in cob(height * 0.38):
            mesh = orient(mesh, way * 0.45 + np.array([0, 1, 0]), rng.uniform(0, math.tau))
            part.add(material, mesh.transformed(np.eye(3), way * height * 0.085 + np.array([0, height * (0.38 + 0.12 * k), 0])))
    return part


def corn() -> list[Part]:
    spots = [(-0.22, -0.11, 0.51, 2), (0.21, -0.15, 0.54, 2), (0.02, 0.21, 0.5, 2)]
    return [at(corn_plant(5101 + k, h, n), x, z, f"plant_{k}") for k, (x, z, h, n) in enumerate(spots)]


# --- cotton and coffee --------------------------------------------------------------------------------------------

COTTON_LEAF = leaf_skin("CottonLeaf", 0x24521F, 0x3A6E26, 0x5A8C32, 0x8EAE58, veins=4)
COFFEE_LEAF = leaf_skin("CoffeeLeaf", 0x1A4A24, 0x2A6630, 0x46843A, 0x7CA65C, veins=6)
TWIG = Material("Twig", colour=(0.2, 0.13, 0.06), roughness=0.9)


def boll(r: float, seed: int, big: bool) -> list[tuple[Material, Mesh]]:
    """An open cotton boll, facing +Y: four fat tufts of lint in a brown star of split husk."""
    rng = np.random.default_rng(seed)
    tufts = [finish(blob((r * 0.54, r * 0.52, r * 0.54), seed + k, subdivisions=2 if big else 1, lumps=0.12))
             .transformed(np.eye(3), (math.cos(a) * r * 0.58, r * 0.35, math.sin(a) * r * 0.58))
             for k, a in enumerate(rng.uniform(0, 1) + np.arange(4) * math.tau / 4)]
    star = []
    for k in range(5):
        a = math.tau * (k + 0.5) / 5
        point = turned([(0.0, 0.0), (r * 0.3, r * 0.5), (r * 0.22, r * 1.1), (0.0, r * 1.75)], 5)
        star.append(orient(point, (math.cos(a), 0.1, math.sin(a))))
    return [(COTTON, merge(tufts)), (BOLL, merge(star))]


def cotton_plant(seed: int, size: float, bolls: int) -> Part:
    """A skirt of lobed leaves, about size long, under one huge boll with smaller ones round it."""
    rng = np.random.default_rng(seed)
    turn = rng.uniform(0, math.tau)
    leaves = []
    for k in range(4):
        leaf = lobed(size * rng.uniform(1.04, 1.14), [(-0.72, 0.8), (0.0, 1.0), (0.72, 0.8)], turn + k * math.tau / 4,
                     0.3, 0.75, sinus=0.7)
        leaves.append(leaf.transformed(np.eye(3), (0, size * (0.16 + 0.07 * (k % 2)), 0)))
    part = Part(f"cotton_{seed}", (0, 0, 0)).add(COTTON_LEAF, merge(leaves))
    stems = [turned([(size * 0.06, -0.03), (size * 0.05, size * 0.5), (0.0, size * 0.52)], 7)]
    for k in range(bolls):
        # The ring's first faces +z, the camera.
        a = math.pi / 2 + (k - 1) * math.tau / (bolls - 1) + rng.uniform(-0.15, 0.15)
        way = np.array([0, 1.0, 0.12]) if k == 0 else np.array([math.cos(a), 0.42, math.sin(a)])
        way /= np.linalg.norm(way)
        spot = np.array([0, size * 0.3, 0]) + way * size * (0.4 if k == 0 else 0.52)
        stems.append(bodies.tube([(0, size * 0.28, 0), spot], np.array([0.035, 0.03]) * size, rows=3, sides=6))
        for material, mesh in boll(size * (0.36 if k == 0 else rng.uniform(0.22, 0.24)), seed * 7 + k * 20, k == 0):
            part.add(material, lit(orient(mesh, way, rng.uniform(0, math.tau)).transformed(np.eye(3), spot)))
    return part.add(TWIG, lit(merge(stems), 0.85))


def cotton() -> list[Part]:
    spots = [(-0.22, -0.13, 0.26, 4), (0.21, -0.16, 0.25, 4), (0.02, 0.21, 0.27, 4)]
    return [at(cotton_plant(5201 + k, s, n), x, z, f"plant_{k}") for k, (x, z, s, n) in enumerate(spots)]


def cherries(r: float, berry: float, seed: int, count: int) -> tuple[Mesh, Mesh]:
    """A tight round cluster of cherries, r to their middles, centred on the origin: the dark ones and the brighter ones."""
    ball = _ball(berry, 1.05, rows=7, sides=9)
    dark, red = [], []
    for k in range(count):
        y = 1 - 2 * (k + 0.5) / count
        a, flat = seed + k * GOLDEN_ANGLE, math.sqrt(1 - y * y)
        (red if k % 3 == 1 else dark).append(ball.transformed(np.eye(3), np.array([math.cos(a) * flat, y, math.sin(a) * flat]) * r))
    return merge(dark), merge(red)


def coffee_plant(seed: int, size: float) -> Part:
    """Two tiers of broad glossy leaves, about size long, on a bare stem: a mound of cherries sits in the upper one,
    facing up, and smaller clusters hang between the two."""
    rng = np.random.default_rng(seed)
    leaves = rosette(seed, [(6, size * 0.3, size, size * 0.5, 0.35, 1.0), (6, size * 0.78, size * 0.86, size * 0.44, 0.5, 0.95)],
                     widest=0.5)
    stem = turned([(size * 0.065, -0.03), (size * 0.05, size * 0.8), (0.0, size * 0.84)], 7)
    dark, red = [], []
    turn = math.pi / 2 + rng.uniform(-0.3, 0.3)
    for k in range(4):
        a = turn + (k - 1) * math.tau / 3
        spot = (0, size * 0.98, 0) if k == 0 else (math.cos(a) * size * 0.34, size * 0.6, math.sin(a) * size * 0.34)
        found = cherries(size * (0.21 if k == 0 else 0.1), size * 0.088, seed + k, 20 if k == 0 else 8)
        for mesh, kept in zip(found, (dark, red)):
            kept.append(mesh.transformed(np.eye(3), spot))
    return (Part(f"coffee_{seed}", (0, 0, 0)).add(COFFEE_LEAF, leaves).add(TWIG, lit(stem, 0.85))
            .add(CHERRY, lit(merge(dark))).add(CHERRY_RED, lit(merge(red))))


def coffee() -> list[Part]:
    spots = [(-0.22, -0.13, 0.27), (0.21, -0.16, 0.26), (0.02, 0.21, 0.28)]
    return [at(coffee_plant(5301 + k, s), x, z, f"plant_{k}") for k, (x, z, s) in enumerate(spots)]


# --- sugar --------------------------------------------------------------------------------------------------------

CANE_LEAF = leaf_skin("CaneLeaf", 0x24521F, 0x3A6E26, 0x5E9034, 0x96B65E, veins=1)


def cane(length: float, r: float, joints: int) -> tuple[Mesh, Mesh]:
    """A thick cane along +Y from its foot: swelling lengths between joints, and the pale rings round those."""
    shape = []
    for k in range(joints):
        y, step = length * k / joints, length / joints
        shape += [(r * 0.9, y), (r * 1.02, y + step * 0.3), (r * 1.02, y + step * 0.7)]
    stem = turned([*shape, (r * 0.9, length), (0.0, length + r * 0.3)], 12)
    rings = [turned([(r * 0.8, y - r * 0.17), (r * 1.07, y - r * 0.08), (r * 1.07, y + r * 0.08), (r * 0.8, y + r * 0.17)], 12)
             for y in (length * k / joints for k in range(1, joints))]
    return stem, merge(rings)


def bent(mesh: Mesh, length: float, out: np.ndarray, start: float, end: float) -> Mesh:
    """A mesh built along +Y from the origin, bent into a curve: it sets out start from upright (radians), leaning toward
    out (level, unit length), and leans more all the way up to end at length."""
    t = np.linspace(0, 1, 60)
    lean = start + (end - start) * t ** 1.7
    run = np.concatenate([[0], np.cumsum(np.sin(lean[:-1]))]) * length / 59
    rise = np.concatenate([[0], np.cumsum(np.cos(lean[:-1]))]) * length / 59
    p = mesh.positions
    s = np.clip(p[:, 1] / length, 0, 1)
    a, beyond = np.interp(s, t, lean), p[:, 1] - s * length
    side = np.array([-out[2], 0, out[0]])
    up = np.array([0, 1.0, 0])

    def turn(v):
        # From the frame (out, up) at the foot to the one leaning by a.
        along, high = v @ out, v[:, 1]
        return (along * np.cos(a) + high * np.sin(a))[:, None] * out + (high * np.cos(a) - along * np.sin(a))[:, None] * up + (v @ side)[:, None] * side

    across = p * (1, 0, 1) + beyond[:, None] * up
    m = mesh.copy()
    m.positions = turn(across) + np.interp(s, t, run)[:, None] * out + np.interp(s, t, rise)[:, None] * up
    m.normals = turn(mesh.normals)
    return m


def sugar() -> list[Part]:
    """One wide clump of very thick canes that rise together and arch over outward, so their rings are seen from above, with
    only a few short, broad blades at each tip."""
    rng = np.random.default_rng(5401)
    skins = {CANE: [], CANE_PURPLE: [], CANE_YOUNG: []}
    rings, leaves = [], []
    # Heading (degrees, 90 is the camera), lean at the tip (radians from upright), length and colour.
    for degrees, lean, length, skin in ((300, 1.0, 0.6, CANE), (212, 1.45, 0.6, CANE_YOUNG), (338, 1.6, 0.6, CANE_PURPLE),
                                        (178, 1.8, 0.56, CANE_PURPLE), (18, 1.85, 0.54, CANE), (138, 1.75, 0.46, CANE_YOUNG),
                                        (62, 1.7, 0.42, CANE_PURPLE)):
        a = math.radians(degrees)
        out = np.array([math.cos(a), 0, math.sin(a)])
        foot = out * 0.055 + np.array([0, -0.04, 0])
        stem, joints = cane(length, 0.03, max(3, round(length / 0.085)))
        start = 0.08
        skins[skin].append(lit(bent(stem, length, out, start, lean).transformed(np.eye(3), foot)))
        rings.append(lit(bent(joints, length, out, start, lean).transformed(np.eye(3), foot)))
        tip = bent(Mesh(np.array([[0, length, 0.0]]), np.zeros((0, 3), int), np.array([[0, 1.0, 0]])), length, out, start, lean)
        way = tip.normals[0]
        tuft = merge([blade(0.19 * rng.uniform(0.9, 1.1), 0.058, k * math.tau / 6 + rng.uniform(-0.2, 0.2), 0.95, 1.5, fold=0.45, widest=0.35)
                      for k in range(6)] + [blade(0.14, 0.045, a, 1.45, 0.4, fold=0.5)])
        leaves.append(orient(lit(tuft), way + np.array([0, 0.35, 0])).transformed(np.eye(3), foot + tip.positions[0]))
    part = Part("clump", (0, 0, 0)).add(CANE_LEAF, merge(leaves)).add(CANE_JOINT, merge(rings))
    for skin, stems in skins.items():
        part.add(skin, merge(stems))
    return [part]


# --- tobacco ------------------------------------------------------------------------------------------------------

TOBACCO_LEAF = leaf_skin("TobaccoLeaf", 0x173A1C, 0x235026, 0x386C30, 0x6E9450, veins=6)
TOBACCO_FLOWER = Material("TobaccoFlower", colour=(0.9, 0.24, 0.42), roughness=0.6, emissive=(0.08, 0.015, 0.03), double_sided=True)
TOBACCO_THROAT = Material("TobaccoThroat", colour=(0.98, 0.8, 0.5), roughness=0.7, emissive=(0.06, 0.04, 0.02))


def trumpet(length: float, mouth: float) -> tuple[Mesh, Mesh]:
    """A trumpet flower along +Y from its foot, opening into a five-pointed star: the flower and its pale throat."""
    flower = turned([(0.0, 0.0), (length * 0.07, length * 0.04), (length * 0.09, length * 0.45), (mouth * 0.4, length * 0.76),
                     (mouth * 0.75, length * 0.92), (mouth, length), (mouth * 0.98, length * 1.015), (mouth * 0.7, length * 0.96),
                     (mouth * 0.3, length * 0.84), (0.0, length * 0.8)], 40)
    p = flower.positions
    out = np.hypot(p[:, 0], p[:, 2])
    star = 1 + 0.2 * np.cos(5 * np.arctan2(p[:, 2], p[:, 0])) * np.clip(out / mouth, 0, 1) ** 2
    p[:, 0] *= star
    p[:, 2] *= star
    return flower, _ball(mouth * 0.24, 0.8, rows=6, sides=10).transformed(np.eye(3), (0, length * 0.84, 0))


def tobacco() -> list[Part]:
    """One big plant: tiers of huge dark leaves, smaller toward the top, under a crown of a few very big pink trumpets."""
    leaves = rosette(5501, [(7, 0.07, 0.44, 0.25, 0.42, 1.1), (6, 0.18, 0.38, 0.22, 0.6, 1.1), (5, 0.28, 0.3, 0.175, 0.8, 1.05),
                            (5, 0.36, 0.2, 0.12, 0.95, 0.9)], jitter=0.07, widest=0.5)
    stems = [turned([(0.03, -0.04), (0.024, 0.3), (0.014, 0.44), (0.0, 0.45)], 8)]
    flowers, throats = [], []
    for k, (degrees, lean) in enumerate(((270, 0.1), (90, 0.75), (205, 0.8), (335, 0.8))):
        a = math.radians(degrees)
        way = np.array([math.cos(a) * math.sin(lean), math.cos(lean), math.sin(a) * math.sin(lean)])
        foot = np.array([0, 0.42, 0]) + way * 0.03
        for mesh, kept in zip(trumpet(0.19 if k else 0.22, 0.088), (flowers, throats)):
            kept.append(lit(orient(mesh, way, k * 0.5).transformed(np.eye(3), foot)))
    return [Part("plant", (0, 0, 0)).add(TOBACCO_LEAF, leaves).add(STALK, lit(merge(stems), 0.8))
            .add(TOBACCO_FLOWER, merge(flowers)).add(TOBACCO_THROAT, merge(throats))]


# --- cannabis -----------------------------------------------------------------------------------------------------

CANNABIS_LEAF = leaf_skin("CannabisLeaf", 0x26591F, 0x3A7A2A, 0x5A9438, 0x9CC06C, veins=7)
BUD = Material("CannabisBud", colour=(0.46, 0.6, 0.14), roughness=0.85, emissive=(0.04, 0.05, 0.01))


def hemp_leaf(length: float, heading: float, rise: float, stalk: float) -> tuple[Mesh, Mesh]:
    """A hemp leaf and its stalk: seven long, narrow, toothed fingers fanning from the end of a bare stalk, the middle one
    longest and the last pair short and pointing back. The leaf is held out nearly level, so its shape faces the sky."""
    out = np.array([math.cos(heading), 0, math.sin(heading)])
    palm = out * stalk * math.cos(rise) + np.array([0, stalk * math.sin(rise), 0])
    fingers = []
    for k in range(-3, 4):
        reach = length * (1.0, 0.88, 0.66, 0.36)[abs(k)]
        angle = (0.0, 0.5, 1.05, 1.85)[abs(k)] * (1 if k > 0 else -1)
        finger = blade(reach, max(reach * 0.23, length * 0.12), heading + angle, 0.22, 0.6, fold=0.3, widest=0.52, rows=16, teeth=0.3, narrow=True)
        t = np.hypot(finger.positions[:, 0], finger.positions[:, 2]) / reach
        finger.shade = 0.72 + 0.28 * np.clip(t / 0.35, 0, 1)
        fingers.append(finger.transformed(np.eye(3), palm + (0, 0.002 * (3 - abs(k)), 0)))
    return merge(fingers), bodies.tube([(0, 0, 0), palm], [length * 0.03, length * 0.024], rows=3, sides=5)


def cannabis_plant(seed: int, size: float) -> Part:
    """A few big hemp leaves held out open to the sky, about size from stem to tip, smaller ones over the gaps between them,
    and one chunky bud in the middle."""
    rng = np.random.default_rng(seed)
    turn = math.pi / 2 + rng.uniform(-0.2, 0.2)
    leaves, stalks = [], []
    for count, y, length, stalk, rise, shade in ((5, 0.12, 0.74, 0.36, 0.5, 0.88), (4, 0.36, 0.4, 0.2, 0.75, 1.0)):
        for k in range(count):
            a = turn + (k + (0.5 if y > 0.3 else 0.0)) * math.tau / count + rng.uniform(-0.08, 0.08)
            leaf, stem = hemp_leaf(size * length * rng.uniform(0.95, 1.05), a, rise, size * stalk)
            leaf.shade = leaf.shade * shade
            # Neighbours at slightly different heights, so where fingers cross one lies clearly over the other.
            foot = (0, size * (y + 0.05 * (k % 2)), 0)
            leaves.append(leaf.transformed(np.eye(3), foot))
            stalks.append(lit(stem.transformed(np.eye(3), foot), 0.85))
    # The bud: plump scales half sunk in an egg, in a spiral, so it stays one shape that tapers to its tip.
    low, tall, r = size * 0.42, size * 0.56, size * 0.13
    bud = [_ball(r, tall / 2 / r, rows=9, sides=12).transformed(np.eye(3), (0, low + tall / 2, 0))]
    for k in range(34):
        t = (k + 1.0) / 35
        a, across = k * GOLDEN_ANGLE, r * math.sin(math.acos(1 - 2 * t))
        scale = _ball(size * 0.052, 1.5, rows=5, sides=6)
        bud.append(orient(scale, (math.cos(a) * 0.45, 1, math.sin(a) * 0.45))
                   .transformed(np.eye(3), (math.cos(a) * across * 0.9, low + tall * t, math.sin(a) * across * 0.9)))
    stalks.append(lit(turned([(size * 0.05, -0.03), (size * 0.045, size * 0.44), (0.0, size * 0.46)], 7), 0.8))
    return (Part(f"cannabis_{seed}", (0, 0, 0)).add(CANNABIS_LEAF, merge(leaves)).add(STALK, merge(stalks))
            .add(BUD, lit(merge(bud))))


def cannabis() -> list[Part]:
    spots = [(-0.23, -0.14, 0.285), (0.23, -0.16, 0.275), (0.0, 0.23, 0.295)]
    return [at(cannabis_plant(5601 + k, s), x, z, f"plant_{k}") for k, (x, z, s) in enumerate(spots)]


# --- dye ----------------------------------------------------------------------------------------------------------

INDIGO = Material("IndigoFlower", colour=(0.07, 0.055, 0.56), roughness=0.6, emissive=(0.015, 0.012, 0.1))
INDIGO_PALE = Material("IndigoFlowerPale", colour=(0.17, 0.22, 0.86), roughness=0.6, emissive=(0.04, 0.03, 0.12))


INDIGO_LEAF = leaf_skin("IndigoLeaf", 0x24552C, 0x367238, 0x569046, 0x8AB068)


def flower_spike(length: float, r: float) -> tuple[Mesh, Mesh]:
    """A flower spike along +Y from its foot: rings of fat florets, smaller and paler toward the tip. Returns the deep
    ones and the pale ones."""
    deep, pale = [], []
    levels = fewer(6, 4)
    for level in range(levels):
        t = level / (levels - 1)
        count = 1 if level == levels - 1 else fewer(5, 3) if level < levels - 2 else fewer(4, 3)
        size = r * (1 - 0.42 * t)
        across = 0.0 if count == 1 else size * 1.15
        for j in range(count):
            a = math.tau * j / count + level * 0.7
            floret = _ball(size, 1.15, rows=5, sides=6).transformed(np.eye(3), (math.cos(a) * across, length * (0.1 + 0.8 * t ** 0.88),
                                                                              math.sin(a) * across))
            (pale if level >= levels - 2 else deep).append(floret)
    return merge(deep), merge(pale)


def dye(rings=((1, 0.0, 0.2, 0.0, 0.34), (4, 0.13, 0.17, 0.2, 0.29), (6, 0.27, 0.1, 0.5, 0.23))) -> list[Part]:
    """One big plant: a dome of leafy shoots, each bearing a flower spike, the tallest in the middle. A ring of shoots is
    (how many, how far out, height, lean, length of the spikes)."""
    rng = np.random.default_rng(5701)
    leaves, stems, deep, pale = [], [], [], []
    for ring, (count, out, high, lean, spike) in enumerate(rings):
        for k in range(count):
            a = math.pi / 2 + math.tau * (k + 0.5 * (ring % 2)) / count + rng.uniform(-0.12, 0.12)
            way = np.array([math.cos(a) * lean, 1.0, math.sin(a) * lean])
            foot = np.array([math.cos(a) * out, high, math.sin(a) * out])
            shoot = rosette(5710 + ring * 10 + k, [(7, 0.0, 0.19, 0.095, 0.15, 0.9), (5, 0.05, 0.13, 0.07, 0.6, 0.9)], widest=0.55)
            # Leaves low on the plant lie in the shade of those above.
            shoot.shade = shoot.shade * (0.9 + 0.1 * high / 0.2)
            leaves.append(orient(shoot, way * (1, 1.6, 1)).transformed(np.eye(3), foot))
            stems.append(bodies.tube([(foot[0] * 0.2, -0.03, foot[2] * 0.2), foot, foot + way * 0.08], [0.014, 0.012, 0.01], rows=5, sides=6))
            length = spike * rng.uniform(0.93, 1.07)
            for mesh, kept in zip(flower_spike(length, 0.031 if ring < 2 else 0.028), (deep, pale)):
                kept.append(lit(orient(mesh, way, rng.uniform(0, math.tau)).transformed(np.eye(3), foot + way * 0.05)))
    return [Part("plant", (0, 0, 0)).add(INDIGO_LEAF, merge(leaves)).add(STALK, lit(merge(stems), 0.7))
            .add(INDIGO, merge(deep)).add(INDIGO_PALE, merge(pale))]


# --- tea ----------------------------------------------------------------------------------------------------------

TEA_LEAF = leaf_skin("TeaLeaf", 0x20501F, 0x34702A, 0x529036, 0x88B05A, veins=6)
TEA_SHOOT = leaf_skin("TeaShoot", 0x6E9E30, 0x8EBC3C, 0xB4D858, 0xD2E88C, veins=3)
TEA_PETAL = Material("TeaPetal", colour=(0.95, 0.94, 0.88), roughness=0.7, emissive=(0.05, 0.05, 0.04), double_sided=True)
TEA_HEART = Material("TeaHeart", colour=(0.95, 0.55, 0.05), roughness=0.8, emissive=(0.06, 0.03, 0.0))


def tea_flower(r: float) -> tuple[Mesh, Mesh]:
    """An open tea flower facing +Y, r in radius: six broad cupped petals round a golden heart. Returns both."""
    petals = [_ball(r * 0.4, 1.35, rows=6, sides=9).transformed(np.diag([1.0, 1.0, 0.22])) for _ in range(6)]
    found = []
    for k, petal in enumerate(petals):
        a = math.tau * k / 6
        # The petal's flat side faces up: it is turned round its own length to match its heading.
        way = np.array([math.cos(a), 0.0, math.sin(a)])
        side = np.array([-math.sin(a), 0.0, math.cos(a)])
        lean = way * math.cos(0.3) + np.array([0, math.sin(0.3), 0])
        found.append(petal.transformed(np.stack([side, lean, np.cross(side, lean)], 1), way * r * 0.55 + np.array([0, r * (0.12 + 0.03 * (k % 2)), 0])))
    return merge(found), _ball(r * 0.3, 0.8, rows=7, sides=10).transformed(np.eye(3), (0, r * 0.2, 0))


def tea_plant(seed: int, size: float) -> Part:
    """A low plant of broad leaves, about size long, with the fresh growth tea is known by standing out of its middle, two
    leaves and a bud, and three big white flowers round it."""
    rng = np.random.default_rng(seed)
    leaves = rosette(seed, [(7, size * 0.18, size, size * 0.44, 0.4, 1.05), (6, size * 0.4, size * 0.76, size * 0.36, 0.7, 1.0)], widest=0.48)
    stems = [turned([(size * 0.06, -0.03), (size * 0.045, size * 0.6), (0.0, size * 0.64)], 7)]
    turn = rng.uniform(0, math.tau)
    shoot = [blade(size * long, size * wide, turn + a, rise, droop, fold=0.5)
             for a, long, wide, rise, droop in ((0.0, 0.78, 0.34, 1.1, 0.7), (math.pi, 0.72, 0.32, 1.1, 0.7), (1.6, 0.68, 0.24, 1.5, 0.1))]
    shoot = merge([lit(m).transformed(np.eye(3), (0, size * 0.55, 0)) for m in shoot])
    petals, hearts = [], []
    for k in range(3):
        # The first faces +z, the camera.
        a = math.pi / 2 + k * math.tau / 3 + rng.uniform(-0.2, 0.2)
        spot = np.array([math.cos(a) * size * 0.55, size * 0.7, math.sin(a) * size * 0.55])
        stems.append(bodies.tube([(0, size * 0.3, 0), spot], np.array([0.03, 0.025]) * size, rows=3, sides=6))
        for mesh, kept in zip(tea_flower(size * 0.29), (petals, hearts)):
            kept.append(lit(orient(mesh, (math.cos(a) * 0.55, 1.0, math.sin(a) * 0.55 + 0.15), rng.uniform(0, 1)).transformed(np.eye(3), spot)))
    return (Part(f"tea_{seed}", (0, 0, 0)).add(TEA_LEAF, leaves).add(STALK, lit(merge(stems), 0.7)).add(TEA_SHOOT, shoot)
            .add(TEA_PETAL, merge(petals)).add(TEA_HEART, merge(hearts)))


def tea() -> list[Part]:
    spots = [(-0.22, -0.13, 0.27), (0.21, -0.16, 0.26), (0.02, 0.21, 0.28)]
    return [at(tea_plant(5801 + k, s), x, z, f"plant_{k}") for k, (x, z, s) in enumerate(spots)]


# --- potato -------------------------------------------------------------------------------------------------------

EARTH = Material("PotatoEarth", texture=soil(), roughness=0.95)
POTATO = Material("Potato", texture=potato_skin(), roughness=0.85)


def potato() -> list[Part]:
    """Big potatoes half sunk in one thin patch of dark earth. All of it is one "contour" part: the patch is a skin
    that runs out to nothing at its edge and bends over the ground, so it never stands on a slope as a base would."""
    patch = Plot(0.25, 0.21, 5901, ragged=0.025)
    # Middle (x, z), half length and heading.
    spots = [(-0.1, -0.085, 0.066, 0.5), (0.065, -0.1, 0.062, -0.4), (0.0, 0.005, 0.072, 0.2), (-0.13, 0.05, 0.064, -0.5),
             (0.135, 0.015, 0.06, 0.9), (0.065, 0.105, 0.064, -0.1), (-0.045, 0.125, 0.056, 0.6)]

    def earth(x, z):
        flat = np.stack([x.ravel(), 0 * x.ravel(), z.ravel()], 1)
        clods = fbm(flat * 45, 3).reshape(x.shape)
        # Pushed up a little round each potato.
        near = np.max([np.exp(-((x - px) ** 2 + (z - pz) ** 2) / (r * 1.15) ** 2) for px, pz, r, _ in spots], axis=0)
        return (0.005 + 0.016 * near + 0.016 * clods) * np.clip((1 - patch.reach(x, z)) / 0.35, 0, 1) ** 0.7 - 0.002

    ground = surface(patch, earth, tile=0.22, step=0.009, skirt=0.01)
    ground.shade = 0.72 + 0.28 * np.clip(ground.positions[:, 1] / 0.024, 0, 1)
    found = []
    for k, (x, z, r, heading) in enumerate(spots):
        lump = box_uvs(finish(blob((r, r * 0.66, r * 0.7), 5911 + k, subdivisions=2, lumps=0.13, scale=1.1)), r * 2.6)
        c, s = math.cos(heading), math.sin(heading)
        found.append(lump.transformed(np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]), (x, r * 0.26, z)))
    rng = np.random.default_rng(5902)
    clods = []
    for k in range(16):
        a, r = k * GOLDEN_ANGLE, rng.uniform(0.007, 0.016)
        x, z = np.array([math.cos(a) * patch.half_x, math.sin(a) * patch.half_z]) * patch.edge(a) * rng.uniform(0.86, 1.1)
        clods.append(box_uvs(finish(blob((r, r * 0.7, r), 5930 + k, subdivisions=1, lumps=0.3)), 0.3).transformed(np.eye(3), (x, r * 0.35, z)))
    return [Part("contour_patch", (0, 0, 0)).add(EARTH, merge([ground, lit(merge(clods), 0.85)])).add(POTATO, lit(merge(found)))]


MODELS = {
    "corn": corn,
    "cotton": cotton,
    "coffee": coffee,
    "sugar": sugar,
    "tobacco": tobacco,
    "cannabis": cannabis,
    "dye": dye,
    "tea": tea,
    "potato": potato,
}
