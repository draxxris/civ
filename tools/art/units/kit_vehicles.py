"""Land-vehicle pieces on top of shipkit: a vehicle palette, wheels, tracks, lofted bodies, painted panels and the writer.

Importing this swaps shipkit's atlas and cells for flat vehicle paints (in this process only); "blue" stays the owner cell.
Space is shipkit's: +Y up, +Z front, +X the vehicle's left.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

import panel_plates
import shipkit
from shipkit import Ship, V, output, unit  # noqa: F401

# name: (base colour, pattern)
_PALETTE = [
    ("blue", (232, 232, 232), "metal"), ("white", (222, 221, 214), "metal"), ("cream", (196, 190, 168), "metal"),
    ("grey", (150, 152, 150), "metal"), ("steel", (108, 112, 116), "metal"), ("iron", (68, 70, 76), "metal"),
    ("rubber", (42, 42, 45), "metal"), ("yellow", (238, 180, 36), "metal"), ("orange", (222, 104, 34), "metal"),
    ("red", (196, 42, 36), "metal"), ("glass", (52, 70, 80), "glass"), ("sky", (146, 180, 196), "glass"),
    ("wood", (172, 90, 38), "grain"), ("olive", (122, 108, 66), "grain"), ("lens", (236, 232, 208), "glass"),
    ("dark", (26, 24, 24), "metal"),
]
CELL = shipkit.CELL
shipkit.CELLS.clear()
shipkit.CELLS.update({name: (i % 4, i // 4, colour, pattern) for i, (name, colour, pattern) in enumerate(_PALETTE)})
shipkit.MATERIAL_OF.clear()
shipkit.MATERIAL_OF["blue"] = "owner"


def _atlas() -> Image.Image:
    rng = np.random.default_rng(11)

    def noise(n):
        small = rng.random((n, n)).astype(np.float32)
        return np.asarray(Image.fromarray(small).resize((CELL, CELL), Image.BICUBIC)) - 0.5

    page = np.zeros((CELL * 4, CELL * 4, 3), np.float32)
    y, x = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
    for name, (cx, cy, colour, pattern) in shipkit.CELLS.items():
        coarse, fine = noise(6), noise(32)
        tone = 1 + coarse * 0.035 + fine * 0.025
        if panel_plates.used and pattern == "metal":
            tone = panel_plates.sheen(coarse, fine, x, y)
        if pattern == "grain":
            streak = Image.fromarray(rng.random((48, 6)).astype(np.float32)).resize((CELL, CELL), Image.BILINEAR)
            tone *= 1 + (np.asarray(streak) - 0.5) * 0.22
        elif pattern == "glass":
            tone *= 1 + 0.16 * np.clip(np.sin((x + y) / 34), 0, 1)
        page[cy * CELL:(cy + 1) * CELL, cx * CELL:(cx + 1) * CELL] = np.array(colour, np.float32) * tone[..., None]
    return Image.fromarray(np.clip(page, 0, 255).astype(np.uint8))


shipkit.atlas = _atlas

X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)


def clip(poly, axis, lo, hi):
    """Sutherland-Hodgman: the part of a 2D polygon whose coordinate `axis` lies within lo..hi."""
    for bound, sign in ((lo, 1), (hi, -1)):
        out = []
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            da, db = (a[axis] - bound) * sign, (b[axis] - bound) * sign
            if da >= 0:
                out.append(a)
            if da * db < 0:
                t = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        poly = out
        if not poly:
            break
    return poly


class Vehicle(Ship):
    def __init__(self):
        super().__init__()
        self.parents: dict[str, str] = {}
        self.panels: dict | None = None  # set by panelled(); builders that never call it are unaffected
        self.look: panel_plates.Look | None = None  # set by plated()
        self.lift = 0.0  # how far a panel's face stands proud: what is laid on a plated face goes this much further out
        self.sink = 0.0  # how far plated(flush=True) sets each plate in
        self._whole = False  # painted areas are cut straight across, not along their slanting edges

    # ------------------------------------------------------------------ panels that read apart
    def panelled(self, cells=("white", "cream", "grey", "blue", "yellow"), size=.42, seam=.007, width=.024,
                 rivet=.011, spacing=.24, least=.035, lean=False):
        """From here on (cells=() stops it): every large enough face of these colours is cut into panels no longer than
        `size`, each dark at its seam and lightening inward, with rivets along its border; round parts shade smooth."""
        self.panels = dict(cells=set(cells), size=size, seam=seam, width=width, rivet=rivet, spacing=spacing,
                           least=least, lean=lean)
        return self

    def plated(self, look, cells=("white", "cream", "grey", "blue", "yellow"), flush=False):
        """panelled() with the units' shared panels (panel_plates) at `look`'s sizes. flush sinks each plate so that its
        face is where the flat face was: what a builder lays just off a face (windows, stripes, trim) still shows. Without
        it the plate stands proud, and the builder adds `lift` to what it lays on one."""
        self.panelled(cells, size=look.panel, least=.013 * look.k, rivet=0)
        self.look, self.lift = look.abutting(), look.lift
        self.sink = look.lift if flush else 0.0
        return self

    def _panelise(self, cell, pts, normal, shade, whole=False):
        """Cut a face into plates; False if it is too small to take a seam."""
        style = self.panels
        count = len(pts)
        mid = sum(pts) / count
        lengths = [np.linalg.norm(pts[(i + 1) % count] - pts[i]) for i in range(count)]
        reach = min(np.linalg.norm(np.cross(pts[(i + 1) % count] - pts[i], mid - pts[i])) / max(lengths[i], 1e-9)
                    for i in range(count) if lengths[i] > 1e-5)
        if reach < style["least"] or cell not in style["cells"] or normal[1] < -.5:
            return False
        shade = float(np.mean(shade))
        if count != 4 or whole or self._whole:
            self.plate(cell, pts, shade)
            return True
        a, b, c, d = pts

        def at(u, w):
            low, high = a + (b - a) * u, d + (c - d) * u
            return low + (high - low) * w

        nu = max(int(math.ceil(max(lengths[0], lengths[2]) / style["size"] - .25)), 1)
        nv = max(int(math.ceil(max(lengths[1], lengths[3]) / style["size"] - .25)), 1)
        for i in range(nu):
            for j in range(nv):
                self.plate(cell, [at(i / nu, j / nv), at((i + 1) / nu, j / nv), at((i + 1) / nu, (j + 1) / nv),
                                  at(i / nu, (j + 1) / nv)], shade)
        return True

    def plate(self, cell, pts, shade=1.0):
        """One flat panel (corners counter-clockwise from the front): seam, gradient, face and rivets."""
        if self.look:
            normal = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
            if self.sink:
                pts = [p - unit(normal) * self.sink for p in pts]
            self.look.face(self, cell, pts, normal, shade)
            return
        style = self.panels
        pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
        count = len(pts)
        if count < 3:
            return
        normal = unit(sum((np.cross(pts[i], pts[(i + 1) % count]) for i in range(count)), np.zeros(3)))
        mid = sum(pts) / count
        reach = min(np.linalg.norm(np.cross(pts[(i + 1) % count] - pts[i], mid - pts[i]))
                    / max(np.linalg.norm(pts[(i + 1) % count] - pts[i]), 1e-9) for i in range(count))
        k = min(1.0, reach * .7 / style["width"])

        def inset(d):
            out = []
            for i in range(count):
                e0, e1 = unit(pts[i] - pts[i - 1]), unit(pts[(i + 1) % count] - pts[i])
                n0, n1 = unit(np.cross(normal, e0)), unit(np.cross(normal, e1))
                out.append(pts[i] + (n0 + n1) / max(1 + float(np.dot(n0, n1)), .35) * d)
            return out

        rings = [pts, inset(style["seam"] * k), inset(style["width"] * k)]
        tones = [.13 * shade, .55 * shade, shade]
        if style["lean"]:  # one soft band from the seam instead of two, to save triangles on long hulls
            rings, tones = [pts, inset(style["width"] * .7 * k)], [.13 * shade, shade]
        for r in range(len(rings) - 1):
            for i in range(count):
                j = (i + 1) % count
                q = [rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]]
                s = [tones[r], tones[r], tones[r + 1], tones[r + 1]]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    self.poly(cell, [q[t] for t in tri], shade=[s[t] for t in tri])
        self.poly(cell, rings[-1], shade=shade)
        r = style["rivet"]
        if not r or reach < style["least"] * 1.8:
            return
        line = inset(style["width"] * k + r * .7)
        for i in range(count):
            a, b = line[i], line[(i + 1) % count]
            n = max(int(np.linalg.norm(b - a) / style["spacing"] + .4), 1)
            for c in range(n):
                self.stud(cell, a + (b - a) * (c / n), normal, r)

    def stud(self, cell, at, normal, r=.011):
        """A rivet head, its foot darkened so that it stands out from the plate."""
        at, n = np.asarray(at, float), unit(np.asarray(normal, float))
        a = unit(np.cross(n, Z if abs(n[2]) < .9 else X))
        b = np.cross(n, a)
        base = [at + a * r, at + b * r, at - a * r, at - b * r]
        tip = at + n * r * .8
        for i in range(4):
            self.poly(cell, [base[i], base[(i + 1) % 4], tip], shade=[.3, .3, 1.0])

    def studs(self, cell, a, b, count, normal, r=.011):
        a, b = np.asarray(a, float), np.asarray(b, float)
        for i in range(count):
            self.stud(cell, a + (b - a) * ((i + .5) / count), normal, r)

    def _smooth(self, cell, rows, normals, shade=1.0):
        """A closed band between two rings with per-vertex normals."""
        sides = len(rows[0])
        pts = np.array(list(rows[0]) + list(rows[1]))
        ns = np.array(list(normals[0]) + list(normals[1]))
        uvs = np.array([(k / sides * .9, .2 + .6 * j) for j in range(2) for k in range(sides)])
        tris = []
        for k in range(sides):
            m = (k + 1) % sides
            for t in ((k, m, sides + m), (k, sides + m, sides + k)):
                q = pts[list(t)]
                if np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) > 1e-10:
                    tris.append(t)
        if tris:
            self._emit(cell, pts, ns, shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), np.full(len(pts), shade), tris)

    # ------------------------------------------------------------------ solids
    def face(self, cell, pts, out, shade=1.0):
        """A polygon wound so that its front looks along `out`; bent quads become two triangles."""
        pts = [np.asarray(p, float) for p in pts]
        normal = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
        if np.dot(normal, out) < 0:
            pts = pts[::-1]
        if self.panels and self._panelise(cell, pts, unit(np.asarray(normal if np.dot(normal, out) >= 0 else -normal)), shade):
            return
        if len(pts) == 4:
            n = unit(np.cross(pts[1] - pts[0], pts[2] - pts[0]))
            if abs(np.dot(pts[3] - pts[0], n)) > 1e-5:
                self.poly(cell, [pts[0], pts[1], pts[2]], shade=shade)
                self.poly(cell, [pts[0], pts[2], pts[3]], shade=shade)
                return
        self.poly(cell, pts, shade=shade)

    def hexa(self, cell, low, high, shade=1.0, cells=None):
        """A solid between two quads given in the same turning order; cells may repaint 'top', 'bottom' or a side index."""
        low = [np.asarray(p, float) for p in low]
        high = [np.asarray(p, float) for p in high]
        cells = cells or {}
        mid = (sum(low) + sum(high)) / 8
        for key, q in [("bottom", low), ("top", high)] + [
                (i, [low[i], low[(i + 1) % 4], high[(i + 1) % 4], high[i]]) for i in range(4)]:
            self.face(cells.get(key, cell), q, sum(q) / 4 - mid, shade)

    def block(self, cell, x0, x1, y0, y1, z0, z1, shade=1.0, cells=None):
        self.hexa(cell, [V(x0, y0, z0), V(x1, y0, z0), V(x1, y0, z1), V(x0, y0, z1)],
                  [V(x0, y1, z0), V(x1, y1, z0), V(x1, y1, z1), V(x0, y1, z1)], shade, cells)

    def slab(self, cell, pts, thick, shade=1.0):
        """A plate: the quad or polygon pts extruded by the vector `thick`."""
        pts = [np.asarray(p, float) for p in pts]
        thick = np.asarray(thick, float)
        top = [p + thick for p in pts]
        mid = sum(pts) / len(pts) + thick / 2
        for q in [pts, top] + [[pts[i], pts[(i + 1) % len(pts)], top[(i + 1) % len(pts)], top[i]]
                               for i in range(len(pts))]:
            self.face(cell, q, sum(q) / len(q) - mid, shade)

    def beam(self, cell, a, b, w, h, up=(0, 1, 0), shade=1.0):
        """A square bar from a to b, w wide and h high."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = unit(b - a)
        up = np.asarray(up, float)
        if abs(np.dot(d, up)) > 0.97:
            up = Z
        side = unit(np.cross(up, d))
        up = np.cross(d, side)
        ring = [side * w / 2 + up * h / 2, -side * w / 2 + up * h / 2, -side * w / 2 - up * h / 2, side * w / 2 - up * h / 2]
        self.hexa(cell, [a + r for r in ring], [b + r for r in ring], shade)

    def lathe(self, centre, axis, profile, sides=12, turn=0.0, shade=1.0):
        """profile: (offset along axis, radius, cell of the band that ends here); a radius of 0 closes an end."""
        centre = np.asarray(centre, float)
        axis = unit(np.asarray(axis, float))
        a = unit(np.cross(Y if abs(axis[1]) < 0.95 else X, axis))
        b = np.cross(axis, a)
        dirs = [a * math.cos(turn + math.tau * k / sides) + b * math.sin(turn + math.tau * k / sides) for k in range(sides)]
        for (t0, r0, _), (t1, r1, cell) in zip(profile[:-1], profile[1:]):
            if cell is None:
                continue
            if self.panels and (abs(t1 - t0) > 1e-7 or abs(r1 - r0) > 1e-7):
                slope = unit(V(t1 - t0, r0 - r1, 0))
                normals = [unit(d * slope[0] + axis * slope[1]) for d in dirs]
                self._smooth(cell, ([centre + axis * t0 + d * r0 for d in dirs], [centre + axis * t1 + d * r1 for d in dirs]),
                             (normals, normals), shade)
                continue
            for k in range(sides):
                m = (k + 1) % sides
                q = [centre + axis * t0 + dirs[k] * r0, centre + axis * t0 + dirs[m] * r0,
                     centre + axis * t1 + dirs[m] * r1, centre + axis * t1 + dirs[k] * r1]
                if r0 < 1e-6:
                    q = q[1:]
                elif r1 < 1e-6:
                    q = q[:3]
                self.poly(cell, q, shade=shade)

    def rod(self, cell, a, b, r, sides=6):
        if self.panels and r >= .02:
            a, b = np.asarray(a, float), np.asarray(b, float)
            length = np.linalg.norm(b - a)
            c = min(.004, length / 4)
            self.lathe(a, b - a, [(0, 0, None), (0, r - c, cell), (c, r, cell), (length - c, r, cell),
                                  (length, r - c, cell), (length, 0, cell)], max(sides, 16))
            return
        self.tube(cell, [a, b], r, sides, (True, True))

    def path(self, cell, pts, r, sides=5):
        self.tube(cell, pts, r, sides, (True, True))

    def loft(self, sections, cells, caps=("white", "white"), shade=None):
        """A body from (z, half ring) sections, aft to fore; a half ring is (x, y) from the bottom centre over the +X side
        to the top centre. cells[k] paints band k (None leaves it open); a cell may be a function of the segment index."""
        n = len(sections[0][1])
        shade = shade or [1.0] * (n - 1)
        for i, ((z0, r0), (z1, r1)) in enumerate(zip(sections[:-1], sections[1:])):
            for k in range(n - 1):
                cell = cells[k](i) if callable(cells[k]) else cells[k]
                if cell is None:
                    continue
                for s in (1, -1):
                    q = [V(s * r0[k][0], r0[k][1], z0), V(s * r0[k + 1][0], r0[k + 1][1], z0),
                         V(s * r1[k + 1][0], r1[k + 1][1], z1), V(s * r1[k][0], r1[k][1], z1)]
                    ey, ez = r0[k + 1][1] - r0[k][1] + r1[k + 1][1] - r1[k][1], r0[k + 1][0] - r0[k][0] + r1[k + 1][0] - r1[k][0]
                    out = V(s * ey, -ez, 0)
                    # sloping ends: add the lengthwise tilt so the winding test still holds
                    out = out + V(0, (r1[k][1] - r0[k][1]) * -0.01, 0)
                    self.face(cell, q, out, shade[k])
        for (z, ring), cell, facing in ((sections[0], caps[0], -1), (sections[-1], caps[1], 1)):
            if cell is None:
                continue
            for k in range(n - 1):
                q = [V(-ring[k][0], ring[k][1], z), V(ring[k][0], ring[k][1], z),
                     V(ring[k + 1][0], ring[k + 1][1], z), V(-ring[k + 1][0], ring[k + 1][1], z)]
                q = [p for j, p in enumerate(q) if np.linalg.norm(p - q[j - 1]) > 1e-6]
                if len(q) >= 3:
                    self.face(cell, q, V(0, 0, facing))

    # ------------------------------------------------------------------ paint on flat panels
    def paint_side(self, cell, zy, xfun, breaks, off=0.002, sides=(1, -1)):
        """A (z, y) polygon laid on a side whose half width is xfun(y), straight between the `breaks`."""
        off += self.lift
        for lo, hi in zip(breaks[:-1], breaks[1:]):
            for part in self._slices(clip(list(zy), 1, lo, hi), 0):
                for s in sides:
                    self.face(cell, [V(s * (xfun(y) + off), y, z) for z, y in part], V(s, 0, 0))
                self._whole = False

    def paint_top(self, cell, xz, yfun, breaks, off=0.002):
        """An (x, z) polygon laid on a top whose height is yfun(z), straight between the `breaks`."""
        off += self.lift
        for lo, hi in zip(breaks[:-1], breaks[1:]):
            for part in self._slices(clip(list(xz), 1, lo, hi), 1):
                self.face(cell, [V(x, yfun(z) + off, z) for x, z in part], Y)
                self._whole = False

    def _slices(self, poly, axis):
        """A painted polygon, cut into lengths along `axis` when panelled; one piece otherwise."""
        if len(poly) < 3:
            return
        if not self.panels:
            yield poly
            return
        low, high = min(p[axis] for p in poly), max(p[axis] for p in poly)
        count = max(int(math.ceil((high - low) / self.panels["size"] - .25)), 1)
        for i in range(count):
            a = low + (high - low) * i / count
            part = clip(poly, axis, a, a + (high - low) / count)
            if len(part) >= 3:
                self._whole = True
                yield part

    # ------------------------------------------------------------------ running gear
    def wheel(self, name, centre, r, w, hub="grey", rim="grey", treads=14, sides=16, dish=0.55):
        """A lugged tyre on the axle along x, its own node turning about its centre."""
        back = self.current
        self.part(name, pivot=centre)
        h = w / 2
        face = dish * r
        profile = [(-h * .55, 0, None), (-h * .55, face * .42, hub), (-h * .75, face * .5, hub), (-h * .55, face, rim),
                   (-h * .95, face * 1.1, rim), (-h, r * .8, "rubber"), (-h * .7, r * .93, "rubber"),
                   (h * .7, r * .93, "rubber"), (h, r * .8, "rubber"), (h * .95, face * 1.1, "rubber"),
                   (h * .55, face, rim), (h * .75, face * .5, rim), (h * .55, face * .42, hub), (h * .9, face * .3, hub),
                   (h * .9, 0, hub)]
        self.lathe(centre, X, profile, sides)
        c = np.asarray(centre, float)
        for k in range(treads):
            for row, x0, x1 in ((0, -h * .92, -h * .04), (1, h * .04, h * .92)):
                a = math.tau * (k + row * .5) / treads
                half = math.pi / treads * .62
                ring = [V(0, math.cos(a - half), math.sin(a - half)), V(0, math.cos(a + half), math.sin(a + half))]
                low = [c + X * x0 + ring[0] * r * .9, c + X * x1 + ring[0] * r * .9,
                       c + X * x1 + ring[1] * r * .9, c + X * x0 + ring[1] * r * .9]
                high = [c + X * x0 * .94 + ring[0] * r, c + X * x1 * .94 + ring[0] * r,
                        c + X * x1 * .94 + ring[1] * r, c + X * x0 * .94 + ring[1] * r]
                mid = (sum(low) + sum(high)) / 8
                for q in [high] + [[low[i], low[(i + 1) % 4], high[(i + 1) % 4], high[i]] for i in range(4)]:
                    self.face("rubber", q, sum(q) / 4 - mid)
        for k in range(6):
            a = math.tau * k / 6
            for s in (1, -1):
                self.box("steel", c + V(s * h * .7, math.cos(a) * face * .72, math.sin(a) * face * .72),
                         (h * .18, r * .06, r * .06), skip=((0, -s),))
        self.part(back)

    def track(self, name, x, width, wheels, links=0.05, thick=0.022):
        """A belt of links round the circles in `wheels` (z, y, radius), given in order round the loop, turning from the
        top forwards. Its pivot is the middle of the belt."""
        back = self.current
        zs, ys = [w[0] for w in wheels], [w[1] for w in wheels]
        self.part(name, pivot=(x, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2))
        pts = []
        for z, y, r in wheels:
            for k in range(72):
                a = math.tau * k / 72
                pts.append((z + (r + thick / 2) * math.cos(a), y + (r + thick / 2) * math.sin(a)))
        pts = sorted(set(pts))

        def half(seq):
            out = []
            for p in seq:
                while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                        - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                    out.pop()
                out.append(p)
            return out[:-1]

        loop = np.array(half(pts) + half(pts[::-1]))
        steps = np.linalg.norm(np.diff(np.vstack([loop, loop[:1]]), axis=0), axis=1)
        along = np.concatenate([[0], np.cumsum(steps)])
        closed = np.vstack([loop, loop[:1]])
        count = max(int(round(along[-1] / links)), 8)

        def at(s):
            s %= along[-1]
            return V(x, np.interp(s, along, closed[:, 1]), np.interp(s, along, closed[:, 0]))

        pitch = along[-1] / count
        for i in range(count):
            a, b = at(i * pitch), at((i + .5) * pitch)
            c = at((i + 1) * pitch)
            self.beam("rubber", a, a + (b - a) * 1.55, width, thick)
            self.beam("iron", b, c, width * .72, thick * .7)
        self.part(back)

    def disc_wheel(self, centre, r, w, cell="steel", hub="grey", sides=14):
        """A plain road wheel or sprocket, part of the current node."""
        h = w / 2
        self.lathe(centre, X, [(-h, 0, None), (-h, r * .5, hub), (-h * .7, r * .6, cell), (-h, r, cell), (h, r, "rubber"),
                               (h * .7, r * .6, cell), (h, r * .5, cell), (h, r * .2, hub), (h * 1.4, 0, hub)], sides)

    # ------------------------------------------------------------------ writing
    def stretch(self, k: float, wide: float = 1.0):
        """Lengthen along z and widen along x, moving wheel_N nodes without distorting them."""
        scale = np.array((wide, 1.0, k))
        for name, surfaces in self.parts.items():
            for store in surfaces.values():
                if name.startswith("wheel_"):
                    move = self.pivots[name] * (scale - 1)
                    store[0] = [p + move for p in store[0]]
                else:
                    store[0] = [p * scale for p in store[0]]
                    normals = [n / scale for n in store[1]]
                    store[1] = [n / np.linalg.norm(n, axis=1, keepdims=True) for n in normals]
        self.pivots = {n: p * scale for n, p in self.pivots.items()}
        self.markers = {n: [(m, at * scale) for m, at in v] for n, v in self.markers.items()}

    def write(self, path: Path) -> int:
        clouds = [np.concatenate(s[0]) for m in self.parts.values() for s in m.values()]
        every = np.concatenate(clouds)
        shift = (every.max(0) + every.min(0)) / 2
        shift[1] = 0
        for surfaces in self.parts.values():
            for store in surfaces.values():
                store[0] = [p - shift for p in store[0]]
        self.pivots = {k: v - shift for k, v in self.pivots.items()}
        self.markers = {k: [(n, at - shift) for n, at in v] for k, v in self.markers.items()}
        low = every[:, 1].min()
        count = super().write(path)  # which also hangs self.parents' children under them
        hi, lo = every.max(0) - shift, every.min(0) - shift
        print(f"size {np.round(hi - lo, 3)}; markers " + ", ".join(
            f"{n}@{np.round(at - [0, low, 0], 3).tolist()}" for v in self.markers.values() for n, at in v))
        return count


def recolour(name, colour, pattern="metal"):
    """Repaint one of the sixteen cells for this builder only (a colour it needs in place of one it does not use)."""
    cx, cy = shipkit.CELLS[name][:2]
    shipkit.CELLS[name] = (cx, cy, colour, pattern)
