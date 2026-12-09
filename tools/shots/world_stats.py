"""Load a world dump (tools/Ariel.WorldDump) and measure it.

The dump holds one array per plot field, row-major. `World` wraps it with the grid and the
decoded names; `measure` returns the numbers the world maps print under each picture.

Coastline complexity is the number of land-water edges, over 4*sqrt(3)*sqrt(land tiles). A hex
disc of A tiles has about 4*sqrt(3)*sqrt(A) edges (A = 3n^2, edges = 12n), so 1.0 is one round
continent and a ragged or broken-up coast scores higher. Only edges to ocean and coast count: lakes
are water for land area and landmasses but not for the coast. Edges off a bounded map's border are
no coast; the east-west wrap is crossed.

Rivers run along tile edges from corner to corner. A river system is a set of river edges joined
at shared corners; its length is its main stem, the longest corner-to-corner path through it, and
a fork is a corner where three river edges meet.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from hexmap import CORNERS, SQRT3, TREES, HexGrid, short_id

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
        self.options = doc.get("options") or {}
        self.river, self.lake, self.starts = doc["river"], doc["lake"], doc["starts"]
        self.cliff, self.level = doc["cliff"], doc["level"]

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
    return components(world, lambda t: not world.is_water(t))


def seas(world: World) -> list[int]:
    """Sizes of the connected bodies of sea water (lakes left out), largest first: one means a ship can reach every
    shore."""
    return components(world, lambda t: world.is_water(t) and not world.is_lake(t))


def components(world: World, member) -> list[int]:
    """Sizes of the connected groups of tiles `member` accepts, largest first."""
    grid, seen, sizes = world.grid, bytearray(world.grid.count), []
    for start in range(grid.count):
        if seen[start] or not member(start):
            continue
        seen[start], stack, size = 1, [start], 0
        while stack:
            tile = stack.pop()
            size += 1
            for direction in range(6):
                other = grid.neighbour(tile, direction)
                if other is not None and not seen[other] and member(other):
                    seen[other] = 1
                    stack.append(other)
        sizes.append(size)
    return sorted(sizes, reverse=True)


def cliff_edges(world: World) -> list[tuple[int, int]]:
    """(tile, direction) of every cliff, once per edge: the edge carries a cliff bit on either side and the two tiles
    stand at different heights, the rule the scenario plans and `mise run validate` use."""
    grid, edges = world.grid, []
    for tile in range(grid.count):
        for direction in range(6):
            other = grid.neighbour(tile, direction)
            if other is None or other < tile:
                continue
            mirror = (direction + 3) % 6
            cliffed = world.cliff[tile] & (1 << direction) or world.cliff[other] & (1 << mirror)
            if cliffed and world.level[tile] != world.level[other]:
                edges.append((tile, direction))
    return edges


def cliff_runs(world: World) -> dict[str, list[int]]:
    """Lengths of the cliffs, as one cliff per run of cliff edges joined end to end (at shared corners) with the same
    kind of ground below, in tiles along the high side, longest first: "sea" where the low side is water, "land"
    elsewhere. Edge d of a tile runs between its corners d and d - 1."""
    runs: dict[str, list[int]] = {}
    for kind in ("sea", "land"):
        edges = [(t, d) for t, d in cliff_edges(world) if world.is_water(_low(world, t, d)) == (kind == "sea")]
        at: dict = {}
        for i, (t, d) in enumerate(edges):
            for corner in (corner_key(world.grid, t, d), corner_key(world.grid, t, d - 1)):
                at.setdefault(corner, []).append(i)
        seen, lengths = set(), []
        for start in range(len(edges)):
            if start in seen:
                continue
            seen.add(start)
            stack, high = [start], set()
            while stack:
                i = stack.pop()
                t, d = edges[i]
                high.add(_high(world, t, d))
                for corner in (corner_key(world.grid, t, d), corner_key(world.grid, t, d - 1)):
                    for j in at[corner]:
                        if j not in seen:
                            seen.add(j)
                            stack.append(j)
            lengths.append(len(high))
        runs[kind] = sorted(lengths, reverse=True)
    return runs


def _ends(world: World, tile: int, direction: int) -> tuple[int, int]:
    other = world.grid.neighbour(tile, direction)
    return (tile, other) if world.level[tile] > world.level[other] else (other, tile)


def _high(world: World, tile: int, direction: int) -> int:
    return _ends(world, tile, direction)[0]


def _low(world: World, tile: int, direction: int) -> int:
    return _ends(world, tile, direction)[1]


def corner_key(grid: HexGrid, tile: int, index: int) -> tuple[int, int]:
    """A corner shared by up to three tiles, as whole half-hex-width and half-row units, wrapped."""
    cx, cy = grid.centre(tile)
    dx, dy = CORNERS[index % 6]
    x, y = round((cx + dx) / (SQRT3 / 2)), round(2 * (cy + dy))
    return (x % (2 * grid.width) if grid.wrap else x), y


def river_systems(world: World) -> list[tuple[int, int]]:
    """(main stem length, forks) per river system, longest first. Edge d of a tile runs between its
    corners d and d - 1."""
    grid, links = world.grid, {}
    for tile in range(grid.count):
        bits = world.river[tile]
        for direction in range(6):
            if bits & (1 << direction):
                a, b = corner_key(grid, tile, direction), corner_key(grid, tile, direction - 1)
                links.setdefault(a, set()).add(b)
                links.setdefault(b, set()).add(a)

    def farthest(start, members):
        depth, stack = {start: 0}, [start]
        while stack:
            corner = stack.pop()
            for other in links[corner]:
                if other not in depth:
                    depth[other] = depth[corner] + 1
                    stack.append(other)
        members.update(depth)
        end = max(depth, key=depth.get)
        return end, depth[end]

    seen, systems = set(), []
    for corner in links:
        if corner in seen:
            continue
        members: set = set()
        end, _ = farthest(corner, members)
        _, stem = farthest(end, set())
        seen |= members
        systems.append((stem, sum(1 for c in members if len(links[c]) >= 3)))
    return sorted(systems, reverse=True)


def cliff_summary(world: World) -> dict:
    """Cliff counts and lengths (in tiles) for sea and land cliffs, with how many are a single tile long."""
    out = {}
    for kind, lengths in cliff_runs(world).items():
        out[f"{kind}_cliffs"] = len(lengths)
        out[f"{kind}_cliff_single"] = sum(1 for n in lengths if n == 1)
        out[f"{kind}_cliff_longest"] = lengths[:LARGEST]
        out[f"{kind}_cliff_median"] = lengths[len(lengths) // 2] if lengths else 0
    out["land_cliff_wraps"] = cliff_wraps(world)
    return out


def cliff_wraps(world: World) -> int:
    """Tiles that land cliffs wrap around: three or more of the tile's edges are cliffs over land, so the cliffs curl
    around it (raised or sunken) rather than running past it as a line."""
    edges = [0] * world.grid.count
    for tile, direction in cliff_edges(world):
        other = world.grid.neighbour(tile, direction)
        if not world.is_water(tile) and not world.is_water(other):
            edges[tile] += 1
            edges[other] += 1
    return sum(1 for n in edges if n >= 3)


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
    rivers = river_systems(world)
    terrain_count: dict[str, int] = {}
    for tile in range(grid.count):
        name = "lake" if world.is_lake(tile) else world.terrain_name(tile)
        terrain_count[name] = terrain_count.get(name, 0) + 1
    percent = lambda n, of: round(100.0 * n / of, 1) if of else 0.0
    trees = sum(1 for t in land if world.feature_name(t) in TREES)
    return {
        "generator": world.generator, "world": world.size, "seed": world.seed,
        **({"tuning": world.tuning} if world.tuning else {}),
        **({"options": world.options} if world.options else {}),
        "map": f"{grid.width}x{grid.height}{' wrap' if grid.wrap else ''}", "tiles": grid.count,
        "land_percent": percent(len(land), grid.count),
        "landmasses": len(sizes), "largest_landmasses": sizes[:LARGEST],
        "seas": len(seas(world)), "largest_seas": seas(world)[:LARGEST],
        "coast_edges": coast_edges,
        "coast_complexity": round(coast_edges / (HEX_DISC_EDGES * math.sqrt(len(land))), 2) if land else 0.0,
        "terrain_percent": {k: percent(v, grid.count) for k, v in sorted(terrain_count.items(), key=lambda kv: -kv[1])},
        "hills_percent_of_land": percent(sum(1 for t in land if world.kind[t] == HILLS), len(land)),
        "peaks_percent_of_land": percent(sum(1 for t in land if world.kind[t] == PEAK), len(land)),
        "forest_percent_of_land": percent(trees, len(land)),
        "lake_tiles": sum(world.lake),
        "river_edges": sum(bin(bits).count("1") for bits in world.river) // 2,
        "cliff_edges": len(cliff_edges(world)),
        **cliff_summary(world),
        "river_systems": len(rivers),
        "longest_rivers": [length for length, _ in rivers[:LARGEST]],
        "median_river": rivers[len(rivers) // 2][0] if rivers else 0,
        "river_forks": sum(forks for _, forks in rivers),
        "forked_rivers": sum(1 for _, forks in rivers if forks),
        "starts": len(world.starts),
    }
