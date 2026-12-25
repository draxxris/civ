"""Early jet fighter: long pointed nose, square side intakes, short straight wings with tip tanks and a T tail."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_air
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

kit_air.LIGHT_SEAM = .66

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("jet_fighter", (0.94, 0.41, 1.1)))  # the built model's extents
Y = .12
body = Body([(-.43, .052), (-.34, .062), (-.15, .068), (.05, .070), (.20, .068), (.32, .058), (.42, .038), (.54, .004)],
            centre=[(-.43, Y + .008), (.20, Y), (.42, Y - .012), (.54, Y - .022)])
body.skin(ship, [-.43, -.36, -.26, -.14, -.02, .10, .21, .30, .36], cells="white", sectors=8, nz=1)
body.skin(ship, [.36, .45, .54], cells="grey", sectors=4, seg=6, nz=2, w=.002, caps=(False, False))
for z in (-.385, -.245):
    body.seam_ring(ship, z, .007, "yellow")
body.seam_ring(ship, .36, .0035, "iron")
rod(ship, (0, Y - .022, .535), (0, Y - .022, .60), .0045, "steel", 8, .0012)
nozzle(ship, (0, Y + .008, -.43), .052, .045, sides=24, cell="iron")
for a in (.9, math.pi - .9):
    body.hatch(ship, .275, a, .022, .22, "yellow")
    body.hatch(ship, -.20, a, .045, .25, "grey")
    body.hatch(ship, -.06, a, .022, .18, "iron")
body.hatch(ship, .02, math.pi / 2, .04, .35, "orange")
body.stripe(ship, .28, .34, .18, .10, "yellow", n=3)

# side intakes, square-mouthed, fading into the body
for s in (1, -1):
    duct = Body([(-.20, .008), (-.10, .030), (.02, .040), (.14, .042)], top=[(-.20, .012), (-.10, .034), (.02, .046), (.14, .048)],
                centre=Y - .004, x=s * .083, power=5)
    duct.skin(ship, [-.20, -.10, .02, .085, .142], cells="white", sectors=4, seg=5, start=-math.pi / 4, nz=1,
              caps=(False, False))
    duct.seam_ring(ship, .12, .008, "yellow", n=24)
    duct.seam_ring(ship, .143, .0065, "steel", n=24)
    mouth = [duct.point(.141, TAU * k / 24, -.009) for k in range(24)]
    back = [duct.point(.09, TAU * k / 24, -.016) for k in range(24)]
    for k in range(24):
        j = (k + 1) % 24
        mid = (mouth[k] + mouth[j]) / 2
        oriented(ship, "dark", [mouth[k], mouth[j], back[j], back[k]], V(s * .083 - mid[0], Y - mid[1], 0))
        oriented(ship, "steel", [duct.point(.142, TAU * k / 24), duct.point(.142, TAU * j / 24), mouth[j], mouth[k]], V(0, 0, 1))
    oriented(ship, "dark", back, V(0, 0, 1))
    duct.stripe(ship, -.01, .02, math.pi / 2 - .1 * s, .7, "orange", n=2)

# canopy
cy, cz = Y + .050, .205
ball(ship, (0, cy, cz), .040, .056, .115, "sky", n=20, m=8, top_only=True, panels=1, seam=1.0)
for z in (.255, .165):
    f = math.sqrt(1 - ((z - cz) / .115) ** 2)
    line(ship, [V(.041 * f * math.cos(t), cy + .057 * f * math.sin(t), z) for t in np.linspace(0, math.pi, 11)], .0038, "steel")
for s in (1, -1):
    line(ship, [V(s * .041 * math.cos(t), cy + .012, cz + .1155 * math.sin(t)) for t in np.linspace(-1.45, 1.45, 13)], .0048, "grey")
body.stripe(ship, .03, .10, math.pi / 2, .22, "grey", out=.008, n=3)

# wings and tip tanks
wings = pair([(.055, .035, -.225, 0, .012), (.22, -.012, -.218, 0, .008), (.395, -.062, -.210, 0, .005)], origin=(0, Y - .004, 0))
for s, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.055, .14, .22, .30, .355, .395], chords=(0, .15, .45, .74, 1),
              cells=lambda i, j, side: "grey" if j == 0 or (j == 3 and i >= 2) else "blue", caps=(False, True))
    wing.band(ship, .292, .312, 0, .15, "yellow")
    wing.band(ship, .292, .312, .76, 1, "yellow")
    wing.edge(ship, 0, .10, .39, .004, "steel")
    wing.edge(ship, .74, .09, .38, .002, "iron", out=.0004)
    x = s * .425
    revolve(ship, (x, Y - .004, -.285), (0, 0, 1),
            [(0, .001, "blue"), (.012, .022, "blue"), (.035, .038, "grey"), (.055, .042, "yellow"), (.078, .045, "white"),
             (.195, .045, "yellow"), (.220, .042, "grey"), (.242, .036, "blue"), (.268, .022, "blue"), (.284, .001, None)],
            20, 2)
    rod(ship, (x, Y - .004, -.004), (x, Y - .004, .012), .006, "steel", 8, .002)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", V(x, Y - .004, .012))

# T tail
fin = Wing([(0, -.19, -.42, 0, .009), (.07, -.29, -.43, 0, .007), (.215, -.385, -.465, 0, .005)], origin=(0, Y + .055, 0),
           span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .07, .135, .168, .215], chords=(0, .2, .68, 1),
         cells=lambda i, j, side: "blue" if i == 2 else ("grey" if j == 2 else "white"), caps=(False, True))
for side in (1, -1):
    fin.edge(ship, .68, .05, .20, .0025, "iron", side, .0004)
top = Y + .055 + .215
for t in pair([(0, -.365, -.455, 0, .008), (.10, -.405, -.480, 0, .005), (.19, -.450, -.500, 0, .003)], origin=(0, top, 0)):
    t.skin(ship, spans=[0, .08, .155, .19], chords=(0, .62, 1), cells=lambda i, j, side: "yellow" if i == 2 else "white",
           under="grey", caps=(False, True))
pod(ship, (0, top + .006, -.425), .13, .016, nose="grey", body="grey", band="grey", sides=12)
# belly fin and strake
plate(ship, "white", [V(.004, Y - .055, -.27), V(.004, Y - .12, -.36), V(.004, Y - .115, -.39), V(.004, Y - .055, -.40)],
      V(.008, 0, 0))
plate(ship, "grey", [V(.004, Y - .055, .34), V(.004, Y - .09, .27), V(.004, Y - .09, .24), V(.004, Y - .055, .22)], V(.008, 0, 0))
ship.exhaust("early", V(0, Y + .008, -.49), .036, .20)
write(ship, "jet_fighter")
