"""The groundwater well, after its concept in docs/resource-concepts/improvement_improvement_groundwater_well/ (the top left cell of
muse2): a riveted steel water tank under a cone roof on four braced legs, and a small brick pump house with a slate roof that feeds
it through a thick pipe. A blue band round the tank says "water" from afar, and the tower is stockier than the concept's, which also
sets it apart from the oil well. Rivets, braces and pipe are few and drawn larger than life, to last at the game's distance.

Sizes are world units. The tower stands upright on the ground under its middle and so does the pump house; the pipe between them
is a "bank" part, whose vertices name the ground that carries them (Pipe), so on a slope it leads from the one's height to the other's.
The irrigated field is a cover the game drapes over the ground."""
from __future__ import annotations

import math

from mathutils import Vector

from . import kit_farm, roofing
from .kit_works import BRICK, PAINT, Part, mix, shade, tone
from .smithy import worn_block
from .watermill import proud

DEEP = -0.2  # the pump house's footing reaches this far down, for a tile across a hill
TOWER_DEEP = -0.32  # and the feet of the tower's legs, which stand far apart

STEEL = [tone(c) for c in (0x98A3AC, 0xA3ADB5, 0x8F9AA4, 0x9DA8B0)]  # the tank's plates
ROOF = [tone(c) for c in (0xBCC5CC, 0xAEB8C0, 0xC6CED4)]
FRAME = tone(0x86929B)
FRAME_EDGE = tone(0xA5B0B8)
RIVET = tone(0xB4BEC6)
BLUE = [tone(c) for c in (0x3E8ECF, 0x3886C6, 0x4596D6)]
PIPE, FLANGE = tone(0x7F939F), tone(0xA0B0BA)
RUST = tone(0x7E6250)
WALL = tone(0xA56A50)  # the workshop's brick
FRONT = 1.4  # how much lighter the front is painted: it lies in the shade of the eaves and away from the sun
BRICKS = [tone(c) for c in (0x8E5843, 0xB57A5E, 0x9C6049, 0xC08A6C)]
FOOTING = [tone(c) for c in (0xB4AC98, 0xA69E8B, 0xBFB7A3)]
TRIM = [tone(c) for c in (0xC2BAA6, 0xB3AB98)]
PLANKS = [tone(c) for c in (0x8A9396, 0x7E888C, 0x949C9F)]
IRON, DARK = tone(0x2E3236), tone(0x1D252B)
SLATES = [tone(c) for c in (0x85878B, 0x787B80, 0x92949A, 0x7E7D7E, 0x8B8A8A)]  # greyer than they show: the sky lights them blue
LEAD = tone(0xA0A6AB)
UNDER = tone(0x4A4C50)
GRIME = tone(0x5E5648)

HOUSE_AT, YAW = (-0.19, 0.14), 0.4
TOWER = (0.475, -0.07)  # where the tower stands, seen from the pump house
HALF_X, HALF_Z = 0.14, 0.1
EAVES, RIDGE = 0.18, 0.285
PIPE_X, PIPE_Y, PIPE_OUT = 0.082, 0.078, 0.192  # where the pipe leaves the front, and how far out it turns
PIPE_R = 0.029

LEGS = 0.33          # the height of the tank's foot
FOOT_R, HEAD_R = 0.196, 0.138  # how far from the middle the legs stand, and end under the tank
TANK_R, TANK_TOP = 0.156, 0.592
BAND = (0.436, 0.532)
APEX = 0.702


def rivets(b, spots, size=0.0068):
    """Rivet heads: flat domes, each (place, the way it looks out)."""
    for at, out in spots:
        at, out = Vector(at), Vector(out).normalized()
        side = out.cross(Vector((0, 1, 0))).normalized()
        up = side.cross(out)
        ring = lambda r, d: [tuple(at + out * d + (side * math.cos(i * math.tau / 6) + up * math.sin(i * math.tau / 6)) * r) for i in range(6)]
        low, high = ring(size, -0.001), ring(size * 0.55, size * 0.62)
        for i in range(6):
            j = (i + 1) % 6
            mid = (Vector(low[i]) + Vector(low[j])) / 2 - at
            b.facet([low[i], low[j], high[j], high[i]], tuple(mid.normalized() + out), PAINT, shade(RIVET, 0.9))
        b.facet(high, tuple(out), PAINT, shade(RIVET, 1.08))


def round_about(r, y, count, phase=0.0):
    """Places and outward ways round an upright drum."""
    for k in range(count):
        a = phase + k * math.tau / count
        yield (math.cos(a) * r, y, math.sin(a) * r), (math.cos(a), 0, math.sin(a))


def tank(p):
    """The tank: its dished bottom, the heavy ring it rests on, plates and the blue band."""
    b, n = p.d, 32
    low, high = BAND
    profile = [(0.03, LEGS - 0.05), (0.1, LEGS - 0.03), (TANK_R, LEGS), (TANK_R + 0.018, LEGS), (TANK_R + 0.018, LEGS + 0.03),
               (TANK_R, LEGS + 0.036), (TANK_R, (LEGS + low) / 2 + 0.018), (TANK_R, low), (TANK_R + 0.005, low + 0.003), (TANK_R + 0.005, high - 0.003),
               (TANK_R, high), (TANK_R, TANK_TOP)]

    def colour(i, k):
        if k < 2:
            return PAINT, shade(FRAME, 0.8)
        if k < 5:
            return PAINT, FRAME_EDGE if k == 4 else mix(FRAME, FRAME_EDGE, 0.45)
        if k in (7, 8, 9):
            return PAINT, shade(BLUE[i // 8 % 3], 1.15 if k == 9 else 1.0)
        return PAINT, STEEL[(i // 8 + (k > 9)) % 4]
    faces = b.revolve(0, 0, profile, n, colour, smooth=True)
    b.stain(faces[5 * n:7 * n], RUST, size=(0.035, 0.4, 0.035), amount=0.35, level=0.05, fade=(low, LEGS + 0.03))
    for k in range(4):  # the straps over the plates' upright joints
        a = k * math.tau / 4 + 0.2
        c, s = math.cos(a), math.sin(a)
        for y0, y1 in ((LEGS + 0.034, low), (high, TANK_TOP - 0.004)):
            mid = Vector((c * (TANK_R + 0.0005), 0, s * (TANK_R + 0.0005)))
            across = Vector((-s, 0, c)) * 0.012
            q = [mid - across, mid + across]
            lift = Vector((c, 0, s)) * 0.0045
            front = [tuple(v + lift + Vector((0, y, 0))) for v, y in ((q[0], y0), (q[1], y0), (q[1], y1), (q[0], y1))]
            b.facet(front, (c, 0, s), PAINT, shade(STEEL[1], 1.08))
            for v, way in ((q[0], -across), (q[1], across)):
                b.facet([tuple(v + d + Vector((0, y, 0))) for d, y in ((Vector() - lift, y0), (lift, y0), (lift, y1), (Vector() - lift, y1))],
                        tuple(way), PAINT, shade(STEEL[1], 0.85))
        rivets(b, [((c * (TANK_R + 0.0045), y, s * (TANK_R + 0.0045)), (c, 0, s)) for y in (LEGS + 0.06, LEGS + 0.095, high + 0.026)])
    rivets(b, round_about(TANK_R + 0.018, LEGS + 0.0155, 24, 0.07), 0.0078)
    for y in (low - 0.012, high + 0.011):
        rivets(b, round_about(TANK_R, y, 20, 0.12), 0.0062)


def cone(p):
    """The roof: sheets of steel between standing seams, and a ball on its tip."""
    b, n = p.d, 28
    eave = TANK_R + 0.021
    b.revolve(0, 0, [(TANK_R - 0.004, TANK_TOP - 0.004), (eave, TANK_TOP - 0.012), (eave + 0.001, TANK_TOP - 0.002)], n,
              lambda i, k: (PAINT, shade(FRAME, 0.75) if k == 0 else shade(ROOF[1], 0.9)))
    top = lambda i, k: (PAINT, shade(ROOF[i // 2 * 5 % 3], 1.0 if k == 0 else 1.07))
    b.revolve(0, 0, [(eave + 0.001, TANK_TOP - 0.002), (0.1, TANK_TOP + (APEX - TANK_TOP) * 0.5), (0.02, APEX)], n, top)
    for k in range(n // 2):
        a = 2 * k * math.tau / n
        c, s = math.cos(a), math.sin(a)
        b.bar((c * eave, TANK_TOP, s * eave), (c * 0.022, APEX, s * 0.022), 0.0085, PAINT, shade(ROOF[2], 1.12), h=0.0045)
    b.revolve(0, 0, [(0.027, APEX - 0.012), (0.027, APEX + 0.006), (0.013, APEX + 0.012), (0.013, APEX + 0.02), (0.022, APEX + 0.028),
                     (0.025, APEX + 0.038), (0.021, APEX + 0.05), (0.011, APEX + 0.058), (0.0, APEX + 0.06)], 12, lambda i, k: (PAINT, ROOF[0]), smooth=True)


def pier(b, half, top, rgb):
    """A concrete foot. It is lighter toward its bottom, which may stand bare down a slope: the shader darkens every foot by about as much."""
    c = 0.005
    ring = lambda h, y: [(-h, y, -h), (h, y, -h), (h, y, h), (-h, y, h)]
    faces = b.loft([ring(half, TOWER_DEEP), ring(half, -0.045), ring(half, top - c)], PAINT, rgb, cap0=False, cap1=False)
    for face in faces:
        for loop in face.loops:
            if loop.vert.co.z < -0.01:
                *old, kind = loop[b.colour]
                loop[b.colour] = (*shade(old, 2.4), kind)
    b.loft([ring(half, top - c), ring(half - c, top)], PAINT, shade(rgb, 1.15), cap0=False, top=(PAINT, rgb))


def legs(p):
    """Four legs on concrete feet, a girt round them, and one cross of thick braces on each side."""
    b = p.d
    ways = [(math.cos(k * math.tau / 4), math.sin(k * math.tau / 4)) for k in range(4)]
    out = lambda y: FOOT_R + (HEAD_R - FOOT_R) * y / LEGS
    spot = lambda k, y, draw=0.0: Vector((ways[k % 4][0] * (out(y) - draw), y, ways[k % 4][1] * (out(y) - draw)))
    for k in range(4):
        with p.at(*spot(k, 0.0), yaw=-k * math.tau / 4 + math.pi / 4):
            pier(b, 0.034, 0.028, FOOTING[k % 3])
            b.box(-0.023, 0.023, 0.027, 0.036, -0.022, 0.022, PAINT, FRAME)
        b.block(spot(k, 0.03), spot(k, LEGS + 0.004), 0.027, 0.027, PAINT, FRAME, bevel=0.006, edge=FRAME_EDGE, up=(ways[k][0], 0, ways[k][1]), skip_ends=True)
        b.bar(spot(k, LEGS - 0.012), spot(k + 1, LEGS - 0.012), 0.016, PAINT, FRAME, h=0.024)
        low, high = 0.062, LEGS - 0.04
        away = (spot(k, 0) + spot(k + 1, 0)).normalized() * 0.0045  # the two pass each other
        for a, c, side in ((k, k + 1, 1), (k + 1, k, -1)):
            b.bar(spot(a, low) + away * side, spot(c, high) + away * side, 0.0125, PAINT, mix(FRAME, FRAME_EDGE, 0.35))
        heart = (spot(k, low).lerp(spot(k + 1, high), out(low) / (out(low) + out(high)))) + away * 2.6
        rivets(b, [(heart, away)], 0.013)


def riser(p):
    """The upright pipe from the drum the pump's pipe runs into up to the tank's bottom."""
    p.d.revolve(0, 0, [(0.05, TOWER_DEEP), (0.05, 0.022), (0.043, 0.028), (0.043, 0.118), (0.052, 0.118), (0.052, 0.132), (0.03, 0.14), (0.026, 0.142), (0.026, LEGS - 0.04)], 14,
                lambda i, k: (PAINT, FLANGE if k in (1, 3, 4, 5, 6) else PIPE), smooth=True)


def place(x, z):
    """A place seen from the pump house, on the tile."""
    c, s = math.cos(YAW), math.sin(YAW)
    return HOUSE_AT[0] + x * c + z * s, HOUSE_AT[1] - x * s + z * c


def tower():
    p = Part("tower", *place(*TOWER), YAW, seed=7)
    legs(p)
    riser(p)
    tank(p)
    cone(p)
    return p.weather(vary=0.09, size=0.1, foot=0.03, grime=GRIME, dirt=0.15, fill=1.9)


class Pipe(Part):
    """The pipe, whose ends keep to the pump house and to the tower: each vertex is carried by the ground under the one, under the
    other or at a place between (ImprovementRenderer.Contours.cs reads the place in the UVs)."""

    def finish(self):
        ob = super().finish()
        x0, x1 = PIPE_X + 0.07, TOWER[0] - 0.09
        layer = ob.data.uv_layers.new(name="Carried")
        for loop in ob.data.loops:
            t = max(0.0, min(1.0, (ob.data.vertices[loop.vertex_index].co.x - x0) / (x1 - x0)))
            layer.data[loop.index].uv = (t * TOWER[0], 1 - t * TOWER[1])  # glTF counts v the other way
        return ob


def pipe():
    p = Pipe("bank_pipe", *HOUSE_AT, YAW, seed=5)
    b = p.d
    y, turn = PIPE_Y, Vector((PIPE_X, PIPE_Y, PIPE_OUT))
    end = Vector((TOWER[0], y, TOWER[1]))
    along = (end - turn).normalized()
    start, bend = Vector((PIPE_X, y, HALF_Z - 0.004)), 0.062
    a, c = turn - Vector((0, 0, bend)), turn + along * bend
    curve = [a.lerp(turn, t).lerp(turn.lerp(c, t), t) for t in (0, 0.17, 0.34, 0.5, 0.66, 0.83, 1)]
    stops = [c.lerp(end, t) for t in (0.25, 0.5, 0.75, 1.0)]  # it may climb between them
    b.sweep([start, *curve, *stops], PIPE_R, PAINT, PIPE, n=12, smooth=True, caps=False)

    def flange(at, way, r=PIPE_R + 0.013, thick=0.013):
        way = Vector(way).normalized()
        b.tube(at - way * thick, at + way * thick, r, PAINT, FLANGE, n=12)
    flange(start + Vector((0, 0, 0.012)), (0, 0, 1), PIPE_R + 0.017, 0.011)
    flange(c + along * 0.012, along)
    flange(c.lerp(end, 0.62), along)
    return p.weather(vary=0.1, size=0.07, foot=0.05, grime=GRIME, dirt=0.2, fill=1.8)


def walls(p):
    """Brick walls on a pale stone footing, brick piers at the corners and bricks here and there standing proud."""
    b, r = p.d, p.random
    x, z = HALF_X, HALF_Z
    for s in (-1, 1):
        b.facet([(-x, 0, s * z), (x, 0, s * z), (x, EAVES, s * z), (-x, EAVES, s * z)], (0, 0, s), BRICK, shade(WALL, FRONT if s > 0 else 1.0))
        b.facet([(s * x, 0, -z), (s * x, 0, z), (s * x, EAVES, z), (s * x, RIDGE - 0.004, 0), (s * x, EAVES, -z)], (s, 0, 0), BRICK, WALL)
    out = 0.011
    for lo, hi, across in ((-x, x, False), (-z, z, True)):
        count = 4 if not across else 3
        for side in (-1, 1):
            for k in range(count):
                a, c = lo + (hi - lo) * k / count, lo + (hi - lo) * (k + 1) / count
                tint = shade(r.choice(FOOTING), r.uniform(0.94, 1.04))
                deep = sorted((side * ((x if across else z) - 0.012), side * ((x if across else z) + out)))
                if across:
                    worn_block(b, *deep, DEEP, 0.027, a + 0.001, c - 0.001, tint)
                else:
                    past = out - 0.0008
                    worn_block(b, a - past * (k == 0) + 0.001, c + past * (k == count - 1) - 0.001, DEEP, 0.027, *deep, tint)
    for sx in (-1, 1):
        for sz in (-1, 1):
            xs, zs = sorted((sx * (x + 0.006), sx * (x - 0.03))), sorted((sz * (z + 0.006), sz * (z - 0.03)))
            b.box(*xs, 0.026, EAVES - 0.004, *zs, BRICK, shade(WALL, 1.08 * (FRONT if sz > 0 else 1.0)))
    for face, at, spots in (
            ("+z", z, ((-0.092, 0.06), (-0.09, 0.128), (0.012, 0.05), (0.03, 0.138), (0.052, 0.036), (0.1, 0.132), (-0.02, 0.146))),
            ("-z", -z, ((-0.09, 0.05), (-0.055, 0.12), (0.0, 0.045), (0.05, 0.142), (0.09, 0.08), (0.02, 0.145), (0.075, 0.045))),
            ("-x", -x, ((-0.05, 0.06), (0.045, 0.05), (0.052, 0.13), (-0.03, 0.17), (0.012, 0.215), (0.03, 0.18))),
            ("+x", x, ((-0.05, 0.13), (0.04, 0.06), (0.052, 0.14), (-0.03, 0.05), (0.0, 0.225), (0.035, 0.185)))):
        for u, y in spots:
            w, h = r.uniform(0.012, 0.016), 0.0062
            proud(p, face, at, u - w, u + w, y - h, y + h, 0.0035, shade(r.choice(BRICKS), r.uniform(0.94, 1.06)), worn=0.002)


def door(p):
    """A plank door in the front, in a pale stone frame, with two iron straps and a handle."""
    b, u, w, y0, y1 = p.d, -0.036, 0.032, 0.02, 0.122
    for k in range(3):
        proud(p, "+z", HALF_Z, u - w + 2 * w * k / 3 + 0.0008, u - w + 2 * w * (k + 1) / 3 - 0.0008, y0, y1, 0.005, PLANKS[k], worn=0.0015)
    for y in (0.045, 0.098):
        b.box(u - w, u + w * 0.6, y - 0.0045, y + 0.0045, HALF_Z + 0.004, HALF_Z + 0.0078, PAINT, IRON)
    b.box(u + w * 0.62, u + w * 0.82, 0.064, 0.078, HALF_Z + 0.004, HALF_Z + 0.012, PAINT, tone(0xB9A25E))
    for s in (-1, 1):
        u0, u1 = sorted((u + s * w, u + s * (w + 0.012)))
        proud(p, "+z", HALF_Z, u0, u1, y0, y1, 0.012, TRIM[s > 0], worn=0.003)
    proud(p, "+z", HALF_Z, u - w - 0.018, u + w + 0.018, y1, y1 + 0.018, 0.015, TRIM[0], worn=0.003)
    worn_block(b, u - w - 0.012, u + w + 0.012, DEEP, 0.018, HALF_Z, HALF_Z + 0.04, FOOTING[2])


def window(p, face, at, u, y, w, h):
    """A dark window between a stone sill and lintel, a bar up and one across."""
    proud(p, face, at, u - w, u + w, y - h, y + h, 0.002, DARK, worn=0.0)
    for u0, u1, y0, y1 in ((u - 0.0028, u + 0.0028, y - h, y + h), (u - w, u + w, y - 0.0028, y + 0.0028)):
        proud(p, face, at, u0, u1, y0, y1, 0.0055, FRAME_EDGE, worn=0.0005)
    for s in (-1, 1):
        u0, u1 = sorted((u + s * w, u + s * (w + 0.008)))
        proud(p, face, at, u0, u1, y - h, y + h, 0.008, PLANKS[2], worn=0.002)
    proud(p, face, at, u - w - 0.014, u + w + 0.014, y + h, y + h + 0.014, 0.009, TRIM[0], worn=0.003)
    proud(p, face, at, u - w - 0.014, u + w + 0.014, y - h - 0.012, y - h, 0.013, TRIM[1], worn=0.003)


def roof(p):
    """Big slates on a dark deck, pale barge boards at the gables and a lead ridge."""
    b = p.d
    ox, oz, lift = 0.018, 0.019, 0.006
    fall = (RIDGE - EAVES) / HALF_Z
    low, high = EAVES - oz * fall + lift, RIDGE + lift
    x, z = HALF_X + ox, HALF_Z + oz
    for s in (-1, 1):
        b.facet([(-x, low, s * z), (x, low, s * z), (x, high, 0), (-x, high, 0)], (0, 1, s), PAINT, UNDER)
        b.facet([(-x, low - 0.013, s * z), (x, low - 0.013, s * z), (x, high - 0.016, 0), (-x, high - 0.016, 0)], (0, -1, -s), PAINT, UNDER)
        b.facet([(-x, low, s * z), (x, low, s * z), (x, low - 0.013, s * z), (-x, low - 0.013, s * z)], (0, 0, s), PAINT, UNDER)
        for rgb, (top, lip), out in roofing.laid([(-x, low, s * z), (x, low, s * z)], [(-x, high, 0), (x, high, 0)], SLATES, 5, 0.043, thick=0.0075, seed=60 + s):
            rgb = shade(rgb, p.random.uniform(0.94, 1.08))
            b.facet(top, tuple(out), PAINT, rgb)
            b.facet(lip, (out[0], -0.2, out[2]), PAINT, shade(rgb, 1.25))
        for e in (-1, 1):
            b.bar((e * (x + 0.002), low - 0.005, s * (z + 0.002)), (e * (x + 0.002), high - 0.003, 0), 0.011, PAINT, LEAD, h=0.023)
    b.block((-x - 0.008, high + 0.005, 0), (x + 0.008, high + 0.005, 0), 0.032, 0.018, PAINT, LEAD, bevel=0.006)


def pump_house():
    p = Part("pump_house", *HOUSE_AT, YAW, seed=11)
    walls(p)
    door(p)
    window(p, "-x", -HALF_X, 0.0, 0.112, 0.021, 0.026)
    window(p, "+x", HALF_X, 0.0, 0.112, 0.021, 0.026)
    window(p, "-z", -HALF_Z, -0.02, 0.09, 0.03, 0.022)
    roof(p)
    return p.weather(vary=0.12, size=0.08, foot=0.04, grime=GRIME, dirt=0.15, fill=2.7)


def field():
    """The outline of the irrigated field: roundish, wandering in and out."""
    return lambda a: 0.42 + 0.03 * (math.sin(3 * a + 0.5) * 0.6 + math.sin(5 * a + 2.6) * 0.4)


def groundwater_well():
    return [kit_farm.cover(None, "fields", field(), tile=1.1, angle=0.6, feather=0.12, seed=4, x=0.3, z=0.3), pump_house(), tower(), pipe()]
