#!/usr/bin/env python3
"""Record the clips in tools/shots/anim/: each file is a debug scene (--scenario) with an `anim` script (--anim) and the
tile the camera looks at. The game is run once per view on shot.sh's private display with Godot's movie maker at a fixed
frame rate, so a clip comes out the same however slowly the machine renders; ffmpeg cuts off the start-up frames."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIPS = ROOT / "tools/shots/anim"
FPS = 30
VIEWS = {"close": {"pitch": 30, "yaw": 35, "distance": 3.6}, "game": {"pitch": 62, "yaw": 0, "distance": 13}}


def record(name: str, view: str, out: Path) -> Path:
    spec = CLIPS / f"{name}.json"
    clip = json.loads(spec.read_text())
    camera = VIEWS[view] | clip.get("views", {}).get(view, {})
    movie = out / "raw" / f"{name}-{view}.avi"
    target = out / f"{name}-{view}.mp4"
    subprocess.run([str(ROOT / "tools/cool-wait.sh")], check=True)  # before each view: a batch runs for long
    env = os.environ | {"ARIEL_MOVIE": str(movie), "ARIEL_FIXED_FPS": str(FPS), "MISE_ORIGINAL_CWD": str(ROOT)}
    command = [str(ROOT / "tools/shots/shot.sh"), "--stage", "map", "--world", "standard", "--opponents", str(clip.get("opponents", 1)),
               "--scenario", str(spec), "--anim", str(spec), "--reveal", "--size", "1280x720",
               "--focus-tile", ",".join(map(str, camera.get("focus", clip["focus"]))),
               "--pitch", str(camera["pitch"]), "--yaw", str(camera["yaw"]), "--distance", str(camera["distance"])]
    run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    log = run.stdout + run.stderr
    (out / "raw" / f"{name}-{view}.log").write_text(log)
    start = re.search(r"anim: clip starts at frame (\d+)", log)
    if run.returncode != 0 or not start or "Unhandled exception" in log or "SCRIPT ERROR" in log:
        sys.exit(f"shot:anim: {name} ({view}) failed with exit {run.returncode}:\n{log[-4000:]}")
    seconds = clip["anim"]["seconds"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{int(start[1]) / FPS:.3f}", "-i", str(movie),
                    "-t", str(seconds), "-an", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(target)], check=True)
    movie.unlink()
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="clip names (default: all)")
    parser.add_argument("--view", choices=VIEWS, action="append")
    parser.add_argument("--out", type=Path, default=Path("/var/tmp/ariel/shots/anim"))
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "raw").mkdir(parents=True, exist_ok=True)
    for name in args.names or sorted(path.stem for path in CLIPS.glob("*.json")):
        for view in args.view or VIEWS:
            print(record(name, view, out), flush=True)


if __name__ == "__main__":
    main()
