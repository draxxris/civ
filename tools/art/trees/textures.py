"""Procedural tree textures: toon ramps, alpha-cut frond atlases and tileable bark, painted with numpy and Pillow
from fixed seeds, so every run writes the same bytes (the renderer shares a texture between models only when its pixels
match).

The foliage is drawn for the strategy map's distance, in a few flat tones: a crown's solids sample a ramp of hard
bands (ramp), and fronds are solid serrated shapes, one tone per atlas tile (mesh.Atlas). Nothing is fine enough to
speckle or shimmer once minified. The client draws these colours as they are (their materials say so, see
tree_models.py) rather than grading them as it does the pack props. Barks wrap once around a branch (u) and repeat along
it (v); they tile in both directions because their noise is filtered white noise on a torus.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SUPERSAMPLE = 4


def _rgb(hex_colour: int):
    return (hex_colour >> 16 & 255, hex_colour >> 8 & 255, hex_colour & 255)


def _shade(colour, factor: float):
    return tuple(max(0, min(255, round(c * factor))) for c in colour)


def _bleed_edges(data: np.ndarray, passes: int = 8) -> np.ndarray:
    """Dilate RGB from opaque pixels into adjacent transparent pixels so mipmaps do not darken or halo cut edges."""
    rgb = data[..., :3].astype(np.float32)
    valid = data[..., 3] > 0
    if not valid.any():
        return data
    for _ in range(passes):
        if valid.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(valid.shape, dtype=np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                shifted_v = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
                if dy == -1:
                    shifted_v[-1, :] = False
                elif dy == 1:
                    shifted_v[0, :] = False
                if dx == -1:
                    shifted_v[:, -1] = False
                elif dx == 1:
                    shifted_v[:, 0] = False
                shifted_rgb = np.roll(np.roll(rgb, dy, axis=0), dx, axis=1)
                acc += shifted_rgb * shifted_v[..., None]
                cnt += shifted_v
        fill = (~valid) & (cnt > 0)
        if not fill.any():
            break
        rgb[fill] = acc[fill] / cnt[fill, None]
        valid[fill] = True
    if not valid.all():
        rgb[~valid] = rgb[valid].mean(axis=0)
    data[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return data


def _finish(canvas: Image.Image, size) -> Image.Image:
    """Downsample a supersampled canvas and cut its alpha hard at one half, the material's cutoff, so the stored
    colour under every kept pixel is the painted colour, not a blend with the transparent background."""
    small = canvas.resize(size, Image.Resampling.LANCZOS)
    data = np.asarray(small).copy()
    data[..., 3] = np.where(data[..., 3] >= 128, 255, 0)
    _bleed_edges(data)
    return Image.fromarray(data, "RGBA")


def _ramp_colour(tones: list[tuple[int, int, int]], t: float) -> tuple[int, int, int]:
    """Smoothly sample a colour ramp in 0..1."""
    t = max(0.0, min(1.0, t)) * (len(tones) - 1)
    i = min(len(tones) - 2, int(t))
    f = t - i
    c0, c1 = tones[i], tones[i + 1]
    return (
        round(c0[0] + (c1[0] - c0[0]) * f),
        round(c0[1] + (c1[1] - c0[1]) * f),
        round(c0[2] + (c1[2] - c0[2]) * f),
    )


def _draw_lobe(draw: ImageDraw.ImageDraw, x: float, y: float, angle: float, length: float, width: float,
               colour: tuple[int, int, int]):
    """A broad, smooth painterly bough-plume lobe rooted at (x, y) pointing along angle."""
    ca, sa = math.cos(angle), math.sin(angle)
    px, py = -sa, ca
    # Broad, rounded stylized leaf-pad silhouette: clean at both close and zoomed-out distances.
    profile = (
        (0.00, 0.26),
        (0.20, 0.52),
        (0.50, 0.50),
        (0.76, 0.36),
        (0.93, 0.18),
        (1.00, 0.00),
        (0.93, -0.18),
        (0.76, -0.36),
        (0.50, -0.50),
        (0.20, -0.52),
        (0.00, -0.26),
    )
    pts = [(x + ca * (u * length) + px * (w * width), y + sa * (u * length) + py * (w * width)) for u, w in profile]
    draw.polygon(pts, fill=(*colour, 255))


def conifer_bough_atlas(tones: list[int], seed: int, *, size: int = 384, twig: int = 0x6B452E) -> Image.Image:
    """A 2x2 atlas of clean, bold hand-painted stylised conifer boughs.

    Each tile runs from the trunk attachment at the top (v = 0) to the drooping outer tip at the bottom (v = 1).
    Built from a small number of broad, sweeping plumes with smooth painterly shading (soft dark core to sunlit
    tips) rather than fine needle speckle, so boughs read cleanly at both close and strategy-map zoom levels.
    """
    ss = 2
    tile_px = (size // 2) * ss
    canvas = Image.new("RGBA", (tile_px * 2, tile_px * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tones = [_rgb(c) for c in tones]
    twig_rgb = _rgb(twig)

    # (shade_bias, width_scale, side_pairs)
    specs = (
        (0.94, 1.06, 4),  # 0: broad, shaded lower bough
        (0.98, 1.00, 4),  # 1: mid-canopy bough A
        (1.01, 0.98, 3),  # 2: mid-canopy bough B (bolder, fewer plumes)
        (1.06, 0.86, 3),  # 3: sunlit upper/spire bough
    )

    for index, (shade_bias, width_scale, pairs) in enumerate(specs):
        rng = random.Random(seed + index * 131)
        ox = (index % 2) * tile_px
        oy = (index // 2) * tile_px

        def pt(u: float, v: float, ox=ox, oy=oy):
            return ox + u * tile_px, oy + v * tile_px

        # Build a small set of bold, sweeping side plumes plus a lush central tip plume.
        plumes = []
        for k in range(pairs):
            t = 0.14 + 0.58 * k / max(pairs - 1, 1)
            envelope = math.sin(math.pi * min(1.0, 0.18 + 0.82 * t)) ** 0.55
            for side in (-1, 1):
                st = max(0.08, min(0.80, t + rng.uniform(-0.035, 0.035)))
                length = (0.24 + 0.24 * envelope) * width_scale * rng.uniform(0.88, 1.12)
                width = length * rng.uniform(0.46, 0.54)
                spread = math.radians(rng.uniform(30, 46) * (1.0 - 0.35 * t))
                angle = math.pi / 2 - side * spread
                plumes.append((0.5 + side * 0.02, st, angle, length, width, t))
        # Terminal tip plumes: central point flanked by two slightly shorter drooping shoulders.
        plumes.append((0.46, 0.66, math.pi / 2 + 0.22, 0.28 * width_scale, 0.14 * width_scale, 0.86))
        plumes.append((0.54, 0.66, math.pi / 2 - 0.22, 0.28 * width_scale, 0.14 * width_scale, 0.86))
        plumes.append((0.50, 0.68, math.pi / 2, 0.31 * width_scale, 0.16 * width_scale, 0.94))

        # Pass 1: Broad, cohesive base silhouette in smooth shadow-to-mid tones (no micro-gaps).
        _draw_lobe(draw, *pt(0.5, 0.06), math.pi / 2, 0.84 * tile_px, 0.34 * width_scale * tile_px,
                   _ramp_colour(rgb_tones, 0.32 * shade_bias))
        for u0, v0, ang, length, width, t in plumes:
            col = _ramp_colour(rgb_tones, (0.28 + 0.24 * t) * shade_bias)
            _draw_lobe(draw, *pt(u0, v0), ang, length * tile_px, width * 1.15 * tile_px, col)

        # Subtle warm stem right at the trunk attachment.
        draw.line([pt(0.5, 0.03), pt(0.5, 0.26)], fill=(*twig_rgb, 255), width=max(2, int(0.026 * tile_px)))

        # Pass 2: Smooth mid-tone sculpted plumes layered cleanly over the shaded base.
        for u0, v0, ang, length, width, t in plumes:
            su = u0 + math.cos(ang) * length * 0.16
            sv = v0 + math.sin(ang) * length * 0.16
            col = _ramp_colour(rgb_tones, (0.48 + 0.26 * t) * shade_bias)
            _draw_lobe(draw, *pt(su, sv), ang, length * 0.84 * tile_px, width * 0.82 * tile_px, col)

        # Pass 3: Soft sunlit highlights on the outer/upper half of each plume and center ridge.
        for u0, v0, ang, length, width, t in plumes:
            su = u0 + math.cos(ang) * length * 0.34
            sv = v0 + math.sin(ang) * length * 0.34
            col = _ramp_colour(rgb_tones, (0.68 + 0.24 * t) * shade_bias)
            _draw_lobe(draw, *pt(su, sv), ang, length * 0.62 * tile_px, width * 0.54 * tile_px, col)

        _draw_lobe(draw, *pt(0.5, 0.22), math.pi / 2, 0.66 * tile_px, 0.18 * width_scale * tile_px,
                   _ramp_colour(rgb_tones, 0.74 * shade_bias))

    # Gently soften RGB shading inside the crisp alpha mask for a calm, painterly finish.
    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=1.6))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    # Light longitudinal AO (ScatterRenderer.DarkenBase already shades the lower crown).
    v_tile = (np.arange(tile_px * 2) % tile_px) / float(tile_px)
    ao = 0.88 + 0.16 * (v_tile ** 0.85)
    arr[..., :3] *= ao[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def conifer_bough_lod_atlas(tones: list[int], seed: int, *, size: int = 128) -> Image.Image:
    """A calm, low-frequency 2x2 far-LOD bough atlas for zoomed-out strategy views.

    Broad, softly scalloped bough pads painted with a smooth two-tone gradient and no fine inner strokes,
    so zoomed-out forests read as plush painterly canopy masses without visual noise or alpha shimmer.
    """
    ss = 2
    tile_px = (size // 2) * ss
    canvas = Image.new("RGBA", (tile_px * 2, tile_px * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tones = [_rgb(c) for c in tones]

    specs = (
        (0.94, 1.08),  # 0: broad lower pad
        (0.99, 1.02),  # 1: mid pad A
        (1.01, 0.98),  # 2: mid pad B
        (1.07, 0.88),  # 3: sunlit upper/spire pad
    )
    for index, (shade_bias, width_scale) in enumerate(specs):
        rng = random.Random(seed + index * 197)
        ox = (index % 2) * tile_px
        oy = (index // 2) * tile_px

        def pt(u: float, v: float, ox=ox, oy=oy):
            return ox + u * tile_px, oy + v * tile_px

        base_col = _ramp_colour(rgb_tones, 0.42 * shade_bias)
        mid_col = _ramp_colour(rgb_tones, 0.62 * shade_bias)
        tip_col = _ramp_colour(rgb_tones, 0.82 * shade_bias)

        # Single lush, broadly scalloped silhouette (central pad + 2 soft side shoulders).
        _draw_lobe(draw, *pt(0.5, 0.04), math.pi / 2, 0.92 * tile_px, 0.56 * width_scale * tile_px, base_col)
        for side in (-1, 1):
            ang = math.pi / 2 - side * math.radians(rng.uniform(22, 30))
            _draw_lobe(draw, *pt(0.5 + side * 0.04, 0.20), ang, 0.62 * width_scale * tile_px,
                       0.34 * width_scale * tile_px, base_col)
            _draw_lobe(draw, *pt(0.5 + side * 0.06, 0.34), ang * 0.96 + (math.pi / 2) * 0.04,
                       0.52 * width_scale * tile_px, 0.26 * width_scale * tile_px, mid_col)

        # Smooth sunlit upper body and tip glow.
        _draw_lobe(draw, *pt(0.5, 0.18), math.pi / 2, 0.74 * tile_px, 0.42 * width_scale * tile_px, mid_col)
        _draw_lobe(draw, *pt(0.5, 0.36), math.pi / 2, 0.56 * tile_px, 0.30 * width_scale * tile_px, tip_col)

    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=2.8))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    v_tile = (np.arange(tile_px * 2) % tile_px) / float(tile_px)
    ao = 0.90 + 0.14 * (v_tile ** 0.85)
    arr[..., :3] *= ao[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def _draw_puff_dab(draw: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float, angle: float,
                   colour: tuple[int, int, int]):
    """A soft, organic rotated leaf-cluster dab (10-point rounded oval) for painterly broadleaf puffs."""
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for k in range(10):
        a = math.tau * k / 10
        lx, ly = math.cos(a) * rx, math.sin(a) * ry
        pts.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
    draw.polygon(pts, fill=(*colour, 255))


def _draw_leaf(draw: ImageDraw.ImageDraw, cx: float, cy: float, angle: float, length: float, width: float,
               colour: tuple[int, int, int]):
    """A stylised pointed-oval leaf rooted at (cx, cy) pointing outward along angle."""
    ca, sa = math.cos(angle), math.sin(angle)
    px, py = -sa, ca
    # Plump, pointed leaf silhouette (8 points): clearly reads as a leaf while staying chunky for AlphaScissor.
    profile = (
        (0.00, 0.00),
        (0.22, 0.36),
        (0.52, 0.50),
        (0.80, 0.34),
        (1.00, 0.00),
        (0.80, -0.34),
        (0.52, -0.50),
        (0.22, -0.36),
    )
    pts = [(cx + ca * (u * length) + px * (w * width), cy + sa * (u * length) + py * (w * width)) for u, w in profile]
    draw.polygon(pts, fill=(*colour, 255))


def broadleaf_puff_atlas(tones: list[int], seed: int, *, size: int = 384) -> Image.Image:
    """A 2x2 atlas of stylised hand-painted broadleaf foliage clusters.

    Each tile is an open, feathery cluster of distinct stylised leaves radiating from an organic core (rather than
    a solid round disc), so overlapping cards read as lush leafy crowns up close. Tiles step from shaded underside
    (tile 0) through mid-canopy (tiles 1-2) to luminous sunlit crown-top (tile 3).
    """
    ss = 2
    tile_px = (size // 2) * ss
    canvas = Image.new("RGBA", (tile_px * 2, tile_px * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tones = [_rgb(c) for c in tones]

    # (tone_offset, outer_leaves, inner_leaves)
    specs = (
        (-0.20, 14, 12),  # 0: shaded underside leaf cluster
        (-0.02, 15, 13),  # 1: mid-canopy leaf cluster A
        (0.06, 14, 12),   # 2: mid-canopy leaf cluster B
        (0.20, 15, 13),   # 3: sunlit crown-top leaf cluster
    )

    for index, (tone_offset, outer_n, inner_n) in enumerate(specs):
        rng = random.Random(seed + index * 173)
        ox = (index % 2) * tile_px
        oy = (index // 2) * tile_px

        def pt(u: float, v: float, ox=ox, oy=oy):
            return ox + u * tile_px, oy + v * tile_px

        def col(t: float, tone_offset=tone_offset):
            return _ramp_colour(rgb_tones, max(0.04, min(1.0, t + tone_offset)))

        # Pass 1: Shaded outer ring of radiating pointed leaves (creates a genuinely leafy, ruffled silhouette).
        for k in range(outer_n):
            a = math.tau * k / outer_n + rng.uniform(-0.18, 0.18)
            dist = rng.uniform(0.10, 0.19)
            u = 0.50 + math.cos(a) * dist
            v = 0.50 + math.sin(a) * dist
            leaf_len = rng.uniform(0.24, 0.31) * tile_px
            leaf_w = leaf_len * rng.uniform(0.54, 0.68)
            # Upper leaves (smaller v) catch more sky light than lower leaves.
            light = 0.22 + 0.28 * (1.0 - (v + math.sin(a) * 0.18)) + rng.uniform(-0.04, 0.04)
            _draw_leaf(draw, *pt(u, v), a + rng.uniform(-0.28, 0.28), leaf_len, leaf_w, col(light))

        # Pass 2: Mid-tone overlapping leaves filling the interior body with soft depth.
        for k in range(inner_n):
            a = math.tau * k / inner_n + rng.uniform(-0.25, 0.25)
            dist = rng.uniform(0.04, 0.14)
            u = 0.50 + math.cos(a) * dist
            v = 0.49 + math.sin(a) * dist
            leaf_len = rng.uniform(0.20, 0.27) * tile_px
            leaf_w = leaf_len * rng.uniform(0.56, 0.70)
            light = 0.46 + 0.28 * (1.0 - v) + rng.uniform(-0.05, 0.05)
            _draw_leaf(draw, *pt(u, v), a + rng.uniform(-0.35, 0.35), leaf_len, leaf_w, col(light))

        # Pass 3: Sunlit highlight leaves on the upper/outer crown of the cluster.
        for k in range(9):
            a = -math.pi * 0.95 + math.pi * 0.90 * (k / 8.0) + rng.uniform(-0.20, 0.20)
            dist = rng.uniform(0.03, 0.15)
            u = 0.50 + math.cos(a) * dist
            v = 0.45 + math.sin(a) * dist * 0.85
            leaf_len = rng.uniform(0.16, 0.23) * tile_px
            leaf_w = leaf_len * rng.uniform(0.55, 0.68)
            light = 0.74 + 0.24 * (1.0 - v) + rng.uniform(-0.04, 0.04)
            _draw_leaf(draw, *pt(u, v), a + rng.uniform(-0.30, 0.30), leaf_len, leaf_w, col(light))

    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=1.0))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    v_tile = (np.arange(tile_px * 2) % tile_px) / float(tile_px)
    grad = 1.06 - 0.16 * v_tile
    arr[..., :3] *= grad[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def broadleaf_puff_lod_atlas(tones: list[int], seed: int, *, size: int = 128) -> Image.Image:
    """A calm, low-frequency 2x2 far-LOD broadleaf puff atlas for zoomed-out strategy views."""
    ss = 2
    tile_px = (size // 2) * ss
    canvas = Image.new("RGBA", (tile_px * 2, tile_px * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tones = [_rgb(c) for c in tones]

    for index, tone_offset in enumerate((-0.16, 0.0, 0.06, 0.20)):
        rng = random.Random(seed + index * 211)
        ox = (index % 2) * tile_px
        oy = (index // 2) * tile_px

        def pt(u: float, v: float, ox=ox, oy=oy):
            return ox + u * tile_px, oy + v * tile_px

        def col(t: float, tone_offset=tone_offset):
            return _ramp_colour(rgb_tones, max(0.08, min(1.0, t + tone_offset)))

        # Smooth, softly scalloped cloud pad with a clean two-tone top-lit gradient.
        _draw_puff_dab(draw, *pt(0.50, 0.52), 0.34 * tile_px, 0.32 * tile_px, 0.0, col(0.38))
        for k in range(6):
            a = math.tau * k / 6 + rng.uniform(-0.15, 0.15)
            u = 0.50 + math.cos(a) * 0.20
            v = 0.50 + math.sin(a) * 0.19
            _draw_puff_dab(draw, *pt(u, v), 0.21 * tile_px, 0.19 * tile_px, a, col(0.42 + 0.18 * (1.0 - v)))
        _draw_puff_dab(draw, *pt(0.50, 0.44), 0.28 * tile_px, 0.24 * tile_px, 0.0, col(0.64))
        _draw_puff_dab(draw, *pt(0.50, 0.36), 0.20 * tile_px, 0.16 * tile_px, 0.0, col(0.84))

    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=2.8))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    v_tile = (np.arange(tile_px * 2) % tile_px) / float(tile_px)
    grad = 1.05 - 0.13 * v_tile
    arr[..., :3] *= grad[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def ramp(tones: list[int], width: int = 64) -> Image.Image:
    """A toon ramp: the tones side by side, darkest at the left, in equal hard bands. A crown vertex samples it at its
    light (mesh.tone_uv), so shading steps between a few flat colours instead of shading smoothly."""
    data = np.zeros((4, width, 4), np.uint8)
    for x in range(width):
        data[:, x, :3] = _rgb(tones[min(len(tones) - 1, x * len(tones) // width)])
    data[..., 3] = 255
    return Image.fromarray(data, "RGBA")


def frond_atlas(tiles: list[int], seed: int, *, size: int = 384, leaflets: int = 10,
                droop: float = 0.55) -> Image.Image:
    """A 4x1 atlas of hand-painted stylised palm/fern fronds.

    Each tile runs from the frond's stem at the top (v = 0) to its arching tip at the bottom (v = 1).
    The first three tiles step from shaded lower fronds through mid-canopy to sunlit young fronds; the
    fourth tile is a warm dry frond. Painted with layered curved leaflets, a visible warm central rib,
    and soft base-to-tip shading rather than a flat single-colour cutout.
    """
    columns = len(tiles)
    ss = 2
    tile_w, tile_h = (size // columns) * ss, size * ss
    canvas = Image.new("RGBA", (tile_w * columns, tile_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tiles = [_rgb(c) for c in tiles]
    rng = random.Random(seed)

    for index, base_rgb in enumerate(rgb_tiles):
        ox = index * tile_w

        def pt(u: float, v: float, ox=ox):
            return ox + u * tile_w, v * tile_h

        # Build a rich 4-tone local ramp around this tile's hue (deep base -> rich body -> sunlit tip).
        is_dry = index == columns - 1
        dark = _shade(base_rgb, 0.72)
        mid = _shade(base_rgb, 0.94)
        bright = tuple(min(255, round(c * 1.08 + (4 if i == 1 else 2))) for i, c in enumerate(base_rgb))
        tip_hi = tuple(min(255, round(c * 1.16 + (6 if i < 2 else 2))) for i, c in enumerate(base_rgb))
        local_ramp = [dark, mid, bright, tip_hi]
        rib_col = _shade(bright if not is_dry else mid, 0.90)

        # Precompute leaflet pairs down both sides of the central rib.
        blades = []
        for k in range(leaflets):
            t = 0.06 + 0.84 * k / max(leaflets - 1, 1)
            env = math.sin(math.pi * min(1.0, 0.14 + 0.86 * t)) ** 0.58
            for side in (-1, 1):
                vt = max(0.04, min(0.92, t + rng.uniform(-0.02, 0.02)))
                reach = (0.24 + 0.24 * env) * rng.uniform(0.90, 1.08)
                # Sweep forward along the frond as t grows and droop increases.
                sweep = math.radians(52 - 28 * t - droop * 14)
                angle = math.pi / 2 - side * max(math.radians(16), sweep)
                length = reach * tile_w / max(abs(math.cos(angle)), 0.42)
                width = (0.075 + 0.025 * env) * tile_h * rng.uniform(0.9, 1.1)
                blades.append((0.5 + side * 0.02, vt, angle, min(length, tile_h * 0.26), width, t))

        # Pass 1: Broad base leaflets (cohesive silhouette, deeper shade near stem).
        for u0, v0, ang, length, width, t in blades:
            col = _ramp_colour(local_ramp, 0.14 + 0.34 * t)
            _draw_lobe(draw, *pt(u0, v0), ang, length * 1.04, width * 1.15, col)
        # Terminal feathered tip.
        _draw_lobe(draw, *pt(0.5, 0.78), math.pi / 2, tile_h * 0.21, tile_w * 0.26, _ramp_colour(local_ramp, 0.52))

        # Pass 2: Mid-tone sculpted leaflets with subtle per-blade variation.
        for u0, v0, ang, length, width, t in blades:
            col = _ramp_colour(local_ramp, 0.42 + 0.34 * t + rng.uniform(-0.06, 0.06))
            _draw_lobe(draw, *pt(u0, v0), ang, length * 0.94, width * 0.76, col)

        # Pass 3: Sunlit outer leaflet highlights.
        for u0, v0, ang, length, width, t in blades:
            sx = ox + u0 * tile_w + math.cos(ang) * length * 0.32
            sy = v0 * tile_h + math.sin(ang) * length * 0.32
            col = _ramp_colour(local_ramp, 0.70 + 0.28 * t)
            _draw_lobe(draw, sx, sy, ang, length * 0.62, width * 0.44, col)

        # Central tapering rib (rachis).
        for seg in range(6):
            v0, v1 = 0.02 + 0.145 * seg, 0.02 + 0.145 * (seg + 1)
            w = max(2, int((0.055 - 0.007 * seg) * tile_w))
            draw.line([pt(0.5, v0), pt(0.5, v1)], fill=(*rib_col, 255), width=w)

    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=1.2))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    v_norm = np.arange(tile_h) / float(tile_h)
    grad = 0.82 + 0.18 * (v_norm ** 0.8)
    arr[..., :3] *= grad[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def frond_lod_atlas(tiles: list[int], seed: int, *, size: int = 128, droop: float = 0.55) -> Image.Image:
    """A calm, low-frequency 4x1 far-LOD frond atlas with broad, smooth feather silhouettes."""
    columns = len(tiles)
    ss = 2
    tile_w, tile_h = (size // columns) * ss, size * ss
    canvas = Image.new("RGBA", (tile_w * columns, tile_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tiles = [_rgb(c) for c in tiles]

    for index, base_rgb in enumerate(rgb_tiles):
        ox = index * tile_w

        def pt(u: float, v: float, ox=ox):
            return ox + u * tile_w, v * tile_h

        dark = _shade(base_rgb, 0.76)
        mid = _shade(base_rgb, 0.94)
        bright = tuple(min(255, round(c * 1.10 + (4 if i < 2 else 2))) for i, c in enumerate(base_rgb))
        local_ramp = [dark, mid, bright]

        # Single lush, broadly scalloped feather silhouette (5 broad lobes per side, no thin spikes).
        _draw_lobe(draw, *pt(0.5, 0.04), math.pi / 2, tile_h * 0.94, tile_w * 0.62, _ramp_colour(local_ramp, 0.35))
        for k in range(5):
            t = 0.14 + 0.66 * k / 4.0
            env = math.sin(math.pi * min(1.0, 0.18 + 0.82 * t)) ** 0.55
            for side in (-1, 1):
                angle = math.pi / 2 - side * math.radians(34 - 16 * t)
                length = (0.28 + 0.20 * env) * tile_w / max(abs(math.cos(angle)), 0.48)
                _draw_lobe(draw, *pt(0.5, t), angle, min(length, tile_h * 0.30), tile_h * 0.14,
                           _ramp_colour(local_ramp, 0.35 + 0.45 * t))
        _draw_lobe(draw, *pt(0.5, 0.22), math.pi / 2, tile_h * 0.70, tile_w * 0.38, _ramp_colour(local_ramp, 0.78))

    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=2.2))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    v_norm = np.arange(tile_h) / float(tile_h)
    grad = 0.84 + 0.16 * (v_norm ** 0.8)
    arr[..., :3] *= grad[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def banana_atlas(tones: list[int], seed: int, *, size: int = 256) -> Image.Image:
    """A 2x1 atlas of hand-painted tropical banana paddle leaves (shaded lower leaf and sunlit upper leaf)."""
    ss = 2
    tile_w, tile_h = (size // 2) * ss, size * ss
    canvas = Image.new("RGBA", (tile_w * 2, tile_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    rgb_tones = [_rgb(c) for c in tones]

    for index, bias in enumerate((0.88, 1.06)):
        ox = index * tile_w

        def pt(u: float, v: float, ox=ox):
            return ox + u * tile_w, v * tile_h

        def col(t: float, bias=bias):
            return _ramp_colour(rgb_tones, max(0.05, min(1.0, t * bias)))

        # Broad tropical paddle silhouette.
        _draw_lobe(draw, *pt(0.5, 0.04), math.pi / 2, tile_h * 0.94, tile_w * 0.88, col(0.35))
        _draw_lobe(draw, *pt(0.5, 0.16), math.pi / 2, tile_h * 0.78, tile_w * 0.68, col(0.62))
        _draw_lobe(draw, *pt(0.5, 0.28), math.pi / 2, tile_h * 0.58, tile_w * 0.42, col(0.84))
        # Subtle diagonal sunlit leaf-blade ribs.
        for k in range(6):
            t = 0.18 + 0.62 * k / 5.0
            for side in (-1, 1):
                draw.line([pt(0.5, t), pt(0.5 + side * 0.34, t + 0.08)], fill=(*col(0.88), 255),
                          width=max(2, int(0.014 * tile_w)))
        # Crisp bright central midrib.
        draw.line([pt(0.5, 0.03), pt(0.5, 0.90)], fill=(*col(0.98), 255), width=max(3, int(0.042 * tile_w)))

    alpha = canvas.getchannel("A")
    soft_rgb = canvas.convert("RGB").filter(ImageFilter.GaussianBlur(radius=1.4))
    arr = np.dstack([np.asarray(soft_rgb, dtype=np.float32), np.asarray(alpha, dtype=np.float32)])
    v_norm = np.arange(tile_h) / float(tile_h)
    grad = 0.82 + 0.16 * (v_norm ** 0.8)
    arr[..., :3] *= grad[:, None, None]
    arr[..., :3] = np.clip(arr[..., :3], 0, 255)
    return _finish(Image.fromarray(arr.astype(np.uint8), "RGBA"), (size, size))


def _periodic_noise(shape, scale_x: float, scale_y: float, rng: np.random.Generator) -> np.ndarray:
    """White noise low-passed in Fourier space: periodic in both directions, with feature sizes near scale_x by
    scale_y pixels. Normalised to 0..1."""
    h, w = shape
    noise = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None] * scale_y
    fx = np.fft.fftfreq(w)[None, :] * scale_x
    filtered = np.real(np.fft.ifft2(np.fft.fft2(noise) * np.exp(-(fx ** 2 + fy ** 2) * 4)))
    return (filtered - filtered.min()) / (np.ptp(filtered) or 1.0)


def bark(kind: str, seed: int, size: int = 128) -> Image.Image:
    """A tileable bark: "furrowed" (oak, rainforest), "plated" (conifers), "palm" (leaf scars in rings)
    or "weathered" (dead wood)."""
    rng = np.random.default_rng(seed)
    shape = (size, size)
    fine = _periodic_noise(shape, 6, 2, rng)
    coarse = _periodic_noise(shape, 24, 6, rng)
    if kind == "palm":
        y = np.arange(size)[:, None] / size
        rings = 0.5 + 0.5 * np.cos(y * math.tau * 8)
        value = 0.55 + 0.3 * rings ** 3 + 0.15 * fine
        img = np.array(_rgb(0x8A7356), float) * value[..., None]
    elif kind == "plated":
        cracks = np.abs(_periodic_noise(shape, 3, 8, rng) - 0.5) < 0.045
        value = 0.72 + 0.28 * (0.65 * coarse + 0.35 * fine)
        img = np.array(_rgb(0x88563A), float) * value[..., None]
        img[cracks] *= 0.50
    elif kind == "weathered":
        value = 0.6 + 0.4 * fine * (0.6 + 0.4 * coarse)
        img = np.array(_rgb(0x8C8379), float) * value[..., None]
    else:
        # Soft, painted furrows: a warm brown with gentle streaks, not photographic bark.
        furrows = _periodic_noise(shape, 2.5, 14, rng)
        value = 0.72 + 0.28 * (0.7 * furrows + 0.3 * fine)
        img = np.array(_rgb(0x7A5235), float) * value[..., None]
    img = np.clip(img, 0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGB").convert("RGBA")
