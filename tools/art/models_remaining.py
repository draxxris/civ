"""List the improvements and resources whose map model has not yet been rebuilt.

Run: mise run art:models-remaining

The improvements and resources come from the game's data (World/data/improvement.json and bonus.json), those that have a
model in World/art/models. The finished ones are the rows of the tables in docs/MAP-MODELS.md, matched by the id in
backquotes. What is in the first and not in the second remains. One that has concepts in docs/resource-concepts but no
row is marked, since its model may be in work.

A row that links to concepts was built from a chosen picture. The link says which folder must be there: usually the model's
own, but several models may share one (minerals). A row without a link was built without one, and is counted
apart, and named when concepts have been drawn for it since: it is being built again. Exits with an error when a row
names an id that has no model, links to concepts that are not there, or is there twice.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from content_roots import module_dir  # noqa: E402

DONE = REPO / "docs" / "MAP-MODELS.md"
CONCEPTS = REPO / "docs" / "resource-concepts"
LINK = re.compile(r"\]\(resource-concepts/([^)]+)\)")
KINDS = {"improvement": "improvement.json", "resource": "bonus.json"}
ROW = re.compile(r"^\|[^|]*\|\s*`([a-z0-9_]+)`\s*\|(.*)$", re.MULTILINE)


def modelled(data: str) -> dict[str, str]:
    """Every entry of a World data file that has a model: id to the name the player sees."""
    world = module_dir("World")
    entries = json.loads((world / "data" / data).read_text(encoding="utf-8"))
    named = {entry["id"].partition(":")[2]: entry["name"] for entry in entries}
    return {id: name for id, name in named.items() if (world / "art" / "models" / f"{id}.glb").is_file()}


def listed(text: str) -> list[tuple[str, str | None]]:
    """The rows of the tables: each an id and the folder of concepts it links to, None without one."""
    found = []
    for id, rest in ROW.findall(text):
        link = LINK.search(rest)
        found.append((id, link[1] if link else None))
    return found


def faults(rows: list[tuple[str, str | None]], models: set[str]) -> list[str]:
    """What is wrong with the tables' rows (listed)."""
    ids = [id for id, _ in rows]
    found = [f"{id} is listed twice" for id in sorted({id for id in ids if ids.count(id) > 1})]
    found += [f"{id} has no model" for id in ids if id not in models]
    found += [f"{id} links to {folder}, which is not in docs/resource-concepts"
              for id, folder in rows if folder and not (CONCEPTS / folder).is_dir()]
    return found


def main() -> int:
    kinds = {kind: modelled(data) for kind, data in KINDS.items()}
    rows = listed(DONE.read_text(encoding="utf-8"))
    wrong = faults(rows, {id for models in kinds.values() for id in models})
    for fault in wrong:
        print(f"{DONE.relative_to(REPO)}: {fault}", file=sys.stderr)
    if wrong:
        return 1
    done = dict(rows)
    for kind, models in kinds.items():
        pictured = sum(done.get(id) is not None for id in models)
        plain = sum(id in done for id in models) - pictured
        remaining = sorted((name, id) for id, name in models.items() if id not in done)
        print(f"{len(models)} {kind} models: {pictured} built from a concept, {plain} built without one, "
              f"{len(remaining)} remaining")
        for name, id in remaining:
            print(f"  {name:<28}{id}{'  (concepts drawn)' if (CONCEPTS / id).is_dir() else ''}")
        for id, name in models.items():
            if id in done and done[id] is None and (CONCEPTS / id).is_dir():
                print(f"  {name:<28}{id}  (finished without a concept, new concepts drawn)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
