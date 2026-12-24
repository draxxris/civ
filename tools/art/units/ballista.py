"""The ballista: a braced post on a cross of timbers, a plank trough with blue sides that turns on it, two rope torsion
posts with brass caps, and a great iron-banded bow across the front strung back to two pegs."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_siege import (Ship, V, X, Y, Z, band, disc, flat, lashing, lathe, plate, pole, rope_line, stud,  # noqa: E402
                       timber, torus, unit, v3, write)

from kit_mechs import shift  # noqa: E402

TAU = math.tau
RISE = .095  # how far the whole stock stands above the plan it is laid out on
ship = Ship()

# ---------------------------------------------------------------------- the pedestal
ship.part("base", pivot=(0, 0, 0))
for d in (X, -X, Z, -Z):
    across = V(d[2], 0, -d[0])
    timber(ship, "brown", d * .030 + V(0, .030, 0), d * .315 + V(0, .030, 0), .066, .056)
    # the brace up to the post
    timber(ship, "amber", d * .205 + V(0, .055, 0), d * .058 + V(0, .315, 0), .042, .042, ends=None)
    # iron shoes, studded
    timber(ship, "gun", d * .258 + V(0, .031, 0), d * .322 + V(0, .031, 0), .078, .062, ends="gun")
    for k, at in ((0, .276), (1, .306)):
        stud(ship, d * at + V(0, .064, 0), Y, .010, "steel")
    for s in (1, -1):
        stud(ship, d * .292 + across * s * .040 + V(0, .032, 0), across * s, .010, "steel")
    face_out = unit(d * .26 + Y * .147)  # the brace's outer face
    stud(ship, d * .183 + V(0, .094, 0) + face_out * .022, face_out, .0095, "steel")
pole(ship, "amber", (0, .004, 0), (0, .392 + RISE, 0), .064, .058, sides=16)
band(ship, (0, .082, 0), Y, .072, .022, sides=16, studs=8, turn=.39)
band(ship, (0, .325, 0), Y, .075, .024, sides=16, studs=8)
band(ship, (0, .372 + RISE, 0), Y, .068, .012, sides=16, studs=0)

# ---------------------------------------------------------------------- the stock
ship.part("turret_1", pivot=(0, .392, 0))
pole(ship, "brown", (0, .390, 0), (0, .424, 0), .105, sides=20)
timber(ship, "amber", (0, .405, -.075), (0, .405, .075), .165, .040)
# the trough's floor in three planks
for x in (-.072, 0, .072):
    timber(ship, "amber", (x, .440, -.355), (x, .440, .355), .068, .030)
for s in (1, -1):
    x = s * .132
    timber(ship, "brown", (x, .464, -.375), (x, .464, .370), .050, .092, ends="amber")
    # blue side panels in two courses of two
    for z0, z1 in ((-.345, -.085), (.050, .340)):
        for y0, y1 in ((.433, .465), (.467, .500)):
            q = [V(s * .160, y0, z0), V(s * .160, y0, z1), V(s * .160, y1, z1), V(s * .160, y1, z0)]
            plate(ship, "blue", q, V(s, 0, 0), width=.008, lift=.004, seam=.0028, edge=.14)
    # brass rails over and under them
    for y in (.421, .513):
        timber(ship, "yellow", (s * .154, y, -.380), (s * .154, y, .374), .026, .022, ends="yellow")
        for k in range(6):
            stud(ship, V(s * .168, y, -.34 + k * .134), V(s, 0, 0), .0068, "steel")
    timber(ship, "yellow", (x, .518, .318), (x, .518, .380), .058, .016, ends="yellow")
    timber(ship, "yellow", (x, .518, -.386), (x, .518, -.320), .058, .016, ends="yellow")
    for z in (-.352, .346):
        stud(ship, V(x, .528, z), Y, .009, "steel")
# the slider's peg and the rear latch
pole(ship, "dark", (0, .455, .020), (0, .545, .020), .012, .009, sides=8)
band(ship, (0, .462, .020), Y, .022, .006, studs=0)
disc(ship, "gun", (0, .546, .020), Y, .012, 8)
timber(ship, "amber", (0, .465, -.345), (0, .555, -.385), .045, .030)
timber(ship, "yellow", (0, .545, -.381), (0, .575, -.394), .052, .040, ends="yellow")
pole(ship, "iron", (-.045, .562, -.372), (.045, .562, -.372), .008, sides=8)

# the two torsion posts
for s in (1, -1):
    x, z = s * .170, -.030
    timber(ship, "brown", (x, .385, z), (x, .535, z), .068, .082, up=(0, 0, 1), ends="amber")
    for y in (.405, .515):
        stud(ship, V(x + s * .036, y, z - .022), V(s, 0, 0), .009, "steel")
        stud(ship, V(x + s * .036, y, z + .022), V(s, 0, 0), .009, "steel")
    lathe(ship, "yellow", (x, .532, z), Y, [(0, .050), (.006, .058), (.020, .055), (.024, .044)], 18,
          shades=[.45, 1, 1, .5])
    band(ship, (x, .570, z), Y, .057, .018, sides=16, studs=4, turn=.3)
    lathe(ship, "tan", (x, .584, z), Y, [(0, .038), (.150, .038)], 14, shades=[.5, .5], caps=(False, False))
    for k in range(9):
        torus(ship, "tan", (x, .595 + k * .0162, z), Y, .040, .0095, 16, 5, shade=lambda t: .88 + .12 * math.sin(t * 9))
    band(ship, (x, .748, z), Y, .055, .014, sides=16, studs=4, turn=.3)
    lathe(ship, "yellow", (x, .760, z), Y, [(0, .047), (.005, .052), (.040, .052), (.046, .046)], 18,
          shades=[.45, 1, 1, .5], caps=(False, False))
    band(ship, (x, .782, z), Y, .057, .011, sides=16, studs=4, turn=1.1)
    lathe(ship, "yellow", (x, .804, z), Y, [(0, .050), (.022, .046), (.030, .032), (.032, .001)], 10,
          shades=[.6, 1, 1, 1])
    # the winch knob outside each post
    lathe(ship, "gun", (x + s * .032, .468, z), (s, 0, 0), [(0, .032), (.012, .030), (.016, .018)], 12,
          shades=[.45, 1, .8])
    pole(ship, "brown", (x + s * .044, .468, z), (x + s * .100, .468, z), .012, sides=8)
# the crossbar tying their heads
pole(ship, "brown", (-.170, .760, -.030), (.170, .760, -.030), .026, sides=12)
for s in (1, -1):
    band(ship, (s * .108, .760, -.030), X, .033, .012, studs=4)

# the rear pegs the strings are drawn to
for s in (1, -1):
    timber(ship, "brown", (s * .130, .465, -.285), (s * .178, .465, -.285), .062, .066, up=(0, 1, 0))
    pole(ship, "amber", (s * .160, .465, -.285), (s * .278, .465, -.285), .023, .021, sides=10)
    band(ship, (s * .192, .465, -.285), X, .031, .011, studs=4)
    band(ship, (s * .256, .465, -.285), X, .027, .006, studs=0)
    pole(ship, "yellow", (s * .276, .465, -.285), (s * .296, .465, -.285), .022, sides=10)
timber(ship, "brown", (-.135, .462, .352), (.135, .462, .352), .060, .075, up=(0, 1, 0))

# ---------------------------------------------------------------------- the bow
for s, name in ((1, "arm_l"), (-1, "arm_r")):
    ship.part(name, pivot=(s * .120, .462, .380))
    pts = [V(s * x, .462, z) for x, z in ((.000, .398), (.085, .410), (.175, .412), (.262, .386), (.340, .340),
                                          (.420, .322), (.492, .326))]
    radii = [.036, .035, .033, .030, .027, .024, .022]
    for i in range(len(pts) - 1):
        pole(ship, "brown", pts[i], pts[i + 1], radii[i], radii[i + 1], sides=10, caps=False)
    for i, r in ((1, .046), (3, .040), (4, .035)):
        band(ship, pts[i], pts[i + 1] - pts[i - 1], r, .020, sides=12, studs=4)
    tip = unit(pts[-1] - pts[-2])
    band(ship, pts[-1] - tip * .022, tip, .030, .012, studs=0)
    pole(ship, "amber", pts[-1] - tip * .006, pts[-1] + tip * .044, .024, .022, sides=10)
    rope_line(ship, pts[-1] - tip * .022 + V(0, .026, 0), V(s * .286, .486, -.285), .0042, "cream")
ship.part("turret_1")
ship.marker("muzzle_1", (0, .478, .400))

shift(ship, ["turret_1", "arm_l", "arm_r"], (0, RISE, 0))
write(ship, "ballista", {"arm_l": "turret_1", "arm_r": "turret_1"})
