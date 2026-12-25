"""Guided missile: a slim cruise missile with a cream nose cone, straight blue wings and a boxed intake."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_cruise import *  # noqa: E402,F403
from kit_air import plate_up  # noqa: E402
from panel_plates import matched  # noqa: E402

ship = Ship()
plate_up(ship, matched("guided_missile", (1.05, 0.4, 1.62)))  # the built model's extents
airframe(ship)
section(ship, .63, .665, R, R * .99, "white", 1)
curved(ship, [(.665, R * .99), (.71, R * .90), (.755, R * .70), (.795, R * .45), (.815, R * .24), (.824, .001)],
       "cream", 4)
rivets(ship, .668, R * .98, 14)
write(ship, "guided_missile")
