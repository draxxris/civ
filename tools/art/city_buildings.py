"""Model the city residences in Blender and write them as one GLB, src/Ariel.Godot/models/city_lots.glb.

    blender -b --factory-startup -P tools/art/city_buildings.py -- [--out FILE] [--only NAME ...] [--preview DIR]

Each top-level object of the GLB is one building variant, named for CityRenderer to pick by lot kind, floors and seed
(`house_gable_2`, `terrace_mid_3`, `timber_2`, `hut`, `round_hut`, `church`, `rail_station`; see models() at the bottom).
Models stand
on y = 0 (the lowest ground under the lot) with a stone foundation skirt reaching down FOUNDATION below it, so a house
on a slope never floats; +X is the lot's width, +Z its depth and the front of a house. Sizes are world units, the same
units CityLayout uses with BuildingScale 1.6 applied, so one storey is the city's own storey height and the renderer
only turns each model and fits it to the lot with a small stretch.

Windows and doors are real recesses: a wall is a solid box with the openings boolean-cut out, so the reveal is a
face of its own, with the glass set back in it, glazing bars in front of the glass, and a stone sill and lintel
proud of the wall. Eaves overhang with a visible fascia, ridges have caps, chimneys have caps and pots, and a jettied
timber floor overhangs its beam.

There are no materials and no textures. The kind of every face is written as its UV (x = (kind + 0.5) / 16), and
the city_house shader draws brick, thatch, tiles and plaster from it (KINDS below mirrors the shader).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bmesh  # noqa: E402
from city_kit import FRONT, WORLD, Building, Frame, P, main  # noqa: E402

KINDS = {"plaster": 0, "brick": 1, "stone": 2, "timber": 3, "glass": 4, "thatch": 5, "tile": 6, "slate": 7,
         "door": 8, "board": 9, "pot": 10, "trim": 11, "iron": 12, "ballast": 15}
FOUNDATION = 0.08
STOREY_HUTS, STOREY_VICT = 0.064, 0.0576
DEFAULT_OUT = Path("src/Ariel.Godot/models/city_lots.glb")


def window(b: Building, f: Frame, uc, yb, w=0.017, h=0.03, reveal=0.009, style="sash", wall_kind="brick", frame_kind="trim"):
    """An opening cut into the wall with glass set back in it, bars in front of the glass, sill and lintel."""
    K = KINDS
    if b.far:
        # A flat pane and its surround laid on the wall.
        face = f.pt
        b.m.poly([face(uc - w / 2, yb, 0.0008), face(uc + w / 2, yb, 0.0008), face(uc + w / 2, yb + h, 0.0008),
                  face(uc - w / 2, yb + h, 0.0008)], K["glass"], face(uc, yb + h / 2, -1))
        return
    b.cut.box(f, uc - w / 2, uc + w / 2, yb, yb + h, -reveal, 0.03, K[wall_kind], skip=())
    b.m.box(f, uc - w / 2, uc + w / 2, yb, yb + h, -reveal, -reveal + 0.0012, K["glass"], skip=("i0", "i1", "j0", "j1", "k0"))
    fk = K[frame_kind]
    bar = 0.0022
    z0, z1 = -reveal + 0.0012, -reveal + 0.0042
    # Stiles, rails and the glazing bars: one vertical, and a horizontal for a sash (two for a casement's transom).
    b.m.box(f, uc - w / 2, uc - w / 2 + bar, yb, yb + h, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc + w / 2 - bar, uc + w / 2, yb, yb + h, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc - w / 2, uc + w / 2, yb, yb + bar, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc - w / 2, uc + w / 2, yb + h - bar, yb + h, z0, z1 + 0.001, fk, skip=FRONT)
    b.m.box(f, uc - bar / 2, uc + bar / 2, yb, yb + h, z0, z1, fk, skip=FRONT)
    b.m.box(f, uc - w / 2, uc + w / 2, yb + h * 0.5 - bar / 2, yb + h * 0.5 + bar / 2, z0, z1, fk, skip=FRONT)
    if style == "sash":
        b.m.box(f, uc - w / 2, uc + w / 2, yb + h * 0.75 - bar / 2, yb + h * 0.75 + bar / 2, z0, z1, fk, skip=FRONT)
        b.m.box(f, uc - w / 2, uc + w / 2, yb + h * 0.25 - bar / 2, yb + h * 0.25 + bar / 2, z0, z1, fk, skip=FRONT)
        stone = K["stone"]
        b.m.box(f, uc - w / 2 - 0.0045, uc + w / 2 + 0.0045, yb - 0.0055, yb, 0, 0.007, stone, skip=())
        b.m.box(f, uc - w / 2 - 0.0035, uc + w / 2 + 0.0035, yb + h, yb + h + 0.0065, 0, 0.0035, stone, skip=("j0",))
    else:
        # Timber casement: a surround that stands proud of the plaster, and a sill board.
        t = K["timber"]
        b.d.box(f, uc - w / 2 - 0.004, uc - w / 2, yb - 0.004, yb + h + 0.005, 0, 0.0045, t, skip=("j0",))
        b.d.box(f, uc + w / 2, uc + w / 2 + 0.004, yb - 0.004, yb + h + 0.005, 0, 0.0045, t, skip=("j0",))
        b.d.box(f, uc - w / 2 - 0.004, uc + w / 2 + 0.004, yb + h, yb + h + 0.005, 0, 0.0045, t, skip=("j0",))
        b.d.box(f, uc - w / 2 - 0.005, uc + w / 2 + 0.005, yb - 0.006, yb - 0.001, 0, 0.0075, t, skip=())


def door(b: Building, f: Frame, uc, w=0.02, h=0.04, style="brick", canopy=True, wall_kind="brick", y0=0.012):
    """A door in a reveal with its threshold at y0 (the plinth top): leaf, surround, steps, and a canopy over brick houses."""
    K = KINDS
    reveal = 0.008
    top = y0 + h
    if b.far:
        face = f.pt
        pad = 0.004
        b.m.poly([face(uc - w / 2 - pad, y0, 0.0004), face(uc + w / 2 + pad, y0, 0.0004), face(uc + w / 2 + pad, top + pad, 0.0004),
                  face(uc - w / 2 - pad, top + pad, 0.0004)], K["stone" if style == "brick" else "timber"], face(uc, y0, -1))
        b.m.poly([face(uc - w / 2, y0, 0.0008), face(uc + w / 2, y0, 0.0008), face(uc + w / 2, top, 0.0008), face(uc - w / 2, top, 0.0008)],
                 K["door"], face(uc, y0, -1))
        return
    b.cut.box(f, uc - w / 2, uc + w / 2, y0, top, -reveal, 0.03, K[wall_kind], skip=())
    b.m.box(f, uc - w / 2, uc + w / 2, y0, top, -reveal, -reveal + 0.003, K["door"], skip=("i0", "i1", "j0", "k0"))
    for lo, hi in ((0.012, 0.46), (0.54, 0.98)):
        b.m.box(f, uc - w / 2 + 0.003, uc + w / 2 - 0.003, y0 + h * lo if lo > 0.1 else y0 + 0.006, y0 + h * hi,
                -reveal + 0.003, -reveal + 0.0042, K["door"], skip=("j0", "k0"))
    stone = K["stone"]
    if style == "brick":
        b.m.box(f, uc - w / 2 - 0.004, uc - w / 2, y0, top + 0.006, 0, 0.004, stone, skip=("j0",))
        b.m.box(f, uc + w / 2, uc + w / 2 + 0.004, y0, top + 0.006, 0, 0.004, stone, skip=("j0",))
        b.m.box(f, uc - w / 2 - 0.004, uc + w / 2 + 0.004, top, top + 0.007, 0, 0.004, stone, skip=("j0",))
        if canopy:
            ytop = top + 0.019
            wing = w / 2 + 0.008
            c = {}
            for i, u in enumerate((uc - wing, uc + wing)):
                for j, (dd, yy) in enumerate(((0.0, ytop + 0.006), (0.021, ytop - 0.002))):
                    for k, thick in enumerate((0.0, 0.0035)):
                        c[(i, j, k)] = f.pt(u, yy - thick - 0.003, dd)
            b.m.hexa(c, K["slate"], skip=())
    else:
        t = K["timber"]
        b.d.box(f, uc - w / 2 - 0.0045, uc - w / 2, y0, top + 0.007, 0, 0.006, t, skip=("j0",))
        b.d.box(f, uc + w / 2, uc + w / 2 + 0.0045, y0, top + 0.007, 0, 0.006, t, skip=("j0",))
        b.d.box(f, uc - w / 2 - 0.0045, uc + w / 2 + 0.0045, top, top + 0.007, 0, 0.006, t, skip=("j0",))
    # Two steps down to the ground.
    b.m.box(f, uc - w / 2 - 0.006, uc + w / 2 + 0.006, -FOUNDATION, y0 - 0.004, 0.0, 0.017, stone, skip=("j0",))
    b.m.box(f, uc - w / 2 - 0.009, uc + w / 2 + 0.009, -FOUNDATION, y0 - 0.0085, 0.017, 0.026, stone, skip=("j0",))


def foundation(b: Building, W, D, ring=0.005):
    h = 0.012
    k = KINDS["stone"]
    b.m.box(WORLD, -W / 2 - ring, W / 2 + ring, -FOUNDATION, h, -D / 2 - ring, D / 2 + ring, k, skip=("j0",))
    if b.far:
        return
    # Dressed courses: a darker band lower and a thin cap on the plinth.
    b.m.box(WORLD, -W / 2 - ring - 0.0015, W / 2 + ring + 0.0015, h - 0.0025, h + 0.0015, -D / 2 - ring - 0.0015, D / 2 + ring + 0.0015, k, skip=("j0",))


def gable_roof(b: Building, W, D, y0, R, ov, ovx, t, kind, end_kind, fascia="board", x0=None, x1=None, drop=0.008):
    """A gable roof over a W x D body whose walls end at y0: the ridge R above y0, running along X; eaves overhang by
    ov (and the gable ends by ovx) with a fascia t thick. Returns the ridge height and the roof surface function."""
    a = D / 2 + ov
    tip = y0 - drop
    outline = [(-a, tip), (0.0, y0 + R), (a, tip), (a, tip - t), (-a, tip - t)]
    xa = -W / 2 - ovx if x0 is None else x0
    xb = W / 2 + ovx if x1 is None else x1
    sides = [KINDS[kind], KINDS[kind], KINDS[fascia], KINDS["board"], KINDS[fascia]]
    b.m.prism(outline, xa, xb, (sides, KINDS[end_kind]), ((xa + xb) / 2, y0, 0.0))
    return tip


def ridge_cap(b: Building, x0, x1, ytop, kind, w=0.008, h=0.005):
    b.m.box(WORLD, x0, x1, ytop - 0.002, ytop + h, -w / 2, w / 2, KINDS[kind], skip=("j0",))


def hip_roof(b: Building, W, D, y0, R, ov, t, kind, drop=0.008):
    ax, az = W / 2 + ov, D / 2 + ov
    tip = y0 - drop
    r = ax - az
    top = y0 + R
    K = KINDS
    inside = (0, y0, 0)
    b.m.poly([(-ax, tip, az), (ax, tip, az), (r, top, 0), (-r, top, 0)], K[kind], inside)
    b.m.poly([(ax, tip, -az), (-ax, tip, -az), (-r, top, 0), (r, top, 0)], K[kind], inside)
    b.m.poly([(ax, tip, az), (ax, tip, -az), (r, top, 0)], K[kind], inside)
    b.m.poly([(-ax, tip, -az), (-ax, tip, az), (-r, top, 0)], K[kind], inside)
    corners = [(-ax, az), (ax, az), (ax, -az), (-ax, -az)]
    for i in range(4):
        (x0, z0), (x1, z1) = corners[i], corners[(i + 1) % 4]
        b.m.poly([(x0, tip, z0), (x1, tip, z1), (x1, tip - t, z1), (x0, tip - t, z0)], K["board"], inside)
    b.m.poly([(x, tip - t, z) for x, z in corners], K["board"], inside)
    ridge_cap(b, -r - 0.004, r + 0.004, top, kind)
    # Hip rolls: thin ridge caps down each hip.
    return tip, r


def chimney(b: Building, x, z, y_base, y_top, brick="brick", w=0.02, d=0.016):
    K = KINDS
    if b.far:
        b.m.box(WORLD, x - w / 2, x + w / 2, y_base, y_top + 0.004, z - d / 2, z + d / 2, K[brick], skip=("j0",))
        return
    b.m.box(WORLD, x - w / 2, x + w / 2, y_base, y_top, z - d / 2, z + d / 2, K[brick], skip=("j0",))
    b.m.box(WORLD, x - w / 2 - 0.003, x + w / 2 + 0.003, y_top - 0.002, y_top + 0.004, z - d / 2 - 0.003, z + d / 2 + 0.003, K["stone"], skip=("j0",))
    for s in (-1, 1):
        b.m.cylinder(x + s * w * 0.22, z, 0.0042, 0.0034, y_top + 0.004, y_top + 0.016, K["pot"], sides=8)


def house(floors, hip, end=None, terrace=False, W=0.14, D=0.11, far=False):
    """A brick house: sash windows, a door with a canopy, stone plinth, slate roof and chimney."""
    b = Building(far)
    ST = STOREY_VICT
    H = floors * ST
    K = KINDS
    b.wall.box(WORLD, -W / 2, W / 2, 0, H, -D / 2, D / 2, K["brick"], skip=("j0",))
    foundation(b, W, D)
    front, back = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    for k in range(floors):
        yb = k * ST + 0.0175
        if terrace:
            cols = [-W * 0.25, W * 0.25]
            for u in cols:
                if k > 0 or u > 0:
                    window(b, front, u, yb)
                window(b, back, u, yb)
            if k == 0:
                door(b, front, -W * 0.25)
            if end:
                s = sideR if end == "R" else sideL
                for u in (-0.027, 0.027):
                    window(b, s, u, yb)
        else:
            for u in (-W * 0.29, W * 0.29):
                if k > 0 or abs(u) > 0:
                    window(b, front, u, yb)
            if k > 0:
                window(b, front, 0.0, yb)
            for u in (-W * 0.29, 0.0, W * 0.29):
                window(b, back, u, yb)
            for u in (-0.027, 0.027):
                window(b, sideR, u, yb)
                window(b, sideL, u, yb)
    if not terrace:
        door(b, front, 0.0)
    # Roof.
    R = 0.052
    ov = 0.012
    if terrace:
        ovx = 0.004 if end else 0.0
        x0 = -W / 2 - (ovx if end == "L" else 0.0)
        x1 = W / 2 + (ovx if end == "R" else 0.0)
        tip = gable_roof(b, W, D, H, R, ov, 0.0, 0.0045, "slate", "brick", x0=x0, x1=x1)
        ridge_cap(b, x0, x1, H + R, "slate")
        chimney(b, -0.0, 0.0, H + R * 0.45, H + R + 0.026, w=0.026)
    elif hip:
        hip_roof(b, W, D, H, R, ov, 0.0045, "slate")
        chimney(b, 0.0, 0.0, H + R * 0.4, H + R + 0.026, w=0.026)
    else:
        gable_roof(b, W, D, H, R, ov, 0.006, 0.0045, "slate", "brick")
        ridge_cap(b, -W / 2 - 0.006, W / 2 + 0.006, H + R, "slate")
        chimney(b, 0.04, 0.0, H + R * 0.4, H + R + 0.026, w=0.026)
    return b


def timber_house(floors, W=0.14, D=0.108, far=False):
    """Plaster and oak: a jettied upper floor over corbels, a steep tile roof, casements in timber surrounds."""
    b = Building(far)
    ST = STOREY_HUTS
    H = floors * ST
    K = KINDS
    jet = 0.013
    pl = K["plaster"]
    # Ground floor walls and the jettied floors above it.
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, pl, skip=("j0",))
    b.wall.box(WORLD, -W / 2 - 0.004, W / 2 + 0.004, ST, H, -D / 2 - jet, D / 2 + jet, pl, skip=("j0",))
    foundation(b, W, D)
    tk = K["timber"]
    front, back = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    jf, jb = Frame(0, D / 2 + jet, 0, 1), Frame(0, -D / 2 - jet, 0, -1)
    for f, frame_j in ((front, jf), (back, jb)):
        # Ground floor: window, door (front only), window; oak posts between them.
        cols = [-0.043, 0.0, 0.043]
        edges = [-W / 2, -0.0215, 0.0215, W / 2]
        for e in edges:
            b.d.box(f, e - 0.0035, e + 0.0035, 0, ST, 0, 0.0045, tk, skip=("j0",))
        b.d.box(f, -W / 2, W / 2, 0.012, 0.012 + 0.006, 0, 0.0045, tk, skip=("j0",))
        for u in (cols[0], cols[2]):
            window(b, f, u, 0.022, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
        if f is front:
            door(b, f, 0.0, w=0.021, h=0.04, style="timber", wall_kind="plaster")
        else:
            window(b, f, 0.0, 0.022, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
        # The jetty beam and corbels carrying the upper floor.
        b.d.box(f, -W / 2 - 0.004, W / 2 + 0.004, ST - 0.008, ST + 0.0, 0, jet + 0.002, tk, skip=("j0",))
        for e in edges:
            b.d.box(f, e - 0.0045, e + 0.0045, ST - 0.016, ST - 0.008, 0, jet - 0.001, tk, skip=("j0",))
        # Upper floors: posts, rails and a window bay either side of the middle.
        for k in range(1, floors):
            y0, y1 = k * ST, (k + 1) * ST
            ue = [-W / 2 - 0.004, -0.032, 0.0, 0.032, W / 2 + 0.004]
            for e in ue:
                b.d.box(frame_j, e - 0.0035, e + 0.0035, y0, y1, 0, 0.0045, tk, skip=("j0",))
            b.d.box(frame_j, -W / 2 - 0.004, W / 2 + 0.004, y1 - 0.006, y1, 0, 0.0045, tk, skip=("j0",))
            b.d.box(frame_j, -W / 2 - 0.004, W / 2 + 0.004, y0 + 0.008, y0 + 0.013, 0, 0.0045, tk, skip=("j0",))
            # Braces in the outer panels.
            b.d.brace(frame_j, (-W / 2 - 0.004 + 0.0035, y0 + 0.013), (-0.032 - 0.0035, y1 - 0.006), 0.0045, 0, 0.0045, tk)
            b.d.brace(frame_j, (W / 2 + 0.004 - 0.0035, y0 + 0.013), (0.032 + 0.0035, y1 - 0.006), 0.0045, 0, 0.0045, tk)
            for u in (-0.016, 0.016):
                window(b, frame_j, u, y0 + 0.016, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    # Sides: posts at the ends and a window on each floor (the upper floor stands 0.004 proud).
    for sx, f0 in ((1, sideR), (-1, sideL)):
        for k in range(floors):
            off = 0.0 if k == 0 else 0.004
            s = Frame(sx * (W / 2 + off), 0, sx, 0)
            half = D / 2 if k == 0 else D / 2 + jet
            y0 = k * ST
            window(b, s, 0.0, y0 + 0.022, w=0.018, h=0.026, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
            for e in (-half, half):
                b.d.box(s, e - 0.0035, e + 0.0035, y0, y0 + ST, 0, 0.0045, tk, skip=("j0",))
            b.d.box(s, -half, half, y0 + 0.008, y0 + 0.013, 0, 0.0045, tk, skip=("j0",))
    R = 0.092
    ov = 0.014
    gable_roof(b, W + 0.008, D + 2 * jet, H, R, ov, 0.012, 0.005, "tile", "plaster")
    ridge_cap(b, -W / 2 - 0.012, W / 2 + 0.012, H + R, "tile", w=0.011, h=0.007)
    # Gable end framing: collar beam, king post and braces on each end.
    for sx in (-1, 1):
        s = Frame(sx * (W / 2 + 0.012), 0, sx, 0)
        half = D / 2 + jet
        b.d.box(s, -half * 0.55, half * 0.55, H + R * 0.42, H + R * 0.42 + 0.005, 0, 0.004, tk, skip=("j0",))
        b.d.box(s, -0.0035, 0.0035, H + R * 0.42, H + R - 0.01, 0, 0.004, tk, skip=("j0",))
        b.d.box(s, -half - 0.002, half + 0.002, H - 0.004, H + 0.004, 0, 0.004, tk, skip=("j0",))
    chimney(b, 0.04, 0.0, H + R * 0.4, H + R + 0.026, brick="stone", w=0.024)
    return b


def hut(W=0.14, D=0.1, far=False):
    b = Building(far)
    ST = STOREY_HUTS
    K = KINDS
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, K["plaster"], skip=("j0",))
    foundation(b, W, D, ring=0.004)
    tk = K["timber"]
    front, back = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    door(b, front, -0.03, w=0.021, h=0.036, style="timber", wall_kind="plaster")
    window(b, front, 0.038, 0.02, w=0.017, h=0.022, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    window(b, back, 0.0, 0.02, w=0.017, h=0.022, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    window(b, sideR, 0.0, 0.02, w=0.017, h=0.022, reveal=0.006, style="casement", wall_kind="plaster", frame_kind="timber")
    # Corner posts and a wall plate, standing proud of the cob.
    for fr in (front, back):
        for e in (-W / 2, W / 2):
            b.d.box(fr, e - 0.004, e + 0.004, 0, ST, 0, 0.005, tk, skip=("j0",))
        b.d.box(fr, -W / 2, W / 2, ST - 0.007, ST, 0, 0.005, tk, skip=("j0",))
    b.d.box(front, 0.0 - 0.004 + 0.0, 0.004, 0, ST, 0, 0.005, tk, skip=("j0",))
    R = 0.056
    gable_roof(b, W, D, ST, R, 0.02, 0.016, 0.012, "thatch", "board", fascia="thatch", drop=0.014)
    ridge_cap(b, -W / 2 - 0.016, W / 2 + 0.016, ST + R + 0.0, "thatch", w=0.014, h=0.009)
    return b


def round_hut(r=0.05, far=False):
    b = Building(far)
    n = 9 if far else 16
    ST = STOREY_HUTS
    K = KINDS
    # Wattle walls as a cylinder with the door cut out; a stone ring under it.
    b.wall.cylinder(0, 0, r, r, 0, ST, K["plaster"], sides=n)
    b.m.cylinder(0, 0, r + 0.005, r + 0.005, -FOUNDATION, 0.012, K["stone"], sides=n)
    b.m.cylinder(0, 0, r + 0.0065, r + 0.0065, 0.009, 0.0135, K["stone"], sides=n, caps=True)
    front = Frame(0, r, 0, 1)
    tk = K["timber"]
    w, h = 0.021, 0.036
    if far:
        b.m.poly([front.pt(-w / 2, 0.012, 0.0006), front.pt(w / 2, 0.012, 0.0006), front.pt(w / 2, h, 0.0006), front.pt(-w / 2, h, 0.0006)], K["door"], front.pt(0, 0.02, -1))
    b.cut.box(front, -w / 2, w / 2, -0.02, h, -0.012, 0.03, K["plaster"], skip=())
    b.m.box(front, -w / 2, w / 2, 0.004, h, -0.011, -0.008, K["door"], skip=("i0", "i1", "j0", "k0"))
    b.d.box(front, -w / 2 - 0.0045, -w / 2, 0, h + 0.007, 0, 0.007, tk, skip=("j0",))
    b.d.box(front, w / 2, w / 2 + 0.0045, 0, h + 0.007, 0, 0.007, tk, skip=("j0",))
    b.d.box(front, -w / 2 - 0.0045, w / 2 + 0.0045, h, h + 0.007, 0, 0.007, tk, skip=("j0",))
    b.m.box(front, -w / 2 - 0.008, w / 2 + 0.008, -0.02, 0.005, 0.0, 0.02, K["stone"], skip=())
    b.m.box(front, -w / 2 - 0.01, w / 2 + 0.01, -0.02, 0.0015, 0.02, 0.03, K["stone"], skip=())
    # Thatch: a thick eave band under a cone, with a tied bundle at the top.
    ro = r + 0.022
    b.m.cylinder(0, 0, ro, ro, ST - 0.014, ST + 0.002, K["thatch"], sides=n, caps=False)
    b.m.poly([(math.cos(i * math.tau / n) * ro, ST - 0.014, math.sin(i * math.tau / n) * ro) for i in range(n)], K["board"], (0, ST, 0))
    b.m.cylinder(0, 0, ro, 0.012, ST + 0.002, ST + 0.062, K["thatch"], sides=n, caps=False)
    b.m.cylinder(0, 0, 0.012, 0.0, ST + 0.062, ST + 0.078, K["thatch"], sides=8, caps=False)
    return b


def church(far=False):
    b = Building(far)
    W, D = 0.16, 0.32
    H = 3 * STOREY_VICT
    K = KINDS
    nave_z0, nave_z1 = -0.096, 0.16
    tower = 0.096
    tz0, tz1 = -D / 2, -D / 2 + tower
    TH = H + 0.128
    b.wall.box(WORLD, -W / 2, W / 2, 0, H, nave_z0, nave_z1, K["stone"], skip=("j0",))
    b.wall.box(WORLD, -tower / 2, tower / 2, 0, TH, tz0, tz1, K["stone"], skip=("j0",))
    b.m.box(WORLD, -W / 2 - 0.005, W / 2 + 0.005, -FOUNDATION, 0.014, nave_z0 - 0.005 + 0.0, nave_z1 + 0.005, K["stone"], skip=("j0",))
    b.m.box(WORLD, -tower / 2 - 0.005, tower / 2 + 0.005, -FOUNDATION, 0.014, tz0 - 0.005, tz1 + 0.005, K["stone"], skip=("j0",))
    right, left = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    # Lancet windows (tall casements in stone surrounds) along the nave, buttresses between them.
    for fr, sgn in ((right, 1), (left, -1)):
        for z in (-0.06, 0.0, 0.06, 0.12):
            u = -z if sgn == 1 else z
            window(b, fr, u, 0.045, w=0.018, h=0.07, reveal=0.012, style="sash", wall_kind="stone")
        for z in (-0.096, -0.03, 0.03, 0.09, 0.16):
            u = -z if sgn == 1 else z
            b.d.box(fr, u - 0.005, u + 0.005, 0.0, H - 0.02, 0, 0.011, K["stone"], skip=("j0",))
            b.d.box(fr, u - 0.0045, u + 0.0045, H - 0.04, H - 0.02, 0, 0.007, K["stone"], skip=("j0",))
    front = Frame(0, tz0, 0, -1)
    door(b, front, 0.0, w=0.034, h=0.065, style="brick", canopy=False, wall_kind="stone")
    window(b, front, 0.0, 0.09, w=0.02, h=0.06, reveal=0.01, style="sash", wall_kind="stone")
    # Belfry: louvred openings on each face and a stone cornice.
    for fr in (Frame(0, tz0, 0, -1), Frame(0, tz1, 0, 1), Frame(tower / 2, (tz0 + tz1) / 2, 1, 0), Frame(-tower / 2, (tz0 + tz1) / 2, -1, 0)):
        window(b, fr, 0.0, H + 0.03, w=0.022, h=0.05, reveal=0.012, style="sash", wall_kind="stone")
        b.m.box(fr, -tower / 2 - 0.004, tower / 2 + 0.004, TH - 0.006, TH + 0.004, 0, 0.008, K["stone"], skip=("j0",))
    R = 0.085
    # Nave roof: the ridge runs along the nave (Z).
    a = W / 2 + 0.012
    tip = H - 0.01
    outline = [(-a, tip), (0.0, H + R), (a, tip), (a, tip - 0.005), (-a, tip - 0.005)]
    b.m.prism_z(outline, nave_z0 - 0.006, nave_z1 + 0.012, ([K["slate"], K["slate"], K["board"], K["board"], K["board"]], K["stone"]),
                (0.0, H, (nave_z0 + nave_z1) / 2))
    b.m.box(WORLD, -0.004, 0.004, H + R - 0.002, H + R + 0.005, nave_z0 - 0.006, nave_z1 + 0.012, K["slate"], skip=("j0",))
    # Spire.
    sw = tower * 0.56
    spire = H + 0.128
    sb = tower / 2 + 0.006
    top = spire + 0.26
    cz = (tz0 + tz1) / 2
    for i in range(4):
        a0 = math.pi / 4 + i * math.pi / 2
        a1 = a0 + math.pi / 2
        p0 = (math.cos(a0) * sb * math.sqrt(2), spire, cz + math.sin(a0) * sb * math.sqrt(2))
        p1 = (math.cos(a1) * sb * math.sqrt(2), spire, cz + math.sin(a1) * sb * math.sqrt(2))
        b.m.poly([p0, p1, (0, top, cz)], K["slate"], (0, spire, cz))
    b.m.poly([(math.cos(math.pi / 4 + i * math.pi / 2) * sb * math.sqrt(2), spire, cz + math.sin(math.pi / 4 + i * math.pi / 2) * sb * math.sqrt(2)) for i in range(4)], K["board"], (0, spire + 0.1, cz))
    return b


# The railway station (CityLayout.RailStation*): +X runs along the line, outward, to where the railroad's track comes
# in at ground level; the track lies RAIL_TRACK_Z off the lot's middle, the station building beside it on the +Z side.
RAIL_STATION = (0.34, 0.28)
RAIL_TRACK_Z = -0.05
RAIL_GAUGE = 0.029  # half the gauge: road.gdshader's rails at 0.24 of the railroad's 0.12 ribbon half width
PLATFORM_TOP = 0.024


def shifted(b: Building, dx, dz, build):
    """Runs build() (which models about the origin) and moves what it added by (dx, dz)."""
    meshes = {id(m): m for m in (b.m, b.wall, b.cut)}.values()
    before = [set(m.bm.verts) for m in meshes]
    build()
    for m, old in zip(meshes, before):
        new = [v for v in m.bm.verts if v not in old]
        bmesh.ops.translate(m.bm, vec=P(dx, 0, dz), verts=new)


def arch_points(zc, hs, ys, rise, n):
    """A segmental arch across Z, from z = zc - hs to zc + hs at height ys, rise above it at the crown."""
    return [(zc - hs * math.cos(math.pi * i / n), ys + rise * math.sin(math.pi * i / n)) for i in range(n + 1)]


def arch_band(b: Building, x0, x1, pts, t, kinds):
    """A shell along X over the arch's points, t thick (outward), each segment of the kind kinds(i)."""
    for i in range(len(pts) - 1):
        (za, ya), (zb, yb) = pts[i], pts[i + 1]
        nz, ny = -(yb - ya), zb - za
        n = math.hypot(nz, ny)
        nz, ny = nz / n * t, ny / n * t
        # Outward is up and away from the arch's middle.
        if ny < 0:
            nz, ny = -nz, -ny
        c = {}
        for i_, x in enumerate((x0, x1)):
            for j, (z, y) in enumerate(((za, ya), (zb, yb))):
                for k, off in enumerate((0.0, 1.0)):
                    c[(i_, j, k)] = (x, y + ny * off, z + nz * off)
        b.m.hexa(c, kinds(i), skip=())


def station_building(b: Building, W, D, H, ST):
    """The booking hall: two brick storeys with sash windows and stone bands, doors to the forecourt (-X), the street (+Z)
    and the platform (-Z), a hipped slate roof with chimneys, and a clock tower at its -X end. Modelled about the origin."""
    K = KINDS
    b.wall.box(WORLD, -W / 2, W / 2, 0, H, -D / 2, D / 2, K["brick"], skip=("j0",))
    b.m.box(WORLD, -W / 2 - 0.005, W / 2 + 0.005, -FOUNDATION, 0.012, -D / 2 - 0.005, D / 2 + 0.005, K["stone"], skip=("j0",))
    street, platform = Frame(0, D / 2, 0, 1), Frame(0, -D / 2, 0, -1)
    inner, outer = Frame(-W / 2, 0, -1, 0), Frame(W / 2, 0, 1, 0)
    bays = [-0.08, -0.04, 0.0, 0.04, 0.08]
    for u in bays:
        if u != 0.0:
            window(b, street, u, 0.026, w=0.02, h=0.034)
        window(b, street, u, ST + 0.02, w=0.018, h=0.03)
        if abs(u) != 0.04:
            window(b, platform, u, PLATFORM_TOP + 0.016, w=0.02, h=0.03)
        window(b, platform, u, ST + 0.02, w=0.018, h=0.03)
    door(b, street, 0.0, w=0.026, h=0.05)
    for u in (-0.04, 0.04):
        door(b, platform, u, w=0.022, h=0.042, canopy=False, y0=PLATFORM_TOP)
    door(b, inner, 0.012, w=0.03, h=0.054)
    window(b, inner, 0.012, ST + 0.02, w=0.02, h=0.03)
    for u in (-0.022, 0.022):
        window(b, outer, u, 0.026, w=0.018, h=0.032)
        window(b, outer, u, ST + 0.02, w=0.018, h=0.03)
    # A stone string course between the storeys and a cornice under the eaves.
    stone = K["stone"]
    for y0, y1, out in ((ST - 0.003, ST + 0.002, 0.0025), (H - 0.006, H, 0.004)):
        b.d.box(WORLD, -W / 2 - out, W / 2 + out, y0, y1, -D / 2 - out, D / 2 + out, stone, skip=())
    hip_roof(b, W, D, H, 0.04, 0.01, 0.0045, "slate")
    for x in (-0.03, 0.065):
        chimney(b, x, 0.0, H + 0.02, H + 0.052, w=0.022)
    # The clock tower: brick up through the roof, a stone belt, a clock face on each side, a slate pyramid and a finial.
    tx, tw, TH = -W / 2 + 0.03, 0.044, H + 0.085
    b.m.box(WORLD, tx - tw / 2, tx + tw / 2, H - 0.01, TH, -tw / 2, tw / 2, K["brick"], skip=("j0",))
    b.m.box(WORLD, tx - tw / 2 - 0.004, tx + tw / 2 + 0.004, TH - 0.006, TH, -tw / 2 - 0.004, tw / 2 + 0.004, stone, skip=())
    b.m.box(WORLD, tx - tw / 2 - 0.003, tx + tw / 2 + 0.003, H + 0.03, H + 0.034, -tw / 2 - 0.003, tw / 2 + 0.003, stone, skip=())
    clock_y = H + 0.058
    for fr in (Frame(tx, tw / 2, 0, 1), Frame(tx, -tw / 2, 0, -1), Frame(tx + tw / 2, 0, 1, 0), Frame(tx - tw / 2, 0, -1, 0)):
        ring = [(math.cos(i * math.tau / 12), math.sin(i * math.tau / 12)) for i in range(12)]
        b.m.poly([fr.pt(c * 0.016, clock_y + s_ * 0.016, 0.0012) for c, s_ in ring], K["stone"], fr.pt(0, clock_y, -1))
        b.m.poly([fr.pt(c * 0.013, clock_y + s_ * 0.013, 0.0022) for c, s_ in ring], K["trim"], fr.pt(0, clock_y, -1))
        b.d.box(fr, -0.0008, 0.0008, clock_y - 0.001, clock_y + 0.011, 0.0022, 0.0032, K["iron"], skip=())
        b.d.box(fr, -0.001, 0.008, clock_y - 0.0008, clock_y + 0.0008, 0.0022, 0.0032, K["iron"], skip=())
    cap = tw / 2 + 0.006
    top = TH + 0.05
    corners = [(tx - cap, -cap), (tx + cap, -cap), (tx + cap, cap), (tx - cap, cap)]
    for i in range(4):
        (xa, za), (xb, zb) = corners[i], corners[(i + 1) % 4]
        b.m.poly([(xa, TH, za), (xb, TH, zb), (tx, top, 0.0)], K["slate"], (tx, TH + 0.01, 0.0))
    b.m.poly([(x, TH, z) for x, z in corners], K["board"], (tx, TH + 0.01, 0.0))
    b.d.box(WORLD, tx - 0.0008, tx + 0.0008, top - 0.002, top + 0.014, -0.0008, 0.0008, K["iron"], skip=())


def rail_station(far=False):
    """A Victorian railway station at the end of the line: the track comes in from the +X end on its ballast, runs
    between two stone platforms under an arched iron-and-glass train shed and stops at buffer stops; a concourse and a
    stone forecourt at the -X end face the city's street, and the brick booking hall with its clock tower stands along
    the +Z platform."""
    b = Building(far)
    K = KINDS
    L, B = RAIL_STATION
    x0, x1 = -L / 2, L / 2
    z0, z1 = -B / 2, B / 2
    tz = RAIL_TRACK_Z
    ballast_hw = 0.047
    plat_a = (z0, tz - ballast_hw)
    plat_b = (tz + ballast_hw, 0.045)
    shed_x0, shed_x1 = -0.125, 0.105
    buffer_x = -0.122
    # The forecourt toward the city and the concourse at platform height behind it.
    b.m.box(WORLD, x0, shed_x0, -FOUNDATION, 0.012, z0, z1, K["stone"], skip=("j0",))
    b.m.box(WORLD, -0.15, shed_x0, -FOUNDATION, PLATFORM_TOP, z0, plat_b[1], K["stone"], skip=("j0",))
    # Platforms either side of the track, a pale coping along their edges.
    for za, zb, edge in ((plat_a[0], plat_a[1], plat_a[1]), (plat_b[0], plat_b[1], plat_b[0])):
        b.m.box(WORLD, shed_x0, 0.115, -FOUNDATION, PLATFORM_TOP, za, zb, K["stone"], skip=("j0",))
        b.d.box(WORLD, shed_x0, 0.115, PLATFORM_TOP, PLATFORM_TOP + 0.0008, edge - 0.003, edge + 0.003, K["trim"], skip=("j0",))
    # The ballast: between the platforms, then out to the end on the railroad bed's own sloping profile.
    b.m.box(WORLD, buffer_x - 0.004, 0.115, -FOUNDATION, 0.006, tz - ballast_hw, tz + ballast_hw, K["ballast"], skip=("j0",))
    outline = [(tz - 0.08, -FOUNDATION), (tz + 0.08, -FOUNDATION), (tz + 0.08, 0.0), (tz + 0.045, 0.006), (tz - 0.045, 0.006),
               (tz - 0.08, 0.0)]
    b.m.prism(outline, 0.115, x1, ([K["ballast"]] * len(outline), K["ballast"]), (x1 - 0.02, -0.01, tz))
    if not far:
        x = x1 - 0.008
        while x > buffer_x + 0.01:
            b.m.box(WORLD, x - 0.0045, x + 0.0045, 0.006, 0.0085, tz - 0.042, tz + 0.042, K["timber"], skip=("j0",))
            x -= 0.022
    for s in (-1, 1):
        z = tz + s * RAIL_GAUGE
        b.m.box(WORLD, buffer_x, x1, 0.0085, 0.0125, z - 0.0016, z + 0.0016, K["iron"], skip=("j0",))
    # Buffer stops: a timber beam across the track and two iron buffers facing the train.
    b.m.box(WORLD, buffer_x - 0.004, buffer_x + 0.004, 0.006, 0.024, tz - 0.036, tz + 0.036, K["timber"], skip=("j0",))
    if not far:
        for s in (-1, 1):
            z = tz + s * 0.022
            b.m.box(WORLD, buffer_x + 0.004, buffer_x + 0.011, 0.015, 0.02, z - 0.0035, z + 0.0035, K["iron"], skip=())
    # The booking hall along the +Z platform.
    W, D, ST = 0.215, z1 - plat_b[1], 0.064
    shifted(b, -0.155 + W / 2, plat_b[1] + D / 2, lambda: station_building(b, W, D, 2 * ST, ST))
    # The train shed: iron columns along the -Z platform, the arch springing from them and from the hall's wall; slated
    # haunches, a glazed middle, iron ribs, and a raised smoke vent along the crown.
    zc, hs, ys, rise = (z0 + 0.004 + plat_b[1]) / 2, (plat_b[1] - z0 - 0.004) / 2, 0.08, 0.055
    n = 6 if far else 12
    pts = arch_points(zc, hs, ys, rise, n)
    def shell_kind(i):
        return K["slate"] if i < n // 4 or i >= n - n // 4 else K["glass"]
    arch_band(b, shed_x0, shed_x1, pts, 0.002, shell_kind)
    if not far:
        x = shed_x0
        while x <= shed_x1 + 1e-6:
            arch_band(b, x - 0.002, x + 0.002, pts, 0.0035, lambda i: K["iron"])
            x += 0.046
        x = shed_x0 + 0.004
        while x <= shed_x1:
            b.m.cylinder(x, z0 + 0.006, 0.0024, 0.0018, PLATFORM_TOP, ys, K["iron"], sides=8)
            x += 0.046
        b.m.box(WORLD, shed_x0, shed_x1, ys - 0.006, ys + 0.001, z0 + 0.002, z0 + 0.01, K["iron"], skip=())
    crown = ys + rise
    b.m.box(WORLD, shed_x0 + 0.01, shed_x1 - 0.01, crown - 0.002, crown + 0.008, zc - 0.012, zc + 0.012, K["glass"], skip=("j0",))
    b.m.box(WORLD, shed_x0 + 0.006, shed_x1 - 0.006, crown + 0.008, crown + 0.011, zc - 0.016, zc + 0.016, K["slate"], skip=())
    if not far:
        # A signal post beside the line where it comes in.
        sz = tz - 0.07
        b.m.box(WORLD, 0.148, 0.152, 0.0, 0.085, sz - 0.002, sz + 0.002, K["iron"], skip=("j0",))
        b.m.box(WORLD, 0.144, 0.156, 0.0, 0.006, sz - 0.006, sz + 0.006, K["stone"], skip=("j0",))
        b.m.box(WORLD, 0.149, 0.152, 0.07, 0.077, sz - 0.002, sz + 0.03, K["trim"], skip=())
    return b


def terrace_models():
    out = {}
    for floors in (2, 3, 4):
        out[f"terrace_mid_{floors}"] = lambda f=floors, far=False: house(f, False, None, True, W=0.11, D=0.115, far=far)
        out[f"terrace_endL_{floors}"] = lambda f=floors, far=False: house(f, False, "L", True, W=0.11, D=0.115, far=far)
        out[f"terrace_endR_{floors}"] = lambda f=floors, far=False: house(f, False, "R", True, W=0.11, D=0.115, far=far)
    return out


def models():
    m = {}
    for f in (2, 3):
        m[f"house_gable_{f}"] = lambda f=f, far=False: house(f, False, far=far)
        m[f"house_hip_{f}"] = lambda f=f, far=False: house(f, True, far=far)
        m[f"timber_{f}"] = lambda f=f, far=False: timber_house(f, far=far)
    m.update(terrace_models())
    m["hut"] = hut
    m["round_hut"] = round_hut
    m["church"] = church
    m["rail_station"] = rail_station
    # The far shell of each: the same call, with far=True.
    for name, make in list(m.items()):
        m[name + "_far"] = lambda make=make: make(far=True)
    return m


KIND_COLOURS = {"plaster": (0.85, 0.75, 0.55), "brick": (0.6, 0.27, 0.18), "stone": (0.62, 0.6, 0.55), "timber": (0.25, 0.16, 0.1),
                "glass": (0.08, 0.1, 0.14), "thatch": (0.72, 0.58, 0.28), "tile": (0.7, 0.32, 0.16), "slate": (0.3, 0.32, 0.38),
                "door": (0.15, 0.25, 0.2), "board": (0.4, 0.32, 0.25), "pot": (0.7, 0.35, 0.2), "trim": (0.9, 0.88, 0.8),
                "iron": (0.1, 0.11, 0.12), "ballast": (0.4, 0.37, 0.33)}


if __name__ == "__main__":
    main(models(), KINDS, KIND_COLOURS, DEFAULT_OUT)
