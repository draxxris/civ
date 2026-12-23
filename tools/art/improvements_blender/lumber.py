"""The woodcutter's shed and the lumber mill it grows into, after their concepts in
docs/resource-concepts/improvement_improvement_woodcutter/ and .../improvement_improvement_lumbermill/ (both bottom left): an open
post shed under a plank roof, packed with split firewood, beside a chopping block; and a tall open frame under a shingle
roof, where a frame saw cuts a log on a raised deck. Both are put up from the same posts, braces and timber.

They stand among the forest's trees, so each keeps close to the middle of its tile and names the disc it needs clear
(CLEAR). Sizes here are world units as drawn: Works takes the kit's and the forestry group's enlargement off again. The parts are
kit_town's, whose colours are painted corner by corner; the forestry group's kit only stands them in the scene."""
from __future__ import annotations

import math

from mathutils import Matrix, Vector

from . import roofing
from .kit_town import PLAIN, SCALE, Part, shade, srgb

GROUP_SCALE = 1.3  # how much larger than modelled the forestry group draws everything (forestry.SCALE)
DEEP = -0.14  # posts and bearers reach this far down, so none ends above the ground on a slope

OAK = [srgb(c) for c in (0x9E7650, 0x906A48, 0xAA815A)]
BOARDS = [srgb(c) for c in (0xA98C68, 0x9A7D5B, 0xB59A76)]  # trodden decking, and the boards round the shed
GREYED = [srgb(c) for c in (0xA79C8C, 0x968B7C, 0xB4A999, 0x9F9079, 0x8B8175)]  # roof planks silvered by the weather
SHINGLES = [srgb(c) for c in (0x857A70, 0x786C62, 0x93877B, 0x8C7562, 0x74675C, 0x9A836C)]
BARK = [srgb(c) for c in (0x7A583B, 0x6C4D36, 0x866445)]
SPLIT = [srgb(c) for c in (0xC79A66, 0xB98B58, 0xD2A873)]  # the split sides of firewood
CUT = [srgb(c) for c in (0xEBCB95, 0xE2BD84, 0xF0D5A4)]  # fresh sawn ends
SAWN = [srgb(c) for c in (0xE9BE86, 0xDEB07A, 0xF0CA97)]
STEEL = srgb(0xC3CBD0)
EDGE = srgb(0xE6ECEF)
IRON = srgb(0x6A6C70)
SHADOW = srgb(0x4A392B)


class Works(Part):
    """A part built in world units, at (x, z) on the tile and turned by yaw."""

    def __init__(self, name, x=0.0, z=0.0, yaw=0.0, seed=1):
        super().__init__(name, seed)
        self._frames = [Matrix.Scale(1 / (SCALE * GROUP_SCALE), 4)]
        self.offset, self.yaw = (x / GROUP_SCALE, 0.0, z / GROUP_SCALE), yaw

    def tone(self, tones, spread=0.05):
        return shade(self.random.choice(tones), self.random.uniform(1 - spread, 1 + spread))

    def solid(self, rings, colours, near, far):
        """A closed solid through rings of points, first to last, each side of it in one of colours (one per side). near and far
        colour the two ends, each as (rim, middle): paler at the heart, as a sawn end is."""
        rows = [[self._v(q) for q in ring] for ring in rings]
        n = len(rows[0])
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                j = (i + 1) % n
                self.paint([self.bm.faces.new((a[i], a[j], b[j], b[i]))], PLAIN, colours[i])
        for row, ring, (rim, middle) in ((rows[0], rings[0], near), (rows[-1], rings[-1], far)):
            heart = self._v(sum((Vector(q) for q in ring), Vector()) / n)
            for i in range(n):
                face = self.bm.faces.new((row[i], row[(i + 1) % n], heart))
                for loop in face.loops:
                    self.paint_corner(loop, PLAIN, middle if loop.vert is heart else rim)

    def timber(self, a, b, w, h=None, tones=OAK, ends=None):
        """A squared timber from a to b, w wide and h deep, its long edges worn round and paler."""
        a, b, h = Vector(a), Vector(b), w if h is None else h
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        c, u, v = min(w, h) * 0.16, w / 2, h / 2
        outline = [(-u + c, -v), (u - c, -v), (u, -v + c), (u, v - c), (u - c, v), (-u + c, v), (-u, v - c), (-u, -v + c)]
        base = self.tone(tones)
        colours = [shade(base, 1.2 if i % 2 else self.random.uniform(0.94, 1.05)) for i in range(8)]
        end = (shade(base, 1.05), shade(base, 1.2)) if ends is None else ends
        self.solid([[q + side * s + up * t for s, t in outline] for q in (a, b)], colours, end, end)

    def board(self, a, b, across, out, thick, tones, strips=3, worn=1.13):
        """A plank from a to b: across is its width as a vector, out points off its broad face, which is streaked along the grain
        and bleached at both ends."""
        a, b, across, down = Vector(a), Vector(b), Vector(across), Vector(out).normalized() * -thick
        base = self.tone(tones, 0.07)
        stops = (0.0, 0.12, 0.88, 1.0)
        cuts = [0.0] + [(k + self.random.uniform(-0.22, 0.22)) / strips for k in range(1, strips)] + [1.0]
        top = [[self._v(a.lerp(b, t) + across * (c - 0.5)) for c in cuts] for t in stops]
        low = [self._v(q + across * s + down) for q, s in ((a, -0.5), (a, 0.5), (b, 0.5), (b, -0.5))]
        streaks = [shade(base, self.random.uniform(0.9, 1.08)) for _ in range(strips)]
        for i in range(3):
            for j in range(strips):
                face = self.bm.faces.new((top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]))
                for loop in face.loops:
                    self.paint_corner(loop, PLAIN, shade(streaks[j], worn if loop.vert in top[0] or loop.vert in top[-1] else 1.0))
        made = [self.bm.faces.new([*top[0], low[1], low[0]]), self.bm.faces.new([*top[-1], low[2], low[3]]),
                self.bm.faces.new([row[0] for row in top] + [low[3], low[0]]), self.bm.faces.new([row[-1] for row in top] + [low[2], low[1]]),
                self.bm.faces.new(low)]
        for face, f in zip(made, (worn, worn, 0.86, 0.86, 0.7)):
            self.paint([face], PLAIN, shade(base, f))

    def trunk(self, a, b, r, sides=9, taper=0.93):
        """A felled log from a to b in its bark, its ends sawn clean inside a rim of it."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        turn = self.random.uniform(0, math.tau)
        wide = [self.random.uniform(0.94, 1.05) for _ in range(sides)]

        def ring(q, k):
            return [q + (side * math.cos(turn + i * math.tau / sides) + up * math.sin(turn + i * math.tau / sides)) * r * k * wide[i] for i in range(sides)]

        bark = self.tone(BARK)
        self.solid([ring(a, 1.0), ring(b, taper)], [shade(bark, (0.88, 1.0, 1.14)[i % 3]) for i in range(sides)], (bark, bark), (bark, bark))
        cut = self.tone(CUT, 0.03)
        for q, k, way in ((a, 1.0, -axis), (b, taper, axis)):
            rim, heart = ring(q + way * 0.0012, 0.86 * k), q + way * 0.0012
            for i in range(sides):
                self.sheet([rim[i], rim[(i + 1) % sides], heart], PLAIN, shade(cut, 0.97 if i % 2 else 1.02), way)


def half(steps=4):
    return [(math.cos(i * math.pi / steps), math.sin(i * math.pi / steps) * 0.95 - 0.42) for i in range(steps + 1)]


def quarter(steps=3):
    return [(-0.72, -0.72)] + [(-0.72 + 1.62 * math.cos(i * math.pi / 2 / steps), -0.72 + 1.62 * math.sin(i * math.pi / 2 / steps)) for i in range(steps + 1)]


def billet(p: Works, x, y, z, length, size):
    """A piece of split firewood with its cut end facing +Z at z: a half or a quarter of a round, bark on its round side."""
    r = p.random
    if r.random() < 0.35:
        shape, turn = half(), r.choice((0.0, math.pi)) + r.uniform(-0.25, 0.25)
        split = {len(shape) - 1}
    else:
        shape, turn = quarter(), r.randrange(4) * math.pi / 2 + r.uniform(-0.2, 0.2)
        split = {0, len(shape) - 1}
    c, s, k = math.cos(turn), math.sin(turn), size * 0.5 * r.uniform(1.02, 1.16)
    outline = [(x + (u * c - v * s) * k, y + (u * s + v * c) * k) for u, v in shape]
    bark, wood, cut = p.tone(BARK, 0.1), p.tone(SPLIT, 0.08), p.tone(CUT, 0.06)
    out = z + r.uniform(-0.007, 0.007)
    end = (shade(cut, 0.86), shade(cut, 1.04))
    p.solid([[(u, v, d) for u, v in outline] for d in (out, out - length)], [wood if i in split else bark for i in range(len(outline))], end, end)


def firewood(p: Works, x0, z, heights, length, size=0.04, base=0.012):
    """A stack of firewood from x0 rightward, its cut ends facing +Z at z: heights says how many pieces lie in each column. It lies
    on two bearers let into the ground, and the gaps between the pieces are dark."""
    wide = size * 1.0
    x1 = x0 + wide * len(heights)
    for d in (z - length * 0.2, z - length * 0.8):
        p.box(x0 + 0.003, x1 - 0.003, DEEP, base, d - 0.012, d + 0.012, PLAIN, p.tone(OAK))
    step = size * 0.86
    for k, count in enumerate(heights):
        for row in range(count):
            shift = size * 0.22 * (1 if row % 2 else -1)
            billet(p, x0 + (k + 0.5) * wide + shift, base + size * 0.42 + row * step + p.random.uniform(-0.002, 0.002), z, length, size)
        if count > 1:
            left, right = (0.45 if k == 0 else 0.0), (0.55 if k == len(heights) - 1 else 1.0)
            p.box(x0 + (k + left) * wide, x0 + (k + right) * wide, base, base + (count - 0.9) * step, z - length + 0.012, z - 0.014, PLAIN, SHADOW)


def knee(p: Works, post, head, t=0.013):
    """A knee brace from a post up to the beam over it."""
    p.timber(post, head, t, t * 0.95)


def shed(name, x, z, yaw):
    """The firewood shed: six posts, knee-braced, a roof of long greyed planks falling to the front, boards round its lower half,
    firewood filling both bays."""
    p = Works(name, x, z, yaw, seed=5)
    hw, hd, front, back, t = 0.225, 0.13, 0.232, 0.325, 0.026
    fall = (back - front) / (2 * hd)

    def roof(zz):
        return front + (hd - zz) * fall

    for zz, top in ((hd, front), (-hd, back)):
        for xx in (-hw, 0.0, hw):
            p.timber((xx, DEEP, zz), (xx, top - 0.004, zz), t)
        p.timber((-hw - 0.034, top, zz), (hw + 0.034, top, zz), 0.024, 0.026)
        reach = 0.052
        for xx, ways in ((-hw, (1,)), (0.0, (-1, 1)), (hw, (-1,))):
            for way in ways:
                knee(p, (xx + way * 0.004, top - 0.01 - reach, zz), (xx + way * reach, top - 0.008, zz))
    for xx in (-hw, hw):
        p.timber((xx, roof(-hd) - 0.006, -hd), (xx, roof(hd) - 0.006, hd), 0.02, 0.022)
        p.timber((xx, front - 0.022, -hd), (xx, front - 0.022, hd), 0.018)
        knee(p, (xx, front - 0.085, hd - 0.004), (xx, front - 0.026, hd - 0.055))
        knee(p, (xx, front - 0.085, -hd + 0.004), (xx, front - 0.026, -hd + 0.055))
        way = 1 if xx > 0 else -1
        for k in range(3):
            y = 0.03 + k * 0.036
            p.board((xx + way * 0.012, y, -hd - 0.006), (xx + way * 0.012, y + p.random.uniform(-0.003, 0.003), hd - 0.012), (0, 0.031, 0), (way, 0, 0), 0.007, BOARDS, 2)
    for k in range(3):
        y = 0.03 + k * 0.036
        p.board((-hw, y, -hd - 0.012), (hw, y + p.random.uniform(-0.003, 0.003), -hd - 0.012), (0, 0.031, 0), (0, 0, -1), 0.007, BOARDS, 2)
    # The roof's planks, each a little longer, shorter, higher or lower than the next, a gap here and there.
    slope = Vector((0.0, fall, -1.0)).normalized()
    out = Vector((0.0, 1.0, fall)).normalized()
    low, high = Vector((0.0, roof(hd + 0.03) + 0.022, hd + 0.03)), Vector((0.0, roof(-hd - 0.04) + 0.022, -hd - 0.04))
    count, span = 12, 2 * hw + 0.1
    edges = [k + (p.random.uniform(-0.14, 0.14) if 0 < k < count else 0.0) for k in range(count + 1)]
    for k in range(count):
        a, b = (-span / 2 + e * span / count for e in edges[k:k + 2])
        lift = out * (0.0055 if k % 2 else 0.0)
        skew = p.random.uniform(-0.002, 0.002)
        ends = [q + slope * p.random.uniform(-0.011, 0.011) + lift + Vector(((a + b) / 2 + w, 0, 0)) for q, w in ((low, skew), (high, -skew))]
        p.board(*ends, (b - a + (0.004 if k % 2 else -0.002), 0, 0), out, 0.012, GREYED, 3)
    # Both bays full to within a hand of the eave, and no column so low that a hillside could bury it but for a corner.
    firewood(p, -hw + 0.014, 0.086, (4, 4, 4, 4, 3), 0.17)
    firewood(p, 0.012, 0.122, (3, 3, 4, 4, 4), 0.21)
    return p


def outer_stack(name, x, z, yaw, heights, length, seed):
    """Firewood stacked outside the shed, about its own middle: a part of its own, seated on the ground where it lies, for on a slope
    that is well above or below the shed's."""
    p = Works(name, x, z, yaw, seed=seed)
    firewood(p, -len(heights) * 0.02, length / 2, heights, length)
    return p


def chopping_block(name, x, z, yaw):
    """A broad stump with an axe driven into it."""
    p = Works(name, x, z, yaw, seed=3)
    n, h, r = 12, 0.062, 0.046
    wide = [p.random.uniform(0.94, 1.06) for _ in range(n)]

    def ring(k, y):
        return [(math.cos(i * math.tau / n) * r * k * wide[i], y, math.sin(i * math.tau / n) * r * k * wide[i]) for i in range(n)]

    bark = [shade(BARK[i % 3], 1.08) for i in range(n)]
    p.solid([ring(1.28, DEEP * 0.6), ring(1.2, 0.0), ring(1.02, 0.02), ring(1.0, h)], bark, (BARK[0], BARK[0]), (BARK[0], BARK[0]))
    for k, y, tones in ((0.87, h + 0.0012, (CUT[1], shade(CUT[1], 0.95))), (0.5, h + 0.0022, (CUT[2], shade(CUT[2], 0.97)))):
        rim = ring(k, y)
        for i in range(n):
            p.sheet([rim[i], rim[(i + 1) % n], (0.0, y, 0.0)], PLAIN, tones[i % 2], (0, 1, 0))
    # The axe: its bit bitten into the wood, the haft rising to the left.
    with p.place(0.012, 0.0, 0.0, h):
        p.hull([(u, y, d) for u, y, w in ((0.01, -0.006, 0.0014), (-0.038, -0.006, 0.0014), (0.004, 0.019, 0.006), (-0.026, 0.019, 0.006)) for d in (-w, w)], PLAIN, EDGE)
        p.box(-0.026, 0.004, 0.019, 0.047, -0.0078, 0.0078, PLAIN, IRON)
        bend = [(0.014, 0.034, 0), (-0.05, 0.038, 0), (-0.095, 0.052, 0), (-0.13, 0.057, 0)]
        for a, b in zip(bend, bend[1:]):
            p.timber(a, Vector(b) + (Vector(b) - Vector(a)).normalized() * 0.002, 0.0105, 0.0145, [srgb(0xD8A868)])
    return p


def sawhorse(name, x, z, yaw):
    """A sawhorse, two crossed trestles and a rail, with a log laid in it."""
    p = Works(name, x, z, yaw, seed=8)
    for u in (-0.045, 0.045):
        for s in (-1, 1):
            p.timber((u + s * 0.004, -0.045, s * 0.054), (u + s * 0.004, 0.092, -s * 0.026), 0.0105, 0.012)
    p.timber((-0.055, 0.036, 0.0), (0.055, 0.036, 0.0), 0.01)
    p.trunk((-0.095, 0.08, 0.0), (0.09, 0.08, 0.0), 0.0225, 9, 0.96)
    return p


def woodcutter():
    # A little to the front right, away from the back-left corner, where the tile's resource stands.
    yaw, x, z = 0.42, 0.09, 0.0
    c, s = math.cos(yaw), math.sin(yaw)

    def on(u, v):
        """A place in the shed's own axes, on the tile."""
        return x + c * u + s * v, z - s * u + c * v

    return [shed("shed", x, z, yaw), outer_stack("stack_left", *on(-0.283, 0.01), yaw, (2, 3), 0.18, 9), outer_stack("stack_right", *on(0.283, 0.005), yaw, (3, 2), 0.16, 4),
            chopping_block("block", 0.01, 0.26, 0.25), sawhorse("sawhorse", 0.27, 0.23, 0.62)]


def shingled(p: Works, low, high, end, sag, seed):
    """A slope of big shingles between its foot and its ridge, each (y, z), from -end to end along the roof. The ridge has sunk by
    sag in the middle, and the shingles with it."""
    def sunk(q):
        return q[0], q[1] - sag * max(0.0, 1 - abs(q[0]) / end) * (q[1] - low[0]) / (high[0] - low[0]), q[2]

    for tone, faces, out in roofing.laid([(-end, *low), (end, *low)], [(-end, *high), (end, *high)], SHINGLES, 8, 0.042, thick=0.009, seed=seed):
        tone = shade(tone, p.random.uniform(0.93, 1.07))
        p.sheet([sunk(q) for q in faces[0]], PLAIN, tone, out)
        p.sheet([sunk(q) for q in faces[1]], PLAIN, shade(tone, 1.2), (0, 0, out.z))


def saw_frame(name, x, z, yaw):
    """The mill: a frame of tall posts under a steep shingle roof, open all round, over a raised deck where a log lies half sawn
    under a frame saw."""
    p = Works(name, x, z, yaw, seed=12)
    hw, hd, deck, eave, rise, t = 0.27, 0.145, 0.088, 0.4, 0.18, 0.032
    posts = (-hw, 0.0, hw)
    for zz in (-hd, hd):
        for xx in posts:
            p.timber((xx, DEEP, zz), (xx, eave, zz), t)
        p.timber((-hw - 0.05, eave, zz), (hw + 0.05, eave, zz), 0.028, 0.03)
        for xx, ways in ((-hw, (1,)), (0.0, (-1, 1)), (hw, (-1,))):
            for way in ways:
                knee(p, (xx + way * 0.004, eave - 0.078, zz), (xx + way * 0.066, eave - 0.01, zz), 0.017)
    for xx in posts:
        p.timber((xx, eave - 0.003, -hd - 0.008), (xx, eave - 0.003, hd + 0.008), 0.024, 0.026)
        for s in (-1, 1):
            knee(p, (xx, eave - 0.078, s * hd - s * 0.004), (xx, eave - 0.002, s * (hd - 0.066)), 0.017)
    # The trusses in the gables, and the roof: its ridge has sunk a little in the middle.
    over, sag, end = 0.022, 0.014, hw + 0.05
    top = eave + 0.024 + rise
    for xx in (-hw, hw):
        p.timber((xx, eave + 0.02, 0.0), (xx, top - 0.03, 0.0), 0.022)
        for s in (-1, 1):
            p.timber((xx - 0.002 * s, eave - 0.006, s * hd), (xx - 0.002 * s, top - 0.036, 0.0), 0.022, 0.022)
            knee(p, (xx, eave + 0.05, 0.0), (xx, eave - 0.012 + rise * 0.46, s * hd * 0.52), 0.014)
    foot = eave + 0.028 - over * rise / hd
    for s in (-1, 1):
        for a, b, ya, yb in ((-end, 0.0, top, top - sag), (0.0, end, top - sag, top)):
            low, high = [(a, foot, s * (hd + over)), (b, foot, s * (hd + over))], [(a, ya, 0.0), (b, yb, 0.0)]
            p.hull([(q[0], q[1] - d, q[2]) for q in low + high for d in (0.002, 0.014)], PLAIN, shade(BOARDS[1], 0.8))
        shingled(p, (foot, s * (hd + over)), (top, 0.0), end, sag, 21 + s)
    for a, b in (((-end - 0.012, top + 0.006, 0.0), (0.0, top - sag + 0.006, 0.0)), ((-0.002, top - sag + 0.006, 0.0), (end + 0.012, top + 0.006, 0.0))):
        p.timber(a, b, 0.026, 0.026, [srgb(0x9C8060)])
    # Under the deck: bearers from post to post, and the dark boarded pit set back from its edges.
    for zz in (-hd, hd):
        p.timber((-hw - 0.012, deck - 0.026, zz), (hw + 0.012, deck - 0.026, zz), 0.022, 0.026)
    for xx in (-hw, hw):
        p.timber((xx, deck - 0.026, -hd), (xx, deck - 0.026, hd), 0.022, 0.024)
    p.box(-hw + 0.012, hw - 0.012, DEEP, deck - 0.02, -hd + 0.02, hd - 0.02, PLAIN, SHADOW)
    for k in range(9):  # joists showing at the deck's edge
        xx = -hw + 0.03 + k * (2 * hw - 0.06) / 8
        p.box(xx - 0.009, xx + 0.009, deck - 0.016, deck - 0.001, -hd - 0.022, hd + 0.022, PLAIN, p.tone(OAK))
    # The deck's boards run its length, notched round the posts.
    lz = 0.082  # the log and the saw stand toward the front, where the eave does not hide them
    rows = 8
    wide = (2 * hd + 0.052) / rows
    for k in range(rows):
        zz = -hd - 0.026 + (k + 0.5) * wide
        p.board((-hw - 0.02 + p.random.uniform(-0.008, 0.008), deck + 0.012, zz), (hw + 0.02 + p.random.uniform(-0.008, 0.008), deck + 0.012, zz),
                (0, 0, wide - 0.0045), (0, 1, 0), 0.013, BOARDS, 2, 1.08)
    floor = deck + 0.012
    # The log on two cradles: whole to the right of the saw, cut in two to the left of it.
    r, sx = 0.036, 0.13
    ly = floor + 0.014 + r * 0.95
    for xx in (-0.17, 0.205):
        p.timber((xx, floor + 0.008, lz - 0.062), (xx, floor + 0.008, lz + 0.048), 0.022, 0.018)
    p.trunk((sx + 0.002, ly, lz), (hw + 0.02, ly, lz), r, 10, 0.97)
    for s in (-1, 1):
        half_log = [(ly + math.cos(i * math.pi / 5) * r, lz + s * (0.0055 + math.sin(i * math.pi / 5) * r * 0.97)) for i in range(6)]
        bark = p.tone(BARK)
        cut = (shade(CUT[1], 0.92), CUT[2])
        p.solid([[(xx, u, v) for u, v in half_log] for xx in (-hw - 0.045, sx)], [shade(bark, (0.9, 1.0, 1.12)[i % 3]) for i in range(5)] + [CUT[0]], cut, cut)
    # The saw: a tall wooden frame astride the log, a broad toothed blade strained down its middle.
    head, half_w = floor + 0.205, 0.05
    for s in (-1, 1):
        p.timber((sx, floor - 0.004, lz + s * half_w), (sx, head + 0.012, lz + s * half_w), 0.017, 0.02, [srgb(0xC08A52)])
    p.timber((sx, head - 0.004, lz - half_w - 0.022), (sx, head - 0.004, lz + half_w + 0.022), 0.02, 0.018, [srgb(0xC08A52)])
    blade0, blade1, teeth = floor + 0.004, head - 0.012, 9
    p.box(sx - 0.026, sx + 0.024, blade0, blade1, lz - 0.0028, lz + 0.0028, PLAIN, STEEL)
    for k in range(teeth):
        y0 = blade0 + (blade1 - blade0) * k / teeth
        y1 = y0 + (blade1 - blade0) / teeth
        p.hull([(xx, y, lz + d) for xx, y in ((sx - 0.025, y0), (sx - 0.025, y1), (sx - 0.041, y0 + 0.003)) for d in (-0.0022, 0.0022)], PLAIN, EDGE)
    # The ramp the logs are rolled up, at the left end: stout half-round skids on a trestle.
    x0, x1 = -hw - 0.012, -hw - 0.185
    run = Vector((x1 - x0, -floor, 0.0))
    for k in range(4):
        zz = 0.004 + k * 0.036
        a = Vector((x0, floor + 0.001, zz))
        b = a + run * p.random.uniform(1.28, 1.36)
        p.board(a, b, (0, 0, 0.031), (-run.y, -run.x, 0), 0.014, BOARDS, 2)
    prop = floor * 0.57 - 0.03
    for zz in (0.013, 0.103):
        p.timber((x0 - 0.075, DEEP * 0.7, zz), (x0 - 0.075, prop + 0.006, zz), 0.016)
    p.timber((x0 - 0.075, prop, -0.004), (x0 - 0.075, prop, 0.12), 0.016)
    return p


def logs(name, x, z, yaw):
    """The logs waiting to be sawn, heaped three, two and one between stakes."""
    p = Works(name, x, z, yaw, seed=6)
    r, length = 0.035, 0.24
    for u in (-0.07, 0.07):
        p.box(u - 0.012, u + 0.012, DEEP * 0.7, 0.012, -0.1, 0.1, PLAIN, p.tone(OAK))
    for row, count in enumerate((3, 2, 1)):
        for k in range(count):
            v = (k - (count - 1) / 2) * 2.04 * r
            j = p.random.uniform(-0.014, 0.014)
            p.trunk((-length / 2 + j, 0.01 + r + row * 1.76 * r, v), (length / 2 + j, 0.01 + r + row * 1.76 * r, v), r * p.random.uniform(0.95, 1.02), 9)
    return p


def planks(name, x, z, yaw, length, across, layers, seed):
    """Sawn planks laid in a neat stack on two bearers."""
    p = Works(name, x, z, yaw, seed=seed)
    for u in (-length * 0.32, length * 0.32):
        p.box(u - 0.01, u + 0.01, DEEP * 0.7, 0.018, -across * 0.018 - 0.006, across * 0.018 + 0.006, PLAIN, p.tone(OAK))
    wide, thick = 0.034, 0.0145
    for row in range(layers):
        y = 0.018 + (row + 1) * (thick + 0.0018)
        for k in range(across):
            v = (k - (across - 1) / 2) * (wide + 0.002)
            j = p.random.uniform(-0.007, 0.007)
            p.board((-length / 2 + j, y, v), (length / 2 + j, y, v), (0, 0, wide), (0, 1, 0), thick, SAWN, 2 if row == layers - 1 else 1, 1.03)
    return p


def lumbermill():
    yaw = 0.42
    c, s = math.cos(yaw), math.sin(yaw)

    def on(u, v):
        """A place in the mill's own axes, on the tile."""
        return 0.1 + c * u + s * v, -0.05 - s * u + c * v

    return [saw_frame("mill", *on(0.0, 0.0), yaw), logs("logs", *on(-0.42, -0.115), yaw + 0.04), planks("planks_a", *on(-0.07, 0.262), yaw - 0.05, 0.22, 3, 4, 2),
            planks("planks_b", *on(0.185, 0.255), yaw + 0.06, 0.21, 3, 6, 4)]


# The ground each keeps clear of trees and rocks, as (x, z, radius) from the tile's centre: wider toward the front, where trees would
# stand between it and the camera.
CLEAR = {"woodcutter": [0.08, 0.1, 0.46], "lumbermill": [0.01, 0.05, 0.54]}
