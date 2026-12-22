"""Blender modelling kit of the industry and water improvements (run.py drives it).

A model is a list of parts. Each part is one top-level glTF node, seated by ImprovementRenderer on the terrain at its
own origin (so a building on a slope stands upright at its local ground height; on water the ground is sea level, y = 0).
A part named "ground..." tilts to the surface, and one named "nodecal..." gets no soft earth patch under it. Sizes are
world units (a hex tile has a corner radius of 1); keep a model within about 0.65 of the tile centre.

Coordinates here are the game's (+Y up, +Z toward the default camera, the model's front); P() turns them into Blender's.
A part's geometry is built in three meshes: the solid body, which the cutters are subtracted from (inset doors, windows,
louvres: their reveals take the cutter's surface), and the detail added after the cut (sills, frames, pipes, props).
Every face carries this kit's surface kind and an sRGB colour in its corners' colour attribute: rgb is the colour,
alpha is 1 - kind / 8, kinds paint (plaster, concrete, painted steel), rubble stone, ashlar, roof slate, timber boards,
brick, ribbed sheet metal, glass and glow (lamps, flames, energy). The export rewrites them into the shared contract
(surface.py, through SURFACES below) and bakes the ambient occlusion into the colour (OCCLUSION below), so recesses,
the undersides of eaves and the feet of walls are darker than open faces.
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import surface

# This kit's surface kinds (SURFACES maps them onto the shared table).
PAINT, RUBBLE, ASHLAR, SLATE, WOOD, BRICK, METAL, GLASS, GLOW = range(9)

FOOT = -0.06  # foundations reach this far below the seat point, so nothing floats on a slope
DEEP = -0.16  # for models valid on hills


def srgb(hex_colour: int) -> tuple[float, float, float]:
    return tuple(((hex_colour >> shift) & 0xFF) / 255 for shift in (16, 8, 0))


def shade(rgb, f):
    return tuple(min(1.0, c * f) for c in rgb)


def P(x, y, z):
    """Game/glTF (+Y up, +Z front) to Blender (+Z up, -Y front)."""
    return Vector((x, -z, y))


class Builder:
    """Faces with a kind and a colour, in game coordinates, under a local transform (see Part.at)."""

    def __init__(self, part: "Part"):
        self.part = part
        self.bm = bmesh.new()
        self.colour = self.bm.loops.layers.float_color.new("Color")

    # --- painting -----------------------------------------------------------------------------------------------
    def paint(self, faces, kind, rgb):
        value = (*rgb, 1.0 - kind / 8)
        for face in faces:
            for loop in face.loops:
                loop[self.colour] = value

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
        bmesh.ops.dissolve_limit(self.bm, angle_limit=0.01, verts=[], edges=list({e for f in faces for e in f.edges}))
        faces = list({f for v in vs if v.is_valid for f in v.link_faces})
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
        r_end = r if r_end is None else r_end
        rings = [[tuple(c + (side * math.cos(i * math.tau / n) + up * math.sin(i * math.tau / n)) * rr) for i in range(n)]
                 for c, rr in ((a, r), (b, r_end))]
        return self.loft(rings, kind, rgb, cap0=caps, cap1=caps)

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
    scale times the size its coordinates give."""

    def __init__(self, name: str, x=0.0, z=0.0, yaw=0.0, seed=1, scale=1.0):
        self.name, self.offset, self.yaw = name, (x, z), yaw
        self.xf = Matrix.Scale(scale, 4)
        self.bevels = []
        self.random = random.Random(seed)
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

    def at(self, x=0.0, y=0.0, z=0.0, yaw=0.0, scale=1.0):
        """with part.at(x, y, z, yaw): what is built inside is moved there and turned by yaw (glTF sense)."""
        return Part._Frame(self, Matrix.Translation(P(x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(scale, 4))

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
        mesh = bpy.data.meshes.new(self.name)
        result.bm.to_mesh(mesh)
        for polygon in mesh.polygons:
            polygon.use_smooth = False
        ob = bpy.data.objects.new(self.name, mesh)
        ob.location = P(self.offset[0], 0, self.offset[1])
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
KIND_STEPS = 8
SURFACES = {
    PAINT: (surface.PLAIN, 0.97), **_TEXTURED, BRICK: (surface.BRICK, 1.0), METAL: (surface.RIBBED, 1.0),
    GLASS: (surface.GLASS, 1.0), GLOW: surface.glow(2.2),
}
OCCLUSION = {"rays": 28, "reach": 0.22, "strength": 0.75, "floor": 0.35, "inset": 0.2, "buried": False}


def model(build) -> list:
    """The model's parts as finished objects in the (empty) scene."""
    return [p.finish() for p in build()]
