"""The fusion submarine: a white hammerhead with two glass sensor pods, four hatches and a glowing finned drive."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "fusion_submarine", (0.52, 0.31, 1.004))


k.cool_drives()


def section(w, lo, hi):
    m = (lo + hi) / 2
    return [(0, lo), (w * .62, lo + .004), (w, m - .02), (w * .97, m + .025), (w * .64, hi)]


body = k.Loft([(-.34, section(.048, .045, .130)), (-.25, section(.058, .030, .145)), (-.14, section(.098, .012, .150)),
               (.08, section(.100, .010, .148)), (.17, section(.078, .016, .140)), (.33, section(.066, .026, .122)),
               (.38, section(.060, .030, .114))])
ship.part("hull")
body.skin(ship, ["deck", "wood", "paint", "blade"], deck="blade", ends="paint")
body.line(ship, "rope", 2.0, .0022, -.34, .37)
body.line(ship, "rope", 3.0, .0018, -.34, .37)
# owner saddle over the neck
body.panel(ship, "blue", .17, .34, 2.6, 4, out=.004)
zs = [.17, .25, .33]
for a, b in zip(zs[:-1], zs[1:]):
    q = [V(s * (body.half(z) + .002), body.deck_y(z) + .004, z) for z, s in ((a, 1), (b, 1), (b, -1), (a, -1))]
    k.face(ship, "blue", q, (0, 0, (a + b) / 2))
    ship.tube("rope", [q[1], q[2]], .0018, 3)
    k.rivets(ship, [q[0] + (q[3] - q[0]) * t + V(0, .002, .004) for t in np.linspace(.06, .94, 7)], .005, "mast")

# the hammer head
for s in (1, -1):
    low = [(0, .335), (s * .085, .345), (s * .185, .375), (s * .185, .455), (s * .09, .472), (0, .485)]
    top = [(0, .345), (s * .080, .355), (s * .180, .385), (s * .180, .445), (s * .085, .455), (0, .465)]
    mid = [(x, z) for x, z in low]
    k.prism(ship, "paint", low, .040, mid, .075, bottom="deck")
    k.prism(ship, "paint", mid, .075, top, .105, top="blade")
    ship.tube("gold", [V(s * .092, .1065, .356), V(s * .092, .1065, .452)], .0042, 4, (True, True))
    ship.tube("gold", [V(s * .095, .076, .473), V(s * .165, .076, .460)], .0042, 4, (True, True))
    ship.tube("rope", [V(s * .040, .106, .348), V(s * .040, .106, .462)], .0016, 3)
    # sensor pod: white drum, yellow collar, glass eye
    x, y = s * .200, .075
    zz = [.350, .362, .385, .455, .475]
    ship.tube("paint", [V(x, y, z) for z in zz], [.028, .046, .055, .055, .048], 22, (True, False))
    ship.tube("gold", [V(x, y, .350), V(x, y, .364)], [.032, .049], 22, (True, False))
    ship.tube("wood", [V(x, y, .473), V(x, y, .486)], [.049, .045], 22, (False, False))
    ship.tube("iron", [V(x, y, .484 + .030 * math.sin(a)) for a in (0, .5, 1.0, 1.4, math.pi / 2)],
              [.042 * math.cos(a) + .001 for a in (0, .5, 1.0, 1.4, math.pi / 2)], 22, (False, True))
    ship.box("blade", (x - s * .012, y + .022, .511), (.010, .006, .004))
    k.slab(ship, "wood", x, y + .050, .415, .034, .012, .052, .7, top="iron")
    ship.box("gold", (x + s * .053, y, .435), (.014, .022, .034))
    ship.tube("rope", [V(x + math.cos(a) * .0555, y + math.sin(a) * .0555, .385) for a in np.linspace(0, math.tau, 15)], .0018, 3)

# shoulders easing the neck into the head, and the head's fittings
for s in (1, -1):
    fillet = [(s * .055, .275), (s * .125, .358), (s * .050, .362)]
    k.prism(ship, "paint", fillet, .040, k.shrink(fillet, .82), .100, top="blade", bottom="deck")
    for x, z in ((.135, .425), (.060, .440)):
        k.hatch(ship, s * x, .105, z, .034, .030, "wood", "paint", .007)
    k.rivets(ship, [(s * x, .1065, .447 - .0 * x) for x in np.linspace(.02, .17, 12)], .0045, "mast")
    k.rivets(ship, [(s * x, .1065, .362 + .24 * x) for x in np.linspace(.02, .17, 12)], .0045, "mast")
    for z in np.linspace(-.22, .14, 7):
        ship.box("gold", body.at(z, 2.9, s, .004), (.006, .006, .018))
        ship.box("iron", body.at(z, .7, s, .004), (.008, .012, .026))
    for z in (-.12, .0, .12):
        ship.tube("rope", [body.at(z, t, s, .002) for t in (1.0, 2.0, 3.0, 3.9)], .0018, 3)

# the four hatches along the spine
for z in (.11, .025, -.06, -.145):
    ship.silo((0, body.deck_y(z) + .001, z), .028)
    with ship.hatch_lid((-.049, body.deck_y(z) + .002, z), (0, 0, 1)):
        k.hatch(ship, 0, body.deck_y(z) + .001, z, .098, .070, "gold", "paint", .016)
    ship.box("deck", (0, body.deck_y(z) + .003, z - .042), (.085, .004, .006))
# flank doors, strips and vents
for s in (1, -1):
    body.panel(ship, "gold", -.10, .05, 2.42, 2.62, out=.004, sides=(s,))
    body.panel(ship, "red", -.34, -.16, .9, 1.35, out=.005, sides=(s,))
    body.panel(ship, "wood", -.04, .08, 1.1, 1.9, out=.003, sides=(s,))
    for z in (-.13, .085):
        ship.tube("gold", [body.at(z, t, s, .004) for t in (.8, 1.8, 2.8)], .0035, 4)
        ship.tube("gold", [body.at(z - .035, t, s, .004) for t in (.8, 1.8, 2.8)], .0035, 4)
        ship.tube("gold", [body.at(z - .035, 2.8, s, .004), body.at(z, 2.8, s, .004)], .0035, 4)
    k.grille(ship, "red", body.at(.22, 1.5, s, .004), V(0, 0, .085), V(0, .016, 0), (s, 0, 0), 3)
    k.grille(ship, "gold", body.at(-.21, 2.45, s, .004), V(0, 0, .050), V(0, .022, 0), (s, .3, 0), 4)
    ship.box("gold", body.at(.18, 2.2, s, .006), (.014, .016, .026))
    k.rivets(ship, [body.at(z, 3.1, s, .002) for z in np.linspace(-.24, .15, 16)], .0045, "mast")
    k.rivets(ship, [body.at(z, 1.9, s, .002) for z in np.linspace(-.20, .15, 14)], .0045, "mast")
    ship.tube("gold", [V(s * .020, body.deck_y(z) + .003, z) for z in (-.29, -.21)], .0045, 4, (True, True))

# the drive: collar with hazard ribs round a glowing reactor
CY = .09
ship.tube("wood", [V(0, CY, -.325), V(0, CY, -.385)], [.064, .072], 16, (True, False))
ship.tube("iron", [V(0, CY, -.385), V(0, CY, -.420)], [.072, .064], 16)
for i in range(20):
    a = math.tau * i / 20
    r = V(math.cos(a), math.sin(a), 0)
    ship.tube("red", [V(0, CY, -.384) + r * .074, V(0, CY, -.420) + r * .066], .006, 4, (True, True))
ship.tube("drive", [V(0, CY, z) for z in (-.405, -.435, -.458, -.468)], [.052, .045, .028, .004], 14)
for s in (1, -1):
    k.grille(ship, "drive", (s * .056, .052, -.27), V(0, 0, .07), V(0, .018, 0), (s, -.3, 0), 3)


def fin(direction, root_r, span, tip_chord=.040):
    d = unit(V(*direction))
    n = unit(np.cross(d, V(0, 0, 1))) * .007
    c = V(0, CY, 0)
    a = c + d * root_r + V(0, 0, -.285)
    b = c + d * root_r + V(0, 0, -.385)
    e = c + d * (root_r + span) + V(0, 0, -.490)
    f = c + d * (root_r + span) + V(0, 0, -.490 + tip_chord)
    quad = [a, b, e, f]
    mid = sum(quad) / 4
    for s in (1, -1):
        k.face(ship, "paint", [p + n * s for p in quad], mid)
        # owner tip over the outer third
        g, h = f + (a - f) * .34, e + (b - e) * .34
        k.face(ship, "blue", [f + n * s * 1.25, e + n * s * 1.25, h + n * s * 1.25, g + n * s * 1.25], mid)
        ship.tube("rope", [a + (b - a) * .5 + n * s, f + (e - f) * .5 + n * s], .0016, 3)
    for i in range(4):
        p, q = quad[i], quad[(i + 1) % 4]
        k.face(ship, "deck", [p + n, q + n, q - n, p - n], mid)
    ship.tube("gold", [a, f], .0085, 5, (True, True))
    ship.tube("gold", [f, e], .006, 4, (True, True))


fin((.16, 1, 0), .055, .165)
fin((1, .32, 0), .058, .165)
fin((-1, .32, 0), .058, .165)
fin((.80, -.40, 0), .055, .120)
fin((-.80, -.40, 0), .055, .120)

ship.part("hull")  # the sensor pods' eyes, where its rail guns fire from
for s in (1, -1):
    ship.marker(f"muzzle_{'port' if s > 0 else 'starboard'}", V(s * .200, .075, .515))
ship.part("hull")  # the reactor's glow: the boat runs low, so it wakes rather than flames
ship.exhaust("wake", V(0, CY, -.455), .060, .22)
# a periscope that lies wholly inside the hull until it is raised
with ship.moving("periscope", (0, body.deck_y(.175) - .030, .175), travel=(0, .105, 0)):
    py = body.deck_y(.175) - .030
    ship.tube("mast", [V(0, py - .055, .175), V(0, py + .010, .175)], .0075, 8)
    ship.box("dark", (0, py + .016, .178), (.020, .016, .024))
    ship.box("glow", (0, py + .016, .191), (.014, .009, .002))
k.centre(ship)
ship.write(output("fusion_submarine"))
