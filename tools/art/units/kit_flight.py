"""Rotorcraft and missile pieces on top of kit_air: faceted lofts, rotor blades, barrels, ducts, fins and trusses."""
from __future__ import annotations

import math

import numpy as np

from kit_air import *  # noqa: F401,F403
from kit_air import TAU, V, _unplated, bolt, face, line, oriented, plate, plated, revolve, rod, unit


def loft(ship, stations, cells, axis_y, w=.005, sides=(1, -1), rivets=False, caps=(None, None), x0=0.0, shade=1.0):
    """A faceted body of flat panels. stations are (z, [(x, y), ...]) half sections from the bottom centre to the top
    centre; cells(i, j, side) names the panel between stations i, i+1 and section points j, j+1 (None leaves a hole)."""
    pick = cells if callable(cells) else (lambda i, j, side: cells)
    for side in sides:
        for i in range(len(stations) - 1):
            (z0, a), (z1, b) = stations[i], stations[i + 1]
            for j in range(len(a) - 1):
                cell = pick(i, j, side)
                if cell is None:
                    continue
                q = [V(x0 + side * a[j][0], a[j][1], z0), V(x0 + side * a[j + 1][0], a[j + 1][1], z0),
                     V(x0 + side * b[j + 1][0], b[j + 1][1], z1), V(x0 + side * b[j][0], b[j][1], z1)]
                out = sum(q) / 4 - V(x0, axis_y, (z0 + z1) / 2)
                out[2] *= .1
                face(ship, cell, q, out, w=w, shade=shade * (.82 if j == 0 else 1.0), rivets=rivets)
    for cell, k, other in ((caps[0], 0, -1), (caps[1], -1, 0)):
        if cell:
            z, a = stations[k]
            pts = [V(x0 + x, y, z) for x, y in a] + [V(x0 - x, y, z) for x, y in a[::-1]]
            face(ship, cell, pts, V(0, 0, 1 if z > stations[other][0] else -1), w=w, shade=shade * .9)


def seam_line(ship, stations, j, r=.004, cell="yellow", sides=(1, -1), i0=0, i1=None, out=.001, x0=0.0):
    """A raised bead along section point j of a loft."""
    for side in sides:
        line(ship, [V(x0 + side * (a[j][0] + out), a[j][1] + out, z) for z, a in stations[i0:i1]], r, cell)


def block(ship, cell, centre, size, c=.008, w=.004, axes=None, rivets=False, shade=1.0):
    """A box with chamfered edges, every face its own panel."""
    centre = np.asarray(centre, float)
    A = np.eye(3) if axes is None else np.asarray(axes, float)
    h = np.asarray(size, float) / 2
    c = min(c, h.min() * .8)

    def P(v):
        return centre + A[0] * v[0] + A[1] * v[1] + A[2] * v[2]

    def vert(s, keep):
        return P([s[k] * (h[k] if k == keep else h[k] - c) for k in range(3)])

    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    if h.max() < .022:  # a small fitting: six plain faces with their own tones say enough
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            for s in (1, -1):
                q = [P([s * h[n] if n == i else (a if n == j else b) * h[n] for n in range(3)]) for a, b in signs]
                oriented(ship, cell, q, A[i] * s, shade=[shade * .7, shade * .85, shade, shade * .85])
        return
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (1, -1):
            pts = []
            for a, b in signs:
                t = [0, 0, 0]
                t[i], t[j], t[k] = s, a, b
                pts.append(vert(t, i))
            face(ship, cell, pts, A[i] * s, w=w, rivets=rivets, shade=shade)
        for a, b in signs:  # the edge strips along axis i
            t0, t1 = [0, 0, 0], [0, 0, 0]
            t0[i], t0[j], t0[k] = 1, a, b
            t1[i], t1[j], t1[k] = -1, a, b
            oriented(ship, cell, [vert(t0, j), vert(t1, j), vert(t1, k), vert(t0, k)], A[j] * a + A[k] * b,
                     shade=shade * .93)
    for sx in (1, -1):
        for sy in (1, -1):
            for sz in (1, -1):
                t = (sx, sy, sz)
                oriented(ship, cell, [vert(t, 0), vert(t, 1), vert(t, 2)], A[0] * sx + A[1] * sy + A[2] * sz,
                         shade=shade * .93)


def rivet_row(ship, a, b, normal, n=4, r=.0035):
    a, b = np.asarray(a, float), np.asarray(b, float)
    for k in range(n):
        bolt(ship, a + (b - a) * ((k + .5) / n), normal, r)


def barrel(ship, a, b, r, cell="iron", sides=12, collar=True):
    """A round gun barrel with a muzzle collar and a dark bore."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    ship.tube(cell, [a, b], r, sides)
    tip = np.linalg.norm(b - a)
    if collar:
        revolve(ship, a, d, [(tip - r * 4, r, "dark"), (tip - r * 3.6, r * 1.45, cell), (tip, r * 1.45, "dark"),
                             (tip, r * .7, "dark"), (tip - r, .0005, None)], sides, 1)


@_unplated
def rotor_blade(ship, hub, d, across, r0, r1, chord, cell="iron", tip=None, edge=None, droop=0.0, pitch=.14,
                thick=.004, plain=False):
    """A flat blade running along d from the hub, chord along across, its end cut off at a slant."""
    hub, d, across = np.asarray(hub, float), unit(np.asarray(d, float)), unit(np.asarray(across, float))
    up = unit(np.cross(across, d))
    if up[1] < -.5:
        up = -up
    h = chord / 2
    L = r1 - r0
    rows = [(r0, .45), (r0 + L * .1, 1.0), (r0 + L * .5, 1.0), (r1 - L * .11, 1.0), (r1 - L * .04, .8), (r1, .4)]

    def pt(r, k, side):
        f = (r - r0) / L
        y = up * (-droop * f * f)
        c = across * (k * h * dict(rows)[r])
        t = up * (thick * (1.0 if k == 0 else .15) * side + (k * h * pitch))
        return hub + d * r + c + t + y

    for n in range(len(rows) - 1):
        a, b = rows[n][0], rows[n + 1][0]
        name = tip if tip and n >= 3 else cell
        for side in (1, -1):
            for k0, k1 in ((-1, 0), (0, 1)):
                q = [pt(a, k0, side), pt(b, k0, side), pt(b, k1, side), pt(a, k1, side)]
                if side > 0 and not plain:
                    face(ship, name, q, up, w=.0028)
                else:  # the underside is hardly seen: plain, darker at the rim
                    oriented(ship, name, q, up * side, shade=[.8 if k0 else .95, .8 if k0 else .95,
                                                             .8 if k1 else .95, .8 if k1 else .95])
    for k in (-1, 1):
        for n in range(len(rows) - 1):
            a, b = rows[n][0], rows[n + 1][0]
            oriented(ship, edge or cell, [pt(a, k, 1), pt(b, k, 1), pt(b, k, -1), pt(a, k, -1)], across * k)
    for r, s in ((r0, -1), (r1, 1)):
        oriented(ship, cell, [pt(r, -1, 1), pt(r, 0, 1), pt(r, 1, 1), pt(r, 1, -1), pt(r, 0, -1), pt(r, -1, -1)], d * s)


def fin(ship, cell, outline, normal, thick=.012, trim="yellow", trim_edges=(), r=None, w=.004, rivets=False,
        inset_cell=None, inset=.0):
    """A flat tail surface: outline in space, given thickness along normal, its chosen edges trimmed with a bead.
    inset_cell lays a second panel inside the outline on both faces."""
    n = unit(np.asarray(normal, float))
    pts = [np.asarray(p, float) for p in outline]
    plate(ship, cell, [p + n * thick / 2 for p in pts], n * thick, w=w, rivets=rivets)
    if inset_cell:
        mid = sum(pts) / len(pts)
        for s in (1, -1):
            inner = [p + unit(mid - p) * inset + n * s * (thick / 2 + .0016) for p in pts]
            face(ship, inset_cell, inner, n * s, w=w, rivets=rivets)
    for i in trim_edges:
        line(ship, [pts[i], pts[(i + 1) % len(pts)]], r or thick * .72, trim)


def truss(ship, ring_a, ring_b, bays, r=.0042, cell="steel"):
    """A braced boom between two section outlines of equal corner count."""
    a, b = [np.asarray(p, float) for p in ring_a], [np.asarray(p, float) for p in ring_b]
    k = len(a)

    def c(i, f):
        return a[i % k] + (b[i % k] - a[i % k]) * f

    for i in range(k):
        ship.tube(cell, [c(i, 0), c(i, 1)], r, 6, (True, True))
        for n in range(bays):
            f, g = n / bays, (n + 1) / bays
            ship.tube(cell, [c(i, g), c(i + 1, g)], r * .65, 4)
            ship.tube(cell, [c(i, f), c(i + 1, g)], r * .6, 4)
            ship.tube(cell, [c(i + 1, f), c(i, g)], r * .6, 4)
        ship.tube(cell, [c(i, 0), c(i + 1, 0)], r * .65, 4)


def knob(ship, at, axis, r, h, cell="steel", cap="yellow", sides=8):
    """A small round fitting standing on a surface."""
    revolve(ship, at, axis, [(-h * .3, r, cell), (h * .6, r, cell), (h, r * .7, cap), (h * 1.1, .0005, None)], sides, 1)
