"""Steel-ship pieces on top of shipkit: extra atlas colours, deckhouses, rails, turrets, funnels, radars, propellers.

Importing this swaps shipkit's unused sailing cells for steel colours (in this process only); "blue" stays the owner cell,
painted as plating instead of planks.
"""
from __future__ import annotations

import contextlib
import math

import numpy as np

import shipkit
from shipkit import Hull, Ship, V, output, unit  # noqa: F401

_SWAP = {
    "cream": ("light", (190, 194, 192), "plate"),
    "sail": ("white", (232, 231, 222), "flat"),
    "sailred": ("orange", (228, 110, 36), "metal"),
    "red": ("yellow", (242, 182, 34), "metal"),
    "blade": ("steel", (132, 138, 142), "plate"),
    "mast": ("glass", (46, 60, 62), "metal"),
    "wood": ("wood", (158, 90, 46), "planks"),
    "gold": ("teak", (216, 154, 90), "deck"),
}
_cells = {}
for _name, (_cx, _cy, _colour, _pattern) in shipkit.CELLS.items():
    if _name in _SWAP:
        _new, _colour, _pattern = _SWAP[_name]
        _cells[_new] = (_cx, _cy, _colour, _pattern)
    else:
        _cells[_name] = (_cx, _cy, _colour, _pattern)
_cells["blue"] = (*shipkit.CELLS["blue"][:2], (232, 232, 232), "metal")
_cells["paint"] = (*shipkit.CELLS["paint"][:2], (206, 207, 201), "metal")
shipkit.CELLS.clear()
shipkit.CELLS.update(_cells)
shipkit.MATERIAL_OF.pop("sail")
shipkit.MATERIAL_OF.pop("sailred")


class OffsetHull(Hull):
    """A hull standing off the centre line: a pontoon or a ship's boat."""

    def __init__(self, cx, cy, **kw):
        super().__init__(**kw)
        self.offset = V(cx, cy, 0)

    def point(self, z, t, side, out=0.0):
        return super().point(z, t, side, out) + self.offset


def lid(ship, hull, cell, drop=0.0, n=26, z0=None, z1=None, inset=0.0, camber=0.0):
    """A deck across a hull that may stand off the centre line."""
    zs = hull.stations(n, z0, z1)
    plating = ship.plating
    if plating and plating.takes(cell):
        def at(z, x):
            a, b = hull.point(z, 1 - drop, 1), hull.point(z, 1 - drop, -1)
            mid, half = (a + b) / 2, max((a[0] - b[0]) / 2 - inset, 0)
            return mid + V(x * half, camber * (1 - x * x), 0)

        plating.deck(cell, at, zs[0], zs[-1])
        return
    pts, uvs, sh = [], [], []
    for x in np.linspace(1, -1, 5):
        row = []
        for z in zs:
            a, b = hull.point(z, 1 - drop, 1), hull.point(z, 1 - drop, -1)
            mid, half = (a + b) / 2, max((a[0] - b[0]) / 2 - inset, 0)
            row.append(mid + V(x * half, camber * (1 - x * x), 0))
        pts.append(row)
        uvs.append([((x + 1) / 2, (z - hull.stern) / (hull.bow - hull.stern)) for z in zs])
        sh.append([0.86 if abs(x) == 1 else 1.0 for _ in zs])
    ship.grid(cell, pts, uvs, sh, flip=True)


def patch(ship, hull, cell, t0, t1, za, zb, out=0.0025, n=14, steps=3, sides=(1, -1)):
    """A painted area on a hull side whose ends may slant: za, zb are (z at t0, z at t1)."""
    plating = ship.plating
    if plating and plating.takes(cell):
        def at(u, f, side):
            low, high = za[0] + (za[1] - za[0]) * f, zb[0] + (zb[1] - zb[0]) * f
            return hull.point(low + (high - low) * u, t0 + (t1 - t0) * f, side, out)

        length = abs(zb[0] + zb[1] - za[0] - za[1]) / 2
        count = max(round(length / (plating.look.panel * 1.15)), 1)
        for side in sides:
            for i in range(count):
                plating.patch(cell, lambda u, f: at(u, f, side), (i / count, (i + 1) / count), (0, 1), V(side, 0, 0),
                              shade=lambda u, f: 0.68 + 0.32 * min((t0 + (t1 - t0) * f) / 0.55, 1))
        return
    ts = np.linspace(t0, t1, steps + 1)
    for side in sides:
        pts, uvs, sh = [], [], []
        for k, t in enumerate(ts):
            f = k / steps
            zs = np.linspace(za[0] + (za[1] - za[0]) * f, zb[0] + (zb[1] - zb[0]) * f, n)
            pts.append([hull.point(z, t, side, out) for z in zs])
            uvs.append([(i / (n - 1), f) for i in range(n)])
            sh.append([0.68 + 0.32 * min(t / 0.55, 1)] * n)
        ship.grid(cell, pts, uvs, sh, flip=side > 0)


def prism(ship, cell, outline, y0, y1, top=None, inset=0.0, shift=(0, 0), shade=1.0, bottom=False, lid_cell=None,
          look=None):
    """A convex (x, z) outline raised from y0 to y1, its top optionally shrunk. Returns the side quads. With a
    panel_plates.Look, or on a plated ship, its walls and roof are armour panels."""
    pts = [np.array(p, float) for p in outline]
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area > 0:
        pts = pts[::-1]
    mid = sum(pts) / len(pts)
    span = np.abs(np.array(pts) - mid).max(0)
    scale = 1 - inset / np.maximum(span, 1e-6)
    low = [V(p[0], y0, p[1]) for p in pts]
    high = [V(mid[0] + (p[0] - mid[0]) * scale[0] + shift[0], y1, mid[1] + (p[1] - mid[1]) * scale[1] + shift[1])
            for p in pts]
    quads = []
    plating = ship.plating
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        q = [low[i], low[j], high[j], high[i]]
        out = (low[i] + low[j]) / 2 - V(mid[0], y0, mid[1])
        if look:
            look.tiled(ship, cell, q, out, shade)
        elif not (plating and len(pts) <= plating.sides and plating.takes(cell) and plating.quad(cell, q, out, shade)):
            ship.poly(cell, q, shade=[shade * .82, shade * .82, shade, shade])
        quads.append(q)
    roof = lid_cell or top or cell
    if look and roof != "deck":
        look.face(ship, roof, high, V(0, 1, 0), shade)
    elif not (plating and len(pts) <= plating.sides and plating.takes(roof)
              and plating.face(roof, high, V(0, 1, 0), shade)):
        ship.poly(roof, high, shade=shade)
    if bottom:
        ship.poly(cell, low[::-1], shade=shade * .7)
    return quads


def rect(x, z, w, l):
    return [(x - w / 2, z - l / 2), (x - w / 2, z + l / 2), (x + w / 2, z + l / 2), (x + w / 2, z - l / 2)]


def octagon(x, z, w, l, cut=0.3):
    a, b, c, d = w / 2, l / 2, w / 2 * (1 - 2 * cut), l / 2 * (1 - 2 * cut)
    return [(x - a, z - d), (x - a, z + d), (x - c, z + b), (x + c, z + b), (x + a, z + d), (x + a, z - d),
            (x + c, z - b), (x - c, z - b)]


def oval(x, z, rx, rz, n=12):
    return [(x + rx * math.cos(-math.tau * k / n), z + rz * math.sin(-math.tau * k / n)) for k in range(n)]


def panes(ship, quads, cell="glass", v0=0.3, v1=0.75, width=0.022, gap=0.006, frame=None, lift=0.0):
    """Windows along each wall of a prism; lift is how proud the wall's panels stand."""
    if ship.plating:
        lift = lift or ship.plating.lift
    for q in quads:
        a, b, c, d = q
        length = np.linalg.norm(b - a)
        count = int((length - gap) // (width + gap))
        if count < 1:
            continue
        normal = unit(np.cross(b - a, d - a))
        start = (length - count * (width + gap) + gap) / 2

        def at(u, v, out):
            low, high = a + (b - a) * u, d + (c - d) * u
            return low + (high - low) * v + normal * out

        for i in range(count):
            u0, u1 = (start + i * (width + gap)) / length, (start + i * (width + gap) + width) / length
            ship.poly(cell, [at(u0, v0, .0018 + lift), at(u1, v0, .0018 + lift), at(u1, v1, .0018 + lift), at(u0, v1, .0018 + lift)])
        if frame:
            u0, u1 = start / length, 1 - start / length
            ship.poly(frame, [at(u0, v1, .0022), at(u1, v1, .0022), at(u1, v1 + .1, .0022), at(u0, v1 + .1, .0022)])


def rail(ship, path, height=0.02, spacing=0.035, cell="steel", r=0.0016, closed=False, mid=True):
    path = [np.asarray(p, float) for p in path]
    if closed:
        path = path + [path[0]]
    for a, b in zip(path[:-1], path[1:]):
        ship.tube(cell, [a + V(0, height, 0), b + V(0, height, 0)], r, 3)
        if mid:
            ship.tube(cell, [a + V(0, height * .5, 0), b + V(0, height * .5, 0)], r * .6, 3)
        count = max(int(round(np.linalg.norm(b - a) / spacing)), 1)
        for i in range(count):
            p = a + (b - a) * (i / count)
            ship.tube(cell, [p, p + V(0, height, 0)], r, 3)


def side_rail(ship, hull, z0, z1, n=12, inset=0.006, **kw):
    for side in (1, -1):
        rail(ship, [hull.point(z, 1.0, side, -inset) for z in np.linspace(z0, z1, n)], **kw)


def rod(ship, cell, a, b, r, sides=6, caps=(False, True)):
    ship.tube(cell, [np.asarray(a, float), np.asarray(b, float)], r, sides, caps)


def disc(ship, cell, x, y, z, r, h=0.006, n=12):
    prism(ship, cell, oval(x, z, r, r, n), y, y + h)


def ring(ship, cell, x, y, z, r, width=0.005, n=20, a0=0.0, a1=math.tau):
    """A flat painted ring (or arc) facing up."""
    for k in range(n):
        s, e = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n

        def p(t, rr):
            return V(x + rr * math.cos(t), y, z - rr * math.sin(t))

        ship.poly(cell, [p(s, r - width), p(s, r), p(e, r), p(e, r - width)])


def stripe(ship, cell, a, b, width=0.005):
    """A flat painted line on a level surface."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    w = V(d[2], 0, -d[0]) * width / 2
    q = [a - w, b - w, b + w, a + w]
    if np.cross(q[1] - q[0], q[3] - q[0])[1] < 0:
        q = q[::-1]
    ship.poly(cell, q)


def dome(ship, cell, centre, r, rows=8, cols=14, lat0=-1.2):
    centre = np.asarray(centre, float)
    pts, uvs = [], []
    for i, lat in enumerate(np.linspace(lat0, math.pi / 2, rows)):
        pts.append([centre + V(math.cos(lat) * math.cos(t), math.sin(lat), math.cos(lat) * math.sin(t)) * r
                    for t in np.linspace(0, math.tau, cols + 1)])
        uvs.append([(k / cols, i / (rows - 1)) for k in range(cols + 1)])
    ship.grid(cell, pts, uvs, flip=True)


def turreted(ship):
    """A context for a gun turret's pieces: on a plated ship only its top panel takes rivets."""
    return ship.plating.turret() if ship.plating else contextlib.nullcontext()


def turret(ship, name, at, facing, s=1.0, barrels=2, ring_cell="yellow", cell="paint", length=0.11, roof_mark=True,
           elevate=0.08, look=None):
    """A gun house on a ring, pivoting on its axis. facing +1 points to the bow, -1 aft."""
    x, y, z = at
    ship.part("hull")
    disc(ship, "steel", x, y, z, .050 * s, .012 * s, 14)
    ship.part(name, pivot=(x, y + .012 * s, z))
    disc(ship, ring_cell, x, y + .012 * s, z, .047 * s, .006 * s, 14)

    def o(pts):
        return [(x + px * s, z + pz * s * facing) for px, pz in pts]

    body = [(-.034, -.042), (-.044, -.012), (-.036, .022), (-.022, .038), (.022, .038), (.036, .022), (.044, -.012),
            (.034, -.042)]
    with turreted(ship):
        prism(ship, cell, o(body), y + .018 * s, y + .034 * s, look=look)
        prism(ship, cell, o(body), y + .034 * s, y + .054 * s, inset=.012 * s, shift=(0, -.004 * s * facing), look=look)
    top = y + .054 * s
    if roof_mark:
        disc(ship, "steel", x, top, z - .012 * s * facing, .011 * s, .006 * s, 8)
    prism(ship, "steel", rect(x + .016 * s, z + .008 * s * facing, .012 * s, .014 * s), top, top + .006 * s)
    for side in (1, -1):
        prism(ship, "glass", rect(x + side * .040 * s, z - .006 * s * facing, .006 * s, .018 * s),
              y + .030 * s, y + .040 * s)
    offsets = [0.0] if barrels == 1 else ([-.016, .016] if barrels == 2 else [-.020, 0.0, .020])
    with ship.elevating((x, y + .034 * s, z + .030 * s * facing)):
        for i, off in enumerate(offsets):
            root = V(x + off * s, y + .034 * s, z + .030 * s * facing)
            d = unit(V(0, elevate, facing))
            ship.tube("white", [root, root + d * .026 * s], [.010 * s, .008 * s], 7, (False, True))
            tip = root + d * length * s
            ship.tube("iron", [root + d * .02 * s, tip], [.0065 * s, .005 * s], 6)
            ship.tube("iron", [tip - d * .012 * s, tip], .0068 * s, 6, (True, True))
            ship.marker(f"muzzle_{i + 1}", tip)
    ship.part("hull")


def funnel(ship, x, z, y0, y1, rx, rz, rake=0.0, band="yellow", body="paint", lip="dark"):
    """rake is how far aft the top stands."""
    h = y1 - y0

    def seg(cell, f0, f1, grow=1.0):
        outline = oval(x, z - rake * f0, rx * grow, rz * grow, 14)
        prism(ship, cell, outline, y0 + h * f0, y0 + h * f1, shift=(0, -rake * (f1 - f0)))

    seg(body, 0, .68)
    seg("steel", .0, .08, 1.14)
    seg(band, .68, .83, 1.04)
    seg(lip, .83, 1.0, 1.06)
    prism(ship, "iron", oval(x, z - rake, rx * .75, rz * .75, 14), y1 - .001, y1 + .001)
    for dx in (-.35, .35):
        disc(ship, "dark", x + dx * rx, y1 + .001, z - rake, rx * .28, .004, 8)
    ship.funnel_mouth((x, y1, z - rake))


def radar(ship, name, at, width=0.07, height=0.016):
    x, y, z = at
    ship.part("hull")
    rod(ship, "steel", (x, y - .02, z), (x, y, z), .006)
    ship.part(name, pivot=(x, y, z))
    rod(ship, "steel", (x, y, z), (x, y + .012, z), .004)
    for dy in (0, height):
        ship.box("paint", (x, y + .012 + dy, z), (width, .004, .006))
    for u in np.linspace(-width / 2, width / 2, 7):
        ship.box("steel", (x + u, y + .012 + height / 2, z), (.004, height, .004))
    ship.part("hull")


def propeller(ship, name, at, r=0.024):
    at = np.asarray(at, float)
    ship.part("hull")
    rod(ship, "iron", at + V(0, 0, .012), at + V(0, .006, .075), .0045)
    rod(ship, "iron", at + V(0, .004, .03), at + V(0, r + .012, .034), .004)
    ship.part(name, pivot=at)
    rod(ship, "yellow", at + V(0, 0, -.012), at + V(0, 0, .012), .007, 7, (True, True))
    for k in range(3):
        a = math.tau * k / 3 + .5
        d, w = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        pitched = unit(w + V(0, 0, .5))
        ship.box("iron", at + d * r * .55, (r * .9, r * .5, .003), axes=[d, pitched, unit(np.cross(d, pitched))])
    ship.part("hull")


def raft(ship, at, length=0.034, r=0.011, cell="orange", axis=(0, 0, 1)):
    at, d = np.asarray(at, float), unit(np.asarray(axis, float))
    a, b = at - d * length / 2, at + d * length / 2
    ship.tube(cell, [a, a + d * .004, b - d * .004, b], [r * .7, r, r, r * .7], 8, (True, True))
    ship.tube("dark", [at - d * .002, at + d * .002], r * 1.06, 8)


def boat(ship, x, y, z, length, width, cell="orange", inner="wood"):
    h = length / 2
    b = OffsetHull(x, y, stern=z - h, bow=z + h,
                   half=[(z - h, width * .30), (z - h * .3, width * .5), (z + h * .4, width * .45), (z + h, .002)],
                   keel=[(z - h, .006), (z, 0.0), (z + h, .010)],
                   sheer=[(z - h, width * .55), (z, width * .48), (z + h, width * .6)],
                   section=[(0, .1), (.35, .72), (1.0, 1.0)])
    b.band(ship, cell, 0, 1, n=9)
    b.close_end(ship, cell, z - h, [0, .35, 1.0], -1)
    lid(ship, b, inner, drop=.12, n=9)
    b.strip(ship, "white", 1.0, .0028, n=9, sides=3)
    for dz in (-.25, .1):
        ship.box("wood", (x, y + width * .46, z + dz * length), (width * .8, .004, .008))


def flag(ship, at, length=0.05, height=0.026, cell="bluecloth"):
    """A flag streaming aft from a staff point at its hoist's top."""
    x, y, z = at
    ship.part("flag", pivot=(x, y - height / 2, z))
    pts, uvs = [], []
    for v in (0, .5, 1):
        pts.append([V(x + .008 * math.sin(u * 6), y - height + height * v + .004 * math.sin(u * 4), z - u * length)
                    for u in np.linspace(0, 1, 6)])
        uvs.append([(u, v) for u in np.linspace(0, 1, 6)])
    ship.grid(cell, pts, uvs)
    if cell != "bluecloth":
        ship.grid(cell, pts, uvs, flip=True)
    ship.part("hull")


def pole_mast(ship, x, z, y0, y1, r=0.006, yard=0.06, cell="steel", stays=()):
    rod(ship, cell, (x, y0, z), (x, y1, z), r, 7)
    for f, w in ((.72, yard), (.88, yard * .55)):
        y = y0 + (y1 - y0) * f
        rod(ship, cell, (x - w, y, z), (x + w, y, z), r * .45, 5, (True, True))
        for s in (1, -1):
            ship.rope(V(x + s * w, y, z), V(x, y1, z), .0012)
    for p in stays:
        ship.rope(V(x, y1, z), np.asarray(p, float), .0012)


def porthole(ship, hull, z, t, size=0.009, lift=0.0):
    for side in (1, -1):
        p = hull.point(z, t, side, .0015 + lift)
        u = unit(hull.point(z + .01, t, side) - hull.point(z - .01, t, side))
        v = unit(hull.point(z, t + .08, side) - hull.point(z, t - .08, side))
        q = [p + (u * math.cos(a) + v * math.sin(a)) * size / 2 for a in (math.tau * k / 6 for k in range(6))]
        if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), V(side, 0, 0)) < 0:
            q = q[::-1]
        ship.poly("dark", q)


def lattice(ship, x, z, y0, y1, w0, w1, bays=4, r=0.0042, cell="steel"):
    """A four-legged braced tower narrowing from half-width w0 to w1."""
    def corner(k, i):
        f = i / bays
        w = w0 + (w1 - w0) * f
        sx, sz = ((1, 1), (-1, 1), (-1, -1), (1, -1))[k % 4]
        return V(x + sx * w, y0 + (y1 - y0) * f, z + sz * w)

    for k in range(4):
        ship.tube(cell, [corner(k, 0), corner(k, bays)], r, 5)
        for i in range(bays):
            ship.tube(cell, [corner(k, i + 1), corner(k + 1, i + 1)], r * .6, 3)
            ship.tube(cell, [corner(k, i), corner(k + 1, i + 1)], r * .55, 3)
            ship.tube(cell, [corner(k + 1, i), corner(k, i + 1)], r * .55, 3)


def aa_mount(ship, x, y, z, facing, s=1.0):
    """A small fixed twin gun in an open tub."""
    with turreted(ship):
        disc(ship, "steel", x, y, z, .018 * s, .008 * s, 10)
        disc(ship, "paint", x, y + .008 * s, z, .013 * s, .012 * s, 8)
        for dx in (-.005, .005):
            a = V(x + dx * s, y + .017 * s, z + .006 * s * facing)
            rod(ship, "iron", a, a + V(0, .006 * s, .030 * s * facing), .0028 * s, 5)
