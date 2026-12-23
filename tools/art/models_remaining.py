"""List the improvements and resources whose map model is in work or has not yet been rebuilt.

Run: mise run art:models-remaining

docs/MAP-MODELS.md has a row for each improvement and resource of the game's data (World/data/improvement.json and bonus.json)
that has a model in World/art/models. A row is matched by the id in backquotes, and its Status column says where the model is: "Done",
"Not started", or "In work" with what is being changed. "Done" may also be followed by what is wanted later.

A row that links to concepts is built from a chosen picture. The link says which folder must be there: usually the model's own,
but several models may share one (minerals). Exits with an error when a model has no row, or a row names an id that has no
model, is there twice, links to concepts that are not there, or has another status.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from content_roots import module_dir  # noqa: E402

DONE = REPO / "docs" / "MAP-MODELS.md"
CONCEPTS = REPO / "docs" / "resource-concepts"
LINK = re.compile(r"\]\(resource-concepts/([^)]+)\)")
KINDS = {"improvement": "improvement.json", "resource": "bonus.json"}
STATES = ("Done", "In work", "Not started")


class Row(NamedTuple):
    """A row of the tables: the model's id, the folder of concepts it links to (None without one), the group or module that builds it,
    and what its size and status columns say."""
    id: str
    concepts: str | None
    builder: str
    size: str
    status: str


def modelled(data: str) -> dict[str, str]:
    """Every entry of a World data file that has a model: id to the name the player sees."""
    world = module_dir("World")
    entries = json.loads((world / "data" / data).read_text(encoding="utf-8"))
    named = {entry["id"].partition(":")[2]: entry["name"] for entry in entries}
    return {id: name for id, name in named.items() if (world / "art" / "models" / f"{id}.glb").is_file()}


def _tables(text: str):
    """Every line of the document with its cells by column name; None for a line that is not a model's row."""
    columns = None
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")] if line.startswith("|") else None
        if cells is None:
            columns = None
        elif columns is None:
            columns, cells = cells, None
        elif set(line) <= set("|- :"):
            cells = None
        yield line, dict(zip(columns, cells, strict=True)) if cells and "Id" in columns else None


def rows(text: str) -> list[Row]:
    """The rows of the tables."""
    found = []
    for _, cells in _tables(text):
        if cells:
            link = LINK.search(cells.get("Concepts", ""))
            builder = cells.get("Group") or cells.get("Module") or ""
            found.append(Row(cells["Id"].strip("`"), link[1] if link else None, builder.strip("`"), cells["Size check"], cells["Status"]))
    return found


def set_cell(text: str, id: str, column: str, value: str) -> str:
    """The document with one cell of a model's row changed."""
    lines = []
    for line, cells in _tables(text):
        if cells and cells["Id"] == f"`{id}`":
            line = f"| {' | '.join({**cells, column: value}.values())} |"
        lines.append(line)
    return "\n".join(lines) + "\n"


def faults(listed: list[Row], models: set[str]) -> list[str]:
    """What is wrong with the tables' rows."""
    ids = [row.id for row in listed]
    found = [f"{id} is listed twice" for id in sorted({id for id in ids if ids.count(id) > 1})]
    found += [f"{id} has no model" for id in ids if id not in models]
    found += [f"{id} has no row" for id in sorted(models - set(ids))]
    found += [f"{row.id} links to {row.concepts}, which is not in docs/resource-concepts"
              for row in listed if row.concepts and not (CONCEPTS / row.concepts).is_dir()]
    found += [f"{row.id} has the status {row.status!r}, which starts with none of {', '.join(STATES)}"
              for row in listed if not row.status.startswith(STATES)]
    return found


def main() -> int:
    kinds = {kind: modelled(data) for kind, data in KINDS.items()}
    listed = rows(DONE.read_text(encoding="utf-8"))
    wrong = faults(listed, {id for models in kinds.values() for id in models})
    for fault in wrong:
        print(f"{DONE.relative_to(REPO)}: {fault}", file=sys.stderr)
    if wrong:
        return 1
    by_id = {row.id: row for row in listed}
    for kind, models in kinds.items():
        of_state = {state: sorted((name, id) for id, name in models.items() if by_id[id].status.startswith(state)) for state in STATES}
        print(f"{len(models)} {kind} models: " + ", ".join(f"{len(found)} {state.lower()}" for state, found in of_state.items()))
        for state in STATES[1:]:
            for name, id in of_state[state]:
                drawn = state == "Not started" and (CONCEPTS / id).is_dir()
                print(f"  {name:<28}{id:<44}{by_id[id].status}{' (concepts drawn)' if drawn else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
