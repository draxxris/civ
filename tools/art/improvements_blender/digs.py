"""The ancient mine and the modern mine, after their concepts in docs/resource-concepts/improvement_improvement_<name>/: a
tunnel driven into a broad bank of earth and rock that bends with the ground, so on a hill it is dug into the hill
itself, a rigid portal in its front, and a heap of what was dug out."""
from __future__ import annotations

from .kit_town import FOOT, GLOW, PLAIN, SCALE, Part, at, shade, srgb
from .rockpack import PackRocks
from .rocks import DEEP, block, heap
from .rockwork import PORTAL, into_the_hill, rounded, scree, smoothstep


def tones(*hexes):
    return [srgb(c) for c in hexes]


STONE = tones(0x887763, 0x806F5C, 0x8E7D69, 0x7B6C5A)
BOULDER = tones(0x93826D, 0x887763, 0x9C8B75)
BANK = tones(0x725E4B, 0x6C5846, 0x796450, 0x675443)
EARTH = tones(0x886549, 0x7F5D42, 0x916D50, 0x76563C)
LUMPS = tones(0x957456, 0x886749, 0xA07E60, 0x7B5D42)
ORES = tones(0x8C7E70, 0x7C6957, 0x9CA0A4)  # no mineral's own colour, for one heap serves them all
OAK = tones(0xA07E5F, 0x937355, 0xAB8968, 0x886A4F)
CONCRETE = tones(0xCFCBC0, 0xC4C0B5, 0xD8D4C9)
STAINED = tones(0xA9A294, 0x9E978A)
STEEL = tones(0x949A9E, 0x868C91, 0xA0A5A8)
GATE = tones(0x5E656B, 0x555B61)
SHEETS = tones(0x657987, 0x5C707D, 0x6E828F, 0x566975)
RUSTED = tones(0x8C715E, 0x7E6757)
BOARDS = tones(0xE8DFC6, 0xDDD3B8, 0xF0E8D0, 0xD2C8AD)
TRIM = tones(0x7F8B8C, 0x737F81)
CABINET = tones(0x7D9C98, 0x72908C, 0x88A6A1)
TRODDEN = srgb(0x8C6E50)
PATH = srgb(0x94734B)  # about what worn grass looks like under an improvement (ImprovementRenderer.Decals.cs)
GLASS = srgb(0x46545E)
LAMP = srgb(0xE4CC8C)
DARK = srgb(0x0E0B09)


def worn(p: Part, faces, of, spread=0.06, light=0.06):
    return p.weather(faces, PLAIN, p.random.choice(of), spread, light)


def timber(p: Part, a, b, t, t2=None, of=OAK, split=1):
    """A weathered beam, t wide and t2 deep; split along its grain into so many bands up its depth, each its own tone."""
    deep = (t if t2 is None else t2) / split
    for k in range(split):
        up = (k - (split - 1) / 2) * deep
        # A band ends a little short of or past the next, as a split end does.
        out = p.random.uniform(-0.002, 0.002) if split > 1 else 0.0
        worn(p, p.beam((a[0] - out, a[1] + up, a[2]), (b[0] + out, b[1] + up, b[2]), t, PLAIN, of[0], t2=deep), of, 0.09, 0.08)


# --- the tunnel -----------------------------------------------------------------------------------------------------

def into_the_dark(p: Part, faces, tone, mouth, end):
    """Paint faces from tone at z = mouth to near black at z = end, corner by corner: the daylight failing down a tunnel."""
    for face in faces:
        for loop in face.loops:
            t = min(max((mouth + loop.vert.co.y / SCALE) / (mouth - end), 0.0), 1.0)
            p.paint_corner(loop, PLAIN, tuple(d + (c - d) * (1 - t) ** 1.6 for c, d in zip(tone, DARK)))


def tunnel(p: Part, w, h, z1, tone, deep=0.062, sill=0.01, rise=0.052, wall=0.03):
    """The passage behind a mouth at z1, w its half width: a rough box of its own standing in front of the rock, whose floor
    climbs toward the back, so the ground, which rises there, does not show in it. It darkens inward, and trodden earth
    runs out over its sill and down under the ground."""
    thick, z0, back = 0.012, z1 - deep, z1 - deep - wall
    for sx in (-1, 1):
        into_the_dark(p, p.hull([(sx * x, y, z) for x in (w, w + thick) for y in (DEEP, h) for z in (back, z1)], PLAIN, tone), tone, z1, z0)
    into_the_dark(p, p.hull([(x, y, z) for x in (-w - thick, w + thick) for y, z in ((h, z1), (h + thick, z1), (h, back), (h + 0.024, back))],
                            PLAIN, tone), tone, z1, z0)
    p.box(-w, w, DEEP, h, back, z0, PLAIN, DARK)
    into_the_dark(p, p.hull([(x, y, z) for x in (-w, w) for y, z in ((rise, z0), (sill, z1), (DEEP, z0), (DEEP, z1))], PLAIN, TRODDEN), TRODDEN, z1, z0)
    p.hull([(sx * x, y, z) for sx in (-1, 1) for x, y, z in ((w, sill + 0.0015, z1 - 0.018), (w, sill, z1), (w * 0.8, DEEP, z1 + 0.09),
                                                            (w, DEEP, z1 - 0.018))], PLAIN, TRODDEN)


# --- the ancient mine -----------------------------------------------------------------------------------------------

def mine_rock(name, seed=13):
    """The hill of rock the mine is driven into: clusters of upright columns behind and beside the mouth, lower ones and single blocks along
    the arms that sweep back beside the resource."""
    p = PackRocks(name, seed)
    for number, u, v, top, yaw, wide in ((13, 0.005, -0.022, 0.235, 0.05, 1.08), (14, 0.175, -0.115, 0.205, -0.5, 1.05), (12, 0.055, -0.1, 0.215, 0.35, 1.2), (17, 0.13, -0.195, 0.18, 2.6, 1.45),
                                         (16, 0.255, -0.235, 0.145, -1.0, 1.6), (15, -0.15, -0.03, 0.145, 0.35, 1.15), (9, -0.225, -0.03, 0.08, 0.7, 0.9),
                                         (6, 0.2, -0.03, 0.085, -0.4, 1.0), (7, 0.31, -0.16, 0.085, -1.2, 1.0), (4, 0.27, -0.33, 0.06, -2.2, 1.0), (9, 0.2, -0.29, 0.1, 2.4, 1.2), (9, 0.28, -0.1, 0.12, -1.3, 1.1)):
        p.stand(number, u, v, top, yaw, wide, sunk=0.05)
    for number, u, v, top, yaw in ((3, -0.034, -0.002, 0.154, 0.2), (2, 0.014, 0.008, 0.146, 2.0), (4, 0.056, 0.0, 0.15, -0.6)):
        p.stand(number, u, v, top, yaw, 1.15, on=0.108)  # tumbled down behind the lintel
    p.hollow = (-0.07, 0.07, DEEP - 0.05, 0.116, -0.022, 0.3)
    p.carried = into_the_hill
    return p


def boulders(name, places, seed, **colouring):
    """Loose blocks lying at a bank's foot: (x, z, size)."""
    p = PackRocks(name, seed, **colouring)
    p.rigid, p.deep = 0.2, -0.03
    for k, (x, z, size) in enumerate(places):
        p.stand((2, 3, 4, 1)[k % 4], x, z, size * p.random.uniform(1.3, 1.7), p.random.uniform(0, 6.28), p.random.uniform(0.9, 1.2), sunk=0.12)
    return p


def adit(name, seed=13):
    """A tunnel mouth framed in heavy timber: two posts leaning in under a crooked lintel, with braces, wedges and a second
    set of timbers further in."""
    p = Part(name, seed)
    w, h = 0.06, 0.106
    tunnel(p, w, h, 0.034, STONE[1], deep=0.048, wall=0.01)
    for sx in (-1, 1):  # rock behind the posts, up to the bank's own
        p.hull([(sx * x, y, z) for x in (w + 0.004, w + 0.03) for y in (DEEP, h) for z in (-0.045, 0.012)], PLAIN, STONE[3])
    for sx in (-1, 1):
        timber(p, (sx * (w + 0.013), DEEP, 0.045), (sx * (w + 0.003), h + 0.004, 0.036), 0.025, 0.026)
        timber(p, (sx * (w - 0.001), h * 0.62, 0.038), (sx * w * 0.38, h + 0.004, 0.038), 0.0125, 0.014)
        # The next set, in the gloom.
        gloom = [shade(c, 0.5) for c in OAK]
        timber(p, (sx * (w - 0.006), 0.0, 0.002), (sx * (w - 0.009), h - 0.004, 0.002), 0.013, of=gloom)
        block(p, sx * (w + 0.002), 0.052, DEEP, 0.012, 0.034, 0.024, STONE, 0.2 * sx)  # the stone a post stands on
    timber(p, (-w, h - 0.009, 0.002), (w, h - 0.007, 0.002), 0.014, of=[shade(c, 0.5) for c in OAK])
    timber(p, (-w - 0.04, h + 0.009, 0.043), (w + 0.04, h + 0.027, 0.041), 0.032, 0.03, split=3)
    return p


def threshold(name, w, seed):
    """Trodden earth from a portal's sill out over the ground before it, w its half width at the sill: it leaves with the portal and
    ends on the ground's own level, so no slope shows a step or a wedge under the opening."""
    p = Part(name, seed)
    line = rounded([(-w, 0.0), (0.0, -0.01), (w, 0.0), (w * 1.05, 0.07), (w * 1.15, 0.13), (0.02, 0.175), (-w * 1.0, 0.14), (-w * 1.05, 0.07)], per=2)
    inside = [(u * w, 0.013 if v < 0.05 else 0.0055, v) for v in (0.012, 0.045, 0.09, 0.13) for u in (-0.75, 0.05, 0.75)]
    p.paint(p.land([tuple(q) for q in line], inside, -0.03, PLAIN, [PATH]), PLAIN, PATH)
    p.carried = lambda x, z: (x * float(smoothstep(0.0, 0.06, z)), PORTAL + (z - PORTAL) * float(smoothstep(0.02, 0.1, z)))
    return p


def mine():
    x, z, yaw = 0.16, 0.38, 0.12
    loose = [(-0.2, 0.034, 0.028), (-0.255, 0.012, 0.02), (0.255, 0.03, 0.024), (0.128, 0.062, 0.034), (0.175, 0.066, 0.021), (-0.122, 0.062, 0.034), (-0.178, 0.078, 0.022),
             (0.108, 0.116, 0.011), (-0.098, 0.12, 0.012)]
    chips = [(-0.2, 0.06, 0.05), (0.15, 0.1, 0.05), (-0.11, 0.11, 0.035), (0.23, 0.03, 0.04), (-0.24, 0.03, 0.03), (0.31, -0.08, 0.04)]
    rock = mine_rock("bank")
    lying = boulders("bank_boulders", loose, seed=5)
    broken = scree("bank_scree", chips, BOULDER, 6, 44)
    return [
        at(rock, x, z, yaw),
        at(lying, x, z, yaw),
        at(broken, x, z, yaw),
        at(threshold("bank_sill", 0.062, 4), x, z, yaw),
        at(adit("adit"), x, z, yaw, seat=2 * PORTAL),
        at(heap("bank_ore", 0.066, 0.043, EARTH, LUMPS, ORES, lumps=44, strays=24, size=0.0105, seed=11, corners=11, rough=0.14, bare=0.9), -0.2, 0.73),
    ]


# --- the modern mine ------------------------------------------------------------------------------------------------

# The rocks of its bank: (number, right, front, top, turn, how much broader than it is).
LEDGES = (
    # the first ledge, either side of the portal
    (2, -0.175, -0.035, 0.092, 0.15, 1.35), (3, -0.27, -0.045, 0.07, -0.4, 1.3), (3, 0.165, -0.03, 0.098, 0.2, 1.35), (4, 0.265, -0.07, 0.08, -0.7, 1.3),
    # the second, over the portal's shoulders
    (4, -0.13, -0.095, 0.15, 0.3, 1.05), (7, 0.02, -0.105, 0.18, 0.1, 1.25), (2, 0.15, -0.115, 0.155, -0.2, 1.15), (6, 0.24, -0.17, 0.135, -0.9, 1.15),
    # the third, the crown
    (9, 0.09, -0.19, 0.205, -0.35, 1.2), (4, 0.19, -0.245, 0.178, 0.9, 1.1),
    # the arm that goes back beside the resource
    (7, 0.265, -0.27, 0.115, -1.4, 1.2), (3, 0.215, -0.335, 0.08, 2.4, 1.3), (2, 0.3, -0.34, 0.06, -1.9, 1.2),
)
GRAVEL = tones(0x9C8B76, 0x8D7C68, 0xA99A86)


def ledges(name, seed=47):
    """The bank the drive goes into: a broad low hill of sandy rock dug away in ledges, wide blocks in rows that rise behind the portal and
    beside it, and lower ones along the arms."""
    p = PackRocks(name, seed, tone=0xA38A6C, foot=0x6F5438)
    p.paler = 0.21
    for number, u, v, top, yaw, wide in LEDGES:
        p.stand(number, u, v, top, yaw, wide, sunk=0.12)
    for number, u, v, top, yaw in ((3, -0.055, -0.045, 0.172, 0.3), (2, 0.05, -0.05, 0.166, 2.2)):
        p.stand(number, u, v, top, yaw, 1.3, on=0.118)  # tumbled down behind the lintel
    p.hollow = (-0.08, 0.08, DEEP - 0.05, 0.13, -0.056, 0.3)
    p.carried = into_the_hill
    return p


def drive(name, seed=47):
    """The mouth of a mine drive: a stained concrete portal as tall as a building, its buttresses splayed out under a heavy
    lintel, and a barred steel gate set back in the dark."""
    p = Part(name, seed)
    w, h = 0.068, 0.118
    tunnel(p, w, h, 0.012, BANK[1], deep=0.05, sill=0.024, rise=0.09)
    for sx in (-1, 1):
        # Jamb and buttress in one, cast in three lifts: broad at its foot, reaching out from the face.
        reach = lambda y: (y, w + 0.04 - 0.018 * y / h, 0.088 - 0.066 * y / h)
        lifts = [reach(y) for y in (DEEP, 0.0, 0.042, 0.082, h + 0.004)]
        for k, (low, high) in enumerate(zip(lifts, lifts[1:])):
            faces = p.hull([(sx * x, y, z) for y, b, z1 in (low, high) for x in (w - 0.004, b) for z in (-0.03, z1)], PLAIN, CONCRETE[0],
                           bevel=0.0014 if k else 0.0)
            worn(p, faces, [STAINED[0]] if k == 0 else CONCRETE, 0.035, 0.03)
            if k == 0:
                for face in faces:
                    for loop in face.loops:
                        p.paint_corner(loop, PLAIN, shade(CONCRETE[1], 1.25))
        worn(p, p.hull([(sx * x, y, z) for x, y in ((w, h * 0.68), (w, h + 0.002), (w * 0.66, h + 0.002)) for z in (-0.03, 0.01)], PLAIN, STAINED[0]), STAINED)
    spans = (-w - 0.034, -0.034, 0.036, w + 0.034)
    for a, b in zip(spans, spans[1:]):
        worn(p, p.box(a, b, h, h + 0.034, -0.03, 0.036, PLAIN, CONCRETE[0], bevel=0.002), CONCRETE, 0.035, 0.03)
    worn(p, p.box(-w - 0.038, w + 0.038, h + 0.034, h + 0.041, -0.03, 0.041, PLAIN, CONCRETE[2], bevel=0.0015), CONCRETE[2:], 0.03, -0.2)
    p.box(-0.022, 0.022, h + 0.009, h + 0.025, 0.036, 0.0385, PLAIN, srgb(0xC9A24C))  # the number plate
    p.box(-0.0195, 0.0195, h + 0.0115, h + 0.0225, 0.038, 0.0392, PLAIN, srgb(0x3A3C3E))
    # The gate, its leaves standing in a frame.
    z = 0.004
    for k in range(9):
        x = -w + (k + 0.5) * 2 * w / 9
        worn(p, p.box(x - 0.0024, x + 0.0024, 0.006, h - 0.004, z - 0.0024, z + 0.0024, PLAIN, GATE[0]), GATE, 0.1)
    for y in (0.014, 0.064, h - 0.012):
        worn(p, p.box(-w, w, y - 0.0035, y + 0.0035, z - 0.004, z + 0.004, PLAIN, GATE[0]), GATE, 0.1)
    for x in (-w + 0.003, -0.0035, 0.0035, w - 0.003):
        worn(p, p.box(x - 0.003, x + 0.003, 0.0, h, z - 0.0045, z + 0.0045, PLAIN, GATE[0]), GATE, 0.1)
    p.box(-0.008, 0.008, 0.055, 0.067, z + 0.004, z + 0.007, PLAIN, RUSTED[0])  # its lock
    return p


def floodlights(name, seed=53):
    """A lattice mast on a concrete foot with two rows of floodlights at its head, turned down on the yard."""
    p = Part(name, seed)
    h, a, b = 0.27, 0.018, 0.012
    worn(p, p.box(-0.027, 0.027, FOOT, 0.014, -0.027, 0.027, PLAIN, CONCRETE[0], bevel=0.002), CONCRETE, 0.04)
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for sx, sz in corners:
        worn(p, p.beam((sx * a, 0.012, sz * a), (sx * b, h, sz * b), 0.0065, PLAIN, STEEL[0]), STEEL)
        p.box(sx * a - 0.006, sx * a + 0.006, 0.013, 0.0165, sz * a - 0.006, sz * a + 0.006, PLAIN, RUSTED[0])
    for k in range(6):
        y0, y1 = 0.014 + k * (h - 0.02) / 6, 0.014 + (k + 1) * (h - 0.02) / 6
        r0, r1 = a + (b - a) * y0 / h, a + (b - a) * y1 / h
        for i in range(4):
            u, v = corners[i], corners[(i + 1) % 4]
            u, v = (u, v) if k % 2 else (v, u)
            worn(p, p.beam((u[0] * r0, y0, u[1] * r0), (v[0] * r1, y1, v[1] * r1), 0.004, PLAIN, STEEL[1]), STEEL)
    for y in (h - 0.012, h + 0.018):
        p.box(-0.05, 0.05, y - 0.003, y + 0.003, 0.006, 0.012, PLAIN, GATE[0])
        for x in (-0.036, 0.0, 0.036):
            worn(p, p.hull([(x + sx * 0.0145, y + sy * 0.011 + (z < 0.02) * 0.004, z) for sx in (-1, 1) for sy in (-1, 1) for z in (0.012, 0.024)],
                           PLAIN, GATE[0]), GATE)
            p.hull([(x + sx * 0.0115, y + sy * 0.0085, z) for sx in (-1, 1) for sy in (-1, 1) for z in (0.022, 0.0255)], GLOW, LAMP)
    p.box(-b - 0.004, b + 0.004, h - 0.002, h + 0.004, -b - 0.004, b + 0.004, PLAIN, GATE[1])
    p.beam((-a - 0.001, 0.016, 0.004), (-b - 0.003, h - 0.02, 0.004), 0.003, PLAIN, GATE[1])  # the cable up it
    return p


def cladding(p: Part, lo, hi, y0, tops, face, along, count):
    """A wall's upright boards from lo to hi, each its own tone, darker and stained toward the ground. along is "x" or "z", face
    the wall's place on the other axis, signed by the way it looks; tops gives the wall's height at a place along it."""
    way = 1 if face > 0 else -1
    for k in range(count):
        a, b = lo + (hi - lo) * k / count, lo + (hi - lo) * (k + 1) / count
        out = face + way * p.random.uniform(0.0014, 0.0026)
        tone = shade(p.random.choice(BOARDS), p.random.uniform(0.93, 1.05))
        split = p.random.uniform(0.012, 0.02)
        for (l0, l1), (h0, h1), rgb in (((y0, y0), (split, split), shade(tone, 0.78)), ((split, split), (tops(a), tops(b)), tone)):
            points = [(u, y, v) for u, ys in ((a + 0.0004, (l0, h0)), (b - 0.0004, (l1, h1))) for y in ys for v in (face - way * 0.002, out)]
            p.hull(points if along == "x" else [(v, y, u) for u, y, v in points], PLAIN, rgb)


def framed(p: Part, x0, x1, y0, y1, z, t=0.0032):
    """A frame round an opening in a wall looking to +Z."""
    for a, b, c, d in ((x0 - t, x0, y0 - t, y1 + t), (x1, x1 + t, y0 - t, y1 + t), (x0, x1, y1, y1 + t), (x0, x1, y0 - t, y0)):
        p.box(a, b, c, d, z - 0.002, z + 0.0048, PLAIN, shade(p.random.choice(TRIM), 0.92))


def shack(name, seed=71):
    """The site hut: pale boarded walls, stained at the foot, under a roof of seamed steel sheets, some of them rusting;
    a steel door, a framed window with a hood, a stove pipe, drums and a cable reel."""
    p = Part(name, seed)
    hx, hz, wall, rise = 0.052, 0.041, 0.072, 0.022

    def gable(z_or_x):
        return wall + rise * (1 - abs(z_or_x) / hx)

    p.hull([(x, y, z) for z in (-hz, hz) for x, y in ((-hx, FOOT), (hx, FOOT), (-hx, wall), (hx, wall), (0.0, wall + rise))], PLAIN, BOARDS[3])
    worn(p, p.box(-hx - 0.004, hx + 0.004, DEEP, 0.005, -hz - 0.004, hz + 0.004, PLAIN, CONCRETE[1], bevel=0.001), CONCRETE[1:2], 0.05)
    # The gable wall looks to the front, with the door and a window; boards run round it.
    door, pane = (-0.034, -0.009, 0.006, 0.055), (0.009, 0.036, 0.033, 0.054)
    cladding(p, -hx, hx, 0.0, gable, hz, "x", 10)
    cladding(p, -hz, hz, 0.0, lambda _: wall, hx, "z", 8)
    cladding(p, -hz, hz, 0.0, lambda _: wall, -hx, "z", 8)
    z = hz + 0.0026
    p.box(door[0], door[1], door[2], door[3], z - 0.002, z + 0.0012, PLAIN, srgb(0x6F8A90))
    for y0, y1 in ((0.01, 0.027), (0.031, 0.051)):  # its two pressed panels
        p.box(door[0] + 0.004, door[1] - 0.004, y0, y1, z, z + 0.0022, PLAIN, shade(srgb(0x7E999E), p.random.uniform(0.95, 1.05)))
    p.box(door[1] - 0.0045, door[1] - 0.002, 0.028, 0.0315, z, z + 0.005, PLAIN, GATE[1])
    framed(p, *door, z)
    p.box(pane[0], pane[1], pane[2], pane[3], z - 0.002, z + 0.001, PLAIN, GLASS)
    framed(p, *pane, z)
    p.box((pane[0] + pane[1]) / 2 - 0.001, (pane[0] + pane[1]) / 2 + 0.001, pane[2], pane[3], z, z + 0.0026, PLAIN, TRIM[0])
    p.hull([(x, y, zz) for x in (pane[0] - 0.005, pane[1] + 0.005) for y, zz in ((0.0585, z), (0.0605, z), (0.0555, z + 0.011), (0.057, z + 0.011))], PLAIN, SHEETS[1])
    worn(p, p.box(-0.038, -0.005, FOOT, 0.006, hz, hz + 0.022, PLAIN, CONCRETE[0], bevel=0.001), CONCRETE[1:], 0.05)  # the step
    p.box(hx + 0.001, hx + 0.004, 0.036, 0.055, -0.016, 0.012, PLAIN, GLASS)  # a side window and its frame
    for a, b, c, d in ((0.033, 0.036, -0.019, 0.015), (0.055, 0.058, -0.019, 0.015), (0.036, 0.055, -0.019, -0.016), (0.036, 0.055, 0.012, 0.015)):
        p.box(hx, hx + 0.0055, a, b, c, d, PLAIN, TRIM[1])
    for sx in (-1, 1):
        for sz in (-1, 1):
            worn(p, p.box(sx * hx - 0.0045, sx * hx + 0.0045, FOOT, wall, sz * hz - 0.0045, sz * hz + 0.0045, PLAIN, TRIM[0]), TRIM)
        over, sheets, rows = 0.013, 7, 2
        low, top = (hx + over, wall - over * rise / hx + 0.004), (0.0, wall + rise + 0.004)
        for row in range(rows):
            u0, u1 = row / rows, (row + 1) / rows + (0.06 if row == 0 else 0.0)
            (x0, y0), (x1, y1) = ((low[0] + (top[0] - low[0]) * u, low[1] + (top[1] - low[1]) * u) for u in (u0, u1))
            lift = 0.0022 if row else 0.0
            for k in range(sheets):
                z0 = -hz - over + k * 2 * (hz + over) / sheets
                z1 = z0 + 2 * (hz + over) / sheets + 0.0004
                rust = p.random.random() < 0.15
                tone = shade(p.random.choice(RUSTED if rust else SHEETS), p.random.uniform(0.92, 1.08))
                p.hull([(sx * x, y + t + lift, zz) for x, y in ((x0, y0), (x1, y1)) for zz in (z0, z1) for t in (0.0, 0.0045)], PLAIN, tone)
                p.beam((sx * x0, y0 + lift + 0.005, z0), (sx * x1, y1 + lift + 0.005, z0), 0.0034, PLAIN, shade(tone, 1.12))  # its raised seam
        p.beam((sx * (hx + over), low[1] - 0.001, -hz - over), (sx * (hx + over), low[1] - 0.003, hz + over), 0.0045, PLAIN, TRIM[1])  # gutter
        p.beam((sx * (hx + 0.008), low[1], hz - 0.004), (sx * (hx + 0.006), 0.004, hz - 0.004), 0.0038, PLAIN, TRIM[1])
        p.beam((sx * (hx + over), low[1] + 0.001, hz + over), (0.0, top[1] + 0.001, hz + over), 0.004, PLAIN, TRIM[0], t2=0.008)  # bargeboards
    for k in range(4):
        a = -hz - over + k * (hz + over) / 2
        p.hull([(x, wall + rise + y, zz) for zz in (a, a + (hz + over) / 2 - 0.0008) for x, y in ((-0.008, 0.005), (0.008, 0.005), (0.0, 0.0125))], PLAIN,
               shade(p.random.choice(SHEETS), 0.95))
    p.drum(0.026, -0.016, 0.0052, 0.0052, wall, wall + 0.04, PLAIN, STEEL[1], n=9)  # the stove pipe under its cap
    p.drum(0.026, -0.016, 0.0095, 0.002, wall + 0.042, wall + 0.049, PLAIN, RUSTED[1], n=9)
    p.drum(0.026, -0.016, 0.0085, 0.0085, wall + 0.013, wall + 0.016, PLAIN, GATE[0], n=9)
    for x, zz, tone in ((hx + 0.02, 0.026, 0x6A8AA0), (hx + 0.018, 0.0, 0xA8724A)):  # drums
        for y0, y1, r in ((-0.03, 0.016, 0.0112), (0.016, 0.018, 0.0118), (0.018, 0.033, 0.0112)):
            p.drum(x, zz, r, r, y0, y1, PLAIN, shade(srgb(tone), p.random.uniform(0.88, 1.06)), n=10)
        p.drum(x, zz, 0.0095, 0.0095, 0.033, 0.0335, PLAIN, shade(srgb(tone), 0.7), n=12)
    return p


def generator(name, seed=73):
    """The generator in its steel cabinet: seamed panels, louvres, a warning stripe, an exhaust, and the cable to the hut."""
    p = Part(name, seed)
    w, d, y0, y1 = 0.042, 0.022, 0.008, 0.045
    for z in (-0.015, 0.015):  # skids
        p.box(-w - 0.004, w + 0.004, -0.04, y0, z - 0.004, z + 0.004, PLAIN, GATE[1])
    p.box(-w, w, y0, y1, -d, d, PLAIN, shade(CABINET[1], 0.7))
    for k in range(3):
        a, b = -w + k * 2 * w / 3 + 0.0008, -w + (k + 1) * 2 * w / 3 - 0.0008
        for side in (-1, 1):
            p.box(a, b, y0 + 0.007, y1 - 0.003, side * (d + 0.0014) - 0.0014, side * (d + 0.0014) + 0.0014, PLAIN,
                  shade(p.random.choice(CABINET), p.random.uniform(0.94, 1.06)), bevel=0.0006)
        if k != 1:
            for j in range(5):
                y = y0 + 0.013 + j * 0.0042
                p.box(a + 0.004, b - 0.004, y, y + 0.0018, d + 0.0026, d + 0.0042, PLAIN, shade(CABINET[1], 0.55))
        else:
            p.box(a + 0.005, b - 0.005, y0 + 0.018, y0 + 0.028, d + 0.0026, d + 0.004, PLAIN, srgb(0xD9B048))
            p.box(a + 0.008, b - 0.008, y0 + 0.021, y0 + 0.025, d + 0.0038, d + 0.0046, PLAIN, srgb(0x33322E))
    for side in (-1, 1):
        p.box(side * (w + 0.0014) - 0.0014, side * (w + 0.0014) + 0.0014, y0 + 0.004, y1 - 0.003, -d + 0.002, d - 0.002, PLAIN, shade(CABINET[0], 0.97), bevel=0.0006)
    for k in range(8):  # the warning stripe round its foot
        a = -w + k * 2 * w / 8
        p.box(a, a + 2 * w / 8, y0, y0 + 0.006, d - 0.001, d + 0.003, PLAIN, srgb(0xD9B048) if k % 2 else srgb(0x4A463E))
    worn(p, p.box(-w - 0.003, w + 0.003, y1, y1 + 0.0035, -d - 0.004, d + 0.004, PLAIN, CABINET[2], bevel=0.001), CABINET[2:], 0.03)
    p.box(-w + 0.012, -w + 0.032, y1 + 0.003, y1 + 0.008, -0.01, 0.01, PLAIN, shade(CABINET[0], 0.8), bevel=0.001)
    p.drum(w - 0.012, -0.008, 0.0038, 0.0038, y1, y1 + 0.02, PLAIN, RUSTED[0], n=8)
    p.beam((w - 0.012, y1 + 0.019, -0.008), (w - 0.003, y1 + 0.024, -0.008), 0.006, PLAIN, RUSTED[1])
    way = ((w, 0.02, 0.0), (w + 0.012, 0.006, 0.004), (w + 0.024, 0.004, 0.012), (w + 0.036, 0.008, 0.016))
    for a, b in zip(way, way[1:]):
        p.beam(a, b, 0.0036, PLAIN, srgb(0x3C3A38))
    return p


def modern_mine():
    x, z, yaw = 0.17, 0.37, 0.08
    loose = [(-0.17, 0.1, 0.02), (0.185, 0.085, 0.026), (0.155, 0.1, 0.013), (-0.135, 0.112, 0.012), (-0.215, 0.066, 0.018), (0.235, 0.055, 0.02)]
    chips = [(-0.18, 0.08, 0.05), (0.18, 0.085, 0.045), (0.25, 0.04, 0.04)]
    rock = ledges("bank")
    lying = boulders("bank_boulders", loose, seed=9, tone=0xA38A6C, foot=0x6F5438)
    broken = scree("bank_scree", chips, GRAVEL + EARTH, 8, 20, size=0.007)
    return [
        at(rock, x, z, yaw),
        at(lying, x, z, yaw),
        at(broken, x, z, yaw),
        at(threshold("bank_sill", 0.068, 4), x, z, yaw),
        at(drive("drive"), x, z, yaw, seat=2 * PORTAL),
        at(floodlights("floodlights"), 0.63, 0.5, -0.25, seat=0.03),
        at(shack("shack"), -0.28, 0.67, 0.3, seat=0.05),
        at(generator("generator"), -0.49, 0.55, 0.3, seat=0.03),
        at(heap("bank_ore", 0.08, 0.064, EARTH, LUMPS, ORES, lumps=70, strays=16, size=0.0175, seed=12, corners=12, rough=0.13, bare=0.5), 0.4, 0.72),
    ]
