"""Shared ship building: mesh pieces, a painted 1024 atlas and the GLB writer.

Space is glTF's: +Y up, +Z the bow, +X port, -X starboard. The keel is at y = 0, the hull centred on x = z = 0.
"""
from __future__ import annotations

import contextlib
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from glb_writer import Glb  # noqa: E402

MODELS = Path("/var/tmp/ariel/units/models")  # built here for review; installed into the game only once approved


def output(name: str) -> Path:
    MODELS.mkdir(parents=True, exist_ok=True)
    return MODELS / f"{name}.glb"


CELL = 256
# name: (cell column, cell row, base colour, pattern)
CELLS = {
    "paint": (0, 0, (206, 201, 186), "planks"),
    "cream": (1, 0, (219, 203, 168), "planks"),
    "wood": (2, 0, (150, 86, 42), "planks"),
    "deck": (3, 0, (170, 103, 54), "deck"),
    "gold": (0, 1, (236, 184, 48), "metal"),
    "red": (1, 1, (196, 68, 44), "planks"),
    "blue": (2, 1, (232, 232, 232), "planks"),
    "sail": (3, 1, (242, 232, 204), "cloth"),
    "sailred": (0, 2, (204, 52, 40), "cloth"),
    "bluecloth": (1, 2, (232, 232, 232), "cloth"),
    "mast": (2, 2, (138, 94, 64), "grain"),
    "iron": (3, 2, (58, 62, 72), "metal"),
    "rope": (0, 3, (84, 68, 54), "grain"),
    "blade": (1, 3, (208, 122, 52), "grain"),
    "glow": (2, 3, (255, 166, 48), "glow"),
    "dark": (3, 3, (48, 32, 24), "metal"),
}
# cell -> glTF material
MATERIAL_OF = {"blue": "owner", "bluecloth": "owner", "glow": "lantern", "sail": "cloth", "sailred": "cloth"}


def atlas() -> Image.Image:
    import panel_plates  # here, since panel_plates builds on this module
    rng = np.random.default_rng(7)

    def noise(n):
        small = rng.random((n, n)).astype(np.float32)
        return np.asarray(Image.fromarray(small).resize((CELL, CELL), Image.BICUBIC)) - 0.5

    page = np.zeros((CELL * 4, CELL * 4, 3), np.float32)
    y, x = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
    for name, (cx, cy, colour, pattern) in CELLS.items():
        coarse, fine = noise(6), noise(24)
        tone = 1 + coarse * 0.14 + fine * 0.07
        if pattern in ("planks", "deck"):
            count = 12 if pattern == "deck" else 8
            wide = CELL / count
            axis, along = (x, y) if pattern == "deck" else (y, x)
            index = (axis // wide).astype(int)
            tone *= 1 + (rng.random(count + 1)[index] - 0.5) * (0.16 if pattern == "deck" else 0.09)
            tone *= np.where(axis % wide < 2.5, 0.68, 1.0)
            tone *= np.where(axis % wide > wide - 3, 1.08, 1.0)
            butts = (along + rng.random(count + 1)[index] * CELL) % 110
            tone *= np.where(butts < 2.5, 0.72, 1.0)
            if pattern == "planks":
                nails = ((np.abs(butts - 8) < 2.5) & (np.abs(axis % wide - wide / 2) < 2.5))
                tone *= np.where(nails, 0.75, 1.0)
        elif pattern == "cloth":
            tone *= np.where(x % 32 < 2.5, 0.86, 1.0)
            tone *= 1 + 0.05 * np.sin(x / CELL * math.tau * 4)
            tone *= 0.90 + 0.14 * np.clip(y / CELL * 1.6, 0, 1)
        elif pattern == "grain":
            tone *= 1 + (np.asarray(Image.fromarray(rng.random((8, 64)).astype(np.float32)).resize((CELL, CELL))) - 0.5) * 0.25
        elif pattern == "metal":
            tone = panel_plates.sheen(coarse, fine, x, y)
        elif pattern == "glow":
            r = np.hypot(x - CELL / 2, y - CELL / 2) / CELL
            tone = 1.12 - r * 0.55
        page[cy * CELL:(cy + 1) * CELL, cx * CELL:(cx + 1) * CELL] = np.array(colour, np.float32) * tone[..., None]
    return Image.fromarray(np.clip(page, 0, 255).astype(np.uint8))


def uv_of(cell: str, u, v):
    """(u, v) in 0..1 of a cell, v upwards, as glTF coordinates on the page."""
    cx, cy = CELLS[cell][:2]
    pad = 4 / CELL
    u = pad + np.clip(u, 0, 1) * (1 - 2 * pad)
    v = pad + (1 - np.clip(v, 0, 1)) * (1 - 2 * pad)
    return np.stack([(cx + u) / 4, (cy + v) / 4], -1)


def V(*a):
    return np.array(a, float)


def unit(a):
    n = np.linalg.norm(a)
    return a / n if n > 1e-12 else V(0, 1, 0)


# ---------------------------------------------------------------------------- billowing
#
# The game fills the sails of a ship under way. Each vertex of a sail carries in TEXCOORD_1 how far it then moves, as
# (x, z) in the model's units; the rest of the shape is untouched, and a vertex with (0, 0) stays put. A pin says how
# much of that a point (u across, v up from the foot) may take: 0 where the cloth or its edge is made fast.

def laced(u, v):
    """Head and foot laced to spars; the sides are free."""
    return math.sin(math.pi * v) * (.35 + .65 * math.sin(math.pi * u))


def loose_foot(u, v):
    """Head laced to a yard or stay and the two clews sheeted home; the foot between them is free."""
    return math.sin(math.pi * u) * math.sin(math.pi * (.08 + .92 * v))


def held_foot(u, v):
    """As loose_foot, but the foot itself stays put."""
    return math.sin(math.pi * u) * math.sin(math.pi * v)


def driver(u, v):
    """Luff on the mast (u = 0), head on a gaff and foot on a boom; the leech is free."""
    return math.sin(math.pi * .85 * u) * math.sin(math.pi * v)


def billow(belly, pin):
    """sway(u, v) -> (x, z): how far that point of a sail bellying along `belly` moves when it fills."""
    belly = np.asarray(belly, float)
    way = unit(belly * V(1, 0, 1))
    if way[2] < .35:  # a fore-and-aft sail fills to leeward, and a little ahead with the way on the ship
        way = unit(way + V(0, 0, .35))
    reach = float(np.clip(np.linalg.norm(belly), .055, .085))
    return lambda u, v: way[[0, 2]] * reach * max(pin(min(max(u, 0), 1), min(max(v, 0), 1)), 0)


class Ship:
    def __init__(self):
        self.plating = None  # set by ship_plates.plate_ship()
        self.parts: dict[str, dict] = {}
        self.pivots: dict[str, np.ndarray] = {}
        self.markers: dict[str, list] = {}
        self.aims: dict[str, tuple] = {}  # exhaust marker -> (direction, radius, plume length)
        self.current = "hull"
        self.parents: dict[str, str] = {}  # part -> the part it hangs from and moves with
        self.host: str | None = None  # the turret that keeps the markers while its barrels are being built
        self.count = 0

    def part(self, name, pivot=None):
        self.current = name
        if pivot is not None:
            self.pivots[name] = np.asarray(pivot, float)
        return self

    def marker(self, name, at, toward=None):
        """An empty node under the current part, for the game to read a place from (a gun's muzzle); it draws nothing and
        moves with its part. With `toward`, its +Z points that way (a launcher's mouth)."""
        self.markers.setdefault(self.host or self.current, []).append((name, np.asarray(at, float)))
        if toward is not None:
            self.aims[name] = (unit(np.asarray(toward, float)), 1.0, 1.0)

    @contextlib.contextmanager
    def elevating(self, pivot):
        """What is built inside is the barrels of the current `turret_N`: a part `barrel_N` of its own, hung from the turret
        and pivoting at the barrels' roots, that the game raises. Markers stay on the turret."""
        turret = self.current
        name = turret.replace("turret", "barrel")
        self.parents[name] = turret
        self.host = turret
        self.part(name, pivot=pivot)
        try:
            yield
        finally:
            self.host = None
            self.current = turret

    @staticmethod
    def _cells(*names):
        """Each kit renames some of the atlas's cells: a fitting shared by all takes the nearest the kit has."""
        near = {"steel": ("steel", "blade", "iron"), "white": ("white", "paint", "cream"),
                "red": ("red", "orange", "yellow", "gold", "iron")}
        return [next(n for n in near.get(name, (name,)) if n in CELLS) for name in names]

    def _number(self, prefix):
        return sum(name.startswith(prefix) for name in [*self.parts, *(m for ms in self.markers.values() for m, _ in ms)]) + 1

    @contextlib.contextmanager
    def moving(self, kind, pivot, **toward):
        """What is built inside is a part `<kind>_N` of its own that the game moves. A marker says how: `swing` lies along
        the hinge from the pivot (a positive turn about it opens), `travel` is where the pivot goes."""
        name = f"{kind}_{self._number(kind + '_')}"
        before = self.current
        self.part(name, pivot=pivot)
        for marker, offset in toward.items():
            self.marker(marker, np.asarray(pivot, float) + np.asarray(offset, float))
        try:
            yield name
        finally:
            self.current = before

    def hatch_lid(self, pivot, axis):
        """A missile hatch's lid, hinged at `pivot`; a positive turn about `axis` opens it."""
        return self.moving("hatch", pivot, swing=unit(np.asarray(axis, float)) * .02)

    def silo(self, at, r, cell="dark", nose="red"):
        """What lies under a hatch: the dark mouth of the tube and the nose of the missile in it."""
        x, y, z = at
        cell, nose = self._cells(cell, nose)
        self.tube(cell, [V(x, y - .002, z), V(x, y + .0012, z)], r, 12, (False, True))
        self.tube(nose, [V(x, y + .001, z), V(x, y + .006, z), V(x, y + .011, z)], [r * .55, r * .5, .001], 10)

    def searchlight(self, at, toward=(0, 0, 1), cell="steel"):
        """A signal lamp on a short post, its lens facing `toward`, where the game blinks it."""
        x, y, z = at
        cell, white = self._cells(cell, "white")
        d = unit(np.asarray(toward, float))
        self.tube(cell, [V(x, y, z), V(x, y + .022, z)], .003, 6)
        head = V(x, y + .029, z)
        self.tube("dark", [head - d * .011, head + d * .007], [.008, .012], 10, (True, False))
        self.tube(white, [head + d * .006, head + d * .008], .0105, 10, (False, True))
        self.marker(f"lamp_{self._number('lamp_')}", head + d * .012)

    def lantern(self, at, foot=None, s=1.0):
        """A stern lantern on a post up from `foot`; the game lets its flame flicker."""
        x, y, z = at
        if foot is not None:
            self.tube("dark", [V(x, foot, z), V(x, y - .012 * s, z)], .0035, 5)
        self.tube("dark", [V(x, y - .016 * s, z), V(x, y - .012 * s, z)], .013 * s, 8, (True, True))
        self.tube("glow", [V(x, y - .012 * s, z), V(x, y + .012 * s, z)], [.010 * s, .012 * s], 8, (True, True))
        for k in range(4):
            a = math.tau * (k + .5) / 4
            dx, dz = math.cos(a) * .0118 * s, math.sin(a) * .0118 * s
            self.tube("dark", [V(x + dx, y - .012 * s, z + dz), V(x + dx, y + .012 * s, z + dz)], .0015 * s, 3)
        self.tube("dark", [V(x, y + .012 * s, z), V(x, y + .022 * s, z), V(x, y + .026 * s, z)], [.015 * s, .004 * s, .001], 8)
        self.lantern_flame((x, y, z))

    def stern_lantern(self, stern, s=1.5):
        """A lantern on the rail right aft, over whatever stands highest there (call it once the stern is built), so that
        no castle or roof hides it."""
        pts = np.vstack([np.reshape(p, (-1, 3)) for store in self.parts["hull"].values() for p in store[0]])
        aft = pts[(np.abs(pts[:, 0]) < .07) & (pts[:, 2] < stern + .045)]
        top = aft[:, 1].max()
        z = aft[aft[:, 1] > top - .035][:, 2].min()
        self.lantern((0, top + .016 * s + .012, z + .006), foot=top - .012, s=s)

    def lantern_flame(self, at):
        self.marker(f"lantern_{self._number('lantern_')}", at)

    def ciws(self, at, facing=1, house="white", steel="steel", gun="iron", band="dark", s=1.6):
        """A close-in gun: a mount `ciws_N` that turns under its radome and a cluster of barrels `gatling_N` that spins."""
        x, y, z = at
        house, steel, gun, band = self._cells(house, steel, gun, band)
        before = self.current
        self.tube(steel, [V(x, y - .004, z), V(x, y + .014 * s, z)], .017 * s, 10, (False, True))
        name = f"ciws_{self._number('ciws_')}"
        top = y + .014 * s
        self.part(name, pivot=(x, top, z))
        self.box(steel, (x, top + .008 * s, z), (.030 * s, .016 * s, .024 * s))
        self.tube(house, [V(x, top + .014 * s, z - .002 * s * facing), V(x, top + .036 * s, z - .002 * s * facing),
                          V(x, top + .046 * s, z - .002 * s * facing), V(x, top + .050 * s, z - .002 * s * facing)],
                  [.012 * s, .012 * s, .008 * s, .001], 10)
        self.tube(band, [V(x, top + .022 * s, z - .002 * s * facing), V(x, top + .026 * s, z - .002 * s * facing)],
                  .0126 * s, 10)
        spin = name.replace("ciws", "gatling")
        muzzle = V(x, top + .008 * s, z + .012 * s * facing)
        self.parents[spin] = name
        self.part(spin, pivot=muzzle)
        for k in range(5):
            a = math.tau * k / 5
            off = V(math.cos(a), math.sin(a), 0) * .0058 * s
            self.tube(gun, [muzzle + off, muzzle + off + V(0, 0, .036 * s * facing)], .0026 * s, 5, (False, True))
        for d in (.012, .032):
            self.tube(house, [muzzle + V(0, 0, d * s * facing), muzzle + V(0, 0, (d + .004) * s * facing)], .0095 * s, 10,
                      (True, True))
        self.current = before

    def cut_deck(self, x0, x1, z0, z1, deck, floor, wall="dark", bottom="iron", edge="steel", well=True):
        """Cuts a deck elevator out of the hull: the deck (and what is painted on it) within the rectangle goes to the
        current elevator part, with a well under it down to `floor` (a deck-edge elevator,
        `well=False`, gets neither well nor edges). Nothing
        looks different until it moves."""
        lift = self.current
        wall, bottom, edge = self._cells(wall, bottom, edge)
        for material, store in list(self.parts["hull"].items()):
            data = np.column_stack([np.concatenate(store[0]), np.concatenate(store[1]), np.concatenate(store[2]),
                                    np.concatenate(store[3]), np.concatenate(store[6])])
            kept, moved = [], []
            for tri in np.concatenate(store[4]):
                poly = data[tri]
                if poly[:, 1].max() < floor:
                    kept.append(poly)
                    continue
                for axis, bound, sign in ((0, x0, 1), (0, x1, -1), (2, z0, 1), (2, z1, -1)):
                    poly, out = _split(poly, axis, bound, sign)
                    if len(out) >= 3:
                        kept.append(out)
                    if len(poly) < 3:
                        break
                if len(poly) >= 3:
                    height = poly[:, 1].mean()
                    if height >= deck - .0025:
                        moved.append(poly)
                    elif height <= floor:
                        kept.append(poly)
            self.parts["hull"][material] = _store(kept, self)
            if moved:
                self.parts[lift][material] = _merge(self.parts[lift].get(material), _store(moved, self))
        if not well:  # the caller builds the platform's own sides
            return
        # the platform's edges, and the well it goes down into
        for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
            q = [V(a[0], deck - .009, a[1]), V(b[0], deck - .009, b[1]), V(b[0], deck - .0006, b[1]),
                 V(a[0], deck - .0006, a[1])]
            self.poly(edge, q)
            self.poly(edge, q[::-1])
        self.part("hull")
        for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
            q = [V(a[0], floor, a[1]), V(b[0], floor, b[1]), V(b[0], deck - .001, b[1]), V(a[0], deck - .001, a[1])]
            self.poly(wall, q)
            self.poly(wall, q[::-1])
        self.poly(bottom, [V(x0, floor, z0), V(x0, floor, z1), V(x1, floor, z1), V(x1, floor, z0)])
        self.part(lift)

    def funnel_mouth(self, at):
        """A marker at the top of a smokestack, where the game lets its smoke out (src/Ariel.Godot/Ships/FunnelSmoke.cs)."""
        count = sum(name.startswith("funnel_") for name, _ in self.markers.get(self.current, []))
        self.marker(f"funnel_{count + 1}", at)

    def exhaust(self, style, at, radius, length, toward=(0, 0, -1)):
        """A nozzle for the game's engine exhaust (src/Ariel.Godot/Exhaust/ExhaustRig.cs, which lists the styles): a
        marker at the nozzle's mouth whose +Z points the way the gas goes, scaled to the nozzle's radius and the plume's
        length."""
        name = f"exhaust_{style}_{len(self.aims) + 1}"
        self.marker(name, at)
        self.aims[name] = (unit(np.asarray(toward, float)), radius, length)

    def muzzles(self, at):
        """Muzzle markers for both sides of a hull: at(side) gives the places of one side, port (+1) then starboard (-1)."""
        for side, name in ((1, "port"), (-1, "starboard")):
            for i, p in enumerate(at(side)):
                self.marker(f"muzzle_{name}_{i + 1}", p)

    def _emit(self, cell, p, n, uv, shade, tris, sway=None):
        material = MATERIAL_OF.get(cell, "hull")
        store = self.parts.setdefault(self.current, {}).setdefault(material, [[], [], [], [], [], 0, []])
        store[6].append(np.zeros((len(p), 2)) if sway is None else np.asarray(sway, float))
        store[0].append(p)
        store[1].append(n)
        store[2].append(uv)
        store[3].append(shade)
        store[4].append(np.asarray(tris) + store[5])
        store[5] += len(p)
        self.count += len(tris)

    def poly(self, cell, pts, uvs=None, shade=1.0, sway=None):
        """A flat convex polygon, counter-clockwise seen from its front."""
        pts = np.asarray(pts, float)
        normal = sum((np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))), np.zeros(3))
        if np.linalg.norm(normal) < 1e-12:
            return
        normal = unit(normal)
        if uvs is None:
            a = unit(np.cross(V(0, 1, 0), normal)) if abs(normal[1]) < 0.9 else V(1, 0, 0)
            b = np.cross(normal, a)
            flat = np.stack([pts @ a, pts @ b], 1)
            flat -= flat.min(0)
            # small parts take a small patch of their cell, at one scale
            uvs = np.minimum(flat / 0.45, 1)
        uvs = np.asarray(uvs, float)
        shades = np.broadcast_to(shade, len(pts)).astype(float)
        self._emit(cell, pts, np.tile(normal, (len(pts), 1)), uv_of(cell, uvs[:, 0], uvs[:, 1]), shades,
                   [(0, i, i + 1) for i in range(1, len(pts) - 1)], sway)

    def grid(self, cell, pts, uvs, shade=None, flip=False, smooth=True):
        """A rows x cols sheet of points; with flip False the front is along d(col) x d(row)."""
        pts = np.asarray(pts, float)
        rows, cols = pts.shape[:2]
        shade = np.ones((rows, cols)) if shade is None else np.asarray(shade, float)
        du = np.gradient(pts, axis=1)
        dv = np.gradient(pts, axis=0)
        n = np.cross(du, dv)
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
        if flip:
            n = -n
        tris = []
        for r in range(rows - 1):
            for c in range(cols - 1):
                a, b, d, e = r * cols + c, r * cols + c + 1, (r + 1) * cols + c, (r + 1) * cols + c + 1
                for t in ((a, b, e), (a, e, d)):
                    q = pts.reshape(-1, 3)[list(t)]
                    if np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) > 1e-10:
                        tris.append(t[::-1] if flip else t)
        uvs = np.asarray(uvs, float)
        self._emit(cell, pts.reshape(-1, 3), n.reshape(-1, 3), uv_of(cell, uvs[..., 0], uvs[..., 1]).reshape(-1, 2),
                   shade.reshape(-1), tris)

    def box(self, cell, centre, size, axes=None, shade=1.0, skip=()):
        centre = np.asarray(centre, float)
        axes = np.eye(3) if axes is None else np.asarray(axes, float)
        h = [axes[i] * size[i] / 2 for i in range(3)]
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            for s in (1, -1):
                if (i, s) in skip:
                    continue
                c = centre + h[i] * s
                q = [c - h[j] - h[k], c + h[j] - h[k], c + h[j] + h[k], c - h[j] + h[k]]
                if s < 0:
                    q = q[::-1]
                self.poly(cell, q, shade=shade)

    def tube(self, cell, path, radii, sides=6, caps=(False, False), shade=1.0, turn=0.0, sway=None):
        """A swept polygon along path, flat faced. `sway` gives each path point's billow, for an edge of a sail."""
        if self.plating and cell in self.plating.seams and np.max(radii) <= .0025:
            return
        path = np.asarray(path, float)
        radii = np.broadcast_to(radii, len(path))
        rings = []
        for i, p in enumerate(path):
            d = unit(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
            ref = V(0, 1, 0) if abs(d[1]) < 0.95 else V(1, 0, 0)
            a = unit(np.cross(ref, d))
            b = np.cross(d, a)
            rings.append([p + (a * math.cos(t) + b * math.sin(t)) * radii[i]
                          for t in (turn + math.tau * k / sides for k in range(sides))])
        for i in range(len(path) - 1):
            for k in range(sides):
                m = (k + 1) % sides
                q = [rings[i][k], rings[i][m], rings[i + 1][m], rings[i + 1][k]]
                u0, v0 = (self.count % 7) / 10, i / max(len(path) - 1, 1)
                self.poly(cell, q, uvs=[(u0, v0), (u0 + .2, v0), (u0 + .2, v0 + .3), (u0, v0 + .3)], shade=shade,
                          sway=None if sway is None else [sway[i], sway[i], sway[i + 1], sway[i + 1]])
        for end, ring in ((0, rings[0][::-1]), (-1, rings[-1])):
            if caps[end]:
                self.poly(cell, ring, shade=shade, sway=None if sway is None else [sway[end]] * sides)

    def cone(self, cell, a, b, r, sides=6):
        self.tube(cell, [a, b], [r, 0.0005], sides)

    # ------------------------------------------------------------------ common fittings
    def cannon(self, at, direction, length=0.055, radius=0.011, sides=7):
        at, d = np.asarray(at, float), unit(np.asarray(direction, float))
        self.tube("iron", [at, at + d * length * .75, at + d * length * .76, at + d * length],
                  [radius, radius * .82, radius * 1.15, radius * 1.15], sides)
        tip = at + d * length
        ref = unit(np.cross(V(0, 1, 0), d))
        up = np.cross(d, ref)
        self.poly("dark", [tip + (ref * math.cos(t) + up * math.sin(t)) * radius * 1.15
                           for t in (math.tau * k / sides for k in range(sides))])

    def mast(self, x, z, foot, top, radius, nest, finial=True):
        self.tube("mast", [V(x, foot, z), V(x, nest, z), V(x, top, z)], [radius, radius * .72, radius * .4], 7)
        for y in (foot + (nest - foot) * .28, foot + (nest - foot) * .62):
            self.tube("gold", [V(x, y, z), V(x, y + .014, z)], radius * 1.12, 7)
        self.tube("gold", [V(x, nest - .012, z), V(x, nest + .020, z)], [radius * 1.6, radius * 2.7], 8, (True, False))
        self.tube("gold", [V(x, nest + .020, z), V(x, nest + .034, z)], radius * 2.9, 8, (True, True))
        self.tube("dark", [V(x, nest + .034, z), V(x, nest + .046, z)], radius * 2.1, 8, (False, True))
        if finial:
            self.tube("gold", [V(x, top - .008, z), V(x, top + .012, z)], [radius * .9, radius * .9], 6, (True, True))
            self.cone("iron", V(x, top + .012, z), V(x, top + .05, z), radius * .45)

    def rope(self, a, b, r=0.0022):
        self.tube("rope", [a, b], r, 3)

    def ratlines(self, head, foot_a, foot_b, rungs=7):
        head, a, b = (np.asarray(p, float) for p in (head, foot_a, foot_b))
        self.rope(head, a, .0028)
        self.rope(head, b, .0028)
        for i in range(1, rungs + 1):
            t = i / (rungs + 1)
            self.rope(a + (head - a) * t, b + (head - b) * t, .0018)

    def sail(self, corners, belly, lower=None, lower_cell="bluecloth", cell="sail", nu=10, nv=8, stripes=None,
             pin=loose_foot):
        """corners: top0, top1, bottom1, bottom0. The sheet bellies along `belly`. lower(u) is the height to which the foot
        is painted lower_cell; stripes is (v0, v1, cell) painting one band across."""
        t0, t1, b1, b0 = (np.asarray(c, float) for c in corners)
        belly = np.asarray(belly, float)
        sway = billow(belly, pin)

        def at(u, v):
            top, low = t0 + (t1 - t0) * u, b0 + (b1 - b0) * u
            return low + (top - low) * v + belly * math.sin(math.pi * u) * math.sin(math.pi * min(v * .85 + .08, 1))

        us, vs = np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)
        bands = [(lambda u: 0.0, lambda u: 1.0, cell, nv)]
        if lower is not None:
            bands = [(lambda u: 0.0, lower, lower_cell, nv // 2), (lower, lambda u: 1.0, cell, nv // 2 + 1)]
        if stripes is not None:
            a0, a1, stripe = stripes
            bands = [(lambda u: 0.0, lambda u: a0, cell, 3), (lambda u: a0, lambda u: a1, stripe, 2),
                     (lambda u: a1, lambda u: 1.0, cell, 3)]
        for lo, hi, name, rows in bands:
            for j in range(rows):
                for i in range(nu):
                    def corner(u, k):
                        return (u, lo(u) + (hi(u) - lo(u)) * k / rows)
                    q = [corner(us[i], j), corner(us[i + 1], j), corner(us[i + 1], j + 1), corner(us[i], j + 1)]
                    for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                        pts = [at(*p) for p in tri]
                        if np.linalg.norm(np.cross(pts[1] - pts[0], pts[2] - pts[0])) < 1e-8:
                            continue
                        normals = [unit(np.cross(at(min(u + .01, 1), v) - at(max(u - .01, 0), v),
                                                 at(u, min(v + .01, 1)) - at(u, max(v - .01, 0)))) for u, v in tri]
                        self._emit(name, np.array(pts), np.array(normals),
                                   uv_of(name, np.array([p[0] for p in tri]), np.array([p[1] for p in tri])),
                                   np.ones(3), [(0, 1, 2)], [sway(*p) for p in tri])
        # a seam rope round the edge
        for edge in ([(0, v) for v in vs[::2]], [(1, v) for v in vs[::2]], [(u, 0) for u in us[::2]]):
            self.tube("rope", [at(*p) for p in edge], .0018, 3, sway=[sway(*p) for p in edge])

    # ------------------------------------------------------------------ writing
    def write(self, path: Path) -> int:
        glb = Glb()
        glb.doc["asset"]["generator"] = "ship builder"
        texture = glb.image_texture(atlas(), "atlas")
        materials = {}

        def material(name):
            if name not in materials:
                entry = {"name": name, "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": texture}, "metallicFactor": 0.0, "roughnessFactor": 0.8}}
                if name == "owner":
                    # painted near white and tinted here, so the game can give it each player's colour
                    entry["pbrMetallicRoughness"]["baseColorFactor"] = [0.012, 0.19, 0.69, 1.0]
                if name in ("cloth", "owner"):
                    entry["doubleSided"] = True
                if name == "drive":  # a fusion drive's cool light (kit_future.cool_drives)
                    entry["emissiveTexture"] = {"index": texture}
                    entry["emissiveFactor"] = [0.45, 0.7, 1.0]
                if name == "lantern":
                    entry["emissiveTexture"] = {"index": texture}
                    entry["emissiveFactor"] = [0.8, 0.65, 0.4]
                glb.doc["materials"].append(entry)
                materials[name] = len(glb.doc["materials"]) - 1
            return materials[name]

        low = min(float(np.concatenate(s[0])[:, 1].min()) for m in self.parts.values() for s in m.values())
        nodes = []
        for name, surfaces in self.parts.items():
            pivot = self.pivots.get(name, np.zeros(3))
            moved = pivot - V(0, low, 0) if name in self.pivots else pivot
            primitives = []
            billows = any(np.any(a) for s in surfaces.values() for a in s[6])
            for mat, (p, n, uv, shade, tris, count, sway) in surfaces.items():
                p = (np.concatenate(p) - pivot).astype(np.float32)
                if name not in self.pivots:
                    p[:, 1] -= low
                shade = np.clip(np.concatenate(shade), 0, 1)
                attributes = {
                    "POSITION": glb.accessor(p, "VEC3", target=34962, bounds=True),
                    "NORMAL": glb.accessor(np.concatenate(n), "VEC3", target=34962),
                    "TEXCOORD_0": glb.accessor(np.concatenate(uv), "VEC2", target=34962),
                    "COLOR_0": glb.accessor(np.stack([shade] * 3 + [np.ones(count)], 1), "VEC4", target=34962)}
                if billows:
                    attributes["TEXCOORD_1"] = glb.accessor(np.concatenate(sway).astype(np.float32), "VEC2", target=34962)
                primitives.append({"attributes": attributes, "material": material(mat),
                                   "indices": glb.accessor(np.concatenate(tris).reshape(-1), "SCALAR",
                                                           dtype="<u2" if count < 65536 else "<u4", target=34963)})
            glb.doc["meshes"].append({"name": name, "primitives": primitives})
            nodes.append({"name": name, "mesh": len(glb.doc["meshes"]) - 1,
                          "translation": [float(v) for v in moved]})
        tops = len(nodes)
        for i, name in enumerate(list(self.parts)):
            origin = self.pivots.get(name, V(0, low, 0))
            for marker, at in self.markers.get(name, []):
                nodes[i].setdefault("children", []).append(len(nodes))
                node = {"name": marker, "translation": [float(v) for v in at - origin]}
                if marker in self.aims:
                    d, radius, length = self.aims[marker]
                    # the shortest turn from +Z onto d
                    q = V(-d[1], d[0], 0, 1 + d[2]) if d[2] > -0.999999 else V(0, 1, 0, 0)
                    node["rotation"] = [float(v) for v in q / np.linalg.norm(q)]
                    node["scale"] = [radius, radius, length]
                nodes.append(node)
        glb.doc["nodes"] = nodes
        glb.doc["scenes"] = [{"nodes": list(range(tops))}]
        glb.write(path)
        if self.parents:
            nest(path, self.parents)
        print(f"{path.name}: {self.count} triangles, raised by {-low:.4f}, parts {list(self.parts)}")
        return self.count


def _split(poly, axis, bound, sign):
    """A polygon of vertex rows (position first) cut by a plane: what is on the inner side, and what is outside."""
    inside, outside = [], []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        da, db = (a[axis] - bound) * sign, (b[axis] - bound) * sign
        (inside if da >= 0 else outside).append(a)
        if (da >= 0) != (db >= 0):
            cut = a + (b - a) * (da / (da - db))
            inside.append(cut)
            outside.append(cut)
    return np.array(inside), np.array(outside)


def _store(polys, ship):
    """Polygons of vertex rows as a material's store, as Ship._emit keeps it."""
    out, count = [[], [], [], [], [], 0, []], 0
    for poly in polys:
        for at, part in ((0, slice(0, 3)), (1, slice(3, 6)), (2, slice(6, 8))):
            out[at].append(poly[:, part])
        out[3].append(poly[:, 8])
        out[6].append(poly[:, 9:11])
        out[4].append(np.array([(0, i, i + 1) for i in range(1, len(poly) - 1)]) + count)
        count += len(poly)
    out[5] = count
    return out


def _merge(a, b):
    if a is None:
        return b
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2], a[3] + b[3], a[4] + [t + a[5] for t in b[4]], a[5] + b[5], a[6] + b[6]]


def nest(path: Path, parents: dict[str, str]):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    rest = data[20 + size:]
    nodes = doc["nodes"]
    index = {n["name"]: i for i, n in enumerate(nodes)}
    origin = {n: np.array(nodes[i]["translation"]) for n, i in index.items()}
    top = doc["scenes"][0]["nodes"]
    for child, parent in parents.items():
        c, p = index[child], index[parent]
        nodes[c]["translation"] = [float(v) for v in origin[child] - origin[parent]]
        nodes[p].setdefault("children", []).append(c)
        top.remove(c)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    head = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(body) + len(rest)) + struct.pack("<I4s", len(body), b"JSON")
    path.write_bytes(head + body + rest)


class Hull:
    """A lofted hull. Curves are given as (z, value) points and read smoothly between them.

    t runs 0 at the keel to 1 at the sheer (the top of the side)."""

    def __init__(self, stern, bow, half, keel, sheer, section):
        self.stern, self.bow = stern, bow
        self._half, self._keel, self._sheer = half, keel, sheer
        self.section = section

    @staticmethod
    def curve(points, z):
        zs, vs = np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)
        i = int(np.clip(np.searchsorted(zs, z) - 1, 0, len(zs) - 2))
        slopes = np.gradient(vs, zs)
        h = zs[i + 1] - zs[i]
        s = float(np.clip((z - zs[i]) / h, 0, 1))
        return float((2 * s**3 - 3 * s**2 + 1) * vs[i] + (s**3 - 2 * s**2 + s) * h * slopes[i]
                     + (-2 * s**3 + 3 * s**2) * vs[i + 1] + (s**3 - s**2) * h * slopes[i + 1])

    def half(self, z):
        return max(self.curve(self._half, z), 0.004)

    def keel(self, z):
        return max(self.curve(self._keel, z), 0.0)

    def sheer(self, z):
        return self.curve(self._sheer, z)

    def point(self, z, t, side, out=0.0):
        k, s = self.keel(z), self.sheer(z)
        f = float(np.interp(t, [p[0] for p in self.section], [p[1] for p in self.section]))
        return V(side * (self.half(z) * f + out), k + (s - k) * t, z)

    def stations(self, n=26, z0=None, z1=None):
        z0 = self.stern if z0 is None else z0
        z1 = self.bow if z1 is None else z1
        return np.linspace(z0, z1, n)

    def band(self, ship, cell, t0, t1, z0=None, z1=None, n=26, steps=2, out=0.0, shade=None):
        zs, ts = self.stations(n, z0, z1), np.linspace(t0, t1, steps + 1)
        plating = ship.plating
        if plating and plating.takes(cell):
            self._plated(plating, cell, t0, t1, zs[0], zs[-1], out, shade)
            return
        for side in (1, -1):
            pts = [[self.point(z, t, side, out) for z in zs] for t in ts]
            uvs = [[((z - self.stern) / (self.bow - self.stern), t) for z in zs] for t in ts]
            sh = [[(0.62 + 0.38 * min(t / 0.55, 1)) if shade is None else shade for _ in zs] for t in ts]
            # +X faces +x: d(col) = +z, d(row) = up, z x y = -x, so port flips
            ship.grid(cell, pts, uvs, sh, flip=side > 0)

    def _plated(self, plating, cell, t0, t1, z0, z1, out, shade):
        height = self.point(0, t1, 1)[1] - self.point(0, t0, 1)[1]
        rows = np.linspace(t0, t1, max(round(height / (plating.look.panel * .9)), 1) + 1)
        cuts = plating.columns(z0, z1)
        tone = (lambda z, t: 0.62 + 0.38 * min(t / 0.55, 1)) if shade is None else shade
        for side in (1, -1):
            for a, b in zip(cuts[:-1], cuts[1:]):
                for low, high in zip(rows[:-1], rows[1:]):
                    plating.patch(cell, lambda z, t: self.point(z, t, side, out), (a, b), (low, high), V(side, 0, 0),
                                  shade=tone)

    def strip(self, ship, cell, t, radius, z0=None, z1=None, n=22, out=0.002, lift=0.0, sides=4):
        for side in (1, -1):
            path = [self.point(z, t, side, out) + V(0, lift, 0) for z in self.stations(n, z0, z1)]
            ship.tube(cell, path, radius, sides, (True, True), turn=math.pi / 4)

    def close_end(self, ship, cell, z, ts, facing):
        """The flat end across the hull at z; facing -1 looks aft, +1 forward."""
        for a, b in zip(ts[:-1], ts[1:]):
            q = [self.point(z, a, 1), self.point(z, a, -1), self.point(z, b, -1), self.point(z, b, 1)]
            if facing > 0:
                q = q[::-1]
            shade = 0.62 + 0.38 * min(a / .55, 1)
            plating = ship.plating
            if plating and plating.takes(cell):
                # set in by its own lift, so that no edge of it shows past the ends of the side plates
                sunk = [p - V(0, 0, facing * plating.lift) for p in q]
                if plating.face(cell, sunk, V(0, 0, facing), shade):
                    continue
            ship.poly(cell, q, uvs=[(0, a), (1, a), (1, b), (0, b)], shade=shade)

    def deck(self, ship, cell, drop, z0=None, z1=None, n=26, inset=0.008):
        zs = self.stations(n, z0, z1)
        plating = ship.plating
        if plating and plating.takes(cell):
            def at(z, x):
                p = self.point(z, 1 - drop, 1)
                return V(x * max(p[0] - inset, 0), p[1], z)

            plating.deck(cell, at, zs[0], zs[-1])
            return
        xs = np.linspace(1, -1, 5)
        pts = [[V(x * max(self.point(z, 1 - drop, 1)[0] - inset, 0), self.point(z, 1 - drop, 1)[1], z) for z in zs]
               for x in xs]
        uvs = [[((x + 1) / 2, (z - self.stern) / (self.bow - self.stern)) for z in zs] for x in xs]
        sh = [[0.82 if abs(x) == 1 else 1.0 for _ in zs] for x in xs]
        # d(col) = +z, d(row) = -x: z x (-x) = -y, so flip
        ship.grid(cell, pts, uvs, sh, flip=True)
