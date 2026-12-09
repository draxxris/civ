"""Load a world dump (tools/Ariel.WorldDump) and measure it.

The dump holds one array per plot field, row-major. `World` wraps it with the grid and the
decoded names; `measure` returns the numbers the world maps print under each picture.

Coastline complexity is the number of land-water edges, over 4*sqrt(3)*sqrt(land tiles). A hex
disc of A tiles has about 4*sqrt(3)*sqrt(A) edges (A = 3n^2, edges = 12n), so 1.0 is one round
continent and a ragged or broken-up coast scores higher. Only edges to ocean and coast count: lakes
are water for land area and landmasses but not for the coast. Edges off a bounded map's border are
no coast; the east-west wrap is crossed.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from hexmap import TREES, HexGrid, short_id

FLAT, HILLS, PEAK = 0, 1, 2
LARGEST = 5  # landmass sizes listed
HEX_DISC_EDGES = 4 * math.sqrt(3)


class World:
    def __init__(self, doc: dict):
        self.doc = doc
        self.generator, self.size, self.seed = doc["generator"], doc["world"], doc["seed"]
        self.grid = HexGrid(doc["width"], doc["height"], doc["wrap"])
        self.terrains = [short_id(t["id"]) for t in doc["terrains"]]
        self.terrain_water = [bool(t["water"]) for t in doc["terrains"]]
        self.features = [short_id(f) for f in doc["features"]]
        self.terrain, self.kind, self.feature = doc["terrain"], doc["kind"], doc["feature"]
        self.tuning = doc.get("tuning") or {}
        self.river, self.lake, self.starts = doc["river"], doc["lake"], doc["starts"]

    @classmethod
    def load(cls, path: Path) -> "World":
        return cls(json.loads(path.read_text()))

    @property
    def tuning_text(self) -> str:
        """The overrides this world was generated with, `waterPercent=65 noiseScale=24`; empty for the shipped tuning."""
        return " ".join(f"{key}={value}" for key, value in self.tuning.items())

    @property
    def label(self) -> str:
        return short_id(self.generator)

    def is_lake(self, tile: int) -> bool:
        return bool(self.lake[tile])

    def is_water(self, tile: int) -> bool:
        return self.is_lake(tile) or self.terrain_water[self.terrain[tile]]

    def terrain_name(self, tile: int) -> str:
        return self.terrains[self.terrain[tile]]

    def feature_name(self, tile: int) -> str | None:
        return self.features[self.feature[tile]] if self.feature[tile] >= 0 else None


def landmasses(world: World) -> list[int]:
    """Sizes of the connected land areas (hex adjacency, across the wrap), largest first."""
    grid, seen, sizes = world.grid, bytearray(world.grid.count), []
    for start in range(grid.count):
        if seen[start] or world.is_water(start):
            continue
        seen[start], stack, size = 1, [start], 0
        while stack:
            tile = stack.pop()
            size += 1
            for direction in range(6):
                other = grid.neighbour(tile, direction)
                if other is not None and not seen[other] and not world.is_water(other):
                    seen[other] = 1
                    stack.append(other)
        sizes.append(size)
    return sorted(sizes, reverse=True)


def measure(world: World) -> dict:
    grid = world.grid
    land = [t for t in range(grid.count) if not world.is_water(t)]
    coast_edges = 0
    for tile in land:
        for direction in range(6):
            other = grid.neighbour(tile, direction)
            if other is not None and world.is_water(other) and not world.is_lake(other):
                coast_edges += 1
    sizes = landmasses(world)
    terrain_count: dict[str, int] = {}
    for tile in range(grid.count):
        name = "lake" if world.is_lake(tile) else world.terrain_name(tile)
        terrain_count[name] = terrain_count.get(name, 0) + 1
    percent = lambda n, of: round(100.0 * n / of, 1) if of else 0.0
    trees = sum(1 for t in land if world.feature_name(t) in TREES)
    return {
        "generator": world.generator, "world": world.size, "seed": world.seed,
        **({"tuning": world.tuning} if world.tuning else {}),
        "map": f"{grid.width}x{grid.height}{' wrap' if grid.wrap else ''}", "tiles": grid.count,
        "land_percent": percent(len(land), grid.count),
        "landmasses": len(sizes), "largest_landmasses": sizes[:LARGEST],
        "coast_edges": coast_edges,
        "coast_complexity": round(coast_edges / (HEX_DISC_EDGES * math.sqrt(len(land))), 2) if land else 0.0,
        "terrain_percent": {k: percent(v, grid.count) for k, v in sorted(terrain_count.items(), key=lambda kv: -kv[1])},
        "hills_percent_of_land": percent(sum(1 for t in land if world.kind[t] == HILLS), len(land)),
        "peaks_percent_of_land": percent(sum(1 for t in land if world.kind[t] == PEAK), len(land)),
        "forest_percent_of_land": percent(trees, len(land)),
        "lake_tiles": sum(world.lake),
        "river_edges": sum(bin(bits).count("1") for bits in world.river) // 2,
        "starts": len(world.starts),
    }
