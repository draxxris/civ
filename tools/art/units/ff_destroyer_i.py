"""The FF destroyer: a flat grey wedge with slanted blue flanks, one turret with a single long gun and two square drives."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shipkit import Ship, V, output, unit  # noqa: E402
import kit_future as k  # noqa: E402
import shipkit  # noqa: E402
from PIL import Image  # noqa: E402
from ship_plates import plate_ship  # noqa: E402

_kit_atlas = shipkit.atlas


def _drive_atlas():
    """This ship's own two cells: "cream" becomes scorched drive paint, "glow" a white-hot port."""
    page = _kit_atlas()
    size = shipkit.CELL
    rng = np.random.default_rng(23)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / (size - 1)

    def noise(w, h):
        small = rng.random((h, w)).astype(np.float32)
        return np.asarray(Image.fromarray(small).resize((size, size), Image.BICUBIC)) - 0.5

    def ramp(t, stops):
        return np.stack([np.interp(t, [p for p, _ in stops], [c[i] for _, c in stops]) for i in range(3)], -1)

    # v runs up the cell: soot, burnt brown, amber, clean yellow; licks of heat reach unevenly
    heat = 1 - y + (noise(22, 3) * .42 + noise(64, 5) * .22 + noise(10, 10) * .14) * np.clip(y * 2.2, 0, 1)
    scorch = ramp(heat, [(0, (34, 24, 22)), (.16, (58, 34, 24)), (.36, (132, 66, 24)), (.56, (198, 112, 22)),
                         (.78, (232, 160, 30)), (1, (244, 188, 40))])
    scorch *= (1 + noise(48, 4) * .22 + noise(64, 64) * .10)[..., None]
    # soot streaks and a little worn paint
    streak = np.clip(noise(40, 3) * 3.2 - .55, 0, 1) * np.clip(1.15 - heat, 0, 1)
    scorch *= (1 - .55 * streak)[..., None]
    wear = (noise(30, 30) > .36) & (heat > .6) & (heat < .9)
    scorch[wear] = scorch[wear] * .55 + np.array((150, 140, 120)) * .45
    # the port: white-yellow at the heart, deep orange at the rim
    r = np.hypot((x - .5) * 1.15, (y - .5) * .85) * 2
    glow = ramp(r, [(0, (255, 244, 180)), (.40, (255, 210, 80)), (.80, (255, 158, 30)), (1, (240, 104, 14))])
    for name, tile in (("cream", scorch), ("glow", glow)):
        cx, cy = shipkit.CELLS[name][:2]
        page.paste(Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)), (cx * size, cy * size))
    return page


shipkit.atlas = _drive_atlas
ship = Ship()
plate_ship(ship, "ff_destroyer_i", (0.379, 0.291, 1.032))


def section(w, keel, sheer):
    h = sheer - keel
    w, sheer = w * 1.14, sheer * 1.07
    h = sheer - keel
    # the side leans in a little, then the last facet chamfers it up to the deck
    return [(0, keel), (w * .70, keel + h * .03), (w * 1.05, keel + h * .22), (w * 1.09, keel + h * .32),
            (w * .98, keel + h * .76), (w * .80, sheer)]


hull = k.Loft([(-.42, section(.142, .012, .128)), (-.24, section(.150, .000, .130)), (-.02, section(.146, .000, .132)),
               (.16, section(.116, .004, .137)), (.32, section(.068, .022, .146)), (.43, section(.030, .056, .154)),
               (.52, section(.001, .140, .166))])
ship.part("hull")
hull.skin(ship, ["deck", "wood", "paint", "paint", "paint"], deck="wood", ends="paint")
# the slanted owner panel on each flank
lo = lambda z: 1.35
hi = lambda z: 1.35 + 3.62 * min(1, max(0, (z + .27 - .0) / .10)) * min(1, max(0, (.30 - z) / .10))
hull.panel(ship, "blue", -.27, .30, 1.45, lambda z: max(1.45, hi(z)), out=.003)
hull.line(ship, "gold", 1.0, .0055, out=.002)
hull.line(ship, "rope", 3.0, .0020, out=.002)
hull.line(ship, "iron", 4.0, .0036, out=.003)
hull.line(ship, "blade", 5.0, .0040, lift=.001)
hull.line(ship, "gold", 5.0, .0034, -.42, -.10, out=-.008, lift=.004)
for s in (1, -1):
    # yellow chevron at the bow
    for a, b in (((.30, 3.90), (.40, 3.85)), ((.40, 3.85), (.365, 1.8)), ((.355, 3.2), (.315, 2.7))):
        ship.tube("gold", [hull.at(z, t, s, .006) for z, t in (a, b)], .0062, 4, (True, True))
    # flank hatches, slots and rivets
    for z in (-.18, -.05, .08):
        ship.box("dark", hull.at(z, 1.3, s, .003), (.006, .012, .045))
        ship.box("mast", hull.at(z, 1.3, s, .006) + V(0, -.010, 0), (.008, .008, .020))
    for z in (-.36, -.31):
        ship.box("wood", hull.at(z, 3.3, s, .003), (.006, .028, .034))
    for z in (.33, .37):
        ship.box("deck", hull.at(z, 3.0, s, .001), (.008, .014, .022))
    k.rivets(ship, [hull.at(z, 3.85, s, .004) for z in np.linspace(-.40, .40, 22)], .0045, "iron")
    k.rivets(ship, [hull.at(z, 1.15, s, .002) for z in np.linspace(-.38, .28, 24)], .0045, "mast")
    for z in (-.33, -.10, .18):
        ship.tube("rope", [hull.at(z, t, s, .002) for t in (1.0, 2.0, 3.0, 4.0, 5.0)], .0017, 3)
    # low yellow rails at the stern
    k.rail(ship, [hull.at(z, 1.9, s, .022) for z in (-.41, -.30, -.19)], .030, "gold", .035, .0032)
    for z in (-.40, -.20):
        ship.tube("gold", [hull.at(z, 1.9, s, -.002), hull.at(z, 1.9, s, .024)], .004, 4)

# deck plating, hatches and the bow spine
y = hull.deck_y
for x, z, w, l in ((-.055, -.31, .050, .060), (.010, -.31, .050, .060), (-.055, -.252, .050, .040),
                   (.070, -.32, .034, .040), (.082, -.22, .030, .075), (-.095, -.215, .030, .045),
                   (.082, .078, .030, .050), (-.070, .07, .030, .040), (.052, .17, .024, .070),
                   (-.040, .22, .022, .050), (.022, .29, .024, .040)):
    k.hatch(ship, x, y(z), z, w, l, "deck", "wood", .008)
for x in (-.028, .028):
    ship.tube("deck", [V(x, y(z) + .002, z) for z in (.02, .16, .32)] + [V(x * .15, y(.45) + .002, .45)], .0035, 4)
for s in (1, -1):
    ship.tube("rope", [V(s * hull.half(z) * .76, y(z) + .002, z) for z in (-.40, -.22, -.02, .16, .32, .42)], .0018, 3)
    k.rivets(ship, [V(s * hull.half(z) * .90, y(z) + .002, z) for z in np.linspace(-.40, .38, 28)], .0045, "iron")
for z in (-.37, -.14, .12, .34):
    ship.tube("rope", [V(-hull.half(z) * .9, y(z) + .001, z), V(hull.half(z) * .9, y(z) + .001, z)], .0017, 3)
ship.box("red", (.02, y(.395) + .004, .395), (.012, .006, .022))
ship.box("paint", (0, y(.44) + .004, .44), (.012, .010, .075))

# the two drives: clean yellow hoods, each with a mouth sunk into its raked aft face, scorched only round the lip.
# Scorch patches run v = 0 at the sooty lip to v = 1 on clean paint.
def patch(cell, pts, uv, facing, shade=1.0):
    pts = np.asarray(pts, float)
    if np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), facing) < 0:
        pts, uv = pts[::-1], uv[::-1]
    ship.poly(cell, pts, uvs=uv, shade=shade)


for s in (1, -1):
    x = s * .074
    up = unit(V(0, .108, .052))
    out = unit(V(0, .052, -.108))
    across = V(1, 0, 0)
    axes = [across, up, out]
    centre = V(x, .084, -.474)
    mid = centre + out * .003

    def face_at(a, b, lift):
        return mid + across * a + up * b + out * lift

    def at(a, b, depth=0.0):
        return centre + across * a + up * b - out * depth

    low = [V(x - .052, .030, -.500), V(x + .052, .030, -.500), V(x + .052, .030, -.405), V(x - .052, .030, -.405)]
    high = [V(x - .042, .138, -.448), V(x + .042, .138, -.448), V(x + .042, .138, -.405), V(x - .042, .138, -.405)]
    inside = V(x, .084, -.430)
    k.face(ship, "gold", low, inside, .9)
    k.face(ship, "gold", high, inside)
    for i in (1, 2, 3):  # flank, forward end, flank; the aft face is built round the mouth
        j = (i + 1) % 4
        k.face(ship, "gold", [low[i], low[j], high[j], high[i]], inside, .93)

    # the aft face: clean paint outside, a narrow burnt band round the mouth
    hood = [at(-.052, -.060), at(.052, -.060), at(.042, .060), at(-.042, .060)]
    burn = [(-.043, -.050), (.043, -.050), (.040, .050), (-.040, .050)]
    mouth = [(-.029, -.036), (.029, -.036), (.029, .036), (-.029, .036)]
    for i in range(4):
        j = (i + 1) % 4
        k.face(ship, "gold", [hood[i], hood[j], at(*burn[j]), at(*burn[i])], inside, .93)
        u0 = (.24 * i + (.03 if s > 0 else .41)) % .7
        patch("cream", [at(*mouth[i]), at(*burn[i]), at(*burn[j]), at(*mouth[j])],
              [(u0, 0), (u0, 1), (u0 + .28, 1), (u0 + .28, 0)], out, .93)
        # inner walls, sooty at the lip and heat-browned toward the plate
        wall = [at(*mouth[i]), at(*mouth[j]), at(*mouth[j], .023), at(*mouth[i], .023)]
        patch("cream", wall, [(u0, .02), (u0 + .28, .02), (u0 + .28, .55), (u0, .55)],
              at(0, 0, .0115) - sum(wall) / 4, .85)
        ship.box("iron", face_at(mouth[i][0] * 1.27, mouth[i][1] * 1.30, -.0022), (.006, .006, .003), axes=axes)
    # the hot plate at the bottom of the mouth, behind two dark bars
    patch("glow", [at(a, b, .023) for a, b in mouth], [(0, 0), (1, 0), (1, 1), (0, 1)], out)
    for a in (-.0098, .0098):
        ship.box("dark", at(a, 0, .018), (.0040, .072, .004), axes=axes)
    # the outer lips
    for d in (-1, 1):
        ship.box("gold", face_at(0, d * .058, .001), (.090, .006, .010), axes=axes)
        ship.box("gold", face_at(d * .046, 0, .001), (.005, .112, .010), axes=axes)
    for d in (1, -1):
        # a service panel and its fixings on the flank
        ship.box("gold", (x + d * .0505, .060, -.424), (.004, .026, .022))
        for dy in (-.010, .010):
            for dz in (-.008, .008):
                ship.box("iron", (x + d * .0532, .060 + dy, -.424 + dz), (.003, .004, .004))
    k.hatch(ship, x, .137, -.427, .044, .030, "paint", "wood", .006)
ship.box("iron", (0, .065, -.423), (.040, .050, .010))
ship.box("red", (.113, .070, -.424), (.020, .032, .006))

# the turret: a low faceted oval, longer than it is wide, yellow flanks and a blue roof on a dark ring; one long gun
TZ = -.085
ty = y(TZ)


def oval(half_width, half_length):
    """12 facets about the turret axis, round by port from the after face."""
    plan = ((.34, -1), (.76, -.78), (1, -.36), (1, .28), (.74, .74), (.32, 1),
            (-.32, 1), (-.74, .74), (-1, .28), (-1, -.36), (-.76, -.78), (-.34, -1))
    return [(x * half_width, TZ + z * half_length) for x, z in plan]


ring, rim = oval(.103, .178), oval(.097, .172)
k.prism(ship, "iron", ring, ty - .004, rim, ty + .014, top="dark")
ship.part("turret_1", pivot=(0, ty, TZ))
k.prism(ship, "dark", oval(.090, .161), ty + .014, oval(.090, .161), ty + .022, top="dark")
low, mid, top = oval(.085, .156), oval(.083, .154), oval(.058, .120)
sides = ["paint", "gold", "gold", "gold", "blade", "blue", "blade", "gold", "gold", "gold", "paint", "paint"]
with ship.plating.turret():
    k.prism(ship, "gold", low, ty + .020, mid, ty + .044)
    k.prism(ship, "gold", mid, ty + .044, top, ty + .080, top="blue", side_cells=sides)
    ship.plating.corner_studs([V(x, ty + .080, z) for x, z in top])  # the roof is painted, and riveted like the others
    for a, b in zip(top, top[1:] + top[:1]):
        ship.tube("rope", [V(a[0], ty + .0805, a[1]), V(b[0], ty + .0805, b[1])], .0024, 3)
    for a, b in zip(mid, top):
        ship.tube("rope", [V(a[0], ty + .0445, a[1]), V(b[0], ty + .080, b[1])], .0018, 3)
    k.grille(ship, "mast", (-.008, ty + .084, TZ - .065), V(.050, 0, 0), V(0, 0, .046), (0, 1, 0), 4)
    k.slab(ship, "blade", 0, ty + .056, TZ + .106, .056, .040, .060, .7)
    ship.tube("iron", [V(-.034, ty + .080, TZ + .128), V(.034, ty + .080, TZ + .128)], .010, 10, (True, True))
    with ship.elevating((0, ty + .082, TZ + .142)):
        k.barrel(ship, (0, ty + .082, TZ + .142), (0, .035, 1), .36, .0115, "blade", 10)
    for s in (1, -1):
        ship.box("iron", (s * .018, ty + .076, TZ + .157), (.009, .012, .055))
        k.rivets(ship, [V(s * .080, ty + .052, TZ + d) for d in (-.040, -.004, .030)], .006, "iron")
ship.tube("mast", [V(.040, ty + .078, TZ - .040), V(.040, ty + .132, TZ - .040)], .0045, 6)
k.slab(ship, "mast", .040, ty + .127, TZ - .036, .022, .016, .028, .8)

k.centre(ship)
ship.write(output("ff_destroyer_i"))
