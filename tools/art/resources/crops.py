"""Field crops drawn as stalks: alpha-cut cards painted with stems, ears and blades, standing in rows over a solid
base, as foliage is drawn in games. The base gives the plot its mass and colour from afar, where thin stalks thin out
once the texture is minified; the cards give it an edge of standing stalks and a ragged top up close.

- wheat: rows of ripe wheat over a low golden block, the stalks' ears and awns showing along each row, and sheaves
  stooked at the field's edge;
- rice: wild rice in a natural marsh pond, clumps of bright blades with nodding heads through the shallows and
  along its muddy margin.

A field or pond is one "contour..." part: the renderer bends it over the ground vertex by vertex, each vertex kept at
its height above the ground at its own place, so it needs no flat foundation and rolls with the land. Cards and bases
are shaded by height (dark at the foot), not by the occlusion bake, which would dim every card where its neighbours
stand close.
"""
from __future__ import annotations

import math
from functools import cache

import numpy as np
from PIL import Image, ImageDraw

from .geometry import cards
from .ground import Plot, by_height, surface
from .noise import fbm, periodic
from .writer import Material, Part

SIZE = 256
SUPERSAMPLE = 4


def _rgb(hex_colour: int) -> np.ndarray:
    return np.array([(hex_colour >> 16) & 255, (hex_colour >> 8) & 255, hex_colour & 255], float)


def _lerp(a: int, b: int, t: float) -> tuple[int, int, int, int]:
    c = _rgb(a) * (1 - t) + _rgb(b) * t
    return (*(int(max(0, min(255, round(v)))) for v in c), 255)


def _cut(canvas: Image.Image) -> Image.Image:
    """Downsample a supersampled card, cut its alpha hard at a half and bleed the kept colour into the cut pixels, so
    a minified card keeps its colour at the edges instead of darkening toward the transparent black."""
    small = canvas.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    data = np.asarray(small).copy()
    keep = data[..., 3] >= 128
    data[..., 3] = np.where(keep, 255, 0)
    if keep.any():
        data[~keep, :3] = data[keep, :3].mean(axis=0).astype(np.uint8)
    return Image.fromarray(data, "RGBA")


def _image(pixels: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGB")


# --- textures ---------------------------------------------------------------------------------------------------

@cache
def wheat_top() -> Image.Image:
    """Ripe wheat from above, for the field's base: golden, streaked along the rows (u), flecked with pale ears."""
    streak = periodic((SIZE, SIZE), 2, 401, stretch=6)
    ears = np.clip(periodic((SIZE, SIZE), 1.5, 402) * 3 - 1.6, 0, 1)
    gaps = np.clip(periodic((SIZE, SIZE), 2, 403) * 3 - 2.1, 0, 1)
    base = _rgb(0xD69A30)[None, None] * (0.88 + 0.2 * streak)[..., None]
    base = base * (1 - ears[..., None]) + _rgb(0xF2C460)[None, None] * ears[..., None]
    return _image(base * (1 - 0.35 * gaps[..., None]))


@cache
def wheat_stalks() -> Image.Image:
    """A card of ripe wheat: a dense stand of stems, greener at the foot, each topped by a fat ear of grains in two
    rows and a brush of awns, the ears at staggered heights so the row's top is ragged."""
    s = SIZE * SUPERSAMPLE
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rng = np.random.default_rng(4301)
    stalks = 22
    ears = []
    for k in range(stalks):
        x0 = (k + rng.uniform(0.1, 0.9)) / stalks
        top = rng.uniform(0.2, 0.42)
        lean = rng.uniform(-0.07, 0.07)
        # The stem, in segments from the foot up, warming from straw-green to gold.
        steps = 8
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            y0, y1 = 1 - (1 - top) * t0, 1 - (1 - top) * t1
            xa, xb = x0 + lean * t0 * t0, x0 + lean * t1 * t1
            draw.line([(xa * s, y0 * s), (xb * s, y1 * s)], fill=_lerp(0x7E7A2E, 0xC88A2A, t1), width=int(0.016 * s))
        ears.append((x0 + lean, top, lean))
        if k % 2 == 0:
            # A blade from the lower stem, arching out.
            side = rng.choice([-1, 1])
            y = rng.uniform(0.6, 0.85)
            pts = [((x0 + side * 0.12 * t) * s, (y - 0.12 * math.sin(t * 2.2)) * s) for t in np.linspace(0, 1, 6)]
            draw.line(pts, fill=_lerp(0x8E8A34, 0x8E8A34, 0), width=int(0.012 * s))
    for x, top, lean in ears:
        # The ear: grains either side of its axis, from its foot up to its tip, each with an awn.
        length, width = rng.uniform(0.16, 0.22), 0.028
        tilt = lean * 0.8
        grains = 7
        for g in range(grains):
            t = g / (grains - 1)
            cy = top - length * t + length * 0.1
            cx = x + tilt * t * 0.5
            for side in (-1, 1):
                gx = cx + side * width * 0.5 * (1 - 0.35 * t)
                r = width * (0.62 - 0.2 * t)
                tone = _lerp(0xD88E22, 0xF6C454, 0.3 + 0.7 * rng.uniform() * (side > 0))
                draw.ellipse([(gx - r * 0.75) * s, (cy - r) * s, (gx + r * 0.75) * s, (cy + r) * s], fill=tone)
                ax, ay = gx + side * 0.03 + tilt * 0.2, cy - 0.09
                draw.line([(gx * s, cy * s), (ax * s, ay * s)], fill=_lerp(0xE8BE62, 0xE8BE62, 0),
                          width=int(0.005 * s))
    return _cut(canvas)


@cache
def rice_blades() -> Image.Image:
    """A card of a rice clump: long bright blades fanning up and out from one foot, their tips bending over, and a
    few nodding heads of pale grain."""
    s = SIZE * SUPERSAMPLE
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rng = np.random.default_rng(4401)
    blades = 16
    for k in range(blades):
        spread = (k / (blades - 1) - 0.5) * 2
        angle = spread * 0.75 + rng.uniform(-0.12, 0.12)
        length = rng.uniform(0.7, 0.95) * (1 - 0.25 * abs(spread))
        bend = rng.uniform(0.6, 1.3) * (1 if angle >= 0 else -1)
        x, y = 0.5 + rng.uniform(-0.04, 0.04), 1.0
        pts = [(x, y)]
        segments = 10
        for i in range(segments):
            heading = angle + bend * ((i + 1) / segments) ** 2
            x += math.sin(heading) * length / segments
            y -= math.cos(heading) * length / segments
            pts.append((x, y))
        tip = rng.uniform(0.2, 1.0)
        for i in range(segments):
            t = i / segments
            draw.line([(pts[i][0] * s, pts[i][1] * s), (pts[i + 1][0] * s, pts[i + 1][1] * s)],
                      fill=_lerp(0x2E7A1E, 0x8ED83C, t * tip + (1 - tip) * t * 0.6),
                      width=max(1, int((0.03 * (1 - t) + 0.008) * s)))
    for k in range(4):
        # A head: a stem rising and nodding over, hung with pale grains.
        side = -1 if k % 2 else 1
        x0 = 0.5 + side * rng.uniform(0.05, 0.15)
        top = rng.uniform(0.12, 0.25)
        tip = (x0 + side * 0.16, top + 0.2)
        draw.line([(0.5 * s, s), (x0 * s, top * s), (tip[0] * s, tip[1] * s)], fill=_lerp(0x8CB040, 0x8CB040, 0),
                  width=int(0.01 * s))
        for g in range(7):
            t = g / 6
            gx, gy = x0 + (tip[0] - x0) * t + side * 0.012, top + (tip[1] - top) * t
            r = 0.016
            draw.ellipse([(gx - r) * s, (gy - r * 1.4) * s, (gx + r) * s, (gy + r * 1.4) * s],
                         fill=_lerp(0xC8CC58, 0xE6DC86, rng.uniform()))
    return _cut(canvas)


@cache
def marsh_mud() -> Image.Image:
    """A marsh's wet margin: dark brown-green mud, glistening in patches, with tufts of sedge."""
    base = _rgb(0x5A4A30)[None, None] * (0.8 + 0.35 * periodic((SIZE, SIZE), 3, 441))[..., None]
    wet = np.clip(periodic((SIZE, SIZE), 6, 443) * 3 - 1.8, 0, 1)[..., None] * 0.5
    base = base * (1 - wet) + _rgb(0x3E3A2A)[None, None] * wet
    sedge = np.clip(periodic((SIZE, SIZE), 2, 442) * 3 - 1.7, 0, 1)[..., None] * 0.8
    return _image(base * (1 - sedge) + _rgb(0x6A8A34)[None, None] * sedge)


@cache
def paddy_water() -> Image.Image:
    """Shallow muddy water reflecting the sky: grey-green, brighter in broad glints."""
    base = _rgb(0x678C90)[None, None] * (0.9 + 0.2 * periodic((SIZE, SIZE), 8, 451))[..., None]
    glint = np.clip(periodic((SIZE, SIZE), 5, 452, stretch=3) * 3 - 1.9, 0, 1)[..., None] * 0.6
    return _image(base * (1 - glint) + _rgb(0xD0E4EC)[None, None] * glint)


WHEAT_TOP = Material("WheatTop", texture=wheat_top(), roughness=0.95)
WHEAT_STALKS = Material("WheatStalks", texture=wheat_stalks(), roughness=0.95, cutout=0.4)
RICE_BLADES = Material("RiceBlades", texture=rice_blades(), roughness=0.9, cutout=0.4)
MUD = Material("MarshMud", texture=marsh_mud(), roughness=0.6)
WATER = Material("PaddyWater", texture=paddy_water(), roughness=0.08, metallic=0.1)


# --- wheat ------------------------------------------------------------------------------------------------------

def wheat_field(name: str, plot: Plot, rows: int, base: float, height: float, seed: int, spacing: float = 0.8,
                step: float = 0.008) -> Part:
    """Rows of wheat cards along x over a low golden block. Each row is two staggered lines of cards turned a little
    off the row, with short cards across it, so the stand looks full from any heading; the stalks stand shorter
    toward the field's edge."""
    rng = np.random.default_rng(seed)
    phase = rng.uniform(0, 10)

    def block(x, z):
        lumps = fbm(np.stack([x.ravel() * 40, z.ravel() * 40, np.full(x.size, phase)], 1), octaves=3)
        # The block thins to nothing at the field's edge, where the stalks stand straight out of the ground.
        rim = np.clip((1 - plot.reach(x, z)) / 0.25, 0, 1)
        return base * rim * rim * (3 - 2 * rim) * (0.85 + 0.3 * lumps.reshape(x.shape))

    def rim(x, z):
        return 0.8 + 0.2 * min(1.0, float(1 - plot.reach(x, z)) / 0.2)

    quads = []
    pitch = 2 * plot.half_z / rows
    width = 0.05
    for r in range(rows):
        z_row = -plot.half_z + pitch * (r + 0.5)
        for line in (0, 1):
            x = -plot.half_x * 1.2 + width * 0.5 * line
            while x < plot.half_x * 1.2:
                z = z_row + (line - 0.5) * pitch * 0.35 + rng.uniform(-0.004, 0.004)
                if plot.reach(x, z) < 0.93:
                    quads.append((x, z, width * rng.uniform(0.95, 1.15), height * rng.uniform(0.85, 1.1) * rim(x, z),
                                  rng.uniform(-0.3, 0.3), rng.uniform(-0.12, 0.12)))
                x += width * spacing
        x = -plot.half_x
        while x < plot.half_x:
            z = z_row + rng.uniform(-0.01, 0.01)
            if plot.reach(x, z) < 0.88:
                quads.append((x, z, pitch * 0.7, height * rng.uniform(0.85, 1.0) * rim(x, z),
                              math.pi / 2 + rng.uniform(-0.4, 0.4)))
            x += rng.uniform(0.05, 0.08) * spacing / 0.8
    floor = by_height(surface(plot, block, tile=0.08, step=step, skirt=0.012), -0.002, base, 0.7)
    return Part(name, (0, 0, 0)).add(WHEAT_TOP, floor).add(WHEAT_STALKS, cards(quads))


def wheat() -> list[Part]:
    # A sparser stand than a farm's: six rows, cards spaced wider apart along them. Centred, so the plot can spread as
    # far as the tile's clear ground allows.
    field = wheat_field("contour_field", Plot(0.257, 0.204, 410), rows=6, base=0.022, height=0.075, seed=411,
                        spacing=1.15)
    return [field]


# --- rice -------------------------------------------------------------------------------------------------------

def marsh(name: str, plot: Plot, clumps: int, height: float, seed: int) -> Part:
    """A natural marsh pond: shallow water in an irregular hollow, ringed by a margin of wet mud, with wild rice
    growing in clumps of two crossed blade cards scattered through the shallows and along the margin, thickest near
    the edge where the water is shallowest."""
    rng = np.random.default_rng(seed)
    margin = Plot(plot.half_x * 1.18, plot.half_z * 1.22, plot.seed)
    quads, found = [], []
    tries = 0
    while len(found) < clumps and tries < clumps * 40:
        tries += 1
        x, z = rng.uniform(-1, 1) * margin.half_x * 1.2, rng.uniform(-1, 1) * margin.half_z * 1.2
        r = float(margin.reach(x, z))
        # Most clumps near the water's edge, fewer in the open middle and none past the mud.
        if r > 0.92 or rng.uniform() > 0.25 + 0.75 * r ** 2:
            continue
        if any((x - a) ** 2 + (z - b) ** 2 < 0.018 ** 2 for a, b in found):
            continue
        found.append((x, z))
        h = height * rng.uniform(0.75, 1.15)
        yaw = rng.uniform(0, math.pi)
        quads += [(x, z, h * 0.9, h, yaw), (x, z, h * 0.9, h, yaw + math.pi / 2)]
    blades = cards(quads)
    blades.positions[:, 1] -= 0.004  # rooted under the water and in the mud
    water = surface(plot, lambda x, z: np.full(x.shape, 0.004), tile=0.12, skirt=0.003)
    water.shade = np.ones(len(water.positions))
    # The mud lies just over the ground, sinking to it at its rim under the grass.
    mud = surface(margin, lambda x, z: 0.002 * (1 - np.clip((margin.reach(x, z) - 0.8) / 0.18, 0, 1)), tile=0.1,
                  skirt=0.012)
    mud.shade = np.full(len(mud.positions), 0.9)
    return Part(name, (0, 0, 0)).add(MUD, mud).add(WATER, water).add(RICE_BLADES, blades)


def rice() -> list[Part]:
    pond = marsh("contour_marsh", Plot(0.241, 0.182, 460), clumps=64, height=0.06, seed=461)
    pond.offset = (-0.01, 0, -0.01)
    return [pond]


MODELS = {
    "wheat": wheat,
    "rice": rice,
}
