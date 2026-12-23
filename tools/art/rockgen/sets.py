"""Named sets of rocks: what each is (a kind and a seed) and in which materials it is painted."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rock:
    kind: str
    seed: int
    materials: tuple = ("granite",)
    moss: float = 1.0  # how much of the material's green the rock gets
    blocks: float = 0.0  # how far the value of each piece of the rock differs from the others', for rocks of cut blocks
    scooped: bool = False  # glass: every piece carries shell-shaped scars (knapped.py)

    @property
    def name(self) -> str:
        return f"{self.kind}_{self.seed}"


ALL = ("granite", "marble", "sandstone")


def _quarry(seed: int, stone: str, scooped: bool = False) -> list[Rock]:
    """What a quarry in one stone is put together from (tools/art/improvements_blender/quarry.py): its worked face, raw rock, and loose cut blocks."""
    raw = [Rock("stump", k, (stone,), 0.6, scooped=scooped) for k in (2, 3, 5, 8)]
    return [Rock("quarry", seed, (stone,), 0.25, 0.07, scooped), *raw, *(Rock("block", k, (stone,), 0.15, scooped=scooped) for k in (1, 2, 3, 4))]


SETS = {
    "milestone7": [
        Rock("stump", 2, ALL), Rock("stump", 3), Rock("stump", 5, ALL), Rock("stump", 6), Rock("stump", 7), Rock("stump", 8),
        Rock("pillar", 1, ("granite_pale",)), Rock("pillar", 2, ("granite_pale",)),
        Rock("cluster", 1, ("granite_pale",)), Rock("cluster", 2, ("granite_pale",)), Rock("cluster", 3, ("granite_pale",)),
        Rock("cluster", 4, ("granite_pale",)),
        Rock("quarry", 1, ALL, 0.25, 0.07), Rock("quarry", 2, ALL, 0.25, 0.07), Rock("quarry", 3, ALL, 0.25, 0.07),
    ],
    "quarry_granite": _quarry(1, "granite_grey"),
    "quarry_marble": _quarry(2, "marble"),
    "quarry_salt": _quarry(3, "salt"),
    "quarry_obsidian": _quarry(1, "obsidian", scooped=True),
}
