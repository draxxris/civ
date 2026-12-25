"""Artillery pieces on top of shipkit: gun colours, a camera fitted to a concept image (so a part can be placed by the
pixel it has there), turned and extruded solids, wheels and track runs.

Importing this replaces shipkit's atlas cells with gun colours (in this process only); "blue" stays the owner cell.

Pixels are those of the concept scaled to 1424 x 800. Space is glTF's: +Y up, +Z the muzzle end.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

import panel_plates
import shipkit
from shipkit import Ship, V, output, unit  # noqa: F401

_COLOURS = [
    ("blue", (232, 232, 232), "metal"), ("cream", (202, 198, 174), "metal"), ("white", (188, 190, 184), "metal"),
    ("grey", (140, 146, 154), "metal"), ("iron", (88, 92, 100), "metal"), ("dark", (38, 36, 38), "metal"),
    ("rubber", (62, 60, 64), "metal"), ("yellow", (236, 176, 34), "metal"), ("orange", (218, 108, 34), "metal"),
    ("red", (188, 42, 34), "metal"), ("wood", (204, 134, 50), "grain"), ("bronze", (152, 98, 66), "metal"),
    ("rope", (190, 150, 92), "grain"), ("glass", (62, 84, 104), "metal"), ("glow", (255, 196, 90), "glow"),
    ("plank", (168, 122, 80), "planks"),
]
shipkit.CELLS.clear()
shipkit.CELLS.update({name: (i % 4, i // 4, colour, pattern) for i, (name, colour, pattern) in enumerate(_COLOURS)})
shipkit.MATERIAL_OF.clear()
shipkit.MATERIAL_OF.update({"blue": "owner", "glow": "lantern"})

_painted_atlas = shipkit.atlas


def _calm_atlas():
    """shipkit's atlas with most of the mottling taken out of the paints: it reads as dirt on a vehicle's broad plates."""
    page = np.asarray(_painted_atlas(), np.float32).copy()
    plated = panel_plates.used
    if plated:  # shared plates take their paint with them: the mech's sheen on every metal
        rng = np.random.default_rng(11)

        def noise(n):
            small = shipkit.Image.fromarray(rng.random((n, n)).astype(np.float32))
            return np.asarray(small.resize((shipkit.CELL, shipkit.CELL), shipkit.Image.BICUBIC)) - 0.5

        y, x = np.mgrid[0:shipkit.CELL, 0:shipkit.CELL].astype(np.float32)
        for name, (cx, cy, colour, pattern) in shipkit.CELLS.items():
            if pattern == "metal" and name != "glass":
                tone = panel_plates.sheen(noise(6), noise(32), x, y)
                page[cy * shipkit.CELL:(cy + 1) * shipkit.CELL, cx * shipkit.CELL:(cx + 1) * shipkit.CELL] = (
                    np.array(colour, np.float32) * tone[..., None])
    for name in () if plated else ("blue", "cream", "white", "grey"):
        cx, cy, colour, _ = shipkit.CELLS[name]
        cell = page[cy * shipkit.CELL:(cy + 1) * shipkit.CELL, cx * shipkit.CELL:(cx + 1) * shipkit.CELL]
        cell[...] = np.array(colour, np.float32) + (cell - np.array(colour, np.float32)) * 0.35
    return shipkit.Image.fromarray(np.clip(page, 0, 255).astype(np.uint8))


shipkit.atlas = _calm_atlas

W, H = 1424, 800
# boxes no thicker than this stay sharp: a builder near its triangle budget may raise it
THIN = 0.026
FOCAL = 50 / 36 * W
DIST = 7.3


class Cam:
    """The concept's camera: `yaw` and `pitch` in degrees (compare.py's sense), looking at (tx, 0, tz)."""

    def __init__(self, yaw, pitch, tx, tz, focal=FOCAL):
        self.yaw, self.pitch, self.tx, self.tz, self.focal = yaw, pitch, tx, tz, focal
        a, p = math.radians(yaw), math.radians(pitch)
        ahead = V(math.cos(a), 0, math.sin(a))
        self.right = V(-math.sin(a), 0, math.cos(a))
        self.forward = ahead * math.cos(p) - V(0, math.sin(p), 0)
        self.up = np.cross(self.right, self.forward)
        self.pos = V(tx, 0, tz) - self.forward * DIST

    def project(self, point):
        d = np.asarray(point, float) - self.pos
        k = self.focal / (d @ self.forward)
        return np.array([W / 2 + (d @ self.right) * k, H / 2 - (d @ self.up) * k])

    def ray(self, u, v):
        return unit(self.forward * self.focal + self.right * (u - W / 2) - self.up * (v - H / 2))

    def _on(self, axis, value, u, v):
        d = self.ray(u, v)
        return self.pos + d * ((value - self.pos[axis]) / d[axis])

    def x(self, u, v, x=0.0):
        return self._on(0, x, u, v)

    def y(self, u, v, y=0.0):
        return self._on(1, y, u, v)

    def z(self, u, v, z=0.0):
        return self._on(2, z, u, v)

    def above(self, u, v, foot):
        """The point on the vertical through `foot` that shows nearest to the pixel."""
        d = self.ray(u, v)
        up = V(0, 1, 0)
        w = np.array([foot[0], 0, foot[2]], float) - self.pos
        b = d @ up
        t = (w @ d - (w @ up) * b) / (1 - b * b)
        return V(foot[0], (self.pos + d * t)[1], foot[2])

    def px(self, point, pixels):
        """The length at `point` that spans `pixels` on screen."""
        return pixels * ((np.asarray(point, float) - self.pos) @ self.forward) / self.focal


def fit(points, guess, yaw, pitch=42.0, focal=FOCAL):
    """Least squares camera from named pixels. `points(q, cam)` gives [(3D point, (u, v))] for the unknowns q (a dict that
    starts as `guess`). Returns (Cam, q)."""
    names = list(guess)
    x = np.array([yaw, pitch, 0.0, 0.0] + [guess[n] for n in names], float)
    prior = x.copy()
    weight = np.array([0.05, 2.0, 0.01, 0.01] + [0.01] * len(names))

    def residual(x):
        cam = Cam(*x[:4], focal=focal)
        r = [cam.project(p) - np.asarray(uv, float) for p, uv in points(dict(zip(names, x[4:])), cam)]
        return np.concatenate(r + [(x - prior) * weight])

    lam = 1e-2
    r = residual(x)
    for _ in range(150):
        jac = np.stack([(residual(x + e) - r) / 1e-5 for e in np.eye(len(x)) * 1e-5], 1)
        a = jac.T @ jac
        step = np.linalg.solve(a + lam * np.diag(np.diag(a) + 1e-9), -jac.T @ r)
        r2 = residual(x + step)
        if r2 @ r2 < r @ r:
            x, r, lam = x + step, r2, lam * 0.4
        else:
            lam *= 4
    n = len(r) - len(x)
    print(f"camera fit: yaw {x[0]:.1f} pitch {x[1]:.1f} rms {math.sqrt(float(r[:n] @ r[:n]) / max(n // 2, 1)):.1f}px "
          + " ".join(f"{k}={v:.3f}" for k, v in zip(names, x[4:])))
    return Cam(*x[:4], focal=focal), dict(zip(names, x[4:]))


def circle_box(cam, centre, axis, radius, box):
    """Pairs for `fit` that hold a circle's screen bounds to box = (u0, v0, u1, v1); None leaves a bound free."""
    side, top, _ = frame(axis)
    pts = [np.asarray(centre, float) + (side * math.cos(t) + top * math.sin(t)) * radius
           for t in np.linspace(0, math.tau, 90)]
    seen = np.array([cam.project(p) for p in pts])
    out = []
    for value, column, pick in ((box[0], 0, np.argmin), (box[1], 1, np.argmin), (box[2], 0, np.argmax),
                                (box[3], 1, np.argmax)):
        if value is None:
            continue
        i = int(pick(seen[:, column]))
        want = seen[i].copy()
        want[column] = value
        out.append((pts[i], want))
    return out


def frame(d, up=(0, 1, 0)):
    """Unit vectors (side, up, along) about direction d."""
    d = unit(np.asarray(d, float))
    up = np.asarray(up, float)
    if abs(up @ d) / np.linalg.norm(up) > 0.97:
        up = V(1, 0, 0)
    side = unit(np.cross(up, d))
    return side, np.cross(d, side), d


def _ears(pts):
    """Triangles of a simple polygon given as 2D points."""
    index = list(range(len(pts)))
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in index)
    if area < 0:
        index.reverse()

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    tris = []
    while len(index) > 3:
        for k in range(len(index)):
            i, j, m = index[k - 1], index[k], index[(k + 1) % len(index)]
            if cross(pts[i], pts[j], pts[m]) <= 1e-12:
                continue
            if any(min(cross(pts[i], pts[j], pts[n]), cross(pts[j], pts[m], pts[n]), cross(pts[m], pts[i], pts[n])) >= 0
                   for n in index if n not in (i, j, m)):
                continue
            tris.append((i, j, m))
            index.pop(k)
            break
        else:
            break
    tris.append(tuple(index[:3]))
    return tris


def _convex(flat, triangles):
    """Triangles of a polygon (2D points `flat`) joined along shared edges for as long as each piece stays convex."""
    def turns(ring):
        return all((flat[b][0] - flat[a][0]) * (flat[c][1] - flat[a][1])
                   - (flat[b][1] - flat[a][1]) * (flat[c][0] - flat[a][0]) > -1e-9
                   for a, b, c in zip(ring[-2:] + ring[:-2], ring[-1:] + ring[:-1], ring))

    def joined(p, q):
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            for j in range(len(q)):
                if q[j] == b and q[(j + 1) % len(q)] == a:
                    return p[i + 1:] + p[:i + 1] + [q[(j + 2 + k) % len(q)] for k in range(len(q) - 2)]

    pieces = [list(t) for t in triangles]
    merged = True
    while merged:
        merged = False
        for i in range(len(pieces)):
            for j in range(i + 1, len(pieces)):
                ring = joined(pieces[i], pieces[j])
                if ring and turns(ring):
                    pieces[i] = ring
                    del pieces[j]
                    merged = True
                    break
            if merged:
                break
    return pieces


class Gun(Ship):
    look: panel_plates.Look | None = None  # set by plated()

    def plated(self, look):
        """From here on every large enough painted face is the units' shared plating (panel_plates) at `look`'s sizes,
        sunk to where the flat face was so that what is laid on it still shows; plate() draws the same panels."""
        self.look = look.abutting()
        return self

    def face(self, cell, pts, out, shade=1.0):
        """A flat convex polygon turned to face `out`."""
        pts = [np.asarray(p, float) for p in pts]
        n = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
        if np.dot(n, out) <= 0:
            pts, n = pts[::-1], -n
        if self.look and cell in panel_plates.PAINTS and panel_plates.cover(self, cell, pts, unit(n), shade, self.look,
                                                                            self.look.lift):
            return
        self.poly(cell, pts, shade=shade)

    def extrude(self, cell, outline, vector, cap=None, side=None, one=False):
        """A flat outline (may be concave) swept by `vector` into a closed solid. one: when plated, each cap is a single
        panel over the whole outline, however it is shaped."""
        a = np.asarray(outline, float)
        vector = np.asarray(vector, float)
        normal = unit(sum((np.cross(a[i], a[(i + 1) % len(a)]) for i in range(len(a))), np.zeros(3)))
        if normal @ vector < 0:
            a = a[::-1]
            normal = -normal
        b = a + vector
        e1 = unit(a[1] - a[0])
        e2 = np.cross(normal, e1)
        flat = [(p @ e1, p @ e2) for p in a]
        triangles = _ears(flat)
        if one and self.look:
            ccw = [t if (flat[t[1]][0] - flat[t[0]][0]) * (flat[t[2]][1] - flat[t[0]][1])
                   > (flat[t[1]][1] - flat[t[0]][1]) * (flat[t[2]][0] - flat[t[0]][0]) else t[::-1] for t in triangles]
            for ring, out in ((b, normal), (a, -normal)):
                sunk = [p - out * self.look.lift for p in ring]
                # plate() reverses a cap seen from behind, and its triangles with it
                order = ccw if out @ normal > 0 else [tuple(len(a) - 1 - i for i in t[::-1]) for t in ccw]
                panel_plates.plate(self, cap or cell, sunk, out, tris=order, grain=self.look.grain, **self.look.skin)
        else:
            for t in _convex(flat, triangles) if self.look else triangles:
                self.face(cap or cell, [b[i] for i in t], normal)
                self.face(cap or cell, [a[i] for i in t], -normal)
        for i in range(len(a)):
            j = (i + 1) % len(a)
            out = np.cross(a[j] - a[i], normal)
            self.face(side or cell, [a[i], a[j], b[j], b[i]], out, shade=0.92)

    def side_plate(self, cell, zy, x0, x1, cap=None):
        """An outline of (z, y) points made into a plate between x0 and x1."""
        self.extrude(cell, [V(x0, y, z) for z, y in zy], V(x1 - x0, 0, 0), cap=cap)

    def hexa(self, cell, bottom, top, cells=None):
        """A solid between two quads of matching corners; cells may recolour faces 'top', 'bottom' or 0..3."""
        cells = cells or {}
        b = [np.asarray(p, float) for p in bottom]
        t = [np.asarray(p, float) for p in top]
        mid = (sum(b) + sum(t)) / 8
        faces = [("bottom", b), ("top", t)] + [(i, [b[i], b[(i + 1) % 4], t[(i + 1) % 4], t[i]]) for i in range(4)]
        for key, q in faces:
            self.face(cells.get(key, cell), q, sum(q) / 4 - mid, shade=0.8 if key == "bottom" else 1.0)

    def slab(self, cell, centre, size, axes=None, bevel=0.006, shade=1.0):
        """A box with chamfered edges."""
        centre = np.asarray(centre, float)
        axes = np.eye(3) if axes is None else np.asarray(axes, float)
        if min(size) <= THIN:  # too thin for a chamfer to show
            self.box(cell, centre, size, axes, shade=shade)
            return
        h = np.asarray(size, float) / 2
        b = min(bevel, float(h.min()) * 0.9)

        def at(s, full):
            return centre + sum(axes[i] * s[i] * (h[i] if i == full else h[i] - b) for i in range(3))

        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            for s in (-1, 1):
                q = []
                for sj, sk in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    sign = [0, 0, 0]
                    sign[i], sign[j], sign[k] = s, sj, sk
                    q.append(at(sign, i))
                self.face(cell, q, axes[i] * s, shade)
            for sj in (-1, 1):
                for sk in (-1, 1):
                    lo, hi = [0, 0, 0], [0, 0, 0]
                    lo[i], hi[i] = -1, 1
                    lo[j] = hi[j] = sj
                    lo[k] = hi[k] = sk
                    q = [at(lo, j), at(hi, j), at(hi, k), at(lo, k)]
                    self.face(cell, q, axes[j] * sj + axes[k] * sk, shade)
        for si in (-1, 1):
            for sj in (-1, 1):
                for sk in (-1, 1):
                    sign = [si, sj, sk]
                    self.face(cell, [at(sign, 0), at(sign, 1), at(sign, 2)], sum(axes[i] * sign[i] for i in range(3)),
                              shade)

    def beam(self, cell, a, b, width, height, up=(0, 1, 0), bevel=0.006):
        """A square timber or girder from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        side, top, along = frame(b - a, up)
        self.slab(cell, (a + b) / 2, (width, height, np.linalg.norm(b - a)), (side, top, along), bevel)

    def turned(self, cell, origin, direction, profile, sides=16, up=(0, 1, 0), turn=0.0):
        """A lathed solid: profile is (distance along, radius[, cell]) points, the cell colouring the band that starts
        there. Smooth round the axis, sharp along it. Walk the profile with rising distance for an outer surface."""
        origin = np.asarray(origin, float)
        side, top, d = frame(direction, up)
        angles = [turn + math.tau * k / sides for k in range(sides + 1)]
        rim = [side * math.cos(t) + top * math.sin(t) for t in angles]
        for p, q in zip(profile[:-1], profile[1:]):
            s0, r0, s1, r1 = p[0], p[1], q[0], q[1]
            name = p[2] if len(p) > 2 else cell
            slope = unit(V(r0 - r1, s1 - s0, 0))  # (axial, radial) of the outward normal
            if abs(s1 - s0) + abs(r1 - r0) < 1e-9:
                continue
            pts, normals, uvs, tris = [], [], [], []
            for k, out in enumerate(rim):
                pts += [origin + d * s0 + out * r0, origin + d * s1 + out * r1]
                n = d * slope[0] + out * slope[1]
                normals += [n, n]
                uvs += [(0.15 + 0.7 * k / sides, 0.2), (0.15 + 0.7 * k / sides, 0.6)]
            for k in range(sides):
                a, b, c, e = 2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1
                if r0 > 1e-6:
                    tris.append((a, b, c))
                if r1 > 1e-6:
                    tris.append((a, c, e))
            uvs = np.asarray(uvs)
            self._emit(name, np.array(pts), np.array(normals), shipkit.uv_of(name, uvs[:, 0], uvs[:, 1]),
                       np.ones(len(pts)), tris)

    def cyl(self, cell, a, b, radius, sides=12, chamfer=0.0, end=None, turn=0.0):
        """A closed cylinder from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        length = np.linalg.norm(b - a)
        c = min(chamfer, radius * 0.5, length * 0.4)
        end = end or cell
        profile = [(0, 0.0, end), (0, radius - c, cell), (c, radius, cell), (length - c, radius, cell),
                   (length, radius - c, end), (length, 0.0)]
        if not c:
            profile = [(0, 0.0, end), (0, radius, cell), (length, radius, end), (length, 0.0)]
        self.turned(cell, a, b - a, profile, sides, turn=turn)

    def ring(self, cell, centre, axis, radius, thick, width, sides=20, chamfer=0.003):
        """A flat band: outer radius `radius`, radial `thick`, axial `width`, centred on `centre`."""
        axis = unit(np.asarray(axis, float))
        a = np.asarray(centre, float) - axis * width / 2
        inner, c = radius - thick, min(chamfer, width / 3, thick / 3)
        self.turned(cell, a, axis, [(0, inner), (width, inner)][::-1] + [
            (0, inner), (0, radius - c), (c, radius), (width - c, radius), (width, radius - c), (width, inner)], sides)

    def loop(self, cell, centre, axis, radius, tube, sides=12, around=4):
        side, top, d = frame(axis)
        centre = np.asarray(centre, float)
        path = [centre + (side * math.cos(t) + top * math.sin(t)) * radius
                for t in (math.tau * k / sides for k in range(sides))]
        for i in range(sides):
            self.tube(cell, [path[i], path[(i + 1) % sides]], tube, around)

    def valve(self, at, axis, radius):
        """A small red hand wheel."""
        side, top, d = frame(axis)
        at = np.asarray(at, float)
        self.loop("red", at, d, radius, radius * .17, 10)
        for t in (0, math.pi / 3, 2 * math.pi / 3):
            r = (side * math.cos(t) + top * math.sin(t)) * radius
            self.tube("red", [at - r, at + r], radius * .11, 3)
        self.cyl("iron", at - d * radius * .7, at + d * radius * .2, radius * .22, 6)

    def rivets(self, cell, points, normal, radius=0.006):
        side, top, n = frame(normal)
        for p in points:
            p = np.asarray(p, float)
            if self.look:  # the units' one rivet head
                panel_plates.stud(self, p, n, radius, cell)
                continue
            base = [p + (side * a + top * b) * radius for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))]
            tip = p + n * radius * .8
            for i in range(4):
                self.face(cell, [base[i], base[(i + 1) % 4], tip], (base[i] + base[(i + 1) % 4]) / 2 - p + n * radius)

    def spoked_wheel(self, centre, out, radius, width, spokes, tyre="rubber", rim="cream", spoke="cream",
                     hub="yellow", tyre_depth=0.14, rim_depth=0.11, treads=0, hub_radius=0.2, spoke_width=0.075,
                     studs=0, sides=24, turn=0.0):
        """A wheel on the axis `out` (towards its outer face). Depths and sizes are fractions of the radius."""
        side, top, d = frame(out)
        c = np.asarray(centre, float)
        r1 = radius * (1 - tyre_depth)
        r2 = r1 - radius * rim_depth
        half = width / 2
        ch = min(width * .18, radius * .03)
        # tyre
        self.turned(tyre, c - d * half, d, [(0, r1), (0, radius - ch), (ch, radius), (width - ch, radius),
                                            (width, radius - ch), (width, r1), (width * .9, r1 - .001)], sides)
        for k in range(treads):
            t = turn + math.tau * (k + .5) / treads
            out_ = side * math.cos(t) + top * math.sin(t)
            tang = np.cross(d, out_)
            self.box(tyre, c + out_ * radius, (math.tau * radius / treads * .8, radius * .06, width * .92),
                     (tang, out_, d))
        # rim
        rw = width * .84
        self.turned(rim, c - d * rw / 2, d, [(rw, r2), (0, r2)], sides)
        self.turned(rim, c - d * rw / 2, d, [(0, r2), (0, r1)], sides)
        self.turned(rim, c - d * rw / 2, d, [(rw, r1), (rw, r2)], sides)
        for k in range(studs):
            t = turn + math.tau * k / studs
            at = c + (side * math.cos(t) + top * math.sin(t)) * (r1 + r2) / 2 + d * rw / 2
            self.rivets("grey", [at], d, radius * .033)
        rh = radius * hub_radius
        for k in range(spokes):
            t = turn + math.tau * (k + .25) / spokes
            out_ = side * math.cos(t) + top * math.sin(t)
            tang = np.cross(d, out_)
            self.box(spoke, c + out_ * (rh + r2) / 2, (radius * spoke_width, r2 - rh * .9, width * .42),
                     (tang, out_, d))
        # hub
        self.turned(hub, c - d * half * 1.05, d, [
            (0, 0.0, "iron"), (0, rh * .9, "iron"), (width * 1.05, rh * 1.15, rim), (width * 1.07, rh * .9, hub),
            (width * 1.22, rh * .72, hub), (width * 1.24, rh * .42, "iron"), (width * 1.36, rh * .34, hub),
            (width * 1.48, rh * .2, hub), (width * 1.48, 0.0)], 14)

    def truck_wheel(self, centre, out, radius, width, hub="cream", cap="grey", treads=14, sides=18):
        side, top, d = frame(out)
        c = np.asarray(centre, float)
        half = width / 2
        r1 = radius * .60
        self.turned("rubber", c - d * half, d, [
            (0, 0.0, "dark"), (0, r1), (width * .04, radius * .86), (width * .2, radius * .96), (width * .8, radius * .96),
            (width * .96, radius * .86), (width, r1 * 1.08), (width * .86, r1)], sides)
        for k in range(treads):
            t = math.tau * k / treads
            out_ = side * math.cos(t) + top * math.sin(t)
            tang = np.cross(d, out_)
            self.box("rubber", c + out_ * radius * .955, (radius * .24, radius * .09, width * .72), (tang, out_, d))
        self.turned(hub, c - d * half, d, [(width * .86, r1), (width * .98, r1 * .88), (width * .8, r1 * .66, "iron"),
                                           (width * .84, r1 * .5, cap), (width * 1.02, r1 * .42, cap),
                                           (width * 1.04, r1 * .2, "iron"), (width * 1.16, r1 * .16, "iron"),
                                           (width * 1.16, 0.0)], 14)

    def track(self, x0, x1, wheels, thick, pitch=0.045, cell="rubber"):
        """A track run between x0 and x1 wrapped round `wheels` [(z, y, radius)], given rear to front along the bottom
        then back along the top (anticlockwise seen from -x: z right, y up)."""
        path = []
        n = len(wheels)
        normals = []
        for i in range(n):
            (z0, y0, r0), (z1, y1, r1) = wheels[i], wheels[(i + 1) % n]
            dz, dy = z1 - z0, y1 - y0
            length = math.hypot(dz, dy)
            base = math.atan2(dy, dz)
            off = math.acos(max(-1, min(1, (r0 - r1) / length)))
            normals.append(base - off)
        for i in range(n):
            z, y, r = wheels[i]
            a, b = normals[i - 1], normals[i]
            sweep = (b - a) % math.tau
            if sweep > math.pi * 1.5:
                sweep = 0.0
            steps = max(int(sweep / 0.35), 1)
            for k in range(steps + 1):
                t = a + sweep * k / steps
                path.append(np.array([z + r * math.cos(t), y + r * math.sin(t)]))
        closed = path + [path[0]]
        lengths = [0.0]
        for p, q in zip(closed[:-1], closed[1:]):
            lengths.append(lengths[-1] + float(np.linalg.norm(q - p)))
        total = lengths[-1]
        count = int(total / pitch)

        def at(s):
            s %= total
            i = min(int(np.searchsorted(lengths, s, "right")) - 1, len(closed) - 2)
            span = lengths[i + 1] - lengths[i]
            return closed[i] + (closed[i + 1] - closed[i]) * ((s - lengths[i]) / max(span, 1e-9))

        mid = (x0 + x1) / 2
        for k in range(count):
            p, q = at(total * k / count), at(total * (k + .86) / count)
            a, b = V(mid, p[1], p[0]), V(mid, q[1], q[0])
            along = unit(b - a)
            up = np.cross(V(1, 0, 0), along)
            self.box(cell, (a + b) / 2, (abs(x1 - x0), thick, np.linalg.norm(b - a)), (V(1, 0, 0), up, along))
            if k % 2 == 0:  # the guide horns
                self.box("iron", (a + b) / 2, (abs(x1 - x0) * .3, thick * 1.5, np.linalg.norm(b - a) * .45),
                         (V(1, 0, 0), up, along))

    def finish(self, name, cam=None) -> int:
        """Centre the model on x and z, write it, and leave the camera beside it for an overlay check."""
        points = [p for m in self.parts.values() for s in m.values() for p in np.concatenate(s[0])]
        low, high = np.min(points, 0), np.max(points, 0)
        shift = V((low[0] + high[0]) / 2, 0, (low[2] + high[2]) / 2)
        for materials in self.parts.values():
            for store in materials.values():
                store[0] = [p - shift for p in store[0]]
        for part in self.parts:
            if part in self.pivots:
                self.pivots[part] = self.pivots[part] - shift
            else:
                self.pivots[part] = V(0, low[1], 0)
        self.markers = {part: [(m, at - shift) for m, at in found] for part, found in self.markers.items()}
        count = self.write(output(name))
        for part, found in self.markers.items():
            for marker, at in found:
                print(f"  {marker} ({part}): ({at[0]:.3f}, {at[1] - low[1]:.3f}, {at[2]:.3f})")
        print(f"  size {np.round(high - low, 3)}")
        if cam is not None:
            side = Path("/var/tmp/ariel/units/overlay")
            side.mkdir(parents=True, exist_ok=True)
            (side / f"{name}.json").write_text(json.dumps({
                "yaw": cam.yaw, "pitch": cam.pitch, "focal": cam.focal,
                "pos": list(cam.pos - shift - V(0, low[1], 0))}))
        return count


def truck_cab(gun, half, back, front, bottom, sill, roof, door="white", roof_mid="white", rake=0.07, lamps=4, paint="white", roof_fn=None):
    """A forward-control truck cab between z = back and front: chamfered lower body, raked glazed upper with a blue-edged
    roof, two windscreen panes, side windows, grille, bumper, headlights and mirrors."""
    top_front = front - rake
    c = half * .10

    def slice_(y, w, z0, z1):
        return [V(-w, y, z0), V(w, y, z0), V(w, y, z1), V(-w, y, z1)]

    gun.hexa(paint, slice_(bottom, half, back, front - .02), slice_(bottom + .06, half, back, front))
    gun.hexa(paint, slice_(bottom + .06, half, back, front), slice_(sill, half, back, front))
    gun.hexa(paint, slice_(sill, half, back, front), slice_(roof - .04, half * .96, back, top_front))
    gun.hexa(paint, slice_(roof - .04, half * .96, back, top_front),
             slice_(roof, half * .96 - c * .5, back + .02, top_front - .03))
    if roof_fn is None:
        # the roof: blue outer strips either side of a pale middle, with a hatch
        for s in (-1, 1):
            gun.slab("blue", (s * half * .66, roof + .004, (back + top_front) / 2), (half * .52, .018, top_front - back - .05),
                     bevel=.006)
            for k in (-.14, .14):
                gun.box(roof_mid if roof_mid == "cream" else "blue", (s * half * (.66 + k), roof + .016, (back + top_front) / 2),
                        (half * .07, .008, (top_front - back) * .72))
        gun.slab(roof_mid, (0, roof + .004, (back + top_front) / 2), (half * .8, .018, top_front - back - .05), bevel=.006)
        gun.slab(roof_mid, (0, roof + .022, (back + top_front) / 2 - .02), (half * .62, .022, (top_front - back) * .42), bevel=.01)
    else:  # the caller panels its own roof
        roof_fn(back, top_front)
    for k in np.linspace(-.55, .55, lamps):
        gun.cyl("orange", (k * half, roof - .005, top_front - .02), (k * half, roof + .028, top_front - .02), .018, 6, .006)
    # windscreen
    lean = unit(V(0, roof - .04 - sill, -rake))
    normal = unit(np.cross(V(1, 0, 0), lean))
    if normal[2] < 0:
        normal = -normal
    height = math.hypot(roof - .04 - sill, rake)

    def screen(x, t, out):
        return V(x * (1 - .04 * t), sill, front) + lean * height * t + normal * out

    for s in (-1, 1):
        a, b = sorted((s * half * .06, s * half * .88))
        gun.face("iron", [screen(a - .012, .08, .004), screen(b + .012, .08, .004), screen(b + .012, .93, .004),
                          screen(a - .012, .93, .004)], normal)
        gun.face("glass", [screen(a, .12, .008), screen(b, .12, .008), screen(b, .89, .008), screen(a, .89, .008)], normal)
        gun.tube("dark", [screen((a + b) / 2, .14, .014), screen((a + b) / 2 + half * .22, .42, .014)], .006, 3)
    for s in (-1, 1):
        # the side door and window
        z1 = front - rake - .02
        z0 = back + (front - back) * .28
        x = s * (half + .004)
        gun.slab(door, (x, (bottom + sill) / 2 + .02, (z0 + front - .06) / 2), (.012, sill - bottom - .06, front - .06 - z0),
                 bevel=.004)
        if door != "white":  # a painted door reaching up round its window
            gun.face(door, [V(s * (half + .002), sill - .08, z0), V(s * (half + .002), sill - .08, front - .05),
                            V(s * (half + .002), sill, front - .035),
                            V(s * (half * .962 + .005), roof - .055, z1 + .005),
                            V(s * (half * .962 + .005), roof - .055, z0)], (s, 0, 0))
        low = sill + (.025 if door == "white" else .1)  # a painted door shows its paint under a smaller window
        pane = [V(x * .992 + s * .006, low, z0 + .035), V(x * .992 + s * .006, low, z1 + rake * .45),
                V(s * (half * .965 + .012), roof - .085, z1 - .01), V(s * (half * .965 + .012), roof - .085, z0 + .02)]
        frame_ = [sum(pane) / 4 + (p - sum(pane) / 4) * 1.14 - V(s * .003, 0, 0) for p in pane]
        gun.face("iron", frame_, (s, 0, 0))
        gun.face("glass", pane, (s, 0, 0))
        gun.slab("iron", (x + s * .008, sill - .05, z0 + .06), (.012, .018, .06), bevel=.003)
        gun.slab(paint, (s * (half + .006), (sill + roof) / 2 - .05, back + (z0 - back) / 2), (.01, (roof - sill) * .5,
                 (z0 - back) * .6), bevel=.003)
        # mirror on its arm
        m = V(s * (half + .085), sill + (roof - sill) * .38, front - .03)
        gun.tube("iron", [V(s * half * .96, roof - .1, front - rake), m + V(0, .07, 0), m - V(0, .07, 0),
                          V(s * half, sill + .02, front - .02)], .007, 4)
        gun.slab("iron", m, (.035, .14, .05), bevel=.01)
        # headlights
        gun.slab("yellow", (s * half * .78, bottom + .105, front + .004), (half * .3, .08, .022), bevel=.008)
        gun.cyl("glow", (s * half * .78, bottom + .105, front), (s * half * .78, bottom + .105, front + .024), .028, 8, .006)
        gun.slab("orange", (s * half * .86, sill - .045, front + .004), (.045, .025, .012), bevel=.004)
    # grille and bumper
    gun.slab("cream", (0, bottom + .14, front + .002), (half * 1.05, sill - bottom - .16, .018), bevel=.006)
    for k in range(4):
        gun.box("iron", (0, bottom + .09 + k * (sill - bottom - .2) / 3.4, front + .014), (half * .86, .016, .008))
    gun.slab("yellow", (0, bottom + .005, front + .035), (half * 2.12, .10, .09), bevel=.022)
    for s in (-1, 1):
        for k in (.66, .82):
            gun.cyl("glow", (s * half * k, bottom + .005, front + .07), (s * half * k, bottom + .005, front + .088), .022, 8,
                    .004)
        gun.slab("yellow", (s * half * 1.02, bottom + .005, front - .02), (.05, .10, .12), bevel=.016)
    gun.slab("iron", (0, bottom - .015, front + .078), (half * .55, .035, .012), bevel=.003)


# ---------------------------------------------------------------------- panels that read apart at gameplay size
# Vertex shade is linear light, so a seam has to go far down to look dark: these are the tones from the edge inward.
SEAM_TONE, NEAR_TONE = 0.09, 0.45


def _inset(pts, normal, distance):
    """A convex polygon shrunk by `distance` within its own plane."""
    edges = [unit(pts[(i + 1) % len(pts)] - pts[i]) for i in range(len(pts))]
    inward = [unit(np.cross(normal, e)) for e in edges]
    out = []
    for i, p in enumerate(pts):
        a, b = inward[i - 1], inward[i]
        out.append(p + (a + b) / max(1 + float(a @ b), 0.35) * distance)
    return out


def stud(gun, at, normal, radius=0.008, cell="grey"):
    """A round rivet head, its foot darkened so it stands out from the plate."""
    side, top, n = frame(normal)
    at = np.asarray(at, float)
    pts, normals, shade = [at + n * radius * 0.65], [n], [1.0]
    for k in range(6):
        d = side * math.cos(math.tau * k / 6) + top * math.sin(math.tau * k / 6)
        pts.append(at + d * radius)
        normals.append(unit(d + n * 0.55))
        shade.append(0.3)
    uv = np.full(7, 0.5)
    gun._emit(cell, np.array(pts), np.array(normals), shipkit.uv_of(cell, uv, uv), np.array(shade),
              [(0, 1 + k, 1 + (k + 1) % 6) for k in range(6)])


def plate(gun, cell, pts, out, width=0.022, lift=0.006, seam=0.007, studs=True, radius=0.0075, stud_cell=None,
          stud_step=1):
    """One panel over a convex outline: dark at its edge, lightening inward, its face a little proud so the edge catches
    the light, a rivet at each corner. `out` is a rough outward direction."""
    pts = [np.asarray(p, float) for p in pts]
    pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
    if len(pts) < 3:
        return
    normal = unit(sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3)))
    if normal @ np.asarray(out, float) < 0:
        pts, normal = pts[::-1], -normal
    if gun.look:  # already proud of what it lies on, so not sunk; the shared rivets replace these arguments
        if not panel_plates.cover(gun, cell, pts, normal, 1.0, gun.look, whole=True):
            gun.poly(cell, pts)
        return
    mid = sum(pts) / len(pts)
    reach = min(np.linalg.norm(np.cross(pts[(i + 1) % len(pts)] - pts[i], mid - pts[i]))
                / max(np.linalg.norm(pts[(i + 1) % len(pts)] - pts[i]), 1e-9) for i in range(len(pts)))
    k = min(1.0, reach * 0.65 / width)
    rings = [pts, [p + normal * lift * 0.75 for p in _inset(pts, normal, seam * k)],
             [p + normal * lift for p in _inset(pts, normal, width * k)]]
    tones = [SEAM_TONE, NEAR_TONE, 1.0]
    across_u = unit(pts[1] - pts[0])
    across_v = np.cross(normal, across_u)

    def paint(corners, shade):
        uvs = [(0.5 + (p - mid) @ across_u * 0.6, 0.5 + (p - mid) @ across_v * 0.6) for p in corners]
        gun.poly(cell, corners, uvs=uvs, shade=shade)

    for r in range(2):
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            q = [rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]]
            s = [tones[r], tones[r], tones[r + 1], tones[r + 1]]
            for t in ((0, 1, 2), (0, 2, 3)):
                paint([q[x] for x in t], [s[x] for x in t])
    for i in range(1, len(pts) - 1):
        paint([rings[2][0], rings[2][i], rings[2][i + 1]], [1.0] * 3)
    if studs:
        for p in _inset(pts, normal, (width + radius * 0.9) * k)[::stud_step]:
            stud(gun, p + normal * lift, normal, radius, stud_cell or ("cream" if cell == "blue" else "grey"))


def split(quad, u0, u1, v0, v1):
    """The part of a quad [low a, low b, high b, high a] between u0..u1 and v0..v1."""
    a, b, c, d = (np.asarray(p, float) for p in quad)

    def at(u, v):
        low, high = a + (b - a) * u, d + (c - d) * u
        return low + (high - low) * v

    return [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]


def panels(gun, cell, quad, out, nu=1, nv=1, **kw):
    """A quad divided into nu by nv panels."""
    for i in range(nu):
        for j in range(nv):
            plate(gun, cell, split(quad, i / nu, (i + 1) / nu, j / nv, (j + 1) / nv), out, **kw)


def panel_box(gun, cell, centre, size, axes=None, faces=("x", "-x", "y", "z", "-z"), **kw):
    """A box whose listed faces are each a panel."""
    centre = np.asarray(centre, float)
    axes = np.eye(3) if axes is None else np.asarray(axes, float)
    h = [axes[i] * size[i] / 2 for i in range(3)]
    for name in faces:
        i, s = "xyz".index(name[-1]), -1 if name[0] == "-" else 1
        j, k = (i + 1) % 3, (i + 2) % 3
        m = centre + h[i] * s
        plate(gun, cell, [m - h[j] - h[k], m + h[j] - h[k], m + h[j] + h[k], m - h[j] + h[k]], h[i] * s, **kw)
