"""Shared pieces of the square riggers (and the other ships built beside them) on top of shipkit."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from shipkit import Hull, Ship, V, output, unit  # noqa: E402,F401

SECTION = [(0, .06), (.10, .52), (.28, .82), (.52, .97), (.70, 1.0), (1.0, .96)]


def repaint(cell, colour, pattern=None):
    """Recolour one atlas cell for this build only (the toolkit's page has no spare cells)."""
    cx, cy, _, old = shipkit.CELLS[cell]
    shipkit.CELLS[cell] = (cx, cy, colour, pattern or old)


# ---------------------------------------------------------------------------- hull

def hull_bands(ship, hull, bands, steps=None):
    """bands: (t0, t1, cell) from the keel up."""
    for t0, t1, cell in bands:
        hull.band(ship, cell, t0, t1, steps=max(1, round((t1 - t0) * 9)), shade=1.0 if cell == "blue" else None)


def transom(ship, hull, bands):
    for t0, t1, cell in bands:
        ts = [t0] + [t for t, _ in SECTION if t0 < t < t1] + [t1]
        hull.close_end(ship, cell, hull.stern, ts, -1)


def bulwark(ship, hull, cell="wood", drop=.07, n=22):
    for side in (1, -1):
        zs = hull.stations(n)
        pts = [[V(side * max(hull.point(z, t, 1)[0] - .008, 0), hull.point(z, t, 1)[1], z) for z in zs]
               for t in (1 - drop, 1.0)]
        ship.grid(cell, pts, [[(i / (n - 1), t) for i in range(n)] for t in (0, .4)], flip=side < 0)


def deck_y(hull, z, drop=.07):
    return hull.point(z, 1 - drop, 1)[1]


def stem_and_rudder(ship, hull, cell="wood"):
    b, s = hull.bow, hull.stern
    ship.tube(cell, [V(0, hull.keel(z), z) for z in (b - .16, b - .07, b - .02)] + [V(0, hull.sheer(b), b + .006)], .009, 4)
    top = hull.keel(s) + (hull.sheer(s) - hull.keel(s)) * .4
    ship.box("dark", (0, (top + .012) / 2, s - .016), (.014, top - .012, .034))


def head_rails(ship, hull, reach, cell="gold", levels=3, figure=True):
    """The curved rails that run from the bows out to a figurehead."""
    b = hull.bow
    tip = V(0, hull.sheer(b) - .012, b + reach)
    for side in (1, -1):
        for i in range(levels):
            t = 1.0 - i * .11
            start = hull.point(b - .14, t, side, .004)
            mid = hull.point(b - .04, t, side, .010) + V(0, -.012, 0)
            ship.tube(cell, [start, mid, (mid + tip) / 2 + V(side * .022, -.016, 0), tip + V(side * .004, -i * .008, 0)],
                      .0052, 4)
        for z in (b - .03, b + reach * .45):
            f = (z - (b - .04)) / (reach + .04)
            x = side * (hull.half(min(z, b)) * (1 - f) + .016)
            ship.tube(cell, [V(x * .8, tip[1] - .06, z), V(x, tip[1] + .004, z)], .004, 4)
    if figure:
        ship.tube(cell, [tip + V(0, -.02, -.012), tip + V(0, .006, .012), tip + V(0, .040, .016)],
                  [.012, .019, .006], 6, (True, True))


def gun(ship, p, side, frame="gold", size=.028, length=.04, light=False):
    s = V(side, 0, 0)
    ship.box(frame, p + s * .001, (.008, size, size), skip={(0, -side)})
    if not light:
        ship.box("dark", p + s * .0045, (.003, size * .68, size * .68), skip={(0, -side)})
    ship.tube("iron", [p, p + s * length], size * (.30 if light else .24), 4 if light else 5, (False, True))


def gun_row(ship, hull, t, z0, z1, count, **kw):
    for side in (1, -1):
        for z in np.linspace(z0, z1, count):
            gun(ship, hull.point(z, t, side), side, **kw)


def rail(ship, hull, z0, z1, lift=.028, posts=8, cell="gold", out=-.004):
    hull.strip(ship, cell, 1.0, .0042, z0=z0, z1=z1, n=8, lift=lift, out=out)
    for side in (1, -1):
        for z in np.linspace(z0, z1, posts):
            ship.box(cell, hull.point(z, 1.0, side, out) + V(0, lift / 2, 0), (.007, lift, .007),
                     skip={(1, 1), (1, -1)})


# ---------------------------------------------------------------------------- upper works

def block(ship, cell, z0, z1, half0, half1, y0, y1, top=None, flare=0.0, shade=1.0):
    """A tapered house from z0 (aft, half width half0) to z1; `top` is the cell of its roof."""
    lo = [V(half0, y0, z0), V(half1, y0, z1), V(-half1, y0, z1), V(-half0, y0, z0)]
    hi = [V(half0 + flare, y1, z0), V(half1 + flare, y1, z1), V(-half1 - flare, y1, z1), V(-half0 - flare, y1, z0)]
    plating = ship.plating
    for i in range(4):
        j = (i + 1) % 4
        q = [lo[j], lo[i], hi[i], hi[j]]
        if not (plating and plating.takes(cell)
                and plating.quad(cell, q, (lo[i] + lo[j]) / 2 - V(0, y0, (z0 + z1) / 2), shade)):
            ship.poly(cell, q, shade=shade)
    roof = top or cell
    if not (plating and plating.takes(roof) and plating.face(roof, hi, V(0, 1, 0))):
        ship.poly(roof, hi, shade=1.0)


def window(ship, at, facing, w=.018, h=.024, frame="gold", pane="glow"):
    """facing: 'aft', 1 (port) or -1 (starboard)."""
    at = np.asarray(at, float)
    if facing == "aft":
        ship.box(frame, at, (w + .009, h + .009, .005), skip={(2, 1)})
        ship.box(pane, at + V(0, 0, -.003), (w, h, .003), skip={(2, 1)})
    else:
        ship.box(frame, at, (.005, h + .009, w + .009), skip={(0, -facing)})
        ship.box(pane, at + V(facing * .003, 0, 0), (.003, h, w), skip={(0, -facing)})


def box_rail(ship, z0, z1, half0, half1, y, lift=.028, posts=6, cell="gold", ends=(True, False)):
    """A rail round the top of a block."""
    for side in (1, -1):
        ship.tube(cell, [V(side * half0, y + lift, z0), V(side * half1, y + lift, z1)], .0045, 4, (True, True))
        for f in np.linspace(0, 1, posts):
            x, z = side * (half0 + (half1 - half0) * f), z0 + (z1 - z0) * f
            ship.box(cell, (x, y + lift / 2, z), (.007, lift, .007), skip={(1, 1), (1, -1)})
    for on, z, half in ((ends[0], z0, half0), (ends[1], z1, half1)):
        if on:
            ship.tube(cell, [V(-half, y + lift, z), V(half, y + lift, z)], .0045, 4)
            for x in np.linspace(-half, half, 6)[1:-1]:
                ship.box(cell, (x, y + lift / 2, z), (.007, lift, .007), skip={(1, 1), (1, -1)})


# ---------------------------------------------------------------------------- deck clutter

def crate(ship, x, y, z, s=.04, cell="blade", band="gold", turn=0.0):
    c, sn = math.cos(turn), math.sin(turn)
    axes = [(c, 0, -sn), (0, 1, 0), (sn, 0, c)]
    ship.box(cell, (x, y + s / 2, z), (s, s, s), axes=axes, skip={(1, -1)})
    ship.box(band, (x, y + s * .5, z), (s * 1.06, s * .16, s * 1.06), axes=axes, skip={(1, -1), (1, 1)})
    ship.box(band, (x, y + s * 1.02, z), (s * 1.04, s * .06, s * .2), axes=axes, skip={(1, -1)})


def barrel(ship, x, y, z, r=.019, h=.045, cell="wood", band="gold"):
    ship.tube(cell, [V(x, y, z), V(x, y + h * .5, z), V(x, y + h, z)], [r * .85, r * 1.1, r * .85], 7, (False, True))
    for f in (.2, .76):
        ship.tube(band, [V(x, y + h * f, z), V(x, y + h * (f + .08), z)], r * 1.06, 7)


def hatch(ship, x, y, z, w, l, frame="gold", bars=4):
    ship.box(frame, (x, y + .008, z), (w, .016, l), skip={(1, -1)})
    ship.box("wood", (x, y + .017, z), (w - .014, .004, l - .014), skip={(1, -1)})
    for dz in np.linspace(-l / 2 + .016, l / 2 - .016, bars):
        ship.box("dark", (x, y + .0195, z + dz), (w - .022, .002, .004), skip={(1, -1)})


def deck_gun(ship, x, y, z, side, length=.055):
    ship.box("wood", (x, y + .008, z), (.028, .016, .024), skip={(1, -1)})
    ship.cannon((x - side * .014, y + .022, z), (side, 0, 0), length=length, radius=.009, sides=6)


# ---------------------------------------------------------------------------- rig

def mast(ship, z, foot, top, radius=.015, tops=(), x=0.0, band="gold"):
    ship.tube("mast", [V(x, foot, z), V(x, foot + (top - foot) * .6, z), V(x, top, z)],
              [radius, radius * .72, radius * .36], 7, (False, True))
    for f in (.12, .30):
        y = foot + (top - foot) * f
        ship.tube(band, [V(x, y, z), V(x, y + .014, z)], radius * 1.14, 7)
    ship.tube(band, [V(x, foot, z), V(x, foot + .025, z)], radius * 1.7, 8, (False, True))
    for y in tops:
        ship.tube("wood", [V(x, y - .010, z), V(x, y + .006, z)], [radius * 1.3, radius * 2.6], 8)
        ship.tube(band, [V(x, y + .006, z), V(x, y + .018, z)], radius * 2.7, 8, (False, True))


def square_sail(ship, z, y_bot, y_top, w_bot, w_top, belly=.05, lower=.36, stripes=None, trim=None, x=0.0,
                brace=0.0, fine=True):
    """One yard with its sail. `lower` is the share of the sail painted the owner colour from the foot; `brace` swings the
    yard round its mast (degrees, port arm forward) so that the sail faces off the starboard bow."""
    c, sn = math.cos(math.radians(brace)), math.sin(math.radians(brace))

    def put(across, y, ahead):
        return V(x + across * c - ahead * sn, y, z + across * sn + ahead * c)

    corners = [put(-w_top / 2, y_top, .022), put(w_top / 2, y_top, .022), put(w_bot / 2, y_bot, .022),
               put(-w_bot / 2, y_bot, .022)]
    b = V(-sn * belly, .006, c * belly)
    ship.sail(corners, b, lower=None if not lower else (lambda u: lower), stripes=stripes, nu=8 if fine else 6, nv=8 if fine else 6)
    wing = w_top / 2 + .028
    ship.tube("mast", [put(-wing, y_top + .006, .022), put(0, y_top + .006, .022), put(wing, y_top + .006, .022)],
              [.0055, .0095, .0055], 6, (True, True))
    if trim:
        t0, t1, b1, b0 = corners

        def at(u, v):
            top, low = t0 + (t1 - t0) * u, b0 + (b1 - b0) * u
            return low + (top - low) * v + b * math.sin(math.pi * u) * math.sin(math.pi * min(v * .85 + .08, 1))

        out = unit(b * V(1, 0, 1)) * .002
        us = np.linspace(0, 1, 9)
        sway = shipkit.billow(b, shipkit.loose_foot)
        for path in ([(u, 0) for u in us[::1 if fine else 2]], [(0, v) for v in us[::2 if fine else 4]],
                     [(1, v) for v in us[::2 if fine else 4]]):
            ship.tube(trim, [at(*p) + out for p in path], .0065, 4 if fine else 3, (True, True),
                      sway=[sway(*p) for p in path])


def lateen(ship, z, y_high, y_low, y_clew, length=.30, lower=.34, stripes=None, trim=None, belly=.035):
    """A fore-and-aft mizzen: the yard rises aft, the sail hangs under it."""
    low = V(-.035, y_low, z + length * .42)
    high = V(.035, y_high, z - length * .58)
    clew = V(.02, y_clew, z - length * .50)
    tack = low + V(0, -.02, -.01)
    normal = unit(np.cross(low - high, V(0, 1, 0)))
    if normal[0] > 0:
        normal = -normal
    corners = [high, low, tack, clew]
    ship.sail(corners, normal * belly, lower=None if not lower else (lambda u: lower), stripes=stripes, nu=8, nv=8)
    ship.tube("mast", [high + unit(high - low) * .03, (high + low) / 2, low + unit(low - high) * .03],
              [.005, .009, .005], 6, (True, True))
    if trim:
        sway = shipkit.billow(normal * belly, shipkit.loose_foot)
        ship.tube(trim, [clew, (clew + tack) / 2 + normal * belly * .5, tack], .006, 4, (True, True),
                  sway=[sway(0, 0), sway(.5, 0), sway(1, 0)])
        ship.tube(trim, [high, clew], .005, 4)


def jib(ship, head, tack, clew, belly=(-.022, 0, 0), lower=.3, trim=None):
    head, tack, clew = (np.asarray(p, float) for p in (head, tack, clew))
    ship.sail([head, head, clew, tack], belly, lower=None if not lower else (lambda u: lower), nu=6, nv=8,
              pin=shipkit.held_foot if trim else shipkit.loose_foot)  # a trimmed foot stays on its straight edging
    ship.rope(head, tack)
    if trim:
        ship.tube(trim, [tack, clew], .005, 4)
        ship.tube(trim, [clew, head], .004, 4)


def shrouds(ship, hull, z, head_y, spread=.085, rungs=8, channels=True):
    for side in (1, -1):
        foot = lambda dz: hull.point(z + dz, 1.0, side, .002)
        ship.ratlines(V(side * .012, head_y, z - .006), foot(-spread), foot(-.012), rungs=rungs)
        ship.rope(V(side * .012, head_y, z - .006), foot(-(spread + .012) / 2), .0024)
        if channels:
            ship.box("dark", foot(-(spread + .012) / 2) + V(side * .008, -.008, 0), (.016, .010, spread))


def pennant(ship, x, y, z, cell="sailred", length=.075, height=.028, pole=.04, node="flag"):
    """A flag flying aft from a staff. The first one named `flag` is the moving node."""
    ship.part("hull")
    ship.tube("mast", [V(x, y - pole, z), V(x, y + height, z)], .0035, 5)
    ship.cone("gold", V(x, y + height, z), V(x, y + height + .018, z), .007)
    ship.part(node, pivot=(x, y + height / 2, z) if node != "hull" else None)
    pts, uvs = [], []
    for v in (0, .5, 1):
        row, uvrow = [], []
        for u in np.linspace(0, 1, 6):
            notch = .022 if (v == .5 and u == 1) else 0
            row.append(V(x + .014 * math.sin(u * 7), y + height * (.5 + (v - .5) * (1 - .45 * u)) - .012 * u * u,
                         z - (u * length - notch)))
            uvrow.append((u, v))
        pts.append(row)
        uvs.append(uvrow)
    ship.grid(cell, pts, uvs)
    if cell not in ("sail", "sailred", "bluecloth"):
        ship.grid(cell, pts, uvs, flip=True)
    ship.part("hull")


def bowsprit(ship, hull, tip, root_z=None, radius=.013):
    root_z = hull.bow - .10 if root_z is None else root_z
    root = V(0, deck_y(hull, root_z) + .012, root_z)
    tip = np.asarray(tip, float)
    ship.tube("mast", [root, (root + tip) / 2, tip], [radius * 1.2, radius, radius * .45], 7, (True, True))
    ship.tube("gold", [root + (tip - root) * .48, root + (tip - root) * .54], radius * 1.15, 7)
    ship.rope(tip, V(0, hull.keel(hull.bow) + .03, hull.bow - .01))
