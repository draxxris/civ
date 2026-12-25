"""The nuclear submarine: a fat round hull, a forward sail with planes, a long owner-coloured missile casing behind it."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "nuclear_submarine", (0.356, 0.465, 1.038))
CY = .112
R = [(-.47, .022), (-.40, .050), (-.30, .080), (-.20, .098), (-.08, .105), (.28, .105), (.38, .100), (.43, .090),
     (.47, .070), (.494, .040), (.503, .004)]
hull = k.Round(ship, R, CY)
at, radius = hull.at, hull.radius

ship.part("hull")
hull.sheet("paint", -.47, .503, na=22)
ship.poly("dark", [at(-.47, a) for a in range(0, 360, 30)])
top_y = lambda z: CY + radius(z) + .002
# walking deck forward and aft of the sail
for z0, z1, w in ((.20, .455, .040), (-.40, -.29, .026)):
    zs = np.linspace(z0, z1, 7)
    half = lambda z: min(w, radius(z) * .50)
    for a, b in zip(zs[:-1], zs[1:]):
        pts = [at(z, s * math.degrees(math.asin(half(z) / radius(z))), .003) for z, s in ((a, 1), (b, 1), (b, -1), (a, -1))]
        mid = [V(0, top_y(a) + .002, a), V(0, top_y(b) + .002, b)]
        k.face(ship, "wood", [pts[0], pts[1], mid[1], mid[0]], (0, CY, (a + b) / 2))
        k.face(ship, "wood", [mid[0], mid[1], pts[2], pts[3]], (0, CY, (a + b) / 2))
for z in (.355, -.305):
    hull.hoop(z, .010, 150, .005)
for s in (1, -1):
    # the yellow waterline stripe and the flank seams
    ship.tube("gold", [at(z, s * 116, .002) for z in np.linspace(-.42, .495, 34)], .0055, 4, (True, True))
    ship.tube("rope", [at(z, s * 68, .001) for z in np.linspace(-.40, .46, 26)], .0018, 3)
    for z in (-.14, .02, .20):
        hull.seam("rope", z, .0018, *((55, 180) if s > 0 else (-180, -55)))
    # rows of round scuttles
    for z in (.285, .262, .239, .085, .068, .051, .034, -.07, -.087, -.104, -.20, -.217):
        p, q = at(z, s * 62, -.001), at(z, s * 62, .004)
        ship.tube("dark", [p, q], .0062, 8, (False, True))
    # access doors
    for z, a, l in ((.245, 98, .045), (-.135, 92, .048)):
        ship.box("mast", at(z, s * a, -.001), (.010, .040, l + .008))
        ship.box("iron", at(z, s * a, .001), (.010, .030, l))
    k.rivets(ship, [at(z, s * 82, .001) for z in np.linspace(-.34, .44, 30)], .0046, "mast")
    k.rivets(ship, [at(z, s * 135, .001) for z in np.linspace(-.34, .44, 22)], .0046, "mast")
    ship.box("iron", at(.455, s * 100, .001), (.006, .008, .050))
for z in (.435, -.41):
    hull.seam("rope", z, .002)

# the missile casing: chamfered owner-coloured flanks, a pale lid with four round hatches
low = [(-.062, -.275), (.062, -.275), (.090, -.215), (.090, .115), (-.090, .115), (-.090, -.215)]
mid = k.shrink(low, .985)
top = [(-.040, -.245), (.040, -.245), (.062, -.195), (.062, .110), (-.062, .110), (-.062, -.195)]
CB, CT = CY + .045, CY + .150
k.prism(ship, "blue", low, CB, mid, CY + .110)
k.prism(ship, "blue", mid, CY + .110, top, CT, top="paint")
for a, b in zip(low, low[1:] + low[:1]):
    ship.tube("gold", [V(a[0] * 1.02, CY + .058, a[1]), V(b[0] * 1.02, CY + .058, b[1])], .0058, 4, (True, True))
for a, b in zip(top, top[1:] + top[:1]):
    ship.tube("blade", [V(a[0], CT, a[1]), V(b[0], CT, b[1])], .0040, 4, (True, True))
for s in (1, -1):
    for z in (-.19, -.07, .04):
        ship.tube("rope", [V(s * .0915, CY + .060, z), V(s * .0895, CY + .110, z), V(s * .063, CT + .001, z)], .0022, 3)
for z in (-.185, -.105, -.025, .055):
    ship.silo((0, CT, z), .030)
    with ship.hatch_lid((-.036, CT + .002, z), (0, 0, 1)):
        ship.tube("mast", [V(0, CT - .003, z), V(0, CT + .011, z)], .036, 18, (False, True))
        ship.tube("blade", [V(0, CT + .011, z), V(0, CT + .017, z)], .027, 18, (False, True))
        ship.tube("iron", [V(0, CT + .017, z), V(0, CT + .021, z)], .007, 8, (False, True))
        for i in range(8):
            t = math.tau * i / 8
            ship.box("iron", (math.cos(t) * .031, CT + .012, z + math.sin(t) * .031), (.0045, .004, .0045), skip={(1, -1)})

# the sail
SZ = .165
base = CY + .085
plan = [(-.030, SZ - .062), (.030, SZ - .062), (.046, SZ - .030), (.046, SZ + .030), (.032, SZ + .058),
        (.012, SZ + .070), (-.012, SZ + .070), (-.032, SZ + .058), (-.046, SZ + .030), (-.046, SZ - .030)]
collar = k.shrink(plan, 1.14)
k.prism(ship, "gold", collar, base, collar, CY + .118, top="deck")
ST = CY + .228
k.prism(ship, "paint", plan, CY + .112, k.shrink(plan, .93), ST, top="wood")
brim = k.shrink(plan, .97)
for a, b in zip(brim, brim[1:] + brim[:1]):
    ship.tube("blade", [V(a[0], ST, a[1]), V(b[0], ST, b[1])], .0050, 4, (True, True))
for dy in (.170, .192):
    ship.box("dark", (0, CY + dy, SZ + .0675), (.030, .009, .006))
    for s in (1, -1):
        ship.box("dark", (s * .026, CY + dy, SZ + .060), (.020, .009, .006), axes=[V(.80, 0, -s * .60), V(0, 1, 0), V(s * .60, 0, .80)])
for s in (1, -1):
    for z in (-.028, -.008, .012):
        ship.box("iron", (s * .0445, CY + .190, SZ + z), (.004, .012, .012))
    k.hatch(ship, s * .015, ST, SZ - .030, .022, .028, "mast", "wood", .006)
    # sail planes
    o = [(s * .042, SZ - .020), (s * .125, SZ - .012), (s * .125, SZ + .016), (s * .042, SZ + .030)]
    y0, y1 = CY + .160, CY + .172
    k.prism(ship, "blade", o, y0, o, y1, bottom="deck")
    tip = [(s * .118, SZ - .015), (s * .132, SZ - .014), (s * .132, SZ + .019), (s * .118, SZ + .019)]
    k.prism(ship, "gold", tip, y0 - .002, tip, y1 + .002, bottom="gold")
# periscopes and aerials
ship.part("radar_1", pivot=(.012, ST, SZ + .030))
ship.tube("mast", [V(.012, ST, SZ + .030), V(.012, ST + .066, SZ + .030)], .0085, 8)
ship.tube("dark", [V(.012, ST + .062, SZ + .026), V(.012, ST + .080, SZ + .032), V(.012, ST + .078, SZ + .050)],
          .011, 8, (True, True))
ship.tube("red", [V(.012, ST + .086, SZ + .030), V(.012, ST + .102, SZ + .030)], [.006, .003], 6, (True, True))
ship.parents["radar_1"] = "periscope_1"
with ship.moving("periscope", (.012, ST, SZ + .030), travel=(0, .075, 0)):
    ship.tube("mast", [V(.012, ST - .095, SZ + .030), V(.012, ST + .002, SZ + .030)], .0072, 8)
ship.part("hull")
for x, z, h in ((-.018, .000, .115), (-.016, .042, .048), (.022, -.012, .040)):
    ship.tube("iron", [V(x, ST, SZ + z), V(x, ST + h * .6, SZ + z)], .0055, 6)
    ship.tube("iron", [V(x, ST + h * .6, SZ + z), V(x, ST + h, SZ + z)], .0028, 5, (False, True))
    ship.tube("deck", [V(x, ST, SZ + z), V(x, ST + .010, SZ + z)], .010, 8, (False, True))

# fittings on the deck
for z, w in ((.415, .020), (-.345, .030)):
    k.hatch(ship, 0, top_y(z), z, w, .028, "red", "red", .007)
ship.tube("dark", [V(0, top_y(.445) - .004, .445), V(0, top_y(.445) + .010, .445)], [.017, .011], 12, (False, True))
for x in (-.010, .010):
    k.hatch(ship, x, top_y(.285), .285, .014, .030, "red", "red", .006)

# tail planes, rudders and the screw
for s in (1, -1):
    o = [(s * .030, -.405), (s * .165, -.440), (s * .165, -.405), (s * .050, -.340)]
    k.prism(ship, "blade", o, CY - .007, o, CY + .007, bottom="deck")
    tip = [(s * .155, -.443), (s * .178, -.447), (s * .178, -.406), (s * .155, -.401)]
    k.prism(ship, "gold", tip, CY - .009, tip, CY + .009, bottom="gold")
for d, h in ((1, .165), (-1, .112)):
    quad = [V(0, CY + d * .025, -.335), V(0, CY + d * h, -.410), V(0, CY + d * h, -.452), V(0, CY + d * .025, -.425)]
    for x in (.008, -.008):
        k.face(ship, "paint", [p + V(x, 0, 0) for p in quad], (0, CY, -.39))
    for i in range(4):
        a, b = quad[i], quad[(i + 1) % 4]
        k.face(ship, "gold" if i == 1 else "wood", [a + V(.008, 0, 0), b + V(.008, 0, 0), b - V(.008, 0, 0), a - V(.008, 0, 0)],
               (0, CY + d * .06, -.40))
    ship.tube("gold", [quad[1], quad[2]], .010, 4, (True, True))
ship.tube("gold", [V(0, CY, -.462), V(0, CY, -.486)], .028, 14, (True, True))
k.screw(ship, "propeller_1", (0, CY, -.505), .085, 5)

k.centre(ship)
ship.write(output("nuclear_submarine"))
