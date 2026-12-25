"""The ruins of a destroyed city, for the ages up to the industrial one (stone) and from the modern one on (concrete).

Only the ruined buildings are modelled: the game draws the ground, so there is no paving, earth or grass here, and the
streets are the gaps between the buildings. Each building is a part of its own that the game seats upright at its place,
on a footing deep enough for a hillside, with the heaps that lean on it.

Lengths are world units (a tile's nearest edge is 0.87 from its middle), unlike in most of the town kit. A wall is laid
stone by stone from single faces (masonry), so its broken top steps where its stones end; a tower is its floors, one
over the other, each broken off along a line of its own (tower)."""
from __future__ import annotations

import math

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import surface
from .kit_town import ASHLAR, KIND_STEPS, PLAIN, PLASTER, SCALE, WOOD, _linear, at, shade, srgb
from .townhouses import SHADE, Built, check_apart

DEEP = -0.26  # the footings' depth
LIFT = 1.0  # how far upright faces in the shade are turned up to the sky (Ruin._limewash)
BARE = 1.55  # how much paler a footing is painted at its bottom, against the darkening of what lies below ground
HEAP = -0.12  # the depth of heaps

WARM = (1.13, 1.02, 0.8)  # and their tint there, against the blue of the sky's light

LIMESTONE = [srgb(c) for c in (0xEACA98, 0xE0BC86, 0xF1D7A8, 0xE6C38E, 0xD8B27E, 0xEDCF9C)]
WORN = [srgb(c) for c in (0xF0DBB2, 0xE6CFA2, 0xF5E3BF)]  # broken tops and weathered edges
TRIM = [srgb(c) for c in (0xF2DAAE, 0xEACE9E)]
DUST = srgb(0xC4AB86)
CHARRED = [srgb(c) for c in (0x8A6448, 0x6E4F39)]
CLAY = [srgb(c) for c in (0xC68C68, 0xB37C5C)]

CONCRETE = [srgb(c) for c in (0xD2C6B2, 0xC6BAA6, 0xDCD1BE, 0xBDB19E)]
FLOOR = [srgb(c) for c in (0xDBD0BC, 0xCFC3AE, 0xE3D9C6)]
BROKEN = srgb(0xA6937C)  # the edge of a broken slab
CORE = srgb(0x6B625A)
GLASS = [srgb(c) for c in (0x476374, 0x547182, 0x3B5565, 0x668393)]
HOLE = srgb(0x23262B)
FRAME = srgb(0x55595C)
RUST = [srgb(c) for c in (0x7E4A36, 0x694030)]


class Ruin(Built):
    """A part authored in world units, whose colours are what a face shows on average, whatever its surface."""

    def __init__(self, name, seed=1):
        super().__init__(name, seed)
        self._frames = [Matrix.Scale(1 / SCALE, 4)]

    def paint_corner(self, loop, kind, rgb):
        mean = surface.MEANS.get({ASHLAR: surface.ASHLAR, PLASTER: surface.PLASTER, WOOD: surface.WOOD}.get(kind), (1.0, 1.0, 1.0))
        loop[self.colour] = (*(_linear(c) / m for c, m in zip(rgb, mean)), 1.0 - kind / KIND_STEPS)

    def ground(self, hw, hd):
        """Note the ground the building covers, for check_apart."""
        self.eaves.append((-hw / SCALE, hw / SCALE, -hd / SCALE, hd / SCALE))

    def _limewash(self, mesh):
        """The player mostly sees the sides that look away from the sun, where an upright face gets little of the sky's
        light and pale stone turns grey. Shade those as if they leaned back a little."""
        turned = Matrix.Rotation(-self.yaw, 3, "Z")
        ways = [(turned @ Vector((SHADE.x, -SHADE.z, 0.0)), 1.6), (turned @ Vector((0.0, -1.0, 0.0)), 1.2)]
        normals = [n.vector.copy() for n in mesh.corner_normals]
        colours = mesh.color_attributes["Color"].data
        for face in mesh.polygons:
            if abs(face.normal.z) < 0.75:
                share = min(1.0, max(0.0, *(face.normal.dot(way) * k for way, k in ways)))
                normal = (face.normal + Vector((0.0, 0.0, LIFT * share))).normalized()
                for i in face.loop_indices:
                    normals[i] = normal
                    *rgb, kind = colours[i].color
                    colours[i].color = (*(c * (1 + (w - 1) * share) for c, w in zip(rgb, WARM)), kind)
        mesh.normals_split_custom_set(normals)

    def upright(self, x0, x1, y0, y1, z, tone, kind=PLASTER, low=0.86, high=1.05, back=False, y2=None):
        """A face standing across Z, darker toward its foot, its top edge running from y1 to y2."""
        foot = BARE if y0 <= DEEP else low
        self.sheet([(x0, y0, z), (x1, y0, z), (x1, y1 if y2 is None else y2, z), (x0, y1, z)], kind,
                   [shade(tone, foot)] * 2 + [shade(tone, high)] * 2, (0, 0, -1 if back else 1))

    def chunk(self, x, y, z, size, tones, kind=PLASTER, flat=0.62):
        """A broken block of masonry lying as it fell."""
        r = self.random
        a, b, c = size * r.uniform(0.8, 1.3), size * flat * r.uniform(0.8, 1.2), size * r.uniform(0.6, 0.95)
        with self.place(x, z, r.uniform(0, math.tau), y=y, roll=r.uniform(-0.5, 0.5)):
            faces = self.hull([(sx * a / 2 * r.uniform(0.8, 1), sy * b / 2, sz * c / 2 * r.uniform(0.75, 1))
                               for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], kind, tones[0])
            self.weather(faces, kind, r.choice(tones), 0.05, 0.12)

    def heap(self, x, z, rx, rz, h, tones, dust, chunks=4, size=0.032):
        """A low heap of dust with blocks sunk in it. It widens on its way down below ground, so that down a slope there is more
        of it, not a gap."""
        r, n = self.random, 5
        points = [(x + math.cos(i * math.tau / n + ring) * rx * w * k, y, z + math.sin(i * math.tau / n + ring) * rz * w * k)
                  for ring, (w, y) in enumerate(((0.6, h * 0.75), (1.0, 0.0), (1.45, HEAP))) for i in range(n) for k in (r.uniform(0.85, 1.15),)]
        faces = self.weather(self.hull([(x, h, z), *points], PLASTER, dust), PLASTER, dust, 0.05, 0.08)
        for loop in (loop for face in faces for loop in face.loops if loop.vert.co.z < -0.01):
            loop[self.colour] = (*(c * BARE for c in loop[self.colour][:3]), loop[self.colour][3])
        for i in range(chunks):
            a = i * 2.4 + self.random.uniform(-0.4, 0.4)
            s = math.sqrt((i + 0.4) / chunks) * 0.95
            self.chunk(x + math.cos(a) * rx * s, h * (1 - s * s) * 0.85 + 0.004, z + math.sin(a) * rz * s, size * self.random.uniform(0.75, 1.35), tones)


class StoneRuin(Ruin):
    """A ruin of cut stone. Its stones are drawn one by one, so they are painted plain: the plaster's stains on top of the
    joints and the broken edges were too much detail for the game's distance."""

    def paint_corner(self, loop, kind, rgb):
        super().paint_corner(loop, PLAIN if kind == PLASTER else kind, rgb)


# --- masonry ----------------------------------------------------------------------------------------------------------

def _less(span, holes):
    """What is left of the span (a, b) outside the holes."""
    left = [span]
    for lo, hi in holes:
        left = [piece for a, b in left for piece in ((a, min(b, lo)), (max(a, hi), b)) if piece[1] - piece[0] > 1e-5]
    return left


def masonry(p: Ruin, half, thick, height, course=0.036, stone=0.082, openings=(), proud=None, corners=True, tones=LIMESTONE):
    """A ruined wall 2 half long whose outer face is z = 0 and looks to +Z, thick deep, in courses of stones. height(x) is how high it
    still stands there: it breaks off stone by stone. openings are (x0, x1, first course, the course over it): a
    window, or a door from course 0, with a lintel across. proud says how far a course stands out of the outer face (a plinth, a
    cornice), at the ends too with corners."""
    r = p.random
    proud = proud or {}
    rows: list[list[tuple[float, float]]] = []
    for k in range(64):
        out = half + (proud.get(k, 0.0) if corners else 0.0)
        n = max(1, round(2 * out / stone))
        joints = [-out + 2 * out * (i + (0.5 if k % 2 else 0.0) + r.uniform(-0.16, 0.16)) / n for i in range(n + 1)]
        joints = [-out] + [x for x in joints if abs(x) < out - 0.35 * stone] + [out]
        lintels = [(a - 0.016, b + 0.016) for a, b, _, over in openings if over == k]
        for a, b in lintels:
            joints = sorted([x for x in joints if not a - 0.014 < x < b + 0.014 or abs(x) == out] + [x for x in (a, b) if abs(x) < out])
        gaps = [(a, b) for a, b, first, over in openings if first <= k < over]
        row = []
        for a, b in zip(joints, joints[1:]):
            for a, b in _less((a, b), gaps):
                if b - a < 0.006 or height((a + b) / 2) < (k + 0.5) * course:
                    continue
                if k:
                    held = sum(max(0.0, min(b, d) - max(a, c)) for c, d in rows[-1])
                    ends = all(any(c <= x <= d for c, d in rows[-1]) for x in (a + 0.008, b - 0.008))
                    if held < 0.55 * (b - a) and not ends:
                        continue
                row.append((a, b))
        if not row:
            break
        rows.append(row)
    for k, row in enumerate(rows):
        above = rows[k + 1] if k + 1 < len(rows) else []
        e, over = proud.get(k, 0.0), proud.get(k + 1, 0.0)
        y0, y1 = k * course if k else DEEP, (k + 1) * course
        for a, b in row:
            tone = p.tone(TRIM if e and k else tones, 0.045)
            bare = _less((a, b), above)
            left = right = y1
            if bare == [(a, b)]:  # a stone with none on it: its top is broken
                left, right = (y1 - course * r.uniform(-0.12, 0.42) for _ in range(2))
            p.upright(a, b, y0, left, e, tone, y2=right)
            p.upright(a, b, y0, left, -thick, shade(tone, 0.96), back=True, y2=right)
            for c, d in bare:
                p.sheet([(c, left, e), (d, right, e), (d, right, -thick), (c, left, -thick)], PLASTER, p.tone(WORN, 0.04), (0, 1, 0))
            if e > over and bare != [(a, b)]:
                p.sheet([(a, y1, over), (b, y1, over), (b, y1, e), (a, y1, e)], PLASTER, p.tone(WORN, 0.04), (0, 1, 0))
            for x, y, way in ((a, left, -1), (b, right, 1)):
                if not any(abs((d if way < 0 else c) - x) < 1e-5 for c, d in row):
                    p.sheet([(x, y0, -thick), (x, y0, e), (x, y, e), (x, y, -thick)], PLASTER,
                            [shade(tone, BARE if not k else 0.88)] * 2 + [shade(tone, 1.06)] * 2, (way, 0, 0))
    return rows


def voussoirs(p: Ruin, x, spring, inner, outer, z0, z1, count, tones=TRIM, missing=()):
    """A round arch of cut stones over a square-headed opening as wide as it, whose corners it fills."""
    for i in range(count):
        if i in missing:
            continue
        a, b = math.pi * i / count + 0.012, math.pi * (i + 1) / count - 0.012
        rim = outer * (1.06 if i % 2 else 1.0)
        points = [(x + math.cos(t) * q, spring + math.sin(t) * q, z) for t in (a, b) for q in (inner, rim) for z in (z0, z1)]
        p.weather(p.hull(points, PLASTER, tones[0]), PLASTER, p.tone(tones, 0.06), 0.03, 0.06)


def column(p: Ruin, x, z, y, h, r=0.027, whole=False, lean=0.0):
    """A fluted column on a round base: whole, with its capital, or broken off at a slant."""
    p.weather(p.drum(x, z, r * 1.42, r * 1.3, y - 0.01, y + 0.012, PLASTER, TRIM[0], n=8, phase=0.39), PLASTER, TRIM[0], 0.04)
    n, y0 = 12, y + 0.012
    turn = p.random.uniform(0, 1)
    top = y + h
    joints = [y0] + [y0 + (top - y0) * (i + 1) / max(1, round(h / 0.13)) for i in range(max(1, round(h / 0.13)))]
    slant = 0.0 if whole else r * p.random.uniform(0.5, 1.0)
    way = p.random.uniform(0, math.tau)

    def ring(level, k):
        size = r * (1 - 0.14 * (level - y0) / 0.36)
        cx = x + lean * (level - y0)
        tip = slant if level == top else 0.0
        out = []
        for i in range(n):
            a = turn + i * math.tau / n
            q = size * (0.84 if i % 2 else 1.03)
            out.append(Vector((cx + math.cos(a) * q + k, level + tip * math.cos(a - way), z + math.sin(a) * q)))
        return out
    for j, (lo, hi) in enumerate(zip(joints, joints[1:])):
        k = p.random.uniform(-0.0015, 0.0015)
        a, b = ring(lo, k), ring(hi, k)
        tone = p.tone(LIMESTONE[:4], 0.05)
        for i in range(n):
            m = (i + 1) % n
            groove = [0.8, 1.06] if i % 2 else [1.06, 0.8]
            p.sheet([a[i], a[m], b[m], b[i]], PLASTER, [shade(tone, groove[0] * 0.92), shade(tone, groove[1] * 0.92), shade(tone, groove[1]), shade(tone, groove[0])],
                    (a[i].x + a[m].x - 2 * x, 0, a[i].z + a[m].z - 2 * z))
    if whole:
        cx = x + lean * h
        p.weather(p.drum(cx, z, r * 0.9, r * 1.36, top - 0.002, top + 0.018, PLASTER, TRIM[0], n=8, phase=0.39), PLASTER, TRIM[0], 0.05)
        p.weather(p.box(cx - r * 1.4, cx + r * 1.4, top + 0.018, top + 0.034, z - r * 1.4, z + r * 1.4, PLASTER, TRIM[0]), PLASTER, WORN[0], 0.05)
    else:
        p.sheet(ring(top, 0.0), PLASTER, WORN[1], (0, 1, 0))
    return top + 0.034


def drums(p: Ruin, x, z, yaw, count, r=0.027):
    """A fallen column, lying in its drums."""
    with p.place(x, z, yaw):
        for i in range(count):
            a = i * 0.062
            with p.place(a, p.random.uniform(-0.006, 0.006), p.random.uniform(-0.12, 0.12)):
                p.weather(p.log((0, r * 0.72, 0), (0.054, r * 0.72, 0), r, PLASTER, LIMESTONE[2], n=8), PLASTER, p.tone(LIMESTONE), 0.06, 0.12)


# --- the ruins of stone -------------------------------------------------------------------------------------------------

def house(name, w, d, corners, seed, front="W D W", back="W W", left="W", right="W", thick=0.036, course=0.036, storeys=1, heap=(), inside=1,
          breach=(), timbers=0, clay=False, vine=None):
    """A roofless house w by d. corners are the heights at which it broke off at its front left, front right, back right and back left
    corner. The texts hold a letter for each opening along a side, seen from outside: W a window, D a door, A an arched one, a space
    nothing. breach are gaps (side, middle, half width, height left standing), the side 0 to 3 from the front round by the right.
    heap are heaps outside, (x, z, size), and inside counts those within."""
    p = StoneRuin(name, seed)
    r = p.random
    hw, hd = w / 2, d / 2
    p.ground(hw + 0.012, hd + 0.012)
    fl, fr, br, bl = corners
    waves = [(r.uniform(20, 45), r.uniform(0, 6), r.uniform(0.008, 0.02)) for _ in range(3)]
    sill, head = 2, 4
    proud = {0: 0.01}
    if storeys > 1:
        proud[6] = 0.009
    for side in range(4):
        long = hw if side % 2 == 0 else hd - thick
        text = (front, right, back, left)[side]
        spots = [(i + 0.5) / len(text) * 2 * long - long for i in range(len(text))]
        openings, arches = [], []
        for x, c in zip(spots, text):
            if c == "W":
                openings.append((x - 0.021, x + 0.021, sill, head))
            elif c == "D":
                openings.append((x - 0.027, x + 0.027, 0, 4))
            elif c == "A":
                openings.append((x - 0.034, x + 0.034, 0, 4))
                arches.append(x)
            if storeys > 1 and c != " ":
                openings.append((x - 0.021, x + 0.021, 8, 10))
        with p.side(side, hw, hd):
            yaw = side * math.pi / 2

            def height(x, side=side, yaw=yaw):
                reach = hw if side % 2 else hd
                px, pz = math.sin(yaw) * reach + math.cos(yaw) * x, math.cos(yaw) * reach - math.sin(yaw) * x
                u, v = min(1, max(0, (px + hw) / w)), min(1, max(0, (hd - pz) / d))
                h = (fl * (1 - u) + fr * u) * (1 - v) + (bl * (1 - u) + br * u) * v
                h += sum(math.sin((px - pz * 1.3) * f + a) * s for f, a, s in waves)
                for where, middle, wide, low in breach:
                    if where == side and abs(x - middle) < wide:
                        h = min(h, low + (abs(x - middle) / wide) ** 2 * 0.05)
                return max(h, course * 0.6)
            masonry(p, long, thick, height, course, openings=openings, proud=proud, corners=side % 2 == 0)
            for x in arches:
                if height(x) > 5.2 * course:
                    voussoirs(p, x, 4 * course - 0.034, 0.033, 0.054, -thick - 0.003, 0.007, 7)
            for a, b, first, over in openings:
                if first and height((a + b) / 2) > (over + 0.6) * course:  # a sill
                    p.weather(p.box(a - 0.008, b + 0.008, first * course - 0.007, first * course + 0.002, -0.006, 0.009, PLASTER, TRIM[0]), PLASTER, TRIM[0], 0.03)
    for x, z, size in heap:
        p.heap(x, z, size, size * r.uniform(0.6, 0.8), size * 0.42, LIMESTONE + WORN, DUST, chunks=5, size=size * 0.6)
    for i in range(inside):
        s = -1 if i % 2 else 1
        p.heap(s * (hw - thick) * 0.45, -s * (hd - thick) * 0.4, (hw - thick) * 0.55, (hd - thick) * 0.5, 0.026, (LIMESTONE + CLAY * 2) if clay else LIMESTONE, DUST, chunks=5, size=0.034)
    for i in range(timbers):  # roof beams that fell in, one end still on a wall
        x = (i - (timbers - 1) / 2) * 0.09
        p.beam((x + 0.05, 0.0, hd * 0.5), (x - 0.045, min(bl, br) * 0.8, -hd + thick * 0.6), 0.015, WOOD, CHARRED[i % 2])
    if vine is not None:  # (where along the front, how far it hangs, how wide), on a pier clear of the openings
        x, fall, spread = vine
        with p.side(0, hw, hd):
            ivy(p, x, max(fl, fr) + 0.06, 0.0, fall, 3, spread)
    return p


def gate(name, seed=5):
    """The city's gate: a round arch between columns under a broken attic, its walls torn off in steps at both sides."""
    p = StoneRuin(name, seed)
    course, thick, a = 0.036, 0.085, 0.082
    spring, over = 7 * course, 10  # where the arch springs, and the course over its crown
    top = over * course
    with p.place(0, thick / 2):
        masonry(p, 0.142, thick, lambda x: top + course * (2.0 if -0.07 < x < 0.12 else 1.0 if x > -0.1 else 0.0), course, stone=0.062,
                openings=[(-a, a, 0, over)], proud={0: 0.012, over: 0.008})
        voussoirs(p, 0, spring, a - 0.002, (a * a + (top - spring) ** 2) ** 0.5 + 0.004, -thick - 0.008, 0.012, 11)
        # What is left of the attic: a heavy cornice, broken at both ends.
        y = top + 2 * course - 0.004
        p.weather(p.hull([(x, y + h, z) for z in (-thick - 0.018, 0.018) for x, h in ((-0.07, 0.0), (0.112, 0.0), (-0.088, 0.036), (0.128, 0.034))],
                         PLASTER, TRIM[0], bevel=0.002), PLASTER, WORN[0], 0.05)
    for s, tall, steep in ((-1, 0.31, 2.4), (1, 0.25, 2.6)):  # the walls beside it
        with p.place(s * 0.185, thick / 2 - 0.012):
            masonry(p, 0.045, thick - 0.024, lambda x, s=s, tall=tall, steep=steep: tall - (s * x + 0.045) * steep, course, stone=0.045, proud={0: 0.01}, corners=False)
    for z in (thick / 2 + 0.02, -thick / 2 - 0.02):
        for x in (-0.118, 0.118):
            p.weather(p.box(x - 0.034, x + 0.034, DEEP, 0.045, z - 0.026, z + 0.026, PLASTER, TRIM[1]), PLASTER, TRIM[1], 0.05)
            column(p, x, z, 0.045, spring - 0.08, r=0.021, whole=True)
    p.heap(-0.215, 0.085, 0.07, 0.045, 0.03, LIMESTONE + WORN, DUST, 6, 0.04)
    p.heap(0.2, 0.09, 0.075, 0.045, 0.034, LIMESTONE + WORN, DUST, 6, 0.042)
    ivy(p, -0.12, top + course, thick / 2, 0.12, 4, 0.06)
    p.ground(0.235, 0.066)
    return p


def temple(name, seed=6):
    """A temple's platform with what is left of its columns, two of them still under a piece of their beam."""
    p = StoneRuin(name, seed)
    hw, hd = 0.2, 0.15
    p.ground(hw, hd)
    for k in range(3):
        x, z = hw - k * 0.022, hd - k * 0.022
        y0, y1 = DEEP if not k else k * 0.02, (k + 1) * 0.02
        for side in range(4):
            with p.side(side, x, z) as half:
                n = max(3, round(2 * half / 0.075))
                for i in range(n):
                    a, b = -half + 2 * half * i / n, -half + 2 * half * (i + 1) / n
                    p.upright(a, b, y0, y1, 0, p.tone(LIMESTONE, 0.05), low=0.8)
                    if k < 2:
                        p.sheet([(a, y1, 0), (b, y1, 0), (b, y1, -0.022), (a, y1, -0.022)], PLASTER, p.tone(WORN, 0.05), (0, 1, 0))
    x, z = hw - 0.044, hd - 0.044
    for i in range(5):
        for j in range(3):
            a, b, c, d = (-x + 2 * x * i / 5, -x + 2 * x * (i + 1) / 5, -z + 2 * z * j / 3, -z + 2 * z * (j + 1) / 3)
            p.sheet([(a, 0.06, c), (b, 0.06, c), (b, 0.06, d), (a, 0.06, d)], PLASTER, p.tone(LIMESTONE[:4], 0.06), (0, 1, 0))
    xs, zs = [-0.12, -0.04, 0.04, 0.12], [-0.072, 0.072]
    tall = 0.31
    for x, z, h in ((xs[0], zs[1], tall), (xs[1], zs[1], 0.17), (xs[2], zs[1], 0.09), (xs[3], zs[1], 0.23),
                    (xs[0], zs[0], 0.2), (xs[1], zs[0], tall), (xs[2], zs[0], tall), (xs[3], zs[0], 0.06)):
        column(p, x, z, 0.06, h, whole=h == tall)
    top = 0.06 + tall + 0.032
    p.weather(p.hull([(x, y, z + zs[0]) for z in (-0.03, 0.03) for x, y in ((-0.09, top), (0.075, top), (-0.082, top + 0.04), (0.098, top + 0.037))],
                     PLASTER, TRIM[0], bevel=0.002), PLASTER, TRIM[0], 0.05)
    # Over the beam, down the face of the column under it.
    ivy(p, 0.04, top + 0.038, zs[0] + 0.03, 0.14, 3, 0.028)
    p.heap(0.09, hd + 0.035, 0.1, 0.035, 0.014, LIMESTONE, DUST, 0)
    drums(p, 0.03, hd + 0.05, 0.25, 3)
    p.heap(-0.13, hd + 0.025, 0.06, 0.04, 0.026, LIMESTONE + WORN, DUST, 5, 0.034)
    p.heap(hw + 0.02, -0.03, 0.045, 0.07, 0.03, LIMESTONE + WORN, DUST, 5, 0.036)
    return p


VINE = [srgb(c) for c in (0x547326, 0x5F8030, 0x4B681F)]


def leaf(p: Ruin, points, tone):
    """A leaf seen from both sides."""
    for out in ((0, 0, 1), (0, 0, -1)):
        p.sheet(points, PLAIN, tone, out)


def surfaces(p: Ruin) -> BVHTree:
    """Everything built of a part so far, for ivy to lie on, in authoring units (game axes)."""
    p.bm.verts.ensure_lookup_table()
    p.bm.verts.index_update()
    points = [Vector((v.co.x, v.co.z, -v.co.y)) / SCALE for v in p.bm.verts]
    faces = [[v.index for v in f.verts] for f in p.bm.faces]
    for sheet, *_ in p.sheets:
        faces.append(list(range(len(points), len(points) + len(sheet))))
        points += [Vector(q) for q in sheet]
    return BVHTree.FromPolygons(points, faces)


def ivy(p: Ruin, x, y, z, fall, strands=3, spread=0.05):
    """Ivy come over the top of a wall that looks to +Z at about depth z, and hanging from height y down to y - fall. Every
    corner of every leaf is laid on what is there, so it follows cornices and columns and nothing stands off the stone:
    call it after all it hangs on is built. Returns the heights of its top and foot in the part."""
    tree, frame, r = surfaces(p), p._frames[-1], p.random
    back = frame.inverted()
    ahead = (frame.to_3x3() @ Vector((0, 0, -1))).normalized()

    def on(u, v):
        """The depth of the foremost face at (u, v), or None where there is nothing near z."""
        hit = tree.ray_cast(frame @ Vector((u, v, z + 0.06)), ahead)[0]
        if hit is None:
            return None
        depth = (back @ hit).z
        return depth if depth > z - 0.045 else None

    top, foot = None, None
    for i in range(strands):
        u = x + spread * (i / max(1, strands - 1) - 0.5) + r.uniform(-0.005, 0.005)
        high = y
        while on(u, high) is None and high > y - 0.35:  # down to where the wall still stands
            high -= 0.004
        length = min(fall * r.uniform(0.65, 1.0), high - 0.035)  # clear of the ground
        count, begun = max(3, round(length / 0.022)), False
        for k in range(count):
            a, b = high - length * k / count, high - length * (k + 1.25) / count
            side, size = (-1) ** k * r.uniform(0.003, 0.007), 0.018 * (1 - 0.4 * k / count)
            m, mid = (a + b) / 2, u + side
            for narrow in (1.0, 0.6, 0.3):  # a narrower leaf on a narrow column
                corners = [(mid, min(a, high - 0.002)), (mid + size * narrow, m), (mid, b), (mid - size * narrow, m)]
                depths = [on(*c) for c in corners]
                if None not in depths and max(depths) - min(depths) < 0.03:
                    break
            else:
                if begun:
                    break  # the strand ends rather than hang on in pieces
                continue
            begun = True
            leaf(p, [(cu, cv, d + lift) for (cu, cv), d, lift in zip(corners, depths, (0.0025, 0.004, 0.0025, 0.004))],
                 VINE[(i + k) % len(VINE)])
            tip = (frame @ Vector((mid, corners[0][1], depths[0]))).y
            top = tip if top is None else max(top, tip)
            low = (frame @ Vector((mid, b, depths[2]))).y
            foot = low if foot is None else min(foot, low)
    print(f"ivy on {p.name}: from {top:.3f} down to {foot:.3f}")


def city_ruins():
    return check_apart([
        at(gate("gate"), 0.0, -0.62),
        at(temple("temple"), 0.0, 0.0),
        # Behind the crossing.
        at(house("house_a", 0.29, 0.26, (0.17, 0.2, 0.32, 0.36), 11, front="WD", back="WW", left="W", right="W", heap=[(0.1, 0.16, 0.055)], timbers=2, vine=(-0.003, 0.12, 0.04)), -0.405, -0.5, 0.5),
        at(house("house_b", 0.27, 0.25, (0.1, 0.3, 0.34, 0.24), 12, front="DW", back="WW", left="W", right="W", breach=[(0, -0.09, 0.06, 0.03)], heap=[(-0.1, 0.16, 0.055)], vine=(0.012, 0.15, 0.034)), 0.415, -0.49, -0.45),
        at(house("house_c", 0.24, 0.2, (0.05, 0.12, 0.23, 0.17), 13, front="D", back="W", left="", right="W", heap=[(-0.09, 0.12, 0.05)]), -0.64, -0.155, 1.42),
        at(house("house_d", 0.24, 0.21, (0.2, 0.1, 0.27, 0.31), 14, front=" D", back="WW", left="W", right="W", breach=[(1, 0.02, 0.06, 0.04)], heap=[(0.14, 0.08, 0.05)], clay=True), 0.635, -0.145, -1.45),
        # Before it.
        at(house("house_e", 0.3, 0.26, (0.4, 0.3, 0.33, 0.44), 15, front="WA", back="W W", left="W", right="W", storeys=2, heap=[(0.13, 0.155, 0.05)], timbers=2, vine=(-0.008, 0.22, 0.042)), -0.57, 0.205, 0.12),
        at(house("house_f", 0.25, 0.25, (0.15, 0.09, 0.2, 0.3), 16, front="WD", back="WW", left="W", right="", heap=[(0.1, 0.15, 0.055)], clay=True, vine=(-0.104, 0.14, 0.012)), 0.605, 0.21, -0.1),
        at(house("house_g", 0.27, 0.24, (0.12, 0.18, 0.3, 0.22), 17, front="DW", back="WW", left="W", right="W", breach=[(3, 0.0, 0.05, 0.05)], heap=[(-0.12, 0.13, 0.055)], vine=(0.008, 0.12, 0.036)), -0.235, 0.59, 0.22),
        at(house("house_h", 0.26, 0.25, (0.2, 0.08, 0.24, 0.33), 18, front="W ", back="WW", left="W", right="D", breach=[(0, 0.08, 0.06, 0.03)], heap=[(0.1, 0.15, 0.06)]), 0.235, 0.595, -0.16),
        # Stumps.
        at(house("house_i", 0.17, 0.15, (0.04, 0.09, 0.15, 0.06), 19, front="D", back="", left="", right="", inside=0, heap=[(-0.02, -0.01, 0.05)]), 0.555, 0.505, 0.75),
        at(house("house_j", 0.17, 0.15, (0.09, 0.04, 0.05, 0.14), 20, front="", back="", left="", right="D", inside=0, heap=[(0.02, 0.01, 0.05)]), -0.557, 0.51, -0.75),
        at(house("house_k", 0.15, 0.14, (0.03, 0.06, 0.12, 0.08), 21, front="D", back="", left="", right="", inside=0, heap=[(0.0, 0.0, 0.045)]), 0.31, -0.22, 0.2),
        at(house("house_l", 0.15, 0.14, (0.07, 0.03, 0.05, 0.13), 22, front="", back="", left="", right="", inside=0, heap=[(0.01, 0.0, 0.045)]), -0.31, -0.2, -0.15),
    ], gap=0.018)


# --- the ruins of concrete ------------------------------------------------------------------------------------------------

def tower(name, w, d, floors, storey, seed, way=0.8, start=2, end=0.0, style="bands", bay=0.058, podium=False, roof=True, slabs=(), heaps=(), steel=3):
    """A block of floors floors on a w by d plan, torn open from the side way looks to (radians from the front round by the right).
    Up to the floor start it stands whole; above, the break moves in floor by floor until, at the top, it runs end of the
    half width past the middle (below 0 on the near side). style is the facade: bands of concrete and glass, glass between thin
    bars, or grid, deep square openings. podium leaves the ground floor open on columns. slabs are plates that lie against its foot,
    (x, z, size, turn, tilt), heaps are (x, z, size)."""
    p = Ruin(name, seed)
    r = p.random
    hw, hd = w / 2, d / 2
    p.ground(hw + 0.004, hd + 0.004)
    cut = Vector((math.sin(way), math.cos(way)))
    reach = abs(cut.x) * hw + abs(cut.y) * hd
    thick = 0.013
    rect = [Vector((-hw, hd)), Vector((hw, hd)), Vector((hw, -hd)), Vector((-hw, -hd))]  # front left, then round by the right

    def limit(k):
        """How far along the cut's direction floor k reaches, or None when it is whole."""
        if k < start:
            return None
        share = (k - start + 1) / max(1, floors - start + 1)
        return reach * (1 - (1 - end) * share ** 0.5) + jag[k]
    jag = [r.uniform(-0.018, 0.018) for _ in range(floors + 1)]

    def plan(k):
        """The outline of floor k and, for each of its edges, the side it lies on, or None for the break."""
        c = limit(k)
        if c is None or c >= reach:
            return list(rect), [0, 1, 2, 3]
        points, sides = [], []
        for i in range(4):
            a, b = rect[i], rect[(i + 1) % 4]
            u, v = a.dot(cut) - c, b.dot(cut) - c
            if u <= 0:
                points.append(a)
                sides.append(i)
            if u * v < 0:
                points.append(a.lerp(b, u / (u - v)))
                sides.append(None if u <= 0 else i)
        i = sides.index(None)
        a, b = points[i], points[(i + 1) % len(points)]
        n = max(2, round((b - a).length / 0.05))
        torn = [a.lerp(b, (j + r.uniform(-0.25, 0.25)) / n) + cut * r.uniform(-0.028, 0.02) for j in range(1, n)]
        inner = [Vector((max(-hw, min(hw, q.x)), max(-hd, min(hd, q.y)))) for q in torn]
        return points[:i + 1] + inner + points[i + 1:], sides[:i + 1] + [None] * len(inner) + sides[i + 1:]

    def on_side(i, a, b):
        """An interval along side i, seen from outside, of the edge from a to b."""
        axis = (rect[(i + 1) % 4] - rect[i]).normalized()
        middle = (rect[i] + rect[(i + 1) % 4]) / 2
        return sorted(((a - middle).dot(axis), (b - middle).dot(axis)))

    piers: dict[tuple[int, float], list[float]] = {}  # the uprights of the fronts: from where to where each still stands
    plans = [plan(k) for k in range(floors + 1)]
    for k, (outline, sides) in enumerate(plans):
        y = k * storey
        if k:
            tone = p.tone(FLOOR, 0.05)
            p.sheet([(q.x, y, q.y) for q in outline], PLASTER, tone, (0, 1, 0))
            for a, b, side in zip(outline, outline[1:] + outline[:1], sides):
                if side is not None and k < floors:  # the front of the next storey covers it, where there is one
                    lo, hi = on_side(side, a, b)
                    c, d = next((on_side(side, u, v) for u, v, w in zip(*_edges(plans[k + 1])) if w == side), (hi, hi))
                    if c <= lo + 1e-4 and d >= hi - 0.03:
                        continue
                out = Vector((a.y - b.y, b.x - a.x))
                if out.dot(cut if side is None else (a + b) / 2) < 0:
                    out = -out
                edge = BROKEN if side is None else CONCRETE[0]
                p.sheet([(a.x, y - thick, a.y), (b.x, y - thick, b.y), (b.x, y, b.y), (a.x, y, a.y)], PLASTER, [shade(edge, 0.75)] * 2 + [shade(edge, 1.05)] * 2, (out.x, 0, out.y))
        if k == floors:
            break
        # The storey over this floor, as far as the floor above it still reaches.
        high, above = plans[k + 1]
        top = y + storey - thick
        base = y if k else DEEP
        spans = {}
        for a, b, side in zip(high, high[1:] + high[:1], above):
            if side is not None:
                spans[side] = on_side(side, a, b)
        for side, (a, b) in spans.items():
            full = hw if side % 2 == 0 else hd
            with p.side(side, hw, hd):
                facade(p, a, b, full, k, base, y - thick if k else y, top, style, bay, podium and not k, limit(k + 1) is not None)
            for line in _lines(full, bay):
                if a - 1e-4 <= line <= b + 1e-4 and piers.setdefault((side, line), [y, y])[1] >= y - 1e-4:
                    piers[side, line][1] = y + storey
        inside = [q * 0.62 for q in rect if limit(k + 1) is None or (q * 0.62).dot(cut) < limit(k + 1) - 0.02]
        for q in ([] if limit(k + 1) is None else inside[:2]) + [v for v, side in zip(high, above) if side is None][1:2]:
            q = q * 0.96
            p.block(q.x - 0.008, q.x + 0.008, base, top, q.y - 0.008, q.y + 0.008, CONCRETE[3])
    for (side, x), (y0, y1) in piers.items():
        full = hw if side % 2 == 0 else hd
        if podium and y1 <= storey + 1e-4:
            continue
        with p.side(side, hw, hd):
            pier(p, x, full, storey - thick if podium else 0.0, min(y1, floors * storey), style)
    # The core with the lifts, dark behind the broken fronts.
    last = max((k for k in range(1, floors + 1) if limit(k) is None or limit(k) > 0.25 * reach), default=1)
    q = -cut * reach * 0.22
    p.block(q.x - hw * 0.4, q.x + hw * 0.4, 0, last * storey - thick, q.y - hd * 0.4, q.y + hd * 0.4, CORE)
    outline, sides = plans[floors]
    y = floors * storey
    if None not in sides and roof:
        for side in range(4):
            with p.side(side, hw, hd) as half:
                p.sheet([(-half, y, 0), (half, y, 0), (half, y + 0.014, 0), (-half, y + 0.014, 0)], PLASTER, CONCRETE[2], (0, 0, 1))
                p.sheet([(-half, y + 0.014, 0), (half, y + 0.014, 0), (half - 0.01, y + 0.014, -0.01), (-half + 0.01, y + 0.014, -0.01)], PLASTER, FLOOR[2], (0, 1, 0))
                p.sheet([(-half + 0.01, y, -0.01), (half - 0.01, y, -0.01), (half - 0.01, y + 0.014, -0.01), (-half + 0.01, y + 0.014, -0.01)], PLASTER, shade(CONCRETE[3], 0.8), (0, 0, -1))
        p.block(-hw * 0.45, hw * 0.2, y, y + 0.032, -hd * 0.5, hd * 0.1, CONCRETE[1], top=1.12)
    # Bent steel: out of the topmost floor, and from the broken edges.
    ends = [(q, floors) for q in ([v * 0.85 for v in outline] if None not in sides else [v for v, s in zip(outline, sides) if s is None or r.random() < 0.5])]
    for q, k in ends[:steel]:
        rod(p, (q.x * 0.94, k * storey - 0.004, q.y * 0.94), r.uniform(0.05, 0.1), r.uniform(-0.9, 0.9) + way, 0.35)
    for k in range(start, floors):
        torn = [v for v, s in zip(*plans[k]) if s is None][1:]
        for q in torn[:k % 2]:
            rod(p, (q.x, k * storey - 0.006, q.y), r.uniform(0.022, 0.045), way + r.uniform(-0.7, 0.7), 1.6, t=0.0036)
        if torn and k % 3 == 1:  # a piece of the floor hanging by its steel
            q = torn[-1] - cut * 0.006
            slab(p, q.x, k * storey - 0.022, q.y, 0.05, way + r.uniform(-0.4, 0.4), -0.95, thick=0.009)
    for x, z, size in heaps:
        p.heap(x, z, size, size * r.uniform(0.65, 0.85), size * 0.42, CONCRETE + FLOOR, shade(CONCRETE[3], 0.92), chunks=3, size=size * 0.68)
    for x, z, size, turn, tilt in slabs:
        slab(p, x, size * 0.5 * abs(math.sin(tilt)) + 0.002, z, size, turn, tilt, bed=True)
    return p


def _edges(plan):
    """A floor's outline as edges: their first corners, their last ones and the sides they lie on."""
    outline, sides = plan
    return outline, outline[1:] + outline[:1], sides


def _lines(full, bay):
    """The places of the uprights along a side 2 full long."""
    n = max(2, round(2 * full / bay))
    return [round(-full + 2 * full * i / n, 5) for i in range(n + 1)]


SILL = {"bands": 0.4, "glass": 0.2, "grid": 0.3}  # how much of a storey is wall below its glass


def facade(p: Ruin, a, b, full, k, base, y, top, style, bay, open_foot, torn):
    """One storey of one side, on a face looking to +Z, standing from a to b of -full to full, from y (its walls from base) to
    top. torn says that its inside may be seen."""
    r = p.random
    if b - a < 0.012:
        return
    lines = _lines(full, bay)
    if open_foot:
        for x in lines[::2]:
            if a - 1e-4 <= x <= b + 1e-4:
                x = max(-full + 0.009, min(full - 0.009, x))
                p.block(x - 0.009, x + 0.009, base, top, -0.018, 0.0, CONCRETE[1])
        return
    sill = y + (top - y) * SILL[style]
    wall = p.tone(CONCRETE, 0.035)
    if style == "glass" and k:
        wall = p.tone([GLASS[2]], 0.05)
    out = 0.004 if style != "glass" else 0.001
    p.upright(a, b, y if k else base, sill, out, wall, PLAIN if style == "glass" and k else PLASTER, low=0.88)
    p.sheet([(a, sill, out), (b, sill, out), (b, sill, -0.008), (a, sill, -0.008)], PLASTER, shade(wall, 1.12), (0, 1, 0))
    if torn:
        p.upright(a, b, y, sill, -0.008, CONCRETE[3], low=0.7, high=0.9, back=True)
    for c, d in zip(lines, lines[1:]):
        c, d = max(a, c), min(b, d)
        if d - c < 0.008:
            continue
        near = min(c - a if a > -full + 1e-4 else 1, b - d if b < full - 1e-4 else 1)
        chance = r.random()
        if chance < (0.5 if near < bay * 0.5 else 0.05):
            continue  # the pane is gone
        tone = HOLE if chance < 0.16 else p.tone(GLASS, 0.1)
        p.sheet([(c, sill, -0.007), (d, sill, -0.007), (d, top, -0.007), (c, top, -0.007)], PLAIN, [shade(tone, 0.75)] * 2 + [shade(tone, 1.25)] * 2, (0, 0, 1))


def pier(p: Ruin, x, full, y0, y1, style):
    """An upright of a front, on a face looking to +Z, as high as the front still stands beside it."""
    edge = abs(x) > full - 1e-4
    w = {"bands": 0.006, "glass": 0.004, "grid": 0.012}[style]
    if edge:
        w = 0.016 if style != "glass" else 0.008
    x = max(-full + w / 2, min(full - w / 2, x))
    kind, tone = (PLAIN, FRAME) if style == "glass" else (PLASTER, p.tone(CONCRETE[::2], 0.03))
    z = 0.0055 if style != "glass" else 0.0035
    p.upright(x - w / 2, x + w / 2, y0, y1, z, tone, kind, low=0.95, high=1.0)
    for s in (-1, 1) if edge else ():
        x1 = x + s * w / 2
        p.sheet([(x1, y0, z), (x1, y0, -0.008), (x1, y1, -0.008), (x1, y1, z)], kind, shade(tone, 0.85), (s, 0, 0))


def rod(p: Ruin, at, length, way, bend, t=0.005):
    """A steel bar bent toward way on its way up."""
    tone, lean = p.random.choice(RUST), bend * 0.15
    a, ring = Vector(at), None
    side, front = Vector((math.cos(way), 0, -math.sin(way))), Vector((math.sin(way), 0, math.cos(way)))
    for share in (0.0, 0.55, 0.45):
        a = a + (front * math.sin(lean) + Vector((0, math.cos(lean), 0))) * length * share
        lean += bend if share else 0.0
        last, ring = ring, [a + side * t * 0.58 - front * t * 0.33, a - side * t * 0.58 - front * t * 0.33, a + front * t * 0.67]
        if last:
            for i, out in ((0, -front), (1, front - side), (2, front + side)):
                m = (i + 1) % 3
                p.sheet([last[i], last[m], ring[m], ring[i]], PLAIN, shade(tone, 1.15 if i else 0.8), out)


def slab(p: Ruin, x, y, z, size, turn, tilt, thick=0.014, bed=False):
    """A broken plate of floor, tilted: its outline is ragged, its edges raw. bed lays it on rubble that goes down below ground."""
    r = p.random
    outline = [(math.cos(i * math.tau / 6 + 0.4) * size * r.uniform(0.5, 0.72), math.sin(i * math.tau / 6 + 0.4) * size * r.uniform(0.38, 0.55)) for i in range(6)]
    if bed:
        with p.place(x, z, turn):
            under = [(q[0] * 0.86 * math.cos(tilt), y + q[0] * 0.86 * math.sin(tilt), q[1] * 0.86) for q in outline]
            p.weather(p.hull([*under, *((q[0] * 1.1, HEAP, q[2] * 1.1) for q in under)], PLASTER, CONCRETE[3]), PLASTER, shade(CONCRETE[3], 1.1), 0.06)
    with p.place(x, z, turn, y=y, roll=tilt):
        p.weather(p.prism(outline, -thick / 2, thick / 2, PLASTER, BROKEN), PLASTER, BROKEN, 0.05, 0.0)
        p.sheet([(q[0] * 0.97, thick / 2 + 0.0008, q[1] * 0.97) for q in outline], PLASTER, p.tone(FLOOR, 0.05), (0, 1, 0))


def city_ruins_arcology():
    return check_apart([
        # The two that stand out.
        at(tower("tower_a", 0.23, 0.21, 10, 0.06, 31, way=1.15, start=5, end=0.05, bay=0.06, podium=True, slabs=[(0.15, 0.1, 0.15, 0.9, -0.45), (0.05, 0.165, 0.12, 1.9, 0.3)], heaps=[(0.14, 0.02, 0.08)]), -0.26, -0.27, 0.12),
        at(tower("tower_b", 0.22, 0.2, 11, 0.06, 32, way=-1.0, start=5, end=-0.1, bay=0.055, podium=True, slabs=[(-0.15, 0.09, 0.15, 2.4, 0.45), (-0.02, 0.155, 0.12, 1.2, 0.3)], heaps=[(-0.13, -0.02, 0.075)]), 0.29, -0.24, -0.1),
        at(tower("tower_c", 0.23, 0.22, 7, 0.058, 33, way=0.95, start=3, end=0.0, bay=0.06, podium=True, slabs=[(0.14, 0.12, 0.15, 0.7, -0.45), (-0.03, 0.17, 0.12, 1.6, 0.3)], heaps=[(0.14, -0.01, 0.075)]), -0.24, 0.27, 0.1),
        at(tower("tower_d", 0.2, 0.2, 6, 0.058, 34, way=-1.2, start=2, end=0.1, style="glass", bay=0.055, slabs=[(-0.14, 0.08, 0.14, 2.6, 0.45)], heaps=[(-0.12, -0.03, 0.065), (-0.02, 0.125, 0.06)]), 0.27, 0.26, -0.15),
        # Round them.
        at(tower("block_a", 0.2, 0.18, 7, 0.056, 35, start=9, style="glass", bay=0.055, heaps=[(0.08, 0.11, 0.065)], slabs=[(-0.06, 0.125, 0.12, 1.3, 0.4)]), -0.25, -0.62, 0.1),
        at(tower("block_b", 0.21, 0.18, 6, 0.056, 36, way=0.5, start=2, end=0.15, style="grid", bay=0.07, heaps=[(-0.06, 0.12, 0.065)], slabs=[(0.06, 0.13, 0.12, 1.8, 0.45)]), 0.27, -0.61, -0.12),
        at(tower("block_c", 0.19, 0.2, 5, 0.056, 37, way=1.3, start=2, end=0.05, style="grid", bay=0.06, heaps=[(0.12, 0.04, 0.065)], slabs=[(0.05, 0.14, 0.12, 0.8, 0.4)]), -0.6, -0.25, 0.25),
        at(tower("block_d", 0.19, 0.2, 5, 0.058, 38, way=-0.9, start=2, end=0.1, style="glass", bay=0.055, heaps=[(-0.12, 0.04, 0.065)], slabs=[(-0.03, 0.145, 0.13, 1.4, 0.45)]), 0.62, -0.22, -0.3),
        at(tower("block_e", 0.18, 0.19, 4, 0.056, 39, way=0.9, start=1, end=0.1, bay=0.058, heaps=[(0.11, 0.06, 0.065)], slabs=[(0.0, 0.135, 0.13, 1.9, 0.4)]), -0.61, 0.2, -0.1),
        at(tower("block_f", 0.19, 0.2, 5, 0.056, 40, start=9, style="glass", bay=0.055, steel=2, heaps=[(-0.07, 0.125, 0.06)], slabs=[(0.06, 0.135, 0.11, 1.2, 0.35)]), 0.62, 0.2, 0.12),
        at(tower("block_g", 0.2, 0.17, 3, 0.056, 41, way=-0.8, start=1, end=0.2, style="grid", bay=0.06, heaps=[(-0.1, 0.09, 0.065)], slabs=[(0.05, 0.12, 0.13, 1.6, 0.4)]), -0.22, 0.63, 0.15),
        at(tower("block_h", 0.19, 0.17, 3, 0.056, 42, way=1.0, start=1, end=0.0, bay=0.06, heaps=[(0.1, 0.08, 0.065)], slabs=[(-0.04, 0.12, 0.13, 1.5, 0.4)]), 0.26, 0.63, -0.2),
        # Low remains in the corners of the plan.
        at(tower("low_a", 0.15, 0.15, 2, 0.056, 43, way=0.9, start=1, end=0.1, style="grid", bay=0.06, steel=2, heaps=[(0.05, 0.08, 0.065)]), -0.5, 0.485, 0.75),
        at(tower("low_b", 0.15, 0.15, 2, 0.056, 44, way=-0.9, start=1, end=0.2, bay=0.06, steel=2, heaps=[(-0.06, 0.075, 0.06)]), 0.51, 0.485, -0.7),
        at(tower("low_c", 0.14, 0.14, 2, 0.056, 45, way=0.4, start=1, end=0.0, style="glass", bay=0.058, steel=2, heaps=[(0.02, 0.08, 0.055)]), -0.525, -0.5, -0.7),
        at(tower("low_d", 0.14, 0.14, 1, 0.056, 46, way=-0.4, start=1, end=0.1, style="grid", bay=0.047, steel=1, heaps=[(-0.03, 0.08, 0.06)]), 0.53, -0.485, 0.7),
    ], gap=0.018)
