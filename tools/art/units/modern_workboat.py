"""The modern workboat: a beamy pale tug with an owner-colour patch amidships, a yellow gunwale, a wheelhouse aft, a slewing
crane amidships and two mooring buoys with a cone marker on the foredeck."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_sail import *  # noqa: E402,F403
from ship_plates import close_stem, plate_ship  # noqa: E402

repaint("paint", (206, 208, 208), "metal")    # white steel
repaint("cream", (224, 226, 226), "metal")
repaint("iron", (104, 110, 122))
repaint("dark", (38, 42, 52))
repaint("gold", (236, 180, 36))
repaint("sailred", (232, 102, 34), "metal")   # buoys (the cell is cloth-backed only)
repaint("blade", (184, 92, 42))               # crates

ship = Ship()
plate_ship(ship, "modern_workboat", (0.44, 0.845, 0.96)).flatten("iron")
hull = Hull(
    stern=-0.48, bow=0.46,
    half=[(-0.48, .140), (-0.38, .188), (-0.10, .208), (0.16, .204), (0.32, .168), (0.41, .108), (0.46, .030)],
    keel=[(-0.48, .070), (-0.36, .006), (-0.20, .000), (0.22, .000), (0.38, .018), (0.46, .070)],
    sheer=[(-0.48, .240), (-0.25, .218), (0.00, .214), (0.20, .236), (0.34, .274), (0.46, .290)],
    section=[(0, .40), (.15, .78), (.35, .97), (.55, 1.0), (1.0, .99)])

ship.part("hull")
hull.band(ship, "dark", 0, .20, steps=2)
# the white sides, with the owner colour as a broad patch amidships
for z0, z1, cell, n in ((-.48, -.11, "paint", 12), (-.11, .17, "blue", 9), (.17, .46, "paint", 13)):
    hull.band(ship, cell, .20, 1.0, z0=z0, z1=z1, n=n, steps=5, shade=None if cell != "blue" else 1.0)
transom(ship, hull, [(0, .20, "dark"), (.20, 1.0, "paint")])
# the stem, closed: the two sides stop short of each other
close_stem(ship, hull, ("dark", 0, 0.2), ("paint", 0.2, 1))
hull.strip(ship, "paint", .62, .0075, z0=-.48, z1=-.11, n=10)
hull.strip(ship, "blue", .62, .0075, z0=-.11, z1=.17, n=8)
hull.strip(ship, "paint", .62, .0075, z0=.17, z1=.458, n=11)
hull.strip(ship, "dark", .20, .0035)
hull.strip(ship, "gold", 1.0, .0125, lift=.008, n=30, out=-.002)
ship.tube("gold", [hull.point(-.48, 1.0, 1) + V(0, .008, 0), hull.point(-.48, 1.0, -1) + V(0, .008, 0)], .0125, 4,
          (True, True))
hull.deck(ship, "deck", .16, inset=.006)
bulwark(ship, hull, "paint", .16)
a, b = hull.point(hull.bow, .84, 1), hull.point(hull.bow, 1.0, 1)
ship.poly("paint", [V(a[0] - .008, a[1], a[2]), V(.008 - a[0], a[1], a[2]), V(.008 - b[0], b[1], b[2]),
                    V(b[0] - .008, b[1], b[2])][::-1])
ship.tube("gold", [hull.point(hull.bow, 1.0, side) + V(0, .008, 0) for side in (1, -1)], .0125, 4, (True, True))


def dy(z):
    return deck_y(hull, z, .16)


for side in (1, -1):
    p = hull.point(.36, .78, side)
    ship.box("iron", p + V(side * .002, 0, 0), (.010, .018, .036))
    for z in (-.36, -.22):
        ship.box("paint", hull.point(z, .80, side), (.010, .020, .040))
    ship.tube("wood", [hull.point(-.30, .66, side, -.004), hull.point(-.30, .66, side, .014)], .016, 8, (False, True))

# the wheelhouse aft: a lower house, its roof deck and the glazed bridge
y = dy(-.28)
block(ship, "paint", -.385, -.165, .108, .108, y, y + .095)
for side in (1, -1):
    for z in (-.34, -.21):
        window(ship, (side * .109, y + .050, z), side, .022, .022, frame="iron", pane="dark")
top = y + .095
block(ship, "gold", -.398, -.150, .122, .122, top, top + .010, top="paint")
box_rail(ship, -.392, -.156, .117, .117, top + .010, lift=.032, posts=6, ends=(True, True))
# chamfered bridge
PLAN = [(.062, -.350), (.086, -.325), (.086, -.225), (.048, -.180), (-.048, -.180), (-.086, -.225), (-.086, -.325),
        (-.062, -.350)]
low = [V(x, top + .010, z) for x, z in PLAN]
high = [V(x, top + .112, z) for x, z in PLAN]
for i in range(8):
    j = (i + 1) % 8
    face = [low[i], low[j], high[j], high[i]]
    normal = np.cross(face[1] - face[0], face[2] - face[0])
    out = (face[0] + face[1]) / 2 - V(0, face[0][1], -.265)
    if np.dot(normal, out) < 0:
        face = face[::-1]
        normal = -normal
    ship.plating.quad("paint", face, normal) or ship.poly("paint", face)
    normal = unit(normal) * .0025
    for f0, f1 in ([(.10, .46), (.54, .90)] if np.linalg.norm(face[1] - face[0]) > .07 else [(.14, .86)]):
        q = [face[0] + (face[1] - face[0]) * f + (face[3] - face[0]) * h + normal
             for f, h in ((f0, .42), (f1, .42), (f1, .82), (f0, .82))]
        ship.poly("dark", q)
        for a, b in zip(q, q[1:] + q[:1]):
            ship.tube("iron", [a, b], .0035, 3)
roof_y = top + .112
block(ship, "paint", -.362, -.168, .094, .094, roof_y, roof_y + .016)
box_rail(ship, -.355, -.176, .086, .086, roof_y + .016, lift=.026, posts=4, ends=(True, True))
ship.box("paint", (.0, roof_y + .032, -.29), (.052, .030, .045))
for dz in (-.012, 0, .012):
    ship.box("dark", (.027, roof_y + .032, -.29 + dz), (.002, .020, .006))
ship.tube("iron", [V(-.02, roof_y + .016, -.33), V(-.02, roof_y + .115, -.33)], .005, 6)
ship.box("paint", (-.02, roof_y + .078, -.33), (.052, .006, .012))
ship.tube("glow", [V(-.02, roof_y + .110, -.33), V(-.02, roof_y + .122, -.33), V(-.02, roof_y + .132, -.33)],
          [.012, .012, .005], 8, (True, True))
ship.tube("iron", [V(.035, roof_y + .016, -.34), V(.035, roof_y + .075, -.34)], .0028, 5, (False, True))

# deck fittings: crates, bitts, rope coils
for x, z, s, turn in [(-.10, -.11, .048, .2), (-.06, .02, .052, -.15), (.095, -.04, .046, .3)]:
    crate(ship, x, dy(z), z, s, cell="blade", band="wood", turn=turn)
for x, z in [(.12, -.42), (.085, -.43), (-.12, -.42), (-.085, -.43), (.135, .24), (.135, .275), (-.135, .24),
             (-.135, .275), (-.14, -.12)]:
    ship.tube("iron", [V(x, dy(z), z), V(x, dy(z) + .030, z), V(x, dy(z) + .036, z)], [.010, .010, .015], 7,
              (False, True))
for cx, cz in ((-.125, -.15), (.04, -.43)):
    for r, h in ((.030, .006), (.021, .014)):
        ship.tube("cream" if r > .025 else "wood", [V(cx + r * math.cos(t), dy(cz) + h, cz + r * math.sin(t))
                                                   for t in np.linspace(0, math.tau, 11)], .0055, 4)

# foredeck: two ball buoys in a cradle and a cone marker
base = dy(.25)
for side in (1, -1):
    ship.box("iron", (side * .100, base + .014, .245), (.014, .022, .135))
for z in (.185, .305):
    ship.box("iron", (0, base + .014, z), (.205, .016, .014))


def ball(x, z, r, y0):
    ys = [(-.98, .2), (-.75, .66), (-.38, .92), (0, 1.0), (.38, .92), (.75, .66), (.98, .2)]
    ship.tube("sailred", [V(x, y0 + r * (1 + a), z) for a, _ in ys], [r * b for _, b in ys], 12, (True, True))
    ship.tube("iron", [V(x, y0 + r * .94, z), V(x, y0 + r * 1.08, z)], r * 1.03, 12)
    ship.tube("iron", [V(x - r * 1.02 * math.cos(t), y0 + r + r * 1.02 * math.sin(t), z) for t in
                       np.linspace(0, math.pi, 9)], .0045, 4)
    ship.tube("iron", [V(x + .013 * math.cos(t), y0 + 2 * r + .012 + .013 * math.sin(t), z) for t in
                       np.linspace(0, math.tau, 9)], .004, 4)


ball(.047, .215, .048, base + .012)
ball(-.047, .275, .048, base + .012)
cx, cz = -.030, .375
ship.tube("iron", [V(cx, dy(cz), cz), V(cx, dy(cz) + .016, cz)], .046, 10, (False, True))
ship.tube("sailred", [V(cx, dy(cz) + .016, cz), V(cx, dy(cz) + .100, cz)], [.040, .010], 10, (False, True))
for h, r in ((.032, .0385), (.058, .0292)):
    ship.tube("sailred", [V(cx, dy(cz) + h, cz), V(cx, dy(cz) + h + .008, cz)], r, 10, (True, True))
ship.tube("iron", [V(cx + .011 * math.cos(t), dy(cz) + .11 + .011 * math.sin(t), cz) for t in
                   np.linspace(0, math.tau, 8)], .0035, 4)

# the crane: a fixed pedestal, everything above it slews as one node
az = .045
base = dy(az)
ship.tube("gold", [V(0, base, az), V(0, base + .080, az)], [.080, .064], 8, (False, True), turn=math.pi / 8)
ship.tube("iron", [V(0, base, az), V(0, base + .014, az)], .086, 8, turn=math.pi / 8)
ship.box("iron", (-.064, base + .040, az), (.020, .040, .044))
ship.tube("iron", [V(0, base + .080, az), V(0, base + .096, az)], .068, 14, (False, True))
ship.part("crane", pivot=(0, base + .096, az))
y = base + .096
ship.tube("gold", [V(0, y, az), V(0, y + .040, az)], .058, 12, (True, True))
for side in (1, -1):
    ship.box("gold", (side * .032, y + .070, az), (.012, .066, .066))
ship.tube("iron", [V(-.068, y + .066, az - .012), V(.050, y + .066, az - .012)], .030, 12, (True, True))
for x in (-.060, -.044, .040):
    ship.tube("dark", [V(x, y + .066, az - .012), V(x + .006, y + .066, az - .012)], .034, 12, (True, True))
pin = V(0, y + .080, az + .018)
head = V(0, y + .540, az + .285)
along = unit(head - pin)
ship.tube("paint", [pin, pin + (head - pin) * .55, head], [.027, .023, .016], 4, (True, True), turn=math.pi / 4)
for f, r in ((.08, .033), (.42, .030), (.80, .024)):
    ship.tube("gold", [pin + (head - pin) * f, pin + (head - pin) * (f + .09)], r, 4, (True, True), turn=math.pi / 4)
# back frame (A mast) and stays
apex = V(0, y + .310, az - .085)
for side in (1, -1):
    ship.tube("paint", [V(side * .036, y + .040, az - .045), apex + V(side * .014, 0, 0)], .0085, 4)
    ship.tube("paint", [V(side * .030, y + .050, az + .005), apex + V(side * .012, -.02, .004)], .0065, 4)
    ship.rope(apex + V(side * .012, .012, 0), head + V(side * .012, .006, 0), .0028)
    ship.rope(apex + V(side * .012, .006, 0), V(side * .030, y + .08, az - .03), .0028)
ship.box("gold", apex, (.050, .034, .034))


def pulley(c, r, cell="blade"):
    ship.tube(cell, [c + V(-.009, 0, 0), c + V(.009, 0, 0)], r, 12, (True, True))
    ship.tube("iron", [c + V(-.012, 0, 0), c + V(.012, 0, 0)], r * .35, 8, (True, True))


pulley(apex + V(0, .028, 0), .020)
pulley(head, .026, "iron")
block_at = V(0, head[1] - .300, head[2] + .022)
pulley(head + V(0, -.085, .022), .020)
pulley(block_at, .032)
for dx in (-.008, .008):
    ship.rope(head + V(dx, 0, .022), block_at + V(dx, .02, 0), .0026)
ship.tube("iron", [block_at + V(0, -.028, 0), block_at + V(0, -.058, 0), block_at + V(0, -.074, .014),
                   block_at + V(0, -.058, .028), block_at + V(0, -.044, .026)], [.007, .007, .007, .006, .002], 6,
          (True, True))

# screw
ship.part("propeller_1", pivot=(0, .045, -.455))
ship.tube("gold", [V(0, .045, -.440), V(0, .045, -.478)], [.014, .006], 7, (True, True))
for k in range(3):
    a = math.tau * k / 3
    d, e = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
    ship.box("gold", V(0, .045, -.468) + d * .026, (.042, .022, .005), axes=[d, e, V(0, 0, 1)])

ship.write(output("modern_workboat"))
