"""Where the developer dragged and turned the parts in the model sizer (tools/art/sizer), kept in layout.json: for each
part [turn, x, z], a turn in degrees about the tile's middle (anticlockwise seen from above) followed by a shift over the
ground, in the game's axes. Heights never change. run.py applies it to the built and sized parts, and here to every place
and direction the idle rules name, so builders, sizes.json and idle.py go on describing the model before it was arranged.
tools/art/sizer/fold.py adds a new export to the file."""
from __future__ import annotations

import fnmatch
import json
import math
from pathlib import Path

from mathutils import Matrix, Vector

from . import surface

FILE = Path(__file__).with_name("layout.json")
PLACES = json.loads(FILE.read_text())["models"]
STILL = (0.0, 0.0, 0.0)


def turned(x, z, degrees):
    a = math.radians(degrees)
    return x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)


def point(place, p):
    turn, dx, dz = place
    x, z = turned(p[0], p[2], turn)
    return [round(x + dx, 4), p[1], round(z + dz, 4)]


def back(place, p):
    """Where a point of the arranged tile stood before the part that carries it was moved."""
    turn, dx, dz = place
    x, z = turned(p[0] - dx, p[2] - dz, -turn)
    return [x, p[1], z]


def of(model, part):
    return tuple(PLACES.get(model, {}).get(part, STILL))


def apply(model, objects):
    for ob in objects:
        turn, dx, dz = of(model, ob.name)
        if turn:
            surface.move_carried(ob, lambda x, z: turned(x, z, turn))
            own = ob.rotation_euler.to_matrix().to_4x4()
            ob.data.transform(own.inverted() @ Matrix.Rotation(math.radians(turn), 4, "Z") @ own)
        if ob.parent:  # placed against its parent, which shifts it
            x, z = turned(ob.location.x, -ob.location.y, turn)
            ob.location = Vector((x, -z, ob.location.z))
        else:
            x, _, z = point((turn, dx, dz), (ob.location.x, 0.0, -ob.location.y))
            ob.location = Vector((x, -z, ob.location.z))


def extras(model, given):
    """The model's scene extras with everything the idle rules place moved as the parts they belong to were."""
    places = PLACES.get(model)
    if not places:
        return given
    moved = dict(given)
    for key in ("anim", "effects"):
        if key in given:
            moved[key] = [_entry(model, places, entry) for entry in given[key]]
    if "clearDisc" in given:  # [x, z, radius]: goes where its parts went, on average
        x, z, radius = given["clearDisc"]
        ends = [point(place, (x, 0.0, z)) for place in places.values()]
        moved["clearDisc"] = [round(sum(e[0] for e in ends) / len(ends), 3), round(sum(e[2] for e in ends) / len(ends), 3), radius]
    return moved


def _place(model, places, entry):
    """The one move of an entry's part. An effect tied to no part goes with the part that stands nearest it."""
    part = entry.get("part")
    if part is None:
        at = entry.get("at")
        if not at:
            return STILL
        return tuple(min(places.values(), key=lambda p: math.dist(point(p, at), at)))
    pattern = part.split("/")[0]
    found = {tuple(v) for name, v in places.items() if fnmatch.fnmatch(name, pattern)}
    if len(found) > 1 and any(k in entry for k in ("pivot", "at", "box", "cyl", "ramp", "axis")):
        raise ValueError(f"{model}: one idle rule for {part}, whose parts were moved differently")
    return found.pop() if len(found) == 1 else STILL


def _entry(model, places, entry):
    place = _place(model, places, entry)
    if place == STILL:
        return entry
    turn = place[0]
    e = dict(entry)

    def way(v):
        x, z = turned(v[0], v[2], turn)
        return [round(x, 4), v[1], round(z, 4)]

    for key in ("pivot", "at"):
        if key in e:
            e[key] = point(place, e[key])
    if "axis" in e:
        e["axis"] = way(e["axis"])
    if "box" in e:  # the box round the turned corners
        x0, y0, z0, x1, y1, z1 = e["box"]
        ends = [point(place, (x, 0.0, z)) for x in (x0, x1) for z in (z0, z1)]
        e["box"] = [min(p[0] for p in ends), y0, min(p[2] for p in ends), max(p[0] for p in ends), y1, max(p[2] for p in ends)]
    if "cyl" in e:  # centre, axis, then the reach along the axis and the radius
        c = e["cyl"]
        e["cyl"] = point(place, c[:3]) + way(c[3:6]) + list(c[6:])
    if "ramp" in e:  # a direction, and from where to where along it
        dx, dy, dz, start, end = e["ramp"]
        nx, _, nz = way((dx, dy, dz))
        shift = nx * place[1] + nz * place[2]
        e["ramp"] = [nx, dy, nz, round(start + shift, 4), round(end + shift, 4)]
    return e
