"""The missile cruiser: a long light grey hull, red below the water, one gun on the bow, a blue-sided house amidships
carrying a big white radome and a flat turning radar, and three great missile launchers raised aft of it.

After the bottom-right design of docs/unit-concepts/missile_cruiser/grid2-20261226-184016-001.webp."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from kit_modern import (Hull, Ship, V, disc, dome, lid, octagon, output, oval, panes, porthole, prism,  # noqa: E402
                        propeller, raft, rail, rect, rod, side_rail, turret)
from ship_plates import close_stem, plate_ship  # noqa: E402

# the concept's colours, in this process only: red anti-fouling, a smooth grey steel deck and cool light greys
for name, colour in (("wood", (172, 56, 36)), ("deck", (150, 156, 162)), ("paint", (204, 208, 210)),
                     ("light", (182, 187, 191))):
    shipkit.CELLS[name] = (*shipkit.CELLS[name][:2], colour, "metal")

ship = Ship()
plate_ship(ship, "missile_cruiser", (.213, .355, 1.028))  # the built model's extents
hull = Hull(
    stern=-0.50, bow=0.50,
    half=[(-0.50, .082), (-0.40, .093), (-0.20, .100), (0.05, .099), (0.22, .086), (0.34, .062), (0.43, .034),
          (0.50, .004)],
    keel=[(-0.50, .040), (-0.38, .006), (-0.20, .000), (0.30, .000), (0.43, .014), (0.50, .066)],
    sheer=[(-0.50, .118), (-0.20, .120), (0.10, .126), (0.30, .142), (0.50, .170)],
    section=[(0, .16), (.16, .68), (.40, .86), (.66, .93), (1.0, 1.0)])

WATER = .46  # the share of the side that is red; the draught in unit.json puts the sea a little under its top

ship.part("hull")
hull.band(ship, "wood", 0.0, WATER, n=40, steps=3)
hull.band(ship, "paint", WATER, 1.0, n=40, steps=4)
hull.close_end(ship, "wood", hull.stern, [0, .16, .40, WATER], -1)
hull.close_end(ship, "paint", hull.stern, [WATER, .66, 1.0], -1)
close_stem(ship, hull, ("wood", 0, WATER), ("paint", WATER, 1))
hull.strip(ship, "steel", .70, .0022, n=36)
hull.strip(ship, "yellow", .985, .0039, n=40, lift=.001)
rod(ship, "yellow", hull.point(-.50, .985, 1, .001), hull.point(-.50, .985, -1, .001), .0039)
lid(ship, hull, "deck", n=40, inset=.002)
for z in (.17, .20, .23, .29, .34):
    porthole(ship, hull, z, .84, .009)
for z in (.30, .33):
    porthole(ship, hull, z, .62, .007)
for side in (1, -1):
    # the anchor in its recess near the stem
    p = hull.point(.425, .72, side, .003)
    ship.tube("iron", [p + V(0, .012, 0), p - V(0, .012, 0)], .0032, 5, (True, True))
    ship.tube("iron", [p + V(0, -.010, -.010), p + V(0, -.012, 0), p + V(0, -.010, .010)], .0028, 4)
    # the rudder, under the counter
    ship.box("wood", (side * .042, .020, -.474), (.005, .034, .022))
side_rail(ship, hull, -.495, .47, n=24, height=.017, spacing=.033, inset=.008)
rail(ship, [hull.point(-.494, 1, 1, -.008), hull.point(-.494, 1, -1, -.008)], .017)


def slab(cell, centre, size, axes=None):
    """A box whose faces are armour plates, where wide enough for a seam."""
    centre = np.asarray(centre, float)
    axes = np.eye(3) if axes is None else np.asarray(axes, float)
    half = [axes[i] * size[i] / 2 for i in range(3)]
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (1, -1):
            c = centre + half[i] * s
            q = [c - half[j] - half[k], c + half[j] - half[k], c + half[j] + half[k], c - half[j] + half[k]][::s]
            if not ship.plating.quad(cell, q, axes[i] * s):
                ship.poly(cell, q)


def deck(z):
    return hull.sheer(z)


# ------------------------------------------------------------------ the bow
turret(ship, "turret_1", (0, deck(.325), .325), 1, s=1.05, barrels=1, length=.118, ring_cell="orange", roof_mark=False,
       elevate=.10)
for x, z, w, h, l in [(.016, .452, .010, .012, .010), (-.018, .440, .010, .012, .010), (0, .472, .008, .016, .008),
                      (.040, .385, .012, .010, .012), (-.040, .390, .012, .010, .012), (.050, .262, .012, .012, .012)]:
    ship.box("steel", (x, deck(z) + h / 2, z), (w, h, l))
for x in (-.012, .012):
    disc(ship, "steel", x, deck(.425), .425, .006, .009, 8)
rod(ship, "yellow", (-.038, deck(.40) + .004, .392), (-.014, deck(.43) + .004, .432), .0032, 5, (True, True))
# two canisters and their orange lockers against the front of the house
for x in (-.022, .006):
    ship.box("white", (x, deck(.255) + .013, .252), (.024, .026, .036))
    ship.box("steel", (x, deck(.255) + .027, .252), (.026, .004, .012))
for x in (.034, -.048):
    ship.box("orange", (x, deck(.25) + .008, .246), (.018, .016, .030))


# ------------------------------------------------------------------ the house amidships
def walls(outline, y0, y1, cells, inset=0.0, lid_cell="deck"):
    """A convex (x, z) outline, given with the port side first from aft, raised from y0 to y1 with its walls leaning in;
    cells[i] paints the wall from corner i to the next."""
    pts = [np.array(p, float) for p in outline]
    mid = sum(pts) / len(pts)
    span = np.abs(np.array(pts) - mid).max(0)
    scale = 1 - inset / np.maximum(span, 1e-6)
    low = [V(p[0], y0, p[1]) for p in pts]
    high = [V(mid[0] + (p[0] - mid[0]) * scale[0], y1, mid[1] + (p[1] - mid[1]) * scale[1]) for p in pts]
    quads = []
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        q = [low[i], low[j], high[j], high[i]]
        out = (low[i] + low[j]) / 2 - V(mid[0], y0, mid[1])
        normal = np.cross(q[1] - q[0], q[3] - q[0])
        if np.dot(normal, out) < 0:
            q = [low[j], low[i], high[i], high[j]]
        if not ship.plating.quad(cells[i], q, out):
            ship.poly(cells[i], q)
        quads.append(q)
    roof = high if np.cross(high[1] - high[0], high[2] - high[0])[1] > 0 else high[::-1]
    if not ship.plating.face(lid_cell, roof, V(0, 1, 0)):
        ship.poly(lid_cell, roof)
    return quads


Y = .118  # the house stands a little into the deck, which rises forward under it
TOP = .192
# corners from the port quarter forward, across the front, and back down starboard
house = [(.066, -.138), (.074, -.095), (.074, .155), (.046, .228), (-.046, .228), (-.074, .155), (-.074, -.095),
         (-.066, -.138)]
walls(house, Y, TOP, ["light", "blue", "blue", "light", "blue", "blue", "light", "light"], inset=.006)
for side in (1, -1):
    x = side * .0728
    # doors and vents let into the blue, and a rack of orange floats
    for z, w, h in ((-.062, .013, .036), (-.043, .013, .036), (.045, .020, .010), (.090, .020, .006)):
        ship.box("dark", (x, Y + .024 if h > .02 else Y + .046, z), (.003, h, w))
    ship.box("steel", (x, TOP - .020, -.072), (.004, .018, .038))
    for z in (-.084, -.072, -.060):
        raft(ship, (side * .0760, TOP - .020, z), .011, .0062)
    for z in (-.02, .012, .044):
        raft(ship, (side * .0755, Y + .020, z + .05), .020, .0046)

# the white bulwark of the bridge wings, standing proud of the blue forward
for side in (1, -1):
    ship.box("white", (side * .0715, TOP - .004, .072), (.012, .026, .135))
    ship.box("light", (side * .0715, TOP + .010, .072), (.015, .003, .137))
    for z in (.035, .058, .081):
        raft(ship, (side * .0715, TOP + .018, z), .019, .0062)
    rail(ship, [V(side * .068, TOP, -.132), V(side * .068, TOP, -.006)], .015)

# the bridge: a low house forward with a row of windows
bridge = [(.052, .022), (.058, .150), (.038, .196), (-.038, .196), (-.058, .150), (-.052, .022)]
quads = walls(bridge, TOP - .002, TOP + .036, ["paint"] * 6, inset=.005, lid_cell="light")
panes(ship, quads[1:4], "dark", .46, .78, .011, .006)
rail(ship, [V(x * .94, TOP + .034, z) for x, z in bridge], .013, closed=True, mid=False)
for x, z in ((.034, .162), (-.030, .140)):
    disc(ship, "steel", x, TOP + .034, z, .010, .008, 10)
    dome(ship, "light", (x, TOP + .045, z), .0085, 5, 10, lat0=-.4)
for x, z, h in ((.040, .112, .105), (-.042, .068, .120), (-.016, .170, .065)):
    rod(ship, "iron", (x, TOP + .034, z), (x, TOP + .034 + h, z), .0014, 4)

# the radome's platform aft, its drum and the white ball
walls(octagon(0, -.058, .118, .128, .24), TOP - .002, TOP + .040, ["paint"] * 8, inset=.009)
rail(ship, [V(x, TOP + .040, z) for x, z in octagon(0, -.058, .100, .110, .24)], .012, closed=True, mid=False)
disc(ship, "light", 0, TOP + .040, -.058, .050, .008, 20)
prism(ship, "paint", oval(0, -.058, .046, .046, 20), TOP + .048, TOP + .070)
disc(ship, "light", 0, TOP + .070, -.058, .048, .007, 20)
dome(ship, "white", (0, TOP + .114, -.058), .050, 14, 22, lat0=-1.05)

# the radar's pedestal and the slab it turns
RZ = .074
prism(ship, "light", rect(0, RZ, .056, .054), TOP + .034, TOP + .064, inset=.006)
disc(ship, "steel", 0, TOP + .064, RZ, .025, .008, 14)
disc(ship, "light", 0, TOP + .072, RZ, .020, .007, 14)
PY = TOP + .079
ship.part("radar_1", pivot=(0, PY, RZ))
prism(ship, "paint", rect(0, RZ, .032, .024), PY, PY + .016, inset=.003)
for x in (-.018, .018):
    ship.box("light", (x, PY + .022, RZ), (.008, .022, .012))
    disc(ship, "steel", x * 1.30, PY + .020, RZ, .005, .006, 8)
CY = PY + .050
slab("paint", (0, CY, RZ + .004), (.124, .046, .018))
for dy in (-.0235, .0235):
    ship.box("light", (0, CY + dy, RZ + .005), (.128, .005, .023))
for x in (-.063, .063):
    ship.box("light", (x, CY, RZ + .005), (.005, .046, .023))
for x in np.linspace(-.048, .048, 9):
    ship.box("steel", (x, CY, RZ + .0138), (.0028, .036, .0016))
for dy in (-.008, .008):
    ship.box("steel", (0, CY + dy, RZ + .0142), (.108, .0024, .0016))
ship.box("steel", (0, CY, RZ - .008), (.060, .022, .008))
ship.part("hull")

# gear on the house's roof abaft the radome platform
for x, z in ((.042, -.118), (-.040, -.122)):
    ship.box("orange", (x, TOP + .008, z), (.018, .016, .018))
ship.box("white", (.006, TOP + .009, -.122), (.028, .018, .018))
rod(ship, "steel", (.006, TOP + .018, -.122), (.006, TOP + .040, -.122), .0028)
ship.box("steel", (.006, TOP + .040, -.122), (.024, .004, .006))


# ------------------------------------------------------------------ the launchers
TILT = math.radians(29)
ALONG = V(0, math.sin(TILT), math.cos(TILT))  # they rise toward the bow
UP = V(0, math.cos(TILT), -math.sin(TILT))
AXES = [V(1, 0, 0), UP, ALONG]
LENGTH, WIDE, TALL = .150, .033, .042
FOOT_Z = -.292

ship.part("hull")
for i, x in enumerate((-.054, 0, .054)):
    foot = V(x, deck(FOOT_Z) + .006, FOOT_Z)  # the low end's underside
    mid = foot + ALONG * LENGTH / 2 + UP * TALL / 2

    def on(along, up, across=0.0):
        return mid + ALONG * along + UP * up + V(across, 0, 0)

    slab("steel", mid, (WIDE, TALL, LENGTH), AXES)
    slab("paint", on(.004, TALL / 2 + .002), (WIDE * .90, .004, LENGTH - .016), AXES)
    ship.box("dark", on(-LENGTH * .38, TALL / 2 + .0045), (WIDE * .60, .0012, .020), axes=AXES)
    ship.box("steel", on(-LENGTH * .38, TALL / 2 + .0052), (WIDE * .10, .0014, .018), axes=AXES)
    # the vent panel by the mouth
    ship.box("steel", on(LENGTH * .36, TALL / 2 + .0045), (WIDE * .60, .0016, .026), axes=AXES)
    for k in range(4):
        ship.box("dark", on(LENGTH * .36 + (k - 1.5) * .006, TALL / 2 + .0056), (WIDE * .48, .0008, .0022), axes=AXES)
    for side in (1, -1):
        ship.box("yellow", on(0, -TALL / 2 + .004, side * (WIDE / 2 + .001)), (.003, .008, LENGTH), axes=AXES)
        for k in range(5):
            ship.box("iron", on(-LENGTH * .40 + k * LENGTH * .2, -TALL / 2 + .004, side * (WIDE / 2 + .0028)),
                     (.0012, .006, .006), axes=AXES)
    # the frames round both ends, and the mouth's cover
    for end in (-1, 1):
        for up in (-1, 1):
            ship.box("yellow" if end < 0 else "steel", on(end * (LENGTH / 2 - .003), up * TALL / 2),
                     (WIDE + .006, .006, .007), axes=AXES)
        for side in (1, -1):
            ship.box("yellow" if end < 0 else "steel", on(end * (LENGTH / 2 - .003), 0, side * WIDE / 2),
                     (.006, TALL, .007), axes=AXES)
    ship.box("steel", on(LENGTH / 2 + .001, 0), (WIDE * .72, TALL * .72, .002), axes=AXES)
    ship.box("steel", on(-LENGTH / 2 - .001, 0), (WIDE * .72, TALL * .72, .002), axes=AXES)
    # the cradle under it
    for f, r in ((.42, .0045), (.80, .0050)):
        under = foot + ALONG * LENGTH * f
        for side in (1, -1):
            rod(ship, "steel", (x + side * .012, deck(under[2]), under[2]), (x + side * .012, under[1], under[2]), r, 5)
    ship.marker(f"muzzle_missile_{i + 1}", on(LENGTH / 2 + .006, 0), toward=ALONG)

# ------------------------------------------------------------------ the quarterdeck
for x, z in ((.010, -.352), (.012, -.398)):
    ship.box("orange", (x, deck(z) + .009, z), (.034, .018, .028))
    for dz in (-.007, .007):
        ship.box("yellow", (x, deck(z) + .0185, z + dz), (.034, .001, .003))
for x, z, r, h in [(.052, -.405, .007, .012), (.046, -.425, .009, .008), (-.040, -.440, .009, .010),
                   (-.052, -.455, .007, .014), (.060, -.470, .005, .010), (-.020, -.375, .005, .006),
                   (-.062, -.330, .005, .008), (.066, -.350, .005, .008)]:
    disc(ship, "steel", x, deck(z), z, r, h, 10)
    disc(ship, "dark", x, deck(z) + h, z, r * .55, .002, 8)
for side in (1, -1):
    for z in (-.468, -.447, -.426, -.355, -.331):
        raft(ship, (side * (hull.half(z) - .016), deck(z) + .010, z), .019, .0090)

propeller(ship, "propeller_1", (.028, .030, -.458), .024)
propeller(ship, "propeller_2", (-.028, .030, -.458), .024)

ship.part("hull")
ship.searchlight((.046, TOP + .034, .166), (.6, 0, .8), cell="steel")
ship.write(output("missile_cruiser"))
