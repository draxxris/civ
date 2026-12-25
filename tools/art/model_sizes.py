"""Measure the improvement and resource models against the size limits, and fill in the size column of docs/MAP-MODELS.md.

Run: mise run art:model-sizes -- [--write] [--over]

Bulk height is the height that 90% of a model's area stays below, seen from straight above; bulk reach is how far from the
tile's middle 95% of that area lies. Percentiles, so that one steeple, mast or fence post does not count against a model
whose bulk is right. Both are in world units: the tile's nearest edge is 0.87 from its middle, and a soldier is 0.94 tall.

- Improvements and minerals keep bulk height to HEIGHT and bulk reach to REACH.
- Towers (TOWERS) are nearly all peak, so only their tallest point is held, to TOWER_TOP, with the same reach.
- A model in ACCEPTED is over a limit with the developer's approval.
- What stands on water, and the plants, animals and sites among the resources, are judged by eye.

Resources are measured as large as they are drawn on the middle of a tile (RESOURCE_SCALE). Flat ground pieces are left out.
--write puts the results into the "Size check" column, --over prints only the models over a limit. Exits with an error when
the column no longer says what the models measure, or a model has no row.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from models_remaining import DONE, KINDS, REPO, Row, modelled, rows, set_cell  # noqa: E402

sys.path.insert(0, str(REPO / "tools"))
from content_roots import module_dir  # noqa: E402

HEIGHT, REACH, TOWER_TOP = 0.45, 0.80, 0.94
TOWERS = {f"improvement_improvement_{name}" for name in ("windmill", "desertwindmill", "windtrap", "well", "groundwater_well", "forest_preserve")}
ACCEPTED = {"improvement_improvement_geothermal_borehole", "improvement_improvement_quarry",
            "improvement_improvement_future_bunker"}  # over a limit, but approved as they are: their layout suits their tile
LIMITED_MODULES = {"minerals", "salt"}  # the resources the limits hold for
RESOURCE_SCALE = 1.4  # BonusSpot.ModelScale
FLAT = ("cover", "ground", "contour")  # parts that lie on the ground
CELL, SIDE, LOW = 0.01, 300, 0.03  # the grid seen from above, and the height below which a cell counts as ground
INDEX_TYPES = {5121: "u1", 5123: "<u2", 5125: "<u4"}


def _matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"]).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = turn * np.array(node.get("scale", (1, 1, 1)))
    m[:3, 3] = node.get("translation", (0, 0, 0))
    return m


def triangles(path: Path) -> np.ndarray:
    """Every triangle of a model's standing parts, in world units: (n, 3 corners, xyz)."""
    data = path.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    gltf, blob = json.loads(data[20:20 + size]), data[28 + size:]
    found = []

    def read(index: int, width: int, kind: str) -> np.ndarray:
        accessor = gltf["accessors"][index]
        view = gltf["bufferViews"][accessor["bufferView"]]
        item = np.dtype(kind).itemsize
        return np.ndarray((accessor["count"], width), kind, blob, view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
                          (view.get("byteStride", item * width), item))

    def visit(index: int, above: np.ndarray, part: str):
        node = gltf["nodes"][index]
        at = above @ _matrix(node)
        if "mesh" in node and not part.startswith(FLAT):
            for primitive in gltf["meshes"][node["mesh"]]["primitives"]:
                points = read(primitive["attributes"]["POSITION"], 3, "<f4")
                placed = (at @ np.c_[points, np.ones(len(points))].T).T[:, :3]
                if "indices" in primitive:
                    kind = INDEX_TYPES[gltf["accessors"][primitive["indices"]]["componentType"]]
                    placed = placed[read(primitive["indices"], 1, kind)[:, 0].astype(int)]
                found.append(placed.reshape(-1, 3, 3))
        for child in node.get("children", []):
            visit(child, at, part)

    for root in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
        visit(root, np.eye(4), gltf["nodes"][root].get("name", ""))
    return np.vstack(found) if found else np.zeros((0, 3, 3))


def measure(path: Path, scale: float) -> tuple[float, float, float] | None:
    """A model's bulk height, bulk reach and tallest point; None when it all lies on the ground."""
    top = np.zeros((SIDE, SIDE))
    for corners in triangles(path) * scale:
        (ax, az), (bx, bz), (cx, cz) = flat = corners[:, [0, 2]] / CELL + SIDE / 2
        low = np.maximum(np.floor(flat.min(0)).astype(int), 0)
        high = np.minimum(np.ceil(flat.max(0)).astype(int) + 1, SIDE)
        area = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if (high <= low).any() or abs(area) < 1e-9:
            continue
        x, z = np.meshgrid(np.arange(low[0], high[0]) + 0.5, np.arange(low[1], high[1]) + 0.5, indexing="ij")
        u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / area
        v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / area
        inside = (u >= 0) & (v >= 0) & (u + v <= 1)
        height = np.where(inside, u * corners[0, 1] + v * corners[1, 1] + (1 - u - v) * corners[2, 1], 0)
        seen = top[low[0]:high[0], low[1]:high[1]]
        np.maximum(seen, height, out=seen)
    standing = top > LOW
    if not standing.any():
        return None
    out = np.hypot(*(np.argwhere(standing) - SIDE / 2 + 0.5).T) * CELL
    return float(np.percentile(top[standing], 90)), float(np.percentile(out, 95)), float(top.max())


def verdict(row: Row, resource: bool) -> str:
    """What the size column says of a model."""
    by_eye = row.builder not in LIMITED_MODULES if resource else row.builder == "water"
    measured = None if by_eye else measure(module_dir("World") / "art" / "models" / f"{row.id}.glb", RESOURCE_SCALE if resource else 1)
    if measured is None:
        return "by eye"
    height, reach, peak = (round(value, 2) for value in measured)
    tower = row.id in TOWERS
    faults = [word for word, over in (("too tall", peak > TOWER_TOP if tower else height > HEIGHT), ("too wide", reach > REACH)) if over]
    shown = f"{'tower ' if tower else ''}{peak if tower else height:.2f} high, {reach:.2f} wide"
    if faults and row.id in ACCEPTED:
        return f"accepted, {' and '.join(faults)}: {shown}"
    return f"**{' and '.join(faults)}**: {shown}" if faults else f"OK: {shown}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--over", action="store_true")
    args = parser.parse_args()
    text = DONE.read_text(encoding="utf-8")
    listed = {row.id: row for row in rows(text)}
    stale = []
    for kind, data in KINDS.items():
        for id, name in sorted(modelled(data).items(), key=lambda entry: entry[1]):
            if id not in listed:
                stale.append(f"{id} has no row")
                continue
            said = verdict(listed[id], kind == "resource")
            if not args.over or said.startswith("**"):
                print(f"{name:<26}{said.replace('*', '')}")
            if said != listed[id].size:
                stale.append(f"{id} says {listed[id].size!r}, not {said!r}")
                text = set_cell(text, id, "Size check", said)
    if args.write:
        DONE.write_text(text, encoding="utf-8")
        stale = [fault for fault in stale if fault.endswith("no row")]
    for fault in stale:
        print(f"{DONE.relative_to(REPO)}: {fault}", file=sys.stderr)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
