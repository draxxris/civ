"""Colours and the font shared by the hex map drawings."""
from __future__ import annotations

import functools
from pathlib import Path

from PIL import ImageFont

# Fill by the part of the terrain id after the mod prefix.
TERRAIN_FILL = {
    "coast": "#3f7fd0", "ocean": "#3f7fd0", "slimy_coast": "#3f7fd0", "slimy_ocean": "#3f7fd0",
    "grass": "#5c9e46", "plains": "#d9c85c", "desert": "#efe8a8", "tundra": "#cfcfcf",
    "snow": "#cfe6f5", "marsh": "#3f8f80", "peak": "#2e2e33", "hill": "#8a9a58",
    "none": "#808080",
}
WATER_FILL = "#3f7fd0"
UNKNOWN_FILL = "#777777"
TREES = {"forest", "jungle"}

RIVER_COLOUR = "#2657a8"
ROAD_COLOUR = "#46301f"
CLIFF_COLOUR = "#8a8a90"
GRID_COLOUR = "#28282c"
TREE_INK = "#123a0f"
HILL_INK = "#8d9270"
INK = "#141414"
PALE_INK = "#ffffff"
COORD_INK = "#3c3c3c"


def short_id(value: str) -> str:
    """The part of a content id after the mod prefix: world:slimy_coast -> slimy_coast."""
    return value.rsplit(":", 1)[-1]


def is_dark(colour: str) -> bool:
    red, green, blue = (int(colour[index:index + 2], 16) / 255 for index in (1, 3, 5))
    return 0.299 * red + 0.587 * green + 0.114 * blue < 0.4


@functools.lru_cache(maxsize=32)
def font(size: int):
    for candidate in (
        "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default(size)
