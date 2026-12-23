"""Mines and quarries: the ancient mine and the modern mine (digs.py), the shaft mine (pithead.py) and the quarry (quarry.py)."""
from __future__ import annotations

from . import carts
from . import kit_town as KIT
from .digs import mine, modern_mine
from .pithead import shaft_mine
from .quarry import beside, quarry

# The feet of what is dug into a slope may lie bare, so they are baked as if at the surface.
OCCLUSION = {**KIT.OCCLUSION, "buried": "foot"}


def dug_in(half, height):
    """Extras of a model dug into a slope: it faces downhill, and the hill swallows its bank but for what frames an opening half wide each
    way and height high (world units)."""
    return {"faceDownhill": True, "dugIn": {"parts": "bank", "halfWidth": round(half, 3), "height": round(height, 3)}}


MODERN = 0.95  # how much smaller than modelled the modern mine is drawn, to keep to the size limits (docs/MAP-MODELS.md)
MODELS = {
    "improvement_improvement_mine": (mine, "tile", {**dug_in(0.2, 0.31), **carts.extras(carts.ANCIENT)}),
    "improvement_improvement_quarry": (quarry, "tile", {"faceDownhill": True, "beside": beside(), "scale": 0.92}),
    "improvement_improvement_shaft_mine": (shaft_mine, "tile", {"faceDownhill": True, **carts.extras(carts.MODERN)}),
    "improvement_improvement_modern_mine": (modern_mine, "tile", {**dug_in(0.22 * MODERN, 0.32 * MODERN), **carts.extras(carts.MODERN), "scale": MODERN}),
}
