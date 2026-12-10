"""Model the modern city's towers and blocks in Blender and write them as one GLB, src/Ariel.Godot/models/city_modern.glb.

    blender -b --factory-startup -P tools/art/city_towers.py -- [--out FILE] [--only NAME ...] [--preview DIR]

The reference sheet is tools/art/sources/city/modern_reference.png. Every style is a kit of storey-high pieces that
CityRenderer stacks to a building's height (TowerStack in Ariel.Client.Core), so windows keep their size on a tower of
any height:

    {style}_base        the lobby: one storey, with a foundation skirt reaching FOUNDATION below it for slopes
    {style}_floor{k}    one storey of shaft section k (0 is the widest; each later one is narrower)
    {style}_step{k}     the ledge on top of section k - 1 where section k steps back from it
    {style}_crown{k}    the roof of section k: parapet, setbacks, plant, mast or spire

each with a `_far` shell for distant views. Towers: `glass` (curtain wall between aluminium mullions, setback crown and
a mast), `deco` (limestone piers, wedding-cake setbacks to a spire), `ribbon` (white floor bands and glass ribbons, a
plant penthouse). Blocks: `apartment` (rendered walls, recessed balconies, a shopfront), `brick` (deep-set windows, a
stone ground floor and cornice, a water tank), `office` (white ribbon office with an entrance canopy).

Every piece stands on y = 0 with +X the lot's width and +Z its depth and front, centred on the lot; towers are TOWER
wide and deep at section 0, blocks BLOCK. ST is CityLayout.StoreyHeight(Modern). Faces carry a surface kind in the UV
(KINDS below mirrors city_tower.gdshader); there are no materials or textures.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_kit import WORLD, Building, Frame, main  # noqa: E402
from trees import solid  # noqa: E402
from trees.shapes import FIR_SHAPE, OAK_SHAPE  # noqa: E402

KINDS = {"concrete": 0, "brick": 1, "stone": 2, "render": 3, "window": 4, "curtain": 5, "metal": 6, "roof": 7,
         "steel": 8, "wood": 9, "beacon": 10, "shop": 11, "cladding": 12, "garden": 13, "foliage": 14, "pad": 15}
K = KINDS
ST = 0.048  # CityLayout.StoreyHeight(Modern): BuildingScale 1.6 times 0.03
FOUNDATION = 0.08
TOWER = 0.15
BLOCK = (0.17, 0.145)
SLAB = (0.22, 0.12)
DEFAULT_OUT = Path("src/Ariel.Godot/models/city_modern.glb")
# Shaft section widths, as fractions of section 0, per tower style.
SECTIONS = {"glass": (1.0, 0.8, 0.62), "deco": (1.0, 0.78, 0.58), "ribbon": (1.0,), "round": (1.0, 0.8),
            "triangle": (1.0, 0.76)}
FACE_ONLY = ("j0", "j1", "k0")  # a fin on a wall: its top and bottom are hidden by the storeys above and below


def sides(W, D):
    """The four faces of a W x D body centred on the origin: (frame, length along it)."""
    return [(Frame(0, D / 2, 0, 1), W), (Frame(0, -D / 2, 0, -1), W), (Frame(W / 2, 0, 1, 0), D), (Frame(-W / 2, 0, -1, 0), D)]


def bays(L, pitch):
    """Centres of the equal bays across a face of length L, about pitch wide, and the bay width."""
    n = max(1, round(L / pitch))
    return [-L / 2 + (i + 0.5) * L / n for i in range(n)], L / n


def joints(L, pitch):
    """The lines between the bays of a face: where mullions and piers stand."""
    n = max(1, round(L / pitch))
    return [-L / 2 + i * L / n for i in range(1, n)]


def slab(b, W, D, y0, y1, kind, grow=0.0):
    b.m.box(WORLD, -W / 2 - grow, W / 2 + grow, y0, y1, -D / 2 - grow, D / 2 + grow, kind, skip=("j0",))


def parapet(b, W, D, y0, h, t, kind):
    """A low wall round the edge of a flat roof, t thick."""
    b.m.box(WORLD, -W / 2, W / 2, y0, y0 + h, D / 2 - t, D / 2, kind, skip=("j0",))
    b.m.box(WORLD, -W / 2, W / 2, y0, y0 + h, -D / 2, -D / 2 + t, kind, skip=("j0",))
    b.m.box(WORLD, W / 2 - t, W / 2, y0, y0 + h, -D / 2 + t, D / 2 - t, kind, skip=("j0",))
    b.m.box(WORLD, -W / 2, -W / 2 + t, y0, y0 + h, -D / 2 + t, D / 2 - t, kind, skip=("j0",))


def roof(b, W, D, y0, kind="roof", edge="metal", h=0.006, t=0.003):
    """A gravel roof at y0 with a parapet round it."""
    slab(b, W, D, y0 - 0.002, y0, K[kind])
    parapet(b, W, D, y0, h, t, K[edge])


def plant(b, x, z, w, d, h, y0, kind="metal"):
    """A rooftop box: plant room, air handler or lift overrun."""
    b.m.box(WORLD, x - w / 2, x + w / 2, y0, y0 + h, z - d / 2, z + d / 2, K[kind], skip=("j0",))
    b.d.box(WORLD, x - w / 2 - 0.001, x + w / 2 + 0.001, y0 + h, y0 + h + 0.0015, z - d / 2 - 0.001, z + d / 2 + 0.001, K["steel"], skip=())


def foundation(b, W, D, kind, top=0.004, grow=0.003):
    b.m.box(WORLD, -W / 2 - grow, W / 2 + grow, -FOUNDATION, top, -D / 2 - grow, D / 2 + grow, K[kind], skip=("j0",))


def opening(b, f, u, y, w, h, reveal, wall_kind, glass="window", sill=None):
    """A window cut into a solid wall with the glass set back in it; on the far shell, a flat pane on the wall."""
    if b.far:
        b.m.poly([f.pt(u - w / 2, y, 0.0008), f.pt(u + w / 2, y, 0.0008), f.pt(u + w / 2, y + h, 0.0008),
                  f.pt(u - w / 2, y + h, 0.0008)], K[glass], f.pt(u, y + h / 2, -1))
        return
    b.cut.box(f, u - w / 2, u + w / 2, y, y + h, -reveal, 0.03, K[wall_kind], skip=())
    b.m.box(f, u - w / 2, u + w / 2, y, y + h, -reveal, -reveal + 0.001, K[glass], skip=("i0", "i1", "j0", "j1", "k0"))
    # A mullion down the middle of the pane.
    b.d.box(f, u - 0.0007, u + 0.0007, y, y + h, -reveal + 0.001, -reveal + 0.0025, K["metal"], skip=FACE_ONLY)
    if sill:
        b.d.box(f, u - w / 2 - 0.002, u + w / 2 + 0.002, y - 0.003, y, 0, 0.004, K[sill], skip=())


def corners(b, W, D, s, y0, y1, kind, skip=("j0", "j1")):
    """Square posts s across at the four corners of a W x D body."""
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * W / 2, sx * (W / 2 - s)))
            z0, z1 = sorted((sz * D / 2, sz * (D / 2 - s)))
            b.m.box(WORLD, x0, x1, y0, y1, z0, z1, kind, skip=skip)


# Glass tower ------------------------------------------------------------------------------------------------------------


def glass_floor(W, far=False):
    """Curtain glass between thin mullions, a spandrel band at the floor line and aluminium corner posts."""
    b = Building(far)
    r = 0.0025
    b.m.box(WORLD, -W / 2 + r, W / 2 - r, 0, ST, -W / 2 + r, W / 2 - r, K["curtain"], skip=("j0", "j1"))
    slab(b, W - 0.0016, W - 0.0016, 0, 0.0065, K["metal"])
    corners(b, W, W, 0.005, 0.0065, ST, K["metal"])
    for f, L in sides(W, W):
        for u in joints(L - 0.01, 0.0125):
            b.d.box(f, u - 0.0008, u + 0.0008, 0.0065, ST, -r, -0.0002, K["metal"], skip=FACE_ONLY)
    return b


def glass_base(far=False):
    """A double-height glass lobby behind square columns, on a granite plinth, with a canopy over the door."""
    b = Building(far)
    W = TOWER
    foundation(b, W, W, "stone")
    b.m.box(WORLD, -W / 2 + 0.008, W / 2 - 0.008, 0, ST, -W / 2 + 0.008, W / 2 - 0.008, K["shop"], skip=("j0", "j1"))
    b.m.box(WORLD, -W / 2, W / 2, ST - 0.008, ST, -W / 2, W / 2, K["stone"], skip=("j0", "j1"))
    corners(b, W, W, 0.012, 0.004, ST - 0.008, K["stone"])
    for f, L in sides(W, W):
        for u in joints(L, 0.036):
            b.m.box(f, u - 0.003, u + 0.003, 0.004, ST - 0.008, -0.008, 0, K["stone"], skip=FACE_ONLY)
    front = Frame(0, W / 2, 0, 1)
    b.d.box(front, -0.024, 0.024, 0.03, 0.034, 0, 0.016, K["metal"], skip=())
    return b


def glass_step(k, far=False):
    """The roof of the section below where the tower steps back: gravel behind an aluminium parapet."""
    b = Building(far)
    Wb = TOWER * SECTIONS["glass"][k - 1]
    roof(b, Wb, Wb, 0.002)
    return b


def glass_crown(k, far=False):
    """Two glass setbacks under a coping, a plant room and a mast with a red beacon."""
    b = Building(far)
    W = TOWER * SECTIONS["glass"][k]
    y = 0.0
    for frac, h in ((0.86, 0.024), (0.7, 0.02)):
        Wt = W * frac
        slab(b, Wt + 0.004, Wt + 0.004, y, y + 0.004, K["metal"])
        b.m.box(WORLD, -Wt / 2, Wt / 2, y + 0.004, y + h, -Wt / 2, Wt / 2, K["curtain"], skip=("j0",))
        corners(b, Wt + 0.001, Wt + 0.001, 0.004, y + 0.004, y + h, K["metal"])
        y += h
    roof(b, W * 0.7, W * 0.7, y + 0.002, edge="metal")
    plant(b, 0, 0, W * 0.3, W * 0.3, 0.012, y + 0.002, "concrete")
    top = y + 0.014
    b.m.cylinder(0, 0, 0.0028, 0.0012, top, top + 0.075, K["steel"], sides=6)
    b.m.cylinder(0, 0, 0.0018, 0.0012, top + 0.075, top + 0.081, K["beacon"], sides=6)
    return b


# Art-deco tower ---------------------------------------------------------------------------------------------------------


def deco_floor(W, far=False):
    """Limestone piers running up the face between recessed window columns, dark bronze spandrels at the floor line."""
    b = Building(far)
    r = 0.004
    b.m.box(WORLD, -W / 2 + r, W / 2 - r, 0, ST, -W / 2 + r, W / 2 - r, K["window"], skip=("j0", "j1"))
    b.m.box(WORLD, -W / 2 + r - 0.0012, W / 2 - r + 0.0012, 0, 0.015, -W / 2 + r - 0.0012, W / 2 - r + 0.0012, K["metal"], skip=("j0", "j1"))
    corners(b, W, W, 0.013, 0, ST, K["cladding"])
    for f, L in sides(W, W):
        for u in joints(L - 0.026, 0.019):
            b.m.box(f, u - 0.003, u + 0.003, 0, ST, -r, 0, K["cladding"], skip=FACE_ONLY)
    return b


def deco_base(far=False):
    """A limestone podium: tall windows, a deep entrance with bronze doors, a moulded band on top."""
    b = Building(far)
    W = TOWER
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -W / 2, W / 2, K["cladding"], skip=())
    foundation(b, W, W, "stone", grow=0.004)
    b.m.box(WORLD, -W / 2 - 0.003, W / 2 + 0.003, ST - 0.006, ST, -W / 2 - 0.003, W / 2 + 0.003, K["cladding"], skip=("j1",))
    for i, (f, L) in enumerate(sides(W, W)):
        us, _ = bays(L - 0.03, 0.03)
        for u in us:
            if i == 0 and abs(u) < 0.02:
                continue
            opening(b, f, u, 0.008, 0.016, 0.032, 0.006, "cladding", glass="shop")
    front = Frame(0, W / 2, 0, 1)
    opening(b, front, 0, 0.004, 0.032, 0.038, 0.012, "cladding", glass="metal")
    b.d.box(front, -0.024, 0.024, 0.04, 0.044, 0, 0.004, K["cladding"], skip=())
    return b


def deco_step(k, far=False):
    """The setback: a stone ledge with stepped pinnacles at the corners."""
    b = Building(far)
    Wb = TOWER * SECTIONS["deco"][k - 1]
    slab(b, Wb, Wb, -0.002, 0.004, K["cladding"])
    for h, s in ((0.022, 0.016), (0.03, 0.009)):
        corners(b, Wb, Wb, s, 0.004, 0.004 + h, K["cladding"], skip=("j0",))
    return b


def deco_crown(k, far=False):
    """Wedding-cake tiers of limestone with piers, up to a steel spire."""
    b = Building(far)
    W = TOWER * SECTIONS["deco"][k]
    y = 0.0
    for frac, h in ((0.86, 0.03), (0.66, 0.026), (0.46, 0.022)):
        Wt = W * frac
        slab(b, Wt + 0.006, Wt + 0.006, y, y + 0.004, K["cladding"])
        b.m.box(WORLD, -Wt / 2 + 0.003, Wt / 2 - 0.003, y + 0.004, y + h, -Wt / 2 + 0.003, Wt / 2 - 0.003, K["window"], skip=("j0",))
        corners(b, Wt, Wt, 0.008, y + 0.004, y + h + 0.004, K["cladding"], skip=("j0",))
        for f, L in sides(Wt, Wt):
            for u in joints(L - 0.016, 0.016):
                b.d.box(f, u - 0.0025, u + 0.0025, y + 0.004, y + h, -0.003, 0, K["cladding"], skip=("j0", "k0"))
        y += h
    slab(b, W * 0.46 - 0.002, W * 0.46 - 0.002, y, y + 0.004, K["cladding"])
    y += 0.004
    b.m.cylinder(0, 0, W * 0.13, W * 0.09, y, y + 0.02, K["cladding"], sides=8)
    b.m.cylinder(0, 0, W * 0.09, 0.0, y + 0.02, y + 0.1, K["steel"], sides=8)
    return b


# Ribbon tower -----------------------------------------------------------------------------------------------------------


def ribbon_floor(W, D=None, far=False, band=0.018, pitch=0.016, kind="concrete"):
    """A white floor band proud of a continuous ribbon of glass with thin mullions."""
    D = D or W
    b = Building(far)
    r = 0.004
    b.m.box(WORLD, -W / 2 + r, W / 2 - r, band, ST, -D / 2 + r, D / 2 - r, K["window"], skip=("j0", "j1"))
    slab(b, W, D, 0, band, K[kind])
    for f, L in sides(W, D):
        for u in joints(L - 0.006, pitch):
            b.d.box(f, u - 0.0007, u + 0.0007, band, ST, -r, -r + 0.0018, K["metal"], skip=FACE_ONLY)
    return b


def pilotis_base(W, D, kind="concrete", far=False, canopy=True):
    """A glass lobby set back behind a row of columns, on a plinth."""
    b = Building(far)
    foundation(b, W, D, kind)
    r = 0.012
    b.m.box(WORLD, -W / 2 + r, W / 2 - r, 0, ST, -D / 2 + r, D / 2 - r, K["shop"], skip=("j0", "j1"))
    b.m.box(WORLD, -W / 2, W / 2, ST - 0.006, ST, -D / 2, D / 2, K[kind], skip=("j0", "j1"))
    corners(b, W, D, 0.008, 0.004, ST - 0.006, K[kind])
    for f, L in sides(W, D):
        for u in joints(L, 0.034):
            b.m.box(f, u - 0.0035, u + 0.0035, 0.004, ST - 0.006, -r, -0.002, K[kind], skip=FACE_ONLY)
    if canopy:
        front = Frame(0, D / 2, 0, 1)
        b.m.box(front, -0.026, 0.026, 0.028, 0.033, 0, 0.018, K[kind], skip=())
        for u in (-0.022, 0.022):
            b.d.box(front, u - 0.0012, u + 0.0012, 0.004, 0.028, 0.014, 0.0164, K["steel"], skip=("j0", "j1"))
    return b


def ribbon_crown(far=False):
    b = Building(far)
    W = TOWER
    roof(b, W, W, 0.002, edge="concrete", h=0.007)
    plant(b, -0.012, -0.008, W * 0.5, W * 0.42, 0.026, 0.002, "concrete")
    plant(b, 0.04, 0.035, 0.024, 0.02, 0.012, 0.002)
    plant(b, -0.045, 0.04, 0.018, 0.018, 0.01, 0.002)
    return b


# Blocks -----------------------------------------------------------------------------------------------------------------


def loggia(b, f, u, w, kind):
    """A balcony recessed into the wall a full storey high: a glass door at the back and a railing panel at the front."""
    if b.far:
        b.m.poly([f.pt(u - w / 2, 0.006, 0.0008), f.pt(u + w / 2, 0.006, 0.0008), f.pt(u + w / 2, ST - 0.006, 0.0008),
                  f.pt(u - w / 2, ST - 0.006, 0.0008)], K["window"], f.pt(u, 0.02, -1))
        b.m.poly([f.pt(u - w / 2, 0.006, 0.0012), f.pt(u + w / 2, 0.006, 0.0012), f.pt(u + w / 2, 0.02, 0.0012),
                  f.pt(u - w / 2, 0.02, 0.0012)], K["metal"], f.pt(u, 0.02, -1))
        return
    depth = 0.013
    b.cut.box(f, u - w / 2, u + w / 2, 0.005, ST - 0.006, -depth, 0.03, K[kind], skip=())
    b.m.box(f, u - w * 0.32, u + w * 0.32, 0.005, ST - 0.012, -depth, -depth + 0.001, K["window"], skip=("i0", "i1", "j0", "j1", "k0"))
    b.m.box(f, u - w / 2, u + w / 2, 0.005, 0.019, -0.0018, -0.0004, K["metal"], skip=("j0", "k0"))
    b.d.box(f, u - w / 2, u + w / 2, 0.019, 0.021, -0.0022, 0.0, K["steel"], skip=("j0",))


def apartment_floor(far=False):
    """Rendered walls with windows; the long faces alternate windows and recessed balconies."""
    W, D = BLOCK
    b = Building(far)
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, K["render"], skip=("j0", "j1") if far else ())
    slab(b, W + 0.002, D + 0.002, 0, 0.005, K["concrete"])
    for i, (f, L) in enumerate(sides(W, D)):
        us, bw = bays(L, 0.034)
        for j, u in enumerate(us):
            if i < 2 and j % 2 == 1:
                loggia(b, f, u, bw * 0.92, "render")
            else:
                opening(b, f, u, 0.016, 0.016, 0.024, 0.005, "render", sill="concrete")
    return b


def apartment_base(far=False):
    """Shopfronts under a canopy along the front; windows on the other sides."""
    W, D = BLOCK
    b = Building(far)
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, K["render"], skip=("j0", "j1") if far else ())
    foundation(b, W, D, "concrete")
    sides_ = sides(W, D)
    front = sides_[0][0]
    for u in (-0.05, 0.0, 0.05):
        opening(b, front, u, 0.005, 0.042, 0.03, 0.007, "render", glass="shop")
    b.m.box(front, -W / 2 + 0.006, W / 2 - 0.006, 0.036, 0.04, 0, 0.012, K["metal"], skip=())
    for f, L in sides_[1:]:
        us, _ = bays(L, 0.034)
        for u in us:
            opening(b, f, u, 0.016, 0.016, 0.024, 0.005, "render", sill="concrete")
    return b


def apartment_crown(far=False):
    W, D = BLOCK
    b = Building(far)
    roof(b, W, D, 0.002, edge="render", h=0.009, t=0.004)
    plant(b, -0.03, -0.01, 0.04, 0.032, 0.02, 0.002, "render")
    plant(b, 0.04, 0.02, 0.022, 0.018, 0.01, 0.002)
    plant(b, 0.045, -0.03, 0.016, 0.016, 0.008, 0.002)
    return b


def brick_floor(far=False):
    """Red brick with deep-set windows on stone sills."""
    W, D = BLOCK
    b = Building(far)
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, K["brick"], skip=("j0", "j1") if far else ())
    corners(b, W + 0.003, D + 0.003, 0.008, 0, ST, K["brick"])
    for f, L in sides(W, D):
        us, _ = bays(L - 0.016, 0.024)
        for u in us:
            opening(b, f, u, 0.011, 0.013, 0.028, 0.007, "brick", sill="stone")
            b.d.box(f, u - 0.0085, u + 0.0085, 0.039, 0.043, 0, 0.0025, K["stone"], skip=("j0",))
    return b


def brick_base(far=False):
    """A stone ground floor with tall shop windows and a door, under a moulded band."""
    W, D = BLOCK
    b = Building(far)
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -D / 2, D / 2, K["stone"], skip=("j0", "j1") if far else ())
    foundation(b, W, D, "stone", grow=0.003)
    b.m.box(WORLD, -W / 2 - 0.004, W / 2 + 0.004, ST - 0.007, ST, -D / 2 - 0.004, D / 2 + 0.004, K["stone"], skip=("j1",))
    for i, (f, L) in enumerate(sides(W, D)):
        us, _ = bays(L - 0.016, 0.034)
        for u in us:
            door = i == 0 and abs(u) < 0.017
            opening(b, f, u, 0.005 if door else 0.008, 0.02, 0.032 if door else 0.03, 0.008, "stone",
                    glass="metal" if door else "shop")
    return b


def brick_crown(far=False):
    """A projecting stone cornice, a brick parapet, and a timber water tank on a steel stand."""
    W, D = BLOCK
    b = Building(far)
    slab(b, W, D, 0, 0.004, K["roof"])
    parapet(b, W + 0.012, D + 0.012, 0.0, 0.006, 0.012, K["stone"])
    parapet(b, W, D, 0.006, 0.01, 0.005, K["brick"])
    # The parapet's stone coping, overhanging it on both sides.
    parapet(b, W + 0.004, D + 0.004, 0.016, 0.002, 0.007, K["stone"])
    x, z = 0.035, -0.02
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.m.box(WORLD, x + sx * 0.011 - 0.0012, x + sx * 0.011 + 0.0012, 0.004, 0.03, z + sz * 0.011 - 0.0012,
                    z + sz * 0.011 + 0.0012, K["steel"], skip=("j0", "j1"))
    b.m.box(WORLD, x - 0.016, x + 0.016, 0.03, 0.032, z - 0.016, z + 0.016, K["steel"], skip=())
    b.m.cylinder(x, z, 0.015, 0.015, 0.032, 0.058, K["wood"], sides=12, caps=False)
    b.m.cylinder(x, z, 0.0165, 0.0, 0.058, 0.07, K["steel"], sides=12, caps=False)
    plant(b, -0.04, 0.02, 0.026, 0.02, 0.012, 0.004)
    return b


def office_crown(far=False):
    W, D = BLOCK
    b = Building(far)
    roof(b, W, D, 0.002, edge="concrete", h=0.008)
    plant(b, 0.01, -0.01, 0.05, 0.036, 0.016, 0.002)
    plant(b, -0.05, 0.025, 0.02, 0.02, 0.01, 0.002)
    plant(b, -0.05, -0.03, 0.02, 0.02, 0.01, 0.002)
    return b


# Polygon towers ---------------------------------------------------------------------------------------------------------


def offset(pts, d):
    """A convex outline (x, z points) with every edge moved d outward (inward for negative d)."""
    cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    lines = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        ex, ez = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ex, ez)
        nx, nz = ez / n, -ex / n
        if nx * ((a[0] + b[0]) / 2 - cx) + nz * ((a[1] + b[1]) / 2 - cz) < 0:
            nx, nz = -nx, -nz
        lines.append(((a[0] + nx * d, a[1] + nz * d), (ex, ez)))
    out = []
    for i in range(len(pts)):
        (p, e), (q, f) = lines[i - 1], lines[i]
        den = e[0] * f[1] - e[1] * f[0]
        t = ((q[0] - p[0]) * f[1] - (q[1] - p[1]) * f[0]) / den
        out.append((p[0] + e[0] * t, p[1] + e[1] * t))
    return out


def edges(pts):
    """Each edge of a convex outline: (frame on its midpoint facing out, length, index)."""
    cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        ex, ez = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ex, ez)
        nx, nz = ez / n, -ex / n
        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if nx * (mx - cx) + nz * (mz - cz) < 0:
            nx, nz = -nx, -nz
        yield Frame(mx, mz, nx, nz), n, i


def ring(b, pts, y0, y1, kinds, top=None, mesh=None):
    """The upright faces of a convex outline from y0 to y1 (kind per edge), and a cap of kind top on it."""
    m = mesh or b.m
    cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    inside = (cx, (y0 + y1) / 2, cz)
    for i, a in enumerate(pts):
        c = pts[(i + 1) % len(pts)]
        m.poly([(a[0], y0, a[1]), (c[0], y0, c[1]), (c[0], y1, c[1]), (a[0], y1, a[1])], kinds[i] if isinstance(kinds, list) else kinds, inside)
    if top is not None:
        m.poly([(p[0], y1, p[1]) for p in pts], top, (cx, y1 - 1, cz))


def circle(r, n=20):
    return [(r * math.cos(i * math.tau / n), r * math.sin(i * math.tau / n)) for i in range(n)]


def triangle(s, cut=0.014):
    """An equilateral triangle of side s centred in its bounding square, its corners cut back by cut."""
    h = s * math.sqrt(3) / 2
    corners_ = [(-s / 2, h / 2), (s / 2, h / 2), (0, -h / 2)]
    out = []
    for i, p in enumerate(corners_):
        for q in (corners_[i - 1], corners_[(i + 1) % 3]):
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            out.append((p[0] + (q[0] - p[0]) * cut / d, p[1] + (q[1] - p[1]) * cut / d))
    # Order the six points round the centre.
    return sorted(out, key=lambda p: math.atan2(p[1], p[0]))


def outline(style, k):
    """The footprint of section k of a polygon tower."""
    f = SECTIONS[style][k]
    return circle(TOWER * 0.48 * f) if style == "round" else triangle(TOWER * f, 0.014 * f)


def poly_floor(style, k, far=False):
    """One storey of a round or triangular glass tower: curtain glass set back behind a spandrel band and mullions.
    The triangle's cut corners are solid aluminium."""
    b = Building(far)
    pts = outline(style, k)
    core = offset(pts, -0.0025)
    tri = style == "triangle"
    kinds = [K["metal"] if tri and i % 2 == 0 else K["curtain"] for i in range(len(core))] if tri else K["curtain"]
    if tri:
        # The six points alternate cut corner, long face: pick the short edges by length.
        lengths = [math.dist(core[i], core[(i + 1) % 6]) for i in range(6)]
        kinds = [K["metal"] if L < min(lengths) * 1.5 else K["curtain"] for L in lengths]
    ring(b, core, 0, ST, kinds)
    ring(b, offset(pts, -0.0008), 0, 0.0065, K["metal"], top=K["metal"])
    for f, L, i in edges(pts):
        if L < 0.03:
            # Short edges (the round tower's facets, the triangle's corners): one mullion at the joint.
            b.d.box(f, L / 2 - 0.0009, L / 2 + 0.0009, 0.0065, ST, -0.0025, -0.0002, K["metal"], skip=FACE_ONLY)
            continue
        for u in joints(L, 0.0125):
            b.d.box(f, u - 0.0008, u + 0.0008, 0.0065, ST, -0.0025, -0.0002, K["metal"], skip=FACE_ONLY)
    return b


def poly_base(style, far=False):
    """A glass lobby set back behind a stone collar, on a plinth."""
    b = Building(far)
    pts = outline(style, 0)
    ring(b, offset(pts, 0.003), -FOUNDATION, 0.004, K["stone"], top=K["stone"])
    ring(b, offset(pts, -0.008), 0, ST, K["shop"])
    ring(b, pts, ST - 0.009, ST, K["stone"], top=K["stone"])
    for f, L, i in edges(pts):
        if L >= 0.03 or i % 2 == 0:
            b.m.box(f, -0.003, 0.003, 0.004, ST - 0.009, -0.008, 0, K["stone"], skip=FACE_ONLY)
    return b


def poly_step(style, k, far=False):
    b = Building(far)
    pts = outline(style, k - 1)
    ring(b, pts, 0, 0.003, K["metal"], top=K["roof"])
    ring(b, pts, 0.003, 0.008, K["metal"])
    return b


def poly_crown(style, k, far=False):
    """Round: a glass drum, a ring of fins and a spire. Triangle: a glass wedge sloping up to its back corner and a mast."""
    b = Building(far)
    pts = outline(style, k)
    if style == "round":
        y = 0.0
        for frac, h in ((0.84, 0.02), (0.6, 0.014)):
            inner = [(x * frac, z * frac) for x, z in pts]
            ring(b, inner, y, y + h, K["curtain"], top=K["metal"])
            y += h
        ring(b, pts, 0, 0.006, K["metal"], top=K["roof"])
        for f, L, i in edges(pts):
            if i % 2 == 0:
                b.m.box(f, -0.0012, 0.0012, 0.006, 0.03, -0.006, 0.0, K["metal"], skip=("j0", "k0"))
        b.m.cylinder(0, 0, 0.004, 0.0, y, y + 0.09, K["steel"], sides=8)
        return b
    # Triangle: the glass rises from the front edge to the back corner.
    ring(b, pts, 0, 0.004, K["metal"], top=K["roof"])
    lo, hi = 0.006, 0.05
    zs = [p[1] for p in pts]
    z0, z1 = max(zs), min(zs)
    top = [(x, lo + (hi - lo) * (z0 - z) / (z0 - z1), z) for x, z in offset(pts, -0.004)]
    cx = sum(p[0] for p in top) / len(top)
    inside = (cx, 0.002, sum(p[2] for p in top) / len(top))
    for i, a in enumerate(top):
        c = top[(i + 1) % len(top)]
        b.m.poly([(a[0], 0.004, a[2]), (c[0], 0.004, c[2]), (c[0], c[1], c[2]), (a[0], a[1], a[2])], K["curtain"], inside)
    b.m.poly(top, K["curtain"], inside)
    tip = min(top, key=lambda p: p[2])
    b.m.cylinder(tip[0], tip[2] + 0.01, 0.002, 0.001, hi - 0.004, hi + 0.06, K["steel"], sides=6)
    b.m.cylinder(tip[0], tip[2] + 0.01, 0.0016, 0.001, hi + 0.06, hi + 0.065, K["beacon"], sides=6)
    return b


# Slabs ------------------------------------------------------------------------------------------------------------------


def grid_floor(far=False):
    """A concrete frame: deep fins and floor beams in a grid round windows set well back."""
    W, D = SLAB
    b = Building(far)
    r = 0.005
    b.m.box(WORLD, -W / 2 + r, W / 2 - r, 0, ST, -D / 2 + r, D / 2 - r, K["window"], skip=("j0", "j1"))
    b.m.box(WORLD, -W / 2, W / 2, 0, 0.011, -D / 2, D / 2, K["concrete"], skip=("j0",))
    corners(b, W, D, 0.01, 0.011, ST, K["concrete"])
    for f, L in sides(W, D):
        for u in joints(L - 0.02, 0.022):
            b.m.box(f, u - 0.0028, u + 0.0028, 0.011, ST, -r, 0.0015, K["concrete"], skip=FACE_ONLY)
    return b


def balcony_floor(far=False):
    """Flats: rendered end walls, and long faces of sliding doors behind continuous balconies with railings."""
    W, D = SLAB
    b = Building(far)
    r = 0.012
    b.m.box(WORLD, -W / 2 + 0.006, W / 2 - 0.006, 0, ST, -D / 2 + r, D / 2 - r, K["window"], skip=("j0", "j1"))
    # End walls and the party walls between flats, rendered, running out to the balcony edge.
    for x in (-W / 2, W / 2 - 0.008):
        b.m.box(WORLD, x, x + 0.008, 0, ST, -D / 2, D / 2, K["render"], skip=("j0", "j1"))
    sideR, sideL = Frame(W / 2, 0, 1, 0), Frame(-W / 2, 0, -1, 0)
    for f in (sideR, sideL):
        for u in (-0.025, 0.025):
            b.m.poly([f.pt(u - 0.008, 0.016, 0.0008), f.pt(u + 0.008, 0.016, 0.0008), f.pt(u + 0.008, 0.04, 0.0008),
                      f.pt(u - 0.008, 0.04, 0.0008)], K["window"], f.pt(u, 0.02, -1))
    for x in joints(W - 0.016, 0.044):
        b.m.box(WORLD, x - 0.0025, x + 0.0025, 0, ST, -D / 2, D / 2, K["render"], skip=("j0", "j1"))
    # The balcony slab and its railing, front and back.
    for sz in (-1, 1):
        z0, z1 = sorted((sz * (D / 2 - r), sz * D / 2))
        b.m.box(WORLD, -W / 2 + 0.008, W / 2 - 0.008, 0, 0.004, z0, z1, K["concrete"], skip=("j0",))
        zr0, zr1 = sorted((sz * (D / 2 - 0.0015), sz * D / 2))
        b.m.box(WORLD, -W / 2 + 0.008, W / 2 - 0.008, 0.004, 0.018, zr0, zr1, K["metal"], skip=("j0",))
    return b


def slab_base(kind, far=False):
    """Shops along the front and back behind a canopy band."""
    W, D = SLAB
    b = Building(far)
    foundation(b, W, D, "concrete")
    b.m.box(WORLD, -W / 2 + 0.008, W / 2 - 0.008, 0, ST, -D / 2 + 0.008, D / 2 - 0.008, K["shop"], skip=("j0", "j1"))
    b.m.box(WORLD, -W / 2, W / 2, ST - 0.01, ST, -D / 2, D / 2, K[kind], skip=("j0", "j1"))
    corners(b, W, D, 0.012, 0.004, ST - 0.01, K[kind])
    for f, L in sides(W, D):
        for u in joints(L, 0.04):
            b.m.box(f, u - 0.003, u + 0.003, 0.004, ST - 0.01, -0.008, 0, K[kind], skip=FACE_ONLY)
    for sz in (-1, 1):
        z0, z1 = sorted((sz * D / 2, sz * (D / 2 + 0.012)))
        b.d.box(WORLD, -W / 2 + 0.01, W / 2 - 0.01, 0.03, 0.034, z0, z1, K["metal"], skip=())
    return b


def slab_crown(kind, far=False):
    W, D = SLAB
    b = Building(far)
    roof(b, W, D, 0.002, edge=kind, h=0.008, t=0.004)
    plant(b, -0.05, 0, 0.03, 0.05, 0.02, 0.002, "concrete")
    plant(b, 0.06, 0.01, 0.02, 0.02, 0.01, 0.002)
    return b


# Roof variants ----------------------------------------------------------------------------------------------------------


def tree(b, x, z, y0, h):
    if not b.far:
        b.m.cylinder(x, z, 0.0012, 0.0012, y0, y0 + h * 0.35, K["wood"], sides=5)
    b.m.cylinder(x, z, h * 0.32, 0.0, y0 + h * 0.25, y0 + h, K["foliage"], sides=7)


def green_roof(W, D, edge, seed, far=False):
    """A roof garden: lawn and beds behind the parapet, a few trees and a pergola."""
    b = Building(far)
    roof(b, W, D, 0.002, kind="garden", edge=edge, h=0.009, t=0.004)
    rnd = [((i * 0.6180339 + seed * 0.37) % 1.0, (i * 0.7548776 + seed * 0.21) % 1.0) for i in range(5)]
    for i, (a, c) in enumerate(rnd):
        tree(b, (a - 0.5) * (W - 0.03), (c - 0.5) * (D - 0.03), 0.002, 0.022 + 0.01 * ((i * 7) % 3))
    plant(b, W * 0.3, -D * 0.3, 0.02, 0.016, 0.012, 0.002, edge)
    return b


def helipad_crown(W, edge, far=False):
    """A flat roof with a raised round helipad on a steel deck."""
    b = Building(far)
    roof(b, W, W, 0.002, edge=edge, h=0.006)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.d.box(WORLD, sx * W * 0.2 - 0.0012, sx * W * 0.2 + 0.0012, 0.002, 0.012, sz * W * 0.2 - 0.0012,
                    sz * W * 0.2 + 0.0012, K["steel"], skip=("j0", "j1"))
    b.m.cylinder(0, 0, W * 0.36, W * 0.36, 0.012, 0.016, K["pad"], sides=16)
    plant(b, W * 0.38, -W * 0.38, 0.016, 0.016, 0.008, 0.002)
    return b


def slanted_crown(W, far=False):
    """A sheer glass top cut on a slope, falling from the back to the front."""
    b = Building(far)
    lo, hi = 0.008, 0.06
    b.m.prism([(W / 2, 0), (W / 2, lo), (-W / 2, hi), (-W / 2, 0)], -W / 2, W / 2,
              ([K["curtain"]] * 4, K["curtain"]), (0, 0.01, 0))
    # Aluminium ribs down the slope (near views only).
    for x in joints(W, 0.025) if not far else ():
        b.m.prism([(W / 2, lo), (W / 2, lo + 0.002), (-W / 2, hi + 0.002), (-W / 2, hi)], x - 0.0008, x + 0.0008,
                  ([K["metal"]] * 4, K["metal"]), (0, (lo + hi) / 2, 0))
    return b


def plinth(far=False):
    b = Building(far)
    b.m.box(WORLD, -0.5, 0.5, 0, 1, -0.5, 0.5, K["stone"], skip=("j0",))
    return b


# Park and plaza props --------------------------------------------------------------------------------------------------


def park_tree(far=False):
    """A broadleaf street tree grown from the scatter oak's skeleton (tools/art/trees): its trunk under a crown of
    faceted foliage blobs round the clusters of its leaves, about 0.06 tall."""
    return _solid_tree(solid.broadleaf(OAK_SHAPE, 1003, 0.06, blobs=6, branch_levels=0, far=far, girth=1.3))


def park_conifer(far=False):
    """A park conifer grown from the scatter fir's skeleton: its trunk under four tiers of cones, about 0.075 tall."""
    return _solid_tree(solid.conifer(FIR_SHAPE, 4003, 0.075, tiers=4, far=far, girth=1.6))


def _solid_tree(faces):
    b = Building()
    for points, kind, inside in faces:
        b.m.poly(points, K[kind], inside)
    return b


def fountain(far=False):
    """A round stone basin of water with a two-tier fountain in the middle and a paved rim."""
    b = Building(far)
    b.m.cylinder(0, 0, 0.05, 0.05, -0.01, 0.006, K["cladding"], sides=20)
    b.m.cylinder(0, 0, 0.044, 0.044, 0.006, 0.0062, K["curtain"], sides=20, caps=True)
    b.m.cylinder(0, 0, 0.006, 0.005, 0.006, 0.026, K["cladding"], sides=10)
    b.m.cylinder(0, 0, 0.004, 0.018, 0.022, 0.026, K["cladding"], sides=12)
    b.m.cylinder(0, 0, 0.016, 0.016, 0.026, 0.0262, K["curtain"], sides=12)
    b.m.cylinder(0, 0, 0.003, 0.0, 0.026, 0.04, K["cladding"], sides=8)
    return b


# Maglev station -----------------------------------------------------------------------------------------------------

STATION = (0.34, 0.21)  # CityLayout.StationLength, StationBreadth
DECK_TOP = 0.25  # the maglev deck's top above the ground (RouteStyle.Lift)


def arch(r_x, r_y, n=10):
    """Points (z, y) of a half ellipse over the hall, from one side up over the top to the other."""
    return [(-r_x * math.cos(i * math.pi / n), r_y * math.sin(i * math.pi / n)) for i in range(n + 1)]


def maglev_station(far=False):
    """Where a maglev line ends in a city: a hall raised to the deck on stone piers, under a barrel of glass between
    heavy stone ribs, open at its outer end (+X), where the line's deck runs in between two platforms. At the inner
    end a stone lift and escalator tower comes down to a glass entrance pavilion on a paved plaza, beside the lane
    that runs on under the hall."""
    b = Building(far)
    L, W = STATION
    x0, x1, hw = -L / 2, L / 2, W / 2
    top, slab_y = DECK_TOP, DECK_TOP - 0.05
    # The plaza and a footing for slopes.
    b.m.box(WORLD, x0, x0 + 0.13, -FOUNDATION, 0.003, -hw, hw, K["cladding"], skip=("j0",))
    # Stone piers under each side of the hall, and the deck's own beam on a central pier row at the outer end.
    for x in (x0 + 0.02, x0 + 0.12, x0 + 0.22, x1 - 0.02):
        for z in (-hw + 0.016, hw - 0.016):
            b.m.box(WORLD, x - 0.011, x + 0.011, -FOUNDATION, slab_y, z - 0.011, z + 0.011, K["stone"], skip=("j0",))
    # The platform slab, a cornice band round it, and the guideway trough between the platforms.
    b.m.box(WORLD, x0, x1, slab_y, top, -hw, -0.04, K["concrete"], skip=())
    b.m.box(WORLD, x0, x1, slab_y, top, 0.04, hw, K["concrete"], skip=())
    b.m.box(WORLD, x0, x1, slab_y, top - 0.016, -0.04, 0.04, K["steel"], skip=())
    for z0, z1 in ((-hw - 0.004, -hw), (hw, hw + 0.004)):
        b.d.box(WORLD, x0, x1, slab_y - 0.004, slab_y + 0.012, z0, z1, K["stone"], skip=())
    # Platform edges: a pale safety line along each.
    for z in (-0.04, 0.04):
        b.d.box(WORLD, x0, x1, top, top + 0.0012, z - 0.004 if z < 0 else z, z if z < 0 else z + 0.004, K["pad"], skip=("j0",))
    # The hall: low glazed walls, then the glass barrel between stone ribs; the outer end is open for the deck.
    wall = 0.03
    rise = 0.065
    curve = arch(hw, rise)
    b.m.box(WORLD, x0, x1, top, top + wall, -hw, -hw + 0.003, K["curtain"], skip=("j0", "j1"))
    b.m.box(WORLD, x0, x1, top, top + wall, hw - 0.003, hw, K["curtain"], skip=("j0", "j1"))
    for i in range(len(curve) - 1):
        (za, ya), (zb, yb) = curve[i], curve[i + 1]
        ya, yb = top + wall + ya, top + wall + yb
        b.m.poly([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], K["curtain"], (0, top, 0))
    # Close the inner end with glass under its arch.
    b.m.poly([(x0, top + wall + y, z) for z, y in curve] + [(x0, top, hw), (x0, top, -hw)], K["curtain"], (0, top + 0.02, 0))
    # Heavy stone ribs over the barrel: a portal at each end, lighter ribs between.
    ribs = [(x0, 0.014, 0.008), (x1 - 0.014, 0.014, 0.008)] + [(x0 + L * k / 4 - 0.004, 0.008, 0.005) for k in (1, 2, 3)]
    for xr, thick, depth in (ribs if not far else ribs[:2]):
        for i in range(len(curve) - 1):
            (za, ya), (zb, yb) = curve[i], curve[i + 1]
            ua, ub = top + wall + ya, top + wall + yb
            # Each rib segment: a band following the arch, depth thick outward from the glass.
            na, nb = (za / hw, ya / rise), (zb / hw, yb / rise)
            pa_out = (za + na[0] * depth, ua + na[1] * depth)
            pb_out = (zb + nb[0] * depth, ub + nb[1] * depth)
            outline = [(za, ua), (zb, ub), pb_out, pa_out]
            b.m.prism(outline, xr, xr + thick, ([K["stone"]] * 4, K["stone"]), (xr + thick / 2, top, 0))
        for z in (-hw, hw):
            b.m.box(WORLD, xr, xr + thick, top, top + wall, z - depth if z < 0 else z, z if z < 0 else z + depth,
                    K["stone"], skip=("j0",))
    # Ridge: a slim metal vent along the top of the barrel.
    b.d.box(WORLD, x0, x1, top + wall + rise, top + wall + rise + 0.004, -0.006, 0.006, K["metal"], skip=("j0",))
    # The lift and escalator tower at the inner end, on the +Z side: stone corners, a glass shaft, a stone cap.
    tx0, tx1, tz0, tz1 = x0, x0 + 0.05, hw - 0.05, hw
    ttop = top + wall + rise * 0.7
    b.m.box(WORLD, tx0, tx1, -FOUNDATION, ttop, tz0, tz1, K["curtain"], skip=("j0",))
    for cx in (tx0, tx1 - 0.008):
        for cz in (tz0, tz1 - 0.008):
            b.m.box(WORLD, cx - 0.001, cx + 0.009, -FOUNDATION, ttop + 0.004, cz - 0.001, cz + 0.009, K["stone"], skip=("j0",))
    b.m.box(WORLD, tx0 - 0.003, tx1 + 0.003, ttop + 0.004, ttop + 0.012, tz0 - 0.003, tz1 + 0.003, K["stone"], skip=())
    for y in (0.06, 0.12, 0.18):
        b.d.box(WORLD, tx0 - 0.0015, tx1 + 0.0015, y, y + 0.004, tz0 - 0.0015, tz1 + 0.0015, K["stone"], skip=())
    # The glass entrance pavilion on the -Z side, under a thin canopy that reaches toward the plaza.
    px0, px1, pz0, pz1, ph = x0 + 0.01, x0 + 0.1, -hw + 0.03, -0.045, 0.045
    b.m.box(WORLD, px0, px1, 0.003, ph, pz0, pz1, K["curtain"], skip=("j0",))
    b.m.box(WORLD, px0 - 0.025, px1 + 0.008, ph, ph + 0.004, pz0 - 0.008, pz1 + 0.008, K["metal"], skip=())
    for x in (px0, px1 - 0.003):
        b.d.box(WORLD, x, x + 0.003, 0.003, ph, pz0 - 0.0005, pz1 + 0.0005, K["metal"], skip=("j0", "j1"))
    b.d.box(WORLD, px0 - 0.0005, px0 + 0.0005, 0.003, 0.03, (pz0 + pz1) / 2 - 0.01, (pz0 + pz1) / 2 + 0.01, K["shop"], skip=("j0",))
    return b


def models():
    m = {}
    for k, frac in enumerate(SECTIONS["glass"]):
        m[f"glass_floor{k}"] = lambda frac=frac, far=False: glass_floor(TOWER * frac, far)
        m[f"glass_crown{k}"] = lambda k=k, far=False: glass_crown(k, far)
        if k:
            m[f"glass_step{k}"] = lambda k=k, far=False: glass_step(k, far)
    m["glass_base"] = glass_base
    for k, frac in enumerate(SECTIONS["deco"]):
        m[f"deco_floor{k}"] = lambda frac=frac, far=False: deco_floor(TOWER * frac, far)
        m[f"deco_crown{k}"] = lambda k=k, far=False: deco_crown(k, far)
        if k:
            m[f"deco_step{k}"] = lambda k=k, far=False: deco_step(k, far)
    m["deco_base"] = deco_base
    m["ribbon_base"] = lambda far=False: pilotis_base(TOWER, TOWER, far=far, canopy=False)
    m["ribbon_floor0"] = lambda far=False: ribbon_floor(TOWER, far=far)
    m["ribbon_crown0"] = ribbon_crown
    m["apartment_base"] = apartment_base
    m["apartment_floor0"] = apartment_floor
    m["apartment_crown0"] = apartment_crown
    m["brick_base"] = brick_base
    m["brick_floor0"] = brick_floor
    m["brick_crown0"] = brick_crown
    m["office_base"] = lambda far=False: pilotis_base(*BLOCK, far=far)
    m["office_floor0"] = lambda far=False: ribbon_floor(*BLOCK, far=far, band=0.02, pitch=0.02)
    m["office_crown0"] = office_crown
    for style in ("round", "triangle"):
        m[f"{style}_base"] = lambda style=style, far=False: poly_base(style, far)
        for k in range(len(SECTIONS[style])):
            m[f"{style}_floor{k}"] = lambda style=style, k=k, far=False: poly_floor(style, k, far)
            m[f"{style}_crown{k}"] = lambda style=style, k=k, far=False: poly_crown(style, k, far)
            if k:
                m[f"{style}_step{k}"] = lambda style=style, k=k, far=False: poly_step(style, k, far)
    m["grid_base"] = lambda far=False: slab_base("concrete", far)
    m["grid_floor0"] = grid_floor
    m["grid_crown0"] = lambda far=False: slab_crown("concrete", far)
    m["balcony_base"] = lambda far=False: slab_base("render", far)
    m["balcony_floor0"] = balcony_floor
    m["balcony_crown0"] = lambda far=False: slab_crown("render", far)
    # Roof variants: a crown named {crown}_v{n} may stand in for {crown}.
    for k, frac in enumerate(SECTIONS["glass"]):
        m[f"glass_crown{k}_v1"] = lambda frac=frac, far=False: helipad_crown(TOWER * frac, "metal", far)
        m[f"glass_crown{k}_v2"] = lambda frac=frac, far=False: slanted_crown(TOWER * frac, far)
    m["ribbon_crown0_v1"] = lambda far=False: helipad_crown(TOWER, "concrete", far)
    for style, (W, D), edge in (("apartment", BLOCK, "render"), ("office", BLOCK, "concrete"), ("brick", BLOCK, "brick"),
                                ("grid", SLAB, "concrete"), ("balcony", SLAB, "render")):
        m[f"{style}_crown0_v1"] = lambda W=W, D=D, edge=edge, style=style, far=False: green_roof(W, D, edge, len(style), far)
    # A unit block of coursed stone (x and z from -0.5 to 0.5, y from 0 to 1): CityRenderer stretches it into the
    # foundations and stair flights of buildings on slopes; the shader lays its courses in world units.
    m["plinth"] = lambda far=False: plinth(far)
    m["prop_tree"] = park_tree
    m["prop_conifer"] = park_conifer
    m["prop_fountain"] = fountain
    m["maglev_station"] = maglev_station
    for name, make in list(m.items()):
        m[name + "_far"] = lambda make=make: make(far=True)
    return m


KIND_COLOURS = {"concrete": (0.82, 0.8, 0.76), "brick": (0.6, 0.27, 0.18), "stone": (0.8, 0.74, 0.62), "render": (0.82, 0.72, 0.56),
                "window": (0.1, 0.13, 0.17), "curtain": (0.2, 0.42, 0.45), "metal": (0.35, 0.37, 0.4), "roof": (0.45, 0.44, 0.42),
                "steel": (0.6, 0.62, 0.64), "wood": (0.42, 0.3, 0.2), "beacon": (0.8, 0.1, 0.08), "shop": (0.2, 0.28, 0.32),
                "cladding": (0.8, 0.74, 0.62), "garden": (0.36, 0.5, 0.26), "foliage": (0.22, 0.4, 0.18), "pad": (0.25, 0.26, 0.28)}


if __name__ == "__main__":
    main(models(), KINDS, KIND_COLOURS, DEFAULT_OUT)
