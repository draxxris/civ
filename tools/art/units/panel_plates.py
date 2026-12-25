"""The shared armour panels of the metal units: the assault mech's look.

A panel is geometry, not paint. Vertex shade darkens its border (`edge`), lightens past the `seam` (`NEAR`) and is full
`width` in from the outline; the face stands `lift` proud, so the bevel catches the light; rivets are six-sided domes
with darkened feet (`FOOT`).

    plate()   one flat panel over a convex outline
    skin()    panels on every face between successive rings, and on their ends
    chunk()   a chamfered block from a to b        slab()   a turned box
    tiled()   a wall quad cut into panels          curved() a panel of a smooth surface
    stud()    one rivet dome                       soften() lighter seams and rivets for this process
                                                  hold()   the mech's rivets and seam weight over a builder's own sizes

The defaults (SKIN for hull plating, BLOCK for blocks) are the assault mech's, in its model units. A unit drawn at another
scale takes matched(), which keeps the same sizes on the screen. kit_tanks and kit_mechs wrap these with the defaults their
builders were made with; those builders call hold() where their sizes differ from the mech's on the screen.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

import shipkit
from shipkit import V, unit

TAU = math.tau

# ---------------------------------------------------------------------- the look
# Vertex shade is linear light, so a seam has to go far down to look dark: these are the tones from the edge inward.
EDGE, NEAR = .10, .42
FOOT = .38  # the foot of a rivet head

CORNERS = .6  # a rivet spacing longer than any panel edge: one stud at each corner
RIVET = .0062
SKIN = dict(width=.012, lift=.0035, seam=.0036, rivets=CORNERS, rivet=RIVET, edge=.16, rivet_cell="steel")
BLOCK = dict(width=.008, lift=.003, seam=.0032)  # limbs and boxes: no rivets, edges at EDGE
SMALL_AREA = .016  # faces up to this get one bevel instead of two rings
SMALL_BEVEL = .006
PANEL = .17  # the length of one of the mech's hull panels
GRAIN = 1.6  # how much of a cell a model unit of panel covers
LENGTHS = ("width", "lift", "seam", "rivets", "rivet")


# set by the first plate a build draws, so that a kit with its own calmer paint knows to give its metal the sheen
used = False


def sheen(coarse, fine, x, y):
    """The plates' paint: soft light and dark patches that read as light glancing off metal, as a factor on a colour.
    coarse and fine are noise fields in -.5..5, x and y the pixel grid of a paint cell."""
    return (1 + coarse * 0.14 + fine * 0.07) * (1 + 0.10 * np.sin((x + y) / 37))


def soften(edge, near, foot):
    """Lighter seams and rivets for every panel drawn after this call: for a model whose many small plates would read as
    a grid of black lines at game size. It lasts for the process, which builds one model."""
    global EDGE, NEAR, FOOT
    EDGE, NEAR, FOOT = edge, near, foot


# What hold() sets for this process: the rivet head every panel takes, and the limits its border keeps within
HEAD: float | None = None
BORDER: tuple[float, float, float] | None = None  # widest width, widest seam, darkest edge
# of the mech's: plates set edge to edge lay two borders side by side, which together must not outweigh the mech's
ABUTTING = dict(width=.5, seam=.5, edge=.26)


def hold(name, extents, seams=False):
    """For unit `name`'s builder, which chooses its own panel sizes: every panel rivet after this call is the
    mech's steel dome at the mech's size on the screen, at the corners only, whatever the caller asked for. seams also narrows and lightens any border
    heavier than that of plates which abut."""
    global HEAD, BORDER
    k = matched(name, extents).k
    HEAD = RIVET * k
    if seams:
        BORDER = (SKIN["width"] * ABUTTING["width"] * k, SKIN["seam"] * ABUTTING["seam"] * k, ABUTTING["edge"])


def _held(width, seam, edge, rivets, rivet, rivet_cell):
    if HEAD is not None:
        rivet, rivet_cell = HEAD, SKIN["rivet_cell"]
        # the mech sets one at each corner: rows of heads that size read as noise
        rivets = rivets and CORNERS * HEAD / RIVET
    if BORDER is not None:
        width, seam, edge = min(width, BORDER[0]), min(seam, BORDER[1]), max(edge, BORDER[2])
    return width, seam, edge, rivets, rivet, rivet_cell


# ---------------------------------------------------------------------- the same size on the screen
ROOT = Path(__file__).resolve().parents[3]


def world_per_unit(model_size, extents):
    """World units per model unit, as the game fits a unit (ModelCache.Normalize): extents is (across, tall, long)."""
    across, tall, long = extents
    return 0.935 * model_size / 100 / max(tall, max(across, long) * 0.8)


ASSAULT_MECH = world_per_unit(113, (.757, 1.085, .570))


def model_size(name):
    for path in sorted([*ROOT.glob("src/Ariel.Rules/*/data/unit.json"), *ROOT.glob("src/Mods/*/data/unit.json")]):
        for u in json.loads(path.read_text()):
            if u["id"].split(":", 1)[1] == name:
                return u.get("modelSize", 100)
    raise ValueError(f"no unit {name}")


class Look:
    """SKIN, BLOCK and the other lengths for a model whose unit is 1/k of the mech's on the screen."""

    def __init__(self, k, rivet_cell="steel"):
        self.k = k
        self.skin = {key: v * k if key in LENGTHS else v for key, v in SKIN.items()} | {"rivet_cell": rivet_cell}
        self.block = {key: v * k for key, v in BLOCK.items()}
        self.small_area, self.bevel, self.panel = SMALL_AREA * k * k, SMALL_BEVEL * k, PANEL * k
        self.grain, self.lift = GRAIN / k, self.skin["lift"]

    def abutting(self, small=.6):
        """For flat hulls and walls, which set plates edge to edge: two borders lie side by side, so each is half a
        seam wide, and a little lighter than the mech's, or the pair reads as one heavy black line. `small` scales
        the area under which a face takes a block's bevel: a vehicle's long sides are narrow and riveted plating all
        the same, so smaller faces take the hull's rivets; a ship passes 1."""
        self.small_area *= small
        for style in (self.skin, self.block):
            style["width"] *= .5
            style["seam"] *= .5
            style["edge"] = .26
        return self

    def face(self, ship, cell, pts, out, shade=1.0):
        """The mech's two tiers: hull plating on a large face, a block's bevel on a small one."""
        pts = [np.asarray(p, float) for p in pts]
        area = np.linalg.norm(sum(np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))) / 2
        style = self.skin if area > self.small_area else self.block
        face(ship, cell, pts, out, small_area=self.small_area, bevel=self.bevel, shade=shade, grain=self.grain, **style)

    def tiled(self, ship, cell, quad, out, shade=1.0, size=None):
        tiled(ship, cell, quad, out, size or self.panel, face=self.face, shade=shade)


PAINTS = ("white", "cream", "grey", "blue", "yellow")  # the cells a hull's plating takes


def cover(ship, cell, pts, normal, shade, look, sink=0.0, whole=False):
    """Plate a flat face at `look`'s sizes, a long quad as several panels unless `whole`; False, drawing nothing, when it
    is too narrow to take a seam or faces the ground. sink sets the plate that far into the face."""
    pts = [np.asarray(p, float) for p in pts]
    n = len(pts)
    mid = sum(pts) / n
    lengths = [np.linalg.norm(pts[(i + 1) % n] - pts[i]) for i in range(n)]
    reach = min((np.linalg.norm(np.cross(pts[(i + 1) % n] - pts[i], mid - pts[i])) / lengths[i]
                 for i in range(n) if lengths[i] > 1e-5), default=0.0)
    if reach < .013 * look.k or normal[1] < -.5:
        return False
    if sink:
        pts = [p - unit(normal) * sink for p in pts]
    if n == 4 and not whole:
        look.tiled(ship, cell, pts, normal, shade)
    else:
        look.face(ship, cell, pts, normal, shade)
    return True


def matched(name, extents, rivet_cell="steel"):
    """The Look of unit `name`, whose built model measures extents (across, tall, long) in its own units."""
    return Look(ASSAULT_MECH / world_per_unit(model_size(name), extents), rivet_cell)


# ---------------------------------------------------------------------- flat panels
def inset(pts, normal, d):
    """A convex polygon shrunk by d along its own plane."""
    n = len(pts)
    edges = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        e = unit(b - a)
        edges.append((e, unit(np.cross(normal, e))))  # inward for counter-clockwise
    out = []
    for i in range(n):
        e0, n0 = edges[i - 1]
        e1, n1 = edges[i]
        move = (n0 + n1) / max(1 + float(np.dot(n0, n1)), .35) * d
        out.append(pts[i] + move)
    return out


def stud(ship, at, normal, r=RIVET, cell="paint"):
    """A round rivet head: six faces shaded as a dome, its foot darkened so it stands out from the plate."""
    at, n = np.asarray(at, float), unit(np.asarray(normal, float))
    a = unit(np.cross(n, V(0, 0, 1) if abs(n[2]) < .9 else V(1, 0, 0)))
    b = np.cross(n, a)
    ring = [a * math.cos(TAU * k / 6) + b * math.sin(TAU * k / 6) for k in range(6)]
    pts, ns, sh = [at + n * r * .6], [n], [1.0]
    for d in ring:
        pts.append(at + d * r)
        ns.append(unit(d + n * .55))
        sh.append(FOOT)
    tris = [(0, 1 + k, 1 + (k + 1) % 6) for k in range(6)]
    uvs = np.full((7, 2), .5)
    ship._emit(cell, np.array(pts), np.array(ns), shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), np.array(sh), tris)


def plate(ship, cell, pts, out, width=SKIN["width"], lift=SKIN["lift"], seam=SKIN["seam"], rivets=SKIN["rivets"],
          rivet=SKIN["rivet"], edge=SKIN["edge"], shade=1.0, rivet_cell=SKIN["rivet_cell"], grain=GRAIN, tris=None):
    """One armour panel over a convex outline: dark at its edge, lightening inward, its face a little proud so the edge
    catches the light. rivets is their spacing along the border (0 for none); edge None is EDGE. out is a rough outward
    direction. A concave outline needs tris, the triangles (indices into pts) that fill it."""
    global used
    used = True
    pts = [np.asarray(p, float) for p in pts]
    # drop repeated corners
    pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
    if len(pts) < 3:
        return
    width, seam, edge, rivets, rivet, rivet_cell = _held(width, seam, EDGE if edge is None else edge, rivets, rivet,
                                                      rivet_cell)
    normal = unit(sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3)))
    if np.dot(normal, out) < 0:
        pts, normal = pts[::-1], -normal
    mid = sum(pts) / len(pts)
    reach = min(np.linalg.norm(np.cross(pts[(i + 1) % len(pts)] - pts[i], mid - pts[i]))
                / max(np.linalg.norm(pts[(i + 1) % len(pts)] - pts[i]), 1e-9) for i in range(len(pts)))
    k = 1.0 if tris else min(1.0, reach * .7 / width)
    across_u = unit(pts[1] - pts[0])
    across_v = np.cross(normal, across_u)

    def paint(corners, tones_):
        # one mapping for the whole plate, or each triangle would sample its own patch of paint
        uvs = [(.5 + np.dot(p - mid, across_u) * grain, .5 + np.dot(p - mid, across_v) * grain) for p in corners]
        ship.poly(cell, corners, uvs=uvs, shade=tones_)

    rings = [pts,
             [p + normal * lift * .75 for p in inset(pts, normal, seam * k)],
             [p + normal * lift for p in inset(pts, normal, width * k)]]
    tones = [edge * shade, NEAR * shade, shade]
    for r in range(2):
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            q = [rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]]
            s = [tones[r], tones[r], tones[r + 1], tones[r + 1]]
            for tri in ((0, 1, 2), (0, 2, 3)):
                paint([q[t] for t in tri], [s[t] for t in tri])
    for tri in tris or [(0, i, i + 1) for i in range(1, len(pts) - 1)]:
        paint([rings[2][i] for i in tri], shade)
    if rivets:
        line = [p + normal * lift for p in inset(pts, normal, (width + rivet * .6) * k)]
        for i in range(len(line)):
            a, b = line[i], line[(i + 1) % len(line)]
            count = max(int(np.linalg.norm(b - a) / rivets), 1)
            for c in range(count):
                stud(ship, a + (b - a) * (c / count), normal, rivet, rivet_cell or cell)


def face(ship, cell, pts, out, plate=plate, small_area=SMALL_AREA, bevel=SMALL_BEVEL, **kw):
    """plate(), or for a small face a single bevel of the same darkening at little over half the triangles. kw goes to
    plate()."""
    pts = [np.asarray(p, float) for p in pts]
    pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
    if len(pts) < 3:
        return
    normal = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
    area = float(np.linalg.norm(normal)) / 2
    if area > small_area:
        plate(ship, cell, pts, out, **kw)
        return
    if area < small_area * (1e-7 / SMALL_AREA):
        return
    normal = unit(normal)
    if np.dot(normal, out) < 0:
        pts, normal = pts[::-1], -normal
    mid = sum(pts) / len(pts)
    edge = kw.get("edge", EDGE) * 1.6
    shade = kw.get("shade", 1.0)
    inner = [p + (mid - p) * min(bevel / max(np.linalg.norm(mid - p), 1e-6), .45) + normal * kw.get("lift", BLOCK["lift"])
             for p in pts]
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        ship.poly(cell, [pts[i], pts[j], inner[j], inner[i]], shade=[edge * shade, edge * shade, shade, shade])
    ship.poly(cell, inner, shade=shade)


def tiled(ship, cell, quad, out, size, face=plate, **kw):
    """A wall quad [a, b, c, d] cut into panels no longer than about `size`, each drawn by face()."""
    a, b, c, d = (np.asarray(p, float) for p in quad)

    def at(u, w):
        low, high = a + (b - a) * u, d + (c - d) * u
        return low + (high - low) * w

    def count(p, q):
        return max(int(math.ceil(max(np.linalg.norm(p), np.linalg.norm(q)) / size - .25)), 1)

    nu, nv = count(b - a, c - d), count(c - b, d - a)
    for i in range(nu):
        for j in range(nv):
            face(ship, cell, [at(i / nu, j / nv), at((i + 1) / nu, j / nv), at((i + 1) / nu, (j + 1) / nv),
                              at(i / nu, (j + 1) / nv)], out, **kw)


# ---------------------------------------------------------------------- blocks
def skin(ship, cell, rings, ends=(True, True), cells=None, face=face, **kw):
    """Panels on every face between successive rings, and on both ends. cells maps (band, side) to another cell, or to
    None for a face left open. With no kw, the plates are SKIN."""
    rings = [[np.asarray(p, float) for p in r] for r in rings]
    n = len(rings[0])
    cells = cells or {}
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        mid = (sum(a) + sum(b)) / (2 * n)
        for i in range(n):
            j = (i + 1) % n
            name = cells.get((k, i), cell)
            if name is None:
                continue
            q = [a[i], a[j], b[j], b[i]]
            face(ship, name, q, sum(q) / 4 - mid, **kw)
    axis = np.mean(rings[-1], 0) - np.mean(rings[0], 0)
    if ends[0]:
        face(ship, cell, rings[0], -axis, **kw)
    if ends[1]:
        face(ship, cell, rings[-1], axis, **kw)


def basis(d, side=(1, 0, 0)):
    """(u, w) square to d, u as close to side as it can be."""
    d = unit(np.asarray(d, float))
    s = np.asarray(side, float)
    s = s - d * np.dot(s, d)
    if np.linalg.norm(s) < 1e-4:
        s = V(0, 0, 1) - d * d[2]
    u = unit(s)
    return u, np.cross(d, u)


def section(c, u, w, hu, hw, ch=.3):
    """A rectangle 2hu by 2hw about c with its corners cut."""
    k = min(hu, hw) * ch
    pts = [(-hu + k, -hw), (hu - k, -hw), (hu, -hw + k), (hu, hw - k), (hu - k, hw), (-hu + k, hw), (-hu, hw - k),
           (-hu, -hw + k)]
    return [c + u * a + w * b for a, b in pts]


def chunk(ship, cell, a, b, size, size_b=None, side=(1, 0, 0), ch=.3, bevel=False, taper=.16, skin=skin, thin_below=.022,
          **kw):
    """A limb block from a to b: size is (half across, half deep). bevel draws its two ends in (and costs three times the
    triangles); a thin block is square in section."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    u, w = basis(d, side)
    size_b = size if size_b is None else size_b
    for key, value in BLOCK.items():
        kw.setdefault(key, value)
    thin = min(*size, *size_b) < thin_below or ch <= 0

    def ring(at, hu, hw):
        if thin:
            return [at - u * hu - w * hw, at + u * hu - w * hw, at + u * hu + w * hw, at - u * hu + w * hw]
        return section(at, u, w, hu, hw, ch)

    if bevel:
        rings = [ring(a, size[0] * (1 - taper), size[1] * (1 - taper)), ring(a + d * .14, *size),
                 ring(a + d * .86, *size_b), ring(b, size_b[0] * (1 - taper), size_b[1] * (1 - taper))]
    else:
        rings = [ring(a, *size), ring(b, *size_b)]
    skin(ship, cell, rings, **kw)


def rot(yaw=0.0, pitch=0.0, roll=0.0):
    """Turns about y (yaw), after about x (pitch, positive lifts +Z), after about z (roll)."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    mp = np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]])
    mr = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return my @ mp @ mr


def slab(ship, cell, centre, size, yaw=0.0, pitch=0.0, roll=0.0, ch=.25, chunk=chunk, **kw):
    """A chamfered panelled block, size (x, y, z), turned."""
    r = rot(yaw, pitch, roll)
    c = np.asarray(centre, float)
    d = r @ V(0, 0, 1) * size[2] / 2
    chunk(ship, cell, c - d, c + d, (size[0] / 2, size[1] / 2), side=r @ V(1, 0, 0), ch=ch, **kw)


# ---------------------------------------------------------------------- curved panels
def curved(ship, cell, f, u, v, centre=None, nu=8, nv=8, width=SKIN["width"], seam=SKIN["seam"], lift=.0,
           edge=SKIN["edge"], edges=(1, 1, 1, 1), rivets=0.0, rivet=RIVET, hint=None, corners=False, bevelled=False,
           uv=(0.0, 1.0), rivet_cell=None, shade=1.0, sink=0.0, shared=False):
    """A smooth curved panel of the surface f(u, v) over u=(u0, u1), v=(v0, v1), darkening toward its four edges and
    shaded with the surface's own normals. centre is a point inside, to tell outward, or hint a rough outward direction.
    edges turns the seam on or off along u0, u1, v0, v1; rivets is their spacing along the seamed edges, corners puts one
    at each corner instead. sink lowers the whole panel into the surface; shade may be a function of (u, v). bevelled
    tilts the normals of the raised rim as plate()'s bevel is tilted; uv is the part of the cell the panel is painted
    from."""
    centre = None if centre is None else np.asarray(centre, float)
    width, seam, edge, rivets, rivet, rivet_cell = _held(width, seam, EDGE if edge is None else edge, rivets, rivet,
                                                      rivet_cell)
    (u0, u1), (v0, v1) = u, v

    def length(a, b):
        return sum(np.linalg.norm(f(*a(t + .125)) - f(*a(t))) for t in np.linspace(0, .875, 8))

    lu = max(length(lambda t: (u0 + (u1 - u0) * t, (v0 + v1) / 2), None), 1e-6)
    lv = max(length(lambda t: ((u0 + u1) / 2, v0 + (v1 - v0) * t), None), 1e-6)

    def samples(l, n, low, high):
        s, w = min(seam / l, .15), min(width / l, .35)
        inner = list(np.linspace(w, 1 - w, max(n - 1, 2)))
        tones = [edge, NEAR] if low else [1.0, 1.0]
        tones_ = [NEAR, edge] if high else [1.0, 1.0]
        return np.array([0, s] + inner + [1 - s, 1]), np.array(tones + [1.0] * len(inner) + tones_)

    us, su = samples(lu, nu, edges[0], edges[1])
    vs, sv = samples(lv, nv, edges[2], edges[3])
    eps = 1e-4

    def normal(a, b):
        du = f(a + eps, b) - f(a - eps, b)
        dv = f(a, b + eps) - f(a, b - eps)
        n = unit(np.cross(du, dv))
        if np.dot(n, f(a, b) - centre if hint is None else hint) < 0:
            n = -n
        return n

    def rise(i, last):
        if not bevelled:
            return 0 if i in (0, last) else lift
        return 0 if i in (0, last) else lift * .75 if i in (1, last - 1) else lift

    pts, ns, sh, uvs = [], [], [], []
    for j, (tv, b) in enumerate(zip(vs, sv)):
        for i, (tu, a) in enumerate(zip(us, su)):
            x, y = u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv
            # a little inside the range for the normal, so a pole or a crease does not spoil it
            n = normal(u0 + (u1 - u0) * min(max(tu, .01), .99), v0 + (v1 - v0) * min(max(tv, .01), .99))
            proud = min(rise(i, len(us) - 1), rise(j, len(vs) - 1))
            pts.append(f(x, y) + n * (proud - sink))
            ns.append(n)
            sh.append(min(a, b) * (shade(x, y) if callable(shade) else shade))
            uvs.append((uv[0] + (uv[1] - uv[0]) * tu, uv[0] + (uv[1] - uv[0]) * tv))
    pts, ns, sh, uvs = map(np.array, (pts, ns, sh, uvs))
    cols = len(us)
    tris, quads = [], []
    for j in range(len(vs) - 1):
        for i in range(cols - 1):
            a = j * cols + i
            for t in ((a, a + 1, a + cols + 1), (a, a + cols + 1, a + cols)):
                q = pts[list(t)]
                face = np.cross(q[1] - q[0], q[2] - q[0])
                if np.linalg.norm(face) < 1e-9:
                    continue
                tris.append(t if np.dot(face, ns[list(t)].sum(0)) > 0 else t[::-1])
                quads.append((i, j))
    if tris and bevelled:
        emit = _emit_shared if shared else _emit_bevelled
        emit(ship, cell, pts, ns, uvs, sh, tris, quads, cols, len(vs), lift, seam, width)
    elif tris:
        ship._emit(cell, pts, ns, shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), sh, tris)
    iu, iv = min((width + rivet) / lu, .4), min((width + rivet) / lv, .4)
    cu, cv = min((width + rivet * .6) / lu, .4), min((width + rivet * .6) / lv, .4)  # as plate() sets them in

    def rivet_at(tu, tv):
        a, b = u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv
        n = normal(a, b)
        stud(ship, f(a, b) + n * ((lift - .001 if not bevelled else lift) - sink), n, rivet, rivet_cell or cell)

    if corners:
        for tu, tv in ((cu, cv), (1 - cu, cv), (1 - cu, 1 - cv), (cu, 1 - cv)):
            rivet_at(tu, tv)
    if not rivets:
        return
    lines = []
    if edges[0]:
        lines.append(([(iu, t) for t in np.linspace(iv, 1 - iv, 24)], lv))
    if edges[1]:
        lines.append(([(1 - iu, t) for t in np.linspace(iv, 1 - iv, 24)], lv))
    if edges[2]:
        lines.append(([(t, iv) for t in np.linspace(iu, 1 - iu, 24)], lu))
    if edges[3]:
        lines.append(([(t, 1 - iv) for t in np.linspace(iu, 1 - iu, 24)], lu))
    for line, length_ in lines:
        count = max(int(length_ / rivets), 1)
        for c in range(count):
            rivet_at(*line[int((c + .5) / count * (len(line) - 1))])


def _emit_bevelled(ship, cell, pts, ns, uvs, sh, tris, quads, cols, rows, lift, seam, width):
    """Each triangle of a curved panel on its own corners, so that a rim band leans toward its edge as a plate's does."""
    steep, gentle = lift * .75 / max(seam, 1e-9), lift * .25 / max(width - seam, 1e-9)

    def lean(k, last):
        """(slope, sign) of band k of last bands: sign points out of the panel along the parameter."""
        if k in (0, last - 1):
            return steep, -1 if k == 0 else 1
        if k in (1, last - 2):
            return gentle, -1 if k == 1 else 1
        return 0.0, 0

    out_p, out_n, out_uv, out_sh, out_t = [], [], [], [], []
    for t, (i, j) in zip(tris, quads):
        a = j * cols + i
        along_u, along_v = unit(pts[a + 1] - pts[a]), unit(pts[a + cols] - pts[a])
        (su, du), (sv, dv) = lean(i, cols - 1), lean(j, rows - 1)
        out_t.append(tuple(range(len(out_p), len(out_p) + 3)))
        for k in t:
            out_p.append(pts[k])
            out_n.append(unit(ns[k] + along_u * su * du + along_v * sv * dv))
            out_uv.append(uvs[k])
            out_sh.append(sh[k])
    out_uv = np.array(out_uv)
    ship._emit(cell, np.array(out_p), np.array(out_n), shipkit.uv_of(cell, out_uv[:, 0], out_uv[:, 1]), np.array(out_sh),
               out_t)


def _emit_shared(ship, cell, pts, ns, uvs, sh, tris, quads, cols, rows, lift, seam, width):
    """_emit_bevelled with shared corners, for aircraft, whose thousands of curved panels would otherwise more than
    double the file: a corner is shared by the triangles that lean it the same way, and doubled only where two bands
    meet."""
    steep, gentle = lift * .75 / max(seam, 1e-9), lift * .25 / max(width - seam, 1e-9)

    def lean(k, last):
        """The slope of band k of last bands, signed to point out of the panel along the parameter."""
        if k in (0, last - 1):
            return -steep if k == 0 else steep
        if k in (1, last - 2):
            return -gentle if k == 1 else gentle
        return 0.0

    def along(k, step, at, count):
        return unit(pts[k + step * (1 if at < count - 1 else 0)] - pts[k - step * (1 if at > 0 else 0)])

    index, out_p, out_n, out_uv, out_sh, out_t = {}, [], [], [], [], []
    for t, (i, j) in zip(tris, quads):
        su, sv = lean(i, cols - 1), lean(j, rows - 1)
        corners = []
        for k in t:
            key = (k, su, sv)
            if key not in index:
                index[key] = len(out_p)
                out_p.append(pts[k])
                out_n.append(unit(ns[k] + along(k, 1, k % cols, cols) * su + along(k, cols, k // cols, rows) * sv))
                out_uv.append(uvs[k])
                out_sh.append(sh[k])
            corners.append(index[key])
        out_t.append(tuple(corners))
    out_uv = np.array(out_uv)
    ship._emit(cell, np.array(out_p), np.array(out_n), shipkit.uv_of(cell, out_uv[:, 0], out_uv[:, 1]), np.array(out_sh),
               out_t)
