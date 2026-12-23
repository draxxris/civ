"""Timber-framed houses and their parts for the settlements: cream plaster between dark beams on a stone footing, under a
steep roof of red tiles with a stone chimney.

What shows is what is built: walls, tiles, beams and stones are single faces (Built.sheet) laid on one another, with no
back or inside, since the game draws no back faces. A face takes one colour, or one for each corner, so a tile is
darker where the next course shades it and a wall is grimy at its foot at no cost in triangles.

Walls are written as text, a letter for each bay between two posts (see wall)."""
from __future__ import annotations

import contextlib
import math

from mathutils import Matrix, Vector

from . import roofing
from .kit_town import KIND_STEPS, PLAIN, PLASTER, SCALE, Part, _blender, shade, srgb
from .rocks import DEEP

CREAM = [srgb(c) for c in (0xFFEEC4, 0xFFEABA, 0xFFF1CE)]  # plaster (see Built._limewash)
SHADE = Vector((0.8, 0.0, 0.6))  # the way the sunlight goes over the ground, from the back left: walls that look this way are in shade
LIFT = 1.3  # how far the plaster on those walls is turned up to the sky
WARM = (1.0, 0.95, 0.76)  # and its tint there, against the blue of the sky's light
TIMBER = [srgb(c) for c in (0x6E503A, 0x624632, 0x7A5A42)]
DOOR = [srgb(c) for c in (0x8A5F3E, 0x7B5436, 0x966A47)]
STONE = [srgb(c) for c in (0x9C9A94, 0x8C8A85, 0xABA8A0, 0x827F7A)]
JOINT = srgb(0x5E5A54)
GLASS = [srgb(c) for c in (0x36434F, 0x232B34)]  # its upper and lower edge
IRON = srgb(0x4A4745)
SOOT = srgb(0x2A2624)
GREEN, BLUE, OCHRE = srgb(0x4F8552), srgb(0x4C7396), srgb(0xB98A45)  # shutters
# The tiles of a roof: mostly of one red, some burnt darker, some paler.
REDS = [srgb(c) for c in (0xC0523A, 0xC0523A, 0xCC5E40, 0xB04838, 0xD56C48, 0xA04034)]
RUST = [srgb(c) for c in (0xC65C3A, 0xC65C3A, 0xD26A44, 0xB65036, 0xDA7A4E, 0xA64832)]
CRIMSON = [srgb(c) for c in (0xB64838, 0xB64838, 0xC3543E, 0xA64038, 0xCC6246, 0x963A34)]
SLATES = [srgb(c) for c in (0x4F5057, 0x474850, 0x595A61, 0x404148, 0x63636A)]


class Built(Part):
    """A part whose sheets may take a colour for each of their corners."""

    def __init__(self, name, seed=1):
        super().__init__(name, seed)
        self.eaves = []  # what its roofs cover, each (x0, x1, z0, z1) in the part (check_apart)
        self.stones = []  # the corners of its paving stones, (x, z) in the part (check_apart)

    @contextlib.contextmanager
    def sized(self, k):
        """Build the enclosed pieces, and note their roofs, k times as large."""
        self._frames.append(self._frames[-1] @ Matrix.Scale(k, 4))
        before, self.eaves = self.eaves, []
        try:
            yield self
        finally:
            self._frames.pop()
            self.eaves = before + [tuple(v * k for v in e) for e in self.eaves]

    def onto_tile(self, x, z):
        """Where a point of the part comes to lie on the tile, seen from above, in world units."""
        c, s, x, z = math.cos(self.yaw), math.sin(self.yaw), x * SCALE, z * SCALE
        return Vector((self.offset[0] + x * c + z * s, self.offset[2] - x * s + z * c))

    def _lay_sheets(self):
        for points, kind, rgb, out in self.sheets:
            corners = [self.bm.verts.new(_blender(q)) for q in points]
            face = self.bm.faces.new(corners)
            face.normal_update()
            if face.normal.dot(_blender(out)) < 0:
                face.normal_flip()
            tones = [rgb] * len(corners) if isinstance(rgb[0], float) else rgb
            for loop in face.loops:
                self.paint_corner(loop, kind, tones[corners.index(loop.vert)])

    def finish(self):
        ob = super().finish()
        self._limewash(ob.data)
        return ob

    def _limewash(self, mesh):
        """Keep the plaster pale in shade. The player mostly sees the walls that look away from the sun, where the plaster
        texture's grain and joints turn them grey and an upright face gets little of the sky's light. So plaster is plain paint, and
        what looks away from the sun, or to the front, where neighbours often shade it, is shaded as if it leaned back toward the sky;
        the sunlit walls behind keep their own normals."""
        colours = mesh.color_attributes["Color"].data
        normals = [n.vector.copy() for n in mesh.corner_normals]
        turned = Matrix.Rotation(-self.yaw, 3, "Z")
        way, front = turned @ Vector((SHADE.x, -SHADE.z, 0.0)), turned @ Vector((0.0, -1.0, 0.0))
        found = False
        for face in mesh.polygons:
            if round((1 - colours[face.loop_start].color[3]) * KIND_STEPS) != PLASTER:
                continue
            found = True
            share = min(1.0, max(0.0, face.normal.dot(way) * 2.5, face.normal.dot(front) * 1.3))
            normal = (face.normal + Vector((0.0, 0.0, LIFT * share))).normalized()
            warm = [1 + (w - 1) * share for w in WARM]
            for i in face.loop_indices:
                colours[i].color = (*(c * w for c, w in zip(colours[i].color, warm)), 1.0 - PLAIN / KIND_STEPS)
                normals[i] = normal
        if found:
            mesh.normals_split_custom_set(normals)

    def tone(self, tones, spread=0.05):
        return shade(self.random.choice(tones), self.random.uniform(1 - spread, 1 + spread))

    @contextlib.contextmanager
    def side(self, k, hw, hd):
        """Work on one side of a block 2 hw by 2 hd: 0 the front, 1 the right, 2 the back, 3 the left. x then runs along it
        from its middle, z out of it from its face."""
        reach = hw if k % 2 else hd
        yaw = k * math.pi / 2
        with self.place(math.sin(yaw) * reach, math.cos(yaw) * reach, yaw):
            yield (hd if k % 2 else hw)

    def strip(self, a, b, w, out, tone, back=0.0, ends=False, thin=False):
        """A flat timber or stone w wide on a face looking to +Z, from (x, y) a to b, standing out from it; hewn, so not
        quite of one width. ends closes it at its ends, where they show;
        thin leaves out its sides too."""
        a, b = Vector(a), Vector(b)
        n = (b - a).normalized().orthogonal() * w / 2
        k, m = self.random.uniform(0.9, 1.1), self.random.uniform(0.9, 1.1)
        ring = [a - n * k, b - n * m, b + n * m, a + n * k]
        self.sheet([(*q, out) for q in ring], PLAIN, shade(tone, self.random.uniform(0.94, 1.08)), (0, 0, 1))
        for i in range(4):
            if thin or (i % 2 and not ends):
                continue
            q, r = ring[i], ring[(i + 1) % 4]
            way = (q + r - a - b) if not i % 2 else (r + q) / 2 - (a + b) / 2
            self.sheet([(*q, back), (*r, back), (*r, out), (*q, out)], PLAIN, shade(tone, 1.12 if way.y > abs(way.x) else 0.82), (way.x, way.y, 0))

    def block(self, x0, x1, y0, y1, z0, z1, tone, top=1.1):
        """A box without its underside, its top paler."""
        for k in range(4):
            with self.place((x0 + x1) / 2, (z0 + z1) / 2):
                with self.side(k, (x1 - x0) / 2, (z1 - z0) / 2) as h:
                    self.sheet([(-h, y0, 0), (h, y0, 0), (h, y1, 0), (-h, y1, 0)], PLAIN, tone, (0, 0, 1))
        self.sheet([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], PLAIN, shade(tone, top), (0, 1, 0))


# --- roofs ------------------------------------------------------------------------------------------------------------

class Gable:
    """The shape of a pitched roof along X over walls 2 hw by 2 hd that end at y = wall: steep,
    kicked out a little at the
    eaves, its ridge sagging in the middle and running out past the eaves at both ends."""

    def __init__(self, hw, hd, wall, rise, over=0.015, lean=0.006, sag=0.006, ends=0.012):
        self.hw, self.hd, self.wall, self.rise = hw, hd, wall, rise
        self.over, self.lean, self.sag, self.ends = over, lean, sag, ends

    def at(self, u, t, side):
        """The point u (0 to 1) along the roof and t of the way up the slope that looks to side (+1 the front)."""
        half = self.hw + self.ends + self.lean * t
        x = (2 * u - 1) * half
        k = 1 - t
        low = self.wall - self.over * self.rise / self.hd
        y = low + (self.wall + self.rise - low) * t - self.sag * 4 * u * (1 - u) * t + 0.008 * k ** 4
        return Vector((x, y, side * (self.hd + self.over) * k))

    def outline(self):
        """The ground the roof covers, as (x0, x1, z0, z1)."""
        x, z = self.hw + self.ends + self.lean + 0.002, self.hd + self.over
        return -x, x, -z, z

    def ridge(self, u):
        return self.at(u, 1.0, 1)


def tiles(p: Built, roof: Gable, tones, courses, across, thick=0.0042, ridge=None, spans=4):
    """The roof laid tile by tile: each course under the foot of the next, joints staggered, every tile a little
    longer or shorter, its foot catching the light and its head in the shade of the next. Below them a skin that closes the
    joints and the edges of the roof."""
    r = p.random
    dark = shade(tones[-1], 0.62)
    for side in (1, -1):
        out = (roof.at(0.5, 0.5, side) - roof.at(0.5, 0.5, -side)).normalized() * 0.9 + Vector((0, 0.6, 0))
        slope = (roof.at(0.5, 1, side) - roof.at(0.5, 0, side)).normalized()
        up = slope.cross(Vector((1, 0, 0)))
        up = up if up.y > 0 else -up
        for i in range(spans):
            a, b = i / spans, (i + 1) / spans
            q = [roof.at(a, 0, side), roof.at(b, 0, side), roof.at(b, 0.3, side) - up * 0.0025, roof.at(a, 0.3, side) - up * 0.0025]
            p.sheet(q, PLAIN, dark, out)
            p.sheet([q[3], q[2], roof.at(b, 1, side) - up * 0.0015, roof.at(a, 1, side) - up * 0.0015], PLAIN, dark, out)
            p.sheet([q[0], q[1], q[1] - up * 0.007, q[0] - up * 0.007], PLAIN, dark, (0, -0.2, side))
        for c in range(courses):
            low, high = c / courses, min(1.0, (c + 1.12) / courses)
            joints = [(i + (0.5 if c % 2 else 0.0) + r.uniform(-0.14, 0.14)) / across for i in range(across + 1)]
            joints = [0.0] + [u for u in joints if 0.38 / across < u < 1 - 0.38 / across] + [1.0]
            for a, b in zip(joints, joints[1:]):
                foot = low - r.uniform(0.0, 0.16) / courses
                lift = up * thick * r.uniform(0.8, 1.3)
                q = [roof.at(a, foot, side), roof.at(b, foot, side), roof.at(b, high, side) + up * 0.0008, roof.at(a, high, side) + up * 0.0008]
                tone = p.tone(tones)
                top = [q[0] + lift, q[1] + lift, q[2], q[3]]
                p.sheet(top, PLAIN, [shade(tone, 1.07), shade(tone, 1.07), shade(tone, 0.8), shade(tone, 0.8)], out)
                p.sheet([q[0], q[1], top[1], top[0]], PLAIN, shade(tone, 0.72), (0, 0, side))
    # The verges: the roof's thickness at both ends, a board under it.
    for end, u in ((-1, 0.0), (1, 1.0)):
        for side in (1, -1):
            # The underside of what stands out past the gable, seen from beside the other slope.
            a, b, x = roof.at(u, 0.0, side), roof.at(u, 1.0, side), Vector((-end * (roof.ends + roof.lean + 0.002), 0, 0))
            low = Vector((0, -0.006, 0))
            p.sheet([a + low, b + low, b + low + x, a + low + x], PLAIN, shade(TIMBER[1], 0.8), (0, -1, -side))
            for lo, hi in ((0.0, 0.1), (0.1, 0.5), (0.5, 1.0)):
                a, b = roof.at(u, lo, side), roof.at(u, hi, side)
                drop = Vector((0, 0.0105, 0))
                x = Vector((end * 0.0005, 0, 0))
                p.sheet([a + x + drop * 0.3, b + x + drop * 0.3, b - drop + x, a - drop + x], PLAIN, shade(tones[1], 0.8), (end, 0, 0))
                if not lo:
                    continue
                x = Vector((-end * 0.003, 0, 0))
                p.sheet([a + x - drop, b + x - drop, b + x - drop * 2.0, a + x - drop * 2.0], PLAIN, shade(TIMBER[1], 0.95), (end, 0, 0))
    # The ridge: half-round tiles end to end.
    count = max(5, round(across * 0.62))
    cap = [(-0.0095, -0.0065), (-0.006, 0.0045), (0.006, 0.0045), (0.0095, -0.0065)]
    for i in range(count):
        a, b = roof.ridge(i / count), roof.ridge((i + 1) / count)
        a.x += -0.002 if i == 0 else 0.0
        b.x += 0.002 if i == count - 1 else 0.0
        tone = shade(p.tone(ridge or tones[:4]), 0.95)
        f = r.uniform(0.95, 1.12)
        for (z0, y0), (z1, y1) in zip(cap, cap[1:]):
            y0, y1 = y0 * f + 0.004, y1 * f + 0.004
            p.sheet([(a.x, a.y + y0, z0), (b.x, b.y + y0, z0), (b.x, b.y + y1, z1), (a.x, a.y + y1, z1)], PLAIN,
                    [shade(tone, k * (1.1 if y0 == y1 else 0.95)) for k in (1.06, 0.84, 0.84, 1.06)], (0, y0 + y1 + 0.004, z0 + z1))
        if i in (0, count - 1):
            end = a if i == 0 else b
            p.sheet([(end.x, end.y + y * f + 0.004, z) for z, y in cap], PLAIN, shade(tone, 0.8), (-1 if i == 0 else 1, 0, 0))


def check_apart(parts, gap=0.01, lawn=None):
    """Stop when the roofs of two parts come nearer than gap (world units) to one another, seen from above. On a slope every
    part stands at a height of its own, so roofs that lie over one another cut into each other there. Stop also when a
    roof comes nearer than lawn to a paving stone, but for the roof of a well: houses stand on grass, with a strip of it to
    be seen between them and the paving, and room in it for a doorstep, which reaches 0.02 out past the eaves."""
    def corners(p, eaves):
        x0, x1, z0, z1 = eaves
        return [p.onto_tile(x, z) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]

    def clear(a, b):
        """The widest gap between two outlines along a line square to a side of either."""
        widest = -math.inf
        for q in (a, b):
            for i in range(len(q)):
                way = (q[i] - q[i - 1]).normalized().orthogonal()
                u, v = ([w.dot(way) for w in r] for r in (a, b))
                widest = max(widest, min(u) - max(v), min(v) - max(u))
        return widest

    roofs = [(p, corners(p, e)) for p in parts for e in getattr(p, "eaves", ())]
    for i, (p, a) in enumerate(roofs):
        for q, b in roofs[i + 1:]:
            if p is not q and clear(a, b) < gap:
                raise ValueError(f"The roofs of {p.name} and {q.name} are {clear(a, b):.3f} apart, less than {gap}")
    if lawn is not None:
        stones = [(p, [p.onto_tile(*q) for q in stone]) for p in parts for stone in getattr(p, "stones", ())]
        for p, a in roofs:
            near = min((clear(a, stone) for _, stone in stones), default=math.inf)
            if near < lawn and not p.name.startswith("well"):
                raise ValueError(f"The roof of {p.name} is {near:.3f} from the paving, less than {lawn}")
    return parts


# --- walls ------------------------------------------------------------------------------------------------------------

def footing(p: Built, hw, hd, top, out=0.007, stone=0.034, tones=STONE):
    """A stone footing: a course of blocks with open joints, deep enough to stand bare down a slope. Its foot is painted
    paler by about as much as the game darkens it, or it would end black."""
    a, b = hw + out - 0.0015, hd + out - 0.0015
    for k in range(4):
        with p.side(k, a, b) as h:
            p.sheet([(-h, DEEP, 0), (h, DEEP, 0), (h, top - 0.001, 0), (-h, top - 0.001, 0)], PLAIN, JOINT, (0, 0, 1))
            n = max(3, round(2 * h / stone))
            cuts = [-h - 0.0015] + [-h + 2 * h * (i + p.random.uniform(-0.2, 0.2)) / n for i in range(1, n)] + [h + 0.0015]
            for x0, end in zip(cuts, cuts[1:]):
                tone, x1 = p.tone(tones), end - (0.0016 if end != cuts[-1] else 0)
                p.sheet([(x0, DEEP, 0.0015), (x1, DEEP, 0.0015), (x1, top, 0.0015), (x0, top, 0.0015)], PLAIN,
                        [shade(tone, 1.5)] * 2 + [shade(tone, 1.04)] * 2, (0, 0, 1))
                inner = h - out if k % 2 else h + 1  # two sides' ledges must not lie in one another at the corners
                x0, x1 = max(x0, -inner), min(end, inner)
                p.sheet([(x0, top, 0.0015), (x1, top, 0.0015), (x1, top, -out), (x0, top, -out)], PLAIN, shade(tone, 1.12), (0, 1, 0))


def plaster(p: Built, points, tint=1.0):
    """A field of plaster, a little lighter or darker than the next, grimy toward its foot."""
    f = tint * p.random.uniform(0.965, 1.03)
    tone = tuple(c * f for c in p.random.choice(CREAM))
    lo, hi = min(q[1] for q in points), max(q[1] for q in points)
    p.sheet([(*q, 0.0) for q in points], PLASTER, [tuple(c * (0.94 + 0.06 * (q[1] - lo) / (hi - lo)) for c in tone) for q in points], (0, 0, 1))


def window(p: Built, x, y, w, h, shutters=None, frame=TIMBER):
    """A window with its middle at x and its sill at y: dark glass behind a cross of bars in a heavy frame, a sill, and
    perhaps a pair of open shutters."""
    a, b = x - w / 2, x + w / 2
    p.sheet([(a, y, 0.0007), (b, y, 0.0007), (b, y + h, 0.0007), (a, y + h, 0.0007)], PLAIN, [GLASS[1]] * 2 + [GLASS[0]] * 2, (0, 0, 1))
    tone = p.tone(frame)
    p.strip((x, y), (x, y + h), 0.0026, 0.0024, tone, thin=True)
    p.strip((a, y + h * 0.55), (b, y + h * 0.55), 0.0026, 0.0026, tone, thin=True)
    for q, r in (((a, y), (a, y + h)), ((b, y), (b, y + h))):
        p.strip(q, r, 0.0056, 0.0062, tone)
    p.strip((a - 0.004, y + h), (b + 0.004, y + h), 0.0062, 0.0072, tone, ends=True)
    p.strip((a - 0.0055, y - 0.001), (b + 0.0055, y - 0.001), 0.0062, 0.0095, shade(tone, 1.1), ends=True)
    if shutters:
        for s in (-1, 1):
            c = x + s * (w / 2 + 0.0092)
            p.strip((c, y + 0.001), (c, y + h + 0.001), 0.0118, 0.0056, shutters, ends=True)
            for t in (0.22, 0.78):
                p.strip((c - 0.005, y + h * t), (c + 0.005, y + h * t), 0.003, 0.0068, shade(shutters, 0.8), back=0.0056)


def door(p: Built, x, y, w, h):
    """A plank door in a heavy frame, a stone step before it."""
    for k in range(3):
        a, b = x - w / 2 + w * k / 3, x - w / 2 + w * (k + 1) / 3
        tone = shade(DOOR[k], p.random.uniform(0.92, 1.05))
        p.sheet([(a, y, 0.0009), (b - 0.0006, y, 0.0009), (b - 0.0006, y + h, 0.0009), (a, y + h, 0.0009)], PLAIN, [shade(tone, 0.85)] * 2 + [tone] * 2, (0, 0, 1))
    for t in (0.24, 0.76):
        p.strip((x - w / 2, y + h * t), (x + w * 0.32, y + h * t), 0.003, 0.0022, IRON, thin=True)
    tone = p.tone(TIMBER)
    for s in (-1, 1):
        p.strip((x + s * w / 2, y), (x + s * w / 2, y + h), 0.0064, 0.0075, tone)
    p.strip((x - w / 2 - 0.005, y + h), (x + w / 2 + 0.005, y + h), 0.0072, 0.0085, tone, ends=True)
    p.block(x - w * 0.72, x + w * 0.72, DEEP, y - 0.004, 0.0, 0.021, STONE[2])


WIDE = {"D": 0.032, "W": 0.032, "S": 0.052, "N": 0.024}  # the bays that hold something; the rest share what is left


def wall(p: Built, half, y0, y1, bays, shutters=None, tint=1.0, beam=0.0078):
    """One storey of a timber-framed wall on a face looking to +Z, 2 half long, from y0 to y1. bays is its text, a letter for each
    bay from left to right: D a door, W a window, N a narrow one, S one with shutters, / and \\ a brace rising to the right and to the
    left, X two crossed, H a rail with a brace below it, - a rail, . bare plaster."""
    free = [c for c in bays if c not in WIDE]
    taken = sum(WIDE.get(c, 0) for c in bays)
    share = (2 * half - taken) / len(free) if free else 0.0
    spread = 1.0 if free else 2 * half / taken
    x, tall = -half, y1 - y0
    for i, c in enumerate(bays):
        w = WIDE[c] * spread if c in WIDE else share
        a, b, mid = x, x + w, x + w / 2
        x = b
        plaster(p, [(a, y0), (b, y0), (b, y1), (a, y1)], tint)
        if i:
            p.strip((a, y0), (a, y1), beam, 0.0046, p.tone(TIMBER))
        lo, hi, brace = (a, y0), (b, y1), p.tone(TIMBER)
        if c in "/X":
            p.strip(lo, hi, beam * 0.86, 0.0036, brace)
        if c in "\\X":
            p.strip((b, y0), (a, y1), beam * 0.86, 0.0032, p.tone(TIMBER))
        if c in "H-":
            y = y0 + tall * 0.55
            p.strip((a, y), (b, y), beam * 0.9, 0.004, brace)
            if c == "H":
                p.strip((a, y0), (b, y), beam * 0.8, 0.0034, brace)
        if c in "WSN":
            h = min(0.031, tall * 0.5)
            sill = y0 + tall * 0.36
            p.strip((a, sill - 0.0035), (b, sill - 0.0035), beam * 0.9, 0.004, brace)
            window(p, mid, sill, {"N": 0.015}.get(c, 0.021), h, shutters if c == "S" else None)
        if c == "D":
            door(p, mid, y0, 0.0235, min(0.05, tall * 0.72))


def gable_end(p: Built, roof: Gable, end, y0, text, tint=1.0):
    """The triangle of a gable: a post or a window in its middle and struts. text is W for the window, K for a post with struts
    rising to it, V for struts falling from it."""
    half = roof.hd
    u = 0.5 + end * 0.5 * (roof.hw / (roof.hw + roof.ends))
    top = roof.at(u, 1.0, 1).y - 0.004
    peak = top - y0
    for s in (-1, 1):
        plaster(p, [(0, y0), (s * half, y0), (0, top)], tint)
    slope = peak / half
    beam = 0.0074
    if text == "W":
        w, h = 0.018, min(0.026, peak * 0.42)
        for s in (-1, 1):
            x = s * (w / 2 + 0.0045)
            p.strip((x, y0), (x, y0 + (half - abs(x)) * slope), beam * 0.8, 0.004, p.tone(TIMBER))
            foot = half * 0.62
            p.strip((s * foot, y0), (s * (w / 2 + 0.006), y0 + peak * 0.36), beam * 0.8, 0.0034, p.tone(TIMBER))
        window(p, 0, y0 + peak * 0.16, w, h)
    else:
        p.strip((0, y0), (0, top), beam, 0.0044, p.tone(TIMBER))
        for s in (-1, 1):
            a, b = ((s * half * 0.62, y0), (0, y0 + peak * 0.6)) if text == "K" else ((0, y0 + peak * 0.05), (s * half * 0.47, y0 + peak * 0.5))
            p.strip(a, b, beam * 0.85, 0.0036, p.tone(TIMBER))
    for s in (-1, 1):  # rafters under the verge
        p.strip((s * (half - beam * 0.75), y0), (0, top - beam * 1.2), beam, 0.003, p.tone(TIMBER))


def chimney(p: Built, x, z, foot, top, w=0.024, d=None, tones=STONE):
    """A stone stack in courses with a heavy cap and a sooty mouth."""
    d = d or w
    n = max(2, round((top - foot) / 0.028))
    for k in range(n):
        g = p.random.uniform(-0.0009, 0.0009)
        a, b = w / 2 + g, d / 2 + g
        p.block(x - a, x + a, foot + (top - foot) * k / n, foot + (top - foot) * (k + 1) / n, z - b, z + b, p.tone(tones, 0.09), top=1.0)
    a, b, e = w / 2 + 0.0045, d / 2 + 0.0045, 0.0065
    y0, y1 = top - 0.001, top + 0.0085
    for box in ((x - a, x + a, z - b, z - b + e), (x - a, x + a, z + b - e, z + b), (x - a, x - a + e, z - b + e, z + b - e), (x + a - e, x + a, z - b + e, z + b - e)):
        p.block(box[0], box[1], y0, y1, box[2], box[3], p.tone(tones, 0.04), top=1.0)
    p.sheet([(x - a, y1 - 0.004, z - b), (x + a, y1 - 0.004, z - b), (x + a, y1 - 0.004, z + b), (x - a, y1 - 0.004, z + b)], PLAIN, SOOT, (0, 1, 0))


def house(p: Built, w, d, floors, rise, front, back=None, left=None, right=None, ends="WK", base=0.018, jetty=0.007, courses=8, across=12,
          stack=None, tones=REDS, shutters=None, tint=1.0, sag=0.006, over=0.015, verge=0.012):
    """A house w along X (its ridge) by d, on its footing. floors are its storeys' heights, from the ground up, each standing out by
    jetty past the one below; front, back, left and right hold a wall's text for each storey (see wall), ends the letters of
    its left and right gables. stack places the chimney: (x, z, height above the ridge, width)."""
    hw, hd = w / 2, d / 2
    footing(p, hw, hd, base)
    texts = [front, right or ["/\\"] * len(floors), back or ["/.\\"] * len(floors), left or ["/\\"] * len(floors)]
    y, slope = base, rise / (hd + jetty * (len(floors) - 1))
    for storey, tall in enumerate(floors):
        if storey:
            hw, hd = hw + jetty, hd + jetty
        y0, y1 = y, y + tall
        y = y1
        under = y1 - (0.0066 * slope if storey == len(floors) - 1 else 0.0)  # what stands out from the wall ends below the roof
        for k in range(4):
            with p.side(k, hw, hd) as half:
                wall(p, half, y0, y1, texts[k][storey], shutters, tint)
                # The sill, or the bressumer over a jetty with the ends of its joists below, and the plate at the top.
                p.strip((-half - 0.005, y0 + 0.004), (half + 0.005, y0 + 0.004), 0.0095, 0.0056, p.tone(TIMBER), back=-jetty if storey else 0.0)
                if k % 2 and storey == len(floors) - 1:  # the tie beam of a gable
                    p.strip((0.008 - half, y1 - 0.003), (half - 0.008, y1 - 0.003), 0.0085, 0.0052, p.tone(TIMBER))
                    continue
                p.strip((-half - 0.005, under - 0.004), (half + 0.005, under - 0.004), 0.0085, 0.0052, p.tone(TIMBER))
        for sx in (-1, 1):
            for sz in (-1, 1):
                a, b = sorted((sx * (hw - 0.0045), sx * (hw + 0.0062)))
                c, e = sorted((sz * (hd - 0.0045), sz * (hd + 0.0062)))
                p.block(a, b, y0 - (0.003 if storey else 0), under, c, e, p.tone(TIMBER))
    roof = Gable(hw, hd, y, rise, over=over, sag=sag, ends=verge)
    p.eaves.append(roof.outline())
    for k, end, text in ((1, 1, ends[1]), (3, -1, ends[0])):
        with p.side(k, hw, hd):
            gable_end(p, roof, end, y, text, tint)
    tiles(p, roof, tones, courses, across)
    if stack:
        x, z, above, wide = stack
        chimney(p, x, z, y + rise * 0.35, y + rise + above, wide)
    return roof


# --- pieces of churches -----------------------------------------------------------------------------------------------

def lancet(p: Built, x, y, w, h, tones, thick=0.0045, louvres=0):
    """A pointed window: dark glass, or louvres, in a surround."""
    a, spring = w / 2, y + h - w * 0.75
    head = [(x + a, spring), (x + a * 0.62, spring + w * 0.44), (x, y + h), (x - a * 0.62, spring + w * 0.44), (x - a, spring)]
    ring = [(x - a, y), (x + a, y)] + head
    p.sheet([(*q, 0.0011) for q in ring], PLAIN, [GLASS[1]] * 2 + [GLASS[0]] * 5, (0, 0, 1))
    for k in range(louvres):
        v = y + (spring - y) * (k + 0.6) / louvres
        p.strip((x - a, v), (x + a, v), 0.0035, 0.0032, shade(tones[0], 0.7), thin=True)
    line = [(x + a, y)] + head + [(x - a, y)]
    for q, r in zip(line, line[1:]):
        p.strip(q, r, thick, 0.0052, p.tone(tones))
    p.strip((x - a - 0.004, y - 0.001), (x + a + 0.004, y - 0.001), thick * 1.15, 0.008, p.tone(tones), ends=True)


def boards(p: Built, half, y0, y1, count, tones):
    """A wall of upright boards, a batten over every other joint."""
    for k in range(count):
        a, b = -half + 2 * half * k / count, -half + 2 * half * (k + 1) / count
        tone = p.tone(tones, 0.08)
        p.sheet([(a, y0, 0), (b, y0, 0), (b, y1, 0), (a, y1, 0)], PLAIN, [shade(tone, 0.88)] * 2 + [tone] * 2, (0, 0, 1))
        if k:
            p.strip((a, y0), (a, y1), 0.0034, 0.0026, shade(tone, 0.86))


def spire(p: Built, x, z, half, y0, y1, sides, tones, courses, width, flare=0.0, skirt=0.0, turn=0.0):
    """A tall pyramid of shingles over a tower: skirt is the height of its foot, which flares out from half to half + flare."""
    def ring(r, y):
        return [(x + math.cos(turn + i * math.tau / sides) * r, y, z + math.sin(turn + i * math.tau / sides) * r) for i in range(sides)]

    k = 1 / math.cos(math.pi / sides)
    rows = [(ring((half + flare) * k, y0), ring(half * 0.86 * k, y0 + skirt), max(2, round(courses * 0.22)))] if skirt else []
    foot = ring(half * 0.86 * k, y0 + skirt) if skirt else ring(half * k, y0)
    rows.append((foot, ring(0.0022 * k, y1), courses))
    for low, high, count in rows:
        for i in range(sides):
            a, b, c, d = low[i], low[(i + 1) % sides], high[(i + 1) % sides], high[i]
            out = Vector(((a[0] + b[0]) / 2 - x, 0.3 * half, (a[2] + b[2]) / 2 - z))
            p.sheet([a, b, c, d], PLAIN, shade(tones[3], 0.7), out)
            for tone, faces, way in roofing.laid((a, b), (d, c), tones, count, width, thick=0.0032, seed=i + 7):
                way = way if way.dot(out) > 0 else -way
                for n, face in enumerate(faces):
                    t = shade(tone, p.random.uniform(0.92, 1.08))
                    p.sheet(face, PLAIN, shade(t, 0.75) if n else [shade(t, 1.08)] * 2 + [shade(t, 0.82)] * (len(face) - 2), way)
    if skirt:  # its eaves
        low = rows[0][0]
        for a, b in zip(low, low[1:] + low[:1]):
            p.sheet([a, b, (b[0], y0 - 0.005, b[2]), (a[0], y0 - 0.005, a[2])], PLAIN, shade(tones[3], 0.8), ((a[0] + b[0]) / 2 - x, 0, (a[2] + b[2]) / 2 - z))


def weathervane(p: Built, x, z, y, tall=0.05):
    """A plain pole with a gilt ball and a pennant to one side."""
    gilt = srgb(0xD9AE4E)
    p.beam((x, y - 0.006, z), (x, y + tall, z), 0.0034, PLAIN, IRON)
    p.drum(x, z, 0.003, 0.0062, y + 0.003, y + 0.0075, PLAIN, gilt, n=6)
    p.drum(x, z, 0.0062, 0.003, y + 0.0075, y + 0.012, PLAIN, gilt, n=6)
    a, b = y + tall * 0.56, y + tall * 0.96
    p.panel([(x + 0.001, a, z), (x + 0.001, b, z), (x + 0.03, (a + b) / 2, z)], PLAIN, gilt, thick=0.0024)
