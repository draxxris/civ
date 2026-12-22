"""The shaft mine, after its concept in docs/resource-concepts/improvement_improvement_shaft_mine/: a brick engine house with
its porch and chimney, and a timber headframe over the shaft with a great spoked winding wheel. The buildings stand on the
right of the tile, so its resource has the back-left corner. The concept's heap of coal is not drawn yet (coal_heap)."""
from __future__ import annotations

import math

from . import roofing
from .kit_town import BRICK, PLAIN, Part, at, ngon, shade, srgb
from .rocks import DEEP, heap

BRICKWORK = srgb(0xCB8C67)
ODD_BRICKS = [srgb(c) for c in (0x8E5E49, 0x9A664E, 0xC98F70, 0x7E5745)]
SURROUNDS = [srgb(c) for c in (0xD6C7AC, 0xCCBCA0, 0xDED0B6)]  # round openings, pale enough to read in shade
STONEWORK = [srgb(c) for c in (0xA3947F, 0x978873, 0xAEA08B, 0x8D7F6C)]
SLATES = [srgb(c) for c in (0x5F5852, 0x544E49, 0x69615A, 0x4D4843, 0x5A534D)]
OAK = [srgb(c) for c in (0x997B5C, 0x8D7054, 0xA68868)]
WHEEL = [srgb(c) for c in (0x856B50, 0x7A6149, 0x917658)]
DOOR = [srgb(c) for c in (0x9C7B5A, 0x8C6D4F)]
GLASS = srgb(0x46505A)
IRON = srgb(0x6C6A68)
SOOT = srgb(0x5E5047)
DARK = srgb(0x0E0C0A)
COAL = [srgb(c) for c in (0x403C39, 0x35312F, 0x4C4743, 0x2C2927, 0x45403C)]


def timber(p: Part, a, b, t, tones=OAK, t2=None):
    return p.weather(p.beam(a, b, t, PLAIN, tones[0], t2=t2), PLAIN, p.random.choice(tones), 0.09, 0.08)


def slab(p: Part, x0, x1, y0, y1, z0, z1, tones=STONEWORK, bevel=0.0):
    """A cut stone, its edges worn."""
    tone = shade(p.random.choice(tones), p.random.uniform(0.95, 1.05))
    faces = p.box(x0, x1, y0, y1, z0, z1, PLAIN, tone, bevel=bevel)
    if y0 < 0:
        clean(p, faces, tone)
    return faces


def clean(p: Part, faces, tone):
    """Paint a wall's footing so it does not end black: the shader and the baked occlusion darken every foot, and down a slope
    this one stands bare far below it. It gets lighter toward its foot by about as much as they take."""
    for face in faces:
        for loop in face.loops:
            low = loop.vert.co.z < 0.0
            p.paint_corner(loop, PLAIN, shade(tone, 1.75 if low else 1.12))


def footing(p: Part, x0, x1, z0, z1, top, out=0.004):
    """A stone footing round a building, laid in blocks, deep enough to stand bare down a slope."""
    for lo, hi, across in ((x0, x1, False), (z0, z1, True)):
        count = max(2, round((hi - lo) / 0.045))
        for side in (0, 1):
            for k in range(count):
                a, b = lo + (hi - lo) * k / count, lo + (hi - lo) * (k + 1) / count
                y = top + p.random.uniform(-0.001, 0.001)
                if across:
                    slab(p, *((x0 - out, x0 + 0.01) if side == 0 else (x1 - 0.01, x1 + out)), DEEP, y, a, b)
                else:
                    slab(p, a, b, DEEP, y, *((z0 - out, z0 + 0.01) if side == 0 else (z1 - 0.01, z1 + out)))


def odd_bricks(p: Part, spots, along, face, out=0.0013, w=0.0085, h=0.0042):
    """Bricks fired darker or paler, a little proud of the wall. spots are (u, y) along it; along is "x" or "z"; face the
    wall's place on the other axis, signed by the way it looks."""
    way = 1 if face > 0 else -1
    for u, y in spots:
        tone = p.random.choice(ODD_BRICKS)
        k = w * p.random.uniform(0.75, 1.2)
        box = (u - k, u + k), (face - way * 0.002, face + way * out)
        (x0, x1), (z0, z1) = box if along == "x" else box[::-1]
        p.box(min(x0, x1), max(x0, x1), y - h, y + h, min(z0, z1), max(z0, z1), PLAIN, tone)


def arch(w, spring, rise, n=8):
    """The points of an arched head, from right to left, w its half width."""
    return [(math.cos(i * math.pi / n) * w, spring + math.sin(i * math.pi / n) * rise) for i in range(n + 1)]


def arched_window(p: Part, x, y0, y1, z, w):
    """An arched window in a wall looking to +Z: deep-set dark glass in iron glazing bars, a surround of pale stones and a sill."""
    rise = w * 0.75
    spring = y1 - rise
    head = arch(w, spring, rise)
    p.cut_hull([(x + u, y, d) for u, y in [(w, y0), (-w, y0)] + head for d in (z - 0.007, z + 0.02)], PLAIN, GLASS)
    for k in (-1, 0, 1):
        top = spring + rise * math.sqrt(1 - (k / 2) ** 2)
        p.box(x + k * w / 2 - 0.0011, x + k * w / 2 + 0.0011, y0, top, z - 0.0075, z - 0.0035, PLAIN, IRON)
    rows = 5
    for k in range(1, rows):
        y = y0 + (y1 - y0) * k / rows
        p.box(x - w, x + w, y - 0.0011, y + 0.0011, z - 0.0075, z - 0.0038, PLAIN, IRON)
    big = arch(w + 0.0085, spring, rise + 0.0085, 6)
    small = arch(w, spring, rise, 6)
    for (a, b), (c, d) in zip(zip(small, small[1:]), zip(big, big[1:])):
        tone = p.random.choice(SURROUNDS)
        p.hull([(x + u, y, zz) for u, y in (a, b, c, d) for zz in (z - 0.001, z + 0.004)], PLAIN, tone)
    slab(p, x - w - 0.008, x + w + 0.008, y0 - 0.008, y0, z - 0.003, z + 0.0065, SURROUNDS)


def slates(p: Part, eave, ridge, courses, width, seed):
    for tone, faces, out in roofing.laid(eave, ridge, SLATES, courses, width, thick=0.0035, seed=seed):
        tone = shade(tone, p.random.uniform(0.94, 1.06))
        for face in faces:
            p.sheet(face, PLAIN, tone, out)


def coping(p: Part, x, low, high, side, thick=0.0085, count=3):
    """Stones up one side of a gable at x, from low to high, each (y, z)."""
    for k in range(count):
        a, b = ((low[0] + (high[0] - low[0]) * t, low[1] + (high[1] - low[1]) * t) for t in (k / count, (k + 1) / count))
        p.hull([(x + dx, y + dy, z) for dx in (-thick, thick) for y, z in (a, b) for dy in (-0.005, 0.008)], PLAIN,
               shade(STONEWORK[k % 2], 0.97), bevel=0.0012)
    slab(p, x - thick - 0.001, x + thick + 0.001, low[0] - 0.012, low[0] + 0.007, *sorted((low[1] - side * 0.012, low[1] + side * 0.003)))


def house(p: Part, x0, x1, hd, base, wall, rise):
    """The engine house: brick over a stone footing, corner piers, arched windows, a round window in its gable, a slate roof
    between stone copings."""
    cx = (x0 + x1) / 2
    footing(p, x0, x1, -hd, hd, base)
    with p.walls():
        p.hull([(x, y, z) for x in (x0, x1) for y, z in ((base - 0.01, -hd), (base - 0.01, hd), (wall, -hd), (wall, hd), (wall + rise, 0.0))],
               BRICK, BRICKWORK)
    for x in (cx - 0.032, cx + 0.034):
        arched_window(p, x, base + 0.019, base + 0.07, hd, 0.0145)
    # The round window in the gable: a ring of stones about dark glass.
    ry, ring = wall + 0.006, ngon(0.0105, 12)
    p.cut_hull([(x, ry + u, v) for u, v in ring for x in (x0 - 0.02, x0 + 0.005)], PLAIN, GLASS)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        p.hull([(x, ry + u * s, v * s) for u, v in (a, b) for s in (1.0, 1.55) for x in (x0 - 0.0045, x0 + 0.001)], PLAIN,
               p.random.choice(SURROUNDS))
    p.box(x0 - 0.001, x0 + 0.002, ry - 0.0105, ry + 0.0105, -0.0009, 0.0009, PLAIN, IRON)
    p.box(x0 - 0.001, x0 + 0.002, ry - 0.0009, ry + 0.0009, -0.0105, 0.0105, PLAIN, IRON)
    for sx in (x0, x1):  # corner piers on stone feet
        for sz in (-1, 1):
            p.box(sx - 0.009, sx + 0.009, base, wall + 0.001, sz * hd - 0.009, sz * hd + 0.009, BRICK, shade(BRICKWORK, 1.04), bevel=0.001)
            slab(p, sx - 0.0125, sx + 0.0125, DEEP, base + 0.004, sz * hd - 0.0125, sz * hd + 0.0125, bevel=0.0015)
    p.box(x0, x1, wall - 0.008, wall - 0.002, hd - 0.002, hd + 0.004, BRICK, shade(BRICKWORK, 0.92))  # the eaves' course
    odd_bricks(p, [(cx + u, base + v) for u, v in ((-0.067, 0.018), (-0.06, 0.052), (-0.05, 0.066), (-0.008, 0.028), (0.004, 0.05), (0.0, 0.066),
                                                   (0.012, 0.012), (0.066, 0.03), (0.06, 0.066), (0.068, 0.054), (-0.024, 0.009), (0.045, 0.009))], "x", hd)
    odd_bricks(p, [(-0.036, base + 0.058), (0.04, base + 0.052), (0.028, wall + 0.004), (-0.03, wall - 0.002), (0.036, base + 0.02), (-0.04, base + 0.03)], "z", x0)
    over = 0.01
    for sz in (-1, 1):
        low, high = (wall - over * rise / hd + 0.005, sz * (hd + over)), (wall + rise + 0.005, 0.0)
        p.hull([(x, y - t, z) for x in (x0 + 0.004, x1 - 0.004) for y, z in (low, high) for t in (0.001, 0.007)], PLAIN, SLATES[1])
        slates(p, [(x0 + 0.004, *low), (x1 - 0.004, *low)], [(x0 + 0.004, *high), (x1 - 0.004, *high)], 8, 0.0165, 41 + sz)
        for x in (x0, x1):
            coping(p, x, (low[0] + 0.001, low[1]), high, sz)
    for k in range(8):  # ridge tiles
        a = x0 + 0.004 + (x1 - x0 - 0.008) * k / 8
        p.hull([(x, wall + rise + y, z) for x in (a, a + (x1 - x0 - 0.008) / 8 - 0.0012) for y, z in ((0.004, -0.007), (0.004, 0.007), (0.012, 0.0))],
               PLAIN, p.random.choice(SLATES))
    for x in (x0, x1):
        slab(p, x - 0.0095, x + 0.0095, wall + rise - 0.002, wall + rise + 0.016, -0.009, 0.009)


def porch(p: Part, x0, base):
    """The porch against the gable: a plank door under an arch of stones, and a slate roof sloping away from the house."""
    px, pd, low, high = x0 - 0.05, 0.034, base + 0.046, base + 0.076
    footing(p, px, x0, -pd, pd, base)
    with p.walls():
        p.hull([(x, y, z) for z in (-pd, pd) for x, y in ((px, base - 0.01), (x0, base - 0.01), (px, low), (x0, high))], BRICK, BRICKWORK)
    w, spring, rise = 0.0135, base + 0.025, 0.01
    p.cut_hull([(d, y, u) for u, y in [(w, base - 0.012), (-w, base - 0.012)] + arch(w, spring, rise) for d in (px - 0.02, px + 0.005)], PLAIN, DARK)
    for k in range(4):
        z0 = -w + k * w / 2
        tall = spring + rise * math.sqrt(max(0.0, 1 - ((k - 1.5) / 2) ** 2)) - 0.001
        p.box(px + 0.001, px + 0.006, base - 0.01, tall, z0 + 0.0004, z0 + w / 2 - 0.0004, PLAIN, shade(DOOR[k % 2], p.random.uniform(0.9, 1.1)))
    p.box(px - 0.002, px + 0.002, base + 0.01, base + 0.013, w * 0.45, w * 0.7, PLAIN, IRON)
    outer, inner = arch(w + 0.0075, spring, rise + 0.0075, 6), arch(w, spring, rise, 6)
    for (a, b), (c, d) in zip(zip(inner, inner[1:]), zip(outer, outer[1:])):
        p.hull([(xx, y, u) for u, y in (a, b, c, d) for xx in (px - 0.004, px + 0.001)], PLAIN, p.random.choice(SURROUNDS))
    slab(p, px - 0.02, px - 0.002, DEEP, base - 0.011, -0.018, 0.018)  # the step
    for sz in (-1, 1):
        p.box(px - 0.003, px + 0.009, base, low - 0.002, sz * pd - 0.006, sz * pd + 0.003 * sz + 0.003, BRICK, shade(BRICKWORK, 1.04))
    odd_bricks(p, [(-0.024, base + 0.03), (0.026, base + 0.012)], "z", px)
    odd_bricks(p, [(px + 0.018, base + 0.03), (px + 0.036, base + 0.044), (px + 0.03, base + 0.014)], "x", pd)
    eave, top = (px - 0.012, low - 0.002), (x0, high + 0.008)
    p.hull([(x, y - t, z) for z in (-pd - 0.01, pd + 0.01) for x, y in (eave, top) for t in (0.001, 0.007)], PLAIN, SLATES[1])
    slates(p, [(*eave, -pd - 0.01), (*eave, pd + 0.01)], [(*top, -pd - 0.01), (*top, pd + 0.01)], 5, 0.0165, 43)


def chimney(p: Part, x, z, base, top):
    """A tapering eight-sided stack on a stone foot, with a heavy two-step cap."""
    n, turn, r0, r1 = 8, math.pi / 8, 0.0305, 0.0195
    p.weather(p.drum(x, z, 0.036, 0.035, DEEP, base, PLAIN, STONEWORK[1], n=n, phase=turn, bevel=0.002), PLAIN, STONEWORK[1])
    with p.walls():
        p.drum(x, z, r0, r1, base - 0.004, top, BRICK, BRICKWORK, n=n, phase=turn)
        p.drum(x, z, r1 + 0.0045, r1 + 0.007, top - 0.014, top - 0.003, PLAIN, shade(SOOT, 0.95), n=n, phase=turn)
        p.drum(x, z, r1 + 0.0035, r1 + 0.002, top - 0.003, top + 0.01, PLAIN, shade(SOOT, 1.1), n=n, phase=turn)
    p.cut_hull([(x + u, y, z + v) for u, v in ngon(r1 - 0.0045, n, turn) for y in (top - 0.03, top + 0.03)], PLAIN, DARK)
    for k in range(16):  # odd bricks, on whichever side
        t = p.random.uniform(0.06, 0.9)
        a = p.random.randrange(n) * math.tau / n + turn + math.pi / n
        r = (r0 + (r1 - r0) * t) * math.cos(math.pi / n)
        with p.place(x, z, math.pi / 2 - a):
            u = p.random.uniform(-0.004, 0.004)
            y = base + (top - base) * t
            p.box(u - 0.0065, u + 0.0065, y - 0.004, y + 0.004, r - 0.003, r + 0.0014, PLAIN, p.random.choice(ODD_BRICKS))


def winding_wheel(p: Part, x, hub, r):
    """The winding wheel, broadside to the house's front: a round rim with a groove for the rope between two flanges, tapering
    spokes, and a hub on an axle."""
    n = 32
    circle = ngon(1.0, n)
    for a, b in zip(circle, circle[1:] + circle[:1]):
        tone = shade(p.random.choice(WHEEL), p.random.uniform(0.94, 1.06))
        for z0, z1, inner, outer in ((-0.0095, -0.0035, r - 0.012, r), (0.0035, 0.0095, r - 0.012, r), (-0.0036, 0.0036, r - 0.011, r - 0.004)):
            p.hull([(x + u * k, hub + v * k, z) for u, v in (a, b) for k in (inner, outer) for z in (z0, z1)], PLAIN,
                   tone if z0 != -0.0036 else shade(tone, 0.6))
    for i, (u, v) in enumerate(ngon(1.0, 14, 0.1)):
        a, b = (x + u * 0.008, hub + v * 0.008, 0.0), (x + u * (r - 0.009), hub + v * (r - 0.009), 0.0)
        p.beam(a, b, 0.0055, PLAIN, shade(WHEEL[i % 3], p.random.uniform(0.92, 1.1)), t2=0.007)
    for z0, z1, k, tone in ((-0.0085, 0.0085, 0.0135, WHEEL[1]), (-0.0125, 0.0125, 0.0085, IRON), (-0.034, 0.034, 0.0042, IRON)):
        p.hull([(x + u * k, hub + v * k, z) for u, v in ngon(1.0, 12) for z in (z0, z1)], PLAIN, tone)


def headframe(p: Part, x, base):
    """Four raking timber legs, cross-braced, over the shaft's kerb, a frame of beams across their heads, and the winding wheel
    in bearings on two trestles."""
    foot, head, deck, leg = 0.056, 0.038, base + 0.165, 0.0135
    for sx in (-1, 1):
        for sz in (-1, 1):
            slab(p, x + sx * foot - 0.012, x + sx * foot + 0.012, DEEP, base - 0.008, sz * foot - 0.012, sz * foot + 0.012)
            timber(p, (x + sx * foot, base - 0.012, sz * foot), (x + sx * head, deck, sz * head), leg)

    def off(t):
        return foot + (head - foot) * t

    def y(t):
        return base + (deck - base) * t

    for s in (-1, 1):
        for t in (0.48,):
            timber(p, (x - off(t) - 0.008, y(t), s * off(t)), (x + off(t) + 0.008, y(t), s * off(t)), 0.009)
            timber(p, (x + s * off(t), y(t), -off(t) - 0.008), (x + s * off(t), y(t), off(t) + 0.008), 0.009)
        for lo, hi in ((0.5, 0.95),):
            for a in (-1, 1):
                z = s * off((lo + hi) / 2) + a * 0.002
                timber(p, (x + a * off(lo), y(lo), z), (x - a * off(hi), y(hi), z), 0.0068)
                timber(p, (x + z, y(lo), a * off(lo)), (x + z, y(hi), -a * off(hi)), 0.0068)
        # The frame across the legs' heads, its beams running past one another.
        timber(p, (x - 0.064, deck + 0.004, s * head), (x + 0.064, deck + 0.004, s * head), 0.0145)
        timber(p, (x + s * head, deck + 0.001, -0.06), (x + s * head, deck + 0.001, 0.06), 0.0125)
        # The stays from the frame back to the house's roof.
        timber(p, (x - head, deck - 0.002, s * 0.03), (x - 0.094, deck - 0.058, s * 0.03), 0.009)
    hub, r = deck + 0.066, 0.063
    for s in (-1, 1):
        for a in (-1, 1):
            timber(p, (x + a * 0.027, deck + 0.008, s * 0.024), (x + a * 0.004, hub - 0.006, s * 0.022), 0.0095, WHEEL)
        p.box(x - 0.0085, x + 0.0085, hub - 0.008, hub + 0.007, s * 0.022 - 0.006, s * 0.022 + 0.006, PLAIN, IRON, bevel=0.0015)
        p.box(x - 0.012, x + 0.012, hub - 0.0095, hub - 0.0065, s * 0.022 - 0.0065, s * 0.022 + 0.0065, PLAIN, shade(IRON, 0.8))
    winding_wheel(p, x, hub, r)
    # The shaft: a timber kerb round a black hole, the cage rope going down it.
    k = 0.04
    for s in (-1, 1):
        for i, (y0, y1) in enumerate(((DEEP, base - 0.014), (base - 0.0135, base - 0.004))):
            tone = shade(p.random.choice(OAK), 0.75 if i == 0 else 1.0)
            p.box(x - k - 0.007, x + k + 0.007, y0, y1, s * k - 0.006, s * k + 0.006, PLAIN, tone, bevel=0.001)
            p.box(x + s * k - 0.006, x + s * k + 0.006, y0, y1 - 0.0005, -k + 0.006, k - 0.006, PLAIN, shade(tone, 0.95), bevel=0.001)
    p.box(x - k, x + k, DEEP, base - 0.02, -k, k, PLAIN, DARK)
    p.beam((x, base - 0.03, 0.0), (x, hub - r + 0.008, 0.0), 0.003, PLAIN, IRON)
    return hub, r


def pithead(name, seed=37):
    """The engine house with its porch and chimney, and the headframe against its far gable. One part, so the rope and the stays
    keep to the house on any slope."""
    p = Part(name, seed)
    x0, x1, hd, base, wall, rise = -0.115, 0.045, 0.054, 0.026, 0.119, 0.046
    house(p, x0, x1, hd, base, wall, rise)
    porch(p, x0, base)
    chimney(p, x0 + 0.045, -hd - 0.026, base, 0.315)
    x = x1 + 0.076
    hub, r = headframe(p, x, base)
    # The rope off the wheel's rim, down through the roof.
    p.beam((x - r * 0.94, hub + r * 0.26, 0.0), (x0 + 0.075, wall + rise - 0.002, 0.0), 0.0034, PLAIN, IRON)
    return p


def coal_heap():
    """A heap of coal before the porch, clear of the resource in the back-left corner. Not drawn for now: the mine also works
    iron, gold and others, so each resource is to get a heap of its own (docs/ROADMAP.md)."""
    return at(heap("bank_coal", 0.08, 0.066, COAL[1:4], COAL, lumps=105, strays=16, size=0.017, seed=45), -0.15, 0.54)


def shaft_mine():
    """It stands on the right of the tile, clear of whatever resource has the back-left corner (BonusSpot.CornerReach), however
    far the slope turns it (DownhillTurn)."""
    return [
        at(pithead("pithead"), 0.46, 0.46, 0.62),
        # coal_heap(),
    ]
