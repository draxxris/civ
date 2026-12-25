"""The fusion cruiser: a sharp white hull with owner armour, a great sensor ring on struts, a twin gun forward."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
import side_plates  # noqa: E402
from panel_plates import stud  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "fusion_cruiser", (0.449, 0.435, 0.978))


k.cool_drives()
k.soften_seams()
ship.plating.seams.add("wood")  # its deck and flank seams are drawn in the grey


def section(w, keel, sheer):
    h = sheer - keel
    return [(0, keel), (w * .62, keel + h * .03), (w, keel + h * .36), (w * .99, keel + h * .68), (w * .72, sheer)]


hull = k.Loft([(-.40, section(.135, .030, .140)), (-.30, section(.160, .006, .158)), (-.06, section(.168, .000, .160)),
               (.15, section(.146, .000, .158)), (.30, section(.096, .016, .158)), (.42, section(.046, .056, .163)),
               (.50, section(.004, .130, .172))])
ship.part("hull")
hull.skin(ship, ["deck", "paint", "paint", "blade"], deck="paint", ends="paint")
y = hull.deck_y
# owner armour along the shoulders: raised plates whose edges round down into the hull
for z0, z1 in ((-.19, -.072), (-.060, .060), (.072, .19)):
    side_plates.plate(ship, "blue", hull.at, z0, z1, 2.4, 3.96, (3,), lift=.010, bevel=.012, edge=.9)
    for s in (1, -1):
        k.rivets(ship, [hull.at(z, 2.66, s, .0105) for z in np.linspace(z0 + .018, z1 - .018, 4)], .0045, "wood")
        k.rivets(ship, [hull.at(z, 3.78, s, .0105) for z in np.linspace(z0 + .018, z1 - .018, 4)], .0045, "wood")
        # domed heads along the panel's head and foot, on its own raised face
        for t in (2.62, 3.78):
            for z in np.linspace(z0 + .018, z1 - .018, 4):
                at = hull.at(z, t, s, .0100)
                stud(ship, at, hull.at(z, t, s, 1.0) - hull.at(z, t, s, 0.0), ship.plating.look.skin["rivet"], "mast")
hull.line(ship, "gold", 1.0, .0075, out=.003)
hull.line(ship, "wood", 2.0, .0016, out=.001)
hull.line(ship, "blade", 4.0, .0040, lift=.002)
for s in (1, -1):
    # the yellow stripe climbing the bow
    path = [(.20, 1.05), (.235, 2.1), (.30, 2.7), (.39, 3.75), (.485, 3.85)]
    ship.tube("gold", [hull.at(z, t, s, .004) for z, t in path], .0085, 4, (True, True))
    k.grille(ship, "red", hull.at(-.04, 1.5, s, .006), V(0, 0, .120), V(0, .022, 0), (s, -.3, 0), 2, "wood")
    k.grille(ship, "dark", hull.at(.19, 1.55, s, .005), V(0, 0, .050), V(0, .034, 0), (s, -.3, 0), 1, "mast")
    for z, t in ((.235, 3.0), (-.12, 1.6)):
        p = hull.at(z, t, s, .004)
        ship.tube("red", [p, p + V(s * .006, .002, 0)], .016, 12, (False, True))
        ship.tube("dark", [p + V(s * .006, .002, 0), p + V(s * .008, .0026, 0)], .006, 8, (False, True))
    k.rivets(ship, [hull.at(z, 2.15, s, .002) for z in np.linspace(-.36, .20, 26)], .004, "wood")
    k.rivets(ship, [hull.at(z, 3.7, s, .002) for z in np.linspace(.21, .46, 12)], .004, "wood")
    for z in (-.33, -.19, .12, .24, .36):
        ship.tube("wood", [hull.at(z, t, s, .001) for t in (1.0, 2.0, 3.0, 4.0)], .0016, 3)
    # stern wing stubs
    o = [(s * .135, -.385), (s * .215, -.372), (s * .215, -.300), (s * .140, -.215)]
    k.prism(ship, "paint", o, .050, o, .078, top="blade", bottom="deck")
    ship.tube("gold", [V(s * .137, .064, -.386), V(s * .217, .064, -.373), V(s * .217, .064, -.300)], .0075, 4, (True, True))
    k.slab(ship, "paint", s * .155, .076, -.315, .050, .042, .072, .72, top="wood")
    ship.tube("red", [V(s * .180, .097, -.315), V(s * .187, .097, -.315)], .013, 10, (False, True))
    # antennae on the stubs
    ship.tube("iron", [V(s * .150, .118, -.320), V(s * .150, .136, -.320)], .016, 8, (False, True))
    k.slab(ship, "mast", s * .150, .134, -.315, .034, .014, .024, .8)
    ship.tube("iron", [V(s * .150, .134, -.325), V(s * .150, .215, -.325)], .0032, 5, (False, True))
    ship.tube("iron", [V(s * .156, .141, -.305), V(s * .156, .147, -.275)], .0045, 6, (True, True))

# the two drives, their glowing mouths raked up and aft
for s in (1, -1):
    k.drive(ship, s * .072, -.466, .098, .030, .122, glow="drive")
    ship.exhaust("fusion", V(s * .072, .076, -.452), .042, .40, (0, .12, -1))
ship.tube("gold", [V(-.098, .142, -.398), V(-.055, .142, -.398), V(-.040, .120, -.401)], .0055, 4, (True, True))
ship.tube("gold", [V(.098, .142, -.398), V(.055, .142, -.398), V(.040, .120, -.401)], .0055, 4, (True, True))

# four aft hatches
for x in (-.046, .046):
    for z in (-.335, -.245):
        s = math.copysign(1, x)
        ship.silo((x, y(z), z), .026)
        with ship.hatch_lid((x + s * .040, y(z), z), (0, 0, -s)):
            k.hatch(ship, x, y(z) - .001, z, .080, .076, "wood", "paint", .016)
        for dz in (-.02, .02):
            ship.box("gold", (x + math.copysign(.042, x), y(z) + .012, z + dz), (.012, .010, .014))
# deck seams and small fittings
for z in (-.385, -.19, -.12, .16, .23, .37):
    ship.tube("wood", [V(-hull.half(z) * .93, y(z) + .001, z), V(hull.half(z) * .93, y(z) + .001, z)], .0018, 3)
for s in (1, -1):
    ship.tube("wood", [V(s * hull.half(z) * .62, y(z) + .001, z) for z in (.17, .28, .38, .47)], .0018, 3)
    k.rivets(ship, [V(s * hull.half(z) * .84, y(z) + .002, z) for z in np.linspace(.20, .45, 14)], .004, "wood")
    k.hatch(ship, s * .040, y(.19), .19, .034, .042, "wood", "deck", .007)
    k.slab(ship, "wood", s * .048, y(-.165) - .002, -.165, .048, .022, .075, .8, top="paint")

# the ring's bed and struts
RZ, RY = .015, y(0) + .120
base = y(RZ)
ship.tube("wood", [V(0, base - .004, RZ), V(0, base + .022, RZ)], [.092, .080], 20, (False, True))
ship.tube("gold", [V(0, base + .022, RZ), V(0, base + .028, RZ)], .060, 20, (False, True))
for a in (45, 135, 225, 315):
    d = V(math.sin(math.radians(a)), 0, math.cos(math.radians(a)))
    foot = V(0, base + .026, RZ) + d * .056
    head = V(0, RY - .004, RZ) + d * .155
    side = V(d[2], 0, -d[0]) * .012
    for s in (1, -1):
        ship.tube("mast", [foot + side * s, head + side * s], .0075, 6)
    ship.tube("gold", [foot + (head - foot) * .42, foot + (head - foot) * .60], .016, 8, (True, True))
    ship.box("deck", head, (.040, .030, .040))
    k.slab(ship, "wood", foot[0], base + .018, foot[2], .034, .022, .034, .7, top="gold")

# the ring: a white band with yellow trim
N = 40


def rp(a, r, yy):
    return V(math.sin(a) * r, yy, RZ + math.cos(a) * r)


profile = [(.150, RY - .016), (.184, RY - .016), (.188, RY + .012), (.178, RY + .026), (.156, RY + .026),
           (.146, RY + .010)]
for i in range(N):
    a, b = math.tau * i / N, math.tau * (i + 1) / N
    centre = (rp(a, .167, RY + .004) + rp(b, .167, RY + .004)) / 2
    for j, (p, q) in enumerate(zip(profile, profile[1:] + profile[:1])):
        cell = ["deck", "mast", "paint", "paint", "paint", "wood"][j]
        k.face(ship, cell, [rp(a, *p), rp(b, *p), rp(b, *q), rp(a, *q)], centre)
for r, yy, thick in ((.190, RY - .001, .0085), (.167, RY + .0275, .0040), (.147, RY + .012, .0030)):
    ship.tube("gold", [rp(a, r, yy) for a in np.linspace(0, math.tau, N + 1)], thick, 4)
for i in range(8):
    a = math.tau * (i + .5) / 8
    d, t = V(math.sin(a), 0, math.cos(a)), V(math.cos(a), 0, -math.sin(a))
    ship.box("wood", rp(a, .190, RY + .004), (.026, .036, .016), axes=[t, V(0, 1, 0), d])
    ship.box("gold", rp(a, .199, RY + .004), (.014, .014, .006), axes=[t, V(0, 1, 0), d])
    ship.tube("rope", [rp(a + .2, r, yy) for r, yy in profile[1:6]], .0018, 3)
for a in (.8, 2.4, 4.0, 5.5):
    ship.tube("iron", [rp(a, .170, RY + .024), rp(a, .170, RY + .060)], .0030, 4, (False, True))

# central mast with dome
ship.part("radar_1", pivot=(0, base + .028, RZ))
h = base + .028
ship.tube("deck", [V(0, h, RZ), V(0, h + .050, RZ)], [.030, .018], 10, (False, True))
for a in range(0, 360, 60):
    d = V(math.sin(math.radians(a)), 0, math.cos(math.radians(a)))
    ship.tube("mast", [V(0, h, RZ) + d * .040, V(0, h + .060, RZ) + d * .016], .0038, 5)
ship.tube("iron", [V(0, h + .050, RZ), V(0, h + .110, RZ)], .011, 8, (False, True))
ship.tube("mast", [V(0, h + .082, RZ), V(0, h + .092, RZ)], .028, 12, (True, True))
ys = [h + .108, h + .128, h + .146, h + .158, h + .163]
ship.tube("blade", [V(0, v, RZ) for v in ys], [.030, .032, .025, .013, .002], 14, (True, False))
ship.tube("mast", [V(0, h + .162, RZ), V(0, h + .178, RZ)], .019, 10, (True, True))
ship.tube("iron", [V(0, h + .178, RZ), V(0, h + .245, RZ)], .0030, 5, (False, True))

# the twin gun forward
TZ = .275
ship.part("hull")
ty = y(TZ)
ship.tube("red", [V(0, ty - .004, TZ), V(0, ty + .012, TZ)], .068, 18, (False, True))
ship.tube("paint", [V(0, ty + .012, TZ), V(0, ty + .022, TZ)], .062, 18, (False, True))
ship.part("turret_1", pivot=(0, ty, TZ))
ship.tube("iron", [V(0, ty + .022, TZ), V(0, ty + .032, TZ)], .046, 16, (False, True))
with ship.plating.turret():
    k.slab(ship, "gold", 0, ty + .030, TZ - .008, .086, .042, .085, .75, top="paint")
    k.slab(ship, "mast", 0, ty + .064, TZ - .028, .044, .020, .040, .7, top="wood")
    for s in (1, -1):
        k.slab(ship, "wood", s * .048, ty + .034, TZ, .020, .030, .056, .8, top="iron")
        with ship.elevating((0, ty + .060, TZ + .024)):
            k.barrel(ship, (s * .022, ty + .060, TZ + .024), (0, .17, 1), .205, .0078, "mast")
        ship.tube("iron", [V(s * .022, ty + .050, TZ - .030), V(s * .022, ty + .062, TZ + .030)], .011, 8, (True, True))

k.centre(ship)
ship.write(output("fusion_cruiser"))
