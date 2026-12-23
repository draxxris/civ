"""List the improvements whose model has not yet been rebuilt from a chosen concept picture.

Run: mise run art:improvements-remaining

The improvements come from the game's data (World/data/improvement.json), those that have a model in World/art/models.
The finished ones are the rows of the table in docs/IMPROVEMENT-MODELS.md, matched by the id in backquotes. What is in
the first and not in the second remains. An improvement that has concepts in docs/resource-concepts but no row is marked,
since its model may be in work.

Exits with an error when the table names an id that has no model or no concepts, or names one twice.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from content_roots import module_dir  # noqa: E402

DONE = REPO / "docs" / "IMPROVEMENT-MODELS.md"
CONCEPTS = REPO / "docs" / "resource-concepts"
ROW = re.compile(r"^\|[^|]*\|\s*`([a-z0-9_]+)`\s*\|", re.MULTILINE)


def modelled() -> dict[str, str]:
    """Every improvement that has a model: id to the name the player sees."""
    world = module_dir("World")
    entries = json.loads((world / "data" / "improvement.json").read_text(encoding="utf-8"))
    named = {entry["id"].partition(":")[2]: entry["name"] for entry in entries}
    return {id: name for id, name in named.items() if (world / "art" / "models" / f"{id}.glb").is_file()}


def faults(rows: list[str], models: dict[str, str]) -> list[str]:
    """What is wrong with the table's rows."""
    found = [f"{id} is listed twice" for id in sorted({id for id in rows if rows.count(id) > 1})]
    found += [f"{id} has no model" for id in rows if id not in models]
    found += [f"{id} has no folder in docs/resource-concepts" for id in rows if not (CONCEPTS / id).is_dir()]
    return found


def main() -> int:
    models = modelled()
    rows = ROW.findall(DONE.read_text(encoding="utf-8"))
    wrong = faults(rows, models)
    for fault in wrong:
        print(f"{DONE.relative_to(REPO)}: {fault}", file=sys.stderr)
    if wrong:
        return 1
    remaining = sorted((name, id) for id, name in models.items() if id not in rows)
    print(f"{len(rows)} of {len(models)} improvement models are finished, {len(remaining)} remain:")
    for name, id in remaining:
        print(f"  {name:<28}{id}{'  (concepts drawn)' if (CONCEPTS / id).is_dir() else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
