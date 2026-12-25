"""The shared armour panels on a steel ship: `plate_ship(ship, unit, extents)`, called before the first piece is built,
turns the hull, its painted areas, deckhouses and turrets built after it into panel_plates panels.

Hull plates are curved panels that keep the hull's own smooth normals. Their seams are cut into the hull rather than
their faces raised off it, so portholes, strips and fittings stay where they were placed. Planked cells stay as painted.
"""
from __future__ import annotations

import math
import sys

import numpy as np

import panel_plates
import shipkit
from shipkit import V

PLAIN = ("planks", "deck")  # patterns of wood, which takes no armour
WALL = .012  # a wall or roof narrower than this stays a plain face
RIVETED = 5.8  # rivet radii a plate must be across to take rivets
FLAT = .0008  # how proud a plate stands on a faceted ship
SIDES = 10  # a prism with more sides is round: a funnel, a ring, a drum


class Plating:
    def __init__(self, ship, unit, extents):
        self.ship, self.sides = ship, SIDES
        self.look = panel_plates.matched(unit, extents).abutting()
        self.lift = self.look.lift
        for name, (cx, cy, colour, pattern) in list(shipkit.CELLS.items()):
            if pattern in ("plate", "flat") and name not in ("glass", "dark"):
                shipkit.CELLS[name] = (cx, cy, colour, "metal")
        self.rivet = "steel" if "steel" in shipkit.CELLS else "mast"
        self.look.skin["rivet_cell"] = self.rivet
        self.seams = set()  # cells whose hair-thin tubes stand for seams, which the plates draw themselves
        future = sys.modules.get("kit_future")
        if future:
            self.seams.add("rope")  # kit_future's seam grey
            future.PLATED = True  # the geometry carries the seams: none are painted as well
            # its flat faces carry paint and fittings a hair above them, so plates there stand lower than that
            self.look.skin["lift"] = self.look.block["lift"] = FLAT

    def flatten(self, rivet):
        """For a kit that lays windows and fittings a hair above its walls: plates stand lower, with rivets of `rivet`."""
        self.rivet = self.look.skin["rivet_cell"] = rivet
        self.look.skin["lift"] = self.look.block["lift"] = FLAT
        # the owner's colour is planks on a wooden ship and plating on a steel one
        shipkit.CELLS["blue"] = (*shipkit.CELLS["blue"][:3], "metal")

    def takes(self, cell):
        return shipkit.CELLS[cell][3] not in PLAIN and cell not in ("glass", "dark", "glow", "drive")

    def columns(self, z0, z1, length=None):
        """z0..z1 cut into panels of about the mech's length; the cuts fall on one grid, so seams line up."""
        length = length or self.look.panel * 1.15
        first, last = math.floor(z0 / length) + 1, math.ceil(z1 / length) - 1
        cuts = [i * length for i in range(first, last + 1) if z0 + length * .4 < i * length < z1 - length * .4]
        return [z0, *cuts, z1]

    def patch(self, cell, f, u, v, hint, shade=1.0, lift=None, sink=None, nu=4, nv=3):
        """One curved panel of the surface f(u, v). Its face stands on the surface and its rim is cut in by `sink`."""
        look = self.look
        lift = self.lift if lift is None else lift
        mid = (v[0] + v[1]) / 2, (u[0] + u[1]) / 2
        across = np.linalg.norm(f(mid[1], v[1]) - f(mid[1], v[0]))
        along = np.linalg.norm(f(u[1], mid[0]) - f(u[0], mid[0]))
        riveted = min(across, along) >= RIVETED * look.skin["rivet"]
        panel_plates.curved(self.ship, cell, f, u, v, hint=hint, nu=nu, nv=nv, width=look.skin["width"],
                            seam=look.skin["seam"], lift=lift, sink=lift if sink is None else sink,
                            edge=look.skin["edge"], rivet=look.skin["rivet"], corners=riveted, bevelled=True,
                            rivet_cell=self.rivet, uv=(.3, .7), shade=shade)

    def raised(self, cell, point, z0, z1, t0, t1, slant, lift, side):
        """Plates standing `lift` off a hull given as point(z, t, side, out), over z0..z1 and profile height t0..t1, the
        ends leaning so that the top edge stands `slant` further along z. Their rims lie on the hull."""
        def at(u, f):
            return point(z0 + slant * f + (z1 - z0) * u, t0 + (t1 - t0) * f, side, lift)

        rise = max(lift - .0006, 0)
        count = max(round((z1 - z0) / (self.look.panel * 1.15)), 1)
        for i in range(count):
            self.patch(cell, at, (i / count, (i + 1) / count), (0, 1), V(side, 0, 0), lift=rise, sink=rise)

    def deck(self, cell, point, z0, z1):
        """A steel deck, point(z, x) with x -1..1 across it, as two rows of plates."""
        cuts = self.columns(z0, z1)
        for a, b in zip(cuts[:-1], cuts[1:]):
            for x0, x1 in ((-1, 0), (0, 1)):
                self.patch(cell, point, (a, b), (x0, x1), V(0, 1, 0))

    def face(self, cell, pts, out, shade=1.0):
        """A flat polygon as one plate, riveted if it is wide enough; False if it is too narrow for a seam."""
        pts = [np.asarray(p, float) for p in pts]
        pts = [p for i, p in enumerate(pts) if np.linalg.norm(p - pts[i - 1]) > 1e-5]
        if len(pts) < 3:
            return False
        mid = sum(pts) / len(pts)
        short = 2 * min(np.linalg.norm(np.cross(b - a, mid - a)) / np.linalg.norm(b - a)
                        for a, b in zip(pts, pts[1:] + pts[:1]))
        if short < WALL:
            return False
        look = self.look
        rivet = look.skin["rivet"]
        # a small disc's many short sides would crowd it with heads
        edge = min(np.linalg.norm(b - a) for a, b in zip(pts, pts[1:] + pts[:1]))
        studded = short >= RIVETED * rivet and edge >= 4 * rivet
        style = look.skin if studded else look.block | {"rivets": 0}
        panel_plates.plate(self.ship, cell, pts, out, shade=shade, grain=look.grain, **style)
        return True

    def quad(self, cell, quad, out, shade=1.0):
        """A wall or deck quad cut into plates; False as face()."""
        a, b, c, d = (np.asarray(p, float) for p in quad)
        if min(max(np.linalg.norm(b - a), np.linalg.norm(c - d)), max(np.linalg.norm(c - b), np.linalg.norm(d - a))) < WALL:
            return False
        panel_plates.tiled(self.ship, cell, [a, b, c, d], out, self.look.panel * 1.15,
                           face=lambda ship, *args, **kw: self.face(*args, **kw), shade=shade)
        return True

    def rivet_ring(self, outline, y, count=None, proud=.0006):
        """Rivet heads round a drum of the closed (x, z) outline at height y."""
        pts = [np.array(p, float) for p in outline]
        mid = sum(pts) / len(pts)
        for p in pts[::max(len(pts) // (count or len(pts)), 1)]:
            n = (p - mid) / np.linalg.norm(p - mid)
            normal = V(n[0], 0, n[1])
            panel_plates.stud(self.ship, V(p[0], y, p[1]) + normal * proud, normal, self.look.skin["rivet"], self.rivet)


def plate_ship(ship, unit, extents):
    ship.plating = Plating(ship, unit, extents)
    return ship.plating
