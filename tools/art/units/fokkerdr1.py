"""Great War scout as the concept draws it: two stacked wings on wooden struts, grey spinner, wooden propeller, open
cockpit."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_air import *  # noqa: E402,F403

kit_air.LIGHT_SEAM = .66

ship = Ship()
ship.part("airframe")
Y = .215
body = Body([(-.40, .012), (-.28, .036), (-.14, .062), (0, .078), (.14, .082), (.26, .082), (.31, .080)],
            top=[(-.40, .030), (-.28, .048), (-.14, .070), (0, .086), (.14, .086), (.31, .080)],
            bottom=[(-.40, .012), (-.28, .036), (-.14, .060), (0, .078), (.14, .085), (.31, .080)],
            centre=[(-.40, Y + .025), (-.14, Y + .008), (0, Y), (.31, Y)], power=2.3)
body.skin(ship, [-.40, -.31, -.215, -.16, -.07, .02, .11, .20, .27, .31],
          cells=lambda i, z, a: "wood" if math.pi + .35 < a < TAU - .35 and -.05 < z < .2 else "cream",
          sectors=8, nz=1, caps=(True, False))
body.seam_ring(ship, -.19, .007, "yellow")
body.seam_ring(ship, -.165, .0035, "yellow")
for s in (0, math.pi):
    for a, c in ((-.18, "orange"), (-.42, "wood"), (-.60, "iron")):
        aa = s + (a if s == 0 else -a)
        line(ship, [body.point(z, aa, .002) for z in np.linspace(-.30, .27, 9)], .0038, c)
# cowl, lip and spinner
revolve(ship, (0, Y, .265), (0, 0, 1), [(0, .086, "yellow"), (.022, .088, "cream"), (.028, .082, "cream"), (.050, .084, "grey"),
                                       (.072, .078, "grey"), (.080, .060, "dark"), (.080, .001, None)], 24, 4)

# cockpit: a padded rim round a dark well, with a windscreen and headrest
cz = -.055
top = Y + .086
ring = lambda k, rx, rz, h: V(rx * math.cos(TAU * k / 16), h, cz + rz * math.sin(TAU * k / 16))
for k in range(16):
    oriented(ship, "dark", [ring(k, .048, .062, top - .006), ring(k + 1, .048, .062, top - .006),
                            ring(k + 1, .050, .064, top + .010), ring(k, .050, .064, top + .010)],
             -ring(k + .5, 1, 1, 0) + V(0, 0, cz))
    oriented(ship, "iron", [ring(k, .050, .064, top + .010), ring(k + 1, .050, .064, top + .010),
                            ring(k + 1, .060, .076, top - .012), ring(k, .060, .076, top - .012)],
             ring(k + .5, 1, 1, .7) - V(0, 0, cz))
oriented(ship, "dark", [ring(k, .048, .062, top - .004) for k in range(16)], V(0, 1, 0))
line(ship, [ring(k, .052, .066, top + .010) for k in range(17)], .0065, "iron", 6)
ball(ship, (0, top + .008, cz - .078), .024, .030, .020, "iron", 12, 6, top_only=True, panels=1)
for x0, x1, z0, z1 in ((-.040, 0, .010, .030), (0, .040, .030, .010)):
    q = [V(x0, top - .004, z0), V(x1, top - .004, z1), V(x1 * .85, top + .038, z1 - .012), V(x0 * .85, top + .038, z0 - .012)]
    oriented(ship, "sky", q, V(0, .3, 1))
    oriented(ship, "sky", q, V(0, -.3, -1))
    line(ship, q + q[:1], .0035, "steel")

# wings: upper above the fuselage, lower at its foot; blue between cream borders
UP, LOW = Y + .158, Y - .072
upper = pair([(0, .155, .020, -.004, .010), (.055, .200, .012, -.002, .012), (.11, .200, -.005, 0, .012),
              (.40, .185, -.008, .012, .010), (.475, .175, .004, .015, .008), (.515, .155, .028, .016, .005),
              (.532, .125, .058, .017, .003)], origin=(0, UP, 0))
lower = pair([(.06, .140, -.035, 0, .010), (.33, .135, -.035, .008, .009), (.40, .125, -.022, .011, .007),
              (.44, .105, .000, .012, .005), (.458, .080, .025, .013, .003)], origin=(0, LOW, 0))
for wings, spans in ((upper, [0, .055, .11, .21, .34, .47, .515, .532]), (lower, [.06, .17, .29, .40, .44, .458])):
    for wing in wings:
        wing.skin(ship, spans=spans, chords=(0, .09, .5, .9, 1),
                  
                  cells=lambda i, j, s, n=len(spans): "cream" if j in (0, 3) or i >= n - 3 or s < 0 else "blue",
                  nv=1, nu=1, caps=(False, False))
        a, b = spans[0], spans[-3]
        wing.rib(ship, b - .035, .06, .92, .0030, "orange")
        wing.edge(ship, .27, spans[-4] - .07, b - .01, .0030, "orange")
        wing.edge(ship, 0, a, b, .0055, "cream")
        wing.edge(ship, 1, a, b, .0040, "cream")

# struts, cabane and rigging
for s in (1, -1):
    for z in (.135, .025):
        a, b = V(s * .335, LOW + .012, z), V(s * .345, UP + .006, z + .012)
        rod(ship, a, b, .013, "wood", 8)
        for p, d in ((a, .026), (b, -.026)):
            rod(ship, p, p + unit(b - a) * d, .018, "iron", 8)
    for x0, x1 in ((.11, .335), (.335, .11)):
        line(ship, [V(s * x0, LOW + .016, .085), V(s * x1, UP, .085)], .0017, "iron", 3)
    line(ship, [V(s * .075, Y, .14), V(s * .335, UP, .14)], .0017, "iron", 3)
    for z0, z1 in ((.15, .16), (.02, .05)):
        a, b = V(s * .058, Y + .060, z0), V(s * .080, UP + .004, z1)
        rod(ship, a, b, .010, "wood", 8)
        rod(ship, a - unit(b - a) * .006, a + unit(b - a) * .018, .015, "iron", 8)
    line(ship, [V(s * .055, Y + .068, .15), V(s * .078, UP, .05)], .0017, "iron", 3)

# tail
for t in pair([(.015, -.285, -.395, 0, .008), (.12, -.30, -.405, .002, .006), (.185, -.318, -.400, .003, .005),
               (.205, -.340, -.388, .004, .003)], origin=(0, Y + .045, 0)):
    t.skin(ship, chords=(0, .65, 1), cells=lambda i, j, s: "blue" if i == 2 else "cream", nv=2, caps=(False, False))
    t.edge(ship, .65, .02, .18, .002, "iron", out=.0005)
    t.edge(ship, 0, .015, .2, .004, "cream")
fin = Wing([(0, -.245, -.43, 0, .008), (.06, -.285, -.445, 0, .007), (.14, -.318, -.447, 0, .006),
            (.195, -.345, -.437, 0, .004), (.225, -.375, -.418, 0, .003)], origin=(0, Y + .045, 0), span=(0, 1, 0),
           up=(1, 0, 0), smooth=True)
fin.skin(ship, spans=[0, .06, .14, .195, .225], chords=(0, .55, 1), cells=lambda i, j, s: "blue" if j == 1 else "cream",
         nv=3, caps=(False, False))
fin.edge(ship, .55, .02, .222, .005, "yellow", 1)
fin.edge(ship, .55, .02, .222, .005, "yellow", -1)
fin.edge(ship, 0, .02, .225, .0045, "cream")

# undercarriage
for s in (1, -1):
    hub = V(s * .135, .060, .165)
    rod(ship, V(s * .055, Y - .065, .20), hub, .012, "steel", 10)
    rod(ship, V(s * .050, Y - .070, .07), hub, .009, "wood", 8)
    rod(ship, V(s * .055, Y - .065, .20), V(s * .055, Y - .075, .23), .011, "iron", 8)
    wheel(ship, hub + V(s * .014, 0, 0), .060, .030, "cream", sides=14)
rod(ship, V(-.135, .060, .165), V(.135, .060, .165), .008, "wood", 8)
rod(ship, V(0, Y - .02, -.33), V(0, .09, -.39), .008, "wood", 8)

ship.part("propeller_1", pivot=(0, Y, .345))
propeller(ship, "propeller_1", (0, Y, .345), .205, 2, "wood", "wood", "grey", spin_r=.060, spin_len=.105, width=.058, tip_frac=.08,
          phase=-.95)
write(ship, "fokkerdr1")
