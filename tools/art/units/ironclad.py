"""The ironclad: a low pale armoured hull carrying a riveted sloping casemate, three guns a side in round black mantlets and
one fat funnel with an owner-colour band."""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipkit  # noqa: E402
from kit_sail import *  # noqa: E402,F403
from ship_plates import plate_ship  # noqa: E402

repaint("paint", (184, 130, 94), "metal")    # weathered armour plate
repaint("cream", (150, 92, 62), "metal")      # its darker plate, ribs and rivets
repaint("deck", (166, 118, 88), "metal")
repaint("iron", (92, 88, 92))
repaint("dark", (46, 36, 34))
repaint("gold", (228, 168, 44))
repaint("blade", (226, 104, 30), "metal")     # orange fittings


def weathered(page):
    """Rust over the plating: brown scale in blotches, paler patches, dull steel showing through and orange runs falling
    from the seams. The owner-colour cells are left as they are."""
    pixels = np.asarray(page, np.float32).copy()
    rng = np.random.default_rng(1862)
    size = shipkit.CELL

    def noise(across, down):
        small = Image.fromarray(rng.random((down, across)).astype(np.float32))
        return np.asarray(small.resize((size, size), Image.BICUBIC))

    def mix(area, colour, amount):
        area += (np.array(colour, np.float32) - area) * np.clip(amount, 0, 1)[..., None]

    fall = np.linspace(0, 1, size, dtype=np.float32)[:, None]
    for name, strength in (("paint", 1.0), ("cream", .8), ("deck", .7), ("iron", .25), ("gold", .3)):
        cx, cy = shipkit.CELLS[name][:2]
        area = pixels[cy * size:(cy + 1) * size, cx * size:(cx + 1) * size]
        mix(area, (112, 62, 40), np.clip((noise(9, 9) - .50) * 2.6, 0, 1) * .85 * strength)
        mix(area, (210, 172, 136), np.clip((noise(6, 6) - .58) * 2.8, 0, 1) * .65 * strength)
        if name in ("paint", "cream", "deck"):    # dull steel still showing through says iron, not timber
            mix(area, (156, 154, 158), np.clip((noise(5, 5) - .50) * 3.2, 0, 1) * .85)
        # streaks: narrow across, long down, starting at three seams
        for top in (.04, .36, .68):
            run = np.clip((fall - top) / .04, 0, 1) * np.clip(1 - (fall - top) / .30, 0, 1)
            mix(area, (216, 100, 32), np.clip((noise(34, 3) - .52) * 3.2, 0, 1) * run * strength)
        mix(area, (92, 48, 32), np.clip((noise(48, 48) - .72) * 4, 0, 1) * .8 * strength)
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


clean = shipkit.atlas
shipkit.atlas = lambda: weathered(clean())

ship = Ship()
plate_ship(ship, "ironclad", (0.478, 0.556, 1.038)).flatten("cream")
ship.plating.look.skin["rivets"] = .034  # rows of heads along every seam, as an ironclad is put together
hull = Hull(
    stern=-0.50, bow=0.50,
    half=[(-0.50, .130), (-0.34, .168), (0.00, .178), (0.22, .166), (0.36, .112), (0.50, .010)],
    keel=[(-0.50, .040), (-0.40, .000), (0.00, .000), (0.34, .000), (0.50, .060)],
    sheer=[(-0.50, .150), (-0.20, .136), (0.20, .136), (0.50, .160)],
    section=[(0, .62), (.20, .90), (.45, 1.0), (1.0, 1.0)])

ship.part("hull")
hull.band(ship, "dark", 0, .24, steps=2)
hull.band(ship, "paint", .24, 1.0, steps=3, shade=1.0)
transom(ship, hull, [(0, .24, "dark"), (.24, 1.0, "paint")])
for t, r in ((.24, .0048), (1.0, .0042)):
    hull.strip(ship, "gold", t, r, n=18)
hull.strip(ship, "cream", .66, .0042, n=18)
hull.deck(ship, "deck", .02, inset=.004)
top = lambda z: hull.point(z, .98, 1)[1]
# orange hawse plates and rivet heads along the side
for side in (1, -1):
    for z in (-.42, -.27, -.11, .06, .22, .34):
        p = hull.point(z, .60, side)
        nose = unit(hull.point(z + .02, .60, side) - hull.point(z - .02, .60, side))
        out = unit(np.cross(V(0, 1, 0), nose)) * side
        axes = [out, V(0, 1, 0), nose * side]
        axes = [out, V(0, 1, 0), unit(np.cross(out, V(0, 1, 0)))]
        ship.box("blade", p + out * .004, (.008, .030, .048), axes=axes)
        ship.box("dark", p + out * .009, (.004, .014, .030), axes=axes)
    for z in [] if ship.plating else np.linspace(-.47, .40, 24):
        ship.box("cream", hull.point(z, .86, side, .002), (.006, .008, .008), skip={(0, -side)})

# the casemate: an eight-sided plan, its walls leaning in to a narrow roof
BASE = [(.112, -.430), (.152, -.300), (.152, .170), (.070, .345), (-.070, .345), (-.152, .170), (-.152, -.300),
        (-.112, -.430)]
ROOF = [(.052, -.350), (.078, -.265), (.078, .135), (.030, .215), (-.030, .215), (-.078, .135), (-.078, -.265),
        (-.052, -.350)]
Y0, Y1 = .140, .292
low = [V(x, Y0, z) for x, z in BASE]
high = [V(x, Y1, z) for x, z in ROOF]
for i in range(8):
    j = (i + 1) % 8
    face = [low[i], low[j], high[j], high[i]]
    normal = np.cross(face[1] - face[0], face[2] - face[0])
    if np.dot(normal, (face[0] + face[1]) / 2 * V(1, 0, 1)) < 0:
        face = face[::-1]
    ship.plating.quad("paint", face, np.mean(face, 0) * V(1, 0, 1)) or ship.poly("paint", face)
    for a, b, n in ((low[i], high[i], 6), (low[i], low[j], 9), (high[i], high[j], 7)):
        for f in [] if ship.plating else np.linspace(.08, .92, n):  # the plates bring their own rivets
            ship.box("cream", a + (b - a) * f + V(0, .003, 0), (.007, .007, .007), skip={(1, -1)})
    ship.tube("cream", [low[i], high[i]], .0055, 4)
    ship.tube("cream", [high[i], high[j]], .0055, 4)
    ship.tube("gold", [low[i] + V(0, .006, 0), low[j] + V(0, .006, 0)], .0068, 4, (True, True))
roof = high
normal = sum(np.cross(roof[i], roof[(i + 1) % 8]) for i in range(8))
ship.plating.face("deck", roof, V(0, 1, 0))

# three guns a side in the sloped walls
for side in (1, -1):
    for z in (-.215, -.055, .105):
        c = V(side * .118, .214, z)
        d = V(side, 0, 0)
        ship.tube("dark", [c - d * .02, c + d * .016], .046, 12, (False, True))
        ship.tube("iron", [c + d * .012, c + d * .022], .029, 10, (False, True))
        ship.cannon(c + d * .016, (side, 0, 0), length=.105, radius=.0165, sides=9)
        ship.tube("cream", [c + d * .05, c + d * .064], .0188, 9, (True, True))
# roof hatches
for z, w, l in [(-.285, .062, .055), (.115, .068, .062)]:
    ship.box("gold", (0, Y1 + .008, z), (w, .016, l))
    ship.box("gold", (0, Y1 + .018, z), (w * .7, .006, l * .7))
    ship.box("dark", (0, Y1 + .022, z), (w * .7, .002, .004))
ship.box("blade", (.03, Y1 + .008, -.345), (.050, .012, .022))
ship.box("gold", (-.064, Y1 + .006, -.10), (.008, .010, .14))

# the funnel
fz = -.085
ship.tube("gold", [V(0, Y1, fz), V(0, Y1 + .022, fz)], .078, 16, (False, True))
ship.tube("paint", [V(0, Y1 + .02, fz), V(0, .445, fz)], .064, 16)
ship.tube("blue", [V(0, .445, fz), V(0, .500, fz)], .0655, 16)
ship.tube("dark", [V(0, .500, fz), V(0, .556, fz)], .068, 16)
ring = lambda r, y: [V(r * math.cos(t), y, fz - r * math.sin(t)) for t in np.linspace(0, math.tau, 17)]
for i in range(16):
    a, b, c, d = ring(.068, .556)[i], ring(.068, .556)[i + 1], ring(.052, .556)[i + 1], ring(.052, .556)[i]
    ship.poly("iron", [a, b, c, d])
    e, f = ring(.052, .500)[i], ring(.052, .500)[i + 1]
    ship.poly("dark", [d, c, f, e], shade=.55)
ship.poly("dark", ring(.052, .502)[:-1], shade=.35)
ship.funnel_mouth((0, .556, fz))

# fore and after decks: cowl, bitts and small orange plates
ship.tube("gold", [V(0, top(.41), .41), V(0, top(.41) + .030, .41), V(0, top(.41) + .040, .432)], [.020, .019, .016], 10,
          (False, True))
for x, z in [(.05, .375), (-.05, .375), (.03, .44), (-.03, .44), (.09, -.455), (-.09, -.455), (0, -.47)]:
    ship.box("blade", (x, top(z) + .006, z), (.026, .012, .018))
    ship.box("dark", (x, top(z) + .013, z), (.014, .003, .007))
for side in (1, -1):
    hull_line = [V(side * (hull.half(z) - .022), top(z) + .004, z) for z in (.20, .30, .38, .455)]
    ship.tube("gold", hull_line, .0055, 4, (True, True))
    for z in np.linspace(-.40, .20, 6):
        x = side * (hull.half(z) - .012)
        ship.tube("iron", [V(x, top(z), z), V(x, top(z) + .02, z)], .006, 6, (False, True))
ship.box("dark", (0, .085, -.515), (.014, .13, .030))

# screw, turning on its shaft under the counter
ship.part("propeller_1", pivot=(0, .045, -.515))
ship.tube("gold", [V(0, .045, -.500), V(0, .045, -.535)], [.013, .006], 7, (True, True))
for k in range(3):
    a = math.tau * k / 3
    d, e = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
    ship.box("gold", V(0, .045, -.525) + d * .025, (.040, .020, .005), axes=[d, e, V(0, 0, 1)])

ship.part("hull")  # gun mouths, for the game's fire
ship.muzzles(lambda side: [V(side * (.118 + .121), .214, z) for z in (-.215, -.055, .105)])

ship.write(output("ironclad"))
