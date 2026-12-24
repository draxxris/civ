"""The assault mech: a broad riveted torso with owner-colour shoulder pods, two six-tube launchers on a turret ring, and
two stout legs with drum knees and split-toed feet."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, drum, flat, hose, lathe, piston, plate,  # noqa: E402
                       rod, skin, slab, studs, stud, torus, unit, v3, vent, write)

TAU = math.tau
ship = Ship()
ship.part("torso", pivot=(0, .40, 0))
KW = dict(width=.012, lift=.0035, seam=.0036, rivet=.0062, edge=.16, rivet_cell="steel")


def sec(z, hw, y0, y1, cx=.05, cy=.055):
    return [V(-hw + cx, y0, z), V(hw - cx, y0, z), V(hw, y0 + cy, z), V(hw, y1 - cy, z), V(hw - cx, y1, z),
            V(-hw + cx, y1, z), V(-hw, y1 - cy, z), V(-hw, y0 + cy, z)]


# the white centre hull
skin(ship, "paint", [sec(-.215, .165, .475, .675), sec(-.165, .200, .435, .725), sec(-.025, .200, .435, .725)],
     rivets=.6, **KW)
skin(ship, "paint", [sec(-.025, .200, .435, .725), sec(.135, .200, .435, .722), sec(.215, .165, .455, .665)],
     ends=(False, True), rivets=.6, **KW)
# the chin: an eight-sided snout
skin(ship, "paint", [sec(.200, .135, .450, .682, .055, .075), sec(.300, .085, .490, .635, .035, .045)], ends=(False, True), rivets=.6, **KW)
decal(ship, "orange", (0, .690, .245), (0, 1, .15), Z, .055, .024, .010)
decal(ship, "steel", (0, .702, .245), (0, 1, .15), Z, .032, .006, .004)
decal(ship, "orange", (0, .520, .300), Z, Y, .125, .026, .008)
decal(ship, "steel", (0, .520, .309), Z, Y, .110, .005, .003)
for s in (1, -1):
    decal(ship, "orange", (s * .165, .480, .206), (s * .5, -.1, .8), Y, .055, .038, .010)
    decal(ship, "iron", (s * .167, .480, .216), (s * .5, -.1, .8), Y, .026, .016, .004)
# roof plates
plate(ship, "paint", [V(-.13, .734, -.02), V(.13, .734, -.02), V(.12, .733, .10), V(-.12, .733, .10)], Y, width=.010,
      rivets=.09, rivet=.0055, rivet_cell="steel")
decal(ship, "orange", (.125, .730, .135), Y, Z, .055, .045, .006)
slab(ship, "gun", (.125, .742, .135), (.036, .018, .028), width=.004, ch=0)

# the belly and hip block
slab(ship, "paint", (0, .415, .015), (.205, .095, .27), width=.009, rivets=.14, rivet=.0055)
decal(ship, "iron", (0, .415, .153), Z, Y, .075, .030, .008)
decal(ship, "steel", (0, .415, .162), Z, Y, .050, .008, .004)
rod(ship, "gun", (-.175, .385, -.02), (.175, .385, -.02), .048, 12)
for s in (1, -1):
    for k in range(3):
        torus(ship, "iron", (s * (.115 + k * .017), .385, -.02), X, .050, .007, 8, 3)

# ---------------------------------------------------------------------- the shoulder pods
for s in (1, -1):
    def pod(z, x0, x1, y0, y1, c=.045):
        pts = [(x0, y0), (x1 - c * .7, y0), (x1, y0 + c * .7), (x1, y1 - c), (x1 - c, y1), (x0, y1)]
        return [V(s * x, y, z) for x, y in pts]

    skin(ship, "blue", [pod(-.215, .196, .285, .500, .700), pod(-.170, .196, .325, .470, .735),
                        pod(-.038, .196, .325, .470, .735)], rivets=.6, **KW)
    skin(ship, "blue", [pod(-.034, .196, .325, .470, .735), pod(.095, .196, .325, .470, .735)], ends=(False, False),
         rivets=.6, **KW)
    skin(ship, "blue", [pod(.099, .196, .320, .470, .730), pod(.175, .196, .300, .495, .690),
                        pod(.235, .196, .262, .515, .655, .030)], ends=(False, True), rivets=.6, **KW)
    # lamps on the pod's front, a strap on its flank
    for y in (.548, .600):
        decal(ship, "orange", (s * .235, y, .238), Z, Y, .022, .038, .008)
        decal(ship, "iron", (s * .235, y, .247), Z, Y, .008, .020, .003)
    decal(ship, "orange", (s * .328, .565, .040), (s, 0, 0), Y, .065, .018, .008)
    decal(ship, "steel", (s * .337, .565, .040), (s, 0, 0), Y, .048, .005, .003)

# the warning roundel on the right pod
c = V(-.328, .618, -.085)
lathe(ship, "white", c, (-1, 0, 0), [(0, .044), (.004, .043)], 18, caps=(False, True))
torus(ship, "orange", c + V(-.005, 0, 0), X, .037, .0065, 18, 4)
u = unit(V(0, 1, 1))
chunk(ship, "orange", c + V(-.007, 0, 0) - u * .033, c + V(-.007, 0, 0) + u * .033, (.0035, .006), side=X, width=.002,
      lift=.001)
decal(ship, "iron", c + V(-.006, .002, -.002), (-1, 0, 0), V(0, 1, -1), .012, .040, .003)
# orange stores box and two exhaust pipes at the rear of the right pod
slab(ship, "orange", (-.345, .535, -.195), (.072, .105, .120), width=.008, ch=.2)
for z in (-.225, -.165):
    decal(ship, "amber", (-.383, .545, z), (-1, 0, 0), Y, .012, .065, .006)
for y, z in ((.648, -.175), (.640, -.215)):
    barrel(ship, (-.300, y, z), (-1, 0, 0), [("iron", 0, .040, .025), ("gun", .036, .068, .029)], 12, bore=.018)
# antennae and their bases
for x, z, lean in ((-.255, -.015, -.01), (.255, -.150, .04)):
    slab(ship, "light", (x, .748, z), (.050, .024, .050), width=.005, ch=.35)
    rod(ship, "light", (x, .755, z), (x, .780, z), .014, 10)
    disc(ship, "orange", (x, .780, z), Y, .009, 10)
    rod(ship, "iron", (x, .770, z - .01), (x + lean, .875, z - .030), .0045, 6)
    rod(ship, "iron", (x + lean * .8, .850, z - .025), (x + lean, .880, z - .031), .008, 6)

# ---------------------------------------------------------------------- the turret and its launchers
lathe(ship, "paint", (0, .722, -.075), Y, [(0, .125), (.022, .120), (.024, .095), (.048, .090), (.050, .070),
                                            (.062, .065)], 20, shades=[.4, 1, .45, 1, .5, 1])
ship.part("turret_1", pivot=(0, .784, -.075))
slab(ship, "paint", (0, .800, -.075), (.13, .040, .12), width=.007, ch=.4)
rod(ship, "gun", (-.10, .840, -.085), (.10, .840, -.085), .022, 10)
for s in (1, -1):
    # the yellow yoke carrying this launcher
    chunk(ship, "yellow", (s * .058, .780, -.035), (s * .165, .780, -.035), (.018, .014), side=Y, width=.004)
    for dz in (-.028, .022):
        chunk(ship, "yellow", (s * .098, .768, -.035 + dz), (s * .098, .842, -.035 + dz * .5), (.018, .010),
              width=.004)
    disc(ship, "gun", (s * .117, .820, -.035), (s, 0, 0), .014, 6)

for i, s in enumerate((-1, 1), 1):
    ship.part(f"barrel_{i}", pivot=(s * .175, .875, -.085))
    cx, cy = s * .178, .918

    def box_at(z, hw, hh, c=.034):
        pts = [(-hw + c, -hh), (hw - c, -hh), (hw, -hh + c), (hw, hh - c), (hw - c, hh), (-hw + c, hh),
               (-hw, hh - c), (-hw, -hh + c)]
        return [V(cx + x, cy + y, z) for x, y in pts]

    skin(ship, "paint", [box_at(-.225, .110, .080), box_at(-.070, .112, .082)],
         rivets=.6, **KW)
    skin(ship, "white", [box_at(-.066, .112, .082), box_at(.040, .112, .082)], ends=(False, False), rivets=.6, **KW)
    # the yellow face frame and the plate behind the tubes
    outer, inner = box_at(.072, .120, .090, .040), box_at(.072, .100, .070, .030)
    back = box_at(.035, .120, .090, .040)
    for k in range(8):
        m = (k + 1) % 8
        flat(ship, "yellow", [outer[k], outer[m], inner[m], inner[k]], Z)
        out = (outer[k] + outer[m]) / 2 - V(cx, cy, .072)
        flat(ship, "yellow", [back[k], back[m], outer[m], outer[k]], out, shade=[.3, .3, .95, .95])
        flat(ship, "amber", [inner[k], inner[m], inner[m] - V(0, 0, .012), inner[k] - V(0, 0, .012)], -out, shade=.4)
    flat(ship, "light", box_at(.060, .100, .070, .030), Z)
    for row, y in enumerate((-.033, .033)):
        for col, x in enumerate((-.062, 0, .062)):
            at = V(cx + x, cy + y, .058)
            lathe(ship, "steel", at, Z, [(0, .030), (.016, .028), (.017, .021), (.004, .020)], 10,
                  shades=[.3, 1, .9, .2], caps=(False, False))
            flat(ship, "dark", [at + V(math.cos(TAU * k / 8) * .0205, math.sin(TAU * k / 8) * .0205, .004)
                                for k in range(8)], Z)
    ship.marker(f"muzzle_{i}", (cx, cy, .078))
    # the grey roll bar over the outer side and the rear
    o = cx + s * .128
    for z in (-.190, .005):
        hose(ship, "steel", [(cx + s * .050, cy + .088, z), (o - s * .02, cy + .098, z), (o, cy + .072, z),
                             (o, cy - .075, z), (o - s * .025, cy - .092, z)], .0095, 6, 1, rib_cell="gun")
    for dy in (.090, -.088):
        rod(ship, "steel", (o - s * .012, cy + dy, -.190), (o - s * .012, cy + dy, .005), .0085, 6)
    decal(ship, "orange", (cx + s * .114, cy, -.145), (s, 0, 0), Y, .032, .085, .008)
    for z in (-.14, -.03):
        decal(ship, "steel", (cx, cy + .086, z), Y, Z, .060, .012, .004)
    decal(ship, "amber", (cx - s * .03, cy + .086, -.205), Y, Z, .030, .040, .006)
rod(ship, "iron", (-.292, .985, -.205), (-.292, 1.085, -.205), .0045, 6)
rod(ship, "amber", (-.292, .975, -.205), (-.292, 1.000, -.205), .010, 6)

# ---------------------------------------------------------------------- legs
for name, s, dz in (("leg_r", -1, .015), ("leg_l", 1, -.015)):
    hip = V(s * .245, .392, -.035 + dz)
    knee = V(s * .270, .232, .000 + dz)
    ankle = V(s * .278, .098, -.045 + dz)
    out = V(s, 0, 0)
    ship.part(name, pivot=hip)
    drum(ship, hip + out * .02, X, .064, .050, body="paint", rim="steel", hub="light", faces=(s,))
    # the yellow fender over the hip
    fend = [(-.085, .012), (-.050, .060), (.045, .066), (.092, .030)]
    for (z0, y0), (z1, y1) in zip(fend[:-1], fend[1:]):
        chunk(ship, "yellow", hip + V(s * .025, y0, z0), hip + V(s * .025, y1, z1), (.064, .011), width=.005)
    # thigh: a box of riveted plates
    chunk(ship, "paint", hip + V(0, -.012, .012), knee + V(0, .024, .004), (.058, .062), (.052, .058), width=.008,
          ch=.25)
    for k in range(3):
        at = hip + (knee - hip) * (.22 + k * .28) + V(s * .060, 0, .045)
        plate(ship, "light", [at + V(0, -.018, -.040), at + V(0, -.018, .016), at + V(0, .018, .020),
                              at + V(0, .018, -.036)], out, width=.006, lift=.004)
        stud(ship, at + V(s * .006, 0, -.028), out, .0062, "steel")
        stud(ship, at + V(s * .006, 0, .008), out, .0062, "steel")
    ship.part(f"shin_{name[-1]}", pivot=knee)
    # knee: a dark ribbed drum with yellow hubs and a yellow guard below
    drum(ship, knee, X, .052, .070, body="gun", rim="yellow", hub="steel")
    for dx in (-.03, .03):
        torus(ship, "iron", knee + V(dx, 0, 0), X, .052, .006, 10, 3)
    chunk(ship, "yellow", knee + V(-.070, -.030, .058), knee + V(.070, -.030, .058), (.012, .024),
          side=(0, 1, .5), width=.005)
    chunk(ship, "yellow", knee + V(s * .066, -.005, -.045), knee + V(s * .066, .065, -.060), (.018, .028),
          width=.005)
    # shin box with a blue stripe
    top, low = knee + V(0, -.040, -.012), ankle + V(0, .000, .004)
    chunk(ship, "paint", top, low, (.055, .048), (.062, .056), width=.008, ch=.25, rivets=.3, rivet=.0055,
          rivet_cell="steel")
    m = top + (low - top) * .72
    chunk(ship, "blue", m + V(-.068, 0, 0) * 1 + V(0, 0, .056), m + V(.068, 0, .056), (.006, .012), side=Y,
          width=.003, lift=.001)
    chunk(ship, "blue", m + V(s * .064, 0, -.052), m + V(s * .064, 0, .054), (.006, .012), side=Y, width=.003,
          lift=.001)
    ship.part(f"foot_{name[-1]}", pivot=ankle)
    drum(ship, ankle + V(s * .045, -.008, .002), X, .042, .030, body="yellow", rim="yellow", hub="steel", faces=(s,))
    lx, lz = ankle[0], ankle[2]
    slab(ship, "gun", (lx, .055, lz), (.092, .070, .085), width=.006, ch=.3)
    # two front toes and a heel, each a sloped block on an orange sole
    for dx, z0, z1, w, h in ((-.043, lz + .030, lz + .150, .066, .066), (.043, lz + .030, lz + .150, .066, .066),
                             (0, lz - .030, lz - .120, .090, .056)):
        x = lx + dx
        d = 1 if z1 > z0 else -1
        chunk(ship, "orange", (x, .006, z0), (x, .006, z1), (w / 2 + .004, .006), ch=0, width=.003, lift=0)
        low_ = [V(x - w / 2, .012, z0), V(x + w / 2, .012, z0), V(x + w / 2, .012, z1), V(x - w / 2, .012, z1)]
        high = [V(x - w * .42, h, z0), V(x + w * .42, h, z0), V(x + w * .40, h * .52, z1 - d * .010),
                V(x - w * .40, h * .52, z1 - d * .010)]
        skin(ship, "paint", [low_, high], ends=(False, True), width=.006, lift=.002, edge=.2)
        stud(ship, (x, h * .80, z0 + (z1 - z0) * .45), (0, 1, d * .25), .0065, "steel")
    piston(ship, ankle + V(-s * .045, .09, -.055), (lx - s * .045, .060, lz - .080), .013)

write(ship, "assault_mech", {"barrel_1": "turret_1", "barrel_2": "turret_1", "turret_1": "torso", "shin_l": "leg_l",
                             "shin_r": "leg_r", "foot_l": "shin_l", "foot_r": "shin_r"})
