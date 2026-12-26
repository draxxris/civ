"""The trireme: a long, low, open war galley of warm planking with no mast or sail. A swan-necked prow and a curled stern
post tipped in yellow, the owner's blue on both quarters with a painted eye in the bow, a row of round shields along each
rail, open rowing benches, one long bank of oars a side and a bronze ram at the water."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from shipkit import Hull, Ship, V, output, unit  # noqa: E402
import kit_oared as K  # noqa: E402

# Cells no other part of this ship uses, repainted for its pale warm planks, bronze and the white of its eyes. The atlas is
# written into this ship's own GLB, so no other ship changes.
for name, colour, pattern in [("paint", (214, 158, 96), "planks"), ("cream", (232, 188, 124), "planks"),
                              ("deck", (192, 126, 66), "deck"), ("red", (190, 116, 54), "metal"),
                              ("rope", (240, 236, 222), "grain"), ("mast", (228, 180, 116), "grain")]:
    shipkit.CELLS[name] = (*shipkit.CELLS[name][:2], colour, pattern)
BRONZE, WHITE = "red", "rope"

ship = Ship()
hull = Hull(
    stern=-0.45, bow=0.42,
    half=[(-0.45, .008), (-0.37, .068), (-0.23, .118), (0.00, .134), (0.21, .122), (0.33, .086), (0.42, .016)],
    keel=[(-0.45, .130), (-0.35, .030), (-0.21, .000), (0.21, .000), (0.34, .012), (0.42, .045)],
    sheer=[(-0.45, .290), (-0.35, .212), (-0.21, .174), (0.00, .166), (0.20, .170), (0.33, .190), (0.42, .212)],
    section=[(0, .10), (.20, .68), (.45, .90), (.72, .99), (1.0, 1.0)])

#: The rowers' floor. Well above the water (the ship sits about .05 up its sides), so that none shows inside the hull as
#: she sways, pitches and leans into a turn.
FLOOR = .108
WELL = (-.265, .255)  # the open rowing space, between the two end decks
THICK = .012


def t_at(z, y):
    k, s = hull.keel(z), hull.sheer(z)
    return float(np.clip((y - k) / (s - k), 0, 1))


def inner(z, t):
    """A point on the inner face of the port side."""
    p = hull.point(z, t, 1)
    return V(max(p[0] - THICK, .0015), p[1], z)


def mirrored(p, side):
    return V(p[0] * side, p[1], p[2])


ship.part("hull")
# the planking, two warm tones by turns, with a dark wale under the rail
K.strakes(ship, hull, [(0, .14, "cream"), (.14, .28, "paint"), (.28, .42, "cream"), (.42, .56, "paint"),
                       (.56, .66, "cream"), (.66, .74, "wood"), (.74, .87, "cream"), (.87, 1.0, "paint")],
          n=30, lap=.004)
K.cap_rail(ship, hull, "gold", thick=.018, n=30, lift=.003)
hull.strip(ship, "gold", 1.0, .0075, n=30, out=.004)
hull.strip(ship, "gold", .56, .0036, n=30, out=.006)

# the inner faces, from the floor of the well up to the rail
zs = np.linspace(WELL[0], WELL[1], 24)
for side in (1, -1):
    rows = [[mirrored(inner(z, t_at(z, FLOOR) + (1 - t_at(z, FLOOR)) * f), side) for z in zs] for f in (0, .34, .67, 1)]
    uvs = [[(i / (len(zs) - 1), f) for i in range(len(zs))] for f in (0, .34, .67, 1)]
    shade = [[.55 + .35 * f for _ in zs] for f in (0, .34, .67, 1)]
    ship.grid("paint", rows, uvs, shade, flip=side < 0)
floor = [[V(x * inner(z, t_at(z, FLOOR))[0], FLOOR, z) for z in zs] for x in (1, 0, -1)]
ship.grid("wood", floor, [[(u, i / (len(zs) - 1)) for i in range(len(zs))] for u in (0, .5, 1)],
          [[.72 for _ in zs] for _ in range(3)], flip=True)

# the two end decks, a little under the rail, and the bulkheads down to the floor
for z0, z1, end, level in [(hull.stern + .012, WELL[0], WELL[0], .028), (WELL[1], hull.bow - .008, WELL[1], .026)]:
    ds = np.linspace(z0, z1, 10)

    def deck_y(z):
        return float(hull.sheer(z)) - level

    deck = [[V(x * inner(z, t_at(z, deck_y(z)))[0], deck_y(z), z) for z in ds] for x in (1, 0, -1)]
    ship.grid("deck", deck, [[(u, i / 9) for i in range(10)] for u in (0, .5, 1)], flip=True)
    for side in (1, -1):
        rows = [[mirrored(inner(z, t_at(z, deck_y(z)) + (1 - t_at(z, deck_y(z))) * f), side) for z in ds] for f in (0, 1)]
        ship.grid("paint", rows, [[(i / 9, f) for i in range(10)] for f in (0, 1)],
                  [[.72 + .2 * f for _ in ds] for f in (0, 1)], flip=side < 0)
    top = inner(end, t_at(end, deck_y(end)))
    foot = inner(end, t_at(end, FLOOR))
    wall = [V(foot[0], FLOOR, end), V(-foot[0], FLOOR, end), V(-top[0], top[1], end), V(top[0], top[1], end)]
    ship.poly("wood", wall)
    ship.poly("wood", wall[::-1])
    ship.box("gold", (0, top[1] + .003, end), (top[0] * 2, .011, .016))
    for side in (1, -1):  # the orange bitts at the corners of the well
        ship.box("blade", (side * (top[0] - .010), top[1] + .018, end), (.022, .034, .022))
# hatches on the end decks
for z, x, w, l in [(-.345, .022, .046, .036), (-.305, -.028, .030, .046), (.300, -.020, .040, .030), (.330, .018, .028, .022)]:
    y = hull.sheer(z) - .027
    ship.box("blade", (x, y + .006, z), (w, .012, l))
    ship.box("wood", (x, y + .013, z), (w * .6, .003, l * .28))

# the benches: a row each side of the gangway
ship.box("cream", (0, FLOOR + .008, sum(WELL) / 2), (.026, .012, WELL[1] - WELL[0] - .008))
for z in np.linspace(WELL[0] + .034, WELL[1] - .032, 11):
    reach = inner(z, t_at(z, FLOOR + .030))[0]
    for side in (1, -1):
        mid, long = side * (.018 + reach) / 2, reach - .018
        ship.box("blade", (mid, FLOOR + .034, z), (long, .009, .017))
        ship.box("wood", (mid, FLOOR + .016, z - .006), (long * .82, .032, .007))

# the owner's blue on both quarters, framed in gold
for z0, z1 in [(-.405, -.228), (.228, .392)]:
    hull.band(ship, "blue", .48, .91, z0, z1, n=16, steps=4, out=.0075, shade=1.0)
    for t in (.48, .91):
        hull.strip(ship, "gold", t, .0048, z0, z1, n=14, out=.009)
    for z in (z0, z1):
        for side in (1, -1):
            ship.tube("gold", [hull.point(z, t, side, .009) for t in (.48, .62, .77, .91)], .0048, 4, (True, True))


def eye(side, z, t):
    """An almond eye set proud of the blue, looking ahead."""
    def at(dz, dt, out):
        return hull.point(z + dz, t + dt, side, out)

    def almond(cell, half_long, half_high, out, n=8):
        us = np.linspace(-1, 1, n + 1)
        upper = [at(u * half_long, half_high * (1 - u * u), out) for u in us]
        lower = [at(u * half_long, -half_high * (1 - u * u), out) for u in us]
        for i in range(n):
            quad = [lower[i], lower[i + 1], upper[i + 1], upper[i]]
            face = np.cross(quad[1] - quad[0], quad[2] - quad[0]) + np.cross(quad[2] - quad[0], quad[3] - quad[0])
            ship.poly(cell, quad if face[0] * side > 0 else quad[::-1])

    almond("dark", .043, .180, .0115)
    almond(WHITE, .032, .125, .0135)
    for cell, r, out in (("wood", .012, .0155), ("dark", .0065, .017)):
        ring = [at(.004 + r * np.cos(a), r * np.sin(a) / .09, out) for a in np.linspace(0, math.tau, 12, endpoint=False)]
        ship.poly(cell, ring if side < 0 else ring[::-1])


for side in (1, -1):
    eye(side, .312, .705)


def curve(points, per=4):
    """A smooth path through the points (Catmull-Rom)."""
    p = [np.asarray(q, float) for q in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for s in np.linspace(0, 1, per, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s * s + (3 * b - a - 3 * c + d) * s ** 3))
    out.append(p[-2])
    return out


def neck(points, radii, crest):
    """A stem or stern post along (y, z) points, its end a curl; `crest` is the index from which its outer back is
    yellow."""
    path = curve([V(0, y, z) for y, z in points])
    r = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(radii)), radii)
    ship.tube("mast", path, r, 8, (True, True))
    start = crest * 4
    centre = np.mean(path[start:], axis=0)
    back = [p + unit(p - centre) * r[i] * .72 for i, p in enumerate(path) if i >= start]
    ship.tube("gold", back, r[start:] * .66, 6, (True, True))
    return path


# the swan's neck at the prow, curling forward and down to its head
head = neck([(.070, .395), (.150, .428), (.225, .432), (.285, .426), (.335, .438), (.362, .470), (.356, .505),
             (.325, .522), (.298, .512)], [.026, .027, .023, .020, .019, .019, .017, .016], 3)
ship.tube("gold", [head[-1], V(0, .276, .500), V(0, .262, .488)], [.015, .008, .001], 8, (True, False))
for side in (1, -1):
    ship.box("dark", (side * .0145, .327, .517), (.005, .010, .010))
# the stern post, taller, curling aft
tail = neck([(.110, -.415), (.205, -.455), (.290, -.468), (.360, -.458), (.415, -.464), (.438, -.492), (.424, -.520),
             (.397, -.522), (.386, -.505)], [.022, .023, .021, .019, .017, .015, .012, .008], 3)
for path in (head, tail):
    ship.tube("gold", [path[2] - V(0, .008, 0), path[2] + V(0, .012, 0)], .030, 8, (True, True))  # a band round its foot
for side in (1, -1):  # the yellow stripe down each end of the hull
    ship.tube("gold", [hull.point(.405, t, side, .008) for t in (.06, .30, .56, .80, 1.0)], .0055, 4, (True, True))
    ship.tube("gold", [hull.point(-.428, t, side, .007) for t in (.20, .45, .70, 1.0)], .0050, 4, (True, True))
hull.strip(ship, "gold", .03, .0040, .24, .42, n=10, out=.004)

# the bronze ram, lying at the water
RAM = .058
ship.tube(BRONZE, [V(0, RAM, .385), V(0, RAM, .447)], [.036, .040], 12, (True, True))
for z, r in ((.412, .044), (.447, .045)):
    ship.tube(BRONZE, [V(0, RAM, z), V(0, RAM, z + .012)], r, 12, (True, True))
ship.tube(BRONZE, [V(0, RAM, .456), V(0, RAM, .480), V(0, RAM, .600)], [.031, .027, .0012], 10, (True, False))


def shield(centre, normal, r, sides=14):
    """A thin round shield, blue with a bronze rim and boss; its back, seen from over the deck, is blue too."""
    n = unit(normal)
    a = unit(np.cross(V(0, 1, 0), n))
    b = np.cross(n, a)

    def ring(radius, depth):
        return [centre + n * depth + (a * math.cos(t) + b * math.sin(t)) * radius
                for t in (math.tau * k / sides for k in range(sides))]

    def band(cell, r0, d0, r1, d1):
        lo, hi = ring(r0, d0), ring(r1, d1)
        for k in range(sides):
            m = (k + 1) % sides
            ship.poly(cell, [lo[k], lo[m], hi[m], hi[k]])

    band(BRONZE, r, 0, r, .005)
    band(BRONZE, r, .005, r * .86, .007)
    band("blue", r * .86, .007, r * .30, .010)
    band(BRONZE, r * .30, .010, r * .18, .019)
    ship.poly(BRONZE, ring(r * .18, .019))
    for cell, radius, depth in ((BRONZE, r, -.0002), ("blue", r * .84, -.0006), (BRONZE, r * .22, -.0012)):
        ship.poly(cell, ring(radius, depth)[::-1])


for side in (1, -1):
    for z in np.linspace(-.192, .190, 7):
        at = hull.point(z, 1.0, side, .009)
        shield(at + V(0, .019, 0), V(side, .12, (hull.half(z - .02) - hull.half(z + .02)) / .04), .0315)

# the oars, one long bank a side
for side, name in ((1, "oar_left"), (-1, "oar_right")):
    row = np.linspace(-.232, .222, 10)
    for i, z in enumerate(row):  # one node each, pivoting at its own oarlock, so the game can row them
        root = hull.point(z, .70, side, -.012)
        ship.part(f"{name}_{i + 1}", pivot=root)
        K.oar(ship, root, root + V(side * .212, .064 - root[1], -.040), width=.030, shaft="cream", blade="cream",
              radius=.0062, inboard=.010)
    ship.part("hull")
    for z in row:
        ship.box("dark", hull.point(z, .70, side, .004), (.008, .018, .021))
        ship.box(BRONZE, hull.point(z, .80, side, .007), (.010, .007, .012))

ship.part("hull")  # where the archers stand, for the game's arrows
ship.muzzles(lambda side: [hull.point(z, 1.0, side, -.02) + V(0, 0.045, 0) for z in np.linspace(-0.2, 0.2, 5)])

ship.write(output("trireme"))
