"""The jungle camp, the forest preserve and the hybrid forest, after their concepts in docs/resource-concepts/improvement_improvement_jungle_camp/
(top left), .../improvement_improvement_forest_preserve/ (top right) and .../improvement_improvement_hybrid_forest/ (top left, with one dome
only): an open bamboo hut on stilts under palm leaves, a stout timber lookout tower under green shingles, and a glass dome with glowing
saplings joined to a low white laboratory.

They stand among a forest's or a jungle's trees, so each keeps to the middle of its tile and names the disc it needs clear (CLEAR). Sizes are
world units as drawn: they are built from lumber.Works, whose colours are painted corner by corner. The surface kinds are kit_farm's, the
forestry group's kit."""
from __future__ import annotations

import math

from mathutils import Matrix, Vector

from . import roofing
from .kit_farm import FOLIAGE, GLASS, GLOW, PANEL, STONE
from .kit_town import PLAIN, SCALE, shade, srgb
from .lumber import DEEP, GROUP_SCALE, Works

UP = Vector((0, 1, 0))
SCALED = 1 / GROUP_SCALE  # a finished vertex is this much of its world size until the group enlarges it


def tones(*colours):
    return [srgb(c) for c in colours]


class Wild(Works):
    """A part of these models: lumber's timber and boards, and round and leafy things."""

    def rings(self, rows, colours, kind=PLAIN, sides=None, kinds=None):
        """A closed solid through rings of points, each ring in its own colour, the faces between shading from one to the next. sides
        darkens or lightens each side, kinds gives each a surface kind of its own."""
        made = [[self._v(q) for q in row] for row in rows]
        n = len(made[0])
        sides = sides or [1.0] * n
        for (low, a), (high, b) in zip(zip(made, colours), zip(made[1:], colours[1:])):
            for i in range(n):
                j = (i + 1) % n
                face = self.bm.faces.new((low[i], low[j], high[j], high[i]))
                for loop in face.loops:
                    self.paint_corner(loop, kinds[i] if kinds else kind, shade(a if loop.vert in (low[i], low[j]) else b, sides[i]))
        for row, colour in ((made[0], colours[0]), (made[-1], colours[-1])):
            self.paint([self.bm.faces.new(row)], kind, colour)

    def turned(self, x, z, profile, n, colours, kind=PLAIN, sides=None, phase=0.0):
        """An upright round thing about (x, z): profile is its (radius, height) from the foot up, each with its colour."""
        self.rings([[(x + math.cos(phase + i * math.tau / n) * r, y, z + math.sin(phase + i * math.tau / n) * r) for i in range(n)] for r, y in profile],
                   colours, kind, sides)

    def shift(self, x):
        """Build what follows x to the right of the part's origin, whose ground carries the part."""
        self._frames[-1] = self._frames[-1] @ Matrix.Translation((x, 0, 0))

    def cane(self, a, b, r, joints=2, n=7):
        """A bamboo pole from a to b: swollen at its joints, each a dark line with a pale bloom over it."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(UP if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        base, length = self.tone(BAMBOO, 0.06), (b - a).length
        stops = [(0.0, 1.0, base)]
        for k in range(joints):
            t = (k + 0.5 + self.random.uniform(-0.12, 0.12)) / joints
            stops += [(t - 0.35 * r / length, 1.02, shade(base, 0.9)), (t, 1.17, shade(base, 0.6)), (t + 0.5 * r / length, 1.02, shade(base, 1.22))]
        stops.append((1.0, 0.97, shade(base, 1.06)))
        rows = [[a.lerp(b, t) + (side * math.cos(i * math.tau / n) + up * math.sin(i * math.tau / n)) * r * k for i in range(n)] for t, k, _ in stops]
        self.rings(rows, [c for _, _, c in stops], sides=[(0.92, 1.0, 1.08)[i % 3] for i in range(n)])

    def lash(self, at, along, r):
        """A binding of cord round a pole."""
        at, way = Vector(at), Vector(along).normalized() * 0.008
        self.log(at - way, at + way, r, PLAIN, self.tone(CORD), n=7)

    def leaf(self, root, way, out, length, width, colours, droop=0.0, kind=PLAIN, ribbed=0.22):
        """One long leaf from root along way, folded up along its midrib, its face toward out, darker at the root and paler at the tip, which
        droops."""
        root, way, out = Vector(root), Vector(way).normalized(), Vector(out).normalized()
        across = way.cross(out).normalized() * width / 2
        base = self.tone(colours, 0.09)
        stops = [root + way * length * t - Vector((0, droop * t * t, 0)) for t in (0.0, 0.42, 1.0)]
        fold = out * width * ribbed
        for s, f in ((-1, 0.9), (1, 1.1)):
            tone = shade(base, f)
            edge = stops[1] + across * s
            self.fade([stops[0], stops[1] + fold, edge], kind, [shade(tone, 0.62), tone, tone], out)
            self.fade([stops[1] + fold, stops[2], edge], kind, [tone, shade(tone, 1.16), shade(tone, 1.04)], out)

    def fade(self, points, kind, colours, out):
        """A sheet in a colour for each corner."""
        self.sheet(points, kind, colours, out)

    def _lay_sheets(self):
        plain = [s for s in self.sheets if not isinstance(s[2], list)]
        faded = [s for s in self.sheets if isinstance(s[2], list)]
        self.sheets = plain
        super()._lay_sheets()
        for points, kind, colours, out in faded:
            corner = {}
            for q, colour in zip(points, colours):
                corner[self._raw(q)] = colour
            face = self.bm.faces.new(list(corner))
            face.normal_update()
            if face.normal.dot(Vector((out[0], -out[2], out[1]))) < 0:
                face.normal_flip()
            for loop in face.loops:
                self.paint_corner(loop, kind, corner[loop.vert])

    def _raw(self, q):
        """A vertex at a point that already went through the part's frame."""
        self._frames.append(Matrix.Identity(4))
        try:
            return self._v(q)
        finally:
            self._frames.pop()

    def stone(self, x, y, z, size, squash=0.75, tone=None):
        """A field stone, pale on top."""
        base = shade(tone or self.tone(FIELDSTONE), 1.0)
        for face in self.rock(x, y, z, size, PLAIN, base, squash, 0.16):
            self.paint([face], PLAIN, shade(base, 0.92 + 0.2 * max(0.0, face.normal.z) + self.random.uniform(-0.05, 0.05)))


# --- the jungle camp ------------------------------------------------------------------------------------------------

BAMBOO = tones(0xD0A24E, 0xC29245, 0xDCB262)
CORD = tones(0x8A6638, 0x9A7444)
PALM = tones(0x94A848, 0x83983F, 0xA8BC50, 0x748A38, 0xB2BE50)
PALM_SHADE = srgb(0x5A6A2C)
WICKER = tones(0xB98548, 0x9C6B38, 0xC99A5C)
GREENS = tones(0x6FA83A, 0x58912E, 0x8CBF4C)
FIELDSTONE = tones(0xA7A298, 0x969288, 0xB6B0A4)
CHARRED = tones(0x4A3426, 0x5C4230, 0x3B2B21)


def palm_slope(p: Wild, foot, top, end, s):
    """One slope of the palm roof: rows of long leaves, each row lying on the one below it, the lowest hanging past the eave. foot and top are
    its (y, z) edges, s the side it faces (+1 front)."""
    low, high = Vector((0, *foot)), Vector((0, *top))
    fall = (low - high).normalized()
    out = Vector((0, abs(fall.z), s * abs(fall.y)))
    slope = (low - high).length
    rows = 5
    for row in range(rows):  # from the eave up
        start = high.lerp(low, 0.7 - 0.74 * row / (rows - 1))
        count = 15 if row % 2 else 16
        for k in range(count):
            u = ((k + 0.5) / count * 2 - 1) * (end - 0.004) + p.random.uniform(-0.008, 0.008)
            fan = p.random.uniform(-0.22, 0.22) + 0.3 * (u / end) ** 3
            way = fall + Vector((fan, 0, 0))
            root = start + Vector((u, 0, 0)) + out * (0.004 + 0.0032 * row + p.random.uniform(0, 0.004))
            p.leaf(root, way, out, slope * p.random.uniform(0.4, 0.5), p.random.uniform(0.042, 0.052), PALM, droop=0.022 if row == 0 else 0.006)


def bamboo_hut(name, x, z, yaw):
    """The hut: four tall posts, a floor of poles lashed to bearers high over the ground, rails on three sides, a steep roof of palm leaves
    under a ridge pole held by crossed ends, and a ladder up its right end."""
    p = Wild(name, x, z, yaw, seed=4)
    hw, hd, floor, eave, top = 0.205, 0.15, 0.142, 0.292, 0.425
    r = 0.0165
    for u in (-hw, hw):
        for v in (-hd, hd):
            p.cane((u, DEEP, v), (u, eave + 0.012, v), r, 4)
            p.lash((u, floor - 0.02, v), UP, r + 0.004)
            p.lash((u, eave - 0.012, v), UP, r + 0.004)
    # The floor: two bearers along each way, the poles over them, their ends showing past the posts.
    for v in (-hd, hd):
        p.cane((-hw - 0.05, floor - 0.022, v + 0.018 * (1 if v > 0 else -1)), (hw + 0.05, floor - 0.022, v + 0.018 * (1 if v > 0 else -1)), 0.0135, 3, 6)
    for u in (-hw, hw):
        p.cane((u, floor - 0.022, -hd - 0.045), (u, floor - 0.022, hd + 0.045), 0.012, 2, 6)
    count = 11
    for k in range(count):
        v = -hd - 0.028 + (k + 0.5) * (2 * hd + 0.056) / count
        j = p.random.uniform(-0.01, 0.01)
        p.cane((-hw - 0.036 + j, floor, v), (hw + 0.036 + j, floor, v), 0.0152, 1 + k % 2, 6)
    # Rails: along the back, the left end and the front, with a hand's height between them.
    for y in (floor + 0.05, floor + 0.088):
        for a, b in (((-hw, y, -hd), (hw, y, -hd)), ((-hw, y, -hd), (-hw, y, hd)), ((-hw, y, hd), (hw, y, hd))):
            p.cane(a, b, 0.0082, 2, 5)
    # The roof's frame: wall plates, the ridge pole, rafters at both ends.
    for v in (-hd, hd):
        p.cane((-hw - 0.05, eave, v), (hw + 0.05, eave, v), 0.0125, 3, 6)
    over = 0.036
    foot = eave + 0.018 - over * (top - eave) / hd
    end = hw + 0.05
    for u in (-end + 0.012, end - 0.012):
        for s in (-1, 1):
            p.cane((u, foot + 0.004, s * (hd + over - 0.01)), (u, top + 0.03, -s * 0.026), 0.0095, 2, 5)
    for u in (-hw, hw):
        p.cane((u, eave, -hd), (u, eave, hd), 0.0105, 2, 6)
        p.cane((u, eave, 0), (u, top - 0.01, 0), 0.0095, 1, 6)
    for s in (-1, 1):
        edge = [(u, y, v) for u in (-end + 0.02, end - 0.02) for y, v in ((foot + 0.012, s * (hd + over)), (top + 0.008, 0.0))]
        p.hull([(a, b - d, c) for a, b, c in edge for d in (0.0, 0.012)], PLAIN, PALM_SHADE)
        palm_slope(p, (foot + 0.014, s * (hd + over)), (top + 0.012, 0.0), end, s)
        # The leaves over the gable's edge, hanging outward.
        for u in (-1, 1):
            for k in range(6):
                t = (k + 0.4) / 6
                root = Vector((u * (end - 0.028), top + 0.018 + (foot - top) * t, s * (hd + over) * t))
                p.leaf(root, (u * 0.8, -0.55, s * 0.5), (u * 0.5, 1, s * 0.6), 0.092, 0.036, PALM, droop=0.018)
    p.cane((-end - 0.02, top + 0.024, 0), (end + 0.02, top + 0.024, 0), 0.0145, 4)
    for u in (-hw * 0.72, hw * 0.72):
        p.lash((u, top + 0.024, 0), (1, 0, 0), 0.0185)
    # The ladder, leaning on the floor's right end.
    b = Vector((hw + 0.046, floor + 0.05, 0))
    a = b + Vector((0.129, -0.25, 0)) * 1.35  # down into the ground
    for v in (-0.037, 0.037):
        p.cane(a + Vector((0, 0, v)), b + Vector((0, 0, v)), 0.0088, 2, 6)
    for k in range(4):
        q = a.lerp(b, 0.51 + k * 0.125)
        p.cane(q + Vector((0, 0, -0.05)), q + Vector((0, 0, 0.05)), 0.0068, 1, 6)
    # Two baskets hung under the front edge.
    for u in (-0.115, 0.015):
        drop = floor - 0.022
        p.cane((u, drop - 0.046, hd + 0.018), (u, drop, hd + 0.018), 0.003, 1, 5)
        basket_body(p, u, hd + 0.018, 0.028, 0.05, drop - 0.092, closed=True)
    return p


def basket_body(p: Wild, x, z, r, h, y, closed=False):
    """A round woven basket: bands of dark and pale wicker, over and under round it, under a rolled rim."""
    n, bands = 12, 4
    outline = [(r * k, y + h * t) for t, k in ((0.0, 0.72), (0.25, 0.93), (0.5, 1.03), (0.75, 1.04), (1.0, 0.92))]
    rows = [[(x + math.cos(i * math.tau / n) * a, b, z + math.sin(i * math.tau / n) * a) for i in range(n)] for a, b in outline]
    made = [[p._v(q) for q in row] for row in rows]
    for j in range(bands):
        for i in range(n):
            k = (i + 1) % n
            p.paint([p.bm.faces.new((made[j][i], made[j][k], made[j + 1][k], made[j + 1][i]))], PLAIN, shade(WICKER[0], (0.78, 1.16)[(i + j) % 2] * p.random.uniform(0.94, 1.06)))
    p.paint([p.bm.faces.new(made[0]), p.bm.faces.new(made[-1])], PLAIN, shade(WICKER[1], 0.55))
    top = y + h
    if closed:
        p.turned(x, z, [(r * 1.0, top - 0.002), (r * 1.0, top + 0.006), (r * 0.45, top + 0.017)], n, [WICKER[1], WICKER[2], WICKER[0]])
    else:
        p.turned(x, z, [(r * 0.99, top - 0.006), (r * 1.06, top), (r * 0.99, top + 0.007), (r * 0.8, top + 0.004)], n, [WICKER[1], WICKER[2], WICKER[2], shade(WICKER[1], 0.6)])


def rosette(p: Wild, x, y, z, count, length, width, colours, rise=0.9, kind=PLAIN, turn=0.0):
    """A tuft of leaves springing from one point."""
    for k in range(count):
        a = turn + k * 2.39996
        lift = rise * (1.5 if k % 3 == 0 else 0.75)
        way = (math.cos(a), lift, math.sin(a))
        p.leaf((x, y, z), way, (-math.cos(a) * lift, 1, -math.sin(a) * lift), length * p.random.uniform(0.85, 1.15), width, colours, droop=length * 0.22, kind=kind)


def basket(name, x, z, r, h, greens):
    """A basket standing on the ground: open and full of greens, or with its lid on."""
    p = Wild(name, x, z, seed=7)
    p.turned(0, 0, [(r * 0.5, DEEP), (r * 0.7, 0.004)], 12, [shade(WICKER[1], 0.8)] * 2)
    basket_body(p, 0, 0, r, h, 0.0, closed=not greens)
    for k in range(6 if greens else 0):
        a = k * math.tau / 6
        rosette(p, math.cos(a) * r * 0.45, h - 0.006, math.sin(a) * r * 0.45, 4, r * 0.75, r * 0.45, GREENS, 1.0, turn=a)
    return p


def fire_ring(name, x, z):
    """A ring of field stones round a fire of leaning logs."""
    p = Wild(name, x, z, seed=2)
    p.turned(0, 0, [(0.075, DEEP * 0.5), (0.074, 0.004), (0.03, 0.01)], 14, [srgb(0x5B4A3C), srgb(0x544840), srgb(0x3A322D)])
    for k in range(10):
        a = k * math.tau / 10 + p.random.uniform(-0.08, 0.08)
        p.stone(math.cos(a) * 0.079, 0.01, math.sin(a) * 0.079, p.random.uniform(0.021, 0.026), 0.8)
    for k in range(6):
        a = k * math.tau / 6 + 0.3
        p.timber((math.cos(a) * 0.06, 0.008, math.sin(a) * 0.06), (math.cos(a + 0.4) * 0.008, 0.044, math.sin(a + 0.4) * 0.008), 0.013, 0.013, CHARRED)
    for k, (h, r, colour) in enumerate(((0.086, 0.021, 0xF08018), (0.062, 0.017, 0xF6A428), (0.056, 0.016, 0xE0601A))):
        a = k * 2.2
        u, v = math.cos(a) * 0.012 * (k > 0), math.sin(a) * 0.012 * (k > 0)
        c = shade(srgb(colour), 0.75)
        p.turned(u, v, [(r * 0.7, 0.016), (r, 0.03), (r * 0.55, 0.016 + h * 0.55), (0.0015, 0.016 + h)], 6, [shade(srgb(0xFFD060), 0.8), c, c, shade(c, 0.8)], GLOW, phase=k)
    return p


def jungle_camp():
    return [bamboo_hut("hut", 0.1, -0.05, -0.66), fire_ring("bank_fire", -0.17, 0.29), basket("basket", 0.055, 0.335, 0.052, 0.07, True), basket("lidded_basket", 0.165, 0.325, 0.041, 0.05, False)]


# --- the forest preserve ---------------------------------------------------------------------------------------------

TIMBER = tones(0x9C6A44, 0x8E5F3C, 0xAA774D)
DECK = tones(0xA97B50, 0x9A6E46, 0xB5885C)
WALL = tones(0xA87650, 0x986A46, 0xB6835A)
GREEN = tones(0x2F8A50, 0x267844, 0x3A9A5C, 0x2A8258, 0x439F55)
PALE = tones(0xC79A62, 0xBB8D56, 0xD2A76F)
DARKNESS = srgb(0x2A211C)
FOOTING = srgb(0xA8A49C)


def tower(name, x, z, yaw):
    """The lookout: four splayed legs on stone footings, cross-braced twice, a railed deck wider than they stand, a boarded cabin with an open
    window on every side, a steep pyramid of big green shingles, and a ladder up the right side."""
    p = Wild(name, x, z, yaw, seed=9)
    deck, wide, narrow, leg = 0.43, 0.158, 0.112, 0.035
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))

    def out(y):
        return wide + (narrow - wide) * y / deck

    for a, b in corners:
        p.timber((a * out(-0.02), -0.02, b * out(-0.02)), (a * narrow, deck, b * narrow), leg, leg, TIMBER)
        with p.place(a * wide, b * wide):
            p.box(-0.034, 0.034, DEEP, 0.026, -0.034, 0.034, STONE, FOOTING, bevel=0.004, taper=0.004)
    levels = (0.045, 0.255, deck - 0.03)
    for k in range(4):
        (a, b), (c, d) = corners[k], corners[(k + 1) % 4]
        mid = Vector(((a + c) / 2, 0, (b + d) / 2))  # the side's own outward direction
        for i, (lo, hi) in enumerate(zip(levels, levels[1:])):
            for s, ((e, f), (g, h)) in enumerate((((a, b), (c, d)), ((c, d), (a, b)))):
                lift = mid * (0.013 if s else 0.001)
                p.timber(Vector((e * out(lo), lo, f * out(lo))) + lift, Vector((g * out(hi), hi, h * out(hi))) + lift, 0.0145, 0.012, TIMBER)
            p.timber(Vector((a * out(hi), hi, b * out(hi))) + mid * 0.004, Vector((c * out(hi), hi, d * out(hi))) + mid * 0.004, 0.02, 0.022, TIMBER)
    # The deck: joists, boards across them, and the rail round it.
    half = 0.186
    for v in (-half + 0.012, -0.06, 0.06, half - 0.012):
        p.timber((-half, deck - 0.004, v), (half, deck - 0.004, v), 0.022, 0.026, TIMBER)
    boards = 9
    for k in range(boards):
        u = -half + (k + 0.5) * 2 * half / boards
        p.board((u, deck + 0.022, -half - 0.006 + p.random.uniform(-0.004, 0.004)), (u, deck + 0.022, half + 0.006 + p.random.uniform(-0.004, 0.004)), (2 * half / boards - 0.004, 0, 0), UP, 0.013, DECK, 2)
    floor, rail = deck + 0.022, 0.082
    edge = half - 0.008
    for k in range(4):
        (a, b), (c, d) = corners[k], corners[(k + 1) % 4]
        p.timber((a * edge, floor - 0.03, b * edge), (a * edge, floor + rail + 0.008, b * edge), 0.019, 0.019, DECK)
        for t in (1 / 3, 2 / 3):
            u, v = (a + (c - a) * t) * edge, (b + (d - b) * t) * edge
            p.timber((u, floor - 0.004, v), (u, floor + rail, v), 0.014, 0.014, DECK)
        for y, w in ((rail, 0.019), (rail * 0.52, 0.012)):
            p.timber((a * edge, floor + y, b * edge), (c * edge, floor + y, d * edge), w, w * 0.8, DECK)
    # The cabin: upright boards, open above the sill between corner posts.
    room, sill, eave = 0.104, floor + 0.082, floor + 0.196
    p.box(-room + 0.012, room - 0.012, floor, eave + 0.02, -room + 0.012, room - 0.012, PLAIN, DARKNESS)
    for k in range(4):
        with p.place(yaw=k * math.pi / 2):
            p.timber((-room, floor, room), (-room, eave + 0.01, room), 0.026, 0.026, TIMBER)
            count, door = 6, k == 1
            for i in range(count):
                u = -room + 0.012 + (i + 0.5) * (2 * room - 0.024) / count
                side = i in (0, count - 1)
                high = eave if side else floor + 0.004 if door else sill
                if door and not side:
                    continue
                for y0, y1 in ((floor, high),) if side or door else ((floor, high), (eave - 0.03, eave)):
                    p.board((u, y0, room), (u, y1, room), ((2 * room - 0.024) / count - 0.002, 0, 0), (0, 0, 1), 0.012, WALL, 2, 1.04)
            if door:
                p.board((0, floor, room - 0.004), (0, eave - 0.016, room - 0.004), (0.104, 0, 0), (0, 0, 1), 0.01, tones(0x5E4029), 3, 1.0)
                p.timber((-0.066, eave - 0.012, room + 0.002), (0.066, eave - 0.012, room + 0.002), 0.014, 0.014, DECK)
            else:
                p.timber((-room + 0.028, sill + 0.003, room + 0.004), (room - 0.028, sill + 0.003, room + 0.004), 0.018, 0.013, DECK)
                p.timber((0, sill, room - 0.004), (0, eave - 0.02, room - 0.004), 0.011, 0.011, DECK)
    # The roof: a pyramid of big shingles on a dark soffit, with a cap over each hip.
    span, foot, tip = 0.156, eave + 0.002, 0.924
    p.hull([(a * span, y, b * span) for a, b in corners for y in (foot, foot - 0.012)] + [(0, tip - 0.012, 0)], PLAIN, shade(TIMBER[1], 0.6))
    for k in range(4):
        (a, b), (c, d) = corners[k], corners[(k + 1) % 4]
        for tone, faces, way in roofing.laid([(a * span, foot, b * span), (c * span, foot, d * span)], [(0, tip, 0), (0, tip, 0)], GREEN, 6, 0.062, thick=0.0105, seed=40 + k):
            tone = shade(tone, p.random.uniform(0.92, 1.08))
            top = faces[0]
            p.fade(top, PLAIN, [shade(tone, 1.14), shade(tone, 1.08), shade(tone, 0.74), shade(tone, 0.78)][:len(top)], way)
            p.sheet(faces[1], PLAIN, shade(tone, 1.3), (way.x, 0, way.z))
        p.timber((a * (span + 0.005), foot + 0.008, b * (span + 0.005)), (a * 0.004, tip + 0.005, b * 0.004), 0.017, 0.012, [GREEN[1]])
    # The ladder, up the right side to a gap at the deck.
    low, high = Vector((wide + 0.13, -0.09, 0.0)), Vector((half + 0.006, floor + 0.05, 0.0))
    for v in (-0.034, 0.034):
        p.timber(low + Vector((0, 0, v)), high + Vector((0, 0, v)), 0.0125, 0.014, DECK)
    rungs = 10
    for k in range(rungs):
        q = low.lerp(high, 0.2 + k * 0.074)
        p.timber(q + Vector((0, 0, -0.034)), q + Vector((0, 0, 0.034)), 0.0095, 0.011, PALE)
    return p


def notice_board(name, x, z, yaw):
    """A broad blank board on two posts."""
    p = Wild(name, x, z, yaw, seed=3)
    for u in (-0.056, 0.056):
        p.timber((u, DEEP, 0), (u, 0.128, 0), 0.019, 0.019, TIMBER)
    for k in range(3):
        y = 0.06 + k * 0.033
        p.board((-0.088, y, 0.017), (0.088, y + p.random.uniform(-0.003, 0.003), 0.017), (0, 0.031, 0), (0, 0, 1), 0.009, PALE, 3, 1.06)
    p.timber((-0.096, 0.146, 0.006), (0.096, 0.146, 0.006), 0.034, 0.011, TIMBER)
    return p


def fence(name, x, z, yaw, length, seed):
    """A length of post and rail."""
    p = Wild(name, x, z, yaw, seed=seed)
    for u in (-length / 2, length / 2):
        p.timber((u, DEEP, 0), (u, 0.088, 0), 0.024, 0.024, TIMBER)
    for y in (0.036, 0.068):
        p.timber((-length / 2 - 0.016, y - 0.003, 0.012), (length / 2 + 0.016, y + 0.003, 0.012), 0.014, 0.018, TIMBER)
    return p


def forest_preserve():
    # To the front right, clear of the back-left corner, where the tile's resource stands: a deer there is as tall as the deck.
    return [tower("tower", 0.13, 0.04, -0.66), notice_board("board", -0.165, 0.27, 0.22), fence("fence_a", 0.06, 0.39, 0.1, 0.2, 5), fence("fence_b", 0.3, 0.36, 0.3, 0.2, 6)]


# --- the hybrid forest -----------------------------------------------------------------------------------------------

WHITE = srgb(0xF0EFEA)
GREY = srgb(0xC4C8C8)
STEEL = srgb(0xD2DEE0)
ORANGE = srgb(0xE8952C)
WINDOW = srgb(0x21424E)
PANE = [srgb(c) for c in (0x466F78, 0x4D7A82, 0x3F6670)]  # they shine a little, for the sky lights them from behind
GLINT = srgb(0xE6F7F6)
MOSS = tones(0x55683A, 0x5F7440, 0x4C5F34)
CROWN = tones(0x2FB47A, 0x27A870, 0x3CC488)
SPROUT = tones(0x3FBF4A, 0x58D858, 0x2FA648)
SHINING = tones(0x3FA83C, 0x359634)
STEM = tones(0xBFE3C8, 0xA8D4B6)

DOME, RISE, SPRING, SEGMENTS = 0.292, 0.36, 0.05, 12  # the dome's radius, its height, where it springs from, and its panes round
RISES = (0.0, 0.42, 0.81, 1.17, math.pi / 2)  # the heights of its rings, as angles
RIBS = (1, 4, 7, 10)  # the meridians that carry the white arches: set so that one pair of openings faces the camera


def shell(i, turn, k=1.0):
    """The dome's point on the meridian i at the angle turn over the horizon, k times as far out."""
    a = (i + 0.5) * math.tau / SEGMENTS
    return Vector((math.cos(a) * math.cos(turn) * DOME * k, SPRING + math.sin(turn) * RISE * k, math.sin(a) * math.cos(turn) * DOME * k))


def dome_frame(name, x, z):
    """The dome's white ring and arches, its thin steel bars, and what grows in it."""
    p = Wild(name, x, z, seed=5)
    n = 24
    r = DOME
    p.turned(0, 0, [(r + 0.012, -0.22), (r + 0.012, 0.012)], n, [GREY, GREY])
    p.turned(0, 0, [(r + 0.02, 0.01), (r + 0.02, 0.044), (r + 0.01, 0.054), (r - 0.022, 0.054), (r - 0.022, 0.034)], n, [shade(WHITE, 0.9), WHITE, WHITE, WHITE, MOSS[2]])
    for i in range(SEGMENTS):
        rib = i in RIBS
        for a, b in zip(RISES, RISES[1:]):
            if not rib and b > 1.5:
                continue
            if not rib:
                p.beam(shell(i, a), shell(i, b), 0.0062, PLAIN, STEEL)
        for turn in RISES[1:4]:
            p.beam(shell(i, turn), shell((i + 1) % SEGMENTS, turn), 0.0062, PLAIN, STEEL)
        if rib:
            rows, tone = [], []
            for k in range(8):
                turn = k / 7 * 1.46
                c, b = shell(i, turn, 1.012), shell(i, turn, 0.945)
                a = (i + 0.5) * math.tau / SEGMENTS
                across = Vector((-math.sin(a), 0, math.cos(a)))
                w = 0.026 - 0.004 * k / 7
                rows.append([c - across * w * 0.72, c + across * w * 0.72, c.lerp(b, 0.3) + across * w, b + across * w, b - across * w, c.lerp(b, 0.3) - across * w])
                tone.append(WHITE)
            # Its inner side shines a little: no light reaches it, and it would stand black before the glass.
            p.rings(rows, tone, sides=[1.0, 0.98, 0.95, 0.42, 0.95, 0.98], kinds=[PLAIN, PLAIN, PLAIN, GLOW, PLAIN, PLAIN])
    p.turned(0, 0, [(0.055, SPRING + RISE * 0.93), (0.064, SPRING + RISE * 0.985), (0.052, SPRING + RISE * 1.035), (0.02, SPRING + RISE * 1.05)], 12, [shade(WHITE, 0.8), WHITE, WHITE, WHITE])
    for i in RIBS:  # orange feet on the arches
        a = (i + 0.5) * math.tau / SEGMENTS
        with p.place(math.cos(a) * (r + 0.005), math.sin(a) * (r + 0.005), math.pi / 2 - a):
            p.box(-0.02, 0.02, 0.05, 0.12, -0.02, 0.012, PLAIN, ORANGE, bevel=0.003)
    # The bed: moss heaped a little to the middle, a tall sapling and a small one, and glowing shoots round them.
    m = 16
    p.turned(0, 0, [(r - 0.02, 0.03), (r * 0.62, 0.056), (r * 0.25, 0.07)], m, MOSS, FOLIAGE, [p.random.uniform(0.85, 1.12) for _ in range(m)])
    sapling(p, -0.035, -0.03, 0.06, 0.225, 0.105, 1)
    sapling(p, 0.135, 0.055, 0.055, 0.115, 0.055, 2)
    for k, (u, v, size) in enumerate(((-0.1, 0.13, 0.08), (0.035, 0.16, 0.072), (-0.19, 0.02, 0.07), (0.1, -0.13, 0.07), (-0.09, -0.17, 0.066), (0.2, -0.05, 0.055))):
        rosette(p, u, 0.05, v, 7, size, size * 0.42, SHINING if k in (0, 1, 3) else SPROUT, 0.8, GLOW if k in (0, 1, 3) else PLAIN, turn=k)
    return p


def sapling(p: Wild, x, z, y, height, r, seed):
    """A sapling with a pale stem and a round faceted crown that shines."""
    lean = 0.012
    p.turned(x, z, [(r * 0.2, y - 0.02), (r * 0.12, y + 0.02), (r * 0.1, y + height * 0.8)], 7, [STEM[1], STEM[0], STEM[0]])
    centre = Vector((x + lean, y + height * 0.8, z))
    lobes = [(0, 0.12, 0, 0.8)] + [(math.cos(k * 1.257 + seed) * 0.52, (-0.28, 0.0)[k % 2], math.sin(k * 1.257 + seed) * 0.52, 0.55) for k in range(5)]
    for u, v, w, size in lobes:
        at, base = centre + Vector((u, v, w)) * r, p.tone(CROWN, 0.12)
        for face in p.rock(at.x, at.y, at.z, r * size, GLOW, base, 0.95, 0.07):
            for loop in face.loops:  # brighter toward its top, corner by corner
                up = (loop.vert.co.z / SCALED - centre.y) / r
                p.paint_corner(loop, GLOW, shade(base, 0.44 + 0.34 * max(-1.0, min(1.0, up))))


def dome_glass(name, x, z):
    """The dome's panes, drawn on their inner side only: the ones near the camera are not there, so the plants show, and the far ones stand
    behind them as pale glass, from wherever one looks. A few streaks of light lie on the outside."""
    p = Wild(name, x, z, seed=8)
    for i in range(SEGMENTS):
        for a, b in zip(RISES, RISES[1:]):
            points = [shell(i, a, 0.995), shell(i + 1, a, 0.995), shell(i + 1, b, 0.995), shell(i, b, 0.995)]
            points = points[:3] if b > 1.5 else points
            tone = shade(p.random.choice(PANE), p.random.uniform(0.94, 1.06))
            p.fade(points, GLOW, [shade(tone, 0.8), shade(tone, 0.8), shade(tone, 1.12), shade(tone, 1.12)][:len(points)], Vector((0, SPRING + 0.1, 0)) - points[0])

    def on(i, t, u, v):
        """The point u across and v up the pane between the rings t and t + 1."""
        a, b = RISES[t], RISES[t + 1]
        return shell(i, a, 1.004).lerp(shell(i + 1, a, 1.004), u).lerp(shell(i, b, 1.004).lerp(shell(i + 1, b, 1.004), u), v)

    for i, t, u in ((5, 1, 0.2), (5, 2, 0.2), (2, 2, 0.25), (8, 1, 0.2), (11, 1, 0.2), (11, 2, 0.2)):
        for w, wide in ((u, 0.17), (u + 0.27, 0.07)):
            p.sheet([on(i, t, w, 0.12), on(i, t, w + wide, 0.12), on(i, t, w + wide + 0.24, 0.88), on(i, t, w + 0.24, 0.88)], PLAIN, GLINT, on(i, t, 0.5, 0.5))
    return p


def laboratory(name, x, z, yaw):
    """The low white building: chamfered corners and roof edge, a dark band of windows over an orange line, a door, a vent and a mast. It is seated near its way into the
    dome, so on a slope the two stay joined."""
    p = Wild(name, x, z, yaw, seed=6)
    hw, hd, wall, top, c = 0.172, 0.112, 0.118, 0.152, 0.03
    p.shift(0.15)

    def outline(grow=0.0, cut=c):
        w, d = hw + grow, hd + grow
        return [(-w + cut, -d), (w - cut, -d), (w, -d + cut), (w, d - cut), (w - cut, d), (-w + cut, d), (-w, d - cut), (-w, -d + cut)]

    def layer(low, high, colour, kind=PLAIN, grow=0.0, grow_top=None):
        grow_top = grow if grow_top is None else grow_top
        p.hull([(u, low, v) for u, v in outline(grow)] + [(u, high, v) for u, v in outline(grow_top)], kind, colour)

    layer(-0.2, 0.014, GREY)
    layer(0.012, wall, WHITE, PANEL, 0.004)
    layer(0.034, 0.045, ORANGE, PLAIN, 0.0065)
    layer(0.056, 0.1, WINDOW, GLASS, 0.0058)
    layer(wall - 0.002, top, WHITE, PLAIN, 0.007, -0.026)
    for u in (-0.085, 0.0, 0.085):  # mullions between the windows, front and back
        for s in (-1, 1):
            p.box(u - 0.005, u + 0.005, 0.054, 0.102, s * (hd + 0.004) - 0.005, s * (hd + 0.004) + 0.005, PLAIN, WHITE)
    for s in (-1, 1):
        p.box(s * (hw + 0.004) - 0.005, s * (hw + 0.004) + 0.005, 0.054, 0.102, -0.005, 0.005, PLAIN, WHITE)
    p.box(0.1, 0.146, 0.0, 0.102, hd - 0.004, hd + 0.014, PLAIN, WHITE, bevel=0.003)  # the door
    p.box(0.107, 0.139, 0.008, 0.094, hd + 0.01, hd + 0.0165, GLASS, WINDOW)
    p.box(-0.105, -0.035, top - 0.004, top + 0.022, -0.045, 0.03, PANEL, WHITE, bevel=0.005)  # the vent
    p.box(-0.096, -0.044, top + 0.02, top + 0.024, -0.036, 0.021, PLAIN, GREY)
    p.beam((0.105, top - 0.004, -0.045), (0.105, top + 0.15, -0.045), 0.0065, PLAIN, STEEL)
    p.turned(0.105, -0.045, [(0.013, top - 0.004), (0.011, top + 0.012)], 8, [WHITE, WHITE])
    p.box(0.098, 0.112, top + 0.146, top + 0.16, -0.052, -0.038, GLOW, shade(ORANGE, 0.7))
    # The way through to the dome, off the left end.
    n, mid = 10, 0.058
    for a, b, r, colour in ((hw - 0.01, hw + 0.085, 0.048, WHITE), (hw + 0.006, hw + 0.02, 0.055, ORANGE), (hw + 0.036, hw + 0.047, 0.054, GREY)):
        rows = [[(-u, mid + math.sin((i + 0.5) * math.tau / n) * r, math.cos((i + 0.5) * math.tau / n) * r) for i in range(n)] for u in (a, b)]
        p.rings(rows, [colour, colour])
    return p


def hybrid_forest():
    return [dome_frame("dome", -0.13, 0.07), dome_glass("nodecal_glass", -0.13, 0.07), laboratory("laboratory", 0.259, -0.023, 0.24)]


# The ground each keeps clear of trees and rocks, as (x, z, radius) from the tile's centre: wider toward the front, where trees would stand
# between it and the camera.
CLEAR = {"jungle_camp": [0.04, 0.17, 0.57], "forest_preserve": [0.09, 0.2, 0.52], "hybrid_forest": [0.07, 0.15, 0.62]}
