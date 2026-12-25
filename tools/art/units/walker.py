"""The walker: a long faceted cab with a blue roof, a windscreen over twin chin guns, on two backward-kneed legs."""
import math
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, drum, flat, piston, plate, rod, skin,  # noqa: E402
                       slab, shift, shipkit, unit, v3, vent, write)
from panel_plates import hold  # noqa: E402

hold("walker", (.762, .989, .990))  # the built model's extents: the mech's rivets
ship = Ship()
shipkit.CELLS["paint"] = (*shipkit.CELLS["paint"][:2], (210, 205, 188), "metal")
ship.part("torso", pivot=(0, .40, -.06))


def ring(z, hw, y0, y1, cx=.075, cy=.085, zt=None):
    """The cab's eight-sided cross section; zt leans its upper half to another z."""
    zt = z if zt is None else zt
    zm = (z + zt) / 2
    return [V(-hw + .05, y0, z), V(hw - .05, y0, z), V(hw, y0 + .06, z), V(hw, y1 - cy, zm), V(hw - cx, y1, zt),
            V(-hw + cx, y1, zt), V(-hw, y1 - cy, zm), V(-hw, y0 + .06, z)]


KW = dict(width=.012, lift=.003, seam=.0034, rivet=.0052, edge=.24)
# the rear module with the louvres
skin(ship, "paint", [ring(-.415, .185, .44, .695), ring(-.335, .255, .385, .745), ring(-.085, .258, .385, .745)],
     rivets=.45, **KW)
# the seam between the modules
skin(ship, "gun", [ring(-.085, .235, .40, .725), ring(-.060, .235, .40, .725)], ends=(False, False), width=.006)
# the front module and the nose
skin(ship, "paint", [ring(-.060, .268, .385, .748), ring(.195, .268, .385, .748)], rivets=.45, **KW)
FRONT = [ring(.195, .268, .385, .748), ring(.300, .232, .400, .665), ring(.385, .195, .430, .585, .05, .05, .345)]
skin(ship, "paint", FRONT, ends=(False, True), rivets=.45, **KW)

# windscreen: a wide pane and two on the corners, in a frame
a, b = V(-.148, .470, .390), V(.148, .470, .390)
c, d = V(.135, .565, .362), V(-.135, .565, .362)
n = unit([0, .30, 1])
for pts, lift in (([a + V(-.012, -.012, 0), b + V(.012, -.012, 0), c + V(.012, .012, 0), d + V(-.012, .012, 0)], .004),):
    plate(ship, "light", [p + n * lift for p in pts], n, width=.006)
plate(ship, "glass", [p + n * .009 for p in (a, b, c, d)], n, width=.020, edge=.35)
flat(ship, "steel", [a + n * .0145 + V(.03, .012, -.002), a + n * .0145 + V(.075, .012, -.002),
                     d + n * .0145 + V(.135, -.012, .002), d + n * .0145 + V(.090, -.012, .002)], n, shade=.45)
for s in (1, -1):
    lo0, lo1 = V(s * .188, .470, .372), V(s * .232, .475, .318)
    hi0, hi1 = V(s * .178, .562, .343), V(s * .224, .575, .290)
    out = unit([s * .8, .35, .7])
    plate(ship, "light", [lo0 + out * .012, lo1 + out * .012, hi1 + out * .012, hi0 + out * .012], out, width=.006)
    mid = (lo0 + lo1 + hi0 + hi1) / 4
    plate(ship, "glass", [mid + (p - mid) * .76 + out * .018 for p in (lo0, lo1, hi1, hi0)], out, width=.012, edge=.35)
    decal(ship, "amber", mid + out * .019 + V(0, -.012, 0), out, Y, .016, .012, .004)

# the blue roof: four hatch plates
def roof(pts, **kw):
    plate(ship, "blue", [v3(p) for p in pts], Y, width=.011, lift=.006, seam=.0042, rivets=.3, rivet=.0046, **kw)


roof([(-.155, .764, -.215), (.155, .764, -.215), (.155, .764, -.040), (-.155, .764, -.040)])
roof([(-.150, .764, -.036), (.150, .764, -.036), (.150, .764, .135), (-.150, .764, .135)])
for x0, x1 in ((-.150, -.001), (.001, .150)):
    roof([(x0, .764, .139), (x1, .764, .139), (x1 * .84, .716, .268), (x0 * .84, .716, .268)])
chunk(ship, "steel", (-.075, .742, .240), (.075, .742, .240), (.011, .009), side=Y)
# hatch boxes at the roof's corners
for x, z, w, l in ((-.165, -.185, .075, .095), (.165, -.185, .075, .095), (-.04, -.285, .12, .10)):
    slab(ship, "gun", (x, .770, z), (w, .030, l), width=.008, ch=0)
    slab(ship, "iron", (x, .789, z + .008), (w * .66, .014, l * .6), width=.005, ch=0)
    rod(ship, "steel", (x - w * .36, .784, z - l * .42), (x + w * .36, .784, z - l * .42), .010, 7)

for s in (1, -1):
    side = V(s, 0, 0)
    # the big louvre high on the rear module
    vent(ship, (s * .261, .555, -.270), side, Y, .125, .215, 5, frame="paint", slat="white")
    # yellow stripes high at the rear, a yellow slotted vent on the shoulder slope
    up = unit([s * .085, .075, 0])
    for k in range(2):
        decal(ship, "yellow", (s * .232, .690 + k * .030, -.335 + .004 * k), (s * .7, .7, -.1), Y, .095, .015, .008)
    decal(ship, "light", (s * .228, .706, -.165), (s * .7, .7, 0), Z, .042, .130, .006)
    for k in range(5):
        decal(ship, "yellow", (s * .232, .710, -.213 + k * .024), (s * .7, .7, 0), Y, .013, .030, .009)
    # door panel with its button, the small front vent and a grab handle
    plate(ship, "light", [V(s * .263, .435, -.170), V(s * .263, .435, -.095), V(s * .263, .560, -.095),
                          V(s * .263, .560, -.170)], side, width=.008, lift=.005)
    decal(ship, "steel", (s * .268, .548, -.133), side, Y, .060, .006)
    disc(ship, "orange", (s * .268, .462, -.110), side, .012)
    vent(ship, (s * .273, .530, .045), side, Y, .095, .095, 3, frame="light", slat="white")
    rod(ship, "yellow", (s * .284, .485, .158), (s * .284, .575, .158), .0075, 6)
    for y in (.488, .572):
        rod(ship, "yellow", (s * .262, y, .158), (s * .288, y, .158), .0072, 6)
    decal(ship, "yellow", (s * .270, .665, -.150), side, Y, .080, .012)
    decal(ship, "yellow", (s * .262, .398, -.215), (s, -.5, 0), Y, .17, .012)
    # sills under the cab
    slab(ship, "yellow", (s * .195, .388, .085), (.030, .026, .115), width=.005, ch=0)
    decal(ship, "yellow", (s * .165, .418, .362), (s * .2, -.35, 1), Y, .065, .022, .010)
    # nose lamps
    decal(ship, "yellow", (s * .125, .645, .345), (0, .85, .55), Z, .050, .018, .010)
    disc(ship, "amber", (s * .175, .700, .262), (s * .2, .8, .6), .010)
decal(ship, "yellow", (0, .620, .358), (0, .8, .6), Z, .050, .016, .010)

# the belly, carrying the hips
slab(ship, "gun", (0, .365, -.055), (.25, .075, .27), width=.009)
slab(ship, "iron", (0, .355, .12), (.16, .060, .12), width=.008)

# antenna: a folded linkage at the rear corner
base = V(-.165, .752, -.335)
slab(ship, "steel", base + V(0, .008, 0), (.075, .022, .060), width=.006, ch=0)
slab(ship, "gun", base + V(0, .040, 0), (.040, .055, .030), pitch=-.2, width=.005, ch=0)
top, tip = V(-.175, .905, -.385), V(-.265, .868, -.385)
for dx in (-.013, .013):
    rod(ship, "gun", base + V(dx, .06, 0), top + V(dx, 0, 0), .0065, 6)
for dy in (0, -.026):
    rod(ship, "steel", top + V(0, dy, 0), tip + V(0, dy, 0), .0065, 6)
rod(ship, "iron", top + V(0, .006, 0), top + V(0, -.034, 0), .012, 10)
rod(ship, "orange", tip + V(0, .010, 0), tip + V(0, -.032, 0), .013, 10)

# ---------------------------------------------------------------------- the chin and its two guns
ship.part("turret_1", pivot=(0, .36, .26))
slab(ship, "paint", (0, .365, .255), (.27, .095, .17), width=.009, rivets=.2, rivet=.0045)
slab(ship, "gun", (0, .405, .24), (.14, .05, .12), width=.006)
slab(ship, "yellow", (0, .318, .315), (.19, .022, .045), width=.004)
for i, s in enumerate((-1, 1), 1):
    x = s * .083
    for dx in (-.050, .050):
        chunk(ship, "yellow", (x + dx, .315, .352), (x + dx, .425, .352), (.011, .018), width=.004)
    chunk(ship, "yellow", (x - .058, .428, .352), (x + .058, .428, .352), (.012, .018), side=Y, width=.004)
    ship.part(f"barrel_{i}", pivot=(x, .366, .32))
    tip = barrel(ship, (x, .366, .32), (0, 0, 1),
                 [("gun", 0, .075, .047), ("iron", .068, .100, .052), ("gun", .095, .245, .030),
                  ("gun", .240, .312, .043), ("iron", .305, .322, .038)], sides=14,
                 bore=.022)
    ship.marker(f"muzzle_{i}", tip)
    ship.part("turret_1")

shift(ship, ["torso", "turret_1", "barrel_1", "barrel_2"], (0, .075, 0), (1, 1, .93))

# ---------------------------------------------------------------------- legs
for name, s, dz in (("leg_r", -1, .025), ("leg_l", 1, .025)):
    hip = V(s * .190, .415, -.080 + dz)
    knee = V(s * .295, .300, -.245 + dz)
    ankle = V(s * .295, .095, -.045 + dz)
    out = V(s, 0, 0)
    ship.part(name, pivot=hip)
    # hip: a dark drum with a yellow octagonal boss
    drum(ship, hip, X, .092, .058, body="gun", rim="gun", hub="steel", faces=(s,), pin=False)
    drum(ship, hip + out * .055, X, .066, .020, body="yellow", rim="yellow", hub="steel", sides=8, faces=(s,))
    # thigh
    chunk(ship, "paint", hip + V(s * .055, -.010, -.015), knee + V(s * .005, .006, .012), (.038, .047),
          (.033, .040), width=.008, rivets=.13, rivet=.0042)
    m = (hip + knee) / 2 + out * .096
    decal(ship, "yellow", m, out, knee - hip, .022, .070, .006)
    ship.part(f"shin_{name[-1]}", pivot=knee)
    drum(ship, knee, X, .062, .052, body="yellow", rim="yellow", hub="gun")
    # shin: two plates, a dark sleeve and bare pistons
    for dx in (-.028, .028):
        piston(ship, knee + V(dx, -.020, .040), ankle + V(dx, .030, .014), .020)
    chunk(ship, "gun", knee + V(0, -.030, -.004), ankle + V(0, .055, -.050), (.028, .024), width=.006)
    mid = knee + (ankle - knee) * .42 + V(0, .002, .018)
    slab(ship, "iron", mid, (.082, .072, .050), pitch=.8, width=.006)
    decal(ship, "yellow", mid + V(0, .030, .028), (0, .7, .7), X, .014, .085, .006)
    ship.part(f"foot_{name[-1]}", pivot=ankle)
    drum(ship, ankle, X, .064, .070, body="yellow", rim="yellow", hub="gun")
    lx = ankle[0]
    slab(ship, "gun", (lx, .052, ankle[2] + .012), (.085, .048, .10), width=.006, ch=0)
    # the toe: a yellow sole, a dark sloped cap with its slots, and a smaller heel pad
    for zc, l, w, h in ((ankle[2] + .120, .165, .150, .050), (ankle[2] - .085, .085, .120, .036)):
        slab(ship, "yellow", (lx, .014, zc), (w + .016, .028, l + .016), width=.005, ch=0)
        lo = [(-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2 - .03), (w / 2 - .035, l / 2),
              (-w / 2 + .035, l / 2), (-w / 2, l / 2 - .03)]
        low = [V(lx + x, .026, zc + z) for x, z in lo]
        high = [V(lx + x * .78, .026 + h * (.62 if z > 0 else 1), zc + z * .80) for x, z in lo]
        skin(ship, "gun", [low, high], ends=(False, True), width=.007, lift=.003, rivets=0)
    for k in range(3):
        z = ankle[2] + .095 + k * .027
        decal(ship, "dark", (lx, .026 + .050 * (.93 - .11 * k), z), (0, 1, .25), Z, .072, .013, .005)

write(ship, "walker", {"barrel_1": "turret_1", "barrel_2": "turret_1", "turret_1": "torso", "shin_l": "leg_l",
                       "shin_r": "leg_r", "foot_l": "shin_l", "foot_r": "shin_r"})
