#!/usr/bin/env python3
"""Add the moves of a sizer export to tools/art/improvements_blender/layout.json, which the model build applies.

Run: mise run art:sizer-layout [-- EXPORT]
It refuses an export made against other models than the ones now built, and so also folding one twice after a rebuild.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import catalog

LAYOUT = catalog.ROOT / "tools/art/improvements_blender/layout.json"


def turned(x, z, degrees):
    a = math.radians(degrees)
    return x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)


def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / ".local/share/ariel-sizer/export.json"
    text = source.read_bytes()
    export = json.loads(text)["models"]
    data = json.loads(LAYOUT.read_text()) if LAYOUT.exists() else {}
    models = data.setdefault("models", {})
    digest = hashlib.sha256(text).hexdigest()
    if digest in data.get("folded", []):
        raise SystemExit("This export is already in layout.json.")
    stale = []
    for key, model in export.items():
        centres = {p["group"]: p["centre"] for p in catalog.model(key)["parts"]} if model.get("moves") else {}
        stale += [f"{key}/{group}" for group, move in model.get("moves", {}).items()
                  if group not in centres or max(abs(a - b) for a, b in zip(move["from"], centres[group])) > 0.003]
    if stale:
        raise SystemExit("Made against other models than those built now: " + ", ".join(stale))
    for key, model in export.items():
        name = key if key in catalog.EXTRA else f"improvement_improvement_{key}"
        for move in model.get("moves", {}).values():
            fx, fz = move["from"]
            rx, rz = turned(fx, fz, move["turn"])
            # The move as one turn about the tile's middle and a shift: p' = R p + t.
            turn, tx, tz = move["turn"], fx + move["x"] - rx, fz + move["z"] - rz
            for part in move["parts"]:
                old_turn, old_x, old_z = models.setdefault(name, {}).get(part, (0.0, 0.0, 0.0))
                ox, oz = turned(old_x, old_z, turn)
                models[name][part] = [round(old_turn + turn, 1), round(ox + tx, 4), round(oz + tz, 4)]
    data.setdefault("folded", []).append(digest)
    LAYOUT.write_text(json.dumps(data, indent=1) + "\n")
    print(f"Folded {sum(bool(m.get('moves')) for m in export.values())} models into {LAYOUT.relative_to(catalog.ROOT)}")


if __name__ == "__main__":
    main()
