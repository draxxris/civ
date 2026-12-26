"""The runtime contract every Blender-made improvement model is written in, whichever modelling kit built it.

A model is one GLB: each top-level node is a part that ImprovementRenderer seats on the terrain at its own origin
(names starting "ground" tilt with the ground, "nodecal" get no earth patch, "cover_<texture>" are farming's draped
ground patches). Every face corner of a solid part carries a colour attribute "Color":

- alpha names the surface kind, alpha = 1 - kind / 16 (the table below), read by
  src/Ariel.Godot/shaders/improvement.gdshader;
- rgb is the face's average colour as the shader draws it (linear albedo), darkened by the ambient occlusion baked into
  the corner. A textured kind divides its texture by the texture's mean, so the face still averages to the rgb.

A surface with a material has a colour map and a normal map of its own, on its first UVs, instead of a kind (textured.py; the
game draws it with improvement_baked.gdshader).

The scene extras say "shader": "improvement" (the renderer draws the model with that shader and lets it cast the sun's
shadow), "clear" ("tile" or "centre") and any model extras such as "faceRiver".

The three modelling kits (kit_farm, kit_town, kit_works) keep their own kind numbering and colour habits. Each
declares SURFACES, from its own kind to (surface kind, rgb factor): convert() rewrites a built model into the contract,
the factor turning the kit's authored colour into the face's average (a texture's mean for a kit that tints textures,
the old pattern's average for one that drew its own patterns). bake_occlusion() is the one occlusion bake, with each
kit's settings in its OCCLUSION.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(__file__).resolve().parents[3]
SHADER = REPO_ROOT / "src" / "Ariel.Godot" / "shaders" / "improvement.gdshader"
# The texture means and joint shade, shared with the city_house shader.
MEANS_INCLUDE = REPO_ROOT / "src" / "Ariel.Godot" / "shaders" / "surface_means.gdshaderinc"

# Surface kinds: the shader's numbering.
PLAIN, RUBBLE, ASHLAR, SLATE, WOOD, THATCH, PLASTER, TILE, GLOW, BRICK, RIBBED, GLASS, METAL, LOGS, FOLIAGE, PANELS = range(16)
KINDS = 16
OWNER = KINDS  # paint in the owner's colour (alpha 0), for a model with the scene extra "ownerColour"

# The textured kinds and their textures (res://<folder>/<name>.png), as the renderer binds them.
TEXTURES = {
    RUBBLE: ("Walls", "rubble"), ASHLAR: ("Walls", "ashlar"), SLATE: ("Walls", "slate"), WOOD: ("Walls", "wood"),
    THATCH: ("Improvements", "thatch"), PLASTER: ("Improvements", "plaster"), TILE: ("Improvements", "tile"),
}


def alpha(kind: int) -> float:
    return 1.0 - kind / KINDS


def _shader_uniforms() -> dict[str, tuple[float, ...]]:
    """The float and vec3 uniform defaults of the improvement shader and its texture means, by name."""
    found = {}
    for name, vec, scalar in re.findall(r"uniform\s+(?:vec3|float)\s+(\w+)\s*=\s*(?:vec3\(([^)]*)\)|([-\d.]+))",
                                        SHADER.read_text() + MEANS_INCLUDE.read_text()):
        found[name] = tuple(float(v) for v in (vec or scalar).split(","))
    return found


_UNIFORMS = _shader_uniforms()
# The mean of each texture as the shader draws it (linear colour times the joint darkening), from the shader.
MEANS = {kind: _UNIFORMS[f"{name}_mean"] for kind, (_, name) in TEXTURES.items()}
JOINT_SHADE = _UNIFORMS["joint_shade"][0]
GLOW_STRENGTH = _UNIFORMS["glow_strength"][0]


MEAN_MIP = 16  # the mip size the means are measured on (the game views faces from far enough to sample about it)


def measure_means() -> dict[int, tuple[float, float, float]]:
    """Each texture's mean as the shader draws it from the game's view distances: its MEAN_MIP x MEAN_MIP mip, box
    averaged in sRGB bytes as Godot builds mips (PlainTexture, Image.GenerateMipmaps), decoded to linear and times
    mix(JOINT_SHADE, 1, height)."""
    import numpy as np

    means = {}
    for kind, (folder, name) in TEXTURES.items():
        image = bpy.data.images.load(str(REPO_ROOT / "src" / "Ariel.Godot" / folder / f"{name}.png"))
        image.colorspace_settings.name = "Non-Color"  # the stored sRGB bytes, decoded below
        pixels = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(pixels)
        size = image.size[0]
        bpy.data.images.remove(image)
        k = size // MEAN_MIP
        mip = pixels.astype(np.float64).reshape(MEAN_MIP, k, MEAN_MIP, k, 4).mean(axis=(1, 3)).reshape(-1, 4)
        rgb, height = mip[:, :3], mip[:, 3:]
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        means[kind] = tuple(float(v) for v in (linear * (JOINT_SHADE + (1 - JOINT_SHADE) * height)).mean(axis=0))
    return means


def check_means(tolerance: float = 0.002):
    """Stop when a texture changed and the shader's *_mean uniforms no longer match it."""
    stale = []
    for kind, measured in measure_means().items():
        if max(abs(a - b) for a, b in zip(measured, MEANS[kind])) > tolerance:
            name = TEXTURES[kind][1]
            stale.append(f"uniform vec3 {name}_mean = vec3({', '.join(f'{v:.4g}' for v in measured)});")
    if stale:
        raise SystemExit(f"{MEANS_INCLUDE} has stale texture means; set:\n  " + "\n  ".join(stale))


def tint(kind: int, rgb_factor=1.0) -> tuple[int, tuple[float, float, float]]:
    """A SURFACES entry for a kit whose colour tints the texture: the face averages to colour times the mean."""
    f = rgb_factor if isinstance(rgb_factor, tuple) else (rgb_factor,) * 3
    return kind, tuple(m * k for m, k in zip(MEANS[kind], f))


def glow(strength: float) -> tuple[int, float]:
    """A SURFACES entry for a kit's glow drawn with another emission strength: a glow face shows about its colour times
    (1 + strength) (lit plus emitted), so the colour is scaled to show the same under this shader's strength."""
    return GLOW, (1 + strength) / (1 + GLOW_STRENGTH)


# --- building ---------------------------------------------------------------------------------------------------

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def is_cover(ob) -> bool:
    return ob.name.startswith("cover_")


def enlarge(objects, scale: float):
    """Enlarge a model about its origin: each solid part about its own origin, and every part's place by the same
    factor. A cover keeps its size (its outline and texture are laid in world units) and only moves."""
    if scale == 1.0:
        return
    for ob in objects:
        if not is_cover(ob):
            ob.data.transform(Matrix.Scale(scale, 4))
        ob.location = ob.location * scale


def convert(objects, surfaces: dict, steps: int):
    """Rewrite each solid part's colours from its kit's kinds (alpha = 1 - kind / steps) into the contract: the surface
    kind's alpha and the rgb times the kit's factor for that kind."""
    for ob in objects:
        if is_cover(ob):
            continue
        data = ob.data.color_attributes["Color"].data
        for d in data:
            r, g, b, a = d.color
            native = round((1 - a) * steps)
            if native not in surfaces:
                raise ValueError(f"{ob.name}: kind {native} has no surface")
            kind, f = surfaces[native]
            f = f if isinstance(f, tuple) else (f, f, f)
            d.color = (min(1.0, r * f[0]), min(1.0, g * f[1]), min(1.0, b * f[2]), alpha(kind))
        ob.data.color_attributes.active_color = ob.data.color_attributes["Color"]


def triangles(ob) -> int:
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# --- ambient occlusion ------------------------------------------------------------------------------------------

def _hemisphere(count: int) -> list[Vector]:
    """Cosine-weighted directions about +Z (a fixed Fibonacci spiral, so every bake is the same)."""
    golden = math.pi * (3 - math.sqrt(5))
    dirs = []
    for i in range(count):
        r = math.sqrt((i + 0.5) / count)
        a = i * golden
        dirs.append(Vector((math.cos(a) * r, math.sin(a) * r, math.sqrt(max(0.0, 1 - r * r)))))
    return dirs


def bake_occlusion(objects, ground: bool = True, rays: int = 32, reach: float = 0.22, strength: float = 0.45,
                   floor: float = 0.0, inset: float = 0.08, buried: bool | str = True):
    """Darken every solid corner's colour by how much of its sky the model (and the ground plane z = 0, unless the
    model floats on water) hides: rays over the hemisphere about the face normal from the corner, nudged inset of the
    way to the face centre and off the face, each blocked ray counting more the closer its hit within reach. The
    colour is scaled by max(floor, 1 - strength * hidden share); a corner below the ground counts fully hidden when
    buried is set, or, when it is "foot", as hidden as one at the ground: the foot of a part that a slope may lay bare."""
    bpy.context.view_layer.update()  # the parts' world matrices
    solid = [ob for ob in objects if not is_cover(ob)]
    verts, polys = [], []
    for ob in solid:
        mw = ob.matrix_world
        base = len(verts)
        verts += [mw @ v.co for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
    dirs = _hemisphere(rays)
    for ob in solid:
        mesh = ob.data
        mw = ob.matrix_world
        rot = mw.to_3x3()
        colours = mesh.color_attributes["Color"].data
        co = [mw @ v.co for v in mesh.vertices]
        for p in mesh.polygons:
            n = (rot @ p.normal).normalized()
            t = n.orthogonal().normalized()
            b = n.cross(t)
            centre = sum((co[i] for i in p.vertices), Vector()) / len(p.vertices)
            world_dirs = [(t * d.x + b * d.y + n * d.z).normalized() for d in dirs]
            for li, vi in zip(p.loop_indices, p.vertices):
                origin = co[vi].lerp(centre, inset) + n * 0.002
                blocked = 0.0
                for d in world_dirs:
                    hit = None
                    if ground and d.z < -1e-4 and origin.z > 0:
                        hit = origin.z / -d.z
                    elif ground and buried and origin.z <= 0 and (buried != "foot" or d.z < 0):
                        hit = 0.0
                    loc, _, _, dist = tree.ray_cast(origin, d, reach)
                    if loc is not None and (hit is None or dist < hit):
                        hit = dist
                    if hit is not None and hit < reach:
                        blocked += 1.0 - 0.6 * hit / reach
                k = max(floor, 1.0 - strength * blocked / len(dirs))
                c = colours[li].color
                colours[li].color = (c[0] * k, c[1] * k, c[2] * k, c[3])


# --- faces nobody sees --------------------------------------------------------------------------------------------

UNSEEN_STEP = 0.012  # how far apart a face is looked at, at most
UNSEEN_LOOKS = 160   # directions it is looked at from, all round and from level to straight down


def drop_unseen(objects) -> int:
    """Remove the faces that no camera above the horizon can see: undersides, and faces buried in the rest of their own
    part (parts sit at different heights on a slope, so they hide nothing of each other). The game draws no back faces, so
    one hides nothing either. What is left keeps the shading it had. Returns the triangles removed."""
    golden = math.pi * (3 - math.sqrt(5))
    looks = []
    for i in range(UNSEEN_LOOKS):
        z = (i + 0.5) / UNSEEN_LOOKS
        looks.append(Vector((math.cos(i * golden) * math.sqrt(1 - z * z), math.sin(i * golden) * math.sqrt(1 - z * z), z)))
    removed = 0
    for ob in objects:
        if is_cover(ob):
            continue
        mesh = ob.data
        co = [v.co.copy() for v in mesh.vertices]
        out = [p.normal.copy() for p in mesh.polygons]
        tree = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in mesh.polygons], epsilon=0.0)

        def seen_from(origin, look):
            """Whether nothing whose front faces that way stands between a point and the sky."""
            for _ in range(64):
                place, _, face, _ = tree.ray_cast(origin, look)
                if place is None:
                    return True
                if out[face].dot(look) > 1e-6:
                    return False
                origin = place + look * 1e-5
            return True

        def seen(p):
            facing = [look for look in looks if look.dot(p.normal) > 0.01]
            corners = [co[i] for i in p.vertices]
            middle = sum(corners, Vector()) / len(corners)
            for a, b in zip(corners, corners[1:] + corners[:1]):
                n = max(2, min(12, math.ceil(max((a - b).length, (a - middle).length) / UNSEEN_STEP)))
                for i in range(n + 1):
                    for j in range(n + 1 - i):
                        # Drawn a little inwards, so a neighbour that meets the face at its edge does not hide it.
                        point = middle + ((a - middle) * i + (b - middle) * j) / n * 0.97 + p.normal * 2e-4
                        if any(seen_from(point, look) for look in facing):
                            return True
            return False
        gone = {p.index for p in mesh.polygons if not seen(p)}
        if not gone:
            continue
        removed += sum(len(p.vertices) - 2 for p in mesh.polygons if p.index in gone)
        shading = [mesh.corner_normals[i].vector.copy() for p in mesh.polygons if p.index not in gone for i in p.loop_indices]
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in gone], context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.normals_split_custom_set(shading)
    return removed


# --- export and preview -----------------------------------------------------------------------------------------

def export(path: Path, clear: str = "tile", extras: dict | None = None):
    """Write the scene as one GLB with the scene extras the renderer reads."""
    if clear not in ("tile", "centre"):
        raise ValueError(f"{path.name}: clear must be tile or centre, not {clear}")
    scene = bpy.context.scene
    scene["clear"] = clear
    scene["shader"] = "improvement"
    for key, value in (extras or {}).items():
        scene[key] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    as_drawn = {"export_materials": "NONE"}
    if any(ob.data.materials for ob in scene.objects if ob.type == "MESH"):
        # Beside materials the exporter writes the colour marked for rendering, and no other.
        as_drawn = {"export_materials": "EXPORT", "export_all_vertex_colors": False, "export_active_vertex_color_when_no_material": True}
        for colours in (ob.data.color_attributes for ob in scene.objects if ob.type == "MESH"):
            colours.render_color_index = colours.find("Color")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_extras=True, export_yup=True,
                              **as_drawn, export_vertex_color="ACTIVE", export_normals=True,
                              export_texcoords=True, export_apply=True, export_cameras=False, export_lights=False)


def save_picture(path: Path, picture):
    """Write a picture (rows x columns x sRGB and alpha in 0..1) as a PNG."""
    high, wide = picture.shape[:2]
    image = bpy.data.images.new(path.stem, wide, high, alpha=True)
    image.alpha_mode = "STRAIGHT"
    image.pixels.foreach_set(picture[::-1].astype("float32").ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()
    bpy.data.images.remove(image)


def report_parts(objects):
    """Print each part: its triangles and its extent in the game's axes (x, y up, z front)."""
    for ob in objects:
        co = [ob.matrix_world @ v.co for v in ob.data.vertices]
        lo = [min(v[i] for v in co) for i in range(3)]
        hi = [max(v[i] for v in co) for i in range(3)]
        print(f"  {ob.name}: {triangles(ob)} triangles, x {lo[0]:.3f}..{hi[0]:.3f}, y {lo[2]:.3f}..{hi[2]:.3f}, "
              f"z {-hi[1]:.3f}..{-lo[1]:.3f}")


def preview(path: Path, objects, water: bool = False, view=(25, 40)):
    """A Workbench view of the model from view (degrees to the right of its front, and down), its vertex colours (the faces' average
    colours with the baked occlusion) flat-lit with shadows, over a grass or sea coloured ground. Covers are hidden."""
    scene = bpy.context.scene
    solid = [ob for ob in objects if not is_cover(ob)]
    for ob in objects:
        ob.hide_render = is_cover(ob)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 900, 700
    shading = scene.display.shading
    shading.light, shading.color_type = "STUDIO", "VERTEX"
    shading.show_shadows, shading.show_cavity = True, False
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.08, 0.16, 0.3) if water else (0.2, 0.3, 0.15)
    pts = [o.matrix_world @ Vector(c) for o in solid for c in o.bound_box]
    centre = sum(pts, Vector()) / len(pts)
    size = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 50
    yaw, pitch, dist = math.radians(view[0]), math.radians(view[1]), size * 2.2
    target = Vector((centre.x, centre.y, centre.z * 0.5))
    cam.location = target + Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch),
                                    math.sin(pitch))) * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    plane = bpy.data.meshes.new("plane")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    layer = bm.loops.layers.float_color.new("Color")
    for f in bm.faces:
        for loop in f.loops:
            loop[layer] = (0.1, 0.25, 0.4, 1) if water else (0.33, 0.45, 0.2, 1)
    bm.to_mesh(plane)
    bm.free()
    plane.color_attributes.active_color = plane.color_attributes["Color"]
    ground = bpy.data.objects.new("plane", plane)
    scene.collection.objects.link(ground)
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground)
    bpy.data.objects.remove(cam)


def move_carried(ob, move):
    """Turn or grow the places whose ground carries a bank part's vertices (kit_town.Part._name_places) with its mesh: move takes (x, z)
    in the game's axes. They are places in the part's own frame, as its vertices are, so a shift of the part leaves them be."""
    layer = ob.data.uv_layers.get("Carried")
    for loop in layer.data if layer else []:
        x, z = move(loop.uv[0], 1 - loop.uv[1])  # glTF counts v the other way
        loop.uv = (x, 1 - z)
