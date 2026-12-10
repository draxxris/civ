"""A supersampled picture of a set of hexes, with the drawing primitives the map scripts compose."""
from __future__ import annotations

import math
from typing import Iterable

from PIL import Image, ImageDraw

from .geometry import CORNERS, HexGrid
from .palette import HILL_INK, font


class HexCanvas:
    """Lay `tiles` of `grid` out at `hexes` output pixels per hex radius and draw on them.

    Every draw call takes pixel widths; `stroke(fraction)` turns a fraction of the hex radius into
    one at the drawing scale. `where[tile]` is a tile's centre in drawing pixels and `scale` the
    drawing pixels per hex radius, for callers that place text themselves. `finish()` scales the
    supersampled drawing down to the output size.
    """

    def __init__(self, grid: HexGrid, tiles: Iterable[int], hexes: int, supersample: int,
                 background: str = "#f2f0ea", margin: float = 0.62, extra_top: float = 0.0):
        self.grid, self.supersample = grid, supersample
        self.tiles = list(tiles)
        self.scale = hexes * supersample
        centres = {tile: grid.centre(tile) for tile in self.tiles}
        left = min(x for x, _ in centres.values()) - 0.866 - margin
        top = min(y for _, y in centres.values()) - 1 - margin - extra_top
        right = max(x for x, _ in centres.values()) + 0.866 + margin
        bottom = max(y for _, y in centres.values()) + 1 + margin
        self.out_width, self.out_height = math.ceil((right - left) * hexes), math.ceil((bottom - top) * hexes)
        self.image = Image.new("RGB", (self.out_width * supersample, self.out_height * supersample), background)
        self.draw = ImageDraw.Draw(self.image)
        self.where = {tile: ((x - left) * self.scale, (y - top) * self.scale) for tile, (x, y) in centres.items()}

    def stroke(self, fraction: float, minimum: int = 1) -> int:
        """A line width of `fraction` of a hex radius, at least `minimum` drawing pixels."""
        return max(minimum, round(fraction * self.scale))

    def corner(self, tile: int, index: int) -> tuple[float, float]:
        cx, cy = self.where[tile]
        dx, dy = CORNERS[index % 6]
        return cx + dx * self.scale, cy + dy * self.scale

    def outline(self, tile: int) -> list[tuple[float, float]]:
        return [self.corner(tile, c) for c in range(6)]

    def edge(self, tile: int, direction: int) -> list[tuple[float, float]]:
        return [self.corner(tile, direction), self.corner(tile, direction - 1)]

    def fill_hex(self, tile: int, colour: str) -> None:
        self.draw.polygon(self.outline(tile), fill=colour)

    def outline_hex(self, tile: int, colour: str, width: int) -> None:
        points = self.outline(tile)
        self.draw.line(points + [points[0]], fill=colour, width=width, joint="curve")

    def edge_line(self, tile: int, direction: int, colour: str, width: int) -> None:
        self.draw.line(self.edge(tile, direction), fill=colour, width=width)

    def link(self, tile: int, other: int, colour: str, width: int) -> None:
        """A line between two tile centres (a road)."""
        self.draw.line([self.where[tile], self.where[other]], fill=colour, width=width)

    def text(self, xy: tuple[float, float], text: str, size: float, ink: str) -> None:
        self.draw.text(xy, text, font=font(round(size)), fill=ink, anchor="mm")

    def hill_mark(self, tile: int, colour: str = HILL_INK, size: float = 0.3, width: float = 0.05) -> None:
        """A faint triangle: hill relief that reads without a label."""
        cx, cy = self.where[tile]
        size *= self.scale
        self.draw.polygon([(cx, cy - size), (cx - size * 0.95, cy + size * 0.62), (cx + size * 0.95, cy + size * 0.62)],
                          outline=colour, width=max(2, round(width * self.scale)))

    def disc(self, tile: int, radius: float, fill: str | None, outline: str | None = None, width: int = 1) -> None:
        """A filled circle at a tile's centre; `radius` in hex radii."""
        cx, cy = self.where[tile]
        r = radius * self.scale
        self.draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline, width=width)

    def finish(self) -> Image.Image:
        if self.supersample > 1:
            return self.image.resize((self.out_width, self.out_height), Image.Resampling.LANCZOS)
        return self.image
