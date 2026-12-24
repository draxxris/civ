"""What every animal shares: how it stands in its model, its hooves, and its eyes."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..geometry import Mesh
from ..hide import Marking, rgb
from ..sculpt import Body, Frame, loft
from ..writer import Material, Part

SIDES = (-1, 1)
# The room (below) of every animal that is kept in a pen: one for all, so a sheep stays smaller there than a cow.
HERD = 0.49


@dataclass(frozen=True)
class Standing:
    """How an animal, built in units of its height, stands in the model: its size, its turn from +X in degrees (positive
    toward the camera), the point along its length that stands on the tile's middle, its four feet (fore right, fore left,
    hind right, hind left; right is +Z), their radius, how high its legs reach, and its room: the reach, in the model's
    units, it is fitted to a tight place by. That is more than it has, so it stands with ground to spare round it in a
    pen or a corner as it does on the open tile."""
    size: float
    turn: float
    middle: float
    feet: tuple[tuple[float, float], ...]
    foot: float
    leg: float
    room: float

    @property
    def _axes(self) -> np.ndarray:
        a = math.radians(self.turn)
        return np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]]) * self.size

    def place(self, coat: Mesh) -> Mesh:
        return coat.transformed(self._axes, self._axes @ (-self.middle, 0, 0))

    def out(self, points) -> np.ndarray:
        """Points of the animal, in the model."""
        return (np.asarray(points, float) - (self.middle, 0, 0)) @ self._axes.T

    def way(self, direction) -> np.ndarray:
        """A direction of the animal's, in the model, a unit long."""
        turned = self._axes @ np.asarray(direction, float)
        return turned / np.linalg.norm(turned)

    def extras(self) -> dict:
        feet = np.array([(x - self.middle, 0, z) for x, z in self.feet]) @ self._axes.T
        return {"feet": [round(float(v), 5) for v in feet[:, [0, 2]].reshape(-1)], "foot": round(self.foot * self.size, 5),
                "leg": round(self.leg * self.size, 5)}


def beast(name: str, stands: Standing, hide: tuple[Material, Mesh]) -> list[Part]:
    """The model's one part: the finished hide, standing."""
    material, mesh = hide
    return [Part(f"beast_{name}", (0, 0, 0)).add(material, stands.place(mesh))]


def within(frame: Frame, centre, extent, mirror: bool = True):
    """The marking inside an oval of a frame, on both of its sides when mirror is set."""
    def inside(p):
        q = frame.into(p)
        if mirror:
            q[:, 2] = np.abs(q[:, 2])
        return 1 - np.linalg.norm((q - centre) / np.asarray(extent, float), axis=1)
    return inside


def made_of(part: Body, rest: Body):
    """The marking on what belongs to one body rather than to the rest it is joined to: a mane, a tusk, a hoof."""
    return lambda p: (rest.field(p, margin=0.06) - part.field(p, margin=0.06)) * 10


def plain(colour: int):
    return lambda p: np.tile(rgb(colour), (len(p), 1))


def almond(frame: Frame, long: float, tall: float):
    """The marking of an eye seen along a frame's Z: two arcs meeting in points, long and tall in half extents."""
    radius = (long * long + tall * tall) / (2 * tall)

    def inside(p):
        q = frame.into(p)
        arcs = [radius - np.hypot(q[:, 0], q[:, 1] + (radius - tall) * way) for way in SIDES]
        return np.minimum(np.minimum(*arcs) / tall, 1.6 - np.abs(q[:, 2]) / tall)
    return inside


def eyes(frames: list[Frame], long: float, tall: float, *, lid: int, iris: int, pupil: int = 0x17110F,
         glint: int = 0xE9E4DC) -> list[Marking]:
    """The markings of a pair of eyes: a lid round the iris, wider below than above, a pupil, and the sky's glint, high and
    toward the nose."""
    found = []
    for eye in frames:
        def at(x, y):
            return Frame(tuple(eye.out((x * long, y * tall, 0))), eye.yaw, eye.pitch, eye.roll, eye.scale)
        found += [Marking(almond(eye, long * 1.36, tall * 1.45), plain(lid), 0), Marking(almond(at(0, 0.14), long, tall), plain(iris), 0),
                  Marking(within(at(0, 0.16), (0, 0, 0), (tall * 0.80, tall * 0.76, tall * 2), mirror=False), plain(pupil), 0),
                  Marking(within(at(0.20, 0.46), (0, 0, 0), (tall * 0.32, tall * 0.32, tall * 2), mirror=False), plain(glint), 0)]
    return found


def cloven(body: Body, x: float, z: float, size: float = 1.0) -> None:
    """A pastern sloping forward into a cloven hoof: size 1 is a cow's."""
    def at(dx, y, dz=0.0):
        return x + dx * size, y * size, z + dz * size
    body.add(loft([at(0, 0.095), at(0.022, 0.055)], [0.047 * size, 0.049 * size], [0.049 * size, 0.052 * size]), 0.02 * size)
    for toe in SIDES:
        body.add(loft([at(0.018, 0.075, 0.021 * toe), at(0.036, 0.03, 0.024 * toe), at(0.044, -0.03, 0.025 * toe)],
                      [0.022 * size, 0.026 * size, 0.027 * size], [0.046 * size, 0.059 * size, 0.065 * size], power=2.8, cap=0.4), 0.012 * size)
