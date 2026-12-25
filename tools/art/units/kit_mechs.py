"""Walking machine pieces on top of kit_tanks: chamfered limb blocks, joint drums, pistons, hoses, vents and squads.

Importing this adds "brown" and "tan" cells to the atlas (in this process only). +Z is the front, +X the machine's left.
"""
from __future__ import annotations

import json
import math
import struct

import numpy as np

import kit_tanks
import panel_plates
import shipkit
from kit_tanks import (Ship, V, barrel, block, bolt, box, curved, flat, lathe, plate, round_bar, stud, torus,  # noqa: F401
                       unit)
from panel_plates import basis, rot, section  # noqa: F401

for _old, _new, _colour in (("rope", "brown", (156, 100, 56)), ("bluecloth", "tan", (182, 164, 150))):
    _cx, _cy = shipkit.CELLS.pop(_old)[:2]
    shipkit.CELLS[_new] = (_cx, _cy, _colour, "metal")
shipkit.MATERIAL_OF.pop("bluecloth", None)

TAU = math.tau
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)


def v3(p):
    return np.asarray(p, float)


def face(ship, cell, pts, out, **kw):
    """panel_plates.face() over kit_tanks' plate."""
    panel_plates.face(ship, cell, pts, out, plate=plate, **kw)


FULL_FACE = face


def small_faces(limit=.004, edge=.30):
    """For squads, whose figures are a few pixels a panel: faces under `limit` square units become a fan dark at its
    corners, at under half the triangles."""
    def fan(ship, cell, pts, out, **kw):
        pts = [v3(p) for p in pts]
        pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
        if len(pts) < 3:
            return
        normal = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
        if np.linalg.norm(normal) / 2 > limit:
            FULL_FACE(ship, cell, pts, out, **kw)
            return
        if np.dot(normal, out) < 0:
            pts, normal = pts[::-1], -normal
        mid = sum(pts) / len(pts) + unit(normal) * .002
        for i in range(len(pts)):
            flat(ship, cell, [pts[i], pts[(i + 1) % len(pts)], mid], normal, shade=[edge, edge, 1.0])

    globals()["face"] = fan


def skin(ship, cell, rings, ends=(True, True), cells=None, **kw):
    """panel_plates.skin() through this module's face(), which small_faces() may replace."""
    panel_plates.skin(ship, cell, rings, ends, cells, face=face, **kw)


def chunk(ship, cell, a, b, size, size_b=None, side=(1, 0, 0), ch=.3, bevel=False, taper=.16, **kw):
    panel_plates.chunk(ship, cell, a, b, size, size_b, side, ch, bevel, taper, skin=skin, **kw)


def slab(ship, cell, centre, size, yaw=0.0, pitch=0.0, roll=0.0, ch=.25, **kw):
    panel_plates.slab(ship, cell, centre, size, yaw, pitch, roll, ch, chunk=chunk, **kw)


def drum(ship, centre, axis, r, half, body="gun", rim="yellow", hub="steel", sides=12, faces=(1, -1), pin=True):
    """A joint: a round housing along axis with a coloured rim and a hub on its faces."""
    c, d = v3(centre), unit(v3(axis))
    lathe(ship, body, c, d, [(-half, r * .80), (-half * .72, r), (-half * .12, r), (-half * .08, r * .90),
                             (half * .08, r * .90), (half * .12, r), (half * .72, r), (half, r * .80)], sides,
          shades=[.5, 1, .9, .35, .35, .9, 1, .5])
    for s in faces:
        a = d * s
        lathe(ship, rim, c, a, [(half - .002, r * .80), (half + .006, r * .74), (half + .007, r * .52),
                                (half + .001, r * .50)], sides, shades=[.45, 1, 1, .4], caps=(False, False))
        lathe(ship, body, c, a, [(half - .001, r * .52), (half + .003, r * .48)], sides, shades=[.4, .8])
        if pin:
            lathe(ship, hub, c, a, [(half + .002, r * .32), (half + .011, r * .28), (half + .013, r * .10)], 12,
                  shades=[.5, 1, .8])
            box_at = c + a * (half + .0135)
            u, w = basis(a)
            ship.box("dark", box_at, (r * .42, r * .09, .003), axes=[u, w, a])


def joint(ship, centre, axis, r, half, body="gun", rim="yellow", hub="steel", sides=14, faces=(1, -1)):
    """drum() at a third of the triangles, for figures with many small joints."""
    c, d = v3(centre), unit(v3(axis))
    lathe(ship, body, c, d, [(-half, r * .80), (-half * .66, r), (half * .66, r), (half, r * .80)], sides,
          shades=[.45, 1, 1, .45])
    for s in faces:
        a = d * s
        lathe(ship, rim, c, a, [(half - .001, r * .72), (half + .006, r * .62), (half + .004, r * .42)], sides,
              shades=[.4, 1, .45], caps=(False, False))
        lathe(ship, hub, c, a, [(half + .002, r * .42), (half + .009, r * .30), (half + .010, r * .06)], 8,
              shades=[.5, 1, .8], caps=(False, False))


def band(ship, cell, a, b, r, sides=16, chamfer=.003):
    """A collar round a rod."""
    barrel(ship, a, v3(b) - v3(a), [(cell, 0, float(np.linalg.norm(v3(b) - v3(a))), r)], sides, chamfer=chamfer)


def piston(ship, a, b, r, sleeve="gun", rod="steel", split=.55, sides=10):
    a, b = v3(a), v3(b)
    d = b - a
    n = float(np.linalg.norm(d))
    barrel(ship, a, d, [(sleeve, 0, n * split, r), (rod, n * split - .004, n, r * .55)], sides)
    lathe(ship, "yellow", a, d, [(n * split - .012, r * 1.02), (n * split - .008, r * 1.16),
                                 (n * split + .002, r * 1.16), (n * split + .005, r * .8)], sides,
          shades=[.45, 1, 1, .5], caps=(False, False))


def rod(ship, cell, a, b, r, sides=8):
    a, b = v3(a), v3(b)
    barrel(ship, a, b - a, [(cell, 0, float(np.linalg.norm(b - a)), r)], sides)


def hose(ship, cell, points, r, sides=8, steps=6, ribs=0, rib_cell="iron"):
    """A round smooth cable through points (Catmull-Rom)."""
    p = [v3(q) for q in points]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    path = []
    for i in range(1, len(p) - 2):
        for k in range(steps):
            t = k / steps
            a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
            path.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    path.append(p[-2])
    pts, ns, sh, uvs = [], [], [], []
    last = None
    for i, q in enumerate(path):
        d = unit(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
        u, w = basis(d, X if last is None else last)
        last = u
        for k in range(sides + 1):
            n = u * math.cos(TAU * k / sides) + w * math.sin(TAU * k / sides)
            pts.append(q + n * r)
            ns.append(n)
            sh.append(.62 if ribs and i % 2 else 1.0)
            uvs.append((k / sides * .9, (i % 8) / 9))
    row = sides + 1
    tris = []
    for i in range(len(path) - 1):
        for k in range(sides):
            a = i * row + k
            for t in ((a, a + 1, a + row + 1), (a, a + row + 1, a + row)):
                q = [pts[x] for x in t]
                face = np.cross(q[1] - q[0], q[2] - q[0])
                tris.append(t if np.dot(face, sum(ns[x] for x in t)) > 0 else t[::-1])
    uvs = np.array(uvs)
    ship._emit(cell, np.array(pts), np.array(ns), shipkit.uv_of(cell, uvs[:, 0], uvs[:, 1]), np.array(sh), tris)
    for end, other in ((path[0], path[1]), (path[-1], path[-2])):
        lathe(ship, rib_cell, end, other - end, [(-.004, r * 1.35), (.012, r * 1.35)], sides, shades=[.6, 1])


def decal(ship, cell, centre, normal, up, w, h, t=.006, shade=1.0):
    """A small raised tab with a darkened foot."""
    n = unit(v3(normal))
    u_ = v3(up)
    v = unit(u_ - n * np.dot(u_, n))
    u = np.cross(v, n)
    c = v3(centre)
    base = [c + u * a * w / 2 + v * b * h / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    top = [p + n * t for p in base]
    flat(ship, cell, top, n, shade=shade)
    for i in range(4):
        j = (i + 1) % 4
        flat(ship, cell, [base[i], base[j], top[j], top[i]], (base[i] + base[j]) / 2 - c, shade=[.25, .25, .7, .7])


def vent(ship, centre, normal, up, w, h, slats, frame="light", slat="white", back="dark"):
    """A framed louvre on a face."""
    n = unit(v3(normal))
    u_ = v3(up)
    v = unit(u_ - n * np.dot(u_, n))
    u = np.cross(v, n)
    c = v3(centre)
    decal(ship, back, c, n, v, w, h, .003)
    for s in (1, -1):
        decal(ship, frame, c + u * s * (w / 2 - w * .07), n, v, w * .14, h, .012)
        decal(ship, frame, c + v * s * (h / 2 - h * .05), n, v, w, h * .10, .013)
    for i in range(slats):
        at = c + v * ((i + .5) / slats - .5) * h * .84
        step = h * .84 / slats
        q = [at + u * a * w * .40 + v * b + n * o for a, b, o in
             ((-1, -step * .36, .013), (1, -step * .36, .013), (1, step * .30, .005), (-1, step * .30, .005))]
        flat(ship, slat, q, n + v * .2)
        flat(ship, "iron", [q[0], q[1], q[1] - n * .009, q[0] - n * .009], -v)


def studs(ship, a, b, count, normal, r=.0055, cell="steel"):
    a, b = v3(a), v3(b)
    for i in range(count):
        stud(ship, a + (b - a) * ((i + .5) / count), normal, r, cell)


def disc(ship, cell, centre, normal, r, sides=14, lift=.004):
    """A round boss with a dark foot."""
    lathe(ship, cell, centre, normal, [(0, r), (lift, r * .92), (lift * 1.05, r * .6)], sides, shades=[.3, 1, 1])


def shift(ship, names, offset=(0, 0, 0), scale=(1, 1, 1)):
    """Scales then moves finished parts, pivots and markers with them."""
    o, k = v3(offset), v3(scale)
    for name in names:
        for store in ship.parts[name].values():
            store[0] = [p * k + o for p in store[0]]
            store[1] = [n / k / np.linalg.norm(n / k, axis=1, keepdims=True) for n in store[1]]
        if name in ship.pivots:
            ship.pivots[name] = ship.pivots[name] * k + o
        ship.markers[name] = [(m, at * k + o) for m, at in ship.markers.get(name, [])]


def squad_at(yaw_deg, right, away):
    """(x, z) on the ground for a place on the screen, as compare.py --yaw yaw_deg sees it: right and away from the camera."""
    a = math.radians(yaw_deg)
    return -math.sin(a) * right + math.cos(a) * away, math.cos(a) * right + math.sin(a) * away


def place(ship, figure, suffix, x, z, yaw=0.0):
    """Puts a figure built on its own Ship into `ship`, its parts named with suffix."""
    r = rot(yaw)
    move = V(x, 0, z)
    for name, materials in figure.parts.items():
        to = f"{name}{suffix}"
        for material, store in materials.items():
            mine = ship.parts.setdefault(to, {}).setdefault(material, [[], [], [], [], [], 0])
            for p, n, uv, shade, tris in zip(*store[:5]):
                mine[0].append(p @ r.T + move)
                mine[1].append(n @ r.T)
                mine[2].append(uv)
                mine[3].append(shade)
                mine[4].append(tris - tris.min() + mine[5])
                mine[5] += len(p)
                ship.count += len(tris)
        if name in figure.pivots:
            ship.pivots[to] = r @ figure.pivots[name] + move
    for name, markers in figure.markers.items():
        ship.markers.setdefault(f"{name}{suffix}", []).extend((m, r @ at + move) for m, at in markers)


def write(ship, name, parents=None, glow=None):
    """kit_tanks.write; glow recolours the lantern material's light."""
    count = kit_tanks.write(ship, name, parents)
    if glow:
        path = shipkit.output(name)
        data = path.read_bytes()
        size = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20:20 + size])
        for m in doc["materials"]:
            if m["name"] == "lantern":
                m["emissiveFactor"] = list(glow)
        body = json.dumps(doc, separators=(",", ":")).encode()
        body += b" " * (-len(body) % 4)
        rest = data[20 + size:]
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(body) + len(rest))
                         + struct.pack("<I4s", len(body), b"JSON") + body + rest)
    print(f"{name}: {count} triangles")
    return count
