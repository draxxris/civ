"""The assault droid: a fat single wheel under a leaning faceted body with a blue back and breast, a camera head, and two
jointed arms carrying long blades raised forward, tips up."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, drum, flat, hose, lathe, piston,  # noqa: E402
                       plate, rod, skin, slab, shipkit, studs, torus, unit, v3, write)
from panel_plates import hold  # noqa: E402

TAU = math.tau
shipkit.CELLS["paint"] = (*shipkit.CELLS["paint"][:2], (238, 236, 226), "metal")
shipkit.CELLS["light"] = (*shipkit.CELLS["light"][:2], (204, 206, 200), "metal")
hold("assault_droid", (1.071, .865, .678))  # the built model's extents: the mech's rivets
ship = Ship()
R, W = .200, .185
AXLE = V(0, R, 0)

# ---------------------------------------------------------------------- the wheel
ship.part("wheel", pivot=AXLE)
lathe(ship, "dark", AXLE, X, [(-W / 2, .100), (-W / 2, R * .80), (-W * .38, R * .91), (-W * .18, R * .93),
                              (W * .18, R * .93), (W * .38, R * .91), (W / 2, R * .80), (W / 2, .100)], 24,
      shades=[.6, .9, 1, 1, 1, 1, .9, .6])
# three rows of tread blocks, the outer rows turned over the shoulders
for k in range(11):
    for x0, x1, r0, r1, phase in ((-W * .50, -W * .22, R * .84, R * .97, 0), (-W * .16, W * .16, R * .98, R * .98, .5),
                                  (W * .22, W * .50, R * .97, R * .84, 0)):
        a = TAU * (k + phase) / 11
        rings = []
        for x, r in ((x0, r0), (x1, r1)):
            ring = []
            for da, dr in ((-.195, -.014), (.195, -.014), (.160, .014), (-.160, .014)):
                t, rr = a + da, min(r + dr, R)
                ring.append(AXLE + V(x, math.cos(t) * rr, math.sin(t) * rr))
            rings.append(ring)
        skin(ship, "iron", rings, width=.008, lift=.0015)
for s in (1, -1):
    out = V(s, 0, 0)
    lathe(ship, "yellow", AXLE, out, [(W / 2 - .004, .142), (W / 2 + .010, .138), (W / 2 + .012, .118),
                                      (W / 2 + .002, .114)], 24, shades=[.4, 1, 1, .4], caps=(False, False))
    lathe(ship, "paint", AXLE, out, [(W / 2 - .002, .116), (W / 2 + .010, .106), (W / 2 + .012, .076),
                                     (W / 2 + .004, .064)], 24, shades=[.35, 1, 1, .4])
    lathe(ship, "light", AXLE, out, [(W / 2 + .006, .062), (W / 2 + .036, .056), (W / 2 + .040, .044)], 24,
          shades=[.45, 1, .7])
    lathe(ship, "yellow", AXLE, out, [(W / 2 + .038, .043), (W / 2 + .056, .040), (W / 2 + .058, .028)], 16,
          shades=[.4, 1, .8])
    lathe(ship, "gun", AXLE, out, [(W / 2 + .056, .024), (W / 2 + .068, .020), (W / 2 + .070, .008)], 6,
          shades=[.5, 1, .9])
    for k in range(6):
        a = TAU * k / 6
        d = V(0, math.cos(a), math.sin(a))
        disc(ship, "steel", AXLE + out * (W / 2 + .011) + d * .092, out, .0075, 6)
        if k % 2:
            t = V(0, -math.sin(a), math.cos(a))
            decal(ship, "orange", AXLE + out * (W / 2 + .012) + d * .091 + t * .028, out, d, .016, .024, .004)

# ---------------------------------------------------------------------- the body
ship.part("torso", pivot=(0, .37, -.01))


def ring(y, hw, zb, zf, c=.042, dy=0.0):
    """Eight-sided plan of the body at a height; dy drops its front."""
    lo = y - dy
    return [V(-hw + c, lo, zf), V(hw - c, lo, zf), V(hw, y - dy * .7, zf - c), V(hw, y, zb + c), V(hw - c, y, zb),
            V(-hw + c, y, zb), V(-hw, y, zb + c), V(-hw, y - dy * .7, zf - c)]


KW = dict(width=.011, lift=.0035, seam=.0036, rivet=.0052, edge=.20, rivet_cell="steel")
LOW = [ring(.385, .070, -.080, .070, .025), ring(.415, .125, -.115, .135), ring(.478, .152, -.138, .170, .045, .012)]
skin(ship, "paint", LOW, ends=(True, False), **KW)
TRIM = [ring(.478, .156, -.142, .175, .046, .012), ring(.498, .156, -.142, .172, .046, .012)]
skin(ship, "yellow", TRIM, ends=(False, False), width=.005)
UP = [ring(.498, .150, -.136, .166, .045, .012), ring(.580, .132, -.142, .102), ring(.695, .082, -.140, .000, .030)]
skin(ship, "blue", UP, ends=(False, True), rivets=.17, width=.012, lift=.004, seam=.0042, rivet=.0052, edge=.18)


def on_front(band, side, u, v, out=.004):
    """A point and normal on a face of the blue shell."""
    a, b = UP[band], UP[band + 1]
    j = (side + 1) % 8
    lo, hi = a[side] + (a[j] - a[side]) * u, b[side] + (b[j] - b[side]) * u
    n = unit(np.cross(a[j] - a[side], b[side] - a[side]))
    mid = (a[side] + b[j]) / 2
    if np.dot(n, mid - V(0, mid[1], -.02)) < 0:
        n = -n
    return lo + (hi - lo) * v + n * out, n


def grille(band, side, u, v, w, h, slats=3):
    p, n = on_front(band, side, u, v)
    decal(ship, "orange", p, n, Y, w, h, .008)
    up = unit(Y - n * n[1])
    for k in range(slats):
        decal(ship, "iron", p + up * ((k + .5) / slats - .5) * h * .8 + n * .009, n, Y, w * .72, h * .11, .003)


grille(0, 0, .5, .34, .060, .045)
grille(1, 0, .5, .50, .058, .034, 2)
grille(0, 6, .5, .62, .050, .042)
grille(0, 2, .5, .62, .050, .042)
# the breast grille under the trim
decal(ship, "orange", (0, .440, .160), (0, -.45, 1), Y, .095, .056, .010)
for k in range(4):
    decal(ship, "iron", (0, .422 + k * .012, .161 + k * .0054), (0, -.45, 1), Y, .074, .005, .013)
slab(ship, "yellow", (0, .700, .012), (.085, .016, .045), width=.004, ch=0)
for s in (1, -1):
    # the white cheek boxes on the flanks
    slab(ship, "paint", (s * .166, .505, -.050), (.048, .098, .115), roll=s * .06, width=.009, rivets=.2, rivet=.0046)
    grille_at = V(s * .192, .495, -.035)
    decal(ship, "orange", grille_at, (s, 0, 0), Y, .030, .040, .007)
    for k in (-1, 1):
        decal(ship, "iron", grille_at + V(s * .008, k * .010, 0), (s, 0, 0), Y, .022, .006, .003)
    disc(ship, "orange", (s * .191, .515, -.088), (s, 0, 0), .011, 10)
    slab(ship, "light", (s * .148, .438, .045), (.030, .050, .085), width=.006)
    slab(ship, "yellow", (s * .118, .405, .100), (.040, .030, .055), yaw=s * .7, width=.005, ch=0)
    disc(ship, "orange", (s * .100, .445, .160), (s * .45, -.2, 1), .012, 10)
    # shoulder sockets
    drum(ship, (s * .140, .420, -.020), X, .045, .024, body="gun", rim="gun", hub="steel", faces=(s,))

# the waist and the fork down to the wheel's axle
slab(ship, "gun", (0, .385, -.035), (.165, .048, .120), width=.008)
rod(ship, "steel", (-.130, R, 0), (.130, R, 0), .016, 10)
for s in (1, -1):
    chunk(ship, "gun", (s * .112, .392, -.085), (s * .112, R, -.008), (.014, .026), (.012, .022), width=.005)
    drum(ship, (s * .114, R, 0), X, .030, .012, body="gun", rim="iron", hub="steel", faces=(s,), pin=False)
    piston(ship, (s * .075, .390, -.095), (s * .108, .270, -.050), .012)
slab(ship, "iron", (0, .370, -.100), (.245, .030, .045), width=.005, ch=0)

# ---------------------------------------------------------------------- the camera head
ship.part("head", pivot=(0, .70, -.07))
lathe(ship, "gun", (0, .690, -.072), Y, [(0, .058), (.018, .056), (.024, .044), (.040, .044)], 20,
      shades=[.45, 1, .4, .8])
slab(ship, "paint", (0, .772, -.062), (.158, .082, .130), width=.009, ch=.18, rivets=.3, rivet=.0046)
slab(ship, "light", (0, .768, .010), (.130, .058, .022), width=.006, ch=.15)
decal(ship, "dark", (0, .768, .022), Z, Y, .104, .030, .006)
for dx in (-.026, .026):
    disc(ship, "glass", (dx, .768, .028), Z, .012, 12)
slab(ship, "yellow", (0, .818, -.075), (.072, .012, .062), width=.004, ch=0)
decal(ship, "iron", (0, .825, -.075), Y, Z, .034, .018, .004)
for s in (1, -1):
    decal(ship, "yellow", (s * .080, .776, -.035), (s, 0, 0), Y, .050, .032, .008)
    decal(ship, "iron", (s * .089, .776, -.035), (s, 0, 0), Y, .034, .008, .003)
rod(ship, "gun", (.052, .805, -.110), (.058, .862, -.122), .0055, 8)
disc(ship, "steel", (.058, .860, -.1215), (.1, .97, -.2), .010, 8)


# ---------------------------------------------------------------------- arms and blades
def raised(pivot, point, angle=math.radians(52)):
    """point swung up and forward about the sideways axis through pivot."""
    x, y, z = point
    dy, dz = y - pivot[1], z - pivot[2]
    return (x, pivot[1] + dy * math.cos(angle) + dz * math.sin(angle),
            pivot[2] + dz * math.cos(angle) - dy * math.sin(angle))


def blade(s, base, tip):
    """A flat blade in a near-upright plane from base to tip: a white slab with a yellow back and edge."""
    base, tip = v3(base), v3(tip)
    d = unit(tip - base)
    length = float(np.linalg.norm(tip - base))
    up = unit(Y * .8 - X * s * .30 - d * (d @ (Y * .8 - X * s * .30)))
    n = unit(np.cross(d, up))
    if n[0] * s < 0:
        n = -n

    def at(t, w, x):
        return base + d * (t * length) + up * (w * 1.0) + n * x

    def prism(cell, outline, thick, **kw):
        a = [at(t, w, -thick) for t, w in outline]
        b = [at(t, w, thick) for t, w in outline]
        plate(ship, cell, b, n, **kw)
        plate(ship, cell, a, -n, **kw)
        mid = sum(a + b) / (2 * len(a))
        for i in range(len(a)):
            j = (i + 1) % len(a)
            q = [a[i], a[j], b[j], b[i]]
            flat(ship, cell, q, sum(q) / 4 - mid, shade=.72)

    prism("light", [(.00, -.040), (.10, -.066), (.34, -.050), (.40, .052), (.06, .062)], .020, width=.010, lift=.003)
    prism("paint", [(.34, -.050), (1.0, -.006), (.40, .052)], .013, width=.012, lift=.003)
    prism("yellow", [(.02, .060), (.40, .051), (.66, .028), (.64, .044), (.40, .072), (.04, .082)], .016,
          width=.004, lift=.002)
    prism("yellow", [(.12, -.070), (.34, -.054), (1.0, -.008), (.34, -.076), (.14, -.084)], .011, width=.003,
          lift=.001)
    prism("orange", [(.17, -.052), (.33, -.040), (.33, .006), (.17, -.004)], .029, width=.006, lift=.003)
    for t, w in ((.06, -.022), (.06, .038), (.38, .030)):
        for side in (1, -1):
            disc(ship, "steel", at(t, w, side * .022), n * side, .0075, 8)


for s, name in ((-1, "r"), (1, "l")):
    shoulder = V(s * .172, .420, -.020)
    elbow = V(s * .305, .285, -.060)
    wrist = V(s * .435, .392, -.075)
    ship.part(f"arm_{name}", pivot=shoulder)
    drum(ship, shoulder, X, .040, .018, body="light", rim="orange", hub="gun", faces=(s,))
    chunk(ship, "paint", shoulder + V(s * .016, -.010, .002), elbow + V(0, .012, 0), (.018, .026), (.016, .022),
          width=.006)
    ship.part(f"forearm_{name}", pivot=elbow)
    drum(ship, elbow, X, .046, .026, body="light", rim="orange", hub="gun")
    chunk(ship, "light", elbow + V(s * .010, .012, .002), wrist + V(-s * .008, -.010, 0), (.022, .028), (.020, .024),
          width=.007)
    decal(ship, "iron", (elbow + wrist) / 2 + V(s * .006, -.002, .030), Z, wrist - elbow, .016, .060, .005)
    hose(ship, "iron", [(s * .110, .365, -.040), (s * .175, .250, -.010), elbow + V(-s * .020, -.030, -.010)], .013,
         8, 4, ribs=1)
    hose(ship, "iron", [(s * .095, .372, .030), (s * .150, .290, .040), elbow + V(-s * .026, .000, .028)], .008, 6, 5)
    ship.part(f"blade_{name}", pivot=wrist)
    drum(ship, wrist, X, .048, .028, body="light", rim="orange", hub="gun")
    slab(ship, "gun", wrist + V(s * .032, .012, .000), (.038, .062, .082), pitch=-.75, width=.006)
    # raised about the wrist, so the blade stays in its mount
    blade(s, *(raised(wrist, p) for p in ((s * .485, .505, -.195), (s * .510, .022, .290))))

write(ship, "assault_droid", {"head": "torso", "arm_l": "torso", "arm_r": "torso", "forearm_l": "arm_l",
                              "forearm_r": "arm_r", "blade_l": "forearm_l", "blade_r": "forearm_r"})
