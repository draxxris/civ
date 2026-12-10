"""The tree and undergrowth species, and the scatter sets they fill.

A species turns a variant number into a Model: its surfaces, already scaled to the species' height and standing on the
ground, and the texture of each. The look is a stylised one made for the strategy map's distance: big, simple masses in
a few flat tones (mesh.py, textures.py). Branching species grow from a growth.Shape whose numbers are jittered per
variant (a variant's seed fixes both the jitter and the growth), so the variants of one species read as one kind of tree
in different shapes; their skeletons place the trunk and limbs, and where the crown's masses (mesh.crown_masses, drawn
as mesh.domes) or a conifer's tiers (mesh.cone_tiers) go. Palms, ferns, banana plants and shrubs are built directly.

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
    buttresses,
    clearance,
    cone_tiers,
    crown_masses,
    domes,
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
MAPLE = [0xA8381C, 0xC44C22, 0xDC6A2A, 0xF0903A]
SHRUB = [0x24583A, 0x307048, 0x468C52, 0x68A85E]
JUNGLE = [0x1E5A2A, 0x2C7A30, 0x48A038, 0x76C242]
FIR = [0x1E5040, 0x2A6A4E, 0x3C8A5A, 0x5EA866]
SPRUCE = [0x18443A, 0x22584A, 0x307456, 0x4A9060]
YOUNG_FIR = [0x2A5E3E, 0x3A7A4A, 0x52985A, 0x76B66A]
FIR_SNOW = [0x5A82B0, 0x86AED4, 0xBCD8F0, 0xEEF6FF]
BANANA = [0x3A7E2C, 0x52A034, 0x78BE3E, 0xA4D652]
# Frond atlases: three greens, darkest first, then a dry frond.
PALM = [0x2A6428, 0x4A9432, 0x82C03E, 0xB89350]
DATE_PALM = [0x3A6632, 0x5A8A3E, 0x8AAE56, 0xB08C52]
FERN = [0x24662A, 0x3A8A30, 0x5CAA3A, 0x8A9A48]


@cache
def _bark(kind: str) -> Image.Image:
    return textures.bark(kind, seed={"furrowed": 11, "plated": 13, "palm": 14, "weathered": 15}[kind])


@cache
def _ramp(tones: tuple[int, ...]) -> Image.Image:
    return textures.ramp(list(tones))


@cache
def _fronds(tones: tuple[int, ...], seed: int, droop: float) -> Image.Image:
    return textures.frond_atlas(list(tones), seed=seed, droop=droop)


def _finish(surfaces: Surfaces, height: float, **images: Image.Image | None) -> Model:
    surfaces.scale_to(height)
    surfaces.rest_on_ground()
    return Model(surfaces, {name: image for name, image in images.items() if image is not None})


def _broadleaf(shape: Shape, *, height: float, bark_kind: str, tones: list[int] | None, bark_levels: int,
               seed_base: int, clumps: int = 6, jitter: float = 0.15, flare: float = 1.25, roots: int = 0,
               spread: float = 1.5, squash: float = 0.6):
    """A branching tree under a crown of toothed domes, one per clump of its leaves; bare when tones is None."""
    def build(variant: int) -> Model:
        seed = seed_base + 97 * variant
        skeleton = grow(_jitter(shape, random.Random(seed), jitter), seed)
        surfaces = Surfaces()
        bark(surfaces, skeleton, bark_levels, flare=flare, floor=clearance(skeleton))
        if roots:
            buttresses(surfaces, skeleton, roots, height=3.5, reach=2.6, seed=seed)
        if tones and skeleton.leaves:
            centres, radii = crown_masses(skeleton, clumps, seed, spread=spread)
            domes(surfaces.crown, centres, radii, seed, squash=squash)
        return _finish(surfaces, height, bark=_bark(bark_kind), crown=_ramp(tuple(tones)) if tones else None)
    return build


def _conifer(shape: Shape, *, height: float, tones: list[int], seed_base: int, tiers: int = 4, width: float = 1.0):
    """A conifer: its trunk under toothed tiers of cones as wide as its branches reach."""
    def build(variant: int) -> Model:
        seed = seed_base + 97 * variant
        skeleton = grow(_jitter(shape, random.Random(seed), 0.1), seed)
        surfaces = Surfaces()
        bark(surfaces, skeleton, 0, flare=1.15)
        cone_tiers(surfaces.crown, skeleton, tiers + variant % 2, seed, width=width)
        return _finish(surfaces, height, bark=_bark("plated"), crown=_ramp(tuple(tones)))
    return build


def _palm(*, height: float, lean: float, fronds: int, dry: int, tones: list[int], droop: float, seed_base: int,
          frond_length: float, frond_width: float, rise: tuple[float, float], girth: float = 0.016,
          texture_droop: float = 0.55):
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        stem_lean = lean * rng.uniform(0.5, 1.2)
        rings = bent_stem(height, girth, girth * 0.7, stem_lean, rng.uniform(0.3, 1.0), rng.uniform(0, math.tau), 8)
        tube(surfaces.bark, rings, 6, bark_repeat=0.25)
        top, frame, _ = rings[-1]
        atlas = Atlas(4, 1)
        offset = rng.uniform(0, math.tau)
        for k in range(fronds):
            heading = offset + math.tau * (k + rng.uniform(-0.25, 0.25)) / fronds
            # Alternate high young fronds with wide older ones; the high ones catch the light and take the lighter
            # greens, the low ones the shade's.
            lift = rise[k % 2] + rng.uniform(-0.12, 0.12)
            tone = min(2, max(0, int((lift - rise[1]) / max(rise[0] - rise[1], 1e-6) * 2 + rng.uniform(0.3, 1.0))))
            frond(surfaces.leaves, top, heading, lift, frond_length * rng.uniform(0.85, 1.1), frond_width,
                  droop * rng.uniform(0.8, 1.2), atlas.tile(tone))
        for k in range(dry):
            heading = offset + math.tau * (k + 0.5) / max(dry, 1) + rng.uniform(-0.3, 0.3)
            frond(surfaces.leaves, top - frame[:, 1] * 0.01, heading, -0.9 + rng.uniform(-0.2, 0.2),
                  frond_length * 0.7, frond_width * 0.8, 0.4, atlas.tile(3))
        return _finish(surfaces, height, bark=_bark("palm"),
                       leaves=_fronds(tuple(tones), seed_base // 1000, texture_droop))
    return build


def _fern(*, height: float, fronds: int, seed_base: int):
    """A ground fern: a rosette of arching fronds from one foot."""
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        atlas = Atlas(4, 1)
        offset = rng.uniform(0, math.tau)
        count = fronds + variant
        for k in range(count):
            heading = offset + math.tau * (k + rng.uniform(-0.2, 0.2)) / count
            lift = rng.uniform(0.7, 1.25)
            # Upright young fronds are the light ones.
            tone = min(2, int((lift - 0.7) / 0.55 * 3))
            frond(surfaces.leaves, (0.0, 0.0, 0.0), heading, lift, rng.uniform(0.85, 1.1), 0.36,
                  rng.uniform(1.6, 2.1), atlas.tile(tone), segments=4)
        return _finish(surfaces, height, leaves=_fronds(tuple(FERN), 31, 0.5))
    return build


def _banana(*, height: float, leaves: int, seed_base: int):
    """A banana plant: a short green stem under a few great paddle leaves, solid and in the crown's flat tones."""
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        rings = bent_stem(0.5, 0.05, 0.035, 0.05, 0.5, rng.uniform(0, math.tau), 3)
        start = len(surfaces.crown.positions)
        tube(surfaces.crown, rings, 6)
        # The stem takes one mid tone along its whole length rather than the ramp's bands round it.
        for i in range(start, len(surfaces.crown.positions)):
            surfaces.crown.uvs[i] = tone_uv(0.3)
        top = rings[-1][0]
        offset = rng.uniform(0, math.tau)
        for k in range(leaves):
            heading = offset + math.tau * (k + rng.uniform(-0.2, 0.2)) / leaves
            lift = rng.uniform(0.5, 1.2)
            u, _ = tone_uv(0.35 + 0.55 * (lift - 0.5) / 0.7)
            frond(surfaces.crown, top, heading, lift, rng.uniform(0.75, 0.95), 0.3, rng.uniform(1.0, 1.5),
                  (u, 0.5, u, 0.5), segments=4, fold=0.35)
        return _finish(surfaces, height, crown=_ramp(tuple(BANANA)))
    return build


def _shrub(*, height: float, tones: list[int], seed_base: int, masses: tuple[int, int] = (2, 4)):
    """A low shrub: a few toothed domes huddled on the ground, the middle one tallest."""
    def build(variant: int) -> Model:
        rng = random.Random(seed_base + 97 * variant)
        surfaces = Surfaces()
        count = rng.randint(*masses)
        centres, radii = [], []
        for k in range(count):
            a = math.tau * k / count + rng.uniform(-0.4, 0.4)
            d = 0.0 if k == 0 else rng.uniform(0.5, 0.75)
            r = rng.uniform(0.9, 1.0) if k == 0 else rng.uniform(0.55, 0.75)
            centres.append((math.cos(a) * d, r * 0.3, math.sin(a) * d))
            radii.append(r)
        domes(surfaces.crown, np.array(centres), np.array(radii), seed_base + variant, layers=1, sides=7,
              squash=0.75, bottom=0.0)
        return _finish(surfaces, height, crown=_ramp(tuple(tones)))
    return build


TEMPERATE = 0.40
CONIFER = 0.42

SPECIES = {
    "Fir": Species("Fir", _conifer(FIR_SHAPE, height=CONIFER, tones=FIR, seed_base=4000, width=1.2), 8,
                   litter="needles"),
    "Maple": Species("Maple", _broadleaf(MAPLE_SHAPE, height=0.36, bark_kind="furrowed", tones=MAPLE,
                                         bark_levels=1, seed_base=3000, clumps=4), 2),
    "Spruce": Species("Spruce", _conifer(SPRUCE_SHAPE, height=0.48, tones=SPRUCE, seed_base=1000, tiers=5,
                                                width=1.15), 8, litter="needles"),
    "YoungFir": Species("YoungFir", _conifer(FIR_SHAPE, height=0.26, tones=YOUNG_FIR, seed_base=2000,
                                                    tiers=3, width=1.2), 4, litter="needles"),
    "SnowFir": Species("SnowFir", _conifer(FIR_SHAPE, height=0.44, tones=FIR_SNOW, seed_base=5000), 5,
                          litter="needles"),
    "DeadTree": Species("DeadTree", _broadleaf(DEAD_SHAPE, height=TEMPERATE, bark_kind="weathered", tones=None,
                                               bark_levels=2, seed_base=6000, jitter=0.25), 10),
    "Rainforest": Species("Rainforest", _broadleaf(RAINFOREST_SHAPE, height=0.50, bark_kind="furrowed", tones=JUNGLE,
                                                   bark_levels=1, seed_base=7000, roots=5, clumps=6, spread=1.6,
                                                   squash=0.7), 5),
    "Palm": Species("Palm", _palm(height=0.48, lean=0.25, fronds=11, dry=2, tones=PALM, droop=1.6, seed_base=8000,
                                  frond_length=0.3, frond_width=0.1, rise=(0.7, 0.15)), 5, litter="fronds"),
    "DatePalm": Species("DatePalm", _palm(height=0.48, lean=0.08, fronds=18, dry=6, tones=DATE_PALM, droop=1.5,
                                          seed_base=9000, frond_length=0.32, frond_width=0.09, rise=(1.05, 0.45),
                                          girth=0.024, texture_droop=0.35), 5, litter="fronds"),
    "Fern": Species("Fern", _fern(height=0.07, fronds=8, seed_base=10000), 3),
    "Shrub": Species("Shrub", _shrub(height=0.13, tones=SHRUB, seed_base=12000), 4),
    "Banana": Species("Banana", _banana(height=0.15, leaves=6, seed_base=11000), 2, litter="fronds"),
    "JungleShrub": Species("JungleShrub", _shrub(height=0.1, tones=JUNGLE, seed_base=13000), 2),
}

# Scatter set -> (species, how many of its variants). The planner draws a set's files evenly, so the counts are the
# species mix. The forest is conifers of three heights and greens, with a rare red maple; its undergrowth, shrubs and
# ferns, grows in the forest's glades and along its edge (the forest look's understory, TileAppearanceService). The
# forest and jungle sets are wholly this tool's; swamp and oasis keep the pack's grass, plants and bushes beside these
# trees.
SETS = {
    "forest": [("Fir", 8), ("Spruce", 8), ("YoungFir", 4), ("Maple", 1)],
    "forest_undergrowth": [("Shrub", 4), ("Fern", 3)],
    "forest_snow": [("SnowFir", 5), ("DeadTree", 3)],
    "jungle": [("Palm", 5), ("Rainforest", 4), ("Fern", 3), ("Banana", 2), ("JungleShrub", 2)],
    "swamp": [("DeadTree", 10)],
    "oasis": [("DatePalm", 5)],
}
