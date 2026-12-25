"""The workshop, after its concept in docs/resource-concepts/improvement_improvement_workshop/ (the top left cell): a smithy of
brown stone under a red tile roof, a thick brick chimney over the arched forge in its front, and a plank lean-to on the right
with an anvil on its stump at the edge, where the camera sees it under the roof. The chimney and the fire are drawn larger than
life, for they tell what the house is from afar. The fire, not the props, does the talking: beside the anvil there are only a
quench trough and a stack of logs.

Colours are those the parts show on the concept picture (kit_works.tone), weathered at the end (Part.weather). Chamfers are drawn
here (worn_block) and not by the kit's bevel, which writes a rebuild's vertices in another order and gives each face of a mesh
one colour, where the fire and the soot need colours that run."""
from __future__ import annotations

import math

from mathutils import Vector

from . import roofing
from .kit_works import BRICK, GLOW, KIND_STEPS, PAINT, RUBBLE, Part, mix, shade, tone

DEEP = -0.2  # the footings reach this far down: the house is long, and may stand across a hill

WALL = tone(0x9C8370)
STONES = [tone(c) for c in (0x9C8672, 0x8B7564, 0xA8927D, 0x7F6C5E, 0x94796A)]
VOUSSOIRS = [tone(c) for c in (0x7D6A5E, 0x8C776A, 0x6F5F56)]
HEARTH = [tone(c) for c in (0x7C7674, 0x8A8480, 0x6E6967)]
CHIMNEY = tone(0xA56A50)
CAP = tone(0x8E5C48)
SOOT = tone(0x2E2A28)
TILES = [tone(c) for c in (0xA84B31, 0x9C432B, 0xAF5539, 0x913E29, 0xA2482F)]
UNDER_TILES = tone(0x7A372B)
RIDGE = [tone(c) for c in (0x9A8572, 0x8D7967, 0xA4907C)]
PLANKS = [tone(c) for c in (0xA98763, 0x99795A, 0xB59472, 0x8E7052)]
POSTS = [tone(c) for c in (0x80603F, 0x755738, 0x8A6A48)]
DARK = tone(0x17120F)
IRON, IRON_EDGE = tone(0x40434A), tone(0x757B85)
BARK = [tone(c) for c in (0x6F4E35, 0x7C5A3E, 0x63452F)]
CUT_WOOD = tone(0xCFA673)
CUT_CORE = tone(0xB0834F)
TROUGH = [tone(c) for c in (0x9A7444, 0x8A673B, 0xA6804D)]
WATER = tone(0x6FA3B4)
GRIME = tone(0x5E4F40)

# The fire, as light given out: far beyond white heat these would lose their hue.
WHITE_HOT, YELLOW_HOT, ORANGE_HOT, RED_HOT = (0.72, 0.36, 0.07), (0.62, 0.2, 0.02), (0.5, 0.095, 0.008), (0.2, 0.022, 0.003)

X0, X1, HALF = -0.27, 0.27, 0.135      # the house's walls
EAVE, RIDGE_Y = 0.222, 0.36           # their height, and the ridge's
FORGE = (-0.125, 0.074, 0.066, 0.096)  # the forge's middle and half width, its hearth's height and its arch's spring
DOOR = (0.12, 0.05, 0.02, 0.145)       # the doorway under the lean-to: middle, half width, sill, lintel
CHIMNEY_AT, CHIMNEY_TOP = (-0.125, 0.052), 0.62


def quad_stone(b, corners, out, depth, rgb, chamfer=0.0035):
    """A stone standing depth proud of a wall: its four corners on the wall, in order, and the way out. Its rim is worn."""
    q, out = [Vector(c) for c in corners], Vector(out).normalized()
    mid = sum(q, Vector()) / 4
    size = min((q[1] - q[0]).length, (q[2] - q[1]).length)
    k = 1 - min(0.35, 2 * chamfer / size)
    low = [c - out * 0.003 for c in q]
    rim = [c + out * (depth - chamfer * 0.8) for c in q]
    top = [mid + (c - mid) * k + out * depth for c in q]
    for i in range(4):
        j = (i + 1) % 4
        side = (q[i] + q[j]) / 2 - mid
        b.facet([tuple(low[i]), tuple(low[j]), tuple(rim[j]), tuple(rim[i])], tuple(side), PAINT, rgb)
        b.facet([tuple(rim[i]), tuple(rim[j]), tuple(top[j]), tuple(top[i])], tuple(side.normalized() + out), PAINT, shade(rgb, 1.22))
    b.facet([tuple(c) for c in top], tuple(out), PAINT, rgb)


def worn_block(b, x0, x1, y0, y1, z0, z1, rgb, c=0.0035, bottom=False):
    """A squared block with its edges worn off by c, the wear lighter; without its underside unless bottom."""
    lo, hi = (x0, y0, z0), (x1, y1, z1)
    mid = tuple((p + q) / 2 for p, q in zip(lo, hi))

    def corner(signs, flat):
        """The corner of the face across axis flat that lies towards signs: drawn in by c along the other two."""
        return tuple((hi[i] if s > 0 else lo[i]) - (0 if i == flat else s * c) for i, s in enumerate(signs))

    def put(pts, tint):
        centre = sum((Vector(q) for q in pts), Vector()) / len(pts)
        out = [0.0, 0.0, 0.0]
        for i in range(3):  # the sides the face lies on
            half = (hi[i] - lo[i]) / 2
            if abs(centre[i] - mid[i]) > half - 0.7 * c:
                out[i] = 1.0 if centre[i] > mid[i] else -1.0
        b.facet(pts, out, PAINT, tint)
    signs = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for s in (-1, 1):
            if axis == 1 and s < 0 and not bottom:
                continue
            around = []
            for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                way = [0, 0, 0]
                way[axis], way[u], way[v] = s, p, q
                around.append(corner(way, axis))
            put(around, rgb)
        for p in (-1, 1):  # the edges along this axis
            for q in (-1, 1):
                ends = []
                for s in (-1, 1):
                    way = [0, 0, 0]
                    way[axis], way[u], way[v] = s, p, q
                    ends.append((corner(way, u), corner(way, v)))
                if bottom or not (axis != 1 and (p if u == 1 else q) < 0):
                    put([ends[0][0], ends[0][1], ends[1][1], ends[1][0]], shade(rgb, 1.2))
    for way in signs:
        if bottom or way[1] > 0:
            put([corner(way, k) for k in range(3)], shade(rgb, 1.2))


def wall_stone(p, face, at, u, y, w, h, tones=STONES, depth=0.007):
    """A stone in the wall looking to face ("+z", "-z", "+x", "-x") at coordinate at; u, y its middle."""
    r = p.random
    w, h = w * r.uniform(0.88, 1.12) / 2, h * r.uniform(0.9, 1.1) / 2
    spot = (lambda a, b: (a, b, at)) if face[1] == "z" else (lambda a, b: (at, b, a))
    way = 1 if face[0] == "+" else -1
    j = lambda: r.uniform(-0.0015, 0.0015)
    corners = [spot(u + a * w + j(), y + b * h + j()) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    quad_stone(p.d, corners, (0, 0, way) if face[1] == "z" else (way, 0, 0), depth, shade(r.choice(tones), r.uniform(0.94, 1.06)))


def arch(cx, w, spring, n=8):
    """The points of a round arch from left to right."""
    return [(cx - math.cos(i * math.pi / n) * w, spring + math.sin(i * math.pi / n) * w) for i in range(n + 1)]


def front_wall(p):
    """The front, in pieces round the forge and the doorway, which are thus true holes."""
    b, z, foot = p.d, HALF, 0.0
    cx, w, hearth, spring = FORGE
    dx, dw, sill, lintel = DOOR

    def piece(*pts):
        b.facet([(x, y, z) for x, y in pts], (0, 0, 1), RUBBLE, WALL)

    def upright(a, c, y0=foot, y1=EAVE):
        piece((a, y0), (c, y0), (c, y1), (a, y1))
    upright(X0, cx - w)
    upright(cx - w, cx + w, foot, hearth)
    for (a, ya), (c, yc) in zip(arch(cx, w, spring), arch(cx, w, spring)[1:]):
        piece((a, ya), (c, yc), (c, EAVE), (a, EAVE))
    upright(cx + w, dx - dw)
    upright(dx - dw, dx + dw, lintel, EAVE)
    upright(dx - dw, dx + dw, foot, sill)
    upright(dx + dw, X1)


def walls(p):
    """The other walls and the gables, the footing, the quoins at the corners and stones here and there."""
    b, r = p.d, p.random
    front_wall(p)
    b.facet([(X0, 0, -HALF), (X1, 0, -HALF), (X1, EAVE, -HALF), (X0, EAVE, -HALF)], (0, 0, -1), RUBBLE, WALL)
    for x, way in ((X0, -1), (X1, 1)):
        b.facet([(x, 0, -HALF), (x, 0, HALF), (x, EAVE, HALF), (x, RIDGE_Y - 0.004, 0), (x, EAVE, -HALF)], (way, 0, 0), RUBBLE, WALL)
    out = 0.008
    for lo, hi, across in ((X0, X1, False), (-HALF, HALF, True)):  # the footing's blocks
        count = round((hi - lo) / 0.09)
        for side in (-1, 1):
            for k in range(count):
                a, c = lo + (hi - lo) * k / count, lo + (hi - lo) * (k + 1) / count
                y, tint = 0.026 + r.uniform(-0.004, 0.005), shade(r.choice(STONES), r.uniform(0.86, 0.96))
                inner, outer = sorted((side * ((X1 if across else HALF) - 0.012), side * ((X1 if across else HALF) + out)))
                if across:
                    b.box(inner, outer, DEEP, y, a, c, PAINT, tint)
                else:
                    past = out - 0.0006  # round the corners, just short of the end walls' blocks
                    b.box(a - past * (k == 0), c + past * (k == count - 1), DEEP, y, inner, outer, PAINT, tint)
    rows = 6
    for sx in (-1, 1):  # quoins, long and short by turns
        for sz in (-1, 1):
            y = 0.02
            for k in range(rows):
                top = 0.02 + (EAVE - 0.022) * (k + 1) / rows
                long, short = (0.056, 0.034) if (k + (sx > 0)) % 2 else (0.034, 0.056)
                proud = 0.009 + r.uniform(-0.002, 0.002)
                xs, zs = sorted((sx * (X1 + proud), sx * (X1 - long))), sorted((sz * (HALF + proud), sz * (HALF - short)))
                worn_block(b, *xs, y + 0.0015, top, *zs, shade(r.choice(STONES), r.uniform(0.95, 1.05)))
                y = top
    for face, at, spots in (
            ("+z", HALF, ((-0.035, 0.12), (-0.03, 0.178), (0.03, 0.155), (0.035, 0.07))),
            ("-x", X0, ((-0.055, 0.075), (0.03, 0.05), (0.05, 0.115), (-0.02, 0.14), (-0.05, 0.178), (0.03, 0.2), (-0.03, 0.25), (0.035, 0.265))),
            ("+x", X1, ((0.05, 0.06), (-0.05, 0.075), (-0.045, 0.2), (0.05, 0.215), (0.0, 0.262))),
            ("-z", -HALF, ((-0.185, 0.07), (-0.11, 0.15), (-0.04, 0.06), (0.17, 0.08), (0.185, 0.16), (0.0, 0.165), (-0.18, 0.13)))):
        for u, y in spots:
            wall_stone(p, face, at, u, y, 0.046, 0.026)


def shutter(p, face, u, y, w, h):
    """A small window closed by a boarded shutter, on the back or the right gable."""
    at, way = (-HALF, -1) if face == "-z" else (X1, 1)

    def board(u0, u1, y0, y1, d, rgb):
        a, c = sorted((at, at + way * d))
        if face[1] == "z":
            p.d.box(u0, u1, y0, y1, a, c, PAINT, rgb)
        else:
            p.d.box(a, c, y0, y1, u0, u1, PAINT, rgb)
    for k in range(3):
        board(u - w + 2 * w * k / 3 + 0.001, u - w + 2 * w * (k + 1) / 3 - 0.001, y - h, y + h, 0.005, shade(PLANKS[k], 0.8))
    board(u - w - 0.006, u + w + 0.006, y + h, y + h + 0.013, 0.01, POSTS[0])
    board(u - w - 0.008, u + w + 0.008, y - h - 0.011, y - h, 0.012, STONES[2])


def lit(b, points, out, colour):
    """A glowing face whose colour is that of each corner's place."""
    face = b.facet(points, out, GLOW, RED_HOT)
    # The corners come in the order given, or reversed if the face was turned over: match them by place.
    spots = [(b.part.xf @ Vector((x, -z, y)), colour(x, y, z)) for x, y, z in points]
    for loop in face.loops:
        rgb = min(spots, key=lambda s: (s[0] - loop.vert.co).length)[1]
        loop[b.colour] = (*rgb, 1.0 - GLOW / KIND_STEPS)


def forge(p):
    """The hearth: a deep arched hole lit from within, its fire banked to the front where the camera looks down on it, under a ring
    of stones and over a stone shelf, with the ash pit's mouth below."""
    b, r = p.d, p.random
    cx, w, hearth, spring = FORGE
    z, back = HALF, HALF - 0.085

    def heat(x, y, zz):
        """How the brick is lit: strongest low at the back."""
        t = max(0.0, min(1.0, (zz - back) / (z - back))) * 0.75 + max(0.0, (y - hearth) / 0.092) * 0.45
        return mix(ORANGE_HOT, RED_HOT, min(1.0, t)) if t < 1 else shade(RED_HOT, 0.7)
    ring = [(cx - w, hearth)] + arch(cx, w, spring) + [(cx + w, hearth)]
    for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
        inward = (cx - (x0 + x1) / 2, spring - (y0 + y1) / 2 if y1 != y0 and (y0 + y1) / 2 > spring else 0.0, 0)
        lit(b, [(x0, y0, z), (x1, y1, z), (x1, y1, back), (x0, y0, back)], inward, heat)
    middle = (cx, spring, back)  # the back, a fan about its middle
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        lit(b, [(x0, y0, back), (x1, y1, back), middle], (0, 0, 1), lambda x, y, zz: YELLOW_HOT if (x, y, zz) == middle else heat(x, y, zz))
    b.facet([(cx - w, hearth, back), (cx + w, hearth, back), (cx + w, hearth, z), (cx - w, hearth, z)], (0, 1, 0), PAINT, DARK)
    for k in range(30):  # the coals, hottest in the middle of the heap
        a, d = k * 2.39996, math.sqrt((k + 0.5) / 30)
        x, zz = cx + math.cos(a) * d * w * 0.8, z - 0.03 + math.sin(a) * d * 0.036
        s = r.uniform(0.0085, 0.0125)
        y = hearth + 0.026 * (1 - d * d) + s * 0.25
        heat_of = WHITE_HOT if d < 0.45 and k % 3 else YELLOW_HOT if d < 0.75 and k % 4 else ORANGE_HOT if k % 3 else RED_HOT
        if k % 7 == 5:
            kind, rgb = PAINT, tone(0x3A2C27)
        else:
            kind, rgb = GLOW, shade(heat_of, r.uniform(0.85, 1.15))
        turn = r.uniform(0, math.tau)
        base = [(x + math.cos(turn + i * math.tau / 5) * s, y - s * 0.3, zz + math.sin(turn + i * math.tau / 5) * s) for i in range(5)]
        crown = [(x + math.cos(turn + 0.4 + i * math.tau / 5) * s * 0.55, y + s * r.uniform(0.45, 0.75), zz + math.sin(turn + 0.4 + i * math.tau / 5) * s * 0.55)
                 for i in range(5)]
        b.loft([base, crown], kind, rgb, cap0=False)
    n = 9  # the arch's stones, and those of its jambs
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        grow = r.uniform(0.022, 0.027)
        spot = lambda a, rr: (cx - math.cos(a) * rr, spring + math.sin(a) * rr, z)
        quad_stone(b, [spot(a0 + 0.012, w - 0.001), spot(a1 - 0.012, w - 0.001), spot(a1 - 0.012, w + grow), spot(a0 + 0.012, w + grow)], (0, 0, 1),
                   0.013, shade(r.choice(VOUSSOIRS), r.uniform(0.93, 1.07)))
    for s in (-1, 1):
        xs = sorted((cx + s * (w - 0.001), cx + s * (w + 0.025)))
        quad_stone(b, [(xs[0], hearth, z), (xs[1], hearth, z), (xs[1], spring - 0.001, z), (xs[0], spring - 0.001, z)], (0, 0, 1), 0.013, VOUSSOIRS[0])
    wide = w + 0.034
    for k in range(4):  # the shelf
        a = cx - wide + 2 * wide * k / 4
        worn_block(b, a + 0.001, a + wide / 2 - 0.001, hearth - 0.02, hearth + 0.002 + r.uniform(-0.001, 0.001), z - 0.004, z + 0.036,
              shade(HEARTH[k % 3], 1.05), 0.003, bottom=True)
    for s in (-1, 1):  # carried by two stone feet, the ash pit between them
        xs = sorted((cx + s * 0.036, cx + s * (w + 0.026)))
        worn_block(b, *xs, DEEP, hearth - 0.02, z - 0.004, z + 0.026, shade(STONES[1 + (s > 0)], 0.92), 0.003)
    b.box(cx - 0.036, cx + 0.036, DEEP, hearth - 0.02, z, z + 0.006, PAINT, DARK)
    b.box(cx - 0.024, cx + 0.024, 0.0, 0.01, z + 0.005, z + 0.011, GLOW, shade(RED_HOT, 0.8))


def doorway(p):
    """The way in under the lean-to: a dark room behind a timber frame."""
    b = p.d
    x, w, sill, lintel = DOOR
    z, back = HALF, HALF - 0.06
    for pts, out in (([(x - w, sill, back), (x + w, sill, back), (x + w, lintel, back), (x - w, lintel, back)], (0, 0, 1)),
                     ([(x - w, sill, back), (x - w, sill, z), (x - w, lintel, z), (x - w, lintel, back)], (1, 0, 0)),
                     ([(x + w, sill, back), (x + w, sill, z), (x + w, lintel, z), (x + w, lintel, back)], (-1, 0, 0)),
                     ([(x - w, sill, back), (x + w, sill, back), (x + w, sill, z), (x - w, sill, z)], (0, 1, 0)),
                     ([(x - w, lintel, back), (x + w, lintel, back), (x + w, lintel, z), (x - w, lintel, z)], (0, -1, 0))):
        b.facet(pts, out, PAINT, DARK)
    for s in (-1, 1):
        xs = sorted((x + s * (w - 0.004), x + s * (w + 0.01)))
        b.box(*xs, sill - 0.01, lintel, z - 0.004, z + 0.01, PAINT, POSTS[1])
    b.box(x - w - 0.018, x + w + 0.018, lintel - 0.002, lintel + 0.016, z - 0.004, z + 0.013, PAINT, POSTS[2])


def tiles(p, eave, ridge, courses, width, seed, loose=0.0, tones=TILES):
    """A slope of tiles in tones; loose is the share that have ridden up and stand proud of the rest, never one at a gable, where it would
    be seen from beneath. Every tile that shows a side has one, down into the deck: a bare sheet looks hollow from the gable."""
    b, r = p.d, p.random
    x0, x1 = sorted((eave[0][0], eave[1][0]))
    for rgb, faces, out in roofing.laid(eave, ridge, tones, courses, width, thick=0.006, seed=seed):
        rgb = shade(rgb, r.uniform(0.93, 1.07))
        top, lip = ([Vector(q) for q in face] for face in faces)
        for q in top + lip:  # roofing.laid leaves out a last sliver of a tile: its neighbour takes its place
            q.x = x0 if q.x < x0 + width * 0.13 else x1 if q.x > x1 - width * 0.13 else q.x
        deck = [q - out * 0.0085 for q in top]
        ends = [x for x in (x0, x1) if any(abs(q.x - x) < 1e-5 for q in top)]
        if r.random() < loose and not ends:
            up = [q + out * 0.0065 for q in top]
            mid = sum(top, Vector()) / 4
            b.facet([tuple(q) for q in up], tuple(out), PAINT, shade(rgb, 1.06))
            for i in range(4):
                j = (i + 1) % 4
                b.facet([tuple(deck[i]), tuple(deck[j]), tuple(up[j]), tuple(up[i])], tuple((top[i] + top[j]) / 2 - mid), PAINT, shade(rgb, 0.92))
            continue
        b.facet([tuple(q) for q in top], tuple(out), PAINT, rgb)
        b.facet([tuple(q) for q in lip], (0, -0.3, 1 if eave[0][2] > 0 else -1), PAINT, shade(rgb, 0.85))
        for x in ends:
            i, j = [k for k, q in enumerate(top) if abs(q.x - x) < 1e-5]
            b.facet([tuple(top[i]), tuple(top[j]), tuple(deck[j]), tuple(deck[i])], (1 if x == x1 else -1, 0, 0), PAINT, shade(rgb, 0.92))


def roof(p):
    """A gable roof whose foot kicks out over the walls, in big tiles on a dark deck, under a stone ridge."""
    b, r = p.d, p.random
    over, kick = 0.022, (EAVE + 0.036, HALF * 0.80)   # where the slope turns: height, distance from the ridge
    foot = (EAVE - 0.012, HALF + 0.028)
    x0, x1 = X0 - over, X1 + over
    top = RIDGE_Y + 0.008
    deck = [(-foot[1], foot[0]), (-kick[1], kick[0]), (0, top), (kick[1], kick[0]), (foot[1], foot[0]),
            (foot[1] - 0.003, foot[0] - 0.012), (kick[1] - 0.004, kick[0] - 0.014), (0, top - 0.017), (-kick[1] + 0.004, kick[0] - 0.014),
            (-foot[1] + 0.003, foot[0] - 0.012)]
    with p.at(yaw=math.pi / 2):  # its outline is drawn in (z, y), and goes along the house
        b.plate([(-z, y) for z, y in deck], x0 + 0.0008, x1 - 0.0008, PAINT, UNDER_TILES, bevel=0.0015, face=shade(TILES[3], 0.95))
    for s in (-1, 1):
        def edge(y, z):
            return [(x0, y, s * z), (x1, y, s * z)]
        tiles(p, edge(*foot), edge(*kick), 2, 0.05, 21 + s, loose=0.1)
        tiles(p, edge(kick[0] + 0.001, kick[1]), edge(top, 0.0), 5, 0.05, 31 + s, loose=0.16)
    count = 7
    for k in range(count):
        a, c = x0 - 0.004 + (x1 - x0 + 0.008) * k / count, x0 - 0.004 + (x1 - x0 + 0.008) * (k + 1) / count
        y = top + r.uniform(-0.001, 0.0015)
        ring = lambda x: [(x, y - 0.021, -0.021), (x, y + 0.008, -0.015), (x, y + 0.014, -0.006), (x, y + 0.014, 0.006), (x, y + 0.008, 0.015), (x, y - 0.021, 0.021)]
        b.loft([ring(a + 0.0008), ring(c - 0.0008)], PAINT, shade(RIDGE[k % 3], r.uniform(0.95, 1.05)))


def chimney(p):
    """A thick stack of brick with odd stones built into it, standing on the forge and tapering to a heavy sooty cap."""
    b, r = p.d, p.random
    cx, cz = CHIMNEY_AT
    y0, y1 = EAVE - 0.01, CHIMNEY_TOP - 0.042
    half = lambda y: 0.064 + (0.047 - 0.064) * (y - y0) / (y1 - y0)

    def ring(h, y):
        return [(cx + a * h, y, cz + c * h) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    levels = [y0, 0.3, 0.4, 0.48, y1]
    faces = b.loft([ring(half(y), y) for y in levels], BRICK, CHIMNEY, cap0=False, cap1=False)
    b.stain(faces, SOOT, size=(0.6, 0.6, 0.6), amount=0.75, level=-1.0, fade=(0.47, y1))
    n = 12
    for k in range(n):  # stones: at the corners, and one or two in the faces
        y = 0.268 + (y1 - 0.03 - 0.268) * k / (n - 1) + r.uniform(-0.004, 0.004)
        h, side = half(y), k * 3 % 4
        sx, sz = ((-1, 1), (1, 1), (1, -1), (-1, -1))[side]
        proud = 0.006
        long, short = (0.036, 0.024) if k % 2 else (0.024, 0.036)
        xs, zs = sorted((cx + sx * (h + proud), cx + sx * (h - long))), sorted((cz + sz * (h + proud), cz + sz * (h - short)))
        rgb = mix(shade(r.choice(STONES), r.uniform(0.92, 1.04)), SOOT, 0.45 * max(0.0, (y - 0.44) / 0.12))
        worn_block(b, *xs, y - 0.012, y + 0.012, *zs, rgb, 0.003, bottom=True)
    for face, u, y in (("+z", 0.004, 0.307), ("+z", -0.004, 0.409), ("-x", 0.0, 0.332), ("-x", 0.004, 0.434), ("+x", 0.0, 0.382), ("-z", 0.0, 0.459)):
        at = (cz if face[1] == "z" else cx) + (1 if face[0] == "+" else -1) * (half(y) - 0.0005)
        wall_stone(p, face, at, u + (cx if face[1] == "z" else cz), y, 0.04, 0.022, depth=0.0065)
    # The cap: a collar of brick stepping out twice, sooty about the flue's mouth.
    out, mouth = 0.062, 0.033
    top = CHIMNEY_TOP
    collar = b.loft([ring(0.047, y1 - 0.002), ring(out - 0.007, y1 + 0.004), ring(out - 0.007, y1 + 0.01), ring(out, y1 + 0.013), ring(out, top - 0.003), ring(out - 0.003, top)],
           PAINT, CAP, cap0=False, cap1=False)
    b.stain(collar, SOOT, size=(0.05, 0.3, 0.05), amount=0.85, level=-0.7, fade=(y1 + 0.004, top))
    rim = b.loft([ring(out - 0.003, top), ring(mouth, top)], PAINT, mix(CAP, SOOT, 0.75), cap0=False, cap1=False)
    for f in rim:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        for loop in f.loops:  # black at the mouth, brick at the edge
            near = max(abs(loop.vert.co.x - cx), abs(-loop.vert.co.y - cz)) < mouth + 0.002
            loop[b.colour] = (*(SOOT if near else mix(CAP, SOOT, 0.6)), 1.0 - PAINT / KIND_STEPS)
    for i in range(4):
        q, low = ring(mouth, top), ring(mouth, top - 0.03)
        j = (i + 1) % 4
        b.facet([q[i], q[j], low[j], low[i]], (cx - (q[i][0] + q[j][0]) / 2, 0, cz - (q[i][2] + q[j][2]) / 2), PAINT, DARK)
    b.facet(ring(mouth, top - 0.03), (0, 1, 0), PAINT, shade(DARK, 0.4))


LEAN = (0.035, 0.305, HALF, 0.335, 0.206, 0.156)  # its left and right, back and front, and its roof's height at each


def lean_to(p):
    """The lean-to: planks of uneven length on a beam and two stout braced posts."""
    b, r = p.d, p.random
    x0, x1, z0, z1, y0, y1 = LEAN
    fall = (y1 - y0) / (z1 - z0)
    height = lambda z: y0 + fall * (z - z0)
    count = 7
    for k in range(count):
        a, c = x0 + (x1 - x0) * k / count, x0 + (x1 - x0) * (k + 1) / count
        end = z1 + r.uniform(-0.004, 0.012)
        lift, tilt = r.uniform(0.0, 0.003), r.uniform(-0.0015, 0.0015)
        rgb = shade(PLANKS[k * 3 % 4], r.uniform(0.94, 1.06))
        pts = lambda dy: [[(x, height(z) + dy + lift + (tilt if x == a else -tilt), z) for x, z in ((a + 0.0012, z), (c - 0.0012, z))] for z in (z0 - 0.002, end)]
        low, up = pts(0.0), pts(0.0095)
        half_z = (z0 + end) / 2 + r.uniform(-0.03, 0.03)  # each is a little darker toward its weathered foot
        mid_low, mid_up = ([(q[0][i][0], (q[0][i][1] + (q[1][i][1] - q[0][i][1]) * (half_z - z0) / (end - z0)), half_z) for i in (0, 1)] for q in (low, up))
        for (lo_a, up_a), (lo_b, up_b), f in (((low[0], up[0]), (mid_low, mid_up), 1.05), ((mid_low, mid_up), (low[1], up[1]), 0.95)):
            b.facet([up_a[0], up_a[1], up_b[1], up_b[0]], (0, 1, 0), PAINT, shade(rgb, f))
            b.facet([lo_a[0], lo_a[1], lo_b[1], lo_b[0]], (0, -1, 0), PAINT, shade(rgb, 0.6))
            for i, way in ((0, -1), (1, 1)):
                b.facet([lo_a[i], lo_b[i], up_b[i], up_a[i]], (way, 0, 0), PAINT, shade(rgb, 0.7))
        b.facet([low[1][0], low[1][1], up[1][1], up[1][0]], (0, 0, 1), PAINT, shade(rgb, 1.1))
        b.facet([low[0][0], low[0][1], up[0][1], up[0][0]], (0, 0, -1), PAINT, shade(rgb, 0.7))
    beam_z = z1 - 0.022
    beam_y = height(beam_z) - 0.0085
    b.block((x0 + 0.002, beam_y, beam_z), (x1 - 0.002, beam_y, beam_z), 0.018, 0.017, PAINT, POSTS[1], bevel=0.0025, edge=shade(POSTS[1], 1.25))
    b.block((x0 + 0.01, height(z0) - 0.01, z0 + 0.008), (x1 - 0.01, height(z0) - 0.01, z0 + 0.008), 0.014, 0.014, PAINT, POSTS[1], bevel=0.002)
    for x, way in ((x0 + 0.016, 1), (x1 - 0.016, -1)):
        b.block((x, DEEP, beam_z), (x, beam_y - 0.008, beam_z), 0.023, 0.023, PAINT, POSTS[0], bevel=0.003, edge=shade(POSTS[0], 1.25))
        b.bar((x + way * 0.004, beam_y - 0.048, beam_z), (x + way * 0.046, beam_y - 0.006, beam_z), 0.011, PAINT, POSTS[2])
        b.bar((x, beam_y - 0.046, beam_z - 0.004), (x, beam_y - 0.001, beam_z - 0.046), 0.011, PAINT, POSTS[2])


def house():
    p = Part("smithy", *HOUSE_AT, YAW, seed=23)
    walls(p)
    shutter(p, "-z", 0.09, 0.115, 0.03, 0.03)
    shutter(p, "+x", 0.0, 0.135, 0.026, 0.028)
    forge(p)
    doorway(p)
    roof(p)
    chimney(p)
    lean_to(p)
    return p.weather(vary=0.14, size=0.09, foot=0.06, grime=GRIME, dirt=0.3, fill=1.7)


def beside(name, x, z, yaw, seed):
    """A part of its own, for a thing that stands on its own ground: at (x, z) and turned by yaw as seen from the house."""
    c, s = math.cos(YAW), math.sin(YAW)
    return Part(name, HOUSE_AT[0] + x * c + z * s, HOUSE_AT[1] - x * s + z * c, YAW + yaw, seed=seed)


def anvil():
    """The anvil, larger than life, on its stump."""
    p = beside("anvil", 0.112, 0.352, -0.62, 5)
    b, r = p.d, p.random
    n, top = 10, 0.056
    flare = [r.uniform(0.94, 1.08) for _ in range(n)]
    ring = lambda rr, y: [(math.cos(i * math.tau / n) * rr * flare[i], y, math.sin(i * math.tau / n) * rr * flare[i]) for i in range(n)]
    sides = b.loft([ring(0.057, DEEP), ring(0.054, 0.008), ring(0.045, 0.03), ring(0.043, top - 0.004)], PAINT, BARK[0], cap0=False, cap1=False)
    for i, f in enumerate(sides):
        b.paint([f], PAINT, BARK[i * 7 % n % 3])
    b.loft([ring(0.043, top - 0.004), ring(0.039, top)], PAINT, shade(CUT_WOOD, 0.8), cap0=False, top=(PAINT, CUT_WOOD))
    for w, y0, y1, d, taper in ((0.031, top, top + 0.012, 0.021, 0.004), (0.017, top + 0.012, top + 0.028, 0.013, -0.003)):
        b.box(-w, w, y0, y1, -d, d, PAINT, IRON, taper=taper)
    y0, y1 = top + 0.028, top + 0.047
    b.slab(-0.04, 0.034, y0, y1, -0.0175, 0.0175, PAINT, IRON, bevel=0.003, edge=IRON_EDGE)
    b.facet([(-0.036, y1 + 0.0013, -0.014), (0.03, y1 + 0.0013, -0.014), (0.03, y1 + 0.0013, 0.014), (-0.036, y1 + 0.0013, 0.014)], (0, 1, 0), PAINT, IRON_EDGE)
    horn = lambda x, s, y: [(x, y + math.sin(a) * 0.0088 * s, math.cos(a) * 0.0155 * s) for a in (i * math.tau / 8 for i in range(8))]
    b.loft([horn(0.032, 1.0, y0 + 0.0095), horn(0.052, 0.72, y0 + 0.0115), horn(0.074, 0.16, y0 + 0.0155)], PAINT, mix(IRON, IRON_EDGE, 0.35))
    return p.weather(vary=0.1, size=0.05, foot=0.02, grime=GRIME, dirt=0.3, fill=1.7)


def logs():
    """One neat stack of six logs beside the lean-to, their pale ends to the front."""
    p = beside("logs", 0.372, 0.2, 0.0, 9)
    b, r = p.d, p.random
    size, n = 0.0235, 8
    for row, count in enumerate((3, 2, 1)):
        for k in range(count):
            x, y = (k - (count - 1) / 2) * 2.02 * size, size * 0.9 + row * 1.72 * size
            half, rr, turn = 0.084 + r.uniform(-0.006, 0.006), size * r.uniform(0.95, 1.03), r.uniform(0, 1)
            ring = lambda z, s: [(x + math.cos(turn + i * math.tau / n) * rr * s, y + math.sin(turn + i * math.tau / n) * rr * s, z) for i in range(n)]
            bark = b.loft([ring(-half, 1.0), ring(half, 1.0)], PAINT, BARK[0], cap0=False, cap1=False)
            for i, f in enumerate(bark):
                b.paint([f], PAINT, BARK[(i + k + row) % 3])
            for z, way in ((-half, -1), (half, 1)):
                b.loft([ring(z, 1.0), ring(z + way * 0.002, 0.84)], PAINT, BARK[2], cap0=False, cap1=False)
                rim, core = ring(z + way * 0.002, 0.84), ring(z + way * 0.002, 0.42)
                for i in range(n):
                    b.facet([rim[i], rim[(i + 1) % n], core[(i + 1) % n], core[i]], (0, 0, way), PAINT, CUT_WOOD)
                b.facet(core, (0, 0, way), PAINT, CUT_CORE)
    for s in (-1, 1):  # two sleepers carry them; on a slope these fill the gap
        b.box(-0.066, 0.066, DEEP, 0.006, s * 0.045 - 0.009, s * 0.045 + 0.009, PAINT, POSTS[1])
    return p.weather(vary=0.1, size=0.05, foot=0.02, grime=GRIME, dirt=0.3, fill=1.7)


def trough():
    """The quench trough, end on to the front between the forge and the lean-to's post: the left of the tile is left to its resource
    (BonusSpot). Planks flaring outward, brimming with water."""
    p = beside("trough", -0.01, 0.254, math.pi / 2, 13)
    b = p.d
    length, width, h, flare, t = 0.066, 0.031, 0.05, 0.009, 0.0075
    rect = lambda grow, y: [(sx * (length + grow), y, sz * (width + grow)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i, (y0, y1) in enumerate(((0.006, h * 0.5), (h * 0.5, h))):
        g0, g1 = flare * y0 / h, flare * y1 / h
        b.loft([rect(g0 + 0.001 * i, y0), rect(g1 + 0.001 * i, y1)], PAINT, TROUGH[i], cap0=False, cap1=False)
    outer, inner, low = rect(flare + 0.002, h), rect(flare - t, h), rect(flare - t - 0.002, h - 0.012)
    for i in range(4):
        j = (i + 1) % 4
        b.facet([outer[i], outer[j], inner[j], inner[i]], (0, 1, 0), PAINT, shade(TROUGH[2], 1.15))
        b.facet([inner[i], inner[j], low[j], low[i]], (-inner[i][0] - inner[j][0], 0, -inner[i][2] - inner[j][2]), PAINT, shade(TROUGH[1], 0.7))
    b.facet(rect(flare - t - 0.0015, h - 0.009), (0, 1, 0), PAINT, WATER)
    for s in (-1, 1):
        x = s * (length - 0.016)
        b.box(x - 0.009, x + 0.009, DEEP, 0.0075, -width - 0.012, width + 0.012, PAINT, POSTS[1])
    return p.weather(vary=0.1, size=0.05, foot=0.02, grime=GRIME, dirt=0.3, fill=1.7)


HOUSE_AT, YAW = (0.03, -0.02), 0.5


def workshop():
    return [house(), anvil(), logs(), trough()]
