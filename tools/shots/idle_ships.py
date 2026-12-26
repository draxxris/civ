#!/usr/bin/env python3
"""Record one clip per ship of its idle animations, <key>-close.mp4 and <key>-game.mp4, each showing only that ship lying
on open coast: foam round the hull and whatever its model gives it to do.

The game picks gestures at random, seeded by the unit's id, so the same scene always plays the same. A clip's length is
the time by which every gesture of the ship has played, found by replaying IdleScheduler's choices here; the clip's
log lines list when each starts. Keep GESTURES and `schedule` in step with src/Ariel.Godot/Idle."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FPS = 30
TILE = (40, 24)
# A new standard world's two starting units are numbered before the scenario's, so its first unit gets this id. Units
# parked far out of view ahead of the ship give it a later one, whose seed plays all its gestures sooner.
FIRST_ID, LAST_ID = 3, 40
# Per view: the window, the camera and the middle part of the frame a clip keeps.
VIEWS = {"close": ("1280x720", 34, None, "960:720"), "game": ("1280x720", 62, 10, "640:480")}
BOW, STERN = 60, 115  # camera yaws: off the bow, or off the quarter where a stern lantern shows

GUNS = ["train", "raise", "together"]
# Unit id: the camera's yaw and the ship's gestures, in the order ShipRig.AddIdleGestures adds them.
GESTURES = {
    "workboat": (STERN, []),
    "danish_workboat": (STERN, []),
    "trireme": (BOW, ["oars"]),
    "missile_cruiser": (BOW, ["train", "raise", "lamp"]),
    "galley": (STERN, ["oars"]),
    "wargalley": (STERN, ["ballista", "oars"]),
    "galleass": (STERN, ["oars"]),
    "galleas": (STERN, ["oars"]),
    "drekar": (STERN, ["oars"]),
    "cog": (STERN, []),
    "caravel": (STERN, []),
    "portugal_carrack": (STERN, []),
    "galleon": (STERN, []),
    "netherlands_oostindievaarder": (STERN, []),
    "privateer": (STERN, []),
    "frigate": (STERN, []),
    "ship_of_the_line": (STERN, []),
    "transport": (BOW, ["lamp"]),
    "ww1_destroyer": (BOW, GUNS + ["lamp"]),
    "ww2_battleship": (BOW, GUNS + ["lamp"]),
    "cruiser": (BOW, GUNS + ["lamp"]),
    "battleship": (BOW, GUNS + ["lamp"]),
    "destroyer": (BOW, ["train", "raise", "hatch", "ciws", "lamp"]),
    "stealth_destroyer": (BOW, GUNS + ["hatch", "ciws", "lamp"]),
    "littoral_combat_ship": (BOW, ["train", "raise", "ciws", "lamp"]),
    "carrier": (BOW, ["elevator", "lamp"]),
    "nuclear_carrier": (BOW, ["elevator", "ciws", "lamp"]),
    "fusion_carrier": (BOW, ["elevator", "ciws"]),
    "fusion_cruiser": (BOW, ["train", "raise", "hatch"]),
    "submarine": (BOW, ["train", "raise", "dive"]),
    "nuclear_submarine": (BOW, ["hatch", "dive"]),
    "fusion_submarine": (BOW, ["hatch", "dive"]),
}
TURRETS = {"missile_cruiser": 1, "ww1_destroyer": 2, "ww2_battleship": 3, "cruiser": 2, "battleship": 3, "destroyer": 1,
           "stealth_destroyer": 2, "littoral_combat_ship": 1, "fusion_cruiser": 1, "submarine": 1}
HATCHES = {"destroyer": 2, "stealth_destroyer": 2, "fusion_cruiser": 4, "nuclear_submarine": 4, "fusion_submarine": 4}
CIWS = {"destroyer": 1, "stealth_destroyer": 1, "littoral_combat_ship": 1, "nuclear_carrier": 2, "fusion_carrier": 1}
BALLISTAS = {"wargalley": 2}
WEIGHTS = {"ballista": 0.8, "train": 1.0, "raise": 0.7, "together": 0.35, "hatch": 0.8, "ciws": 0.9, "lamp": 0.8}
LAMP_UNITS = [27, 28, 25]


class DotNetRandom:
    """System.Random with a seed."""
    BIG = 2147483647

    def __init__(self, seed):
        self.table = [0] * 56
        mj = 161803398 - abs(seed)
        self.table[55], mk, at = mj, 1, 0
        for _ in range(1, 55):
            at = (at + 21) % 55
            self.table[at] = mk
            mk = mj - mk
            if mk < 0:
                mk += self.BIG
            mj = self.table[at]
        for _ in range(4):
            for i in range(1, 56):
                value = (self.table[i] - self.table[1 + (i + 30) % 55] + 2**31) % 2**32 - 2**31
                self.table[i] = value + self.BIG if value < 0 else value
        self.i, self.p = 0, 21

    def sample(self):
        self.i = self.i + 1 if self.i < 55 else 1
        self.p = self.p + 1 if self.p < 55 else 1
        value = self.table[self.i] - self.table[self.p]
        if value == self.BIG:
            value -= 1
        if value < 0:
            value += self.BIG
        self.table[self.i] = value
        return value * (1.0 / self.BIG)

    def next(self, count):
        return int(self.sample() * count)

    def span(self, least, most):
        return least + (most - least) * self.sample()


def play(ship, gesture, random):
    """Make the draws a gesture's Start makes; returns the seconds it lasts."""
    if gesture in GUNS:
        random.next(2)
        random.span(1.2, 1.75)
        count = TURRETS[ship]
        sure = random.next(count)
        for i in range(count):
            random.sample()
            if gesture != "together" and i != sure and random.sample() < 0.25:
                continue
            if gesture == "train":
                random.next(2)
                random.span(0.55, 1)
        return 4 + random.span(1.5, 3)
    if gesture == "hatch":
        count = HATCHES[ship]
        random.next(count)
        random.next(count - 1)
        random.next(2)
        return 1.6 + random.span(1.6, 3)
    if gesture == "dive":
        return 3.8 + random.span(2.5, 4)
    if gesture == "elevator":
        return 3.6 + random.span(1.2, 3)
    if gesture == "ciws":
        random.next(CIWS[ship])
        random.next(2)
        bearing = 0.7 + random.sample() * 0.9
        return max(bearing / 8, 0.25) + 1.2 + 0.5 + bearing / 8
    if gesture == "ballista":
        ends = []
        for _ in range(BALLISTAS[ship]):
            delay = random.span(0, 1.5)
            random.sample()
            random.next(2)
            ends.append(delay + 4.4 + random.span(0.8, 3))
        return max(ends)
    if gesture == "lamp":
        return LAMP_UNITS[random.next(3)] * 0.13
    return 1.6 * (2 + random.next(2) + 0 * random.next(3))


def schedule(ship, unit):
    """(start, end, gesture) in seconds of the clip, until each of the ship's gestures has played."""
    names = GESTURES[ship][1]
    if not names:
        return []
    random = DotNetRandom(unit * 7919 + 17)
    clock, last, played = random.span(0.4, 5), None, []
    # A lone gesture is shown twice.
    while set(names) - {name.split()[0] for _, _, name in played} or len(played) < 2:
        if len(names) == 1:
            pick = names[0]
        else:
            roll = random.sample() * sum(WEIGHTS.get(n, 1.0) for n in names if n != last)
            for name in names:
                if name == last:
                    continue
                pick = name
                roll -= WEIGHTS.get(name, 1.0)
                if roll < 0:
                    break
        if pick == "oars":  # OarGesture draws its length, then its side.
            length = 1.6 * (2 + random.next(2))
            pick = f"oars {('starboard', 'both', 'port')[random.next(3)]}"
        else:
            length = play(ship, pick, random)
        last = pick.split()[0]
        played.append((clock, clock + length, pick))
        rest = (2.5, 6) if pick in GUNS else (3.5, 9)
        clock += length + random.span(*rest)
    return played


def unit_id(ship):
    """The id whose seed gets through the ship's gestures soonest, the first of them starting late enough (the scheduler
    starts with the ship, a moment before the clip does) to be seen from its beginning. The camera sees the port side, so
    a stroke of the starboard oars alone would be hidden."""
    if not GESTURES[ship][1]:
        return FIRST_ID
    found = [(unit, schedule(ship, unit)) for unit in range(FIRST_ID, LAST_ID + 1)]
    return min((played[-1][1], unit) for unit, played in found if played[0][0] >= 2.5 and not any("starboard" in name for _, _, name in played))[1]


def seconds_for(ship):
    played = schedule(ship, unit_id(ship))
    return max(12, int(played[-1][1] + 2.5)) if played else 12


def distance_for(ship, view):
    """The camera's distance: in the close view, by the ship's size."""
    if view != "close":
        return VIEWS[view][2]
    units = json.loads((ROOT / "src/Ariel.Rules/Military/data/unit.json").read_text())
    size = next(u.get("modelSize", 100) for u in units if u["id"] == f"military:{ship}")
    # Masted ships stand tall above the water the camera looks at; steel hulls lie low.
    reach, least = (3.9, 2.3) if GESTURES[ship][0] == STERN else (2.7, 2.15)
    return round(max(least, reach * size / 170), 2)


def record(ship, view, out, seconds=None, distance=None, yaw=None, owner=0):
    size, pitch, _, crop = VIEWS[view]
    raw = out / "raw"
    seconds = seconds or seconds_for(ship)
    spec = {"fill": {"terrain": "world:coast", "kind": "Flat", "owner": None}, "clearUnits": True,
            "units": [{"at": [2 + i % 20, 3 + i // 20], "type": "military:workboat", "owner": 0}
                      for i in range(unit_id(ship) - FIRST_ID)]
                     + [{"at": list(TILE), "type": f"military:{ship}", "owner": owner}],
            "anim": {"seconds": seconds, "events": []}}
    path = raw / f"ship_{ship}.json"
    path.write_text(json.dumps(spec, indent=1))
    movie = raw / f"ship_{ship}-{view}.avi"
    subprocess.run([str(ROOT / "tools/cool-wait.sh")], check=True)
    env = os.environ | {"ARIEL_MOVIE": str(movie), "ARIEL_FIXED_FPS": str(FPS), "MISE_ORIGINAL_CWD": str(ROOT)}
    command = [str(ROOT / "tools/shots/shot.sh"), "--stage", "map", "--world", "standard", "--opponents", str(owner),
               "--scenario", str(path), "--anim", str(path), "--reveal", "--size", size,
               "--focus-tile", ",".join(map(str, TILE)), "--pitch", str(pitch),
               "--yaw", str(GESTURES[ship][0] if yaw is None else yaw),
               "--distance", str(distance or distance_for(ship, view))]
    run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=1800)
    log = run.stdout + run.stderr
    (raw / f"ship_{ship}-{view}.log").write_text(log)
    start = re.search(r"anim: clip starts at frame (\d+)", log)
    if run.returncode != 0 or not start or "Unhandled exception" in log or "SCRIPT ERROR" in log:
        print(f"shot:idle-ships: {ship} ({view}) failed with exit {run.returncode}:\n{log[-4000:]}", file=sys.stderr)
        return False
    target = out / f"ship_{ship}-{view}.mp4"
    part = raw / f"ship_{ship}-{view}.part.mp4"  # moved into place whole: the review page may be reading
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{int(start[1]) / FPS:.3f}", "-i", str(movie),
                    "-t", str(seconds), "-an", "-vf", f"crop={crop}", "-c:v", "libx264", "-preset", "medium", "-crf", "24",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(part)], check=True)
    part.replace(target)
    movie.unlink()
    plan = ", ".join(f"{name} {begin:.1f}-{end:.1f}" for begin, end, name in schedule(ship, unit_id(ship)))
    print(f"{target} {seconds}s start-frame {start[1]} [{plan}]", flush=True)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ships", nargs="*", help="unit ids without the module, e.g. galley (default: all)")
    parser.add_argument("--view", choices=VIEWS, action="append")
    parser.add_argument("--out", type=Path, default=Path("/var/tmp/ariel/shots/ship-idle-assets"))
    # To compare ships with one another, give them all the same framing and length.
    parser.add_argument("--seconds", type=int, help="length of every clip (default: until each gesture has played)")
    parser.add_argument("--distance", type=float, help="camera distance, in both views (default: by view and ship)")
    parser.add_argument("--yaw", type=int, help="camera yaw (default: by ship)")
    parser.add_argument("--owner", type=int, default=0, help="player whose colour the ship wears (0 yellow, 2 blue)")
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "raw").mkdir(parents=True, exist_ok=True)
    if unknown := set(args.ships) - set(GESTURES):
        sys.exit(f"shot:idle-ships: unknown {', '.join(sorted(unknown))}")
    failed = [f"{ship} ({view})" for ship in args.ships or GESTURES for view in args.view or VIEWS
              if not record(ship, view, out, args.seconds, args.distance, args.yaw, args.owner)]
    if failed:
        sys.exit(f"shot:idle-ships: failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
