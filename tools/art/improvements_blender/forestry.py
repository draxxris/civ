"""Camps, woodcutters, lumber mills, forest preserves and hybrid forests. The hunting camp is in hunting_camp.py, the woodcutter and the
lumber mill in lumber.py, and the jungle camp, the forest preserve and the hybrid forest in wilds.py.

These stand among the tile's trees (clear "centre"), so each keeps to the middle of the tile and says in the scene extra
clearDisc which disc is kept clear of trees and rocks. The camp lies to one side, away from the corner its tile's resource
stands in. "lean": 0 leaves out the faces nobody sees.
"""
from __future__ import annotations

from . import kit_farm as KIT, lumber, wilds
from .hunting_camp import footprint as camp_footprint, hunting_camp

# Drawn this much larger than modelled, to read among the tile's trees from the strategy camera.
SCALE = lumber.GROUP_SCALE

# The camp keeps scatter props off its lodge and fire, which lie to one side of the tile's centre.
CAMP_CLEAR = [round(v * SCALE, 3) for v in camp_footprint()]
# How much smaller than modelled the lumbermill is drawn, to keep to the size limits (docs/MAP-MODELS.md). The disc it
# clears keeps its full size: in a smaller one, trees stand right before the mill and hide it.
LUMBERMILL = 0.77
MODELS = {
    "improvement_improvement_camp": (hunting_camp, "centre", {"faceDownhill": True, "clearDisc": CAMP_CLEAR}),
    "improvement_improvement_jungle_camp": (wilds.jungle_camp, "centre", {"clearDisc": wilds.CLEAR["jungle_camp"], "lean": 0}),
    "improvement_improvement_woodcutter": (lumber.woodcutter, "centre", {"clearDisc": lumber.CLEAR["woodcutter"], "lean": 0}),
    "improvement_improvement_lumbermill": (lumber.lumbermill, "centre", {"clearDisc": lumber.CLEAR["lumbermill"], "lean": 0, "scale": LUMBERMILL}),
    "improvement_improvement_forest_preserve": (wilds.forest_preserve, "centre", {"clearDisc": wilds.CLEAR["forest_preserve"], "lean": 0}),
    "improvement_improvement_hybrid_forest": (wilds.hybrid_forest, "centre", {"clearDisc": wilds.CLEAR["hybrid_forest"], "lean": 0, "apart": {"nodecal_glass": False}}),
}
