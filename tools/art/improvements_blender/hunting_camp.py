"""The hunting camp, after its concept in docs/resource-concepts/improvement_improvement_camp/: a round lodge of bent poles
under overlapping hides, and a wide bed of smouldering coals before it. Sizes are kit_farm's (world units, before the
forestry group's SCALE)."""
from __future__ import annotations

import math
import random

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from .farm_props import DARK
from .kit_farm import CLOTH, FOOT, GLOW, Part


def tint(hex_colour, kind=CLOTH, f=1.0):
    """A paint that looks like hex_colour in the game: this kit stores its colours as linear light, unconverted."""
    c = [min(1.0, f * ((hex_colour >> s) & 0xFF) / 255) for s in (16, 8, 0)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c), kind


def shades(hex_colour, steps=(0.84, 0.92, 1.0, 1.07, 1.14)):
    """A colour in several strengths, darkest first."""
    return [tint(hex_colour, f=f) for f in steps]


# The hides' colours: smoked dark round the foot, tans in the middle, pale and rusty ones over the crown.
LOW = [shades(c) for c in (0xC58C5E, 0xB47A4D, 0xD09B6A)]
MIDDLE = [shades(c) for c in (0xD8A566, 0xC48E50, 0xE2BA7E)]
CROWN = [shades(c) for c in (0xE3BD80, 0xC9814A, 0xD8A864)]
POLES = [tint(c) for c in (0xAC8A68, 0x9C7B5B, 0xBA9875)]
LASHING = tint(0xCDB48E)
STITCH = tint(0x5A4030)
ASHES = [tint(c) for c in (0x6A615B, 0x5A514C, 0x7B726B, 0x958B82)]
CHAR = [tint(c) for c in (0x3A3431, 0x2E2927, 0x463F3B)]
SCORCHED = tint(0x6B543F)
COALS = [tint(c, GLOW) for c in (0x6A2410, 0x541A0C, 0x7C3014)]

R, H, TOP = 0.195, 0.182, math.radians(74)  # the lodge's radius, its height at the smoke hole, and how far over it the dome bends
BACK = -0.62 * R  # it is seated on the ground by its door: on a slope falling to its front only its back sinks in
DOOR = 0.27  # half the doorway's width, an angle


def dome(a, t, out=0.0):
    """The point of the lodge's shell at the angle a from its door (to the right) and t of the way up over it, out from it."""
    v = max(t, 0.0) * TOP
    r = R * math.cos(v) ** 0.72 + out * math.cos(v * 0.8)
    y = H * math.sin(v) / math.sin(TOP) + out * math.sin(v * 0.8) + min(t, 0.0) * 0.4
    return (math.sin(a) * r, y, math.cos(a) * r + BACK)


def hide(p: Part, rng, a0, a1, t0, t1, colours, out, ragged=0.06):
    """One hide stretched over the shell from angle a0 to a1 and from t0 up to t1: a ragged lower edge with a tail or two, sides out
    of true, blotched, its raised edge paler than its middle."""
    wide, tall = (a1 - a0) * R, (t1 - t0) * R * 1.25  # laid out flat, about true to size
    n, m = max(4, round(wide / 0.022)), max(3, round(tall / 0.03))
    edge = []
    tail = rng.uniform(0.2, 0.8)
    for i in range(n + 1):  # along the bottom, then up the right side, back along the top and down the left
        u = i / n
        hang = -ragged * R * (rng.uniform(-0.5, 1.0) + 1.6 * max(0.0, 1 - abs(u - tail) * 5))
        edge.append((u * wide + (rng.uniform(-0.3, 0.3) * wide / n if 0 < i < n else 0.0), hang if 0 < i < n else rng.uniform(0.0, 0.3) * ragged * R))
    edge += [(wide + rng.uniform(-0.008, 0.006), tall * j / m) for j in range(1, m)]
    edge += [(wide * (1 - i / n), tall + rng.uniform(-0.012, 0.004)) for i in range(n + 1)]
    edge += [(rng.uniform(-0.006, 0.008), tall * (1 - j / m)) for j in range(1, m)]
    inside = [(wide * (i + 0.5 + rng.uniform(-0.3, 0.3)) / n, tall * (j + 0.5 + rng.uniform(-0.3, 0.3)) / m) for i in range(n) for j in range(m)]
    k = len(edge)
    points, _, faces, *_ = delaunay_2d_cdt([Vector(q) for q in edge + inside], [], [list(range(k))], 1, 1e-6)

    def on(q, lift):
        return dome(a0 + q[0] / wide * (a1 - a0), t0 + q[1] / tall * (t1 - t0), lift)

    blots = [(rng.uniform(0, wide), rng.uniform(0, tall), rng.uniform(0.018, 0.045), rng.choice((-1, -1, 1))) for _ in range(5)]
    at = [on(q, out + (0.0035 if i < k else rng.uniform(-0.001, 0.0012))) for i, q in enumerate(points)]
    middle = (0.0, H * 0.3, BACK)
    for face in faces:
        x, y = (sum(points[i][c] for i in face) / 3 for c in (0, 1))
        tone = 2 + sum(way for bx, by, size, way in blots if math.hypot(x - bx, y - by) < size) + rng.choice((-1, 0, 0, 0, 1))
        if min(face) < n + 1 and y < tall * 0.12:
            tone += 1  # the worn hem
        p.poly([at[i] for i in face], colours[min(max(tone, 0), 4)], middle)
    for i in range(k):  # the hide's thickness, down to what it lies on
        a, b = at[i], at[(i + 1) % k]
        low = [on(points[j], out - 0.006) for j in ((i + 1) % k, i)]
        centre = tuple(sum(q[c] for q in at) / len(at) for c in range(3))
        p.poly([a, b, *low], colours[1], centre)


def seam(p: Part, rng, a, t0, t1, out):
    """Stitches across the joint between two hides."""
    count = max(3, round((t1 - t0) * 17))
    for i in range(count):
        t, d = t0 + (t1 - t0) * (i + 0.5) / count, 0.007 * rng.uniform(0.8, 1.2) / R
        p.beam(dome(a - d, t - 0.012, out), dome(a + d, t + 0.012, out), 0.0024, STITCH)


def lodge(name, x, z, yaw):
    """The lodge itself: a smooth dome under three rows of hides, each hanging over the one below, long poles leaning on it and
    lashed at the shoulder, an open smoke hole with its ring, and a dark doorway under a rolled hide."""
    p = Part(name, x, z, yaw)
    rng = random.Random(11)
    n, rows = 32, 7
    lintel = 0.5

    def ring(i):
        return DOOR + i * (math.tau - 2 * DOOR) / n  # round from the door's right side to its left

    for i in range(n):
        for j in range(rows):
            t0, t1 = (-0.35 if j == 0 else j / rows), (j + 1) / rows
            a, b = ring(i), ring(i + 1)
            p.poly([dome(a, t0), dome(b, t0), dome(b, t1), dome(a, t1)], LOW[1][1 + (i + j) % 2], (0.0, 0.0, BACK))
            if j:  # the dark inside, seen through the smoke hole and the door
                p.poly([dome(a, t0, -0.012), dome(b, t0, -0.012), dome(b, t1, -0.012), dome(a, t1, -0.012)], DARK, (math.sin(a) * 9, 0.0, math.cos(a) * 9))
    for i in range(4):  # over the door
        a, b = -DOOR + i * DOOR / 2, -DOOR + (i + 1) * DOOR / 2
        for t0, t1 in ((lintel, 0.75), (0.75, 1.0)):
            p.poly([dome(a, t0), dome(b, t0), dome(b, t1), dome(a, t1)], MIDDLE[1][1], (0.0, 0.0, BACK))
    p.poly([dome(-DOOR, -0.2, -0.03), dome(DOOR, -0.2, -0.03), dome(DOOR, lintel, -0.012), dome(-DOOR, lintel, -0.012)], DARK, (0.0, 0.0, BACK))
    # A dark floor above the ground, which would show through the smoke hole.
    p.poly([dome(i * math.tau / 16, 0.45, -0.02) for i in range(16)], DARK, (0.0, -9.0, BACK))
    # The hides, from the foot up.
    for tier, (count, first, last, t0, t1, colours, out) in enumerate(((6, DOOR + 0.02, math.tau - DOOR - 0.02, 0.0, 0.42, LOW, 0.004),
                                                                     (6, 0.3, 0.3 + math.tau, 0.4, 0.74, MIDDLE, 0.0085), (6, 0.75, 0.75 + math.tau, 0.7, 0.985, CROWN, 0.013))):
        step = (last - first) / count
        for k in range(count):
            a0, a1 = first + k * step, first + (k + 1) * step
            reach = 0.05 if tier else 0.0
            low = t0 + rng.uniform(-0.05, 0.03) if tier else -0.04
            over_door = tier == 1 and math.cos((a0 + a1) / 2) > 0.6
            hide(p, rng, a0 - reach, a1 + reach, max(low, 0.47) if over_door else low, t1 + rng.uniform(-0.02, 0.02), colours[(k * 2 + k // 3) % 3],
                 out + 0.0022 * (k % 2), 0.02 if tier == 0 else 0.05 if over_door else 0.11)
            if tier < 2 and (tier == 0 or k % 2 == 0) and 0 < k:
                seam(p, rng, a0, t0 + 0.1, t1 - 0.06, out + 0.0065)
    # Poles leaning on it all round, standing past its shoulder, each lashed there.
    for k in range(13):
        a = DOOR + 0.3 + k * (math.tau - 2 * DOOR - 0.6) / 12 + rng.uniform(-0.05, 0.05)
        lean = rng.uniform(-0.05, 0.05)
        foot, rest = Vector(dome(a, -0.12, 0.02)), Vector(dome(a + lean, 0.5, 0.0165))
        head = foot.lerp(rest, rng.uniform(1.16, 1.42))
        p.rod(foot, head, 0.0062, POLES[k % 3], sides=7)
        way = (rest - foot).normalized()
        for d in (-0.004, 0.0035):
            p.rod(rest + way * (d - 0.0028), rest + way * (d + 0.0028), 0.0086, LASHING, sides=7)
    # The smoke hole's ring of short poles and the ends of the frame.
    for k in range(10):
        a = k * math.tau / 10
        p.rod(dome(a - 0.04, 0.985, 0.009), dome(a + math.tau / 10 + 0.04, 0.985, 0.009), 0.0058, POLES[k % 3], sides=6)
        if k % 2:
            p.rod(dome(a, 0.9, 0.014), dome(a, 1.0, 0.032), 0.005, POLES[(k + 1) % 3], sides=6)
    # The doorway: jambs, and the hide rolled up over it, tied twice.
    for s in (-1, 1):
        foot, head = Vector(dome(s * (DOOR + 0.035), -0.12, 0.012)), Vector(dome(s * (DOOR + 0.02), 0.6, 0.016))
        p.rod(foot, head, 0.0078, POLES[0], sides=7)
        spare = Vector(dome(s * (DOOR + 0.11), -0.12, 0.022))
        p.rod(spare, spare.lerp(head, 0.94), 0.0058, POLES[1], sides=7)
    a, b = Vector(dome(-DOOR - 0.12, lintel, 0.02)), Vector(dome(DOOR + 0.12, lintel, 0.02))
    p.rod(a, b, 0.0145, MIDDLE[0][3], sides=10, ends=MIDDLE[1][1])
    p.rod(a.lerp(b, -0.05), a.lerp(b, 1.05), 0.0055, POLES[2], sides=6)
    for t in (0.14, 0.5, 0.86):
        q, w = a.lerp(b, t), (b - a).normalized() * 0.003
        p.rod(q - w, q + w, 0.0158, LASHING, sides=10)
    return p


def coals(name, x, z, r=0.082):
    """The camp's fire burnt down: a shallow bed of ash with no stones round it, charred ends of logs, and lumps of char among which
    a few still glow."""
    p = Part(name, x, z)
    rng = random.Random(6)
    n = 18
    edge = [rng.uniform(0.88, 1.14) for _ in range(n)]
    rings = [[(math.sin(i * math.tau / n) * r * k * edge[i], y + (rng.uniform(-0.0012, 0.0012) if k < 1.1 else 0.0), math.cos(i * math.tau / n) * r * k * edge[i]) for i in range(n)]
             for k, y in ((0.74, FOOT * 0.5), (0.72, 0.0035), (0.58, 0.0065), (0.36, 0.0095))]
    for ground, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(n):
            j = (i + 1) % n
            p.poly([a[i], a[j], b[j], b[i]], SCORCHED if ground < 2 and (i * 7) % 5 else rng.choice(ASHES[:2]), (0.0, -1.0, 0.0))
    for i in range(n):
        p.poly([rings[-1][i], rings[-1][(i + 1) % n], (0.0, 0.011, 0.0)], rng.choice(ASHES[1:]), (0.0, -1.0, 0.0))
    for k in range(6):  # what is left of the logs, lying in to the middle
        a = k * math.tau / 6 + rng.uniform(-0.25, 0.25)
        near, far = r * rng.uniform(0.28, 0.4), r * rng.uniform(0.86, 1.08)
        p.rod((math.sin(a) * far, 0.011, math.cos(a) * far), (math.sin(a + 0.15) * near, 0.0165, math.cos(a + 0.15) * near), rng.uniform(0.0065, 0.0085), CHAR[k % 3], sides=7,
              ends=ASHES[3])
    for k in range(52):
        a, d = k * 2.39996, r * 0.98 * math.sqrt((k + 0.5) / 52)
        size = rng.uniform(0.0055, 0.0105) * (1.15 - 0.4 * d / r)
        glows = k in (2, 5, 9, 12, 16, 19)
        p.blob((math.sin(a) * d, 0.011 + size * (0.75 if glows else 0.25) + 0.007 * (1 - d / r), math.cos(a) * d), size, rng.choice(COALS) if glows else rng.choice(CHAR + CHAR + ASHES[1:]),
               seed=k, squash=0.72, jitter=0.2)
    return p


# Where the lodge and the bed of coals stand. They lie on the side of the tile away from its back-left corner, which the tile's
# resource takes (and the back-right one, with the model laid out the other way round): an animal there keeps clear of both.
LODGE_AT, FIRE_AT = (0.34, 0.0), (0.415, 0.22)
FIRE_R = 0.082 * 1.14  # the bed's widest reach


def footprint():
    """The disc that holds the lodge and the bed of coals, as (x, z, radius) in the model's units: the ground that scatter props keep
    clear of."""
    lodge = (LODGE_AT[0], LODGE_AT[1] + BACK, R + 0.02)  # its poles stand a little past the shell
    fire = (FIRE_AT[0], FIRE_AT[1], FIRE_R)
    discs = (lodge, fire)
    best = None
    for k in range(361):  # the smallest disc about a point on the line between the two centres that holds both
        t = k / 360
        cx, cz = lodge[0] + (fire[0] - lodge[0]) * t, lodge[1] + (fire[1] - lodge[1]) * t
        r = max(math.hypot(d[0] - cx, d[1] - cz) + d[2] for d in discs)
        if best is None or r < best[2]:
            best = (cx, cz, r)
    return best


def hunting_camp():
    # A "bank" part bends over the ground, so the bed of ash lies on a slope as it does on the flat.
    return [lodge("lodge", *LODGE_AT, 0.3), coals("bank_fire", *FIRE_AT)]
