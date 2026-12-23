"""Writes a baked set: the low meshes as one OBJ with a texture, and the maps as PNG files."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from .bake import Maps


def _png(path: Path, rgb: np.ndarray) -> None:
    """Atlas arrays have row 0 at the bottom (v = 0), PNG rows run downward."""
    Image.fromarray((np.clip(rgb, 0, 1)[::-1] * 255 + 0.5).astype(np.uint8)).save(path, optimize=False, compress_level=6)


def write(out: Path, maps: Maps, names: list[str], colours: dict[str, np.ndarray], normals: dict[str, np.ndarray],
          roughness: dict[str, float]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, rgb in colours.items():
        _png(out / f"colour_{name}.png", rgb)
        _png(out / f"normal_{name}.png", normals[name])
    lines, base = [], 1
    for name, (corners, uv, tris, *normals) in zip(names, maps.meshes):
        lines.append(f"o {name}")
        lines += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in corners]
        lines += [f"vt {u:.6f} {v:.6f}" for u, v in uv]
        lines += [f"vn {x:.5f} {y:.5f} {z:.5f}" for n in normals for x, y, z in n]  # a rock without them is flat-faced
        lines += ["f " + " ".join("/".join([str(k + base)] * (3 if normals else 2)) for k in corner) for corner in tris]
        base += len(corners)
    (out / "set.obj").write_text("\n".join(lines) + "\n")
    info = {"atlas": maps.size, "texels_per_unit": round(float(maps.density), 2), "rocks": names, "roughness": roughness,
            "triangles": [len(m[2]) for m in maps.meshes]}
    (out / "set.json").write_text(json.dumps(info, indent=1) + "\n")
    np.savez_compressed(out / "masks.npz", rock=maps.rock, position=maps.position.astype(np.float32), bevel=maps.bevel.astype(np.float16), occlusion=maps.occlusion.astype(np.float16), tone=maps.tone.astype(np.float16), nz=maps.nz.astype(np.float16))
