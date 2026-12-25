"""The fusion carrier: a wide flight deck with a chevron launch strip and parked jets, a blue-faced island to port
and a glowing drive bank astern."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "fusion_carrier", (0.462, 0.536, 1.51))


# a long deck: the hull is stretched and the island keeps its plan
RIGID = [(-.250, .045)]
F = k.stretcher(RIGID, 1.70)


k.cool_drives()


def section(w, keel, sheer):
    h = sheer - keel
    return [(0, keel), (w * .66, keel + h * .03), (w * 1.02, keel + h * .28), (w * 1.12, keel + h * .50), (w * .90, sheer)]


hull = k.Loft([(-.44, section(.160, .040, .140)), (-.30, section(.174, .006, .140)), (-.02, section(.176, .000, .140)),
               (.18, section(.138, .000, .140)), (.33, section(.078, .016, .140)), (.45, section(.012, .070, .140))], cuts=[e for span in RIGID for e in span])
ship.part("hull")
hull.skin(ship, ["deck", "wood", "paint", "paint"], deck="paint", ends="paint")
hull.panel(ship, "blue", -.25, .36, lambda z: float(np.clip((z - .12) / .055, 1.3, 4)),
           lambda z: float(np.clip((z + .27) / .055, 1.3, 3.96)), out=.004)
hull.line(ship, "gold", 1.35, .0052, out=.002)
hull.line(ship, "red", 1.0, .0040, out=.002)
hull.line(ship, "rope", 3.0, .0020, out=.002)
for s in (1, -1):
    for z in (-.35, -.22, .22, .34):
        ship.tube("rope", [hull.at(z, t, s, .002) for t in (1.0, 2.0, 3.0, 4.0)], .0018, 3)
    for z in (-.28, -.16, -.02, .12, .24, .32):
        p = hull.at(z, 3.55, s, .006)
        ship.box("mast", p, (.018, .020, .034))
        ship.box("gold", p + V(s * .006, -.012, 0), (.020, .006, .040))
    k.rivets(ship, [hull.at(z, 2.6, s, .002) for z in np.linspace(-.40, .38, 26)], .0046, "iron")
    ship.tube("dark", [hull.at(.36, 3.0, s, 0), hull.at(.36, 3.0, s, .007)], .014, 10, (False, True))
    k.grille(ship, "gold", hull.at(-.36, 2.4, s, .005), V(0, 0, .050), V(0, .020, 0), (s, -.3, 0), 3, "iron")
    k.grille(ship, "dark", hull.at(.02, 1.9, s, .006), V(0, 0, .055), V(0, .016, 0), (s, -.4, 0), 4, "mast")
    # gun-gallery sponsons under the deck edge
    for z in (-.33, .06):
        o = [(s * .150, z - .055), (s * .212, z - .030), (s * .212, z + .030), (s * .145, z + .060)]
        k.prism(ship, "blade", k.shrink(o, .86), .098, o, .122, top="wood", bottom="deck")
        for dz in (-.018, .012):
            ship.tube("iron", [V(s * .190, .127, z + dz), V(s * .230, .134, z + dz)], .0055, 6, (True, True))
            ship.box("mast", (s * .190, .126, z + dz), (.018, .012, .018))

# the flight deck, stern round to port then forward and back down the starboard side
D = [(-.185, -.475), (.180, -.475), (.205, -.43), (.205, -.02), (.140, .12), (.105, .30), (.090, .50),
     (-.075, .50), (-.090, .26), (-.150, .17), (-.150, .08), (-.200, .03), (-.200, -.42)]
TOP = .170
ship.part("hull")
low = [(x * .95, z) for x, z in D]


def lid(cell, outline, y, up=True):
    """A flat polygon that need not be convex, cut into slices along z."""
    zs = sorted({p[1] for p in outline})
    edges = list(zip(outline, outline[1:] + outline[:1]))
    for a, b in zip(zs[:-1], zs[1:]):
        def cross(z):
            xs = [p[0] + (q[0] - p[0]) * (z - p[1]) / (q[1] - p[1]) for p, q in edges
                  if min(p[1], q[1]) <= a and max(p[1], q[1]) >= b and p[1] != q[1]]
            return min(xs), max(xs)
        (l0, r0), (l1, r1) = cross(a), cross(b)
        k.face(ship, cell, [V(l0, y, a), V(r0, y, a), V(r1, y, b), V(l1, y, b)], V(0, y - 1 if up else y + 1, (a + b) / 2))


lid("deck", D, TOP)
lid("wood", low, TOP - .030, False)
for i in range(len(D)):
    j = (i + 1) % len(D)
    a, b = D[i], D[j]
    d = unit(V(b[0] - a[0], 0, b[1] - a[1]))
    n = V(d[2], 0, -d[0])  # outwards for this winding
    q = [V(low[i][0], TOP - .030, low[i][1]), V(low[j][0], TOP - .030, low[j][1]), V(b[0], TOP - .010, b[1]),
         V(a[0], TOP - .010, a[1])]
    k.face(ship, "paint", q, (q[0] + q[1] + q[2] + q[3]) / 4 - n)
    r = [q[3], q[2], V(b[0], TOP, b[1]), V(a[0], TOP, a[1])]
    k.face(ship, "blade", r, (r[0] + r[2]) / 2 - n)
    ship.tube("gold", [V(a[0], TOP + .001, a[1]), V(b[0], TOP + .001, b[1])], .0050, 4, (True, True))
    k.rail(ship, [(a[0] * .985, TOP, a[1]), (b[0] * .985, TOP, b[1])], .013, "gold", .032, .0014)


def mark(cell, x, z, w, l, y=TOP + .0016, angle=0.0):
    c, s = math.cos(angle), math.sin(angle)
    pts = [V(x + dx * c + dz * s, y, z - dx * s + dz * c) for dx, dz in
           ((-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2), (-w / 2, l / 2))]
    k.face(ship, cell, pts, (x, y - 1, z), plain=True)


# the launch strip: white border, yellow chevrons, ladder ticks
strip = [(-.062, -.055), (-.022, -.090), (.020, -.055), (.020, .325), (-.062, .325)]
k.face(ship, "blade", [V(x, TOP + .001, z) for x, z in strip], (0, 0, .1), plain=True)
for z in np.linspace(-.030, .275, 8):
    pts = [(-.047, z - .012), (-.021, z + .004), (.005, z - .012), (.005, z + .008), (-.021, z + .026), (-.047, z + .008)]
    for quad in ((0, 1, 4, 5), (1, 2, 3, 4)):
        k.face(ship, "gold", [V(pts[i][0], TOP + .0024, pts[i][1]) for i in quad], (-.02, 0, z), plain=True)
mark("gold", -.021, .345, .040, .030, TOP + .0024)
for z in np.linspace(-.04, .33, 20):
    mark("blade", -.082, z, .022, .0055)
mark("blade", -.103, .14, .0050, .34)
for x in (-.060, .072):
    mark("blade", x, .415, .0055, .160)
for z in np.linspace(.34, .485, 5):
    mark("blade", .008, z, .0060, .018)
for z in np.linspace(-.44, -.08, 8):
    mark("blade", -.030, z, .0060, .024)
for x, z in ((-.145, -.20), (.10, -.33), (-.10, -.44)):
    mark("blade", x, z, .045, .005)


def jet(x, z, yaw):
    """A parked fighter, nose along +z turned by yaw."""
    c, s = math.cos(yaw), math.sin(yaw)

    def p(px, py, pz):
        return V(x + px * c + pz * s, TOP + py, z - px * s + pz * c)

    def flat(cell, pts, y, t=.004):
        k.prism(ship, cell, [(p(a, 0, b)[0], p(a, 0, b)[2]) for a, b in pts], TOP + y,
                [(p(a, 0, b)[0], p(a, 0, b)[2]) for a, b in pts], TOP + y + t)

    ship.tube("blade", [p(0, .016, -.034), p(0, .017, .006), p(0, .015, .030), p(0, .013, .050)], [.008, .010, .007, .0012], 6,
              (True, False))
    for d in (1, -1):
        flat("paint", [(d * .006, -.022), (d * .040, -.024), (d * .040, -.014), (d * .007, .012)], .013)
        flat("gold", [(d * .034, -.026), (d * .041, -.026), (d * .041, -.012), (d * .034, -.009)], .0135)
        flat("paint", [(d * .006, -.044), (d * .024, -.046), (d * .022, -.037), (d * .006, -.026)], .015)
        fin = [p(d * .007, .020, -.036), p(d * .007, .020, -.016), p(d * .016, .040, -.036), p(d * .016, .040, -.043)]
        ship.poly("gold", fin)
        ship.poly("gold", fin[::-1])
        ship.box("dark", p(d * .012, .004, -.008), (.004, .008, .006))
    ship.tube("red", [p(0, .022, .004), p(0, .027, .016), p(0, .019, .030)], [.003, .0062, .002], 6)
    ship.tube("iron", [p(0, .016, -.042), p(0, .016, -.034)], .0065, 6, (True, False))
    ship.box("dark", p(0, .004, .024), (.003, .008, .004))


# the island, to port: a sloped tower with owner faces aft, a stepped bridge forward, a mast
ISX, ISZ = .100, -.090
base = TOP
foot = k.octagon(ISX, ISZ, .125, .235, .30)
k.prism(ship, "gold", foot, base, foot, base + .012, top="wood")
# aft tower: owner colour on its aft face and flanks
a0 = k.octagon(ISX, ISZ - .045, .100, .128, .28)
a1 = k.octagon(ISX, ISZ - .010, .062, .070, .28)
k.prism(ship, "paint", a0, base + .010, a1, base + .185, top="wood",
        side_cells=["blue", "blue", "blue", "paint", "paint", "paint", "blue", "blue"])
for (x0, z0), (x1, z1) in zip(a0, a1):
    ship.tube("blade", [V(x0, base + .012, z0), V(x1, base + .185, z1)], .0036, 4)
ship.box("mast", (ISX, base + .120, ISZ - .070), (.022, .056, .006), axes=[V(1, 0, 0), unit(V(0, .175, .044)), unit(V(0, -.044, .175))])
ship.box("gold", (ISX, base + .120, ISZ - .074), (.008, .060, .005), axes=[V(1, 0, 0), unit(V(0, .175, .044)), unit(V(0, -.044, .175))])
k.grille(ship, "glow", (ISX, base + .030, ISZ - .115), V(.040, 0, 0), V(0, .028, 0), (0, .25, -1), 3, "gold")
# forward block and its two glazed levels
f0 = k.octagon(ISX, ISZ + .060, .104, .092, .30)
k.prism(ship, "paint", f0, base + .010, k.shrink(f0, .88), base + .095, top="wood")


def storey(x, z, w, l, y, h=.030):
    o = k.octagon(x, z, w, l, .40)
    k.prism(ship, "gold", o, y, o, y + .008, top="deck", bottom="wood")
    k.prism(ship, "dark", k.shrink(o, .92), y + .008, k.shrink(o, .98), y + .008 + h, top="paint")
    cap = k.shrink(o, 1.02)
    k.prism(ship, "gold", cap, y + .008 + h, k.shrink(o, .86), y + .022 + h, top="paint", bottom="wood")
    for (ax, az), (bx, bz) in zip(k.shrink(o, .92), k.shrink(o, .98)):
        ship.tube("blade", [V(ax, y + .008, az), V(bx, y + .008 + h, bz)], .0028, 3)


storey(ISX, ISZ + .075, .112, .095, base + .092, .024)
k.slab(ship, "paint", ISX, base + .130, ISZ + .040, .070, .034, .060, .8)
storey(ISX, ISZ + .000, .098, .100, base + .182)
ledge = foot
for dx in (-.064, .064):
    for z in np.linspace(ISZ - .06, ISZ + .08, 5):
        ship.box("mast", (ISX + dx * .92, base + .045, z), (.010, .016, .016))
    ship.tube("gold", [V(ISX + dx * .86, base + .066, ISZ - .030), V(ISX + dx * .82, base + .066, ISZ + .095)], .0050, 4, (True, True))
t = base + .234
k.slab(ship, "mast", ISX, t, ISZ, .052, .034, .056, .7, top="wood")
ship.tube("deck", [V(ISX, t + .030, ISZ), V(ISX, t + .085, ISZ)], [.014, .008], 8, (False, True))
ship.part("radar_1", pivot=(ISX, t + .085, ISZ))
ship.tube("mast", [V(ISX, t + .083, ISZ), V(ISX, t + .130, ISZ)], .0050, 6, (False, True))
for yy, w in ((.092, .036), (.108, .026)):
    ship.tube("mast", [V(ISX - w, t + yy, ISZ), V(ISX + w, t + yy, ISZ)], .0030, 4, (True, True))
    for d in (-1, 1):
        ship.box("blade", (ISX + d * w, t + yy + .006, ISZ), (.006, .014, .010))
ship.part("radar_2", pivot=(ISX, t + .024, ISZ + .045))
ship.tube("iron", [V(ISX, t + .010, ISZ + .045), V(ISX, t + .034, ISZ + .045)], .0045, 6)
ship.box("mast", (ISX, t + .040, ISZ + .045), (.060, .012, .010))
ship.part("hull")
# deck clutter by the island
for x, z, c in ((.030, -.175, "red"), (.050, -.195, "gold"), (.165, -.05, "wood"), (.172, -.015, "red"), (.030, .020, "gold")):
    ship.box(c, (x, TOP + .007, z), (.016, .014, .020))

# the stern: a stepped drive housing with glowing banks
o = [(-.150, -.505), (.150, -.505), (.165, -.45), (.130, -.42), (-.130, -.42), (-.165, -.45)]
k.prism(ship, "paint", k.shrink(o, .92), .034, o, .068, top="blade", bottom="deck")
k.prism(ship, "paint", o, .112, k.shrink(o, .93), .140, top="blade", bottom="wood")
k.prism(ship, "iron", k.shrink(o, .86), .068, k.shrink(o, .86), .112)
for x in (-.072, -.024, .024, .072):
    ship.box("drive", (x, .090, -.4995), (.034, .038, .004))
    ship.box("gold", (x + .020, .090, -.501), (.006, .044, .008))
ship.box("gold", (-.094, .090, -.501), (.006, .044, .008))
for s in (1, -1):
    k.grille(ship, "drive", (s * .150, .090, -.458), V(s * .006, 0, .045), V(0, .022, 0), (s, 0, -.2), 3, "iron")
    ship.tube("gold", [V(s * .140, .060, -.497), V(s * .160, .060, -.45)], .0055, 4, (True, True))
    ship.box("wood", (s * .085, .030, -.455), (.014, .064, .020))
ship.box("drive", (0, .054, -.490), (.165, .008, .006))

k.stretch(ship, F)
ship.part("hull")
# the parked fighters, placed on the finished deck (z as measured after the stretch)
for x, z, a in ((-.100, -.570, -.12), (-.135, -.470, .25), (-.115, -.370, .30), (-.130, -.275, .20), (.020, -.540, -.20),
                (.135, -.515, -.55), (.120, -.400, -.45), (.092, .120, -1.05), (.083, .230, -1.05), (.072, .340, -1.05),
                (.060, .450, -1.05)):
    if (x, z) == (.020, -.540):
        with ship.moving("elevator", (.020, TOP, -.540), travel=(0, -.034, 0)):
            jet(x, z, a)
    else:
        jet(x, z, a)

ship.part("elevator_1")
ship.cut_deck(-.036, .076, -.602, -.478, TOP, TOP - .042)
ship.part("hull")  # gun mouths, for the game's fire
# The sponson guns, at their stretched places.
ship.muzzles(lambda side: [V(side * .232, .134, F(z + dz)) for z in (-.33, .06) for dz in (-.018, .012)])

for x in (-.072, -.024, .024, .072):  # the stern's four drive banks
    ship.exhaust("fusion", V(x, .090, float(F(-.4995)) - .006), .026, .36)
ship.part("hull")
ship.ciws((.135, TOP, .02), 1, house="paint", steel="blade", gun="iron", band="mast")
k.centre(ship)
ship.write(output("fusion_carrier"))
