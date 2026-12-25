"""The dreadnought: a four-legged walker, legs on the diagonals bent high at the knee, carrying a faceted drum hull with a
radiator box behind and an owner-colour gun house with two long barrels."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, across_p, barrel, block, bolt, bolts, box, cyl, lathe, plate, round_bar, shell, split, stud, torus, flat, gun, loft, mirrored, octagon, on_quad, panel,  # noqa: E402
                       ring_at, unit, write)
from panel_plates import hold  # noqa: E402

TAU = math.tau
hold("dreadnought", (1.151, 1.105, 1.480), seams=True)  # the built model's extents: the mech's rivets and no heavier seams
ship = Ship()


def beam(cell, a, b, w0, t0, w1=None, t1=None, bevel=.3, rivets=0, plated=True):
    """A chamfered limb from a to b: w across the leg's plane, t within it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    side = unit(np.cross(V(0, 1, 0), d))
    up = np.cross(d, side)
    w1, t1 = w0 if w1 is None else w1, t0 if t1 is None else t1
    rings = []
    for p, w, t in ((a, w0, t0), (b, w1, t1)):
        u, v = w / 2, t / 2
        rings.append([p + side * x + up * y for x, y in
                      ((-u, -v * (1 - bevel)), (-u * (1 - bevel), -v), (u * (1 - bevel), -v), (u, -v * (1 - bevel)),
                       (u, v * (1 - bevel)), (u * (1 - bevel), v), (-u * (1 - bevel), v), (-u, v * (1 - bevel)))])
    loft(ship, cell, rings, top=True, bottom=True, shade=.4)
    if cell == "light" and plated:
        # the four broad faces are each an armour plate
        centre = (a + b) / 2
        for i in (1, 3, 5, 7):
            q = [rings[0][i], rings[0][(i + 1) % 8], rings[1][(i + 1) % 8], rings[1][i]]
            plate(ship, cell, q, sum(q) / 4 - centre, width=.008, lift=.0025, seam=.003, rivets=rivets, rivet=.0072)
    return side, up


def joint(at, axis, r, width, face="light", eye="orange"):
    at, axis = np.asarray(at, float), unit(axis)
    round_bar(ship, face, at - axis * width / 2, at + axis * width / 2, r, 12, caps=(False, False))
    for s in (1, -1):
        p = at + axis * s * width / 2
        # the end face, a dark recess ring and the lit hub, turned in one profile each
        lathe(ship, face, p, axis * s, [(0, r), (.007, r * .86), (.0071, r * .72)], 12, shades=[.4, 1.0, .4],
              caps=(False, False))
        lathe(ship, "gun", p, axis * s, [(.0071, r * .72), (.009, r * .52)], 12, shades=[.4, 1.0])
        lathe(ship, eye, p, axis * s, [(.009, r * .38), (.020, r * .24)], 8, shades=[.4, 1.0])


# ---------------------------------------------------------------------- legs: 1 front left, 2 front right, 3, 4 behind
for n, (sx, sz) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1)), 1):
    out = unit(V(sx, 0, sz))
    across_leg = unit(np.cross(V(0, 1, 0), out))

    def at(r, y, out=out):
        return out * r + V(0, y, 0)

    hip, knee, ankle, foot = at(.190, .340), at(.545, .420), at(.615, .120), at(.630, 0)
    # thigh, shin and foot turn at hip, knee and ankle; the low piston aims at the ankle and its rod back at the belly
    anchor = at(.20, .230)
    for part, pivot in (("shin", knee), ("foot", ankle), ("piston", anchor), ("rod", ankle), ("leg", hip)):
        ship.part(f"{part}_{n}", pivot=pivot)
    # hip block
    beam("light", at(.12, .335), at(.23, .340), .125, .12, plated=False)
    joint(hip + out * .03, across_leg, .048, .150, "gun", "yellow")
    # upper limb, out and a little up to the knee
    beam("light", hip + out * .02, knee, .130, .130, .115, .115, rivets=.30)
    beam("gun", at(.22, .275), at(.49, .365), .040, .035)
    mid = (hip + knee) / 2
    box(ship, "yellow", mid + V(0, .047, 0), (.060, .014, .075), yaw=math.atan2(out[0], out[2]))
    joint(knee, across_leg, .090, .180)
    beam("light", knee + V(0, .030, 0), knee + out * .045 + V(0, .045, 0), .085, .050, plated=False)
    box(ship, "orange", knee + V(0, .078, 0), (.050, .014, .040), yaw=math.atan2(out[0], out[2]))
    # shin: an armoured plate over a dark strut
    ship.part(f"shin_{n}")
    beam("light", knee + out * .022 + V(0, -.035, 0), ankle + out * .020 + V(0, .040, 0), .130, .095, .100, .075, rivets=.30)
    beam("gun", knee - out * .025 + V(0, -.03, 0), ankle - out * .015, .045, .040)
    box(ship, "yellow", (knee + ankle) / 2 + out * .062 + V(0, .03, 0), (.048, .050, .014),
        yaw=math.atan2(out[0], out[2]), pitch=.25)
    # the low piston from the belly to the ankle
    ship.part(f"piston_{n}")
    round_bar(ship, "gun", at(.20, .225), at(.44, .165), .028, 10, caps=(False, False))
    ship.part(f"rod_{n}")
    round_bar(ship, "steel", at(.435, .168), at(.60, .115), .017, 8, caps=(False, False))
    # the rest of the rod, hidden in the cylinder until a bent leg draws it out
    round_bar(ship, "steel", at(.245, .214), at(.437, .1675), .014, 8, caps=(False, False))
    ship.part(f"leg_{n}")
    joint(anchor, across_leg, .036, .090, "gun", "yellow")
    ship.part(f"shin_{n}")
    joint(ankle, across_leg, .052, .140)
    ship.part(f"foot_{n}")
    beam("gun", ankle, foot + V(0, .05, 0), .095, .080)
    # hoses over the knee, a clevis at the ankle, and lit blocks on the limbs
    for off in (-.052, .052):
        path = [at(.21, .315) + across_leg * off, at(.33, .43) + across_leg * off * 1.25,
                at(.47, .50) + across_leg * off * 1.3, knee + out * .085 + V(0, -.01, 0) + across_leg * off,
                at(.62, .245) + across_leg * off]
        # parted at the knee, the lower run starting a little way back up so that a bent knee shows no break
        ship.part(f"leg_{n}")
        ship.tube("iron", path[:4], .011, 5)
        ship.part(f"shin_{n}")
        ship.tube("iron", [path[2] * .3 + path[3] * .7, *path[3:]], .011, 5)
        box(ship, "steel", ankle + across_leg * off * 1.25 + V(0, .006, 0), (.022, .055, .040),
            yaw=math.atan2(out[0], out[2]))
    face = math.atan2(out[0], out[2])
    ship.part(f"leg_{n}")
    for side_ in (1, -1):
        spot = (hip + knee) / 2 + across_leg * side_ * .068
        cyl(ship, "yellow", spot, spot + across_leg * side_ * .016, .036, 4)
        cyl(ship, "gun", spot + across_leg * side_ * .016, spot + across_leg * side_ * .022, .019, 4)
    # a slotted guard down the shin
    ship.part(f"shin_{n}")
    for k in range(2):
        p = knee.copy() * (1 - (.38 + .14 * k)) + ankle * (.38 + .14 * k) + out * .078
        box(ship, "gun", p, (.052, .012, .012), yaw=face)
    # the square foot: a pale sole under an orange pad
    ship.part(f"foot_{n}")
    yaw = math.atan2(out[0], out[2])

    def pad(r, y, foot=foot, yaw=yaw):
        pts = [(x * r, z * r) for x, z in octagon(0, 0, 2, 2, .18)]
        c, s = math.cos(yaw), math.sin(yaw)
        return [V(foot[0] + x * c + z * s, y, foot[2] - x * s + z * c) for x, z in pts]

    loft(ship, "steel", [pad(.112, 0), pad(.112, .014)], bottom=True)
    loft(ship, "orange", [pad(.102, .014), pad(.102, .042), pad(.078, .060)])
    loft(ship, "gun", [pad(.052, .060), pad(.046, .076)])
    ring_pts = pad(.090, .0445)
    for p in ring_pts[::2]:
        stud(ship, p, V(0, 1, 0) + unit(p - foot - V(0, p[1], 0)) * .6, .0085, "light")
    cyl(ship, "steel", foot + out * .088 + V(0, .030, 0), foot + out * .104 + V(0, .030, 0), .016, 6)
ship.part("hull")

# ---------------------------------------------------------------------- the belly
cyl(ship, "gun", (0, .17, 0), (0, .40, 0), .120, 10)
cyl(ship, "light", (0, .14, 0), (0, .20, 0), .085, 8)
for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    box(ship, "light", (sx * .135, .30, sz * .135), (.10, .12, .10))
    cyl(ship, "yellow", (sx * .18, .29, sz * .18), (sx * .20, .29, sz * .20), .034, 8)
    cyl(ship, "gun", (sx * .198, .29, sz * .198), (sx * .208, .29, sz * .208), .016, 6)
cyl(ship, "iron", (0, .385, 0), (0, .41, 0), .235, 14)


# ---------------------------------------------------------------------- the drum hull
def plan(w, l, cz=0.0):
    w, l = w * .95, l * .96
    return [(x, z + cz) for x, z in mirrored([(.16 * w, -l), (w, -.45 * l), (w, .42 * l), (.52 * w, l)])]


rings = [ring_at(plan(.270, .300), .400), ring_at(plan(.345, .370), .455), ring_at(plan(.345, .370), .555),
         ring_at(plan(.285, .310), .610)]
loft(ship, "light", rings, bottom=True, shade=.4)
count = len(rings[0])
for k, cell, rivets in ((0, "light", 0), (1, "paint", .16), (2, "light", 0)):
    for i in range(count):
        j = (i + 1) % count
        q = [rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]]
        plate(ship, cell, q, sum(q) / 4 - V(0, .5, 0), width=.015, lift=.006, seam=.0055, rivets=rivets, rivet=.0068)
plate(ship, "light", rings[3], V(0, 1, 0), width=.012)
walls = [[rings[1][i], rings[1][(i + 1) % count], rings[2][(i + 1) % count], rings[2][i]] for i in range(count)]
for q in walls:
    mid = (q[0] + q[1]) / 2
    outw = V(mid[0], 0, mid[2])
    # orange trim under the wall
    round_bar(ship, "orange", q[0] + unit(outw) * .004, q[1] + unit(outw) * .004, .0085, 6)
# hatch frames: a big one on the bow plate, narrower ones on the sides
front_z = .370
box(ship, "yellow", (0, .505, front_z + .012), (.200, .095, .022))
box(ship, "gun", (0, .505, front_z + .025), (.150, .062, .010))
box(ship, "light", (0, .505, front_z + .034), (.110, .040, .012))
for y in (.492, .516):
    box(ship, "steel", (0, y, front_z + .042), (.095, .008, .006))
for side in (1, -1):
    box(ship, "yellow", (side * .358, .535, -.03), (.020, .050, .135))
    box(ship, "iron", (side * .369, .535, -.03), (.008, .022, .095))
    box(ship, "orange", (side * .354, .458, .09), (.016, .030, .050))

# ---------------------------------------------------------------------- radiator box behind
across(ship, "light", [(-.455, .495), (-.20, .495), (-.20, .715), (-.43, .715), (-.455, .690)], -.185, .185,
       shade=.4)
across_p(ship, "light", [(-.455, .495), (-.20, .495), (-.20, .715), (-.43, .715), (-.455, .690)], -.185, .185,
         width=.012, rivets=.19)
for side in (1, -1):
    box(ship, "gun", (side * .188, .605, -.33), (.008, .130, .170))
    for k in range(4):
        box(ship, "dark", (side * .194, .565 + k * .030, -.33), (.006, .009, .150))
    box(ship, "orange", (side * .185, .610, -.215), (.030, .150, .040))
    box(ship, "orange", (side * .10, .722, -.40), (.075, .016, .040))
box(ship, "paint", (0, .722, -.31), (.20, .016, .13))
for k in range(4):
    box(ship, "gun", (0, .555 + k * .032, -.457), (.27, .010, .008))
box(ship, "yellow", (0, .50, -.45), (.30, .022, .022))

# ---------------------------------------------------------------------- the gun house
cyl(ship, "gun", (0, .60, .01), (0, .625, .01), .235, 16)
ship.part("turret_1", pivot=(0, .625, .01))
base = plan(.262, .265, .01)
top = plan(.190, .205, -.005)
trings = [ring_at(base, .625), ring_at(base, .690), ring_at(top, .775)]
loft(ship, "blue", trings, top=False, shade=.45)
for k in (0, 1):
    for i in range(count):
        j = (i + 1) % count
        q = [trings[k][i], trings[k][j], trings[k + 1][j], trings[k + 1][i]]
        mid = (q[0] + q[1]) / 2
        outw = V(mid[0], 0, mid[2])
        plate(ship, "blue", q, outw + V(0, .02 + k * .1, 0), width=.015, lift=.004, seam=.0055, rivets=.14,
              rivet=.0075)
        if k == 1 and abs(mid[0]) > .2:
            out = unit(np.cross(q[1] - q[0], q[3] - q[0]))
            out = out if np.dot(out, outw) > 0 else -out
            # two raised lockers on each flank, a yellow latch at the foot of each
            for u0, u1 in ((.07, .48), (.52, .93)):
                part = [p + out * .012 for p in split(q, u0, u1, .14, .84)]
                plate(ship, "blue", part, out, width=.011, lift=.006, rivets=.14, rivet=.0065)
                base_mid = (part[0] + part[1]) / 2
                for t in (-.011, .011):
                    along = unit(part[1] - part[0])
                    box(ship, "yellow", base_mid + along * t + out * .014 + V(0, .012, 0), (.012, .022, .028),
                        yaw=math.atan2(out[0], out[2]))


def strip(z0, z1):
    """The part of the roof outline between two stations."""
    poly = [np.array((x, z)) for x, z in top]
    for limit, sign in ((z0, 1), (z1, -1)):
        kept = []
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            da, db = (a[1] - limit) * sign, (b[1] - limit) * sign
            if da >= 0:
                kept.append(a)
            if (da >= 0) != (db >= 0):
                kept.append(a + (b - a) * (da / (da - db)))
        poly = kept
    return [V(x, .776, z) for x, z in poly]


for z0, z1 in ((-.4, -.045), (-.045, .06), (.06, .4)):
    plate(ship, "blue", strip(z0, z1), V(0, 1, 0), width=.014, lift=.004, rivets=.11, rivet=.0068)


def hatch(x, z, yaw):
    """A raised lid with sloping sides on a grey seat, its hinge at the back."""
    c, sn = math.cos(yaw), math.sin(yaw)

    def outline(w, l, y, dz=0.0, lean=0.0):
        pts = octagon(0, 0, w, l, .2)
        return [V(x + px * c + (pz + dz) * sn, y + pz * lean, z - px * sn + (pz + dz) * c) for px, pz in pts]

    loft(ship, "steel", [outline(.122, .112, .779), outline(.112, .102, .790)], shade=.55)
    lid_top = outline(.072, .058, .826, -.006, -.14)
    loft(ship, "yellow", [outline(.098, .088, .789), outline(.094, .084, .806, 0, -.05), lid_top], top=False, shade=.45)
    plate(ship, "yellow", lid_top, V(0, 1, 0), width=.008, lift=.003, seam=.003)
    for off in (-.022, .022):
        back = V(x + off * c - .046 * sn, .805, z - off * sn - .046 * c)
        round_bar(ship, "amber", back - V(c, 0, -sn) * .011, back + V(c, 0, -sn) * .011, .008, 6)
    block(ship, "gun", (x + .024 * sn, .829, z + .024 * c), (.040, .006, .010), yaw=yaw, width=.002, lift=.001)


hatch(0.0, .095, 0.0)
hatch(-.10, -.080, .35)
hatch(.10, -.080, -.35)
for x, z in ((-.07, .015), (.08, .030)):
    block(ship, "gun", (x, .783, z), (.035, .012, .022), yaw=x * 4, width=.004, lift=.001)
lathe(ship, "gun", (.015, .775, -.17), (0, 1, 0), [(0, .026), (.022, .024), (.030, .012), (.075, .009), (.080, .004)], 10)
round_bar(ship, "iron", (.015, .85, -.17), (.015, .97, -.17), .0048, 6)
# the yellow mantlet
block(ship, "yellow", (0, .690, .268), (.245, .110, .055), rivets=.07)
box(ship, "gun", (0, .690, .297), (.035, .080, .012))
for x in (-.108, .108):
    for y in (.650, .730):
        bolt(ship, (x, y, .296), (0, 0, 1), .008)

barrels = {}
for k, side in ((1, 1), (2, -1)):
    root = V(side * .066, .688, .29)
    ship.part(f"barrel_{k}", pivot=root)
    aim = unit(V(0, .21, 1))
    # the ribbed sleeve at the root, turned in one profile
    ribs, tones = [(0, .046)], [.4]
    for a in (.008, .040, .072):
        ribs += [(a, .046), (a + .004, .058), (a + .014, .058), (a + .018, .046)]
        tones += [.3, 1.0, 1.0, .3]
    lathe(ship, "gun", root, aim, ribs, 12, shades=tones, caps=(False, False))
    tip = barrel(ship, root, (0, .21, 1), [("white", .095, .175, .042), ("steel", .175, .190, .046),
                                           ("gun", .188, .515, .031), ("iron", .505, .560, .040)],
                 sides=16, bore=.022, chamfer=.004)
    for s_ in (.116, .150):
        for a_ in (.9, -.9):
            off = V(math.sin(a_), math.cos(a_) * .98, -math.cos(a_) * .2)
            stud(ship, root + aim * s_ + unit(off) * .042, off, .007, "steel")
    ship.marker(f"muzzle_{k}", tip)

# the body rides high enough to show the legs under it
LIFT = V(0, .135, 0)
GROW = 1.07  # the body is broad over its legs
for part, surfaces in ship.parts.items():
    if part.startswith(("leg_", "shin_", "foot_", "piston_", "rod_")):
        continue
    for store in surfaces.values():
        store[0] = [p * (GROW, 1, GROW) + LIFT for p in store[0]]
    if part in ship.pivots:
        ship.pivots[part] = ship.pivots[part] * (GROW, 1, GROW) + LIFT
    ship.markers[part] = [(name, at * (GROW, 1, GROW) + LIFT) for name, at in ship.markers.get(part, [])]

parents = {"barrel_1": "turret_1", "barrel_2": "turret_1"}
for n in range(1, 5):
    parents.update({f"shin_{n}": f"leg_{n}", f"foot_{n}": f"shin_{n}", f"piston_{n}": f"leg_{n}", f"rod_{n}": f"shin_{n}"})
write(ship, "dreadnought", parents)
