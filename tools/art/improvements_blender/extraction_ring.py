"""The extraction facility, after the approved concept in docs/resource-concepts/improvement_improvement_extraction_facility (muse7,
bottom left): one ring of thick round pipe on six orange pontoons, three of them with a yellow pump and a riser down to the sea
floor, and the red and white checked drum with its white dome on the ring's line.

Like the submerged town (sea_town.py) it is a thin ring, open in the middle, where the ships lie: nothing stands nearer to the middle
than about CLEAR (the drum bulges in to 0.56), and nothing reaches farther than REACH, just short of the tile's nearest edge. The largest ships are longer than the
ring is wide, so their ends lie over the pipe, which is low; the drum and the pumps stand halfway between the ways a ship turns to
(every 60 degrees from the right, and the front). Angles go round the tile from its right (+X) by its front (+Z).
"""
from __future__ import annotations

import math

import bmesh
from mathutils import Vector

from .foam import FOAM_SOFT, circle, foam
from .kit_works import GLOW, PAINT, Part, shade, tone

REACH, CLEAR = 0.86, 0.592  # the floats begin at CLEAR; a mooring ring hangs over their edge

PIPE = [tone(c) for c in (0x858B92, 0x8F959B, 0x7C828A)]
FLANGE, FLANGE_WORN = tone(0x666D75), tone(0x8F969D)
IRON, IRON_WORN = tone(0x484C52), tone(0x767B82)
DECK = [tone(c) for c in (0x5E5F63, 0x67686C, 0x58595D)]
RUBBER = tone(0x33363B)
ORANGE, ORANGE_WORN = tone(0xE0702A), tone(0xF09A58)
YELLOW, YELLOW_WORN = tone(0xE8AC2C), tone(0xF6CC70)
RED, RED_WORN = tone(0xC93A32), tone(0xDC7068)
WHITE, WHITE_WORN = tone(0xEBECE9), tone(0xF6F4EE)
PANELS = [tone(c) for c in (0xEDEFF2, 0xE2E5EA, 0xE8EBEF)]
SEAM = tone(0xB4B9C1)
PANE = tone(0x2C3A48)
RUST = tone(0x8C5B42)
WET = tone(0x3C4448)
LAMP = shade(tone(0xFF2A1C), 0.7)

R, BORE, Y = 0.722, 0.05, 0.064  # the ring's line, the pipe's radius and the height of its middle
FLOAT_TOP = 0.04
PUMPS = (30, 210, 330)
FLOATS = (0, 90, 270)
DRUM, DRUM_R, DRUM_AT = 150, 0.146, REACH - 0.146 - 0.006
JOINTS, BANDS = (21, 39, 201, 219, 321, 339), (60, 115, 183, 240, 300)  # where the pipe's sections meet: in flanges, in yellow bands
DRUM_SPAN = 11.0  # half the ring's angle that the drum takes up


def spot(angle, r=R, y=Y):
    a = math.radians(angle)
    return Vector((math.cos(a) * r, y, math.sin(a) * r))


def station(name, angle, r=R, seed=1):
    """A part on the ring: in its frame +Z looks out of the ring and +X runs along it, back toward smaller angles."""
    at = spot(angle, r)
    return Part(name, at.x, at.z, math.pi / 2 - math.radians(angle), seed=seed)


# --- the pipe --------------------------------------------------------------------------------------------------------

def collar(p, angle, profile, colours, n=12):
    """A ring turned round the pipe at an angle, from a profile of (height over the pipe, place along it) points."""
    at = spot(angle, y=0.0)
    with p.at(at.x, 0, at.z, -math.radians(angle)):
        p.d.revolve_z(0, Y, [(BORE + h, z) for h, z in profile], n, PAINT, lambda i, k: colours[k])


def open_below(p):
    """Leave out the faces of the finished ring that look down at the sea: nobody sees them, and they are many."""
    down = [f for f in p.d.bm.faces if f.normal.z < -0.8]
    bmesh.ops.delete(p.d.bm, geom=down, context="FACES")


def joint(p, angle):
    """Two grey flanges drawn together by bolts."""
    collar(p, angle, [(-0.002, -0.017), (0.0125, -0.015), (0.0125, -0.0045), (0.004, 0.0), (0.0125, 0.0045), (0.0125, 0.015), (-0.002, 0.017)],
           [FLANGE, FLANGE_WORN, FLANGE, FLANGE, FLANGE_WORN, FLANGE])
    at = spot(angle, y=0.0)
    with p.at(at.x, 0, at.z, -math.radians(angle)):
        for k in range(5):  # on the upper side, where they are seen
            t = math.radians(18 + k * 36)
            x, y = math.cos(t) * (BORE + 0.0055), Y + math.sin(t) * (BORE + 0.0055)
            p.d.bar((x, y, -0.02), (x, y, 0.02), 0.0085, PAINT, IRON_WORN)


def yellow_band(p, angle):
    """A broad yellow band between two narrow grey flanges."""
    collar(p, angle, [(-0.002, -0.02), (0.006, -0.0185), (0.006, -0.013), (0.0105, -0.0115), (0.0105, 0.0115), (0.006, 0.013), (0.006, 0.0185), (-0.002, 0.02)],
           [FLANGE, FLANGE, YELLOW_WORN, YELLOW, YELLOW_WORN, FLANGE, FLANGE])


def pipeline():
    """The round pipe from one side of the drum to the other, its sections a little different in tone."""
    p = Part("pipe", seed=41)
    start, end = DRUM + DRUM_SPAN - 2, DRUM - DRUM_SPAN + 2 + 360
    n = round((end - start) / 6.4)
    breaks = sorted(a if a > start else a + 360 for a in JOINTS + BANDS)
    at = [start + (end - start) * i / n for i in range(n + 1)]
    section = lambda i: sum(b < (at[i] + at[min(i + 1, n)]) / 2 for b in breaks)
    p.d.sweep([spot(a) for a in at], BORE, PAINT, lambda i, k: PIPE[section(i) % 3], n=16, caps=False, smooth=True)
    for face in p.d.bm.faces:  # its shaded sides are lightened corner by corner, so that it stays round (Part.weather does it face by face)
        for loop in face.loops:
            up = (loop.vert.co.z - Y) / BORE
            *rgb, a = loop[p.d.colour]
            loop[p.d.colour] = (*shade(rgb, 1.9 - 0.9 * max(0.0, min(1.0, up / 0.9))), a)
        face.normal_update()
    open_below(p)
    return p.weather(vary=0.08, size=0.12, foot=0.028, grime=WET, dirt=0.5, fill=1.0)


def flanges():
    """The rings that join the pipe's sections."""
    p = Part("flanges", seed=42)
    for a in JOINTS:
        joint(p, a)
    for a in BANDS:
        yellow_band(p, a)
    for face in p.d.bm.faces:
        face.normal_update()
    open_below(p)
    return p.weather(vary=0.06, size=0.08, foot=0.028, grime=WET, dirt=0.4, fill=1.9)


def hand_wheel(p, x, y, z, r=0.024):
    """A red hand wheel on a stem over a dark gland."""
    p.d.revolve(x, z, [(0.014, y - 0.004), (0.014, y + 0.006), (0.009, y + 0.009), (0.0, y + 0.009)], 10, lambda i, k: (PAINT, IRON_WORN if k else IRON))
    p.d.cylinder(x, z, 0.0048, 0.0048, y + 0.006, y + 0.027, PAINT, IRON_WORN, n=6)
    p.d.hoop((x, y + 0.024, z), r, 0.0046, PAINT, RED, n=14, m=5)
    for k in range(2):
        a = k * math.pi / 2 + 0.5
        dx, dz = math.cos(a) * r, math.sin(a) * r
        p.d.bar((x - dx, y + 0.024, z - dz), (x + dx, y + 0.024, z + dz), 0.0058, PAINT, RED_WORN, h=0.004)


def gauge(p, x, y, z, turn=0.0, r=0.0185):
    """A round pressure gauge on a short neck, its white face leaning back to look up and out at turn."""
    p.d.cylinder(x, z, 0.0085, 0.0065, y - 0.006, y + 0.014, PAINT, IRON, n=8)
    with p.at(x, y + 0.024, z, turn):
        lean = Vector((0, 0.62, 0.78))
        a, b = -lean * 0.007, lean * 0.007
        p.d.tube(a, b, r, PAINT, IRON, n=12)
        p.d.tube(b, b + lean * 0.0012, r * 0.78, PAINT, WHITE, n=10)
        up = Vector((0, 0.78, -0.62))
        q = b + lean * 0.002
        p.d.bar(q - up * r * 0.1, q + (up + Vector((0.6, 0, 0))) * r * 0.5, 0.0036, PAINT, RED, h=0.0014)


def fittings():
    """The valves and gauges on top of the pipe, away from where the ends of the longest ships lie most of the time."""
    p = Part("fittings", seed=43)
    top = Y + BORE
    for angle in (46, 194):
        at = spot(angle)
        hand_wheel(p, at.x, top, at.z)
    for angle in (130, 172, 314):
        at = spot(angle)
        gauge(p, at.x, top, at.z, turn=0.35 if at.x < 0 else -0.35)
    return p.weather(vary=0.05, fill=2.1)


# --- the floats ------------------------------------------------------------------------------------------------------

def pontoon(p, half, inner, outer):
    """A chamfered orange float, half as long as half along the ring and from inner to outer across it: a dark rubber edge at the
    water, and a flat top with a lighter worn rim."""
    def ring(inset, y, corner=0.022):
        x, a, b, c = half - inset, inner + inset, outer - inset, corner
        return [(x, y, a + c), (x, y, b - c), (x - c, y, b), (-x + c, y, b), (-x, y, b - c), (-x, y, a + c), (-x + c, y, a), (x - c, y, a)]

    rings = [ring(0.012, -0.06), ring(0.0, -0.01), ring(0.0, 0.0125), ring(0.005, 0.0145), ring(0.005, 0.0275), ring(0.0165, FLOAT_TOP)]
    colours = (RUBBER, RUBBER, shade(RUBBER, 1.5), ORANGE, ORANGE_WORN)
    middle = Vector((0, 0, (inner + outer) / 2))
    for k, (low, high) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            j = (i + 1) % 8
            quad = [low[i], low[j], high[j], high[i]]
            c = sum((Vector(q) for q in quad), Vector()) / 4 - middle
            p.d.facet(quad, (c.x, 0.02 if k > 1 else 0, c.z), PAINT, colours[k])
    p.d.facet(rings[-1], (0, 1, 0), PAINT, ORANGE)


def saddle(p, half):
    """The dark cradle the pipe lies in."""
    p.d.box(-half, half, FLOAT_TOP - 0.004, FLOAT_TOP + 0.017, -BORE - 0.012, BORE + 0.012, PAINT, IRON, taper=0.005)


def mooring(p, x, z, side):
    """A thick steel ring hanging over the float's edge from an eye on its top; side is the way out along Z."""
    p.d.box(x - 0.012, x + 0.012, FLOAT_TOP - 0.002, FLOAT_TOP + 0.006, z - side * 0.02 - 0.009, z - side * 0.02 + 0.009, PAINT, IRON, taper=0.002)
    p.d.hoop((x, 0.022, z + side * 0.003), 0.0165, 0.0042, PAINT, IRON_WORN, axis="z", n=14, m=6)


def plain_float(angle):
    p = station(f"float_{angle}", angle, seed=50 + angle)
    inner, outer = CLEAR - R, 0.852 - R
    pontoon(p, 0.108, inner, outer)
    saddle(p, 0.05)
    mooring(p, 0.0, outer, 1)
    mooring(p, 0.0, inner, -1)
    return p.weather(vary=0.08, size=0.08, foot=0.012, grime=WET, dirt=0.4, fill=2.2)


def pump(angle):
    """A float with a yellow pump housing round the pipe, a hand wheel on it and a riser going down into the sea on its outer side."""
    p = station(f"pump_{angle}", angle, seed=60 + angle)
    inner, outer = CLEAR - R, 0.802 - R
    pontoon(p, 0.104, inner, outer)
    top, w, d = 0.158, 0.06, 0.063
    p.d.box(-w - 0.009, w + 0.009, FLOAT_TOP - 0.004, FLOAT_TOP + 0.022, -d - 0.009, d + 0.009, PAINT, IRON, taper=0.005)
    # the housing: an upright chamfered case with a lid
    def ring(inset, y, c=0.01):
        x, z = w - inset, d - inset
        return [(x, y, -z + c), (x, y, z - c), (x - c, y, z), (-x + c, y, z), (-x, y, z - c), (-x, y, -z + c), (-x + c, y, -z), (x - c, y, -z)]
    rings = [ring(0, FLOAT_TOP + 0.018), ring(0, top - 0.009), ring(0.009, top)]
    for k, (low, high) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            j = (i + 1) % 8
            quad = [low[i], low[j], high[j], high[i]]
            c = sum((Vector(q) for q in quad), Vector()) / 4
            p.d.facet(quad, (c.x, 0.03 * k, c.z), PAINT, YELLOW_WORN if k or i % 2 else YELLOW)
    p.d.facet(rings[-1], (0, 1, 0), PAINT, YELLOW)
    hand_wheel(p, 0.0, top, 0.0, r=0.029)
    for s in (-1, 1):  # the dark mouths where the pipe goes in
        p.d.tube((s * (w - 0.004), Y, 0), (s * (w + 0.012), Y, 0), BORE + 0.009, PAINT, IRON, n=12)
    # the riser out of the side, over its elbow and down
    y, bore, bend, z = 0.108, 0.0195, 0.026, 0.822 - R
    p.d.tube((0, y, d - 0.003), (0, y, d + 0.007), bore + 0.009, PAINT, IRON, n=14)
    arc = [(0, y - bend * (1 - math.cos(t)), z - bend + bend * math.sin(t)) for t in (math.pi / 2 * k / 4 for k in range(5))]
    p.d.sweep([(0, y, d)] + arc + [(0, -0.09, z)], bore, PAINT, PIPE[0], n=12, smooth=True)
    p.d.revolve(0, z, [(bore, 0.052), (bore + 0.006, 0.054), (bore + 0.006, 0.066), (bore, 0.068)], 14, lambda i, k: (PAINT, FLANGE), smooth=True)
    p.d.box(-0.011, 0.011, 0.018, 0.03, outer - 0.006, z - bore * 0.5, PAINT, IRON)
    # a small motor on the inner side
    p.d.revolve_z(0.0, 0.1, [(0.0, -d - 0.024), (0.017, -d - 0.022), (0.021, -d - 0.016), (0.021, -d + 0.002)], 10, PAINT, lambda i, k: IRON_WORN if k < 2 else IRON)
    mooring(p, 0.066, outer, 1)
    return p.weather(vary=0.08, size=0.08, foot=0.012, grime=WET, dirt=0.4, fill=2.2)


# --- the drum --------------------------------------------------------------------------------------------------------

BASE, WALL, RIM = 0.03, 0.2, 0.226  # the top of the dark foot, of the checks and of the collar that carries the deck


def on_wall(p, angle, y=0.0, r=DRUM_R):
    """A frame on the drum's wall, +Z looking out at the angle."""
    at = spot(angle, r, y)
    return p.at(at.x, y, at.z, math.pi / 2 - math.radians(angle))


def drum_wall(p):
    r, n = DRUM_R, 32
    p.d.revolve(0, 0, [(r - 0.004, -0.06), (r + 0.003, 0.0), (r + 0.003, BASE - 0.004), (r - 0.001, BASE)], n, lambda i, k: (PAINT, IRON_WORN if k == 2 else IRON), smooth=True)
    rows = 3
    wall = p.d.revolve(0, 0, [(r, BASE + (WALL - BASE) * k / rows) for k in range(rows + 1)], n, lambda i, k: (PAINT, RED if (i // 2 + k) % 2 else WHITE), smooth=True)
    p.d.stain(wall, RUST, (0.03, 0.12, 0.03), amount=0.3, level=0.2)
    p.d.revolve(0, 0, [(r, WALL - 0.002), (r + 0.01, WALL + 0.004), (r + 0.01, RIM - 0.006), (r + 0.006, RIM), (r - 0.004, RIM)], n,
                lambda i, k: (PAINT, YELLOW if k == 2 else IRON_WORN if k == 3 else IRON), smooth=True)
    p.d.revolve(0, 0, [(r - 0.004, RIM), (0.09, RIM)], n, lambda i, k: (PAINT, DECK[i // 4 % 3]))
    rail = r + 0.001
    ring = lambda y, count: [(math.cos((i + 0.5) * math.tau / count) * rail, y, math.sin((i + 0.5) * math.tau / count) * rail) for i in range(count)]
    for y, t in ((RIM + 0.041, 0.0042), (RIM + 0.021, 0.0032)):
        p.d.sweep(ring(y, 24), t, PAINT, YELLOW, n=4, smooth=True, closed=True)
    for x, y, z in ring(RIM - 0.002, 12):
        p.d.bar((x, y, z), (x, y + 0.043, z), 0.0062, PAINT, YELLOW)


def drum_dome(p):
    """The white dome in segments on a dark foot, under an iron collar and the yellow cap."""
    r, n, foot = 0.108, 30, RIM + 0.012
    rise = lambda t: (r * math.cos(t), foot + 0.1 * math.sin(t))
    p.d.revolve(0, 0, [(r + 0.008, RIM - 0.001), (r + 0.007, foot - 0.001), (r - 0.002, foot + 0.002)], n, lambda i, k: (PAINT, IRON_WORN if k else IRON), smooth=True)
    turns = (0.0, 0.3, 0.6, 0.9, 1.2)
    p.d.revolve(0, 0, [rise(t) for t in turns], n, lambda i, k: (PAINT, PANELS[i // 3 % 3]), smooth=True)
    for i in range(10):
        a = i * math.tau / 10
        p.d.sweep([(math.cos(a) * x, y + 0.0004, math.sin(a) * x) for x, y in (rise(t) for t in turns)], 0.0024, PAINT, SEAM, n=3, caps=False)
    top = rise(1.2)[1]
    p.d.revolve(0, 0, [(0.047, top - 0.006), (0.047, top + 0.006), (0.042, top + 0.011), (0.03, top + 0.011)], 18, lambda i, k: (PAINT, IRON_WORN if k == 1 else IRON), smooth=True)
    p.d.revolve(0, 0, [(0.031, top + 0.008), (0.03, top + 0.017), (0.023, top + 0.023), (0.011, top + 0.0265), (0.0, top + 0.027)], 18,
                lambda i, k: (PAINT, YELLOW_WORN if k == 1 else YELLOW), smooth=True)


def drum_mouths(p):
    """The dark mouths where the ring's pipe goes into the drum: its line is bent, so each looks a little outward."""
    here = spot(DRUM, DRUM_AT, 0.0)
    for s in (-1, 1):
        a, b = spot(DRUM + s * (DRUM_SPAN - 1.0)) - here, spot(DRUM + s * (DRUM_SPAN + 3.2)) - here
        axis = (b - a).normalized()
        p.d.tube(a - axis * 0.03, b, BORE + 0.016, PAINT, IRON, n=16, caps=False)
        p.d.tube(b, b + axis * 0.005, BORE + 0.016, PAINT, IRON_WORN, n=16, caps=False, r_end=BORE - 0.001)


def drum_front(p):
    """The door with its yellow ladder, the round windows, the bent pipe and the mast."""
    with on_wall(p, 128):
        p.d.slab(-0.027, 0.027, 0.05, 0.142, -0.012, 0.011, PAINT, IRON, bevel=0.004, edge=IRON_WORN)
        p.d.slab(-0.018, 0.018, 0.056, 0.131, 0.0, 0.0145, PAINT, FLANGE, bevel=0.003, edge=FLANGE_WORN)
        p.d.box(-0.011, 0.011, 0.1, 0.12, 0.014, 0.0158, PAINT, PANE)
        for x in (-0.019, 0.019):
            p.d.bar((x, 0.056, 0.012), (x, -0.05, 0.028), 0.0075, PAINT, YELLOW)
            p.d.sweep([(x, 0.052, 0.013), (x, 0.082, 0.026), (x, 0.082, 0.012)], 0.0034, PAINT, YELLOW, n=5)
        for y in (0.008, 0.028, 0.048):
            z = 0.012 + (0.056 - y) * 0.15
            p.d.bar((-0.019, y, z), (0.019, y, z), 0.0065, PAINT, YELLOW)
    for angle in (100, 154, 204, 284, 338):
        with on_wall(p, angle):
            p.d.revolve_z(0, 0.143, [(0.022, -0.006), (0.0205, 0.009), (0.0125, 0.006), (0.0, 0.006)], 10, PAINT,
                          lambda i, k: (YELLOW, YELLOW_WORN, PANE)[k])
    with on_wall(p, 180):  # out of the deck's edge, over and down along the wall
        path = [(0, RIM + 0.004, -0.03), (0, RIM + 0.03, -0.022), (0, RIM + 0.04, -0.004), (0, RIM + 0.034, 0.016), (0, RIM + 0.012, 0.024), (0, 0.15, 0.024)]
        p.d.sweep([(0, y, z - 0.004) for _, y, z in path] + [(0, 0.132, 0.012), (0, 0.124, -0.006)], 0.0155, PAINT, IRON, n=10, smooth=True)
        p.d.revolve(0, 0.02, [(0.0155, 0.176), (0.0205, 0.178), (0.0205, 0.19), (0.0155, 0.192)], 12, lambda i, k: (PAINT, IRON_WORN), smooth=True)
    for angle, w in ((222, 0.02), (52, 0.02)):  # the yellow machines at the deck's edge, over the ring's pipe
        with on_wall(p, angle):
            p.d.slab(-w, w, RIM - 0.032, RIM + 0.026, -0.022, 0.0125, PAINT, YELLOW, bevel=0.005, edge=YELLOW_WORN)
            p.d.box(-w * 0.55, w * 0.55, RIM - 0.02, RIM + 0.012, 0.0, 0.015, PAINT, IRON)
    at = spot(278, 0.122)
    p.d.cylinder(at.x, at.z, 0.012, 0.009, RIM - 0.002, RIM + 0.014, PAINT, IRON, n=8)
    p.d.tube((at.x, RIM, at.z), (at.x, 0.44, at.z), 0.0052, PAINT, IRON_WORN, n=6)
    p.d.revolve(at.x, at.z, [(0.0125, 0.436), (0.0125, 0.444), (0.0, 0.444)], 10, lambda i, k: (PAINT, IRON))
    p.d.revolve(at.x, at.z, [(0.0105, 0.444), (0.0105, 0.462), (0.006, 0.471), (0.0, 0.473)], 10, lambda i, k: (GLOW, LAMP), smooth=True)


def drum():
    at = spot(DRUM, DRUM_AT)
    p = Part("drum", at.x, at.z, seed=47)
    drum_wall(p)
    drum_dome(p)
    drum_mouths(p)
    drum_front(p)
    return p.weather(vary=0.07, size=0.1, foot=0.02, grime=WET, dirt=0.5, fill=2.3)


# --- the foam --------------------------------------------------------------------------------------------------------

def wash():
    p = Part("wash", seed=48)
    at = spot(DRUM, DRUM_AT)
    ring = circle(at.x, at.z, DRUM_R + 0.001, 36)
    foam(p, ring, gap=0.0, width=0.024, rgb=FOAM_SOFT, arcs=((0.0, 0.2), (0.22, 0.43), (0.46, 0.64), (0.67, 0.83), (0.85, 0.99)))
    for angles, half, outer in ((PUMPS, 0.104, 0.802), (FLOATS, 0.108, 0.852)):
        for angle in angles:
            out = spot(angle, 1.0, 0.0)
            along = Vector((-out.z, 0, out.x))
            c, a, b = 0.02, CLEAR, outer
            corners = [out * r + along * s for r, s in ((a, c - half), (a + c, -half), (b - c, -half), (b, c - half), (b, half - c), (b - c, half),
                                                        (a + c, half), (a, half - c))]
            line = [(q.x, q.z) for q in (at.lerp(to, k / 3) for at, to in zip(corners, corners[1:] + corners[:1]) for k in range(3))]
            s = angle / 360
            foam(p, line, gap=-0.001, width=0.021, rgb=FOAM_SOFT, arcs=[(s + a, s + b) for a, b in ((0.0, 0.22), (0.25, 0.46), (0.5, 0.71), (0.74, 0.97))])
            if angles is PUMPS:
                q = out * 0.822
                foam(p, circle(q.x, q.z, 0.0195, 12), gap=0.0, width=0.02, rgb=FOAM_SOFT, arcs=((0.02, 0.45), (0.52, 0.95)))
    return p


def extraction_facility():
    return [pipeline(), flanges(), fittings(), *(plain_float(a) for a in FLOATS), *(pump(a) for a in PUMPS), drum(), wash()]
