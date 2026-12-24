"""The siege droid: a faceted four-legged walker carrying a turret with blue cheeks, a rear reactor box and a fusion cannon
of two white rails round a plasma channel."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (TAU, Ship, V, X, Y, Z, chunk, decal, disc, drum, flat, lathe, piston, plate, rod, skin,  # noqa: E402
                       slab, shipkit, stud, torus, unit, vent, write)
from kit_tanks import across_p, octagon, ring_at  # noqa: E402

for name, colour, pattern in (("paint", (208, 208, 202), "metal"), ("glow", (120, 228, 255), "glow")):
    shipkit.CELLS[name] = (*shipkit.CELLS[name][:2], colour, pattern)

ship = Ship()
ship.part("torso", pivot=(0, .24, 0))
KW = dict(width=.012, lift=.003, seam=.0034, rivet=.0050, edge=.24)


def hull_ring(y, w):
    return ring_at(octagon(0, 0, w, w, .29), y)


# ---------------------------------------------------------------------- hull
skin(ship, "gun", [hull_ring(.115, .25), hull_ring(.150, .30)], ends=(True, False), **KW)
skin(ship, "paint", [hull_ring(.150, .39), hull_ring(.185, .455), hull_ring(.300, .465), hull_ring(.372, .335)],
     rivets=.5, **KW)
# the orange lip under the hull
skin(ship, "orange", [hull_ring(.142, .385), hull_ring(.158, .405)], width=.005, edge=.35)
for k in range(4):
    a = TAU * k / 4
    n = V(math.sin(a), 0, math.cos(a))
    t = V(math.cos(a), 0, -math.sin(a))
    face = n * .2335
    # an armour door on each flat side, louvres on the slope above it
    if k in (1, 3):
        for y, cell, w, h in ((.235, "yellow", .105, .100), (.235, "yellow", .070, .062)):
            decal(ship, cell, face + V(0, y, 0) + n * (0 if w > .08 else .012), n, Y, w, h, .012)
        for du in (-.040, .040):
            for dv in (-.036, .036):
                stud(ship, face + t * du + V(0, .235 + dv, 0) + n * .013, n, .005, "steel")
    else:
        decal(ship, "light", face + V(0, .250, 0), n, Y, .125, .080, .012)
        for du in (-.048, .048):
            for dv in (-.026, .026):
                stud(ship, face + t * du + V(0, .250 + dv, 0) + n * .013, n, .005, "steel")
        decal(ship, "orange" if k == 0 else "gun", face + V(0, .172, 0) - n * .008, n, Y, .12, .030, .020)
    slope = unit(n * .072 + V(0, .065, 0))
    up = unit(-n * .065 + V(0, .072, 0))
    for du in (-.052, .052):
        vent(ship, n * .200 + t * du + V(0, .337, 0), slope, up, .042, .050, 3, frame="paint", slat="yellow")

# the glowing bearing the turret rides on
lathe(ship, "gun", (0, .368, 0), Y, [(0, .152), (.012, .150), (.014, .120)], 32, shades=[.4, .9, .6])
torus(ship, "glow", (0, .388, 0), Y, .128, .015, around=40, sides=10)
lathe(ship, "iron", (0, .375, 0), Y, [(0, .112), (.040, .112)], 28, caps=(False, False))

# ---------------------------------------------------------------------- turret
ship.part("turret_1", pivot=(0, .40, 0))
lathe(ship, "paint", (0, .400, 0), Y, [(0, .128), (.008, .134), (.028, .134), (.038, .115)], 32, shades=[.4, 1, .9, .5])
slab(ship, "gun", (0, .462, -.020), (.175, .070, .165), width=.008, rivets=0)
# the breech: a white core with orange armour on top and sides
slab(ship, "paint", (0, .528, .005), (.190, .112, .170), width=.012, rivets=.25, rivet=.0045)
slab(ship, "orange", (0, .588, .035), (.120, .022, .085), width=.007)
slab(ship, "paint", (0, .528, .102), (.165, .095, .040), width=.008)
for s in (1, -1):
    slab(ship, "orange", (s * .097, .522, .045), (.016, .062, .060), width=.005, ch=0)
    stud(ship, V(s * .107, .522, .045), V(s, 0, 0), .008, "steel")
lathe(ship, "orange", (0, .580, -.042), Y, [(0, .062), (.018, .062), (.026, .048)], 24, shades=[.45, 1, .8])
for k in range(6):
    a = TAU * k / 6
    stud(ship, V(.040 * math.cos(a), .607, -.042 + .040 * math.sin(a)), Y, .0075, "orange")

# the blue cheeks: a cap high at the back and an arm sloping down to the front
for s in (1, -1):
    x0, x1 = sorted((s * .112, s * .172))
    across_p(ship, "blue", [(-.135, .560), (-.018, .545), (-.010, .648), (-.112, .648)], x0, x1, width=.009, lift=.003)
    across_p(ship, "blue", [(-.018, .545), (.115, .412), (.200, .452), (-.010, .648)], x0, x1, width=.009, lift=.003)
    across_p(ship, "yellow", [(.115, .392), (.204, .434), (.200, .452), (.115, .412)], x0, x1, width=.004, lift=.002)
    # the trunnion
    drum(ship, (s * .150, .522, -.052), X, .045, .030, body="paint", rim="yellow", hub="steel", faces=(s,))
    for z, y in ((-.105, .625), (-.035, .625), (.145, .455), (.085, .448)):
        stud(ship, V(s * .175, y, z), V(s, 0, 0), .0065, "steel")
    slab(ship, "gun", (s * .108, .452, -.030), (.045, .085, .100), width=.006, ch=0)

# the reactor box behind, its grille in a yellow frame
slab(ship, "gun", (0, .505, -.105), (.13, .09, .07), width=.006, ch=0)
slab(ship, "paint", (0, .515, -.200), (.215, .175, .145), width=.012, rivets=.3, rivet=.0046)
slab(ship, "yellow", (0, .515, -.277), (.228, .188, .024), width=.006)
slab(ship, "dark", (0, .515, -.292), (.162, .126, .012), width=.003)
for k in range(4):
    y = .473 + k * .028
    rod(ship, "iron", (-.066, y - .008, -.299), (.066, y + .012, -.299), .0085, 8)
vent(ship, (0, .603, -.205), Y, Z, .115, .070, 4, frame="paint", slat="white")
for s in (1, -1):
    decal(ship, "yellow", (s * .108, .578, -.225), (s, 0, 0), Y, .075, .016, .006)
    decal(ship, "light", (s * .108, .505, -.200), (s, 0, 0), Y, .090, .075, .006)

# ---------------------------------------------------------------------- the fusion cannon
PIVOT = V(0, .522, .050)
TILT = math.radians(8)
D = V(0, math.sin(TILT), math.cos(TILT))
UP = V(0, math.cos(TILT), -math.sin(TILT))


def at(s, x=0.0, h=0.0):
    return PIVOT + D * s + X * x + UP * h


ship.part("barrel_1", pivot=PIVOT)
# the emitter face the channel starts from
chunk(ship, "gun", at(.035), at(.100), (.070, .046), side=X, width=.006)
torus(ship, "glow", at(.104), D, .030, .008, around=24, sides=8)
# the plasma channel: a bright core
lathe(ship, "glow", PIVOT, D, [(.095, .012), (.110, .022), (.615, .022), (.650, .004)], 20)
for s in (1, -1):
    x = s * .068
    # the rail in two lengths with a proud joint
    chunk(ship, "light", at(.095, x), at(.340, x), (.025, .033), side=X, width=.007)
    chunk(ship, "steel", at(.335, x), at(.375, x), (.030, .038), side=X, width=.006)
    chunk(ship, "light", at(.370, x), at(.640, x), (.025, .033), side=X, width=.007)
    chunk(ship, "light", at(.640, x), at(.735, x), (.025, .033), (.011, .016), side=X, width=.006)
    # orange clamp collars at the breech and the mouth
    for a, b, grow in ((.088, .175, .013), (.565, .645, .012)):
        chunk(ship, "orange", at(a, x), at(b, x), (.025 + grow, .033 + grow), side=X, width=.007)
        mid = (a + b) / 2
        drum(ship, at(mid, x + s * (.025 + grow)), X * s, .017, .006, body="orange", rim="orange", hub="steel",
             sides=12, faces=(1,))
        stud(ship, at(mid, x, .033 + grow + .004), UP, .009, "steel")
    ship.marker(f"muzzle_{1 if s > 0 else 2}", at(.738, x))

# ---------------------------------------------------------------------- legs
PARENTS = {"barrel_1": "turret_1", "turret_1": "torso"}
for leg, deg in (("fl", 45), ("fr", -45), ("bl", 135), ("br", -135)):
    a = math.radians(deg)
    r = V(math.sin(a), 0, math.cos(a))
    t = V(math.cos(a), 0, -math.sin(a))  # the hinge axis

    def p(out, y, side=0.0):
        return r * out + V(0, y, 0) + t * side

    hip, knee, ankle = p(.215, .200), p(.375, .285), p(.425, .090)
    ship.part(f"leg_{leg}", pivot=hip)
    drum(ship, hip, t, .052, .052, body="paint", rim="paint", hub="steel")
    # thigh: a white beam above, an orange piston below
    chunk(ship, "paint", p(.232, .212), p(.362, .281), (.031, .028), side=t, width=.007)
    piston(ship, p(.212, .160), p(.352, .230), .022, sleeve="orange", rod="steel", split=.62)
    drum(ship, p(.215, .160), t, .026, .036, body="gun", rim="gun", hub="steel", pin=False)
    decal(ship, "light", (hip + knee) / 2 + V(0, .032, 0), unit(V(0, 1, 0) - r * .52), r, .030, .080, .006)

    ship.part(f"shin_{leg}", pivot=knee)
    drum(ship, knee, t, .058, .058, body="paint", rim="paint", hub="steel")
    drum(ship, p(.358, .232), t, .024, .040, body="gun", rim="gun", hub="steel", pin=False)
    # shin: a broad white plate, riveted, over a dark core
    chunk(ship, "gun", knee + V(0, -.035, 0), ankle + V(0, .030, 0), (.026, .020), side=t, width=.005)
    top, bottom = p(.414, .270), p(.458, .120)
    chunk(ship, "paint", top, bottom, (.046, .019), side=t, width=.008)
    down = unit(bottom - top)
    out = unit(r - down * float(down @ r))
    for k in (.14, .86):
        for side in (-.028, .028):
            stud(ship, top + (bottom - top) * k + t * side + out * .023, out, .0065, "steel")
    for side in (-.020, .020):
        rod(ship, "steel", knee + t * side, p(.425, .262, side), .012, 8)
        rod(ship, "steel", ankle + t * side + V(0, .040, 0), p(.446, .136, side), .012, 8)

    ship.part(f"foot_{leg}", pivot=ankle)
    drum(ship, ankle, t, .046, .056, body="paint", rim="paint", hub="steel")
    slab(ship, "orange", p(.428, .052), (.096, .050, .085), yaw=a, width=.007, ch=.2)
    slab(ship, "yellow", p(.442, .008), (.138, .016, .170), yaw=a, width=.004, ch=.2)
    slab(ship, "dark", p(.442, .029), (.130, .028, .162), yaw=a, width=.006, ch=.25)
    for side in (-.040, 0, .040):
        slab(ship, "iron", p(.497, .043, side), (.028, .022, .046), yaw=a, width=.004, ch=0)
    slab(ship, "iron", p(.374, .045), (.090, .024, .030), yaw=a, width=.004, ch=0)
    PARENTS[f"shin_{leg}"] = f"leg_{leg}"
    PARENTS[f"foot_{leg}"] = f"shin_{leg}"

write(ship, "siege_droid", PARENTS, glow=(.55, .9, 1.0))
