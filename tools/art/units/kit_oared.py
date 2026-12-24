"""Fittings shared by the small oared and sailing ships, on top of shipkit: clinker strakes and open hulls, painted sails of
any four corners, oars, shields and deck cargo.  Same space as shipkit: +Y up, +Z the bow, +X port."""
import math

import numpy as np

from shipkit import V, billow, laced, uv_of, unit

UP = V(0, 1, 0)


# ---------------------------------------------------------------------- hulls
def strakes(ship, hull, rows, z0=None, z1=None, n=24, lap=0.005, sides=(1, -1)):
    """rows: (t0, t1, cell). Each plank stands proud at its lower edge and tucks under the next, as a clinker hull does."""
    zs = hull.stations(n, z0, z1)
    for t0, t1, cell in rows:
        for side in sides:
            pts = [[hull.point(z, t0, side, lap) for z in zs], [hull.point(z, t1, side, 0.0) for z in zs]]
            uvs = [[((z - hull.stern) / (hull.bow - hull.stern), t) for z in zs] for t in (t0, t1)]
            sh = [[(0.62 + 0.38 * min(t / 0.55, 1)) * k for _ in zs] for t, k in ((t0, 1.06), (t1, 0.86))]
            ship.grid(cell, pts, uvs, sh, flip=side > 0, smooth=False)


def inside(ship, hull, cell, t0, t1=1.0, thick=0.013, z0=None, z1=None, n=24, steps=4):
    """The inner face of an open hull."""
    zs = hull.stations(n, z0, z1)
    ts = np.linspace(t0, t1, steps + 1)
    for side in (1, -1):
        pts = [[V(side * max(hull.point(z, t, 1)[0] - thick, 0.0015), hull.point(z, t, 1)[1], z) for z in zs] for t in ts]
        uvs = [[(i / (len(zs) - 1), (t * 2.5) % 1.0001) for i in range(len(zs))] for t in ts]
        sh = [[0.6 + 0.35 * (t - t0) / max(t1 - t0, 1e-6) for _ in zs] for t in ts]
        ship.grid(cell, pts, uvs, sh, flip=side < 0)


def cap_rail(ship, hull, cell, t=1.0, thick=0.013, z0=None, z1=None, n=24, lift=0.002):
    """The flat top of the side, joining the outer and inner faces."""
    zs = hull.stations(n, z0, z1)
    for side in (1, -1):
        outer = [hull.point(z, t, side, 0.004) + V(0, lift, 0) for z in zs]
        inner = [V(side * max(hull.point(z, t, 1)[0] - thick, 0.0015), hull.point(z, t, 1)[1] + lift, z) for z in zs]
        uvs = [[(i / (len(zs) - 1), v) for i in range(len(zs))] for v in (0.1, 0.4)]
        ship.grid(cell, [outer, inner], uvs, flip=side < 0)


def half_at(hull, z, t):
    return float(hull.point(z, t, 1)[0])


def deck_height(hull, z, t):
    return float(hull.point(z, t, 1)[1])


# ---------------------------------------------------------------------- sails
def sail(ship, corners, belly, bands=None, nu=10, edges=None, rows=4, hem="rope", droop=0.0, pin=laced):
    """corners: top0, top1, bottom1, bottom0.  bands: list of (top(u), cell) from the foot upwards; the last top should
    give 1.  edges: extra u values where a painted stripe starts.  A column's cell may be chosen by passing cell as a
    function of u."""
    t0, t1, b1, b0 = (np.asarray(c, float) for c in corners)
    belly = np.asarray(belly, float)
    bands = bands or [(lambda u: 1.0, "sail")]
    sway = billow(belly, pin)

    def at(u, v):
        top, low = t0 + (t1 - t0) * u, b0 + (b1 - b0) * u
        swell = math.sin(math.pi * min(max(u * .96 + .02, 0), 1)) * math.sin(math.pi * min(v * .82 + .10, 1))
        return low + (top - low) * v + belly * swell + V(0, -droop * math.sin(math.pi * u) * (1 - v), 0)

    us = sorted(set([round(float(u), 5) for u in np.linspace(0, 1, nu + 1)] + list(edges or [])))

    def normal(u, v):
        v = min(v, .96)
        return unit(np.cross(at(min(u + .01, 1), v) - at(max(u - .01, 0), v), at(u, min(v + .01, 1)) - at(u, max(v - .01, 0))))

    for ua, ub in zip(us[:-1], us[1:]):
        low = lambda u: 0.0
        for top, cell in bands:
            name = cell((ua + ub) / 2) if callable(cell) else cell
            for j in range(rows):
                def corner(u, k, low=low, top=top):
                    a, b = min(max(low(u), 0), 1), min(max(top(u), 0), 1)
                    return (u, a + (max(b, a) - a) * k / rows)
                q = [corner(ua, j), corner(ub, j), corner(ub, j + 1), corner(ua, j + 1)]
                for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                    pts = [at(*p) for p in tri]
                    if np.linalg.norm(np.cross(pts[1] - pts[0], pts[2] - pts[0])) < 1e-8:
                        continue
                    ship._emit(name, np.array(pts), np.array([normal(*p) for p in tri]),
                               uv_of(name, np.array([p[0] for p in tri]), np.array([p[1] for p in tri])),
                               np.ones(3), [(0, 1, 2)], [sway(*p) for p in tri])
            low = top
    if hem:
        for edge in ([(0, v) for v in np.linspace(0, 1, 6)], [(1, v) for v in np.linspace(0, 1, 6)],
                     [(u, 0) for u in np.linspace(0, 1, 9)]):
            ship.tube(hem, [at(*p) for p in edge], .0022, 3, sway=[sway(*p) for p in edge])
    return at


def spar(ship, a, b, r, cell="mast", tips="gold", wraps=4, wrap_cell="rope"):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    ship.tube(cell, [a, (a + b) / 2, b], [r * .7, r, r * .7], 6, (True, True))
    if tips:
        for p, s in ((a, -1), (b, 1)):
            ship.tube(tips, [p - d * .012 * (s > 0), p + d * .012 * (s < 0)], r * 1.05, 6, (True, True))
    for k in range(wraps):
        p = a + (b - a) * ((k + .8) / (wraps + .6))
        ship.tube(wrap_cell, [p - d * .006, p + d * .006], r * 1.25, 6)


def pole(ship, x, z, foot, top, r, cell="mast", bands=(), band_cell="gold", tip="gold"):
    ship.tube(cell, [V(x, foot, z), V(x, (foot + top) / 2, z), V(x, top, z)], [r, r * .85, r * .6], 8, (False, True))
    for y in bands:
        ship.tube(band_cell, [V(x, y, z), V(x, y + .016, z)], r * 1.14, 8, (True, True))
    if tip:
        ship.tube(tip, [V(x, top - .006, z), V(x, top + .016, z)], r * .8, 6, (True, True))


def pennant(ship, at, direction, length, height, cell="sailred", name="flag"):
    at = np.asarray(at, float)
    d = unit(np.asarray(direction, float))
    side = unit(np.cross(d, UP))
    ship.part(name, pivot=at)
    pts = [at + d * length * u + side * math.sin(u * 5.5) * .010 + UP * (-.006 * u) for u in np.linspace(0, 1, 6)]
    heights = [height * (1 - u * .85) for u in np.linspace(0, 1, 6)]
    for i in range(5):
        q = [pts[i] - UP * heights[i] / 2, pts[i + 1] - UP * heights[i + 1] / 2,
             pts[i + 1] + UP * heights[i + 1] / 2, pts[i] + UP * heights[i] / 2]
        ship.poly(cell, q)
        ship.poly(cell, q[::-1])
    ship.part("hull")


def block(ship, at, r=.010, cell="wood"):
    at = np.asarray(at, float)
    ship.tube(cell, [at - UP * r, at, at + UP * r], [r * .55, r, r * .55], 6, (True, True))


# ---------------------------------------------------------------------- oars and shields
def oar(ship, root, tip, width=.022, shaft="mast", blade="blade", inboard=0.0, radius=.0048, grip=None):
    root, tip = np.asarray(root, float), np.asarray(tip, float)
    d = unit(tip - root)
    neck = root + (tip - root) * .72
    ship.tube(shaft, [root - d * inboard, neck], radius, 5, (True, False))
    across = unit(np.cross(d, UP)) if abs(d[1]) < .95 else V(1, 0, 0)
    thin = unit(np.cross(d, across))
    length = float(np.linalg.norm(tip - neck))
    outline = [(0, .25), (.28, .85), (.75, 1.0), (1.0, .7)]
    top = [neck + d * length * a + across * width / 2 * w + thin * .0035 for a, w in outline]
    bot = [neck + d * length * a - across * width / 2 * w + thin * .0035 for a, w in outline]
    face = top + bot[::-1]
    under = [p - thin * .007 for p in face]
    front = face if np.dot(np.cross(face[1] - face[0], face[2] - face[0]), thin) > 0 else face[::-1]
    back = [p - thin * .007 for p in front][::-1]
    ship.poly(blade, front)
    ship.poly(blade, back)
    for i in range(len(front)):
        a, b = front[i], front[(i + 1) % len(front)]
        ship.poly(blade, [b, a, a - thin * .007, b - thin * .007])
    if grip:
        ship.tube(grip, [tip - d * .004, tip + d * .012], radius * 1.3, 5, (True, True))


def shield(ship, centre, normal, r, face, rim="iron", boss="iron", ring=None, sides=12):
    centre, n = np.asarray(centre, float), unit(np.asarray(normal, float))
    a = unit(np.cross(UP, n))
    b = np.cross(n, a)

    def circle(radius, depth):
        return [centre + n * depth + (a * math.cos(t) + b * math.sin(t)) * radius
                for t in (math.tau * k / sides for k in range(sides))]

    def annulus(cell, r0, d0, r1, d1):
        lo, hi = circle(r0, d0), circle(r1, d1)
        for k in range(sides):
            m = (k + 1) % sides
            ship.poly(cell, [lo[k], lo[m], hi[m], hi[k]])

    annulus(rim, r, 0.0, r, .010)
    annulus(rim, r, .010, r * .80, .010)
    if ring:
        annulus(face, r * .80, .010, r * .58, .012)
        annulus(ring, r * .58, .012, r * .40, .012)
        annulus(face, r * .40, .012, r * .26, .012)
    else:
        annulus(face, r * .80, .010, r * .26, .012)
    annulus(boss, r * .26, .012, r * .18, .022)
    ship.poly(boss, circle(r * .18, .022))


# ---------------------------------------------------------------------- deck cargo
def barrel(ship, x, y, z, r, h, hoop="iron", lid="gold", sides=9):
    ship.tube("wood", [V(x, y, z), V(x, y + h * .5, z), V(x, y + h, z)], [r * .82, r, r * .82], sides)
    for f, k in ((.14, .90), (.74, .93)):
        ship.tube(hoop, [V(x, y + h * f, z), V(x, y + h * (f + .12), z)], r * k * 1.04, sides)
    ship.tube(lid, [V(x, y + h, z), V(x, y + h + .008, z)], r * .90, sides, (False, True))
    ship.tube("blade", [V(x, y + h + .008, z), V(x, y + h + .010, z)], r * .66, sides, (False, True))


def crate(ship, x, y, z, w, h, l, cell="wood", trim="mast", yaw=0.0):
    c, s = math.cos(yaw), math.sin(yaw)
    axes = [V(c, 0, -s), V(0, 1, 0), V(s, 0, c)]
    mid = V(x, y + h / 2, z)
    ship.box(cell, mid, (w, h, l), axes=axes)
    for k in (-.36, .36):
        ship.box(trim, mid + axes[2] * l * k, (w + .006, h + .006, l * .12), axes=axes)


def coil(ship, x, y, z, r, turns=3, thick=.0065):
    pts = []
    n = turns * 14
    for i in range(n + 1):
        a = math.tau * i / 14
        k = r * (1 - .55 * i / n)
        pts.append(V(x + math.cos(a) * k, y + thick * .8 + .004 * i / n, z + math.sin(a) * k))
    ship.tube("rope", pts, thick, 4, (True, True))


def scroll(ship, centre, r, width, cell="gold", turn=1, sweep=1.5):
    """A carved curl standing fore and aft (the y-z plane), as on a stem head.  turn +1 curls towards the bow."""
    centre = np.asarray(centre, float)
    pts, radii = [], []
    for i in range(17):
        f = i / 16
        a = math.pi - f * math.tau * sweep * .85
        k = r * (1 - f * .72)
        pts.append(centre + V(0, math.sin(a) * k, turn * math.cos(a) * k))
        radii.append(width * (1 - f * .45))
    ship.tube(cell, pts, radii, 6, (True, True))
    ship.tube(cell, [centre - V(width * 1.5, 0, 0), centre + V(width * 1.5, 0, 0)], r * .28, 8, (True, True))
