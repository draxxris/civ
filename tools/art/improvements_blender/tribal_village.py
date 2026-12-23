"""The tribal village that explorers find, after the top left cell of its concept in docs/resource-concepts/goody_hut/: three round
plank huts under thick thatched cones about a camp fire with log seats. As the developer asked, the huts stand far apart,
near the edge of the tile, and the roofs are lower and wider than drawn. The middle of the tile is left open, for a unit
to stand there: the fire burns a little in front of it. One patch of trodden earth, with a path to every door, holds the village together.

Sizes here are world units. Each hut is a part of its own and stands upright on its own footing."""
from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Vector
from mathutils.noise import noise

from .kit_town import GLOW, PLAIN, RUBBLE, SCALE, Part, shade, srgb
from .lumber import Works
from .townhouses import SHADE, Built

LEAN = 0.8  # how far the sides in shade are turned up to the sky
WARM = (1.0, 0.96, 0.86)  # and their tint there, against the blue of its light
DEEP = -0.2  # the footings reach this far down, to stand bare down a hillside without a gap

WALL = [srgb(c) for c in (0xC98A56, 0xB97B4A, 0xD69A64)]
POST = [srgb(c) for c in (0x94725A, 0x886650, 0xA07E64)]
SILL = [srgb(c) for c in (0x9C5F3E, 0x8E5537)]
FRAME = [srgb(c) for c in (0xC08650, 0xB37A47)]
RAMP = [srgb(c) for c in (0xBE8A5A, 0xB07D4E, 0xC99867)]
INSIDE = srgb(0x2C1E16)
FOOTING = (1.32, 1.22, 1.08)  # a tint on the rubble texture, bright because what lies below the ground is baked dark
STRAW = [srgb(c) for c in (0xCE8F3C, 0xBF7F31, 0xDA9F4C, 0xC88A3A, 0xB2742E)]
STRAW_OLD = [srgb(c) for c in (0x9C7242, 0x8E6639, 0xA87D4B)]  # the binding at the peak
UNDER = srgb(0x7A5426)  # the cut ends under a layer
ROPE = srgb(0xCBB084)
STONES = [srgb(c) for c in (0x9C968C, 0x8C867D, 0xABA59A, 0x928775)]
CHAR = [srgb(c) for c in (0x6B4630, 0x7A5136, 0x5C3C2A)]
ASH = srgb(0x54483F)
CUSHION = srgb(0xB8453C)


class Camp(Works, Built):
    """A part built in world units (the landmarks enlarge nothing), whose sheets may have a colour for each corner."""

    def __init__(self, name, x, z, yaw=0.0, seed=1, seat=0.0):
        super().__init__(name, x, z, yaw, seed)
        self._frames = [Matrix.Scale(1 / SCALE, 4)]
        self.offset, self.seat = (x, 0.0, z), seat

    def finish(self):
        """The player mostly sees the sides that look away from the sun. They are shaded as if they leaned back toward the sky, as the
        settlements' plaster is, or they would be nearly black."""
        ob = super().finish()
        mesh = ob.data
        turned = Matrix.Rotation(-self.yaw, 3, "Z")
        way, front = turned @ Vector((SHADE.x, -SHADE.z, 0.0)), turned @ Vector((0.0, -1.0, 0.0))
        normals = [n.vector.copy() for n in mesh.corner_normals]
        colours = mesh.color_attributes["Color"].data
        for face in mesh.polygons:
            share = min(1.0, max(0.0, face.normal.dot(way) * 1.6, face.normal.dot(front) * 1.3))
            normal = (face.normal + Vector((0.0, 0.0, LEAN * share))).normalized()
            for i in face.loop_indices:
                normals[i] = normal
                colours[i].color = (*(c * (1 + (w - 1) * share) for c, w in zip(colours[i].color, WARM)), colours[i].color[3])
        mesh.normals_split_custom_set(normals)
        return ob


# --- the huts ---------------------------------------------------------------------------------------------------------

def ring_point(r, y, a):
    """A point of a round thing, at the angle a from its front, to the right."""
    return math.sin(a) * r, y, math.cos(a) * r


def thatch(p: Camp, r, eave, rise, strands):
    """A cone of two thick coats of straw, the upper laid over the lower, each hanging out in a ragged fringe, bound with rope at the
    peak. The straw is drawn in bundles, each of its own tone, that stand up from the roof or sink into it. r and eave are the lowest
    edge's radius and height."""
    rng = p.random

    def slope(t, lift):
        """The roof's surface at t of its radius: a little steeper toward the peak."""
        s = 1 - t
        return eave + rise * (0.8 * s + 0.2 * s * s) + lift

    for low, high, lift, n in ((1.0, 0.52, 0.0, strands), (0.755, 0.12, 0.026, round(strands * 0.86))):
        turn = rng.uniform(0, math.tau)
        angles = [turn + (i + rng.uniform(-0.25, 0.25)) * math.tau / n for i in range(n)] + [turn + math.tau]
        angles[0] = turn
        stand = [rng.uniform(-0.003, 0.003) + (0.0035 if i % 2 else -0.0035) for i in range(n)]
        stand.append(stand[0])

        def at(i, t):
            return ring_point(r * t, slope(t, lift + stand[i] * min(1.0, t * 1.5)), angles[i])

        loose = low - 0.1  # from here down the straw hangs free
        for i in range(n):
            j, middle = i + 1, (angles[i] + angles[i + 1]) / 2
            way = ring_point(1.0, 1.0, middle)
            tone = shade(rng.choice(STRAW), rng.uniform(0.93, 1.06))
            p.sheet([at(i, loose), at(j, loose), at(j, high), at(i, high)], PLAIN, [tone, tone, shade(tone, 0.84), shade(tone, 0.84)], way)
            # A few straws lie proud of it, paler or darker.
            for _ in range(2):
                u, t0 = rng.uniform(0.15, 0.85), rng.uniform(high + 0.02, loose - 0.04)
                t1 = min(loose, t0 + rng.uniform(0.12, 0.3))
                a, wide = angles[i] + (angles[j] - angles[i]) * u, (angles[j] - angles[i]) * 0.17

                def on(t, a):
                    k = (a - angles[i]) / (angles[j] - angles[i])
                    return tuple(v + 0.0012 * w for v, w in zip((Vector(at(i, t)).lerp(Vector(at(j, t)), k)), (way[0], way[1], way[2])))

                p.sheet([on(t0, a), on(t1, a - wide), on(t1, a + wide)], PLAIN, shade(tone, rng.choice((0.82, 0.88, 1.14, 1.22))), way)
            # The fringe: the bundle parts into two tufts that thin to their tips, the odd one long.
            crown = tuple((u + v) / 2 for u, v in zip(at(i, loose), at(j, loose)))
            for a0, a1, q0, q1 in ((angles[i], middle, at(i, loose), crown), (middle, angles[j], crown, at(j, loose))):
                long = rng.uniform(-0.03, 0.022) + (0.03 if rng.random() < 0.1 else 0.0)
                t, w = low + long, a1 - a0
                y = slope(low, lift) - long * rise * 0.9 - 0.004
                tone_here = shade(tone, rng.uniform(0.94, 1.06))
                tips = [ring_point(r * t, y, a0 + w * rng.uniform(0.15, 0.4)), ring_point(r * t, y - 0.002, a1 - w * rng.uniform(0.15, 0.4))]
                p.sheet([q0, tips[0], tips[1], q1], PLAIN, [tone_here, shade(tone_here, 1.16), shade(tone_here, 1.16), tone_here], way)
        # The shaded straw behind the fringe, seen from above between the tufts and from below under the eaves.
        count, edge, inner = 18, low - 0.03, loose - 0.03
        for i in range(count):
            a, b = i * math.tau / count, (i + 1) * math.tau / count
            rim, top, under = ([ring_point(r * t, y, q) for q in (a, b)] for t, y in (
                (edge, slope(edge, lift) - 0.009), (inner, slope(inner, lift) - 0.009), (edge - 0.07, slope(edge, 0.0) - (0.028 if low == 1.0 else 0.002))))
            p.sheet([rim[0], rim[1], top[1], top[0]], PLAIN, UNDER, ring_point(1.0, 1.0, (a + b) / 2))
            p.sheet([rim[0], rim[1], under[1], under[0]], PLAIN, UNDER, ring_point(1.0, -1.2, (a + b) / 2))
    # The peak: old straw gathered under two turns of rope, its ends standing up in a twisted tuft.
    n = 14
    profile = [(0.24, slope(0.24, 0.035)), (0.13, slope(0.13, 0.043)), (0.062, slope(0.04, 0.046))]
    for (t0, y0), (t1, y1) in zip(profile, profile[1:]):
        jag = [rng.uniform(0.0, 0.01) if t0 == profile[0][0] else 0.0 for _ in range(n)]
        for i in range(n):
            a, b = i * math.tau / n, (i + 1) * math.tau / n
            tone = shade(STRAW_OLD[i % 3], rng.uniform(0.94, 1.06))
            p.sheet([ring_point(r * t0, y0 - jag[i], a), ring_point(r * t0, y0 - jag[(i + 1) % n], b), ring_point(r * t1, y1, b), ring_point(r * t1, y1, a)], PLAIN,
                    tone, ring_point(1.0, 1.0, (a + b) / 2))
    top = profile[-1][1]
    for k in range(2):
        p.drum(0, 0, r * 0.075, r * 0.072, top - 0.012 + k * 0.009, top - 0.004 + k * 0.009, PLAIN, shade(ROPE, 1.0 - 0.12 * k), n=9)
    for a, high, out in ((0.6, 0.05, 0.012), (2.9, 0.036, 0.018), (4.6, 0.028, 0.02)):
        bend = [Vector(ring_point(0.004, top - 0.004, a)), Vector(ring_point(out * 0.45, top + high * 0.5, a)), Vector(ring_point(out, top + high, a + 0.5))]
        p.solid([[q + Vector((math.cos(i * math.tau / 5), 0, math.sin(i * math.tau / 5))) * w for i in range(5)] for q, w in zip(bend, (0.011, 0.008, 0.002))],
                [shade(srgb(0x9C7444), rng.uniform(0.85, 1.12)) for _ in range(5)], (POST[0], POST[0]), (ROPE, ROPE))


def hut(name, x, z, toward, turn, r, wall, rise, over, seed, strands=40):
    """A round hut at (x, z), its door toward a point on the tile and then turned a little aside: planks between posts on a sill of
    timber and a rough stone footing, a plank ramp to a dark doorway, and the thatch reaching out over the walls."""
    yaw = math.atan2(toward[0] - x, toward[1] - z) + turn
    # Seated on the ground nearer its door: where that looks up a slope, it is not buried.
    p = Camp(name, x, z, yaw, seed, seat=r * 0.5)
    n, sill, step = 12, 0.036, math.tau / 12
    half = step / 2
    p.drum(0, 0, r + 0.014, r + 0.01, DEEP, 0.014, RUBBLE, FOOTING, n=18)
    p.drum(0, 0, r + 0.02, r + 0.017, 0.01, sill, PLAIN, SILL[0], n=n, phase=half, top=shade(SILL[0], 1.12))
    corners = [half + i * step for i in range(n)]  # the door is in the side between the last and the first
    top = wall + 0.02
    for i in range(n - 1):
        a, b = corners[i], corners[i + 1]
        way = ring_point(1.0, 0.0, (a + b) / 2)
        rows = 3
        for k in range(rows):
            y0, y1 = sill + (top - sill) * k / rows, sill + (top - sill) * (k + 1) / rows
            tone, out, sag = p.tone(WALL, 0.08), p.random.uniform(0.0, 0.003), p.random.uniform(-0.002, 0.002)
            low, high = shade(tone, 0.9), shade(tone, 1.1)
            p.sheet([ring_point(r + out, y0 + 0.003, a), ring_point(r + out, y0 + 0.003 + sag, b), ring_point(r + out, y1, b), ring_point(r + out, y1, a)], PLAIN,
                    [low, low, high, high], way)
            if k == 0:
                continue
            p.sheet([ring_point(r - 0.004, y0 - 0.001, a), ring_point(r - 0.004, y0 - 0.001, b), ring_point(r - 0.004, y0 + 0.006, b), ring_point(r - 0.004, y0 + 0.006, a)],
                    PLAIN, INSIDE, way)
    for i in range(1, n - 1):
        if i % 2:
            continue
        a = corners[i]
        p.timber(ring_point(r + 0.004, sill - 0.004, a), ring_point(r + 0.004, top, a), 0.026, 0.026, POST)
    # The doorway: dark, set back, between stout jambs under a lintel.
    left, right = Vector(ring_point(r, 0.0, corners[-1])), Vector(ring_point(r, 0.0, corners[0]))
    face, wide = right.z, right.x
    deep, head = 0.05, wall - 0.004
    p.sheet([(-wide, sill, face - deep), (wide, sill, face - deep), (wide, top, face - deep), (-wide, top, face - deep)], PLAIN, INSIDE, (0, 0, 1))
    p.sheet([(-wide, sill + 0.001, face - deep), (wide, sill + 0.001, face - deep), (wide, sill + 0.001, face), (-wide, sill + 0.001, face)], PLAIN, shade(RAMP[1], 0.6), (0, 1, 0))
    for s in (-1, 1):
        p.sheet([(s * wide, sill, face - deep), (s * wide, sill, face), (s * wide, top, face), (s * wide, top, face - deep)], PLAIN, shade(INSIDE, 1.5), (-s, 0, 0))
        p.timber((s * wide, sill - 0.006, face + 0.006), (s * wide, top, face + 0.006), 0.027, 0.03, FRAME)
    p.timber((-wide - 0.026, head, face + 0.013), (wide + 0.026, head, face + 0.013), 0.024, 0.026, FRAME)
    # The ramp goes on down below the ground, which it so meets on any slope.
    start = Vector((0.0, sill + 0.004, face + 0.012))
    run = Vector((0.0, -0.62, 1.0)).normalized() * 0.19
    boards = 3
    for k in range(boards):
        u = (k - (boards - 1) / 2) * (2 * wide + 0.012) / boards
        a = start + Vector((u, p.random.uniform(-0.002, 0.002), 0.0))
        p.board(a, a + run, ((2 * wide + 0.012) / boards - 0.003, 0, 0), (0, 1.0, 0.62), 0.016, RAMP, 2)
    thatch(p, r + over, wall, rise, strands)
    return p


# --- the fire and its seats ---------------------------------------------------------------------------------------------

def flame(p: Camp, x, z, r, y0, tall, lean, turn, colours):
    """A tongue of fire: a drop that swells, bends over and thins to a point, from colours[0] at its root to colours[-1] at its tip."""
    stages = ((0.0, 0.72), (0.2, 1.0), (0.5, 0.72), (0.78, 0.34))
    sides = 6
    rows = []
    for t, wide in stages:
        off = lean * t * t
        rows.append([p._v((x + math.cos(turn) * off + math.cos(turn + i * math.tau / sides + t) * r * wide, y0 + tall * t,
                           z + math.sin(turn) * off + math.sin(turn + i * math.tau / sides + t) * r * wide)) for i in range(sides)])
    tip = p._v((x + math.cos(turn) * lean, y0 + tall, z + math.sin(turn) * lean))
    hue = {v: colours[min(k, len(colours) - 1)] for k, row in enumerate(rows) for v in row}
    hue[tip] = colours[-1]
    faces = [p.bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i])) for a, b in zip(rows, rows[1:]) for i in range(sides)]
    faces += [p.bm.faces.new((rows[-1][i], rows[-1][(i + 1) % sides], tip)) for i in range(sides)]
    faces.append(p.bm.faces.new(rows[0]))
    for face in faces:
        for loop in face.loops:
            p.paint_corner(loop, GLOW, hue[loop.vert])


def camp_fire(name, x, z, r=0.13):
    """Crossed logs burning high in a ring of stones. It is a bank, so the ring lies along the ground; each stone, log and flame
    keeps its shape. The stones and the ash stand high enough that the earth patches, which are drawn a little toward the camera,
    do not cover them from afar."""
    p = Camp(name, x, z, 0.0, seed=9)
    p.rigid = 0.085
    rng = p.random
    n = 12
    hearth = [[ring_point(r * k, y, i * math.tau / n) for i in range(n)] for k, y in ((1.0, 0.012), (0.75, 0.036))]
    for i in range(n):
        j = (i + 1) % n
        p.sheet([hearth[0][i], hearth[0][j], hearth[1][j], hearth[1][i]], PLAIN, ASH, (0, 1, 0))
        p.sheet([hearth[1][i], hearth[1][j], (0.0, 0.042, 0.0)], PLAIN, [ASH, ASH, shade(ASH, 0.6)], (0, 1, 0))
    count = 11
    for i in range(count):
        a, size = i * math.tau / count + rng.uniform(-0.06, 0.06), rng.uniform(0.034, 0.041)
        q = ring_point(r * rng.uniform(0.98, 1.05), size * 0.45, a)
        p.weather(p.rock(*q, size, PLAIN, STONES[0], squash=0.95, jitter=0.2), PLAIN, STONES[i % 4], 0.12, 0.16)
    p.drum(0, 0, r * 0.42, r * 0.3, 0.03, 0.05, GLOW, srgb(0xC83A10), n=8)
    for k in range(5):
        a = 0.4 + k * math.tau / 5
        p.trunk(ring_point(r * 0.76, 0.044, a), ring_point(-0.012, 0.09, a), 0.0155, 7, 0.85)
    root, body, tip = srgb(0xFFD75A), srgb(0xFF9A24), srgb(0xF0490E)
    flame(p, 0.0, 0.0, 0.048, 0.05, 0.22, 0.024, 0.5, (root, root, body, tip))
    for k, (size, tall) in enumerate(((0.031, 0.142), (0.028, 0.11), (0.033, 0.16), (0.027, 0.1), (0.028, 0.125))):
        a = 0.2 + k * math.tau / 5
        flame(p, math.cos(a) * 0.044, math.sin(a) * 0.044, size, 0.046, tall, 0.016 + 0.005 * (k % 3), a + 0.7, (root, body, body, tip))
    return p


def seat(name, x, z, r, tall, cushion, seed):
    """A sawn stump to sit on, its bark standing round the pale cut, some under a red cushion."""
    p = Camp(name, x, z, seed * 0.7, seed)
    n = 11
    wide = [p.random.uniform(0.93, 1.06) for _ in range(n)]

    def ring(k, y):
        return [(math.cos(i * math.tau / n) * r * k * wide[i], y, math.sin(i * math.tau / n) * r * k * wide[i]) for i in range(n)]

    bark = [shade(srgb(0x946A48), (0.86, 1.02, 1.16)[i % 3]) for i in range(n)]
    p.solid([ring(1.1, DEEP * 0.6), ring(1.08, 0.0), ring(0.98, 0.018), ring(1.0, tall)], bark, (bark[0], bark[0]), (shade(bark[1], 1.1),) * 2)
    rim, heart = srgb(0xEBCB95), srgb(0xD9B27A)
    top = [(0.84, 0.0014, (rim, heart))] if not cushion else [(0.86, 0.007, (CUSHION, shade(CUSHION, 1.12)))]
    for k, up, (edge, middle) in top:
        around = ring(k, tall + up)
        for i in range(n):
            j = (i + 1) % n
            p.sheet([around[i], around[j], (0.0, tall + up * (1.6 if cushion else 1.0), 0.0)], PLAIN, [edge, edge, middle], (0, 1, 0))
            if cushion:
                low = ring(k * 1.04, tall - 0.001)
                p.sheet([low[i], low[j], around[j], around[i]], PLAIN, shade(CUSHION, 0.8), (around[i][0], 0.2, around[i][2]))
    return p


def lying_log(name, x, z, yaw, length, r, seed):
    """A log lying on the ground, sunk in a little. As a bank, it lies along a slope: the ground at each end carries that end."""
    p = Camp(name, x, z, yaw, seed)
    p.trunk((-length / 2, r * 0.72, 0.0), (length / 2, r * 0.72, 0.0), r, 9, 0.93)
    return p


# --- the ground ---------------------------------------------------------------------------------------------------------

class Trodden(Part):
    """The village's earth, draped on the ground and painted with Improvements/trodden.png: worn bare round the fire, thinner along
    the paths and about the huts, fading out into the grass (ImprovementRenderer.Covers.cs)."""

    STEP = 0.085  # between the points of the patch
    TILE = 0.7

    def __init__(self, fire, doors, huts):
        super().__init__("cover_trodden")
        self.fire, self.doors, self.huts = fire, doors, huts

    def worn(self, x, z):
        """How bare the ground is at a place, 0 to 1."""
        q = Vector((x, z))
        wander = 0.07 * noise(Vector((x * 3.1, z * 3.1, 4.7))) + 0.03 * noise(Vector((x * 8.0, z * 8.0, 1.3)))

        def fade(d, core, rim):
            t = min(1.0, max(0.0, (core + rim - d - wander) / rim))
            return t * t * (3 - 2 * t)

        fire = Vector(self.fire)
        found = fade((q - fire).length, 0.17, 0.26)
        for door in self.doors:
            a = Vector(door)
            way = fire - a
            t = min(1.0, max(0.0, (q - a).dot(way) / way.length_squared))
            found = max(found, 0.62 * fade((q - a - way * t).length, 0.05, 0.12))
        for (hx, hz), r in self.huts:
            found = max(found, 0.55 * fade((q - Vector((hx, hz))).length, r + 0.015, 0.13))
        return found

    def finish(self):
        step, high = self.STEP, self.STEP * math.sqrt(3) / 2
        places, worn, faces = {}, [], []
        rows, cols = round(1.0 / high), round(1.0 / step)

        def place(i, j):
            if (i, j) not in places:
                x, z = (j + (0.5 if i % 2 else 0.0)) * step, i * high
                places[i, j] = len(worn)
                worn.append((x, z, self.worn(x, z)))
            return places[i, j]

        for i in range(-rows, rows):
            for j in range(-cols, cols):
                odd = i % 2
                for tri in (((i, j), (i, j + 1), (i + 1, j + odd)), ((i + 1, j + odd), (i, j + 1), (i + 1, j + 1 + odd)) if not odd else
                            ((i + 1, j), (i, j), (i + 1, j + 1))):
                    corners = [place(*c) for c in tri]
                    if any(worn[c][2] > 0.01 for c in corners):
                        faces.append(corners)
        used = sorted({c for f in faces for c in f})
        rank = {c: k for k, c in enumerate(used)}
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(worn[c][0], -worn[c][1], 0.0) for c in used], [], [[rank[c] for c in f] for f in faces])
        mesh.update()
        for polygon in mesh.polygons:
            if polygon.normal.z < 0:
                polygon.flip()
        colours = mesh.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        uvs = mesh.uv_layers.new(name="UVMap")
        for loop in mesh.loops:
            x, z, bare = worn[used[loop.vertex_index]]
            colours.data[loop.index].color = (1.0, 1.0, 1.0, bare)
            uvs.data[loop.index].uv = (x / self.TILE, 1 - z / self.TILE)
        mesh.color_attributes.active_color = colours
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# --- the village --------------------------------------------------------------------------------------------------------

FIRE = (0.08, 0.31)
# Each hut's place, how far its door is turned aside from the fire, and its size: radius, height of the eaves, rise of the roof, overhang.
HUTS = [("hut", -0.31, -0.42, 0.16, 0.192, 0.158, 0.285, 0.066, 1, 54), ("hut_b", 0.545, -0.13, -0.2, 0.165, 0.142, 0.245, 0.058, 2, 48),
        ("hut_c", -0.525, 0.27, 0.22, 0.148, 0.13, 0.215, 0.053, 3, 44)]


def tribal_village():
    huts = [hut(name, x, z, FIRE, turn, r, wall, rise, over, seed, strands) for name, x, z, turn, r, wall, rise, over, seed, strands in HUTS]
    doors = [(x + math.sin(p.yaw) * (r + 0.06), z + math.cos(p.yaw) * (r + 0.06)) for p, (_, x, z, _, r, *_) in zip(huts, HUTS)]
    fx, fz = FIRE
    return huts + [
        camp_fire("bank_fire", fx, fz),
        seat("seat_a", fx - 0.12, fz + 0.215, 0.05, 0.062, False, 4),
        seat("seat_b", fx + 0.215, fz + 0.12, 0.052, 0.066, True, 5),
        seat("seat_c", fx + 0.235, fz - 0.09, 0.046, 0.058, True, 6),
        lying_log("bank_log", fx + 0.13, fz + 0.3, 0.42, 0.21, 0.032, 7),
        lying_log("bank_log_b", 0.6, 0.17, -0.5, 0.13, 0.021, 8),
        Trodden(FIRE, doors, [((x, z), r) for _, x, z, _, r, *_ in HUTS]),
    ]
