"""Model the terrain improvements that are made in Blender and write each into its module's art/models/<name>.glb.

Run: mise run art:improvements-blender -- [--only NAME ...] [--preview DIR]

Every module in tools/art/improvements_blender/ (besides kit) defines MODELS, a dict from the content id suffix (as
for tools/art/improvement_models.py) to a builder returning a list of kit Parts placed with kit.at(), or to a
(builder, clear) or (builder, clear, extras) tuple. clear is "tile" (the default) or "centre", written to the scene
extras like the procedural models; extras are written too, except "mod", which names the module that owns the id
(default "World"). Every model also gets the scene extra shader = "improvement", which makes ImprovementRenderer draw it
with shaders/improvement.gdshader (surface kinds in the vertex colour alpha; see improvements_blender/kit.py).

The references the models follow are in tools/art/sources/improvements/<group>/. --only matches name substrings;
--preview DIR also renders a Workbench view of each model (vertex colours with the baked occlusion, no textures).
"""
from __future__ import annotations

import argparse
import importlib
import math
import pkgutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import improvements_blender  # noqa: E402
from content_roots import module_dir  # noqa: E402
from improvements_blender.kit import bake_occlusion  # noqa: E402


def models() -> dict:
    found = {}
    for info in pkgutil.iter_modules(improvements_blender.__path__):
        if info.name == "kit":
            continue
        module = importlib.import_module(f"improvements_blender.{info.name}")
        for name, entry in module.MODELS.items():
            if name in found:
                raise ValueError(f"{name} is defined twice")
            entry = entry if isinstance(entry, tuple) else (entry,)
            found[name] = (entry + ("tile", {})[len(entry) - 1:])[:3]
    return dict(sorted(found.items()))


# Rough mean colour of each kind's texture, so the preview's plain vertex colours look like the game's surfaces.
PREVIEW_TINT = {1: (0.55, 0.53, 0.5), 2: (0.72, 0.69, 0.64), 3: (0.36, 0.38, 0.42), 4: (0.5, 0.36, 0.24),
                5: (0.82, 0.62, 0.25), 6: (0.9, 0.85, 0.76), 7: (0.78, 0.36, 0.2)}


def preview(path: Path, objects):
    """A Workbench view from the front at the map camera's pitch, after the model is written."""
    for ob in objects:
        for d in ob.data.attributes["Color"].data:
            r, g, b, a = d.color
            tint = PREVIEW_TINT.get(round((1 - a) * 8), (1, 1, 1))
            d.color = (r * tint[0], g * tint[1], b * tint[2], a)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 900, 700
    shading = scene.display.shading
    shading.light, shading.color_type = "STUDIO", "VERTEX"
    shading.show_shadows, shading.show_cavity = True, False
    scene.display.shadow_shift = 0.1
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.35, 0.36, 0.34)
    bpy.ops.mesh.primitive_plane_add(size=2.4, location=(0, 0, 0))
    ground = bpy.context.active_object
    attr = ground.data.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    for d in attr.data:
        d.color = (0.33, 0.4, 0.22, 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens = 50
    pitch, dist = math.radians(42), 3.6
    target = Vector((0, 0, 0.1))
    cam.location = target + Vector((0, -math.cos(pitch), math.sin(pitch))) * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground)


def build(name: str, builder, clear: str, extras: dict, preview_dir: Path | None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    extras = dict(extras)
    mod = extras.pop("mod", "World")
    if clear not in ("tile", "centre"):
        raise ValueError(f"{name}: clear must be tile or centre, not {clear}")
    objects = [part.finish() for part in builder()]
    bpy.context.view_layer.update()
    bake_occlusion(objects)
    scene["clear"] = clear
    scene["shader"] = "improvement"
    for key, value in extras.items():
        scene[key] = value
    out = module_dir(mod) / "art" / "models"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_extras=True, export_yup=True,
                              export_materials="NONE", export_vertex_color="ACTIVE", export_normals=True,
                              export_apply=True)
    triangles = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objects)
    print(f"{path}: {triangles} triangles, {len(objects)} parts, clear={clear}" + (f", extras={extras}" if extras else ""))
    print("  " + ", ".join(f"{o.name} {sum(len(p.vertices) - 2 for p in o.data.polygons)}" for o in objects))
    if preview_dir:
        preview_dir.mkdir(parents=True, exist_ok=True)
        preview(preview_dir / f"{name}.png", objects)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", help="build only these id suffixes (substring match)")
    parser.add_argument("--preview", type=Path, help="also render a preview PNG of each model into this folder")
    args = parser.parse_args(argv)
    for name, (builder, clear, extras) in models().items():
        if args.only and not any(o in name for o in args.only):
            continue
        build(name, builder, clear, extras, args.preview)


if __name__ == "__main__":
    main()
