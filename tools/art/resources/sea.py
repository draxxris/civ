"""Sea resources: a few creatures, far bigger than life, breaking the surface (y = 0) so they show from above.

- fish: three tuna leaping, dark blue over silver, with yellow fins;
- shrimp: three curled, banded, coral-pink shrimps springing from the water;
- crab: a big red crab and a smaller one on wet rocks;
- clam: a heap of smooth, tightly shut clams in banded browns and creams on a sand bank, unlike the open oysters;
- pearls: a giant dark oyster open on a reef rock, its nacre and pearl showing, and a smaller one beside it;
- whale: one whale swimming, its back and raised flukes out of the water, blowing a spout.

They show the animal only: no pots, nets or boats. What lies under y = 0 shows faintly through the water. Nothing here
takes the baked ground occlusion (run.py), which would blacken what is under water: every mesh carries its own shade.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from .bodies import clam_valve, curve, fin, loft, tube, valve
from .foliage import GOLDEN_ANGLE, at, lit
from .geometry import Mesh, blob, box_uvs, chisel, finish, merge, orient, turned
from .noise import periodic
from .textures import SIZE, _grain, _image, _mix, _rgb
from .writer import Material, Part


# --- skins --------------------------------------------------------------------------------------------------------

def _uv() -> tuple[np.ndarray, np.ndarray]:
    v, u = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    return u, v


def _smooth(low: float, high: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def _down(u: np.ndarray) -> np.ndarray:
    """How far round a lofted body u lies from its back: 0 on the back, 1 on the belly."""
    return 1 - np.abs(u * 2 - 1)


def tuna_skin() -> Image.Image:
    """Deep blue back, a bright line where it meets the silver flank, a white belly, and soft scales."""
    u, v = _uv()
    down = _down(u) + 0.03 * np.sin(v * math.tau * 2)
    base = _mix(_rgb(0x1B4A82)[None, None], _rgb(0x2F7FB8)[None, None], _smooth(0.1, 0.38, down))
    base = _mix(base, _rgb(0xBFD6E2)[None, None], _smooth(0.38, 0.46, down))
    base = _mix(base, _rgb(0xF6F8F6)[None, None], _smooth(0.55, 0.85, down))
    row = np.floor(v * 34)
    scale = np.abs(np.sin(np.pi * (u * 26 + 0.5 * (row % 2)))) * np.abs(np.sin(np.pi * v * 34))
    return _image(base * (0.92 + 0.12 * scale * _smooth(0.2, 0.3, v))[..., None])


def whale_skin() -> Image.Image:
    """Slate blue, mottled, over a pale throat and belly grooved lengthways from the chin."""
    u, v = _uv()
    down = _down(u) + 0.05 * (periodic((SIZE, SIZE), 14, 811) - 0.5)
    base = _mix(_rgb(0x284866)[None, None], _rgb(0x4C7898)[None, None], _smooth(0.35, 0.7, periodic((SIZE, SIZE), 14, 812)))
    base = _mix(base, _rgb(0x9DBBCB)[None, None], _smooth(0.72, 0.8, periodic((SIZE, SIZE), 5, 813)) * 0.6)
    groove = np.abs(np.sin(np.pi * u * 30)) ** 0.5
    pale = _rgb(0xE6EAE6)[None, None] * (0.72 + 0.28 * groove)[..., None]
    belly = _smooth(0.44, 0.49, down) * (1 - _smooth(0.5, 0.72, v))
    return _image(_mix(base, pale, belly))


def shrimp_skin() -> Image.Image:
    """Coral bands with pale joints between, the belly paler."""
    u, v = _uv()
    band = np.abs(np.sin(np.pi * v * 9)) ** 0.6
    base = _mix(_rgb(0xFFD2B4)[None, None], _rgb(0xF2684A)[None, None], band)
    return _image(_mix(base, _rgb(0xFFD8C0)[None, None], _smooth(0.55, 0.95, _down(u)) * 0.6))


def crab_shell() -> Image.Image:
    """Bright red with darker mottling and a few pale freckles."""
    base = _mix(_rgb(0xD8341C)[None, None], _rgb(0xA81E14)[None, None], _smooth(0.45, 0.8, periodic((SIZE, SIZE), 12, 821)))
    fleck = _smooth(0.74, 0.84, periodic((SIZE, SIZE), 5, 822))
    return _image(_mix(base, _rgb(0xFF9A6A)[None, None], fleck * 0.7))


def clam_shell(pale: int, dark: int, seed: int) -> Image.Image:
    """Growth bands that follow the lip, from pale to dark, with fine lines between them and a pale beak at the hinge."""
    _, v = _uv()
    wave = v + 0.025 * periodic((SIZE, SIZE), 22, seed)
    band = _smooth(0.35, 0.75, 0.5 + 0.5 * np.sin(wave * math.tau * 4.5)) * _smooth(0.12, 0.35, v)
    line = np.abs(np.sin(wave * math.pi * 22)) ** 0.5
    base = _mix(_rgb(pale)[None, None], _rgb(dark)[None, None], band * 0.5)
    return _image(base * (0.7 + 0.3 * line)[..., None] * _grain(seed + 1, 0.08))


def oyster_shell() -> Image.Image:
    """Rough grey-brown leaves of shell, one over the next."""
    u, v = _uv()
    edge = (v * 7 + 0.9 * periodic((SIZE, SIZE), 14, 841)) % 1
    base = _mix(_rgb(0x6E6458)[None, None], _rgb(0x3E3A3A)[None, None], edge)
    base = _mix(base, _rgb(0x5E7050)[None, None], _smooth(0.6, 0.85, periodic((SIZE, SIZE), 10, 842)) * 0.6)
    return _image(base * _grain(843, 0.2))


def nacre() -> Image.Image:
    """Mother-of-pearl: white washed with pink, aqua and lilac in bands that follow the shell."""
    u, v = _uv()
    t = v * 2.2 + 0.7 * periodic((SIZE, SIZE), 24, 851)
    colour = 0.5 + 0.5 * np.cos(math.tau * (t[..., None] + np.array([0.0, 0.36, 0.66])))
    return _image(np.array([228.0, 226.0, 232.0]) + (colour - 0.5) * np.array([54.0, 44.0, 46.0]))


def reef() -> Image.Image:
    """Wet reef rock: blue-grey, crusted with weed green and a little pink coralline."""
    base = _mix(_rgb(0x5C6670)[None, None], _rgb(0x3A444E)[None, None], periodic((SIZE, SIZE), 10, 861))
    base = _mix(base, _rgb(0x5A7A3C)[None, None], _smooth(0.58, 0.75, periodic((SIZE, SIZE), 9, 862)) * 0.85)
    base = _mix(base, _rgb(0xB8768A)[None, None], _smooth(0.7, 0.8, periodic((SIZE, SIZE), 6, 863)) * 0.7)
    return _image(base * _grain(864, 0.2))


def sand() -> Image.Image:
    """Wet sand in soft wave ripples."""
    u, v = _uv()
    ripple = 0.5 + 0.5 * np.sin(math.tau * (v * 7 + 0.5 * periodic((SIZE, SIZE), 18, 871)))
    return _image(_mix(_rgb(0xE8D2A0)[None, None], _rgb(0xC4A470)[None, None], ripple * 0.6) * _grain(872, 0.1))


def foam_ring() -> Image.Image:
    """A broken ring of foam, clear elsewhere, on a square card: a thick lacy band with a thin one outside it."""
    size = SIZE * 2
    y, x = (np.mgrid[0:size, 0:size] + 0.5) / size * 2 - 1
    r = np.hypot(x, y) + 0.1 * (periodic((size, size), 40, 881) - 0.5)
    lace = periodic((size, size), 13, 882)
    inner = np.clip(1 - np.abs(r - 0.64) / 0.13, 0, 1) - 0.75 * _smooth(0.45, 0.7, lace)
    outer = np.clip(1 - np.abs(r - 0.88) / 0.05, 0, 1) - 0.9 * _smooth(0.4, 0.55, periodic((size, size), 30, 883))
    alpha = np.clip(np.maximum(inner, outer) * 3, 0, 1)
    pixels = np.full((size, size, 4), 255.0)
    pixels[..., :3] = _rgb(0xF2FAFA)
    pixels[..., 3] = alpha * 255
    return Image.fromarray(pixels.astype(np.uint8), "RGBA")


TUNA = Material("Tuna", texture=tuna_skin(), roughness=0.3, metallic=0.1)
TUNA_FIN = Material("TunaFin", colour=(0.95, 0.56, 0.04), roughness=0.5, emissive=(0.06, 0.03, 0.0))
TUNA_TAIL = Material("TunaTail", colour=(0.03, 0.11, 0.28), roughness=0.4)
WHALE = Material("Whale", texture=whale_skin(), roughness=0.5)
WHALE_FIN = Material("WhaleFin", colour=(0.035, 0.085, 0.16), roughness=0.4)
SHRIMP = Material("Shrimp", texture=shrimp_skin(), roughness=0.35, emissive=(0.05, 0.015, 0.01))
SHRIMP_LIMB = Material("ShrimpLimb", colour=(0.82, 0.15, 0.07), roughness=0.45)
CRAB = Material("Crab", texture=crab_shell(), roughness=0.35, emissive=(0.04, 0.005, 0.0), tile=0.16)
CRAB_LIMB = Material("CrabLimb", colour=(0.62, 0.045, 0.02), roughness=0.4)
CRAB_TIP = Material("CrabTip", colour=(0.05, 0.02, 0.02), roughness=0.4)
CLAMS = [Material("ClamChestnut", texture=clam_shell(0xCC9460, 0x7A3E20, 831), roughness=0.9),
         Material("ClamCream", texture=clam_shell(0xF6E4C4, 0xBC8450, 833), roughness=0.9)]
CLAM_SEAM = Material("ClamSeam", colour=(0.05, 0.03, 0.02), roughness=1.0)
OYSTER = Material("Oyster", texture=oyster_shell(), roughness=0.85)
NACRE = Material("Nacre", texture=nacre(), roughness=0.18, emissive=(0.05, 0.05, 0.06))
OYSTER_FLESH = Material("OysterFlesh", colour=(0.55, 0.42, 0.42), roughness=0.3)
PEARL = Material("Pearl", colour=(0.97, 0.94, 0.92), roughness=0.08, emissive=(0.14, 0.13, 0.14))
REEF = Material("ReefRock", texture=reef(), roughness=0.55, tile=0.3)
SAND = Material("WetSand", texture=sand(), roughness=0.8, tile=0.34)
EYE = Material("Eye", colour=(0.012, 0.012, 0.016), roughness=0.08)
FOAM = Material("Foam", texture=foam_ring(), roughness=1.0, cutout=0.5, emissive=(0.12, 0.13, 0.13))
SPRAY = Material("Spray", colour=(0.9, 0.96, 0.98), roughness=0.4, emissive=(0.16, 0.18, 0.18))


# --- shared pieces ------------------------------------------------------------------------------------------------

def ball(r: float, centre=(0.0, 0.0, 0.0), squash=(1.0, 1.0, 1.0)) -> Mesh:
    m = turned([(r * math.sin(a), -r * math.cos(a)) for a in np.linspace(0, math.pi, 10)], 14)
    return m.transformed(np.diag(np.asarray(squash, float)), centre)


def mirrored(m: Mesh) -> Mesh:
    """The mesh on the other side of the body (z reversed)."""
    return m.transformed(np.diag([1.0, 1.0, -1.0]))


def turn_of(yaw: float, pitch: float = 0.0, roll: float = 0.0) -> np.ndarray:
    """Turns a creature built heading +X: roll about its length, then pitch (nose up), then yaw about the vertical
    (positive turns its nose from +X toward -Z, away from the camera)."""
    cr, sr, cp, sp, cy, sy = (f(a) for a in (roll, pitch, yaw) for f in (math.cos, math.sin))
    return (np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[cp, -sp, 0], [sp, cp, 0], [0, 0, 1]])
            @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]]))


def posed(part: Part, turn: np.ndarray, offset=(0.0, 0.0, 0.0)) -> Part:
    part.surfaces = [(material, mesh.transformed(turn, offset)) for material, mesh in part.surfaces]
    return part


def foam(name: str, rings: list[tuple]) -> Part:
    """Foam lying on the water: rings of (x, z, half width, half depth, turn)."""
    found = []
    for k, (x, z, wide, deep, turn) in enumerate(rings):
        c, s = math.cos(turn), math.sin(turn)
        # A round card, so no clear corner widens the model's reach.
        a = np.arange(24) * math.tau / 24
        rim = np.vstack([[0.0, 0.0], np.stack([np.cos(a), np.sin(a)], axis=1)])
        flat = (rim * (wide, deep)) @ np.array([[c, s], [-s, c]])
        y = 0.006 + 0.002 * k
        found.append(Mesh(np.stack([x + flat[:, 0], np.full(25, y), z + flat[:, 1]], axis=1),
                          np.array([(0, 1 + (j + 1) % 24, 1 + j) for j in range(24)]), np.tile([0.0, 1.0, 0.0], (25, 1)),
                          0.5 + 0.5 * rim))
    return Part(name, (0, 0, 0)).add(FOAM, lit(merge(found)))


def drops(centre, reach: float, r: float, count: int, seed: int) -> Mesh:
    """Drops of water flung up round a splash."""
    rng = np.random.default_rng(seed)
    found = []
    for k in range(count):
        a, out = k * GOLDEN_ANGLE, reach * rng.uniform(0.6, 1.1)
        found.append(ball(r * rng.uniform(0.55, 1.0), np.asarray(centre) + (math.cos(a) * out, rng.uniform(0.2, 1.0) * reach, math.sin(a) * out)))
    return lit(merge(found))


def rock(name: str, seed: int, size, top: float) -> Part:
    """A wet reef rock whose top stands top above the water, darker toward and below the waterline."""
    m = finish(chisel(blob(size, seed, subdivisions=4, lumps=0.28), seed + 1, 10, 0.2, upward=0.3))
    m.positions[:, 1] += top - m.positions[:, 1].max()
    m = box_uvs(m, REEF.tile)
    m.shade = 0.6 + 0.4 * np.clip(m.positions[:, 1] / top / 0.6, 0, 1)
    return Part(name, (0, 0, 0)).add(REEF, m)


# --- fish ---------------------------------------------------------------------------------------------------------

def tuna(name: str, length: float, bend: float) -> Part:
    """A tuna along X, nose at +X, arched upward by bend."""
    s = length
    y = lambda x: -bend * s * (x / s * 2) ** 2  # noqa: E731
    xs = np.linspace(0.5, -0.42, 7) * s
    body = loft([(x, y(x), 0) for x in xs], np.array([0.04, 0.08, 0.1, 0.1, 0.075, 0.035, 0.012]) * s,
                np.array([0.05, 0.115, 0.155, 0.15, 0.11, 0.05, 0.016]) * s, blunt=0.05)
    tail_x, tail_y = xs[-1], y(xs[-1])
    lobes = [fin([(tail_x + 0.03 * s, tail_y, 0), (tail_x - 0.04 * s, tail_y + k * 0.1 * s, 0), (tail_x - 0.14 * s, tail_y + k * 0.2 * s, 0)],
                 [(tail_x - 0.03 * s, tail_y, 0), (tail_x - 0.07 * s, tail_y + k * 0.07 * s, 0), (tail_x - 0.15 * s, tail_y + k * 0.2 * s, 0)],
                 0.012 * s) for k in (1, -1)]
    top = lambda x: y(x) + 0.13 * s  # noqa: E731
    fins = [fin([(0.12 * s, top(0.12 * s), 0), (0.05 * s, top(0) + 0.08 * s, 0), (-0.06 * s, top(0) + 0.13 * s, 0)],
                [(-0.06 * s, top(-0.06 * s), 0), (-0.05 * s, top(0) + 0.05 * s, 0), (-0.08 * s, top(0) + 0.125 * s, 0)], 0.01 * s),
            fin([(-0.1 * s, y(-0.1 * s) - 0.08 * s, 0), (-0.17 * s, y(-0.1 * s) - 0.18 * s, 0), (-0.24 * s, y(-0.1 * s) - 0.23 * s, 0)],
                [(-0.2 * s, y(-0.2 * s) - 0.05 * s, 0), (-0.2 * s, y(-0.1 * s) - 0.14 * s, 0), (-0.25 * s, y(-0.1 * s) - 0.225 * s, 0)], 0.01 * s)]
    side = fin([(0.22 * s, -0.03 * s, 0.085 * s), (0.12 * s, -0.08 * s, 0.14 * s), (0.0, -0.13 * s, 0.17 * s)],
               [(0.16 * s, -0.05 * s, 0.09 * s), (0.08 * s, -0.09 * s, 0.13 * s), (-0.01 * s, -0.135 * s, 0.165 * s)], 0.01 * s)
    fins += [side, mirrored(side)]
    # Small and dark, on the silver just under the blue; eyes with whites look like a toy's.
    eyes = [ball(0.019 * s, (0.38 * s, y(0.38 * s) + 0.012 * s, k * 0.075 * s)) for k in (1, -1)]
    return (Part(name, (0, 0, 0)).add(TUNA, lit(body)).add(TUNA_FIN, lit(merge(fins))).add(TUNA_TAIL, lit(merge(lobes)))
            .add(EYE, lit(merge(eyes))))


def fish() -> list[Part]:
    # (x, z, length, height of its middle, yaw, pitch): leaping, a flank to the camera, tails near the water.
    spots = [(-0.17, -0.14, 0.42, 0.2, 0.25, 0.45), (0.2, -0.06, 0.38, 0.16, -0.3, 0.1), (-0.06, 0.2, 0.36, 0.13, 0.15, -0.35)]
    parts, rings, spray = [], [], []
    for k, (x, z, long, high, yaw, pitch) in enumerate(spots):
        turn = turn_of(yaw, pitch, -0.35)
        parts.append(at(posed(tuna(f"fish_{k}", long, 0.13), turn, (0, high, 0)), x, z, f"nodecal_fish_{k}"))
        # The water it broke: under its tail going up, under its nose coming down.
        end = turn @ np.array([(-0.42 if pitch >= 0 else 0.46) * long, 0, 0])
        rings.append((x + end[0], z + end[2], 0.13, 0.11, 0.7 * k))
        spray.append(drops((x + end[0], 0.0, z + end[2]), 0.07, 0.014, 9, 900 + k))
    return parts + [foam("nodecal_foam", rings).add(SPRAY, merge(spray))]


# --- shrimp -------------------------------------------------------------------------------------------------------

def shrimp_body(name: str, size: float, seed: int) -> Part:
    """A shrimp curled in the XY plane, back outward, its head to the upper right and its tail fan tucked under."""
    rng = np.random.default_rng(seed)
    r = size * 0.5
    angles = np.radians(np.linspace(35, 265, 9))
    spiral = np.linspace(1.1, 0.72, 9)
    spine = np.stack([np.cos(angles) * r * spiral, np.sin(angles) * r * spiral, 0 * angles], axis=1)
    body = loft(spine, np.array([0.03, 0.15, 0.2, 0.2, 0.185, 0.165, 0.14, 0.1, 0.05]) * r,
                np.array([0.03, 0.2, 0.29, 0.28, 0.25, 0.21, 0.17, 0.12, 0.06]) * r, rows=60)
    # The rings of its shell: each swells and steps down to the next.
    v = body.uvs[:, 1]
    step = (v * 9) % 1
    swell = np.where((v > 0.33) & (v < 0.95), 1 + 0.1 * (1 - step), 1.0)
    middle = np.stack([np.interp(v, np.linspace(0, 1, 100), curve(spine, 100)[:, k]) for k in range(3)], axis=1)
    body.positions = middle + (body.positions - middle) * swell[:, None]

    head, tail = spine[0], spine[-1]
    limbs = []
    # Feelers sweeping up and back over the body, and shorter ones ahead.
    for sign in (1, -1):
        limbs.append(tube([head, head + r * np.array([0.35, 0.55, sign * 0.15]), head + r * np.array([0.1, 1.25, sign * 0.4]),
                           head + r * np.array([-0.75, 1.6, sign * 0.55])], np.array([0.032, 0.025, 0.018, 0.0]) * r, rows=18, sides=6))
        limbs.append(tube([head, head + r * np.array([0.35, 0.05, sign * 0.12]), head + r * np.array([0.62, 0.22, sign * 0.2])],
                          np.array([0.045, 0.03, 0.0]) * r, sides=6))
        # Walking legs under the chest, reaching into the curl.
        for k in range(4):
            root = curve(spine, 40)[4 + 4 * k] * 0.82 + np.array([0, 0, sign * 0.1 * r])
            limbs.append(tube([root, root * 0.62 + r * np.array([0.12, -0.1, sign * 0.16]), root * 0.3 + r * np.array([0.22, -0.22, sign * 0.1])],
                              np.array([0.042, 0.032, 0.0]) * r, sides=6))
    # Its horn, and the tail fan: five leaves spread from the last ring.
    limbs.append(tube([head + r * np.array([-0.1, 0.12, 0]), head + r * np.array([0.28, 0.2, 0])], np.array([0.06, 0.0]) * r, sides=6))
    way = tail - spine[-2]
    way /= np.linalg.norm(way)
    fan = []
    for k in range(-2, 3):
        out = way * math.cos(k * 0.45) + np.array([0, 0, 1.0]) * math.sin(k * 0.45)
        leaf = ball(r * 0.2, (0, r * 0.2, 0), (0.55, 1.0, 0.18))
        fan.append(orient(leaf, out, math.pi / 2 + rng.uniform(-0.1, 0.1)).transformed(np.eye(3), tail))
    eye = curve(spine, 40)[2]
    eyes = [ball(r * 0.085, eye + r * np.array([0.1, 0.13, k * 0.17])) for k in (1, -1)]
    return (Part(name, (0, 0, 0)).add(SHRIMP, lit(body)).add(SHRIMP_LIMB, lit(merge(limbs + fan))).add(EYE, lit(merge(eyes))))


def shrimp() -> list[Part]:
    # Tipped back toward the camera, so the curl shows from above.
    spots = [(-0.2, -0.08, 0.32, 0.105, 0.2), (0.17, -0.14, 0.28, 0.09, -0.35), (0.08, 0.2, 0.26, 0.085, 0.5)]
    parts, rings, spray = [], [], []
    for k, (x, z, size, high, yaw) in enumerate(spots):
        tip = np.array([[1, 0, 0], [0, math.cos(-0.6), -math.sin(-0.6)], [0, math.sin(-0.6), math.cos(-0.6)]])
        parts.append(at(posed(shrimp_body(f"shrimp_{k}", size, 910 + k), turn_of(yaw) @ tip, (0, high, 0)), x, z, f"nodecal_shrimp_{k}"))
        rings.append((x, z + 0.04, size * 0.55, size * 0.45, 0.9 * k))
        spray.append(drops((x, 0.0, z + 0.04), size * 0.3, 0.011, 8, 915 + k))
    return parts + [foam("nodecal_foam", rings).add(SPRAY, merge(spray))]


# --- crab ---------------------------------------------------------------------------------------------------------

def crab_body(name: str, s: float) -> Part:
    """A crab facing +Z, s across its shell, standing on y = 0: a broad domed shell, four jointed legs a side, two
    big raised claws and eyes on stalks."""
    points = blob((0.5 * s, 0.2 * s, 0.36 * s), 5, subdivisions=4, lumps=0.0)
    p = points.positions
    # Broadest ahead of its middle, with a flatter underside and small teeth along the front edge.
    p[:, 0] *= 1 + 0.35 * p[:, 2] / s
    p[:, 1] *= np.where(p[:, 1] < 0, 0.6, 1.0)
    edge = np.clip(1 - np.abs(p[:, 1]) / (0.06 * s), 0, 1) * np.clip(p[:, 2] / (0.3 * s), 0, 1)
    p[:, [0, 2]] *= (1 + 0.05 * edge * np.sign(np.sin(np.arctan2(p[:, 0], p[:, 2]) * 13)))[:, None]
    p[:, 1] += 0.26 * s
    shell = box_uvs(finish(points), CRAB.tile)
    limbs, tips, claws = [], [], []
    for side in (1, -1):
        for k in range(4):
            z = (0.12 - 0.14 * k) * s
            spread = 0.1 * s * (1 - k)
            root = np.array([side * 0.4 * s, 0.24 * s, z])
            knee = root + np.array([side * 0.26 * s, 0.17 * s, spread * 0.8])
            foot = root + np.array([side * 0.5 * s, -0.12 * s, spread * 1.6])
            limbs.append(tube([root, knee, foot], np.array([0.05, 0.055, 0.042, 0.032]) * s))
            tips.append(tube([foot - (foot - knee) * 0.04, foot + np.array([side * 0.07 * s, -0.13 * s, spread * 0.3])], np.array([0.032, 0.02, 0.0]) * s))
        # The claw, held up and out to the side: a fat hand and two curved fingers, open toward the sky and spread across
        # the view of the camera.
        elbow = np.array([side * 0.74 * s, 0.32 * s, 0.34 * s])
        hand = np.array([side * 0.74 * s, 0.6 * s, 0.5 * s])
        limbs.append(tube([(side * 0.38 * s, 0.24 * s, 0.2 * s), elbow, hand], np.array([0.06, 0.08, 0.07]) * s))
        way = np.array([-side * 0.12, 0.9, -0.3])
        way /= np.linalg.norm(way)
        across = np.array([side * 1.0, 0.12, 0.0])
        claws.append(orient(ball(0.19 * s, (0, 0, 0), (1.0, 1.05, 0.62)), way).transformed(np.eye(3), hand + way * 0.06 * s))
        for sign, thick in ((1, 0.105), (-1, 0.075)):
            a = hand + way * 0.14 * s + across * sign * 0.1 * s
            b = hand + way * 0.34 * s + across * sign * 0.2 * s
            c = hand + way * 0.56 * s + across * sign * 0.05 * s
            claws.append(tube([a, b, c], np.array([1.0, 0.85, 0.1]) * thick * s, rows=16, sides=10))
            tips.append(ball(0.022 * s, c))
    stalks = [tube([(k * 0.1 * s, 0.32 * s, 0.32 * s), (k * 0.13 * s, 0.5 * s, 0.4 * s)], np.array([0.03, 0.026]) * s) for k in (1, -1)]
    eyes = [ball(0.042 * s, (k * 0.13 * s, 0.515 * s, 0.405 * s), (0.9, 1.15, 0.9)) for k in (1, -1)]
    claw = box_uvs(merge(claws), CRAB.tile)
    return (Part(name, (0, 0, 0)).add(CRAB, lit(shell)).add(CRAB, lit(claw)).add(CRAB_LIMB, lit(merge(limbs + stalks)))
            .add(CRAB_TIP, lit(merge(tips))).add(EYE, lit(merge(eyes))))


def crab() -> list[Part]:
    rocks = [at(rock("rock", 921, (0.27, 0.14, 0.2), 0.08), -0.12, -0.06, "nodecal_rock_a"),
             at(rock("rock", 922, (0.18, 0.12, 0.15), 0.05), 0.24, 0.13, "nodecal_rock_b")]
    big = at(posed(crab_body("crab", 0.3), turn_of(0.15), (0, 0.055, 0)), -0.12, -0.06, "nodecal_crab_a")
    small = at(posed(crab_body("crab", 0.2), turn_of(-0.45), (0, 0.032, 0)), 0.24, 0.13, "nodecal_crab_b")
    return [*rocks, big, small, foam("nodecal_foam", [(-0.12, -0.05, 0.38, 0.29, 0.2), (0.24, 0.14, 0.26, 0.22, 1.1)])]


# --- clam and pearls ----------------------------------------------------------------------------------------------

def bivalve(radius: float, dome: float, ribs: int, rib: float, gape: float, long: float = 1.0) -> tuple[list[Mesh], list[Mesh]]:
    """An open shell facing +Z on y = 0, its hinge behind: (outsides, insides) of the lower and the raised valve."""
    outside, inside = valve(radius, dome, ribs, rib, long=long)
    flip = np.diag([1.0, -1.0, 1.0])
    c, s = math.cos(gape), math.sin(gape)
    # Raising the lip (+Z) turns it up about the hinge.
    lift = np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
    offset = np.array([0, dome * 0.8, -radius * long * 0.5])
    return ([m.transformed(t, offset) for m, t in ((outside, flip), (outside, lift))],
            [m.transformed(t, offset) for m, t in ((inside, flip), (inside, lift))])


def shut_clam(r: float, shell: Material) -> list[tuple[Material, Mesh]]:
    """A fat clam shut tight, centred on the origin and lying flat, its lip toward +Z: two valves with a dark seam
    between them. It has no shade of its own, so the clams darken where they touch and meet the sand."""
    half = clam_valve(r, r * 0.8, r * 0.5, 9, r * 0.04).transformed(np.eye(3), (0, r * 0.015, 0))
    seam = turned([(math.sin(t), -math.cos(t)) for t in np.linspace(0, math.pi, 9)], 32).transformed(np.diag([r * 0.965, r * 0.2, r * 0.765]))
    return [(shell, half), (shell, half.transformed(np.diag([1.0, -1.0, 1.0]))), (CLAM_SEAM, lit(seam))]


def clam() -> list[Part]:
    bank = finish(blob((0.46, 0.1, 0.36), 931, subdivisions=4, lumps=0.16))
    bank.positions[:, 1] += 0.035 - bank.positions[:, 1].max()
    parts = [at(Part("bank", (0, 0, 0)).add(SAND, lit(box_uvs(bank, SAND.tile))), 0, 0, "nodecal_bank")]
    # (x, z, size, height of its middle, yaw, how far its lip is raised, roll, colour): the lips tip up toward the
    # camera, so both halves and the seam between them show.
    spots = [(-0.21, -0.09, 0.165, 0.1, -0.5, 0.3, 0.15, 0), (0.06, -0.17, 0.155, 0.09, 0.15, 0.35, -0.1, 1),
             (0.26, 0.0, 0.15, 0.09, 0.7, 0.3, -0.2, 0), (-0.13, 0.17, 0.14, 0.085, -0.25, 0.45, 0.1, 1),
             (0.13, 0.17, 0.135, 0.08, 0.4, 0.4, 0.0, 0), (0.02, 0.0, 0.145, 0.16, -0.15, 0.25, 0.25, 1)]
    for k, (x, z, r, high, yaw, lift, roll, colour) in enumerate(spots):
        c, sn, cr, sr = math.cos(lift), math.sin(lift), math.cos(roll), math.sin(roll)
        turn = (turn_of(yaw) @ np.array([[1, 0, 0], [0, c, sn], [0, -sn, c]]) @ np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]))
        part = Part("clam", (0, 0, 0))
        for material, mesh in shut_clam(r, CLAMS[colour]):
            part.add(material, mesh)
        parts.append(at(posed(part, turn, (0, high, 0)), x, z, f"nodecal_clam_{k}"))
    return [*parts, foam("nodecal_foam", [(0, 0, 0.56, 0.45, 0.3)])]


def oyster(name: str, r: float, gape: float) -> Part:
    """A rough, dark oyster open wide on its nacre, with a pearl far too big for it on its soft bed."""
    outside, inside = bivalve(r, r * 0.27, 5, r * 0.06, gape, long=1.1)
    bed = finish(blob((r * 0.55, r * 0.1, r * 0.42), 9, subdivisions=3, lumps=0.25)).transformed(np.eye(3), (0, r * 0.13, r * 0.02))
    pearl = ball(r * 0.29, (0, r * 0.42, r * 0.08))
    return (Part(name, (0, 0, 0)).add(OYSTER, lit(merge(outside))).add(NACRE, lit(merge(inside))).add(OYSTER_FLESH, lit(bed))
            .add(PEARL, lit(pearl)))


def pearls() -> list[Part]:
    rocks = [at(rock("rock", 941, (0.31, 0.15, 0.25), 0.075), -0.08, -0.05, "nodecal_rock_a"),
             at(rock("rock", 942, (0.17, 0.11, 0.14), 0.045), 0.27, 0.14, "nodecal_rock_b")]
    big = at(posed(oyster("oyster", 0.27, 1.15), turn_of(-0.15), (0, 0.06, 0)), -0.08, -0.03, "nodecal_oyster_a")
    small = at(posed(oyster("oyster", 0.155, 1.0), turn_of(0.35), (0, 0.032, 0)), 0.27, 0.15, "nodecal_oyster_b")
    return [*rocks, big, small, foam("nodecal_foam", [(-0.08, -0.04, 0.42, 0.34, 0.4), (0.27, 0.15, 0.24, 0.2, 1.3)])]


# --- whale --------------------------------------------------------------------------------------------------------

def whale() -> list[Part]:
    """One whale, nose toward +X before it is turned: a broad head, its back rolling through the surface and its flukes
    lifted clear behind."""
    spine = [(0.47, 0.06, 0), (0.33, 0.06, 0), (0.19, 0.05, 0), (0.05, 0.035, 0), (-0.09, 0.01, 0), (-0.22, 0.0, 0), (-0.32, 0.04, 0),
             (-0.385, 0.12, 0), (-0.42, 0.21, 0)]
    body = loft(spine, [0.13, 0.155, 0.17, 0.165, 0.135, 0.092, 0.055, 0.033, 0.022],
                [0.085, 0.115, 0.135, 0.135, 0.11, 0.075, 0.045, 0.028, 0.017], rows=56, sides=32, blunt=0.13)
    fluke = fin([(-0.405, 0.17, 0), (-0.41, 0.21, 0.1), (-0.45, 0.25, 0.2), (-0.5, 0.265, 0.25)],
                [(-0.44, 0.265, 0), (-0.455, 0.275, 0.09), (-0.48, 0.28, 0.18), (-0.505, 0.268, 0.25)], 0.014)
    flipper = fin([(0.26, 0.02, 0.14), (0.2, 0.025, 0.25), (0.06, 0.02, 0.34)], [(0.13, 0.02, 0.14), (0.1, 0.025, 0.23), (0.04, 0.02, 0.34)], 0.014)
    dorsal = fin([(-0.05, 0.13, 0), (-0.1, 0.165, 0), (-0.16, 0.185, 0)], [(-0.17, 0.08, 0), (-0.155, 0.12, 0), (-0.165, 0.18, 0)], 0.014)
    fins = merge([fluke, mirrored(fluke), flipper, mirrored(flipper), dorsal])
    eyes = merge([ball(0.011, (0.345, 0.05, k * 0.15)) for k in (1, -1)])
    # The spout: jets rising together and curling out to fall all round, with drops flung off their ends.
    hole = np.array([0.22, 0.17, 0.0])
    spout = [tube([hole, hole + (0, 0.1, 0), hole + (0, 0.17, 0)], [0.017, 0.021, 0.02], sides=8)]
    for k in range(7):
        a = math.tau * k / 7
        out = np.array([math.cos(a), 0, math.sin(a)])
        end = hole + out * 0.125 + (0, 0.15, 0)
        spout.append(tube([hole + (0, 0.13, 0), hole + out * 0.035 + (0, 0.215, 0), hole + out * 0.09 + (0, 0.215, 0), end],
                          [0.013, 0.016, 0.013, 0.004], rows=14, sides=7))
        spout += [ball(0.0125, end - (0, 0.022, 0)), ball(0.008, end + out * 0.018 - (0, 0.055, 0))]
    # Rolled a little toward the camera with its chin up, so its pale throat shows.
    turn = turn_of(-0.55, 0.1, 0.22) * 0.93
    beast = Part("whale", (0, 0, 0)).add(WHALE, lit(body)).add(WHALE_FIN, lit(fins)).add(EYE, lit(eyes))
    beast.add(SPRAY, lit(merge(spout)))
    tail = turn @ np.array([-0.33, 0, 0])
    return [at(posed(beast, turn), 0, 0, "nodecal_whale"),
            foam("nodecal_foam", [(0.1, 0.07, 0.42, 0.27, 0.55), (tail[0], tail[2], 0.13, 0.11, 0.2)])]


MODELS = {
    "fish": fish,
    "shrimp": shrimp,
    "crab": crab,
    "clam": clam,
    "pearls": pearls,
    "whale": whale,
}
