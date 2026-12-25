"""The stiletto boat: a wide faceted speed hull split into two needle bows, blue armour cheeks and swept rear sponsons, a
glazed cockpit and three jet nozzles."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_modern import Ship, V, disc, octagon, output, prism, rail, rect, rod, unit  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

ship = Ship()
plate_ship(ship, "stiletto_boat", (0.587, 0.243, 0.992))


def face(cell, pts, out, shade=1.0):
    """A polygon turned to face `out`."""
    pts = [np.asarray(p, float) for p in pts]
    n = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
    ship.poly(cell, pts if np.dot(n, out) > 0 else pts[::-1], shade=shade)


def loft(sections, cells, ends=(True, True), edge=None):
    """Join cross-sections of equal length; each section is a ring of points, cells names the strip after each point."""
    rings = [[np.asarray(p, float) for p in s] for s in sections]
    for a, b in zip(rings[:-1], rings[1:]):
        mid = (sum(a) + sum(b)) / (2 * len(a))
        for i in range(len(a)):
            j = (i + 1) % len(a)
            q = [a[i], a[j], b[j], b[i]]
            out = sum(q) / 4 - mid
            if not (ship.plating.takes(cells[i]) and ship.plating.quad(cells[i], q, out)):
                face(cells[i], [q[0], q[1], q[2]], out)
                face(cells[i], [q[0], q[2], q[3]], out)
    for flag_, ring, other in ((ends[0], rings[0], rings[1]), (ends[1], rings[-1], rings[-2])):
        if flag_:
            face(edge or cells[0], ring, sum(ring) / len(ring) - sum(other) / len(other))


def body_ring(z, w, top, keel=0.0, shoulder=0.72):
    return [(-w * .55, keel, z), (-w, keel + (top - keel) * .45, z), (-w * shoulder, top, z),
            (w * shoulder, top, z), (w, keel + (top - keel) * .45, z), (w * .55, keel, z)]


# centre body
loft([body_ring(-.37, .150, .150, .035), body_ring(-.20, .180, .160, .006), body_ring(.02, .180, .150, 0),
      body_ring(.14, .165, .128, .004)],
     ["light", "paint", "paint", "paint", "light", "iron"])

# the two needle bows, a slot between them
for s in (1, -1):
    def prong(z, inner, outer, top, keel):
        a, b = sorted((s * inner, s * outer))
        mid_in = keel + (top - keel) * .5
        w = b - a
        return [(a + w * .15, keel, z), (a, mid_in, z), (a + w * .2, top, z), (b - w * .2, top, z), (b, mid_in, z),
                (b - w * .15, keel, z)]

    cells = ["light", "paint", "paint", "paint", "light", "iron"]
    loft([prong(.12, .022, .168, .128, .004), prong(.25, .032, .146, .110, .012), prong(.40, .050, .104, .084, .030),
          prong(.50, .074, .082, .066, .050)], cells, ends=(True, True))
    # yellow tips and chines
    for a, b in [((.166, .070, .25), (.106, .058, .40)), ((.106, .058, .40), (.082, .060, .50))]:
        rod(ship, "yellow", (s * a[0] * .91, a[1], a[2]), (s * b[0] * .95, b[1], b[2]), .0075, 4, (True, True))
    face("yellow", [(s * .058, .0975, .38), (s * .093, .0975, .38), (s * .082, .070, .495), (s * .075, .070, .495)],
         V(0, 1, 0))
    # the vented intake on each prong
    for k in range(7):
        z = .185 + k * .024
        x = s * (.064 + k * .0022)
        y = float(np.interp(z, [.12, .25, .40], [.128, .110, .084]))
        ship.box("dark", (x, y + .002, z), (.030 - k * .0016, .004, .010))
    rod(ship, "steel", (s * .040, .120, .17), (s * .062, .092, .36), .006, 4, (True, True))
    ship.box("iron", (s * .106, .113, .245), (.012, .014, .030))

    # blue cheek armour over the fore shoulders
    loft([[(s * .150, .050, .02), (s * .198, .064, .02), (s * .158, .160, .02), (s * .118, .153, .02)],
          [(s * .146, .044, .12), (s * .200, .058, .12), (s * .154, .143, .12), (s * .114, .135, .12)],
          [(s * .110, .050, .28), (s * .150, .060, .28), (s * .120, .110, .28), (s * .090, .108, .28)]],
         ["blue", "blue", "blue", "blue"])
    for z in (.07, .17):
        rod(ship, "steel", (s * .198, .066, z), (s * .157, .158 - (z - .07) * .2, z), .0026, 4)
    ship.box("orange", (s * .194, .048, .075), (.016, .018, .046))

    # swept rear sponson: blue, with a pale deck and yellow trailing edge
    def pod(z, x0, x1, y0, y1):
        return [(s * x0, y0, z), (s * x1, y0 + .006, z), (s * x1, y0 + (y1 - y0) * .42, z),
                (s * (x0 + (x1 - x0) * .55), y1, z), (s * x0, y1 + .008, z)]

    loft([pod(-.47, .13, .215, .045, .140), pod(-.31, .15, .285, .030, .146), pod(-.17, .15, .262, .040, .140),
          pod(-.08, .14, .185, .060, .132)], ["blue", "blue", "blue", "blue", "paint"], edge="blue")
    # white spine along each sponson top
    loft([[(s * .112, .150, -.48), (s * .175, .146, -.48), (s * .165, .165, -.48), (s * .118, .168, -.48)],
          [(s * .130, .140, -.12), (s * .190, .136, -.12), (s * .178, .162, -.12), (s * .134, .165, -.12)],
          [(s * .130, .138, -.02), (s * .160, .134, -.02), (s * .152, .154, -.02), (s * .134, .156, -.02)]],
         ["paint", "paint", "paint", "paint"])
    rod(ship, "yellow", (s * .176, .150, -.483), (s * .216, .137, -.470), .008, 4, (True, True))
    rod(ship, "yellow", (s * .216, .137, -.470), (s * .286, .092, -.310), .008, 4, (True, True))
    ship.box("steel", (s * .152, .170, -.30), (.040, .010, .044))
    ship.box("iron", (s * .152, .178, -.30), (.022, .008, .024))
    ship.box("iron", (s * .148, .172, -.43), (.012, .016, .030))
    ship.box("orange", (s * .150, .170, -.16), (.018, .010, .064))
    ship.box("orange", (s * .094, .166, -.085), (.012, .008, .058))
    ship.box("orange", (s * .100, .166, -.30), (.012, .008, .048))
    ship.box("yellow", (s * .150, .114, -.035), (.008, .012, .064))
    ship.box("yellow", (s * .168, .074, -.04), (.008, .014, .070))
    ship.box("dark", (s * .262, .056, -.22), (.008, .020, .10))
    ship.box("orange", (s * .252, .036, -.30), (.020, .014, .045))
    # side launch tubes
    for y, x in ((.060, .188), (.086, .184)):
        rod(ship, "steel", (s * x, y, -.075), (s * x, y, .030), .0105, 8, (True, False))
        rod(ship, "dark", (s * x, y, .028), (s * x, y, .033), .007, 8)
        ship.box("iron", (s * (x - .012), y, -.03), (.016, .006, .02))
    for z in (-.43, -.27, -.10):
        disc(ship, "dark", s * .165, .162, z + .045, .006, .004, 6)

# panel seams and the octagonal hatch pad
PAD = octagon(0, .045, .205, .175, .24)
prism(ship, "steel", PAD, .146, .160)
prism(ship, "paint", octagon(0, .045, .185, .155, .24), .158, .163)
for x, z, w, l in [(0, .128, .05, .010), (0, -.038, .05, .010), (.099, .045, .010, .05), (-.099, .045, .010, .05)]:
    ship.box("yellow", (x, .163, z), (w, .008, l))
for x in (-.07, .07):
    for z in (-.015, .105):
        disc(ship, "iron", x, .160, z, .008, .006, 8)
for z in (-.22, -.09):
    ship.box("steel", (0, .1605, z), (.25, .0016, .0035))

# cockpit: a raised housing with a long faceted canopy
loft([body_ring(-.35, .085, .208, .150, .62), body_ring(-.25, .095, .212, .148, .62),
      body_ring(-.13, .098, .196, .146, .62), body_ring(-.055, .080, .170, .145, .7)], ["paint"] * 6)
glass = [[(-.064, .186, -.215), (-.042, .236, -.205), (.042, .236, -.205), (.064, .186, -.215)],
         [(-.066, .190, -.125), (-.044, .238, -.135), (.044, .238, -.135), (.066, .190, -.125)],
         [(-.052, .172, -.052), (-.028, .182, -.050), (.028, .182, -.050), (.052, .172, -.052)]]
loft(glass, ["glass", "glass", "glass", "glass"])
for k in (1, 2):
    for a, b in zip(glass[:-1], glass[1:]):
        rod(ship, "white", a[k], b[k], .0048, 4)
for ring_ in glass:
    for a, b in zip(ring_[:-1], ring_[1:]):
        rod(ship, "white", a, b, .0048, 4)
ship.box("yellow", (0, .183, -.040), (.040, .010, .022))
ship.box("yellow", (0, .214, -.300), (.052, .010, .024))
ship.box("steel", (0, .213, -.265), (.075, .008, .030))
for x in (-.03, .03):
    rod(ship, "iron", (x, .214, -.33), (x * .6, .216, -.31), .0025, 4)

# fastenings, grab bars and service hatches, the small work that reads as plating up close
ship.part("hull")


def bolts(a, b, count, r=.0036):
    a, b = np.asarray(a, float), np.asarray(b, float)
    for i in range(0 if ship.plating else count):  # the plates bring their own rivets
        p = a + (b - a) * ((i + .5) / count)
        rod(ship, "steel", p - V(0, .003, 0), p + V(0, .0022, 0), r, 8, (False, True))


def grab(a, b, h=.011):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ship.tube("iron", [a, a + V(0, h, 0) + (b - a) * .12, b + V(0, h, 0) - (b - a) * .12, b], .0028, 6)


def hatch(x, y, z, w, l):
    prism(ship, "steel", octagon(x, z, w, l, .22), y - .004, y + .003)
    prism(ship, "paint", octagon(x, z, w * .76, l * .76, .22), y + .002, y + .0055)
    for dx in (-.36, .36):
        for dz in (-.36, .36):
            rod(ship, "iron", (x + dx * w * .8, y, z + dz * l * .8), (x + dx * w * .8, y + .007, z + dz * l * .8),
                .0028, 6)


for s in (1, -1):
    bolts((s * .128, .165, -.46), (s * .143, .163, -.04), 16)
    bolts((s * .166, .163, -.46), (s * .170, .160, -.14), 12)
    bolts((s * .110, .156, -.02), (s * .108, .132, .12), 7)
    bolts((s * .050, .150, -.34), (s * .060, .150, .0), 9)
    bolts((s * .154, .1575, .03), (s * .150, .141, .12), 4)
    bolts((s * .150, .128, .13), (s * .098, .086, .39), 10)
    bolts((s * .040, .128, .13), (s * .062, .086, .39), 10)
    grab((s * .100, .160, -.195), (s * .100, .160, -.145))
    grab((s * .128, .150, .02), (s * .128, .142, .07))
    grab((s * .130, .165, -.40), (s * .130, .164, -.36))
    grab((s * .074, .126, .137), (s * .088, .122, .152))
    hatch(s * .148, .166, -.225, .044, .052)
    hatch(s * .150, .167, -.385, .036, .040)
    hatch(s * .135, .150, -.055, .030, .048)
    for k in range(5):  # cooling louvres on the sponson flank and the after deck
        ship.box("iron", (s * .268, .085, -.375 + k * .022), (.010, .030, .008))

# three jets
for x, y, r in ((-.078, .130, .030), (0, .168, .028), (.078, .130, .030)):
    z = -.355 if x == 0 else -.34
    rod(ship, "steel", (x, y, z), (x, y, z - .09), r, 20)
    rod(ship, "iron", (x, y, z - .085), (x, y, z - .125), r * .86, 20, (False, False))
    for dz in (-.04, -.07, -.105):
        rod(ship, "iron", (x, y, z + dz), (x, y, z + dz - .008), r * 1.08, 20, (True, True))
    rod(ship, "dark", (x, y, z - .10), (x, y, z - .106), r * .84, 20, (True, True))
    rod(ship, "glow", (x, y, z - .106), (x, y, z - .108), r * .5, 16)

ship.part("hull")  # gun mouths at the needle bows, for the game's fire
for s in (1, -1):
    ship.marker(f"muzzle_{'port' if s > 0 else 'starboard'}", V(s * .078, .062, .505))

ship.write(output("stiletto_boat"))
