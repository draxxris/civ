"""Lay pieces of texture on one square page, and fill the ground between them so smaller mips do not pick up a foreign colour."""
from __future__ import annotations

import numpy as np


def pack(islands, page, gap, most=None):
    """Lay the islands on a square page of texels, gap apart, as large as they will go or most, and return the texels to a unit
    of length. An island is anything with a wide, a high and an at."""
    order = sorted(range(len(islands)), key=lambda i: (-islands[i].high, -islands[i].wide, i))

    def lay(scale):
        """Skyline: each island goes where its top edge lies lowest."""
        line = np.zeros(page, dtype=int)
        for i in order:
            w, h = int(np.ceil(islands[i].wide * scale)) + 1 + 2 * gap, int(np.ceil(islands[i].high * scale)) + 1 + 2 * gap
            if w > page:
                return False
            tops = np.lib.stride_tricks.sliding_window_view(line, w).max(axis=1)
            x = int(tops.argmin())
            if tops[x] + h > page:
                return False
            islands[i].at = (x + gap, int(tops[x]) + gap)
            line[x:x + w] = tops[x] + h
        return True

    lo, hi = 0.0, min(page / max(i.wide for i in islands), most or np.inf)
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if lay(mid) else (lo, mid)
    lay(lo)
    return lo


def fill(rgb, known):
    """Colour what no island covers from the nearest islands, coarser with the distance."""
    if known.all() or len(rgb) == 1:
        return rgb
    n = len(rgb) // 2
    w = known.astype(float)[..., None]
    sums = (rgb * w).reshape(n, 2, n, 2, -1).sum(axis=(1, 3))
    count = w.reshape(n, 2, n, 2, 1).sum(axis=(1, 3))
    small = fill(sums / np.maximum(count, 1), count[..., 0] > 0)
    return np.where(known[..., None], rgb, small.repeat(2, axis=0).repeat(2, axis=1))
