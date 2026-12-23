"""The implicit surface of a rock: a smooth maximum of its planes (crisp edges, hardly softened), a smooth minimum over the pieces of a cluster, tool marks, and the measures the painter wants: occlusion, tone of the planes there, and
how much of the surface there is a bevel."""
from __future__ import annotations

import numpy as np

from . import noise
from .solid import Solid, faces, unit

UNDULATION = 0.002  # how far a face swells and dips
TOOL_MARK = 0.0014  # how deep the streaks of a cutting tool lie
JOIN = 0.0008  # how softly the pieces of a cluster run into each other
NEAR = 0.08  # a piece farther than this from a point, past the nearest piece, does not shape the field there


def _soft_max(d: np.ndarray, k: np.ndarray):
    """The smooth maximum of each row of d, with softness k per row, and the weight of each column in it."""
    top = d.max(axis=1)
    e = np.exp((d - top[:, None]) / k[:, None])
    total = e.sum(axis=1)
    return top + k * np.log(total), e / total[:, None]


class Field:
    """Evaluates a solid's surface: negative inside, zero on the surface, about the distance to it outside."""

    def __init__(self, solid: Solid):
        self.solid = solid
        self.planes, self.tone, self.centre, self.reach = [], [], [], []
        for i, piece in enumerate(solid.pieces):
            self.planes.append((piece.normals, piece.far))
            tone = np.random.default_rng(solid.seed * 131 + i).uniform(-1, 1, len(piece.far))
            self.tone.append(np.stack([tone, piece.bevel], axis=1))
            corners = np.vstack([f.corners for f in faces(piece, i)])
            self.centre.append(corners.mean(axis=0))
            self.reach.append(np.linalg.norm(corners - self.centre[-1], axis=1).max())

    def softness(self, p: np.ndarray) -> np.ndarray:
        """How far the edge softens at each point: a hair, a little more in places."""
        return self.solid.edge * (0.6 + 0.8 * noise.smoothstep(-0.6, 0.5, noise.fbm(p, 0.35, 2, self.solid.seed + 5)))

    def _piece(self, p, i, k):
        normals, far = self.planes[i]
        s, w = _soft_max(p @ normals.T - far, k)
        return s, w @ normals, w @ self.tone[i]

    def _tool_marks(self, p, g):
        """Faint vertical streaks of a cutting tool on the steep faces, in patches: what they add to the field and to its gradient."""
        seed, h = self.solid.seed + 31, 0.004
        streak = lambda q: noise.value(np.stack([q[:, 0] * 48, q[:, 1] * 48, q[:, 2] * 3], axis=1), seed)
        u = streak(p)
        grad = np.stack([streak(p + e * h) - u for e in np.eye(3)], axis=1) / h
        steep = noise.smoothstep(0.45, 0.15, np.abs(g[:, 2]) / np.linalg.norm(g, axis=1))
        patch = steep * noise.smoothstep(-0.2, 0.4, noise.fbm(p, 0.35, 2, seed + 1))
        return TOOL_MARK * patch * u, TOOL_MARK * patch[:, None] * grad

    def evaluate(self, p: np.ndarray, k: np.ndarray | None = None, detail: bool = True):
        """(s, gradient, tone, weights) at each row of p: the field, its gradient, the blended (tone, bevel share) of the planes there,
        and the weight of each piece."""
        k = self.softness(p) if k is None else k
        if len(self.planes) == 1:
            s, g, tone = self._piece(p, 0, k)
            piece_w = np.ones((len(p), 1))
        else:
            # a piece far from a point, beside a nearer one, cannot matter there: only the pieces near it are evaluated
            dist = np.stack([np.linalg.norm(p - c, axis=1) for c in self.centre], axis=1)
            lower = dist - np.array(self.reach)
            active = lower < dist.min(axis=1)[:, None] + NEAR  # a piece's centre lies inside it, so its field is under the distance to it
            ss, gs, ts = lower.copy(), np.zeros((len(p), len(self.planes), 3)), np.zeros((len(p), len(self.planes), 2))
            for i in range(len(self.planes)):
                rows = np.flatnonzero(active[:, i])
                ss[rows, i], gs[rows, i], ts[rows, i] = self._piece(p[rows], i, k[rows])
            s, v = _soft_max(-ss, np.full(len(p), JOIN))
            s = -s
            g = (v[:, :, None] * gs).sum(axis=1)
            tone = (v[:, :, None] * ts).sum(axis=1)
            piece_w = v
        if self.solid.tooled:
            ms, mg = self._tool_marks(p, g)
            s, g = s + ms, g + mg
        if detail:  # faces are not quite flat: they swell and dip a little, over a hand's breadth
            h = 0.01
            u = noise.fbm(p, 0.55, 2, self.solid.seed + 21)
            grad = np.stack([noise.fbm(p + e * h, 0.55, 2, self.solid.seed + 21) - u for e in np.eye(3)], axis=1) / h
            s, g = s + UNDULATION * u, g + UNDULATION * grad
        return s, g, tone, piece_w

    def project(self, p: np.ndarray, steps: int = 3):
        """Each point moved onto the surface; also the unit normal there and the tone."""
        k = self.softness(p)
        for _ in range(steps):
            s, g, _, _ = self.evaluate(p, k)
            p = p - (s / np.maximum((g * g).sum(1), 1e-9))[:, None] * g
        s, g, tone, piece_w = self.evaluate(p, k)
        return p, unit(g), tone, piece_w, k

    def occlusion(self, p: np.ndarray, n: np.ndarray) -> np.ndarray:
        """0 where the surface lies open, up to 1 deep in a crevice, from the field at a few distances along the normal."""
        total, norm = np.zeros(len(p)), 0.0
        for r, w in ((0.13, 1.0), (0.26, 0.8)):
            s = self.evaluate(p + n * r, np.full(len(p), self.solid.edge), detail=False)[0]
            total += w * np.clip((r - s) / r, 0, 1)
            norm += w
        return total / norm
