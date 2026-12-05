"""Model the small things on a city's streets in Blender and write them as one GLB, src/Ariel.Godot/models/city_props.glb.

    blender -b --factory-startup -P tools/art/city_props.py -- [--out FILE] [--only NAME ...] [--preview DIR]

CityLayout places them (CityLayout.Props.cs) and CityRenderer draws them (CityRenderer.Props.cs) with the city_house
shader, so KINDS below mirrors its kinds and adds the three only props use. Each stands on y = 0, centred on its spot;
a lamp's arm or lantern faces +Z, toward the street. They have no `_far` shells: they draw only near the camera.

    campfire     a ring of stones round crossed logs and a flame, with log benches round it (ancient towns)
    well         a round stone well under a small tiled roof on two posts, with a windlass (classical to renaissance)
    gas_lamp     a cast iron post with a glazed lantern on top (industrial)
    street_lamp  a slim steel pole with an arm and a lamp head over the street (modern onward)

They are drawn far larger than life, so they still read from the strategy camera.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bmesh  # noqa: E402
from city_kit import WORLD, Building, main  # noqa: E402

KINDS = {"plaster": 0, "brick": 1, "stone": 2, "timber": 3, "glass": 4, "thatch": 5, "tile": 6, "slate": 7,
         "door": 8, "board": 9, "pot": 10, "trim": 11, "iron": 12, "flame": 13, "lamp": 14}
K = KINDS
DEFAULT_OUT = Path("src/Ariel.Godot/models/city_props.glb")
# Drawn far larger than life, so they read from the strategy camera (CityLayout.Room keeps space for them at this size).
CAMPFIRE_SCALE, WELL_SCALE, LAMP_SCALE = 3.2, 3.0, 1.6


def enlarged(b, factor):
    """The model scaled up about its foot: a landmark drawn larger than its neighbours, so it reads from afar."""
    bmesh.ops.scale(b.m.bm, vec=(factor, factor, factor), verts=b.m.bm.verts)
    return b


def log(b, x0, z0, x1, z1, y, r, kind="timber"):
    """A log lying from (x0, z0) to (x1, z1) with its axis at height y: a square bar, turned to lie along that line."""
    dx, dz = x1 - x0, z1 - z0
    n = math.hypot(dx, dz)
    px, pz = -dz / n * r, dx / n * r
    c = {}
    for i, (x, z) in enumerate(((x0, z0), (x1, z1))):
        for j, dy in enumerate((-r, r)):
            for k, s in enumerate((-1, 1)):
                c[(i, j, k)] = (x + px * s, y + dy, z + pz * s)
    b.m.hexa(c, K[kind], skip=())


def campfire():
    b = Building()
    # A ring of stones.
    for i in range(10):
        a = i * math.tau / 10
        x, z = math.cos(a) * 0.014, math.sin(a) * 0.014
        b.m.box(WORLD, x - 0.003, x + 0.003, 0, 0.004, z - 0.003, z + 0.003, K["stone"], skip=("j0",))
    # Logs crossed in the middle, leaning up into a cone, and the flame inside them.
    b.m.cylinder(0, 0, 0.011, 0.011, 0, 0.0008, K["timber"], sides=10)
    for i in range(5):
        a = i * math.tau / 5 + 0.3
        x, z = math.cos(a) * 0.01, math.sin(a) * 0.01
        b.m.hexa({(p, q, r): ((x if p == 0 else 0) + (r * 2 - 1) * 0.0012 * -math.sin(a), (0.001 if p == 0 else 0.016) + q * 0.002,
                              (z if p == 0 else 0) + (r * 2 - 1) * 0.0012 * math.cos(a))
                  for p in (0, 1) for q in (0, 1) for r in (0, 1)}, K["timber"], skip=())
    b.m.cylinder(0, 0, 0.0075, 0.0, 0.001, 0.026, K["flame"], sides=7)
    b.m.cylinder(0.002, -0.001, 0.004, 0.0, 0.001, 0.034, K["flame"], sides=5)
    # Log benches round it.
    for i in range(3):
        a = i * math.tau / 3 + 0.5
        cx, cz = math.cos(a) * 0.03, math.sin(a) * 0.03
        tx, tz = -math.sin(a) * 0.011, math.cos(a) * 0.011
        log(b, cx - tx, cz - tz, cx + tx, cz + tz, 0.003, 0.003)
    return enlarged(b, CAMPFIRE_SCALE)


def well():
    b = Building()
    r = 0.015
    # The stone drum and its coping, dark water inside.
    b.m.cylinder(0, 0, r, r, 0, 0.014, K["stone"], sides=14, caps=False)
    b.m.cylinder(0, 0, r - 0.003, r - 0.003, 0.004, 0.014, K["stone"], sides=14, caps=False)
    b.m.cylinder(0, 0, r - 0.003, r - 0.003, 0.004, 0.0045, K["glass"], sides=14)
    for i in range(14):
        a0, a1 = i * math.tau / 14, (i + 1) * math.tau / 14
        pts = [(math.cos(a0) * (r + 0.0008), 0.0155, math.sin(a0) * (r + 0.0008)),
               (math.cos(a1) * (r + 0.0008), 0.0155, math.sin(a1) * (r + 0.0008)),
               (math.cos(a1) * (r - 0.0035), 0.0155, math.sin(a1) * (r - 0.0035)),
               (math.cos(a0) * (r - 0.0035), 0.0155, math.sin(a0) * (r - 0.0035))]
        b.m.poly(pts, K["stone"], (0, 0, 0))
        b.m.poly([(x, 0.014, z) for x, _, z in pts], K["stone"], (0, 0.02, 0))
        for (xa, _, za), (xb, _, zb) in ((pts[0], pts[1]),):
            b.m.poly([(xa, 0.014, za), (xb, 0.014, zb), (xb, 0.0155, zb), (xa, 0.0155, za)], K["stone"], (0, 0.015, 0))
    # Two posts, a windlass between them with its handle, a rope and bucket.
    post_x = r + 0.001
    for s in (-1, 1):
        b.m.box(WORLD, s * post_x - 0.0016, s * post_x + 0.0016, 0.012, 0.04, -0.0016, 0.0016, K["board"], skip=())
    log(b, -post_x, 0, post_x + 0.004, 0, 0.03, 0.0014, kind="board")
    b.m.box(WORLD, post_x + 0.003, post_x + 0.0045, 0.024, 0.031, -0.0007, 0.0007, K["iron"], skip=())
    b.m.box(WORLD, -0.0004, 0.0004, 0.02, 0.03, -0.0004, 0.0004, K["board"], skip=())
    b.m.cylinder(0, 0, 0.0028, 0.0034, 0.0145, 0.0205, K["board"], sides=8)
    # A small gabled tile roof over it, along X.
    rw, rd, eave, ridge = post_x + 0.006, 0.014, 0.039, 0.05
    b.m.prism([(-rd, eave), (rd, eave), (0, ridge)], -rw, rw, ([K["tile"], K["tile"], K["tile"]], K["board"]), (0, eave + 0.004, 0))
    return enlarged(b, WELL_SCALE)


def gas_lamp():
    b = Building()
    # A stepped iron base, a fluted post, a crossbar for the lamplighter's ladder, the lantern and its cap.
    b.m.cylinder(0, 0, 0.0034, 0.0028, 0, 0.006, K["iron"], sides=8)
    b.m.cylinder(0, 0, 0.0016, 0.0011, 0.006, 0.05, K["iron"], sides=8)
    b.m.box(WORLD, -0.0045, 0.0045, 0.044, 0.0452, -0.0005, 0.0005, K["iron"], skip=())
    b.m.cylinder(0, 0, 0.0022, 0.0035, 0.05, 0.051, K["iron"], sides=4)
    b.m.cylinder(0, 0, 0.0035, 0.0042, 0.051, 0.059, K["lamp"], sides=4)
    b.m.cylinder(0, 0, 0.0048, 0.0, 0.059, 0.0635, K["iron"], sides=4)
    b.m.cylinder(0, 0, 0.0007, 0.0007, 0.0635, 0.0655, K["iron"], sides=4)
    return enlarged(b, LAMP_SCALE)


def street_lamp():
    b = Building()
    # A tapered steel pole, an arm curving out over the street (+Z), a flat lamp head lit underneath.
    b.m.cylinder(0, 0, 0.0026, 0.0026, 0, 0.004, K["iron"], sides=8)
    b.m.cylinder(0, 0, 0.0016, 0.001, 0.004, 0.064, K["trim"], sides=8)
    pts = [(0, 0.064), (0.004, 0.0665), (0.012, 0.068), (0.02, 0.068)]
    for (za, ya), (zb, yb) in zip(pts, pts[1:]):
        c = {(i, j, k): ((k * 2 - 1) * 0.0008, (ya, yb)[i] + (j * 2 - 1) * 0.0008, (za, zb)[i])
             for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        b.m.hexa(c, K["trim"], skip=())
    b.m.box(WORLD, -0.0024, 0.0024, 0.0662, 0.0692, 0.017, 0.029, K["trim"], skip=("j0",))
    b.m.box(WORLD, -0.0019, 0.0019, 0.0655, 0.0662, 0.018, 0.028, K["lamp"], skip=())
    return enlarged(b, LAMP_SCALE)


def models():
    return {"campfire": campfire, "well": well, "gas_lamp": gas_lamp, "street_lamp": street_lamp}


KIND_COLOURS = {"plaster": (0.85, 0.8, 0.7), "brick": (0.6, 0.27, 0.18), "stone": (0.7, 0.68, 0.62), "timber": (0.25, 0.16, 0.1),
                "glass": (0.06, 0.08, 0.11), "thatch": (0.5, 0.36, 0.16), "tile": (0.7, 0.32, 0.18), "slate": (0.3, 0.3, 0.34),
                "door": (0.2, 0.25, 0.2), "board": (0.4, 0.32, 0.24), "pot": (0.2, 0.15, 0.12), "trim": (0.75, 0.76, 0.76),
                "iron": (0.1, 0.11, 0.12), "flame": (1.0, 0.6, 0.15), "lamp": (1.0, 0.9, 0.6)}


if __name__ == "__main__":
    main(models(), KINDS, KIND_COLOURS, DEFAULT_OUT)
