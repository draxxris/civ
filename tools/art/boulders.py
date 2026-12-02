#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.4.6", "Pillow==12.3.0"]
# ///
"""Build the boulder sets set where a river's bank meets the coast, from the rocks scatter set (Rock_1 to Rock_5):
src/Ariel.Rules/World/art/scatter/river_rocks/ (dark grey river rock) and scatter/sandstone/ (warm, pale sandstone).

Run: mise run art:boulders

Each model keeps the rock's geometry; only its texture changes. The rock texture is a dark brown-grey with its own
light and dark detail: each texel's brightness, spread over the texture's own range, picks a colour along the stone's
ramp, so the detail stays and only the stone changes (Game.Boulders names which stone a terrain's boulders are).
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


def main() -> None:
    sources = sorted(SOURCE.glob("Rock_*.glb"))
    if not sources:
        raise SystemExit(f"no rock models in {SOURCE}")
    for name, ramp in STONES.items():
        out = SCATTER / name
        out.mkdir(parents=True, exist_ok=True)
        for source in sources:
            document, binary = read_glb(source)
            views = [binary[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in document["bufferViews"]]
            for image in document.get("images", []):
                views[image["bufferView"]] = recolour(views[image["bufferView"]], ramp)
            target = out / source.name
            write_glb(target, document, views)
            print(f"{target.relative_to(REPO_ROOT)}: {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
