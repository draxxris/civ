"""Water improvements: fishing and whaling boats, the offshore platform and the future sea structures, modelled after
the reference sheet reference_sea_installations.png (air defence, sea fort, submerged town) in
tools/art/sources/improvements/water, and the picked concepts in docs/resource-concepts/improvement_improvement_<name>:
fishing_boats (option 3), whaling_boats (4), offshore_platform (1) and extraction_facility (4).

Every part is seated at sea level (y = 0). Hulls ride above it with a little draft below; legs, pilings and the
submerged town's lower levels reach down into the translucent water, where they show faintly. These models bake their
occlusion without a ground plane (the "water" extra).
"""
from __future__ import annotations

import math
import random
from typing import NamedTuple

from . import kit_works as KIT
from .kit_works import ASHLAR, GLASS, GLOW, METAL, PAINT, Part, mix, shade, srgb, tone

FOAM = srgb(0xC9E0E6)
FOAM_Y = 0.006  # foam lies this far above the sea, clear of its surface
SHIP_RAIL = srgb(0x96663A)
RED = srgb(0xB8412F)
WHITE = srgb(0xE6E8E6)
PALE = srgb(0xC5CBCF)
STEEL = srgb(0x7C8288)
STEEL_DARK = srgb(0x50565C)
YELLOW = srgb(0xD9A62B)
PANE = srgb(0x26323C)
TEAL = srgb(0x2FC8BC)
TEAL_GLASS = srgb(0x2E8C92)
CONCRETE = srgb(0xA8A49C)
NAVY = srgb(0x7A8188)
NAVY_DARK = srgb(0x535A61)


# --- meeting the sea -----------------------------------------------------------------------------------------------

def foam(p, outline, gap=0.012, width=0.03, arcs=((0.02, 0.3), (0.38, 0.6), (0.7, 0.94)), kind=PAINT, rgb=FOAM):
    """Broken crescents of foam lying on the sea round a closed outline of (x, z) points: each of arcs, a from-to share of
    the way round, is a strip gap away from the outline, widest in its middle and running out at both ends."""
    n = len(outline)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    turn = 1 if area > 0 else -1

    def at(t, d):
        i = t % 1.0 * n
        k, f = int(i) % n, i % 1.0
        (ax, az), (bx, bz) = outline[k], outline[(k + 1) % n]
        (px, pz), (qx, qz) = outline[k - 1], outline[(k + 2) % n]
        ex, ez = (bx - px) * (1 - f) + (qx - ax) * f, (bz - pz) * (1 - f) + (qz - az) * f
        e = math.hypot(ex, ez) or 1.0
        return ax + (bx - ax) * f + ez / e * turn * d, FOAM_Y, az + (bz - az) * f - ex / e * turn * d

    for t0, t1 in arcs:
        steps = max(4, round((t1 - t0) * n))
        ts = [t0 + (t1 - t0) * k / steps for k in range(steps + 1)]
        spread = [width * math.sin(math.pi * k / steps) ** 0.7 for k in range(steps + 1)]
        for k in range(steps):
            quad = [at(ts[k], gap), at(ts[k + 1], gap), at(ts[k + 1], gap + spread[k + 1]), at(ts[k], gap + spread[k])]
            if k == 0:
                quad.pop()
            elif k == steps - 1:
                quad.pop(2)
            p.d.facet(quad, (0, 1, 0), kind, rgb)


def circle(x, z, r, n=16):
    return [(x + math.cos(i * math.tau / n) * r, z + math.sin(i * math.tau / n) * r) for i in range(n)]


# --- boats ---------------------------------------------------------------------------------------------------------

class Livery(NamedTuple):
    """The colours of a planked hull: its planks from the rail down (in turn), the seams under them, the painted rail and
    its worn edges, the posts, and the deck's boards."""

    planks: list
    seam: tuple
    rail: tuple
    worn: tuple
    post: tuple
    deck: list


class PlankedHull:
    """A round-bellied hull along X, bow at +X, of overlapping planks under a broad rail, with its bulwark's inner side and
    a deck of boards set down inside it. sheer(t) is the rail's height at t, from -1 at the stern to 1 at the bow; the stem
    is an upright post curving back into the water. gauge scales the thickness of its timbers; tail is the share of the
    height the stern leans in over the water by."""

    STATIONS = (-1.0, -0.84, -0.67, -0.5, -0.3, -0.1, 0.1, 0.3, 0.48, 0.62, 0.74, 0.84, 0.92, 0.97, 1.0)

    def __init__(self, livery, length, beam, sheer, deck, transom=0.6, strake=0.035, rail=0.022, planks=4, strips=9, gauge=1.0,
                 tail=0.12):
        self.livery, self.length, self.beam, self.sheer, self.deck, self.transom = livery, length, beam, sheer, deck, transom
        self.strake, self.rail, self.planks, self.strips, self.gauge, self.tail = strake, rail, planks, strips, gauge, tail

    def half(self, t):
        """Half the beam at the rail: full nearly to the stem."""
        if t < 0:
            return self.beam / 2 * (1 - (1 - self.transom) * abs(t) ** 2.2)
        return max(0.016 * self.gauge, self.beam / 2 * (1 - t ** 3.2) ** 0.62)

    def side(self, t, v):
        """The planking at t, v of the way down from under the rail to the water (beyond 1, below it)."""
        top = self.sheer(t) - self.strake
        share = 0.99 - 0.03 * v - 0.17 * max(0.0, v) ** 2.2
        y = top * (1 - v)
        drop = max(0.0, self.sheer(t) - y)
        x = self.length / 2 * t - max(0.0, t) ** 6 * 0.24 * drop ** 2 / self.sheer(1) + max(0.0, -t) ** 4 * self.tail * drop
        return x, y, self.half(t) * share

    def waterline(self):
        side = [self.side(t, 1.0) for t in self.STATIONS]
        return [(x, z) for x, _, z in side] + [(x, -z) for x, _, z in reversed(side)]

    def build(self, p):
        self.planking(p)
        self.inside(p)
        self.painted_rail(p)
        self.stem(p)

    def bands(self):
        """Each plank from the top as (its top, its foot, its colour): the lowest goes on below the water."""
        n = self.planks
        return [(k / n, (k + 1) / n + (0.22 if k == n - 1 else 0), self.livery.planks[k % len(self.livery.planks)]) for k in range(n)]

    def planking(self, p):
        rng, lap = p.random, 0.008 * self.gauge
        for s in (1, -1):
            for k, (v0, v1, tint) in enumerate(self.bands()):
                for t0, t1 in zip(self.STATIONS, self.STATIONS[1:]):
                    rgb = shade(tint, 0.94 + 0.12 * rng.random())
                    (ax, ay, az), (bx, by, bz) = self.side(t0, v0), self.side(t1, v0)
                    (cx, cy, cz), (dx, dy, dz) = self.side(t0, v1), self.side(t1, v1)
                    p.d.smooth([p.d.facet([(ax, ay, az * s), (bx, by, bz * s), (dx, dy, (dz + lap) * s), (cx, cy, (cz + lap) * s)],
                                          (0.2, -0.1, s), PAINT, rgb)])
                    if k < self.planks - 1:  # the shadowed lower edge
                        p.d.facet([(cx, cy, (cz + lap) * s), (dx, dy, (dz + lap) * s), (dx, dy - lap * 0.9, dz * s - 0.001 * s),
                                   (cx, cy - lap * 0.9, cz * s - 0.001 * s)], (0, -1, 0.2 * s), PAINT, self.livery.seam)
        for k, (v0, v1, _) in enumerate(self.bands()):  # the flat stern, planked across
            (ax, ay, az), (cx, cy, cz) = self.side(-1, v0), self.side(-1, v1)
            p.d.facet([(ax, ay, az), (ax, ay, -az), (cx, cy + lap * 0.4, -cz - lap), (cx, cy + lap * 0.4, cz + lap)], (-1, 0, 0), PAINT,
                      self.livery.planks[(k + 1) % len(self.livery.planks)])

    def rail_section(self, t):
        """The rail's outline at t as (height, distance from the middle), from its outer foot over the top to its inner foot."""
        y, b, w = self.sheer(t), self.half(t), min(self.rail, self.half(t) * 0.9)
        e, out = 0.006 * self.gauge, 0.013 * self.gauge
        return [(y - self.strake, b), (y - self.strake, b + out), (y - e, b + out), (y, b + out - e), (y, b - w + e), (y - e, b - w),
                (y - 0.03 * self.gauge, b - w)]

    def painted_rail(self, p):
        rng, rail, worn, g = p.random, self.livery.rail, self.livery.worn, self.gauge
        for s in (1, -1):
            for t0, t1 in zip(self.STATIONS, self.STATIONS[1:]):
                a, b = self.rail_section(t0), self.rail_section(t1)
                x0, x1 = self.length / 2 * t0, self.length / 2 * t1
                for i in range(len(a) - 1):
                    out = ((0, -1, 0), (0, 0, s), (0, 1, s), (0, 1, 0), (0, 1, -s), (0, 0, -s))[i]
                    rubbed = i in (2, 4) and rng.random() < 0.6
                    rgb = mix(rail, worn, rng.uniform(0.2, 0.6)) if rubbed else shade(rail, rng.uniform(0.95, 1.06))
                    quad = [(x0, a[i][0], a[i][1] * s), (x1, b[i][0], b[i][1] * s), (x1, b[i + 1][0], b[i + 1][1] * s), (x0, a[i + 1][0], a[i + 1][1] * s)]
                    p.d.facet(quad, out, PAINT, rgb)
        x, y, b = -self.length / 2 + 0.012 * g, self.sheer(-1) - self.strake / 2, self.half(-1) + 0.013 * g
        p.d.block((x, y, -b), (x, y, b), 0.044 * g, self.strake + 0.001, PAINT, rail, bevel=0.006 * g, edge=mix(rail, worn, 0.6), long=0.08)

    def stem(self, p):
        """The post at the bow, from just above the rail down into the water."""
        rail, worn, g = self.livery.rail, self.livery.worn, self.gauge
        line = [self.side(1, v) for v in (-0.24, 0.0, 0.25, 0.5, 0.75, 1.0, 1.25)]
        fore, chamfer, aft = (0.03 * g, 0.013 * g), (0.022 * g, 0.021 * g), (-0.05 * g, 0.03 * g)
        for q, r in zip(line, line[1:]):
            strip = lambda a, b, sa, sb: [(q[0] + a[0], q[1], a[1] * sa), (r[0] + a[0], r[1], a[1] * sa), (r[0] + b[0], r[1], b[1] * sb),
                                          (q[0] + b[0], q[1], b[1] * sb)]
            for s in (-1, 1):
                p.d.facet(strip(chamfer, aft, s, s), (0.1, 0, s), PAINT, shade(rail, 0.92))
                p.d.facet(strip(fore, chamfer, s, s), (1, 0, s), PAINT, mix(rail, worn, 0.65))
            p.d.facet(strip(fore, fore, -1, 1), (1, 0, 0), PAINT, rail)
        x, y, _ = line[0]
        p.d.slab(x - 0.034 * g, x + 0.032 * g, y - 0.02 * g, y + 0.002 * g, -0.022 * g, 0.022 * g, PAINT, rail, bevel=0.007 * g, edge=mix(rail, worn, 0.7))

    def inner(self, t, y=0.0):
        """The bulwark's inner side at t."""
        return (self.length / 2 * t - max(0.0, t) ** 4 * 0.03 * self.gauge, y,
                max(0.004, self.half(t) - min(self.rail, self.half(t) * 0.9) + 0.006 * self.gauge))

    def inside(self, p):
        """The bulwark's inner planks with their ribs, and the deck laid in boards along the boat."""
        rng, g, planks = p.random, self.gauge, self.livery.planks
        for s in (1, -1):
            for t0, t1 in zip(self.STATIONS, self.STATIONS[1:]):
                for k in range(2):
                    q = []
                    for t in (t0, t1):
                        top, low = self.sheer(t) - 0.012 * g, self.deck
                        ya, yb = top + (low - top) * k / 2, top + (low - top) * (k + 1) / 2
                        q.append((self.inner(t, ya), self.inner(t, yb + 0.003 * g)))
                    quad = [q[0][0], q[1][0], q[1][1], q[0][1]]
                    p.d.facet([(x, y, z * s) for x, y, z in quad], (0, 0, -s), PAINT, shade(planks[(k + 1) % len(planks)], rng.uniform(0.82, 0.95)))
            for t in (-0.05, 0.22, 0.48, 0.7):
                x, _, z = self.inner(t)
                p.d.bar((x, self.deck, s * (z - 0.02 * g)), (x, self.sheer(t) - 0.025 * g, s * (z - 0.004 * g)), 0.02 * g, PAINT, self.livery.post)
        x, b = -self.length / 2 + 0.034 * g, self.half(-1)
        p.d.facet([(x, self.deck, -b), (x, self.deck, b), (x, self.sheer(-1) - 0.012 * g, b), (x, self.sheer(-1) - 0.012 * g, -b)], (1, 0, 0), PAINT,
                  shade(planks[1], 0.85))
        wide, gap = self.beam / 2, 0.003 * g
        for k in range(self.strips):
            z0, z1 = -wide + 2 * wide * k / self.strips, -wide + 2 * wide * (k + 1) / self.strips
            tint = self.livery.deck[k * 2 % len(self.livery.deck)]
            for t0, t1 in zip(self.STATIONS, self.STATIONS[1:]):
                rgb = shade(tint, rng.uniform(0.95, 1.05))
                for za, zb, colour in ((z0, z1 - gap, rgb), (z1 - gap, z1, self.livery.seam)):
                    quad = []
                    for t, za_, zb_ in ((t0, za, zb), (t1, zb, za)):
                        lim = self.inner(t)[2]
                        quad += [(self.inner(t)[0], self.deck, max(-lim, min(lim, z))) for z in (za_, zb_)]
                    if max(q[2] for q in quad) - min(q[2] for q in quad) > 1e-4:
                        p.d.facet(quad, (0, 1, 0), PAINT, colour)


# --- fishing boat ----------------------------------------------------------------------------------------------------

# The red-roofed boat of concept 3 (docs/resource-concepts/improvement_improvement_fishing_boats).
BOAT_TEAL = tone(0x5C909C)
BOAT_TEAL_WORN = tone(0xB49A78)
BOAT_PLANKS = [tone(c) for c in (0x9A7454, 0x8C6849, 0xA47E5C, 0x916C4E)]
BOAT_SEAM = tone(0x5B4433)
BOAT_DECK = [tone(c) for c in (0xAB8762, 0xA07C58, 0xB48F69, 0xA68160, 0x9B7753)]
BOAT_POST = tone(0x96704F)
BOAT_POST_WORN = tone(0xB8936C)
BOAT_WHITE = tone(0xF8EED8)  # warm: its shaded sides take the sky's blue
BOAT_RUST = tone(0xB08A66)
BOAT_ROOF = tone(0xCF5A4E)
BOAT_ROOF_WORN = tone(0xE0897C)
BOAT_FRAME = tone(0x64879A)
BOAT_PANE = tone(0x3F5670)
BOAT_IRON = tone(0x84898E)
BOAT_BLACK = tone(0x4B4E56)
BOAT_TYRE = tone(0x474B57)
BOAT_WET = tone(0x5C5048)
ROPE_LIGHT, ROPE_DARK, ROPE_SHADE = tone(0xC9B48F), tone(0xAC9470), tone(0x4A3828)
FOAM_SOFT = tone(0xBFD6DF)

FISHER = PlankedHull(Livery(BOAT_PLANKS, BOAT_SEAM, BOAT_TEAL, BOAT_TEAL_WORN, BOAT_POST, BOAT_DECK), 0.97, 0.4,
                     lambda t: 0.17 + (0.075 * t ** 2.2 if t > 0 else 0.04 * t ** 2), deck=0.085, transom=0.7, strake=0.042, rail=0.036)
FISHER_AT, FISHER_YAW = (-0.05, -0.6), math.pi + 0.2  # its bow to the left and toward the player, as in the concept


def wheelhouse(p):
    """The white wheelhouse aft: teal-framed windows, a plank door with a small pane, paint flaked to the wood here and
    there, and a red roof with two rails, a searchlight and the funnel."""
    x0, x1, zz, low, eaves = -0.375, -0.135, 0.108, FISHER.deck, 0.31
    p.m.box(x0, x1, low - 0.01, eaves, -zz, zz, PAINT, BOAT_WHITE)

    def window(face, at, u, y0=0.205, y1=0.275, w=0.027):
        p.opening(face, u - w, u + w, y0, y1, 0.012, back=(PAINT, BOAT_PANE), reveal=(PAINT, BOAT_FRAME), at=at)
        out = 1 if face[0] == "+" else -1
        spot = (lambda u_, y: (at + out * 0.004, y, u_)) if face[1] == "x" else (lambda u_, y: (u_, y, at + out * 0.004))
        t = 0.012
        for a, b in (((u - w - t, y0 - t / 2), (u + w + t, y0 - t / 2)), ((u - w - t, y1 + t / 2), (u + w + t, y1 + t / 2)),
                     ((u - w - t / 2, y0), (u - w - t / 2, y1)), ((u + w + t / 2, y0), (u + w + t / 2, y1))):
            p.d.bar(spot(*a), spot(*b), t if a[1] == b[1] else 0.014, PAINT, BOAT_FRAME, h=0.014 if a[1] == b[1] else t)
    for z in (-0.05, 0.05):
        window("+x", x1, z)
    window("-x", x0, 0.0)
    for face, s in (("+z", 1), ("-z", -1)):
        window(face, s * zz, -0.325)
        # the door
        d0, d1 = -0.255, -0.185
        y0, y1 = low + 0.006, 0.268
        p.opening(face, d0, d1, y0, y1, 0.01, back=(PAINT, BOAT_POST), reveal=(PAINT, BOAT_FRAME), at=s * zz)
        for a, b in (((d0 - 0.006, y0 - 0.004), (d0 - 0.006, y1 + 0.012)), ((d1 + 0.006, y0 - 0.004), (d1 + 0.006, y1 + 0.012)), ((d0, y1 + 0.006), (d1, y1 + 0.006))):
            p.d.bar((*a, s * (zz + 0.004)), (*b, s * (zz + 0.004)), 0.013, PAINT, BOAT_FRAME)
        z = s * (zz - 0.008)
        for u in (-0.232, -0.208):
            p.d.block((u, y0 + 0.004, z), (u, y1 - 0.075, z), 0.021, 0.005, PAINT, BOAT_PLANKS[0], bevel=0.0015, up=(0, 0, s))
        p.d.block((-0.22, y1 - 0.062, z), (-0.22, y1 - 0.014, z), 0.036, 0.004, PAINT, BOAT_PANE, bevel=0.001, up=(0, 0, s))
        p.d.tube((d1 - 0.012, 0.175, z), (d1 - 0.012, 0.175, z + s * 0.012), 0.006, PAINT, BOAT_IRON, n=10)
    # paint flaked off to the boards: narrow upright scars
    rng = p.random
    for side in range(3):
        for _ in range(4):
            u, y, w, h = rng.uniform(-0.09, 0.09), rng.uniform(0.11, 0.2), rng.uniform(0.0025, 0.005), rng.uniform(0.012, 0.03)
            scar = [(u - w, y - h * 0.4), (u + w * 0.6, y - h), (u + w, y + h * 0.5), (u - w * 0.4, y + h)]
            if side == 0:
                p.d.facet([(x1 + 0.0012, b, a) for a, b in scar], (1, 0, 0), PAINT, BOAT_RUST)
            else:
                s = 1 if side == 1 else -1
                p.d.facet([(x0 + 0.02 + (a + 0.09) * 0.5 if a < 0 else x1 - 0.004 - (0.09 - a) * 0.35, b, s * (zz + 0.0012)) for a, b in scar], (0, 0, s), PAINT, BOAT_RUST)
    # roof
    cx, top = (x0 + x1) / 2, eaves + 0.03
    p.d.block((x0 - 0.024, eaves + 0.013, 0), (x1 + 0.036, eaves + 0.013, 0), 2 * zz + 0.05, 0.034, PAINT, BOAT_ROOF, bevel=0.007, edge=BOAT_ROOF_WORN, long=0.05)
    for s in (-1, 1):
        z = s * 0.082
        p.d.block((cx - 0.09, top + 0.022, z), (cx + 0.09, top + 0.022, z), 0.012, 0.012, PAINT, BOAT_IRON, bevel=0.003)
        for x in (cx - 0.086, cx, cx + 0.086):
            p.d.bar((x, top - 0.004, z), (x, top + 0.02, z), 0.012, PAINT, BOAT_IRON)
    lx, ly = x1 - 0.002, top + 0.036
    p.d.tube((lx - 0.018, ly, -0.045), (lx + 0.022, ly, -0.045), 0.021, PAINT, BOAT_IRON, n=20, r_end=0.027)
    p.d.tube((lx + 0.022, ly, -0.045), (lx + 0.0235, ly, -0.045), 0.02, PAINT, tone(0xE8E6DA), n=20)
    p.d.block((lx, top - 0.004, -0.045), (lx, ly - 0.012, -0.045), 0.014, 0.014, PAINT, BOAT_IRON, bevel=0.003)
    fx, fz = -0.3, 0.03
    p.d.sweep([(fx, top - 0.01, fz), (fx, top + 0.068, fz), (fx - 0.012, top + 0.084, fz), (fx - 0.036, top + 0.124, fz)], 0.021, PAINT, BOAT_BLACK, n=20, smooth=True)
    p.d.revolve(fx, fz, [(0.03, top - 0.004), (0.026, top + 0.008), (0.021, top + 0.01)], 20, lambda i, k: (PAINT, BOAT_BLACK), smooth=True)
    return (fx, top + 0.055, fz)


def coil(p, x, y, z, r, layers, thick=0.0075, n=16):
    """A rope laid down in a broad, flat coil: each of layers is that many turns side by side, with a dark gap between them,
    every layer lying in the furrows of the one below."""
    pitch = thick * 2.35
    p.d.cylinder(x, z, r, r, y, y + 0.002, PAINT, ROPE_SHADE, n=n)
    for k, turns in enumerate(layers):
        for j in range(turns):
            ring = r - (j + 0.5 * k) * pitch
            cx, cz = x + 0.002 * math.sin(k * 1.9 + j), z + 0.002 * math.cos(k * 2.3 + j)
            tint = mix(ROPE_LIGHT, ROPE_DARK, (j * 0.6 + k * 0.35) % 1.0)
            pts = [(cx + math.cos((i + 0.5 * j) * math.tau / n) * ring, y + thick * (1.0 + 1.75 * k), cz + math.sin((i + 0.5 * j) * math.tau / n) * ring)
                   for i in range(n)]
            p.d.sweep(pts, thick, PAINT, lambda i, m: shade(tint, 0.82) if (i + m) % 3 == 0 else tint, n=5, smooth=True, closed=True)


def crate(p, x, z, y, size, yaw):
    """A framed plank crate."""
    h = size / 2
    with p.at(x, y, z, yaw):
        p.d.slab(-h + 0.005, h - 0.005, 0, size - 0.005, -h + 0.005, h - 0.005, PAINT, BOAT_PLANKS[1], bevel=0.002)
        t = 0.013
        inner, outer = h - t, h
        rails = [(-outer, outer, y0, y1, *sorted((sz * inner, sz * outer))) for sz in (-1, 1) for y0, y1 in ((0, t), (size - t, size))]
        rails += [(*sorted((sx * inner, sx * outer)), y0, y1, -inner, inner) for sx in (-1, 1) for y0, y1 in ((0, t), (size - t, size))]
        rails += [(*sorted((sx * inner, sx * outer)), t, size - t, *sorted((sz * inner, sz * outer))) for sx in (-1, 1) for sz in (-1, 1)]
        for q in rails:
            p.d.box(*q, PAINT, shade(BOAT_POST, p.random.uniform(0.92, 1.08)), top=(PAINT, BOAT_POST_WORN))


def sagging(a, b, drop, n=8):
    return [tuple(u + (v - u) * k / n - (drop * 4 * k / n * (1 - k / n) if i == 1 else 0) for i, (u, v) in enumerate(zip(a, b))) for k in range(n + 1)]


def fisher():
    """The fishing boat: a broad planked hull under a worn teal rail, a white wheelhouse with a red roof aft, a square mast
    forward with its ropes, a hatch, a coil of rope, a crate, a bollard at the bow and tyres over the side."""
    p = Part("boat", *FISHER_AT, FISHER_YAW, seed=5)
    deck = FISHER.deck
    FISHER.build(p)
    funnel = wheelhouse(p)
    # mast, crosspiece and ropes
    mx, top, tie = 0.17, 0.62, 0.545
    p.d.block((mx, deck, 0), (mx, top, 0), 0.042, 0.042, PAINT, BOAT_POST, bevel=0.005, edge=BOAT_POST_WORN, long=0.08, up=(1, 0, 0), taper=0.88)
    p.d.slab(mx - 0.044, mx + 0.044, deck - 0.004, deck + 0.026, -0.044, 0.044, PAINT, BOAT_POST, bevel=0.005, edge=BOAT_POST_WORN)
    p.d.block((mx - 0.024, tie - 0.03, -0.085), (mx - 0.024, tie - 0.03, 0.085), 0.026, 0.028, PAINT, BOAT_POST, bevel=0.004, edge=BOAT_POST_WORN)
    for y in (tie - 0.008, tie + 0.008, deck + 0.075, deck + 0.09):
        p.d.hoop((mx, y, 0), 0.028, 0.0075, PAINT, lambda i, k: ROPE_DARK if (i + k) % 3 == 0 else ROPE_LIGHT, n=10, m=5)
    bow = (FISHER.length / 2 - 0.02, FISHER.sheer(1) + 0.02, 0)
    p.d.rope(sagging((mx + 0.02, tie, 0), bow, 0.008), 0.0075, ROPE_LIGHT, ROPE_DARK, lay=0.028, n=5)
    p.d.rope(sagging((mx - 0.02, tie, 0), funnel, 0.035), 0.0075, ROPE_LIGHT, ROPE_DARK, lay=0.028, n=5)
    p.d.hoop(funnel, 0.025, 0.007, PAINT, ROPE_LIGHT, n=16, m=6)
    # the hatch: an iron frame round four bars
    hx, half = 0.03, 0.062
    p.d.box(hx - half, hx + half, deck, deck + 0.004, -half, half, PAINT, BOAT_SEAM)
    for s in (-1, 1):
        p.d.slab(hx - half - 0.01, hx + half + 0.01, deck, deck + 0.018, *sorted((s * half - 0.009, s * half + 0.009)), PAINT, BOAT_IRON, bevel=0.003)
        p.d.slab(hx + s * half - 0.009, hx + s * half + 0.009, deck, deck + 0.018, -half + 0.009, half - 0.009, PAINT, BOAT_IRON, bevel=0.003)
    for k in range(4):
        z = (k - 1.5) * 0.028
        p.d.box(hx - half + 0.008, hx + half - 0.008, deck + 0.003, deck + 0.013, z - 0.008, z + 0.008, PAINT, BOAT_PLANKS[k])
    # coil, crate, bollard
    coil(p, -0.05, deck, 0.086, 0.08, (4, 3), thick=0.0068)
    p.d.sweep([(0.02, deck + 0.008, 0.08), (0.045, deck + 0.008, 0.105), (0.075, deck + 0.008, 0.1), (0.1, deck + 0.008, 0.12)], 0.0075, PAINT,
              ROPE_LIGHT, n=5, smooth=True)
    crate(p, -0.086, -0.082, deck, 0.078, 0.12)
    p.d.cylinder(0.335, 0, 0.022, 0.024, deck, deck + 0.088, PAINT, BOAT_POST, n=16, top=(PAINT, BOAT_POST_WORN))
    coil(p, 0.335, deck, 0, 0.046, (1, 1), thick=0.0085, n=14)
    p.d.rope([(0.375, deck + 0.012, 0.0), (0.4, deck + 0.03, -0.03), (0.415, deck + 0.075, -0.055)], 0.0065, ROPE_LIGHT, ROPE_DARK)
    # tyres on ropes over the rail
    for t, side in ((-0.62, 1), (0.42, 1), (-0.62, -1), (0.42, -1)):
        x, y, z = FISHER.side(t, 0.5)
        reach = FISHER.half(t) + 0.03
        p.d.hoop((x, 0.088, side * reach), 0.032, 0.0155, PAINT, BOAT_TYRE, axis="z", n=18, m=6)
        rail, w = FISHER.sheer(t), FISHER.rail
        for dx in (-0.008, 0.008):
            p.d.rope([(x + dx, 0.112, side * (reach + 0.013)), (x + dx, rail - 0.01, side * (FISHER.half(t) + 0.021)), (x + dx, rail + 0.007, side * (FISHER.half(t) + 0.004)),
                      (x + dx, rail + 0.007, side * (FISHER.half(t) - w)), (x + dx, rail - 0.05, side * (FISHER.half(t) - w - 0.008))], 0.0065, ROPE_LIGHT, ROPE_DARK, lay=0.045, n=5)
    p.weather(vary=0.12, size=0.11, foot=0.075, grime=BOAT_WET, dirt=0.55, fill=2.6)
    return p


def fisher_wash():
    """The foam round the boat, close to its side and in a few strokes further out."""
    p = Part("wash", *FISHER_AT, FISHER_YAW, seed=6)
    foam(p, FISHER.waterline(), gap=0.0, width=0.056, rgb=FOAM_SOFT, arcs=((0.0, 0.16), (0.17, 0.32), (0.33, 0.49), (0.51, 0.67), (0.68, 0.84), (0.85, 1.0)))
    foam(p, FISHER.waterline(), gap=0.066, width=0.022, rgb=FOAM_SOFT, arcs=((0.06, 0.17), (0.27, 0.37), (0.4, 0.49), (0.51, 0.6), (0.72, 0.84), (0.9, 0.97)))
    return p


NET_LIGHT, NET_DARK = tone(0xD9C49A), tone(0xB59C70)
FLOAT_WHITE = tone(0xE8E4D8)
BUOY_ORANGE, BUOY_WHITE = tone(0xE07A3C), tone(0xE6E1D5)
NET_FROM, NET_TO = math.radians(204), math.radians(14)  # from the left, round the front (+Z is 90) to the right


def net():
    """The net the boat has shot round the catch: a wide band of mesh lying on the sea, hung from a line of white floats
    along its outer edge, tied to the boat's bow at one end and to an orange marker buoy at the other."""
    p = Part("net", 0.0, 0.0, seed=9)
    rng = p.random
    columns, rows = 34, 3

    def at(u, v):
        """u along the net, v from its inner edge to the float line; it lies in soft folds."""
        a = NET_FROM + (NET_TO - NET_FROM) * (u + 0.006 * math.sin(v * 5 + u * 23))
        inner = 0.485 + 0.012 * math.sin(u * 15)
        outer = 0.66 + 0.018 * math.sin(u * 11 + 1)
        r = inner + (outer - inner) * v
        return math.cos(a) * r, 0.008 + 0.006 * v + 0.002 * math.sin(u * 47 + v * 4) * (1 - v), math.sin(a) * r

    def strand(a, b, w, rgb):
        """A cord drawn as a low ridge, so it catches the light on one side."""
        (ax, ay, az), (bx, by, bz) = a, b
        d = math.hypot(bx - ax, bz - az)
        nx, nz = -(bz - az) / d * w / 2, (bx - ax) / d * w / 2
        for s in (-1, 1):
            p.d.facet([(ax + nx * s, ay, az + nz * s), (bx + nx * s, by, bz + nz * s), (bx, by + w * 0.5, bz), (ax, ay + w * 0.5, az)],
                      (nx * s, w, nz * s), PAINT, rgb)
    for i in range(columns):
        for k in range(rows):
            for a, b in ((at(i / columns, k / rows), at((i + 1) / columns, (k + 1) / rows)), (at((i + 1) / columns, k / rows), at(i / columns, (k + 1) / rows))):
                strand(a, b, 0.0085, mix(NET_LIGHT, NET_DARK, rng.random()))
        strand(at(i / columns, 0), at((i + 1) / columns, 0), 0.012, NET_DARK)
    p.d.rope([at(i / columns, 1) for i in range(columns + 1)], 0.0085, ROPE_LIGHT, ROPE_DARK, lay=0.06, n=5)
    floats = 14
    for i in range(floats):
        x, _, z = at((i + 0.5) / floats, 1)
        p.d.revolve(x, z, [(0.024, -0.012), (0.032, 0.008), (0.03, 0.026), (0.018, 0.04), (0.0, 0.045)], 10,
                    lambda i, k: (PAINT, FLOAT_WHITE if k else BOAT_WET), smooth=True)
    # the head ropes up to the boat's bow
    c, s = math.cos(FISHER_YAW), math.sin(FISHER_YAW)
    bx, by, bz = FISHER.length / 2 * 0.6, FISHER.sheer(0.6) + 0.004, -FISHER.half(0.6)
    bow = (FISHER_AT[0] + bx * c + bz * s, by, FISHER_AT[1] - bx * s + bz * c)
    for v in (0, 1):
        p.d.rope(sagging(at(0, v), bow, 0.02), 0.0065, ROPE_LIGHT, ROPE_DARK, lay=0.05, n=5)
    # the marker buoy: a striped float with a pennant on a staff
    x, _, z = at(1, 1)
    p.d.revolve(x, z, [(0.036, -0.03), (0.052, -0.006), (0.056, 0.014), (0.05, 0.036), (0.034, 0.054), (0.015, 0.064), (0.012, 0.075), (0.0, 0.076)], 20,
                lambda i, k: (PAINT, BUOY_WHITE if k in (2, 3) else BUOY_ORANGE), smooth=True)
    p.d.tube((x, 0.07, z), (x, 0.235, z), 0.0065, PAINT, BOAT_POST, n=8)
    p.d.plate([(x + 0.004, 0.232), (x + 0.004, 0.16), (x + 0.05, 0.178), (x + 0.092, 0.196)], z - 0.004, z + 0.004, PAINT, BUOY_ORANGE, bevel=0.0015)
    foam(p, circle(x, z, 0.056, 14), gap=0.006, width=0.018, rgb=FOAM_SOFT)
    return p.weather(vary=0.12, size=0.12, fill=2.2)


def fishing_boats():
    """One large boat along the back of the tile and its net round the front, with the catch, the tile's resource, between."""
    return [fisher(), fisher_wash(), net()]


# --- whaling -------------------------------------------------------------------------------------------------------

# The ship of concept 4 (docs/resource-concepts/improvement_improvement_whaling_boats) and one of its boats.
SHIP_PLANKS = [tone(c) for c in (0x76573B, 0x806042, 0x6B5038, 0x614831, 0x58402B)]
SHIP_SEAM = tone(0x3A281C)
SHIP_RAIL, SHIP_RAIL_WORN = tone(0x8C6A4A), tone(0xAA8763)
SHIP_POST = tone(0x7A5A3E)
SHIP_DECK = [tone(c) for c in (0xA67E5C, 0x9A7351, 0xB08A66, 0xA17957)]
SHIP_CABIN = [tone(c) for c in (0x9A7350, 0x8C6746, 0xA37B57)]
SHIP_ROOF = [tone(c) for c in (0xB48C68, 0xA8815E, 0xBC9670)]
SHIP_SPAR = tone(0x664A3A)
SHIP_IRON = tone(0x5A5E66)
SHIP_HOLD = tone(0x33251B)
SHIP_WET = tone(0x2E2A26)
SAIL_CLOTHS = [tone(c) for c in (0xF8DCBA, 0xF0D0AC, 0xFCE2C4, 0xF3D5B2)]
SAIL_STAIN = tone(0xDCB894)
STAY, STAY_DARK = tone(0x8A7458), tone(0x665442)

WHALER = PlankedHull(Livery(SHIP_PLANKS, SHIP_SEAM, SHIP_RAIL, SHIP_RAIL_WORN, SHIP_POST, SHIP_DECK), 1.02, 0.35,
                     lambda t: 0.185 + (0.07 * t ** 2.2 if t > 0 else 0.035 * t ** 2), deck=0.112, transom=0.72, strake=0.026, rail=0.028,
                     planks=5, strips=12, tail=0.2)
POOP_END, POOP_RISE = -0.36, 0.085  # the high stern bulwark runs from the stern to here, this far above the rail


def sail(p, foot, head, half, turn, belly):
    """A square sail on a mast at x = 0, bellied forward, sewn of level cloths of slightly different cream: half its width at
    the foot and the head (half), turned from square to the hull by turn, drawn from both sides."""
    cols, rows = 10, 12
    ax, az = math.sin(turn), math.cos(turn)  # along the yard
    nx, nz = math.cos(turn), -math.sin(turn)  # the way the wind blows it
    faces = []

    def at(i, j, d):
        u, v = i / cols * 2 - 1, j / rows
        w = (half[0] + (half[1] - half[0]) * v) * (1 - 0.07 * math.sin(math.pi * v))
        out = belly * (1 - u * u * 0.7) * math.sin(math.pi * (0.1 + 0.9 * (1 - v)) * 0.78) + d
        y = foot + (head - foot) * v + 0.035 * (1 - u * u) * (1 - v)
        return ax * w * u + nx * out, y, az * w * u + nz * out
    for j in range(rows):
        cloth = SAIL_CLOTHS[j // 3]
        for i in range(cols):
            rgb = shade(cloth, 0.93 if j % 3 == 0 else 1.0)  # the seam's doubled cloth
            for s, d in ((1, 0.0025), (-1, -0.0025)):
                faces.append(p.d.facet([at(i, j, d), at(i + 1, j, d), at(i + 1, j + 1, d), at(i, j + 1, d)], (nx * s, 0, nz * s), PAINT, rgb))
    p.d.smooth(faces)
    p.d.stain(faces, SAIL_STAIN, (0.09, 0.14, 0.09), amount=0.4, level=0.02)
    for u in (0, cols):  # the bolt ropes down its sides
        p.d.sweep([at(u, j, 0) for j in range(0, rows + 1, 2)], 0.005, PAINT, STAY, n=4)
    p.d.sweep([at(i, 0, 0) for i in range(0, cols + 1, 2)], 0.005, PAINT, STAY, n=4)
    return at(0, 0, 0), at(cols, 0, 0)


def poop(p):
    """The high bulwark round the stern: two planks above the rail with a rail of its own, sloping down at its forward end."""
    ts = [-1.0, -0.84, -0.67, -0.5, POOP_END - 0.04]
    x0, b0 = -WHALER.length / 2 - 0.012, WHALER.half(-1) + 0.01
    for s in (-1, 1):
        for t0, t1 in zip(ts, ts[1:]):
            for k in range(2):
                quad = []
                for t in (t0, t1) if k == 0 else (t0, t1):
                    y = WHALER.sheer(t) - 0.004
                    lean = 0.008 * k
                    quad.append(((WHALER.length / 2 * t, y + POOP_RISE * k / 2, WHALER.half(t) + 0.004 + lean),
                                 (WHALER.length / 2 * t, y + POOP_RISE * (k + 1) / 2, WHALER.half(t) + 0.004 + lean + 0.004)))
                ring = [quad[0][0], quad[1][0], quad[1][1], quad[0][1]]
                p.d.facet([(x, y, z * s) for x, y, z in ring], (0, 0, s), PAINT, shade(SHIP_PLANKS[1 - k], p.random.uniform(0.94, 1.06)))
                p.d.facet([(x, y, (z - 0.022) * s) for x, y, z in ring], (0, 0, -s), PAINT, shade(SHIP_PLANKS[k + 1], p.random.uniform(0.9, 1.0)))
        top = lambda t: (WHALER.length / 2 * t, WHALER.sheer(t) + POOP_RISE, s * WHALER.half(t))
        for t0, t1 in zip(ts, ts[1:]):
            p.d.block(top(t0), top(t1), 0.036, 0.018, PAINT, SHIP_RAIL, bevel=0.004, edge=SHIP_RAIL_WORN)
        # its forward end, a sloped plank down to the rail
        t = ts[-1]
        low = (WHALER.length / 2 * (POOP_END + 0.06), WHALER.sheer(POOP_END) + 0.002, s * WHALER.half(POOP_END))
        p.d.block(top(t), low, 0.036, 0.018, PAINT, SHIP_RAIL, bevel=0.004, edge=SHIP_RAIL_WORN)
        x, y, z = top(t)
        for d in (0.008, -0.012):
            p.d.facet([(x, y, z + s * d), (x, WHALER.sheer(t) - 0.004, z + s * d), (low[0], low[1], low[2] + s * d)], (0, 0, s if d > 0 else -s), PAINT, SHIP_PLANKS[1])
    y = WHALER.sheer(-1) - 0.004
    for x, side in ((x0, -1), (x0 + 0.03, 1)):
        for k in range(2):
            p.d.facet([(x, y + POOP_RISE * k / 2, -b0), (x, y + POOP_RISE * k / 2, b0), (x, y + POOP_RISE * (k + 1) / 2, b0), (x, y + POOP_RISE * (k + 1) / 2, -b0)],
                      (side, 0, 0), PAINT, SHIP_PLANKS[(1 - k) if side < 0 else k + 1])
    p.d.block((x0 + 0.014, y + POOP_RISE + 0.006, -b0 - 0.008), (x0 + 0.014, y + POOP_RISE + 0.006, b0 + 0.008), 0.042, 0.022, PAINT, SHIP_RAIL, bevel=0.005,
              edge=SHIP_RAIL_WORN, long=0.08)


def cabin(p):
    """The cabin aft: board walls with round portholes, a door, and a roof of planks curved like a barrel."""
    x0, x1, zz, low, eaves = -0.445, -0.235, 0.088, WHALER.deck, 0.24
    rng, up = p.random, (0, eaves - low, 0)
    for s in (-1, 1):
        a, b = (x0, low, s * zz), (x1, low, s * zz)
        p.d.boards(*((a, b) if s > 0 else (b, a)), up, 7, PAINT, SHIP_CABIN, SHIP_SEAM, rng=rng)
    p.d.boards((x1, low, zz), (x1, low, -zz), up, 7, PAINT, SHIP_CABIN, SHIP_SEAM, rng=rng)
    p.d.boards((x0, low, -zz), (x0, low, zz), up, 7, PAINT, SHIP_CABIN, SHIP_SEAM, rng=rng)
    for sx in (x0, x1):
        for s in (-1, 1):
            p.d.block((sx, low, s * zz), (sx, eaves, s * zz), 0.018, 0.018, PAINT, SHIP_POST, bevel=0.003, edge=SHIP_RAIL_WORN, up=(1, 0, 0))
    # the door and its frame
    p.d.boards((x1 + 0.003, low, 0.03), (x1 + 0.003, low, -0.03), (0, 0.108, 0), 3, PAINT, [SHIP_SPAR, shade(SHIP_SPAR, 1.15)], SHIP_SEAM)
    for a, b in (((low, 0.036), (low + 0.116, 0.036)), ((low, -0.036), (low + 0.116, -0.036)), ((low + 0.112, 0.04), (low + 0.112, -0.04))):
        p.d.bar((x1 + 0.004, *a), (x1 + 0.004, *b), 0.012, PAINT, SHIP_RAIL)
    p.d.tube((x1 + 0.002, low + 0.055, -0.02), (x1 + 0.012, low + 0.055, -0.02), 0.005, PAINT, SHIP_IRON, n=8)

    def porthole(centre, axis, out):
        cx, cy, cz = centre
        p.d.hoop(centre, 0.018, 0.0055, PAINT, SHIP_IRON, axis=axis, n=12, m=4)
        ring = [(math.cos(k * math.tau / 12) * 0.017, math.sin(k * math.tau / 12) * 0.017) for k in range(12)]
        p.d.facet([(cx + out * 0.002, cy + v, cz + u) if axis == "x" else (cx + u, cy + v, cz + out * 0.002) for u, v in ring],
                  (out, 0, 0) if axis == "x" else (0, 0, out), GLASS, PANE)
    for s in (-1, 1):
        porthole((x1 + 0.002, 0.198, s * 0.064), "x", 1)
        for x in (-0.395, -0.3):
            porthole((x, 0.198, s * (zz + 0.002)), "z", s)
    # the roof
    arch = lambda z: eaves + 0.012 + 0.03 * (1 - (z / (zz + 0.022)) ** 2)
    strips = 9
    edge = [-(zz + 0.022) + 2 * (zz + 0.022) * k / strips for k in range(strips + 1)]
    for k, (za, zb) in enumerate(zip(edge, edge[1:])):
        zm, slope = (za + zb) / 2, arch(zb) - arch(za)
        p.d.block((x0 - 0.02, (arch(za) + arch(zb)) / 2, zm), (x1 + 0.028, (arch(za) + arch(zb)) / 2, zm), math.hypot(zb - za, slope) - 0.001, 0.014, PAINT,
                  shade(SHIP_ROOF[k % 3], rng.uniform(0.95, 1.05)), bevel=0.0025, edge=SHIP_CABIN[1], up=(0, zb - za, -slope))
    for x in (x0 - 0.012, x1 + 0.02):  # the gable boards under its ends
        p.d.facet([(x, eaves - 0.004, -zz - 0.015), (x, eaves - 0.004, zz + 0.015)] + [(x, arch(z) - 0.004, z) for z in reversed(edge[1:-1])],
                  (1 if x > -0.3 else -1, 0, 0), PAINT, SHIP_RAIL)


def whaling_ship():
    """The whaler: a full brown planked hull with a high stern and a cabin, one tall mast with a great cream sail, a
    bowsprit and heavy rigging."""
    p = Part("ship", *WHALER_AT, WHALER_YAW, seed=13)
    deck, sheer, half = WHALER.deck, WHALER.sheer, lambda x: WHALER.half(x / WHALER.length * 2)
    rail_y = lambda x: sheer(x / WHALER.length * 2)
    WHALER.build(p)
    for s in (-1, 1):  # the wale: a stout pale timber along the side
        run = [WHALER.side(t, 0.3) for t in WHALER.STATIONS[:-1]]
        for (ax, ay, az), (bx, by, bz) in zip(run, run[1:]):
            for (y0, d0), (y1, d1), out, rgb in (((0.011, 0.0), (0.008, 0.014), (0, 1, 0), SHIP_RAIL_WORN), ((0.008, 0.014), (-0.01, 0.015), (0, 0, s), SHIP_RAIL),
                                                 ((-0.01, 0.015), (-0.013, 0.004), (0, -1, 0), SHIP_SEAM)):
                p.d.facet([(ax, ay + y0, s * (az + d0)), (bx, by + y0, s * (bz + d0)), (bx, by + y1, s * (bz + d1)), (ax, ay + y1, s * (az + d1))], out, PAINT, rgb)
    poop(p)
    cabin(p)
    # deck: a grating, the open hold in its coaming, casks, pin rails, and the bow's posts
    gx, gz, g = -0.135, -0.05, 0.05
    p.d.box(gx - g, gx + g, deck, deck + 0.003, gz - g, gz + g, PAINT, SHIP_HOLD)
    for k in range(5):
        d = (k - 2) * g / 2.5
        p.d.box(gx - g, gx + g, deck + 0.003, deck + 0.012, gz + d - 0.005, gz + d + 0.005, PAINT, SHIP_RAIL)
        p.d.box(gx + d - 0.005, gx + d + 0.005, deck + 0.003, deck + 0.013, gz - g, gz + g, PAINT, SHIP_RAIL_WORN)

    def coaming(x, z, a, b, h, w=0.014):
        for s in (-1, 1):
            p.d.slab(x - a - w, x + a + w, deck, deck + h, *sorted((z + s * b, z + s * (b + w))), PAINT, SHIP_RAIL, bevel=0.003, edge=SHIP_RAIL_WORN)
            p.d.slab(*sorted((x + s * a, x + s * (a + w))), deck, deck + h, z - b, z + b, PAINT, SHIP_RAIL, bevel=0.003, edge=SHIP_RAIL_WORN)
    coaming(gx, gz, g, g, 0.018)
    p.d.box(0.13, 0.225, deck, deck + 0.002, -0.05, 0.05, PAINT, SHIP_HOLD)
    coaming(0.1775, 0, 0.048, 0.05, 0.03)
    for x, z in ((-0.14, 0.095), (-0.085, 0.118), (-0.075, 0.065)):
        p.d.revolve(x, z, [(0.023, deck), (0.029, deck + 0.02), (0.03, deck + 0.03), (0.028, deck + 0.042), (0.023, deck + 0.06), (0.019, deck + 0.06), (0.0, deck + 0.057)],
                    14, lambda i, k: (PAINT, SHIP_IRON if k in (0, 3) else shade(SHIP_CABIN[i % 3], 1.0 if k < 4 else 1.25)), smooth=True)
    for x, z in ((0.33, 0.055), (0.33, -0.055), (0.43, 0.0)):
        p.d.block((x, deck, z), (x, deck + 0.13, z), 0.028, 0.028, PAINT, SHIP_POST, bevel=0.004, edge=SHIP_RAIL_WORN, up=(1, 0, 0))
        p.d.slab(x - 0.018, x + 0.018, deck + 0.125, deck + 0.14, z - 0.018, z + 0.018, PAINT, SHIP_RAIL, bevel=0.003, edge=SHIP_RAIL_WORN)
    p.d.tube((0.33, deck + 0.09, -0.09), (0.33, deck + 0.09, 0.09), 0.015, PAINT, SHIP_SPAR, n=12)
    coil(p, 0.265, deck, -0.085, 0.034, (2, 1), thick=0.0065, n=12)
    # bowsprit between two knees, with its lashing
    root, tip = (0.4, rail_y(0.4) + 0.012, 0.0), (0.7, 0.3, 0.0)
    p.d.tube(root, tip, 0.021, PAINT, SHIP_SPAR, n=12, r_end=0.014)
    for s in (-1, 1):
        p.d.block((0.44, rail_y(0.5) - 0.01, s * 0.05), (0.575, 0.258, s * 0.018), 0.022, 0.026, PAINT, SHIP_POST, bevel=0.004, edge=SHIP_RAIL_WORN)
    for x in (0.672, 0.684):
        p.d.hoop((x, 0.2955, 0), 0.018, 0.0055, PAINT, SHIP_IRON, axis="x", n=12, m=4)
    # mast and yard
    top, yard, turn = 1.04, 0.87, 1.02
    p.d.sweep([(0, deck, 0), (0, 0.5, 0), (0, top, 0)], lambda i: (0.027, 0.024, 0.015)[i], PAINT, SHIP_SPAR, n=16, smooth=True)
    p.d.revolve(0, 0, [(0.05, deck), (0.05, deck + 0.016), (0.034, deck + 0.026), (0.026, deck + 0.026)], 16, lambda i, k: (PAINT, SHIP_POST), smooth=True)
    for y, r in ((deck + 0.09, 0.028), (0.64, 0.026), (0.925, 0.022), (0.94, 0.022)):
        p.d.hoop((0, y, 0), r, 0.0055, PAINT, SHIP_IRON, n=12, m=4)
    ux, uz = math.sin(turn), math.cos(turn)
    fx, fz = math.cos(turn) * 0.034, -math.sin(turn) * 0.034  # the yard hangs before the mast
    along = lambda t, y=yard: (ux * t + fx, y, uz * t + fz)
    reach = 0.285
    p.d.sweep([along(-reach), along(0), along(reach)], lambda i: (0.011, 0.018, 0.011)[i], PAINT, SHIP_SPAR, n=12, smooth=True)
    for t in (-0.25, -0.17, -0.08, 0.0, 0.08, 0.17, 0.25):
        a, b = along(t - 0.006), along(t + 0.006)
        p.d.tube(a, b, 0.021 if abs(t) < 0.1 else 0.0175, PAINT, STAY, n=10)
    with p.at(fx, 0, fz):
        clews = sail(p, 0.37, yard - 0.014, (0.285, 0.25), turn, 0.17)
    # rigging: stays to the bowsprit and the stern, lifts to the yard's ends, sheets, and ratlined shrouds to either rail
    heavy = lambda a, b, drop=0.0, r=0.0068: p.d.rope(sagging(a, b, drop, 4) if drop else [a, b], r, STAY, STAY_DARK, lay=0.09, n=5)
    crown = (0, 0.932, 0)
    heavy(along(reach - 0.012), tip)  # from the yard's leading end, clear of the sail
    heavy(tip, WHALER.side(1, 0.55), r=0.006)
    for s in (-1, 1):
        heavy(crown, (-0.49, sheer(-1) + POOP_RISE + 0.015, s * 0.115))
        heavy(crown, along(s * (reach - 0.012)), r=0.0055)
        corner = clews[0 if s < 0 else 1]
        corner = (corner[0] + fx, corner[1], corner[2] + fz)
        heavy(corner, (corner[0] - 0.05, rail_y(-0.05) + 0.004, math.copysign(half(-0.05) - 0.012, corner[2])), 0.012, r=0.0055)
        feet = [(x, rail_y(x) - 0.012, s * (half(x) + 0.026)) for x in (-0.175, -0.13, -0.085, -0.04)]
        p.d.slab(-0.205, -0.01, rail_y(-0.08) - 0.03, rail_y(-0.08) - 0.014, *sorted((s * (half(-0.08) + 0.006), s * (half(-0.08) + 0.042))), PAINT, SHIP_RAIL, bevel=0.003,
                 edge=SHIP_RAIL_WORN)
        head = (-0.012, 0.64, s * 0.018)
        spot = lambda q, k: tuple(u + (v - u) * k for u, v in zip(q, head))
        for q in feet:
            p.d.sweep([spot(q, 0.09), head], 0.0052, PAINT, STAY, n=5)
            p.d.sweep([q, spot(q, 0.06), spot(q, 0.11)], lambda i: (0.007, 0.0092, 0.006)[i], PAINT, STAY_DARK, n=5)  # the deadeye
        for k in range(1, 8):
            p.d.sweep([spot(feet[0], 0.1 * k + 0.05), spot(feet[-1], 0.1 * k + 0.05)], 0.0036, PAINT, STAY_DARK, n=4)
        # pins in the rail with rope on them
        for x in (0.1, 0.2):
            z = s * (half(x) - 0.034)
            p.d.slab(x - 0.026, x + 0.026, deck + 0.045, deck + 0.055, *sorted((z, z - s * 0.012)), PAINT, SHIP_RAIL, bevel=0.002)
            for dx in (-0.013, 0.013):
                p.d.tube((x + dx, deck + 0.02, z - s * 0.006), (x + dx, deck + 0.068, z - s * 0.006), 0.005, PAINT, STAY, n=6)
    return p.weather(vary=0.14, size=0.1, foot=0.07, grime=SHIP_WET, dirt=0.6, fill=2.5)


WHALER_AT, WHALER_YAW = (-0.06, -0.6), -0.1


def ship_wash():
    p = Part("wash", *WHALER_AT, WHALER_YAW, seed=14)
    foam(p, WHALER.waterline(), gap=0.0, width=0.05, rgb=FOAM_SOFT, arcs=((0.0, 0.16), (0.18, 0.32), (0.34, 0.49), (0.51, 0.67), (0.69, 0.83), (0.85, 1.0)))
    foam(p, WHALER.waterline(), gap=0.062, width=0.02, rgb=FOAM_SOFT, arcs=((0.04, 0.15), (0.29, 0.38), (0.42, 0.49), (0.51, 0.59), (0.74, 0.85)))
    return p


SKIFF_PALE = [tone(c) for c in (0xF0E4C8, 0xE4D8BA, 0xEADEC2)]
LONGBOAT = PlankedHull(Livery(SKIFF_PALE, tone(0x8C8068), tone(0x7A5F58), tone(0xA08474), SHIP_POST, SHIP_DECK), 0.46, 0.165,
                       lambda t: 0.064 + 0.034 * t ** 2, deck=0.02, transom=0.34, strake=0.009, rail=0.011, planks=3, strips=5, gauge=0.45, tail=0.3)


def longboat():
    """The whaler's one small boat, pale, with its oars out, across the water from the ship."""
    p = Part("longboat", 0.06, 0.63, -0.16, seed=17)
    LONGBOAT.build(p)
    inside = lambda x: LONGBOAT.inner(x / LONGBOAT.length * 2)[2]
    for x in (-0.14, -0.05, 0.04, 0.125):
        p.d.slab(x - 0.016, x + 0.016, 0.043, 0.051, -inside(x), inside(x), PAINT, SHIP_RAIL, bevel=0.002, edge=SHIP_RAIL_WORN)
    for x in (-0.075, 0.015):
        for s in (-1, 1):
            z = LONGBOAT.half(x / LONGBOAT.length * 2)
            a, b = (x + 0.02, 0.092, s * (z - 0.05)), (x - 0.045, 0.02, s * (z + 0.075))
            p.d.tube(a, b, 0.0055, PAINT, SHIP_RAIL_WORN, n=8)
            p.d.block(b, (x - 0.066, 0.004, s * (z + 0.112)), 0.024, 0.006, PAINT, SHIP_RAIL_WORN, bevel=0.002)
            p.d.tube((x, 0.06, s * (z - 0.004)), (x, 0.078, s * (z - 0.004)), 0.005, PAINT, SHIP_IRON, n=6)
    coil(p, 0.175, 0.021, 0, 0.026, (2, 1), thick=0.005, n=12)
    return p.weather(vary=0.12, size=0.07, foot=0.03, grime=tone(0x6E6656), dirt=0.6, fill=2.4)


def longboat_wash():
    p = Part("skiff_wash", 0.06, 0.63, -0.16, seed=18)
    foam(p, LONGBOAT.waterline(), gap=0.0, width=0.026, rgb=FOAM_SOFT, arcs=((0.02, 0.23), (0.26, 0.48), (0.52, 0.74), (0.77, 0.98)))
    return p


def whaling_boats():
    """The ship along the back of the tile and its small boat at the front, with the whale, the tile's resource, between."""
    return [whaling_ship(), ship_wash(), longboat(), longboat_wash()]


# --- offshore platform ---------------------------------------------------------------------------------------------

# The rig of concept 1 (docs/resource-concepts/improvement_improvement_offshore_platform), a great storage drum in place of
# its crane.
RIG_YELLOW, RIG_YELLOW_WORN = tone(0xD8A32A), tone(0xE6C05E)
RIG_DECK = [tone(c) for c in (0x5F666F, 0x656D77, 0x596069, 0x69717A)]
RIG_FRAME, RIG_FRAME_WORN = tone(0x4C5560), tone(0x747D88)
RIG_DARK = tone(0x2C3036)
RIG_BASE, RIG_BASE_WORN = tone(0x74777A), tone(0x94979A)
RIG_LATTICE = tone(0xC2C6CB)
RIG_RED, RIG_RED_WORN = tone(0xB2443A), tone(0xCA6A5E)
RIG_WHITE, RIG_WHITE_DIM = tone(0xECEAE2), tone(0xD6D6D0)
RIG_PANE = tone(0x34404C)
RIG_GREEN, RIG_GREEN_WORN = tone(0x3F7F50), tone(0x6A9C74)
RIG_ORANGE, RIG_BLUE, RIG_LIME = tone(0xB85C38), tone(0x4F6E90), tone(0x5E8A4E)
RIG_RUST = tone(0x9A6240)
RIG_WET = tone(0x4A4A34)


def lattice_tower(p, x, z, base, top, y0, y1, kind, rgb, levels=4, leg=0.006, ring=0.004, brace=0.003, crossed=False):
    """A four-legged lattice tower tapering from base to top half widths, its bars as thick as leg, ring and brace: one
    diagonal in each panel, or two when crossed."""
    def corner(t, sx, sz):
        w = base + (top - base) * t
        return (x + sx * w, y0 + (y1 - y0) * t, z + sz * w)
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for sx, sz in corners:
        p.d.bar(corner(0, sx, sz), corner(1, sx, sz), leg, kind, rgb)
    for k in range(levels):
        t0, t1 = k / levels, (k + 1) / levels
        for i in range(4):
            a, b = corners[i], corners[(i + 1) % 4]
            p.d.bar(corner(t1, *a), corner(t1, *b), ring, kind, rgb)
            p.d.bar(corner(t0, *a), corner(t1, *b), brace, kind, rgb)
            if crossed:
                p.d.bar(corner(t0, *b), corner(t1, *a), brace, kind, rgb)


def container(p, x, z, y, rgb, yaw=0.0, L=0.11, w=0.05, h=0.052):
    """A ribbed steel box on the deck."""
    with p.at(x, y, z, yaw):
        p.d.slab(-L / 2, L / 2, 0, h, -w / 2, w / 2, PAINT, rgb, bevel=0.003, long=0.03)
        for k in range(6):
            u = (k - 2.5) * L / 6.4
            for s in (-1, 1):
                p.d.box(u - 0.004, u + 0.004, 0.005, h - 0.005, *sorted((s * w / 2, s * (w / 2 + 0.003))), PAINT, shade(rgb, 0.84))
            p.d.box(u - 0.004, u + 0.004, h, h + 0.002, -w / 2 + 0.005, w / 2 - 0.005, PAINT, shade(rgb, 1.12))


def storage_drum(p, x, z, y, r, h):
    """The giant oil drum on the platform's deck: white plates under a red band, with steel hoops, a coned lid with a hatch
    and a yellow stair winding up its side."""
    n = 40
    plates = lambda i, k: (PAINT, RIG_RED if k == 3 else shade(RIG_WHITE if (i // 5 + k) % 2 else RIG_WHITE_DIM, 1.0))
    wall = p.d.revolve(x, z, [(r, y + h * q) for q in (0.0, 0.2, 0.42, 0.62, 0.8, 1.0)], n, plates, smooth=True)
    p.d.stain(wall, RIG_RUST, (0.022, 0.16, 0.022), amount=0.5, level=0.1)
    lid = p.d.revolve(x, z, [(r + 0.004, y + h - 0.004), (r + 0.004, y + h + 0.006), (r - 0.006, y + h + 0.01), (r * 0.6, y + h + 0.024), (0.0, y + h + 0.036)], n,
                      lambda i, k: (PAINT, RIG_BASE_WORN if k < 2 else shade(RIG_WHITE_DIM, 0.94 + 0.08 * (i // 5 % 2))), smooth=True)
    p.d.stain(lid, RIG_RUST, (0.05, 0.05, 0.05), amount=0.3, level=0.12)
    for yy in (y + 0.006, y + h * 0.42, y + h * 0.62):
        p.d.revolve(x, z, [(r, yy - 0.006), (r + 0.006, yy - 0.004), (r + 0.006, yy + 0.004), (r, yy + 0.006)], n, lambda i, k: (PAINT, RIG_BASE_WORN), smooth=True)
    p.d.revolve(x + 0.02, z - 0.02, [(0.022, y + h + 0.02), (0.022, y + h + 0.044), (0.017, y + h + 0.049), (0.0, y + h + 0.049)], 18, lambda i, k: (PAINT, RIG_YELLOW), smooth=True)
    steps, a0, a1 = 14, math.radians(48), math.radians(182)
    spot = lambda t, d, up: (x + math.cos(a0 + (a1 - a0) * t) * (r + d), y + 0.012 + (h - 0.012) * t + up, z + math.sin(a0 + (a1 - a0) * t) * (r + d))
    for k in range(steps):
        t = (k + 0.5) / steps
        p.d.bar(spot(t, 0.0, 0), spot(t, 0.03, 0), 0.015, PAINT, RIG_YELLOW, h=0.006)
    for up, thick in ((-0.004, 0.0045), (0.036, 0.0035)):
        p.d.sweep([spot(k / 9, 0.031, up) for k in range(10)], thick, PAINT, RIG_YELLOW, n=5, smooth=True)
    for k in range(5):
        p.d.bar(spot(k / 4, 0.031, 0), spot(k / 4, 0.031, 0.036), 0.0045, PAINT, RIG_YELLOW)


def rig_block(p, x0, x1, z0, z1, y, h, rows, bands=False):
    """A white block of quarters: rows of dark panes, single or run together in bands, under a roof with a kerb."""
    p.m.box(x0, x1, y, y + h, z0, z1, PAINT, RIG_WHITE)
    glass = {"back": (PAINT, RIG_PANE), "reveal": (PAINT, RIG_BASE)}
    for k in range(rows):
        yy = y + h * (k + 0.42) / rows
        for face, at, a, b in (("+z", z1, x0, x1), ("+x", x1, z0, z1), ("-x", x0, z0, z1), ("-z", z0, x0, x1)):
            if bands:
                p.opening(face, a + 0.012, b - 0.012, yy, yy + 0.02, 0.008, at=at, **glass)
                continue
            for j in range(3):
                u = a + (b - a) * (j + 0.5) / 3
                p.opening(face, u - 0.0115, u + 0.0115, yy, yy + 0.02, 0.006, at=at, **glass)
        if k:
            for z in (z0, z1):
                p.d.box(x0 - 0.0015, x1 + 0.0015, y + h * k / rows, y + h * k / rows + 0.004, z - 0.0015, z + 0.0015, PAINT, RIG_WHITE_DIM)
            for x in (x0, x1):
                p.d.box(x - 0.0015, x + 0.0015, y + h * k / rows, y + h * k / rows + 0.004, z0, z1, PAINT, RIG_WHITE_DIM)
    p.d.slab(x0 - 0.004, x1 + 0.004, y + h - 0.002, y + h + 0.01, z0 - 0.004, z1 + 0.004, PAINT, RIG_WHITE_DIM, bevel=0.003, edge=RIG_WHITE, long=0.05)


def helipad(p, x, z, y, r):
    n = 36
    p.d.revolve(x, z, [(0.03, y - 0.05), (r * 0.8, y - 0.02), (r, y - 0.016), (r, y - 0.003), (r - 0.004, y)], n, lambda i, k: (PAINT, RIG_GREEN_WORN if k == 3 else shade(RIG_GREEN, 0.75 if k < 2 else 0.9)))
    top = p.d.revolve(x, z, [(r - 0.004, y), (r * 0.78, y), (r * 0.72, y), (r * 0.36, y), (0.0, y)], n, lambda i, k: (PAINT, RIG_YELLOW if k == 1 else RIG_GREEN))
    p.d.stain(top, RIG_GREEN_WORN, (0.06, 0.06, 0.06), amount=0.4, level=0.05)
    for a, b, c, d in ((-0.036, -0.02, -0.04, 0.04), (0.02, 0.036, -0.04, 0.04), (-0.02, 0.02, -0.008, 0.008)):
        p.d.box(x + a, x + b, y + 0.0008, y + 0.0022, z + c, z + d, PAINT, RIG_WHITE)


RIG_YAW = 0.52  # it stands on the tile's centre, in the middle of the slick it works
RIG_LEG = 0.208  # the legs stand this far to either side of its middle


def platform():
    """A square steel deck on four thick yellow legs: the derrick, white quarters under a green helipad, a second block and a
    giant storage drum."""
    p = Part("platform", yaw=RIG_YAW, seed=29)
    rng = p.random
    half, lower, deck, leg = 0.31, 0.225, 0.291, RIG_LEG
    for sx in (-1, 1):
        for sz in (-1, 1):
            tube = p.d.revolve(sx * leg, sz * leg, [(0.076, -0.14), (0.076, 0.0), (0.076, 0.022), (0.066, 0.034), (0.061, 0.036), (0.061, 0.12), (0.061, lower)],
                               24, lambda i, k: (PAINT, RIG_YELLOW_WORN if k in (2, 3) else shade(RIG_YELLOW, 0.95 + 0.08 * (i // 7 % 2))), smooth=True)
            p.d.stain(tube, RIG_RUST, (0.02, 0.12, 0.02), amount=0.55, level=0.12, seed=sx + 2 * sz)
    # the deck: chords round its edge with a truss of stout bars between them, over a dark belly
    p.d.box(-half + 0.03, half - 0.03, lower, deck - 0.006, -half + 0.03, half - 0.03, PAINT, RIG_DARK, bottom=True)
    p.d.box(-half + 0.012, half - 0.012, lower - 0.008, lower + 0.004, -half + 0.012, half - 0.012, PAINT, RIG_FRAME, bottom=True)
    bays = 8
    for turn in range(4):
        with p.at(yaw=turn * math.pi / 2):
            e = half - 0.01
            for y, h in ((lower + 0.004, 0.02), (deck - 0.011, 0.024)):
                p.d.block((-half, y, e), (half - 0.02, y, e), 0.02, h, PAINT, RIG_FRAME, bevel=0.004, edge=RIG_FRAME_WORN, long=0.21)
            for k in range(bays):
                x0, x1 = (-half + 0.012 + (2 * half - 0.034) * j / bays for j in (k, k + 1))
                y0, y1 = lower + 0.012, deck - 0.022
                p.d.bar((x0, y0, e), (x0, y1, e), 0.012, PAINT, RIG_FRAME)
                a, b = (y0, y1) if k % 2 else (y1, y0)
                p.d.bar((x0, a, e), (x1, b, e), 0.01, PAINT, shade(RIG_FRAME, 1.2))
            z = half - 0.007
            for y, r in ((deck + 0.038, 0.0042), (deck + 0.021, 0.003)):
                p.d.tube((-z, y, z), (z, y, z), r, PAINT, RIG_YELLOW, n=6, caps=False)
            for k in range(7):
                p.d.bar((-z + 2 * z * k / 7, deck, z), (-z + 2 * z * k / 7, deck + 0.038, z), 0.007, PAINT, RIG_YELLOW)
    # deck plates
    plates, tops = 8, []
    for i in range(plates):
        for j in range(plates):
            x0, x1, z0, z1 = (-half + 0.002 + (2 * half - 0.004) * q / plates for q in (i, i + 1, j, j + 1))
            tops.append(p.d.facet([(x0, deck, z0), (x1 - 0.002, deck, z0), (x1 - 0.002, deck, z1 - 0.002), (x0, deck, z1 - 0.002)], (0, 1, 0), PAINT,
                                  shade(rng.choice(RIG_DECK), rng.uniform(0.95, 1.05))))
    p.d.stain(tops, RIG_RUST, (0.09, 0.09, 0.09), amount=0.12, level=0.12)
    p.d.facet([(x, deck - 0.003, z) for x, z in ((-half, -half), (half, -half), (half, half), (-half, half))], (0, 1, 0), PAINT, RIG_DARK)
    # the derrick on its drill floor
    dx, dz = 0.0, -0.045
    p.d.slab(dx - 0.098, dx + 0.098, deck, deck + 0.05, dz - 0.098, dz + 0.098, PAINT, RIG_BASE, bevel=0.007, edge=RIG_BASE_WORN, long=0.05)
    base, mid, peak = deck + 0.05, deck + 0.31, deck + 0.56
    lattice_tower(p, dx, dz, 0.076, 0.044, base, mid, PAINT, RIG_LATTICE, levels=3, leg=0.012, ring=0.0075, brace=0.0065, crossed=True)
    lattice_tower(p, dx, dz, 0.04, 0.026, mid + 0.055, peak, PAINT, RIG_LATTICE, levels=3, leg=0.0105, ring=0.0065, brace=0.0055, crossed=True)
    p.d.tube((dx, base, dz), (dx, peak, dz), 0.011, PAINT, RIG_RED, n=12)
    w = 0.054
    for s in (-1, 1):  # the red work platform, open in the middle
        p.d.slab(dx - w, dx + w, mid - 0.006, mid + 0.056, *sorted((dz + s * w, dz + s * (w - 0.01))), PAINT, RIG_RED, bevel=0.003, edge=RIG_RED_WORN, long=0.03)
        p.d.slab(*sorted((dx + s * w, dx + s * (w - 0.01))), mid - 0.006, mid + 0.056, dz - w + 0.01, dz + w - 0.01, PAINT, RIG_RED, bevel=0.003, edge=RIG_RED_WORN, long=0.03)
    p.d.slab(dx - 0.037, dx + 0.037, peak - 0.002, peak + 0.024, dz - 0.037, dz + 0.037, PAINT, RIG_RED, bevel=0.004, edge=RIG_RED_WORN)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.d.bar((dx + sx * 0.024, peak + 0.022, dz + sz * 0.024), (dx + sx * 0.013, peak + 0.078, dz + sz * 0.013), 0.0085, PAINT, RIG_RED)
        p.d.slab(dx - 0.018, dx + 0.018, peak + 0.074, peak + 0.084, *sorted((dz + sx * 0.018, dz + sx * 0.009)), PAINT, RIG_RED, bevel=0.002, edge=RIG_RED_WORN)
        p.d.slab(*sorted((dx + sx * 0.018, dx + sx * 0.009)), peak + 0.074, peak + 0.084, dz - 0.009, dz + 0.009, PAINT, RIG_RED, bevel=0.002, edge=RIG_RED_WORN)
    # quarters under the helipad at the left, their air ducts and door
    qx0, qx1, qz0, qz1, qh = -0.285, -0.135, -0.1, 0.075, 0.13
    rig_block(p, qx0, qx1, qz0, qz1, deck, qh, 2)
    for k in range(3):
        x = qx0 + 0.03 + k * 0.032
        p.d.sweep([(x, deck + 0.05, qz1 - 0.004), (x, deck + 0.05, qz1 + 0.012), (x, deck + 0.045, qz1 + 0.026), (x, deck + 0.03, qz1 + 0.032), (x, deck, qz1 + 0.032)],
                  0.0095, PAINT, RIG_WHITE_DIM, n=10, smooth=True)
    p.d.box(qx1 - 0.036, qx1 - 0.016, deck, deck + 0.04, qz1, qz1 + 0.003, PAINT, RIG_RUST)
    helipad(p, qx0 + 0.012, -0.05, deck + qh + 0.034, 0.115)
    # the second block at the back, a mast and a dish on its roof
    rig_block(p, 0.12, 0.285, -0.285, -0.165, deck, 0.17, 3, bands=True)
    p.d.tube((0.225, deck + 0.175, -0.24), (0.225, deck + 0.25, -0.24), 0.005, PAINT, RIG_BASE_WORN, n=8)
    p.d.slab(0.178, 0.206, deck + 0.178, deck + 0.206, -0.25, -0.222, PAINT, RIG_BASE_WORN, bevel=0.003)
    # the giant drum, piped to the drill floor, and boxes of stores
    storage_drum(p, 0.168, 0.13, deck, 0.118, 0.185)
    p.d.sweep([(0.06, deck + 0.022, 0.03), (0.06, deck + 0.022, 0.075), (0.066, deck + 0.022, 0.09), (0.085, deck + 0.022, 0.1)], 0.012, PAINT, RIG_YELLOW, n=12, smooth=True)
    p.d.revolve(0.06, 0.066, [(0.016, deck), (0.016, deck + 0.01), (0.006, deck + 0.012), (0.006, deck + 0.05), (0.0, deck + 0.051)], 12, lambda i, k: (PAINT, RIG_BASE), smooth=True)
    p.d.hoop((0.06, deck + 0.046, 0.066), 0.015, 0.0035, PAINT, RIG_RED, n=14, m=5)
    container(p, -0.215, 0.205, deck, RIG_ORANGE, yaw=math.pi / 2)
    container(p, -0.158, 0.205, deck, RIG_BLUE, yaw=math.pi / 2)
    p.d.slab(-0.105, -0.015, deck, deck + 0.05, 0.215, 0.27, PAINT, RIG_LIME, bevel=0.004, edge=shade(RIG_LIME, 1.4), long=0.03)
    p.d.slab(-0.075, -0.045, deck + 0.05, deck + 0.056, 0.23, 0.255, PAINT, shade(RIG_LIME, 0.8), bevel=0.002)
    return p.weather(vary=0.1, size=0.1, foot=0.055, grime=RIG_WET, dirt=0.75, fill=2.5)


def rig_wash():
    p = Part("wash", yaw=RIG_YAW, seed=30)
    for sx in (-1, 1):
        for sz in (-1, 1):
            ring = circle(sx * RIG_LEG, sz * RIG_LEG, 0.076, 24)
            foam(p, ring, gap=0.0, width=0.024, rgb=FOAM_SOFT, arcs=((0.02, 0.24), (0.27, 0.5), (0.53, 0.72), (0.76, 0.98)))
            foam(p, ring, gap=0.03, width=0.012, rgb=FOAM_SOFT, arcs=((0.08, 0.28), (0.45, 0.62), (0.78, 0.92)))
    return p


def offshore_platform():
    return [platform(), rig_wash()]


# --- extraction facility -------------------------------------------------------------------------------------------

def pontoon_ring(p, x, z, r, y0=-0.03, y1=0.03):
    p.d.cylinder(x, z, r, r, y0, y1, PAINT, srgb(0x2E3236), n=16, top=(PAINT, srgb(0x3A3F44)))


# The floating works of concept 4 (docs/resource-concepts/improvement_improvement_extraction_facility).
DRUM_R, DRUM_H = 0.37, 0.205
DRUM_RED, DRUM_RED_WORN = tone(0xC4443B), tone(0xD8776C)
DRUM_WHITE, DRUM_WHITE_WORN = tone(0xE8E9E6), tone(0xF4F2EA)
DRUM_IRON, DRUM_IRON_WORN = tone(0x4B4E53), tone(0x74787E)
DRUM_DECK = [tone(c) for c in (0x6A6A6C, 0x727274, 0x636366)]
DRUM_YELLOW, DRUM_YELLOW_WORN = tone(0xDFA232), tone(0xEEC26A)
DOME_PANELS = [tone(c) for c in (0xEAEDF2, 0xDDE1E8, 0xE4E8EE)]
DRUM_BLACK = tone(0x24262A)
DRUM_RUST = tone(0x8C5B42)
DRUM_WET = tone(0x4A2A26)
PIPE_LEAD_AT = -1.95  # the way the sea pipe leaves the drum: between two of the methane's chunks of ice (EXTRACTION)


def drum_shell(p):
    """The red and white checked drum, its red foot at the water, an iron band under the rim and the deck inside it."""
    r, h, n = DRUM_R, DRUM_H, 48
    check = lambda i, odd: (i // 2 + odd) % 2 == 0
    wall = p.d.revolve(0, 0, [(r - 0.012, -0.06), (r - 0.004, 0.0), (r - 0.002, 0.05), (r, 0.052), (r, 0.095), (r, h - 0.058)], n,
                       lambda i, k: (PAINT, DRUM_RED if k < 3 or check(i, 0) else DRUM_WHITE), smooth=True)
    wall += p.d.revolve(0, 0, [(r, h - 0.045), (r, h - 0.006)], n, lambda i, k: (PAINT, DRUM_RED if check(i, 1) else DRUM_WHITE), smooth=True)
    p.d.stain(wall, DRUM_RUST, (0.03, 0.14, 0.03), amount=0.5, level=0.12)
    p.d.revolve(0, 0, [(r, h - 0.006), (r - 0.007, h)], n, lambda i, k: (PAINT, DRUM_RED_WORN if check(i, 1) else DRUM_WHITE_WORN))
    rim = p.d.revolve(0, 0, [(r - 0.007, h), (r * 0.865, h), (r * 0.855, h - 0.014)], n, lambda i, k: (PAINT, (DRUM_RED if check(i, 1) else DRUM_WHITE) if k == 0 else DRUM_IRON))
    p.d.stain(rim, DRUM_RUST, (0.05, 0.05, 0.05), amount=0.25, level=0.12, seed=1)
    p.d.revolve(0, 0, [(r, h - 0.062), (r + 0.008, h - 0.059), (r + 0.008, h - 0.046), (r, h - 0.043)], n, lambda i, k: (PAINT, DRUM_IRON_WORN if k == 2 else DRUM_IRON), smooth=True)
    deck = p.d.revolve(0, 0, [(r * 0.855, h - 0.014), (r * 0.74, h - 0.014), (r * 0.6, h - 0.014)], n, lambda i, k: (PAINT, DRUM_DECK[(i // 4 + k) % 3]))
    p.d.stain(deck, DRUM_RUST, (0.07, 0.07, 0.07), amount=0.3, level=0.12, seed=2)
    # the railing
    ring = lambda y, count: [(math.cos((i + 0.5) * math.tau / count) * r * 0.965, y, math.sin((i + 0.5) * math.tau / count) * r * 0.965) for i in range(count)]
    for y, t in ((h + 0.052, 0.0055), (h + 0.029, 0.0042)):
        p.d.sweep(ring(y, 40), t, PAINT, DRUM_IRON, n=5, smooth=True, closed=True)
    for x, y, z in ring(h, 20):
        p.d.bar((x, y - 0.002, z), (x, y + 0.052, z), 0.009, PAINT, DRUM_IRON)


def drum_dome(p, base):
    """The white panelled dome on its dark foot, with a yellow stripe, an iron collar and the yellow crown."""
    r, n = 0.222, 48
    foot = lambda i, k: (PAINT, DRUM_IRON_WORN if k == 1 else DRUM_IRON)
    p.d.revolve(0, 0, [(r + 0.016, base), (r + 0.014, base + 0.034), (r + 0.006, base + 0.041), (r - 0.004, base + 0.041)], n, foot, smooth=True)
    rise = lambda t: (r * math.cos(t), base + 0.04 + 0.172 * math.sin(t))
    angles = (0.0, 0.13, 0.21, 0.36, 0.52, 0.69, 0.86, 1.03, 1.22)
    panels = p.d.revolve(0, 0, [rise(t) for t in angles], n,
                         lambda i, k: (PAINT, DRUM_YELLOW if k in (1,) else shade(DOME_PANELS[(i // 3 + k // 2) % 3], 0.97 + 0.03 * (i // 3 % 2))), smooth=True)
    p.d.stain(panels, tone(0xB4B2AC), (0.05, 0.1, 0.05), amount=0.4, level=0.05)
    for i in range(16):  # the ribs between the panels
        a = i * math.tau / 16
        path = [(math.cos(a) * q[0], q[1] + 0.0005, math.sin(a) * q[0]) for q in (rise(t) for t in (0.26, 0.5, 0.75, 1.0, 1.2))]
        p.d.sweep(path, 0.0022, PAINT, tone(0xC2C6CE), n=4, caps=False)
    top = rise(angles[-1])[1]
    p.d.revolve(0, 0, [(0.086, top - 0.01), (0.086, top + 0.008), (0.078, top + 0.018), (0.056, top + 0.018), (0.054, top + 0.01)], 32, foot, smooth=True)
    p.d.revolve(0, 0, [(0.054, top + 0.008), (0.05, top + 0.026), (0.042, top + 0.033), (0.02, top + 0.037), (0.0, top + 0.037)], 32,
                lambda i, k: (PAINT, DRUM_YELLOW_WORN if k == 1 else DRUM_YELLOW), smooth=True)
    p.d.hoop((0, top + 0.03, 0), 0.03, 0.0055, PAINT, DRUM_YELLOW_WORN, axis="y", n=16, m=6, arc=(0.3, 2.9))


def dome_vent(p, angle, base, frame, worn, louvres):
    """A housing leaning against the dome, facing out at angle: two cheeks and a head round dark louvres, or a plain lid with
    two raised vents."""
    profile = [(0.283, base), (0.283, base + 0.035), (0.235, base + 0.158), (0.212, base + 0.185), (0.17, base + 0.185), (0.17, base)]
    inset = [(x - 0.014, y - (0.006 if y > base + 0.1 else 0)) for x, y in profile[:4]] + [(0.17, base + 0.179), (0.17, base)]
    face = lambda t, d: (0.283 - 0.048 * t + d * 0.93, base + 0.035 + 0.123 * t + d * 0.36)  # up the sloping front, d out of it
    with p.at(yaw=angle):
        if not louvres:
            p.d.plate(profile, -0.056, 0.056, PAINT, frame, bevel=0.007, edge=worn)
            for t in (0.32, 0.68):
                (xa, ya), (xb, yb) = face(t - 0.09, 0.002), face(t + 0.09, 0.002)
                up = (xb - xa, yb - ya, 0)
                p.d.block(((xa + xb) / 2, (ya + yb) / 2, -0.034), ((xa + xb) / 2, (ya + yb) / 2, 0.034), 0.014, 0.022, PAINT, worn, bevel=0.004, edge=shade(worn, 1.2), up=up)
            return
        for s in (-1, 1):
            p.d.plate(profile, *sorted((s * 0.058, s * 0.039)), PAINT, frame, bevel=0.005, edge=worn)
        p.d.plate(inset, -0.04, 0.04, PAINT, DRUM_BLACK, bevel=0.001)
        (xa, ya), (xb, yb) = face(0.93, -0.004), face(0.06, -0.004)
        for x, y, h in ((xa, ya, 0.032), (xb, yb, 0.022)):
            p.d.block((x, y, -0.04), (x, y, 0.04), 0.02, h, PAINT, frame, bevel=0.004, edge=worn, up=(-0.36, 0.93, 0))
        p.d.slab(0.168, 0.216, base + 0.174, base + 0.188, -0.04, 0.04, PAINT, frame, bevel=0.004, edge=worn)
        for k in range(5):
            x, y = face(0.2 + 0.14 * k, -0.007)
            p.d.block((x, y, -0.039), (x, y, 0.039), 0.017, 0.006, PAINT, DRUM_IRON_WORN, bevel=0.0015, up=(0.6, 0.8, 0))


def drum_gear(p, base):
    """What stands on the deck: a gas tank, stub pipes, a winch, a bollard and the radio mast with its dish."""
    x, y, z = -0.272, base + 0.04, 0.085
    ends = [(0.0, -0.062), (0.018, -0.058), (0.029, -0.046), (0.032, -0.03), (0.032, 0.03), (0.029, 0.046), (0.018, 0.058), (0.0, 0.062)]
    with p.at(x, 0, z, 0.35):
        p.d.revolve_z(0, y, ends, 24, PAINT, lambda i, k: DRUM_WHITE if k == 3 else DRUM_YELLOW)
        for dz in (-0.03, 0.03):
            p.d.revolve_z(0, y, [(0.032, dz - 0.005), (0.0345, dz - 0.004), (0.0345, dz + 0.004), (0.032, dz + 0.005)], 24, PAINT, lambda i, k: DRUM_IRON)
            p.d.slab(-0.024, 0.024, base, base + 0.016, dz - 0.006, dz + 0.006, PAINT, DRUM_IRON, bevel=0.002)
    for x in (0.0, 0.044):
        p.d.sweep([(x, base, 0.288), (x, base + 0.028, 0.288), (x, base + 0.042, 0.282), (x, base + 0.05, 0.268), (x, base + 0.05, 0.225)], 0.0135, PAINT, DRUM_YELLOW, n=14, smooth=True)
        for y0, y1 in ((0.0, 0.009), (0.024, 0.031)):
            p.d.tube((x, base + y0, 0.288), (x, base + y1, 0.288), 0.0185, PAINT, DRUM_YELLOW_WORN, n=14)
    p.d.revolve(-0.045, 0.278, [(0.017, base), (0.017, base + 0.036), (0.012, base + 0.042), (0.0, base + 0.043)], 14, lambda i, k: (PAINT, DRUM_IRON_WORN), smooth=True)
    p.d.revolve(0.278, 0.03, [(0.034, base), (0.034, base + 0.012), (0.026, base + 0.016), (0.026, base + 0.04), (0.031, base + 0.044), (0.031, base + 0.056), (0.024, base + 0.062), (0.0, base + 0.062)],
                20, lambda i, k: (PAINT, DRUM_IRON_WORN if k in (3, 6) else DRUM_IRON), smooth=True)
    p.d.slab(0.256, 0.3, base + 0.06, base + 0.07, 0.024, 0.036, PAINT, DRUM_IRON_WORN, bevel=0.002)
    mx, mz = -0.175, -0.215
    p.d.slab(mx - 0.036, mx + 0.036, base, base + 0.02, mz - 0.036, mz + 0.036, PAINT, DRUM_IRON, bevel=0.004, edge=DRUM_IRON_WORN)
    lattice_tower(p, mx, mz, 0.027, 0.013, base + 0.018, base + 0.23, PAINT, DRUM_IRON, levels=4, leg=0.0085, ring=0.0058, brace=0.0052, crossed=True)
    p.d.slab(mx - 0.017, mx + 0.017, base + 0.226, base + 0.236, mz - 0.017, mz + 0.017, PAINT, DRUM_IRON, bevel=0.002, edge=DRUM_IRON_WORN)
    p.d.tube((mx, base + 0.23, mz), (mx, base + 0.385, mz), 0.0062, PAINT, DRUM_IRON, n=10, r_end=0.004)
    p.d.revolve(mx, mz, [(0.004, base + 0.38), (0.0085, base + 0.386), (0.0085, base + 0.393), (0.0, base + 0.4)], 10, lambda i, k: (GLOW, srgb(0xFFD9C8)), smooth=True)
    with p.at(mx, base + 0.215, mz, 0.5):
        p.d.bar((0, 0, 0), (0, 0, 0.03), 0.009, PAINT, DRUM_IRON)
        p.d.revolve_z(0, 0, [(0.008, 0.026), (0.026, 0.034), (0.036, 0.046), (0.033, 0.047), (0.022, 0.039), (0.0, 0.034)], 20, PAINT,
                      lambda i, k: DRUM_WHITE if k < 3 else tone(0xC9CCD0))


def sea_pipe(p):
    """The great pipe out of the drum's side, over a bend and down into the sea."""
    r, y, bore, bend = DRUM_R, 0.118, 0.044, 0.075
    with p.at(yaw=PIPE_LEAD_AT):
        p.d.tube((r - 0.02, y, 0), (r + 0.018, y, 0), 0.066, PAINT, DRUM_IRON, n=28)
        p.d.tube((r + 0.018, y, 0), (r + 0.024, y, 0), 0.066, PAINT, DRUM_IRON_WORN, n=28, r_end=0.059)
        arc = [(r + 0.024 + bend * math.sin(t), y - bend * (1 - math.cos(t)), 0) for t in (math.pi / 2 * k / 7 for k in range(8))]
        x = arc[-1][0]
        p.d.sweep([(r, y, 0)] + arc + [(x, -0.09, 0)], bore, PAINT, lambda i, k: DRUM_IRON if i % 3 else shade(DRUM_IRON, 1.16), n=24, smooth=True)
        p.d.revolve(x, 0, [(bore, 0.016), (bore + 0.009, 0.018), (bore + 0.009, 0.036), (bore, 0.039)], 24, lambda i, k: (PAINT, DRUM_IRON_WORN if k == 2 else DRUM_IRON), smooth=True)
        return x


def extraction_drum():
    """A great floating drum in red and white checks with a dark deck: a white dome with vents and a yellow crown stands on
    it, with a railing, a radio mast, a tank and a pipe down into the sea. It stands on the tile's centre, in the slick or the
    ring of gas ice it works (EXTRACTION)."""
    p = Part("drum", seed=37)
    base = DRUM_H - 0.014
    drum_shell(p)
    drum_dome(p, base)
    dome_vent(p, -0.82, base, DRUM_IRON, DRUM_IRON_WORN, louvres=False)
    for angle in (-2.12, 1.03):
        dome_vent(p, angle, base, DRUM_YELLOW, DRUM_YELLOW_WORN, louvres=True)
    drum_gear(p, base)
    sea_pipe(p)
    return p.weather(vary=0.1, size=0.1, foot=0.05, grime=DRUM_WET, dirt=0.7, fill=2.5)


def drum_wash():
    p = Part("wash", seed=38)
    ring = circle(0, 0, DRUM_R - 0.004, 48)
    foam(p, ring, gap=0.0, width=0.034, rgb=FOAM_SOFT, arcs=((0.0, 0.15), (0.17, 0.33), (0.35, 0.49), (0.52, 0.66), (0.69, 0.83), (0.85, 0.99)))
    foam(p, ring, gap=0.048, width=0.02, rgb=FOAM_SOFT, arcs=((0.02, 0.1), (0.2, 0.29), (0.46, 0.55), (0.62, 0.7), (0.86, 0.94)))
    x = DRUM_R + 0.024 + 0.075
    c, s = math.cos(PIPE_LEAD_AT), math.sin(PIPE_LEAD_AT)
    foam(p, circle(x * c, -x * s, 0.045, 20), gap=0.0, width=0.022, rgb=FOAM_SOFT, arcs=((0.02, 0.3), (0.36, 0.62), (0.68, 0.96)))
    return p


def extraction_facility():
    return [extraction_drum(), drum_wash()]


# --- sea air defence -----------------------------------------------------------------------------------------------

def hex_barge(p, r, h, rgb=CONCRETE):
    ring = lambda rr, y: [(math.cos(i * math.tau / 6 + math.pi / 6) * rr, y, math.sin(i * math.tau / 6 + math.pi / 6) * rr)
                          for i in range(6)]
    p.m.loft([ring(r * 0.95, -0.04), ring(r, 0.0), ring(r, h * 0.6), ring(r * 0.93, h)], ASHLAR, rgb,
             top=(PAINT, shade(rgb, 0.9)))
    p.d.loft([ring(r * 1.01, -0.006), ring(r * 1.01, 0.012)], PAINT, srgb(0x2E3236), cap0=False, cap1=False)


def gun_turret(p, x, z, yaw, y):
    with p.at(x, y, z, yaw):
        p.d.cylinder(0, 0, 0.04, 0.036, 0.0, 0.016, METAL, NAVY_DARK, n=12)
        p.d.hull([(-0.035, 0.016, -0.03), (0.03, 0.016, -0.03), (-0.035, 0.016, 0.03), (0.03, 0.016, 0.03),
                  (-0.03, 0.06, -0.025), (0.015, 0.06, -0.025), (-0.03, 0.06, 0.025), (0.015, 0.06, 0.025),
                  (0.04, 0.035, -0.02), (0.04, 0.035, 0.02)], METAL, NAVY, top=(PAINT, shade(NAVY, 0.9)))
        for s in (-1, 1):
            p.d.tube((0.03, 0.042, s * 0.011), (0.12, 0.075, s * 0.011), 0.0055, METAL, STEEL_DARK, n=6)


def gun_barge():
    p = Part("gun_barge", -0.06, -0.36, seed=59)
    hex_barge(p, 0.2, 0.06)
    p.m.box(-0.07, 0.05, 0.06, 0.1, -0.06, 0.04, ASHLAR, CONCRETE, bevel=0.003, top=(PAINT, shade(CONCRETE, 0.85)))
    p.opening("+z", -0.03, 0.01, 0.06, 0.09, 0.008, back=(METAL, STEEL_DARK), reveal=(ASHLAR, CONCRETE), at=0.04)
    gun_turret(p, -0.12, 0.06, 0.5, 0.06)
    gun_turret(p, 0.11, 0.07, 0.9, 0.06)
    gun_turret(p, -0.01, -0.02, 0.3, 0.1)
    # radar dome and railings
    p.d.cylinder(0.12, -0.1, 0.02, 0.02, 0.06, 0.08, METAL, NAVY, n=10)
    p.d.loft([[(0.12 + math.cos(i * math.tau / 10) * 0.028 * math.cos(t), 0.08 + 0.028 * math.sin(t),
                -0.1 + math.sin(i * math.tau / 10) * 0.028 * math.cos(t)) for i in range(10)]
              for t in (0.0, 0.7, 1.3)], PAINT, WHITE)
    return p


def missile_barge():
    p = Part("missiles", -0.46, 0.2, 0.4, seed=61)
    hex_barge(p, 0.13, 0.05)
    p.m.box(-0.06, 0.06, 0.05, 0.08, -0.05, 0.05, METAL, NAVY, bevel=0.003)
    with p.at(0, 0.08, 0, 0.0):
        for k in range(3):
            z = (k - 1) * 0.03
            a, b = (-0.05, 0.0, z), (0.1, 0.1, z)
            p.d.tube(a, b, 0.012, PAINT, WHITE, n=8)
            tip = (0.1 + 0.03 * 0.83, 0.1 + 0.03 * 0.55, z)
            p.d.tube(b, tip, 0.012, PAINT, RED, n=8, r_end=0.001)
            p.d.box(-0.06, -0.04, -0.005, 0.01, z - 0.016, z + 0.016, METAL, STEEL_DARK)
    return p


def radar_tower():
    p = Part("radar", 0.46, 0.12, seed=67)
    p.m.cylinder(0, 0, 0.09, 0.09, -0.04, 0.04, ASHLAR, CONCRETE, n=8, top=(PAINT, shade(CONCRETE, 0.85)))
    lattice_tower(p, 0, 0, 0.04, 0.015, 0.04, 0.3, METAL, STEEL, levels=4)
    # a tilted dish on top
    with p.at(0, 0.31, 0, 0.6):
        rings = [[(0.012 + 0.015 * t, math.sin(i * math.tau / 12) * 0.06 * t, math.cos(i * math.tau / 12) * 0.06 * t)
                  for i in range(12)] for t in (0.15, 0.6, 1.0)]
        p.d.loft(rings, PAINT, WHITE, cap0=True, cap1=False)
        p.d.tube((0.0, 0.0, 0.0), (0.05, 0.0, 0.0), 0.004, METAL, STEEL, n=6)
    p.d.cylinder(0, 0, 0.004, 0.004, 0.3, 0.36, METAL, STEEL, n=6)
    p.d.cylinder(0, 0, 0.006, 0.006, 0.36, 0.37, GLOW, srgb(0xFF4A3A), n=6)
    return p


def sea_air_defense():
    return [gun_barge(), missile_barge(), radar_tower()]


# --- sea fort (energy shield) -----------------------------------------------------------------------------------------

PYLON_R = 0.56


def pylon(name, x, z):
    """A slim white pylon on a dark float, teal light strips and a glowing crown."""
    p = Part(name, x, z, seed=71)
    p.d.cylinder(0, 0, 0.055, 0.055, -0.04, 0.025, PAINT, srgb(0x2E3236), n=12, top=(PAINT, srgb(0x3A3F44)))
    p.m.cylinder(0, 0, 0.04, 0.024, 0.025, 0.24, PAINT, WHITE, n=8, caps=False)
    for a in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
        with p.at(0, 0, 0, a):
            p.d.box(-0.006, 0.006, 0.06, 0.2, 0.032 - 0.004 - 0.012 * 0.5, 0.036, GLOW, TEAL)
    p.d.cylinder(0, 0, 0.028, 0.028, 0.24, 0.255, METAL, STEEL, n=8)
    p.d.cylinder(0, 0, 0.02, 0.016, 0.255, 0.3, GLOW, TEAL, n=8)
    p.d.cylinder(0, 0, 0.022, 0.0, 0.3, 0.32, METAL, STEEL, n=8)
    return p


def generator():
    p = Part("generator", 0.0, -0.02, seed=73)
    r = 0.15
    pontoon_ring(p, 0, 0, r + 0.02)
    p.m.cylinder(0, 0, r, r * 0.95, 0.03, 0.07, PAINT, WHITE, n=16, top=(PAINT, PALE))
    p.d.cylinder(0, 0, r + 0.004, r + 0.004, 0.045, 0.055, PAINT, YELLOW, n=16, caps=False)
    p.d.cylinder(0, 0, 0.07, 0.07, 0.07, 0.17, GLASS, TEAL_GLASS, n=12, caps=False)
    p.d.cylinder(0, 0, 0.04, 0.04, 0.07, 0.16, GLOW, TEAL, n=10)
    for i in range(6):
        a = i * math.tau / 6
        p.d.bar((math.cos(a) * 0.072, 0.07, math.sin(a) * 0.072), (math.cos(a) * 0.072, 0.17, math.sin(a) * 0.072),
                0.008, PAINT, WHITE)
    p.d.cylinder(0, 0, 0.085, 0.05, 0.17, 0.2, PAINT, WHITE, n=12)
    p.d.cylinder(0, 0, 0.004, 0.004, 0.2, 0.27, METAL, STEEL, n=6)
    # catwalk arms toward three of the pylons
    for i in range(3):
        a = math.pi / 6 + i * math.tau / 3
        with p.at(0, 0, 0, -a):
            p.d.box(r - 0.01, PYLON_R - 0.06, 0.06, 0.07, -0.012, 0.012, METAL, STEEL)
            p.d.box(r - 0.01, PYLON_R - 0.06, 0.08, 0.084, 0.012, 0.015, METAL, STEEL)
    return p


def shield_ring():
    """Pipes joining the pylons at mid height, and a faint glowing band between them."""
    p = Part("shield", 0.0, 0.0, seed=79)
    pts = [(math.cos(math.pi / 6 + i * math.tau / 6) * PYLON_R, math.sin(math.pi / 6 + i * math.tau / 6) * PYLON_R)
           for i in range(6)]
    for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
        p.d.tube((ax, 0.12, az), (bx, 0.12, bz), 0.008, PAINT, PALE, n=6)
        p.d.tube((ax, 0.22, az), (bx, 0.22, bz), 0.003, GLOW, TEAL, n=4)
    return p


def sea_fort():
    parts = []
    for i in range(6):
        a = math.pi / 6 + i * math.tau / 6
        parts.append(pylon(f"pylon_{i}", math.cos(a) * PYLON_R, math.sin(a) * PYLON_R))
    parts.append(generator())
    parts.append(shield_ring())
    return parts


# --- submerged town ------------------------------------------------------------------------------------------------

def glass_dome(name, x, z, r, seed, towers=()):
    """A glass dome on a white rim just above the water, with little white blocks and green inside it."""
    p = Part(name, x, z, seed=seed)
    rng = random.Random(seed)
    p.m.cylinder(0, 0, r + 0.012, r + 0.012, -0.06, 0.02, PAINT, WHITE, n=18, top=(PAINT, srgb(0x6E9A5A)))
    p.d.cylinder(0, 0, r + 0.014, r + 0.014, 0.0, 0.01, GLASS, PANE, n=18, caps=False)
    for _ in range(5):
        bx, bz = rng.uniform(-r * 0.5, r * 0.5), rng.uniform(-r * 0.5, r * 0.5)
        bh = rng.uniform(0.02, 0.05)
        p.d.box(bx - 0.014, bx + 0.014, 0.02, 0.02 + bh, bz - 0.012, bz + 0.012, PAINT, WHITE, top=(PAINT, PALE))
    for tx, tz, th in towers:
        p.d.box(tx - 0.012, tx + 0.012, 0.02, th, tz - 0.012, tz + 0.012, PAINT, WHITE, top=(PAINT, PALE))
    rings = [(r * math.cos(t), 0.02 + r * 0.85 * math.sin(t)) for t in (0.0, 0.5, 0.95, 1.3)]
    p.d.loft([[(math.cos(i * math.tau / 18) * rr, y, math.sin(i * math.tau / 18) * rr) for i in range(18)]
              for rr, y in rings], GLASS, srgb(0x6FAAB4), cap0=False, cap1=True)
    for i in range(6):
        a = i * math.tau / 6
        for (ra, ya), (rb, yb) in zip(rings, rings[1:]):
            p.d.bar((math.cos(a) * (ra + 0.002), ya, math.sin(a) * (ra + 0.002)),
                    (math.cos(a) * (rb + 0.002), yb, math.sin(a) * (rb + 0.002)), 0.005, PAINT, WHITE)
    p.d.cylinder(0, 0, 0.012, 0.008, rings[-1][1] - 0.004, rings[-1][1] + 0.02, PAINT, WHITE, n=8)
    return p


def city_tower(name, x, z, h, r, seed):
    p = Part(name, x, z, seed=seed)
    p.m.cylinder(0, 0, r * 1.5, r * 1.5, -0.12, 0.03, PAINT, WHITE, n=12, top=(PAINT, PALE))
    p.m.cylinder(0, 0, r, r * 0.9, 0.03, h, PAINT, WHITE, n=12, caps=False)
    for a in (0.0, 2.1, 4.2):
        with p.at(0, 0, 0, a):
            p.opening("+z", -r * 0.45, r * 0.45, 0.06, h - 0.04, 0.008, back=(GLASS, TEAL_GLASS), reveal=(PAINT, PALE),
                      at=r * 0.93)
    p.d.cylinder(0, 0, r * 1.15, r * 1.15, h, h + 0.016, PAINT, PALE, n=12)
    p.d.cylinder(0, 0, r * 0.6, r * 0.3, h + 0.016, h + 0.05, PAINT, WHITE, n=12)
    p.d.cylinder(0, 0, 0.003, 0.003, h + 0.05, h + 0.1, METAL, STEEL, n=6)
    p.d.cylinder(0, 0, 0.006, 0.006, h + 0.1, h + 0.11, GLOW, TEAL, n=6)
    return p


def landing_deck(name, x, z, yaw):
    p = Part(name, x, z, yaw, seed=83)
    w, d = 0.2, 0.14
    p.m.box(-w / 2, w / 2, -0.05, 0.025, -d / 2, d / 2, PAINT, srgb(0xD8D4C8), bevel=0.004,
            top=(PAINT, srgb(0x9EA4A8)))
    p.d.box(-w / 2 + 0.015, w / 2 - 0.015, 0.025, 0.026, -d / 2 + 0.015, d / 2 - 0.015, PAINT, YELLOW)
    p.d.box(-w / 2 + 0.02, w / 2 - 0.02, 0.026, 0.027, -d / 2 + 0.02, d / 2 - 0.02, PAINT, srgb(0x9EA4A8))
    p.d.box(-0.004, 0.004, 0.027, 0.028, -0.03, 0.03, PAINT, YELLOW)
    p.d.box(-0.03, 0.03, 0.027, 0.028, -0.004, 0.004, PAINT, YELLOW)
    return p


def tubes(links):
    """Glass tubes on white rings joining the domes and towers, just above the water."""
    p = Part("tubes", 0.0, 0.0, seed=89)
    for (ax, az), (bx, bz) in links:
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz)
        ux, uz = dx / L, dz / L
        a = (ax + ux * 0.08, 0.04, az + uz * 0.08)
        b = (bx - ux * 0.08, 0.04, bz - uz * 0.08)
        p.d.tube(a, b, 0.02, GLASS, srgb(0x6FAAB4), n=8, caps=False)
        k = max(2, int(L / 0.08))
        for i in range(k + 1):
            t = i / k
            c = tuple(a[j] + (b[j] - a[j]) * t for j in range(3))
            p.d.tube((c[0] - ux * 0.005, c[1], c[2] - uz * 0.005), (c[0] + ux * 0.005, c[1], c[2] + uz * 0.005), 0.023,
                     PAINT, WHITE, n=8)
    return p


def submerged_town():
    spots = {
        "dome_a": (-0.34, -0.28), "dome_b": (0.4, -0.22), "dome_c": (-0.4, 0.34),
        "tower_a": (0.02, -0.5), "tower_b": (0.52, 0.22), "deck": (0.16, 0.44),
    }
    links = [(spots["dome_a"], spots["tower_a"]), (spots["tower_a"], spots["dome_b"]),
             (spots["dome_b"], spots["tower_b"]), (spots["tower_b"], spots["deck"]),
             (spots["dome_a"], spots["dome_c"])]
    return [
        glass_dome("dome_a", *spots["dome_a"], 0.15, 97, towers=((0.04, -0.03, 0.12),)),
        glass_dome("dome_b", *spots["dome_b"], 0.11, 101),
        glass_dome("dome_c", *spots["dome_c"], 0.095, 103),
        city_tower("tower_a", *spots["tower_a"], 0.4, 0.04, 107),
        city_tower("tower_b", *spots["tower_b"], 0.3, 0.034, 109),
        landing_deck("deck", *spots["deck"], 0.3),
        tubes(links),
    ]


WATER = {"water": True}
# Boats ring the tile and leave this radius free round its centre for the resource they work (BonusSpot.Place).
BOATS = {**WATER, "lean": 0.0085, "centreRoom": 0.4}
# These stand on the centre with the resource round them (ImprovementRenderer.Resources.cs): in the whole of an oil slick,
# which bubbles no more, or inside a ring of the ice chunks the methane gas has frozen into.
ON_OIL = {"world:oil": {"room": 0.82, "without": "tar"}}
PLATFORM = {**WATER, "lean": 0, "resources": ON_OIL}
EXTRACTION = {**WATER, "lean": 0.0085, "resources": {**ON_OIL, "world:methane": {"room": 0.55, "ring": 0.44, "without": "bubbles"}}}

MODELS = {
    "improvement_improvement_fishing_boats": (fishing_boats, "tile", BOATS),
    "improvement_improvement_whaling_boats": (whaling_boats, "tile", BOATS),
    "improvement_improvement_offshore_platform": (offshore_platform, "tile", PLATFORM),
    "improvement_improvement_extraction_facility": (extraction_facility, "tile", EXTRACTION),
    "improvement_improvement_sea_air_defense": (sea_air_defense, "tile", WATER),
    # In disrepair its shield is down and two pylons are gone.
    "improvement_improvement_sea_fort": (sea_fort, "tile", {**WATER, "ruin": "shield,pylon_1,pylon_4"}),
    "improvement_improvement_submerged_town": (submerged_town, "tile", WATER),
}
