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


def domes(group: Group, centres, radii, seed: int, *, layers: int = 2, sides: int = 8, teeth: float = 0.26,
          squash: float = 0.6, lump: float = 0.1, bottom: float | None = None, top: float | None = None):
    """A stylised broadleaf crown or bush in the conifers' language: per centre, layers of low domes stacked like a
    fir's tiers, each narrower than the one under it. Every dome's rim is cut into drooping teeth (every other rim
    point pulled in by teeth of the radius and lifted) and closed underneath by a dark skirt, so from the map's high
    view a mass shows jagged steps, not a ball's smooth curve. A dome rises squash of its radius above its centre and
    its rim hangs below; its outline wobbles by up to lump of the radius in a few broad waves. Normals lean out of the
    whole group's middle as well as each dome's, so the domes shade as one crown; the tone comes from shade, measured
    between bottom and top (the domes' own span by default)."""
    centres = np.asarray(centres, float)
    radii = np.asarray(radii, float)
    rows = (-0.35, 0.25, 0.7)  # sines of each ring's elevation, rim first
    step, shrink = 1.1, 0.42  # each layer stands step of the radius (times squash) higher and shrink narrower
    lo = float((centres[:, 1] + radii * squash * rows[0]).min()) if bottom is None else bottom
    hi = float((centres[:, 1] + radii * squash * (1 + step * (layers - 1))).max()) if top is None else top
    middle = centres.mean(axis=0)
    extent = np.maximum(np.abs(centres - middle).max(axis=0) + radii.max(), 1e-6)
    rng = Rng(seed * 6007 + 11)

    def tone(v, local):
        out = (v - middle) / extent
        n = 0.6 * local + 0.4 * out / (np.linalg.norm(out) or 1.0)
        n /= np.linalg.norm(n)
        return n, tone_uv(shade(n, (float(v[1]) - lo) / max(hi - lo, 1e-6)))

    for centre, radius in zip(centres, radii):
        waves = [(rng.random(3, 1), rng.random(math.tau)) for _ in range(2)]
        for layer in range(layers):
            _dome(group, centre + np.array([0.0, radius * squash * step * layer, 0.0]),
                  radius * (1 - shrink * layer), squash, rows, sides * 2, teeth, lump, rng.random(math.tau), waves,
                  tone)


def _dome(group: Group, centre, radius: float, squash: float, rows, count: int, teeth: float, lump: float,
          turn: float, waves, tone):
    """One toothed dome of domes(): rings of count points up to an apex, and a skirt under its rim."""
    rings = []
    for r, sine in enumerate(rows):
        cosine = math.sqrt(1 - sine * sine)
        ring = []
        for k in range(count):
            a = turn + math.tau * k / count
            wobble = 1 + lump * sum(math.cos(f * a + phase) for f, phase in waves) / 2
            reach, lift = radius * cosine * wobble, radius * squash * sine
            if r == 0 and k % 2:
                reach, lift = reach * (1 - teeth), lift + radius * squash * 0.2
            local = np.array([math.cos(a) * cosine, sine / squash, math.sin(a) * cosine])
            v = centre + np.array([math.cos(a) * reach, lift, math.sin(a) * reach])
            n, uv = tone(v, local / np.linalg.norm(local))
            ring.append((group.vertex(v, n, uv), v))
        rings.append(ring)
    for lower, upper in itertools.pairwise(rings):
        for k in range(count):
            l0, l1, u0, u1 = lower[k][0], lower[(k + 1) % count][0], upper[k][0], upper[(k + 1) % count][0]
            group.indices += [l0, u0, l1, l1, u0, u1]
    apex_v = centre + np.array([0.0, radius * squash, 0.0])
    n, uv = tone(apex_v, np.array([0.0, 1.0, 0.0]))
    apex = group.vertex(apex_v, n, uv)
    for k in range(count):
        group.indices += [rings[-1][k][0], apex, rings[-1][(k + 1) % count][0]]
    # The skirt: the dome's underside, in the deepest shade.
    hub = group.vertex(centre + np.array([0.0, radius * squash * (rows[0] + 0.3), 0.0]), (0.0, -1.0, 0.0),
                       tone_uv(0.0))
    under = len(group.positions)
    for _, v in rings[0]:
        group.vertex(v, (0.0, -1.0, 0.0), tone_uv(0.0))
    for k in range(count):
        group.indices += [under + k, under + (k + 1) % count, hub]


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


def cone_tiers(group: Group, skeleton: Skeleton, tiers: int, seed: int, *, sides: int = 9, teeth: float = 0.22,
               skirt: float = 0.3, width: float = 1.0):
    """A stylised conifer's foliage: tiers of cones up its trunk, each as wide as the branches springing from its band
    of the trunk reach, overlapping the tier above, and centred on the trunk where it passes through, so a leaning
    trunk stays inside its cones. A tier's rim is cut into drooping teeth (every other rim point pulled in by teeth of
    the radius and lifted), and closed underneath by a darker skirt. width scales every tier's radius."""
    rng = Rng(seed * 4241 + 7)
    trunk = next(b for b in skeleton.branches if b.level == 0)
    limbs = [b for b in skeleton.branches if b.level == 1]
    top = float(trunk.sections[-1].origin[1])
    foot = min(float(b.sections[0].origin[1]) for b in limbs)
    band = (top - foot) / tiers
    spine = np.array([s.origin for s in trunk.sections], float)

    def axis(y: float) -> np.ndarray:
        """The trunk's centre at height y, level with the ground: x and z, with y = 0."""
        y = min(max(y, spine[0, 1]), spine[-1, 1])
        return np.array([np.interp(y, spine[:, 1], spine[:, 0]), 0.0, np.interp(y, spine[:, 1], spine[:, 2])])

    for t in range(tiers):
        low, high = foot + t * band, foot + (t + 1) * band
        reach = [float(np.linalg.norm((s.origin - b.sections[0].origin)[[0, 2]]))
                 for b in limbs if low <= float(b.sections[0].origin[1]) < high for s in b.sections]
        radius = max(reach, default=band * 0.4) * rng.random(1.05, 0.95) * width
        y0 = low - band * skirt
        apex_y = high + band * (0.85 if t < tiers - 1 else 0.7)
        turn = rng.random(math.tau)
        centre, tip = axis(low), axis(high)
        rim = []
        for k in range(sides * 2):
            a = turn + math.tau * k / (sides * 2)
            inner = k % 2 == 1
            r = radius * (1 - teeth) if inner else radius
            y = y0 + band * 0.12 if inner else y0
            rim.append(centre + np.array([math.cos(a) * r, y, math.sin(a) * r]))
        rise = apex_y - y0
        apex = group.vertex(tip + (0.0, apex_y, 0.0), (0.0, 1.0, 0.0), tone_uv(shade((0, 1, 0), (apex_y - foot) /
                                                                                (top - foot + band))))
        start = len(group.positions)
        for p in rim:
            horizontal = np.array([p[0] - centre[0], 0.0, p[2] - centre[2]])
            n = horizontal / (np.linalg.norm(horizontal) or 1.0) * rise + np.array([0.0, radius, 0.0])
            n /= np.linalg.norm(n)
            height = (float(p[1]) - foot) / (top - foot + band)
            group.vertex(p, n, tone_uv(shade(n, height)))
        count = len(rim)
        for k in range(count):
            group.indices += [start + k, apex, start + (k + 1) % count]
        # The skirt: the tier's underside, in the deepest shade.
        hub = group.vertex(centre + (0.0, y0 + band * 0.2, 0.0), (0.0, -1.0, 0.0), tone_uv(0.0))
        under = len(group.positions)
        for p in rim:
            group.vertex(p, (0.0, -1.0, 0.0), tone_uv(0.0))
        for k in range(count):
            group.indices += [under + k, under + (k + 1) % count, hub]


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


def frond(group: Group, base, heading: float, rise: float, length: float, width: float, droop: float, tile,
          segments: int = 4, fold: float = 0.25):
    """A palm frond: a strip arching out from base along heading, starting rise radians above the horizontal and
    bending down by droop radians over its length. Its middle row is raised by fold of its half-width, a shallow V that
    gives the strip some body from any side."""
    u0, v0, u1, v1 = tile
    out = np.array([math.cos(heading), 0.0, math.sin(heading)])
    across = np.array([-math.sin(heading), 0.0, math.cos(heading)])
    point = np.asarray(base, dtype=float)
    rows = []
    for i in range(segments + 1):
        t = i / segments
        angle = rise - droop * t * t
        direction = out * math.cos(angle) + np.array([0.0, math.sin(angle), 0.0])
        if i:
            point = point + direction * length / segments
        half = width / 2 * math.sin(math.pi * min(0.15 + 0.85 * t, 1.0)) ** 0.5
        normal = np.cross(across, direction)
        rows.append((point.copy(), half, normal, v0 + (v1 - v0) * t))
    start = len(group.positions)
    for point, half, normal, v in rows:
        lift = normal * half * fold
        group.vertex(point - across * half, normal, (u0, v))
        group.vertex(point + lift, normal, ((u0 + u1) / 2, v))
        group.vertex(point + across * half, normal, (u1, v))
    for i in range(segments):
        for j in range(2):
            a = start + i * 3 + j
            b, c, d = a + 1, a + 3, a + 4
            group.indices += [a, b, c, b, d, c]
