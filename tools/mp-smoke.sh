#!/usr/bin/env bash
# Two-process multiplayer smoke check on one machine: a host and a guest game client over localhost TCP, under Xvfb,
# each ending turns until the target turn. Fails unless both reach it with the same state hash. Screenshots of both
# land in the output directory. Each client gets --limit seconds (default 600) before it is stopped.
#   mise run check:multiplayer -- [--turns N] [--world duel] [--opponents N] [--out-dir DIR] [--limit SECONDS]
set -u
turns=3; world=duel; opponents=1; limit=600; out=/var/tmp/ariel/mp-smoke; port=$((47000 + RANDOM % 900))
while [ $# -gt 0 ]; do
  case "$1" in
    --turns) turns=$2; shift 2 ;;
    --world) world=$2; shift 2 ;;
    --opponents) opponents=$2; shift 2 ;;
    --out-dir) out=$2; shift 2 ;;
    --limit) limit=$2; shift 2 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
mkdir -p "$out"
display=${DISPLAY:-}
if command -v Xvfb >/dev/null; then
  # Xvfb picks a free display and writes its number to fd 3 once it accepts clients, so concurrent runs never collide.
  number=$(mktemp)
  Xvfb -displayfd 3 -screen 0 1600x900x24 -nolisten tcp 3>"$number" 2>/dev/null & xvfb=$!
  trap 'kill $xvfb 2>/dev/null; rm -f "$number"' EXIT
  for _ in $(seq 100); do [ -s "$number" ] && break; sleep 0.05; done
  [ -s "$number" ] || { echo "Xvfb did not start" >&2; exit 1; }
  display=":$(head -n1 "$number")"
  unset WAYLAND_DISPLAY
else
  echo "warning: Xvfb is not installed; using the current display, where unfocused windows may be throttled"
fi
common=(--world "$world" --turns "$turns" --frames 3 --mp-port "$port" --out-dir "$out")
DISPLAY=$display timeout "$limit" godot-mono --path src/Ariel.Godot -- --mp host --opponents "$opponents" --screenshot mp-host "${common[@]}" > "$out/host.log" 2>&1 & host=$!
sleep 2
DISPLAY=$display timeout "$limit" godot-mono --path src/Ariel.Godot -- --mp join --screenshot mp-guest "${common[@]}" > "$out/guest.log" 2>&1 & guest=$!
rc=0
wait $host || rc=1
wait $guest || rc=1
h=$(grep -o 'multiplayer smoke: .*' "$out/host.log" | tail -1)
g=$(grep -o 'multiplayer smoke: .*' "$out/guest.log" | tail -1)
echo "host:  ${h:-no result (see $out/host.log)}"
echo "guest: ${g:-no result (see $out/guest.log)}"
if [ $rc -ne 0 ] || [ -z "$h" ] || [ "$h" != "$g" ]; then echo "FAILED"; exit 1; fi
echo "in sync: both peers reached the same state; screenshots in $out"
