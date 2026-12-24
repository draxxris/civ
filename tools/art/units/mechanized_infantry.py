"""The tracked troop carrier: a long sloped pale hull with vision ports, yellow fenders and an owner-colour turret."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_vehicles import V, Vehicle, output, unit  # noqa: E402

v = Vehicle()
v.part("hull")
v.panelled(lean=True, size=.46, spacing=.32)
W, ROOF = 0.62, 0.86


def ring(bottom, sponson, shoulder, roof_x, roof, wide=W):
    return [(0, bottom), (.34, bottom), (.36, sponson), (wide, sponson), (wide, shoulder), (roof_x, roof), (0, roof)]


body = [
    (-1.25, ring(.34, .42, .60, .46, .80)),
    (-1.17, ring(.24, .42, .60, .47, ROOF)),
    (0.42, ring(.22, .42, .60, .47, ROOF)),
    (0.80, ring(.24, .42, .56, .50, .70)),
    (1.17, ring(.40, .43, .47, .58, .50, .61)),
]
v.loft(body, ["iron", "iron", "iron", "cream", "white", "white"])


def lerp(z, pts):
    for (z0, a), (z1, b) in zip(pts[:-1], pts[1:]):
        if z <= z1:
            return a + (b - a) * (z - z0) / (z1 - z0)
    return pts[-1][1]


roof_y = lambda z: lerp(z, [(-1.25, ROOF), (.42, ROOF), (.80, .70), (1.17, .50)])

# front bumper bar, tow hooks and the yellow fenders
v.block("yellow", -.645, .645, .39, .49, 1.15, 1.24)
for s in (1, -1):
    v.block("yellow", s * .30, s * .36, .31, .40, 1.14, 1.20)
    for a, b in ((1.22, .52), (-.24, -1.24)):
        high_a = .50 if a > 1 else .47
        v.hexa("yellow", [V(s * .57, .37, b), V(s * .65, .37, b), V(s * .65, .37, a), V(s * .57, .37, a)],
               [V(s * .57, .47, b), V(s * .65, .47, b), V(s * .65, high_a, a), V(s * .57, high_a, a)])

    # sloped upper side: framed vision ports, rails and grab handles
    side = lambda y: W - (y - .60) / (ROOF - .60) * (W - .47)
    normal = unit(V(s * (ROOF - .60), W - .47, 0))

    def on(y, z, lift=0.0):
        return V(s * side(y), y, z) + normal * lift

    for k in range(7):
        z = .52 - k * .25
        for cell, hz, y0, y1, lift in (("cream", .10, .62, .735, .016), ("iron", .055, .655, .705, .024),
                                      ("dark", .04, .667, .693, .030)):
            v.face(cell, [on(y0, z - hz, lift), on(y0, z + hz, lift), on(y1, z + hz, lift), on(y1, z - hz, lift)], normal)
        v.face("cream", [on(.735, z - .10), on(.735, z + .10), on(.735, z + .10, .016), on(.735, z - .10, .016)], V(0, 1, 0))
    v.beam("grey", on(.80, -.78, .016), on(.80, -1.05, .016), .045, .03, up=normal)
    for z0, z1, cell in ((.14, .30, "white"), (-.45, -.28, "yellow"), (-.20, -.02, "white")):
        v.path(cell, [on(.785, z0), on(.80, z0 + .02, .045), on(.80, z1 - .02, .045), on(.785, z1)], .012, 4)
    v.block("orange", s * .62, s * .64, .50, .535, .86, 1.00)
    v.block("iron", s * .62, s * .645, .70, .76, -1.20, -1.13)

    # running gear: the track, its wheels and the pale girder across them
    road = [(.62 - k * .27, .185, .135) for k in range(6)]
    v.part("hull")
    name = "track_left" if s > 0 else "track_right"
    v.track(name, s * .50, .24, [(.97, .28, .13), (.66, .175, .13), (-.82, .175, .13), (-1.10, .30, .15)], links=.085, thick=.035)
    for k, (z, y, r) in enumerate([(.97, .28, .125)] + road + [(-1.10, .30, .145)]):
        v.part(f"wheel_{k * 2 + (s < 0)}", pivot=V(s * .51, y, z))
        v.disc_wheel(V(s * .57, y, z), r, .10, "steel")
    v.part("hull")
    v.hexa("white", [V(s * .625, .235, -.80), V(s * .655, .235, -.80), V(s * .655, .235, .82), V(s * .625, .235, .82)],
           [V(s * .625, .34, -.90), V(s * .655, .34, -.90), V(s * .655, .34, .92), V(s * .625, .34, .92)])
    for z in (.70, .42, .08, -.25, -.55):
        v.block("orange", s * .655, s * .668, .28, .31, z - .045, z + .045)
    for z in (.82, .55, .28, .01, -.26, -.53, -.80):
        v.block("grey", s * .655, s * .666, .315, .34, z - .012, z + .012)

    # headlamps
    for x, z in ((.50, 1.03), (.40, .68)):
        y = roof_y(z)
        v.block("grey", s * (x - .065), s * (x + .065), y - .03, y + .085, z - .05, z + .055)
        for dx in (-.028, .028):
            v.block("lens", s * (x + dx - .022), s * (x + dx + .022), y + .01, y + .065, z + .055, z + .064)

# glacis armour plate, lying on the slope
plate = [(-.34, .50), (.34, .50), (.34, 1.06), (-.34, 1.06)]
v.slab("white", [V(x, roof_y(z), z) for x, z in (plate[0], plate[1], (.34, .80), (-.34, .80))], (0, .022, 0))
v.slab("white", [V(x, roof_y(z), z) for x, z in ((-.34, .80), (.34, .80), plate[2], plate[3])], (0, .022, 0))
# rivet lines
for z in (.55, .72, .90, 1.02):
    for x in (-.30, -.10, .10, .30):
        v.box("grey", V(x, roof_y(z) + .028, z), (.02, .012, .02), skip=((1, -1),))
for x in (-.44, .44):
    for z in (-.95, -.70, -.45, -.20, .05, .30):
        v.box("grey", V(x, ROOF + .006, z), (.02, .012, .02), skip=((1, -1),))

# driver's hatches and the sight box on the front deck
for x, z in ((-.30, .46), (.24, .48)):
    y = roof_y(z) if z > .42 else ROOF
    v.block("white", x - .09, x + .09, y - .02, ROOF + .022, z - .11, z + .05)
    v.lathe(V(x, ROOF + .022, z - .03), (0, 1, 0), [(0, .075, None), (.012, .065, "white"), (.012, 0, "cream")], 8)
v.block("white", .08, .30, .74, .835, .56, .72)
v.block("iron", .13, .27, .76, .815, .72, .735)
for y in (.772, .797):
    v.block("orange", .14, .26, y, y + .012, .735, .745)

# engine deck: louvres under a yellow tail rail
v.block("cream", -.36, .36, ROOF, ROOF + .02, -1.17, -.76)
for k in range(6):
    z = -1.13 + k * .065
    v.block("grey", -.33, .33, ROOF + .02, ROOF + .038, z, z + .035)
for s in (1, -1):
    v.block("grey", s * .36, s * .40, ROOF, ROOF + .045, -1.18, -.74)
    v.block("orange", s * .22, s * .28, ROOF, ROOF + .015, -.74, -.70)
    v.block("red", s * .50, s * .55, .66, .72, -1.265, -1.24)
v.block("yellow", -.47, .47, .80, .875, -1.29, -1.21)
v.block("grey", -.30, .30, .44, .74, -1.27, -1.24)

# turret
C = V(0, ROOF, -.17)


def octagon(y, w, l, cw, cl, dz=0.0):
    pts = [(-cw, l), (cw, l), (w, cl), (w, -cl), (cw, -l), (-cw, -l), (-w, -cl), (-w, cl)]
    return [V(x, y, C[2] + z + dz) for x, z in pts]


v.part("turret_0", pivot=C)


def shell(cell, a, b, top=True):
    for i in range(8):
        j = (i + 1) % 8
        q = [a[i], a[j], b[j], b[i]]
        v.face(cell, q, sum(q) / 4 - V(0, sum(q)[1] / 4, C[2]))
    if top:
        v.face(cell, b, V(0, 1, 0))


shell("orange", octagon(ROOF, .42, .48, .24, .26), octagon(ROOF + .035, .42, .48, .24, .26))
base = octagon(ROOF + .03, .39, .45, .22, .24)
mid = octagon(ROOF + .15, .37, .43, .21, .23)
top = octagon(ROOF + .28, .27, .32, .15, .17, -.02)
shell("blue", base, mid, top=False)
shell("blue", mid, top)
for ring_, out in ((base, 1.0), (mid, 1.0)):
    for i in range(8):
        for t in (.2, .5, .8):
            p = ring_[i] * (1 - t) + ring_[(i + 1) % 8] * t
            p = p + unit(V(p[0], 0, p[2] - C[2])) * .004 + V(0, .025 if ring_ is base else 0, 0)
            v.box("blue", p, (.022, .022, .022))
# pale mantlet, side boxes, hatch and cupola
v.hexa("white", [V(-.19, ROOF + .045, .20), V(.19, ROOF + .045, .20), V(.19, ROOF + .045, .35), V(-.19, ROOF + .045, .35)],
       [V(-.17, ROOF + .25, .14), V(.17, ROOF + .25, .14), V(.17, ROOF + .23, .31), V(-.17, ROOF + .23, .31)])
for s in (1, -1):
    v.hexa("orange", [V(s * .36, ROOF + .08, -.27), V(s * .43, ROOF + .08, -.27), V(s * .43, ROOF + .08, -.10), V(s * .36, ROOF + .08, -.10)],
           [V(s * .31, ROOF + .23, -.27), V(s * .38, ROOF + .23, -.27), V(s * .38, ROOF + .23, -.10), V(s * .31, ROOF + .23, -.10)])
    v.rod("grey", V(s * .39, ROOF + .15, -.18), V(s * .455, ROOF + .165, -.18), .022, 8)
    v.block("orange", s * .24, s * .34, ROOF + .08, ROOF + .2, -.66, -.60)
v.block("blue", -.08, .18, ROOF + .28, ROOF + .296, -.24, .02)
v.block("grey", .02, .11, ROOF + .296, ROOF + .335, -.14, -.08)
v.lathe(V(-.14, ROOF + .28, -.14), (0, 1, 0), [(0, .09, None), (.04, .085, "grey"), (.045, .055, "steel"),
                                              (.085, .055, "grey"), (.10, 0, "white")], 10)
# coaxial stub
v.rod("cream", V(.11, ROOF + .12, .33), V(.11, ROOF + .12, .43), .032, 8)
v.rod("dark", V(.11, ROOF + .12, .43), V(.11, ROOF + .12, .435), .02, 8)

G = V(0, ROOF + .14, .30)
v.part("barrel_0", pivot=G)
v.parents["barrel_0"] = "turret_0"
v.rod("white", G + V(0, 0, .02), G + V(0, 0, .26), .065, 10)
v.rod("orange", G + V(0, 0, .26), G + V(0, 0, .28), .058, 10)
v.rod("iron", G + V(0, 0, .28), G + V(0, 0, .52), .040, 8)
v.rod("iron", G + V(0, 0, .52), G + V(0, 0, .98), .027, 8)
v.rod("steel", G + V(0, 0, .50), G + V(0, 0, .55), .048, 8)
v.rod("iron", G + V(0, 0, .97), G + V(0, 0, 1.08), .040, 8)
v.marker("muzzle_1", G + V(0, 0, 1.085))

v.write(output("mechanized_infantry"))
