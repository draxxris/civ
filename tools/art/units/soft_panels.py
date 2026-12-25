"""Gentler panel edges on the pale cells, for the builders that ask for it.

kit_air darkens a panel's rim to SEAM, which reads as harsh outlines on white. gentle() raises the darkest vertex
shade of the white and cream cells for this process only, so other units are unchanged.
"""
import numpy as np

from shipkit import Ship

PALE = ("white", "cream")


def gentle(floor=0.66):
    emit = Ship._emit

    def softened(self, cell, p, n, uv, shade, tris, sway=None):
        if cell in PALE:
            shade = np.maximum(shade, floor)
        emit(self, cell, p, n, uv, shade, tris, sway)

    Ship._emit = softened
