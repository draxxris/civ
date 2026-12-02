#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.4.6", "Pillow==12.3.0"]
# ///
"""Build the boulder sets set where a river's bank meets the coast, from the rocks scatter set (Rock_1 to Rock_5):
src/Ariel.Rules/World/art/scatter/river_rocks/ (dark grey river rock) and scatter/sandstone/ (warm, pale sandstone).

Run: mise run art:boulders

Each model is the rock smoothed into a water-worn boulder: welded, split once into four triangles each, drawn partway
onto its fitted ellipsoid, relaxed (Taubin smoothing, which keeps its size), given smooth normals and a darker, damp
base (vertex colours), where the source rock is a few hundred flat-shaded facets.
Its texture is recoloured: the rock texture is a dark brown-grey with its own light and dark detail, and each texel's
brightness, spread over the texture's own range, picks a colour along the stone's ramp, so the detail stays and only the
stone changes (Game.Boulders names which stone a terrain's boulders are).
"""
from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
SCATTER = REPO_ROOT / "src/Ariel.Rules/World/art/scatter"
SOURCE = SCATTER / "rocks"
# sRGB ramps from the darkest to the lightest texel.
# How far each point is drawn from the rock's own shape onto the ellipsoid that fits it: water-worn boulders are round.
ROUNDING = 0.55
# The shade baked into each boulder's lower part (COLOR_0, which the scatter material multiplies into its colour): damp
# and dirty at the base, clean from BASE_REACH of its height up.
BASE_SHADE, BASE_REACH = 0.5, 0.55
# Taubin smoothing passes, and its shrink and inflate weights.
SMOOTHING = 6
SHRINK, INFLATE = 0.5, -0.53
STONES = {
    "river_rocks": ((0.10, 0.10, 0.11), (0.50, 0.51, 0.53)),
    "sandstone": ((0.50, 0.34, 0.21), (0.93, 0.80, 0.60)),
}


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise SystemExit(f"{path} is not a GLB (run mise run assets for the git-lfs art)")
    length = struct.unpack("<I", data[12:16])[0]
    document = json.loads(data[20:20 + length])
    at = 20 + length
    binary_length = struct.unpack("<I", data[at:at + 4])[0]
    return document, data[at + 8:at + 8 + binary_length]


def write_glb(path: Path, document: dict, views: list[bytes]) -> None:
    """Lay the buffer views out again, four-byte aligned, and write the GLB."""
    binary = bytearray()
    for view, chunk in zip(document["bufferViews"], views):
        binary += b"\0" * (-len(binary) % 4)
        view["byteOffset"] = len(binary)
        view["byteLength"] = len(chunk)
        binary += chunk
    binary += b"\0" * (-len(binary) % 4)
    document["buffers"] = [{"byteLength": len(binary)}]
    text = json.dumps(document, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    total = 12 + 8 + len(text) + 8 + len(binary)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text
                     + struct.pack("<I4s", len(binary), b"BIN\0") + bytes(binary))


def recolour(png: bytes, ramp: tuple[tuple[float, float, float], tuple[float, float, float]]) -> bytes:
    image = Image.open(io.BytesIO(png)).convert("RGB")
    pixels = np.asarray(image, dtype=np.float64) / 255.0
    light = pixels @ np.array([0.2126, 0.7152, 0.0722])
    low, high = np.percentile(light, 2), np.percentile(light, 98)
    t = np.clip((light - low) / max(high - low, 1e-6), 0, 1)[..., None]
    dark, pale = np.array(ramp[0]), np.array(ramp[1])
    out = Image.fromarray(np.round((dark + (pale - dark) * t) * 255).astype(np.uint8), "RGB")
    buffer = io.BytesIO()
    out.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def accessor(document: dict, binary: bytes, index: int) -> np.ndarray:
    item = document["accessors"][index]
    view = document["bufferViews"][item["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[item["type"]]
    kind = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[item["componentType"]]
    size = np.dtype(kind).itemsize * width
    stride = view.get("byteStride", size)
    start = view.get("byteOffset", 0) + item.get("byteOffset", 0)
    raw = np.frombuffer(binary, np.uint8, item["count"] * stride - (stride - size), start)
    rows = np.lib.stride_tricks.as_strided(raw, (item["count"], size), (stride, 1))
    return rows.copy().view(kind).reshape(item["count"], width)


def smooth(positions: np.ndarray, uvs: np.ndarray, triangles: np.ndarray):
    """The rock split once and relaxed: positions, normals and texture coordinates per vertex, and the triangles."""
    keys = {}
    weld = np.array([keys.setdefault(tuple(np.round(p, 5)), len(keys)) for p in positions])
    points = [None] * len(keys)
    for v, w in enumerate(weld):
        points[w] = positions[v]
    points = list(points)
    # Split each triangle into four at its edges' midpoints: one point per welded edge, its texture coordinate per
    # triangle side so seams in the texture stay.
    middles = {}
    corners = []  # (welded point, u, v) for each new triangle corner
    for a, b, c in triangles:
        mid = []
        for p, q in ((a, b), (b, c), (c, a)):
            edge = (min(weld[p], weld[q]), max(weld[p], weld[q]))
            if edge not in middles:
                middles[edge] = len(points)
                points.append((positions[p] + positions[q]) / 2)
            mid.append((middles[edge], (uvs[p] + uvs[q]) / 2))
        own = [(weld[a], uvs[a]), (weld[b], uvs[b]), (weld[c], uvs[c])]
        for tri in ((own[0], mid[0], mid[2]), (mid[0], own[1], mid[1]), (mid[2], mid[1], own[2]), (mid[0], mid[1], mid[2])):
            corners.extend(tri)
    points = np.array(points)
    welded = np.array([w for w, _ in corners]).reshape(-1, 3)
    neighbours = [set() for _ in points]
    for a, b, c in welded:
        neighbours[a] |= {b, c}
        neighbours[b] |= {a, c}
        neighbours[c] |= {a, b}
    neighbours = [np.array(sorted(n)) for n in neighbours]
    points = rounded(points)
    for _ in range(SMOOTHING):
        for weight in (SHRINK, INFLATE):
            points = points + weight * (np.array([points[n].mean(axis=0) for n in neighbours]) - points)
    faces = np.cross(points[welded[:, 1]] - points[welded[:, 0]], points[welded[:, 2]] - points[welded[:, 0]])
    normals = np.zeros_like(points)
    for k in range(3):
        np.add.at(normals, welded[:, k], faces)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    vertices = {}
    out = []
    for w, uv in corners:
        out.append(vertices.setdefault((w, round(float(uv[0]), 6), round(float(uv[1]), 6)), len(vertices)))
    order = list(vertices)
    ids = np.array([w for w, _, _ in order])
    texture = np.array([(u, v) for _, u, v in order], dtype=np.float32)
    return points[ids].astype(np.float32), normals[ids].astype(np.float32), texture, np.array(out, dtype=np.uint32)


def rounded(points: np.ndarray) -> np.ndarray:
    """Points drawn ROUNDING of the way from the rock's shape onto the ellipsoid along its own axes that its extremes
    touch, each along its direction from the centre."""
    centre = (points.min(axis=0) + points.max(axis=0)) / 2
    _, axes = np.linalg.eigh(np.cov((points - centre).T))
    local = (points - centre) @ axes
    radii = np.abs(local).max(axis=0)
    length = np.linalg.norm(local, axis=1, keepdims=True)
    direction = local / np.maximum(length, 1e-12)
    surface = 1 / np.sqrt(((direction / radii) ** 2).sum(axis=1, keepdims=True))
    return centre + (direction * (length + ROUNDING * (surface - length))) @ axes.T


def base_shade(positions: np.ndarray) -> np.ndarray:
    """Each vertex's shade (RGBA, linear) by its height in the model: BASE_SHADE at the bottom, rising smoothly to white
    BASE_REACH of the way up."""
    low, high = positions[:, 1].min(), positions[:, 1].max()
    t = np.clip((positions[:, 1] - low) / max(high - low, 1e-6) / BASE_REACH, 0, 1)
    shade = BASE_SHADE + (1 - BASE_SHADE) * t * t * (3 - 2 * t)
    return np.stack([shade, shade, shade, np.ones_like(shade)], axis=1).astype(np.float32)


def boulder(document: dict, binary: bytes, ramp) -> tuple[dict, list[bytes]]:
    """The rock's one mesh smoothed and its texture recoloured, as a new document and its buffer views."""
    primitive = document["meshes"][0]["primitives"][0]
    attributes = primitive["attributes"]
    positions, normals, uvs, indices = smooth(accessor(document, binary, attributes["POSITION"]),
                                              accessor(document, binary, attributes["TEXCOORD_0"]),
                                              accessor(document, binary, primitive["indices"]).reshape(-1, 3))
    image = document["images"][0]
    source = document["bufferViews"][image["bufferView"]]
    png = binary[source.get("byteOffset", 0):source.get("byteOffset", 0) + source["byteLength"]]
    colours = base_shade(positions)
    views = [positions.tobytes(), normals.tobytes(), uvs.tobytes(), indices.tobytes(), recolour(png, ramp), colours.tobytes()]
    document["bufferViews"] = [{"buffer": 0, "target": 34962}, {"buffer": 0, "target": 34962}, {"buffer": 0, "target": 34962},
                               {"buffer": 0, "target": 34963}, {"buffer": 0}, {"buffer": 0, "target": 34962}]
    document["accessors"] = [
        {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3",
         "min": positions.min(axis=0).tolist(), "max": positions.max(axis=0).tolist()},
        {"bufferView": 1, "componentType": 5126, "count": len(normals), "type": "VEC3"},
        {"bufferView": 2, "componentType": 5126, "count": len(uvs), "type": "VEC2"},
        {"bufferView": 3, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        {"bufferView": 5, "componentType": 5126, "count": len(colours), "type": "VEC4"},
    ]
    primitive["attributes"] = {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 4}
    primitive["indices"] = 3
    image["bufferView"] = 4
    return document, views


def main() -> None:
    sources = sorted(SOURCE.glob("Rock_*.glb"))
    if not sources:
        raise SystemExit(f"no rock models in {SOURCE}")
    for name, ramp in STONES.items():
        out = SCATTER / name
        out.mkdir(parents=True, exist_ok=True)
        for source in sources:
            document, views = boulder(*read_glb(source), ramp)
            target = out / source.name
            write_glb(target, document, views)
            print(f"{target.relative_to(REPO_ROOT)}: {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
