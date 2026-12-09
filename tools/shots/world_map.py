#!/usr/bin/env python3
"""Draw whole generated worlds as top-down hex PNGs, with stats and contact sheets.

    mise run world:map -- --generator all --world standard --seeds 1-9 --out /var/tmp/ariel/worlds
    python3 tools/shots/world_map.py DUMP.json ... --out DIR      (drawing only, from world:dump files)

The input is the JSON `mise run world:dump` writes (tools/Ariel.WorldDump). Per world it writes
DIR/SIZE/GENERATOR/seed-N.png: the map with its stats printed underneath. Per generator it writes
DIR/SIZE/sheet-GENERATOR.png, a grid of that generator's seeds (--sheet-cols wide), and
DIR/SIZE/overview.png, the first seed of every generator. The stats of every world go to
DIR/SIZE/stats.json and to stdout as one JSON list (definitions in tools/shots/world_stats.py).

The picture is a plan, not the renderer: deep ocean and coast are two blues, lakes a third; land
is coloured by terrain (as scenario_map.py), hills are shaded brown (plus a triangle on larger
hexes), peaks are dark, forest and jungle are dots, rivers blue edges, and each player's start a
red disc. There are no coordinate labels.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from hexmap import (PALE_INK, TERRAIN_FILL, TREES, UNKNOWN_FILL, HexCanvas, font, short_id)
from world_stats import HILLS, PEAK, World, cliff_edges, measure

COAST = "#78b6ec"
OCEAN = "#3a78c4"
LAKE = "#5aa6d6"
HILL_SHADE = "#8b6b3a"
FOREST_INK = "#1f5a1f"
JUNGLE_INK = "#0f4a3a"
START_FILL = "#e02020"
# Bolder and brighter than the scenario plans' river line, so rivers read at whole-map scale.
RIVER = "#0a4cff"
# Dark brown rock, so a cliff reads against tundra grey and plains yellow alike.
CLIFF = "#4a2c14"
PAGE = "#f2f0ea"
TEXT = "#202020"
MIN_HEX_FOR_TRIANGLE = 10


def blend(colour: str, other: str, amount: float) -> str:
    a = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def fill_colour(world: World, tile: int, warned: set[str]) -> str:
    name = world.terrain_name(tile)
    if world.is_lake(tile):
        return LAKE
    if world.is_water(tile):
        return COAST if "coast" in name else OCEAN
    if world.kind[tile] == PEAK or name == "peak":
        return TERRAIN_FILL["peak"]
    if name not in TERRAIN_FILL:
        if name not in warned:
            warned.add(name)
            print(f"warning: no colour for terrain '{name}', using grey", file=sys.stderr)
        return UNKNOWN_FILL
    colour = TERRAIN_FILL[name]
    return blend(colour, HILL_SHADE, 0.45) if world.kind[tile] == HILLS else colour


def render_map(world: World, hexes: int, supersample: int) -> Image.Image:
    grid = world.grid
    canvas = HexCanvas(grid, range(grid.count), hexes, supersample, background=PAGE, margin=0.3)
    warned: set[str] = set()
    for tile in range(grid.count):
        canvas.fill_hex(tile, fill_colour(world, tile, warned))
    for tile in range(grid.count):
        if world.is_water(tile):
            continue
        feature = world.feature_name(tile)
        if feature in TREES:
            canvas.disc(tile, 0.3, JUNGLE_INK if feature == "jungle" else FOREST_INK)
        if world.kind[tile] == HILLS and hexes >= MIN_HEX_FOR_TRIANGLE:
            canvas.hill_mark(tile)
    rock = canvas.stroke(0.38, 3)
    for tile, direction in cliff_edges(world):
        canvas.edge_line(tile, direction, CLIFF, rock)
    # Rivers after the rock, so a river that runs along a cliff still reads as water.
    river = canvas.stroke(0.32, 3)
    for tile in range(grid.count):
        bits = world.river[tile]
        for direction in range(6):
            if bits & (1 << direction):
                canvas.edge_line(tile, direction, RIVER, river)
    for start in world.starts:
        canvas.disc(start, 0.75, START_FILL, PALE_INK, canvas.stroke(0.12, 2))
    return canvas.finish()


def headline(stats: dict) -> str:
    largest = stats["largest_landmasses"][0] if stats["largest_landmasses"] else 0
    longest = stats["longest_rivers"][0] if stats["longest_rivers"] else 0
    return (f"land {stats['land_percent']:.0f}%  masses {stats['landmasses']} (largest {largest})  seas {stats['seas']}  "
            f"coast {stats['coast_complexity']:.2f}  rivers {stats['river_systems']} (longest {longest}, "
            f"{stats['forked_rivers']} forked)")


def setting_lines(stats: dict) -> list[str]:
    """The tuning overrides and the generator's options the world was made with, a line each when there are any."""
    lines = []
    for key in ("tuning", "options"):
        if values := stats.get(key):
            lines.append(f"{key}: " + " ".join(f"{name}={value}" for name, value in values.items()))
    return lines


def cell_header(world: World, stats: dict, size: str) -> list[str]:
    return [f"{world.label}  seed {world.seed}  ({size})", headline(stats), *setting_lines(stats)]


def stats_lines(stats: dict) -> list[str]:
    terrain = "  ".join(f"{name} {value:g}%" for name, value in stats["terrain_percent"].items())
    return [
        f"{short_id(stats['generator'])}  seed {stats['seed']}  {stats['world']}  {stats['map']}  {stats['starts']} starts",
        *setting_lines(stats),
        f"land {stats['land_percent']}%  landmasses {stats['landmasses']}  largest {stats['largest_landmasses']}  "
        f"seas {stats['seas']}  largest {stats['largest_seas']}",
        f"coast edges {stats['coast_edges']}  complexity {stats['coast_complexity']} (1.0 = one round continent)",
        f"hills {stats['hills_percent_of_land']}% of land  peaks {stats['peaks_percent_of_land']}%  "
        f"forest/jungle {stats['forest_percent_of_land']}%  rivers {stats['river_edges']} edges  cliffs {stats['cliff_edges']} edges  "
        f"lakes {stats['lake_tiles']} tiles",
        f"rivers {stats['river_systems']}  longest {stats['longest_rivers']} edges  median {stats['median_river']}  "
        f"forks {stats['river_forks']} on {stats['forked_rivers']} rivers",
        f"terrain (of all tiles): {terrain}",
    ]


def text_block(lines: list[str], width: int, size: int, title_size: int | None = None) -> Image.Image:
    """The lines on a page-coloured strip; the first may be larger."""
    sizes = [title_size or size] + [size] * (len(lines) - 1)
    image = Image.new("RGB", (width, sum(round(s * 1.35) for s in sizes) + size // 2), PAGE)
    draw, y = ImageDraw.Draw(image), size // 4
    for line, s in zip(lines, sizes):
        draw.text((size // 2, y), line, font=font(s), fill=TEXT)
        y += round(s * 1.35)
    return image


def stack(images: list[Image.Image]) -> Image.Image:
    sheet = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), PAGE)
    y = 0
    for image in images:
        sheet.paste(image, (0, y))
        y += image.height
    return sheet


def contact_sheet(cells: list[tuple[Image.Image, list[str]]], columns: int, cell_width: int) -> Image.Image:
    """Cells of (map, header lines) in a grid, each map scaled to `cell_width`."""
    pieces = []
    for image, lines in cells:
        scaled = image.resize((cell_width, round(image.height * cell_width / image.width)), Image.Resampling.LANCZOS)
        pieces.append(stack([text_block(lines, cell_width, max(11, cell_width // 62), max(13, cell_width // 42)),
                             scaled]))
    gap, rows = 8, -(-len(pieces) // columns)
    row_height = [max(p.height for p in pieces[r * columns:(r + 1) * columns]) for r in range(rows)]
    sheet = Image.new("RGB", (columns * (cell_width + gap) + gap, sum(row_height) + (rows + 1) * gap), "#c8c4b8")
    y = gap
    for r in range(rows):
        for c, piece in enumerate(pieces[r * columns:(r + 1) * columns]):
            sheet.paste(piece, (gap + c * (cell_width + gap), y))
        y += row_height[r] + gap
    return sheet


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dumps", nargs="+", type=Path, help="world JSON files from `mise run world:dump`")
    parser.add_argument("--out", type=Path, default=Path("/var/tmp/ariel/worlds"), help="output directory")
    parser.add_argument("--width", type=int, default=1200, help="width of a single map picture in pixels (default 1200)")
    parser.add_argument("--hex", type=int, help="hex radius in pixels, instead of fitting --width")
    parser.add_argument("--supersample", type=int, default=2, help="draw at this multiple, then scale down (default 2)")
    parser.add_argument("--sheet-cols", type=int, default=3, help="maps per row of a contact sheet (default 3)")
    parser.add_argument("--sheet-width", type=int, default=640, help="width of one map on a contact sheet (default 640)")
    parser.add_argument("--no-sheets", dest="sheets", action="store_false", help="draw the single maps only")
    args = parser.parse_args(argv)

    worlds = [World.load(path) for path in args.dumps]
    groups: dict[str, dict[str, list[tuple[World, dict, Image.Image]]]] = {}
    all_stats = []
    for world in worlds:
        stats = measure(world)
        hexes = args.hex or max(3, round(args.width / (3 ** 0.5 * (world.grid.width + 0.5 + 0.6))))
        image = render_map(world, hexes, args.supersample)
        folder = args.out / world.size / world.label
        folder.mkdir(parents=True, exist_ok=True)
        stack([text_block(stats_lines(stats), image.width, max(12, image.width // 70)), image]).save(
            folder / f"seed-{world.seed}.png")
        groups.setdefault(world.size, {}).setdefault(world.label, []).append((world, stats, image))
        all_stats.append(stats)
        print(f"{folder / f'seed-{world.seed}.png'}  {headline(stats)}", file=sys.stderr)

    for size, by_generator in groups.items():
        out = args.out / size
        (out / "stats.json").write_text(json.dumps([s for g in by_generator.values() for _, s, _ in g], indent=1))
        if not args.sheets:
            continue
        for label, entries in by_generator.items():
            contact_sheet([(img, cell_header(w, s, size)) for w, s, img in entries],
                          args.sheet_cols, args.sheet_width).save(out / f"sheet-{label}.png")
            print(out / f"sheet-{label}.png", file=sys.stderr)
        if len(by_generator) > 1:
            first = [(g[0][2], cell_header(g[0][0], g[0][1], size)) for g in by_generator.values()]
            contact_sheet(first, args.sheet_cols, args.sheet_width).save(out / "overview.png")
            print(out / "overview.png", file=sys.stderr)
    print(json.dumps(all_stats, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
