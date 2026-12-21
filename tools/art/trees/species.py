"""The tree and undergrowth species, and the scatter sets they fill.

A species turns a variant number into a Model: its surfaces, already scaled to the species' height and standing on the
ground, and the texture of each. The look is a stylised one made for the strategy map's distance: big, simple masses in
a few flat tones (mesh.py, textures.py). Branching species grow from a growth.Shape whose numbers are jittered per
variant (a variant's seed fixes both the jitter and the growth), so the variants of one species read as one kind of tree
in different shapes; their skeletons place the trunk and limbs, and where the crown's masses (mesh.crown_masses, drawn
as mesh.broadleaf_puffs) or a conifer's drooping boughs (mesh.conifer_boughs) go. Palms, ferns, banana plants and shrubs are built directly.

Heights are in world units, matched to the models these replace: firs 0.42 (0.44 under snow), spruces 0.48 and young
firs 0.26, dead trees 0.40, rainforest giants 0.50, palms 0.48, maples 0.36; the undergrowth stands 0.07 to 0.15. A
set's species mix is its file count, because the scatter planner picks a model by index among the set's sorted files.
"""
from __future__ import annotations

import copy
import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache

import numpy as np
from PIL import Image

from . import textures
from .growth import Shape, grow
from .mesh import (
    Atlas,
    Surfaces,
    bark,
    bent_stem,
    broadleaf_puffs,
    buttresses,
    clearance,
    conifer_boughs,
    crown_cap,
    crown_masses,
    frond,
    tone_uv,
    tube,
)
from .shapes import (
    DEAD_SHAPE,
    FIR_SHAPE,
    MAPLE_SHAPE,
    RAINFOREST_SHAPE,
    SPRUCE_SHAPE,
)


@dataclass
class Model:
    surfaces: Surfaces
    textures: dict[str, Image.Image] = field(default_factory=dict)


@dataclass(frozen=True)
class Species:
    name: str
    build: Callable[[int], Model]
    variants: int
    # What the species sheds on the ground under its crown, where no grass grows: "leaves" (broadleaf trees, shrubs and
    # ferns), "needles" (conifers) or "fronds" (palms and bananas). The game draws the matching litter texture there
    # (Canopies, shaders/litter.gdshaderinc).
    litter: str = "leaves"
    # Optional far-LOD builder written to <set>/lod/<stem>.glb for zoomed-out MultiMesh visibility ranges.
    build_lod: Callable[[int], Model] | None = None

    def files(self):
        return [(f"{self.name}_{i + 1}", i) for i in range(self.variants)]


def _jitter(shape: Shape, rng: random.Random, amount: float = 0.15) -> Shape:
    """A copy of shape with lengths, angles and child counts nudged, so variants differ in proportion too."""
    shape = copy.deepcopy(shape)
    for k, level in enumerate(shape.levels):
        level.length *= 1 + rng.uniform(-amount, amount)
        if k:
            level.angle += rng.uniform(-10, 10) * amount / 0.15
            level.children = max(1, level.children + rng.choice((-1, 0, 0, 1)))
            level.start = min(0.9, max(0.0, level.start + rng.uniform(-0.05, 0.05)))
    return shape


# Foliage tones, darkest first: a crown's ramp (textures.ramp) or a frond atlas's tiles. Close, saturated runs: a wide
# spread mottles from afar, and dark ends turn muddy in the map's shade. The client draws them ungraded.
MAPLE_GOLD = [0xB8561A, 0xD87B1E, 0xF0A828, 0xFCD24A]
MAPLE_AMBER = [0x9E3A1C, 0xC45622, 0xE27B2E, 0xF6A446]
MAPLE_CRIMSON = [0x8A2B22, 0xB2402C, 0xD45E3A, 0xEC8452]
MAPLE_PALETTES = (MAPLE_GOLD, MAPLE_AMBER, MAPLE_CRIMSON)
SHRUB_SAGE = [0x425C34, 0x5E7E46, 0x82A260, 0xACC482]
SHRUB_GREEN = [0x2E603A, 0x44804B, 0x62A25E, 0x8AC078]
SHRUB_PALETTES = (SHRUB_SAGE, SHRUB_GREEN)
JUNGLE_LIME = [0x30702A, 0x4E9C36, 0x7EC846, 0xB6EA66]
JUNGLE_EMERALD = [0x266230, 0x3E8A3E, 0x64B44E, 0x94DA66]
JUNGLE_PALETTES = (JUNGLE_LIME, JUNGLE_EMERALD)
FIR = [0x2B5B3B, 0x3A744B, 0x50915B, 0x6BAE6D]
SPRUCE = [0x2C5753, 0x3C7168, 0x528C7E, 0x6CA794]
OLIVE_PINE = [0x476232, 0x628242, 0x7E9F52, 0x9CBA66]
CONIFER_PALETTES = (SPRUCE, FIR, OLIVE_PINE)
YOUNG_FIR_PALETTES = (FIR, OLIVE_PINE)
FIR_SNOW = [0x5E7E9C, 0x84A6C2, 0xB2CCE4, 0xECF5FF]
BANANA = [0x306C26, 0x44882E, 0x62A438, 0x82BA48]
# Frond atlases: three greens, darkest first, then a dry frond.
PALM = [0x245824, 0x3C7E2E, 0x60A034, 0xA88648]
DATE_PALM = [0x325A2C, 0x4C7A36, 0x709648, 0xA4824A]
FERN = [0x225C28, 0x347A2E, 0x4E9436, 0x7C8C42]


@cache
def _bark(kind: str) -> Image.Image:
    return textures.bark(kind, seed={"furrowed": 11, "plated": 13, "palm": 14, "weathered": 15}[kind])


@cache
def _ramp(tones: tuple[int, ...]) -> Image.Image:
    return textures.ramp(list(tones))


@cache
def _fronds(tones: tuple[int, ...], seed: int, droop: float) -> Image.Image:
    return textures.frond_atlas(list(tones), seed=seed, droop=droop)


@cache
def _fronds_lod(tones: tuple[int, ...], seed: int, droop: float) -> Image.Image:
    return textures.frond_lod_atlas(list(tones), seed=seed, droop=droop)


@cache
def _banana_leaves(tones: tuple[int, ...], seed: int) -> Image.Image:
    return textures.banana_atlas(list(tones), seed=seed)


@cache
def _boughs(tones: tuple[int, ...], seed: int) -> Image.Image:
    return textures.conifer_bough_atlas(list(tones), seed=seed)


@cache
def _boughs_lod(tones: tuple[int, ...], seed: int) -> Image.Image:
    return textures.conifer_bough_lod_atlas(list(tones), seed=seed)


@cache
def _puffs(tones: tuple[int, ...], seed: int) -> Image.Image:
    return textures.broadleaf_puff_atlas(list(tones), seed=seed)


@cache
def _puffs_lod(tones: tuple[int, ...], seed: int) -> Image.Image:
    return textures.broadleaf_puff_lod_atlas(list(tones), seed=seed)


def _finish(surfaces: Surfaces, height: float, **images: Image.Image | None) -> Model:
    surfaces.scale_to(height)
    surfaces.rest_on_ground()
    return Model(surfaces, {name: image for name, image in images.items() if image is not None})


def _broadleaf(shape: Shape, *, height: float, bark_kind: str, palettes: tuple[list[int], ...] | None,
               bark_levels: int, seed_base: int, clumps: int = 6, jitter: float = 0.15, flare: float = 1.25,
               roots: int = 0, spread: float = 1.5, minimum: float = 0.8, squash: float = 0.68, lod: bool = False):
    """A branching tree under a fluffy crown of painterly leaf-puff cards; bare when palettes is None."""
    def build(variant: int) -> Model:
        seed = seed_base + 97 * variant
        skeleton = grow(_jitter(shape, random.Random(seed), jitter), seed)
        surfaces = Surfaces()
        bark(surfaces, skeleton, 0 if lod else bark_levels, flare=flare, floor=clearance(skeleton))
        if roots and not lod:
            buttresses(surfaces, skeleton, roots, height=3.5, reach=2.6, seed=seed)
        atlas = None
        if palettes and skeleton.leaves:
            centres, radii = crown_masses(skeleton, clumps, seed, spread=spread, minimum=minimum)
            broadleaf_puffs(surfaces.leaves, centres, radii, seed, squash=squash, lod=lod)
            tones = palettes[variant % len(palettes)]
            atlas = _puffs_lod(tuple(tones), 53) if lod else _puffs(tuple(tones), 53)
        return _finish(surfaces, height, bark=_bark(bark_kind), leaves=atlas)
    return build


def _conifer(shape: Shape, *, height: float, palettes: tuple[list[int], ...], seed_base: int, whorls: int = 6,
             width: float = 1.0, start_share: float = 0.24, twigs: int = 3, lod: bool = False):
    """A stylised conifer: flared trunk with stubby lower twigs under spiraling whorls of painterly drooping boughs.
    With lod=True, builds a calmer, leaner far-LOD counterpart from the same skeleton and palette."""
    def build(variant: int) -> Model:
        seed = seed_base + 97 * variant
        skeleton = grow(_jitter(shape, random.Random(seed), 0.1), seed)
        surfaces = Surfaces()
        bark(surfaces, skeleton, 0, flare=1.95)
        w = max(3, whorls - 1) if lod else (whorls + variant % 2)
        conifer_boughs(surfaces, skeleton, w, seed, width=width, start_share=start_share,
                       twigs=0 if lod else twigs, lod=lod)
        tones = palettes[variant % len(palettes)]
        atlas = _boughs_lod(tuple(tones), 41) if lod else _boughs(tuple(tones), 41)
        return _finish(surfaces, height, bark=_bark("plated"), leaves=atlas)
    return build


def _palm(*, height: float, lean: float, fronds: int, dry: int, tones: list[int], droop: float, seed_base: int,
          frond_length: float, frond_width: float, rise: tuple[float, float], girth: float = 0.016,
          texture_droop: float = 0.55, lod: bool = False):
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        stem_lean = lean * rng.uniform(0.5, 1.2)
        rings = bent_stem(height, girth, girth * 0.72, stem_lean, rng.uniform(0.3, 1.0), rng.uniform(0, math.tau),
                          4 if lod else 8)
        tube(surfaces.bark, rings, 4 if lod else 6, bark_repeat=0.25)
        top, frame, tip_r = rings[-1]
        if not lod:
            crown_cap(surfaces.bark, top, frame, tip_r * 1.15, tip_r * 3.2)
        atlas = Atlas(4, 1)
        offset = rng.uniform(0, math.tau)
        crown_centre = top - np.array([0.0, frond_length * 0.25, 0.0])
        if lod:
            count = max(6, fronds * 3 // 5)
            for k in range(count):
                heading = offset + math.tau * (k + rng.uniform(-0.2, 0.2)) / count
                lift = (rise[0] + rise[1]) * 0.5 + (0.18 if k % 2 == 0 else -0.14) + rng.uniform(-0.08, 0.08)
                tone = 2 if k % 2 == 0 else 1
                frond(surfaces.leaves, top, heading, lift, frond_length * rng.uniform(0.92, 1.08),
                      frond_width * 1.32, droop * rng.uniform(0.85, 1.1), atlas.tile(tone), segments=2,
                      roll=rng.uniform(-0.18, 0.18), crown_centre=crown_centre, crown_scale=frond_length)
        else:
            # Layered tropical crown: upright bright young inner rosette, sweeping mid-tier, drooping lower skirt.
            upper_n = max(3, fronds // 3)
            lower_n = max(3, fronds // 4)
            mid_n = max(3, fronds - upper_n - lower_n)
            tiers = (
                (upper_n, rise[0] + 0.18, 0.74, 0.92, 0.78, 2, 0.010),
                (mid_n, (rise[0] + rise[1]) * 0.52, 1.00, 1.12, 1.00, 1, 0.002),
                (lower_n, rise[1] - 0.14, 0.94, 1.08, 1.18, 0, -0.008),
            )
            for t_idx, (n, base_rise, len_m, w_m, droop_m, tone, y_off) in enumerate(tiers):
                t_off = offset + t_idx * 1.05
                for k in range(n):
                    heading = t_off + math.tau * (k + rng.uniform(-0.22, 0.22)) / n
                    lift = base_rise + rng.uniform(-0.10, 0.10)
                    base = top + frame[:, 1] * y_off
                    frond(surfaces.leaves, base, heading, lift, frond_length * len_m * rng.uniform(0.88, 1.10),
                          frond_width * w_m, droop * droop_m * rng.uniform(0.85, 1.15), atlas.tile(tone),
                          segments=4, fold=0.28, roll=rng.uniform(-0.22, 0.22),
                          crown_centre=crown_centre, crown_scale=frond_length)
            for k in range(dry):
                heading = offset + math.tau * (k + 0.5) / max(dry, 1) + rng.uniform(-0.3, 0.3)
                frond(surfaces.leaves, top - frame[:, 1] * 0.014, heading, -0.85 + rng.uniform(-0.18, 0.18),
                      frond_length * 0.68, frond_width * 0.85, 0.45, atlas.tile(3), segments=3,
                      roll=rng.uniform(-0.15, 0.15), crown_centre=crown_centre, crown_scale=frond_length)
        tex = (_fronds_lod(tuple(tones), seed_base // 1000, texture_droop) if lod
               else _fronds(tuple(tones), seed_base // 1000, texture_droop))
        return _finish(surfaces, height, bark=_bark("palm"), leaves=tex)
    return build


def _fern(*, height: float, fronds: int, seed_base: int, lod: bool = False):
    """A ground fern: a rosette of arching painterly fronds from one foot."""
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        atlas = Atlas(4, 1)
        offset = rng.uniform(0, math.tau)
        count = max(4, (fronds + variant) * 2 // 3) if lod else (fronds + variant)
        centre = (0.0, 0.15, 0.0)
        for k in range(count):
            heading = offset + math.tau * (k + rng.uniform(-0.2, 0.2)) / count
            lift = rng.uniform(0.7, 1.25)
            tone = min(2, int((lift - 0.7) / 0.55 * 3))
            frond(surfaces.leaves, (0.0, 0.0, 0.0), heading, lift, rng.uniform(0.85, 1.1),
                  0.46 if lod else 0.38, rng.uniform(1.6, 2.1), atlas.tile(tone),
                  segments=2 if lod else 4, roll=rng.uniform(-0.15, 0.15), crown_centre=centre, crown_scale=1.0)
        tex = _fronds_lod(tuple(FERN), 31, 0.5) if lod else _fronds(tuple(FERN), 31, 0.5)
        return _finish(surfaces, height, leaves=tex)
    return build


def _banana(*, height: float, leaves: int, seed_base: int, lod: bool = False):
    """A banana plant: a short stem under arching hand-painted tropical paddle leaves."""
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        rings = bent_stem(0.5, 0.05, 0.035, 0.05, 0.5, rng.uniform(0, math.tau), 2 if lod else 3)
        tube(surfaces.bark, rings, 4 if lod else 6, bark_repeat=0.4)
        top = rings[-1][0]
        atlas = Atlas(2, 1)
        offset = rng.uniform(0, math.tau)
        count = max(4, leaves - 2) if lod else leaves
        centre = top - np.array([0.0, 0.15, 0.0])
        for k in range(count):
            heading = offset + math.tau * (k + rng.uniform(-0.2, 0.2)) / count
            lift = rng.uniform(0.5, 1.2)
            tile = atlas.tile(1 if lift > 0.82 else 0)
            frond(surfaces.leaves, top, heading, lift, rng.uniform(0.75, 0.95), 0.36 if lod else 0.32,
                  rng.uniform(1.0, 1.5), tile, segments=2 if lod else 4, fold=0.35,
                  roll=rng.uniform(-0.18, 0.18), crown_centre=centre, crown_scale=0.9)
        return _finish(surfaces, height, bark=_bark("palm"), leaves=_banana_leaves(tuple(BANANA), 67))
    return build


def _shrub(*, height: float, palettes: tuple[list[int], ...], seed_base: int, masses: tuple[int, int] = (2, 4),
           lod: bool = False):
    """A low bush: a few fluffy painterly leaf-puff clusters huddled on the ground, the middle one tallest."""
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        count = rng.randint(*masses)
        centres, radii = [], []
        for k in range(count):
            a = math.tau * k / count + rng.uniform(-0.4, 0.4)
            d = 0.0 if k == 0 else rng.uniform(0.5, 0.75)
            r = rng.uniform(0.9, 1.0) if k == 0 else rng.uniform(0.55, 0.75)
            centres.append((math.cos(a) * d, r * 0.45, math.sin(a) * d))
            radii.append(r)
        broadleaf_puffs(surfaces.leaves, np.array(centres), np.array(radii), seed_base + variant, squash=0.72, lod=lod)
        tones = palettes[variant % len(palettes)]
        atlas = _puffs_lod(tuple(tones), 59) if lod else _puffs(tuple(tones), 59)
        return _finish(surfaces, height, leaves=atlas)
    return build


TEMPERATE = 0.40
CONIFER = 0.42

SPECIES = {
    "Fir": Species("Fir", _conifer(FIR_SHAPE, height=CONIFER, palettes=CONIFER_PALETTES, seed_base=4000, whorls=4,
                                   width=1.18), 8, litter="needles",
                   build_lod=_conifer(FIR_SHAPE, height=CONIFER, palettes=CONIFER_PALETTES, seed_base=4000, whorls=4,
                                      width=1.18, lod=True)),
    "Maple": Species("Maple", _broadleaf(MAPLE_SHAPE, height=0.38, bark_kind="furrowed", palettes=MAPLE_PALETTES,
                                         bark_levels=1, seed_base=3000, clumps=4, flare=1.45), 3,
                     build_lod=_broadleaf(MAPLE_SHAPE, height=0.38, bark_kind="furrowed", palettes=MAPLE_PALETTES,
                                          bark_levels=1, seed_base=3000, clumps=4, flare=1.45, lod=True)),
    "Spruce": Species("Spruce", _conifer(SPRUCE_SHAPE, height=0.48, palettes=CONIFER_PALETTES, seed_base=1000,
                                         whorls=5, width=1.04), 8, litter="needles",
                      build_lod=_conifer(SPRUCE_SHAPE, height=0.48, palettes=CONIFER_PALETTES, seed_base=1000,
                                         whorls=5, width=1.04, lod=True)),
    "YoungFir": Species("YoungFir", _conifer(FIR_SHAPE, height=0.26, palettes=YOUNG_FIR_PALETTES, seed_base=2000,
                                             whorls=3, width=1.20, start_share=0.18, twigs=2), 4, litter="needles",
                        build_lod=_conifer(FIR_SHAPE, height=0.26, palettes=YOUNG_FIR_PALETTES, seed_base=2000,
                                           whorls=3, width=1.20, start_share=0.18, twigs=2, lod=True)),
    "SnowFir": Species("SnowFir", _conifer(FIR_SHAPE, height=0.44, palettes=(FIR_SNOW,), seed_base=5000, whorls=4,
                                           width=1.14), 5, litter="needles",
                       build_lod=_conifer(FIR_SHAPE, height=0.44, palettes=(FIR_SNOW,), seed_base=5000, whorls=4,
                                          width=1.14, lod=True)),
    "DeadTree": Species("DeadTree", _broadleaf(DEAD_SHAPE, height=TEMPERATE, bark_kind="weathered", palettes=None,
                                               bark_levels=2, seed_base=6000, jitter=0.25), 10),
    "Rainforest": Species("Rainforest", _broadleaf(RAINFOREST_SHAPE, height=0.50, bark_kind="furrowed",
                                                   palettes=JUNGLE_PALETTES, bark_levels=1, seed_base=7000, roots=5,
                                                   clumps=6, spread=1.1, minimum=0.6, squash=0.72), 5,
                          build_lod=_broadleaf(RAINFOREST_SHAPE, height=0.50, bark_kind="furrowed",
                                               palettes=JUNGLE_PALETTES, bark_levels=1, seed_base=7000, roots=5,
                                               clumps=6, spread=1.1, minimum=0.6, squash=0.72, lod=True)),
    "Palm": Species("Palm", _palm(height=0.48, lean=0.25, fronds=12, dry=2, tones=PALM, droop=1.6, seed_base=8000,
                                  frond_length=0.27, frond_width=0.11, rise=(0.72, 0.16)), 5, litter="fronds",
                    build_lod=_palm(height=0.48, lean=0.25, fronds=12, dry=0, tones=PALM, droop=1.6, seed_base=8000,
                                    frond_length=0.27, frond_width=0.11, rise=(0.72, 0.16), lod=True)),
    "DatePalm": Species("DatePalm", _palm(height=0.48, lean=0.08, fronds=16, dry=4, tones=DATE_PALM, droop=1.5,
                                          seed_base=9000, frond_length=0.32, frond_width=0.10, rise=(1.05, 0.45),
                                          girth=0.024, texture_droop=0.35), 5, litter="fronds",
                        build_lod=_palm(height=0.48, lean=0.08, fronds=16, dry=0, tones=DATE_PALM, droop=1.5,
                                        seed_base=9000, frond_length=0.32, frond_width=0.10, rise=(1.05, 0.45),
                                        girth=0.024, texture_droop=0.35, lod=True)),
    "Fern": Species("Fern", _fern(height=0.07, fronds=8, seed_base=10000), 3,
                    build_lod=_fern(height=0.07, fronds=8, seed_base=10000, lod=True)),
    "Shrub": Species("Shrub", _shrub(height=0.13, palettes=SHRUB_PALETTES, seed_base=12000), 4,
                     build_lod=_shrub(height=0.13, palettes=SHRUB_PALETTES, seed_base=12000, lod=True)),
    "Banana": Species("Banana", _banana(height=0.15, leaves=6, seed_base=11000), 2, litter="fronds",
                      build_lod=_banana(height=0.15, leaves=6, seed_base=11000, lod=True)),
    "JungleShrub": Species("JungleShrub", _shrub(height=0.10, palettes=JUNGLE_PALETTES, seed_base=13000), 2,
                           build_lod=_shrub(height=0.10, palettes=JUNGLE_PALETTES, seed_base=13000, lod=True)),
}

# Scatter set -> (species, how many of its variants). The planner draws a set's files evenly, so the counts are the
# species mix. The forest is conifers of three heights and greens, with a rare red maple; its undergrowth, shrubs and
# ferns, grows in the forest's glades and along its edge (the forest look's understory, TileAppearanceService). The
# forest and jungle sets are wholly this tool's; swamp and oasis keep the pack's grass, plants and bushes beside these
# trees.
SETS = {
    "forest": [("Fir", 8), ("Spruce", 8), ("YoungFir", 4), ("Maple", 3)],
    "forest_undergrowth": [("Shrub", 4), ("Fern", 3)],
    "forest_snow": [("SnowFir", 5), ("DeadTree", 3)],
    "jungle": [("Palm", 5), ("Rainforest", 4), ("Fern", 3), ("Banana", 2), ("JungleShrub", 2)],
    "swamp": [("DeadTree", 10)],
    "oasis": [("DatePalm", 5)],
}
