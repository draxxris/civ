"""What the ore carts carry (carts.py): a few big chunks of one mineral, in the shapes and paint of the resource models (resources/ores.py),
heaped over a bed of the same broken small. A load has a small page of texture of its own, with its shade painted in (textured.py)."""
from __future__ import annotations

from dataclasses import dataclass, field

import bpy
import numpy as np

from resources import ores
from resources.geometry import Mesh, merge
from resources.unwrap import charts, texels, unwrap
from rockgen import noise
from rockgen.solid import Piece, faces, unit

from . import surface, textured
from .kit_town import SCALE, Part

PAGE = 256
LEVEL = 0.95  # how full of broken small a tub is
NOMINAL = 0.24  # the radius of a chunk in an outcrop, which the paint and the shade are measured by


@dataclass(frozen=True)
class Tub:
    """The box a load lies in, flared toward its rim: half its length and width at the foot and at the rim, and the heights of both."""
    length: tuple[float, float]
    width: tuple[float, float]
    height: tuple[float, float]


# Where the chunks lie: along and across the tub in shares of its half length and width, how far their middles are over the rim, in radii,
# and how large they are beside each other.
HEAP = ((-0.52, 0.4, -0.12, 1.0), (0.5, 0.42, -0.05, 0.95), (-0.42, -0.42, 0.0, 0.95), (0.54, -0.4, -0.05, 1.0), (0.02, 0.02, 0.62, 1.05))
# Crystals grow up from their root.
CLUSTERS = ((-0.54, 0.3, -0.6, 1.0), (0.4, 0.42, -0.62, 0.95), (-0.1, -0.36, -0.42, 1.1), (0.62, -0.38, -0.6, 0.85))


@dataclass(frozen=True)
class Kind:
    """How a mineral is loaded: the size of its chunks as a share of the tub's half width (more in a long tub), how many of a chunk's bodies
    are kept (Cut) or how many triangles it gets (Lumpy), how rough it is, where its chunks lie, which ones they are, how far they lean
    outward, a tone over its paint, whether the small they lie in is plain rock, and how many bodies fewer the last chunk has. The game's
    shader for textured improvements knows no metal and no gloss of single faces, so a low roughness must do for both, and the tone brings
    iron and coal back to how the resource models look."""
    ore: ores.Ore
    size: float
    detail: int
    roughness: float
    places: tuple = HEAP
    seed: int = 1
    lean: float = 0.45
    tone: tuple = (1.0, 1.0, 1.0)
    in_rock: bool = False
    fewer: int = 0


def paint_rock(s: ores.Surface) -> np.ndarray:
    """The plain grey rock of the outcrops, warmer and duller than iron."""
    col = ores._mix((0.4, 0.385, 0.365), (0.62, 0.6, 0.57), np.clip(0.5 + 0.5 * s.tone, 0, 1) * 0.5 + 0.5 * ores._lit(s))
    col = ores._mix(col, (0.36, 0.345, 0.325), 0.45 * ores._patches(s.own + s.tone[:, None] * 5, 0.6, 92))
    return ores._mix(col, (0.7, 0.68, 0.645), 0.5 * s.bevel)


KINDS = {
    "": Kind(ores.Ore(lambda k: ores.Cut(ores.blocks, k), paint_rock, 0.0, 0.9), 0.6, 2, 0.9, seed=7),
    "iron": Kind(ores.ORES["iron"], 0.62, 2, 0.4, seed=3, tone=(0.74, 0.77, 0.82)),
    "lead": Kind(ores.ORES["lead"], 0.6, 5, 0.55, seed=2, lean=0.25),
    "silver": Kind(ores.ORES["silver"], 0.62, 90, 0.3),
    "copper": Kind(ores.ORES["copper"], 0.62, 92, 0.4, seed=2),
    "gold": Kind(ores.ORES["gold"], 0.63, 95, 0.25, seed=2),
    "coal": Kind(ores.ORES["coal"], 0.66, 1, 0.45, seed=4, tone=(1.7, 1.7, 1.75)),
    "bauxite": Kind(ores.ORES["bauxite"], 0.61, 90, 0.95, seed=3),
    "uranium": Kind(ores.ORES["uranium"], 0.84, 3, 0.25, CLUSTERS, seed=2, lean=0.5, in_rock=True, fewer=1),
    "gems": Kind(ores.ORES["gems"], 0.84, 3, 0.2, CLUSTERS, seed=2, lean=0.5, in_rock=True, fewer=1),
}


@dataclass
class Chunk:
    """A chunk in its place, in the generator's axes (z up, y to the back): its form, or the bodies of a Cut one, unbevelled and placed."""
    form: object
    turn: np.ndarray
    radius: float
    at: np.ndarray
    bodies: list[Piece] = field(default_factory=list)

    def own(self, p):
        return (p - self.at) @ self.turn / self.radius

    def outside(self, p):
        """About how far each point is from it; negative inside."""
        return ores.outside_of(self.bodies, p) if self.bodies else self.form.depth(self.own(p)) * self.radius


def _chunks(kind: Kind, tub: Tub) -> list[Chunk]:
    rng = np.random.default_rng([kind.seed, 21])
    found = []
    room = tub.width[1] * (tub.length[1] / tub.width[1] / 1.27) ** 0.4
    for k, (u, v, over, size) in enumerate(kind.places):
        radius = kind.size * size * room
        place = np.array([u * tub.length[1], -v * tub.width[1], tub.height[1] + over * radius])
        away = unit((u + 1e-3, -v, 1 / kind.lean))  # a little outward, as a heap falls
        turn = ores._turn(np.cross((0, 0, 1), away), float(np.arccos(away[2]))) @ ores._turn((0, 0, 1), rng.uniform(0, 2 * np.pi))
        form = kind.ore.shape(kind.seed * 10 + k)
        bodies = []
        if isinstance(form, ores.Cut):
            # Its bevels are left out, and painted instead. What would be under the bed is cut off, or it could show through the walls.
            under = tub.height[0] + (LEVEL + 0.03) * (tub.height[1] - tub.height[0])
            for piece in form.solid.pieces[:kind.detail - (kind.fewer if k == len(kind.places) - 1 else 0)]:
                n = piece.normals[~piece.bevel] @ turn.T
                bodies.append(Piece(np.vstack([n, (0, 0, -1)]), np.append(piece.far[~piece.bevel] * radius + n @ place, -under)))
        found.append(Chunk(form, turn, radius, place, bodies))
    return found


def _inside(tub: Tub, p: np.ndarray) -> np.ndarray:
    """Points under the rim moved inside the walls, so a round chunk leans on a wall and does not show through it."""
    p, up = p.copy(), (p[:, 2] - tub.height[0]) / (tub.height[1] - tub.height[0])
    for axis, (foot, rim) in enumerate((tub.length, tub.width)):
        room = foot + (rim - foot) * np.clip(up, 0, 1) - 0.0025
        p[:, axis] = np.where(up < 1.02, np.clip(p[:, axis], -room, room), p[:, axis])
    return p


def _polygon(corners, normal) -> Mesh:
    count = len(corners)
    fan = np.array([(0, k, k + 1) for k in range(1, count - 1)])
    return Mesh(np.array(corners, float), fan, np.tile(np.asarray(normal, float), (count, 1)))


def _bed(tub: Tub) -> list[Mesh]:
    """The broken small the chunks lie in, humped in the middle. Its sides go down to the tub's floor inside the walls: so the load meets the
    ground as the cart does, and the game carries both alike."""
    level, floor = LEVEL, tub.height[0] + 0.0005
    u, w = (a + (b - a) * level - 0.002 for a, b in (tub.length, tub.width))
    u0, w0 = tub.length[0] - 0.002, tub.width[0] - 0.002
    y = tub.height[0] + (tub.height[1] - tub.height[0]) * level
    ring = lambda a, b, h: [np.array(q) for q in ((-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h))]
    rim, foot, top = ring(u, w, y), ring(u0, w0, floor), np.array((0.0, 0.0, y + 0.012))
    found = []
    for k in range(4):
        a, b, c, d = rim[k], rim[(k + 1) % 4], foot[k], foot[(k + 1) % 4]
        found.append(_polygon([a, b, top], unit(np.cross(b - a, top - a))))
        found.append(_polygon([c, d, b, a], unit(np.cross(d - c, b - c))))
    return found


def _edge(body: Piece, plane: int, p: np.ndarray) -> np.ndarray:
    """How far each point of a body's face is from the face's rim."""
    lean = np.sqrt(np.maximum(1 - (body.normals @ body.normals[plane]) ** 2, 1e-6))
    off = (body.far - p @ body.normals.T) / lean
    off[:, plane] = np.inf
    return off.min(axis=1)


class Load(Part):
    """The load of a mineral ("" for plain rock) in a tub."""

    def __init__(self, name, mineral, tub: Tub):
        super().__init__(name)
        self.kind, self.tub = KINDS[mineral], tub

    def finish(self):
        mesh, page = self._painted()
        made = bpy.data.meshes.new(self.name)
        made.from_pydata((mesh.positions * SCALE).tolist(), [], mesh.triangles.tolist())
        colour = made.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        colour.data.foreach_set("color", np.ones(len(made.loops) * 4, dtype=np.float32))
        corners = np.array([loop.vertex_index for loop in made.loops])
        made.polygons.foreach_set("use_smooth", np.ones(len(made.polygons), dtype=bool))
        made.normals_split_custom_set(mesh.normals[corners].tolist())
        ob = bpy.data.objects.new(self.name, made)
        bpy.context.scene.collection.objects.link(ob)
        level = np.tile((0.5, 0.5, 1.0), (4, 4, 1))  # no bumps
        textured.lay(ob, textured.material(f"Load {self.name}", page, level, self.kind.roughness), mesh.uvs[corners].tolist())
        surface.drop_unseen([ob])
        self._stand(ob)
        return ob

    def _painted(self) -> tuple[Mesh, np.ndarray]:
        """The load on its page. The generator's axes are Blender's: z up, y to the back."""
        kind, tub, chunks = self.kind, self.tub, _chunks(self.kind, self.tub)
        meshes, chart_of, whose = [], [], []  # whose: for each triangle its chunk (-1 for the bed), body and face

        def add(mesh, numbers, who):
            start = max((int(c.max()) + 1 for c in chart_of), default=0)
            meshes.append(mesh)
            chart_of.append(np.asarray(numbers) + start)
            whose.extend([who] * len(mesh.triangles))

        bodies = [(k, b, body) for k, chunk in enumerate(chunks) for b, body in enumerate(chunk.bodies)]
        for k, b, body in bodies:
            for polygon in faces(body, b):
                if polygon.plane == len(body.far) - 1:
                    continue  # where it was cut off, on the bed
                if not any((polygon.corners @ other.normals.T < other.far).all() for j, i, other in bodies if (j, i) != (k, b)):
                    add(_polygon(polygon.corners, polygon.normal), np.zeros(len(polygon.corners) - 2, int), (k, b, polygon.plane))
        for k, chunk in enumerate(chunks):
            if not chunk.bodies:
                mesh = chunk.form.mesh(kind.detail, lambda p: np.ones(len(p), bool)).transformed(chunk.turn * chunk.radius, chunk.at)
                mesh = Mesh(_inside(tub, mesh.positions), mesh.triangles, mesh.normals, mesh.uvs)
                add(mesh, charts(mesh, 14), (k, 0, 0))
        for mesh in _bed(tub):
            add(mesh, np.zeros(len(mesh.triangles), int), (-1, 0, 0))
        laid = unwrap(merge(meshes), PAGE, chart_of=np.concatenate(chart_of))
        at = texels(laid, PAGE)
        place, normal, who = at.of(laid, laid.positions), unit(at.of(laid, laid.normals)), np.array(whose)[at.triangles]
        colour = np.zeros((len(place), 3))

        def outside(p):
            """How far from the next thing: a chunk, the walls below the rim, or the bed."""
            wall = np.minimum(tub.length[1] - np.abs(p[:, 0]), tub.width[1] - np.abs(p[:, 1]))
            near = np.hypot(np.maximum(wall, 0), np.maximum(p[:, 2] - tub.height[1], 0))
            bed = p[:, 2] - tub.height[0] - (LEVEL + 0.03) * (tub.height[1] - tub.height[0])
            return np.min([near, np.maximum(bed, 0), *(chunk.outside(p) for chunk in chunks)], axis=0)

        for k, chunk in enumerate(chunks):
            mine = who[:, 0] == k
            p, n = place[mine], normal[mine]
            own, proud, bevel, tone = chunk.own(p), np.zeros(len(p)), np.zeros(len(p)), np.zeros(len(p))
            for b, body in enumerate(chunk.bodies):
                shades = np.random.default_rng([kind.seed, k, b]).uniform(-1, 1, len(body.far))
                for plane in np.unique(who[mine][who[mine][:, 1] == b, 2]):
                    face = (who[mine][:, 1] == b) & (who[mine][:, 2] == plane)
                    bevel[face] = noise.smoothstep(0.085, 0.045, _edge(body, plane, p[face]) / chunk.radius)
                    tone[face] = shades[plane]
            if not chunk.bodies:
                own = chunk.form.out(unit(own / chunk.form.shape))
                p = own @ chunk.turn.T * chunk.radius + chunk.at
                n, proud = unit(chunk.form.normal(own) @ chunk.turn.T), chunk.form.proud(own)
            scale = chunk.radius / NOMINAL
            others = np.min([other.outside(p) for other in chunks if other is not chunk], axis=0)
            painted = kind.ore.paint(ores.Surface(p / scale, own, n, bevel, tone, proud, others / scale, k))
            hidden = ores.shut_in(outside, p, n, scale)
            colour[mine] = painted * kind.tone * (1 - 0.6 * np.clip(hidden * 1.1, 0, 1) ** 1.3)[:, None]
        bed = who[:, 0] < 0
        small = 0.5 + 0.35 * noise.nearest(place[bed] / 0.007, 95, 0.1)[2]
        colour[bed] = (np.array((0.42, 0.405, 0.38)) if kind.in_rock else colour[~bed].mean(axis=0)) * small[:, None]
        page = np.clip(at.image(colour), 0, 1)
        if not kind.ore.facets:
            return laid, page
        corners = laid.triangles.reshape(-1)
        p = laid.positions[corners]
        flat = np.repeat(unit(np.cross(p[1::3] - p[::3], p[2::3] - p[::3]) + 1e-15), 3, axis=0)
        return Mesh(p, np.arange(len(p)).reshape(-1, 3), flat, laid.uvs[corners]), page
