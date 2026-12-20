"""Model the painted symbol icons (food, commerce, production, gold) in Blender and render each one on a transparent
background.

Run: mise run art:symbols-painted -- [--only KEY ...]
(inside Blender: blender -b --factory-startup -P tools/art/symbol_models.py -- --out DIR [--only KEY ...])
Writes DIR/<key>.png at 512 pixels; tools/art/symbol_finish.py then trims and scales them to the 64 pixel icons.

The look follows a painted game-icon style: each material is drawn in three tones (shadow, mid, light) with one soft
highlight, shaded across the picture toward the light, and every part ringed by a dark brown line. Each material
paints its own surface over the tones, only where it belongs: brush strokes and air holes on a bread slice's crumb
but a smooth mottled crust, polish streaks on a coin's face and milled ridges round its edge, brushed steel and wood
grain on a hammer, folds gathered at a leather purse's neck and twisted strands in its cord. The shading is computed in the material from a fixed light direction (from the upper left) instead
of scene lights, so every icon is lit the same way and the tones are exactly the ones chosen here. The lines are
inverted hulls: a slightly larger copy of each part whose back faces show, so parts in front of others are outlined
too.
"""
import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SIZE = 512
LIGHT = Vector((-0.55, -0.6, 0.6)).normalized()   # from the upper left, toward the viewer
VIEW = Vector((0, -1, 0))                          # from the object toward the camera
LINE = (0.20, 0.08, 0.03)                          # the outline's dark brown


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--only", nargs="*")
    return parser.parse_args(argv)


def srgb(c):
    """A colour picked by eye (sRGB, 0..1) in the linear space the shader works in."""
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


# --- materials ----------------------------------------------------------------------------------------------------

class Graph:
    """A material's node tree, built with a few short calls. Inputs take a number, a tuple or another node's output."""

    def __init__(self, material):
        material.use_nodes = True
        self.nodes, self.links = material.node_tree.nodes, material.node_tree.links
        self.nodes.clear()
        self.geo = self.nodes.new("ShaderNodeNewGeometry")
        self.coords = self.nodes.new("ShaderNodeTexCoord")

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def node(self, kind, inputs=(), **props):
        n = self.nodes.new(kind)
        for key, value in props.items():
            setattr(n, key, value)
        for key, value in dict(inputs).items():
            self.set(n.inputs[key], value)
        return n

    def math(self, op, *args):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=False)
        for i, a in enumerate(args):
            self.set(n.inputs[i], a)
        return n.outputs[0]

    def vec(self, op, *args):
        n = self.node("ShaderNodeVectorMath", operation=op)
        for i, a in enumerate(args):
            self.set(n.inputs[3 if op == "SCALE" and i == 1 else i], a)
        return n.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def noise(self, vector, scale, detail=2.0, roughness=0.5):
        return self.node("ShaderNodeTexNoise", {"Vector": vector, "Scale": scale, "Detail": detail,
                                                "Roughness": roughness}).outputs["Fac"]

    def stretch(self, vector, scale, rotation=(0, 0, 0)):
        """<vector> turned by <rotation>, then scaled per axis: noise over it runs in streaks along the axes scaled
        least."""
        turned = self.node("ShaderNodeMapping", {"Vector": vector, "Rotation": rotation}).outputs[0]
        return self.node("ShaderNodeMapping", {"Vector": turned, "Scale": scale}).outputs[0]

    def signed(self, fac, amount):
        """A 0..1 texture as a nudge of -amount..+amount."""
        return self.math("MULTIPLY_ADD", fac, 2 * amount, -amount)

    def axis_mask(self, axis, low, high):
        """1 where the surface faces along its object's <axis> (either way), 0 where it faces across it."""
        along = self.math("ABSOLUTE", self.vec("DOT_PRODUCT", self.coords.outputs["Normal"], axis))
        return self.node("ShaderNodeMapRange", {"Value": along, "From Min": low, "From Max": high}).outputs[0]


class Detail:
    """What a material paints over its three tones: <shift> moves a point toward the light or shadow tone (so it can
    cross a band edge), <gain> scales the colour (so it shows inside one band), and <over>, a (factor, colour) pair,
    paints a colour of its own on top wherever the factor rises. Any may be None."""

    def __init__(self, shift=None, gain=None, over=None):
        self.shift, self.gain, self.over = shift, gain, over


def combine(g, *details):
    shift = gain = over = None
    for d in details:
        over = d.over or over
        if d.shift is not None:
            shift = d.shift if shift is None else g.math("ADD", shift, d.shift)
        if d.gain is not None:
            gain = d.gain if gain is None else g.math("MULTIPLY", gain, d.gain)
    return Detail(shift, gain, over)


def masked(g, detail, mask):
    """<detail> only where <mask> is 1, faded out where it falls to 0."""
    shift = None if detail.shift is None else g.math("MULTIPLY", detail.shift, mask)
    gain = None if detail.gain is None else g.math("MULTIPLY_ADD", g.math("SUBTRACT", detail.gain, 1.0), mask, 1.0)
    over = None if detail.over is None else (g.math("MULTIPLY", detail.over[0], mask), detail.over[1])
    return Detail(shift, gain, over)


# Each texture below is a function of the graph, so a material builds its own copy of the nodes.

def brush_strokes(g, angle=35, strength=0.12, streaks=0.14, width=5):
    """Broad paint strokes laid across the picture at <angle> degrees, as a painter blocks in a flat area: they run
    over the world's XZ plane (the picture), the same way whatever the face beneath them turns."""
    along = g.stretch(g.geo.outputs["Position"], (1, 1, width), (0, math.radians(angle), 0))
    shift = g.signed(g.noise(along, 2.5), strength)
    gain = g.math("ADD", g.signed(g.noise(along, 4.5, 1.0), streaks), 1.0)
    return Detail(shift, gain)


def pores(g, colour, scale=11, depth=0.7):
    """A bread crumb's air holes: small cells of a darker <colour>, uneven in size, over the object's own surface."""
    cells = g.node("ShaderNodeTexVoronoi", {"Vector": g.coords.outputs["Object"], "Scale": scale,
                                            "Randomness": 1.0}, feature="SMOOTH_F1")
    # Each cell's own size: the holes are pits only where the distance to the cell's centre is small.
    size = g.math("MULTIPLY_ADD", cells.outputs["Color"], 0.30, 0.08)  # the colour's average: 0.08..0.38
    pit = g.node("ShaderNodeMapRange", {"Value": cells.outputs["Distance"], "From Min": 0.0, "From Max": size,
                                        "To Min": 1.0, "To Max": 0.0}).outputs[0]
    # Painted in a warm colour of its own: darkening the crumb's colour would grey it, and moving it toward the
    # shadow tone would show only near a band edge.
    return Detail(over=(g.math("MULTIPLY", pit, depth), colour))


def mottle(g, scale=3.0, amount=0.07):
    """Soft, uneven colour, as on a baked crust: no strokes, just broad patches a little darker or lighter."""
    return Detail(gain=g.math("ADD", g.signed(g.noise(g.coords.outputs["Object"], scale, 1.0), amount), 1.0))


def reeding(g, count=60, depth=0.30):
    """The fine ridges milled round a coin's edge: stripes by angle about the object's Z axis."""
    obj = g.node("ShaderNodeSeparateXYZ", {"Vector": g.coords.outputs["Object"]})
    angle = g.math("ARCTAN2", obj.outputs["Y"], obj.outputs["X"])
    wave = g.math("SINE", g.math("MULTIPLY", angle, count))
    return Detail(gain=g.math("MULTIPLY_ADD", wave, depth / 2, 1.0))


def brushed(g, axis_scale=(1, 24, 24), amount=0.20):
    """Brushed metal: fine scratches along the object's X axis."""
    along = g.stretch(g.coords.outputs["Object"], axis_scale)
    return Detail(gain=g.math("ADD", g.signed(g.noise(along, 2.0, 3.0, 0.6), amount), 1.0))


def grain(g, rings=7.0, amount=0.16):
    """Wood grain along the object's Z axis: wavy bands across X, drawn out lengthwise."""
    lengthwise = g.stretch(g.coords.outputs["Object"], (1, 1, 0.15))
    bands = g.node("ShaderNodeTexWave", {"Vector": lengthwise, "Scale": rings, "Distortion": 2.0,
                                         "Detail": 2.0, "Detail Scale": 1.5}, wave_type="BANDS",
                   bands_direction="X").outputs["Fac"]
    shift = g.signed(bands, 0.05)
    return Detail(shift, g.math("ADD", g.signed(bands, amount), 1.0))


def folds(g, count=9, low=0.15, high=0.45, strength=0.22):
    """Cloth gathered by a drawstring: folds radiating round the object's Z axis, strongest at the neck (object Z
    <high>) and smoothed out toward the belly (<low>)."""
    obj = g.node("ShaderNodeSeparateXYZ", {"Vector": g.coords.outputs["Object"]})
    angle = g.math("ARCTAN2", obj.outputs["Y"], obj.outputs["X"])
    # A little wobble so the folds do not fan out like the spokes of a wheel.
    wobble = g.math("MULTIPLY", g.noise(g.coords.outputs["Object"], 2.0, 1.0), 2.5)
    wave = g.math("SINE", g.math("ADD", g.math("MULTIPLY", angle, count), wobble))
    rise = g.node("ShaderNodeMapRange", {"Value": obj.outputs["Z"], "From Min": low, "From Max": high}).outputs[0]
    return Detail(shift=g.math("MULTIPLY", g.math("MULTIPLY", wave, strength), rise))


def twist(g, turns=60.0, amount=0.12):
    """A laid rope's strands, only hinted: a few faint bands running round it on a slant, over the object's own
    surface. At icon size the cord is a small part, so its strands must not draw the eye."""
    obj = g.node("ShaderNodeSeparateXYZ", {"Vector": g.coords.outputs["Object"]})
    along = g.math("ADD", g.math("ADD", obj.outputs["X"], obj.outputs["Y"]), obj.outputs["Z"])
    wave = g.math("SINE", g.math("MULTIPLY", along, turns))
    return Detail(gain=g.math("MULTIPLY_ADD", wave, amount / 2, 1.0))


def painted(name, shadow, mid, light, highlight, shine=0.45, gradient=0.9, detail=None):
    """Three tones by how far a face turns to the light, one soft highlight where it mirrors the light toward the
    viewer, and the material's own <detail> (a function of the graph returning a Detail) painted over them.

    A flat face turns the same way everywhere, so the angle alone would paint it one tone. <gradient> also lights each
    part more toward the light's side of it (by distance from its origin toward the light, measured across the
    picture: along the light itself, a face turned away from the viewer would cancel it out), so a flat face shades
    across from one tone to the next."""
    m = bpy.data.materials.new(name)
    g = Graph(m)
    d = detail(g) if detail else Detail()
    normal = g.geo.outputs["Normal"]

    lit = g.math("MULTIPLY_ADD", g.vec("DOT_PRODUCT", normal, LIGHT), 0.5, 0.5)   # n.l from -1..1 to 0..1
    offset = g.vec("SUBTRACT", g.geo.outputs["Position"], g.node("ShaderNodeObjectInfo").outputs["Location"])
    across = g.vec("DOT_PRODUCT", offset, Vector((LIGHT.x, 0, LIGHT.z)).normalized())
    shade = g.math("MULTIPLY_ADD", across, gradient, lit)
    if d.shift is not None:
        shade = g.math("ADD", shade, d.shift)
    ramp = g.node("ShaderNodeValToRGB", {"Fac": shade})
    ramp.color_ramp.interpolation = "EASE"
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0.42, (*srgb(shadow), 1)
    stops[1].position, stops[1].color = 0.50, (*srgb(mid), 1)
    stops.new(0.70).color = (*srgb(mid), 1)
    stops.new(0.78).color = (*srgb(light), 1)

    spec = g.vec("DOT_PRODUCT", normal, (LIGHT + VIEW).normalized())
    if d.shift is not None:
        spec = g.math("ADD", spec, d.shift)
    band = g.node("ShaderNodeMapRange", {"Value": spec, "From Min": 0.90, "From Max": 0.96, "To Max": shine})
    colour = g.node("ShaderNodeMix", {6: ramp.outputs["Color"], 7: (*srgb(highlight), 1)}, data_type="RGBA")
    g.set(colour.inputs["Factor"], band.outputs[0])
    colour = colour.outputs[2]
    if d.over is not None:
        factor, paint = d.over
        colour = g.node("ShaderNodeMix", {6: colour, 7: (*srgb(paint), 1)}, data_type="RGBA")
        g.set(colour.inputs["Factor"], factor)
        colour = colour.outputs[2]
    if d.gain is not None:
        colour = g.vec("SCALE", colour, d.gain)
    emit = g.node("ShaderNodeEmission", {"Color": colour})
    g.node("ShaderNodeOutputMaterial", {"Surface": emit.outputs[0]})
    return m


def line_material():
    """The hull's, whose normals are flipped: its near side then faces away from the camera and is left clear, and
    its far side, which shows only past the part's silhouette, faces the camera and is dark brown."""
    m = bpy.data.materials.new("line")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    geo = nodes.new("ShaderNodeNewGeometry")
    clear = nodes.new("ShaderNodeBsdfTransparent")
    dark = nodes.new("ShaderNodeEmission")
    dark.inputs["Color"].default_value = (*srgb(LINE), 1)
    mix = nodes.new("ShaderNodeMixShader")
    links.new(geo.outputs["Backfacing"], mix.inputs["Fac"])
    links.new(dark.outputs[0], mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    return m


_LINE = None


def outline(obj, width):
    """Ring a part with the dark line: a solidify shell pushed outward with its normals flipped."""
    global _LINE
    if _LINE is None:
        _LINE = line_material()
    obj.data.materials.append(_LINE)
    mod = obj.modifiers.new("line", "SOLIDIFY")
    mod.thickness = width
    mod.offset = 1
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(obj.data.materials) - 1
    return obj


def give(obj, mat, line=0.035):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return outline(obj, line) if line else obj


def bevel(obj, width, segments=3):
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    return obj


def slab(name, outline_points, depth, round_edge):
    """A flat shape cut from an outline in the XZ plane (its face toward the camera, at y = 0), <depth> thick
    along +Y, away from the camera."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in outline_points])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    moved = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=moved)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if round_edge:
        bevel(obj, round_edge, 4)
    return obj


def slice_outline(width, height, lobe, steps=48):
    """The classic bread-slice outline, counter-clockwise: straight sides and bottom with rounded corners, and a top
    that swells past the sides into a domed crown."""
    pts = []
    w, h = width / 2, height
    r = 0.12 * width
    q = steps // 6
    for i in range(q + 1):
        a = math.pi + math.pi / 2 * i / q
        pts.append((-w + r + r * math.cos(a), r + r * math.sin(a)))
    for i in range(q + 1):
        a = 1.5 * math.pi + math.pi / 2 * i / q
        pts.append((w - r + r * math.cos(a), r + r * math.sin(a)))
    neck = h * 0.62
    for i in range(steps + 1):
        a = math.pi * i / steps
        # A dome wider than the body, its ends tucking back in to the sides at the neck.
        x = math.cos(a) * (w + lobe * math.sin(a) ** 0.5)
        z = neck + (h - neck) * math.sin(a) ** 0.8
        pts.append((x, z))
    return pts


# --- the models ---------------------------------------------------------------------------------------------------

def food():
    """A single slice of bread standing up, turned a little so its crust edge shows, pale crumb inside a crust rim."""
    # The crust is baked smooth, only mottled; the crumb is where the brush works, over its air holes.
    crust = painted("crust", (0.55, 0.26, 0.08), (0.78, 0.43, 0.14), (0.90, 0.60, 0.25), (0.98, 0.80, 0.50),
                    detail=mottle)
    crumb = painted("crumb", (0.80, 0.58, 0.32), (0.91, 0.75, 0.50), (0.99, 0.90, 0.68), (1.0, 0.96, 0.86),
                    shine=0.25, detail=lambda g: combine(g, brush_strokes(g, angle=20, strength=0.14), pores(g, (0.84, 0.64, 0.38))))
    root = bpy.data.objects.new("bread", None)
    bpy.context.collection.objects.link(root)
    body = slab("slice", slice_outline(1.4, 1.5, 0.16), 0.36, 0.06)
    give(body, crust)
    # The crumb: the same outline drawn in from the crust and laid just in front of the slice's face.
    inner = [(x * 0.84, 0.1 + z * 0.84) for x, z in slice_outline(1.4, 1.5, 0.16)]
    face = slab("crumb", inner, 0.03, 0.012)
    face.location = (0, -0.02, 0)
    give(face, crumb, line=0.02)
    for obj in (body, face):
        obj.parent = root
    root.rotation_euler = (math.radians(10), 0, math.radians(-34))


GOLD = (0.66, 0.36, 0.04), (0.90, 0.62, 0.10), (0.99, 0.80, 0.26), (1.0, 0.95, 0.70)


def struck(g):
    """A coin's surface: streaks of polish across the faces only (they face along the disc's axis, its object Z),
    and milled ridges round the edge only."""
    face = g.axis_mask((0, 0, 1), 0.85, 0.97)
    edge = g.math("SUBTRACT", 1.0, g.axis_mask((0, 0, 1), 0.3, 0.6))
    return combine(g, masked(g, brush_strokes(g, angle=40, strength=0.10, streaks=0.10, width=8), face),
                   masked(g, reeding(g), edge))


def commerce():
    """A single thick gold coin at a three-quarter angle, a raised border round a plain face."""
    gold = painted("gold", *GOLD, detail=struck)
    rim_gold = painted("gold rim", *GOLD, shine=0.6)
    root = bpy.data.objects.new("coin", None)
    bpy.context.collection.objects.link(root)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.7, depth=0.26, rotation=(math.pi / 2, 0, 0))
    disc = bpy.context.object
    give(bevel(disc, 0.04, 3), gold)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.56, minor_radius=0.045, location=(0, -0.13, 0), rotation=(math.pi / 2, 0, 0))
    rim = bpy.context.object
    give(rim, rim_gold, line=0)
    for obj in (disc, rim):
        obj.parent = root
    root.rotation_euler = (math.radians(8), 0, math.radians(-48))


def production():
    """A hammer laid diagonally: a faceted steel head with a flared striking face, on a round wooden handle."""
    steel = painted("steel", (0.30, 0.30, 0.36), (0.50, 0.50, 0.57), (0.70, 0.70, 0.76), (0.92, 0.92, 0.95),
                    shine=0.7, detail=brushed)
    # The handle is long, so it shades less along its length than the other parts do, and its shadow tone is kept
    # light enough that its far end still stands out from a dark ground.
    wood = painted("wood", (0.56, 0.24, 0.08), (0.72, 0.34, 0.11), (0.86, 0.48, 0.18), (0.96, 0.70, 0.44),
                   gradient=0.3, detail=grain)
    root = bpy.data.objects.new("hammer", None)
    bpy.context.collection.objects.link(root)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.15, depth=1.3, location=(0, 0, -0.25))
    handle = bpy.context.object
    give(bevel(handle, 0.06, 4), wood)
    # The head: a block, its striking end (to the left, -x) widened a little into a face and its back barely narrowed.
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0, 0, 0.55))
    head = bpy.context.object
    head.scale = (1.2, 0.4, 0.42)
    bpy.ops.object.transform_apply(scale=True)
    bm = bmesh.new()
    bm.from_mesh(head.data)
    for v in bm.verts:
        if v.co.x < -0.3:
            v.co.y *= 1.15
            v.co.z *= 1.15
        elif v.co.x > 0.3:
            v.co.y *= 0.95
            v.co.z *= 0.9
    bm.to_mesh(head.data)
    bm.free()
    give(bevel(head, 0.04, 2), steel)
    for obj in (handle, head):
        obj.parent = root
    # Lean the top left (head to the north-west, handle to the south-east), tip it so the head's top face shows, and
    # turn it a little toward the viewer.
    root.rotation_euler = (math.radians(22), math.radians(-35), math.radians(-28))


def gold():
    """The treasury's money (the dinar): a plump leather purse, its neck gathered under a tied cord into a ruffled
    collar, two gold coins showing at its open top."""
    leather = painted("leather", (0.46, 0.18, 0.07), (0.70, 0.32, 0.13), (0.84, 0.48, 0.22), (0.96, 0.72, 0.48),
                      shine=0.35, detail=lambda g: combine(g, folds(g), brush_strokes(g, angle=30, strength=0.08,
                                                                                         streaks=0.10)))
    collar_leather = painted("collar", (0.46, 0.18, 0.07), (0.70, 0.32, 0.13), (0.84, 0.48, 0.22),
                             (0.96, 0.72, 0.48), shine=0.3, gradient=0.5,
                             detail=lambda g: folds(g, count=7, low=-1.0, high=-0.5, strength=0.18))
    rope = painted("rope", (0.52, 0.36, 0.18), (0.74, 0.57, 0.33), (0.88, 0.74, 0.50), (0.98, 0.90, 0.72),
                   shine=0.25, gradient=0.4, detail=twist)
    coin_gold = painted("coin gold", *GOLD, detail=struck)
    root = bpy.data.objects.new("purse", None)
    bpy.context.collection.objects.link(root)
    parts = []

    # The body: a squashed ball, its top drawn in toward the neck.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.52)
    body = bpy.context.object
    for v in body.data.vertices:
        z = v.co.z / 0.52
        squeeze = 1 - 0.62 * max(0.0, z) ** 3          # round, pinched in sharply only near the top
        v.co.x *= squeeze
        v.co.y *= squeeze
        v.co.z = v.co.z * 0.9 - 0.02
    give(body, leather)
    parts.append(body)

    # The collar: an open tube rising from the neck and flaring out, its rim waved like gathered leather.
    mesh = bpy.data.meshes.new("collar")
    bm = bmesh.new()
    rings, around = 6, 48
    verts = []
    for r in range(rings + 1):
        t = r / rings
        row = []
        for a in range(around):
            angle = 2 * math.pi * a / around
            wave = math.sin(angle * 7) * t ** 2
            radius = 0.15 + 0.25 * t ** 1.3 + 0.04 * wave
            row.append(bm.verts.new((radius * math.cos(angle), radius * math.sin(angle),
                                     0.38 + 0.30 * t + 0.035 * wave)))
        verts.append(row)
    for r in range(rings):
        for a in range(around):
            b = (a + 1) % around
            bm.faces.new((verts[r][a], verts[r][b], verts[r + 1][b], verts[r + 1][a]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    collar = bpy.data.objects.new("collar", mesh)
    bpy.context.collection.objects.link(collar)
    collar.location = (0, 0, 0)
    thick = collar.modifiers.new("thick", "SOLIDIFY")
    thick.thickness = 0.03
    give(collar, collar_leather, line=0.025)
    parts.append(collar)

    # Two coins standing in the mouth, tipped apart.
    for x, z, tilt, turn in ((-0.11, 0.70, -22, 25), (0.10, 0.74, 16, -30)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.14, depth=0.05, location=(x, 0.03, z),
                                            rotation=(math.radians(90 - 12), math.radians(tilt), math.radians(turn)))
        coin = bpy.context.object
        give(bevel(coin, 0.012, 2), coin_gold, line=0.02)
        parts.append(coin)

    # The cord: a loop round the neck, a knot in front and two tails hanging from it. It is drawn thick, with a heavier
    # line than the purse's other parts, so it still shows as a band across the neck at 14 pixels, where one pixel
    # is about a tenth of a unit here.
    cord_line = 0.05
    bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.11, location=(0, 0, 0.42),
                                     major_segments=48, minor_segments=12)
    loop = bpy.context.object
    give(loop, rope, line=cord_line)
    parts.append(loop)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.13, location=(0.07, -0.28, 0.42))
    knot = bpy.context.object
    knot.scale = (1.25, 0.8, 0.95)
    give(knot, rope, line=cord_line)
    parts.append(knot)
    # The tails hang forward over the belly, so they are tipped out toward the viewer as they fall; they spread apart
    # so the ground between them shows.
    for x, lean, length in ((-0.01, 18, 0.22), (0.17, -10, 0.19)):
        drop = math.radians(-38)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.065, depth=length,
                                            location=(x, -0.32 + math.sin(drop) * length / 2,
                                                      0.36 - math.cos(drop) * length / 2),
                                            rotation=(drop, math.radians(lean), 0))
        tail = bpy.context.object
        give(bevel(tail, 0.03, 2), rope, line=cord_line)
        parts.append(tail)

    for obj in parts:
        obj.parent = root
    # Tip it toward the viewer so the coins show in the mouth, and turn it a little.
    root.rotation_euler = (math.radians(14), 0, math.radians(-10))


MODELS = {"food": food, "production": production, "commerce": commerce, "gold": gold}


# --- camera -------------------------------------------------------------------------------------------------------

def frame():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 8
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    points = [o.matrix_world @ Vector(c) for o in scene.objects if o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    centre = (lo + hi) / 2
    data = bpy.data.cameras.new("camera")
    data.type = "ORTHO"
    data.ortho_scale = max(hi.x - lo.x, hi.z - lo.z) * 1.1
    cam = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(cam)
    cam.location = centre + VIEW * 10
    cam.rotation_euler = (math.pi / 2, 0, 0)
    scene.camera = cam


def main():
    global _LINE
    a = args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for key, build in MODELS.items():
        if a.only and key not in a.only:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        _LINE = None
        build()
        bpy.context.view_layer.update()
        frame()
        bpy.context.scene.render.filepath = str(out / f"{key}.png")
        bpy.ops.render.render(write_still=True)
        print(f"wrote {out / key}.png")


main()
