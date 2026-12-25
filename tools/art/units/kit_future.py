"""Extras for the modern and fusion ships: a metal palette with panel seams, faceted lofts, prisms, guns and fittings.

Importing this repaints shipkit's atlas cells for this build only (shipkit itself is untouched). Cell names then mean:
paint light grey, cream beige deck, wood mid grey, deck dark grey, red orange, mast silver, rope seam grey,
blade white, dark near black, sail-cells unused.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

import shipkit
from shipkit import CELL, CELLS, Ship, V, unit

for _name, _colour, _pattern in (
        ("paint", (186, 191, 196), "metal"), ("cream", (224, 205, 162), "metal"), ("wood", (146, 150, 156), "metal"),
        ("deck", (116, 120, 128), "metal"), ("gold", (240, 182, 36), "metal"), ("red", (228, 106, 38), "metal"),
        ("mast", (168, 172, 180), "metal"), ("iron", (82, 87, 98), "metal"), ("rope", (104, 108, 114), "metal"),
        ("blade", (232, 233, 232), "metal"), ("dark", (32, 36, 46), "metal")):
    CELLS[_name] = (*CELLS[_name][:2], _colour, _pattern)

_plain_atlas = shipkit.atlas
# how strongly the atlas's panel seams and their rivets are drawn, 0 to 255
SEAM, SEAM_RIVET = 80, 95
PLATED = False  # set by ship_plates, whose geometry plates replace the painted seams


def soften_seams(seam=28, rivet=40):
    """Faint panel seams, for a build whose pale plating reads as a grid of hard lines. It lasts for the process."""
    global SEAM, SEAM_RIVET
    SEAM, SEAM_RIVET = seam, rivet


def _panelled_atlas() -> Image.Image:
    page = _plain_atlas()
    if PLATED:
        return page
    for name in ("paint", "cream", "wood", "deck", "blue", "blade"):
        cx, cy = CELLS[name][:2]
        box = (cx * CELL, cy * CELL, (cx + 1) * CELL, (cy + 1) * CELL)
        tile = page.crop(box)
        seams = Image.new("L", tile.size, 0)
        draw = ImageDraw.Draw(seams)
        for row in range(4):
            y = row * 64 + 30
            draw.line([(0, y), (CELL, y)], fill=SEAM, width=2)
            for x in range((row * 37) % 90 + 12, CELL, 92):
                draw.line([(x, y), (x, y + 64)], fill=SEAM, width=2)
                for dx, dy in ((6, 7), (6, 56), (-6, 7), (-6, 56)):
                    draw.ellipse([x + dx - 2, y + dy - 2, x + dx + 2, y + dy + 2], fill=SEAM_RIVET)
        tile = Image.composite(Image.new("RGB", tile.size, (40, 44, 52)), tile, seams)
        page.paste(tile, box[:2])
    return page


shipkit.atlas = _panelled_atlas


def cool_drives():
    """Adds the "drive" cell, the blue-white glow of a fusion drive, in place of the unused sail cell (so every other
    cell of the atlas keeps its grain)."""
    cells = [("drive", (*CELLS["sail"][:2], (96, 196, 255), "glow")) if name == "sail" else (name, cell)
             for name, cell in CELLS.items()]
    CELLS.clear()
    CELLS.update(cells)
    shipkit.MATERIAL_OF["drive"] = "drive"


def face(ship: Ship, cell, pts, inside, shade=1.0, plain=False):
    """A flat polygon turned to face away from the point `inside`. On a plated ship it is an armour plate, unless it is
    `plain` paint such as a marking."""
    pts = np.asarray(pts, float)
    keep = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - keep[-1]) > 1e-6:
            keep.append(p)
    if len(keep) > 2 and np.linalg.norm(keep[0] - keep[-1]) < 1e-6:
        keep.pop()
    if len(keep) < 3:
        return
    pts = np.array(keep)
    normal = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
    if np.dot(normal, pts.mean(0) - np.asarray(inside, float)) < 0:
        pts = pts[::-1]
    plating = ship.plating
    if plating and not plain and plating.takes(cell) and plating.face(cell, pts, pts.mean(0) - np.asarray(inside, float), shade):
        return
    ship.poly(cell, pts, shade=shade)


def _wall(ship, cell, quad, inside, shade, sides):
    """A side of a prism as plates, unless the prism is round."""
    plating = ship.plating
    # a turret's twelve facets are still flat walls; only rounder drums are left smooth
    return bool(plating and sides <= 12 and plating.takes(cell)
                and plating.quad(cell, quad, np.mean(quad, 0) - inside, shade))


def ring_of(outline, y):
    return [V(x, y, z) for x, z in outline]


def prism(ship, cell, low, y0, high, y1, top=None, bottom=None, side_cells=None, shade=1.0):
    """Sides from outline `low` (x, z) at y0 to outline `high` at y1, with a lid of cell `top`."""
    a, b = ring_of(low, y0), ring_of(high, y1)
    inside = (np.mean(a, 0) + np.mean(b, 0)) / 2
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        c = side_cells[i] if side_cells else cell
        if _wall(ship, c, [a[i], a[j], b[j], b[i]], inside, shade * .93, n):
            continue
        # a wall too narrow to plate stays whole: plated, its two triangles would draw a seam across it
        face(ship, c, [a[i], a[j], b[j]], inside, shade * .93, plain=True)
        face(ship, c, [a[i], b[j], b[i]], inside, shade * .93, plain=True)
    face(ship, top or cell, b, inside, shade)
    if bottom:
        face(ship, bottom, a, inside, shade * .7)


def octagon(x, z, w, l, c=0.25):
    """A rectangle w by l with its corners cut by the fraction c."""
    hw, hl, cw, cl = w / 2, l / 2, w / 2 * c * 2, l / 2 * c * 2
    k = min(cw, cl)
    return [(x - hw + k, z - hl), (x + hw - k, z - hl), (x + hw, z - hl + k), (x + hw, z + hl - k),
            (x + hw - k, z + hl), (x - hw + k, z + hl), (x - hw, z + hl - k), (x - hw, z - hl + k)]


def circle(x, z, r, n=12):
    return [(x + r * math.cos(math.tau * (i + .5) / n), z + r * math.sin(math.tau * (i + .5) / n)) for i in range(n)]


def shrink(outline, f, dz=0.0):
    cx = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    return [(cx + (x - cx) * f, cz + (z - cz) * f + dz) for x, z in outline]


def slab(ship, cell, x, y, z, w, h, l, taper=0.82, top=None, c=0.18):
    """A chamfered block standing on y."""
    o = octagon(x, z, w, l, c)
    mid = y + h * .7
    a, m = ring_of(o, y), ring_of(o, mid)
    inside = V(x, y + h / 2, z)
    for i in range(8):
        j = (i + 1) % 8
        if not _wall(ship, cell, [a[i], a[j], m[j], m[i]], inside, .9, 8):
            face(ship, cell, [a[i], a[j], m[j], m[i]], inside, .9)
    prism(ship, cell, o, mid, shrink(o, taper), y + h, top=top)


def hatch(ship, x, y, z, w, l, frame="gold", lid="paint", h=0.012):
    slab(ship, frame, x, y - .002, z, w, h, l, .88)
    slab(ship, lid, x, y + h - .004, z, w * .74, .007, l * .74, .9)
    for sx in (-1, 1):
        for sz in (-1, 1):
            ship.box("iron", (x + sx * w * .28, y + h + .004, z + sz * l * .28), (.008, .006, .008), skip={(1, -1)})


def grille(ship, cell, centre, along, up, out, n=4, frame="iron"):
    """Glowing slats in a frame on a surface; along and up are full-size vectors, out the unit normal."""
    c, a, u = (np.asarray(p, float) for p in (centre, along, up))
    o = unit(np.asarray(out, float))
    axes = [unit(a), unit(u), o]
    ship.box(frame, c, (np.linalg.norm(a) + .008, np.linalg.norm(u) + .008, .004), axes=axes)
    for i in range(n):
        ship.box(cell, c + a * ((i + .5) / n - .5) + o * .003, (np.linalg.norm(a) / n * .6, np.linalg.norm(u), .003), axes=axes)


def barrel(ship, at, direction, length, radius, sleeve="gold", sides=8):
    at, d = V(*at), unit(V(*direction))
    ship.tube(sleeve, [at, at + d * length * .14], radius * 1.6, sides, (True, True))
    ship.tube("iron", [at + d * length * .12, at + d * length * .6], radius * 1.12, sides, (False, True))
    ship.tube("iron", [at + d * length * .6, at + d * length * .93], radius * .88, sides)
    ship.tube("iron", [at + d * length * .92, at + d * length], radius * 1.3, sides, (True, True))
    tip = at + d * (length + .0006)
    ship.marker("muzzle", tip)
    ref = unit(np.cross(V(0, 1, 0), d))
    up = np.cross(d, ref)
    ship.poly("dark", [tip + (ref * math.cos(t) + up * math.sin(t)) * radius * .9
                       for t in (math.tau * k / sides for k in range(sides))])


def rail(ship, path, height=0.022, cell="mast", gap=0.04, r=0.0022):
    path = [V(*p) for p in path]
    up = V(0, height, 0)
    for a, b in zip(path[:-1], path[1:]):
        ship.tube(cell, [a + up, b + up], r, 4)
        ship.tube(cell, [a + up * .55, b + up * .55], r * .7, 3)
        n = max(int(np.linalg.norm(b - a) / gap), 1)
        for i in range(n + 1):
            p = a + (b - a) * (i / n)
            ship.tube(cell, [p, p + up], r, 3)


def rivets(ship, points, size=0.006, cell="iron"):
    for p in [] if ship.plating else points:  # a plated ship's plates bring their own
        ship.box(cell, p, (size, size, size), skip={(1, -1)})


class Loft:
    """A faceted hull: stations of (z, port half profile from keel to deck edge as (x, y)), straight between them."""

    def __init__(self, stations, x0=0.0, cuts=()):
        """x0 sets the hull off the ship's centreline (a catamaran's pontoons); cuts adds stations on the same
        surface, where a later stretch() changes its rate."""
        if cuts:
            zs = [s[0] for s in stations]
            table = np.array([s[1] for s in stations], float)
            extra = [(c, [[float(np.interp(c, zs, table[:, j, i])) for i in (0, 1)] for j in range(table.shape[1])])
                     for c in cuts if zs[0] < c < zs[-1] and min(abs(c - z) for z in zs) > 1e-4]
            stations = sorted(list(stations) + extra, key=lambda s: s[0])
        self.x0 = x0
        self.z = np.array([s[0] for s in stations], float)
        self.p = np.array([s[1] for s in stations], float)
        self.n = self.p.shape[1]

    def at(self, z, t, side=1, out=0.0):
        """t counts profile points (0 keel .. n-1 deck edge), fractions between."""
        j = min(int(t), self.n - 2)
        f = t - j
        x = np.array([np.interp(z, self.z, self.p[:, k, 0]) for k in (j, j + 1)])
        y = np.array([np.interp(z, self.z, self.p[:, k, 1]) for k in (j, j + 1)])
        d = unit(V(y[1] - y[0], -(x[1] - x[0]), 0))
        return V(self.x0 + side * (x[0] + (x[1] - x[0]) * f + d[0] * out), y[0] + (y[1] - y[0]) * f + d[1] * out, z)

    def centre(self, z):
        return V(self.x0, (self.at(z, 0)[1] + self.at(z, self.n - 1)[1]) / 2, z)

    def deck_y(self, z):
        return self.at(z, self.n - 1)[1]

    def half(self, z):
        return self.at(z, self.n - 1)[0]

    def skin(self, ship, cells, deck="deck", ends="paint"):
        """cells: one per profile segment."""
        top = self.n - 1
        if ship.plating:
            self._plated_skin(ship, cells, deck, ends)
            return
        for a, b in zip(self.z[:-1], self.z[1:]):
            mid = self.centre((a + b) / 2)
            for side in (1, -1):
                for j in range(top):
                    q = [self.at(a, j, side), self.at(b, j, side), self.at(b, j + 1, side), self.at(a, j + 1, side)]
                    shade = .72 + .28 * min((j + .5) / max(top - .5, 1), 1)
                    face(ship, cells[j], [q[0], q[1], q[2]], mid, shade)
                    face(ship, cells[j], [q[0], q[2], q[3]], mid, shade)
            face(ship, deck, [self.at(a, top, 1), self.at(b, top, 1), self.at(b, top, -1), self.at(a, top, -1)],
                 mid - V(0, 1, 0))
            face(ship, cells[0], [self.at(a, 0, 1), self.at(b, 0, 1), self.at(b, 0, -1), self.at(a, 0, -1)],
                 mid + V(0, 1, 0), .6)
        for z, inward in ((self.z[0], 1), (self.z[-1], -1)):
            for j in range(top):
                face(ship, ends, [self.at(z, j, 1), self.at(z, j, -1), self.at(z, j + 1, -1), self.at(z, j + 1, 1)],
                     V(self.x0, self.centre(z)[1], z + inward), .85)

    def _plated_skin(self, ship, cells, deck, ends):
        plating, top = ship.plating, self.n - 1
        cuts = plating.columns(self.z[0], self.z[-1])
        for a, b in zip(cuts[:-1], cuts[1:]):
            for side in (1, -1):
                for j in range(top):
                    out = V(side, 0, 0) + V(0, -1, 0) * (j == 0)
                    shade = .72 + .28 * min((j + .5) / max(top - .5, 1), 1)
                    plating.patch(cells[j], lambda z, t: self.at(z, t, side), (a, b), (j, j + 1), out, shade=shade,
                                  nu=5)
        def across(z, x):
            return self.at(z, top, -1) + (self.at(z, top, 1) - self.at(z, top, -1)) * (x + 1) / 2

        plating.deck(deck, across, self.z[0], self.z[-1])
        for a, b in zip(self.z[:-1], self.z[1:]):
            face(ship, cells[0], [self.at(a, 0, 1), self.at(b, 0, 1), self.at(b, 0, -1), self.at(a, 0, -1)],
                 self.centre((a + b) / 2) + V(0, 1, 0), .6, plain=True)
        for z, inward in ((self.z[0], 1), (self.z[-1], -1)):
            for j in range(top):
                face(ship, ends, [self.at(z, j, 1), self.at(z, j, -1), self.at(z, j + 1, -1), self.at(z, j + 1, 1)],
                     V(self.x0, self.centre(z)[1], z + inward), .85)

    def panel(self, ship, cell, z0, z1, lo, hi, out=0.0025, sides=(1, -1)):
        """A patch of paint on the side between profile heights lo(z) and hi(z) (numbers or functions)."""
        flo = lo if callable(lo) else (lambda z, v=lo: v)
        fhi = hi if callable(hi) else (lambda z, v=hi: v)
        plating = ship.plating
        if plating and plating.takes(cell):
            cuts = plating.columns(z0, z1)
            for j in range(self.n - 1):
                def band(z, v, side, j=j):
                    low = float(np.clip(flo(z), j, j + 1))
                    high = float(np.clip(max(fhi(z), flo(z)), j, j + 1))
                    return self.at(z, min(low + (high - low) * v, j + .9999), side, out)

                for a, b in zip(cuts[:-1], cuts[1:]):
                    for side in sides:
                        tall = max(np.linalg.norm(band(z, 1, side) - band(z, 0, side)) for z in np.linspace(a, b, 5))
                        if tall > .004:
                            plating.patch(cell, lambda z, v: band(z, v, side), (a, b), (0, 1), V(side, 0, 0), nu=6)
            return
        cuts = sorted({z0, z1, *[z for z in self.z if z0 < z < z1], *np.linspace(z0, z1, 7)})
        for a, b in zip(cuts[:-1], cuts[1:]):
            for side in sides:
                edges = lambda z: [flo(z), *[k for k in range(1, self.n - 1) if flo(z) < k < fhi(z)], max(fhi(z), flo(z))]
                marks = sorted(set(range(1, self.n - 1)))
                levels = [0.0] + [float(k) for k in marks] + [float(self.n - 1)]
                for l0, l1 in zip(levels[:-1], levels[1:]):
                    ta = (np.clip(flo(a), l0, l1), np.clip(fhi(a), l0, l1))
                    tb = (np.clip(flo(b), l0, l1), np.clip(fhi(b), l0, l1))
                    if ta[1] - ta[0] < 1e-4 and tb[1] - tb[0] < 1e-4:
                        continue
                    j = int(l0)

                    def pt(z, t):
                        # offset along this segment's normal, also on its upper edge
                        return self.at(z, min(t, j + .9999), side, out)

                    face(ship, cell, [pt(a, ta[0]), pt(b, tb[0]), pt(b, tb[1]), pt(a, ta[1])], self.centre((a + b) / 2))

    def line(self, ship, cell, t, radius, z0=None, z1=None, out=0.0, lift=0.0):
        z0 = self.z[0] if z0 is None else z0
        z1 = self.z[-1] if z1 is None else z1
        cuts = [z0, *[z for z in self.z if z0 < z < z1], z1]
        for side in (1, -1):
            for a, b in zip(cuts[:-1], cuts[1:]):
                ship.tube(cell, [self.at(a, t, side, out) + V(0, lift, 0), self.at(b, t, side, out) + V(0, lift, 0)],
                          radius, 4, (True, True), turn=math.pi / 4)


def drive(ship, x, z, width, y0, y1, depth=.085, glow="glow"):
    """A yellow hood standing from z forward, its glowing mouth raked up and aft."""
    h, w, rake = y1 - y0, width / 2, (y1 - y0) * .5
    low = [(x - w, z), (x + w, z), (x + w, z + depth), (x - w, z + depth)]
    high = [(x - w * .82, z + rake), (x + w * .82, z + rake), (x + w * .82, z + depth), (x - w * .82, z + depth)]
    prism(ship, "gold", low, y0, high, y1)
    up = unit(V(0, h, rake))
    out = unit(V(0, rake, -h))
    mid = V(x, (y0 + y1) / 2, z + rake / 2) + out * .004
    tall = float(np.hypot(h, rake)) * .66
    axes = [V(1, 0, 0), up, out]
    ship.box(glow, mid, (width * .62, tall, .004), axes=axes)
    for dx in (-width * .11, width * .11):
        ship.box("red", mid + out * .004 + V(dx, 0, 0), (width * .05, tall, .004), axes=axes)
    for d in (-1, 1):
        ship.box("gold", mid + up * d * tall * .58, (width * .84, .012, .014), axes=axes)
        ship.box("gold", mid + V(d * width * .36, 0, 0), (.012, tall, .014), axes=axes)


class Round:
    """A submarine's round pressure hull: radius given as (z, r) points about an axis at height cy."""

    def __init__(self, ship, profile, cy):
        self.ship, self.profile, self.cy = ship, profile, cy
        self.cuts = ()  # extra columns, where a later stretch() changes its rate

    def radius(self, z):
        return float(np.interp(z, [p[0] for p in self.profile], [p[1] for p in self.profile]))

    def at(self, z, a, out=0.0):
        """a: degrees from the top, positive to port."""
        r = self.radius(z) + out
        return V(math.sin(math.radians(a)) * r, self.cy + math.cos(math.radians(a)) * r, z)

    def sheet(self, cell, z0, z1, a0=-180, a1=180, out=0.0, na=8, shade=None, lo=None, hi=None):
        """A patch of the skin between angles a0..a1 (or lo(z)..hi(z))."""
        plating = self.ship.plating
        if plating and plating.takes(cell):
            self._plated(plating, cell, z0, z1, a0, a1, out, shade, lo, hi)
            return
        zs = sorted({*np.linspace(z0, z1, 6), *[p[0] for p in self.profile if z0 < p[0] < z1],
                     *[c for c in self.cuts if z0 < c < z1]})
        pts, uvs, shades = [], [], []
        for i in range(na + 1):
            row, uv, sh = [], [], []
            for z in zs:
                s0 = a0 if lo is None else lo(z)
                s1 = a1 if hi is None else hi(z)
                a = s0 + (s1 - s0) * i / na
                row.append(self.at(z, a, out))
                uv.append(((z + .5), abs(a) / 180 * .62))
                sh.append(.68 + .32 * (math.cos(math.radians(a)) + 1) / 2 if shade is None else shade)
            pts.append(row)
            uvs.append(uv)
            shades.append(sh)
        self.ship.grid(cell, pts, uvs, shades)

    def _plated(self, plating, cell, z0, z1, a0, a1, out, shade, lo, hi):
        def angle(z, v):
            s0 = a0 if lo is None else lo(z)
            s1 = a1 if hi is None else hi(z)
            return s0 + (s1 - s0) * v

        mid = (z0 + z1) / 2
        arc = math.radians(abs(angle(mid, 1) - angle(mid, 0))) * self.radius(mid)
        rows = max(math.ceil(arc / (plating.look.panel * 1.1)), 1)
        tone = shade
        if shade is None:
            tone = lambda z, v: .68 + .32 * (math.cos(math.radians(angle(z, v))) + 1) / 2
        cuts = plating.columns(z0, z1)
        for a, b in zip(cuts[:-1], cuts[1:]):
            for i in range(rows):
                half = math.radians(angle((a + b) / 2, (i + .5) / rows))
                plating.patch(cell, lambda z, v: self.at(z, angle(z, v), out), (a, b), (i / rows, (i + 1) / rows),
                              V(math.sin(half), math.cos(half), 0), shade=tone, nu=4, nv=5)

    def seam(self, cell, z, r, a0=-180, a1=180, out=.0005):
        self.ship.tube(cell, [self.at(z, a, out) for a in np.linspace(a0, a1, int((a1 - a0) / 18) + 1)], r, 3)

    def hoop(self, z, half=.017, a=135, out=.007):
        self.sheet("gold", z - half, z + half, -a, a, out=out, na=18, shade=1.0)
        for dz in (-half, half):
            self.ship.tube("gold", [self.at(z + dz, t, out * .6) for t in np.linspace(-a, a, 19)], .0035, 4)


def screw(ship, name, centre, radius, blades=4):
    """A propeller part turning about the z axis."""
    c = V(*centre)
    ship.part(name, pivot=c)
    ship.tube("iron", [c + V(0, 0, .020), c + V(0, 0, -.010), c + V(0, 0, -.030)], [radius * .27, radius * .24, radius * .09],
              10, (True, True))
    for i in range(blades):
        t = math.tau * i / blades + .5
        r, q = V(math.cos(t), math.sin(t), 0), V(-math.sin(t), math.cos(t), 0)
        pts = [c + (r * a + q * b) * radius + V(0, 0, d) for a, b, d in
               ((.18, -.12, 0), (.68, -.36, -.008), (1.0, -.12, 0), (.91, .24, .008), (.18, .12, 0))]
        ship.poly("iron", pts)
        ship.poly("iron", pts[::-1])


def centre(ship: Ship):
    """Slides the finished ship, pivots and all, so its length is centred on z = 0."""
    z = np.concatenate([p[:, 2] for m in ship.parts.values() for s in m.values() for p in s[0]])
    shift = V(0, 0, (z.min() + z.max()) / 2)
    for materials in ship.parts.values():
        for surface in materials.values():
            surface[0] = [p - shift for p in surface[0]]
    ship.pivots = {name: pivot - shift for name, pivot in ship.pivots.items()}
    ship.markers = {name: [(marker, at - shift) for marker, at in markers] for name, markers in ship.markers.items()}


def stretcher(rigid, factor):
    """z -> z lengthened by `factor` everywhere but inside the `rigid` (z0, z1) spans, which only slide, so that
    what is round in them stays round. z = 0 stays put."""
    edges = sorted({-3.0, 3.0, 0.0, *[e for span in rigid for e in span]})
    slopes = [1.0 if any(a <= (lo + hi) / 2 <= b for a, b in rigid) else factor for lo, hi in zip(edges, edges[1:])]
    moved = np.concatenate([[0], np.cumsum(np.diff(edges) * slopes)])
    moved -= moved[edges.index(0.0)]

    def f(z):
        return np.interp(z, edges, moved)

    f.slope = lambda z: np.array(slopes)[np.clip(np.searchsorted(edges, z, side="right") - 1, 0, len(slopes) - 1)]
    return f


def stretch(ship: Ship, f):
    """Lengthens what is built so far: the hull vertex by vertex, parts with a pivot as rigid wholes."""
    for name, materials in ship.parts.items():
        pivot = ship.pivots.get(name)
        for surface in materials.values():
            for i, p in enumerate(surface[0]):
                p = np.array(p, float)
                if pivot is not None:
                    p[:, 2] += f(pivot[2]) - pivot[2]
                else:
                    n = np.array(surface[1][i], float)
                    n[:, 2] /= f.slope(np.full(len(p), p[:, 2].mean()))
                    surface[1][i] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
                    p[:, 2] = f(p[:, 2])
                surface[0][i] = p
    ship.markers = {name: [(marker, at + V(0, 0, f(ship.pivots[name][2]) - ship.pivots[name][2]) if name in ship.pivots else at)
                           for marker, at in markers] for name, markers in ship.markers.items()}
    ship.pivots = {name: V(p[0], p[1], f(p[2])) for name, p in ship.pivots.items()}
