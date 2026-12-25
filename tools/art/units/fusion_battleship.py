"""The fusion battleship: a broad armoured dreadnought, beige deck, three twin turrets, a tiered citadel and glowing side pods."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "fusion_battleship", (0.488, 0.374, 1.561))


# the hull is two thirds as long again, so each turret has its own stretch of deck and no gun reaches the next one; the
# citadel keeps its plan
RIGID = [(-.060, .200)]
F = k.stretcher(RIGID, 1.66)


k.cool_drives()


def section(w, keel, sheer):
    h = sheer - keel
    return [(0, keel), (w * .70, keel + h * .05), (w * .90, keel + h * .34), (w * 1.04, keel + h * .66), (w, sheer)]


hull = k.Loft([(-.455, section(.120, .040, .132)), (-.36, section(.162, .008, .132)), (-.12, section(.180, .000, .134)),
               (.12, section(.176, .000, .136)), (.27, section(.128, .006, .142)), (.38, section(.072, .030, .152)),
               (.47, section(.022, .072, .166)), (.50, section(.008, .100, .172))], cuts=[e for span in RIGID for e in span])
ship.part("hull")
hull.skin(ship, ["deck", "wood", "paint", "paint"], deck="cream", ends="wood")
y = hull.deck_y
hull.line(ship, "gold", 4.0, .0075, -.455, .50, lift=.003)
hull.line(ship, "gold", 1.0, .0055, out=.002)
hull.line(ship, "rope", 2.0, .0022, out=.002)
hull.line(ship, "rope", 3.0, .0022, out=.002)
# prow prongs
for s in (1, -1):
    ship.tube("gold", [hull.at(.38, 4, s, 0) + V(0, .006, 0), V(s * .030, .175, .47), V(s * .026, .200, .535)],
              [.011, .010, .004], 4, (True, True))
    ship.tube("red", [hull.at(.42, 1.6, s, .002), hull.at(.48, 2.6, s, .002)], .007, 4, (True, True))


def glow_strip(at, size, axes=None):
    ship.box("iron", at, (size[0] * 1.0 + .002, size[1] + .010, size[2] + .010), axes=axes)
    ship.box("glow", np.asarray(at) + V(math.copysign(.0025, at[0]), 0, 0), size, axes=axes)


# side hull details: armour plates, vents, slits and rivets
for s in (1, -1):
    for z, w in ((-.37, .06), (-.29, .06), (.11, .07), (.20, .05)):
        p = hull.at(z, 2.9, s, .006)
        ship.box("blade", p, (.014, .052, w))
        glow_strip(p + V(s * .009, .002, 0), (.004, .010, w * .62))
    for z in (-.20, -.04, .02, .29):
        ship.box("red", hull.at(z, 3.4, s, .004), (.008, .018, .026))
    k.rivets(ship, [hull.at(z, 3.85, s, .003) for z in np.linspace(-.43, .44, 22)], .005, "iron")
    k.rivets(ship, [hull.at(z, 1.2, s, .003) for z in np.linspace(-.40, .40, 18)], .0048, "mast")
    for z in (-.39, -.25, -.08, .07, .23, .34):
        ship.tube("rope", [hull.at(z, t, s, .002) for t in (1.0, 2.0, 3.0, 4.0)], .002, 3)
    # the two engine sponsons on each side
    for z0, z1, w in ((-.33, -.14, .075), (-.05, .12, .068)):
        x0, x1 = s * .150, s * (.165 + w)
        o = [(x0, z0), (x1 - s * .022, z0), (x1, z0 + .035), (x1, z1 - .045), (x1 - s * .035, z1), (x0, z1)]
        k.prism(ship, "paint", k.shrink(o, .88), .002, o, .030, bottom="deck")
        k.prism(ship, "wood", o, .030, o, .050)
        k.prism(ship, "paint", o, .050, k.shrink(o, .80), .094, top="blade")
        for i in range(4):
            ship.box("iron", (x1 + s * .001, .040, z0 + .048 + i * .024), (.006, .014, .012))
        ship.tube("gold", [V(x1 - s * .001, .0505, z0 + .035), V(x1 - s * .001, .0505, z1 - .045)], .0045, 4, (True, True))
        k.grille(ship, "drive", (x1 - s * .006, .066, (z0 + z1) / 2 - .025), V(0, 0, .058), V(0, .017, 0), (s, .45, 0), 3)
        k.hatch(ship, x1 - s * .045, .093, z0 + .05, .038, .045, "wood", "paint", .009)
        k.grille(ship, "red", (x1 - s * .042, .097, z1 - .065), V(.030, 0, 0), V(0, 0, .040), (0, 1, 0), 3)
        ship.tube("iron", [V(s * .19, .055, z1 - .005), V(s * .19, .055, z1 + .022)], .022, 10, (False, True))
    # between the sponsons: a recess with ducts
    for z in (-.115, -.095, -.075):
        ship.tube("iron", [V(s * .165, .030, z), V(s * .165, .090, z)], .0075, 6)
    ship.box("gold", (s * .190, .112, -.085), (.022, .016, .085))

# stern: two wing blocks and drive mouths
for s in (1, -1):
    o = [(s * .060, -.500), (s * .150, -.470), (s * .185, -.400), (s * .120, -.395), (s * .060, -.420)]
    k.prism(ship, "paint", o, .030, k.shrink(o, .86), .100, top="blade", bottom="deck")
    ship.tube("gold", [V(s * .062, .070, -.501), V(s * .150, .070, -.471), V(s * .187, .070, -.402)], .006, 4, (True, True))
    k.grille(ship, "drive", (s * .105, .048, -.488), V(s * .060, 0, .020), V(0, .022, 0), (s * .32, 0, -.95), 3)
    k.grille(ship, "drive", (s * .170, .052, -.436), V(s * .022, 0, .045), V(0, .020, 0), (s * .9, 0, -.44), 2)
for x in (-.030, .030):
    k.grille(ship, "drive", (x, .068, -.459), V(.045, 0, 0), V(0, .028, 0), (0, 0, -1), 3, "gold")

# deck plating
for z in (-.40, -.22, -.02, .17, .33):
    ship.tube("rope", [V(-hull.half(z) * .93, y(z) + .001, z), V(hull.half(z) * .93, y(z) + .001, z)], .0018, 3)
for s in (1, -1):
    ship.tube("rope", [V(s * hull.half(z) * .60, y(z) + .001, z) for z in (-.43, -.30, -.12, .12, .27, .38)], .0018, 3)
    for x, z, w, l in ((.128, -.38, .030, .050), (.135, -.20, .028, .045), (.132, .16, .028, .050), (.052, .37, .024, .034),
                       (.140, -.01, .024, .060)):
        k.hatch(ship, s * x, y(z), z, w, l, "wood", "paint", .009)
    k.hatch(ship, s * .115, y(.09), .09, .022, .032, "red", "red", .007)
    k.rail(ship, [(s * hull.half(z) * .95, y(z), z) for z in (.29, .38, .45)], .018, "mast", .035, .0018)
k.hatch(ship, 0, y(.43), .43, .026, .030, "gold", "deck", .006)


def turret(name, on, z, raise_, facing):
    base = y(on)
    ship.part("hull")
    ship.tube("iron", [V(0, base - .004, z), V(0, base + .010, z)], [.096, .092], 18, (False, True))
    ship.tube("glow", [V(0, base + .010, z), V(0, base + .014, z)], .080, 18, (False, True))
    if raise_:
        ship.tube("wood", [V(0, base + .010, z), V(0, base + raise_, z)], .072, 12, (False, True))
    b = base + max(raise_, .012)
    ship.part(name, pivot=(0, b, z))
    f = facing

    def at(x, dz):
        return (x, z + f * dz)

    ship.tube("deck", [V(0, b, z), V(0, b + .012, z)], .072, 18, (True, True))
    with ship.plating.turret():
        low = [at(-.070, -.064), at(.070, -.064), at(.096, -.020), at(.086, .050), at(.050, .068), at(-.050, .068),
               at(-.086, .050), at(-.096, -.020)]
        k.prism(ship, "paint", low, b + .010, k.shrink(low, .97), b + .036)
        k.prism(ship, "paint", k.shrink(low, .97), b + .036, k.shrink(low, .70, -f * .006), b + .066, top="blade")
        k.hatch(ship, -.030 * f, b + .065, z - f * .020, .032, .040, "wood", "paint", .008)
        k.grille(ship, "mast", (.028 * f, b + .069, z - f * .018), V(.028, 0, 0), V(0, 0, .040), (0, 1, 0), 4)
        for s in (1, -1):
            ship.box("gold", (s * .090, b + .036, z - f * .005), (.012, .026, .030))
            ship.box("iron", (s * .097, b + .036, z - f * .005), (.004, .014, .018))
            # the gun: mantlet and one barrel on each side of the face
            k.slab(ship, "paint", s * .040, b + .018, z + f * .068, .042, .040, .040, .8)
            with ship.elevating((0, b + .039, z + f * .082)):
                k.barrel(ship, (s * .040, b + .039, z + f * .082), (0, .055, f), .175, .0115, "gold", 10)
            k.rivets(ship, [V(s * .060, b + .052, z + f * d) for d in (-.035, .000, .035)], .006, "iron")
    ship.part("hull")


# the citadel: tiers of armour with owner roofs and lit window bands
base = y(.05)


def tier(o, y0, y1, top_f, cell="paint", top="wood", sides=None, dz=0.0):
    k.prism(ship, cell, o, y0, k.shrink(o, top_f, dz), y1, top=top, side_cells=sides)


def window_band(o, at_y, h=.007, cell="glow"):
    for i in range(len(o)):
        a, b = V(o[i][0], at_y, o[i][1]), V(o[(i + 1) % len(o)][0], at_y, o[(i + 1) % len(o)][1])
        d = unit(b - a)
        length = np.linalg.norm(b - a)
        n = np.cross(d, V(0, 1, 0))
        ship.box(cell, (a + b) / 2, (length * .62, h, .006), axes=[d, V(0, 1, 0), n])


o1 = k.octagon(0, .055, .232, .214, .30)
tier(o1, base - .004, base + .048, .96, "cream", "wood")
window_band(k.shrink(o1, .99), base + .016)
o2 = k.octagon(0, .060, .214, .192, .30)
tier(o2, base + .048, base + .092, .72, "blue", "blade",
     ["blue", "blue", "blue", "blue", "paint", "blue", "blue", "blue"])
for a, b in zip(o2, o2[1:] + o2[:1]):
    ship.tube("gold", [V(a[0], base + .049, a[1]), V(b[0], base + .049, b[1])], .0045, 4, (True, True))
for x, z in o2:
    ship.tube("rope", [V(x, base + .050, z), V(x * .72, base + .092, .060 + (z - .060) * .72)], .0028, 4)
o3 = k.octagon(0, .062, .116, .108, .34)
tier(o3, base + .092, base + .122, .92, "cream", "wood")
window_band(k.shrink(o3, .99), base + .108, .010)
o4 = k.shrink(o3, .82)
tier(o4, base + .122, base + .142, .85, "gold", "paint")
o5 = k.shrink(o3, .60)
tier(o5, base + .142, base + .164, .8, "paint", "blade")
window_band(k.shrink(o5, .98), base + .150, .007, "dark")
# fore block and aft funnels of the citadel
k.slab(ship, "cream", 0, base, .165, .098, .050, .055, .7, top="paint")
glow_at = V(0, base + .022, .194)
ship.box("glow", glow_at, (.050, .010, .006))
for s in (1, -1):
    k.slab(ship, "wood", s * .060, base + .040, -.020, .048, .050, .052, .75, top="iron")
    ship.box("red", (s * .087, base + .058, -.020), (.006, .022, .030))
    k.hatch(ship, s * .075, base + .048, .115, .026, .030, "paint", "wood", .008)
k.rail(ship, [(x, base + .122, z) for x, z in k.shrink(o3, .96) + k.shrink(o3, .96)[:1]], .016, "mast", .03, .0016)

# mast and radar arrays
top = base + .164
ship.tube("mast", [V(0, top, .050), V(0, top + .050, .050)], [.009, .006], 8, (False, True))
ship.part("radar_1", pivot=(0, top + .048, .050))
ship.tube("iron", [V(0, top + .048, .050), V(0, top + .062, .050)], .006, 6, (True, True))
for yy in (.050, .072):
    ship.tube("mast", [V(-.042, top + yy, .050), V(.042, top + yy, .050)], .0028, 4, (True, True))
for x in np.linspace(-.042, .042, 7):
    ship.tube("mast", [V(x, top + .050, .050), V(x, top + .072, .050)], .0022, 4)
ship.part("hull")
for x, z, h in ((.026, .075, .048), (-.028, .072, .032), (.012, .030, .062)):
    ship.tube("iron", [V(x, top, z), V(x, top + h, z)], .0028, 4, (False, True))
k.slab(ship, "mast", -.018, top, .085, .024, .016, .022, .8)

k.stretch(ship, F)
# old deck stations give the height, the new ones the place
turret("turret_1", .255, .370, .016, 1)
turret("turret_2", -.135, -.150, .040, -1)
turret("turret_3", -.305, -.545, 0, -1)

ship.part("hull")  # the stern's drive mouths
for x, y_, z, r, long in ((-.030, .068, -.459, .028, .36), (.030, .068, -.459, .028, .36),
                          (-.105, .048, -.488, .030, .32), (.105, .048, -.488, .030, .32)):
    ship.exhaust("fusion", V(x, y_, float(F(z)) - .006), r, long)
k.centre(ship)
ship.write(output("fusion_battleship"))
