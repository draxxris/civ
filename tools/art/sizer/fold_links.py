#!/usr/bin/env python3
"""Fold the links marked in the model sizer's /links page into the game.

Run: mise run art:sizer-links -- [--dir DIR]
Takes DIR/links.json, writes tools/art/improvements_blender/links.json (which a rebuild reads) and sets the scene extra
"linked" in each model's GLB at once, leaving its geometry untouched.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import catalog

sys.path.insert(0, str(catalog.ROOT / "tools/art"))
from improvements_blender import links  # noqa: E402


def stamp(path, value):
    """Sets or removes the scene extra, rewriting only the GLB's JSON chunk."""
    data = path.read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20:20 + length])
    extras = gltf["scenes"][0].setdefault("extras", {})
    if extras.get("linked") == value:
        return False
    if value is None:
        del extras["linked"]
    else:
        extras["linked"] = value
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = data[20 + length:]
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) + struct.pack("<I4s", len(text), b"JSON")
                     + text + rest)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=Path.home() / ".local/share/ariel-sizer")
    args = parser.parse_args()
    marked = json.loads((args.dir / "links.json").read_text())
    models = links.LINKS
    for key, state in marked.items():
        parts = catalog.model(key)["parts"]
        groups = [[p["name"] for p in parts if p["group"] in group] for group in state["links"]]
        # What the page shows as one thing is linked too, once the model has been looked at.
        if state.get("reviewed"):
            ticked = {item for group in state["links"] for item in group}
            alone = dict.fromkeys(p["group"] for p in parts if p["slider"] is not None and p["group"] not in ticked)
            groups += [[p["name"] for p in parts if p["group"] == item] for item in alone]
        if groups := [g for g in groups if len(g) > 1]:
            models[key] = groups
        else:
            models.pop(key, None)
    links.FILE.write_text(json.dumps({"models": dict(sorted(models.items()))}, indent=1) + "\n")
    for key in sorted({*marked, *models}):
        path = catalog.path_of(key)
        if stamp(path, links.of(path.stem)):
            print(f"{key}: {links.of(path.stem) or 'unlinked'}")
    open_ = [k for k in catalog.keys() if not marked.get(k, {}).get("reviewed")]
    print(f"{len(models)} models with links; {len(open_)} not marked reviewed")


if __name__ == "__main__":
    main()
