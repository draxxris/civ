#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["pyffi==2.2.3", "numpy==2.4.6", "Pillow==12.3.0"]
# ///
"""Put lost textures back into the shipped unit GLBs and take left-over rigging helpers out, changing nothing else in them.

A part whose texture the converter could not find has a material without one and draws solid white. This tool
reads the unit's source art again and copies the texture, with the alpha settings that belong to it, into each
such material, and where a part drew its picture with the wrong set of texture coordinates it writes the right set. A rigging helper (unit_geometry.is_helper) keeps its node and loses its mesh. All other geometry, skeleton and animation bytes stay as they are, which a new conversion does not promise.

Run: mise run art:unit-textures -- [--units NAME ...] [--source DIR]
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

import numpy as np

from convert_units import ROOT, build_model, source_symbols
from source_assets import Assets, definitions
from unit_geometry import is_helper

REPORT = ROOT / "tools/art/report.md"


def read_glb(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + size]), bytearray(data[28 + size:])


def write_glb(path, doc, binary):
    binary.extend(b"\0" * (-len(binary) % 4))
    doc["buffers"][0]["byteLength"] = len(binary)
    encoded = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    encoded += b" " * (-len(encoded) % 4)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(encoded) + len(binary))
                     + struct.pack("<II", len(encoded), 0x4E4F534A) + encoded
                     + struct.pack("<II", len(binary), 0x004E4942) + bytes(binary))


def texture_of(material):
    return material.get("pbrMetallicRoughness", {}).get("baseColorTexture")


def drawn(doc):
    """The primitives of every mesh that a node shows."""
    return [p for n in doc["nodes"] if "mesh" in n for p in doc["meshes"][n["mesh"]]["primitives"]]


def untextured(doc):
    """The materials without a texture that something is drawn in."""
    return sorted({p["material"] for p in drawn(doc) if not texture_of(doc["materials"][p["material"]])})


def strip_helpers(doc):
    """Take the mesh off every node that shows a rigging helper. Returns how many there were."""
    found = [n for n in doc["nodes"] if "mesh" in n and is_helper(
        n["name"], any(texture_of(doc["materials"][p["material"]]) for p in doc["meshes"][n["mesh"]]["primitives"]))]
    for node in found:
        del node["mesh"]
    return len(found)


def parts(doc):
    """What each material is on: the size of every primitive, in material order."""
    return sorted((p["material"], doc["accessors"][p["attributes"]["POSITION"]]["count"]) for p in drawn(doc))


def restore(doc, binary, source):
    """Give doc's untextured materials the source model's textures. Returns how many it changed."""
    lost = untextured(doc)
    if parts(doc) != parts(source.doc):
        raise ValueError("the source model has other parts than the shipped one")
    copied = {}
    changed = 0
    for i in lost:
        found = texture_of(source.doc["materials"][i])
        if not found:
            continue
        index = found["index"]
        if index not in copied:
            image = source.doc["images"][source.doc["textures"][index]["source"]]
            view = source.doc["bufferViews"][image["bufferView"]]
            start = view["byteOffset"]
            binary.extend(b"\0" * (-len(binary) % 4))
            doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": view["byteLength"]})
            binary.extend(source.binary[start:start + view["byteLength"]])
            doc.setdefault("images", []).append({**image, "bufferView": len(doc["bufferViews"]) - 1})
            doc.setdefault("textures", []).append({"sampler": 0, "source": len(doc["images"]) - 1})
            copied[index] = len(doc["textures"]) - 1
        material = json.loads(json.dumps(source.doc["materials"][i]))
        texture_of(material)["index"] = copied[index]
        doc["materials"][i] = {**material, "name": doc["materials"][i]["name"]}
        changed += 1
    return changed


def coordinates(doc, binary, primitive):
    """The texture coordinates of a primitive as a float32 array, or None, with where they are stored."""
    index = primitive["attributes"].get("TEXCOORD_0")
    if index is None:
        return None, None
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    values = np.frombuffer(binary, dtype="<f4", count=accessor["count"] * 2, offset=start).reshape(-1, 2)
    return values, start


def restore_coordinates(doc, binary, source):
    """Give each part the source model's texture coordinates where they differ (a part that drew its picture with the
    wrong coordinate set). Same-sized data is written over the old, so no offset moves. Returns how many parts changed."""
    if parts(doc) != parts(source.doc):
        raise ValueError("the source model has other parts than the shipped one")
    changed = 0
    for mine, theirs in zip(drawn(doc), drawn(source.doc)):
        old, start = coordinates(doc, binary, mine)
        new, _ = coordinates(source.doc, source.binary, theirs)
        if old is None or new is None or old.shape != new.shape or np.array_equal(old, new):
            continue
        binary[start:start + new.nbytes] = np.ascontiguousarray(new, dtype="<f4").tobytes()
        changed += 1
    return changed


def update_report(text, unit_id, path, images, warnings):
    """Bring the unit's section of the conversion report in line with its rewritten file."""
    start = text.find(f"### {unit_id}\n")
    if start < 0:
        return text
    end = text.find("\n### ", start)
    end = len(text) if end < 0 else end
    section = text[start:end]
    data = path.read_bytes()
    section = re.sub(r"\([\d,]+ bytes\)", f"({len(data):,} bytes)", section, count=1)
    section = re.sub(r"\d+ textures\.", f"{images} textures.", section, count=1)
    section = re.sub(r"SHA-256: `\w+`", f"SHA-256: `{hashlib.sha256(data).hexdigest()}`", section, count=1)
    section = "\n".join(line for line in section.split("\n")
                        if not line.startswith("- Note: Missing texture: ") or line[len("- Note: "):] in warnings)
    return text[:start] + section + text[end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=ROOT / "AND-extraction")
    parser.add_argument("--units", nargs="*", help="unit id suffixes; every unit with an untextured part or a rigging helper by default; a unit named here is also checked for texture coordinates")
    args = parser.parse_args()
    units, art = definitions(args.source / "data")
    context = Assets(args.source / "media/assets"), units, art, source_symbols(ROOT), None
    report = REPORT.read_text()
    failed = False
    for registry in sorted([*ROOT.glob("src/Ariel.Rules/*/data/unit.json"), *ROOT.glob("src/Mods/*/data/unit.json")]):
        for unit in json.loads(registry.read_text()):
            name = unit["id"].split(":", 1)[1]
            path = registry.parents[1] / "art/models" / (name + ".glb")
            if (args.units and name not in args.units) or not path.exists():
                continue
            doc, binary = read_glb(path)
            helpers = strip_helpers(doc)
            if not helpers and not untextured(doc) and not args.units:
                continue
            warnings = []
            try:
                source = build_model(unit, context, warnings).glb
                changed = restore(doc, binary, source) if untextured(doc) else 0
                moved = restore_coordinates(doc, binary, source)
            except ValueError as error:
                print(f"{name}: FAILED: {error}", flush=True)
                failed = True
                continue
            print(f"{name}: {helpers} helpers removed, {changed} textures restored, {moved} parts given their texture "
                  f"coordinates, {len(untextured(doc))} without a texture", flush=True)
            if helpers or changed or moved:
                write_glb(path, doc, binary)
                report = update_report(report, unit["id"], path, len(doc["images"]), warnings)
    REPORT.write_text(report)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
