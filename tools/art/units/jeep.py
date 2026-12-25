"""An open four-wheeled utility: owner-colour hood panel, folding windshield frame, two seats, a pintle gun and a tail spare."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_plates import matched  # noqa: E402
from kit_vehicles import V, Vehicle, output, unit  # noqa: E402

v = Vehicle()
v.part("hull")
v.plated(matched("jeep", (1.568, 1.537, 3.646), "grey"), flush=True)  # the built model's extents
W = 0.50  # half width of the body sides

# frame, floor and drive line
v.block("iron", -.30, .30, .26, .40, -1.18, 1.14)
v.block("steel", -W + .02, W - .02, .40, .50, -1.28, .66)
for z in (.73, -.71):
    v.rod("iron", V(-.45, .31, z), V(.45, .31, z), .05, 8)


def wall(s, zy, cell="white", x0=W - .055, x1=W):
    v.slab(cell, [V(s * x0, y, z) for z, y in zy], V(s * (x1 - x0), 0, 0))


for s in (1, -1):
    # cowl side, door sill, rising quarter and the bed side
    wall(s, [(.40, .42), (.68, .42), (.68, .91), (.40, .91)])
    wall(s, [(-.15, .42), (.40, .42), (.40, .60), (-.15, .60)])
    wall(s, [(-.48, .42), (-.15, .42), (-.15, .60), (-.36, 1.00), (-.48, 1.00)])
    wall(s, [(-1.30, .42), (-.48, .42), (-.48, 1.00), (-1.30, 1.00)])
    # yellow trim lines, louvres, step, mud flaps, tail lamps
    v.block("yellow", s * W, s * (W + .008), .50, .535, -.36, .42)
    v.block("yellow", s * W, s * (W + .008), .80, .825, -1.29, -.44)
    v.block("yellow", s * W, s * (W + .008), .50, .53, -1.30, -1.02)
    for z0, z1, y0, y1 in ((-.40, -.24, .64, .88), (-1.25, -1.12, .74, .90)):
        v.block("orange", s * W, s * (W + .022), y0, y1, z0, z1)
        for k in range(3):
            v.block("iron", s * (W + .022), s * (W + .028), y0 + .035 + k * (y1 - y0 - .05) / 3,
                    y0 + .055 + k * (y1 - y0 - .05) / 3, z0 + .02, z1 - .02)
    v.path("iron", [V(s * .46, .34, .38), V(s * .60, .25, .34), V(s * .60, .25, -.28), V(s * .46, .34, -.32)], .028, 6)
    v.rod("iron", V(s * .55, .28, .30), V(s * .55, .28, -.24), .022, 6)
    v.block("yellow", s * .40, s * .60, .17, .46, .34, .37)
    v.block("yellow", s * .40, s * .60, .17, .46, -1.14, -1.11)
    v.block("red", s * .40, s * .47, .68, .76, -1.33, -1.30)

    # fenders: flat crown with sloped ends over each wheel
    for zc in (.73, -.71):
        front_end = .50 if zc > 0 else .44
        arch = [(zc - .44, .50), (zc - .29, .70), (zc + .29, .70), (zc + front_end, .55)]
        for (z0, y0), (z1, y1) in zip(arch[:-1], arch[1:]):
            v.hexa("white", [V(s * .46, y0, z0), V(s * .63, y0, z0), V(s * .63, y1, z1), V(s * .46, y1, z1)],
                   [V(s * .46, y0 + .08, z0), V(s * .63, y0 + .065, z0), V(s * .63, y1 + .065, z1), V(s * .46, y1 + .08, z1)])
            v.beam("yellow", V(s * .634, y0 + .045, z0), V(s * .634, y1 + .045, z1), .006, .018)

    # mirrors
    v.path("iron", [V(s * W, .86, .60), V(s * .66, .90, .66), V(s * .66, 1.04, .66)], .013, 5)
    v.block("iron", s * .63, s * .70, 1.02, 1.22, .645, .68)

# tailgate and rear bumper, bed wall behind the seats, the low cowl
v.block("white", -W + .055, W - .055, .42, .97, -1.30, -1.25)
v.block("iron", -.56, .56, .34, .46, -1.37, -1.30)
for s in (1, -1):
    v.block("yellow", s * .46, s * .565, .345, .455, -1.38, -1.37)
v.block("white", -W + .055, W - .055, .50, .99, -.48, -.42)
v.block("steel", -W + .055, W - .055, .50, .66, -1.25, -.48)

# engine box, hood with the owner panel, grille, lamps
W2 = .50
hood = [(.66, .92), (1.02, .85), (1.20, .76)]


def hood_ring(y, half):
    return [(0, .46), (half - .04, .46), (half, .52), (half, y - .09), (half - .11, y - .015), (.0, y)]


v.loft([(.66, hood_ring(.93, W2)), (1.00, hood_ring(.87, .46)), (1.20, hood_ring(.80, .44))],
       ["iron", "white", "white", "white", "white"])


def top_y(x, z):
    y, half = (0.93 + (z - .66) / .34 * -.06, .50 + (z - .66) / .34 * -.04) if z <= 1.0 else (
        .87 + (z - 1.0) / .2 * -.07, .46 + (z - 1.0) / .2 * -.02)
    return y - .015 * min(abs(x) / (half - .11), 1)


for z0, z1, w0, w1 in ((.67, .84, .43, .33), (.84, 1.00, .33, .23)):
    for s in (1, -1):
        v.face("blue", [V(x, top_y(x, z) + .006, z) for x, z in ((0, z0), (s * w0, z0), (s * w1, z1), (0, z1))], V(0, 1, 0))
    for s in (1, -1):
        v.beam("steel", V(s * .11, top_y(.11, z0) + .008, z0), V(s * .10, top_y(.1, z1) + .008, z1), .008, .006)
v.beam("white", V(0, .875, 1.00), V(0, .81, 1.19), .24, .02)
v.block("white", -.29, .29, .48, .745, 1.19, 1.215)
for k in range(5):
    v.block("grey", -.265, .265, .505 + k * .047, .53 + k * .047, 1.213, 1.228)
for s in (1, -1):
    v.hexa("white", [V(s * .30, .50, 1.14), V(s * .52, .50, 1.14), V(s * .52, .50, 1.25), V(s * .30, .50, 1.25)],
           [V(s * .30, .77, 1.14), V(s * .50, .75, 1.14), V(s * .50, .73, 1.23), V(s * .30, .75, 1.23)])
    v.block("steel", s * .31, s * .50, .545, .715, 1.245, 1.256)
    v.lathe(V(s * .375, .63, 1.256), (0, 0, 1), [(0, .068, None), (.012, .062, "grey"), (.014, .048, "steel"), (.016, 0, "lens")], 12)
    for y in (.595, .675):
        v.lathe(V(s * .472, y, 1.256), (0, 0, 1), [(0, .028, None), (.014, .024, "orange"), (.016, 0, "orange")], 8)
    v.block("orange", s * .52, s * .535, .56, .70, 1.04, 1.13)
    for y in (.585, .615, .645, .675):
        v.block("iron", s * .535, s * .54, y, y + .012, 1.05, 1.12)

# bumper, winch drum, tow hooks
v.block("iron", -.44, .44, .36, .46, 1.26, 1.36)
for s in (1, -1):
    v.beam("iron", V(s * .42, .41, 1.31), V(s * .62, .43, 1.22), .09, .095)
    v.block("iron", s * .16, s * .22, .34, .50, 1.33, 1.41)
    v.path("steel", [V(s * .30, .40, 1.37), V(s * .30, .36, 1.43), V(s * .30, .30, 1.41), V(s * .30, .30, 1.36)], .018, 5)
v.rod("steel", V(-.14, .44, 1.39), V(.14, .44, 1.39), .055, 10)
for x in (-.10, -.06, -.02, .02, .06, .10):
    v.rod("iron", V(x, .44, 1.39), V(x + .018, .44, 1.39), .062, 10)
v.block("grey", -.17, .17, .35, .39, 1.37, 1.42)

# windshield: a pale open frame leaning back, and the roll of canvas behind it
foot, head = V(0, .94, .72), V(0, 1.19, .39)
up = unit(head - foot)
front = unit(V(0, -up[2], up[1]))
H = float(sum((head - foot) ** 2) ** .5)


def on_glass(x, h, d=0.0):
    return foot + V(x, 0, 0) + up * h + front * d


def bar(x0, x1, h0, h1, cell="white", d=.022):
    v.slab(cell, [on_glass(x0, h0, -d), on_glass(x1, h0, -d), on_glass(x1, h1, -d), on_glass(x0, h1, -d)], front * 2 * d)


bar(-.50, .50, 0, .045)
bar(-.50, .50, H - .045, H)
for x0, x1 in ((-.50, -.455), (-.022, .022), (.455, .50)):
    bar(x0, x1, .045, H - .045)
v.block("cream", -.48, .48, .89, .965, .56, .67)
for x in (-.30, -.14, .06):
    v.block("wood", x, x + .09, .965, .985, .58, .65)
v.block("white", .20, .44, .93, 1.00, .46, .58)

# dash, tunnel, seats and the wheel (left-hand drive)
v.block("steel", -.43, .43, .68, .88, .52, .64)
v.block("grey", -.09, .09, .50, .66, -.10, .52)
for s in (1, -1):
    v.block("cream", s * .08, s * .42, .50, .64, -.34, .08)
    v.block("steel", s * .10, s * .40, .64, .69, -.30, .08)
    v.hexa("steel", [V(s * .10, .66, -.33), V(s * .40, .66, -.33), V(s * .40, .66, -.23), V(s * .10, .66, -.23)],
           [V(s * .11, 1.15, -.42), V(s * .39, 1.15, -.42), V(s * .39, 1.15, -.34), V(s * .11, 1.15, -.34)])
hub = V(.25, .97, .24)
tilt = unit(V(0, .62, -.78))
a, b = V(1, 0, 0), unit(V(0, .78, .62))
rim = [hub + (a * math.cos(math.tau * k / 14) + b * math.sin(math.tau * k / 14)) * .15 for k in range(15)]
v.tube("dark", rim, .022, 5)
for k in (0, 5, 9):
    v.rod("dark", hub, rim[k], .014, 4)
v.rod("iron", hub, V(.25, .80, .54), .028, 6)

# stores: jerry can, orange kit along the far rail, spare wheel on the tail
v.block("orange", .22, .44, .99 - .33, 1.08, -1.20, -1.02)
v.block("orange", .27, .39, 1.08, 1.11, -1.17, -1.05)
v.beam("iron", V(.23, 1.085, -1.11), V(.43, 1.085, -1.11), .025, .02)
for z, h in ((-.62, 1.08), (-.78, 1.04), (-.94, 1.09)):
    v.block("orange", -.45, -.31, .66, h, z - .07, z + .07)
    v.block("iron", -.44, -.32, h, h + .025, z - .03, z + .03)

S = V(-.20, .98, -1.45)
v.lathe(S, (0, 0, -1), [(-.09, 0, None), (-.09, .21, "iron"), (-.11, .30, "rubber"), (-.07, .36, "rubber"),
                        (.07, .36, "rubber"), (.11, .30, "rubber"), (.09, .21, "rubber"), (.04, .19, "grey"),
                        (.05, .07, "steel"), (.09, .05, "grey"), (.09, 0, "grey")], 16)
for k in range(16):
    t = math.tau * k / 16
    radial, across = V(math.cos(t), math.sin(t), 0), V(-math.sin(t), math.cos(t), 0)
    v.box("rubber", S + radial * .36 + V(0, 0, .035 if k % 2 else -.035), (.04, .07, .10),
          axes=[radial, across, V(0, 0, 1)])
v.block("iron", -.26, -.14, .70, 1.0, -1.37, -1.28)

# pintle mount and the gun, laid aft
P = V(0, .66, -.82)
v.lathe(P, (0, 1, 0), [(0, .15, None), (.045, .14, "iron"), (.06, .09, "steel"), (.30, .045, "iron"), (.36, .075, "iron"),
                       (.40, .07, "steel"), (.40, 0, "iron")], 10)
v.part("turret_0", pivot=P + V(0, .42, 0))
v.rod("iron", P + V(0, .38, 0), P + V(0, .62, 0), .035, 8)
v.block("iron", -.05, .05, 1.24, 1.32, -.87, -.77)

v.part("barrel_0", pivot=V(0, 1.34, -.82))
v.parents["barrel_0"] = "turret_0"
tail, tip = V(0, 1.31, -.36), V(0, 1.46, -1.62)
d = unit(tip - tail)


def along(t):
    return tail + d * t


v.beam("iron", along(0), along(.10), .07, .17)
v.beam("wood", along(-.01), along(.02), .09, .19)
v.beam("iron", along(.10), along(.56), .095, .12)
v.beam("steel", along(.20), along(.48), .11, .04)
v.rod("iron", along(.56), along(.92), .040, 8)
for t in (.62, .68, .74, .80, .86):
    v.rod("steel", along(t), along(t + .02), .047, 8)
v.rod("iron", along(.92), along(1.22), .022, 6)
v.rod("iron", along(1.20), along(1.31), .033, 6)
v.beam("iron", along(1.17), along(1.17) + V(0, .09, 0), .02, .02)
v.beam("iron", along(.45) + V(0, .06, 0), along(.45) + V(0, .12, 0), .03, .03)
v.block("olive", .06, .22, 1.18, 1.35, -.93, -.70)
v.block("olive", .055, .225, 1.35, 1.375, -.94, -.69)
v.beam("iron", V(0, 1.30, -.80), V(.08, 1.30, -.80), .06, .06)
v.marker("muzzle_1", along(1.32))

# where the idling truck's exhaust puffs out (src/Ariel.Godot/Idle/TruckExhaust.cs); draws nothing
v.part("hull")
v.marker("puff_1", V(-.40, .30, -1.38))

for i, z in enumerate((.73, -.71)):
    for k, s in enumerate((1, -1)):
        v.wheel(f"wheel_{i * 2 + k}", V(s * .50, .31, z), .31, .23, treads=16, sides=18, dish=.55)

v.stretch(1.17, 1.12)  # the concept's wheelbase is long for its wheels
v.write(output("jeep"))
