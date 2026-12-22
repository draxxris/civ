"""Animal resources: one wild animal to a tile, sculpted as one body (sculpt.py), its muscles, markings
and brushwork baked into the texture and normal map of a simple smooth mesh (hide.py).

- cow: a black-and-white cow standing, her head up;
- deer: a red stag with branching antlers;
- fur: a red fox, its brush held out behind;
- horse: a chestnut mare with a cream mane and tail, a blaze and socks;
- ivory: a bull elephant with long tusks, walking;
- pig: a pink pig with a curly tail;
- sheep: a white fleece on black legs, with a black face.

An animal is built facing +X with its feet on y = 0, in units of its own height at the withers, then sized and turned
toward the camera (footing.py). Its part is a "beast": the renderer stands it on its four feet (the scene extra "footing"),
so its legs reach the ground on a slope and its back stays straight over a hilltop. The scene extra "reach" is the reach
the map fits it by where room is tight (BonusSpot.Scale).
"""
from . import cow, deer, elephant, fox, horse, pig, sheep

_BEASTS = {"cow": cow, "deer": deer, "fur": fox, "horse": horse, "ivory": elephant, "pig": pig, "sheep": sheep}
MODELS = {name: beast.build for name, beast in _BEASTS.items()}
FOOTINGS = {name: beast.STANDS.extras() for name, beast in _BEASTS.items()}
REACHES = {name: beast.STANDS.room for name, beast in _BEASTS.items()}
