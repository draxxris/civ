#!/usr/bin/env python3
"""Time Godot client launches: wall time from process start to marker lines in its output.

    mise run benchmark:launch -- [--runs N] [--cold] [--out DIR] [--compare PROJECT] [--timeout S] -- <client switches>

With --compare PROJECT, runs alternate between this tree and that built copy, under the same load.

Each run starts the client under a private Xvfb display (picked with -displayfd, so concurrent runs never collide),
stamps every output line with the milliseconds since launch, and keeps the log as DIR/run-N.log. The summary gives the
median and range of each marker over the runs, plus the load average before each run, since other processes on the
machine move these numbers.

--timeout S (default 600) kills a client that has not exited after S seconds; the run is reported as a timeout and
the task fails, rather than waiting forever.

--fail-on REGEX (repeatable) fails a run whose output matches, even when it exits 0: `check:exit` uses it for the
engine's `Leaked unsafe reference` errors, the warning sign of the crash at exit (docs/OPTIMIZE.md, Pass S13).

Markers: `loaded` (catalog frozen), `world` (world generated), `view` (in-game screen built), `refresh` (first map
refresh done), `shot` (capture written), `exit` (process gone).

--cold gives every run a fresh, empty Godot user-data directory (XDG_DATA_HOME under DIR), so the painted skin
textures, the shader cache, the mod profile and the preferences start empty; warm runs share one private directory
that an untimed warm-up launch of each build fills first (a failed warm-up exit still fails the task). Neither touches the user's own Godot data. Pass --shared-data to use the user's own directory instead.
"""
import argparse
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time

MARKERS = [
    ("loaded", re.compile(r"^Loaded \d+ mods")),
    ("world", re.compile(r"\[startup\] world normalize starts|^world ready")),
    ("view", re.compile(r"^ui update: ")),
    ("refresh", re.compile(r"^map refresh: ")),
    ("shot", re.compile(r"^screenshot .*: (0|Ok)$")),
]
NAMES = [name for name, _ in MARKERS] + ["exit"]


def start_xvfb():
    read, write = os.pipe()
    proc = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", "1600x900x24", "-nolisten", "tcp"],
                            pass_fds=(write,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(write)
    number = b""
    deadline = time.monotonic() + 10
    while not number.endswith(b"\n") and time.monotonic() < deadline:
        chunk = os.read(read, 16)
        if not chunk:
            break
        number += chunk
    os.close(read)
    if not number.strip():
        proc.kill()
        sys.exit("launch-time: Xvfb did not start")
    return proc, ":" + number.decode().strip()


def run_once(project, client_args, env, log_path, timeout, fail_on=()):
    marks = {}
    matched = None
    start = time.monotonic()
    proc = subprocess.Popen(["godot-mono", "--path", project, "--", *client_args], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    # A client that never exits would block the loop below forever, so a timer kills it; the run then reports the
    # timeout instead of an exit code.
    timer = threading.Timer(timeout, proc.kill) if timeout > 0 else None
    if timer:
        timer.start()
    with open(log_path, "w") as log:
        for line in proc.stdout:
            ms = (time.monotonic() - start) * 1000
            log.write(f"{ms:9.1f} {line}")
            log.flush()
            text = line.rstrip("\n")
            for name, pattern in MARKERS:
                if name not in marks and pattern.search(text):
                    marks[name] = ms
            if matched is None:
                matched = next((pattern.pattern for pattern in fail_on if pattern.search(text)), None)
    code = proc.wait()
    timed_out = timer is not None and not timer.is_alive() and code < 0
    if timer:
        timer.cancel()
    marks["exit"] = (time.monotonic() - start) * 1000
    if timed_out:
        return "timeout", marks
    if code == 0 and matched is not None:
        return f"0 but printed /{matched}/", marks
    return code, marks


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--cold", action="store_true", help="a fresh, empty user-data directory for every run")
    parser.add_argument("--shared-data", action="store_true", help="use the user's own Godot user-data directory")
    parser.add_argument("--out", default="/var/tmp/ariel/launch-time")
    parser.add_argument("--pause", type=float, default=2.0, help="seconds between runs")
    parser.add_argument("--timeout", type=float, default=600.0,
                        help="seconds before a run that has not exited is killed and reported as a timeout (0: never)")
    parser.add_argument("--fail-on", metavar="REGEX", action="append", default=[],
                        help="fail a run whose output matches REGEX, even when it exits 0 (repeatable)")
    parser.add_argument("--compare", metavar="PROJECT",
                        help="another built copy of src/Ariel.Godot (e.g. a copy taken before a change): its runs alternate "
                             "with this tree's, so both see the same machine load")
    parser.add_argument("client", nargs=argparse.REMAINDER, help="client switches, after --")
    options = parser.parse_args()
    fail_on = [re.compile(pattern) for pattern in options.fail_on]
    client = options.client[1:] if options.client[:1] == ["--"] else options.client
    here = os.environ.get("MISE_ORIGINAL_CWD", os.getcwd())
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project = os.path.join(root, "src", "Ariel.Godot")
    # Godot runs in its own directory, so file switches resolve against the directory the task ran from.
    resolved, previous = [], ""
    for arg in client:
        if previous in ("--out-dir", "--shots", "--scenario", "--tuning-file", "--load-save", "--save-to") or (
                previous == "--screenshot" and "/" in arg):
            arg = os.path.realpath(os.path.join(here, arg))
        resolved.append(arg)
        previous = arg
    os.makedirs(options.out, exist_ok=True)
    xvfb, display = start_xvfb()
    env = dict(os.environ, DISPLAY=display)
    env.pop("WAYLAND_DISPLAY", None)
    warm_data = None
    if not options.shared_data and not options.cold:
        warm_data = tempfile.mkdtemp(prefix="data-", dir=options.out)
    builds = [("this", project)] + ([("compare", os.path.abspath(options.compare))] if options.compare else [])
    results = {name: [] for name, _ in builds}
    warmup_failed = False
    try:
        if warm_data:
            # One untimed launch per build first: it paints the skin textures and fills the shader cache of the private
            # data directory, which every later warm run then loads. Its time is not kept, but a failed exit still
            # fails the task: it is the one exit of the set that paints the skin.
            env["XDG_DATA_HOME"] = warm_data
            for name, path in builds:
                code, _ = run_once(path, resolved, env, os.path.join(options.out, f"{name}-warmup.log"), options.timeout,
                                   fail_on)
                print(f"{name} warm-up: exit {code}", flush=True)
                warmup_failed |= code != 0
        for run in range(1, options.runs + 1):
            for name, path in builds:
                data = warm_data
                if options.cold and not options.shared_data:
                    data = tempfile.mkdtemp(prefix=f"cold-{name}-{run}-", dir=options.out)
                if data:
                    env["XDG_DATA_HOME"] = data
                load = os.getloadavg()[0]
                code, marks = run_once(path, resolved, env, os.path.join(options.out, f"{name}-{run}.log"), options.timeout, fail_on)
                if options.cold and data:
                    shutil.rmtree(data, ignore_errors=True)
                results[name].append((code, marks, load))
                shown = " ".join(f"{m}={marks[m]:.0f}" for m in NAMES if m in marks)
                print(f"{name} run {run}: exit {code}, load {load:.1f}, {shown}", flush=True)
                time.sleep(options.pause)
    finally:
        xvfb.kill()
        if warm_data:
            shutil.rmtree(warm_data, ignore_errors=True)
    print(f"logs in {options.out}")
    for name, path in builds:
        print(f"{name} ({path}):")
        for marker in NAMES:
            values = [marks[marker] for _, marks, _ in results[name] if marker in marks]
            if values:
                print(f"  {marker:>16}: median {statistics.median(values):7.0f} ms  range {min(values):.0f}-{max(values):.0f}"
                      f"  ({len(values)} runs)")
        # The gaps between consecutive marks of one run, which machine load moves less than the totals.
        gaps = {}
        for _, marks, _ in results[name]:
            present = [m for m in NAMES if m in marks]
            for earlier, later in zip(present, present[1:]):
                gaps.setdefault(f"{earlier}->{later}", []).append(marks[later] - marks[earlier])
        for label, values in gaps.items():
            print(f"  {label:>16}: median {statistics.median(values):7.0f} ms  range {min(values):.0f}-{max(values):.0f}")
    if warmup_failed or any(code != 0 for runs in results.values() for code, _, _ in runs):
        sys.exit(1)


if __name__ == "__main__":
    main()
