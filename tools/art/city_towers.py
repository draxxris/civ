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

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_kit import WORLD, Building, Frame, main  # noqa: E402

KINDS = {"concrete": 0, "brick": 1, "stone": 2, "render": 3, "window": 4, "curtain": 5, "metal": 6, "roof": 7,
         "steel": 8, "wood": 9, "beacon": 10, "shop": 11}
K = KINDS
ST = 0.048  # CityLayout.StoreyHeight(Modern): BuildingScale 1.6 times 0.03
FOUNDATION = 0.08
TOWER = 0.15
BLOCK = (0.17, 0.145)
DEFAULT_OUT = Path("src/Ariel.Godot/models/city_modern.glb")
# Shaft section widths, as fractions of section 0, per tower style.
SECTIONS = {"glass": (1.0, 0.8, 0.62), "deco": (1.0, 0.78, 0.58), "ribbon": (1.0,)}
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
    corners(b, W, W, 0.013, 0, ST, K["stone"])
    for f, L in sides(W, W):
        for u in joints(L - 0.026, 0.019):
            b.m.box(f, u - 0.003, u + 0.003, 0, ST, -r, 0, K["stone"], skip=FACE_ONLY)
    return b


def deco_base(far=False):
    """A limestone podium: tall windows, a deep entrance with bronze doors, a moulded band on top."""
    b = Building(far)
    W = TOWER
    b.wall.box(WORLD, -W / 2, W / 2, 0, ST, -W / 2, W / 2, K["stone"], skip=())
    foundation(b, W, W, "stone", grow=0.004)
    b.m.box(WORLD, -W / 2 - 0.003, W / 2 + 0.003, ST - 0.006, ST, -W / 2 - 0.003, W / 2 + 0.003, K["stone"], skip=("j1",))
    for i, (f, L) in enumerate(sides(W, W)):
        us, _ = bays(L - 0.03, 0.03)
        for u in us:
            if i == 0 and abs(u) < 0.02:
                continue
            opening(b, f, u, 0.008, 0.016, 0.032, 0.006, "stone", glass="shop")
    front = Frame(0, W / 2, 0, 1)
    opening(b, front, 0, 0.004, 0.032, 0.038, 0.012, "stone", glass="metal")
    b.d.box(front, -0.024, 0.024, 0.04, 0.044, 0, 0.004, K["stone"], skip=())
    return b


def deco_step(k, far=False):
    """The setback: a stone ledge with stepped pinnacles at the corners."""
    b = Building(far)
    Wb = TOWER * SECTIONS["deco"][k - 1]
    slab(b, Wb, Wb, -0.002, 0.004, K["stone"])
    for h, s in ((0.022, 0.016), (0.03, 0.009)):
        corners(b, Wb, Wb, s, 0.004, 0.004 + h, K["stone"], skip=("j0",))
    return b


def deco_crown(k, far=False):
    """Wedding-cake tiers of limestone with piers, up to a steel spire."""
    b = Building(far)
    W = TOWER * SECTIONS["deco"][k]
    y = 0.0
    for frac, h in ((0.86, 0.03), (0.66, 0.026), (0.46, 0.022)):
        Wt = W * frac
        slab(b, Wt + 0.006, Wt + 0.006, y, y + 0.004, K["stone"])
        b.m.box(WORLD, -Wt / 2 + 0.003, Wt / 2 - 0.003, y + 0.004, y + h, -Wt / 2 + 0.003, Wt / 2 - 0.003, K["window"], skip=("j0",))
        corners(b, Wt, Wt, 0.008, y + 0.004, y + h + 0.004, K["stone"], skip=("j0",))
        for f, L in sides(Wt, Wt):
            for u in joints(L - 0.016, 0.016):
                b.d.box(f, u - 0.0025, u + 0.0025, y + 0.004, y + h, -0.003, 0, K["stone"], skip=("j0", "k0"))
        y += h
    slab(b, W * 0.46 - 0.002, W * 0.46 - 0.002, y, y + 0.004, K["stone"])
    y += 0.004
    b.m.cylinder(0, 0, W * 0.13, W * 0.09, y, y + 0.02, K["stone"], sides=8)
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
    for name, make in list(m.items()):
        m[name + "_far"] = lambda make=make: make(far=True)
    return m


KIND_COLOURS = {"concrete": (0.82, 0.8, 0.76), "brick": (0.6, 0.27, 0.18), "stone": (0.8, 0.74, 0.62), "render": (0.82, 0.72, 0.56),
                "window": (0.1, 0.13, 0.17), "curtain": (0.2, 0.42, 0.45), "metal": (0.35, 0.37, 0.4), "roof": (0.45, 0.44, 0.42),
                "steel": (0.6, 0.62, 0.64), "wood": (0.42, 0.3, 0.2), "beacon": (0.8, 0.1, 0.08), "shop": (0.2, 0.28, 0.32)}


if __name__ == "__main__":
    main(models(), KINDS, KIND_COLOURS, DEFAULT_OUT)
