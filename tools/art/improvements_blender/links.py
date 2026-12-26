"""Parts of an improvement a road may never move apart, such as a water tower and the pump house its pipe runs to, as
marked in the model sizer's /links page. links.json names them for each model; run.py writes them into the GLB as the scene
extra "linked" (groups parted by semicolons, names by commas). tools/art/sizer/fold_links.py writes the file."""
from __future__ import annotations

import json
from pathlib import Path

FILE = Path(__file__).with_name("links.json")
LINKS = json.loads(FILE.read_text())["models"]


def of(stem):
    """The extra's value for a model's file name, or None when it links nothing."""
    groups = LINKS.get(stem.removeprefix("improvement_improvement_"))
    return ";".join(",".join(g) for g in groups) if groups else None


def extras(stem, given, parts):
    value = of(stem)
    if value is None:
        return given
    missing = {name for group in value.split(";") for name in group.split(",")} - set(parts)
    if missing:
        raise ValueError(f"{stem}: links.json names no part {', '.join(sorted(missing))}; mark them again in the model sizer")
    return {**given, "linked": value}
