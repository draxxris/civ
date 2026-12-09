"""Growth parameters (growth.Shape) of the branching species, in ez-tree's units: a trunk some tens long, scaled to
the species' height once grown. numpy only, as growth.py is, so both the scatter trees (species.py) and the Blender city
props (tools/art/city_towers.py, through solid.py) grow from the same shapes.
"""
from __future__ import annotations

from .growth import DECIDUOUS, EVERGREEN, Leaves, Level, Shape

OAK_SHAPE = Shape(DECIDUOUS, [
    Level(length=18, radius=1.6, sections=6, segments=7, gnarliness=0.1),
    Level(length=13, radius=0.6, sections=4, segments=5, angle=48, start=0.35, children=6, gnarliness=0.18),
    Level(length=7, radius=0.6, sections=3, segments=3, angle=45, start=0.2, children=4, gnarliness=0.25),
], Leaves(count=3, start=0.3, angle=30, size=13, size_variance=0.2), force=0.01)

FIR_SHAPE = Shape(EVERGREEN, [
    Level(length=46, radius=1.3, sections=8, segments=6, gnarliness=0.03),
    Level(length=19, radius=0.35, sections=1, segments=3, angle=98, start=0.2, children=60, gnarliness=0.06),
], Leaves(count=3, start=0.0, angle=10, size=0.9, size_variance=0.15, relative=True), force=-0.003)

MAPLE_SHAPE = Shape(DECIDUOUS, [
    Level(length=14, radius=1.5, sections=5, segments=7, gnarliness=0.08),
    Level(length=11, radius=0.65, sections=4, segments=5, angle=45, start=0.35, children=6, gnarliness=0.12),
    Level(length=6, radius=0.6, sections=3, segments=3, angle=45, start=0.2, children=3, gnarliness=0.2),
], Leaves(count=3, start=0.25, angle=30, size=14, size_variance=0.15), force=0.01)

# A spruce: taller and slimmer than the fir, its shorter limbs set closer up the trunk.
SPRUCE_SHAPE = Shape(EVERGREEN, [
    Level(length=54, radius=1.2, sections=9, segments=6, gnarliness=0.03),
    Level(length=13, radius=0.3, sections=1, segments=3, angle=100, start=0.12, children=70, gnarliness=0.05),
], Leaves(count=3, start=0.0, angle=10, size=0.9, size_variance=0.15, relative=True), force=-0.003)

DEAD_SHAPE = Shape(DECIDUOUS, [
    Level(length=18, radius=1.4, sections=6, segments=6, gnarliness=0.18),
    Level(length=12, radius=0.55, sections=4, segments=4, angle=45, start=0.35, children=4, gnarliness=0.3),
    Level(length=6, radius=0.55, sections=3, segments=3, angle=40, start=0.25, children=3, gnarliness=0.35),
], None, force=0.004)

RAINFOREST_SHAPE = Shape(DECIDUOUS, [
    Level(length=38, radius=1.7, sections=7, segments=8, gnarliness=0.04),
    Level(length=9, radius=0.55, sections=4, segments=5, angle=82, start=0.85, children=7, gnarliness=0.1),
    Level(length=10, radius=0.6, sections=3, segments=3, angle=70, start=0.1, children=4, gnarliness=0.15),
], Leaves(count=2, start=0.35, angle=10, size=13, size_variance=0.2), force=0.012)
