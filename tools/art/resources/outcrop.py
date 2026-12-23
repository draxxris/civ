"""The common minerals: a low, broad outcrop of the generator's grey granite (tools/art/rockgen, shapes.outcrop) with three big chunks of the
mineral breaking out of its top, one side and its front (docs/resource-concepts/minerals). ores.py shapes and paints the chunks.

An outcrop is three rocks that stand into one another, each a part of its own with its chunk in it. So on a hill every rock stands upright at
its own height, sinks into the slope, and carries its chunk with it, whole. The rocks are in the generator's axes (z up, the camera at -y) until
the parts are made.

Every rock and chunk is painted for its place: the chunk is shaded where it goes into the rock, and the rock round it. The outcrops differ
in their seed, and some are laid out the other way round, so that no two minerals share an outline."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from PIL import Image

from rockgen import bake, materials, noise, shapes
from rockgen.solid import Solid, unit

from .geometry import Mesh, merge
from .ores import ORES, Cut, Ore, Surface, _turn
from .unwrap import texels, unwrap
from .writer import Material, Part

# How far an outcrop reaches from its origin, authored. BonusSpot.OpenReach allows 0.576, but at this size nine tenths of even the tallest one's
# area stay under 0.45 as the map draws it, so that it does not dwarf the units and towns.
REACH = 0.45
SKIRT = 0.3  # how far its rocks go on into the ground, authored, below what is painted
SUNK = 0.4  # how far back from the middle of the heart its origin is, as a share of the way to its edge
ROCK_PAGE, CHUNK_PAGE = 640, 384  # multiples of 128, which unwrap can halve
NEAR_GROUND = 0.07  # the ground shades a place no more than from this far off, for on a slope the foot of a rock comes out into the light
LUMP_TRIANGLES = 620  # of one rounded chunk
STONE = replace(materials.GRANITE, base=(0.6, 0.59, 0.555), other=(0.53, 0.52, 0.49), moss=(0.46, 0.46, 0.34), moss_foot=0.35, moss_cap=0.4, moss_reach=0.3, foot=0.16, occlusion=0.4)

STONE_FILL = (0.022, 0.021, 0.019)  # a little light of its own, or the side away from the sun is almost black


@dataclass(frozen=True)
class Layout:
    """An outcrop: the seed of its stone, the side its big shoulder is on (1 right, -1 left), the seed of its chunks, and how much
    higher up the flank (lift) and deeper in the rock (sunk, in radii) its low chunk stands than usual. size is how large its chunks are beside
    the usual, and moved how far from the usual place each stands in the rock: toward the shoulder, back and up.
    reach is how far it reaches: more than the usual where a chunk moved outward would make the rock smaller."""
    seed: int
    side: int = 1
    chunks: int = 1
    lift: float = 0.0
    sunk: float = 0.0
    size: float = 1.0
    moved: tuple = ((0.0, 0.0, 0.0),) * 3
    reach: float = REACH


@dataclass(frozen=True)
class Socket:
    """Where a chunk stands out of the outcrop: the rock that holds it, the place inside it from which it breaks out (right and back, up), the
    way it goes (degrees round from the right, and up), and its radius."""
    rock: int
    inside: tuple[float, float, float]
    around: float
    up: float
    radius: float


SOCKETS = (Socket(0, (-0.08, 0.05, 0.2), 215, 74, 0.215), Socket(2, (0.43, -0.03, 0.2), -35, 56, 0.2), Socket(1, (-0.4, -0.08, 0.05), 240, 6, 0.235))
LOW = 2  # the socket low in the flank
LIFT_TURN = 160  # how much more upward a lifted chunk goes, degrees for each unit of lift


def _outside(pieces, p: np.ndarray) -> np.ndarray:
    """About how far each point is from the nearest piece; negative inside one."""
    return np.min([(p @ piece.normals.T - piece.far).max(axis=1) for piece in pieces], axis=0)


@dataclass
class Chunk:
    """A chunk in its place: its rock, its form, the turn that takes its own z out of the rock, its radius and where its middle is."""
    rock: int
    form: object
    turn: np.ndarray
    radius: float
    at: np.ndarray
    solid: Solid | None

    def own(self, p: np.ndarray) -> np.ndarray:
        return (p - self.at) @ self.turn / self.radius

    def outside(self, p: np.ndarray) -> np.ndarray:
        return _outside(self.solid.pieces, p) if self.solid else self.form.depth(self.own(p)) * self.radius


def _set_in(socket: Socket, k: int, rocks: list[Solid], ore: Ore, layout: Layout) -> Chunk:
    """The chunk of a socket, its middle at the rock's surface."""
    rng, out = np.random.default_rng([layout.seed, layout.chunks, k, 9]), ore.out
    if socket is SOCKETS[LOW]:
        x, y, z = socket.inside
        socket = replace(socket, inside=(x, y, z + layout.lift), up=socket.up + LIFT_TURN * layout.lift)
        out -= layout.sunk
    socket = replace(socket, inside=tuple(np.add(socket.inside, layout.moved[k])))
    around, up = np.radians(socket.around + rng.uniform(-9, 9)), np.radians(socket.up)
    way = np.array([layout.side * np.cos(around) * np.cos(up), np.sin(around) * np.cos(up), np.sin(up)])
    start = np.array(socket.inside) * (layout.side, 1, 1)
    steps = start + way * np.arange(0, 1.2, 0.004)[:, None]
    face = steps[np.flatnonzero(_outside(rocks[socket.rock].pieces, steps) <= 0).max()]
    radius = socket.radius * ore.size * layout.size
    # The chunk stands halfway between the way it was pushed and upright.
    axis = unit(way + (0, 0, ore.upright))
    turn = _turn(np.cross((0, 0, 1), axis), float(np.arccos(axis[2]))) @ _turn((0, 0, 1), rng.uniform(0, 2 * np.pi))
    form = ore.shape(layout.chunks * 10 + k)
    at = face + way * out * radius
    solid = form.placed(turn, radius, at) if isinstance(form, Cut) else None
    if solid:
        solid.held = rocks[socket.rock].pieces
    return Chunk(socket.rock, form, turn, radius, at, solid)


def _shut_in(outside, p: np.ndarray, n: np.ndarray) -> np.ndarray:
    """0 where a place lies open, to 1 deep in the corner between things."""
    total = sum(weight * np.clip((r - outside(p + n * r)) / r, 0, 1) for r, weight in ((0.05, 0.8), (0.13, 1.0), (0.26, 0.7)))
    return total / 2.5


def _picture(colour: np.ndarray) -> Image.Image:
    """A page as a picture of 256 colours of its own: painted stone has few, and it takes a third of the room."""
    return Image.fromarray((np.clip(colour, 0, 1) * 255 + 0.5).astype(np.uint8)).quantize(256, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def _filled(colour: np.ndarray, known: np.ndarray) -> np.ndarray:
    """The page with what is near a painted place in every gap."""
    from .unwrap import _fill
    return _fill(np.where(known[..., None], colour, 0), known.astype(float))


def _flat(corners, uv, triangles) -> Mesh:
    """A flat-faced mesh of the generator's, still in its axes; its texture's rows counted downward."""
    a, b, c = (corners[triangles[:, k]] for k in range(3))
    n = np.zeros_like(corners)
    for k in range(3):
        n[triangles[:, k]] = np.cross(b - a, c - a)
    return Mesh(corners, triangles, unit(n + 1e-12), np.column_stack([uv[:, 0], 1 - uv[:, 1]]), np.ones(len(corners)))


def _skirt(mesh: Mesh, floor: float, down: float) -> Mesh:
    """Walls straight down from the edges a rock ends in, at the floor, in the colour it has there."""
    edges = np.vstack([mesh.triangles[:, [0, 1]], mesh.triangles[:, [1, 2]], mesh.triangles[:, [2, 0]]])
    low = np.abs(mesh.positions[:, 2] + floor) < 1e-4
    edges = edges[low[edges].all(axis=1)]
    count = len(edges)
    corners = edges.reshape(-1)
    p = np.vstack([mesh.positions[corners], mesh.positions[corners] - (0, 0, down)])
    n, uv = np.tile(mesh.normals[corners], (2, 1)), np.tile(mesh.uvs[corners], (2, 1))
    a, b = 2 * np.arange(count), 2 * np.arange(count) + 1
    return Mesh(p, np.vstack([np.stack([b, a, a + 2 * count], 1), np.stack([b, a + 2 * count, b + 2 * count], 1)]), n, uv, np.full(len(p), 0.8))


def _stone(rocks: list[Solid], chunks: list[Chunk], ore: Ore, outside) -> tuple[list[Mesh], Image.Image]:
    """The rocks and the page they share: the generator's granite, darker where a chunk goes in."""
    maps = bake.bake(rocks, ROCK_PAGE)
    known = maps.rock < 255
    p, n = maps.position[known].astype(float), maps.world[known].astype(float)
    maps.occlusion[known] = _shut_in(outside, p, n)
    colour = materials.paint(maps, STONE, 1)
    near = np.min([chunk.outside(p) for chunk in chunks], axis=0)
    if ore.stain:
        mark = noise.smoothstep(0.03, 0.0, near + 0.03 * noise.fbm(p, 0.09, 2, 15)) * 0.6 * (1 - maps.occlusion[known])
        colour[known] = colour[known] * (1 - mark[:, None]) + np.array(ore.stain) * mark[:, None]
    colour[known] *= (0.72 + 0.28 * noise.smoothstep(0.0, 0.05, near))[:, None]
    meshes = [_flat(*mesh) for mesh in maps.meshes]
    return [merge([mesh, _skirt(mesh, shapes.OUTCROP_FLOOR, 1.0)]) for mesh in meshes], _picture(_filled(colour, known)[::-1])


def _painted(ore: Ore, k: int, chunk: Chunk, rocks: list[Solid], outside, p, n, bevel, tone) -> np.ndarray:
    """The colour of a chunk's places, shaded toward the rock that holds it."""
    own = chunk.own(p)
    proud = chunk.form.proud(own) if chunk.solid is None else np.zeros(len(p))
    rock = _outside(rocks[chunk.rock].pieces, p)
    colour = ore.paint(Surface(p, own, n, bevel, tone, proud, rock, k))
    return colour * (1 - 0.45 * np.clip(_shut_in(outside, p, n) * 1.2, 0, 1) ** 1.4)[:, None]


def _cut(ore: Ore, chunks: list[Chunk], rocks, outside) -> tuple[list[Mesh], Image.Image]:
    maps = bake.bake([chunk.solid for chunk in chunks], CHUNK_PAGE)
    colour = np.zeros((CHUNK_PAGE, CHUNK_PAGE, 3))
    for k, chunk in enumerate(chunks):
        mine = maps.rock == k
        p, n = maps.position[mine].astype(float), maps.world[mine].astype(float)
        colour[mine] = _painted(ore, k, chunk, rocks, outside, p, n, maps.bevel[mine].astype(float), maps.tone[mine].astype(float))
    return [_flat(*mesh) for mesh in maps.meshes], _picture(_filled(colour, maps.rock < 255)[::-1])


def _lumpy(ore: Ore, chunks: list[Chunk], rocks, outside) -> tuple[list[Mesh], Image.Image]:
    meshes = []
    for chunk in chunks:
        def shown(own, chunk=chunk):
            p = own @ chunk.turn.T * chunk.radius + chunk.at
            return (_outside(rocks[chunk.rock].pieces, p) > -0.04) & (p[:, 2] > -0.4)
        meshes.append(chunk.form.mesh(ore.facets or LUMP_TRIANGLES, shown).transformed(chunk.turn * chunk.radius, chunk.at))
    owner = np.repeat(np.arange(len(meshes)), [len(m.triangles) for m in meshes])
    laid = unwrap(merge(meshes), CHUNK_PAGE)
    at = texels(laid, CHUNK_PAGE)
    whose, place = owner[at.triangles], at.of(laid, laid.positions)
    colour = np.zeros((len(whose), 3))
    for k, chunk in enumerate(chunks):
        mine = whose == k
        own = chunk.own(place[mine])
        own = chunk.form.out(unit(own / chunk.form.shape))
        p = own @ chunk.turn.T * chunk.radius + chunk.at
        n = unit(chunk.form.normal(own) @ chunk.turn.T)
        colour[mine] = _painted(ore, k, chunk, rocks, outside, p, n, np.zeros(len(p)), np.zeros(len(p)))
    found = []
    for k in range(len(chunks)):
        used, triangles = np.unique(laid.triangles[owner == k], return_inverse=True)
        mesh = Mesh(laid.positions[used], triangles.reshape(-1, 3), laid.normals[used], laid.uvs[used], np.ones(len(used)))
        found.append(_faceted(mesh) if ore.facets else mesh)
    return found, _picture(at.image(colour))


def _faceted(mesh: Mesh) -> Mesh:
    """The mesh with every triangle flat."""
    corners = mesh.triangles.reshape(-1)
    p = mesh.positions[corners]
    n = unit(np.cross(p[1::3] - p[::3], p[2::3] - p[::3]) + 1e-12)
    return Mesh(p, np.arange(len(p)).reshape(-1, 3), np.repeat(n, 3, axis=0), mesh.uvs[corners], mesh.shade[corners])


def _glossy(mesh: Mesh, share: float, seed: int) -> tuple[Mesh, Mesh]:
    """The mesh without some of its flat faces, and those: about a share of them."""
    facing = np.round(mesh.normals[mesh.triangles[:, 0]], 3)
    ways, face = np.unique(facing, axis=0, return_inverse=True)
    shine = (np.random.default_rng(seed).random(len(ways)) < share)[face.reshape(-1)]
    return tuple(Mesh(mesh.positions, mesh.triangles[mask], mesh.normals, mesh.uvs, mesh.shade) for mask in (~shine, shine))


def _seated(mesh: Mesh, scale: float, foot: np.ndarray) -> Mesh:
    """A mesh in the game's axes and measure, about the place its rock stands on."""
    turn = np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])
    used, triangles = np.unique(mesh.triangles, return_inverse=True)
    p = (mesh.positions[used] - (*foot, 0)) @ turn.T * scale
    floor = -shapes.OUTCROP_FLOOR * scale
    p[:, 1] = np.maximum(p[:, 1], floor - SKIRT)
    return Mesh(p, triangles.reshape(-1, 3), mesh.normals[used] @ turn.T, mesh.uvs[used], mesh.shade[used])


def outcrop(name: str, layout: Layout) -> list[Part]:
    ore = ORES[name]
    rocks = shapes.outcrop(layout.seed, layout.side)
    chunks = [_set_in(socket, k, rocks, ore, layout) for k, socket in enumerate(SOCKETS)]
    pieces = [piece for rock in rocks for piece in rock.pieces]

    def outside(p):
        return np.minimum(np.minimum(_outside(pieces, p), np.maximum(p[:, 2], NEAR_GROUND)), np.min([chunk.outside(p) for chunk in chunks], axis=0))

    stones, stone_page = _stone(rocks, chunks, ore, outside)
    lumps, page = (_cut if chunks[0].solid else _lumpy)(ore, chunks, rocks, outside)
    stone = Material("Granite", texture=stone_page, roughness=STONE.roughness, emissive=STONE_FILL)
    mineral = Material(name.capitalize(), texture=page, metallic=ore.metallic, roughness=ore.roughness, emissive=ore.emissive)
    points = np.vstack([mesh.positions[np.unique(mesh.triangles)] for mesh in stones + lumps])[:, :2]
    middle = (points.min(axis=0) + points.max(axis=0)) / 2
    scale = layout.reach / np.linalg.norm(points - middle, axis=1).max()
    parts = []
    for r, mesh in enumerate(stones):
        above = mesh.positions[:, :2]
        low, high = above.min(axis=0), above.max(axis=0)
        # A part stands at the height of the ground under its origin. The heart's lies toward its back, where a hill is lower than under its
        # middle: so it sinks into the hill and does not stand on its top. The others stand lower by themselves.
        foot = (low + high) / 2 + (0, SUNK * (high - low)[1] / 2 if r == 0 else 0)
        x, y = (foot - middle) * scale
        part = Part(("outcrop", "outcrop_b", "outcrop_c")[r], (x, 0, -y)).add(stone, _seated(mesh, scale, foot))
        for k, chunk in enumerate(chunks):
            if chunk.rock != r:
                continue
            dull, shining = _glossy(lumps[k], ore.glossy, layout.seed + k) if ore.glossy else (lumps[k], None)
            part.add(mineral, _seated(dull, scale, foot))
            if shining is not None and len(shining.triangles):
                part.add(replace(mineral, name=f"{mineral.name}Gloss", texture=None, colour=(0.05, 0.053, 0.062), roughness=0.42), _seated(shining, scale, foot))
        parts.append(part)
    return parts
