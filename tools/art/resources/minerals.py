"""Mineral resources: rock with the ore showing as itself.

- iron, lead, silver, copper, gold, coal, bauxite, uranium, gems: one shared design, a low outcrop of grey granite with three big chunks of the
  mineral set into it (outcrop.py builds the rocks, ores.py the minerals);
- obsidian: chunks of glassy black, scooped by shell-shaped breaks, and broken pieces;
- marble: white outcrops crossed on one slant by smoky grey veins; stone: weathered granite boulders.

Salt has a module of its own, salt.py.

A resource shows the deposit as found, before anyone works it: no quarried blocks, raked heaps or tools, which
belong to the improvement built on the tile. Rubble at an outcrop's foot is scree, broken off by weather.

Models are authored at the bonus kit's size (about 0.25 world units round the origin; the map draws them larger,
BonusSpot.ModelScale). +Z faces the default camera. Minerals lie on hills and mountains too, and the renderer seats
each part on the ground under its own origin, so an outcrop is several parts, each rock with a deep foot, and loose
ore lies in "ground..." parts, which tilt with the slope.
"""
from __future__ import annotations

import math

import numpy as np

from rockgen import knapped, materials, noise as stone_noise
from rockgen.knapped import Chunk

from . import textures
from .geometry import Mesh, blob, chisel, finish, merge, seat, tilt
from .outcrop import Layout, outcrop
from .writer import Material, Part

TILE = 0.12  # world units a stone texture spans


def rock(size, seed: int, *, cuts: int = 10, depth: float = 0.32, lumps: float = 0.2, bury: float = 0.18,
         pitch: float = 0.0, yaw: float = 0.0, upward: float = 0.2) -> Mesh:
    """A boulder: a lumpy sphere shaved into broad faces, leaned, and set into the ground. Pebbles take fewer
    triangles than boulders."""
    m = blob(size, seed, lumps=lumps, subdivisions=3 if max(size) > 0.04 else 2)
    m = chisel(m, seed + 1, cuts, depth, upward=upward)
    if pitch or yaw:
        m = tilt(m, pitch, yaw)
    return finish(seat(m, bury, foot=0.05))


def scatter(seed: int, count: int, reach: tuple[float, float], make) -> Mesh:
    """Small pieces strewn round a point: make(k, rng) builds the k-th piece about the origin."""
    rng = np.random.default_rng(seed)
    found = []
    for k in range(count):
        a, d = rng.uniform(0, math.tau), rng.uniform(*reach)
        found.append(make(k, rng).transformed(np.eye(3), (math.cos(a) * d, 0.0, math.sin(a) * d)))
    return merge(found)


MARBLE_TILE = 0.42  # most of the biggest rock's width: its broad bands cross a whole rock, so they still read from the strategy camera
MARBLE = Material("Marble", texture=textures.marble(), roughness=0.35, tile=MARBLE_TILE)
GRANITE = Material("Granite", texture=textures.granite(), roughness=0.85)


def obsidian() -> list[Part]:
    """Black volcanic glass: a tall chunk and two lower ones, scooped all over by shell-shaped breaks, with broken pieces lying about. The
    glass is the one the obsidian quarry is cut in. It keeps close about the origin (no roomy): glass comes in modest lumps. Every piece is
    a part of its own, so on a hill each stands upright and sinks into the slope."""
    # The chunk, its size, where it stands, its triangles.
    lumps = {
        "outcrop": (Chunk.raw(1, (1.0, 1.25, 0.8)), 0.253, (-0.165, -0.165), 1100),
        "outcrop_b": (Chunk.raw(2, (1.0, 0.85, 0.8)), 0.2, (0.2, -0.109), 900),
        "outcrop_c": (Chunk.raw(3, (1.0, 1.05, 0.85)), 0.16, (0.144, 0.225), 700),
    }
    for k, (x, z, size) in enumerate(((-0.102, 0.175, 0.073), (-0.029, 0.215, 0.048), (-0.169, 0.222, 0.04), (-0.082, 0.109, 0.035), (-0.135, 0.268, 0.029))):
        lumps[f"piece_{k}"] = Chunk.raw(10 + k, (1.0, 0.55, 0.75), 9, 8), size, (x, z), 140
    chunks, sizes, places, counts = zip(*lumps.values())
    page = knapped.lay(chunks, [chunk.mesh(count) for chunk, count in zip(chunks, counts)], sizes, 1024)
    glass = materials.MATERIALS["obsidian"]
    colour, normal = (page.texels.image(paint(page.maps, glass, 1)[page.texels.rows, page.texels.columns]) for paint in (materials.paint, materials.relief))
    skin = Material("Obsidian", texture=textures._image(colour * 255 + 0.5), normal=textures._image(normal * 255 + 0.5), roughness=glass.roughness)
    parts = []
    for k, (name, size, (x, z)) in enumerate(zip(lumps, sizes, places)):
        mesh = page.part(k)
        y = mesh.positions[:, 1]
        mesh.shade = 0.5 + 0.5 * stone_noise.smoothstep(-0.02, 0.22, y / size)  # a foot is darker, where the ground hides the sky
        y[y < -0.9 * knapped.DEEP * size] = -0.6 * size  # deep enough that no slope uncovers it
        parts.append(Part(name, (x, 0, z)).add(skin, mesh))
    return parts


def marble() -> list[Part]:
    """White veined marble breaking through the turf in broad, flat-faced outcrops, and a broken lump."""
    big = rock((0.13, 0.1, 0.12), 1201, cuts=9, depth=0.35, pitch=0.1, yaw=0.6, upward=0.4)
    mid = rock((0.085, 0.07, 0.075), 1203, cuts=9, depth=0.35, pitch=-0.15, yaw=2.0, upward=0.4)
    lump = rock((0.05, 0.035, 0.045), 1202, cuts=7)
    return [
        Part("outcrop", (-0.07, 0, -0.06)).add(MARBLE, big),
        Part("outcrop_b", (0.12, 0, 0.0)).add(MARBLE, mid),
        Part("rock", (-0.03, 0, 0.14)).add(MARBLE, lump),
    ]


def stone() -> list[Part]:
    """Speckled granite boulders, rounded by weather, and chips at their feet."""
    big = rock((0.13, 0.11, 0.12), 1301, cuts=8, depth=0.3, pitch=-0.1, yaw=1.0)
    small = rock((0.075, 0.06, 0.07), 1302, cuts=7, yaw=2.2)
    third = rock((0.06, 0.05, 0.055), 1303, cuts=7, pitch=0.2, yaw=0.4)
    chips = scatter(1320, 6, (0.02, 0.07), lambda k, rng: rock((0.014, 0.01, 0.012), 1321 + k, cuts=5))
    return [
        Part("boulder", (-0.07, 0, -0.06)).add(GRANITE, big),
        Part("boulder_b", (0.12, 0, -0.08)).add(GRANITE, small),
        Part("boulder_c", (0.09, 0, 0.1)).add(GRANITE, third),
        Part("ground_chips", (-0.06, 0, 0.13)).add(GRANITE, chips),
    ]


# How far a spread-out mineral's parts reach across the ground from its origin. A resource on an unworked tile stands on
# its centre and may reach 0.806 drawn, 0.576 authored at the map's 1.4x (BonusSpot.OpenReach, BonusModelTests); once
# the tile is built on, the map draws it smaller on a corner. Parts stop at a share of it in turn, so they do not all
# line up on one ring.
ROOM = 0.55
ROOM_SHARES = (1.0, 0.88, 0.95, 0.82)
MINOR_SHARE, MINOR_GROWTH = 0.5, 2.0


def _reach(part: Part, spread: float) -> float:
    return max(float(np.hypot(*(mesh.positions[:, [0, 2]] + np.asarray(part.offset)[[0, 2]] * spread).T).max())
               for _, mesh in part.surfaces)


def roomy(build, size: float):
    """A mineral grown size times larger, each part about its own origin, then each part moved out from the origin
    along its own heading until it reaches its share of ROOM: big rocks spread over the tile with grass showing
    between them, rather than one huddle in its middle. A part at the origin stays there."""
    def built() -> list[Part]:
        parts = build()
        # A minor part (a lump, a scatter of chips) grows further, to at least MINOR_SHARE of the main
        # rock's spread, so it still reads from the strategy camera.
        spread = [_reach(part, 0.0) for part in parts]
        seen = set()
        for part, own in zip(parts, spread):
            grow = size * min(MINOR_GROWTH, max(1.0, MINOR_SHARE * max(spread) / max(own, 1e-6)))
            for _, mesh in part.surfaces:
                if id(mesh) not in seen:
                    seen.add(id(mesh))
                    mesh.positions = mesh.positions * grow
        for k, part in enumerate(parts):
            if np.hypot(part.offset[0], part.offset[2]) < 1e-6:
                continue
            room = ROOM * ROOM_SHARES[k % len(ROOM_SHARES)]
            low, high = 0.0, 8.0
            if _reach(part, low) > room:
                raise ValueError(f"{build.__name__}'s {part.name} at {size}x is too big to fit")
            for _ in range(40):
                middle = (low + high) / 2
                low, high = (middle, high) if _reach(part, middle) <= room else (low, middle)
            part.offset = (part.offset[0] * low, part.offset[1], part.offset[2] * low)
        return parts
    built.__name__ = build.__name__
    return built


# Content id suffix -> builder. Textured surfaces get their planar coordinates in run.py, after the occlusion bake.
MODELS = {
    "iron": lambda: outcrop("iron", Layout(1)),
    "lead": lambda: outcrop("lead", Layout(12, -1, 3, lift=0.11, sunk=0.35, size=0.88, moved=((0.17, 0.12, 0.0), (0.07, 0.15, -0.13), (0.0, 0.0, 0.0)), reach=0.4595)),
    "silver": lambda: outcrop("silver", Layout(3)),
    "copper": lambda: outcrop("copper", Layout(4)),
    "gold": lambda: outcrop("gold", Layout(5, -1, 2)),
    "coal": lambda: outcrop("coal", Layout(6)),
    "bauxite": lambda: outcrop("bauxite", Layout(7, -1)),
    "uranium": lambda: outcrop("uranium", Layout(8)),
    "gems": lambda: outcrop("gems", Layout(9, -1)),
    "obsidian": obsidian,
    "marble": roomy(marble, 1.9),
    "stone": roomy(stone, 1.9),
}
