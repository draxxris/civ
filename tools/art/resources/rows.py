"""What a crop resource looks like once an improvement grows it: the same plant as the wild resource, smaller and with fewer
triangles, stood in rows by the game (CropPlan, ImprovementRenderer.Crops.cs).

The parts ride in the resource's own GLB beside the wild model, drawn at their authored size and never with it:

- crop_0, crop_1, ...: what fills one cell of a row, standing on the cell's middle; the game picks one by the cell's seed.
  The row runs along x, and +z faces the camera;
- crop_post: stands on every boundary between two cells of a joined row, its two ends included (a trellis post);
- crop_load: a heap of the harvest, in the frame of the improvement's cart (CART), for an improvement that has one.

A joined crop's cells meet: each is as long as the row's step and alike at both ends, and the game shears it to run from
the ground at one end to the ground at the other, so a wire or a sown strip carries on unbroken over a hill. The scene extra
"crop" tells the game which improvement grows it and how the rows are set.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

from . import bodies, crops, fruit, groves, plants, tallcrops
from .foliage import GOLDEN_ANGLE, lit
from .geometry import Mesh, blob, box_uvs, coarse, cuboid, finish, merge, orient, turned
from .leaves import blade, leaf_skin, lobed, rosette
from .noise import fbm
from .simplify import simplify
from .writer import Material, Part

# The bed of the farm's and the orchard's cart: its height and half sizes along x and z, in world units, in the cart's
# own frame (tools/art/improvements_blender/farming.py, produce_cart).
CART = (0.092, 0.09, 0.058)
PLANTATION, FARM, WINERY, ORCHARD = ("world:improvement_improvement_" + n for n in ("plantation", "farm", "winery", "apple_farm"))
POST = Material("VinePost", colour=(0.3, 0.18, 0.09), roughness=0.9)
WIRE = Material("VineWire", colour=(0.4, 0.4, 0.38), metallic=0.4, roughness=0.5)
# How large everything in the rows is drawn, and how far apart it stands, next to the sizes authored below.
GROWN = 0.9
POTATO_LEAF = leaf_skin("PotatoLeaf", 0x24521F, 0x3A6E26, 0x5A8C32, 0x8EAE58)


@dataclass(frozen=True)
class Crop:
    improvement: str
    gap: float  # from one row to the next
    step: float  # from one plant to the next along a row
    build: Callable[[], list[Part]]
    joined: bool = False
    # How far behind a plant it hides a building from the camera: the ground kept clear in front of one, for tall crops.
    hides: float = 0.0
    # Stands in water, so the game draws no worked earth round it.
    wet: bool = False
    # A joined crop whose rows follow the curves of a road beside it.
    bends: bool = False
    # The most lengths of a bending row one tile takes, 0 for as many as fit.
    most: int = 0

    def extras(self) -> dict:
        found = {"improvement": self.improvement, "gap": self.gap * GROWN, "step": self.step * GROWN, "joined": self.joined,
                 "hides": self.hides * GROWN}
        if self.bends:
            found["bends"] = True
        if self.most:
            found["most"] = self.most
        return found | {"wet": True} if self.wet else found

    def parts(self) -> list[Part]:
        """What it builds at the size it is drawn; the cart, and so its load, keeps its own."""
        found = self.build()
        for part in found:
            if part.name != "crop_load":
                part.surfaces = [(m, mesh.transformed(np.eye(3) * GROWN)) for m, mesh in part.surfaces]
        return found


# Thinned plants keep this share of the triangles they were built with. Cards have none to spare, and what must meet its
# neighbour at a cell's ends keeps every one.
KEPT = 0.76


def thin(part: Part) -> None:
    """Take a crop part's triangles down to KEPT of what it was built with, from the surfaces that can lose some."""
    def spare(material: Material, mesh: Mesh) -> bool:
        return material.cutout is None and material not in (tallcrops.EARTH, WIRE, POST) and len(mesh.triangles) >= 40

    total = sum(len(mesh.triangles) for _, mesh in part.surfaces)
    able = sum(len(mesh.triangles) for material, mesh in part.surfaces if spare(material, mesh))
    if not able:
        return
    share = max(0.5, 1 - (1 - KEPT) * total / able)
    part.surfaces = [(m, simplify(mesh, round(len(mesh.triangles) * share)) if spare(m, mesh) else mesh) for m, mesh in part.surfaces]


def shrunk(wild: Callable[[], list[Part]], scale: float, detail: float = 0.5, count: int = 2, load=None) -> Callable[[], list[Part]]:
    """The first count plants of a wild resource, each on its own at scale times the size it is authored, and the cart's
    load: a heap of what load(radius, number) builds."""
    def build() -> list[Part]:
        with coarse(detail):
            found = [Part(f"crop_{k}", (0, 0, 0), [(m, mesh.transformed(np.eye(3) * scale)) for m, mesh in part.surfaces])
                     for k, part in enumerate(wild()[:count])]
        return found + ([heap(load)] if load else [])
    return build


def heap(grown, spots: int = 11) -> Part:
    """A cart's load: big fruit, one built by grown(radius, number), piled in its bed two deep."""
    y, half_x, half_z = CART
    r = 0.031
    part = Part("crop_load", (0, 0, 0))
    lower = [(sx * half_x * 0.66, 0.0, sz * half_z * 0.45) for sx in (-1, 0, 1) for sz in (-1, 1)]
    upper = [(sx * half_x * 0.36, r * 1.3, sz * half_z * 0.26) for sx in (-1, 1) for sz in (-1, 1)] + [(0, r * 2.2, 0)]
    with coarse(0.6):
        for k, (x, up, z) in enumerate((lower + upper)[:spots]):
            for material, mesh in grown(r, k):
                turn = orient(mesh, (0.5 * math.sin(k * 2.1), 1, 0.5 * math.cos(k * 1.7)), k * GOLDEN_ANGLE)
                part.add(material, lit(turn.transformed(np.eye(3), (x, y + r * 0.8 + up, z)), 0.86 + 0.14 * min(1, up / r)))
    return part


# --- the vineyard ---------------------------------------------------------------------------------------------------

VINE_STEP, TOP_WIRE, LOW_WIRE = 0.27, 0.235, 0.13


def trellis() -> list[Part]:
    """A vine trained along two wires: a leaning trunk, a cordon and broad leaves on the top wire, and two very big bunches
    hung on the camera's side; its posts stand between the cells."""
    found = []
    with coarse(0.42):
        for seed in range(2):
            rng = np.random.default_rng(7601 + seed)
            wires = [bodies.tube([(-VINE_STEP / 2, y, 0), (VINE_STEP / 2, y, 0)], [0.0042, 0.0042], rows=2, sides=5)
                     for y in (TOP_WIRE, LOW_WIRE)]
            wood = [bodies.tube([(-0.012, -0.03, 0), (0.012, 0.1, 0.004), (0, TOP_WIRE, 0)], [0.013, 0.01, 0.009], rows=8, sides=7),
                    bodies.tube([(-VINE_STEP * 0.46, TOP_WIRE + 0.004, 0), (0, TOP_WIRE - 0.004, 0.003), (VINE_STEP * 0.46, TOP_WIRE + 0.004, 0)],
                                [0.006, 0.009, 0.006], rows=8, sides=7)]
            leaves = []
            for k in range(7):
                x = VINE_STEP * ((k + 0.5) / 7 - 0.5)
                # Fanned over the wire by turns to the back, the camera and up.
                heading = (-1.5, 1.5, -1.0, 1.9)[k % 4] + rng.uniform(-0.35, 0.35)
                leaf = lobed(rng.uniform(0.078, 0.092), [(-1.7, 0.7), (-0.85, 0.88), (0.0, 1.0), (0.85, 0.88), (1.7, 0.7)], heading,
                             0.55, 0.9, sinus=0.74)
                leaves.append(leaf.transformed(np.eye(3), (x, TOP_WIRE + 0.006 * (k % 2), 0)))
            bunches = [fruit.grapes(7611 + seed * 2 + k, rng.uniform(0.155, 0.17)).transformed(np.eye(3), (x, TOP_WIRE - 0.012, 0.036))
                       for k, x in enumerate((-VINE_STEP * 0.25, VINE_STEP * 0.25))]
            found.append(Part(f"crop_{seed}", (0, 0, 0)).add(plants.VINE_LEAF, merge(leaves)).add(fruit.GRAPE, lit(merge(bunches)))
                         .add(plants.VINE_WOOD, lit(merge(wood))).add(WIRE, lit(merge(wires))))
    post = finish(cuboid((0.0125, 0.15, 0.0125))).transformed(np.eye(3), (0, 0.12, 0))
    return found + [Part("crop_post", (0, 0, 0)).add(POST, lit(post))]


# --- the cane field -------------------------------------------------------------------------------------------------

CANE_STEP = 0.27


def cane_row() -> list[Part]:
    """A length of planted cane: thick stalks standing close and all but upright in two staggered lines, the front one a
    little lower, each under a short tuft of broad leaves. Set end to end they make one even wall of cane, where the wild
    clump's arching stalks would only tangle."""
    found = []
    skins = (tallcrops.CANE, tallcrops.CANE_PURPLE, tallcrops.CANE, tallcrops.CANE_YOUNG, tallcrops.CANE_PURPLE)
    count = 7
    with coarse(0.5):
        for seed in range(3):
            rng = np.random.default_rng(7401 + seed)
            part = Part(f"crop_{seed}", (0, 0, 0))
            stalks: dict[Material, list[Mesh]] = {}
            rings, leaves = [], []
            for k in range(count):
                front = k % 2 == 0
                foot = np.array([CANE_STEP * ((k + 0.5) / count - 0.5) + rng.uniform(-0.005, 0.005), -0.03, 0.026 if front else -0.026])
                length = (0.235 if front else 0.27) * rng.uniform(0.95, 1.06)
                way = np.array([rng.uniform(-0.05, 0.05), 1.0, 0.05 if front else -0.02])
                stem, joints = tallcrops.cane(length, 0.0185, 4)
                skin = skins[(k + 2 * seed) % len(skins)]
                stalks.setdefault(skin, []).append(lit(orient(stem, way).transformed(np.eye(3), foot)))
                rings.append(lit(orient(joints, way).transformed(np.eye(3), foot)))
                turn = rng.uniform(0, math.tau)
                tuft = merge([blade(0.125 * rng.uniform(0.88, 1.12), 0.032, turn + j * math.tau / 5 + rng.uniform(-0.2, 0.2), 1.22, 1.5, fold=0.45, widest=0.35)
                              for j in range(5)] + [blade(0.1, 0.026, turn + 0.6, 1.5, 0.4, fold=0.5)])
                leaves.append(lit(tuft).transformed(np.eye(3), foot + way * (length - 0.006)))
            part.add(tallcrops.CANE_LEAF, merge(leaves)).add(tallcrops.CANE_JOINT, merge(rings))
            for skin, stems in stalks.items():
                part.add(skin, merge(stems))
            found.append(part)
    return found + [canes()]


# --- the potato field -----------------------------------------------------------------------------------------------

MOUND, MOUND_HIGH = 0.088, 0.05


def _mound(rng: np.random.Generator, seed: int) -> Mesh:
    """Earth heaped by hand round a plant, about MOUND across to its foot: lopsided, its edge wandering in and out, broken by
    clods. Its foot runs a little into the ground, so no gap shows under it on a slope."""
    around, rings = 18, np.array([0.0, 0.22, 0.42, 0.6, 0.76, 0.9, 1.0])
    a = np.linspace(0, math.tau, around, endpoint=False)
    edge = 1 + sum(rng.uniform(0.04, 0.12) * np.sin(k * a + rng.uniform(0, math.tau)) for k in (1, 2, 3, 5)) + rng.uniform(-0.05, 0.05, around)
    out = rings[:, None] * edge[None] * MOUND * rng.uniform(0.92, 1.1)
    x, z = out * np.cos(a), out * np.sin(a)
    x[1:-1] += rng.uniform(-0.005, 0.005, x[1:-1].shape)
    clods = fbm(np.stack([x.ravel() * 40 + seed * 7, 0 * x.ravel(), z.ravel() * 40], 1), 3).reshape(x.shape) - 0.5
    clods[0] = clods[0, 0]
    t = rings[:, None]
    lean = 1 + 0.22 * t * np.cos(a - rng.uniform(0, math.tau))[None]
    y = np.cos(t * math.pi / 2) ** 0.85 * MOUND_HIGH * rng.uniform(0.85, 1.12) * lean + clods * 0.045 * (1 - t ** 2)
    y = np.maximum(y, 0.002)
    y[-1] = -0.016
    p = np.stack([x, y, z], -1).reshape(-1, 3)
    i = np.arange(len(rings) - 1)[:, None] * around
    k = np.arange(around)[None]
    a0, a1 = (i + k).ravel(), (i + (k + 1) % around).ravel()
    m = finish(Mesh(p, np.concatenate([np.stack([a0, a1, a0 + around], 1), np.stack([a1, a1 + around, a0 + around], 1)])))
    if m.normals[:, 1].sum() < 0:
        m = finish(Mesh(p, m.triangles[:, ::-1]))
    m.uvs = p[:, [0, 2]] / 0.2
    m.shade = np.clip(0.6 + 0.4 * p[:, 1] / MOUND_HIGH, 0.5, 1)
    return m


def _crumbs(rng: np.random.Generator, count: int) -> Mesh:
    """Clods of earth that rolled off a mound."""
    found = []
    for _ in range(count):
        r, a, out = rng.uniform(0.006, 0.013), rng.uniform(0, math.tau), MOUND * rng.uniform(0.95, 1.35)
        found.append(box_uvs(finish(blob((r, r * 0.75, r * 0.9), int(rng.integers(1 << 30)), subdivisions=0, lumps=0.3)), 0.2)
                     .transformed(np.eye(3), (math.cos(a) * out, r * 0.3, math.sin(a) * out)))
    return lit(merge(found), 0.8)


def potato_lump(r: float, seed: int) -> list[tuple[Material, Mesh]]:
    return [(tallcrops.POTATO, box_uvs(finish(blob((r, r * 0.7, r * 0.75), 7701 + seed, subdivisions=2, lumps=0.13, scale=1.1)), r * 2.6))]


def potatoes() -> list[Part]:
    """A low leafy plant on its own mound of earth, with one or two big potatoes half out of the mound's camera side."""
    found = []
    with coarse(0.55):
        for k in range(5):
            rng = np.random.default_rng(7650 + k)
            earth = _mound(rng, 7650 + k)
            size = rng.uniform(0.92, 1.18)
            plant = rosette(7660 + k, [(6, 0.0, 0.1 * size, 0.058 * size, 0.6, 1.1), (5, 0.024, 0.072 * size, 0.046 * size, 0.95, 0.9)])
            part = Part(f"crop_{k}", (0, 0, 0)).add(tallcrops.EARTH, merge([earth, _crumbs(rng, 4)])).add(
                POTATO_LEAF, plant.transformed(np.eye(3), (0, float(earth.positions[:, 1].max()) - 0.01, -0.012)))
            # One on each side of the middle, or a single one anywhere across the front.
            spread = (0.95, 2.15) if k % 2 else (rng.uniform(1.1, 2.0),)
            for j, a in enumerate(spread):
                r, out = rng.uniform(0.031, 0.037), MOUND * rng.uniform(0.84, 0.94)
                for material, mesh in potato_lump(r, k * 3 + j):
                    spot = (math.cos(a) * out, 0.02, math.sin(a) * out)
                    part.add(material, lit(orient(mesh, (0, 1, 0), rng.uniform(0, math.tau)).transformed(np.eye(3), spot)))
            found.append(part)
    return found + [heap(potato_lump)]


# --- grain ----------------------------------------------------------------------------------------------------------

GRAIN_STEP = 0.24


@dataclass(frozen=True)
class Strip:
    """An oblong plot with rounded corners (ground.Plot's reach), a cell of a sown row. Cells run a little into each other,
    so a row has no gaps."""
    half_x: float
    half_z: float

    def reach(self, x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        return ((x / self.half_x) ** 6 + (z / self.half_z) ** 6) ** (1 / 6)


def wheat() -> list[Part]:
    found = [crops.wheat_field(f"crop_{k}", Strip(0.14, 0.08), rows=3, base=0.02, height=0.082, seed=7801 + k, spacing=1.2, step=0.022)
             for k in range(2)]
    return found


def rice() -> list[Part]:
    """A length of flooded row: clumps of rice standing in a film of water."""
    found = []
    plot = Strip(0.135, 0.085)
    for k in range(2):
        rng = np.random.default_rng(7851 + k)
        quads = []
        for x in np.linspace(-0.105, 0.105, 5):
            for z in (-0.05, 0.0, 0.05):
                h, yaw = 0.07 * rng.uniform(0.85, 1.15), rng.uniform(0, math.pi)
                px, pz = x + rng.uniform(-0.008, 0.008), z + rng.uniform(-0.008, 0.008)
                quads += [(px, pz, h * 0.9, h, yaw), (px, pz, h * 0.9, h, yaw + math.pi / 2)]
        water = crops.surface(plot, lambda x, z: np.full(x.shape, 0.006), tile=0.12, step=0.03, skirt=0.014)
        water.shade = np.ones(len(water.positions))
        found.append(Part(f"crop_{k}", (0, 0, 0)).add(crops.WATER, water).add(crops.RICE_BLADES, crops.cards(quads)))
    return found


def ear(r: float, _: int) -> list[tuple[Material, Mesh]]:
    """A husked cob lying in the cart."""
    return [(tallcrops.KERNELS, orient(turned([(r * 0.4, -r * 1.5), (r * 0.62, -r * 0.7), (r * 0.6, r * 0.4), (r * 0.3, r * 1.4), (0, r * 1.6)], 12), (1, 0.15, 0.2)))]


def indigo() -> list[Part]:
    """The wild indigo without its outermost shoots."""
    return tallcrops.dye(((1, 0.0, 0.16, 0.0, 0.32), (5, 0.12, 0.1, 0.32, 0.26)))


# --- what fills the cart --------------------------------------------------------------------------------------------
# Each is one piece of a harvest about r in radius round the origin, the k-th of its heap.

def _olive(r: float, k: int):
    return fruit.olive(r * 0.9, k, ripe=k % 2 == 0)


def _lying(mesh: Mesh, length: float, k: int) -> Mesh:
    """A thing built along Y from the origin, laid on its side round its middle."""
    return orient(mesh.transformed(np.eye(3), (0, -length / 2, 0)), (1, 0.12 * (-1) ** k, 0.2))


def _pods(r: float, k: int):
    length = r * 2.9
    pod, cap = (_lying(m, -length, k) for m in fruit.chili(length, 0.2))
    return [(plants.CHILI if k % 4 else plants.CHILI_ORANGE, pod), (plants.CHILI_CAP, cap)]


def _cherries(r: float, k: int):
    dark, red = tallcrops.cherries(r * 0.72, r * 0.48, k, 12)
    return [(tallcrops.CHERRY, dark), (tallcrops.CHERRY_RED, red)]


def _lint(r: float, k: int):
    return [(tallcrops.COTTON, finish(blob((r * 1.2, r, r * 1.15), 7900 + k, subdivisions=2, lumps=0.22)))]


def _leaves(material: Material, long: float, wide: float):
    """A loose handful of picked leaves."""
    return lambda r, k: [(material, rosette(7920 + k, [(5, -r * 0.3, r * long, r * wide, 0.35, 0.8), (4, r * 0.2, r * long * 0.8, r * wide, 0.7, 0.8)]))]


def _buds(r: float, k: int):
    return [(tallcrops.BUD, finish(blob((r * 1.15, r * 0.85, r * 0.85), 7940 + k, subdivisions=2, lumps=0.3)))]


def _spikes(r: float, k: int):
    length = r * 3.2
    deep, pale = (_lying(m, length, k) for m in tallcrops.flower_spike(length, r * 0.42))
    return [(tallcrops.INDIGO, deep), (tallcrops.INDIGO_PALE, pale)]


def _bananas(r: float, k: int):
    found = [orient(fruit.banana(r * 3.0, r * 0.42, 0.28).transformed(np.eye(3), (-r * 0.3, -r * 1.5, 0)), (1, 0, 0)).transformed(
        np.eye(3), (0, 0, (j - 1) * r * 0.72)) for j in range(3)]
    return [(fruit.BANANA, merge(found))]


def _round(material: Material, flat: float = 0.85):
    return lambda r, k: [(material, finish(blob((r, r * flat, r * 0.92), 7960 + k, subdivisions=2, lumps=0.1)))]


def canes() -> Part:
    """Cut cane stacked lengthwise in the cart, longer than its bed."""
    y, half_x, half_z = CART
    part = Part("crop_load", (0, 0, 0))
    r, length = 0.0135, half_x * 2.7
    skins = (tallcrops.CANE, tallcrops.CANE_PURPLE, tallcrops.CANE_YOUNG)
    number = 0
    with coarse(0.6):
        for level, count in enumerate((4, 3, 2)):
            for j in range(count):
                stem, joints = tallcrops.cane(length, r, 5)
                spot = (0.012 * math.sin(number * 2.3), y + r * (0.9 + 1.75 * level), (j - (count - 1) / 2) * r * 2.1)
                for material, mesh in ((skins[number % 3], stem), (tallcrops.CANE_JOINT, joints)):
                    level_mesh = orient(mesh.transformed(np.eye(3), (0, -length / 2, 0)), (1, 0, 0.03 * math.sin(number * 1.7)))
                    part.add(material, lit(level_mesh.transformed(np.eye(3), spot), 0.86 + 0.07 * level))
                number += 1
    return part


CROPS = {
    "spices": Crop(PLANTATION, 0.31, 0.28, shrunk(plants.spices, 0.7, load=_pods)),
    "coffee": Crop(PLANTATION, 0.31, 0.28, shrunk(tallcrops.coffee, 0.66, 0.45, load=_cherries)),
    "tea": Crop(PLANTATION, 0.29, 0.27, shrunk(tallcrops.tea, 0.66, load=_leaves(tallcrops.TEA_SHOOT, 1.5, 0.8))),
    "cotton": Crop(PLANTATION, 0.31, 0.28, shrunk(tallcrops.cotton, 0.68, 0.4, load=_lint)),
    "tobacco": Crop(PLANTATION, 0.33, 0.31, shrunk(tallcrops.tobacco, 0.42, 0.4, load=_leaves(tallcrops.TOBACCO_LEAF, 2.0, 1.1))),
    "cannabis": Crop(PLANTATION, 0.31, 0.29, shrunk(tallcrops.cannabis, 0.66, 0.35, load=_buds)),
    "dye": Crop(PLANTATION, 0.33, 0.3, shrunk(indigo, 0.6, 0.4, load=_spikes)),
    "sugar": Crop(PLANTATION, 0.34, CANE_STEP, cane_row, joined=True, hides=0.12),
    "banana": Crop(PLANTATION, 0.38, 0.38, shrunk(plants.banana, 1.1, load=_bananas), hides=0.2),
    "incense": Crop(PLANTATION, 0.4, 0.38, shrunk(groves.incense, 1.0, load=_round(groves.RESIN)), hides=0.2),
    "rubber": Crop(PLANTATION, 0.4, 0.38, shrunk(groves.rubber, 0.95, load=_round(groves.LATEX, 0.6)), hides=0.25),
    "silk": Crop(PLANTATION, 0.4, 0.38, shrunk(groves.silk, 1.0, load=groves.cocoon), hides=0.2),
    "corn": Crop(FARM, 0.27, 0.23, shrunk(tallcrops.corn, 0.56, load=ear)),
    "potato": Crop(FARM, 0.27, 0.25, potatoes),
    "wheat": Crop(FARM, 0.22, GRAIN_STEP, wheat, joined=True),
    "rice": Crop(FARM, 0.24, GRAIN_STEP, rice, joined=True, wet=True),
    "wine": Crop(WINERY, 0.3, VINE_STEP, trellis, joined=True, hides=0.15, bends=True),
    "apple": Crop(ORCHARD, 0.5, 0.5, shrunk(plants.apple, 1.2, 0.6, count=3, load=fruit.apple), hides=0.25),
    "lemon": Crop(ORCHARD, 0.5, 0.5, shrunk(plants.lemon, 1.2, 0.6, count=3, load=fruit.lemon), hides=0.25),
    "olives": Crop(ORCHARD, 0.48, 0.5, shrunk(plants.olives, 1.2, 0.6, count=3, load=_olive), hides=0.2),
}
