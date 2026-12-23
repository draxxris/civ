"""Volcanic glass as blows leave it: a block with shell-shaped scars scooped out of it, that meet in sharp, chipped ridges, and in each scar
ripples that run out from where its own blow fell. The mesh keeps few triangles: the page is painted, and its normals are taken, from the
exact shape. Chunk is one such block, +y up. The obsidian resource stands some of them together (tools/art/resources/minerals.py), and bake
scoops the rocks and quarry blocks of a set, in place of bake.py, which leaves them flat-faced."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from resources.geometry import Mesh, icosphere, merge, vertex_normals
from resources.simplify import simplify
from resources.unwrap import Texels, charts, texels, unwrap

from . import noise
from .bake import Maps
from .field import Field
from .solid import Piece, Solid, faces

DEEP = 0.3  # how far a chunk reaches into the ground
RAGGED = 0.012  # how far the ridges between scars wander
WORN = 0.011  # how far a chipped ridge shows pale into a scar
STRETCH = 50_000
SCARS, CHIPS = 11, 9  # struck off each piece of a rock (bake)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


@dataclass
class Point:
    """Points of a chunk's surface: where, the normal, which face or scar each lies on, and how far it is from the nearest ridge."""
    at: np.ndarray
    normal: np.ndarray
    face: np.ndarray
    ridge: np.ndarray


class Chunk:
    """A block bounded by planes, less the balls scooped out of it. Every ray from its heart leaves it once."""

    def __init__(self, rng, seed: int, planes: np.ndarray, far: np.ndarray, floor: int, heart, scars: int = 16, chips: int = 30, grain: float = 1.0,
                 broad: float = 1.0, stray: float = 0.12, core: float = 0.0):
        """planes and far bound the block; floor is the one it lies on, where the mesh stays open. scars is how many large flakes were struck
        off it, chips how many small ones off its ridges, and grain how large they are (1 for a block about one unit wide). broad is how much wider the
        large ones are than on a raw chunk, and stray how far they lean off the face they are struck from.
        core is the share of the way from the heart to the nearest face that no scar cuts into."""
        self.rng, self.seed, self.heart = rng, seed, np.asarray(heart, float)
        self.planes, self.far, self.floor = planes, far, floor
        self.clear = max(0.12 * grain, core * float((far - planes @ self.heart).min()))  # how much stone is left round the heart
        self.balls, self.radii = np.zeros((0, 3)), np.zeros(0)
        self.blows, self.spans = np.zeros((0, 3)), np.zeros(0)
        self.sway = rng.uniform(-1, 1, len(self.planes) + scars + chips)
        self.tones = rng.uniform(-1, 1, len(self.sway))
        struck = [_unit(rng.normal(size=3))]
        for _ in range(scars):  # each where the block is least worked yet
            ways = _unit(rng.normal(size=(300, 3)))
            ways = ways[ways[:, 1] > -0.35]
            struck.append(ways[(ways @ np.array(struck).T).max(axis=1).argmin()])
            self._strike(struck[-1], grain * broad ** 2 * rng.uniform(0.4, 0.8), grain * rng.uniform(0.03, 0.06), stray)
        for _ in range(chips):
            ways = _unit(rng.normal(size=(120, 3)))
            ways = ways[ways[:, 1] > -0.25]
            sharp = np.flatnonzero(self.surface(ways).ridge < 0.03 * grain)
            self._strike(ways[sharp[0] if len(sharp) else 0], grain * rng.uniform(0.1, 0.26), grain * rng.uniform(0.01, 0.022), 0.3)

    @classmethod
    def raw(cls, seed: int, size: tuple[float, float, float], scars: int = 16, chips: int = 30) -> Chunk:
        """A tapering block of a width, height and depth, its foot at y = 0."""
        rng = np.random.default_rng([seed, 77])
        planes, far = cls._block(rng, *size)
        return cls(rng, seed, planes, far, len(planes) - 1, (0.0, size[1] * 0.35, 0.0), scars, chips)

    @classmethod
    def of(cls, piece: Piece, seed: int, scars: int, chips: int) -> Chunk:
        """A piece of one of the generator's rocks, without its bevels: glass breaks sharp."""
        cut = ~piece.bevel
        corners = np.vstack([f.corners for f in faces(piece, 0)])
        low, high = corners.min(axis=0), corners.max(axis=0)
        return cls(np.random.default_rng([seed, 78]), seed, _y_up(piece.normals[cut]), piece.far[cut], int(cut[:piece.floor].sum()),
                   _y_up((low + high) / 2), scars, chips, float(np.prod(high - low)) ** (1 / 3), broad=1.6, stray=0.22, core=0.74)

    @staticmethod
    def _block(rng, wide: float, high: float, deep: float):
        count = int(rng.integers(6, 9))
        around = rng.uniform(0, 2 * np.pi) + 2 * np.pi * (np.arange(count) + rng.uniform(-0.2, 0.2, count)) / count
        lean = np.radians(rng.uniform(5, 18, count))
        planes = np.stack([np.cos(around) * np.cos(lean), np.sin(lean), np.sin(around) * np.cos(lean)], axis=1)
        far = np.hypot(np.cos(around) * wide / 2, np.sin(around) * deep / 2) * np.cos(lean)
        turn, steep = rng.uniform(0, 2 * np.pi), np.radians(rng.uniform(38, 62, 2))
        for a, s in zip((turn, turn + np.pi * rng.uniform(0.8, 1.2)), steep):  # two slopes that meet in a blunt peak
            n = np.array([np.cos(a) * np.cos(s), np.sin(s), np.sin(a) * np.cos(s)])
            planes, far = np.vstack([planes, n]), np.append(far, n[1] * high)
        return np.vstack([planes, (0, -1, 0)]), np.append(far, DEEP)

    def _strike(self, way, radius: float, depth: float, stray: float) -> None:
        """Scoop a ball of the radius out of the surface lying in a direction, so deep at its middle."""
        rng, here = self.rng, self.surface(way[None])
        n = _unit(here.normal[0] + rng.normal(0, stray, 3))
        centre = here.at[0] + n * (radius - depth)
        room = np.linalg.norm(centre - self.heart) - radius
        if room < self.clear:
            centre = centre + _unit(centre - self.heart) * (self.clear - room)
        half = np.sqrt(2 * radius * depth)
        side = _unit(np.cross(n, _unit(rng.normal(size=3) + (0, 0.8, 0))))
        self.balls, self.radii = np.vstack([self.balls, centre]), np.append(self.radii, radius)
        self.blows, self.spans = np.vstack([self.blows, here.at[0] + _unit(np.cross(side, n)) * half]), np.append(self.spans, 2.2 * half)

    def surface(self, ways: np.ndarray) -> Point:
        """The surface where rays from the heart in the directions leave the chunk."""
        parts = [self._surface(ways[k:k + STRETCH]) for k in range(0, len(ways), STRETCH)]
        return Point(*(np.concatenate([getattr(p, name) for p in parts]) for name in ("at", "normal", "face", "ridge")))

    def _surface(self, d: np.ndarray) -> Point:
        facing = d @ self.planes.T
        with np.errstate(divide="ignore", invalid="ignore"):
            flat = np.where(facing > 1e-6, (self.far - self.planes @ self.heart) / facing, np.inf)
        to = self.balls - self.heart
        along = d @ to.T
        under = along ** 2 - (to ** 2).sum(1) + self.radii ** 2
        balls = np.where((under > 0) & (along > 0), along - np.sqrt(np.maximum(under, 0)), np.inf)
        reach = np.concatenate([flat, balls], axis=1)
        wander = 0.7 * noise.value(d * 7, self.seed) + 0.5 * noise.value(d * 19, self.seed + 1)
        reach += RAGGED * self.sway[:reach.shape[1]] * wander[:, None]
        rows = np.arange(len(d))
        first, second = np.argpartition(reach, 1, axis=1)[:, :2].T
        first, second = np.where(reach[rows, first] <= reach[rows, second], (first, second), (second, first))
        near, next_ = reach[rows, first], reach[rows, second]
        at = self.heart + d * near[:, None]
        n, m = self._normal(first, at), self._normal(second, self.heart + d * np.where(np.isfinite(next_), next_, 0)[:, None])
        # The two run apart by this much for each step sideways, so the gap between them says how far off their ridge is.
        apart = np.linalg.norm(n / np.maximum((n * d).sum(1), 0.05)[:, None] - m / np.maximum((m * d).sum(1), 0.05)[:, None], axis=1)
        return Point(at, n, first, (next_ - near) / np.maximum(apart, 0.05))

    def _normal(self, face: np.ndarray, at: np.ndarray) -> np.ndarray:
        count = len(self.planes)
        n = self.planes[np.minimum(face, count - 1)].copy()
        ball = face >= count
        n[ball] = _unit(self.balls[face[ball] - count] - at[ball])
        return n

    def breaks(self, here: Point) -> np.ndarray:
        """For each point the way out from the blow that made its scar, how far out it is, and the scar's tone (Maps.breaks)."""
        count = len(self.planes)
        if not len(self.blows):
            return np.column_stack([np.zeros((len(here.at), 3)), np.full(len(here.at), 0.3), self.tones[here.face]])
        ball = np.maximum(here.face - count, 0)
        out = here.at - self.blows[ball]
        far = np.linalg.norm(out, axis=1)
        return np.column_stack([out / np.maximum(far, 1e-9)[:, None], np.where(here.face < count, 0.3, far / self.spans[ball]), self.tones[here.face]])

    def mesh(self, triangles: int) -> Mesh:
        """The chunk in about so many triangles, open underneath."""
        ways, faces = icosphere(5 if triangles > 200 else 4)
        p = self.surface(ways).at
        faces = faces[~(p[faces] @ self.planes[self.floor] > self.far[self.floor] - 1e-3).all(axis=1)]
        used, faces = np.unique(faces, return_inverse=True)
        low = simplify(Mesh(p[used], faces.reshape(-1, 3)), triangles)
        low.normals = vertex_normals(low.positions, low.triangles)
        return low


@dataclass
class Standing:
    """A chunk in a model: how large, where its foot stands, and in how many triangles."""
    chunk: Chunk
    size: float
    place: tuple[float, float, float] = (0.0, 0.0, 0.0)
    triangles: int = 900


@dataclass
class Page:
    """Chunks laid out on one page: the mesh of all of them, whose each triangle is, the texels, and what the generator paints from."""
    mesh: Mesh
    owner: np.ndarray
    texels: Texels
    maps: Maps

    def part(self, k: int) -> Mesh:
        """One chunk with its places on the page."""
        used, triangles = np.unique(self.mesh.triangles[self.owner == k], return_inverse=True)
        m = self.mesh
        return Mesh(m.positions[used], triangles.reshape(-1, 3), m.normals[used], m.uvs[used], None, m.tangents[used])


def lay(chunks: list[Chunk], meshes: list[Mesh], sizes, page: int, rocks=None) -> Page:
    """Lay chunks out on a page, each in the size it is drawn at. rocks is the rock each belongs to, itself unless given."""
    sizes, rocks = np.asarray(sizes, float), np.arange(len(chunks)) if rocks is None else np.asarray(rocks)
    owner = np.repeat(np.arange(len(meshes)), [len(m.triangles) for m in meshes])
    patches = [charts(m, max(8, len(m.triangles) // 30)) for m in meshes]  # each chunk by itself, so no patch spans two
    starts = np.cumsum([0, *(p.max() + 1 for p in patches)])
    laid = unwrap(merge([m.transformed(np.eye(3) * size) for m, size in zip(meshes, sizes)]), page,
                  chart_of=np.concatenate([p + start for p, start in zip(patches, starts)]))
    at = texels(laid, page)
    whose = owner[at.triangles]
    place = at.of(laid, laid.positions)
    here, n, breaks = (np.zeros((len(whose), width)) for width in (3, 3, 5))
    ridge, tone = np.zeros(len(whose)), np.zeros(len(whose))
    for k, (chunk, size) in enumerate(zip(chunks, sizes)):
        mine = whose == k
        found = chunk.surface(_unit(place[mine] / size - chunk.heart))
        here[mine], n[mine] = found.at, found.normal
        breaks[mine], ridge[mine], tone[mine] = chunk.breaks(found), found.ridge, chunk.tones[found.face]
    first = np.searchsorted(rocks, rocks)  # the first chunk of each one's rock
    return Page(laid, owner, at, _maps(laid, page, at, rocks[whose], (np.arange(len(chunks)) - first)[whose], here, n, breaks, ridge, tone, sizes.max()))


def _maps(mesh: Mesh, page: int, at, rock, piece, place, n, breaks, ridge, tone, size: float) -> Maps:
    """What the generator paints from. Its z is up."""
    up, right = (_unit(at.of(mesh, v)) for v in (mesh.normals, mesh.tangents))
    over = np.cross(up, right)
    turned = np.linalg.solve(np.stack([right, over, up], 2), n[..., None])[..., 0]
    turned = _unit(np.maximum(turned, (-1, -1, 0.05)))

    def full(values, blank=0.0, kind=np.float32):
        whole = np.full((page, page, *values.shape[1:]), blank, kind)
        whole[at.rows, at.columns] = values
        return whole

    a, b, c = (mesh.positions[mesh.triangles[:, k]] for k in range(3))
    drawn = np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2
    none = np.zeros(len(rock))
    chipped = 0.25 + 1.6 * noise.smoothstep(-0.3, 0.6, noise.fbm(place, 0.1, 2, 9)) ** 2  # worn wide here, still sharp there
    return Maps(page, float(np.sqrt(len(rock) / drawn)) * size, full(rock, 255, np.uint8), full(turned * 0.5 + 0.5), full(_z_up(place)),
                full(np.clip(1.5 - ridge / (WORN * chipped), 0, 1)), full(none), full(tone), full(n[:, 1]), full(piece, 0, np.uint8), full(_z_up(n)),
                full(_z_up(right)), full(_z_up(over)), [], full(np.column_stack([_z_up(breaks[:, :3]), breaks[:, 3:]])))


def _y_up(v: np.ndarray) -> np.ndarray:
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], axis=-1)


def _z_up(v: np.ndarray) -> np.ndarray:
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], axis=-1)


HIDDEN = 0.05  # how deep in another piece a corner lies that no scar uncovers


def bake(solids: list[Solid], size: int = 2048) -> Maps:
    """What bake.bake gives for the rocks of a set, scooped: every piece of them is a chunk of its own."""
    chunks, meshes, rocks = [], [], []
    for r, solid in enumerate(solids):
        filling = {i for i, piece in enumerate(solid.pieces) if solid.tooled and len(solid.pieces) > 1 and _filling(solid, piece)}
        for i, piece in enumerate(solid.pieces):
            plain = i in filling  # what closes the joints behind the blocks is hardly seen
            chunk = Chunk.of(piece, solid.seed * 131 + 1000 * r + i, 0 if plain else SCARS, 0 if plain else CHIPS)
            mesh = chunk.mesh(60 if plain else 260)
            under = np.zeros(len(mesh.triangles), bool)
            for other in (p for j, p in enumerate(solid.pieces) if j != i):
                inside = (_z_up(mesh.positions) @ other.normals.T - other.far < -HIDDEN).all(axis=1)
                under |= inside[mesh.triangles].all(axis=1)
            if under.all():
                continue
            used, triangles = np.unique(mesh.triangles[~under], return_inverse=True)
            chunks.append(chunk)
            meshes.append(Mesh(mesh.positions[used], triangles.reshape(-1, 3), mesh.normals[used]))
            rocks.append(r)
    page = lay(chunks, meshes, np.ones(len(chunks)), size, rocks)
    maps, laid = page.maps, page.mesh
    for r, solid in enumerate(solids):
        mine = maps.rock == r
        p, n = maps.position[mine].astype(float), maps.world[mine].astype(float)
        field = Field(solid)
        maps.occlusion[mine] = np.concatenate([field.occlusion(p[k:k + STRETCH], n[k:k + STRETCH]) for k in range(0, len(p), STRETCH)])
        used, triangles = np.unique(laid.triangles[np.asarray(rocks)[page.owner] == r], return_inverse=True)
        maps.meshes.append((_z_up(laid.positions[used]), laid.uvs[used] * (1, -1) + (0, 1), triangles.reshape(-1, 3), _z_up(laid.normals[used])))
    # An atlas counts its rows upward (export.py).
    for name in ("rock", "normal", "position", "bevel", "occlusion", "tone", "nz", "piece", "world", "along", "up", "breaks"):
        setattr(maps, name, getattr(maps, name)[::-1])
    return maps


def _filling(solid: Solid, piece: Piece) -> bool:
    """Whether a piece of a quarry face is not a block but a base or the back wall, which run the length of a bench."""
    corners = np.vstack([f.corners for f in faces(piece, 0)])
    return np.ptp(corners[:, 0]) > 0.9
