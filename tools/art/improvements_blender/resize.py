"""The developer's sizes, set by hand in the model sizer (tools/art/sizer) and kept in sizes.json: a model's "all" factor
grows the whole tile about its middle, and each part's [factor, x, z] grows that part about the point (x, z) on the
ground, in the game's axes. A part's "taller" [from, to, extra] makes it extra higher without widening it: what lies
between the two heights above its origin is stretched, and what stands higher rides up, so doors keep their size. run.py applies them to the built parts, and here to every place the idle rules name, so
builders and idle.py go on describing the model as they lay it out."""
from __future__ import annotations

import fnmatch
import json
from pathlib import Path

from mathutils import Matrix, Vector

from . import surface

SIZES = json.loads((Path(__file__).with_name("sizes.json")).read_text())


class Size:
    """How one part, or with no part the tile itself, moves and grows."""

    def __init__(self, model, part=None):
        sizes = SIZES.get(model, {})
        self.all = sizes.get("all", 1.0)
        rows = sizes.get("parts", {})
        names = [n for n in rows if part and fnmatch.fnmatch(n, part.split("/")[0])]
        self.own, self.x, self.z = rows[names[0]] if len(names) == 1 else (1.0, 0.0, 0.0)
        tall = [v for n, v in sizes.get("taller", {}).items() if part and fnmatch.fnmatch(part.split("/")[0], n)]
        self.taller = tall[0] if tall else None

    def raised(self, y):
        if not self.taller:
            return y
        low, high, extra = self.taller
        if y <= low:
            return y
        return y + extra if y >= high else y + extra * (y - low) / (high - low)

    @property
    def factor(self):
        return self.all * self.own

    def point(self, p):
        x, y, z = p
        return [round(self.all * (self.x + (x - self.x) * self.own), 4), round(self.raised(self.factor * y), 4),
                round(self.all * (self.z + (z - self.z) * self.own), 4)]


def apply(model, objects):
    """Grow the built parts: each object's mesh about its own origin and its place about the part's point."""
    for ob in objects:
        size = Size(model, ob.name)
        if size.taller:
            for vertex in ob.data.vertices:
                vertex.co.z = size.raised(vertex.co.z)
        if size.factor == 1.0 and size.own == 1.0:
            continue
        surface.move_carried(ob, lambda x, z: (x * size.factor, z * size.factor))
        if ob.parent:  # placed against its parent, which moves it
            ob.location *= size.factor
        else:
            game = size.point((ob.location.x, ob.location.z, -ob.location.y))
            ob.location = Vector((game[0], -game[2], game[1]))
        if surface.is_cover(ob):  # a cover's height follows the ground: only its outline grows
            ob.data.transform(Matrix.Diagonal((size.factor, size.factor, 1.0, 1.0)))
        else:
            ob.data.transform(Matrix.Scale(size.factor, 4))


def extras(model, given):
    """The idle rules and effects with their places, reaches and sizes moved as their parts were."""
    if model not in SIZES:
        return given
    moved = dict(given)
    if "clearDisc" in given:  # [x, z, radius]
        size = Size(model)
        moved["clearDisc"] = [round(v * size.all, 3) for v in given["clearDisc"]]
    for key in ("anim", "effects"):
        if key in given:
            moved[key] = [_entry(model, entry) for entry in given[key]]
    return moved


def _entry(model, entry):
    size = Size(model, entry.get("part"))
    e = dict(entry)
    for key in ("pivot", "at"):
        if key in e:
            e[key] = size.point(e[key])
    if "box" in e:
        e["box"] = size.point(e["box"][:3]) + size.point(e["box"][3:])
    if "cyl" in e:  # centre, axis, then the reach along the axis and the radius
        c = e["cyl"]
        e["cyl"] = size.point(c[:3]) + list(c[3:6]) + [round(v * size.factor, 4) for v in c[6:]]
    if "ramp" in e:  # a direction, and from where to where along it
        dx, dy, dz, start, end = e["ramp"]
        shift = dx * size.all * size.x * (1 - size.own) + dz * size.all * size.z * (1 - size.own)
        e["ramp"] = [dx, dy, dz, round(start * size.factor + shift, 4), round(end * size.factor + shift, 4)]
    for key in ("radius", "height", "halo"):
        if key in e:
            e[key] = round(e[key] * size.factor, 4)
    if "amp" in e and e.get("move") in ("bob", "wave"):  # a length, where the other moves' are angles
        e["amp"] = round(e["amp"] * size.factor, 4)
    return e
