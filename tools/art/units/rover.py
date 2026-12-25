"""A survey rover: eight open mesh wheels on jointed arms, an owner-colour hull, a camera mast and a dish."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output, unit  # noqa: E402

v = Vehicle()
v.part("hull")
v.plated(matched("rover", (1.657, 2.072, 2.463), "grey"), flush=True)  # the built model's extents
WR, WW, TRACK = 0.265, 0.26, 0.67
AXLES = (0.83, 0.28, -0.27, -0.82)


# ------------------------------------------------------------------ hull
def ring(bottom, low, waist, high, top, half):
    return [(0, bottom), (half * .68, bottom), (half, low), (half, waist), (half * .93, high), (half * .68, top), (0, top)]


body = [
    (-0.80, ring(.46, .56, .72, .91, 1.00, .37)),
    (0.45, ring(.40, .52, .74, .93, 1.03, .40)),
    (0.66, ring(.40, .52, .74, .90, .99, .39)),
    (0.90, ring(.43, .52, .66, .78, .85, .34)),
    (1.02, ring(.48, .54, .62, .68, .74, .29)),
]
v.loft(body, ["steel", "grey", "blue", "blue", "white", "white"])


def surface(z, k, s, lift=.005):
    """The ring point k of the hull at z, pushed out a little."""
    for (z0, r0), (z1, r1) in zip(body[:-1], body[1:]):
        if z <= z1:
            break
    f = min(max((z - z0) / (z1 - z0), 0), 1)
    x = r0[k][0] + (r1[k][0] - r0[k][0]) * f
    y = r0[k][1] + (r1[k][1] - r0[k][1]) * f
    return V(s * (x + lift), y + (lift if k >= 4 else 0), z)


for s in (1, -1):
    for k in (2, 4):
        v.path("yellow", [surface(z, k, s, .008) for z in (-.80, .45, .66, .90, 1.02)], .016, 4)
    v.path("steel", [surface(.30, k, s) for k in (2, 3, 4)], .007, 4)
    # louvre in its orange frame, high on the flank aft
    for cell, z0, z1, y0, y1, out in (("orange", -.66, -.34, .71, .95, .012), ("steel", -.62, -.38, .745, .915, .022)):
        zy = [(z0, y0), (z1, y0), (z1, y1), (z0, y1)]
        v.slab(cell, [V(s * (.40 - max(y - .76, 0) * .2), y, z) for z, y in zy], V(s * out, 0, 0))
    for y in (.775, .825, .875):
        v.block("grey", s * .395, s * .418, y, y + .022, -.61, -.39)
    v.block("yellow", s * .385, s * .398, .57, .60, .56, .76)

# nose: louvre, hazard marks and the chin under it
slope = lambda z: 1.03 + (z - .45) / .21 * -.04 if z <= .66 else (.99 + (z - .66) / .24 * -.14 if z <= .90 else
                                                                .85 + (z - .90) / .12 * -.11)
for k, z in enumerate((.71, .755, .80)):
    v.beam("steel", V(-.11, slope(z) + .012, z), V(.07, slope(z) + .012, z), .022, .014)
for x in (-.19, -.11, -.03, .05, .13):
    v.beam("yellow", V(x, slope(.875) + .008, .875), V(x + .05, slope(.93) + .008, .93), .03, .006)
v.block("orange", -.21, .21, .40, .50, .82, .97)
# bumper hoop
v.path("orange", [V(-.30, .50, .96), V(-.30, .43, 1.14), V(-.24, .42, 1.18), V(.24, .42, 1.18), V(.30, .43, 1.14), V(.30, .50, .96)], .028, 6)
v.path("orange", [V(-.28, .50, 1.03), V(-.22, .53, 1.11), V(.22, .53, 1.11), V(.28, .50, 1.03)], .022, 5)

# aft power pack with its slotted flanks and rail
v.loft([(-1.24, ring(.56, .62, .74, .86, .93, .30)), (-1.12, ring(.50, .58, .76, .91, 1.00, .34)),
        (-.79, ring(.50, .58, .76, .91, 1.00, .34))], ["steel", "white", "white", "white", "white", "white"],
       caps=("white", "white"))
for s in (1, -1):
    for k, z in enumerate((-1.08, -1.00, -.92, -.85)):
        v.block("orange" if k else "yellow", s * .335, s * .355, .62, .86, z, z + .035)
    v.path("orange", [V(s * .26, .99, -.92), V(s * .30, 1.04, -.95), V(s * .30, 1.04, -1.14), V(s * .25, .96, -1.22)], .022, 5)
    v.block("steel", s * .22, s * .30, .90, .94, -1.23, -1.20)
v.path("orange", [V(-.25, .95, -1.23), V(.25, .95, -1.23)], .022, 5)
for y in (.72, .80):
    v.block("orange", -.20, .20, y, y + .03, -1.255, -1.23)

# roof hatch with orange latches
v.block("grey", -.15, .15, 1.02, 1.055, -.02, .22)
v.block("steel", -.10, .10, 1.055, 1.065, .03, .17)
for x in (-.05, .03):
    v.block("orange", x, x + .035, 1.065, 1.082, .07, .13)
for s in (1, -1):
    v.rod("orange", V(s * .17, 1.05, .01), V(s * .17, 1.05, .19), .018, 6)

# stores on the flanks: an orange case forward, a white one aft
for s in (1, -1):
    v.block("orange", s * .39, s * .60, .45, .74, .14, .48)
    v.block("white", s * .60, s * .615, .49, .70, .19, .43)
    v.lathe(V(s * .50, .595, .48), (0, 0, 1), [(0, .055, None), (.012, .05, "white"), (.016, .025, "yellow"), (.016, 0, "yellow")], 8)
    for z in (.19, .43):
        v.block("grey", s * .385, s * .608, .725, .755, z - .02, z + .02)
    v.block("white", s * .39, s * .59, .56, .86, -.30, .08)
    v.block("cream", s * .59, s * .605, .60, .82, -.26, .04)
    v.block("grey", s * .39, s * .608, .775, .79, -.305, .085)
    for z in (-.24, .02):
        v.block("steel", s * .605, s * .615, .73, .80, z - .016, z + .016)

    # jointed arms: a yellow pivot on the hull, a pale leg and an orange knuckle at each hub
    for joint_z, wheels in ((.62, AXLES[:2]), (-.56, AXLES[2:])):
        joint = V(s * .40, .50, joint_z)
        v.lathe(joint, (s, 0, 0), [(-.05, 0, None), (-.05, .095, "orange"), (.05, .095, "orange"), (.06, .07, "yellow"),
                                   (.09, .065, "yellow"), (.095, 0, "yellow")], 10)
        for z in wheels:
            knee = V(s * .43, .42, (z + joint_z) / 2 + (.05 if z > joint_z else -.05))
            end = V(s * (TRACK - WW / 2 - .02), WR, z)
            v.beam("grey", joint, knee, .075, .085)
            v.beam("white", knee, end, .055, .075)
            v.rod("steel", knee + V(-.04, 0, 0), knee + V(.04, 0, 0), .045, 8)
            v.lathe(end, (s, 0, 0), [(-.07, 0, None), (-.07, .08, "orange"), (.03, .08, "orange"), (.04, 0, "steel")], 8)

# ------------------------------------------------------------------ camera mast
M = V(0, 1.03, .42)
v.part("hull")
v.lathe(M, (0, 1, 0), [(0, .16, None), (.035, .15, "white"), (.045, .11, "orange"), (.07, .09, "white"), (.07, 0, "grey")], 14)
v.part("turret_0", pivot=M + V(0, .07, 0))
low, mid, neck = M + V(0, .15, .0), M + V(0, .46, -.02), M + V(0, .60, .02)


def joint_drum(at, r, w):
    v.lathe(at, (1, 0, 0), [(-w, 0, None), (-w, r * .7, "grey"), (-w * .8, r, "orange"), (w * .5, r, "orange"),
                            (w * .7, r * .9, "white"), (w, r * .7, "white"), (w, 0, "white")], 12)


v.beam("grey", M + V(0, .06, 0), low, .09, .09)
joint_drum(low, .09, .09)
for x in (-.035, .035):
    v.beam("white", low + V(x, .05, 0), mid + V(x, 0, 0), .045, .06)
v.block("steel", -.05, .05, M[1] + .27, M[1] + .33, M[2] - .05, M[2] + .03)
joint_drum(mid, .085, .10)
v.beam("grey", mid, neck, .07, .07)
v.block("grey", -.10, .10, neck[1], neck[1] + .045, neck[2] - .07, neck[2] + .08)
v.block("orange", -.11, .11, neck[1] + .045, neck[1] + .068, neck[2] - .08, neck[2] + .09)
H, Hz = neck[1] + .068, neck[2]
v.block("dark", -.22, .22, H, H + .24, Hz - .10, Hz + .09)
v.block("iron", .215, .265, H + .02, H + .22, Hz - .08, Hz + .07)
for x, r, y in ((.085, .075, .11), (-.11, .05, .14)):
    v.block("iron", x - r - .015, x + r + .015, H + y - r - .015, H + y + r + .015, Hz + .09, Hz + .11)
    v.lathe(V(x, H + y, Hz + .11), (0, 0, 1), [(0, r, None), (.025, r * .92, "steel"), (.028, r * .66, "iron"), (.015, 0, "glass")], 12)
v.part("whip_1", pivot=V(.15, H + .24, Hz - .04))  # lashes while driving (src/Ariel.Godot/Ride)
v.parents["whip_1"] = "turret_0"
v.rod("steel", V(.15, H + .24, Hz - .04), V(.15, H + .55, Hz - .04), .012, 5)
v.rod("steel", V(.15, H + .24, Hz - .04), V(.15, H + .29, Hz - .04), .028, 6)
v.lathe(V(.15, H + .54, Hz - .04), (0, 1, 0), [(0, .03, None), (.05, .03, "orange"), (.07, .018, "red"), (.075, 0, "red")], 8)
v.part("turret_0")

# ------------------------------------------------------------------ dish
D = V(0, 1.03, -.34)
v.part("hull")
v.lathe(D, (0, 1, 0), [(0, .18, None), (.04, .175, "grey"), (.05, .13, "steel"), (.07, .12, "grey"), (.07, 0, "grey")], 14)
v.part("radar_0", pivot=D + V(0, .07, 0))
C = V(.02, 1.52, -.30)
axis = unit(V(.22, .30, .93))
back = C - axis * .12
v.rod("grey", D + V(0, .06, 0), D + V(0, .22, 0), .07, 10)
for s in (1, -1):
    v.beam("white", D + V(s * .085, .18, 0), back + V(s * .085, -.04, 0), .05, .09)
    v.rod("white", back + V(s * .06, -.04, 0), back + V(s * .14, -.04, 0), .055, 10)
v.beam("grey", back + V(0, -.04, 0), C - axis * .05, .09, .09)
# the bowl: its face towards +axis, its back a little behind
v.lathe(C, axis, [(-.085, 0, None), (-.06, .17, "grey"), (.035, .355, "grey"), (.05, .345, "white"),
                  (-.035, .18, "white"), (-.06, 0, "white")], 20)
hubpt = C - axis * .05
v.rod("yellow", hubpt, hubpt + axis * .06, .045, 8)
feed = C + axis * .15 + V(.19, .09, -.13)
for off in (V(0, 0, 0), V(.02, -.07, 0)):
    v.rod("steel", hubpt + axis * .05 + off * .8, feed + off * .2, .016, 4)
v.rod("yellow", feed - axis * .02, feed + axis * .04, .036, 8)

def shrink(name, about, k):
    for store in v.parts[name].values():
        store[0] = [about + (p - about) * k for p in store[0]]


shrink("turret_0", M + V(0, .07, 0), .80)
shrink("whip_1", M + V(0, .07, 0), .80)
v.pivots["whip_1"] = M + V(0, .07, 0) + (v.pivots["whip_1"] - M - V(0, .07, 0)) * .80
shrink("radar_0", D + V(0, .07, 0), .82)

# ------------------------------------------------------------------ open mesh wheels


def strip(a, b, width, normal, cell="grey"):
    side = unit(__import__("numpy").cross(normal, b - a)) * width / 2
    q = [a - side, b - side, b + side, a + side]
    v.poly(cell, q)
    v.poly(cell, q[::-1])


def mesh_wheel(name, centre):
    c = centre
    v.part(name, pivot=c)
    h = WW / 2

    def at(x, a, r):
        return c + V(x, math.cos(a) * r, math.sin(a) * r)

    for s in (1, -1):
        v.lathe(c, (s, 0, 0), [(h * .55, WR * .90, None), (h * .62, WR, "grey"), (h * .95, WR * .96, "white"),
                               (h, WR * .80, "grey"), (h * .70, WR * .80, "white")], 14)
        # the mesh across the face, a square net clipped to the rim
        for k in range(-4, 5):
            t = k * WR * .175
            half = math.sqrt(max((WR * .80) ** 2 - t * t, 0))
            for du, dv in ((V(0, .707, .707), V(0, -.707, .707)), (V(0, -.707, .707), V(0, .707, .707))):
                base = c + V(s * h * .90, 0, 0) + dv * t
                strip(base - du * half, base + du * half, .008, V(s, 0, 0), "white")
        v.lathe(c, (s, 0, 0), [(h * .85, .085, None), (h * 1.02, .08, "grey"), (h * 1.05, .06, "orange"),
                               (h * 1.22, 0, "orange")], 8)
    # the drum: straps across and a lattice between
    for k in range(8):
        a = math.tau * k / 8
        radial = V(0, math.cos(a), math.sin(a))
        tangent = V(0, -math.sin(a), math.cos(a))
        v.box("white", c + radial * WR * .965, (WW * .9, .022, .042), axes=[V(1, 0, 0), radial, tangent],
              skip=((1, -1),))
    for k in range(12):
        a = math.tau * k / 12
        for turn in (1, -1):
            mid = a + turn * .5
            p0, p1, p2 = at(-h * .65, a, WR * .955), at(0, mid, WR * .955), at(h * .65, a + turn * 1.0, WR * .955)
            for p, q in ((p0, p1), (p1, p2)):
                m = (p + q) / 2 - c
                strip(p, q, .009, unit(V(0, m[1], m[2])), "white")
    # the orange motor core inside
    v.lathe(c, (1, 0, 0), [(-h * .8, 0, None), (-h * .8, .06, "orange"), (-h * .5, .12, "orange"),
                           (h * .2, .08, "yellow"), (h * .8, .06, "orange"), (h * .8, 0, "orange")], 8)
    for k in range(5):
        a = math.tau * k / 5
        strip(at(0, a, .06), at(0, a, WR * .92), .022, V(1, 0, 0), "orange")


for i, z in enumerate(AXLES):
    for k, s in enumerate((1, -1)):
        mesh_wheel(f"wheel_{i * 2 + k}", V(s * TRACK, WR, z))

v.write(output("rover"))
