"""Turns the baked masks into colour for a material: brushed patches that differ from face to face, a finer layer of flecks and
strokes, a muted olive tint rising unevenly from the ground, a slightly lighter broken tone on the bevels. Colours are plain sRGB
values; nothing is photographic. Marble is the approved marble picture (tools/art/resources/textures.marble, kept as marble_tile.png),
laid on the rock from three sides. Obsidian breaks in shells, which also bend its normal map (relief)."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PIL import Image

from . import noise
from .bake import Maps

MARBLE_TILE = Path(__file__).with_name("marble_tile.png")
SHELL = 0.62  # how far apart, in rock widths, the blows fell that broke a glassy stone
RIPPLES = 7  # how many ripples run out from one
HOLLOW, RIPPLE = 0.16, 0.1  # how far the side of a break leans, and its ripples
MARBLE_SPAN = 1.1  # how far, in rock widths, the marble picture runs before it repeats


@dataclass(frozen=True)
class Material:
    base: tuple  # the face colour
    other: tuple  # the colour that the patches drift toward
    moss: tuple = (0.36, 0.4, 0.25)  # a muted olive, near the stone in value
    face_tone: float = 0.08  # how far the tone of one face differs from another's
    cloud: float = 0.07  # how far the broad brushed patches differ in value
    fleck: float = 0.22  # how dark the fine flecks and strokes are
    moss_foot: float = 0.6  # how green the ground end is
    moss_cap: float = 0.6  # the most green any place gets, so stone always shows through
    moss_reach: float = 0.45  # the height, in rock heights, by which the green has faded out
    foot: float = 0.16  # darker toward the ground
    occlusion: float = 0.4
    bevel_gain: float = 0.12  # how much lighter a bevel is (darker when negative)
    strata: float = 0.0  # horizontal banding
    bands: tuple | None = None  # the colour of the pale bands that run through the stone, a little off the level
    banded: float = 0.0  # how fully the bands take that colour
    speckle: float = 0.0  # how strongly single crystals, dark and pale, stand out
    picture: bool = False  # the colour comes from the marble picture
    shells: float = 0.0  # how strongly the shell-shaped breaks of glass show: hollows ringed by ripples
    roughness: float = 0.85


GRANITE = Material((0.43, 0.42, 0.385), (0.37, 0.365, 0.335))
GRANITE_PALE = replace(GRANITE, base=(0.49, 0.47, 0.44), other=(0.42, 0.41, 0.38), foot=0.2, moss_foot=0.5)
# the grey speckled granite of the stone resource (tools/art/resources/minerals.py)
GRANITE_GREY = Material((0.68, 0.665, 0.64), (0.61, 0.595, 0.575), moss=(0.5, 0.5, 0.42), fleck=0.12, moss_foot=0.25, moss_cap=0.3, moss_reach=0.2, foot=0.12,
                        occlusion=0.3, bevel_gain=0.1, speckle=0.28)
SANDSTONE = Material((0.66, 0.5, 0.34), (0.58, 0.43, 0.3), moss=(0.5, 0.45, 0.25), moss_foot=0.3, moss_cap=0.4, moss_reach=0.35, strata=0.05, foot=0.2)
MARBLE = Material((1.0, 1.0, 1.0), (1.0, 1.0, 1.0), moss=(0.72, 0.76, 0.6), face_tone=0.02, cloud=0.02, fleck=0.0, moss_foot=0.25, moss_cap=0.3, moss_reach=0.12,
                  foot=0.08, occlusion=0.25, bevel_gain=-0.12, picture=True)
# pink rock salt banded with white, of the salt resource too (tools/art/resources/salt.py)
SALT = Material((0.94, 0.63, 0.645), (0.955, 0.73, 0.735), moss=(0.8, 0.64, 0.6), face_tone=0.07, cloud=0.05, fleck=0.04, moss_foot=0.2, moss_cap=0.25,
                moss_reach=0.12, foot=0.06, occlusion=0.18, bevel_gain=0.4, bands=(0.975, 0.9, 0.89), banded=0.8)
# violet black glass, of the obsidian resource too (tools/art/resources/minerals.py)
OBSIDIAN = Material((0.2, 0.185, 0.245), (0.27, 0.235, 0.36), moss=(0.2, 0.19, 0.17), face_tone=0.3, cloud=0.12, fleck=0.0, moss_foot=0.2, moss_cap=0.25,
                    moss_reach=0.12, foot=0.1, occlusion=0.3, bevel_gain=0.36, shells=1.0, roughness=0.3)
MATERIALS = {"granite": GRANITE, "granite_pale": GRANITE_PALE, "granite_grey": GRANITE_GREY, "marble": MARBLE, "sandstone": SANDSTONE, "salt": SALT, "obsidian": OBSIDIAN}


def _brushed(x: np.ndarray, edge: float) -> np.ndarray:
    """Noise turned into patches with defined edges, -1 to 1, as a brush leaves them."""
    return noise.smoothstep(-edge, edge, x) * 2 - 1


def _bands(p: np.ndarray, seed: int) -> np.ndarray:
    """How far each point lies in a pale band, 0..1: layers of uneven thickness, a little aslant and wavering, that fade out along their length."""
    level = p @ np.array([0.24, 0.14, 0.96]) + 0.07 * noise.fbm(p, 0.7, 2, seed + 30)
    layer = noise.value(np.stack([p[:, 0] * 0.5, p[:, 1] * 0.5, level * 6.5], axis=1), seed + 31) + 0.35 * noise.value(np.stack([p[:, 0], p[:, 1], level * 19], axis=1), seed + 32)
    return noise.smoothstep(0.12, 0.62, layer) * noise.smoothstep(-0.6, 0.1, noise.fbm(p, 0.5, 2, seed + 33))


def _shells(maps: Maps, seed: int):
    """The breaks of glass: each is a hollow about the point where the blow fell, ringed by ripples. No whole ring shows, only the arcs that
    sweep over a face from a blow some way off. They are strewn at random, unless the shape has scars of its own (Maps.breaks). For each point of the surface, the way out from the blow, how far out it lies (0 to about 1),
    the ripple there (-1 to 1, fading out in places), and the tone of the break (-1 to 1)."""
    valid = maps.rock < 255
    p = maps.position[valid].astype(np.float64)
    if maps.breaks is not None:
        found = maps.breaks[valid].astype(np.float64)
        far = found[:, 3]
        return found[:, :3], far, _ripple(np.maximum(far + 0.03 * noise.fbm(p, 0.3, 2, seed), 0), p, seed), found[:, 4]
    ids = maps.rock[valid]
    shift = np.random.default_rng(seed + 9).uniform(0, 50, (int(ids.max()) + 1, 256, 3))[ids, maps.piece[valid]]  # each piece broke by itself
    bent = p + 0.04 * np.stack([noise.fbm(p, 0.4, 2, seed + k) for k in range(3)], axis=1)
    way, far, own = noise.nearest(bent / SHELL + shift, seed + 3, 3 / (maps.density * SHELL))
    return way / np.maximum(far, 1e-6)[:, None], far, _ripple(far, p + shift, seed), own * 2 - 1


def _ripple(far: np.ndarray, p: np.ndarray, seed: int) -> np.ndarray:
    ripple = np.sin(2 * np.pi * RIPPLES * far ** 0.8) * noise.smoothstep(0.4, 0.65, far)
    return ripple * noise.smoothstep(-0.2, 0.3, noise.fbm(p, 0.4, 2, seed + 6))


def relief(maps: Maps, material: Material, seed: int = 0) -> np.ndarray:
    """The normal map of a set in a material, tangent space, 0..1: the baked one, bent by the breaks of a stone that has them."""
    if not material.shells:
        return maps.normal
    valid = maps.rock < 255
    out, _, ripple, _ = _shells(maps, seed + 40)
    n = maps.normal[valid] * 2.0 - 1
    lean = material.shells * ((HOLLOW if maps.breaks is None else 0.0) + RIPPLE * ripple)  # inward, as the side of a bowl does
    n[:, 0] -= lean * (out * maps.along[valid]).sum(1)
    n[:, 1] -= lean * (out * maps.up[valid]).sum(1)
    bent = maps.normal.copy()
    bent[valid] = n / np.linalg.norm(n, axis=1, keepdims=True) * 0.5 + 0.5
    return bent


def _triplanar(tile: np.ndarray, p: np.ndarray, n: np.ndarray) -> np.ndarray:
    """The picture laid on the points from three sides, each weighted by how squarely the surface faces it."""
    size = tile.shape[0]
    w = np.abs(n) ** 4
    w /= w.sum(axis=1, keepdims=True)
    out = np.zeros((len(p), 3))
    for axis, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):
        u = (p[:, a] / MARBLE_SPAN + 0.13 * axis) % 1.0 * size - 0.5
        v = (p[:, b] / MARBLE_SPAN + 0.29 * axis) % 1.0 * size - 0.5
        x0, y0 = np.floor(u).astype(int), np.floor(v).astype(int)
        fx, fy = (u - x0)[:, None], (v - y0)[:, None]
        x0, x1, y0, y1 = x0 % size, (x0 + 1) % size, y0 % size, (y0 + 1) % size
        c = tile[y0, x0] * (1 - fx) * (1 - fy) + tile[y0, x1] * fx * (1 - fy) + tile[y1, x0] * (1 - fx) * fy + tile[y1, x1] * fx * fy
        out += c * w[:, axis:axis + 1]
    return out


def paint(maps: Maps, material: Material, seed: int = 0, moss_scale: np.ndarray | None = None, blocks: np.ndarray | None = None) -> np.ndarray:
    """The colour atlas, size x size x 3 floats in 0..1 (sRGB); texels no rock lies on are the base colour. moss_scale is how much of the
    material's green each rock gets (1 where omitted). blocks is, per rock, how far the value of each of its pieces differs from the
    others' (0 where omitted); on such a rock the patches do not run on across the joint between pieces, and joints are shaded deeper."""
    valid = maps.rock < 255
    p = maps.position[valid].astype(np.float64)
    tone, nz, bevel, ids = maps.tone[valid], maps.nz[valid], maps.bevel[valid], maps.rock[valid]
    base, other = np.array(material.base), np.array(material.other)
    # brushed patches at two scales, different on every face (the tone of a face moves the pattern); value varies, hue hardly at all
    pieces = maps.piece[valid]
    spread = np.zeros(int(ids.max()) + 1) if blocks is None else np.asarray(blocks, dtype=float)
    own = np.random.default_rng(seed + 77).uniform(-1, 1, (len(spread), 256, 4))[ids, pieces] * (spread[ids] > 0)[:, None]  # each piece's own stone
    where = p + tone[:, None] * np.array([3.1, 5.3, 7.7]) + own[:, :3] * 5
    broad = _brushed(noise.fbm(where, 0.6, 2, seed + 4), 0.14)
    medium = _brushed(noise.fbm(where, 0.22, 2, seed + 5), 0.1)
    mix = ((_brushed(noise.fbm(where, 0.45, 2, seed + 3), 0.12) + 1) / 2)[:, None] * 0.7
    col = base * (1 - mix) + other * mix
    if material.bands is not None:
        col = col + (np.array(material.bands) - col) * (material.banded * _bands(p + own[:, :3], seed))[:, None]
    if material.picture:
        # each piece of a rock is its own stone, so the veins break at the joints; the picture is shrunk to the atlas's own detail first,
        # or its fine grain aliases into speckle
        side = max(32, round(maps.density * MARBLE_SPAN))
        tile = np.asarray(Image.open(MARBLE_TILE).convert("RGB").resize((side, side), Image.BOX), dtype=np.float64) / 255
        shift = np.random.default_rng(seed + 99).uniform(0, MARBLE_SPAN, (int(ids.max()) + 1, 256, 3))
        col = _triplanar(tile, p + shift[ids, maps.piece[valid]], maps.world[valid].astype(np.float64))
    col = col * (1 + spread[ids] * own[:, 3])[:, None]
    col = col * (1 + material.face_tone * tone[:, None]) * (1 + material.cloud * (0.6 * broad + 0.4 * medium))[:, None]
    # a finer layer on top: small darker flecks and short strokes, in clusters
    along, across = noise.unit_axes(seed)
    strokes = noise.smoothstep(0.58, 0.72, noise.value(np.stack([p @ along * 10, p @ across[0] * 46, p @ across[1] * 46], axis=1), seed + 22))
    flecks = noise.smoothstep(0.72, 0.82, noise.value(p * 52, seed + 20))
    clustered = noise.smoothstep(-0.1, 0.4, noise.fbm(p, 0.3, 2, seed + 21))
    col = col * (1 - material.fleck * clustered * (0.6 * strokes + 0.5 * flecks))[:, None]
    if material.speckle:
        crystals = noise.value(p * maps.density / 1.7, seed + 24)  # each about as large as the atlas can show
        dark, pale = noise.smoothstep(0.62, 0.72, crystals), noise.smoothstep(0.62, 0.72, -crystals)
        col = col * (1 - material.speckle * dark + 0.4 * material.speckle * pale)[:, None]
    if material.shells:
        _, far, ripple, own = _shells(maps, seed + 40)
        plain = 0.5 * (far - 0.5) + 0.26 * ripple if maps.breaks is None else 0.7 * (np.clip(far, 0, 1) - 0.3) + 0.4 * ripple
        col = col * (1 + material.shells * (0.35 * own + plain))[:, None]
    if material.strata:
        col = col * (1 + material.strata * noise.fbm(np.stack([p[:, 0] * 0.15, p[:, 1] * 0.15, p[:, 2] * 4.0], axis=1), 1.0, 2, seed + 8)[:, None])
    col = col * (1 - 0.03 * (nz - 0.25))[:, None]
    # olive tint rising unevenly from the ground, strongest at the base and in crevices, its upper edge broken up by the same patches;
    # it never covers a place completely
    tops = np.zeros(int(ids.max()) + 1)
    np.maximum.at(tops, ids, p[:, 2])  # each rock's own height
    height = p[:, 2] / np.maximum(tops[ids], 1e-6)
    reach = material.moss_reach * (0.7 + 0.6 * noise.smoothstep(-0.5, 0.5, noise.fbm(p, 0.3, 2, seed + 10)))
    rise = np.clip(1 - height / reach, 0, 1) ** 1.2 + 0.5 * np.clip(maps.occlusion[valid], 0, 1) * (height < reach)
    scale = np.ones(len(tops)) if moss_scale is None else np.asarray(moss_scale)
    green = np.minimum(material.moss_foot * noise.smoothstep(0.15, 0.85, rise + 0.35 * (0.6 * broad + 0.4 * medium)), material.moss_cap) * scale[ids] * (rise > 0)
    col = col * (1 - green[:, None]) + np.array(material.moss) * green[:, None]
    col = col * (1 - material.foot * (1 - noise.smoothstep(0.0, 0.5, height)) ** 1.5)[:, None]
    shade = material.occlusion * (1 + 0.8 * (spread[ids] > 0))  # the open joints of cut blocks are shaded deeper
    col = col * (1 - shade * np.clip(maps.occlusion[valid] * 1.1, 0, 1) ** 1.6)[:, None]
    # a bevel is a little lighter (or darker), in a thin broken line
    broken = 0.1 + 0.9 * noise.smoothstep(-0.3, 0.3, noise.fbm(p, 0.12, 2, seed + 9))
    col = col + (1 - col if material.bevel_gain > 0 else col) * (material.bevel_gain * bevel * broken)[:, None]
    out = np.tile(base, (maps.size, maps.size, 1))
    out[valid] = np.clip(col, 0, 1)
    return out
