#!/usr/bin/env python3
"""Record one clip per improvement and resource of its idle animation, <key>-close.mp4 and <key>-game.mp4, each showing
only that asset. Starting the game costs far more than recording, so a run lays several assets far apart on one map and
moves the camera from one to the next (the `look` events of DebugAnimation); ffmpeg cuts the movie into the clips and
crops each to the middle, where its asset stands."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FPS = 30
SETTLE = 0.5  # seconds after the camera moves that are cut off
SPACING, ACROSS, GROUP = 5, 3, 9  # tiles between assets, assets in a row, assets in a run
SECONDS = 10  # a clip's length unless the asset is slower
# Per view: the window, the camera and the middle part of the frame a clip keeps.
VIEWS = {"close": ("1280x720", 38, 2.7, "960:720"), "game": ("1920x1080", 62, 10, "640:480")}


def improvement(name, **more):
    return {"improvement": f"world:improvement_improvement_{name}"} | more


def assets():
    """Every asset by its review key: the ground round it, the tile itself, and its clip's length."""
    found = {}

    def add(key, tile, ground="grass", seconds=SECONDS):
        found[key] = (ground, tile, seconds)

    for name in ("bunker", "camp", "climate_farm", "cottage", "exploretemple", "farm", "forest_preserve", "hamlet",
                 "hybrid_forest", "5factory", "3factory", "jungle_camp", "plantation", "town", "village", "well", "windmill",
                 "windtrap", "workshop", "geothermal_borehole"):
        add(f"improvement_improvement_{name}", improvement(name))
    for name in ("mine", "modern_mine", "shaft_mine", "fort"):
        add(f"improvement_improvement_{name}", improvement(name, kind="Hills"), "plains")
    add("improvement_improvement_lumbermill", improvement("lumbermill", feature="forest"))
    add("improvement_improvement_desertwindmill", improvement("desertwindmill"), "desert", 16)
    for name in ("fishing_boats", "whaling_boats", "offshore_platform", "extraction_facility",
                 "sea_fort"):
        add(f"improvement_improvement_{name}", improvement(name), "coast", 16)
    for bonus in ("oil", "methane"):
        add(f"improvement_improvement_extraction_facility__{bonus}", improvement("extraction_facility", bonus=bonus), "coast", 16)
    # Two models on one tile: the resource moved aside by the boats that work it.
    add("improvement_improvement_fishing_boats__fish", improvement("fishing_boats", bonus="fish"), "coast", 16)
    add("improvement_improvement_submerged_town", improvement("submerged_town"), "coast", 16)
    add("improvement_improvement_future_bunker", improvement("future_bunker", owner=0), seconds=30)
    for name in ("city_ruins", "city_ruins_arcology", "goody_hut"):
        add(name, {"improvement": f"world:{name}"})
    for bonus in ("ancienttemple", "bauxite", "coal", "copper", "cow", "deer", "gems", "gold", "horse", "iron", "ivory",
                  "lead", "marble", "obsidian", "pig", "sheep", "silver", "uranium", "oil"):
        add(bonus, {"bonus": bonus})
    add("rubber", {"bonus": "rubber"}, seconds=34)  # a drip's whole cycle
    add("thermal_vent", {"bonus": "thermal_vent"}, seconds=15)
    for bonus in ("fossils", "salt"):
        add(bonus, {"bonus": bonus}, "desert")
    for bonus in ("clam", "crab", "fish", "methane", "pearls", "shrimp", "whale"):
        add(bonus, {"bonus": bonus}, "coast")
    add("oil__sea", {"bonus": "oil"}, "coast")
    return found


def scene(keys, found, cap):
    """The scenario and animation script of one run, and where each clip lies in it: (key, start, seconds)."""
    tiles, events, cuts, clock = [], [], [], 0.0
    for index, key in enumerate(keys):
        ground, tile, seconds = found[key]
        seconds = min(seconds, cap)
        col, row = 10 + SPACING * (index % ACROSS), 10 + SPACING * (index // ACROSS)
        if ground != "grass":
            tiles.append({"rect": [col - 2, row - 2, col + 2, row + 2], "terrain": f"world:{ground}"})
        tiles.append({"at": [col, row]} | tile)
        events.append({"at": clock, "look": [[col, row]]})
        cuts.append((key, clock + SETTLE, seconds))
        clock += SETTLE + seconds
    spec = {"fill": {"terrain": "world:grass", "kind": "Flat", "owner": None}, "clearUnits": True, "revealResources": True,
            "tiles": tiles, "anim": {"seconds": clock + 0.2, "events": events}}
    return spec, cuts


def record(number, keys, found, view, out, fps, cap):
    size, pitch, distance, crop = VIEWS[view]
    raw = out / "raw"
    spec, cuts = scene(keys, found, cap)
    path = raw / f"run{number}.json"
    path.write_text(json.dumps(spec, indent=1))
    movie = raw / f"run{number}-{view}.avi"
    subprocess.run([str(ROOT / "tools/cool-wait.sh")], check=True)
    env = os.environ | {"ARIEL_MOVIE": str(movie), "ARIEL_FIXED_FPS": str(fps), "MISE_ORIGINAL_CWD": str(ROOT)}
    command = [str(ROOT / "tools/shots/shot.sh"), "--stage", "map", "--world", "standard", "--opponents", "0",
               "--scenario", str(path), "--anim", str(path), "--reveal", "--size", size,
               "--focus-tile", "10,10", "--pitch", str(pitch), "--yaw", "0", "--distance", str(distance)]
    run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=1800)
    log = run.stdout + run.stderr
    (raw / f"run{number}-{view}.log").write_text(log)
    start = re.search(r"anim: clip starts at frame (\d+)", log)
    if run.returncode != 0 or not start or "Unhandled exception" in log or "SCRIPT ERROR" in log:
        sys.exit(f"shot:idle-assets: run {number} ({view}) failed with exit {run.returncode}:\n{log[-4000:]}")
    for key, begin, seconds in cuts:
        target = out / f"{key}-{view}.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{int(start[1]) / fps + begin:.3f}", "-i", str(movie),
                        "-t", str(seconds), "-an", "-vf", f"crop={crop}", "-c:v", "libx264", "-preset", "medium", "-crf", "27",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)], check=True)
        print(target, flush=True)
    movie.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", nargs="*", help="review keys (default: all)")
    parser.add_argument("--view", choices=VIEWS, action="append")
    parser.add_argument("--out", type=Path, default=Path("/var/tmp/ariel/shots/tile-idle-assets"))
    parser.add_argument("--fps", type=int, default=FPS, help="frames a second (fewer records faster without a GPU)")
    parser.add_argument("--seconds", type=float, default=float("inf"), help="record no asset for longer than this")
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "raw").mkdir(parents=True, exist_ok=True)
    found = assets()
    if unknown := set(args.keys) - set(found):
        sys.exit(f"shot:idle-assets: unknown {', '.join(sorted(unknown))}")
    keys = args.keys or list(found)
    for view in args.view or VIEWS:
        for number, first in enumerate(range(0, len(keys), GROUP)):
            record(number, keys[first:first + GROUP], found, view, out, args.fps, args.seconds)


if __name__ == "__main__":
    main()
