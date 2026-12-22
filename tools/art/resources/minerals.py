"""Mineral resources: smooth, chiselled rock with the ore showing as itself, each with its own silhouette and stone.

- gold: milky quartz boulders laced with raised gold veins and set with nuggets, a scatter of loose nuggets;
- iron: tall, leaning slabs of rust-streaked ironstone banded with dark haematite, a heap of red ore;
- gems: a geode split open toward the camera, its face packed with amethyst points, and two standing crystal clusters;
- copper: warm grey schist seamed with bright native copper and copper ore, a heap of ore and nuggets;
- silver: dark basalt laced with silver, a cluster of silver blades, silver on the gravel;
- lead: buff limestone studded with steel-grey galena cubes, and a stack of big cubes;
- coal: banks of bedded sandstone cut by glossy coal seams, coal fallen at their foot;
- bauxite: rounded mounds of pisolitic ore, dull silvery white (the game's aluminium, not the real ore's red);
- uranium: stained dark granite with glowing green crystals (green, not the real ore's yellow);
- obsidian: sprays of thick, glassy black blades from faceted bases, and flakes;
- marble: white outcrops crossed on one slant by smoky grey veins; stone: weathered granite boulders;
- salt: a salt pan of ridged polygon plates and brine pools in a silt margin, with clusters of cubic halite.

A resource shows the deposit as found, before anyone works it: no quarried blocks, raked heaps or tools, which
belong to the improvement built on the tile. Rubble at an outcrop's foot is scree, broken off by weather.

Models are authored at the bonus kit's size (about 0.25 world units round the origin; the map draws them larger,
BonusSpot.ModelScale). +Z faces the default camera. Minerals lie on hills and mountains too, and the renderer seats
each part on the ground under its own origin, so an outcrop is several parts, each rock with a deep foot, and loose
ore lies in "ground..." parts, which tilt with the slope. The salt pan is a "contour..." part, bent over the ground
vertex by vertex.
"""
from __future__ import annotations

import math

import numpy as np

from . import textures
from .geometry import Mesh, band, blob, box_uvs, chisel, cuboid, finish, merge, orient, prism, seat, tilt
from .ground import Plot, by_height, surface
from .writer import Material, Part

TILE = 0.12  # world units a stone texture spans

# Metal and crystal glow a little of their own: at the strategy camera's distance a highlight is a pixel or two, and
# the sky the map reflects is plain, so shine alone would leave gold looking like ochre paint.
GOLD = Material("Gold", colour=(1.0, 0.74, 0.24), metallic=0.85, roughness=0.22, emissive=(0.32, 0.19, 0.02))
QUARTZ = Material("Quartz", texture=textures.quartz(), roughness=0.7)
IRONSTONE = Material("Ironstone", texture=textures.ironstone(), roughness=0.85)
HAEMATITE = Material("Haematite", colour=(0.26, 0.26, 0.3), metallic=1.0, roughness=0.2, emissive=(0.02, 0.02, 0.025))
RED_ORE = Material("RedOre", texture=textures.red_ore(), roughness=0.8)
RIND = Material("Rind", texture=textures.geode_rind(), roughness=0.9)
AGATE = Material("Agate", texture=textures.agate(), roughness=0.4)
AMETHYST = Material("Amethyst", colour=(0.5, 0.16, 0.85), roughness=0.08, emissive=(0.12, 0.02, 0.22))
RUBY = Material("Ruby", colour=(0.9, 0.06, 0.14), roughness=0.08, emissive=(0.25, 0.0, 0.03))
EMERALD = Material("Emerald", colour=(0.06, 0.75, 0.32), roughness=0.08, emissive=(0.0, 0.16, 0.06))
BEDROCK = Material("Bedrock", texture=textures.bedrock(), roughness=0.9)


def rock(size, seed: int, *, cuts: int = 10, depth: float = 0.32, lumps: float = 0.2, bury: float = 0.18,
         pitch: float = 0.0, yaw: float = 0.0, upward: float = 0.2) -> Mesh:
    """A boulder: a lumpy sphere shaved into broad faces, leaned, and set into the ground. Pebbles take fewer
    triangles than boulders."""
    m = blob(size, seed, lumps=lumps, subdivisions=3 if max(size) > 0.04 else 2)
    m = chisel(m, seed + 1, cuts, depth, upward=upward)
    if pitch or yaw:
        m = tilt(m, pitch, yaw)
    return finish(seat(m, bury, foot=0.05))


def textured(m: Mesh) -> Mesh:
    return box_uvs(m, TILE)


def veins(m: Mesh, seed: int, count: int, width: float, lift: float) -> Mesh | None:
    """Ore seams across a rock: bands round it along random planes through its middle."""
    rng = np.random.default_rng(seed)
    centre = m.positions.mean(axis=0)
    found = []
    for k in range(count):
        normal = rng.normal(size=3)
        normal[1] *= 0.6
        offset = float(centre @ (normal / np.linalg.norm(normal))) + rng.uniform(-0.25, 0.25) * width * 4
        seam = band(m, normal, offset, width * rng.uniform(0.8, 1.2), lift, seed + k)
        if seam is not None:
            found.append(seam)
    return merge(found) if found else None


def nugget(radius: float, seed: int) -> Mesh:
    return finish(blob((radius, radius * 0.7, radius * 0.85), seed, subdivisions=2, lumps=0.3, scale=2.4))


def studs(m: Mesh, seed: int, count: int, radius: float) -> Mesh | None:
    """Nuggets set into a rock's upper surface, half sunk."""
    rng = np.random.default_rng(seed)
    p, n = m.positions, m.normals
    candidates = np.flatnonzero((n[:, 1] > 0.1) & (p[:, 1] > p[:, 1].max() * 0.3))
    if not len(candidates):
        return None
    found = []
    for k in range(count):
        i = int(rng.choice(candidates))
        r = radius * rng.uniform(0.7, 1.3)
        found.append(orient(nugget(r, seed + k), n[i], rng.uniform(0, math.tau)).transformed(np.eye(3), p[i] - n[i] * r * 0.25))
    return merge(found)


def gold() -> list[Part]:
    big = rock((0.14, 0.12, 0.12), 101, cuts=11, pitch=0.12, yaw=0.4)
    small = rock((0.085, 0.07, 0.075), 102, cuts=8, pitch=-0.15, yaw=1.7)
    pebbles = []
    loose = []
    rng = np.random.default_rng(103)
    for k in range(7):
        a, d = rng.uniform(0, math.tau), rng.uniform(0.0, 0.06)
        loose.append(nugget(rng.uniform(0.014, 0.022), 110 + k)
                     .transformed(np.eye(3), (math.cos(a) * d, 0.004, math.sin(a) * d)))
    for k in range(4):
        a, d = rng.uniform(0, math.tau), rng.uniform(0.04, 0.08)
        pebbles.append(rock((0.022, 0.016, 0.02), 120 + k, cuts=5).transformed(np.eye(3), (math.cos(a) * d, 0, math.sin(a) * d)))
    return [
        Part("outcrop", (-0.05, 0, -0.06)).add(QUARTZ, big).add(GOLD, veins(big, 104, 4, 0.014, 0.006))
        .add(GOLD, studs(big, 105, 5, 0.018)),
        Part("outcrop_b", (0.15, 0, -0.01)).add(QUARTZ, small).add(GOLD, veins(small, 106, 2, 0.011, 0.005))
        .add(GOLD, studs(small, 107, 3, 0.014)),
        Part("ground_nuggets", (0.0, 0, 0.15)).add(GOLD, merge(loose)).add(QUARTZ, merge(pebbles)),
    ]


def iron() -> list[Part]:
    slabs = []
    for k, (x, z, h, lean, yaw) in enumerate([(-0.07, -0.05, 0.25, 0.22, 0.3), (0.04, -0.1, 0.19, -0.2, 0.9),
                                               (-0.13, 0.07, 0.15, 0.35, 2.2)]):
        s = rock((0.055, h * 0.5, 0.085), 201 + k, cuts=9, depth=0.3, lumps=0.12, bury=0.1, pitch=lean, yaw=yaw,
                 upward=0.5)
        slabs.append(Part(("outcrop", "outcrop_b", "outcrop_c")[k], (x, 0, z)).add(IRONSTONE, s)
                     .add(HAEMATITE, veins(s, 210 + k, 3, 0.012, 0.005)))
    return slabs + [Part("ground_heap", (0.11, 0, 0.1)).add(RED_ORE, heap(220))]


def heap(seed: int, count: int = 13, spread: float = 0.06, size=(0.016, 0.028), rise: float = 0.03,
         core=(0.075, 0.035, 0.07), cuts: int = 5) -> Mesh:
    """Scree at an outcrop's foot: a low mound of broken rock with chunks on it, biggest and highest in the middle."""
    chunks = []
    rng = np.random.default_rng(seed)
    for k in range(count):
        a, d = rng.uniform(0, math.tau), rng.uniform(0, spread) ** 0.8
        r = rng.uniform(*size) * (1.2 - d * 5)
        y = max(0.0, rise - d * 0.5)
        c = rock((r, r * 0.8, r), seed + 10 + k, cuts=cuts, depth=0.3, bury=0.0, yaw=rng.uniform(0, math.tau))
        chunks.append(c.transformed(np.eye(3), (math.cos(a) * d, y, math.sin(a) * d)))
    return merge(chunks + [rock(core, seed + 20, cuts=3, lumps=0.25, bury=0.3)])


def scatter(seed: int, count: int, reach: tuple[float, float], make) -> Mesh:
    """Small pieces strewn round a point: make(k, rng) builds the k-th piece about the origin."""
    rng = np.random.default_rng(seed)
    found = []
    for k in range(count):
        a, d = rng.uniform(0, math.tau), rng.uniform(*reach)
        found.append(make(k, rng).transformed(np.eye(3), (math.cos(a) * d, 0.0, math.sin(a) * d)))
    return merge(found)


def crystals(base: np.ndarray, direction, count: int, spread: float, length: tuple[float, float],
             radius: tuple[float, float], seed: int, reach: float = 0.0) -> Mesh:
    """A cluster of points rooted round base within reach, leaning up to spread radians off direction."""
    rng = np.random.default_rng(seed)
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    helper = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 0, 1.0])
    t = np.cross(d, helper)
    t /= np.linalg.norm(t)
    b = np.cross(d, t)
    found = []
    for k in range(count):
        a = rng.uniform(0, math.tau)
        off = (t * math.cos(a) + b * math.sin(a)) * rng.uniform(0, 1) ** 0.6 * reach
        lean = rng.uniform(0, spread)
        heading = rng.uniform(0, math.tau)
        axis = d * math.cos(lean) + (t * math.cos(heading) + b * math.sin(heading)) * math.sin(lean)
        length_k = rng.uniform(*length)
        p = prism(rng.uniform(*radius), length_k, tip=rng.uniform(0.25, 0.4))
        found.append(orient(p, axis, rng.uniform(0, math.tau)).transformed(np.eye(3), base + off - axis * length_k * 0.15))
    return merge(found)


def gems() -> list[Part]:
    # The geode: a rough ball cut flat on the side facing the camera and a little up; the cut face is agate round
    # the edge and amethyst points across the middle.
    face = np.array([0.0, 0.75, 1.0])
    face /= np.linalg.norm(face)
    ball = blob((0.12, 0.105, 0.12), 301, lumps=0.14)
    p = ball.positions
    cut = (p @ face).max() * 0.35
    over = p @ face - cut
    ball.positions = p - np.maximum(over, 0)[:, None] * face
    ball = finish(seat(ball, 0.12, foot=0.05))
    a, b, c = (ball.positions[ball.triangles[:, k]] for k in range(3))
    normals = np.cross(b - a, c - a)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    flat = normals @ face > 0.97
    rind = Mesh(ball.positions, ball.triangles[~flat], ball.normals)
    inner = Mesh(ball.positions, ball.triangles[flat], np.tile(face, (len(ball.positions), 1)))
    flat_points = ball.positions[np.unique(ball.triangles[flat])]
    centre = flat_points.mean(axis=0)
    radius = float(np.linalg.norm(flat_points - centre, axis=1).max())
    points = crystals(centre, face, 30, 0.45, (0.026, 0.05), (0.008, 0.013), 302, reach=radius * 0.72)
    # The two standing clusters, each on a stone.
    stone_a = rock((0.042, 0.028, 0.04), 310, cuts=6)
    ruby = crystals(np.array([0, 0.018, 0]), (0, 1, 0), 7, 0.5, (0.05, 0.085), (0.01, 0.015), 311, reach=0.016)
    stone_b = rock((0.035, 0.024, 0.032), 320, cuts=6)
    emerald = crystals(np.array([0, 0.014, 0]), (0, 1, 0), 6, 0.45, (0.04, 0.07), (0.009, 0.013), 321, reach=0.014)
    return [
        Part("geode", (-0.05, 0, -0.06)).add(RIND, rind).add(AGATE, inner).add(AMETHYST, points),
        Part("cluster", (0.14, 0, 0.0)).add(BEDROCK, stone_a).add(RUBY, ruby),
        Part("cluster_b", (-0.03, 0, 0.15)).add(BEDROCK, stone_b).add(EMERALD, emerald),
    ]


# --- the other ores ---------------------------------------------------------------------------------------------

COPPER = Material("Copper", colour=(0.95, 0.46, 0.26), metallic=0.9, roughness=0.25, emissive=(0.24, 0.08, 0.03))
SCHIST = Material("Schist", texture=textures.schist(), roughness=0.85)
COPPER_ORE = Material("CopperOre", texture=textures.copper_ore(), metallic=0.5, roughness=0.45)
SILVER = Material("Silver", colour=(0.93, 0.95, 0.99), metallic=0.95, roughness=0.16, emissive=(0.2, 0.21, 0.24))
BASALT = Material("Basalt", texture=textures.basalt(), roughness=0.85)
GALENA = Material("Galena", colour=(0.6, 0.63, 0.7), metallic=0.95, roughness=0.28, emissive=(0.05, 0.05, 0.07))
LIMESTONE = Material("Limestone", texture=textures.limestone(), roughness=0.85)
STRATA = Material("Strata", texture=textures.strata(), roughness=0.9)
COAL = Material("Coal", texture=textures.coal(), roughness=0.7)
# Dull silvery white, not the ore's real red, which reads as copper: aluminium is the pale metal.
BAUXITE = Material("Bauxite", texture=textures.bauxite(), roughness=0.85)
PITCHBLENDE = Material("Pitchblende", texture=textures.pitchblende(), roughness=0.85)
# Green, not the ore's real yellow: green glow is what players read as uranium.
URANINITE = Material("Uraninite", colour=(0.3, 1.0, 0.25), roughness=0.15, emissive=(0.12, 0.55, 0.06))
CARNOTITE = Material("Carnotite", colour=(0.5, 0.88, 0.22), roughness=0.7, emissive=(0.06, 0.2, 0.02))
# Stretched, so a blade shows a few broad flows of glass instead of fine lines.
OBSIDIAN = Material("Obsidian", texture=textures.obsidian(), roughness=0.08, metallic=0.2, tile=0.55)
MARBLE_TILE = 0.42  # most of the biggest rock's width: its broad bands cross a whole rock, so they still read from the strategy camera
MARBLE = Material("Marble", texture=textures.marble(), roughness=0.35, tile=MARBLE_TILE)
GRANITE = Material("Granite", texture=textures.granite(), roughness=0.85)
SALT_CRUST = Material("SaltCrust", texture=textures.salt_crust(), roughness=0.85)
HALITE = Material("Halite", texture=textures.halite(), roughness=0.6)
BRINE = Material("Brine", texture=textures.brine(), roughness=0.08, metallic=0.1)
SALT_SILT = Material("SaltSilt", texture=textures.salt_flat_mud(), roughness=0.75)


def copper() -> list[Part]:
    """Warm grey schist seamed with bright native copper and copper ore; a heap of copper ore and nuggets. The ore is
    copper coloured: the real ores' green malachite would read as some other resource on the map."""
    big = rock((0.13, 0.1, 0.115), 501, cuts=10, pitch=0.1, yaw=0.8)
    small = rock((0.08, 0.06, 0.07), 502, cuts=8, pitch=-0.2, yaw=2.1)
    nuggets = scatter(510, 9, (0.0, 0.055), lambda k, rng: nugget(rng.uniform(0.014, 0.021), 511 + k)
                      .transformed(np.eye(3), (0, 0.012, 0)))
    return [
        Part("outcrop", (-0.06, 0, -0.06)).add(SCHIST, big).add(COPPER, veins(big, 503, 4, 0.013, 0.007))
        .add(COPPER, studs(big, 507, 4, 0.017)).add(COPPER_ORE, veins(big, 504, 1, 0.012, 0.004)),
        Part("outcrop_b", (0.14, 0, -0.03)).add(SCHIST, small).add(COPPER_ORE, veins(small, 505, 1, 0.012, 0.004))
        .add(COPPER, veins(small, 508, 2, 0.011, 0.006)).add(COPPER, studs(small, 506, 3, 0.014)),
        Part("ground_heap", (0.02, 0, 0.14)).add(COPPER_ORE, heap(520, count=6, core=(0.06, 0.03, 0.055)))
        .add(COPPER, nuggets),
    ]


def silver() -> list[Part]:
    """Dark basalt laced with bright silver wires and nuggets, a cluster of silver blades, and silver on the gravel."""
    big = rock((0.13, 0.115, 0.12), 601, cuts=11, pitch=-0.1, yaw=0.3)
    stone = rock((0.05, 0.03, 0.045), 602, cuts=6)
    blades = crystals(np.array([0, 0.02, 0]), (0, 1, 0), 8, 0.55, (0.045, 0.08), (0.008, 0.012), 603, reach=0.02)
    gravel = scatter(610, 7, (0.02, 0.07), lambda k, rng: rock((0.02, 0.014, 0.018), 611 + k, cuts=5))
    nuggets = scatter(620, 6, (0.0, 0.05), lambda k, rng: nugget(rng.uniform(0.013, 0.02), 621 + k)
                      .transformed(np.eye(3), (0, 0.004, 0)))
    return [
        Part("outcrop", (-0.06, 0, -0.06)).add(BASALT, big).add(SILVER, veins(big, 604, 5, 0.008, 0.006))
        .add(SILVER, studs(big, 605, 4, 0.016)),
        Part("cluster", (0.14, 0, -0.02)).add(BASALT, stone).add(SILVER, blades),
        Part("ground_nuggets", (0.0, 0, 0.15)).add(SILVER, nuggets).add(BASALT, gravel),
    ]


def cube(size: float, seed: int) -> Mesh:
    """A galena or halite cube: flat faces, hard edges, a little longer one way than the others."""
    stretch = np.random.default_rng(seed).uniform(0.9, 1.15, 3)
    return cuboid(tuple(size * stretch))


def cubes_on(m: Mesh, seed: int, count: int, size: tuple[float, float]) -> Mesh:
    """Cubes grown from a rock's upper faces, each tilted to its face and half sunk."""
    rng = np.random.default_rng(seed)
    p, n = m.positions, m.normals
    candidates = np.flatnonzero((n[:, 1] > 0.3) & (p[:, 1] > p[:, 1].max() * 0.25))
    found = []
    for k in range(count):
        i = int(rng.choice(candidates))
        r = rng.uniform(*size)
        found.append(orient(cube(r, seed + k), n[i] + rng.normal(size=3) * 0.3, rng.uniform(0, math.tau))
                     .transformed(np.eye(3), p[i] + n[i] * r * 0.3))
    return merge(found)


def lead() -> list[Part]:
    """Pale limestone studded with steel-grey galena cubes, a stack of big cubes, and a heap of grey ore."""
    big = finish(rock((0.13, 0.09, 0.12), 701, cuts=9, pitch=0.15, yaw=1.2, upward=0.5))
    stack = merge([cube(0.034, 710).transformed(np.eye(3), (0, 0.01, 0)),
                   orient(cube(0.022, 711), (0.3, 1, 0.1), 0.6).transformed(np.eye(3), (0.03, 0.025, 0.012)),
                   orient(cube(0.018, 712), (-0.2, 1, 0.3), 1.4).transformed(np.eye(3), (-0.012, 0.05, -0.006)),
                   orient(cube(0.014, 713), (0.1, 1, -0.4), 0.2).transformed(np.eye(3), (-0.03, 0.012, 0.025))])
    stack = seat(stack, 0.12, foot=0.04)
    return [
        Part("outcrop", (-0.06, 0, -0.05)).add(LIMESTONE, big).add(GALENA, cubes_on(big, 702, 8, (0.015, 0.024))),
        Part("cluster", (0.14, 0, -0.01)).add(GALENA, stack),
        Part("ground_heap", (0.0, 0, 0.15)).add(LIMESTONE, heap(720, count=9, core=(0.055, 0.025, 0.05)))
        .add(GALENA, scatter(730, 5, (0.0, 0.05), lambda k, rng: cube(rng.uniform(0.008, 0.012), 731 + k)
                             .transformed(np.eye(3), (0, 0.02, 0)))),
    ]


def seams(m: Mesh, seed: int, levels: list[float], width: float) -> Mesh:
    """Level coal seams round a bank: bands at the given shares of its height above ground, standing proud."""
    top = m.positions[:, 1].max()
    found = [band(m, (0, 1, 0), top * level, width, 0.005, seed + k, wobble=0.15) for k, level in enumerate(levels)]
    return merge([f for f in found if f is not None])


def coal() -> list[Part]:
    """A low bank of bedded sandstone cut by thick glossy coal seams, a smaller bank, and a heap of black lumps."""
    bank = rock((0.16, 0.08, 0.1), 801, cuts=8, depth=0.25, pitch=0.05, yaw=0.2, upward=0.8, bury=0.1)
    small = rock((0.08, 0.055, 0.07), 802, cuts=7, depth=0.25, yaw=1.9, upward=0.8, bury=0.1)
    return [
        Part("outcrop", (-0.05, 0, -0.08)).add(STRATA, bank).add(COAL, seams(bank, 803, [0.3, 0.68], 0.011)),
        Part("outcrop_b", (0.15, 0, 0.0)).add(STRATA, small).add(COAL, seams(small, 804, [0.45], 0.012)),
        Part("ground_heap", (0.0, 0, 0.14)).add(COAL, heap(820, count=16, size=(0.014, 0.024),
                                                          core=(0.07, 0.035, 0.065), cuts=7)),
    ]


def bauxite() -> list[Part]:
    """Rounded mounds of red pisolitic bauxite and a heap of its pea-sized nodules."""
    big = rock((0.14, 0.085, 0.12), 901, cuts=4, depth=0.15, lumps=0.3, yaw=0.5, bury=0.2)
    small = rock((0.08, 0.055, 0.07), 902, cuts=3, depth=0.15, lumps=0.3, yaw=2.0, bury=0.2)
    peas = scatter(910, 40, (0.0, 0.06), lambda k, rng: finish(blob((0.008,) * 3, 911 + k, subdivisions=1, lumps=0.1))
                   .transformed(np.eye(3), (0, rng.uniform(0.0, 0.02), 0)))
    return [
        Part("outcrop", (-0.06, 0, -0.06)).add(BAUXITE, big),
        Part("outcrop_b", (0.14, 0, -0.01)).add(BAUXITE, small),
        Part("ground_heap", (0.0, 0, 0.14)).add(BAUXITE, merge([heap(920, count=6, core=(0.06, 0.03, 0.055)), peas])),
    ]


def uranium() -> list[Part]:
    """Dark stained granite crusted with yellow ore, glowing green-yellow crystals bursting from it and from a stone."""
    big = rock((0.12, 0.1, 0.11), 1001, cuts=10, pitch=0.1, yaw=2.4)
    crest = big.positions[np.argmax(big.positions[:, 1])] - (0, 0.012, 0)
    glow = crystals(crest, (0.15, 1, 0.35), 11, 0.6, (0.055, 0.095), (0.011, 0.016), 1002, reach=0.03)
    stone = rock((0.045, 0.03, 0.04), 1010, cuts=6)
    cluster = crystals(np.array([0, 0.018, 0]), (0, 1, 0), 8, 0.5, (0.06, 0.095), (0.011, 0.016), 1011, reach=0.016)
    return [
        Part("outcrop", (-0.06, 0, -0.05)).add(PITCHBLENDE, big).add(CARNOTITE, veins(big, 1003, 3, 0.016, 0.004))
        .add(URANINITE, glow),
        Part("cluster", (0.14, 0, 0.0)).add(PITCHBLENDE, stone).add(URANINITE, cluster),
        Part("ground_heap", (-0.01, 0, 0.15)).add(PITCHBLENDE, heap(1020, count=8, core=(0.05, 0.025, 0.045)))
        .add(CARNOTITE, scatter(1030, 5, (0.0, 0.04), lambda k, rng: nugget(0.012, 1031 + k)
                                .transformed(np.eye(3), (0, 0.016, 0)))),
    ]


def shards(seed: int, count: int, length: tuple[float, float], width: tuple[float, float], spread: float,
           reach: float) -> Mesh:
    """Blades of volcanic glass: flat, four-sided points rooted round the origin, leaning out up to spread radians."""
    rng = np.random.default_rng(seed)
    found = []
    for k in range(count):
        a = rng.uniform(0, math.tau)
        lean = rng.uniform(0.1, spread)
        axis = np.array([math.cos(a) * math.sin(lean), math.cos(lean), math.sin(a) * math.sin(lean)])
        size = rng.uniform(*length)
        blade = prism(rng.uniform(*width), size, sides=4, tip=rng.uniform(0.35, 0.6), taper=0.75)
        blade = blade.transformed(np.diag([1.0, 1.0, rng.uniform(0.6, 0.8)]))
        root = np.array([math.cos(a), 0, math.sin(a)]) * rng.uniform(0, reach) - axis * size * 0.12
        found.append(orient(blade, axis, rng.uniform(0, math.tau)).transformed(np.eye(3), root))
    return merge(found)


def obsidian() -> list[Part]:
    """Glassy black: sprays of sharp blades from broken, faceted bases, and broken blades lying on the ground."""
    parts = []
    for k, (x, z, s_) in enumerate([(-0.06, -0.06, 2.1), (0.11, -0.06, 1.6), (0.07, 0.11, 1.35)]):
        base = rock((0.05 * s_, 0.03 * s_, 0.045 * s_), 1101 + k, cuts=12, depth=0.45, lumps=0.06, bury=0.25)
        blades = shards(1110 + k, 6, (0.07 * s_, 0.12 * s_), (0.026 * s_, 0.036 * s_), 0.5, 0.025 * s_)
        parts.append(Part(("outcrop", "outcrop_b", "outcrop_c")[k], (x, 0, z)).add(OBSIDIAN, merge([base, blades])))
    flakes = scatter(1120, 5, (0.03, 0.08), lambda k, rng: orient(
        prism(0.024, rng.uniform(0.07, 0.1), sides=4, tip=0.5, taper=0.8).transformed(np.diag([1.0, 1.0, 0.6])),
        (rng.normal(), rng.uniform(0.25, 0.6), rng.normal())))
    parts.append(Part("ground_flakes", (-0.07, 0, 0.12)).add(OBSIDIAN, flakes))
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


def salt() -> list[Part]:
    """A salt pan bent over the ground (a "contour" part): a crust of polygon plates whose rims push up into white
    ridges, greyer in the hollows, a few plates sunk under shallow brine, a margin of damp silt, and clusters of
    cubic halite crystals grown at the ridges. Its net of ridges, its pools and its crystals, not its whiteness, are
    what tell it from marble's veined boulders."""
    margin = Plot(0.28, 0.24, 1401)
    pan = Plot(margin.half_x * 0.88, margin.half_z * 0.86, 1401)
    rng = np.random.default_rng(1402)
    pitch = 0.062
    gx, gz = np.meshgrid(np.arange(-0.3, 0.31, pitch), np.arange(-0.27, 0.28, pitch))
    seeds = np.stack([gx.ravel(), gz.ravel()], 1) + rng.uniform(-0.4, 0.4, (gx.size, 2)) * pitch
    pools = set(np.argsort(np.hypot(seeds[:, 0] + 0.04, seeds[:, 1] - 0.03))[[0, 3, 7]].tolist())

    def cells(x, z):
        d = np.hypot(x[..., None] - seeds[:, 0], z[..., None] - seeds[:, 1])
        order = np.argsort(d, axis=-1)
        near = np.take_along_axis(d, order[..., :2], -1)
        return order[..., 0], near[..., 1] - near[..., 0]

    def rim(x, z):
        return np.clip((1 - pan.reach(x, z)) / 0.18, 0, 1)

    def ridge(edge):
        return np.exp(-(edge / 0.007) ** 2)

    def crust(x, z):
        cell, edge = cells(x, z)
        sunk = np.isin(cell, list(pools))
        plate = np.where(sunk, 0.003, 0.006 + 0.002 * np.clip(1 - edge / 0.03, 0, 1))
        return 0.002 + (plate + 0.007 * ridge(edge)) * rim(x, z)

    def flooded(x, z):
        # The brine reaches under the pool's rim, which rises out of it.
        cell, _ = cells(x, z)
        return np.isin(cell, list(pools))

    plates = surface(pan, crust, tile=0.1, step=0.005, skirt=0.002)
    _, edge = cells(plates.positions[:, 0], plates.positions[:, 2])
    plates.shade = np.clip(0.74 + 0.26 * np.maximum(ridge(edge), np.clip((plates.positions[:, 1] - 0.002) / 0.008, 0, 1)),
                           0, 1)
    pools_mesh = surface(pan, lambda x, z: np.full(x.shape, 0.0068), tile=0.14, step=0.005, skirt=0.002, keep=flooded)
    pools_mesh.shade = np.ones(len(pools_mesh.positions))
    silt = surface(margin, lambda x, z: 0.001 + 0.002 * np.clip((1 - margin.reach(x, z)) / 0.15, 0, 1), tile=0.12,
                   skirt=0.012)
    silt.shade = np.full(len(silt.positions), 0.92)

    clusters = []
    for k, (cx, cz) in enumerate([(-0.13, -0.08), (0.12, -0.1), (0.15, 0.08), (-0.1, 0.12)]):
        crng = np.random.default_rng(1410 + k)
        for c in range(crng.integers(5, 9)):
            size = crng.uniform(0.014, 0.03) * (1.2 if c == 0 else 1.0)
            tilt_ = crng.normal(size=3) * 0.4 + (0, 1, 0)
            off = crng.uniform(-0.024, 0.024, 2) * (0 if c == 0 else 1)
            clusters.append(orient(cube(size, 1420 + 10 * k + c), tilt_, crng.uniform(0, 3))
                            .transformed(np.eye(3), (cx + off[0], 0.004 + size * 0.35, cz + off[1])))
    crystals = merge(clusters)
    crystals.shade = 0.85 + 0.15 * np.clip(crystals.positions[:, 1] / 0.03, 0, 1)
    return [Part("contour_pan", (0.0, 0, 0.0)).add(SALT_SILT, silt).add(SALT_CRUST, plates).add(BRINE, pools_mesh)
            .add(HALITE, crystals)]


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
        # A minor part (a gem cluster, a scatter of nuggets) grows further, to at least MINOR_SHARE of the main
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
    "gold": roomy(gold, 1.9),
    "iron": roomy(iron, 1.9),
    "gems": roomy(gems, 1.9),
    "copper": roomy(copper, 1.9),
    "silver": roomy(silver, 1.9),
    "lead": roomy(lead, 1.9),
    "coal": roomy(coal, 1.9),
    "bauxite": roomy(bauxite, 1.9),
    "uranium": roomy(uranium, 1.9),
    "obsidian": roomy(obsidian, 1.9),
    "marble": roomy(marble, 1.9),
    "stone": roomy(stone, 1.9),
    "salt": salt,
}
