"""Flying-wing bomber: blue faceted wing with a sawtooth trailing edge, two boxed intakes and a long nose canopy."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_air import *  # noqa: E402,F403
from panel_plates import matched  # noqa: E402

ship = Ship()
ship.part("airframe")
plate_up(ship, matched("stealth_bomber", (1.28, 0.24, 0.81)), own_panels=True)  # the built model's extents
Y = .07
# stations across the span: (x, leading z, ridge z, trailing z, ridge height, underside depth)
ST = [(0, .44, .14, -.30, .085, .050), (.075, .40, .11, -.29, .082, .046), (.17, .285, .05, -.27, .058, .034),
      (.30, .125, -.05, -.255, .040, .022), (.45, -.06, -.165, -.285, .028, .014), (.60, -.245, -.28, -.335, .016, .008)]


def col(x, k):
    return float(np.interp(x, [s[0] for s in ST], [s[k] for s in ST]))


def height(x, z):
    a = abs(x)
    return Y + float(np.interp(z, [col(a, 3), col(a, 2), col(a, 1)], [.006, col(a, 4), .004]))


def surf(x, z, lift=.004):
    return V(x, height(x, z) + lift, z)


for s in (1, -1):
    for i in range(len(ST) - 1):
        a, b = ST[i], ST[i + 1]

        def pt(st, v):
            x, le, rg, te = st[:4]
            z = float(np.interp(v, [0, .5, 1], [le, rg, te]))
            return surf(s * x, z, 0)

        bands = [(0, .10, "grey"), (.10, .5, "blue"), (.5, .78, "blue"), (.78, 1.0, "grey")]
        for v0, v1, cell in bands:
            if i == 0:
                cell = "grey" if v0 < .1 else "cream"
            elif i == 1 and v0 >= .5:
                cell = "cream"
            face(ship, cell, [pt(a, v0), pt(b, v0), pt(b, v1), pt(a, v1)], V(0, 1, 0), w=.0045, seam=.22)
        line(ship, [pt(a, .78) + V(0, .002, 0), pt(b, .78) + V(0, .002, 0)], .0035, "yellow" if i >= 1 else "iron")
        # underside, leading and trailing walls
        low = lambda st: V(s * st[0], Y - st[5], st[2])
        le, te = pt(a, 0), pt(a, 1)
        le1, te1 = pt(b, 0), pt(b, 1)
        down = V(0, -.014, 0)
        face(ship, "grey", [le, le1, le1 + down, le + down], V(s, 0, 2), w=.0035)
        face(ship, "shade", [le + down, le1 + down, low(b), low(a)], V(0, -1, .3))
        face(ship, "shade", [low(a), low(b), te1 + down, te + down], V(0, -1, -.3))
        face(ship, "grey", [te, te1, te1 + down, te + down], V(0, 0, -1), w=.0035)
    # the cut wing tip
    x, le, rg, te = ST[-1][:4]
    tip = [surf(s * x, le, 0), surf(s * x, rg, 0), surf(s * x, te, 0)]
    tip2 = [p + V(s * .022, -.006, -.016) for p in tip]
    face(ship, "grey", [tip[0], tip2[0], tip2[1], tip[1]], V(0, 1, 0))
    face(ship, "grey", [tip[1], tip2[1], tip2[2], tip[2]], V(0, 1, 0))
    for k in (0, 1):
        face(ship, "grey", [tip2[k], tip2[k + 1], tip2[k + 1] - V(0, .012, 0), tip2[k] - V(0, .012, 0)], V(s, 0, 0))
    face(ship, "grey", [tip[0], tip2[0], tip2[0] - V(0, .012, 0), tip[0] - V(0, .014, 0)], V(0, 0, 1))
    rod(ship, surf(s * .61, -.32, -.004), surf(s * .635, -.355, -.004), .012, "orange", 10, .006)
    # sawtooth
    for k, (x0, x1, long) in enumerate(((.085, .16, .085), (.16, .235, .075), (.235, .31, .065), (.31, .385, .055))):
        z0, z1 = col(x0, 3) + .012, col(x1, 3) + .012
        top = [V(s * x0, Y + .012, z0), V(s * x1, Y + .012, z1), V(s * (x1 - .008), Y + .008, z1 - long)]
        plate(ship, "grey", top, V(0, .012, 0), w=.004)
    # details on the wing
    for cell, pts in (("cream", [(.17, .20), (.215, .14), (.19, .03), (.14, .07)]),
                      ("blue", [(.21, .02), (.34, -.075), (.34, -.14), (.22, -.11)])):
        face(ship, cell, [surf(s * x, z, .007) for x, z in pts], V(0, 1, 0), w=.004)
    for x0, z0, x1, z1 in ((.33, .06, .36, -.06), (.40, -.02, .42, -.10), (.46, -.15, .53, -.215)):
        line(ship, [surf(s * x0, z0, .003), surf(s * x1, z1, .003)], .003, "iron")
    for x, z in ((.19, .22), (.25, .12), (.28, -.10), (.38, -.07), (.44, -.21), (.52, -.24), (.13, .15), (.12, -.20)):
        bolt(ship, surf(s * x, z, .002), V(0, 1, 0), .0075)
    a, b = surf(s * .235, -.095, .018), surf(s * .275, -.185, .018)
    rod(ship, a, b, .017, "steel", 12)
    rod(ship, a + (b - a) * .15, a + (b - a) * .35, .020, "yellow", 12)
    rod(ship, a + (b - a) * .7, a + (b - a) * .85, .020, "iron", 12)
    ship.marker(f"muzzle_{1 if s > 0 else 2}", surf(s * .17, .285, -.01))
    # leading edge collar
    p0, p1 = surf(s * .185, col(.185, 1), 0), surf(s * .215, col(.215, 1), 0)
    for q0, q1, out in ((p0 + V(0, .006, .006), p1 + V(0, .006, .006), V(0, .5, 1)),
                        (p0 + V(0, .007, -.032), p1 + V(0, .007, -.032), V(0, 1, 0))):
        face(ship, "yellow", [p0 + V(0, .006, .006), p1 + V(0, .006, .006), p1 + V(0, .008, -.035), p0 + V(0, .008, -.035)], V(0, 1, 0))
        face(ship, "yellow", [p0 + V(0, .006, .007), p1 + V(0, .006, .007), p1 + V(0, -.02, .007), p0 + V(0, -.02, .007)], V(0, 0, 1))
        break

    # boxed intakes: an open mouth, a grille on the roof, fairing away aft
    cx = s * .105
    def ringz(z, hw, h, lean):
        base = height(cx, z) - .008
        return [V(cx - hw * 1.1, base, z), V(cx - hw, base + h, z - lean), V(cx + hw, base + h, z - lean), V(cx + hw * 1.1, base, z)]
    mouth, back, aft = ringz(.10, .058, .082, .035), ringz(-.045, .054, .078, 0), ringz(-.16, .030, .028, 0)
    for r0, r1, cell in ((mouth, back, "cream"), (back, aft, "cream")):
        for k in range(3):
            q = [r0[k], r0[k + 1], r1[k + 1], r1[k]]
            mid = sum(q) / 4
            face(ship, cell, q, V(mid[0] - cx, .03 if k == 1 else .005, 0), w=.0045)
    inner = [p * .80 + sum(mouth) / 4 * .20 for p in mouth]
    deep = [p * .80 + sum(mouth) / 4 * .20 + V(0, -.006, -.07) for p in mouth]
    for k in range(4):
        j = (k + 1) % 4
        oriented(ship, "white", [mouth[k], mouth[j], inner[j], inner[k]], V(0, .3, 1))
        oriented(ship, "iron" if k == 3 else "dark", [inner[k], inner[j], deep[j], deep[k]],
                 sum(mouth) / 4 - (inner[k] + inner[j]) / 2)
    oriented(ship, "dark", deep, V(0, 0, 1))
    line(ship, mouth + mouth[:1], .0055, "white")
    roof = [mouth[1] + V(s * 0, .004, -.02), mouth[2] + V(0, .004, -.02), back[2] + V(0, .004, .006), back[1] + V(0, .004, .006)]
    face(ship, "steel", roof, V(0, 1, 0), w=.01, seam=.3)
    for t in (.3, .55, .8):
        line(ship, [roof[0] + (roof[3] - roof[0]) * t + V(0, .003, 0), roof[1] + (roof[2] - roof[1]) * t + V(0, .003, 0)], .0024, "iron")

# spine between the intakes, then the long canopy
spine = Body([(-.26, .008), (-.16, .034), (0, .046), (.12, .050), (.18, .040)], top=[(-.26, .004), (-.16, .030), (.0, .040), (.12, .040), (.18, .03)],
             centre=Y + .070, power=2.6)
spine.skin(ship, [-.26, -.16, -.06, .04, .12, .18], cells="grey", sectors=6, seg=3, nz=1, caps=(False, False))
cy, cz = Y + .066, .245
def cano(z):
    return height(0, z) - .012
pts_l = lambda lon, lat: V(.052 * math.cos(lat) * math.cos(lon), cano(cz + .125 * math.cos(lat) * math.sin(lon)) + .066 * math.sin(lat),
                           cz + .125 * math.cos(lat) * math.sin(lon))
patch(ship, "glass", pts_l, 0, math.pi, 0, math.pi / 2, nu=8, nv=5, hint=lambda p: p - V(0, cano(p[2]), cz), seam=1.0,
      rim=(False, False, False, False))
patch(ship, "glass", pts_l, math.pi, TAU, 0, math.pi / 2, nu=8, nv=5, hint=lambda p: p - V(0, cano(p[2]), cz), seam=1.0,
      rim=(False, False, False, False))
line(ship, [pts_l(math.pi / 2 if t >= 0 else -math.pi / 2, math.acos(min(abs(t), 1))) for t in np.linspace(-.6, 1, 9)], .0042, "steel")
for lon in (0, math.pi):
    line(ship, [pts_l(t, 0) for t in np.linspace(-math.pi / 2, math.pi / 2, 13)] if lon == 0 else
         [pts_l(t, 0) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 13)], .0075, "grey")
line(ship, [pts_l(t, math.acos(min(.035 / (.125 * max(abs(math.sin(t)), .3)), 1))) for t in np.linspace(.01, math.pi - .01, 11)], .004, "steel")
# nose chin and belly bay
Body([(.22, .006), (.33, .050), (.41, .044), (.455, .012)], top=[(.22, .006), (.33, .024), (.455, .008)],
     centre=Y - .008, power=2.4).skin(ship, [.22, .31, .39, .455], cells="white", sectors=8, seg=3, nz=1)
Body([(-.17, .010), (-.06, .085), (.14, .090), (.30, .050), (.36, .012)], top=[(-.17, .006), (.36, .006)],
     bottom=[(-.17, .006), (-.06, .048), (.14, .052), (.30, .034), (.36, .008)], centre=Y - .030, power=2.6).skin(
    ship, [-.17, -.06, .04, .14, .24, .36], cells="shade", sectors=8, seg=3, nz=1)
for s in (1, -1):
    face(ship, "yellow", [V(s * .093, Y - .045, .10), V(s * .093, Y - .045, .03), V(s * .086, Y - .062, .03), V(s * .086, Y - .062, .10)],
         V(s, -.2, 0))
for s in (1, -1):  # no flame, so no nozzle: the heat leaves the trailing edge behind each intake
    ship.exhaust("shimmer", V(s * .105, Y + .022, -.29), .055, .40)
write(ship, "stealth_bomber")
