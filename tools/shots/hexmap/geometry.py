"""Hex geometry of the game's grid: pointy-top hexes, odd rows shifted right."""
from __future__ import annotations

import math

SQRT3 = math.sqrt(3)
DIRECTION_NAMES = ("E", "NE", "NW", "W", "SW", "SE")

# Corner c sits at 60c + 30 degrees measured with +Y up, so corner 0 is the upper right of a
# pointy-top hex. Edge d runs between corners d and d - 1, which puts edge 0 east, 1 north-east,
# 2 north-west, 3 west, 4 south-west and 5 south-east, the order of Hex.Directions.
CORNERS = [(math.cos(math.radians(60 * c + 30)), -math.sin(math.radians(60 * c + 30))) for c in range(6)]

# Odd-row offset neighbours (column, row) in Hex.Directions order, per row parity.
NEIGHBOURS = {
    0: ((1, 0), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1)),
    1: ((1, 0), (1, -1), (0, -1), (-1, 0), (0, 1), (1, 1)),
}


class HexGrid:
    """Row-major odd-row offset map. With `wrap` the columns wrap east-west, as the game's maps do."""

    def __init__(self, width: int, height: int, wrap: bool = False):
        self.width, self.height, self.wrap = width, height, wrap

    @property
    def count(self) -> int:
        return self.width * self.height

    def tile(self, col: int, row: int) -> int | None:
        if self.wrap:
            col %= self.width
        return row * self.width + col if 0 <= row < self.height and 0 <= col < self.width else None

    def offset(self, tile: int) -> tuple[int, int]:
        return tile % self.width, tile // self.width

    def neighbour(self, tile: int, direction: int) -> int | None:
        col, row = self.offset(tile)
        dc, dr = NEIGHBOURS[row & 1][direction]
        return self.tile(col + dc, row + dr)

    def centre(self, tile: int) -> tuple[float, float]:
        """Centre in hex-radius units, y down; unwrapped, so a wrapped neighbour is a map's width away."""
        col, row = self.offset(tile)
        return SQRT3 * (col + 0.5 * (row & 1)), 1.5 * row

    def axial(self, tile: int) -> tuple[int, int]:
        col, row = self.offset(tile)
        return col - (row - (row & 1)) // 2, row

    def distance(self, a: int, b: int) -> int:
        """Hex distance on the axial grid, the same metric GameState reports (shortest across the wrap)."""
        (aq, ar), (bq, br) = self.axial(a), self.axial(b)
        best = None
        for shift in ((-self.width, 0, self.width) if self.wrap else (0,)):
            dq, dr = aq - (bq + shift), ar - br
            value = max(abs(dq), abs(dr), abs(dq + dr))
            best = value if best is None else min(best, value)
        return best
