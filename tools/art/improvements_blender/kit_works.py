"""Blender modelling kit of the industry and water improvements (run.py drives it).

A model is a list of parts. Each part is one top-level glTF node, seated by ImprovementRenderer on the terrain at its
own origin (so a building on a slope stands upright at its local ground height; on water the ground is sea level, y = 0).
A part named "ground..." tilts to the surface, and one named "nodecal..." gets no soft earth patch under it. Sizes are
world units (a hex tile has a corner radius of 1); keep a model within about 0.65 of the tile centre.

Coordinates here are the game's (+Y up, +Z toward the default camera, the model's front); P() turns them into Blender's.
A part's geometry is built in three meshes: the solid body, which the cutters are subtracted from (inset doors, windows,
louvres: their reveals take the cutter's surface), and the detail added after the cut (sills, frames, pipes, props).
Every face carries this kit's surface kind and an sRGB colour in its corners' colour attribute: rgb is the colour,
alpha is 1 - kind / KIND_STEPS, kinds paint (plaster, concrete, painted steel), rubble stone, ashlar, roof slate, timber boards,
brick, ribbed sheet metal, glass and glow (lamps, flames, energy). The export rewrites them into the shared contract
(surface.py, through SURFACES below) and bakes the ambient occlusion into the colour (OCCLUSION below), so recesses,
the undersides of eaves and the feet of walls are darker than open faces.
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

from . import surface

# This kit's surface kinds (SURFACES maps them onto the shared table).
PAINT, RUBBLE, ASHLAR, SLATE, WOOD, BRICK, METAL, GLASS, GLOW = range(9)
OWNER = 9  # paint the game colours by who owns the tile; its rgb is how much of that colour shows
# A corner's alpha is 1 - kind / KIND_STEPS, which must stay in 0..1: the colour layer clamps it.
KIND_STEPS = 16

FOOT = -0.06  # foundations reach this far below the seat point, so nothing floats on a slope
DEEP = -0.16  # for models valid on hills


def srgb(hex_colour: int) -> tuple[float, float, float]:
    return tuple(((hex_colour >> shift) & 0xFF) / 255 for shift in (16, 8, 0))


def tone(hex_colour: int) -> tuple[float, float, float]:
    """The colour a surface shows in the sun on a concept picture (sRGB), as the vertex colour that shows it in the game: its
    light value over the brightness of the game's sun on a flat top. For the parts of a weathered model (Part.weather),
    whose upright faces are lightened to match."""
    return tuple(min(1.0, (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) / 1.1) for c in srgb(hex_colour))


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def shade(rgb, f):
    return tuple(min(1.0, c * f) for c in rgb)


def P(x, y, z):
    """Game/glTF (+Y up, +Z front) to Blender (+Z up, -Y front)."""
    return Vector((x, -z, y))


class Builder:
    """Faces with a kind and a colour, in game coordinates, under a local transform (see Part.at)."""

    THIN_SIDES = 5
    thin = 0.0  # ropes, rails and cords under this radius (world units) get at most THIN_SIDES sides (see model)

    def __init__(self, part: "Part"):
        self.part = part
        self.bm = bmesh.new()
        self.colour = self.bm.loops.layers.float_color.new("Color")

    def sides(self, n, r):
        """How many sides a round bar of radius r gets where n are asked for."""
        return min(n, self.THIN_SIDES) if self.is_thin(r) else n

    def is_thin(self, r):
        return r * self.part.xf.to_scale()[0] < self.thin

    # --- painting -----------------------------------------------------------------------------------------------
    def smooth(self, faces):
        """Shade faces as one rounded surface; edges sharper than Part.CREASE stay edges."""
        for face in faces:
            if face is not None:
                face.smooth = True
        return faces

    def paint(self, faces, kind, rgb):
        value = (*rgb, 1.0 - kind / KIND_STEPS)
        for face in faces:
            for loop in face.loops:
                loop[self.colour] = value

    def stain(self, faces, rgb, size=(0.05, 0.05, 0.05), amount=0.6, level=0.0, seed=0.0, fade=None):
        """Blotch faces with another colour (rust, damp, faded paint): up to amount of it where a noise with patches of size
        (x, y up, z) rises above level. A tall narrow size makes streaks; fade = (y0, y1) lets them die away from y1 down
        to y0. The blotches are as fine as the faces' corners."""
        sx, sy, sz = size
        shift = Vector((self.part.random_offset + seed * 3.7, seed * 1.3, 0))
        for face in faces:
            for loop in face.loops:
                co = loop.vert.co
                t = (noise.noise(Vector((co.x / sx, co.y / sz, co.z / sy)) + shift) - level) * 3
                if fade is not None:
                    t *= max(0.0, min(1.0, (co.z - fade[0]) / (fade[1] - fade[0])))
                t = max(0.0, min(1.0, t)) * amount
                *old, a = loop[self.colour]
                loop[self.colour] = (*mix(old, rgb, t), a)
        return faces

    def verts(self, pts):
        m = self.part.xf
        return [self.bm.verts.new(m @ P(*p)) for p in pts]

    def face(self, pts, kind, rgb):
        vs = self.verts(pts)
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        self.paint([f], kind, rgb)
        return f

    # --- solids -------------------------------------------------------------------------------------------------
    def box(self, x0, x1, y0, y1, z0, z1, kind, rgb, top=None, bevel=0.0, bottom=False, taper=0.0):
        """An axis-aligned block (in the part's local frame). top = (kind, rgb) for the upper face; bevel chamfers
        its upright and top edges; taper pulls the top face in on every side."""
        t = taper
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
             (x0 + t, y1, z0 + t), (x1 - t, y1, z0 + t), (x1 - t, y1, z1 - t), (x0 + t, y1, z1 - t)]
        v = self.verts(c)
        quads = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        faces = []
        for i, q in enumerate(quads):
            if i == 0 and not bottom:
                continue
            faces.append(self.bm.faces.new([v[k] for k in q]))
        self._orient(faces, v)
        self.paint(faces, kind, rgb)
        if top is not None:
            self.paint([faces[0 if not bottom else 1]], *top)
        if bevel:
            self.part.bevels.append((self, [e for f in faces for e in f.edges if not self._at_bottom(e, v)], bevel))
        return faces

    def _at_bottom(self, edge, v):
        z = min(p.co.z for p in v)
        return all(abs(p.co.z - z) < 1e-6 for p in edge.verts)

    def _orient(self, faces, verts):
        centre = sum((p.co for p in verts), Vector()) / len(verts)
        for f in faces:
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - centre) < 0:
                f.normal_flip()

    def hull(self, pts, kind, rgb, top=None, top_cut=0.8, bevel=0.0):
        """A convex solid around points; faces whose normal points up more than top_cut take top = (kind, rgb)."""
        vs = self.verts(pts)
        out = bmesh.ops.convex_hull(self.bm, input=vs)
        for g in out["geom_interior"] + out["geom_unused"]:
            if isinstance(g, bmesh.types.BMVert) and g.is_valid and not g.link_faces:
                self.bm.verts.remove(g)
        faces = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace)]
        bmesh.ops.dissolve_limit(self.bm, angle_limit=0.01, verts=[], edges=list(dict.fromkeys(e for f in faces for e in f.edges)))
        faces = list(dict.fromkeys(f for v in vs if v.is_valid for f in v.link_faces))
        centre = sum((v.co for v in vs if v.is_valid), Vector()) / max(1, sum(1 for v in vs if v.is_valid))
        for f in faces:
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - centre) < 0:
                f.normal_flip()
        self.paint(faces, kind, rgb)
        if top is not None:
            self.paint([f for f in faces if f.normal.z > top_cut], *top)
        if bevel:
            self.part.bevels.append((self, [e for f in faces for e in f.edges], bevel))
        return faces

    def loft(self, rings, kind, rgb, cap0=True, cap1=True, top=None):
        """Faces between successive rings of equal length (lists of game points); caps close the first and last."""
        vr = [self.verts(r) for r in rings]
        n = len(rings[0])
        faces = []
        for a, b in zip(vr, vr[1:]):
            for i in range(n):
                j = (i + 1) % n
                quad = [a[i], a[j], b[j], b[i]]
                if quad[2] is quad[1] or (quad[2].co - quad[1].co).length < 1e-7:
                    quad = [a[i], a[j], b[i]]
                try:
                    faces.append(self.bm.faces.new(quad))
                except ValueError:
                    pass
        capped = []
        if cap0:
            capped.append(self.bm.faces.new(list(reversed(vr[0]))))
        if cap1:
            capped.append(self.bm.faces.new(vr[-1]))
        allv = [v for r in vr for v in r]
        self._orient(faces + capped, allv)
        self.paint(faces + capped, kind, rgb)
        if top is not None and cap1:
            self.paint([capped[-1]], *top)
        return faces + capped

    def cylinder(self, cx, cz, r0, r1, y0, y1, kind, rgb, n=12, caps=True, top=None, bottom=False, phase=0.0):
        """An upright drum or cone frustum (r1 at the top; r1 = 0 makes a cone)."""
        ring = lambda r, y: [(cx + math.cos(phase + i * math.tau / n) * r, y, cz + math.sin(phase + i * math.tau / n) * r)
                             for i in range(n)]
        if r1 <= 1e-6:
            vs = self.verts(ring(r0, y0))
            apex = self.verts([(cx, y1, cz)])[0]
            faces = [self.bm.faces.new([vs[i], vs[(i + 1) % n], apex]) for i in range(n)]
            if bottom:
                faces.append(self.bm.faces.new(list(reversed(vs))))
            self._orient(faces, vs + [apex])
            self.paint(faces, kind, rgb)
            return faces
        return self.loft([ring(r0, y0), ring(r1, y1)], kind, rgb, cap0=bottom, cap1=caps, top=top)

    def tube(self, a, b, r, kind, rgb, n=8, caps=True, r_end=None):
        """A round bar from game point a to b."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        n = self.sides(n, r)
        r_end = r if r_end is None else r_end
        rings = [[tuple(c + (side * math.cos(i * math.tau / n) + up * math.sin(i * math.tau / n)) * rr) for i in range(n)]
                 for c, rr in ((a, r), (b, r_end))]
        return self.loft(rings, kind, rgb, cap0=caps, cap1=caps)

    def facet(self, pts, out, kind, rgb):
        """One polygon turned to look along out, a game direction in the part's frame; corners that coincide are merged, and
        what then is no polygon is left out."""
        pts = [q for i, q in enumerate(pts) if (Vector(q) - Vector(pts[i - 1])).length > 1e-6]
        if len(pts) < 3:
            return None
        f = self.face(pts, kind, rgb)
        if f is not None:
            f.normal_update()
            if f.normal.dot(self.part.xf.to_3x3() @ P(*out)) < 0:
                f.normal_flip()
        return f

    def revolve(self, cx, cz, profile, n, paint, phase=0.0, smooth=False):
        """A shell turned about an upright axis from a profile of (radius, y) points, listed so the outside lies to the
        right of its run: up a wall, then inward over the top. paint(i, k) gives (kind, rgb) for sector i of band k.
        Returns the faces."""
        ring = [(math.cos(phase + i * math.tau / n), math.sin(phase + i * math.tau / n)) for i in range(n)]
        faces = []
        for k, ((r0, y0), (r1, y1)) in enumerate(zip(profile, profile[1:])):
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                pts = [(cx + a[0] * r0, y0, cz + a[1] * r0), (cx + b[0] * r0, y0, cz + b[1] * r0),
                       (cx + b[0] * r1, y1, cz + b[1] * r1), (cx + a[0] * r1, y1, cz + a[1] * r1)]
                mid = (a[0] + b[0], a[1] + b[1])
                f = self.facet(pts, (mid[0] * (y1 - y0), 2 * (r0 - r1), mid[1] * (y1 - y0)), *paint(i, k))
                if f is not None:
                    faces.append(f)
        return self.smooth(faces) if smooth else faces

    def revolve_z(self, cx, cy, profile, n, kind, rgb):
        """A shell turned about a level axis along Z, from a profile of (radius, z) points in order of z."""
        ring = [(math.cos(i * math.tau / n), math.sin(i * math.tau / n)) for i in range(n)]
        for k, ((r0, z0), (r1, z1)) in enumerate(zip(profile, profile[1:])):
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                pts = [(cx + a[0] * r0, cy + a[1] * r0, z0), (cx + b[0] * r0, cy + b[1] * r0, z0),
                       (cx + b[0] * r1, cy + b[1] * r1, z1), (cx + a[0] * r1, cy + a[1] * r1, z1)]
                mid = (a[0] + b[0], a[1] + b[1])
                self.smooth([self.facet(pts, (mid[0] * (z1 - z0), mid[1] * (z1 - z0), 2 * (r0 - r1)), kind, rgb(i, k))])

    def sweep(self, path, r, kind, rgb, n=8, caps=True, smooth=False, closed=False):
        """A round pipe along a path of game points, its section carried round the bends without twisting. r is its radius, or
        r(i) that at point i; rgb its colour, or rgb(i, k) that of side k after point i. closed joins the end to the start."""
        pts = [Vector(q) for q in path]
        count = len(pts)
        radius = r if callable(r) else lambda i: r
        n = self.sides(n, max(radius(i) for i in range(count)))
        colour = rgb if callable(rgb) else lambda i, k: rgb
        side, rings = None, []
        for i, c in enumerate(pts):
            before, after = (pts[i - 1], pts[(i + 1) % count]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, count - 1)])
            axis = (after - before).normalized()
            if side is None:
                side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0)))
            side = (side - axis * side.dot(axis)).normalized()
            up = side.cross(axis)
            rings.append([tuple(c + (side * math.cos(k * math.tau / n) + up * math.sin(k * math.tau / n)) * radius(i))
                          for k in range(n)])
        for i in range(count if closed else count - 1):
            a, b, mid = rings[i], rings[(i + 1) % count], (pts[i] + pts[(i + 1) % count]) / 2
            for k in range(n):
                j = (k + 1) % n
                quad = [a[k], a[j], b[j], b[k]]
                f = self.facet(quad, tuple(sum((Vector(q) for q in quad), Vector()) / 4 - mid), kind, colour(i, k))
                if smooth:
                    self.smooth([f])
        if caps and not closed:
            self.facet(rings[0], tuple(pts[0] - pts[1]), kind, colour(0, 0))
            self.facet(rings[-1], tuple(pts[-1] - pts[-2]), kind, colour(count - 2, 0))

    def hoop(self, centre, r, thick, kind, rgb, axis="y", n=24, m=8, arc=(0.0, math.tau)):
        """A round ring (a tyre, a hand wheel, a turn of rope) about an axis through centre, or the arc of one."""
        cx, cy, cz = centre
        if self.is_thin(thick):
            n = max(8, round(n * 0.75))
        whole = arc[1] - arc[0] > math.tau - 1e-6
        angles = [arc[0] + (arc[1] - arc[0]) * i / n for i in range(n if whole else n + 1)]
        spot = {"y": lambda c, s: (cx + c, cy, cz + s), "z": lambda c, s: (cx + c, cy + s, cz),
                "x": lambda c, s: (cx, cy + s, cz + c)}[axis]
        self.sweep([spot(math.cos(a) * r, math.sin(a) * r) for a in angles], thick, kind, rgb, n=m, smooth=True, closed=whole)

    def rope(self, path, r, light, dark, lay=0.02, n=6):
        """A laid rope along a path: short lengths, light and dark strands winding round it."""
        pts = [Vector(q) for q in path]
        fine = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            k = max(1, round((b - a).length / lay))
            fine += [a.lerp(b, i / k) for i in range(1, k + 1)]
        self.sweep(fine, r, PAINT, lambda i, k: dark if (i + k) % 3 == 0 else light, n=n, smooth=True)

    def block(self, a, b, w, h, kind, rgb, bevel=0.004, edge=None, long=0.0, up=(0, 1, 0), taper=1.0, skip_ends=False):
        """A chamfered bar from game point a to b, w across and h along up; its worn corners take the lighter edge colour. long
        cuts it into lengths of about that, so weathering can vary along it; taper scales its section at b."""
        a, b, up = Vector(a), Vector(b), Vector(up)
        axis = (b - a).normalized()
        if abs(axis.dot(up.normalized())) > 0.98:
            up = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        side = axis.cross(up).normalized()
        up = side.cross(axis)
        edge = edge or shade(rgb, 1.35)
        length = (b - a).length
        bevel = min(bevel, w * 0.3, h * 0.3, length * 0.3)

        def ring(s, inset):
            k = 1 + (taper - 1) * s / length
            W, H, c = w / 2 * k, h / 2 * k, bevel + inset
            pts = [(-W + c, -H + inset), (W - c, -H + inset), (W - inset, -H + c), (W - inset, H - c), (W - c, H - inset),
                   (-W + c, H - inset), (-W + inset, H - c), (-W + inset, -H + c)]
            return [tuple(a + axis * s + side * p + up * q) for p, q in pts]
        cuts = max(1, round((length - 2 * bevel) / long)) if long else 1
        stops = [(0.0, bevel * 0.7)] + [(bevel + (length - 2 * bevel) * i / cuts, 0.0) for i in range(cuts + 1)] + [(length, bevel * 0.7)]
        rings = [ring(*q) for q in stops]
        for i, (p, q) in enumerate(zip(rings, rings[1:])):
            end = i in (0, len(rings) - 2)
            mid = a + axis * (stops[i][0] + stops[i + 1][0]) / 2
            for k in range(8):
                quad = [p[k], p[(k + 1) % 8], q[(k + 1) % 8], q[k]]
                self.facet(quad, tuple(sum((Vector(v) for v in quad), Vector()) / 4 - mid), kind, edge if end or k % 2 else rgb)
        if not skip_ends:
            self.facet(rings[0], tuple(-axis), kind, rgb)
            self.facet(rings[-1], tuple(axis), kind, rgb)

    def slab(self, x0, x1, y0, y1, z0, z1, kind, rgb, bevel=0.004, edge=None, long=0.0):
        """A chamfered block between two corners, along its longer side (see block)."""
        cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        if x1 - x0 >= z1 - z0:
            self.block((x0, cy, cz), (x1, cy, cz), z1 - z0, y1 - y0, kind, rgb, bevel, edge, long)
        else:
            self.block((cx, cy, z0), (cx, cy, z1), x1 - x0, y1 - y0, kind, rgb, bevel, edge, long)

    def plate(self, outline, z0, z1, kind, rgb, bevel=0.005, edge=None, face=None):
        """An outline of (x, y) points, in order, of any shape, cut out of a plate from z0 to z1 with chamfered rims. rgb paints
        its rim, face its two flat sides (rgb when not given), edge the chamfers."""
        edge, face = edge or shade(rgb, 1.35), face or rgb
        n = len(outline)
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(outline, outline[1:] + outline[:1]))
        turn = 1 if area > 0 else -1
        normals = []
        for p, q in zip(outline, outline[1:] + outline[:1]):
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            normals.append(((q[1] - p[1]) / d * turn, -(q[0] - p[0]) / d * turn))

        def inset(c):
            pts = []
            for i, (x, y) in enumerate(outline):
                (ax, ay), (bx, by) = normals[i - 1], normals[i]
                k = 1 + ax * bx + ay * by
                pts.append((x - (ax + bx) / max(k, 0.4) * c, y - (ay + by) / max(k, 0.4) * c))
            return pts
        small = inset(bevel)
        for i, (nx, ny) in enumerate(normals):
            j = (i + 1) % n
            (ax, ay), (bx, by) = outline[i], outline[j]
            self.facet([(ax, ay, z0 + bevel), (bx, by, z0 + bevel), (bx, by, z1 - bevel), (ax, ay, z1 - bevel)], (nx, ny, 0), kind, rgb)
            for z, zz, out in ((z0 + bevel, z0, -1), (z1 - bevel, z1, 1)):
                self.facet([(ax, ay, z), (bx, by, z), (*small[j], zz), (*small[i], zz)], (nx, ny, out), kind, edge)
        for z, out in ((z0, -1), (z1, 1)):
            self.facet([(x, y, z) for x, y in small], (0, 0, out), kind, face)

    def boards(self, a, b, up, count, kind, tints, seam, gap=0.0025, rng=None):
        """A flat wall of count boards standing side by side from game point a to b, each as long as the vector up, in the
        tints in turn with a dark seam between them. The side seen with a on the left is its front."""
        a, b, up = Vector(a), Vector(b), Vector(up)
        run = b - a
        out, g = tuple(run.cross(up)), gap / run.length
        spot = lambda t, u: tuple(a + run * t + up * u)
        faces = []
        for k in range(count):
            t0, t1, t2 = k / count, (k + 1) / count - g, (k + 1) / count
            rgb = shade(tints[k % len(tints)], rng.uniform(0.93, 1.07) if rng else 1.0)
            for u, v, colour in ((t0, t1, rgb), (t1, t2, seam)):
                faces.append(self.facet([spot(u, 0), spot(v, 0), spot(v, 1), spot(u, 1)], out, kind, colour))
        return faces

    def bar(self, a, b, w, kind, rgb, h=None):
        """A square-section bar (w wide, h deep) from a to b."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(axis)
        h = w if h is None else h
        corners = [side * sx * w / 2 + up * sy * h / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return self.loft([[tuple(a + c) for c in corners], [tuple(b + c) for c in corners]], kind, rgb)

    def gable(self, x0, x1, z0, z1, y, rise, kind, rgb, end=None, over=0.02, thick=0.012, hip=0.0):
        """A pitched roof, ridge along X over the footprint x0..x1, z0..z1, eaves at height y, with thickness so the
        eaves show an edge. end = (kind, rgb) for the gable ends (none for a hipped roof)."""
        hw = (x1 - x0) / 2 + over
        cx = (x0 + x1) / 2
        hd = (z1 - z0) / 2 + over
        cz = (z0 + z1) / 2
        drop = over * rise / ((z1 - z0) / 2)
        e = y - drop
        rw = max(hw - hip, 0.001)
        # Upper surface and a slab under it, as one hull per slope so the eave edge shows a fascia.
        for s in (-1, 1):
            pts = [(cx - hw, e, cz + s * hd), (cx + hw, e, cz + s * hd), (cx - rw, y + rise, cz), (cx + rw, y + rise, cz),
                   (cx - hw, e - thick, cz + s * hd), (cx + hw, e - thick, cz + s * hd),
                   (cx - rw, y + rise - thick * 1.4, cz), (cx + rw, y + rise - thick * 1.4, cz)]
            self.hull(pts, kind, rgb)
        if end is not None and hip <= 0:
            for sx in (-1, 1):
                x = cx + sx * (hw - over)
                self.face([(x, y, z1), (x, y, z0), (x, y + rise - 0.001, cz)] if sx > 0 else
                          [(x, y, z0), (x, y, z1), (x, y + rise - 0.001, cz)], *end)
        return y + rise

    # --- composition ----------------------------------------------------------------------------------------------
    def absorb(self, mesh):
        """Append a Blender mesh (already in Blender coordinates, with a Color corner attribute)."""
        src = bmesh.new()
        src.from_mesh(mesh)
        layer = src.loops.layers.float_color.get("Color")
        vmap = {v: self.bm.verts.new(v.co) for v in src.verts}
        for f in src.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            for l_src, l_dst in zip(f.loops, nf.loops):
                l_dst[self.colour] = l_src[layer] if layer else (1, 1, 1, 1)
        src.free()


def face_point(face, at, u, y, d):
    """A point on the upright face "+z", "-z", "+x" or "-x" (the side of a body it looks out of) lying at coordinate
    at: u along the face (x for z faces, z for x faces), y up, d out of the face."""
    w = at + (1 if face[0] == "+" else -1) * d
    return (u, y, w) if face[1] == "z" else (w, y, u)


def face_box(builder, face, at, u0, u1, y0, y1, d0, d1, kind, rgb, **kw):
    """A block on an upright face: u0..u1 along it, y0..y1 up, d0..d1 out of it."""
    a, b = face_point(face, at, u0, y0, d0), face_point(face, at, u1, y1, d1)
    return builder.box(min(a[0], b[0]), max(a[0], b[0]), y0, y1, min(a[2], b[2]), max(a[2], b[2]), kind, rgb, **kw)


class Part:
    """One top-level node of a model: placed at (x, z) on the tile with a turn about the up axis (glTF yaw), and built
    scale times the size its coordinates give. With a parent (the name of another part) it is that part's child node, its
    origin at (x, lift, z) in the parent's frame: a piece that turns about a point above the ground, such as a gun's barrels
    about their trunnion. The game draws a child as part of its parent."""

    def __init__(self, name: str, x=0.0, z=0.0, yaw=0.0, seed=1, scale=1.0, parent: str | None = None, lift=0.0):
        self.name, self.offset, self.yaw = name, (x, z), yaw
        self.parent, self.lift = parent, lift
        self.xf = Matrix.Scale(scale, 4)
        self.bevels = []
        self.random = random.Random(seed)
        self.random_offset = seed * 7.31
        self.worn = None
        self.m = Builder(self)      # body, cut by the cutters
        self.cut = Builder(self)    # cutters
        self.d = Builder(self)      # detail, added after the cut

    class _Frame:
        def __init__(self, part, m):
            self.part, self.m = part, m

        def __enter__(self):
            self.saved = self.part.xf
            self.part.xf = self.part.xf @ self.m
            return self.part

        def __exit__(self, *exc):
            self.part.xf = self.saved

    def at(self, x=0.0, y=0.0, z=0.0, yaw=0.0, scale=1.0, roll=0.0):
        """with part.at(x, y, z, yaw): what is built inside is moved there and turned by yaw (glTF sense), after roll has
        turned it about +Z (+X toward up)."""
        return Part._Frame(self, Matrix.Translation(P(x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(-roll, 4, "Y")
                           @ Matrix.Scale(scale, 4))

    # --- weathering -----------------------------------------------------------------------------------------------
    CREASE = math.radians(38)  # smooth faces meeting at more than this keep a hard edge

    def weather(self, vary=0.12, size=0.09, foot=0.0, grime=None, dirt=0.6, fill=2.4):
        """Weather the finished part: its colours wander by vary over patches about size across, grime (a colour) gathers from
        the height foot down, up to dirt of the way, and upright and under faces are lightened by fill, since the game's
        shaded sides are far darker beside its sunlit tops than the concept pictures' are."""
        self.worn = (vary, size, foot, grime, dirt, fill)
        return self

    def _wear(self, builder):
        vary, size, foot, grime, dirt, fill = self.worn
        for face in builder.bm.faces:
            face.normal_update()
            lift = fill + (1 - fill) * max(0.0, min(1.0, (face.normal.z - 0.25) / 0.6))
            for loop in face.loops:
                *rgb, a = loop[builder.colour]
                if round((1 - a) * KIND_STEPS) == GLOW:
                    continue
                co = loop.vert.co
                near = noise.noise(co / size + Vector((self.random_offset, 0, 0)))
                k = lift * (1 + vary * 1.6 * near)
                k = min(k, 1 / max(*rgb, 1e-3))  # as bright as the colour goes without changing its hue
                rgb = [c * k for c in rgb]
                if grime is not None and co.z < foot:
                    t = min(1.0, (foot - co.z) / foot) * (0.75 + 0.8 * noise.noise(co / (size * 0.6)))
                    rgb = [c + (g * lift - c) * max(0.0, min(1.0, t)) * dirt for c, g in zip(rgb, grime)]
                loop[builder.colour] = (*(min(1.0, c) for c in rgb), a)

    # --- openings -------------------------------------------------------------------------------------------------
    def opening(self, face, u0, u1, y0, y1, depth, back=(GLASS, (0.12, 0.13, 0.15)), reveal=None, at=0.0,
                sill=None, frame=None, arch=False):
        """An inset in an upright face of the body. face is "+z", "-z", "+x" or "-x": the side of the body the face
        looks out of, at coordinate at; u runs along the face (x for z faces, z for x faces). The recess is depth deep,
        its back takes back = (kind, rgb) and its sides reveal (default: the back). sill = (kind, rgb) adds a ledge
        under it; frame = (kind, rgb, width) a raised surround. arch rounds the top."""
        reveal = reveal or back

        def pt(u, y, d):
            return face_point(face, at, u, y, d)

        top = y1
        outline = [(u0, y0), (u1, y0), (u1, y1), (u0, y1)]
        if arch:
            r = (u1 - u0) / 2
            top = y1 + r
            outline = [(u0, y0), (u1, y0)] + [((u0 + u1) / 2 + math.cos(a) * r, y1 + math.sin(a) * r)
                                              for a in (0, math.pi / 4, math.pi / 2, 3 * math.pi / 4, math.pi)]
        front = [pt(u, y, 0.05) for u, y in outline]
        rear = [pt(u, y, -depth) for u, y in outline]
        faces = self.cut.loft([rear, front], reveal[0], reveal[1], cap0=True, cap1=True)
        # The rear cap is the face the recess keeps as its back.
        self.cut.paint([faces[-2]], *back)
        if sill is not None:
            face_box(self.d, face, at, u0 - 0.006, u1 + 0.006, y0 - 0.008, y0, 0.0, 0.012, *sill)
        if frame is not None:
            kind, rgb, w = frame
            for (ua, ya, ub, yb) in ((u0 - w, y0, u0, top), (u1, y0, u1 + w, top), (u0 - w, top, u1 + w, top + w)):
                face_box(self.d, face, at, ua, ub, ya, yb, 0.0, 0.004, kind, rgb)

    def finish(self) -> bpy.types.Object:
        for builder, edges, width in self.bevels:
            edges = [e for e in dict.fromkeys(edges) if e.is_valid]
            if edges:
                bmesh.ops.bevel(builder.bm, geom=edges, offset=width, segments=1, affect="EDGES", clamp_overlap=True)
                # A chamfer face takes its corners' colours from the faces either side; give it one kind and colour,
                # so the shader never blends two surfaces across it.
                for face in builder.bm.faces:
                    first = tuple(face.loops[0][builder.colour])
                    for loop in face.loops[1:]:
                        loop[builder.colour] = first
        body = self._object(self.m.bm, self.name + "_body")
        if self.cut.bm.faces:
            cutter = self._object(self.cut.bm, self.name + "_cut")
            mod = body.modifiers.new("cut", "BOOLEAN")
            mod.operation, mod.solver, mod.object, mod.use_self = "DIFFERENCE", "EXACT", cutter, True  # cutters may overlap
            evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            me = bpy.data.meshes.new_from_object(evaluated)
            bpy.data.objects.remove(cutter)
        else:
            me = body.data
        result = Builder(self)
        result.absorb(me)
        bpy.data.objects.remove(body)
        dm = bpy.data.meshes.new("d")
        self.d.bm.to_mesh(dm)
        result.absorb(dm)
        bmesh.ops.remove_doubles(result.bm, verts=result.bm.verts, dist=1e-6)
        if self.worn:
            self._wear(result)
        for edge in result.bm.edges:
            if len(edge.link_faces) == 2 and all(f.smooth for f in edge.link_faces):
                edge.smooth = edge.calc_face_angle() < self.CREASE
        mesh = bpy.data.meshes.new(self.name)
        result.bm.to_mesh(mesh)
        ob = bpy.data.objects.new(self.name, mesh)
        ob.location = P(self.offset[0], self.lift, self.offset[1])
        ob.rotation_euler = (0, 0, self.yaw)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    @staticmethod
    def _object(bm, name):
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# --- the runtime contract (surface.py) -------------------------------------------------------------------------------

# This kit's shader drew a textured kind as the colour times mix(1, texture / m, 0.35) at any view distance the game
# reaches, m being the texture's mean sRGB value, so a face averaged to the colour times 0.65 + 0.35 * (the texture's
# linear mean over its 16 x 16 mip / m): these factors. Its plain faces averaged 0.97 of the colour, and its glow was
# emitted at 2.2.
_TEXTURED = {
    RUBBLE: (surface.RUBBLE, (0.8518, 0.8488, 0.8470)),
    ASHLAR: (surface.ASHLAR, (0.9722, 0.9594, 0.9438)),
    SLATE: (surface.SLATE, (0.7432, 0.7547, 0.7720)),
    WOOD: (surface.WOOD, (0.7963, 0.7558, 0.7270)),
}
SURFACES = {
    PAINT: (surface.PLAIN, 0.97), **_TEXTURED, BRICK: (surface.BRICK, 1.0), METAL: (surface.RIBBED, 1.0),
    GLASS: (surface.GLASS, 1.0), GLOW: surface.glow(2.2), OWNER: (surface.OWNER, 1.0),
}
OCCLUSION = {"rays": 28, "reach": 0.22, "strength": 0.75, "floor": 0.35, "inset": 0.2, "buried": False}


def model(build, thin=0.0) -> list:
    """The model's parts as finished objects in the (empty) scene. Round bars and rings under the radius thin are built
    of fewer pieces."""
    Builder.thin = thin
    parts = build()
    objects = {p.name: p.finish() for p in parts}
    for p in parts:
        if p.parent is not None:
            objects[p.name].parent = objects[p.parent]
    return list(objects.values())
