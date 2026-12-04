#!/usr/bin/env python3
"""Draw the crack atlas (src/Ariel.Godot/Weathering/cracks.png) the city ground lays over its paved grounds.

Run: mise run art:crack-textures

The atlas is a GRID x GRID sheet of cells, each one crack drawn across a unit square: a slab of concrete or paving, or
a patch of asphalt. The shaders pick a cell per slab and turn or mirror it (weathering.gdshaderinc, crack_cell), so a
crack stops at the slab's joints as real ones do at control joints. Each crack is a random walk that holds its heading
for a while and then kinks, widest in the middle and tapering to a hair at a free end, with a few finer branches.
Some run joint to joint, some cut across a corner, some die out in the slab, and a few radiate from a struck point.
Red is the crack itself (its coverage, anti-aliased by drawing SUPER times larger), green the grime that collects in a
soft band around it. Cells keep a GUTTER clear at their borders so the mipmaps never bleed one cell into the next.
The drawing is seeded, so the same atlas comes out every run.
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src/Ariel.Godot/Weathering/cracks.png"
GRID = 4
CELL = 256
SUPER = 4
GUTTER = 6 / CELL  # the clear margin round a cell, as a fraction of it
WIDTH = 2.4 / CELL  # the widest a main crack gets, as a fraction of a cell
SEED = 7


def walk(rng: random.Random, start, heading, length, target=None, wander=0.07):
    """A crack's path: short steps that zigzag about a heading which drifts slowly and now and then kinks, steered
    toward target. The zigzag is fresh every step, so the crack is jagged close up and straight from afar."""
    step = 0.01
    points = [start]
    x, y = start
    for _ in range(max(2, int(length / step))):
        if target is not None:
            want = math.atan2(target[1] - y, target[0] - x)
            heading += 0.12 * math.atan2(math.sin(want - heading), math.cos(want - heading))
        heading += rng.gauss(0, wander)
        if rng.random() < 0.04:
            heading += rng.choice((-1, 1)) * rng.uniform(0.35, 0.8)  # a kink where the crack met a hard grain
        jag = rng.gauss(0, 0.45)
        x, y = x + step * math.cos(heading + jag), y + step * math.sin(heading + jag)
        if not (GUTTER <= x <= 1 - GUTTER and GUTTER <= y <= 1 - GUTTER):
            break
        points.append((x, y))
        if target is not None and math.hypot(target[0] - x, target[1] - y) < step:
            break
    return points


def widths(rng: random.Random, n, width, blunt_start, blunt_end):
    """Width at each point: full in the middle, tapering to a hair at a free end, a little uneven along the way."""
    out = []
    for i in range(n):
        t = i / max(n - 1, 1)
        start = 1.0 if blunt_start else min(1.0, t / 0.35) ** 0.7
        end = 1.0 if blunt_end else min(1.0, (1 - t) / 0.35) ** 0.7
        out.append(width * min(start, end) * rng.uniform(0.75, 1.1))
    return out


def stroke(draw: ImageDraw.ImageDraw, points, ws, scale):
    """A tapered polyline: a quad per step and a disc at every joint, so kinks stay closed."""
    for (x0, y0), (x1, y1), w0, w1 in zip(points, points[1:], ws, ws[1:]):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1e-9
        nx, ny = -dy / length, dx / length
        quad = [(x0 + nx * w0 / 2, y0 + ny * w0 / 2), (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
                (x1 - nx * w1 / 2, y1 - ny * w1 / 2), (x0 - nx * w0 / 2, y0 - ny * w0 / 2)]
        draw.polygon([(px * scale, py * scale) for px, py in quad], fill=255)
    for (x, y), w in zip(points, ws):
        r = w / 2 * scale
        draw.ellipse([x * scale - r, y * scale - r, x * scale + r, y * scale + r], fill=255)


def branches(rng: random.Random, draw, points, ws, scale, count):
    """Finer cracks splitting off the main one, tapering to nothing."""
    for _ in range(count):
        if len(points) < 8:
            return
        i = rng.randrange(len(points) // 5, len(points) * 4 // 5)
        (x0, y0), (x1, y1) = points[i - 1], points[i]
        heading = math.atan2(y1 - y0, x1 - x0) + rng.choice((-1, 1)) * rng.uniform(0.4, 1.1)
        path = walk(rng, points[i], heading, rng.uniform(0.1, 0.35), wander=0.12)
        stroke(draw, path, widths(rng, len(path), ws[i] * 0.7, True, False), scale)


def edge_point(rng: random.Random, side):
    """A point on one side of the cell (0 left, 1 top, 2 right, 3 bottom), just inside the gutter."""
    t = rng.uniform(0.15, 0.85)
    lo, hi = GUTTER, 1 - GUTTER
    return [(lo, t), (t, lo), (hi, t), (t, hi)][side]


def inward(side):
    return [0.0, math.pi / 2, math.pi, -math.pi / 2][side]


def crack(rng: random.Random, draw, scale, kind):
    width = WIDTH * rng.uniform(0.6, 1.0)
    if kind == "through":  # joint to joint, across the slab
        a = rng.randrange(4)
        b = (a + rng.choice((1, 2, 2, 3))) % 4
        target = edge_point(rng, b)
        path = walk(rng, edge_point(rng, a), inward(a), 3.0, target)
        ws = widths(rng, len(path), width, True, True)
        stroke(draw, path, ws, scale)
        branches(rng, draw, path, ws, scale, rng.randint(1, 3))
    elif kind == "corner":  # a short crack cutting off a corner
        a = rng.randrange(4)
        b = (a + 1) % 4
        p, q = edge_point(rng, a), edge_point(rng, b)
        corner = [(GUTTER, GUTTER), (1 - GUTTER, GUTTER), (1 - GUTTER, 1 - GUTTER), (GUTTER, 1 - GUTTER)][b]
        p = (p[0] * 0.6 + corner[0] * 0.4, p[1] * 0.6 + corner[1] * 0.4)
        q = (q[0] * 0.6 + corner[0] * 0.4, q[1] * 0.6 + corner[1] * 0.4)
        path = walk(rng, p, math.atan2(q[1] - p[1], q[0] - p[0]), 2.0, q)
        ws = widths(rng, len(path), width * 0.85, True, True)
        stroke(draw, path, ws, scale)
        branches(rng, draw, path, ws, scale, rng.randint(0, 1))
    elif kind == "dying":  # from a joint into the slab, where it runs out
        a = rng.randrange(4)
        path = walk(rng, edge_point(rng, a), inward(a) + rng.uniform(-0.5, 0.5), rng.uniform(0.35, 0.7))
        ws = widths(rng, len(path), width, True, False)
        stroke(draw, path, ws, scale)
        branches(rng, draw, path, ws, scale, rng.randint(1, 2))
    else:  # "struck": three to five arms from a point where something heavy landed
        centre = (rng.uniform(0.35, 0.65), rng.uniform(0.35, 0.65))
        arms = rng.randint(3, 5)
        base = rng.uniform(0, math.tau)
        for i in range(arms):
            heading = base + i * math.tau / arms + rng.uniform(-0.4, 0.4)
            path = walk(rng, centre, heading, rng.uniform(0.2, 0.45))
            ws = widths(rng, len(path), width * 0.8, True, False)
            stroke(draw, path, ws, scale)
            branches(rng, draw, path, ws, scale, rng.randint(0, 1))


KINDS = ["through"] * 7 + ["corner"] * 3 + ["dying"] * 4 + ["struck"] * 2


def build() -> Path:
    rng = random.Random(SEED)
    size = GRID * CELL * SUPER
    core = Image.new("L", (size, size), 0)
    kinds = KINDS[:]
    rng.shuffle(kinds)
    for index, kind in enumerate(kinds):
        cell = Image.new("L", (CELL * SUPER, CELL * SUPER), 0)
        crack(rng, ImageDraw.Draw(cell), CELL * SUPER, kind)
        core.paste(cell, ((index % GRID) * CELL * SUPER, (index // GRID) * CELL * SUPER))
    core = core.resize((GRID * CELL, GRID * CELL), Image.BOX)
    # Grime: a soft band round each crack, stronger close in. Blurred per cell so no cell's grime reaches another.
    grime = Image.new("L", core.size, 0)
    for index in range(GRID * GRID):
        box = ((index % GRID) * CELL, (index // GRID) * CELL, (index % GRID + 1) * CELL, (index // GRID + 1) * CELL)
        cell = core.crop(box).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(3.5))
        grime.paste(cell, box[:2])
    g = np.asarray(grime, dtype=np.float32)
    g = np.clip(g / max(np.percentile(g[g > 0], 95), 1) * 255, 0, 255)
    rgb = np.dstack([np.asarray(core), g.astype(np.uint8), np.zeros_like(np.asarray(core))])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb, "RGB").save(OUT, optimize=True)
    return OUT


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(build().relative_to(ROOT))


if __name__ == "__main__":
    main()
