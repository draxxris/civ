"""What moves, shines and drips on each map resource while nothing happens: the scene extras ``anim`` (rules over a
part's triangles) and ``effects`` the game reads (ImprovementRenderer.Motion.cs and ImprovementRenderer.Effects.cs).
run.py adds them to the model of the same name; the effects a site has of its own (sites.py EFFECTS) stay with it.

Positions are the finished model's. Where an animal's ear or a crab's finger is follows from how it was built."""
from __future__ import annotations

import numpy as np

from .beasts import cow, deer, elephant, horse, pig, sheep
from .sea import CRABS, turn_of

UP = np.array((0.0, 1.0, 0.0))


def numbers(*values) -> list[float]:
    return [round(float(v), 5) for value in values for v in np.atleast_1d(value)]


def limb(part, root, tip, radius, how, amp, speed, axis, share=0.6):
    """The vertices round the line from root to tip (model places), moving about root: not at all there, and freely from
    share of the way out."""
    length = np.linalg.norm(tip - root)
    along = (tip - root) / length
    return {"part": part, "move": how, "amp": amp, "speed": speed, "axis": numbers(axis), "pivot": numbers(root), "loose": False,
            "cyl": numbers(root, along, 0.0, length * 1.15, radius), "ramp": numbers(along, root @ along, root @ along + length * share)}


def ears(part, beast, frames, speed=0.45, amp=1.0, radius=0.08):
    """A quick twitch of each ear, its tip up and down."""
    found = []
    for ear in frames:
        root, tip = beast.STANDS.out(ear.out([(0.02, 0, 0), (0.19, 0, 0)]))
        axis = np.cross(tip - root, UP)
        found.append(limb(part, root, tip, radius * ear.scale * beast.STANDS.size, "flick", amp, speed, axis / np.linalg.norm(axis)))
    return found


def tail(part, beast, root, tip, radius, amp, speed, axis=None):
    """A tail swinging from its root, across the animal unless told otherwise."""
    stands = beast.STANDS
    root, tip = stands.out([root, tip])
    return limb(part, root, tip, radius * stands.size, "sway", amp, speed, stands.way((1, 0, 0)) if axis is None else axis)


def horse_tail():
    """The mare's full fall of hair: all of her behind the hind legs, the further from the dock the freer."""
    rule = tail("beast_horse", horse, (-0.66, 0.95, 0), (-0.8, 0.3, -0.02), 0.2, 0.45, 0.55)
    stands = horse.STANDS
    rule["cyl"] = numbers(stands.out((-0.665, 0.6, 0)), stands.way((-1, 0, 0)), 0.0, 0.35 * stands.size, 0.55 * stands.size)
    return rule


def sheep_head():
    """The ewe's head turning on her neck: all of her before a plane across the neck, so the fleece is not cut through,
    ever freer up to the back of her head."""
    stands = sheep.STANDS
    root, way = np.array((0.50, 0.90, 0.03)), np.array((0.8, 0.55, 0.05))
    way /= np.linalg.norm(way)
    return limb("beast_sheep", stands.out(root), stands.out(root + way * 0.7), 0.6 * stands.size, "turn", 0.65, 0.3, UP, share=0.22)


def pig_tail():
    """The curl wagging from side to side, and twitching up and down now and then: it is small, so both are wide."""
    root, tip = (-0.80, 0.83, -0.02), (-1.02, 0.965, 0.06)
    return [tail("beast_pig", pig, root, tip, 0.11, 1.1, 1.6, axis=UP),
            {**tail("beast_pig", pig, root, tip, 0.11, 0.9, 0.5, axis=pig.STANDS.way((0, 0, 1))), "move": "flick"}]


def drips():
    """Latex dripping to the ground from the fat drop that ends each tree's two shorter runs (groves.py rubber_tree). The
    two taps of a tree take turns, half a cycle apart (phase)."""
    found = []
    for part, x, z, height in (("tree_a", -0.14, -0.09, 0.38), ("tree_b", 0.13, -0.1, 0.35), ("tree_c", 0.0, 0.14, 0.32)):
        r = height * 0.115
        for turn, foot, phase in ((-0.85, 0.36, 0.0), (0.9, 0.2, 0.5)):
            y = foot * height - 0.36 * r
            out = np.interp(y, [height * 0.05, height * 0.16, height * 0.5], [r * 1.2, r, r * 0.9]) + 0.3 * r + 0.006
            a = np.pi / 2 + turn
            found.append({"kind": "drip", "part": part, "at": numbers(x + np.cos(a) * out, y, z + np.sin(a) * out),
                          "radius": 0.01, "size": 0.015, "height": round(float(y - 0.004), 5), "phase": phase})
    return found


def flaps():
    """An elephant's ears, each a broad plate swinging out and back about its front edge."""
    stands = elephant.STANDS
    found = []
    for ear in elephant.EARS:
        middle, root = stands.out(ear.out([(0.2, -0.1, 0), (0.02, -0.1, 0)]))
        flat, back, up = (stands.way(ear.axes @ np.array(d, float)) for d in ((0, 0, 1), (1, 0, 0), (0, 1, 0)))
        found.append({"part": "beast_elephant", "move": "sway", "amp": 0.4, "speed": 0.4, "axis": numbers(up), "pivot": numbers(root),
                      "loose": False, "cyl": numbers(middle, flat, -0.09 * stands.size, 0.09 * stands.size, 0.36 * stands.size),
                      "ramp": numbers(back, root @ back, root @ back + 0.2 * stands.size)})
    return found


def claws():
    """Each claw's two fingers, snapping shut on one another."""
    found = []
    for part, (s, yaw, high, x, z) in CRABS.items():
        turn = turn_of(yaw)
        place = np.array((x, high, z))
        for side in (1, -1):
            hand = np.array((side * 0.74, 0.6, 0.5)) * s
            way = np.array((-side * 0.12, 0.9, -0.3))
            way /= np.linalg.norm(way)
            across = np.array((side * 1.0, 0.12, 0.0))
            root = turn @ (hand + way * 0.14 * s) + place
            along = turn @ way
            for finger in (1, -1):
                middle = turn @ (hand + way * 0.14 * s + across * finger * 0.15 * s) + place
                axis = np.cross(along, turn @ (-finger * across))
                found.append({"part": part, "move": "flick", "amp": 0.75, "speed": 0.6, "axis": numbers(axis / np.linalg.norm(axis)),
                              "pivot": numbers(root), "loose": False, "cyl": numbers(middle, along, 0.0, 0.55 * s, 0.11 * s),
                              "ramp": numbers(along, root @ along, root @ along + 0.18 * s)})
    return found


def glint(on, material, count, radius=0.075):
    return {"kind": "glint", "at": [0, 0, 0], "radius": radius, "on": on, "material": material, "count": count}


ANIM = {
    "cow": [*ears("beast_cow", cow, cow.COW_EARS),
            tail("beast_cow", cow, (-0.69, 0.93, 0.005), (-0.80, 0.22, 0.08), 0.085, 0.45, 0.45)],
    "deer": ears("beast_deer", deer, deer.EARS, amp=1.2),
    "horse": [horse_tail()],
    "ivory": flaps(),
    "pig": pig_tail(),
    "sheep": [sheep_head()],
    "crab": claws(),
    "methane": [{"part": "nodecal_chunk_*", "move": "float", "speed": 0.3, "amp": 0, "axis": [0.026, 0.22, 0.16]}],
    "thermal_vent": [{"part": "contour_cracks", "light": "pulse", "color": "fire", "material": "VentEmber"}],
}

EFFECTS = {
    "ancienttemple": [{"kind": "halo", "part": "temple", "at": [0, 0.31, 0.02], "radius": 0.15, "pattern": "pulse", "color": "fire"}],
    "bauxite": [glint("outcrop*", "Bauxite", 4)],
    "copper": [glint("outcrop*", "Copper", 4)],
    "iron": [glint("outcrop*", "Iron", 4)],
    "lead": [glint("outcrop*", "Lead", 4)],
    "obsidian": [glint("outcrop*", "Obsidian", 4)],
    "gems": [glint("outcrop*", "Gems", 6, 0.09)],
    "gold": [glint("outcrop*", "Gold", 6, 0.09)],
    "silver": [glint("outcrop*", "Silver", 6, 0.09)],
    "uranium": [glint("outcrop*", "Uranium", 6, 0.09)],
    "coal": [{"kind": "pebble", "part": "outcrop", "at": [-0.054, 0.18, 0.24], "radius": 0.11, "height": 0.17}],
    "marble": [{"kind": "pebble", "part": "outcrop", "at": [-0.206, 0.16, 0.02], "radius": 0.11, "height": 0.16}],
    "fossils": [{"kind": "drift", "at": [-0.22, 0.04, 0.02], "radius": 0.06, "height": 0.13}],
    "pearls": [glint("nodecal_oyster_a", "Pearl", 3, 0.13), glint("nodecal_oyster_b", "Pearl", 2, 0.09)],
    "rubber": drips(),
    "salt": [glint("ground_ridge_*", "Salt", 14, 0.06)],
    "thermal_vent": [{"kind": "geyser", "at": [0, 0.06, 0], "radius": 0.075, "height": 0.6, "thin": 0.66}],
}
