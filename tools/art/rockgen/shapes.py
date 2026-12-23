"""The shapes of rock. Every rock is built of one kind of piece, at different sizes: an irregular prism of five to seven sides that
tapers upward, whose sides bend at a knee partway up, under a tilted top ringed by a wide uneven chamfer. A stump is one big piece with
smaller ones fused against its foot; a pillar is a tall one; a cluster is a few thick columns with a foot of shorter pieces that lean
into them. Seeded: the same arguments always make the same rock."""
from __future__ import annotations

import numpy as np

from .solid import FLOOR, Piece, Solid, faces, unit
from .sound import holds

KINDS = ("stump", "pillar", "cluster", "quarry", "block")
MIN_BEVEL = 0.011  # the narrowest bevel face worth making, about two texels of the atlas
BEVEL = 0.016  # the depth of a chamfer on an ordinary edge, in rock widths: its face is about twice as wide, 2 to 4 per cent


def _dir(azimuth: float, elevation: float) -> np.ndarray:
    return np.array([np.cos(azimuth) * np.cos(elevation), np.sin(azimuth) * np.cos(elevation), np.sin(elevation)])


def _rotate(piece: Piece, axis: np.ndarray, angle: float, shift: np.ndarray) -> Piece:
    """The piece turned by angle about an axis through the origin, then moved by shift."""
    axis = unit(axis)
    c, s = np.cos(angle), np.sin(angle)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    r = np.eye(3) * c + s * k + (1 - c) * np.outer(axis, axis)
    normals = piece.normals @ r.T
    return Piece(normals, piece.far + normals @ shift, piece.floor, piece.bevel)


def _chamfer(rng, piece: Piece, top: int, width: float) -> Piece:
    """The piece with a narrow flat bevel on most of its edges: each of its own width, a little uneven along its length (it can run out
    at one end), and absent on some edges. The ring round the top is a little wider."""
    edges = {}
    for polygon in faces(piece, 0):
        corners = polygon.corners
        for k in range(len(corners)):
            a, b = corners[k], corners[(k + 1) % len(corners)]
            edges.setdefault(tuple(sorted((tuple(np.round(a, 5)), tuple(np.round(b, 5))))), []).append((polygon.plane, a, b))
    normals, far, flags = list(piece.normals), list(piece.far), list(piece.bevel)
    for pair in edges.values():
        if len(pair) != 2:
            continue
        (i, a, b), (j, _, _) = pair
        ni, nj = piece.normals[i], piece.normals[j]
        if piece.floor in (i, j) or rng.random() < 0.2 or ni @ nj > 0.985 or np.linalg.norm(a - b) < 0.04:
            continue
        m = unit(ni + nj + unit(b - a) * rng.uniform(-0.07, 0.07))
        depth = width * rng.uniform(0.5, 1.2) * (1.3 if top in (i, j) else 1.0)
        if 2 * depth * np.tan(np.arccos(np.clip(ni @ nj, -1, 1)) / 2) < MIN_BEVEL:
            continue  # on a nearly flat edge the bevel would be a hairline strip, which only shows as a stray line
        normals.append(m)
        far.append(float(m @ ((a + b) / 2)) - depth)
        flags.append(True)
    return Piece(np.array(normals), np.array(far), piece.floor, np.array(flags))


def _piece(rng, radius: float, height: float, lean: float = 1.0, tilt: tuple = (6, 20)) -> Piece:
    """The building piece: an irregular prism, tapering upward, whose sides bend at a knee, under a tilted chamfered top. lean scales how
    far the sides lean in, tilt is the range of the top's slope in degrees."""
    sides = int(rng.integers(5, 8))
    az = rng.uniform(0, 2 * np.pi) + 2 * np.pi * (np.arange(sides) + rng.uniform(-0.22, 0.22, sides)) / sides
    reach = radius * rng.uniform(0.8, 1.15, sides)
    low = np.radians(rng.uniform(0.5, 3.0, sides)) * lean
    normals, far = [], []
    for k in range(sides):
        normals.append(_dir(az[k], low[k]))
        far.append(reach[k] * np.cos(low[k]))
        if rng.random() < 0.75:  # a knee: above it the side leans in more, so the outline bends
            knee = height * rng.uniform(0.4, 0.7)
            steep = low[k] + np.radians(rng.uniform(6, 16)) * lean
            at = reach[k] - knee * np.tan(low[k])
            normals.append(_dir(az[k], steep))
            far.append(at * np.cos(steep) + knee * np.sin(steep))
    top = _dir(rng.uniform(0, 2 * np.pi), np.pi / 2 - np.radians(rng.uniform(*tilt)))
    normals += [top, [0, 0, -1]]
    far += [float(top[2] * height), FLOOR]
    piece = Piece(np.array(normals), np.array(far), floor=len(far) - 1)
    return _chamfer(rng, piece, len(far) - 2, BEVEL * min(1.0, 2 * radius))


def _leaning(rng, piece: Piece, x: float, y: float, toward: tuple[float, float]) -> Piece:
    """The piece standing at (x, y), leant a little toward a point and sunk a little into the ground."""
    u = unit(np.array([toward[0] - x, toward[1] - y, 0.0]))
    return _rotate(piece, np.cross([0, 0, 1.0], u), np.radians(rng.uniform(4, 11)), np.array([x, y, -0.03]))


def _foot(rng, solid: Solid, centre: tuple[float, float], radius: float, height: float, count: int, around: tuple[float, float]) -> None:
    """Pieces a quarter to a half of the height, standing against a column and overlapping it by a third, leant into it, and often a
    smaller one beside each, stepping down outward."""
    angles = rng.uniform(*around) + np.linspace(0, 1, count, endpoint=False) * (around[1] - around[0]) + rng.uniform(-0.2, 0.2, count)
    for a in angles:
        r = rng.uniform(0.2, 0.3)
        d = radius - r * rng.uniform(0.0, 0.4)
        x, y = centre[0] + np.cos(a) * d, centre[1] + np.sin(a) * d
        solid.pieces.append(_leaning(rng, _piece(rng, r, height * rng.uniform(0.3, 0.6)), x, y, centre))
        if rng.random() < 0.5:
            r2, d2 = r * rng.uniform(0.6, 0.8), d + r * rng.uniform(0.9, 1.3)
            b = a + rng.choice((-1, 1)) * rng.uniform(0.2, 0.5)
            x2, y2 = centre[0] + np.cos(b) * d2, centre[1] + np.sin(b) * d2
            solid.pieces.append(_leaning(rng, _piece(rng, r2, height * rng.uniform(0.15, 0.3)), x2, y2, (x, y)))


def _single(rng, seed: int, tall: bool) -> Solid:
    radius, height = (rng.uniform(0.3, 0.38), rng.uniform(1.0, 1.3)) if tall else (rng.uniform(0.42, 0.52), rng.uniform(0.55, 0.8))
    solid = Solid([_piece(rng, radius, height)], seed=seed)
    _foot(rng, solid, (0.0, 0.0), radius, height, int(rng.integers(0, 2) if tall else rng.integers(1, 4)), (0.0, 2 * np.pi * 0.8))
    return solid


def _cluster(rng, seed: int) -> Solid:
    """Three or four thick columns of nearly equal height, tapered a little, with slanted tops, standing against each other so that they
    touch all the way up; round their feet, pieces that lean into them."""
    count = int(rng.integers(3, 5))
    spots = {3: [(-0.3, -0.08), (0.3, -0.08), (0.0, 0.3)], 4: [(-0.31, -0.15), (0.31, -0.15), (-0.18, 0.27), (0.2, 0.29)]}[count]
    height = rng.uniform(0.95, 1.2)
    solid = Solid([], seed=seed, columns=count)
    for x, y in spots:
        column = _piece(rng, rng.uniform(0.38, 0.45), height * rng.uniform(0.96, 1.04), lean=0.45, tilt=(2, 9))
        solid.pieces.append(_rotate(column, _dir(rng.uniform(0, 2 * np.pi), 0.0), np.radians(rng.uniform(0, 1.0)), np.array([x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), 0.0])))
    for x, y in spots:  # feet face outward from the middle of the group
        a = np.arctan2(y - 0.05, x)
        _foot(rng, solid, (x, y), 0.38, height, int(rng.integers(2, 4)), (a - 0.9, a + 0.9))
    return solid


def _chip(rng, piece: Piece, top: int) -> Piece:
    """The piece with one top corner knocked off by a flat cut, a few centimetres deep."""
    corners = [c for f in faces(piece, 0) if f.plane == top for c in f.corners]
    corner = corners[int(rng.integers(len(corners)))]
    near = [i for i, (n, d) in enumerate(zip(piece.normals, piece.far)) if abs(n @ corner - d) < 1e-4 and not piece.bevel[i] and i != piece.floor]
    m = unit(sum(piece.normals[i] for i in near) + rng.normal(0, 0.15, 3))
    return Piece(np.vstack([piece.normals, m]), np.append(piece.far, float(m @ corner) - rng.uniform(0.04, 0.09)), piece.floor, np.append(piece.bevel, False))


def _block(rng, yaw: float, width: float, depth: float, height: float, at: tuple[float, float], chips: bool = True) -> Piece:
    """A squared block: four nearly vertical cut faces and a level top, with wide bevels and sometimes a chipped corner, standing with
    its middle at (x, y)."""
    az = yaw + np.arange(4) * np.pi / 2 + rng.uniform(-0.03, 0.03, 4)
    reach = np.array([width, depth, width, depth]) / 2 * rng.uniform(0.98, 1.02, 4)
    low = np.radians(rng.uniform(0.0, 1.2, 4))
    top = _dir(rng.uniform(0, 2 * np.pi), np.pi / 2 - np.radians(rng.uniform(0.2, 1.5)))
    normals = [_dir(a, l) for a, l in zip(az, low)] + [top, [0, 0, -1]]
    far = list(reach * np.cos(low)) + [float(top[2] * height), FLOOR]
    piece = Piece(np.array(normals), np.array(far), floor=5)
    for _ in range(int(rng.choice((0, 0, 1, 1, 2))) if chips else 0):
        piece = _chip(rng, piece, 4)
    piece = _chamfer(rng, piece, 4, BEVEL * min(1.0, 2 * min(width, depth)) * rng.uniform(1.5, 2.5))
    tilt = np.radians(rng.uniform(1, 2)) if rng.random() < 0.25 else 0.0  # the odd block is not quite level
    return _rotate(piece, _dir(rng.uniform(0, 2 * np.pi), 0.0), tilt, np.array([at[0], at[1], 0.0]))


def _quarry(rng, seed: int) -> Solid:
    """A quarry face: three benches of squared blocks, side by side in rows with straight, nearly parallel fronts, each bench higher
    than the one before it. Blocks differ in width, a few are cut down to half height, and each stands apart from its neighbours by an
    open joint, a few per cent of its width, with its front a little forward or back and its top a little higher or lower, so that it
    shadows the next. Under each bench runs a low base that closes the bottom of the joints, and behind the last one a back wall."""
    yaw = rng.uniform(-0.08, 0.08)
    c, s = np.cos(yaw), np.sin(yaw)
    place = lambda u, v: (c * u - s * v, s * u + c * v)
    levels = [rng.uniform(0.22, 0.3), rng.uniform(0.4, 0.5), rng.uniform(0.58, 0.7)]
    depths = rng.uniform(0.34, 0.42, 3)
    solid = Solid([], seed=seed, tooled=True)
    y = 0.0
    for row, level in enumerate(levels):
        depth = depths[row]
        y += 0.0 if row == 0 else depths[row - 1] / 2 + depth / 2 - 0.03  # each bench overlaps the one before by a hand
        half = rng.uniform(0.8, 0.95) - 0.08 * row  # the benches grow shorter toward the back
        x, edge = -half + rng.uniform(-0.06, 0.06), half + rng.uniform(-0.06, 0.06)
        blocks, left = [], x
        while x < edge - 0.12:
            width = min(rng.uniform(0.28, 0.6), edge - x + 0.05)
            cut = 0.5 if rng.random() < 0.15 else 1.0  # a block half removed
            forward = rng.uniform(0.0, 0.03)
            blocks.append(_block(rng, yaw, width, depth + forward, level * cut * rng.uniform(0.94, 1.06), place(x + width / 2, y - forward / 2)))
            x += width * (1 + rng.uniform(0.04, 0.06))  # the joint
        span = x - left
        solid.pieces.append(_block(rng, yaw, span, depth - 0.02, level * 0.4, place(left + span / 2, y + 0.01), chips=False))
        solid.pieces += blocks
        if row == 2:
            solid.pieces.append(_block(rng, yaw, span, 0.06, level * 0.7, place(left + span / 2, y + depth / 2 + 0.03), chips=False))
    solid.columns = len(solid.pieces)
    return solid


def _loose_block(rng, seed: int) -> Solid:
    """One squared block, cut from a face and lying loose."""
    return Solid([_block(rng, 0.0, rng.uniform(0.5, 0.62), rng.uniform(0.4, 0.5), rng.uniform(0.36, 0.44), (0.0, 0.0))], seed=seed, tooled=True)


def build(kind: str, seed: int) -> Solid:
    """The solid of one rock of a kind, from a seed. A draw that does not hold together (see sound.py) is passed over for the next, so
    the same arguments always make the same rock."""
    for attempt in range(200):
        rng = np.random.default_rng([seed, KINDS.index(kind), attempt])
        solid = {"cluster": _cluster, "quarry": _quarry, "block": _loose_block}.get(kind, lambda r, s: _single(r, s, kind == "pillar"))(rng, seed)
        if holds(solid):
            return solid
    raise ValueError(f"no sound {kind} for seed {seed}")


OUTCROP_FLOOR = 0.16  # how far the stones of an outcrop reach into the ground, so that a slope finds them painted there too
# The stones of an outcrop, by the rock they belong to: where each stands (right and back, for one that has its big shoulder on the right), its
# radius and its height. The first of a rock is its main body, and the others are its feet.
OUTCROP = (
    ((-0.02, 0.06, 0.42, 0.5), (0.14, 0.24, 0.3, 0.56), (0.09, -0.36, 0.26, 0.36), (-0.2, 0.36, 0.22, 0.3), (-0.14, -0.38, 0.17, 0.15)),
    ((-0.47, 0.0, 0.29, 0.35), (-0.5, 0.24, 0.19, 0.2)),
    ((0.46, -0.03, 0.31, 0.38), (0.42, -0.33, 0.2, 0.2), (0.52, 0.26, 0.19, 0.22)),
)


def outcrop(seed: int, side: int = 1) -> list[Solid]:
    """A low broad outcrop of three rocks that stand into one another: a heart, a lower one at its side and one at the other. Each is whole by
    itself, so that they may stand at different heights on a slope. side -1 lays them out the other way round."""
    rocks = []
    for r, stones in enumerate(OUTCROP):
        for attempt in range(200):
            rng = np.random.default_rng([seed, len(KINDS), r, attempt])
            solid = Solid([], seed=seed * 10 + r)
            for k, (x, y, radius, height) in enumerate(stones):
                x, y = side * x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.05, 0.05)
                stone = _piece(rng, radius * rng.uniform(0.92, 1.08), height * rng.uniform(0.86, 1.14), lean=2.6, tilt=(4, 13))
                toward = (0.0, 0.05) if k == 0 else (side * stones[0][0], stones[0][1])
                stone = _leaning(rng, stone, x, y, toward) if k else _rotate(stone, np.array([0.0, 0.0, 1.0]), 0.0, np.array([x, y, 0.0]))
                stone.normals[stone.floor], stone.far[stone.floor] = (0.0, 0.0, -1.0), OUTCROP_FLOOR
                solid.pieces.append(stone)
            if holds(solid):
                break
        else:
            raise ValueError(f"no sound outcrop for seed {seed}")
        rocks.append(solid)
    return rocks
