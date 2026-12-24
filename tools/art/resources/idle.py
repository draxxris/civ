"""What moves, shines and drips on each map resource while nothing happens: the scene extras ``anim`` (rules over a
part's triangles) and ``effects`` the game reads (ImprovementRenderer.Motion.cs and ImprovementRenderer.Effects.cs).
run.py adds them to the model of the same name; the effects a site has of its own (sites.py EFFECTS) stay with it.

Positions are the finished model's. Where an animal's ear or a crab's finger is follows from how it was built."""
from __future__ import annotations

import numpy as np

from .beasts import cow, deer, elephant, horse, pig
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


def ears(part, beast, frames, speed=0.33):
    """A quick twitch of each ear, its tip up and down."""
    found = []
    for ear in frames:
        root, tip = beast.STANDS.out(ear.out([(0.02, 0, 0), (0.19, 0, 0)]))
        axis = np.cross(tip - root, UP)
        found.append(limb(part, root, tip, 0.07 * ear.scale * beast.STANDS.size, "flick", 0.7, speed, axis / np.linalg.norm(axis)))
    return found


def tail(part, beast, root, tip, radius, amp, speed, axis=None):
    """A tail swinging from its root, across the animal unless told otherwise."""
    stands = beast.STANDS
    root, tip = stands.out([root, tip])
    return limb(part, root, tip, radius * stands.size, "sway", amp, speed, stands.way((1, 0, 0)) if axis is None else axis)


def horse_tail():
    """The mare's full fall of hair: all of her behind the hind legs, the further from the dock the freer."""
    rule = tail("beast_horse", horse, (-0.66, 0.95, 0), (-0.8, 0.3, -0.02), 0.2, 0.3, 0.5)
    stands = horse.STANDS
    rule["cyl"] = numbers(stands.out((-0.665, 0.6, 0)), stands.way((-1, 0, 0)), 0.0, 0.35 * stands.size, 0.55 * stands.size)
    return rule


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
                found.append({"part": part, "move": "flick", "amp": 0.6, "speed": 0.45, "axis": numbers(axis / np.linalg.norm(axis)),
                              "pivot": numbers(root), "loose": False, "cyl": numbers(middle, along, 0.0, 0.55 * s, 0.11 * s),
                              "ramp": numbers(along, root @ along, root @ along + 0.18 * s)})
    return found


def glint(on, material, count, radius=0.05):
    return {"kind": "glint", "at": [0, 0, 0], "radius": radius, "on": on, "material": material, "count": count}


ANIM = {
    "cow": [*ears("beast_cow", cow, cow.COW_EARS),
            tail("beast_cow", cow, (-0.69, 0.93, 0.005), (-0.80, 0.22, 0.08), 0.085, 0.45, 0.45)],
    "deer": ears("beast_deer", deer, deer.EARS),
    "horse": [horse_tail()],
    "ivory": flaps(),
    "pig": [tail("beast_pig", pig, (-0.80, 0.83, -0.02), (-1.02, 0.965, 0.06), 0.11, 0.6, 1.4, axis=UP)],
    "crab": claws(),
    "methane": [{"part": "nodecal_chunk_*", "move": "float", "speed": 0.3, "amp": 0, "axis": [0.012, 0.11, 0.09]}],
    "thermal_vent": [{"part": "contour_cracks", "light": "pulse", "color": "fire", "material": "VentEmber"}],
}

EFFECTS = {
    "ancienttemple": [{"kind": "halo", "part": "temple", "at": [0, 0.31, 0.02], "radius": 0.1, "pattern": "pulse", "color": "fire"}],
    "bauxite": [glint("outcrop*", "Bauxite", 4)],
    "copper": [glint("outcrop*", "Copper", 4)],
    "iron": [glint("outcrop*", "Iron", 4)],
    "lead": [glint("outcrop*", "Lead", 4)],
    "obsidian": [glint("outcrop*", "Obsidian", 4)],
    "gems": [glint("outcrop*", "Gems", 6, 0.065)],
    "gold": [glint("outcrop*", "Gold", 6, 0.065)],
    "coal": [{"kind": "pebble", "part": "outcrop", "at": [-0.054, 0.18, 0.24], "radius": 0.11, "height": 0.17}],
    "marble": [{"kind": "pebble", "part": "outcrop", "at": [-0.206, 0.16, 0.02], "radius": 0.11, "height": 0.16}],
    "fossils": [{"kind": "drift", "at": [-0.22, 0.04, 0.02], "radius": 0.07, "height": 0.07}],
    "pearls": [glint("nodecal_oyster_a", "Pearl", 1, 0.09), glint("nodecal_oyster_b", "Pearl", 1, 0.06)],
    "rubber": [{"kind": "drip", "part": part, "at": [x, 0.085, z], "radius": 0.01, "height": 0.07}
               for part, x, z in (("tree_a", -0.14, -0.016), ("tree_b", 0.13, -0.032), ("tree_c", 0.0, 0.203))],
    "salt": [glint("ground_ridge_*", "Salt", 14, 0.032)],
    "thermal_vent": [{"kind": "geyser", "at": [0, 0.06, 0], "radius": 0.07, "height": 0.95}],
}
