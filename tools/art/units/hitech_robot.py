"""The hi-tech robot: a round hovering hull with a blue cowl and a crown sensor and two twin-gun pods
on short shoulder axles."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, drum, flat, lathe, plate, rod, skin,  # noqa: E402
                       slab, shipkit, studs, torus, unit, v3, write)
from kit_tanks import curved  # noqa: E402
from panel_plates import hold  # noqa: E402

TAU = math.tau
shipkit.CELLS["paint"] = (*shipkit.CELLS["paint"][:2], (244, 242, 232), "metal")
shipkit.CELLS["light"] = (*shipkit.CELLS["light"][:2], (214, 216, 212), "metal")
shipkit.CELLS["glow"] = (*shipkit.CELLS["glow"][:2], (150, 232, 255), "glow")
hold("hitech_robot", (.996, .712, .658))  # the built model's extents: the mech's rivets
ship = Ship()

# (height, half width, half depth, forward shift)
PROFILE = [(.150, .062, .062, 0), (.185, .155, .165, .005), (.232, .218, .262, .034), (.262, .234, .280, .034),
           (.345, .246, .256, .012), (.440, .222, .212, -.005), (.530, .178, .160, -.012), (.590, .118, .104, -.015),
           (.618, .060, .055, -.015)]


def at_h(h, i):
    return float(shipkit.Hull.curve([(p[0], p[i]) for p in PROFILE], h))


def body(a, h, out=0.0):
    """a is the angle round from the front (+Z) towards +X."""
    rx, rz, zc = at_h(h, 1) + out, at_h(h, 2) + out, at_h(h, 3)
    # a little squared, so the hull reads as armour and not as an egg
    s, c = math.sin(a), math.cos(a)
    return V(math.copysign(abs(s) ** .86, s) * rx, h, zc + math.copysign(abs(c) ** .86, c) * rz)


def normal(a, h):
    du = body(a + .01, h) - body(a - .01, h)
    dv = body(a, h + .006) - body(a, h - .006)
    n = unit(np_cross(du, dv))
    radial = V(math.sin(a), 0, math.cos(a))
    return n if float(n @ radial) > 0 else -n


def np_cross(a, b):
    import numpy as np
    return np.cross(a, b)


def patch(cell, a0, a1, h0, h1, out=0.0, nu=5, nv=4, rivets=0.0, **kw):
    curved(ship, cell, lambda a, h: body(a, h, out), (a0, a1), (h0, h1), (0, (h0 + h1) / 2, 0), nu=nu, nv=nv,
           rivets=rivets, rivet=.0048, **kw)


def skin_at(a, h):
    """The white shell as it is meshed: flat between its few samples, inside the true curve."""
    wide = TAU / 6
    i = math.floor((a + wide / 2) / wide)
    a0 = i * wide - wide / 2
    h0, h1 = (.262, .440) if h < .440 else (.440, .618)
    u, v = (a - a0) / wide * 2, (h - h0) / (h1 - h0)
    a1 = a0 + wide / 2 * min(int(u), 1)
    u -= min(int(u), 1)
    low = body(a1, h0) * (1 - u) + body(a1 + wide / 2, h0) * u
    high = body(a1, h1) * (1 - u) + body(a1 + wide / 2, h1) * u
    return low * (1 - v) + high * v


def mark(cell, a, h, w, hh, t=.007, out=0.0):
    n = normal(a, h)
    seat = body(a, h, out) - n * .004 if out or not .262 <= h <= .618 else skin_at(a, h)
    decal(ship, cell, seat - n * .002, n, Y, w, hh, t + .002)


ship.part("torso", pivot=(0, .30, 0))
# underside, the yellow waist rim, then the white shell in big panels
for i in range(6):
    a0, a1 = TAU * i / 6 - TAU / 12, TAU * i / 6 + TAU / 12
    patch("gun", a0, a1, .150, .232, nu=4, nv=2)
    patch("yellow", a0, a1, .232, .262, out=.008, nu=4, nv=2, width=.005, seam=.003)
    patch("paint", a0, a1, .262, .440, nu=4, nv=3, width=.010, edge=.24)
    patch("paint", a0, a1, .440, .618, nu=4, nv=3, width=.010, edge=.24)

# the blue cowl: a shield rising from a chin, its two shoulders running up beside the white crown
SHELL = .012


def cowl(lo, hi, h0, h1, **kw):
    """lo, hi give the angle at each edge for a height."""
    def f(u, v):
        h = h0 + (h1 - h0) * v
        return body(lo(h) + (hi(h) - lo(h)) * u, h, SHELL)

    curved(ship, "blue", f, (0, 1), (0, 1), (0, (h0 + h1) / 2, 0), nu=4, nv=5, width=.012, rivet=.0048, **kw)
    # its edge, carried down to the shell so that no light shows under the cowl
    steps = 5
    for edge in (lambda t: (t, 0), lambda t: (1, t), lambda t: (1 - t, 1), lambda t: (0, 1 - t)):
        for k in range(steps):
            p, q = f(*edge(k / steps)), f(*edge((k + 1) / steps))
            if np.linalg.norm(q - p) < 1e-4:
                continue
            down = [normal(math.atan2(e[0], e[2]), e[1]) * (SHELL + .012) for e in (p, q)]
            out = (p + q) / 2 - f(.5, .5)
            flat(ship, "blue", [p, q, q - down[1], p - down[0]], out, shade=[.7, .7, .3, .3])


def outer(h):
    return float(np.interp(h, [.310, .350, .420, .500, .545, .590], [.34, .60, .88, 1.08, .92, .56]))


def inner(h):
    return float(np.interp(h, [.480, .590], [.27, .40]))


cowl(lambda h: -min(outer(h), .27), lambda h: min(outer(h), .27), .310, .482, rivets=.10)
for s in (1, -1):
    lo, hi = (lambda h: .275), outer
    if s > 0:
        cowl(lo, hi, .310, .478, rivets=.14)
        cowl(inner, outer, .482, .590, rivets=.08)
    else:
        cowl(lambda h: -outer(h), lambda h: -.275, .310, .478, rivets=.14)
        cowl(lambda h: -outer(h), lambda h: -inner(h), .482, .590, rivets=.08)
    mark("dark", s * .68, .548, .024, .018, .006, SHELL)
    mark("orange", s * 1.20, .470, .075, .046, .010)
    mark("iron", s * 1.20, .470, .048, .012, .016)
    mark("orange", s * 1.55, .510, .030, .085, .012)
    mark("light", s * .95, .305, .080, .050, .008)
    for k in range(3):
        mark("iron", s * .95, .292 + k * .015, .056, .006, .011)
    mark("light", s * 1.35, .325, .055, .035, .008)
# chin vent and centre seam light
mark("iron", 0, .352, .085, .045, .012, SHELL)
for k in range(3):
    mark("orange", 0, .340 + k * .013, .062, .007, .017, SHELL)
mark("yellow", 0, .468, .022, .014, .008, SHELL)
for a in (-.5, .5):
    mark("yellow", a, .280, .10, .016, .012)
mark("iron", 0, .575, .014, .045, .010)
mark("orange", 0, .575, .006, .028, .014)

# side frames: a yellow octagon round a dark port low on each flank
for s in (1, -1):
    c = V(s * .214, .338, -.055)
    slab(ship, "yellow", c, (.048, .125, .135), width=.008)
    slab(ship, "gun", c + V(s * .022, 0, 0), (.014, .090, .098), width=.005)
    for dz in (-.022, .022):
        slab(ship, "iron", c + V(s * .030, 0, dz), (.008, .060, .026), width=.003, ch=0)
    mark("yellow", s * 2.05, .505, .075, .070, .022)
    for k in range(4):
        rod(ship, "light", skin_at(s * (2.30 - k * .16), .585 - k * .012), skin_at(s * (2.62 - k * .10), .585 - k * .012),
            .007, 6)
# the back: an exhaust block
slab(ship, "gun", (0, .345, -.232), (.180, .120, .055), width=.008)
for s in (1, -1):
    barrel(ship, V(s * .048, .340, -.245), (0, 0, -1), [("iron", 0, .040, .030), ("orange", .040, .048, .034)], 16,
           bore=.022)

# the crown sensor
c = V(0, .598, -.015)
lathe(ship, "light", c, Y, [(0, .082), (.020, .080), (.024, .066)], 28, shades=[.35, 1, .5])
lathe(ship, "yellow", c, Y, [(.022, .068), (.040, .068), (.044, .058)], 28, shades=[.45, 1, .5])
lathe(ship, "paint", c, Y, [(.042, .060), (.068, .056), (.088, .040), (.100, .022), (.102, .001)], 28,
      shades=[.5, 1, 1, 1, 1])
torus(ship, "yellow", c + V(0, .088, 0), Y, .040, .0055, 16, 4)
for a in (-.55, .55, 2.6):
    decal(ship, "iron", c + V(math.sin(a) * .058, .060, math.cos(a) * .058), (math.sin(a), .25, math.cos(a)), Y, .030,
          .012, .006)
lathe(ship, "gun", c + V(0, .098, 0), Y, [(0, .020), (.012, .018), (.016, .006)], 16, shades=[.4, 1, .8])
rod(ship, "gun", c + V(0, .100, -.010), c + V(-.020, .135, -.030), .007, 8)
disc(ship, "steel", c + V(-.020, .133, -.029), (-.42, .80, -.42), .010)

# the hover hub and its four pods
lathe(ship, "gun", (0, .065, 0), Y, [(0, .040), (.012, .058), (.040, .060), (.046, .048), (.060, .070), (.090, .072)],
      16, shades=[.4, .9, 1, .4, .6, 1])
lathe(ship, "yellow", (0, .078, 0), Y, [(0, .066), (.006, .082), (.038, .082), (.044, .066)], 8, shades=[.4, 1, 1, .4])
for k in range(4):
    a = TAU * k / 4
    d = V(math.sin(a), 0, math.cos(a))
    disc(ship, "steel", V(0, .098, 0) + d * .078, d, .010)
for k in range(4):
    a = TAU * k / 4 + TAU / 8
    d = V(math.sin(a), 0, math.cos(a))
    rod(ship, "steel", V(0, .082, 0) + d * .055, V(0, .052, 0) + d * .108, .011, 8)
    barrel(ship, V(0, .060, 0) + d * .110, (0, -1, 0), [("gun", 0, .026, .019), ("glow", .026, .032, .014)], 12)

# ---------------------------------------------------------------------- the gun pods
muzzle = 0
for s, name in ((-1, "arm_r"), (1, "arm_l")):
    root = V(s * .200, .405, .010)
    ship.part(name, pivot=root)
    rod(ship, "gun", V(s * .150, .405, .010), V(s * .320, .405, .010), .030, 14)
    drum(ship, V(s * .236, .405, .010), X, .052, .018, body="light", rim="gun", hub="steel", faces=(s,))
    drum(ship, V(s * .292, .405, .010), X, .040, .012, body="gun", rim="iron", hub="steel", faces=(-s,), pin=False)
    cx, cy = s * .385, .412

    def oct8(z, hw, hh, ch=.034):
        return [V(cx + a, cy + b, z) for a, b in ((-hw + ch, -hh), (hw - ch, -hh), (hw, -hh + ch), (hw, hh - ch),
                                                  (hw - ch, hh), (-hw + ch, hh), (-hw, hh - ch), (-hw, -hh + ch))]

    KW = dict(width=.010, lift=.003, seam=.0034, rivet=.0048, edge=.20, rivet_cell="steel")
    skin(ship, "paint", [oct8(-.135, .068, .066), oct8(-.095, .090, .086), oct8(.005, .090, .086)], **KW)
    for dz in (-.070,):
        for dx in (-.045, .045):
            studs(ship, (cx + dx, cy + .090, dz), (cx + dx, cy + .090, dz + .001), 1, Y, .0052)
        for dy in (-.040, .040):
            studs(ship, (cx + s * .094, cy + dy, dz), (cx + s * .094, cy + dy, dz + .001), 1, V(s, 0, 0), .0052)
    skin(ship, "paint", [oct8(.009, .090, .086), oct8(.108, .090, .086)], ends=(False, False), **KW)
    skin(ship, "yellow", [oct8(.108, .098, .094, .038), oct8(.138, .094, .090, .038)], width=.006)
    skin(ship, "gun", [oct8(.138, .064, .062, .024), oct8(.150, .060, .058, .022)], width=.005)
    skin(ship, "yellow", [oct8(-.107, .095, .091, .036), oct8(-.088, .095, .091, .036)], ends=(False, False), width=.004)
    decal(ship, "orange", (cx, cy + .087, .075), Y, Z, .036, .055, .009)
    decal(ship, "orange", (cx, cy + .087, -.060), Y, Z, .050, .026, .009)
    decal(ship, "light", (cx, cy + .087, .010), Y, Z, .085, .050, .006)
    for dx in (-.022, .022):
        decal(ship, "iron", (cx + dx, cy + .094, .010), Y, Z, .010, .022, .004)
    slab(ship, "light", (cx + s * .092, cy - .008, -.015), (.022, .085, .095), width=.006)
    slab(ship, "orange", (cx + s * .098, cy - .012, -.068), (.024, .056, .046), width=.005)
    decal(ship, "iron", (cx + s * .104, cy + .010, .002), (s, 0, 0), Y, .050, .010, .005)
    barrel(ship, (cx, cy + .006, -.132), (0, 0, -1), [("gun", 0, .030, .042), ("iron", .030, .044, .030)], 16, bore=.018)
    # the breech and the twin barrels
    slab(ship, "iron", (cx, cy - .012, .158), (.090, .052, .034), width=.005)
    for dx in (-.030, .030):
        muzzle += 1
        tip = barrel(ship, (cx + dx, cy - .012, .150), (0, 0, 1),
                     [("gun", 0, .048, .025), ("iron", .046, .058, .019), ("gun", .056, .160, .0165),
                      ("iron", .158, .170, .020), ("gun", .170, .184, .022), ("iron", .184, .192, .018),
                      ("gun", .192, .212, .022)], 10, bore=.012)
        ship.marker(f"muzzle_{muzzle}", tip)

write(ship, "hitech_robot", {"arm_l": "torso", "arm_r": "torso"}, glow=(.55, .9, 1.0))
