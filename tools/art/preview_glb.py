"""Render one or more GLB models from multiple angles into a single contact sheet in one Blender process.

Usage (via mise):
  mise run art:preview-glb -- MODEL.glb --out /var/tmp/ariel/preview.png [--size 512] [--cycles] [--samples 24]
"""
import argparse
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Render GLB model(s) from multiple angles in one Blender process.")
    p.add_argument("models", nargs="+", help="One or more .glb paths to preview.")
    p.add_argument("--out", required=True, help="Output PNG path.")
    p.add_argument("--size", type=int, default=512, help="Per-tile width and height in pixels (default: 512).")
    p.add_argument("--cycles", action="store_true", help="Use Cycles (denoised) instead of Workbench.")
    p.add_argument("--samples", type=int, default=24, help="Cycles samples when --cycles is set (default: 24).")
    return p.parse_args(argv)


def bounds_of(objects) -> tuple[np.ndarray, float]:
    pts = []
    for ob in objects:
        if ob.type != "MESH":
            continue
        mat = ob.matrix_world
        for corner in ob.bound_box:
            v = mat @ bpy.mathutils.Vector(corner) if hasattr(bpy, "mathutils") else mat @ ob.location.__class__(corner)
            pts.append((v.x, v.y, v.z))
    if not pts:
        return np.zeros(3), 1.0
    arr = np.array(pts, dtype=np.float64)
    lo, hi = arr.min(axis=0), arr.max(axis=0)
    center = (lo + hi) * 0.5
    radius = max(float(np.linalg.norm(hi - lo)) * 0.5, 0.1)
    return center, radius


def setup_scene(size: int, use_cycles: bool, samples: int) -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    if use_cycles:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    else:
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "TEXTURE"
        scene.display.shading.show_shadows = True
        scene.display.shading.show_cavity = True

    world = bpy.data.worlds.new("world")
    world.color = (0.18, 0.18, 0.18)
    scene.world = world

    if use_cycles:
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        sun.data.energy = 3.2
        sun.rotation_euler = (math.radians(-45), math.radians(-40), 0)
        scene.collection.objects.link(sun)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def aim_camera(cam: bpy.types.Object, center: np.ndarray, dist: float, yaw_deg: float, pitch_deg: float) -> None:
    yaw, pitch = math.radians(yaw_deg), math.radians(pitch_deg)
    dx = dist * math.cos(pitch) * math.sin(yaw)
    dy = -dist * math.cos(pitch) * math.cos(yaw)
    dz = dist * math.sin(pitch)
    cam.location = (center[0] + dx, center[1] + dy, center[2] + dz)
    direction = cam.location.__class__((center[0] - cam.location.x, center[1] - cam.location.y, center[2] - cam.location.z))
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    args = parse_args()
    angles = [("front", 0, 25), ("three_quarter", 40, 32), ("side", 90, 25), ("top", 0, 75)]
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    with tempfile.TemporaryDirectory(dir=out_path.parent) as tmpdir:
        for model_path in args.models:
            cam = setup_scene(args.size, args.cycles, args.samples)
            bpy.ops.import_scene.gltf(filepath=str(Path(model_path).resolve()))
            bpy.context.view_layer.update()
            center, radius = bounds_of(bpy.data.objects)
            dist = radius * 2.6
            tiles = []
            for name, yaw, pitch in angles:
                aim_camera(cam, center, dist, yaw, pitch)
                tile_file = f"{tmpdir}/{Path(model_path).stem}_{name}.png"
                bpy.context.scene.render.filepath = tile_file
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(tile_file)
                buf = np.empty(args.size * args.size * 4, dtype=np.float32)
                img.pixels.foreach_get(buf)
                tiles.append(buf.reshape(args.size, args.size, 4))
                bpy.data.images.remove(img)
            rows.append(np.concatenate(tiles, axis=1))

    # Blender images are bottom-to-top, so reverse row order to stack top-to-bottom.
    sheet_arr = np.concatenate(rows[::-1], axis=0)
    h, w, _ = sheet_arr.shape
    sheet = bpy.data.images.new("preview_sheet", w, h, alpha=True)
    sheet.pixels.foreach_set(sheet_arr.ravel())
    sheet.filepath_raw = str(out_path)
    sheet.file_format = "PNG"
    sheet.save()
    print(f"preview sheet {out_path}: {w}x{h} ({len(args.models)} model(s) x {len(angles)} views)")


if __name__ == "__main__":
    main()
