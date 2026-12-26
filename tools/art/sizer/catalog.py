"""What the sizer can resize: every improvement model, its parts, their heights and which slider moves which."""
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / "src/Ariel.Rules/World/art/models"
EXTRA = ("goody_hut", "city_ruins", "city_ruins_arcology")
WATER = ("extraction_facility", "fishing_boats", "offshore_platform", "sea_fort", "submerged_town", "whaling_boats")
# Parts that follow the ground or the water: the game drapes or places them, so they have no size of their own.
GROUND = re.compile(r"^(cover|contour)_|(^|_)wash$")
# Stand-ins the game shows only when a tile is wrecked.
WRECKED = re.compile(r"_(wreck|burnt|breach|broken)$")
STONE = re.compile(r"^bank_(face|raw|lying|cut)_(granite|marble|salt|obsidian)$")
LOAD = re.compile(r"^bank_load_(\w+)$")
# Models that are one structure built from several parts: one slider, scaled about the tile's middle.
WHOLE = ("offshore_platform", "sea_fort", "extraction_facility")
# Parts that only make sense together: (model, pattern, slider name).
LINKED = [
    ("hybrid_forest", r"^(dome|nodecal_glass)$", "dome"),
    ("climate_farm", r"^(tunnel|nodecal_glass)$", "greenhouse"),
    ("watermill", r"^(mill|nodecal_wheel)$", "mill"),
    ("fort", r"^wall_", "walls"),
    ("fort", r"^(tower|roof)_\d", "towers"),
    ("future_bunker", r"^wall_", "walls"),
    ("future_bunker", r"^(turret|barrel)", "turrets"),
    ("future_bunker", r"^pylon_", "pylons"),
    ("future_bunker", r"^gate_", "gates"),
    ("bunker", r"^bank_pillbox", "pillboxes"),
    ("bunker", r"^bank_(trench|back)", "trenches"),
    ("mine", r"^bank_(cart|load)", "cart"),
    ("modern_mine", r"^bank_(cart|load)", "cart"),
    ("shaft_mine", r"^bank_(cart|load)", "cart"),
]


def path_of(key):
    name = key if key in EXTRA else f"improvement_improvement_{key}"
    return MODELS / f"{name}.glb"


def keys():
    found = [p.stem.removeprefix("improvement_improvement_") for p in MODELS.glob("improvement_improvement_*.glb")]
    return sorted([*found, *EXTRA])


def _gltf(path):
    data = path.read_bytes()
    return json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])


def _multiply(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _matrix(node):
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    s = node.get("scale", [1, 1, 1])
    t = node.get("translation", [0, 0, 0])
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def _points(gltf, index, above):
    node = gltf["nodes"][index]
    matrix = _multiply(above, _matrix(node))
    out = []
    for primitive in gltf["meshes"][node["mesh"]]["primitives"] if "mesh" in node else []:
        box = gltf["accessors"][primitive["attributes"]["POSITION"]]
        for corner in range(8):
            v = [box["max" if corner >> k & 1 else "min"][k] for k in range(3)] + [1]
            out.append([sum(matrix[r][k] * v[k] for k in range(4)) for r in range(3)])
    for child in node.get("children", []):
        out += _points(gltf, child, matrix)
    return out


def slider_of(key, part):
    """The slider that moves a part, or None when it has none."""
    if GROUND.search(part):
        return None
    if key in WHOLE:
        return "whole structure"
    if STONE.match(part):
        return "rocks"
    for model, pattern, name in LINKED:
        if model == key and re.search(pattern, part):
            return name
    return re.sub(r"_\d+$", "", part)


def group_of(key, part):
    """What is dragged and turned as one thing: a part with its stand-ins (other stones, other cart loads, its wrecked
    self) and with the parts it cannot be parted from. Numbered parts (houses, posts) each move by themselves."""
    name = WRECKED.sub("", part)
    if stone := STONE.match(name):
        return f"bank_{stone[1]}"
    if LOAD.match(name) or name == "bank_cart":
        return "cart"
    number = re.search(r"_\d+$", name)
    for model, pattern, linked in LINKED:
        if model == key and re.search(pattern, name):
            return linked + (number[0] if number else "")
    return name


def hidden(part):
    """Variants the game never draws beside the one shown: one stone, one cart load, nothing wrecked."""
    if WRECKED.search(part):
        return True
    if stone := STONE.match(part):
        return stone[2] != "marble"
    if load := LOAD.match(part):
        return load[1] != "iron"
    return False


def model(key):
    gltf = _gltf(path_of(key))
    identity = [[int(i == j) for j in range(4)] for i in range(4)]
    parts = []
    for index in gltf["scenes"][0]["nodes"]:
        node = gltf["nodes"][index]
        points = _points(gltf, index, identity)
        if not points:
            continue
        name = node["name"]
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        origin = node.get("translation", [0, 0, 0])
        centre = [(lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2]
        near = abs(centre[0] - origin[0]) + abs(centre[1] - origin[2]) < 0.12
        parts.append({"name": name, "slider": slider_of(key, name), "hidden": hidden(name), "top": round(hi[1], 4),
                      "pivot": [origin[0], origin[2]] if near else [round(c, 4) for c in centre],
                      "assembly": key in WHOLE, "box": (lo, hi)})
    for part in parts:
        if part["assembly"]:
            part["pivot"] = [0, 0]
    boxes = {}
    for part in parts:
        lo, hi = part.pop("box")
        part["group"] = group_of(key, part["name"])
        if not part["hidden"]:
            boxes.setdefault(part["group"], []).append((lo, hi))
    for part in parts:
        shown = boxes.get(part["group"])
        # The middle a group turns about: of what is shown of it.
        part["centre"] = [round((min(b[0][k] for b in shown) + max(b[1][k] for b in shown)) / 2, 4)
                          for k in (0, 2)] if shown else part["pivot"]
    return {"key": key, "water": key in WATER, "parts": parts}
