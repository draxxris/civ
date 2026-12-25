"""The fusion transport: a catamaran with four orange-capped cargo pods on its deck and the wheelhouse aft."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "fusion_transport", (0.45, 0.374, 0.976))


k.cool_drives()


def section(w, keel, sheer):
    h = sheer - keel
    return [(0, keel), (w * .70, keel + h * .06), (w, keel + h * .30), (w * 1.02, keel + h * .66), (w * .86, sheer)]


STATIONS = [(-.46, section(.052, .022, .108)), (-.38, section(.064, .002, .110)), (.20, section(.064, .000, .108)),
            (.34, section(.058, .004, .106)), (.43, section(.040, .024, .104)), (.50, section(.010, .062, .098))]
ship.part("hull")
for s in (1, -1):
    hull = k.Loft(STATIONS, s * .148)
    hull.skin(ship, ["red", "wood", "paint", "blade"], deck="paint", ends="wood")
    hull.line(ship, "red", 1.0, .0045, out=.002)
    hull.line(ship, "rope", 2.0, .0020, out=.002)
    hull.line(ship, "gold", 3.0, .0050, .20, .50, out=.002)
    hull.line(ship, "gold", 4.0, .0062, lift=.002)
    for side in (1, -1):
        for z in (-.30, -.14, .02, .18, .33):
            ship.tube("rope", [hull.at(z, t, side, .002) for t in (1.0, 2.0, 3.0, 4.0)], .0018, 3)
        k.rivets(ship, [hull.at(z, 2.75, side, .002) for z in np.linspace(-.38, .36, 16)], .0046, "iron")
    out = s
    k.grille(ship, "red", hull.at(.05, 2.45, out, .004), V(0, 0, .085), V(0, .012, 0), (out, .1, 0), 2, "gold")
    k.grille(ship, "red", hull.at(-.34, 2.4, out, .004), V(0, 0, .035), V(0, .020, 0), (out, .1, 0), 1, "wood")
    ship.tube("dark", [hull.at(.34, 2.2, out, 0), hull.at(.34, 2.2, out, .006)], .016, 10, (False, True))
    # foredeck fittings: a yellow bow loop, hatch, cleats
    y = hull.deck_y
    k.hatch(ship, s * .148, y(.37), .37, .044, .050, "wood", "paint", .008)
    k.grille(ship, "mast", (s * .148, y(.425) + .004, .425), V(.024, 0, 0), V(0, 0, .024), (0, 1, 0), 3, "deck")
    ship.tube("gold", [V(s * .148 + x, y(z) + .011, z) for x, z in ((-.030, .405), (-.012, .462), (0, .475), (.012, .462), (.030, .405))],
              .0048, 5, (True, True))
    ship.tube("gold", [V(s * .148, .066, .495), V(s * .148, .100, .508)], .007, 6, (True, True))
    for x in (-.032, .032):
        ship.tube("gold", [V(s * .148 + x, y(.33), .33), V(s * .148 + x, y(.33) + .016, .33)], .006, 6, (False, True))

# a small drive mouth in each pontoon's flat stern
for s in (1, -1):
    x = s * .148
    ship.tube("iron", [V(x, .060, -.455), V(x, .060, -.462)], .030, 12, (False, False))
    ship.tube("drive", [V(x, .060, -.460), V(x, .060, -.4615)], [.024, .012], 12, (False, True))
    ship.exhaust("fusion", V(x, .060, -.463), .032, .34)

# the deck across both hulls
deck = [(-.205, -.455), (.205, -.455), (.218, -.40), (.218, .24), (.188, .285), (-.188, .285), (-.218, .24), (-.218, -.40)]
k.prism(ship, "paint", deck, .092, deck, .128, top="wood", bottom="deck")
for a, b in zip(deck, deck[1:] + deck[:1]):
    ship.tube("gold", [V(a[0], .128, a[1]), V(b[0], .128, b[1])], .0072, 4, (True, True))
    ship.tube("gold", [V(a[0], .096, a[1]), V(b[0], .096, b[1])], .0042, 4, (True, True))
TOP = .128
for s in (1, -1):
    k.rail(ship, [(s * .208, TOP, z) for z in (-.43, -.33, -.24)], .038, "mast", .045, .0028)
    k.rail(ship, [(s * .210, TOP, z) for z in (-.16, .06, .24)], .034, "mast", .056, .0026)
    k.rail(ship, [(s * .200, TOP, -.445), (s * .100, TOP, -.445)], .034, "mast", .04, .0025)
    ship.box("gold", (s * .165, TOP + .002, .06), (.035, .004, .36))
k.grille(ship, "glow", (0, .082, .272), V(.055, 0, 0), V(0, .030, 0), (0, -.2, 1), 3, "iron")
ship.box("iron", (0, .085, .268), (.062, .036, .014))


def pod(x, z):
    w, h, y0 = .120, .092, TOP + .010
    ship.box("deck", (x, TOP + .004, z), (w + .020, .008, .172))
    ring = [(-.5, .08), (-.5, .62), (-.34, .92), (-.16, 1.0), (.16, 1.0), (.34, .92), (.5, .62), (.5, .08),
            (.34, 0), (-.34, 0)]

    def loop(dz, f):
        return [V(x + px * w * f, y0 + h / 2 + (py - .5) * h * f, z + dz) for px, py in ring]

    def shell(cells, z0, z1, f0, f1):
        a, b = loop(z0, f0), loop(z1, f1)
        inside = V(x, y0 + h / 2, z + (z0 + z1) / 2)
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            k.face(ship, cells, [a[i], a[j], b[j], b[i]], inside)

    shell("paint", -.052, .052, 1.0, 1.0)
    with ship.plating.bare():
        for d in (1, -1):
            shell("gold", d * .052, d * .068, 1.10, 1.10)
            shell("red", d * .068, d * .083, 1.0, .82)
            for zz, ff in ((d * .052, 1.10), (d * .068, 1.10)):
                k.face(ship, "gold", loop(zz, ff), (x, y0 + h / 2, z + zz - d * .004 * (1 if zz == d * .068 else -1)))
            k.face(ship, "red", loop(d * .083, .82), (x, y0 + h / 2, z))
            ship.box("gold", (x, y0 + h / 2, z + d * .084), (.012, h * .80, .006))
            ship.box("iron", (x, y0 + h * .62, z + d * .086), (.030, .010, .006))
    k.hatch(ship, x, y0 + h - .003, z, .038, .052, "wood", "paint", .007)
    for s in (1, -1):
        ship.box("mast", (x + s * w * .505, y0 + h * .42, z), (.006, .020, .060))
        for dz in (-.03, .03):
            ship.box("iron", (x + s * w * .36, y0 + h * .985, z + dz), (.014, .008, .012))


for x in (-.087, .087):
    for z in (.155, -.045):
        pod(x, z)

# the wheelhouse
HZ = -.30
base = TOP
o1 = k.octagon(0, HZ, .330, .195, .40)
k.prism(ship, "paint", o1, base, k.shrink(o1, .96), base + .045, top="wood")
ledge = k.shrink(o1, 1.03)
k.prism(ship, "gold", ledge, base + .045, ledge, base + .055, top="deck")
o2 = k.octagon(0, HZ, .312, .180, .45)
k.prism(ship, "dark", o2, base + .055, k.shrink(o2, .90), base + .100, top="paint")
for a, b in zip(o2, k.shrink(o2, .90)):
    ship.tube("blade", [V(a[0], base + .055, a[1]), V(b[0], base + .100, b[1])], .0050, 4, (True, True))
roof = k.shrink(o2, .93)
crown = k.shrink(o2, .66)
k.prism(ship, "paint", roof, base + .100, crown, base + .128, top="blade")
# owner panels on the two sides of the roof
for s in (1, -1):
    o = [(s * .066, HZ - .088), (s * .152, HZ - .050), (s * .152, HZ + .050), (s * .066, HZ + .088)]
    top = [(s * .060, HZ - .058), (s * .108, HZ - .035), (s * .108, HZ + .035), (s * .060, HZ + .058)]
    k.prism(ship, "blue", o, base + .101, top, base + .135)
    k.grille(ship, "glow", (s * .064, base + .026, HZ + .096), V(.040, 0, 0), V(0, .026, 0), (0, 0, 1), 3, "iron") if s > 0 else None
    k.grille(ship, "mast", (s * .164, base + .024, HZ), V(0, 0, .045), V(0, .018, 0), (s, 0, 0), 4, "deck")
    k.rail(ship, [(s * .192, TOP, HZ - .10), (s * .200, TOP, HZ + .075)], .042, "gold", .045, .0028)
with ship.plating.bare():
    o3 = k.octagon(0, HZ - .008, .100, .095, .30)
    k.prism(ship, "paint", o3, base + .128, k.shrink(o3, .85), base + .150, top="wood")
    t = base + .150
    for x, z, w, l in ((-.022, HZ + .018, .030, .022), (.024, HZ - .020, .022, .028), (.022, HZ + .020, .020, .018)):
        k.slab(ship, "mast", x, t, z, w, .012, l, .8)
ship.part("radar_1", pivot=(0, t, HZ - .012))
ship.tube("mast", [V(0, t, HZ - .012), V(0, t + .022, HZ - .012)], .012, 10, (False, True))
ship.tube("blade", [V(0, t + v, HZ - .012) for v in (.020, .032, .044, .052, .055)], [.022, .027, .021, .011, .002], 14, (True, False))
ship.part("hull")
for x in (-.052, .052):
    z = HZ - .035
    ship.tube("mast", [V(x, t - .004, z), V(x, t + .045, z)], .0058, 6)
    ship.tube("iron", [V(x, t + .045, z), V(x, t + .080, z)], .0030, 5)
    ship.tube("glow", [V(x, t + .078, z), V(x, t + .096, z)], [.0065, .003], 8, (True, True))
    k.slab(ship, "mast", x, t + .022, z, .026, .012, .018, .8)

k.centre(ship)
ship.write(output("fusion_transport"))
