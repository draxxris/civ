"""Shared pointy-top hex map drawing for the tools/shots scripts.

    from hexmap import HexGrid, HexCanvas

`HexGrid` is the game's odd-row offset grid (geometry, neighbours, distance, optional east-west
wrap). `HexCanvas` lays tiles out on a supersampled PNG and offers the primitives the scripts
compose: hex fills and outlines, edge lines (rivers, cliff rock), centre-to-centre links (roads),
text and hill marks. `palette` holds the colours and the font. What a tile means (scenario
rules, world stats) stays in the script that draws it.
"""
from .canvas import HexCanvas
from .geometry import CORNERS, DIRECTION_NAMES, NEIGHBOURS, SQRT3, HexGrid
from .palette import (COORD_INK, GRID_COLOUR, HILL_INK, INK, PALE_INK, RIVER_COLOUR, ROAD_COLOUR, CLIFF_COLOUR,
                      TERRAIN_FILL, TREE_INK, TREES, UNKNOWN_FILL, WATER_FILL, font, is_dark, short_id)

__all__ = [
    "HexCanvas", "HexGrid", "CORNERS", "DIRECTION_NAMES", "NEIGHBOURS", "SQRT3", "COORD_INK", "GRID_COLOUR",
    "HILL_INK", "INK", "PALE_INK", "RIVER_COLOUR", "ROAD_COLOUR", "CLIFF_COLOUR", "TERRAIN_FILL", "TREE_INK",
    "TREES", "UNKNOWN_FILL", "WATER_FILL", "font", "is_dark", "short_id",
]
