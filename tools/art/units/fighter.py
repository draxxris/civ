"""Piston fighter: elliptical wings, bubble canopy, yellow spinner, gear down."""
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
LOOK = matched("fighter", (1.11, .46, 1.005))  # the built model's extents
plate_up(ship, LOOK, own_panels=True)
Y = .20
body = Body([(-.47, .010), (-.36, .030), (-.22, .050), (-.06, .074), (.10, .080), (.24, .072), (.34, .062), (.40, .052)],
            top=[(-.47, .014), (-.36, .034), (-.22, .056), (-.06, .082), (.10, .084), (.24, .072), (.34, .062), (.40, .052)],
            bottom=[(-.47, .012), (-.36, .030), (-.22, .048), (-.06, .078), (.10, .090), (.24, .082), (.34, .066), (.40, .052)],
            centre=[(-.47, Y + .035), (-.22, Y + .015), (-.06, Y), (.40, Y)])
body.skin(ship, [-.47, -.38, -.27, -.15, -.04, .07, .15, .245, .34, .40], cells="cream", sectors=8)
body.seam_ring(ship, .15, .006, "yellow", -.35, math.pi + .35)
body.seam_ring(ship, .342, .0032, "iron")
body.stripe(ship, .16, .36, -.45, .16, "yellow")
body.stripe(ship, .16, .36, math.pi + .45, .16, "yellow")
for a in (.55, math.pi - .55):
    for z in (-.10, -.18):
        body.hatch(ship, z, a, .03, .28, "grey" if z < -.12 else "red")
# exhaust stacks in a dark trough on each side of the nose
for a in (.12, math.pi - .12):
    body.stripe(ship, .18, .34, a, .34, "dark")
    for k in range(6):
        p = body.point(.20 + k * .027, a, .006)
        q = p + V((1 if a < 1.5 else -1) * .022, .002, -.024)
        rod(ship, p, q, .009, "iron", 6)
# chin intake
Body([(.02, .012), (.10, .034), (.22, .036), (.27, .030)], top=[(.02, .01), (.10, .026), (.27, .028)],
     centre=Y - .082, power=2.6).skin(ship, [.02, .12, .22, .27], cells="white", sectors=6, seg=3, caps=(False, False))
revolve(ship, (0, Y - .082, .268), (0, 0, 1), [(0, .030, "grey"), (.006, .026, "dark"), (-.004, .001, None)], 16, 1)

# canopy
cz, cy = .035, Y + .072
ball(ship, (0, cy, cz), .050, .062, .105, "sky", n=20, m=8, top_only=True, panels=1, seam=1.0)
def hoop(z, scale=1.0, r=.0036):
    u = (z - cz) / .105
    s = math.sqrt(max(1 - u * u, 0))
    line(ship, [V(.0515 * s * math.cos(t), cy + .0635 * s * math.sin(t), z) for t in [math.pi * k / 10 for k in range(11)]],
         r, "steel")
for z in (.085, .03, -.03):
    hoop(z)
line(ship, [V(0, cy + .0635 * math.sqrt(1 - ((z - cz) / .105) ** 2), z) for z in [-.06 + .02 * k for k in range(8)]], .0028, "steel")
for s in (1, -1):
    line(ship, [V(s * .051 * math.cos(t), cy + .006, cz + .106 * math.sin(t)) for t in [-1.45 + 2.9 * k / 10 for k in range(11)]], .0045, "grey")

# wings
wings = pair([(.04, .20, -.135, -.050, .019), (.14, .185, -.125, -.044, .017), (.28, .165, -.095, -.026, .013),
              (.40, .135, -.058, -.012, .010), (.49, .098, -.022, -.001, .007), (.535, .065, .000, .004, .005),
              (.555, .035, .020, .006, .003)], origin=(0, Y, 0))
for side, wing in zip((1, -1), wings):
    wing.skin(ship, spans=[.04, .14, .28, .40, .47, .49, .535, .555], chords=(0, .13, .52, .76, 1),
              cells=lambda i, j, s: "cream" if s < 0 else "blue", nu=1, nv=2, caps=(False, False))
    wing.band(ship, .455, .478, 0, 1, "yellow")
    wing.band(ship, .05, .20, 0, .07, "yellow")
    wing.edge(ship, 0, .05, .545, .0042, "grey")
    wing.edge(ship, .76, .12, .44, .0022, "iron", out=.0005)
    for s in (.20, .34):
        ship_at = wing.point(s, .42, 1, .001)
        ball(ship, ship_at, .012, .005, .019, "steel", 12, 4, top_only=True, panels=1)
    # wing gun
    root = wing.point(.215, .02, 1) + V(0, -.012, 0)
    rod(ship, root - V(0, 0, .02), root + V(0, 0, .055), .008, "steel", 10)
    rod(ship, root + V(0, 0, .05), root + V(0, 0, .085), .0055, "iron", 8)
    rod(ship, root + V(0, 0, .083), root + V(0, 0, .095), .0065, "red", 8)
    ship.marker(f"muzzle_{1 if side > 0 else 2}", root + V(0, 0, .097))

# tail
for side, t in zip((1, -1), pair([(.012, -.325, -.445, 0, .009), (.10, -.345, -.450, .004, .007),
                                 (.175, -.375, -.450, .006, .005), (.198, -.405, -.442, .007, .003)], origin=(0, Y + .05, 0))):
    t.skin(ship, chords=(0, .62, 1), cells=lambda i, j, s: "yellow" if i == 2 else "cream", nu=2, nv=3, caps=(False, False))
fin = Wing([(.0, -.275, -.485, 0, .009), (.05, -.335, -.495, 0, .008), (.14, -.385, -.495, 0, .006),
            (.19, -.412, -.488, 0, .005), (.215, -.440, -.474, 0, .003)], origin=(0, Y + .045, 0), span=(0, 1, 0), up=(1, 0, 0))
fin.skin(ship, spans=[0, .05, .14, .175, .19, .215], chords=(0, .55, .70, 1),
         cells=lambda i, j, s: "yellow" if i >= 3 else ("blue" if j == 1 else "cream"), nu=2, nv=2, caps=(False, False))
# aerial
mast = V(0, Y + .082, -.085)
rod(ship, mast - V(0, .01, 0), mast + V(0, .085, 0), .004, "steel", 6, .002)
line(ship, [mast + V(0, .082, 0), V(0, Y + .045 + .205, -.455)], .0012, "iron", 3)

# undercarriage
for side, wing in zip((1, -1), wings):
    top = wing.point(.145, .2, -1)
    foot = V(side * .165, .044, top[2] + .02)
    rod(ship, top + V(0, .01, 0), foot + V(-side * .02, .012, 0), .010, "steel", 10)
    rod(ship, top + V(-side * .045, .006, -.03), foot + V(-side * .02, .05, 0), .006, "iron", 8)
    plate(ship, "white", [foot + V(-side * .028, .095, .024), foot + V(-side * .028, .095, -.024),
                          foot + V(-side * .028, .02, -.018), foot + V(-side * .028, .02, .018)], V(-side * .006, 0, 0))
    rod(ship, foot + V(-side * .026, 0, 0), foot, .007, "iron", 8)
    wheel(ship, foot, .044, .030, sides=16)
rod(ship, V(0, Y - .0, -.385), V(0, .105, -.41), .007, "steel", 8)
wheel(ship, (0, .100, -.412), .026, .018, sides=14)

plate_up(ship, None)  # the blades are thin and smooth
propeller(ship, "propeller_1", (0, Y, .405), .185, 3, "iron", "yellow", "yellow", spin_r=.053, spin_len=.105, width=.050, phase=.45)
write(ship, "fighter")
