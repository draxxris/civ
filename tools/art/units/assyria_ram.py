"""The battering ram: an iron-nosed log slung on ropes inside a wheeled timber frame, under a steep gable of hide panels
held by battens, its front covered in blue planks and its ridge capped with yellow timber."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_siege import (Ship, V, X, Y, Z, band, disc, flat, lashing, lathe, plate, pole, rope_line, stud,  # noqa: E402
                       timber, torus, unit, v3, wheel, write)

TAU = math.tau
ship = Ship()
FRONT, BACK = .285, -.445          # the roof's two gables
RIDGE, EAVE = .690, .335
HALF = .285                        # the roof's half width at the eaves
SILL = .185

ship.part("hull", pivot=(0, 0, 0))
for s in (1, -1):
    x = s * .190
    # the two long sills, their ends bound
    timber(ship, "brown", (x, SILL, -.505), (x, SILL, .405), .064, .068)
    for z in (-.445, -.105, .325):
        lashing(ship, (x, SILL, z), Z, .046, 3, .009, 10, 3)
    # an outer rail above the wheels' hubs, on blocks
    timber(ship, "brown", (s * .225, .262, -.470), (s * .225, .262, .300), .034, .038)
    for z in (-.300, -.060, .160):
        pole(ship, "amber", (s * .185, .248, z), (s * .248, .248, z), .013, sides=8)
    # posts from the sills to the roof
    for z in (BACK + .045, -.085, FRONT - .030):
        timber(ship, "amber", (x, SILL + .03, z), (x, .405, z), .040, .040, up=(0, 0, 1), ends=None)
        timber(ship, "brown", (x, .300, z), (s * .105, SILL + .035, z), .026, .028, up=(0, 0, 1), ends=None)
for z in (-.470, -.085, .355):
    timber(ship, "brown", (-.230, SILL - .012, z), (.230, SILL - .012, z), .052, .048)
# the floor planks
for x in (-.105, -.035, .035, .105):
    timber(ship, "amber", (x, SILL - .002, -.430), (x, SILL - .002, .230), .064, .022)

# ---------------------------------------------------------------------- the gable frames
for z in (FRONT - .012, -.085, BACK + .012):
    end = z != -.085
    apex = V(0, RIDGE - .020, z)
    for s in (1, -1):
        foot = V(s * (HALF + .012), EAVE - .015, z)
        if end:
            timber(ship, "amber", foot, apex, .042, .046, up=(0, 0, 1))
            lashing(ship, foot + (apex - foot) * .19, apex - foot, .035, 2, .0085, 8, 3)
        timber(ship, "brown", (s * .180, .395, z), (0, .530, z), .030, .032, up=(0, 0, 1), ends=None)
    timber(ship, "brown", (-.225, .398, z), (.225, .398, z), .040, .044, up=(0, 1, 0))
    timber(ship, "amber", (0, .405, z), (0, RIDGE - .04, z), .036, .036, up=(0, 0, 1), ends=None)
for s in (1, -1):
    timber(ship, "brown", (s * .172, .430, BACK), (s * .172, .430, FRONT - .02), .030, .032)


# ---------------------------------------------------------------------- the roof
def slope(s, t, z, out=0.0):
    """A point of the roof's side s: t from the eave (0) to the ridge (1), out off the surface."""
    n = unit(V(s * (RIDGE - EAVE), HALF, 0))
    return V(s * HALF * (1 - t), EAVE + (RIDGE - EAVE) * t, z) + n * out


def hide(s, z0, z1, t0, t1):
    """One stitched hide, bellying a little between its battens."""
    normal = unit(V(s * (RIDGE - EAVE), HALF, 0))
    ts = (t0, t0 + (t1 - t0) * .34, t0 + (t1 - t0) * .68, t1)
    zs = (z0, z0 + (z1 - z0) * .14, z1 - (z1 - z0) * .14, z1)
    pts = [[slope(s, t, z, .016 if 0 < i < 3 and 0 < j < 3 else .001) for j, z in enumerate(zs)]
           for i, t in enumerate(ts)]
    # a ragged foot
    for j, sag in enumerate((.004, -.016, .010, -.008)):
        pts[0][j] = slope(s, t0 + sag / (RIDGE - EAVE), zs[j], .004)
    for i in range(3):
        for j in range(3):
            q = [pts[i][j], pts[i][j + 1], pts[i + 1][j + 1], pts[i + 1][j]]
            shade = [(.80 if a in (0, 3) or b in (0, 3) else 1.0) for a, b in ((i, j), (i, j + 1), (i + 1, j + 1),
                                                                             (i + 1, j))]
            for tri in ((0, 1, 2), (0, 2, 3)):
                p = [q[k] for k in tri]
                sh = [shade[k] for k in tri]
                flat(ship, "cream", p, normal, shade=sh)
    # its underside
    flat(ship, "brown", [slope(s, t0, z0, -.006), slope(s, t0, z1, -.006), slope(s, t1, z1, -.006),
                         slope(s, t1, z0, -.006)], -normal, shade=.7)


EDGES = (BACK, -.262, -.085, .095, FRONT)
for s in (1, -1):
    for z0, z1 in zip(EDGES, EDGES[1:]):
        hide(s, z0 + .006, z1 - .006, .03, .955)
    # battens over the joints, each tied at foot and head
    for z in EDGES:
        a, b = slope(s, -.035, z, .020), slope(s, .985, z, .020)
        timber(ship, "brown", a, b, .025, .022, up=unit(V(s * (RIDGE - EAVE), HALF, 0)))
        lashing(ship, slope(s, .13, z, .020), b - a, .019, 1, .008, 6, 3)
        lashing(ship, slope(s, .87, z, .020), b - a, .019, 1, .0065, 6, 3)
    # the blue planks: courses stepping back from the front gable, shorter the lower they lie
    for k, start in enumerate((-.175, -.070, .000, .055, .105, .155, .205)):
        t1 = .962 - k * .092
        t0 = t1 - .086
        z1 = FRONT + .022
        q = [slope(s, t0, start + .030, .046), slope(s, t0, z1, .046), slope(s, t1, z1, .046), slope(s, t1, start, .046)]
        n = unit(V(s * (RIDGE - EAVE), HALF, 0))
        plate(ship, "blue", q, n, width=.008, lift=.004, seam=.003, edge=.16)
        for i in range(4):
            j = (i + 1) % 4
            back = [p - n * .022 for p in (q[i], q[j])]
            flat(ship, "blue", [q[i], q[j], back[1], back[0]], (q[i] + q[j]) / 2 - sum(q) / 4, shade=.6)
        for z in (z1 - .022, start + .050):
            stud(ship, slope(s, (t0 + t1) / 2, z, .052), n, .0072, "steel")
    # eave rail ends
    pole(ship, "amber", slope(s, -.02, FRONT - .01, .005), slope(s, -.02, FRONT + .045, .005), .017, sides=8)

# the ridge beam: blue over the front, yellow behind, with brass caps at both ends
for z0, z1, cell in ((-.085, .096, "blue"), (.100, FRONT + .020, "blue"), (BACK - .010, -.270, "yellow"),
                     (-.266, -.089, "yellow")):
    timber(ship, cell, (0, RIDGE + .032, z0), (0, RIDGE + .032, z1), .064, .048, ends=cell)
    stud(ship, V(0, RIDGE + .058, (z0 + z1) / 2), Y, .0085, "steel")
for z in (FRONT + .040, BACK - .030):
    timber(ship, "yellow", (0, RIDGE + .030, z - .034), (0, RIDGE + .030, z + .034), .082, .066, ends="yellow")
lashing(ship, (0, RIDGE + .030, -.175), Z, .042, 2, .009, 8, 3)

# ---------------------------------------------------------------------- the axles (wheels added after Z-stretch so they stay round)
for z in (.225, -.330):
    ship.part("hull")
    pole(ship, "brown", (-.264, .148, z), (.264, .148, z), .022, sides=8)
    for s in (1, -1):
        timber(ship, "brown", (s * .190, .148, z - .025), (s * .190, .148, z + .025), .050, .050)

# ---------------------------------------------------------------------- the ram, slung from the ridge
ship.part("ram", pivot=(0, .640, -.090))
AXIS = .295
pole(ship, "brown", (0, AXIS, -.375), (0, AXIS, .455), .078, sides=16)
disc(ship, "amber", (0, AXIS, -.378), -Z, .060, 16)
for z in (-.290, .080, .345):
    lashing(ship, (0, AXIS, z), Z, .082, 2, .012, 12, 3)
# the iron head: a studded collar and a point
lathe(ship, "gun", (0, AXIS, .438), Z, [(0, .082), (.006, .092), (.056, .092), (.064, .080)], 20,
      shades=[.45, 1, 1, .45], caps=(False, True))
for k in range(8):
    a = TAU * k / 8 + .39
    d = V(math.cos(a), math.sin(a), 0)
    stud(ship, V(0, AXIS, .468) + d * .091, d, .011, "steel")
lathe(ship, "iron", (0, AXIS, .500), Z, [(0, .074), (.012, .072), (.090, .024)], 8, shades=[.5, 1, 1],
      caps=(False, False))
lathe(ship, "steel", (0, AXIS, .500), Z, [(.090, .024), (.118, .008), (.122, .001)], 8, shades=[.55, 1, 1],
      caps=(False, False))
# the ropes are parts of their own, each pair swinging from where it is tied under the ridge
for i, z in enumerate((-.175, .165), 1):
    ship.part(f"hanger_{i}", pivot=(0, RIDGE - .045, z))
    for s in (1, -1):
        rope_line(ship, V(s * .060, AXIS + .050, z), V(s * .020, RIDGE - .045, z), .0085, "tan", 6)
ship.part("ram")
ship.marker("muzzle_1", (0, AXIS, .622))
ship.part("hull")
for z in (-.175, .165):
    timber(ship, "brown", (-.075, RIDGE - .052, z), (.075, RIDGE - .052, z), .034, .030)
timber(ship, "brown", (0, RIDGE - .030, BACK + .01), (0, RIDGE - .030, FRONT - .01), .040, .034)

from kit_mechs import shift  # noqa: E402

# drawn out to the concept's long, low proportion
Z_STRETCH = 1.18
shift(ship, list(ship.parts), (0, 0, 0), (1, 1, Z_STRETCH))
for name, z in (("wheel_f", .225 * Z_STRETCH), ("wheel_b", -.330 * Z_STRETCH)):
    for s, side in ((1, "l"), (-1, "r")):
        ship.part(f"{name}{side}", pivot=(s * .274, .148, z))
        wheel(ship, (s * .274, .148, z), .148, .056, s, spokes=8, sides=16, shoes=4, light=True)
write(ship, "assyria_ram")
