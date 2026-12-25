"""An eight-wheeled amphibious carrier: a boat-nosed pale hull with a slanting owner band and a small gun turret."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_vehicles import V, Vehicle, output  # noqa: E402
from panel_plates import matched  # noqa: E402

v = Vehicle()
v.part("hull")
LOOK = matched("acv", (1.07, 1.122, 2.952), rivet_cell="grey")  # the built model's extents
LOOK.small_area *= .6  # the long hull sides are narrow, and are riveted plating all the same
v.plated(LOOK)
L = LOOK.lift

W = 0.45  # half width of the sides
ROOF = 0.87


def ring(bottom, low, belly, sill, chine, roof_x, roof, wide=W):
    """bottom centre, bottom edge, side foot, sill, chine, roof edge, roof centre"""
    return [(0, bottom), (wide - .14, bottom), (wide - .03, low), (wide, belly), (wide, max(chine, belly)),
            (roof_x, roof), (0, roof)]


# aft to fore: rear face, wheel deck, cab, windshield, nose
body = [
    (-1.19, ring(.42, .44, .48, 0, .70, .31, .80)),
    (-1.07, ring(.30, .38, .46, 0, .70, .34, ROOF)),
    (-0.88, ring(.26, .36, .43, 0, .70, .35, ROOF)),
    (0.92, ring(.26, .36, .43, 0, .70, .35, ROOF)),
    (1.19, ring(.25, .33, .42, 0, .68, .33, .82)),
    (1.45, ring(.27, .33, .44, 0, .55, .30, .63, .41)),
    (1.66, ring(.34, .37, .42, 0, .47, .25, .50, .28)),
]
v.loft(body, ["iron", "iron", "iron", "white", "white", "white"], caps=("white", "white"))

side_x = lambda y: W if y <= .70 else W - (y - .70) / (ROOF - .70) * (W - .35)
roof_y = lambda z: ROOF

# owner band: down the sides leaning forward, over the roof as a chevron around a pale wedge
v.paint_side("blue", [(.52, ROOF), (.76, .44), (.16, .44), (-.38, ROOF)], side_x, [.43, .70, ROOF], .003)
for half in ([(-.35, .27), (0, -.16), (0, -.55), (-.35, -.42)], [(0, -.16), (.35, .53), (.35, -.40), (0, -.55)]):
    v.paint_top("blue", half, roof_y, [-1, 1], .003)

# yellow bow: the lower flanks running up to the nose, and the lip across the front
for s in (1, -1):
    for quad in ([(1.66, .47, .28), (1.66, .35, .275), (1.45, .29, .39), (1.45, .52, .41)],
                 [(1.45, .52, .41), (1.45, .29, .39), (1.19, .30, .45), (1.19, .50, .45)],
                 [(1.19, .50, .45), (1.19, .30, .45), (.92, .40, .45), (.99, .48, .45)]):
        v.face("yellow", [V(s * (x + .006 + L), y, z) for z, y, x in quad], V(s, 0, 0))
    # the sill rail under the band
    v.block("yellow", s * .44, s * .475, .40, .455, -.08, .66)
    # dark arches behind the wheels and the drive line
    v.block("iron", s * .24, s * .34, .16, .34, -.80, 1.00)
    for z0, z1 in ((.55, .75), (-.02, .24), (-.45, -.30)):
        v.hexa("steel", [V(s * .42, .34, z0 - .03), V(s * .465, .34, z0 - .03), V(s * .465, .34, z1 + .03), V(s * .42, .34, z1 + .03)],
               [V(s * .42, .44, z0), V(s * .465, .44, z0), V(s * .465, .44, z1), V(s * .42, .44, z1)])
v.block("yellow", -.29, .29, .345, .455, 1.62, 1.69)

# windshield: two panes and a quarter window each side, lying on the sloped front
slope = lambda z: .82 + (z - 1.19) / (1.45 - 1.19) * (.63 - .82)
for s in (1, -1):
    pane = [(s * .02, 1.215), (s * .245, 1.215), (s * .235, 1.42), (s * .02, 1.42)]
    v.face("iron", [V(x * 1.08 - s * .004, slope(z) + .004 + L, z + (.0 if z < 1.3 else .015) - (.015 if z < 1.3 else 0))
                    for x, z in pane], V(0, 1, .7))
    v.face("glass", [V(x, slope(z) + .008 + L, z) for x, z in pane], V(0, 1, .7))
    v.face("glass", [V(s * .28, slope(1.24) + .004 + L, 1.24), V(s * (.355 + L), .755, 1.22), V(s * (.37 + L), .655, 1.37),
                     V(s * .27, slope(1.41) + .004 + L, 1.41)], V(s, 1.4, 1))
    # lamps on stalks at the front shoulders, orange grab handles and tow eyes
    v.block("white", s * .38, s * .49, .80, .90, 1.10, 1.21)
    v.block("orange", s * .40, s * .47, .82, .875, 1.21, 1.235)
    v.rod("orange", V(s * .455, .60, 1.17), V(s * .455, .80, 1.15), .016)
    v.block("orange", s * .39, s * .44, .76, .80, .90, .97)
    v.block("orange", s * .17, s * .23, .545, .585, 1.55, 1.60)
    v.rod("orange", V(s * .22, .36, 1.69), V(s * .22, .31, 1.72), .018)
    v.rod("iron", V(s * .29, .24, 1.45), V(s * .29, .34, 1.55), .02)
    # step under the near door
    v.path("steel", [V(s * .42, .40, 1.14), V(s * .49, .17, 1.15), V(s * .49, .17, 1.30), V(s * .42, .40, 1.31)], .016, 4)
    v.rod("steel", V(s * .46, .29, 1.145), V(s * .46, .29, 1.305), .012, 4)
    # side fittings: door panel, white louvre, handles, the orange louvre box and latch aft
    v.block("white", s * .44, s * .462, .50, .66, .86, 1.06)
    v.block("grey", s * .44, s * .47, .53, .69, .66, .75)
    v.block("orange", s * .45, s * .50, .665, .70, -.12, .04)
    v.block("orange", s * .44, s * .485, .56, .63, -.50, -.40)
    v.block("orange", s * .45, s * .50, .60, .625, -.62, -.47)
    v.block("orange", s * .40, s * .51, .62, .73, -1.02, -.74)
    v.block("yellow", s * .505, s * .517, .605, .63, -1.02, -.74)
    for y in (.65, .68, .705):
        v.block("orange", s * .505, s * .525, y, y + .014, -.99, -.77)
    v.block("grey", s * .37, s * .43, .80, .845, -.93, -.73)
    v.block("grey", s * .39, s * .45, .755, .80, -.56, -.45)
    # roof-edge grab rails and hinges
    v.path("orange", [V(s * .34, .875, .16), V(s * .39, .905, .14), V(s * .39, .905, .04), V(s * .34, .875, .02)], .012, 4)
    v.block("steel", s * .22, s * .33, ROOF, ROOF + .012, -.20, -.17)
    v.block("yellow", s * .34, s * .41, ROOF - .03, ROOF + .02, -.46, -.20)
    v.block("iron", s * .28, s * .32, .50, .66, -1.215, -1.17)
    v.block("red", s * .34, s * .40, .66, .72, -1.20, -1.17)

# rear ramp door
v.block("grey", -.24, .24, .46, .76, -1.21, -1.18)

# roof hatch in its yellow frame, chamfered toward the front
outer = [(-.33, -1.04), (.33, -1.04), (.33, -.39), (.24, -.28), (-.24, -.28), (-.33, -.39)]
inner = [(-.26, -.98), (.26, -.98), (.26, -.42), (.20, -.35), (-.20, -.35), (-.26, -.42)]
for i in range(6):
    j = (i + 1) % 6
    low = [V(x, ROOF, z) for x, z in (outer[i], outer[j], inner[j], inner[i])]
    v.hexa("yellow", low, [p + V(0, .038, 0) for p in low])
v.slab("white", [V(x, ROOF, z) for x, z in inner], (0, .026, 0))
v.rod("grey", V(-.19, ROOF + .055, -.70), V(.19, ROOF + .055, -.70), .014)
for s in (1, -1):
    v.block("grey", s * .15, s * .19, ROOF + .02, ROOF + .06, -.72, -.68)
    v.block("orange", s * .10, s * .15, ROOF + .025, ROOF + .045, -.43, -.39)

# front deck hatch plate
v.block("white", -.14, .10, ROOF - .02, ROOF + .028, .90, 1.08)
v.block("grey", -.09, .05, ROOF + .028, ROOF + .045, .95, 1.03)

# turret
T = V(0, ROOF, .60)
v.part("turret_0", pivot=T)
v.lathe(T, (0, 1, 0), [(0, .23, None), (.035, .22, "white"), (.04, .17, "grey"), (.055, .15, "white"), (.055, 0, "white")], 16)
v.block("white", -.10, .10, ROOF + .05, ROOF + .20, .46, .70)
for s in (1, -1):
    v.hexa("yellow", [V(s * .085, ROOF + .05, .47), V(s * .14, ROOF + .05, .47), V(s * .14, ROOF + .05, .76), V(s * .085, ROOF + .05, .76)],
           [V(s * .085, ROOF + .23, .49), V(s * .12, ROOF + .23, .49), V(s * .12, ROOF + .23, .68), V(s * .085, ROOF + .23, .68)])
    v.block("blue", s * .12, s * .235, ROOF + .08, ROOF + .215, .47, .66)
    v.block("iron", s * .16, s * .20, ROOF + .11, ROOF + .185, .66, .668)
v.block("cream", -.09, .09, ROOF + .19, ROOF + .225, .48, .68)
v.lathe(V(0, ROOF + .225, .57), (0, 1, 0), [(0, .06, None), (.025, .055, "orange"), (.028, .03, "red"), (.028, 0, "red")], 10)

v.part("barrel_0", pivot=V(0, ROOF + .13, .70))
v.parents["barrel_0"] = "turret_0"
v.beam("white", V(0, ROOF + .13, .66), V(0, ROOF + .145, .86), .085, .085)
v.rod("steel", V(0, ROOF + .145, .85), V(0, ROOF + .162, .99), .034, 8)
v.rod("iron", V(0, ROOF + .16, .98), V(0, ROOF + .185, 1.20), .022, 8)
v.rod("iron", V(0, ROOF + .183, 1.17), V(0, ROOF + .19, 1.23), .030, 8)
v.marker("muzzle_1", V(0, ROOF + .19, 1.235))

for i, z in enumerate((.98, .50, -.10, -.58)):
    for k, s in enumerate((1, -1)):
        v.wheel(f"wheel_{i * 2 + k}", V(s * .45, .215, z), .215, .17)

v.write(output("acv"))
