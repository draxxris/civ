"""Rocks of the rock generator (tools/art/rockgen) for the town kit. A named set of its rocks shares one page of texture, painted in one stone."""
from __future__ import annotations

import functools
import hashlib
import json
import subprocess
from pathlib import Path

import bpy
import numpy as np

from . import surface, textured
from .standing import SOURCE, StandingRocks

GENERATOR = Path(__file__).resolve().parents[1] / "rockgen"
SETS = Path("/var/tmp/ariel/rock-sets")
PAGE = 1024


@functools.cache
def _built(name) -> Path:
    """The folder of a set, generated once for each state of the generator."""
    state = hashlib.sha256()
    shared = [GENERATOR.parent / "resources" / f"{name}.py" for name in ("geometry", "simplify", "unwrap", "noise")]
    for source in sorted([*GENERATOR.glob("*.py"), *GENERATOR.glob("*.png"), *shared]):
        state.update(source.read_bytes())
    out = SETS / f"{name}-{PAGE}-{state.hexdigest()[:12]}"
    if not (out / "set.json").exists():
        subprocess.run(["mise", "run", "art:rocks", "--", name, str(out), "--size", str(PAGE)], check=True, cwd=surface.REPO_ROOT)
    return out


@functools.cache
def _rocks(name) -> dict:
    """The rocks of a set in the game's axes, by name, each its corners, UVs (v counting up) and normals (flat where the set gives none), triangles x 3 x n."""
    found, corners, uvs, smooth = {}, [], [], []
    for line in (_built(name) / "set.obj").read_text().splitlines():
        what, *rest = line.split()
        if what == "o":
            found[rest[0]] = tris = []
        elif what == "v":
            x, y, z = map(float, rest)
            corners.append((x, z, -y))
        elif what == "vt":
            uvs.append(tuple(map(float, rest)))
        elif what == "vn":
            x, y, z = map(float, rest)
            smooth.append((x, z, -y))
        elif what == "f":
            tris.append([int(corner.split("/")[0]) - 1 for corner in rest])
    corners, uvs = np.array(corners), np.array(uvs)
    rocks = {}
    for rock, tris in found.items():
        co = corners[np.array(tris)]
        n = np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0])
        long = np.linalg.norm(n, axis=1)
        n = n / np.maximum(long, 1e-12)[:, None]
        kept = long > 1e-9
        normals = np.array(smooth)[np.array(tris)] if smooth else np.repeat(n[:, None], 3, axis=1)
        rocks[rock] = co[kept], uvs[np.array(tris)][kept], normals[kept]
    return rocks


class GeneratedRocks(StandingRocks):
    """Rocks of one set. Each keeps its shape on a slope: the ground at its place carries it whole."""

    rim = 0.004  # a generated rock is open only underneath, where it is flat

    def __init__(self, name, rocks, seed=1):
        super().__init__(name, seed)
        self.rocks = rocks
        self.skin = skin

    def stand(self, rock, x, z, size, yaw=0.0, y=0.0, carried=None):
        """Stand a rock at (x, z) on something of the height y, size (one number, or right, up and front) times as large as generated; carried is the
        place whose ground carries it, its own unless given."""
        size = np.broadcast_to(np.asarray(size, dtype=float), 3)
        self.set_down(_rocks(self.rocks)[rock], x, z, size, yaw, y, carried or (x, z))


def _picture(path) -> np.ndarray:
    """A picture's stored values, first row on top."""
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    wide, high = image.size
    bpy.data.images.remove(image)
    return pixels.reshape(high, wide, 4)[::-1, :, :3]


def skin(parts):
    """Give the parts of a model made of generated rocks, (part, its finished object) each, the page of their set."""
    pages = {}
    for part, ob in parts:
        if part.rocks not in pages:
            folder = _built(part.rocks)
            (stone, roughness), = json.loads((folder / "set.json").read_text())["roughness"].items()
            pages[part.rocks] = textured.material(f"Rocks {part.rocks}", _picture(folder / f"colour_{stone}.png"), _picture(folder / f"normal_{stone}.png"), roughness)
        source = ob.data.uv_layers[SOURCE]
        places = [(d.uv[0], 1 - d.uv[1]) for d in source.data]
        ob.data.uv_layers.remove(source)
        textured.lay(ob, pages[part.rocks], places)
