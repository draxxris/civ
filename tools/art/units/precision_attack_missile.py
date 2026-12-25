"""Precision attack missile: the cruise airframe with a glass seeker dome over its optics and blue canards."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_cruise import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

ship = Ship()
plate_up(ship, matched("precision_attack_missile", (1.05, 0.4, 1.65)))  # the built model's extents
airframe(ship)
# the seeker: a smoked dome, open ribs over a sensor head inside it showing through as facets
collar(ship, .645, .030, R * .98, .009, bolts=10)
dome = [(.655, R * 1.04), (.695, R * 1.17), (.745, R * 1.13), (.79, R * .92), (.825, R * .60), (.845, .001)]
curved(ship, dome, "glass", 4)
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2 + .25
    line(ship, [radial(a) * (r + .001) + V(0, 0, z) for z, r in dome], .0022, "steel", 3)
line(ship, [radial(TAU * k / 24) * R * 1.18 + V(0, 0, .702) for k in range(25)], .0026, "steel", 3)
# the optics seen on the dome: lens stack, bright rim and glint
for a, z, r, cell, size in ((math.pi / 2 + .12, .752, R * 1.07, "steel", .022), (math.pi / 2 - .55, .732, R * 1.12, "iron", .014),
                            (math.pi / 2 + .68, .722, R * 1.14, "iron", .012)):
    d = unit(radial(a) + V(0, 0, .45))
    at = radial(a) * r + V(0, 0, z)
    revolve(ship, at, d, [(-.006, size, cell), (.004, size * .9, "dark"), (.006, size * .62, "glass"),
                           (.010, size * .3, "sky"), (.012, .001, None)], 12, 1)
for a, z in ((math.pi / 2 + .55, .775), (math.pi / 2 + .42, .795)):
    bolt(ship, radial(a) * R * 1.02 + V(0, 0, z), unit(radial(a) + V(0, 0, .5)), .007, "white")

# canards just behind the dome
for s in (1, -1):
    w = Wing([(.05, .565, .455, 0, .008), (.235, .505, .445, 0, .004)], (0, -.005, 0), (s, 0, 0), (0, 1, 0))
    w.skin(ship, spans=[.05, .135, .212, .235], chords=(0, .2, .55, .85, 1),
           cells=lambda i, j, side: "blue" if j in (1, 2) and i < 2 else "yellow", under="white", nu=1, nv=2,
           caps=(False, True))
    line(ship, [w.point(t, .0) for t in (.075, .235)], .0055, "yellow")
    line(ship, [w.point(t, 1.0) for t in (.075, .235)], .004, "yellow")
write(ship, "precision_attack_missile")
