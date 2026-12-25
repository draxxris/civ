"""Tribal village (goody hut, tribal_village.py), city ruins (city_ruins.py) and the dig site (dig_site.py)."""
from __future__ import annotations

from . import city_ruins, dig_site
from . import kit_town as KIT
from .tribal_village import tribal_village

MODELS = {
    "goody_hut": (tribal_village, "tile", {"lean": 0.0}),
    "city_ruins": (city_ruins.city_ruins, "tile", {"lean": 0}),
    "city_ruins_arcology": (city_ruins.city_ruins_arcology, "tile", {"lean": 0}),
    "improvement_improvement_exploretemple": (dig_site.dig_site, "tile", dig_site.EXTRAS),
}
