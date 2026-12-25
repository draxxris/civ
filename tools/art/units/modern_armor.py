"""Modern armour: a two-slope glacis, chamfered sponsons stepping in and out over segmented side skirts, a raised engine
hump, a bevelled turret with a rear bustle and framed owner-colour panels, twin rows of missile cells and a very long gun.
The variety is in the shapes; every plate lies flat on the face under it."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_tanks import (Ship, V, across, bolt, bolts, box, cyl, flat, gun, loft, mirrored, panel, ring_at, track,  # noqa: E402
                       unit, wheel, write)
from kit_tanks import plate, soften, split  # noqa: E402
from panel_plates import hold  # noqa: E402

# a few large plates: seams dark enough to give depth, not so dark that they draw black lines
soften(edge=.32, near=.65, foot=.55)

TAU = math.tau
hold("modern_armor", (.746, .610, 1.595))  # the built model's extents: the mech's rivets
ship = Ship()
ship.part("hull")


def plated(cell, rings, ends=False, skip=(), **kw):
    """A solid lofted through rings, with a flat plate on each face. skip names faces (band, side) left bare."""
    loft(ship, cell, rings, top=True, bottom=ends, shade=.7)
    middle = sum(np.sum(r, axis=0) for r in rings) / sum(len(r) for r in rings)
    faces = [((k, i), [rings[k][i], rings[k][(i + 1) % len(rings[k])], rings[k + 1][(i + 1) % len(rings[k])],
                       rings[k + 1][i]]) for k in range(len(rings) - 1) for i in range(len(rings[k]))]
    faces.append(("top", list(rings[-1])))
    if ends:
        faces.append(("bottom", list(rings[0])))
    for key, q in faces:
        if key in skip:
            continue
        out = unit(np.cross(q[1] - q[0], q[2] - q[0]))
        if np.dot(out, sum(q) / len(q) - middle) < 0:
            out = -out
        plate(ship, cell, [c + out * .001 for c in q], out, **kw)


TX = .262
for side, name in ((1, "track_left"), (-1, "track_right")):
    x = side * TX
    track(ship, name, x, .10, [(-.495, .115, .058), (-.39, .070, .074), (.37, .070, .074), (.48, .115, .060)],
          thick=.015, step=.034)
    base = 0 if side > 0 else 8
    xw = x + side * .030
    wheel(ship, f"wheel_{base + 1}", xw, .115, -.495, .055, .075, side, teeth=12, face="gun", hub="light", sides=12)
    for k, z in enumerate(np.linspace(-.375, .360, 6)):
        wheel(ship, f"wheel_{base + 2 + k}", xw, .070, z, .073, .075, side, face="steel", hub="light", sides=12)
    wheel(ship, f"wheel_{base + 8}", xw, .115, .48, .056, .075, side, teeth=12, face="light", hub="light", sides=12)

# hull tub, deck and glacis
across(ship, "light", [(-.53, .10), (-.48, .045), (.44, .045), (.54, .14), (.46, .20), (-.53, .20)], -.20, .20)
DECK_PROFILE = [(-.54, .165), (.555, .150), (.565, .170), (.435, .228), (.30, .245), (-.54, .245)]
across(ship, "paint", DECK_PROFILE, -.212, .212)

for side in (1, -1):
    # sponsons over the track, their upper flanks chamfered, stepping in and out along the hull and down at the nose
    def section(z, out, top, wide, deep, floor=.185, side=side):
        return [V(side * x, y, z) for x, y in ((.205, floor), (out, floor), (out, top - deep), (out - wide, top),
                                               (.205, top))]

    # faces of a section: 0 floor, 1 outer wall, 2 chamfer, 3 top, 4 inner wall
    # tall boxes at the back and abreast of the turret, deep steps down between them; what sits under the turret's swing
    # stays below its base
    for za, zb, out, top, wide, deep in ((-.545, -.400, .338, .276, .048, .040), (-.400, -.150, .304, .214, .028, .018),
                                         (-.150, .130, .342, .249, .060, .046), (.130, .320, .304, .214, .028, .018)):
        rings_ = [section(za, out, top, wide, deep), section(zb, out, top, wide, deep)]
        cell = "light" if top < .23 else "paint"  # the sunk decks a shade greyer, so the steps read from above
        loft(ship, cell, rings_, top=True, bottom=True)
        for i in (2, 3):
            q = [rings_[0][i], rings_[0][(i + 1) % 5], rings_[1][(i + 1) % 5], rings_[1][i]]
            out_ = V(side * deep, wide, 0) if i == 2 else V(0, 1, 0)
            plate(ship, cell, [c + unit(out_) * .001 for c in q], out_, width=.011, lift=.003, rivets=.075,
                  rivet=.0052, shade=1.0 if cell == "paint" else .8)
    nose = [section(.320, .340, .254, .054, .044, .170), section(.565, .326, .171, .030, .012, .150)]
    loft(ship, "paint", nose, top=True, bottom=True)
    for i in (2, 3):
        q = [nose[0][i], nose[0][(i + 1) % 5], nose[1][(i + 1) % 5], nose[1][i]]
        plate(ship, "paint", [c + V(0, .001, 0) for c in q], V(side * .5, 1, .3), width=.011, lift=.003)

    # segmented skirt with its yellow lower edge
    edges = [-.54, -.385, -.215, -.045, .125, .295, .46]
    for i, (za, zb) in enumerate(zip(edges[:-1], edges[1:])):
        low = .170 if i == 0 else .140
        zz = [(za + .004, low), (zb - .004, .140), (zb - .004, .212), (za + .004, .212)]
        across(ship, "light" if i % 2 else "paint", zz, side * .318, side * .340)
        cyl(ship, "yellow", (side * .338, low + .004, za + .006), (side * .338, .144, zb - .006), .0055, 4)
        for z in (za + .03, zb - .03):
            bolt(ship, (side * .340, .192, z), (side, 0, 0), .007)
    across(ship, "paint", [(.46, .140), (.53, .148), (.565, .170), (.46, .212)], side * .300, side * .340)
    for za, zb, low in ((-.525, -.225, .176), (-.205, .115, .152), (.135, .450, .152)):
        plate(ship, "paint", [V(side * .340, y, z) for z, y in ((za, low), (zb, low), (zb, .208), (za, .208))],
              V(side, 0, 0), width=.014, rivets=.085)
    # mud flaps, front and back
    box(ship, "iron", (side * .268, .118, .562), (.105, .058, .014), pitch=.15)
    box(ship, "iron", (side * .268, .135, -.555), (.105, .070, .012))
    for z in (-.36, -.17, .08, .30):
        box(ship, "orange", (side * .342, .200, z), (.008, .016, .030))
    # front lamps and stowage blocks
    box(ship, "amber", (side * .235, .224, .44), (.070, .040, .045), pitch=.34)
    for dx in (-.018, .018):
        box(ship, "orange", (side * .235 + dx, .230, .465), (.024, .022, .012), pitch=.34)
    for k in range(3):
        box(ship, "orange" if k != 1 else "gun", (side * (.225 + k * .030), .257, .350), (.026, .018, .050), pitch=.34)
    # tow hooks
    cyl(ship, "light", (side * .12, .125, .52), (side * .12, .125, .575), .018, 8)
    cyl(ship, "orange", (side * .12, .130, .575), (side * .12, .085, .580), .010, 6)

# glacis plates, driver's hatch and engine deck
def glacis(x, z):
    """A point just on the sloping front, between its crest and the nose."""
    return V(x, float(np.interp(z, (.30, .435, .565), (.246, .229, .171))), z)


# a plate on each slope of the front
for za, zb, half in ((.355, .428, .188), (.444, .552, .188)):
    plate(ship, "paint", [glacis(x, z) for x, z in ((-half, za), (half, za), (half, zb), (-half, zb))],
          V(0, 1, .3), width=.016, lift=.004, rivets=.075)
cyl(ship, "gun", (0, .232, .33), (0, .246, .335), .040, 10)
box(ship, "amber", (.0, .244, .315), (.070, .022, .028))  # low enough for the turret's corners to pass over
box(ship, "orange", (.0, .246, .315), (.035, .022, .030))
# the engine hump at the back, behind the turret's swing (its rear corners reach .37 from the ring) and under the
# barrel turned astern, its sides and front sloped
HUMP = .276
plated("light", [ring_at([(-.200, -.552), (.200, -.552), (.200, -.430), (-.200, -.430)], .244),
                 ring_at([(-.148, -.540), (.148, -.540), (.148, -.468), (-.148, -.468)], HUMP)],
       width=.010, lift=.003)
for x in (-.07, .07):
    for k in range(4):
        box(ship, "gun", (x, HUMP + .005, -.530 + k * .018), (.11, .005, .009))
    box(ship, "amber", (x * 2.4, .19, -.548), (.05, .03, .014))
box(ship, "paint", (0, .252, -.28), (.34, .016, .05))
for x in np.linspace(-.18, .18, 7):
    bolt(ship, (x, .215, -.541), (0, 0, -1), .006)

# the turret
CZ = -.055
cyl(ship, "gun", (0, .235, CZ), (0, .258, CZ), .20, 18)
ship.part("turret_1", pivot=(0, .258, CZ))


WIDE = 1.07  # the gun house spreads nearly to the fenders


def tz(outline):
    return [(x * WIDE, z + CZ) for x, z in outline]


base = tz(mirrored([(.215, -.285), (.262, -.07), (.262, .075), (.105, .285)]))
mid = tz(mirrored([(.215, -.285), (.265, -.07), (.262, .080), (.110, .292)]))
roof = tz(mirrored([(.148, -.270), (.158, -.08), (.154, .048), (.070, .188)]))
rings = [ring_at(base, .258), ring_at(mid, .305), ring_at(roof, .412)]
loft(ship, "paint", rings)

# the turret's walls: a greyer base band, then a white plate on every upper face with the owner colour framed in it
middle = V(0, .33, CZ)
for i in range(len(base)):
    j = (i + 1) % len(base)
    for low, high, cell in ((0, 1, "light"), (1, 2, "paint")):
        q = [rings[low][i], rings[low][j], rings[high][j], rings[high][i]]
        out = unit(np.cross(q[1] - q[0], q[3] - q[0]))
        if np.dot(out, sum(q) / 4 - middle) < 0:
            out = -out
        plate(ship, cell, [c + out * .001 for c in q], out, width=.012, lift=.003,
              rivets=.085 if cell == "paint" else 0, shade=1.0 if cell == "paint" else .78)
        if cell == "paint" and i in (1, 2, 4, 5):
            plate(ship, "blue", [c + out * .004 for c in split(q, .09, .91, .11, .89)], out, width=.012, lift=.005,
                  rivets=.052, rivet=.0055)

TOP = .414


def roof_plate(cell, pts, y=TOP, **kw):
    plate(ship, cell, [V(x * WIDE, y, z + CZ) for x, z in pts], V(0, 1, 0), **kw)


roof_plate("paint", [(-.142, -.262), (.142, -.262), (.156, -.08), (.154, -.052), (-.154, -.052), (-.156, -.08)],
           width=.014, lift=.004, rivets=.07)
roof_plate("paint", [(-.154, -.046), (.154, -.046), (.152, .046), (.069, .180), (-.069, .180), (-.152, .046)],
           width=.014, lift=.004, rivets=.07)
# the roof's owner colour: two framed panels, flat on the roof plate
for side in (1, -1):
    roof_plate("blue", [(side * x, z) for x, z in ((.012, -.022), (.132, -.022), (.132, .042), (.064, .158), (.012, .158))],
               y=TOP + .004, width=.011, lift=.005, rivets=.055, rivet=.0052)

# the bustle: a stowage box off the back of the turret, a step below the roof, its underside sloped
plated("paint", [ring_at(tz([(-.135, -.345), (.135, -.345), (.135, -.235), (-.135, -.235)]), .318),
                 ring_at(tz([(-.148, -.385), (.148, -.385), (.148, -.235), (-.148, -.235)]), .352),
                 ring_at(tz([(-.140, -.378), (.140, -.378), (.140, -.235), (-.140, -.235)]), .400)],
       ends=True, width=.009, lift=.003)

for side in (1, -1):
    # two missile boxes in a row on the rear flank, their cells facing forward
    for za, zb in ((-.305, -.170), (-.155, -.005)):
        xa, xb = side * .228, side * .368
        mid_x, mid_z = (xa + xb) / 2, (za + zb) / 2 + CZ
        length, wide = zb - za, abs(xb - xa)
        box(ship, "paint", (mid_x, .444, mid_z), (wide, .092, length))
        box(ship, "light", (mid_x, .494, mid_z), (wide * .80, .012, length * .80))
        for z in (za + CZ + .010, zb + CZ - .010):
            box(ship, "yellow", (mid_x, .444, z), (wide + .010, .102, .018))
        for i in (-1, 1):
            for j in (-1, 1):
                x, y, z = mid_x + i * wide * .23, .444 + j * .023, zb + CZ - .002
                cyl(ship, "gun", (x, y, z), (x, y, z + .016), .022, 8)
                cyl(ship, "orange", (x, y, z + .014), (x, y, z + .019), .012, 7)
    box(ship, "gun", (side * .235, .370, -.155 + CZ), (.07, .05, .26))

# mantlet, sight box, hatches and aerials
front = .285 + CZ
box(ship, "paint", (0, .328, front - .040), (.115, .085, .110))  # reaches back into the sloped front
box(ship, "light", (0, .335, front + .022), (.075, .060, .022))
for x in (-.022, .022):
    bolt(ship, (x, .358, front + .034), (0, 0, 1), .008)
box(ship, "light", (-.125, .439, -.075 + CZ), (.085, .055, .070))
box(ship, "dark", (-.125, .442, -.037 + CZ), (.060, .028, .008))
box(ship, "paint", (-.125, .472, -.085 + CZ), (.095, .012, .085))
box(ship, "amber", (.075, .424, -.135 + CZ), (.085, .022, .060))
box(ship, "orange", (.075, .438, -.135 + CZ), (.050, .012, .034))
for x, z in ((-.07, -.20), (.09, -.23)):
    cyl(ship, "light", (x, .410, z + CZ), (x, .424, z + CZ), .045, 12)
    cyl(ship, "gun", (x - .02, .428, z + CZ), (x + .02, .428, z + CZ), .007, 6)
box(ship, "amber", (-.075, .376, -.386 + CZ), (.07, .022, .016))
for i, x in enumerate((-.165, .160)):
    z = -.262 + CZ
    ship.part("turret_1")
    cyl(ship, "gun", (x, .39, z), (x, .43, z), .010, 6)
    ship.part(f"whip_{i + 1}", pivot=(x, .43, z))  # lashes while driving (src/Ariel.Godot/Ride)
    cyl(ship, "iron", (x, .43, z), (x, .59, z), .0042, 5)

ship.part("barrel_1", pivot=(0, .333, front + .02))
tip = gun(ship, (0, .333, front + .025), (0, .012, 1),
          [("gun", .000, .060, .040), ("gun", .055, .215, .027), ("iron", .212, .235, .040), ("gun", .235, .345, .046),
           ("iron", .345, .370, .038), ("gun", .368, .385, .044), ("gun", .385, .700, .025),
           ("iron", .695, .775, .034)], sides=12, bore=.017)
box(ship, "iron", (0, .333 + .012 * .73 + .034, front + .025 + .73), (.020, .016, .060))
ship.marker("muzzle_1", tip)

write(ship, "modern_armor", {"barrel_1": "turret_1", "whip_1": "turret_1", "whip_2": "turret_1"})
