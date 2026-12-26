"""The quarry, after its concept in docs/resource-concepts/improvement_improvement_quarry/: a face cut in benches of squared blocks with raw
rock about it, a plank shed beside it, and boulders, cut stone and slabs in its yard. All its stone comes from the rock
generator (generated.py), once in each stone it can be of; the game draws the parts made for the resource on the tile
(the scene extra beside)."""
from __future__ import annotations

import math

from .generated import GeneratedRocks
from .kit_town import PLAIN, Part, at, shade, srgb
from .rocks import DEEP

# The stone of each resource quarried, and the set of generated rocks in it; "" stands for every other resource.
STONES = {"": ("granite", "quarry_1"), "world:marble": ("marble", "quarry_2"), "world:salt": ("salt", "quarry_3"),
          "world:obsidian": ("obsidian", "quarry_1")}
BOARDS = [srgb(c) for c in (0xAB8A69, 0xA18161, 0xB59473, 0xA6866A)]
POSTS = [srgb(c) for c in (0x8E7053, 0x82664B)]
CLAY = srgb(0x9C6A4C)
SLAB = 0.02  # from one sawn slab of a stack to the next

# Where the quarry stands on its tile and how it is turned; all of it is laid out from the middle of the foot of its face.
PLACE = 0.337, 0.31, 0.1
# Raw rock about the face: (rock, right, front, size, turn).
RAW = (("stump_5", 0.18, -0.045, 0.145, 0.6), ("stump_2", 0.165, -0.155, 0.15, 2.2), ("stump_3", 0.065, -0.24, 0.165, 0.9), ("stump_8", -0.075, -0.225, 0.14, 3.9),
       ("stump_2", -0.19, -0.03, 0.095, 5.2))
# Boulders and rough blocks lying before it.
LYING = (("stump_5", -0.255, 0.075, 0.085, 1.2), ("block_1", -0.165, 0.085, 0.105, 0.35), ("block_2", -0.09, 0.07, 0.1, -0.3), ("block_3", -0.125, 0.15, 0.085, 0.8),
         ("stump_8", -0.2, 0.165, 0.04, 2.0), ("block_4", 0.0, 0.085, 0.05, 0.5), ("stump_3", -0.05, 0.17, 0.03, 0.4), ("block_2", 0.03, 0.13, 0.036, 1.1))


def face(stone, rock):
    """The worked face. The ground at the middle of its foot carries it whole, so on a slope the hill closes over its back."""
    p = GeneratedRocks(f"bank_face_{stone}", f"quarry_{stone}")
    p.stand(rock, 0.0, -0.05, (0.205, 0.235, 0.205), carried=(0.0, 0.0))
    return p


def about(name, stone, rocks):
    """Rocks lying about. What stands behind the foot of the face rises no further than the face does, so the hill closes over it too."""
    p = GeneratedRocks(f"bank_{name}_{stone}", f"quarry_{stone}")
    for rock, x, z, size, yaw in rocks:
        p.stand(rock, x, z, size, yaw, carried=(x, max(z, 0.0)))
    return p


def cut_stone(stone, blocks, slabs):
    """Squared blocks two high on their pallet, one beside it, and sawn slabs stacked askew on skids. blocks and slabs are where the two stand."""
    p = GeneratedRocks(f"bank_cut_{stone}", f"quarry_{stone}")
    x, z = blocks
    for k, (u, v, up, yaw) in enumerate(((-0.026, 0.019, 0, 0.05), (0.024, 0.018, 0, -0.04), (-0.025, -0.019, 0, 3.1), (0.025, -0.02, 0, 3.2), (-0.004, 0.0, 1, 0.25))):
        p.stand(f"block_{k % 4 + 1}", x + u, z + v, (0.08, 0.085, 0.076), yaw, 0.009 + up * 0.034, carried=blocks)
    p.stand("block_3", x + 0.078, z + 0.012, (0.08, 0.085, 0.076), 0.5)
    x, z = slabs
    for k, (u, v, turn) in enumerate(((0.0, 0.0, 0.04), (0.005, -0.004, -0.09), (-0.004, 0.005, 0.13))):
        p.stand(f"block_{(k + 1) % 4 + 1}", x + u, z + v, (0.165 - 0.01 * k, 0.034, 0.125 - 0.006 * k), k * math.pi + turn, 0.008 + k * SLAB, carried=slabs)
    return p


def timber(p: Part, a, b, t, tones=POSTS):
    return p.weather(p.beam(a, b, t, PLAIN, tones[0]), PLAIN, p.random.choice(tones), 0.08, 0.08)


def stone_shed(name, seed=19):
    """The masons' shed: a steep roof of plain boards on four braced posts against the face, a bench under it, a boarded side."""
    p = Part(name, seed)
    w, d, front, rear, t = 0.057, 0.042, 0.08, 0.118, 0.0095
    for sx in (-1, 1):
        timber(p, (sx * w, DEEP, d), (sx * w, front, d), t)
        timber(p, (sx * w, DEEP, -d), (sx * w, rear, -d), t)
        timber(p, (sx * w, front - 0.004, d + 0.008), (sx * w, rear - 0.004, -d - 0.008), 0.0075)  # rafters
        timber(p, (sx * w, front - 0.026, d), (sx * (w - 0.022), front - 0.005, d), 0.006)  # braces
        timber(p, (sx * w, front - 0.026, d), (sx * w, front + 0.004, d - 0.022), 0.006)
    for z, y in ((d, front - 0.005), (-d, rear - 0.005)):
        timber(p, (-w - 0.011, y, z), (w + 0.011, y, z), 0.0085)
    planks, over = 10, 0.013
    slope = (rear - front) / (2 * d)
    for k in range(planks):
        x0 = -w - over + k * (2 * w + 2 * over) / planks
        x1 = x0 + (2 * w + 2 * over) / planks - 0.0009
        out, lift = p.random.uniform(0.016, 0.025), p.random.uniform(0.0, 0.0022)
        p.hull([(x, front + slope * (d - z) + 0.003 + lift + up, z) for x in (x0, x1) for z in (d + out, -d - 0.012) for up in (0.0, 0.0048)],
               PLAIN, shade(BOARDS[k % 4], p.random.uniform(0.96, 1.04)), bevel=0.0007)
    for k in range(6):  # the boarded side, toward the face's hollow
        z0 = -d + 0.006 + k * (2 * d - 0.012) / 6
        p.box(-w - 0.0025, -w + 0.0025, -0.03, 0.036 + p.random.uniform(-0.003, 0.003), z0, z0 + (2 * d - 0.012) / 6 - 0.001, PLAIN,
              shade(BOARDS[k % 4], p.random.uniform(0.85, 0.95)))
    # The bench: a plank top on trestle legs, a mallet on it.
    p.box(-0.02, 0.036, 0.022, 0.0265, 0.034, 0.056, PLAIN, BOARDS[2], bevel=0.0008)
    for x in (-0.015, 0.031):
        for z in (0.037, 0.053):
            timber(p, (x, -0.03, z), (x, 0.023, z), 0.0045)
        timber(p, (x, 0.01, 0.037), (x, 0.01, 0.053), 0.0035)
    timber(p, (0.012, 0.0285, 0.041), (0.026, 0.0285, 0.049), 0.003)
    # A water jar by the post.
    p.drum(-0.066, 0.034, 0.0065, 0.0095, -0.02, 0.012, PLAIN, CLAY, n=10)
    p.drum(-0.066, 0.034, 0.0095, 0.0055, 0.012, 0.02, PLAIN, shade(CLAY, 0.92), n=10)
    return p


def pallet(name, seed=31):
    """What squared blocks wait on."""
    p = Part(name, seed)
    for z in (-0.028, 0.0, 0.028):
        p.box(-0.055, 0.055, -0.05, 0.004, z - 0.004, z + 0.004, PLAIN, POSTS[0])
    for k in range(7):
        x = -0.055 + k * 0.0158
        p.box(x, x + 0.0136, 0.004, 0.0085, -0.04, 0.04, PLAIN, shade(BOARDS[k % 4], 0.95))
    return p


def skids(name, seed=33):
    """What sawn slabs lie on, and the battens between them."""
    p = Part(name, seed)
    for x in (-0.03, 0.03):
        p.box(x - 0.0045, x + 0.0045, -0.05, 0.008, -0.034, 0.034, PLAIN, POSTS[1])
        for k in (1, 2):
            p.box(0.7 * x - 0.003, 0.7 * x + 0.003, k * SLAB, 0.008 + k * SLAB, -0.021, 0.021, PLAIN, POSTS[1])
    return p


def quarry():
    x, z, yaw = PLACE
    c, s = math.cos(yaw), math.sin(yaw)

    def yard(part, u, v, turn=0.0):
        """Set a rigid part down at (u, v) of the quarry's own ground (authoring units)."""
        return at(part, x + 2 * (u * c + v * s), z + 2 * (v * c - u * s), yaw + turn)

    blocks, slabs = (-0.325, -0.093), (-0.435, -0.068)
    stone = [at(part, x, z, yaw) for name, rock in STONES.values()
             for part in (face(name, rock), about("raw", name, RAW), about("lying", name, LYING), cut_stone(name, blocks, slabs))]
    return [*stone, yard(stone_shed("shed"), 0.034, 0.053, -0.1), yard(pallet("pallet"), *blocks), yard(skids("skids"), *slabs)]


def beside():
    """The scene extra beside: for each resource, the parts made of its stone."""
    return {resource: ",".join(f"bank_{part}_{stone}" for part in ("face", "raw", "lying", "cut")) for resource, (stone, _) in STONES.items()}
