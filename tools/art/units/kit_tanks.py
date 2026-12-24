"""Armoured vehicle pieces on top of shipkit: lofted plates, running gear (wheels, sprockets, tracks), gun barrels, rivets
and the nesting of barrels under their turrets.

Importing this takes kit_modern's steel colours and swaps the three timber cells for vehicle ones (in this process only):
"cream" plating, "gun" metal and "amber" paint. +Z is the front, +X the vehicle's left.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

import kit_modern  # noqa: F401  (swaps the atlas colours)
import shipkit
from kit_modern import octagon, oval, prism, rect  # noqa: F401
from shipkit import Ship, V, output, unit  # noqa: F401

for _old, _new, _colour in (("wood", "gun", (96, 101, 110)), ("deck", "cream", (232, 222, 192)),
                            ("teak", "amber", (238, 150, 34))):
    _cx, _cy = shipkit.CELLS.pop(_old)[:2]
    shipkit.CELLS[_new] = (_cx, _cy, _colour, "metal")

TAU = math.tau


def flat(ship, cell, pts, out, shade=1.0):
    """A polygon wound so that it faces away from the point `out` is measured from: out is a direction."""
    pts = [np.asarray(p, float) for p in pts]
    n = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
    if np.dot(n, out) < 0:
        pts = pts[::-1]
        if np.ndim(shade):
            shade = list(shade)[::-1]
    ship.poly(cell, pts, shade=shade)


def loft(ship, cell, rings, top=True, bottom=False, cells=None, shade=1.0, top_cell=None):
    """Flat faces between successive rings of equally many points, rings running upward (or forward). cells maps
    (band, side) to another cell. Winding is taken from the ring order, so concave-free shapes of any axis work."""
    rings = [np.asarray(r, float) for r in rings]
    n = len(rings[0])
    axis = rings[-1].mean(0) - rings[0].mean(0)
    r0 = rings[0]
    turn = sum((np.cross(r0[i], r0[(i + 1) % n]) for i in range(n)), np.zeros(3))
    flip = np.dot(turn, axis) < 0
    cells = cells or {}
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            q = [rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]]
            s = [shade * .86, shade * .86, shade, shade] if k == 0 else [shade] * 4
            if flip:
                q, s = q[::-1], s[::-1]
            name = cells.get((k, i), cell)
            # two triangles, so a twisted quad still shades flat
            for tri in ((0, 1, 2), (0, 2, 3)):
                ship.poly(name, [q[t] for t in tri], shade=[s[t] for t in tri])
    if top:
        r = rings[-1] if not flip else rings[-1][::-1]
        ship.poly(top_cell or cell, r, shade=shade)
    if bottom:
        r = rings[0][::-1] if not flip else rings[0]
        ship.poly(cell, r, shade=shade * .7)


def ring_at(outline, y):
    """An (x, z) outline at height y; y may be a function of (x, z)."""
    return [V(x, y(x, z) if callable(y) else y, z) for x, z in outline]


def mirrored(half):
    """A closed (x, z) outline from its +X side given from the back to the front."""
    return [(x, z) for x, z in half] + [(-x, z) for x, z in half[::-1]]


def across(ship, cell, profile, x0, x1, shade=1.0, caps=True):
    """A convex (z, y) side profile extruded across from x0 to x1."""
    loft(ship, cell, [[V(x0, y, z) for z, y in profile], [V(x1, y, z) for z, y in profile]], top=caps, bottom=caps,
         shade=shade)


def bolt(ship, at, normal, r=0.006, cell="paint"):
    """A four-sided rivet head standing on a surface."""
    at, n = np.asarray(at, float), unit(np.asarray(normal, float))
    a = unit(np.cross(n, V(0, 0, 1) if abs(n[2]) < .9 else V(1, 0, 0)))
    b = np.cross(n, a)
    base = [at + a * r, at + b * r, at - a * r, at - b * r]
    tip = at + n * r * .9
    for i in range(4):
        ship.poly(cell, [base[i], base[(i + 1) % 4], tip], shade=[.7, .7, 1.0])


def bolts(ship, a, b, count, normal, r=0.006, cell="paint"):
    a, b = np.asarray(a, float), np.asarray(b, float)
    for i in range(count):
        bolt(ship, a + (b - a) * ((i + .5) / count), normal, r, cell)


def on_quad(q, u, v, out=0.0):
    """A point of a wall quad [low a, low b, high b, high a]."""
    a, b, c, d = (np.asarray(p, float) for p in q)
    low, high = a + (b - a) * u, d + (c - d) * u
    n = unit(np.cross(b - a, d - a))
    return low + (high - low) * v + n * out


def panel(ship, cell, quad, u0, u1, v0, v1, out=0.004, facing=None, rivets=0, edge=None):
    """A raised plate on a wall quad. facing is a rough outward direction."""
    a, b, c, d = (np.asarray(p, float) for p in quad)
    n = unit(np.cross(b - a, d - a))
    if facing is not None and np.dot(n, facing) < 0:
        n = -n

    def at(u, v, o):
        low, high = a + (b - a) * u, d + (c - d) * u
        return low + (high - low) * v + n * o

    top = [at(u0, v0, out), at(u1, v0, out), at(u1, v1, out), at(u0, v1, out)]
    flat(ship, cell, top, n)
    base = [at(u0, v0, 0), at(u1, v0, 0), at(u1, v1, 0), at(u0, v1, 0)]
    mid = sum(top) / 4
    for i in range(4):
        j = (i + 1) % 4
        flat(ship, edge or cell, [base[i], base[j], top[j], top[i]], (top[i] + top[j]) / 2 - mid, shade=.8)
    if rivets:
        for u in np.linspace(u0, u1, rivets):
            for v in (v0, v1):
                bolt(ship, at(u + (u0 + u1 - 2 * u) * .07, v + (v0 + v1 - 2 * v) * .14, out), n, .0045)


def box(ship, cell, centre, size, yaw=0.0, pitch=0.0, shade=1.0):
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    ax = V(cy, 0, -sy)
    az = V(sy * cp, sp, cy * cp)
    ay = np.cross(az, ax)
    ship.box(cell, centre, size, axes=[ax, ay, az], shade=shade)


def cyl(ship, cell, a, b, r, sides=10, caps=(True, True), r2=None):
    """A round bar, both ends closed and facing out."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    p = unit(np.cross(V(0, 1, 0) if abs(d[1]) < .95 else V(1, 0, 0), d))
    q = np.cross(d, p)
    r2 = r if r2 is None else r2
    ra = [a + (p * math.cos(TAU * k / sides) + q * math.sin(TAU * k / sides)) * r for k in range(sides)]
    rb = [b + (p * math.cos(TAU * k / sides) + q * math.sin(TAU * k / sides)) * r2 for k in range(sides)]
    for k in range(sides):
        m = (k + 1) % sides
        flat(ship, cell, [ra[k], ra[m], rb[m], rb[k]], (ra[k] + ra[m]) / 2 - a)
    if caps[0]:
        flat(ship, cell, ra, -d)
    if caps[1]:
        flat(ship, cell, rb, d)


# ---------------------------------------------------------------------- running gear
def wheel(ship, name, x, y, z, r, width, side, tyre="iron", face="steel", hub="yellow", sides=14, teeth=0,
          lugs=0, holes=0):
    """A wheel on its own node, its face outward (side +1 = +X)."""
    ship.part(name, pivot=(x, y, z))
    s = side
    c = V(x, y, z)
    X = V(s, 0, 0)
    outer = c + X * width / 2
    inner = c - X * width / 2

    def circle(at, rr, off=0.0, n=sides):
        return [at + V(0, math.sin(TAU * k / n + off) * rr, math.cos(TAU * k / n + off) * rr) for k in range(n)]

    if teeth:
        body = r * .84
        cyl(ship, face, inner, outer, body, sides, (True, False))
        for k in range(teeth):
            a = TAU * k / teeth
            d, t = V(0, math.sin(a), math.cos(a)), V(0, math.cos(a), -math.sin(a))
            tip = [c + X * width * .30 + d * body * .96 + t * r * .13, c + X * width * .30 + d * r * 1.08 + t * r * .06,
                   c + X * width * .30 + d * r * 1.08 - t * r * .06, c + X * width * .30 + d * body * .96 - t * r * .13]
            back = [p - X * width * .25 for p in tip]
            flat(ship, face, tip, X)
            flat(ship, face, back, -X)
            for i in range(4):
                j = (i + 1) % 4
                flat(ship, face, [tip[i], tip[j], back[j], back[i]], (tip[i] + tip[j]) / 2 - (c + X * width * .2))
        flat(ship, face, circle(outer, body), X)
        flat(ship, tyre, circle(outer + X * .0015, body * .62), X)
        cyl(ship, face, outer, outer + X * .008, body * .45, 10, (False, True))
    else:
        cyl(ship, tyre, inner, outer, r, sides, (True, False))
        a, b = circle(outer, r), circle(outer + X * .004, r * .74)
        for k in range(sides):
            m = (k + 1) % sides
            flat(ship, tyre, [a[k], a[m], b[m], b[k]], X)
        cyl(ship, face, outer - X * .002, outer + X * .006, r * .72, sides, (False, True))
    cyl(ship, hub, outer + X * .004, outer + X * .020, r * .30, 8, (False, True))
    cyl(ship, "gun", outer + X * .019, outer + X * .026, r * .11, 6, (False, True))
    for k in range(lugs):
        a = TAU * k / lugs + .3
        bolt(ship, outer + X * .007 + V(0, math.sin(a), math.cos(a)) * r * .5, X, r * .085, hub)
    for k in range(holes):
        a = TAU * k / holes
        p = outer + X * .0075 + V(0, math.sin(a), math.cos(a)) * r * .52
        flat(ship, "dark", [p + V(0, math.sin(t), math.cos(t)) * r * .10 for t in (TAU * i / 6 for i in range(6))], X)
    ship.part("hull")


def _loop(circles, step):
    """Points (z, y) and outward normals along a belt round circles [(z, y, r)] given counter-clockwise in (z, y)."""
    n = len(circles)
    tangents = []
    for i in range(n):
        z0, y0, r0 = circles[i]
        z1, y1, r1 = circles[(i + 1) % n]
        d = math.hypot(z1 - z0, y1 - y0)
        a = math.atan2(y1 - y0, z1 - z0) - math.acos(np.clip((r0 - r1) / d, -1, 1))
        tangents.append(a)
    path = []
    for i in range(n):
        z, y, r = circles[i]
        a0, a1 = tangents[i - 1], tangents[i]
        span = (a1 - a0) % TAU
        steps = max(int(span * r / step), 1)
        for k in range(steps + 1):
            a = a0 + span * k / steps
            path.append(np.array((z + math.cos(a) * r, y + math.sin(a) * r)))
        zn, yn, rn = circles[(i + 1) % n]
        p0 = path[-1]
        p1 = np.array((zn + math.cos(a1) * rn, yn + math.sin(a1) * rn))
        count = int(np.linalg.norm(p1 - p0) / step)
        for k in range(1, count):
            path.append(p0 + (p1 - p0) * k / count)
    # even spacing
    pts = np.array(path + [path[0]])
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    run = np.concatenate([[0], np.cumsum(seg)])
    count = int(round(run[-1] / step))
    at = np.linspace(0, run[-1], count, endpoint=False)
    out = np.stack([np.interp(at, run, pts[:, i]) for i in range(2)], 1)
    return out


def track(ship, name, x, width, circles, thick=0.018, step=0.034, cell="iron", tread="dark"):
    """A belt of links round the wheels, on its own node. circles are (z, y, r) counter-clockwise: bottom run first,
    rear to front."""
    ship.part(name, pivot=(x, float(np.mean([c[1] for c in circles])), float(np.mean([c[0] for c in circles]))))
    pts = _loop(circles, step)
    n = len(pts)
    normals = []
    for i in range(n):
        d = pts[(i + 1) % n] - pts[i - 1]
        normals.append(np.array((d[1], -d[0])) / np.linalg.norm(d))

    def p(i, side, out):
        q = pts[i % n] + normals[i % n] * out
        return V(x + side * width / 2, q[1], q[0])

    for i in range(n):
        j = i + 1
        o = V(0, normals[i][1], normals[i][0])
        flat(ship, cell, [p(i, -1, thick * .6), p(i, 1, thick * .6), p(j, 1, thick * .6), p(j, -1, thick * .6)], o)
        flat(ship, tread, [p(i, -1, 0), p(i, 1, 0), p(j, 1, 0), p(j, -1, 0)], -o, shade=.8)
        for s in (1, -1):
            flat(ship, cell, [p(i, s, 0), p(j, s, 0), p(j, s, thick * .6), p(i, s, thick * .6)], V(s, 0, 0), shade=.9)
        # the raised shoe of each link
        a = p(i, -1, thick * .6) * .8 + p(j, -1, thick * .6) * .2
        b = p(i, 1, thick * .6) * .8 + p(j, 1, thick * .6) * .2
        c = p(i, 1, thick * .6) * .3 + p(j, 1, thick * .6) * .7
        d = p(i, -1, thick * .6) * .3 + p(j, -1, thick * .6) * .7
        top = [q + o * thick * .45 for q in (a, b, c, d)]
        flat(ship, cell, top, o, shade=1.12)
        mid = sum(top) / 4
        for k in range(4):
            m = (k + 1) % 4
            low = [a, b, c, d]
            flat(ship, tread, [low[k], low[m], top[m], top[k]], (top[k] + top[m]) / 2 - mid)
    ship.part("hull")


def gun(ship, root, direction, sections, sides=10, bore=None):
    """A barrel from root: sections are (cell, start, end, radius) along its axis. Returns the tip."""
    root, d = np.asarray(root, float), unit(np.asarray(direction, float))
    end = 0.0
    for cell, a, b, r in sections:
        cyl(ship, cell, root + d * a, root + d * b, r, sides)
        end = max(end, b)
    tip = root + d * end
    if bore:
        p = unit(np.cross(V(0, 1, 0), d))
        q = np.cross(d, p)
        flat(ship, "dark", [tip + d * .0015 + (p * math.cos(TAU * k / sides) + q * math.sin(TAU * k / sides)) * bore
                            for k in range(sides)], d)
    return tip


# ---------------------------------------------------------------------- writing
def write(ship: Ship, name: str, parents: dict[str, str] | None = None) -> int:
    """Write the GLB, then hang each node of `parents` (child: parent) under its parent."""
    path = output(name)
    count = ship.write(path)
    if parents:
        nest(path, parents)
    return count


def nest(path: Path, parents: dict[str, str]):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    rest = data[20 + size:]
    nodes = doc["nodes"]
    index = {n["name"]: i for i, n in enumerate(nodes)}
    origin = {n: np.array(nodes[i]["translation"]) for n, i in index.items()}
    top = doc["scenes"][0]["nodes"]
    for child, parent in parents.items():
        c, p = index[child], index[parent]
        nodes[c]["translation"] = [float(v) for v in origin[child] - origin[parent]]
        nodes[p].setdefault("children", []).append(c)
        top.remove(c)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    head = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(body) + len(rest)) + struct.pack("<I4s", len(body), b"JSON")
    path.write_bytes(head + body + rest)


# ---------------------------------------------------------------------- panels that read apart
# Vertex shade is linear light, so a seam has to go far down to look dark: these are the tones from the edge inward.
EDGE, NEAR = .10, .42


def _inset(pts, normal, d):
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


def plate(ship, cell, pts, out, width=.016, lift=.004, seam=.0045, rivets=0.0, rivet=.0062, edge=EDGE, shade=1.0,
          rivet_cell=None):
    """One armour panel over a convex outline: dark at its edge, lightening inward, its face a little proud so the edge
    catches the light. rivets is their spacing along the border (0 for none). out is a rough outward direction."""
    pts = [np.asarray(p, float) for p in pts]
    # drop repeated corners
    pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
    if len(pts) < 3:
        return
    normal = unit(sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3)))
    if np.dot(normal, out) < 0:
        pts, normal = pts[::-1], -normal
    mid = sum(pts) / len(pts)
    reach = min(np.linalg.norm(np.cross(pts[(i + 1) % len(pts)] - pts[i], mid - pts[i]))
                / max(np.linalg.norm(pts[(i + 1) % len(pts)] - pts[i]), 1e-9) for i in range(len(pts)))
    k = min(1.0, reach * .7 / width)
    across_u = unit(pts[1] - pts[0])
    across_v = np.cross(normal, across_u)

    def paint(corners, tones_):
        # one mapping for the whole plate, or each triangle would sample its own patch of paint
        uvs = [(.5 + np.dot(p - mid, across_u) * 1.6, .5 + np.dot(p - mid, across_v) * 1.6) for p in corners]
        ship.poly(cell, corners, uvs=uvs, shade=tones_)

    rings = [pts,
             [p + normal * lift * .75 for p in _inset(pts, normal, seam * k)],
             [p + normal * lift for p in _inset(pts, normal, width * k)]]
    tones = [edge * shade, NEAR * shade, shade]
    for r in range(2):
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            q = [rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]]
            s = [tones[r], tones[r], tones[r + 1], tones[r + 1]]
            for tri in ((0, 1, 2), (0, 2, 3)):
                paint([q[t] for t in tri], [s[t] for t in tri])
    for i in range(1, len(pts) - 1):
        paint([rings[2][0], rings[2][i], rings[2][i + 1]], shade)
    if rivets:
        line = [p + normal * lift for p in _inset(pts, normal, (width + rivet * .6) * k)]
        for i in range(len(line)):
            a, b = line[i], line[(i + 1) % len(line)]
            count = max(int(np.linalg.norm(b - a) / rivets), 1)
            for c in range(count):
                stud(ship, a + (b - a) * (c / count), normal, rivet, rivet_cell or cell)


def stud(ship, at, normal, r=.0062, cell="paint"):
    """A round rivet head: six faces shaded as a dome, its foot darkened so it stands out from the plate."""
    at, n = np.asarray(at, float), unit(np.asarray(normal, float))
    a = unit(np.cross(n, V(0, 0, 1) if abs(n[2]) < .9 else V(1, 0, 0)))
    b = np.cross(n, a)
    ring = [a * math.cos(TAU * k / 6) + b * math.sin(TAU * k / 6) for k in range(6)]
    pts, ns, sh = [at + n * r * .6], [n], [1.0]
    for d in ring:
        pts.append(at + d * r)
        ns.append(unit(d + n * .55))
        sh.append(.38)
    tris = [(0, 1 + k, 1 + (k + 1) % 6) for k in range(6)]
    uvs = np.full((7, 2), .5)
    ship._emit(cell, np.array(pts), np.array(ns), shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), np.array(sh), tris)


def split(quad, u0, u1, v0, v1):
    """The part of a wall quad [low a, low b, high b, high a] between u0..u1 and v0..v1."""
    a, b, c, d = (np.asarray(p, float) for p in quad)

    def at(u, v):
        low, high = a + (b - a) * u, d + (c - d) * u
        return low + (high - low) * v

    return [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]


def shell(ship, cell, rings, top=True, cells=None, top_cell=None, centre=None, **kw):
    """loft() with every face its own panel. cells maps (band, side) to another cell; a side mapped to None is left open."""
    rings = [np.asarray(r, float) for r in rings]
    n = len(rings[0])
    centre = np.concatenate(rings).mean(0) if centre is None else np.asarray(centre, float)
    cells = cells or {}
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            name = cells.get((k, i), cell)
            if name is None:
                continue
            q = [rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]]
            plate(ship, name, q, sum(q) / 4 - centre, **kw)
    if top:
        plate(ship, top_cell or cell, list(rings[-1]), V(0, 1, 0), **kw)


def curved(ship, cell, f, u, v, centre, nu=8, nv=8, width=.015, seam=.0045, lift=.0, edge=EDGE, edges=(1, 1, 1, 1),
           rivets=0.0, rivet=.0062):
    """A smooth curved panel of the surface f(u, v) over u=(u0, u1), v=(v0, v1), darkening toward its four edges and
    shaded with the surface's own normals. centre is a point inside, to tell outward. edges turns the seam on or off along
    u0, u1, v0, v1; rivets is their spacing along the seamed edges."""
    centre = np.asarray(centre, float)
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
        if np.dot(n, f(a, b) - centre) < 0:
            n = -n
        return n

    pts, ns, sh, uvs = [], [], [], []
    for j, (tv, b) in enumerate(zip(vs, sv)):
        for i, (tu, a) in enumerate(zip(us, su)):
            x, y = u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv
            # a little inside the range for the normal, so a pole or a crease does not spoil it
            n = normal(u0 + (u1 - u0) * min(max(tu, .01), .99), v0 + (v1 - v0) * min(max(tv, .01), .99))
            proud = 0 if i in (0, len(us) - 1) or j in (0, len(vs) - 1) else lift
            pts.append(f(x, y) + n * proud)
            ns.append(n)
            sh.append(min(a, b))
            uvs.append((tu, tv))
    pts, ns, sh, uvs = map(np.array, (pts, ns, sh, uvs))
    cols = len(us)
    tris = []
    for j in range(len(vs) - 1):
        for i in range(cols - 1):
            a = j * cols + i
            for t in ((a, a + 1, a + cols + 1), (a, a + cols + 1, a + cols)):
                q = pts[list(t)]
                face = np.cross(q[1] - q[0], q[2] - q[0])
                if np.linalg.norm(face) < 1e-9:
                    continue
                tris.append(t if np.dot(face, ns[list(t)].sum(0)) > 0 else t[::-1])
    if tris:
        ship._emit(cell, pts, ns, shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), sh, tris)
    if not rivets:
        return
    iu, iv = min((width + rivet) / lu, .4), min((width + rivet) / lv, .4)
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
            tu, tv = line[int((c + .5) / count * (len(line) - 1))]
            a, b = u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv
            n = normal(a, b)
            stud(ship, f(a, b) + n * (lift - .001), n, rivet, cell)


def block(ship, cell, centre, size, yaw=0.0, pitch=0.0, rivets=0.0, width=.010, lift=.003, bottom=False, top=None):
    """box() with every face its own panel."""
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    ax = V(cy, 0, -sy)
    az = V(sy * cp, sp, cy * cp)
    ay = np.cross(az, ax)
    c = np.asarray(centre, float)
    h = [ax * size[0] / 2, ay * size[1] / 2, az * size[2] / 2]
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (1, -1):
            if i == 1 and s < 0 and not bottom:
                continue
            m = c + h[i] * s
            q = [m - h[j] - h[k], m + h[j] - h[k], m + h[j] + h[k], m - h[j] + h[k]]
            plate(ship, top if top and i == 1 else cell, q, h[i] * s, width=width, lift=lift, rivets=rivets,
                  rivet=.0055)


def across_p(ship, cell, profile, x0, x1, nx=1, ends=True, skip=(), **kw):
    """across() with every face its own panel; the long faces split into nx panels side by side. skip leaves out faces
    (by the index of the profile edge they rise from)."""
    a = [V(x0, y, z) for z, y in profile]
    b = [V(x1, y, z) for z, y in profile]
    centre = (sum(a) + sum(b)) / (len(a) + len(b))
    for i in range(len(profile)):
        j = (i + 1) % len(profile)
        if i in skip:
            continue
        for k in range(nx):
            q = [a[i] + (b[i] - a[i]) * (k / nx), a[i] + (b[i] - a[i]) * ((k + 1) / nx),
                 a[j] + (b[j] - a[j]) * ((k + 1) / nx), a[j] + (b[j] - a[j]) * (k / nx)]
            plate(ship, cell, q, sum(q) / 4 - centre, **kw)
    if ends:
        plate(ship, cell, a, a[0] - b[0], **kw)
        plate(ship, cell, b, b[0] - a[0], **kw)


# ---------------------------------------------------------------------- round things, smooth shaded
def lathe(ship, cell, origin, axis, profile, sides=20, shades=None, caps=(True, True)):
    """A solid of revolution about origin + axis*s: profile is [(s, radius)]. Smooth round the axis, a crease at each
    profile point."""
    origin, d = np.asarray(origin, float), unit(np.asarray(axis, float))
    p = unit(np.cross(V(0, 1, 0) if abs(d[1]) < .95 else V(1, 0, 0), d))
    q = np.cross(d, p)
    ring = [p * math.cos(TAU * k / sides) + q * math.sin(TAU * k / sides) for k in range(sides + 1)]
    shades = [1.0] * len(profile) if shades is None else shades
    for i in range(len(profile) - 1):
        (s0, r0), (s1, r1) = profile[i], profile[i + 1]
        if abs(s1 - s0) < 1e-7 and abs(r1 - r0) < 1e-7:
            continue
        slope = unit(V(s1 - s0, r0 - r1, 0))  # (radial, axial) of the outward normal
        pts, ns, sh, uvs = [], [], [], []
        for j, (s, r, tone) in enumerate(((s0, r0, shades[i]), (s1, r1, shades[i + 1]))):
            for k in range(sides + 1):
                pts.append(origin + d * s + ring[k] * r)
                ns.append(unit(ring[k] * slope[0] + d * slope[1]))
                sh.append(tone)
                uvs.append((k / sides * .9, .2 + .6 * j))
        tris = []
        row = sides + 1
        for k in range(sides):
            for t in ((k, k + 1, row + k + 1), (k, row + k + 1, row + k)):
                v = [pts[x] for x in t]
                face = np.cross(v[1] - v[0], v[2] - v[0])
                if np.linalg.norm(face) < 1e-10:
                    continue
                tris.append(t if np.dot(face, sum(ns[x] for x in t)) > 0 else t[::-1])
        uvs = np.array(uvs)
        if tris:
            ship._emit(cell, np.array(pts), np.array(ns), shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), np.array(sh), tris)
    for on, (s, r), away, tone in ((caps[0], profile[0], -d, shades[0]), (caps[1], profile[-1], d, shades[-1])):
        if on and r > 1e-4:
            flat(ship, cell, [origin + d * s + ring[k] * r for k in range(sides)], away, shade=tone)


def round_bar(ship, cell, a, b, r, sides=16, r2=None, caps=(True, True)):
    a, b = np.asarray(a, float), np.asarray(b, float)
    lathe(ship, cell, a, b - a, [(0, r), (np.linalg.norm(b - a), r if r2 is None else r2)], sides, caps=caps)


def barrel(ship, root, direction, sections, sides=20, bore=None, chamfer=.0035):
    """gun() made round: sections are (cell, start, end, radius) or (cell, start, end, radius, end radius). Every section's
    ends are chamfered and shaded down, so collars read apart. Returns the tip."""
    root, d = np.asarray(root, float), unit(np.asarray(direction, float))
    end = 0.0
    for section in sections:
        cell, a, b, r = section[:4]
        r2 = section[4] if len(section) > 4 else r
        c = min(chamfer, (b - a) / 4)
        lathe(ship, cell, root, d, [(a, r - c), (a + c, r), (b - c, r2), (b, r2 - c)], sides,
              shades=[.35, 1.0, 1.0, .35])
        end = max(end, b)
    tip = root + d * end
    if bore:
        lathe(ship, "dark", root, d, [(end + .0012, bore), (end + .0016, .0005)], sides, shades=[.5, .5],
              caps=(False, False))
    return tip


def torus(ship, cell, centre, axis, r, tube_r, around=24, sides=8, a0=0.0, a1=TAU, shade=None):
    """A smooth ring about axis. shade(angle) may tone it."""
    centre, d = np.asarray(centre, float), unit(np.asarray(axis, float))
    p = unit(np.cross(V(0, 1, 0) if abs(d[1]) < .95 else V(1, 0, 0), d))
    q = np.cross(d, p)
    pts, ns, sh, uvs = [], [], [], []
    for i in range(around + 1):
        t = a0 + (a1 - a0) * i / around
        out = p * math.cos(t) + q * math.sin(t)
        for k in range(sides + 1):
            w = TAU * k / sides
            n = out * math.cos(w) + d * math.sin(w)
            pts.append(centre + out * r + n * tube_r)
            ns.append(n)
            sh.append(1.0 if shade is None else shade(t))
            uvs.append((i / around * .9, k / sides * .9))
    row = sides + 1
    tris = []
    for i in range(around):
        for k in range(sides):
            a = i * row + k
            for t in ((a, a + row, a + row + 1), (a, a + row + 1, a + 1)):
                v = [pts[x] for x in t]
                face = np.cross(v[1] - v[0], v[2] - v[0])
                tris.append(t if np.dot(face, sum(ns[x] for x in t)) > 0 else t[::-1])
    uvs = np.array(uvs)
    ship._emit(cell, np.array(pts), np.array(ns), shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), np.array(sh), tris)
