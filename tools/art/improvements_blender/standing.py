"""Rocks with a texture of their own for the town kit, whatever made them (rockpack.py, generated.py): stood in one another, less what nobody
sees of them, and carried down into the ground."""
from __future__ import annotations

import math

import bmesh
import numpy as np

from . import surface
from .kit_town import CARRIED, PLAIN, SCALE, Part, _object, carrier_uv
from .rocks import DEEP

SOURCE = "Source"  # the UV layer of a finished part that holds the places on the rocks' own texture, until the part's skin replaces it


class StandingRocks(Part):
    """Rocks standing in one another (standing): each triangles x 3 x n arrays of corners, UVs and normals, and the place (x, z) whose ground
    carries the whole rock, or None where the part's own rule does (Part.carried, Part.rigid)."""

    rim = 0.15  # the share of a rock's height in which its open edges are its foot

    def __init__(self, name, seed=1):
        super().__init__(name, seed)
        self.standing = []
        self.deep = DEEP  # how far down the rocks' feet reach
        self.hollow = None  # a box (x0, x1, y0, y1, z0, z1) kept free of rock

    def set_down(self, rock, x, z, size, yaw=0.0, y=0.0, carried=None):
        """Stand a rock, (corners, UVs, normals) with its foot at y = 0, at (x, y, z), size (right, up, front) times as large; carried is the place whose
        ground carries all of it."""
        co, uvs, normals = rock
        c, s = math.cos(yaw), math.sin(yaw)
        turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        n = (normals / size) @ turn.T
        self.standing.append(((co * size) @ turn.T + (x, y, z), uvs, n / np.linalg.norm(n, axis=2, keepdims=True), carried))

    def light(self, y, up):
        """How bright a corner is at height y whose normal points up by so much, on top of the texture."""
        return 1.0

    def finish(self):
        bm = self.bm
        place, out = bm.loops.layers.uv.new(SOURCE), bm.loops.layers.float_vector.new("Normal")
        for q, uvs, normals, carried in self.standing:
            before = len(bm.faces)
            self._add(q, uvs, normals, place, out)
            if carried is not None:
                carrier = bm.loops.layers.uv.get(CARRIED) or bm.loops.layers.uv.new(CARRIED)
                bm.faces.ensure_lookup_table()
                for face in bm.faces[before:]:
                    for loop in face.loops:
                        loop[carrier].uv = carrier_uv(*carried)
        if self.hollow:
            self._hollow_out(*self.hollow)
        for face in bm.faces:
            for loop in face.loops:
                self.paint_corner(loop, PLAIN, (1.0, 1.0, 1.0))
                light = self.light(loop.vert.co.z / SCALE, loop[out].z)
                loop[self.colour] = (light, light, light, 1.0)
        ob = _object(self.name, bm)
        self.bm = bmesh.new()
        self._done(ob)
        mesh = ob.data
        shading = [_blender_way(d.vector) for d in mesh.attributes["Normal"].data]
        mesh.attributes.remove(mesh.attributes["Normal"])
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        mesh.normals_split_custom_set(shading)
        surface.drop_unseen([ob])
        return ob

    def _add(self, q, uvs, normals, place, out):
        """Add one rock less what lies under it, its foot carried down into the ground."""
        bm = self.bm
        corners = {}

        def vert(p):
            key = tuple(np.round(p, 6))
            if key not in corners:
                corners[key] = self._v(p)
            return corners[key]

        foot, top = q[..., 1].min(), q[..., 1].max()
        lifted = foot + (top - foot) * self.rim
        grounded = foot < 0.01
        faces = []
        for tri, uv, n in zip(q, uvs, normals):
            flat = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            if flat[1] < -0.5 * np.linalg.norm(flat) and tri[:, 1].max() < lifted:
                continue
            verts = [vert(p) for p in tri]
            if len(set(verts)) < 3 or bm.faces.get(verts):
                continue
            face = bm.faces.new(verts)
            faces.append(face)
            for loop, u, m in zip(face.loops, uv, n):
                loop[place].uv, loop[out] = u, m
        low = {}
        for edge in [e for f in faces if grounded for e in f.edges if len(e.link_faces) == 1 and max(v.co.z for v in e.verts) < lifted * SCALE]:
            loop = edge.link_loops[0]
            a, b = loop, loop.link_loop_next
            for corner in (a, b):
                if corner.vert not in low:
                    deep = corner.vert.co.copy()
                    deep.z = min(deep.z, self.deep * SCALE)
                    low[corner.vert] = bm.verts.new(deep)
            face = bm.faces.new((b.vert, a.vert, low[a.vert], low[b.vert]))
            for new, old in zip(face.loops, (b, a, a, b)):
                new[place].uv, new[out] = old[place].uv, old[out]

    def _hollow_out(self, x0, x1, y0, y1, z0, z1):
        bm = self.bm
        lo = np.array([x0, -z1, y0]) * SCALE
        hi = np.array([x1, -z0, y1]) * SCALE

        def meeting():
            return [f for f in bm.faces if all(max(v.co[k] for v in f.verts) > lo[k] + 1e-6 and min(v.co[k] for v in f.verts) < hi[k] - 1e-6 for k in range(3))]
        for k in range(3):
            for at in (lo[k], hi[k]):
                faces = meeting()
                around = list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
                way = tuple(float(i == k) for i in range(3))
                bmesh.ops.bisect_plane(bm, geom=faces + around, dist=1e-6, plane_co=tuple(at * w for w in way), plane_no=way)
        bmesh.ops.delete(bm, geom=meeting(), context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")


def _blender_way(n):
    return (n[0], -n[2], n[1])
