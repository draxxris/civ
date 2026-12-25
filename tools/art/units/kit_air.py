"""Aircraft pieces on top of shipkit: skin panels that darken toward their edges, smooth lofted bodies, airfoil wings,
turned parts (nacelles, pods, bombs, nozzles), faceted plates, propellers and wheels.

Importing this repaints the atlas with the aircraft colours (in this process only). +Z is the nose, +X the aircraft's
left, +Y up. Panel seams are vertex shade, so they keep one width whatever a panel's size; the texture adds only grain.
"""
from __future__ import annotations

import contextlib
import math

import numpy as np
from PIL import Image

import panel_plates
import shipkit
from shipkit import Hull, Ship, V, output, unit  # noqa: F401

TAU = math.tau
CELL = shipkit.CELL

# name: (column, row, colour, pattern). "blue" is the owner colour (painted near white, tinted by the material).
_CELLS = {
    "white": (0, 0, (216, 219, 222), "skin"), "cream": (1, 0, (226, 221, 204), "skin"),
    "blue": (2, 0, (240, 240, 240), "skin"), "grey": (3, 0, (160, 166, 176), "skin"),
    "yellow": (0, 1, (246, 186, 36), "skin"), "orange": (1, 1, (232, 108, 32), "skin"),
    "red": (2, 1, (205, 48, 40), "flat"), "iron": (3, 1, (86, 90, 100), "metal"),
    "dark": (0, 2, (30, 32, 38), "flat"), "steel": (1, 2, (178, 183, 192), "metal"),
    "wood": (2, 2, (168, 98, 48), "grain"), "glass": (3, 2, (58, 106, 128), "glass"),
    "sky": (0, 3, (150, 196, 224), "glass"), "tyre": (1, 3, (34, 34, 38), "flat"),
    "glow": (2, 3, (120, 214, 255), "glow"), "shade": (3, 3, (122, 126, 136), "skin"),
}
shipkit.CELLS.clear()
shipkit.CELLS.update(_CELLS)
shipkit.MATERIAL_OF.clear()
shipkit.MATERIAL_OF.update({"blue": "owner", "glow": "lantern"})


def _atlas() -> Image.Image:
    rng = np.random.default_rng(11)

    def noise(n):
        small = rng.random((n, n)).astype(np.float32)
        return np.asarray(Image.fromarray(small).resize((CELL, CELL), Image.BICUBIC)) - 0.5

    page = np.zeros((CELL * 4, CELL * 4, 3), np.float32)
    y, x = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
    edge = np.minimum(np.minimum(x, CELL - 1 - x), np.minimum(y, CELL - 1 - y))
    for cx, cy, colour, pattern in _CELLS.values():
        coarse, fine = noise(5), noise(40)
        tone = 1 + coarse * 0.07 + fine * 0.035
        if panel_plates.used and pattern in ("skin", "metal"):
            # plated: the mech's paint, and no rivets or seams painted on, since the plates have their own
            tone = panel_plates.sheen(coarse, fine, x, y)
        elif pattern == "skin":
            # a soft falloff toward the panel's edge and a row of rivets just inside it
            tone *= np.interp(edge, [0, 12, 48], [0.86, 0.93, 1.0])
            for along, across in ((x, y), (y, x)):
                for row in (20, CELL - 21):
                    d = np.hypot((along + 8) % 40 - 20, across - row)
                    tone *= np.where(d < 4.2, 0.70, 1.0)
        elif pattern == "metal":
            tone *= 1 + 0.07 * np.sin((x + y) / 23)
        elif pattern == "grain":
            streak = Image.fromarray(rng.random((48, 6)).astype(np.float32)).resize((CELL, CELL), Image.BICUBIC)
            tone *= 1 + (np.asarray(streak) - 0.5) * 0.45
        elif pattern == "glass":
            tone *= 0.82 + 0.34 * np.clip(1 - y / CELL, 0, 1)
            tone += np.where(np.abs((x - y * .6) - 90) < 12, 0.28, 0.0)
        elif pattern == "glow":
            tone = 1.25 - np.hypot(x - CELL / 2, y - CELL / 2) / CELL * 0.6
        page[cy * CELL:(cy + 1) * CELL, cx * CELL:(cx + 1) * CELL] = np.array(colour, np.float32) * tone[..., None]
    return Image.fromarray(np.clip(page, 0, 255).astype(np.uint8))


shipkit.atlas = _atlas

SEAM, W = 0.36, 0.0036  # vertex shade on a panel's edge, and how far in it fades


def curve(points):
    """A smooth function through (t, value) points; flat beyond the ends."""
    ts = [p[0] for p in points]

    def at(t):
        return Hull.curve(points, min(max(t, ts[0]), ts[-1]))

    return at


def line_curve(points):
    ts, vs = [p[0] for p in points], [p[1] for p in points]
    return lambda t: float(np.interp(t, ts, vs))


def _steps(a, b, n, dw, low=True, high=True):
    """Parameters from a to b in n steps, with a rim inset beside each seamed edge."""
    dw = min(dw, (b - a) * 0.3)
    inner = np.linspace(a + (dw if low else 0), b - (dw if high else 0), n + 1)
    return np.concatenate([[a] if low else [], inner, [b] if high else []])


LIGHT = ("white", "cream")
LIGHT_SEAM = SEAM  # a builder raises this to shade its pale panels' edges more gently


def seam_for(cell, seam):
    return max(seam, LIGHT_SEAM) if cell in LIGHT else seam


def patch(ship, cell, f, u0, u1, v0, v1, nu=2, nv=2, hint=None, nf=None, seam=SEAM, w=W, shade=1.0,
          rim=(True, True, True, True), domain=None):
    """One skin panel of the surface f(u, v), its edges darkened. hint(point) is a rough outward direction; nf(u, v) a
    normal, else it is taken from the surface. rim says which of the u0, u1, v0, v1 edges carry the seam."""
    if domain is None:
        domain = (u0, u1, v0, v1)
    seam = seam_for(cell, seam)
    if seam >= shade:  # nothing to darken: spare the rim's triangles
        rim = (False, False, False, False)
    um, vm = (u0 + u1) / 2, (v0 + v1) / 2
    lu = sum(np.linalg.norm(f(u0 + (u1 - u0) * (i + 1) / 4, vm) - f(u0 + (u1 - u0) * i / 4, vm)) for i in range(4))
    lv = sum(np.linalg.norm(f(um, v0 + (v1 - v0) * (i + 1) / 4) - f(um, v0 + (v1 - v0) * i / 4)) for i in range(4))
    us = _steps(u0, u1, nu, w / max(lu, 1e-6) * (u1 - u0), rim[0], rim[1])
    vs = _steps(v0, v1, nv, w / max(lv, 1e-6) * (v1 - v0), rim[2], rim[3])
    pts = np.array([[f(u, v) for u in us] for v in vs])

    def normal(u, v):
        if nf is not None:
            return unit(nf(u, v))
        eu, ev = (domain[1] - domain[0]) * 1e-4, (domain[3] - domain[2]) * 1e-4
        ua, ub = max(u - eu, domain[0]), min(u + eu, domain[1])
        va, vb = max(v - ev, domain[2]), min(v + ev, domain[3])
        n = np.cross(f(ub, v) - f(ua, v), f(u, vb) - f(u, va))
        length = np.linalg.norm(n)
        return n / length if length > 1e-14 else None

    normals = [[normal(u, v) for u in us] for v in vs]
    rows, cols = len(vs), len(us)
    for r in range(rows):
        for c in range(cols):
            if normals[r][c] is None:  # a pole: borrow the neighbour's
                rr, cc = min(max(r, 1), rows - 2), min(max(c, 1), cols - 2)
                normals[r][c] = normals[rr][cc] if normals[rr][cc] is not None else V(0, 1, 0)
    normals = np.array(normals)
    if nf is None and hint is not None:
        # a patch one step across with no rim has no inner point; ask all of them then, or it stays inside out
        inner = rows > 2 and cols > 2
        score = sum(np.dot(normals[r, c], unit(hint(pts[r, c])))
                    for r in (range(1, rows - 1) if inner else range(rows))
                    for c in (range(1, cols - 1) if inner else range(cols)))
        if score < 0:
            normals = -normals
    sh = np.full((rows, cols), float(shade))
    if rim[0]:
        sh[:, 0] = seam * shade
    if rim[1]:
        sh[:, -1] = seam * shade
    if rim[2]:
        sh[0, :] = seam * shade
    if rim[3]:
        sh[-1, :] = seam * shade
    flat_p, flat_n = pts.reshape(-1, 3), normals.reshape(-1, 3)
    tris = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            a, b, d, e = r * cols + c, r * cols + c + 1, (r + 1) * cols + c, (r + 1) * cols + c + 1
            for t in ((a, b, e), (a, e, d)):
                q = flat_p[list(t)]
                face = np.cross(q[1] - q[0], q[2] - q[0])
                if np.linalg.norm(face) < 1e-10:
                    continue
                tris.append(t if np.dot(face, flat_n[list(t)].sum(0)) > 0 else t[::-1])
    if not tris:
        return
    uu = np.tile((us - u0) / (u1 - u0), rows)
    vv = np.repeat((vs - v0) / (v1 - v0), cols)
    if panel_plates.used and cell in PLATE_CELLS:  # the sheen at the scale the plates take it, not the whole cell
        uu, vv = .5 + (uu - .5) * .3, .5 + (vv - .5) * .3
    ship._emit(cell, flat_p, flat_n, shipkit.uv_of(cell, uu, vv), sh.reshape(-1), tris)


# the tone at a plate's edge, lighter than the mech's because plates here lie edge to edge, so two borders meet; the
# owner colour is dark, and takes a lighter one still
PLATE_EDGE = {"blue": .36}
# the paints a hull is made of: the rest (glass, gun metal, tyres, glows) is never plated
PLATE_CELLS = ("white", "cream", "grey", "blue", "yellow", "orange", "shade")


def plate_up(ship, look, own_panels=False, spine=False):
    """From here on (None stops it) Body.skin, Wing.skin, revolve and the flat panels draw the units' shared armour
    panels (panel_plates) at `look`'s sizes, and what is painted on them goes out by their height.

    own_panels keeps the builder's layout, one panel to each of its bands, arcs, chords and faces, where the model was
    drawn with the number of panels it should show. spine puts a seam along the top of every body."""
    ship.look, ship.own_panels, ship.spine = look, own_panels, spine
    if look:
        ship.lift = look.lift
        if not getattr(look, "halved", False):
            for style in (look.skin, look.block):
                style["width"] *= .5
                style["seam"] *= .5
                style["edge"] = .26
            look.halved = True


def plated(ship):
    return getattr(ship, "look", None)


@contextlib.contextmanager
def bare(ship):
    """Draw without plating: blades are thin and smooth."""
    look = plated(ship)
    ship.look = None
    try:
        yield
    finally:
        ship.look = look


def _unplated(draw):
    def drawn(ship, *args, **kw):
        with bare(ship):
            return draw(ship, *args, **kw)

    return drawn


def lift_of(ship):
    return getattr(ship, "lift", 0.0)


def runs(keys):
    """(first, past last, key) of each stretch of equal keys."""
    out = []
    for i, key in enumerate(keys):
        if out and out[-1][2] == key:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1, key])
    return out


def kept(breaks, keys, line, least):
    """(from, to, key) of each of the builder's pieces between breaks, a sliver shorter than least joined to the piece
    of the same paint before it."""
    out = []
    for a, b, key in zip(breaks[:-1], breaks[1:], keys):
        short = out and np.linalg.norm(line(b) - line(a)) < least
        if out and out[-1][2] == key and (short or np.linalg.norm(line(out[-1][1]) - line(out[-1][0])) < least):
            out[-1][1] = b
        else:
            out.append([a, b, key])
    return out


def cuts(line, a, b, size, least=1):
    """Parameters that cut line(t), t from a to b, into panels of equal length about `size` long."""
    ts = np.linspace(a, b, 33)
    pts = np.array([line(t) for t in ts])
    walked = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    n = max(int(walked[-1] / size + .5), least, 1)
    if walked[-1] < 1e-9:
        return [a, b]
    return [a] + [float(np.interp(walked[-1] * k / n, walked, ts)) for k in range(1, n)] + [b]


def armour(ship, cell, f, u, v, hint, shade=1.0, studs=True, most=4, round_=0.0, count_v=None):
    """One shared panel of the surface f(u, v) over u=(u0, u1), v=(v0, v1), a stud at each corner."""
    skin = ship.look.skin
    (u0, u1), (v0, v1) = u, v
    corner = [[f(a, b) for a in u] for b in v]

    def length(line):
        pts = [line(t) for t in np.linspace(0, 1, 7)]
        return sum(np.linalg.norm(q - p) for p, q in zip(pts[:-1], pts[1:]))

    lu = length(lambda t: f(u0 + (u1 - u0) * t, (v0 + v1) / 2))
    lv = length(lambda t: f((u0 + u1) / 2, v0 + (v1 - v0) * t))
    # a panel too narrow at either end for two studs abreast takes none: at a tip they would heap up
    narrow = min(np.linalg.norm(corner[0][0] - corner[0][1]), np.linalg.norm(corner[1][0] - corner[1][1]),
                 np.linalg.norm(corner[0][0] - corner[1][0]), np.linalg.norm(corner[0][1] - corner[1][1]))
    # enough points to follow the curve, and no more
    step = ship.look.panel / 3
    nu, nv = (min(max(int(math.ceil(l / step)), 2), most) + 1 for l in (lu, lv))
    if round_:  # a turned part's sides, round_ radians of them, keep the roundness the game's lighting shows
        nv = max(nv, int(math.ceil(round_ / (math.pi / 12))) - 1)
    if count_v:
        nv = count_v
    size = .27  # the part of its cell one of the mech's panels is painted from
    panel_plates.curved(ship, cell, f, u, v, hint=hint, nu=nu, nv=nv, width=skin["width"], seam=skin["seam"],
                        lift=skin["lift"], edge=PLATE_EDGE.get(cell, skin["edge"]), rivet=skin["rivet"],
                        rivet_cell=skin["rivet_cell"],
                        corners=studs and narrow > (.06 * ship.look.k if ship.own_panels else 2 * (skin["width"] + 2 * skin["rivet"])),
                        bevelled=True, shared=True,
                        uv=(.5 - size / 2, .5 + size / 2), shade=shade)


def oriented(ship, cell, pts, out, shade=1.0, uvs=None):
    """A flat convex polygon facing along out."""
    pts = [np.asarray(p, float) for p in pts]
    n = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
    if np.dot(n, out) < 0:
        pts = pts[::-1]
        if np.ndim(shade):
            shade = list(shade)[::-1]
        if uvs is not None:
            uvs = list(uvs)[::-1]
    if uvs is None:
        uvs = [(.35, .35), (.65, .35), (.65, .65), (.35, .65)]
        uvs = [uvs[i % 4] for i in range(len(pts))]
    ship.poly(cell, pts, uvs=uvs, shade=shade)


def face(ship, cell, pts, out, w=W * 1.4, seam=SEAM, shade=1.0, rivets=False):
    """A flat convex panel whose colour darkens toward every edge."""
    if plated(ship) and cell in PLATE_CELLS and _flat_plate(ship, cell, pts, out, shade):
        return
    seam = seam_for(cell, seam)
    pts = [np.asarray(p, float) for p in pts]
    pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-6]
    if len(pts) < 3:
        return
    n = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
    if np.linalg.norm(n) < 1e-10:
        return
    if np.dot(n, out) < 0:
        pts, n = pts[::-1], -n
    n = unit(n)
    k = len(pts)
    mid = sum(pts) / k
    inner = []
    for i, p in enumerate(pts):
        a, b = unit(pts[i - 1] - p), unit(pts[(i + 1) % k] - p)
        half = math.acos(float(np.clip(np.dot(a, b), -1, 1))) / 2
        d = w / max(math.sin(half), 0.2)
        d = min(d, np.linalg.norm(mid - p) * 0.6)
        direction = unit(a + b) if np.linalg.norm(a + b) > 1e-6 else unit(np.cross(n, b))
        inner.append(p + direction * d)
    for i in range(k):
        j = (i + 1) % k
        oriented(ship, cell, [pts[i], pts[j], inner[j], inner[i]], n, shade=[seam * shade] * 2 + [shade] * 2,
                 uvs=[(.3, .3), (.7, .3), (.7, .4), (.3, .4)])
    # the inside takes the cell's middle, clear of its painted rivets
    a = unit(inner[1] - inner[0])
    b = np.cross(n, a)
    flat = np.array([[np.dot(p - mid, a), np.dot(p - mid, b)] for p in inner])
    span = max(float(np.abs(flat).max()), 1e-6)
    ship.poly(cell, inner, uvs=np.clip(.5 + flat / span * .34, 0, 1), shade=shade)
    if rivets:
        for p in inner:
            bolt(ship, p + unit(mid - p) * w * 1.2, n, w * .55)


def _flat_plate(ship, cell, pts, out, shade):
    """face() as a shared plate, cut to the mech's panel length; False for a fitting too small to be plating."""
    look = ship.look
    pts = [np.asarray(p, float) for p in pts]
    pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
    if len(pts) < 3:
        return True
    edges = [np.linalg.norm(pts[i] - pts[i - 1]) for i in range(len(pts))]
    area = np.linalg.norm(sum(np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))) / 2
    # too small, or a strip too thin to show a face between its seams
    if area < (.035 * look.k) ** 2 or 2 * area / max(edges) < .022 * look.k:
        return False
    # an aircraft's facets are narrower than a hull's plates: one wide enough for two studs abreast takes the riveted
    # plate, the rest a plain bevel
    wide = 2 * area / max(edges) > .055 * look.k
    style = dict(look.skin if wide else look.block, edge=PLATE_EDGE.get(cell, look.skin["edge"]))

    def draw(ship, cell, pts, out, shade=1.0):
        panel_plates.face(ship, cell, pts, out, small_area=(.004 if wide else 1) * look.k ** 2, bevel=look.bevel,
                          shade=shade, grain=look.grain, **style)

    if len(pts) == 4 and max(edges) > look.panel * 1.4 and not ship.own_panels:
        panel_plates.tiled(ship, cell, pts, out, look.panel, face=draw, shade=shade)
    else:
        draw(ship, cell, pts, out, shade)
    return True


def plate(ship, cell, top, thick, under=None, side=None, w=W * 1.4, rivets=False, shade=1.0):
    """A convex outline given thickness downward along -thick."""
    top = [np.asarray(p, float) for p in top]
    thick = np.asarray(thick, float)
    low = [p - thick for p in top]
    face(ship, cell, top, thick, w=w, rivets=rivets, shade=shade)
    face(ship, under or cell, low, -thick, w=w, shade=shade * .8)
    mid = sum(top) / len(top) - thick / 2
    for i in range(len(top)):
        j = (i + 1) % len(top)
        q = [top[i], top[j], low[j], low[i]]
        oriented(ship, side or cell, q, sum(q) / 4 - mid, shade=shade * .8)


def bolt(ship, at, normal, r=0.004, cell="steel"):
    if plated(ship) and r < .0065:  # a rivet: the plates carry their own
        return
    at, n = np.asarray(at, float), unit(np.asarray(normal, float))
    a = unit(np.cross(n, V(0, 0, 1) if abs(n[2]) < .9 else V(1, 0, 0)))
    b = np.cross(n, a)
    base = [at + a * r, at + b * r, at - a * r, at - b * r]
    tip = at + n * r * .8
    for i in range(4):
        oriented(ship, cell, [base[i], base[(i + 1) % 4], tip], (base[i] + base[(i + 1) % 4]) / 2 - at + n * r,
                 shade=[.45, .45, 1.0])


def line(ship, pts, r=0.0025, cell="iron", sides=4):
    """A raised bead along a path: seams, frames, struts, wires."""
    ship.tube(cell, pts, r, sides, (True, True), turn=math.pi / 4)


def rod(ship, a, b, r, cell="steel", sides=10, r2=None):
    ship.tube(cell, [a, b], [r, r if r2 is None else r2], sides, (True, True))


# ---------------------------------------------------------------------- bodies
class Body:
    """A lofted body: half width, height above and below its centre line and that line's height, as curves over z.
    power above 2 squares the section."""

    def __init__(self, width, top=None, bottom=None, centre=0.0, x=0.0, power=2.0, smooth=True):
        make = curve if smooth else line_curve
        as_fn = lambda v: v if callable(v) else (make(v) if isinstance(v, list) else (lambda z, c=v: c))
        self.width = as_fn(width)
        self.top = self.width if top is None else as_fn(top)
        self.bottom = self.top if bottom is None else as_fn(bottom)
        self.centre = as_fn(centre)
        self.x, self.power = x, power

    def point(self, z, a, out=0.0):
        c, s = math.cos(a), math.sin(a)
        e = 2.0 / (self.power(z) if callable(self.power) else self.power)
        x = math.copysign(abs(c) ** e, c) * (max(self.width(z), 1e-4) + out)
        y = math.copysign(abs(s) ** e, s) * (max(self.top(z) if s > 0 else self.bottom(z), 1e-4) + out)
        return V(self.x + x, self.centre(z) + y, z)

    def skin(self, ship, zs, cells="white", sectors=8, seg=3, start=None, nz=2, seam=SEAM, w=W, arcs=None,
             caps=(True, True), shade_below=0.82):
        """Panels between successive z of zs and around arcs (angle breaks, else equal sectors). cells is a name or
        cells(i, z_mid, a_mid) -> name, None leaving a hole."""
        if arcs is None:
            start = -math.pi / 2 if start is None else start
            arcs = [start + TAU * k / sectors for k in range(sectors + 1)]
        pick = cells if callable(cells) else (lambda i, z, a: cells)
        if plated(ship):
            self._plates(ship, zs, pick, arcs, shade_below)
        for i in range(len(zs) - 1):
            z0, z1 = zs[i], zs[i + 1]
            for a0, a1 in zip(arcs[:-1], arcs[1:]):
                am = (a0 + a1) / 2
                cell = pick(i, (z0 + z1) / 2, am % TAU)
                if cell is None or plated(ship) and cell in PLATE_CELLS:  # already plated
                    continue
                hint = lambda p: V(p[0] - self.x, p[1] - self.centre(p[2]), 0)
                shade = shade_below if math.sin(am) < -.5 else 1.0
                patch(ship, cell, lambda z, a: self.point(z, a), z0, z1, a0, a1, nu=nz, nv=seg, seam=seam, w=w,
                      hint=hint, shade=shade, domain=(zs[0], zs[-1], -10, 10))
        for end, z, facing in ((caps[0], zs[0], -1), (caps[1], zs[-1], 1)):
            if end and self.width(z) > .004:
                ring = [self.point(z, TAU * k / 24) for k in range(24)]
                oriented(ship, pick(0, z, 0) or "white", ring, V(0, 0, facing), shade=.8)

    def _plates(self, ship, zs, pick, arcs, shade_below):
        """The skin as shared armour panels: the builder's bands and arcs only say which colour goes where, and each
        stretch of one colour is cut into panels of the mech's size."""
        size = ship.look.panel
        paint = lambda cell: cell if cell in PLATE_CELLS else None  # glass and the rest stay the builder's
        keys = [tuple(paint(pick(i, (zs[i] + zs[i + 1]) / 2, (a0 + a1) / 2 % TAU)) for a0, a1 in zip(arcs[:-1], arcs[1:]))
                for i in range(len(zs) - 1)]
        full = abs(arcs[-1] - arcs[0] - TAU) < 1e-6
        if ship.own_panels:
            top = lambda z: self.point(z, math.pi / 2)
            groups = [([z0, z1], [list(p) for p in zip(arcs[:-1], arcs[1:], column)])
                      for z0, z1, column in kept(zs, keys, top, .3 * size)]
        else:
            groups = []
            for first, past, column in runs(keys):
                around = [[arcs[a], arcs[b], cell] for a, b, cell in runs(column)]
                if full and len(around) > 1 and around[0][2] == around[-1][2]:
                    last = around.pop()
                    around[0][0] = last[0] - TAU
                groups.append((cuts(lambda z: self.point(z, math.pi / 2), zs[first], zs[past], size), around))
        for z_cuts, around in groups:
            if ship.spine:  # cut each arc that crosses the top there
                halves = []
                for a0, a1, cell in around:
                    top_at = math.pi / 2 + TAU * math.ceil((a0 - math.pi / 2) / TAU + 1e-9)
                    halves += [[a0, top_at, cell], [top_at, a1, cell]] if top_at < a1 - 1e-6 else [[a0, a1, cell]]
                around = halves
            # the run's widest section sets the seams round it, so that they run on from panel to panel and the
            # neighbouring edges meet
            wide = max(z_cuts, key=lambda z: self.width(z) + self.top(z))
            for a0, a1, cell in around:
                if cell is None:
                    continue
                split = [a0, a1] if ship.own_panels else cuts(lambda a: self.point(wide, a), a0, a1, size,
                                                              math.ceil((a1 - a0) / (TAU / 3) - 1e-6))
                for b0, b1 in zip(split[:-1], split[1:]):
                    # v runs by length round the section, or a squared one is cut across its corners
                    angles = np.linspace(b0, b1, 65)
                    pts = np.array([self.point(wide, a) for a in angles])
                    walked = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
                    walked /= max(walked[-1], 1e-9)

                    def f(z, v, angles=angles, walked=walked):
                        return self.point(z, float(np.interp(v, walked, angles)) if 0 <= v <= 1
                                          else angles[0] + (angles[-1] - angles[0]) * v)

                    am = (b0 + b1) / 2
                    low = math.sin(am) < -.5  # hardly seen from the game's camera: fewer points and no studs
                    for z0, z1 in zip(z_cuts[:-1], z_cuts[1:]):
                        armour(ship, cell, f, (z0, z1), (0.0, 1.0), V(math.cos(am), math.sin(am), 0),
                               shade_below if low else 1.0, studs=not low, count_v=4 if low or ship.own_panels else 6)

    def seam_ring(self, ship, z, r=0.006, cell="yellow", a0=0.0, a1=TAU, n=32, out=0.001):
        """A raised band round the body."""
        line(ship, [self.point(z, a0 + (a1 - a0) * k / n, out + lift_of(ship)) for k in range(n + 1)], r, cell, 4)

    def stripe(self, ship, z0, z1, a, width, cell="yellow", out=0.0025, n=14):
        """A painted strip along the body, width in radians."""
        patch(ship, cell, lambda z, t: self.point(z, t, out + lift_of(ship)), z0, z1, a - width / 2, a + width / 2, nu=n, nv=1,
              hint=lambda p: V(p[0] - self.x, p[1] - self.centre(p[2]), 0), w=.002, seam=.6)

    def hatch(self, ship, z, a, dz, da, cell="grey", out=0.004):
        """A small raised hatch on the skin."""
        hint = lambda p: V(p[0] - self.x, p[1] - self.centre(p[2]), 0)
        patch(ship, cell, lambda u, v: self.point(u, v, out + lift_of(ship)), z - dz / 2, z + dz / 2, a - da / 2, a + da / 2, nu=2,
              nv=2, hint=hint, w=.004)


# ---------------------------------------------------------------------- wings
class Wing:
    """An airfoil surface in its own frame: span axis s, chord axis c (toward the nose), thickness axis n.

    stations are (s, leading, trailing, lift, thickness): distances along the span and chord axes, the height of the
    camber line and the half thickness."""

    def __init__(self, stations, origin=(0, 0, 0), span=(1, 0, 0), up=(0, 1, 0), fwd=(0, 0, 1), smooth=False):
        make = curve if smooth else line_curve
        cols = list(zip(*stations))
        self.s = list(cols[0])
        self.le, self.te, self.lift, self.th = (make(list(zip(cols[0], cols[k]))) for k in range(1, 5))
        self.o, self.S, self.N, self.F = (np.asarray(a, float) for a in (origin, span, up, fwd))

    def point(self, s, c, side=1, out=0.0):
        """c runs 0 at the leading edge to 1 at the trailing edge; side +1 the upper surface."""
        c = min(max(c, 0.0), 1.0)
        le, te = self.le(s), self.te(s)
        shape = (math.sqrt(c) * (1 - c)) * 2.6 + 0.06 * c * (1 - c)
        n = self.lift(s) + side * (max(self.th(s), .0015) * (shape if side > 0 else shape * .6) + .0012 + out)
        return self.o + self.S * s + self.F * (le + (te - le) * c) + self.N * n

    def skin(self, ship, spans=None, chords=(0, .2, .72, 1), cells="blue", under=None, nu=1, nv=3, seam=SEAM, w=W,
             caps=(True, True)):
        """cells(i_span, i_chord, side) -> name."""
        spans = list(self.s) if spans is None else spans
        pick = cells if callable(cells) else (lambda i, j, side: cells)
        for i in range(len(spans) - 1):
            # the underside is hardly seen from the game's camera: two panels are enough for it
            below = (chords[0], .35, chords[-1]) if len(chords) > 3 else chords
            for side, breaks in ((1, chords), (-1, below)):
                for j in range(len(breaks) - 1):
                    c0, c1 = breaks[j], breaks[j + 1]
                    name = pick(i, j, side) if side > 0 or under is None else under
                    if plated(ship) and name in PLATE_CELLS:  # already plated, below
                        continue
                    # u = sqrt of the chord, so that the rounded leading edge gets its points
                    patch(ship, name, lambda s, u, side=side: self.point(s, u * u, side), spans[i], spans[i + 1],
                          math.sqrt(c0), math.sqrt(c1), nu=nu, nv=nv, hint=lambda p, side=side: self.N * side, seam=seam,
                          w=w, shade=1.0 if side > 0 else .85, domain=(spans[0], spans[-1], 0, 1))
        if plated(ship):
            self._plates(ship, spans, chords, pick, under)
        cs = [u * u for u in np.linspace(0, 1, 8)]
        if plated(ship):  # plates stand proud of the surface, so an open end would show through: close both
            caps = (True, True)
        for on, s, facing, idx in ((caps[0], spans[0], -1, 0), (caps[1], spans[-1], 1, len(spans) - 2)):
            if not on:
                continue
            for a, b in zip(cs[:-1], cs[1:]):
                q = [self.point(s, a, 1), self.point(s, b, 1), self.point(s, b, -1), self.point(s, a, -1)]
                oriented(ship, pick(idx, 1, 1), q, self.S * facing, shade=.8)

    def _plates(self, ship, spans, chords, pick, under):
        """Body._plates for a wing: both faces, cut into panels of the mech's size by the chord itself, so that the seam
        keeps one width."""
        size = ship.look.panel
        for side in (1, -1):
            breaks = chords if side > 0 or len(chords) <= 3 else (chords[0], .35, chords[-1])
            paint = lambda cell: cell if cell in PLATE_CELLS else None
            keys = [tuple(paint(pick(i, j, side) if side > 0 or under is None else under) for j in range(len(breaks) - 1))
                    for i in range(len(spans) - 1)]
            point = lambda s, c, side=side: self.point(s, c, side)
            along = lambda s: point(s, .4)
            if ship.own_panels:
                pieces = [(s0, s1, row) for s0, s1, row in kept(spans, keys, along, .3 * size)]
            else:
                pieces = []
                for first, past, row in runs(keys):
                    s_cuts = cuts(along, spans[first], spans[past], size)
                    pieces += [(s0, s1, row) for s0, s1 in zip(s_cuts[:-1], s_cuts[1:])]
            for s0, s1, row in pieces:
                chord = lambda c: point((s0 + s1) / 2, c)
                if ship.own_panels:
                    split = kept(breaks, row, chord, .12 * size)
                else:
                    split = []
                    for a, b, cell in runs(row):
                        c_cuts = cuts(chord, breaks[a], breaks[b], size)
                        split += [(c0, c1, cell) for c0, c1 in zip(c_cuts[:-1], c_cuts[1:])]
                for c0, c1, cell in split:
                    if cell is not None:
                        # the underside is hardly seen from the game's camera: it takes no studs
                        armour(ship, cell, point, (s0, s1), (c0, c1), self.N * side, 1.0 if side > 0 else .85,
                               studs=side > 0)
        # the two faces stop a hair apart at the leading and trailing edge: join them, or the ground shows between
        for c, j, facing in ((chords[0], 0, 1), (chords[-1], len(chords) - 2, -1)):
            for i in range(len(spans) - 1):
                cell = pick(i, j, 1)
                if cell is None:
                    continue
                ss = np.linspace(spans[i], spans[i + 1], 9)
                for a, b in zip(ss[:-1], ss[1:]):
                    q = [self.point(a, c, 1), self.point(b, c, 1), self.point(b, c, -1), self.point(a, c, -1)]
                    oriented(ship, cell, q, self.F * facing, shade=.7)

    def edge(self, ship, c, s0, s1, r=0.004, cell="yellow", side=1, out=0.0, n=14):
        """A bead along the span at chord fraction c."""
        line(ship, [self.point(s, c, side, out + lift_of(ship)) for s in np.linspace(s0, s1, n + 1)], r, cell)

    def rib(self, ship, s, c0=0.0, c1=1.0, r=0.0035, cell="yellow", side=1, out=0.001, n=10):
        line(ship, [self.point(s, c0 + (c1 - c0) * (k / n) ** 1.5, side, out + lift_of(ship)) for k in range(n + 1)], r, cell)

    def band(self, ship, s0, s1, c0=0.0, c1=1.0, cell="yellow", side=1, out=0.003, n=5):
        """A painted patch lying on the surface."""
        patch(ship, cell, lambda s, u: self.point(s, u * u, side, out + lift_of(ship)), s0, s1, math.sqrt(c0), math.sqrt(c1), nu=2,
              nv=n, hint=lambda p: self.N * side, w=.002, seam=.6, domain=(s0, s1, 0, 1))


def pair(stations, origin=(0, 0, 0), span=(1, 0, 0), up=(0, 1, 0), smooth=False):
    """The left and right wings of one description; span and up are the left one's."""
    mirror = V(-1, 1, 1)
    return [Wing(stations, origin, span, up, smooth=smooth),
            Wing(stations, V(*origin) * mirror, V(*span) * mirror, V(*up) * mirror, smooth=smooth)]


# ---------------------------------------------------------------------- turned parts
def revolve(ship, at, axis, profile, sides=24, panels=4, seam=SEAM, w=W, shade=1.0, squash=1.0):
    """profile: (distance along axis, radius, cell of the band that starts here). Smooth round, smooth along unless the
    profile turns sharply. A band whose cell is None is left out. squash scales the second cross axis."""
    at, d = np.asarray(at, float), unit(np.asarray(axis, float))
    along = [p[0] for p in profile]
    if plated(ship) and max(along) - min(along) < .016:  # a ring or a marking laid on a hull: stand it on the plates
        at = at + d * ship.lift
        radii = [p[1] for p in profile]
        if max(radii) - min(radii) < .004:  # a ring; a disc keeps its size
            profile = [(t, r + ship.lift, c) for t, r, c in profile]
    ref = V(0, 1, 0) if abs(d[1]) < .95 else V(0, 0, 1)
    a = unit(np.cross(ref, d))
    b = np.cross(d, a)
    pts = [(p[0], p[1]) for p in profile]

    def side_normal(i):
        t = pts[i + 1][0] - pts[i][0]
        r = pts[i + 1][1] - pts[i][1]
        length = math.hypot(t, r) or 1.0
        return np.array([-r / length, t / length])  # (axial, radial)

    bands = [side_normal(i) for i in range(len(pts) - 1)]
    seg = max(sides // panels, 1)
    done = _revolve_plates(ship, at, d, a, b, profile, bands, squash, shade) if plated(ship) else ()
    for i in range(len(pts) - 1):
        cell = profile[i][2]
        if cell is None or i in done:
            continue
        ends = []
        for k, j in ((i, i - 1), (i + 1, i + 1)):
            n = bands[i]
            if 0 <= j < len(bands) and np.dot(bands[j], n) > 0.72:
                n = unit2(n + bands[j])
            ends.append(n)
        (t0, r0), (t1, r1) = pts[i], pts[i + 1]

        def f(u, v):
            t, r = t0 + (t1 - t0) * u, r0 + (r1 - r0) * u
            return at + d * t + (a * math.cos(v) + b * math.sin(v) * squash) * r

        def nf(u, v):
            n = ends[0] * (1 - u) + ends[1] * u
            return d * n[0] + (a * math.cos(v) + b * math.sin(v) / squash) * n[1]

        length = math.hypot(t1 - t0, r1 - r0)
        if length < 1e-6:
            continue
        for p in range(panels):
            v0, v1 = TAU * p / panels + TAU / 8, TAU * (p + 1) / panels + TAU / 8
            thin = length < 3 * w
            # a seam only where the turning breaks: a change of colour or a sharp corner
            def breaks(j):
                return j < 0 or j >= len(bands) or profile[j][2] != cell or np.dot(bands[j], bands[i]) <= 0.72

            patch(ship, cell, f, 0, 1, v0, v1, nu=1, nv=seg, nf=nf, seam=seam, w=w, shade=shade,
                  rim=(not thin and breaks(i - 1), not thin and breaks(i + 1), panels > 1, panels > 1))


def _revolve_plates(ship, at, d, a, b, profile, bands, squash, shade):
    """The shared armour panels over a turned part: each smooth run of one paint that is big enough to be plating.
    Returns the bands it drew."""
    size, k = ship.look.panel, ship.look.k
    groups = []
    for i in range(len(profile) - 1):
        cell = profile[i][2]
        if min(profile[i][1], profile[i + 1][1]) < .02 * k:  # the tip of a cone is no plate
            cell = None
        if groups and groups[-1][0] == cell and groups[-1][1][-1] == i - 1 and np.dot(bands[i - 1], bands[i]) > 0.72:
            groups[-1][1].append(i)
        else:
            groups.append((cell, [i]))
    done = set()
    for cell, group in groups:
        if cell not in PLATE_CELLS:
            continue
        line_ = [profile[i][:2] for i in range(group[0], group[-1] + 2)]
        walked = np.concatenate([[0], np.cumsum([math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(line_, line_[1:])])])
        along, radii = [p[0] for p in line_], [p[1] for p in line_]
        widest = max(radii)
        if walked[-1] < .035 * k or widest < .028 * k:
            continue

        def f(u, v, walked=walked, along=along, radii=radii):
            t, r = float(np.interp(u, walked, along)), float(np.interp(u, walked, radii))
            return at + d * t + (a * math.cos(v) + b * math.sin(v) * squash) * r

        around = max(int(TAU * widest / size + .5), 3)  # curved() needs each within a third of the way round
        u_cuts = cuts(lambda u: at + d * float(np.interp(u, walked, along)) + a * float(np.interp(u, walked, radii)),
                      0, walked[-1], size)
        for u0, u1 in zip(u_cuts[:-1], u_cuts[1:]):
            for n in range(around):
                v0, v1 = -math.pi / 2 + TAU * n / around, -math.pi / 2 + TAU * (n + 1) / around
                vm = (v0 + v1) / 2
                armour(ship, cell, f, (u0, u1), (v0, v1), a * math.cos(vm) + b * math.sin(vm), shade, most=6, round_=v1 - v0)
        done.update(group)
    return done


def unit2(a):
    return a / (np.linalg.norm(a) or 1.0)


def ball(ship, at, rx, ry, rz, cell="glass", n=20, m=10, top_only=False, panels=4, seam=SEAM, w=W):
    """An ellipsoid (or a dome), in panels."""
    at = np.asarray(at, float)
    lat0 = 0.0 if top_only else -math.pi / 2

    def f(lon, lat):
        return at + V(rx * math.cos(lat) * math.cos(lon), ry * math.sin(lat), rz * math.cos(lat) * math.sin(lon))

    def nf(lon, lat):
        return V(math.cos(lat) * math.cos(lon) / rx, math.sin(lat) / ry, math.cos(lat) * math.sin(lon) / rz)

    for p in range(panels):
        patch(ship, cell, f, TAU * p / panels, TAU * (p + 1) / panels, lat0, math.pi / 2, nu=max(n // panels, 2), nv=m // 2,
              nf=nf, seam=seam, w=w, rim=(True, True, True, False))


def intake(ship, mouth, r, depth=0.05, lip="yellow", sides=24):
    """An open round intake facing +z at mouth: the lip ring, a dark throat and a centre cone."""
    m = np.asarray(mouth, float)
    revolve(ship, m, (0, 0, 1), [(-.012, r, lip), (.004, r * .96, lip), (.006, r * .86, lip), (0, r * .78, "steel"),
                                  (-depth, r * .66, None)], sides, 1)
    revolve(ship, m, (0, 0, 1), [(-depth, r * .68, "dark"), (-depth, .001, None)], sides, 1)
    ring = lambda rr, z: [m + V(rr * math.cos(TAU * k / sides), rr * math.sin(TAU * k / sides), z) for k in range(sides)]
    outer, inner = ring(r * .80, 0.001), ring(r * .66, -depth)
    for k in range(sides):
        j = (k + 1) % sides
        mid = (outer[k] + outer[j]) / 2 - m
        oriented(ship, "dark", [outer[k], outer[j], inner[j], inner[k]], -V(mid[0], mid[1], 0))
    revolve(ship, m + V(0, 0, -depth), (0, 0, 1), [(0, r * .28, "iron"), (depth * .7, .001, None)], 10, 1)


def nozzle(ship, at, r, length=0.06, glow=False, sides=24, cell="iron", petals=12):
    """An exhaust facing -z, open, with a dark or glowing inside."""
    at = np.asarray(at, float)
    revolve(ship, at, (0, 0, -1), [(0, r, cell), (length, r * .84, "dark"), (length, r * .68, None)], sides, petals)
    revolve(ship, at, (0, 0, -1), [(length, r * .68, "glow" if glow else "dark"), (length * .55, r * .45,
                                    "glow" if glow else "dark"), (length * .5, .001, None)], sides, 1, seam=1.0)


# ---------------------------------------------------------------------- fittings
@_unplated
def propeller(ship, name, hub, radius, blades=3, blade="iron", tip="yellow", spinner="steel", spin_r=None,
              spin_len=None, width=None, phase=0.0, tip_frac=.12):
    """A propeller on its own node, turning about +z through hub."""
    ship.part(name, pivot=hub)
    h = np.asarray(hub, float)
    spin_r = radius * .18 if spin_r is None else spin_r
    spin_len = spin_r * 1.7 if spin_len is None else spin_len
    width = radius * .19 if width is None else width
    revolve(ship, h, (0, 0, 1), [(-spin_r * .5, spin_r * .86, spinner), (0, spin_r, spinner),
                                  (spin_len * .35, spin_r * .86, spinner), (spin_len * .65, spin_r * .62, spinner),
                                  (spin_len * .88, spin_r * .34, spinner), (spin_len, .001, None)], 20, 1)
    revolve(ship, h, (0, 0, -1), [(spin_r * .5, spin_r * .86, "dark"), (spin_r * .5, .001, None)], 20, 1)
    for k in range(blades):
        ang = phase + TAU * k / blades
        S = V(math.sin(ang), math.cos(ang), 0)
        T = V(math.cos(ang), -math.sin(ang), 0)  # across the blade
        n = unit(V(0, 0, 1) - T * .35)
        fwd = unit(np.cross(n, S))
        stations = [(spin_r * .6, width * .22, -width * .22), (radius * .34, width * .5, -width * .42),
                    (radius * .66, width * .58, -width * .46), (radius * (1 - tip_frac), width * .44, -width * .38),
                    (radius * .96, width * .28, -width * .24), (radius, width * .06, -width * .06)]
        wing = Wing([(s, a, b, 0, .006 * (1 - s / radius) + .0022) for s, a, b in stations], origin=h, span=S, up=n,
                    fwd=fwd)
        wing.skin(ship, spans=[spin_r * .6, radius * .34, radius * .66, radius * (1 - tip_frac), radius * .96, radius],
                  chords=(0, 1), cells=lambda i, j, side: tip if i >= 3 else blade, nu=1, nv=2, seam=.8,
                  caps=(False, False))


def wheel(ship, at, r, width, hub="steel", sides=20):
    at = np.asarray(at, float)
    h = width / 2
    revolve(ship, at - V(h, 0, 0), (1, 0, 0), [(0, r * .62, "tyre"), (0, r * .86, "tyre"), (h * .5, r, "tyre"),
                                                (h * 1.5, r, "tyre"), (width, r * .86, "tyre"),
                                                (width, r * .62, None)], sides, 1)
    for side in (1, -1):
        c = at + V(side * h * .8, 0, 0)
        revolve(ship, c, (side, 0, 0), [(0, r * .64, hub), (h * .4, r * .24, "iron"), (h * .6, .001, None)], sides, 1)


def pod(ship, at, length, r, nose="red", body="white", band="yellow", sides=18, fins=0, fin_cell="grey"):
    """A tank, bomb or missile along z, at its middle."""
    at = np.asarray(at, float)
    L = length
    revolve(ship, at - V(0, 0, L / 2), (0, 0, 1),
            [(0, r * .25, body), (L * .08, r * .62, body), (L * .2, r * .95, body), (L * .28, r, band),
             (L * .34, r, body), (L * .66, r, band), (L * .72, r * .98, body), (L * .8, r * .86, nose),
             (L * .9, r * .56, nose), (L * .97, r * .24, nose), (L, .001, None)], sides, 2)
    oriented(ship, body, [at + V(r * .25 * math.cos(TAU * k / 10), r * .25 * math.sin(TAU * k / 10), -L / 2)
                          for k in range(10)], V(0, 0, -1))
    for k in range(fins):
        a = TAU * k / fins + TAU / 8
        d = V(math.cos(a), math.sin(a), 0)
        n = V(-math.sin(a), math.cos(a), 0)
        root = at - V(0, 0, L / 2)
        outline = [root + d * r * .5 + V(0, 0, L * .22), root + d * r * 2.0 + V(0, 0, L * .08),
                   root + d * r * 2.0 - V(0, 0, L * .03), root + d * r * .4]
        plate(ship, fin_cell, [p + n * .002 for p in outline], n * .004, w=.003)


def write(ship, name):
    """Centre the model in x and z and write it."""
    every = np.concatenate([np.concatenate(s[0]) for m in ship.parts.values() for s in m.values()])
    mid = (every.min(0) + every.max(0)) / 2
    shift = V(mid[0], 0, mid[2])
    for part, surfaces in ship.parts.items():
        for s in surfaces.values():
            s[0] = [p - shift for p in s[0]]
    ship.pivots = {k: v - shift for k, v in ship.pivots.items()}
    ship.markers = {k: [(n, at - shift) for n, at in v] for k, v in ship.markers.items()}
    size = every.max(0) - every.min(0)
    print("size", np.round(size, 3), "markers", [n for v in ship.markers.values() for n, _ in v])
    return ship.write(output(name))


@_unplated
def airscrew(ship, name, hub, radius, blades=4, blade="iron", spinner="steel", spin_r=.03, spin_len=.055, width=.035,
             phase=0.0, sides=14):
    """A light propeller for many-engined craft: blades as pitched plates with a midrib, on their own node."""
    ship.part(name, pivot=hub)
    h = np.asarray(hub, float)
    revolve(ship, h, (0, 0, 1), [(-spin_r * .4, spin_r * .9, spinner), (0, spin_r, spinner),
                                  (spin_len * .45, spin_r * .82, spinner), (spin_len * .8, spin_r * .48, spinner),
                                  (spin_len, .001, None)], sides, 1)
    for k in range(blades):
        ang = phase + TAU * k / blades
        S = V(math.sin(ang), math.cos(ang), 0)
        T = V(math.cos(ang), -math.sin(ang), 0)
        T = unit(T + V(0, 0, .35))
        n = unit(np.cross(T, S))
        outline = [(spin_r * .7, .22), (radius * .45, .52), (radius * .8, .50), (radius * .97, .28), (radius, 0),
                   (radius * .97, -.26), (radius * .75, -.46), (radius * .4, -.42), (spin_r * .7, -.22)]
        pts = [h + S * s + T * (width * t) for s, t in outline]
        for facing in (1, -1):
            off = [p + n * facing * .0022 for p in pts]
            oriented(ship, blade, off, n * facing, uvs=[(.5, .5)] * len(off))
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            q = [pts[i] + n * .0022, pts[j] + n * .0022, pts[j] - n * .0022, pts[i] - n * .0022]
            oriented(ship, blade, q, (pts[i] + pts[j]) / 2 - h - S * radius / 2)
