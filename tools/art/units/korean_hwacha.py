"""The hwacha: a two-wheeled handcart carrying an upright honeycomb of launch tubes in a blue frame, with a few big
fire arrows through it, their fletching out over the pull shafts and their heads out the far side."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_siege import (Ship, V, X, Y, Z, band, disc, face, flat, lashing, lathe, plate, pole, rope_line,  # noqa: E402
                       shipkit, stud, timber, torus, unit, v3, wheel, write)

TAU = math.tau
shipkit.CELLS["brown"] = (*shipkit.CELLS["brown"][:2], (168, 98, 48), "grain")
shipkit.CELLS["amber"] = (*shipkit.CELLS["amber"][:2], (206, 136, 62), "grain")
ship = Ship()

# ---------------------------------------------------------------------- the cart
ship.part("hull", pivot=(0, 0, 0))
AXLE_Y = .212
for s in (1, -1):
    # the pull shafts: from under the deck down to the ground behind
    front, back = V(s * .165, .318, .120), V(s * .205, .040, -.760)
    timber(ship, "brown", front, back, .052, .060)
    d = unit(back - front)
    for t in (.34,):
        p = front + (back - front) * t
        timber(ship, "blue", p - d * .040, p + d * .040, .060, .068, ends="blue")
        for o in (-.022, .022):
            stud(ship, p + d * o + V(0, .038, 0), Y, .008, "steel")
    # eyes holding the handle bar
    p = front + (back - front) * .955
    torus(ship, "gun", p + V(0, .036, 0), X, .028, .009, 10, 5)
pole(ship, "amber", (-.285, .082, -.718), (.285, .082, -.718), .021, sides=10)
pole(ship, "amber", (-.270, .158, -.470), (.270, .158, -.470), .018, sides=8)

# the body between the wheels, in planks
for y in (.200, .262):
    for s in (1, -1):
        timber(ship, "brown", (s * .160, y, -.135), (s * .160, y, .175), .028, .060, ends="amber")
    for z in (-.135, .175):
        timber(ship, "brown", (-.150, y, z), (.150, y, z), .026, .060)
for s in (1, -1):
    for z in (-.142, .182):
        timber(ship, "amber", (s * .165, .168, z), (s * .165, .345, z), .034, .034, up=(0, 0, 1))
        timber(ship, "blue", (s * .166, .186, z), (s * .166, .226, z), .040, .040, up=(0, 0, 1), ends="blue")
# the deck
for x in (-.180, -.090, .000, .090, .180):
    timber(ship, "amber", (x, .366, -.125), (x, .366, .345), .086, .036)
for z in (-.130, .300):
    timber(ship, "brown", (-.270, .340, z), (.270, .340, z), .048, .040)
for s in (1, -1):
    for z in (.040, .300):
        timber(ship, "blue", (s * .228, .366, z - .032), (s * .228, .366, z + .032), .020, .048, ends="blue")
        stud(ship, V(s * .228, .391, z), Y, .009, "steel")
pole(ship, "brown", (-.338, AXLE_Y, .020), (.338, AXLE_Y, .020), .024, sides=10)
timber(ship, "brown", (-.150, AXLE_Y + .028, .020), (.150, AXLE_Y + .028, .020), .070, .034)
for s, name in ((1, "wheel_l"), (-1, "wheel_r")):
    ship.part(name, pivot=(s * .305, AXLE_Y, .020))
    wheel(ship, (s * .305, AXLE_Y, .020), AXLE_Y, .058, s, spokes=12, sides=24, shoes=0)
    # an iron tyre
    lathe(ship, "gun", (s * .305, AXLE_Y, .020), X, [(-.031, AXLE_Y * .945), (-.027, AXLE_Y), (.027, AXLE_Y),
                                                   (.031, AXLE_Y * .945)], 26, shades=[.4, 1, 1, .4],
          caps=(False, False))
    ship.part("hull")

# ---------------------------------------------------------------------- the holder, standing across the cart
TILT = math.radians(13)            # the arrows' climb, which the board stands square to
AIM = V(0, math.sin(TILT), math.cos(TILT))
UP = V(0, math.cos(TILT), -math.sin(TILT))
FOOT = V(0, .392, -.020)
HW, HH, HD = .268, .300, .058      # half width, height and half depth
ship.part("turret_1", pivot=FOOT)


def at(x, h, d=0.0):
    """x across, h up the board, d along the arrows."""
    return FOOT + X * x + UP * h + AIM * d


def beam(cell, a, b, w, h, up=None, ends=None):
    timber(ship, cell, at(*a), at(*b), w, h, up=AIM if up is None else up, ends=ends or cell)


# the blue frame, in four boards
beam("blue", (-HW, .030), (HW, .030), .060, 2 * HD)
beam("blue", (-HW, HH - .028), (HW, HH - .028), .056, 2 * HD)
for s in (1, -1):
    beam("blue", (s * (HW - .027), .060), (s * (HW - .027), HH - .056), .054, 2 * HD)
    # brass corners on both faces
    for h, dh in ((.012, 1), (HH - .012, -1)):
        for d in (-HD - .004, HD + .004):
            x = s * (HW - .006)
            timber(ship, "yellow", at(x, h, d), at(x - s * .070, h, d), .010, .024, up=UP, ends="yellow")
            timber(ship, "yellow", at(x, h + dh * .012, d), at(x, h + dh * .068, d), .024, .010, up=AIM,
                   ends="yellow")
    # the posts at each side, lashed
    beam("amber", (s * (HW + .018), -.030), (s * (HW + .018), HH + .060), .036, .074, up=AIM, ends="amber")
    lashing(ship, at(s * (HW + .018), .050), UP, .034, 3, .008, 8, 3)
    stud(ship, at(s * (HW + .037), HH - .040), X * s, .011, "steel")
# the red rail over the top, held by brass straps
beam("brown", (-HW - .030, HH + .022), (HW + .030, HH + .022), .044, .040, up=UP, ends="amber")
beam("orange", (-HW * .55, HH + .046), (HW * .55, HH + .046), .050, .012, up=UP)
for s in (1, -1):
    x = s * HW * .66
    timber(ship, "yellow", at(x, HH + .047, -.060), at(x, HH + .047, .060), .048, .014, up=UP, ends="yellow")
    for d in (-.040, .040):
        stud(ship, at(x, HH + .056, d), UP, .010, "steel")
# the honeycomb: a dark core with a ring of bamboo round each tube on both faces
IN_W, IN_0, IN_1 = HW - .054, .060, HH - .056
for d, n in ((-HD * .62, -AIM), (HD * .62, AIM)):
    flat(ship, "dark", [at(-IN_W, IN_0, d), at(IN_W, IN_0, d), at(IN_W, IN_1, d), at(-IN_W, IN_1, d)], n)
ROWS, COLS = 4, 9
for d, out in ((-HD * .62, -AIM), (HD * .62, AIM)):
    for r in range(ROWS):
        n = COLS - r % 2
        for c in range(n):
            x = (c - (n - 1) / 2) * (2 * IN_W / COLS)
            h = IN_0 + (r + .5) * (IN_1 - IN_0) / ROWS
            lathe(ship, "tan", at(x, h, d), out, [(0, .0235), (.015, .0225), (.015, .0150), (.002, .0135)], 8,
                  shades=[.45, 1, .75, .25], caps=(False, False))

# ---------------------------------------------------------------------- the arrows, few and big
ship.part("arrows", pivot=at(0, (IN_0 + IN_1) / 2))
# (across, up) of each arrow where it passes through the board: rows of 4, 3 and 4
PLACES = ([(x, .210) for x in (-.165, -.058, .052, .162)] + [(x, .150) for x in (-.112, .000, .112)]
          + [(x, .092) for x in (-.165, -.058, .052, .162)])
LENGTH_BACK, LENGTH_FRONT = .640, .235
heads = []
for i, (x, h) in enumerate(PLACES):
    back = LENGTH_BACK + (-.028, .012, -.004)[i % 3]
    tail, tip = at(x, h, -back), at(x, h, LENGTH_FRONT)
    pole(ship, "brown", tail, at(x, h, LENGTH_FRONT - .030), .0115, sides=7)
    # head: a socket, then a broad four-faced point
    neck = at(x, h, LENGTH_FRONT - .040)
    lathe(ship, "gun", neck, AIM, [(0, .016), (.020, .018), (.024, .012)], 7, shades=[.45, 1, .5],
          caps=(False, False))
    shoulder = at(x, h, LENGTH_FRONT - .002)
    point = at(x, h, LENGTH_FRONT + .070)
    ring = [shoulder + X * .030, shoulder + UP * .014, shoulder - X * .030, shoulder - UP * .014]
    for k in range(4):
        a, b = ring[k], ring[(k + 1) % 4]
        for end, shade in ((point, [.8, .8, 1.0]), (neck + AIM * .020, [.6, .6, .5])):
            tri = [a, b, end]
            flat(ship, "steel", tri, (a + b) / 2 - shoulder, shade=shade)
    # fletching: three broad feathers, then the nock
    for k in range(3):
        a = TAU * k / 3 + math.pi / 2
        r = X * math.cos(a) + UP * math.sin(a)
        outline = [(.020, .009), (.055, .046), (.165, .040), (.200, .009)]
        pts = [tail + AIM * along + r * off for along, off in outline]
        side = unit(X * -math.sin(a) + UP * math.cos(a))
        for n in (side, -side):
            q = [p + n * .0018 for p in pts]
            flat(ship, "cream", q, n, shade=[.62, 1.0, 1.0, .62])
        rope_line(ship, pts[0] + r * .001, pts[3], .0030, "tan", 4)
    for along in (.014, .204):
        lathe(ship, "tan", tail + AIM * along, AIM, [(0, .0155), (.014, .0155)], 7, caps=(False, False))
    lathe(ship, "gun", tail, -AIM, [(0, .014), (.020, .013), (.026, .006)], 7, shades=[.6, 1, .6])
    heads.append(point)
ship.part("turret_1")
for i, (x, h) in enumerate(PLACES, 1):
    ship.marker(f"muzzle_{i}", at(x, h, HD + .010))

write(ship, "korean_hwacha", {"arrows": "turret_1"})
