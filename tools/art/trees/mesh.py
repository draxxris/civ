"""Geometry for tree skeletons (tools/art/trees/growth.py) and for the plants that grow a single stem and a crown of
fronds or leaves rather than branches.

A Surfaces object collects triangles per material: "bark" (tubes, buttress roots), "leaves" (alpha-cut cards: palm and
fern fronds) and "crown" (opaque toon solids: broadleaf domes, conifer tiers, banana leaves). Foliage is built for the
strategy map's distance: big, simple masses whose shading bands in a few hard tones. A crown vertex's tone is a place
along a ramp texture (tone_uv), picked by how far its surface faces up and how high it stands, so every mass has a lit
top and a shaded underside without any fine detail to speckle or shimmer once minified.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from .growth import Rng, Skeleton, rotation


@dataclass
class Group:
    positions: list = field(default_factory=list)
    normals: list = field(default_factory=list)
    uvs: list = field(default_factory=list)
    indices: list = field(default_factory=list)

    def vertex(self, position, normal, uv) -> int:
        self.positions.append(np.asarray(position, dtype=float))
        n = np.asarray(normal, dtype=float)
        self.normals.append(n / (np.linalg.norm(n) or 1.0))
        self.uvs.append(uv)
        return len(self.positions) - 1

    @property
    def triangles(self) -> int:
        return len(self.indices) // 3


@dataclass
class Surfaces:
    bark: Group = field(default_factory=Group)
    leaves: Group = field(default_factory=Group)
    crown: Group = field(default_factory=Group)

    def groups(self):
        named = (("bark", self.bark), ("leaves", self.leaves), ("crown", self.crown))
        return [(name, group) for name, group in named if group.indices]

    def scale_to(self, height: float):
        """Scale uniformly so the tallest point is at height, with the foot at y = 0."""
        top = max(float(p[1]) for _, g in self.groups() for p in g.positions)
        factor = height / top
        for _, group in self.groups():
            group.positions = [p * factor for p in group.positions]

    def rest_on_ground(self):
        """Stand the model on the ground: raise any point below it, then lower the whole model if it still floats. The
        renderer stands a model on its lowest point, so a frond tip or a dome's skirt below the foot would lift the
        whole plant off the ground, and a model's own foot is where it meets the ground."""
        for _, group in self.groups():
            group.positions = [np.array([p[0], max(float(p[1]), 0.0), p[2]]) for p in group.positions]
        low = min((float(p[1]) for _, group in self.groups() for p in group.positions), default=0.0)
        for _, group in self.groups():
            group.positions = [p - np.array([0.0, low, 0.0]) for p in group.positions]


@dataclass(frozen=True)
class Atlas:
    """A texture split into columns x rows tiles; a card uses one whole tile."""
    columns: int = 1
    rows: int = 1

    def tile(self, index: int):
        index %= self.columns * self.rows
        c, r = index % self.columns, index // self.columns
        return c / self.columns, r / self.rows, (c + 1) / self.columns, (r + 1) / self.rows


def ring_basis(frame: np.ndarray):
    return frame[:, 0], frame[:, 2]


def tube(group: Group, rings, segments: int, bark_repeat: float = 1.0):
    """A tapered tube through rings of (centre, frame, radius); frame's columns are the ring's x, its axis and its z.
    The bark texture wraps once around and repeats along the length in proportion to the girth at the foot."""
    base_radius = max(rings[0][2], 1e-6)
    v = 0.0
    previous = None
    start = len(group.positions)
    for k, (centre, frame, radius) in enumerate(rings):
        if previous is not None:
            v += float(np.linalg.norm(centre - previous)) / (math.tau * base_radius) * bark_repeat
        previous = centre
        x, z = ring_basis(frame)
        for j in range(segments + 1):
            a = math.tau * j / segments
            out = x * math.cos(a) + z * math.sin(a)
            group.vertex(centre + out * radius, out, (j / segments, v))
    row = segments + 1
    for k in range(len(rings) - 1):
        for j in range(segments):
            a = start + k * row + j
            b, c, d = a + 1, a + row, a + row + 1
            group.indices += [a, c, b, b, c, d]


def clearance(skeleton: Skeleton, share: float = 0.08) -> float:
    """The height, share of the skeleton's top, below which no branch or foliage may reach: the renderer stands a
    model on its lowest point, so anything under the trunk's foot would lift the whole tree off the ground."""
    return share * max(float(s.origin[1]) for b in skeleton.branches for s in b.sections)


def bark(surfaces: Surfaces, skeleton: Skeleton, max_level: int, flare: float = 1.0, bark_repeat: float = 1.0,
         floor: float = 0.0):
    """Tubes for every branch up to max_level. flare widens the trunk's foot ring. Branches that sag below floor are
    left out."""
    for branch in skeleton.branches:
        if branch.level > max_level:
            continue
        if branch.level and min(float(s.origin[1]) - s.radius for s in branch.sections) < floor * 2:
            # Twice the cards' clearance: a bare stick whose leaves were cut would poke out of the crown.
            continue
        rings = [(s.origin, s.frame, s.radius) for s in branch.sections]
        if branch.level == 0 and flare != 1.0:
            rings[0] = (rings[0][0], rings[0][1], rings[0][2] * flare)
        tube(surfaces.bark, rings, branch.segments, bark_repeat)


def quad(group: Group, corners, normals, uv_rect, outward):
    """Two triangles over corners (top-left, bottom-left, bottom-right, top-right), wound to face outward."""
    u0, v0, u1, v1 = uv_rect
    uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
    ids = [group.vertex(c, n, uv) for c, n, uv in zip(corners, normals, uvs)]
    facing = np.cross(corners[1] - corners[0], corners[2] - corners[0])
    if float(facing @ outward) >= 0:
        group.indices += [ids[0], ids[1], ids[2], ids[0], ids[2], ids[3]]
    else:
        group.indices += [ids[0], ids[2], ids[1], ids[0], ids[3], ids[2]]


def clusters(points: np.ndarray, count: int, rng: Rng) -> np.ndarray:
    """Which of count clusters each point belongs to: farthest-point seeds, then a few rounds of Lloyd's averaging."""
    count = max(1, min(count, len(points)))
    centres = [points[int(rng.random() * len(points))]]
    while len(centres) < count:
        distance = np.min([np.linalg.norm(points - c, axis=1) for c in centres], axis=0)
        centres.append(points[int(np.argmax(distance))])
    centres = np.array(centres)
    for _ in range(6):
        owner = np.argmin([np.linalg.norm(points - c, axis=1) for c in centres], axis=0)
        centres = np.array([points[owner == k].mean(axis=0) if np.any(owner == k) else centres[k]
                            for k in range(count)])
    return np.argmin([np.linalg.norm(points - c, axis=1) for c in centres], axis=0)


def _bounds(points: np.ndarray, floor: float):
    lo, hi = points.min(axis=0), points.max(axis=0)
    return (lo + hi) / 2, np.maximum((hi - lo) / 2, floor)


def tone_uv(light: float):
    """Where a crown vertex samples its ramp texture: light 0 is the deepest shade, 1 the brightest top."""
    return min(max(light, 0.02), 0.98), 0.5


def shade(normal, height: float) -> float:
    """A crown surface's light: how far it faces up, and how high in the crown it stands (0 foot, 1 top)."""
    return 0.55 * (0.5 + 0.5 * float(normal[1])) + 0.45 * height


_SPHERES: dict = {}


def _midpoint(points: list, middle: dict, a: int, b: int) -> int:
    """The index of the unit point halfway along edge a-b, added to points the first time the edge is split."""
    key = (min(a, b), max(a, b))
    if key not in middle:
        p = points[a] + points[b]
        points.append(p / np.linalg.norm(p))
        middle[key] = len(points) - 1
    return middle[key]


def icosphere(subdivisions: int):
    """A unit icosphere: (points, triangles), each triangle wound outward, split subdivisions times."""
    if subdivisions in _SPHERES:
        return _SPHERES[subdivisions]
    t = (1 + 5 ** 0.5) / 2
    points = [np.array(p, float) for p in ((-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
                                           (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1))]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
             (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
             (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    points = [p / np.linalg.norm(p) for p in points]
    for _ in range(subdivisions):
        middle: dict = {}
        split = []
        for a, b, c in faces:
            ab, bc, ca = (_midpoint(points, middle, *edge) for edge in ((a, b), (b, c), (c, a)))
            split += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = split
    _SPHERES[subdivisions] = (np.array(points), faces)
    return _SPHERES[subdivisions]


def crown_masses(skeleton: Skeleton, clumps: int, seed: int, *, spread: float = 1.5, minimum: float = 0.8):
    """Centres and radii of a crown's masses: one per cluster of the skeleton's leaf tips, as wide as the cluster
    spreads (spread of its RMS radius, and at least minimum of a leaf's size)."""
    rng = Rng(seed * 7919 + 17)
    tips = np.array([leaf.origin + leaf.frame[:, 1] * leaf.size * 0.5 for leaf in skeleton.leaves])
    size = float(np.mean([leaf.size for leaf in skeleton.leaves]))
    owner = clusters(tips, clumps, rng)
    centres, radii = [], []
    for k in sorted(set(owner.tolist())):
        cluster = tips[owner == k]
        centre = cluster.mean(axis=0)
        rms = float(np.sqrt(((cluster - centre) ** 2).sum(axis=1).mean())) if len(cluster) > 1 else 0.0
        centres.append(centre)
        radii.append(max(rms * spread, size * minimum))
    return np.array(centres), np.array(radii)


def _puff_card(group: Group, centre, axis_u, axis_v, radius: float, tile, crown_centre, crown_scale,
               cup: float = 0.22):
    """One gently cupped hexagonal broadleaf puff card centered at centre, spanned by unit axes axis_u and axis_v.

    Using a 6-sided polygon inscribed in the tile avoids empty transparent square corners (reducing overdraw and
    keeping TreeShadow.Crown accurate to the visible canopy). Normals use spherical transfer from crown_centre
    (80% radial-upward, 20% local card normal) so overlapping puffs shade as one soft, luminous painterly cloud.
    """
    u0, v0, u1, v1 = tile
    uc, vc = (u0 + u1) * 0.5, (v0 + v1) * 0.5
    ur, vr = (u1 - u0) * 0.5, (v1 - v0) * 0.5
    local_n = np.cross(axis_u, axis_v)
    local_n /= np.linalg.norm(local_n) or 1.0

    def normal_at(p):
        rel = (p - crown_centre) / crown_scale
        crown_n = np.array([rel[0], max(0.20, rel[1] * 0.80 + 0.50), rel[2]])
        crown_n /= np.linalg.norm(crown_n) or 1.0
        return 0.80 * crown_n + 0.20 * local_n

    # 6 rim vertices counter-clockwise around local_n (+axis_u x +axis_v = +local_n).
    rim = []
    for k in range(6):
        a = math.tau * k / 6
        ca, sa = math.cos(a), math.sin(a)
        p = centre + axis_u * (ca * radius) + axis_v * (sa * radius)
        uv = (uc + ca * ur, vc - sa * vr)
        rim.append((p, uv))

    if cup <= 0.0:
        start = len(group.positions)
        for p, uv in rim:
            group.vertex(p, normal_at(p), uv)
        for k in range(1, 5):
            group.indices += [start, start + k, start + k + 1]
    else:
        mid = centre + local_n * (radius * cup)
        start = len(group.positions)
        group.vertex(mid, normal_at(mid), (uc, vc))
        for p, uv in rim:
            group.vertex(p, normal_at(p), uv)
        for k in range(6):
            group.indices += [start, start + 1 + k, start + 1 + (k + 1) % 6]


def broadleaf_puffs(group: Group, centres, radii, seed: int, *, squash: float = 0.72, lod: bool = False):
    """Stylised fluffy broadleaf crown or bush: one unified, asymmetric cloud mass (a central dome merged
    with 2-3 overlapping shoulder lobes) covered in Fibonacci-distributed, organically tilted leaf-cluster
    cards that shade as one continuous sunlit canopy via spherical normal transfer.

    With lod=True, uses fewer, broader flat puff cards for the zoomed-out far-LOD tier.
    """
    centres = np.asarray(centres, float)
    radii = np.asarray(radii, float)
    middle = centres.mean(axis=0)
    rng = Rng(seed * 6007 + 19)

    # Collapse scattered branch-tip clusters into one cohesive, billowed asymmetric cloud:
    # a broad, gently peaked main crown plus 1 strong sweeping side wing and 1-2 smaller counter-shoulders.
    horiz = np.sqrt((centres[:, 0] - middle[0]) ** 2 + (centres[:, 2] - middle[2]) ** 2)
    base_r = max(float(radii.mean()) * 1.12, float(horiz.max()) * 0.72)
    lobes = [(middle + np.array([0.0, base_r * squash * 0.16, 0.0]), base_r, 18 if not lod else 7)]

    # Pick up to 3 well-spread shoulder directions from the skeleton's outer clusters.
    order = np.argsort(-horiz)
    chosen = []
    for i in order:
        if len(chosen) >= 3:
            break
        v = centres[i] - middle
        if horiz[i] < 1e-4:
            continue
        dir_xz = np.array([v[0], v[2]]) / horiz[i]
        if any(float(dir_xz @ c_dir) > 0.50 for c_dir in chosen):
            continue
        chosen.append(dir_xz)
        # First shoulder sweeps out strongly for an organic asymmetric silhouette; others balance lower.
        idx_s = len(chosen) - 1
        reach = (0.74, 0.58, 0.52)[idx_s]
        y_drop = (-0.18, -0.10, 0.08)[idx_s]
        r_mult = (0.76, 0.66, 0.58)[idx_s]
        lobe_c = middle + (centres[i] - middle) * reach + np.array([0.0, base_r * squash * y_drop, 0.0])
        lobe_r = base_r * r_mult * rng.random(1.06, 0.94)
        lobes.append((lobe_c, lobe_r, (9 if idx_s == 0 else 7) if not lod else 3))

    # Overall canopy bounds for spherical normal transfer and vertical light-zone tile selection.
    lo = min(float(c[1] - r * squash * 0.50) for c, r, _ in lobes)
    hi = max(float(c[1] + r * squash * 1.02) for c, r, _ in lobes)
    span = max(hi - lo, 1e-6)
    extent = np.array([base_r * 1.40, span * 0.62, base_r * 1.40])
    atlas = Atlas(2, 2)
    golden = 2.399963229728653

    def pick_tile(y: float, k: int) -> tuple[float, float, float, float]:
        h = (y - lo) / span
        if h < 0.30:
            return atlas.tile(0)
        if h > 0.68:
            return atlas.tile(3)
        return atlas.tile(1 if k % 2 == 0 else 2)

    cup = 0.0 if lod else 0.16
    card_mult = 0.72 if lod else 0.54

    for l_idx, (lobe_c, lobe_r, count) in enumerate(lobes):
        az_offset = rng.random(math.tau)
        for k in range(count):
            # Golden-spiral distribution across the dome from y = -0.32 (soft underside) to +0.96 (crown peak).
            u_f = (k + 0.5) / count
            ny = -0.32 + 1.28 * u_f
            r_ring = math.sqrt(max(0.0, 1.0 - ny * ny))
            az = az_offset + k * golden + rng.random(0.24, -0.24)
            nx, nz = math.cos(az) * r_ring, math.sin(az) * r_ring

            # Sculpted cloud taper: broader across lower-mid, gently peaked at top (avoids round lollipop balls).
            taper = 1.12 - 0.34 * max(0.0, ny) ** 1.3
            depth = rng.random(1.12, 0.80)
            pos = lobe_c + np.array([nx * lobe_r * taper * depth, ny * lobe_r * squash * 1.08 * depth,
                                     nz * lobe_r * taper * depth])

            # Orient card outward along the shell normal with organic pitch jitter and full random roll.
            card_n = np.array([nx, max(-0.15, ny * 0.85 + 0.25), nz])
            card_n /= np.linalg.norm(card_n) or 1.0
            up_ref = np.array([0.0, 1.0, 0.0]) if abs(card_n[1]) < 0.92 else np.array([1.0, 0.0, 0.0])
            axis_u = np.cross(up_ref, card_n)
            axis_u /= np.linalg.norm(axis_u) or 1.0
            axis_v = np.cross(card_n, axis_u)
            axis_v /= np.linalg.norm(axis_v) or 1.0

            roll = rng.random(math.tau)
            u_r = axis_u * math.cos(roll) + axis_v * math.sin(roll)
            v_r = -axis_u * math.sin(roll) + axis_v * math.cos(roll)

            pr = lobe_r * card_mult * rng.random(1.16, 0.88)
            _puff_card(group, pos, u_r, v_r, pr, pick_tile(float(pos[1]), l_idx * 17 + k), middle, extent, cup=cup)


def _bough_card(group: Group, base, heading: float, rise: float, length: float, width: float, droop: float,
                roll: float, tile, crown_centre, crown_scale, segments: int = 2, fold: float = 0.22):
    """One curved, V-folded conifer bough card rooted at base and arching outward along heading.

    Normals blend the tree's overall radial-upward crown normal (72%) with the card's local normal (28%), so
    overlapping boughs shade as one cohesive painterly conifer rather than flat individual planes.
    """
    u0, v0, u1, v1 = tile
    out = np.array([math.cos(heading), 0.0, math.sin(heading)])
    across0 = np.array([-math.sin(heading), 0.0, math.cos(heading)])
    up0 = np.array([0.0, 1.0, 0.0])
    # Slight roll around the bough's outward axis gives organic variation.
    across = across0 * math.cos(roll) + up0 * math.sin(roll)
    point = np.asarray(base, dtype=float)
    rows = []
    for i in range(segments + 1):
        t = i / segments
        angle = rise - droop * (t ** 1.35)
        direction = out * math.cos(angle) + up0 * math.sin(angle)
        if i:
            point = point + direction * (length / segments)
        local_n = np.cross(across, direction)
        local_n /= np.linalg.norm(local_n) or 1.0
        rows.append((point.copy(), local_n, v0 + (v1 - v0) * t))

    half = width * 0.5
    start = len(group.positions)
    for point, local_n, v in rows:
        lift = local_n * (half * fold)
        pts = (point - across * half, point + lift, point + across * half)
        us = (u0, (u0 + u1) * 0.5, u1)
        for p, u in zip(pts, us):
            rel = (p - crown_centre) / crown_scale
            # Bias crown normal upward so top-down strategy cameras catch warm sunlit volume.
            crown_n = np.array([rel[0], max(0.25, rel[1] * 0.75 + 0.55), rel[2]])
            crown_n /= np.linalg.norm(crown_n) or 1.0
            n = 0.72 * crown_n + 0.28 * local_n
            group.vertex(p, n, (u, v))
    for i in range(segments):
        for j in range(2):
            a = start + i * 3 + j
            b, c, d = a + 1, a + 3, a + 4
            group.indices += [a, b, c, b, d, c]


def conifer_boughs(surfaces: Surfaces, skeleton: Skeleton, whorls: int, seed: int, *,
                   width: float = 1.0, start_share: float = 0.24, twigs: int = 3, lod: bool = False):
    """Stylised painterly conifer foliage: spiraling whorls of arched, drooping bough cards up the trunk,
    plus a pointed 3-card spire cap and a few stubby lower dead twigs peeking out under the bottom whorl.
    When lod=True, builds a leaner far-LOD silhouette with fewer, broader bough pads and single-segment cards."""
    rng = Rng(seed * 4241 + 7)
    trunk = next(b for b in skeleton.branches if b.level == 0)
    spine = np.array([s.origin for s in trunk.sections], float)
    radii = np.array([s.radius for s in trunk.sections], float)
    top = float(spine[-1, 1])
    foot = top * start_share
    span = max(top - foot, 1e-6)
    band = span / max(whorls, 1)

    def axis(y: float) -> np.ndarray:
        y = min(max(y, spine[0, 1]), spine[-1, 1])
        return np.array([np.interp(y, spine[:, 1], spine[:, 0]), y, np.interp(y, spine[:, 1], spine[:, 2])])

    def trunk_r(y: float) -> float:
        return float(np.interp(y, spine[:, 1], radii))

    base_reach = top * 0.35 * width
    crown_centre = axis(foot + span * 0.40)
    crown_scale = np.array([base_reach, span * 0.65, base_reach])
    atlas = Atlas(2, 2)
    golden = 2.399963229728653  # golden angle: prevents vertical alignment of boughs across whorls
    offset = rng.random(math.tau)
    segs = 1 if lod else 2
    w_mult = 1.20 if lod else 1.0

    for w in range(whorls):
        t = w / max(whorls - 1, 1)
        y_center = foot + span * (0.04 + 0.90 * t)
        # Lush lower boughs tapering smoothly to a fuller upper crown that reads well from a high camera.
        envelope = (1.0 - 0.62 * (t ** 1.25))
        count = max(3, round((4.0 - 1.0 * t) if lod else (5.0 - 1.6 * t)))
        whorl_angle = offset + w * golden

        for k in range(count):
            heading = whorl_angle + math.tau * k / count + rng.random(0.20, -0.20)
            y = min(top * 0.97, max(foot * 0.88, y_center + band * rng.random(0.18, -0.18)))
            base = axis(y)
            # Tuck attachment slightly inside the trunk so no bough floats detached.
            r_t = trunk_r(y) * 0.35
            base = base + np.array([math.cos(heading) * r_t, 0.0, math.sin(heading) * r_t])

            bough_len = base_reach * envelope * rng.random(1.12, 0.88)
            bough_w = bough_len * rng.random(1.28, 1.10) * w_mult
            # Drooping silhouette: lower boughs sweep out and down; upper boughs angle tighter and fuller.
            rise = (-0.18 + 0.14 * t) + rng.random(0.08, -0.08)
            droop = (0.48 - 0.14 * t) + rng.random(0.10, -0.08)
            roll = rng.random(0.12, -0.12)

            if t < 0.25:
                tile_idx = 0 if (k + w) % 3 != 0 else 1
            elif t < 0.70:
                tile_idx = 1 if (k + w) % 2 == 0 else 2
            else:
                tile_idx = 3 if (k + w) % 3 != 0 else 2

            _bough_card(surfaces.leaves, base, heading, rise, bough_len, bough_w, droop, roll,
                        atlas.tile(tile_idx), crown_centre, crown_scale, segments=segs, fold=0.20)

    # Pointed spire cap: 3 fuller sunlit sprays hugging the apex so no bare trunk pokes out.
    spire_angle = offset + whorls * golden
    spire_len = max(top * 0.24, base_reach * 0.52)
    for k in range(3):
        heading = spire_angle + math.tau * k / 3 + rng.random(0.14, -0.14)
        base = axis(top * 1.02)
        _bough_card(surfaces.leaves, base, heading, rise=-1.10 + rng.random(0.06, -0.06),
                    length=spire_len * rng.random(1.05, 0.95), width=spire_len * 1.15 * w_mult,
                    droop=0.14, roll=rng.random(0.08, -0.08), tile=atlas.tile(3),
                    crown_centre=crown_centre, crown_scale=crown_scale, segments=segs, fold=0.24)

    # Stubby lower twigs peeking out just beneath the bottom boughs, as on the stylised trunks.
    for k in range(twigs):
        heading = offset + math.tau * (k + 0.35) / max(twigs, 1) + rng.random(0.35, -0.35)
        y = foot * rng.random(1.08, 0.76)
        p0 = axis(y)
        r0 = trunk_r(y) * 0.30
        twig_len = trunk_r(y) * rng.random(3.4, 2.2)
        out = np.array([math.cos(heading), -0.35 + rng.random(0.18, -0.18), math.sin(heading)])
        out /= np.linalg.norm(out)
        p1 = p0 + out * (twig_len * 0.55) + np.array([0.0, -twig_len * 0.12, 0.0])
        p2 = p0 + out * twig_len + np.array([0.0, -twig_len * 0.32, 0.0])
        frame = np.eye(3)
        # Build a tiny 3-ring tapered twig on surfaces.bark.
        axis_v = p2 - p0
        axis_v /= np.linalg.norm(axis_v) or 1.0
        up_ref = np.array([0.0, 1.0, 0.0]) if abs(axis_v[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        side_x = np.cross(up_ref, axis_v)
        side_x /= np.linalg.norm(side_x) or 1.0
        side_z = np.cross(axis_v, side_x)
        frame = np.column_stack([side_x, axis_v, side_z])
        tube(surfaces.bark, [(p0, frame, r0), (p1, frame, r0 * 0.58), (p2, frame, r0 * 0.18)], segments=4,
             bark_repeat=0.5)


def buttresses(surfaces: Surfaces, skeleton: Skeleton, count: int, height: float, reach: float, seed: int,
               thickness: float = 0.25):
    """Plank roots of a rainforest giant: thin fins from up the trunk out across the ground, height and reach in shares
    of the trunk's foot radius."""
    trunk = next(b for b in skeleton.branches if b.level == 0)
    r = trunk.sections[0].radius
    rng = Rng(seed * 104729 + 3)
    offset = rng.random() * math.tau
    for k in range(count):
        a = offset + math.tau * (k + rng.random(0.3, -0.3)) / count
        out = np.array([math.cos(a), 0.0, math.sin(a)])
        across = np.array([-math.sin(a), 0.0, math.cos(a)]) * r * thickness / 2
        h = r * height * rng.random(1.2, 0.8)
        span = r * reach * rng.random(1.2, 0.8)
        top, foot, tip = np.array([0, h, 0]) + out * r * 0.7, out * r * 0.8, out * (r + span)
        for sign in (1, -1):
            n = across * sign
            quad(surfaces.bark, [top + n, foot + n, tip + n, (top + tip) / 2 + n],
                 [n] * 4, (0.0, 0.0, 0.25, 0.5), n)
        # The fin's sloping upper edge.
        quad(surfaces.bark, [top + across, top - across, tip - across, tip + across],
             [np.cross(tip - top, across)] * 4, (0.0, 0.0, 0.25, 0.5), np.array([0, 1.0, 0]) + out)


def bent_stem(height: float, radius: float, tip_radius: float, lean: float, curve: float, heading: float,
              sections: int):
    """Rings of a palm's single stem: it leans by lean (share of its height off the vertical at the top) toward heading,
    bending more toward the top as curve grows."""
    direction = np.array([math.cos(heading), 0.0, math.sin(heading)])
    points = []
    for i in range(sections + 1):
        t = i / sections
        points.append(direction * lean * height * t ** (1 + curve) + np.array([0.0, height * t, 0.0]))
    rings = []
    previous_frame = np.eye(3)
    for i, p in enumerate(points):
        tangent = points[min(i + 1, sections)] - points[max(i - 1, 0)]
        tangent /= np.linalg.norm(tangent)
        # Parallel transport the previous frame onto the new tangent, so the rings do not twist.
        up = previous_frame[:, 1]
        axis = np.cross(up, tangent)
        s = float(np.linalg.norm(axis))
        frame = rotation(axis / s, math.atan2(s, float(up @ tangent))) @ previous_frame if s > 1e-9 else previous_frame
        previous_frame = frame
        t = i / sections
        r = radius + (tip_radius - radius) * t
        if i == 0:
            # The foot ring lies flat on the ground and swells, as a palm's root bole does.
            frame, r = np.eye(3), r * 1.35
        rings.append((p, frame, r))
    return rings


def crown_cap(group: Group, top, frame, radius: float, height: float, segments: int = 6):
    """A small tapered crownshaft / coconut-cluster bulb tucked right under a palm's fronds so the
    trunk-to-frond join reads as finished."""
    axis = frame[:, 1]
    rings = [
        (top - axis * (height * 0.55), frame, radius * 0.75),
        (top - axis * (height * 0.10), frame, radius * 1.35),
        (top + axis * (height * 0.30), frame, radius * 0.85),
        (top + axis * (height * 0.55), frame, radius * 0.25),
    ]
    tube(group, rings, segments, bark_repeat=0.4)


def frond(group: Group, base, heading: float, rise: float, length: float, width: float, droop: float, tile,
          segments: int = 4, fold: float = 0.25, roll: float = 0.0, crown_centre=None, crown_scale: float = 1.0):
    """A palm or fern frond: a strip arching out from base along heading, starting rise radians above the horizontal
    and bending down by droop radians over its length. Its middle row is raised by fold of its half-width, a shallow
    V that gives the strip body from any side. Optional roll twists the frond organically; when crown_centre is set,
    normals blend 62% radial-upward crown normal with 38% local surface normal for softer painterly shading."""
    u0, v0, u1, v1 = tile
    out = np.array([math.cos(heading), 0.0, math.sin(heading)])
    across0 = np.array([-math.sin(heading), 0.0, math.cos(heading)])
    up0 = np.array([0.0, 1.0, 0.0])
    across = across0 * math.cos(roll) + up0 * math.sin(roll)
    point = np.asarray(base, dtype=float)
    cc = np.asarray(crown_centre, dtype=float) if crown_centre is not None else None
    rows = []
    for i in range(segments + 1):
        t = i / segments
        angle = rise - droop * t * t
        direction = out * math.cos(angle) + up0 * math.sin(angle)
        if i:
            point = point + direction * length / segments
        half = width / 2 * math.sin(math.pi * min(0.15 + 0.85 * t, 1.0)) ** 0.5
        normal = np.cross(across, direction)
        normal /= np.linalg.norm(normal) or 1.0
        rows.append((point.copy(), half, normal, v0 + (v1 - v0) * t))

    def shade_normal(p, local_n):
        if cc is None:
            return local_n
        rel = (p - cc) / max(crown_scale, 1e-6)
        crown_n = np.array([rel[0], max(0.35, rel[1] * 0.70 + 0.65), rel[2]])
        crown_n /= np.linalg.norm(crown_n) or 1.0
        return 0.62 * crown_n + 0.38 * local_n

    start = len(group.positions)
    for point, half, normal, v in rows:
        lift = normal * half * fold
        pts = (point - across * half, point + lift, point + across * half)
        us = (u0, (u0 + u1) * 0.5, u1)
        for p, u in zip(pts, us):
            group.vertex(p, shade_normal(p, normal), (u, v))
    for i in range(segments):
        for j in range(2):
            a = start + i * 3 + j
            b, c, d = a + 1, a + 3, a + 4
            group.indices += [a, b, c, b, d, c]
