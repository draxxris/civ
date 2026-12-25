"""The scout mech: a blue saucer crowned by a ring aerial, riding a stacked round hull on four long folded legs that end
in split claws."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, flat, joint, lathe, piston, plate,  # noqa: E402
                       rod, shift, skin, slab, shipkit, torus, unit, v3, write)
from kit_tanks import curved  # noqa: E402
from panel_plates import hold  # noqa: E402

TAU = math.tau
shipkit.CELLS["paint"] = (*shipkit.CELLS["paint"][:2], (232, 232, 224), "metal")
shipkit.CELLS["light"] = (*shipkit.CELLS["light"][:2], (194, 198, 196), "metal")
hold("scout_mech", (.979, 1.052, .723))  # the built model's extents: the mech's rivets
ship = Ship()


def polar(a, r, y):
    """a from the front (+Z) towards +X."""
    return V(math.sin(a) * r, y, math.cos(a) * r)


# ---------------------------------------------------------------------- the saucer
ship.part("turret_1", pivot=(0, .60, 0))
lathe(ship, "gun", (0, 0, 0), Y, [(.585, .105), (.600, .170), (.618, .232)], 24, shades=[.4, .7, .8],
      caps=(False, False))
# the white rim in two courses, a dark groove between it and the deck
lathe(ship, "light", (0, 0, 0), Y, [(.615, .232), (.624, .258), (.650, .262), (.658, .250)], 28,
      shades=[.4, 1, 1, .4], caps=(False, False))
lathe(ship, "dark", (0, 0, 0), Y, [(.656, .248), (.674, .248)], 24, shades=[.5, .5], caps=(False, False))
for i in range(10):
    a = TAU * i / 10
    decal(ship, "iron", polar(a + .31, .262, .637), polar(a + .31, 1, 0), Y, .050, .006, .003)


def deck(a, r):
    y = float(np.interp(r, [.105, .268], [.740, .684]))  # one cone, so rivets and hatches lie on it
    return polar(a, r, y)


for i in range(8):
    a0, a1 = TAU * i / 8 - TAU / 16, TAU * i / 8 + TAU / 16
    curved(ship, "blue", deck, (a0, a1), (.105, .268), (0, .55, 0), nu=3, nv=3, width=.012, rivets=.18, rivet=.0048)
lathe(ship, "gun", (0, 0, 0), Y, [(.668, .248), (.678, .268)], 24, shades=[.4, .8], caps=(False, False))
# hatches and clamps on the deck
for a, cell in ((-.75, "yellow"), (.75, "yellow"), (math.pi - .45, "orange"), (math.pi + .45, "orange")):
    p = deck(a, .205)
    n = unit(polar(a, .30, 1))
    decal(ship, cell, p, n, polar(a, 1, 0), .062, .045, .016)
    decal(ship, "gun", p + n * .016, n, polar(a, 1, 0), .038, .022, .006)
# the two big orange pods on the flanks and two small ones fore and aft
for s in (1, -1):
    c = V(s * .262, .682, -.010)
    slab(ship, "orange", c, (.070, .078, .125), roll=s * -.18, width=.010, ch=.3)
    slab(ship, "yellow", c + V(s * .006, .036, 0), (.056, .016, .085), roll=s * -.18, width=.005, ch=0)
    slab(ship, "gun", c + V(s * .040, -.006, 0), (.016, .040, .070), width=.004, ch=0)
slab(ship, "yellow", (0, .678, .265), (.085, .040, .040), width=.006)
decal(ship, "dark", (0, .680, .286), Z, Y, .050, .018, .005)
decal(ship, "yellow", deck(math.pi, .225) + V(0, .006, 0), Y, Z, .080, .050, .012)

# the stepped crown and the ring aerial
lathe(ship, "light", (0, 0, 0), Y, [(.725, .122), (.742, .120), (.752, .104)], 20, shades=[.35, 1, .5])
lathe(ship, "yellow", (0, 0, 0), Y, [(.750, .098), (.762, .096), (.768, .082)], 20, shades=[.4, 1, .5])
lathe(ship, "paint", (0, 0, 0), Y, [(.766, .076), (.786, .072), (.796, .056)], 20, shades=[.4, 1, .6])
for k in range(4):
    a = TAU * k / 4 + TAU / 8
    decal(ship, "yellow", polar(a, .116, .740), polar(a, .5, 1), polar(a, 1, 0), .050, .034, .010)
lathe(ship, "gun", (0, 0, 0), Y, [(.792, .040), (.800, .030), (.826, .030), (.832, .044)], 20,
      shades=[.5, .8, .8, .5])
lathe(ship, "gun", (0, 0, 0), Y, [(.794, .050), (.804, .048)], 20, shades=[.4, .8])
torus(ship, "paint", (0, .866, 0), Y, .084, .014, 24, 7)
torus(ship, "light", (0, .852, 0), Y, .084, .007, 24, 4)
slab(ship, "paint", (0, .868, 0), (.062, .060, .062), width=.006)
lathe(ship, "yellow", (0, 0, 0), Y, [(.896, .028), (.908, .026), (.914, .012)], 20, shades=[.5, 1, .9])
decal(ship, "orange", (0, .866, .0315), Z, Y, .040, .036, .004)
disc(ship, "dark", (0, .866, .037), Z, .014, 14)
decal(ship, "iron", (-.0315, .866, 0), (-1, 0, 0), Y, .040, .032, .004)
for k in range(3):
    a = TAU * k / 3 + TAU / 6
    rod(ship, "steel", polar(a, .028, .862), polar(a, .082, .866), .0075, 8)
rod(ship, "gun", (-.075, .870, -.066), (-.092, .985, -.080), .0062, 8)
disc(ship, "steel", (-.092, .984, -.080), (-.15, 1, -.1), .011, 8)
rod(ship, "orange", (-.079, .898, -.069), (-.081, .918, -.071), .011, 10)

shift(ship, ["turret_1"], (0, .062, 0))

# ---------------------------------------------------------------------- the hull under it
ship.part("torso", pivot=(0, .42, 0))
lathe(ship, "gun", (0, 0, 0), Y, [(.385, .040), (.395, .075), (.420, .082), (.436, .060), (.455, .082),
                                  (.640, .082), (.662, .120)], 24, shades=[.5, .9, 1, .35, .6, .8, .5])


def plates(count, y0, y1, r0, r1, cell, offset=0.0, gap=.04, rivets=0.0):
    """A course of flat armour plates round the hull."""
    for i in range(count):
        a0, a1 = TAU * (i - .5 + gap) / count + offset, TAU * (i + .5 - gap) / count + offset
        q = [polar(a0, r0, y0), polar(a1, r0, y0), polar(a1, r1, y1), polar(a0, r1, y1)]
        out = polar((a0 + a1) / 2, 1, 0)
        plate(ship, cell, q, out, width=.008, lift=.004, rivets=rivets, rivet=.0046, edge=.22)
        for e0, e1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
            inner = [p - out * .016 for p in (q[e0], q[e1])]
            flat(ship, "gun", [q[e0], q[e1], inner[1], inner[0]], (q[e0] + q[e1]) / 2 - sum(q) / 4, shade=.6)


plates(8, .605, .660, .110, .150, "paint", TAU / 16)
plates(8, .555, .603, .130, .112, "paint")
plates(8, .500, .556, .134, .116, "light", TAU / 16)
plates(6, .448, .496, .092, .122, "paint")
plates(8, .398, .430, .086, .092, "light", TAU / 16, rivets=0)
for y, r in ((.552, .128), (.498, .126), (.438, .088)):
    torus(ship, "yellow", (0, y, 0), Y, r, .0065, 16, 4)
for k in range(6):
    a = TAU * k / 6
    d = polar(a, 1, 0)
    disc(ship, "orange" if k % 2 == 0 else "steel", polar(a, .116, .578), d + Y * -.6, .012, 8)
# the front emitter
barrel(ship, (0, .470, .098), (0, -.15, 1), [("yellow", 0, .030, .028), ("iron", .028, .044, .022)], 12)
disc(ship, "glow", (0, .4634, .1420), (0, -.15, 1), .017, 14)
ship.marker("muzzle_1", (0, .4633, .146))

# ---------------------------------------------------------------------- the legs
# (name, angle from the front, knee reach, foot reach)
for name, a, knee_r, foot_r in (("f", 0.06, .235, .335), ("l", 1.62, .315, .475), ("b", math.pi, .250, .360),
                                ("r", -1.62, .315, .475)):
    out = polar(a, 1, 0)
    across = V(out[2], 0, -out[0])
    hip = out * .122 + V(0, .475, 0)
    low = out * .200 + V(0, .382, 0)
    knee = out * knee_r + V(0, .492, 0)
    ankle = out * (foot_r - .040) + V(0, .140, 0)
    tip = out * foot_r + V(0, 0, 0)
    ship.part(f"leg_{name}", pivot=hip)
    joint(ship, hip, across, .040, .034, body="light", rim="gun", hub="steel")
    chunk(ship, "light", hip + V(0, -.008, 0), low, (.020, .022), (.018, .018), side=across, width=.006)
    piston(ship, hip + V(0, -.050, 0) - out * .012, low + out * .006 + V(0, .006, 0), .016, sides=10)
    joint(ship, low, across, .036, .032, body="gun", rim="paint", hub="orange")
    for side in (1, -1):
        off = across * side * .022
        chunk(ship, "paint", low + off, knee + off, (.008, .022), (.008, .022), side=across, width=.005)
    ship.part(f"shin_{name}", pivot=knee)
    joint(ship, knee, across, .046, .040, body="light", rim="gun", hub="orange")
    d = unit(ankle - knee)
    barrel(ship, knee + d * .025, d, [("paint", 0, .110, .030, .029), ("yellow", .050, .070, .034),
                                      ("light", .108, float(np.linalg.norm(ankle - knee)) - .050, .027, .023)], 10)
    for side in (1,):
        rod(ship, "steel", knee + across * side * .022 + d * .02, knee + across * side * .020 + d * .10, .0065, 6)
    ship.part(f"foot_{name}", pivot=ankle)
    joint(ship, ankle, across, .034, .034, body="light", rim="gun", hub="steel")
    disc(ship, "orange", ankle + across * .036, across, .012, 10)
    # the split claw: two tapering tines with dark points
    down = tip - ankle
    for side in (1, -1):
        off = across * side * .017
        mid = ankle + down * .62 + off + out * .010
        chunk(ship, "light", ankle + off + down * .08, mid, (.009, .030), (.008, .019), side=across, width=.005)
        base = [mid - across * .008 - out * .019, mid + across * .008 - out * .019,
                mid + across * .008 + out * .019, mid - across * .008 + out * .019]
        end = tip + off * .5
        centre = (sum(base) + end) / 5
        for i in range(4):
            tri = [base[i], base[(i + 1) % 4], end]
            flat(ship, "iron", tri, sum(tri) / 3 - centre, shade=[1, 1, .7])
    rod(ship, "gun", ankle + across * -.022 + down * .30, ankle + across * .022 + down * .30, .008, 8)

parents = {"turret_1": "torso"}
for n in "flbr":
    parents.update({f"leg_{n}": "torso", f"shin_{n}": f"leg_{n}", f"foot_{n}": f"shin_{n}"})
write(ship, "scout_mech", parents)
