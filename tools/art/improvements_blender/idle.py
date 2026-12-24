"""What moves, shines, smokes and splashes on each improvement while nothing happens: the scene extras ``anim`` (rules
over a part's triangles) and ``effects`` (puffs, glows and ripples) the game reads (ImprovementRenderer.Motion.cs and
ImprovementRenderer.Effects.cs). run.py adds them to the extras of the model of the same name.

Positions are the finished model's, as the GLB holds it (game axes: y up), after every scale."""
from __future__ import annotations

import math

UP = (0, 1, 0)


def move(part, how, amp=0.0, speed=1.0, axis=UP, **more):
    return {"part": part, "move": how, "amp": amp, "speed": speed, "axis": list(axis), **more}


def light(part, how, color="own", **more):
    return {"part": part, "light": how, "color": color, **more}


def fx(kind, part, at, radius, height=None, **more):
    made = {"kind": kind, "at": list(at), "radius": radius, **more}
    if part:
        made["part"] = part
    if height is not None:
        made["height"] = height
    return made


def smoke(part, at, radius=0.028, height=0.4):
    return fx("smoke", part, at, radius, height)


def halo(part, at, radius, pattern="fire", color="fire", phase=0.0):
    return fx("halo", part, at, radius, pattern=pattern, color=color, phase=phase)


def windows(part, halo_radius=0.05, rgb=(0.013, 0.019, 0.027), tolerance=0.005, **more):
    """A flame behind each pane of the town kit's dark glass."""
    return light(part, "window", "warm", rgb=[*rgb, tolerance], halo=halo_radius, **more)


def chimneys(*tops):
    return [smoke(part, at) for part, at in tops]


# --- settlements ----------------------------------------------------------------------------------------------------------

# The chimney tops, from the house arguments in settlements.py.
COTTAGE = chimneys(("house", (0.131, 0.516, -0.041)))
HAMLET = chimneys(("house_a", (0.225, 0.526, -0.554)), ("house_b", (-0.498, 0.378, 0.498)), ("house_c", (0.642, 0.358, 0.132)))
VILLAGE = chimneys(("house_a", (-0.683, 0.35, 0.224)), ("house_b", (-0.119, 0.346, 0.599)), ("house_c", (0.342, 0.474, 0.459)),
                   ("house_d", (0.693, 0.374, 0.044)))
TOWN = chimneys(("house_a", (0.528, 0.473, -0.171)), ("house_b", (0.588, 0.333, 0.395)), ("house_c", (-0.59, 0.337, 0.297)))
BUCKET = {"box": [-0.02, 0.05, 0.11, 0.06, 0.135, 0.17], "pivot": [0.02, 0.14, 0.14]}

# --- windmills ------------------------------------------------------------------------------------------------------------

MILL_WAY = (math.sin(-0.3), 0, math.cos(-0.3))
SAILS = {"cyl": [0.079, 0.53, 0.376, *MILL_WAY, -0.022, 0.04, 0.52], "pivot": [0.079, 0.53, 0.376]}
TURBINE = (0.09, -0.33)
ROTOR_WAY = (math.sin(0.72), 0, math.cos(0.72))
BLADES = {"cyl": [TURBINE[0], 0.565, TURBINE[1], *ROTOR_WAY, 0.07, 0.2, 0.47]}
NACELLE = {"cyl": [TURBINE[0], 0.0, TURBINE[1], 0, 1, 0, 0.52, 0.66, 0.22]}
YAW = {"amp": 0.45, "speed": 0.045, "pivot": [TURBINE[0], 0.0, TURBINE[1]]}

# --- the pumpjack ---------------------------------------------------------------------------------------------------------

BEARING = [-0.079, 0.615, 0.024]  # the walking beam's, which it nods about
NOD = {"amp": 0.2, "speed": 0.33, "axis": (math.sin(0.52), 0, math.cos(0.52)), "pivot": BEARING}

IDLE = {
    "improvement_improvement_cottage": {
        "anim": [windows("house")],
        "effects": COTTAGE,
    },
    "improvement_improvement_hamlet": {
        "anim": [windows("house_*"), move("well", "sway", amp=0.55, speed=0.5, axis=(0.94, 0, -0.34), **BUCKET)],
        "effects": HAMLET,
    },
    "improvement_improvement_village": {
        "anim": [windows("house_*"), windows("church", 0.035)],
        "effects": VILLAGE,
    },
    "improvement_improvement_town": {
        "anim": [windows("house_*"), windows("church", 0.035)],
        "effects": TOWN,
    },
    "improvement_improvement_farm": {
        "effects": chimneys(("cottage", (-0.461, 0.369, -0.502))),
    },
    "improvement_improvement_plantation": {
        "effects": chimneys(("house", (0.028, 0.502, -0.56)), ("house", (-0.412, 0.502, -0.5))),
    },
    "improvement_improvement_workshop": {
        "anim": [light("smithy", "fire", "fire", kind=[8])],
        "effects": [smoke("smithy", (-0.074, 0.62, 0.085), 0.034), halo("smithy", (-0.04, 0.13, 0.17), 0.14)],
    },
    "improvement_improvement_3factory": {
        "effects": [smoke("chimneys", (0.107, 0.882, 0.064), 0.045, 0.6), smoke("chimneys", (0.107, 0.802, 0.22), 0.045, 0.6)],
    },
    "improvement_improvement_5factory": {
        "anim": [light("hall", "window", "warm", rgb=[0.042, 0.066, 0.092, 0.025], kind=[0], halo=0.09)],
    },
    "improvement_improvement_mine": {
        "effects": [halo("adit", (0.17, 0.08, 0.37), 0.15), fx("dust", "adit", (0.17, 0.04, 0.46), 0.05, 0.16)],
    },
    "improvement_improvement_modern_mine": {
        "anim": [light("floodlights", "window", "white", kind=[8], halo=0.07)],
        "effects": [fx("dust", "drive", (0.166, 0.1, 0.42), 0.06, 0.2)],
    },
    "improvement_improvement_shaft_mine": {
        "anim": [move("pithead", "spin", speed=0.25, axis=(math.sin(0.62), 0, math.cos(0.62)), pivot=[0.657, 0.514, 0.319],
                      cyl=[0.657, 0.514, 0.319, math.sin(0.62), 0, math.cos(0.62), -0.04, 0.04, 0.085])],
        "effects": [smoke("pithead", (0.253, 0.65, 0.411), 0.032)],
    },
    "improvement_improvement_bunker": {
        "anim": [move("bank_radar", "spin", speed=0.11, pivot=[0.216, 0.65, -0.708], cyl=[0.216, 0.0, -0.708, 0, 1, 0, 0.6, 0.9, 0.2])],
    },
    "improvement_improvement_fort": {
        "anim": [move("flag", "wave", amp=0.035, speed=0.9, axis=(0, 0, 1), box=[0.465, 0.5, -0.5, 0.65, 0.7, -0.42],
                      ramp=[1, 0, 0, 0.463, 0.6]),
                 light("gatehouse", "fire", "fire", kind=[8], halo=0.08)],
    },
    "improvement_improvement_exploretemple": {
        "anim": [move("tent", "wave", amp=0.038, speed=1.0, axis=(0.7, 0, 0.7), rgb=[0.6, 0.42, 0.2, 0.07],
                      ramp=[0, -1, 0, -0.12, 0.02])],
    },
    "goody_hut": {
        "anim": [move("bank_fire", "bob", amp=0.022, speed=1.7, kind=[8], ramp=[0, 1, 0, 0.12, 0.26]),
                 light("bank_fire", "fire", "fire", kind=[8])],
        "effects": [halo("bank_fire", (0.08, 0.17, 0.31), 0.22), smoke("bank_fire", (0.08, 0.27, 0.31), 0.04, 0.55)],
    },
    "city_ruins": {
        "anim": [move("contour_green", "wave", amp=0.03, speed=0.55, axis=(0.8, 0, 0.6), ramp=[0, 1, 0, 0.0, 0.07]),
                 move("gate", "wave", amp=0.02, speed=0.5, axis=(0.3, 0, 1), rgb=[0.08, 0.17, 0.03, 0.06], ramp=[0, -1, 0, -0.36, -0.12]),
                 move("temple", "wave", amp=0.02, speed=0.45, axis=(0.3, 0, 1), rgb=[0.08, 0.17, 0.03, 0.06], ramp=[0, -1, 0, -0.3, -0.08])],
    },
    "city_ruins_arcology": {
        "effects": [fx("sparks", "tower_b", (0.362, 0.69, -0.128), 0.07, 0.07),
                    halo("tower_b", (0.362, 0.69, -0.128), 0.08, "fire", "cyan"),
                    fx("sparks", "tower_a", (-0.223, 0.6, -0.248), 0.06, 0.06),
                    halo("tower_a", (-0.223, 0.6, -0.248), 0.07, "fire", "cyan", 0.5),
                    smoke("tower_b", (0.162, 0.05, -0.273), 0.035, 0.45), smoke("tower_c", (-0.1, 0.05, 0.246), 0.03, 0.4),
                    smoke("block_e", (-0.507, 0.05, 0.271), 0.026, 0.3)],
    },
    "improvement_improvement_camp": {
        "anim": [light("bank_fire", "fire", "fire", kind=[8], halo=0.07)],
        "effects": [smoke("bank_fire", (0.55, 0.06, 0.28), 0.022, 0.35)],
    },
    "improvement_improvement_jungle_camp": {
        "anim": [light("bank_fire", "fire", "fire", kind=[8])],
        "effects": [halo("bank_fire", (-0.17, 0.07, 0.29), 0.14), smoke("bank_fire", (-0.17, 0.12, 0.29), 0.024, 0.38)],
    },
    "improvement_improvement_lumbermill": {
        "effects": [fx("sawdust", "mill", (0.08, 0.13, 0.1), 0.09, 0.09)],
    },
    "improvement_improvement_forest_preserve": {
        "anim": [light("tower", "fire", "fire", kind=[8], halo=0.1)],
    },
    "improvement_improvement_hybrid_forest": {
        "anim": [light("laboratory", "fire", "fire", kind=[8], halo=0.08)],
    },
    "improvement_improvement_fishing_boats": {
        "anim": [move("boat", "float", speed=0.34, axis=(0.01, 0.1, 0.05), pivot=[-0.04, 0.03, -0.6]),
                 # The cork floats, then the buoy with its pennant.
                 move("net", "bob", amp=0.014, speed=0.55, rgb=[0.66, 0.62, 0.55, 0.08]),
                 move("net", "bob", amp=0.016, speed=0.45, box=[0.47, -0.1, 0.07, 0.61, 0.3, 0.2], pivot=[0.537, 0.0, 0.131])],
        "effects": [fx("ripple", None, (0.537, 0.0, 0.131), 0.13), fx("ripple", None, (-0.55, 0.0, 0.04), 0.1, phase=0.4)],
    },
    "improvement_improvement_whaling_boats": {
        "anim": [move("ship", "billow", amp=0.028, speed=0.4, axis=(math.cos(-0.1), 0, -math.sin(-0.1)),
                      rgb=[0.86, 0.66, 0.44, 0.2], ramp=[0, -1, 0, -0.47, -0.24]),
                 move("ship", "float", speed=0.27, axis=(0.01, 0.08, 0.035), pivot=[-0.06, 0.04, -0.6]),
                 move("longboat", "float", speed=0.42, axis=(0.01, 0.12, 0.07), pivot=[0.06, 0.0, 0.63])],
    },
    "improvement_improvement_offshore_platform": {
        "anim": [move("topside", "sway", amp=0.6, speed=0.07, pivot=[0.205, 0.45, -0.7],
                      cyl=[0.205, 0.0, -0.7, 0, 1, 0, 0.44, 1.0, 0.25]),
                 move("satellite_*", "billow", amp=0.02, speed=1.6, kind=[8], ramp=[0, 1, 0, 0.36, 0.44]),
                 light("satellite_*", "fire", "fire", kind=[8], halo=0.11)],
    },
    "improvement_improvement_extraction_facility": {
        "anim": [light("drum", "blink", "red", kind=[8], halo=0.07)],
        "effects": [halo("pump_30", (0.625, 0.2, 0.361), 0.06, "blink", "red", 0.25),
                    halo("pump_210", (-0.625, 0.2, -0.361), 0.06, "blink", "red", 0.5),
                    halo("pump_330", (0.625, 0.2, -0.361), 0.06, "blink", "red", 0.75),
                    fx("ripple", None, (0.72, 0.0, 0.0), 0.2), fx("ripple", None, (0.0, 0.0, 0.72), 0.2, phase=0.33),
                    fx("ripple", None, (0.0, 0.0, -0.72), 0.2, phase=0.66)],
    },
    "improvement_improvement_sea_fort": {
        "anim": [light("field", "band", "white", pivot=[0, 0, 0], ramp=[0, 1, 0, 0.084, 0.372]),
                 light("floats", "chase", "cyan", kind=[8], box=[-0.2, 0.0, -0.9, 0.2, 0.2, -0.55], loose=False, halo=0.11),
                 light("floats", "chase", "cyan", kind=[8], box=[0.45, 0.0, 0.2, 0.8, 0.2, 0.55], loose=False, halo=0.11, phase=0.333),
                 light("floats", "chase", "cyan", kind=[8], box=[-0.8, 0.0, 0.2, -0.45, 0.2, 0.55], loose=False, halo=0.11, phase=0.666)],
        "effects": [fx("ripple", None, (0.0, 0.0, -0.72), 0.23), fx("ripple", None, (0.62, 0.0, 0.36), 0.23, phase=0.33),
                    fx("ripple", None, (-0.62, 0.0, 0.36), 0.23, phase=0.66)],
    },
    "improvement_improvement_submerged_town": {
        "anim": [light("dome_*", "window", "cyan", kind=[8], box=[-2, -1, -2, 2, 0.1, 2], halo=0.09),
                 light("dome_*", "blink", "cyan", kind=[8], box=[-2, 0.12, -2, 2, 1, 2], halo=0.16),
                 light("dock", "window", "cyan", kind=[8], halo=0.07)],
    },
    "improvement_improvement_watermill": {
        "anim": [move("nodecal_wheel", "spin", speed=0.11, axis=(1, 0, 0), pivot=[0.054, 0.158, 0.0],
                      cyl=[0.0, 0.158, 0.0, 1, 0, 0, -0.01, 0.1, 0.22])],
        "effects": [smoke("mill", (-0.182, 0.55, -0.124), 0.03),
                    fx("splash", "nodecal_wheel", (0.054, 0.01, 0.11), 0.07, 0.09),
                    fx("foam", None, (0.054, 0.0, 0.0), 0.2)],
    },
    "improvement_improvement_windmill": {
        "anim": [move("mill", "gust", speed=0.12, axis=MILL_WAY, **SAILS)],
    },
    "improvement_improvement_desertwindmill": {
        # The rotor turns in the nacelle, which carries it as it yaws.
        "anim": [move("turbine", "spin", speed=0.3, axis=ROTOR_WAY, pivot=[TURBINE[0], 0.565, TURBINE[1]], **BLADES),
                 move("turbine", "sway", **YAW, **BLADES), move("turbine", "sway", **YAW, **NACELLE)],
        "effects": [halo("turbine", (TURBINE[0], 0.64, TURBINE[1]), 0.07, "blink", "red")],
    },
    "improvement_improvement_windtrap": {
        "anim": [light("wind_sail", "pulse", "cyan", rgb=[0.03, 0.38, 0.55, 0.25], kind=[8], pivot=[0, 0, 0]),
                 light("tank", "pulse", "cyan", kind=[8], phase=0.5, halo=0.08)],
    },
    "improvement_improvement_climate_farm": {
        "anim": [light("tunnel", "pulse", "violet", kind=[8], pivot=[0.12, 0.1, 0.2])],
        "effects": [halo("tunnel", (-0.2, 0.3, 0.4), 0.17, "pulse", "violet"), halo("tunnel", (0.125, 0.32, 0.2), 0.17, "pulse", "violet"),
                    halo("tunnel", (0.42, 0.3, 0.0), 0.17, "pulse", "violet"), fx("mist", "plant_room", (0.334, 0.17, 0.49), 0.035, 0.2)],
    },
    "improvement_improvement_well": {
        "anim": [move("pumpjack", "sway", box=[-0.46, 0.41, 0.08, -0.2, 0.9, 0.28], **NOD),
                 # The carrier bar and the polished rod go straight up and down with the horsehead over them.
                 move("pumpjack", "bob", amp=0.062, speed=NOD["speed"], axis=(0, -1, 0), pivot=BEARING,
                      box=[-0.46, 0.0, 0.14, -0.33, 0.41, 0.28]),
                 move("pumpjack", "sway", box=[-0.04, 0.55, -0.06, 0.03, 0.66, 0.02], **NOD)],
        "effects": [fx("exhaust", "pumpjack", (0.335, 0.2, -0.246), 0.022, 0.16)],
    },
}


def extras(name, given):
    """The model's scene extras with its idle rules and effects added to those it already asks for."""
    idle = IDLE.get(name, {})
    merged = dict(given)
    for key, listed in idle.items():
        merged[key] = [*given.get(key, []), *listed]
    return merged
