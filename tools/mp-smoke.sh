#!/usr/bin/env bash
# Two-process multiplayer smoke check on one machine: a host and a guest game client over localhost TCP, on private displays,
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
# Each client has a private display of its own, so neither window covers the other.
display="$(dirname "$0")/private-display.sh"
common=(--world "$world" --turns "$turns" --frames 3 --mp-port "$port" --out-dir "$out")
timeout "$limit" "$display" godot-mono --path src/Ariel.Godot -- --mp host --opponents "$opponents" --screenshot mp-host "${common[@]}" > "$out/host.log" 2>&1 & host=$!
sleep 2
timeout "$limit" "$display" godot-mono --path src/Ariel.Godot -- --mp join --screenshot mp-guest "${common[@]}" > "$out/guest.log" 2>&1 & guest=$!
rc=0
wait $host || rc=1
wait $guest || rc=1
h=$(grep -o 'multiplayer smoke: .*' "$out/host.log" | tail -1)
g=$(grep -o 'multiplayer smoke: .*' "$out/guest.log" | tail -1)
echo "host:  ${h:-no result (see $out/host.log)}"
echo "guest: ${g:-no result (see $out/guest.log)}"
if [ $rc -ne 0 ] || [ -z "$h" ] || [ "$h" != "$g" ]; then echo "FAILED"; exit 1; fi
echo "in sync: both peers reached the same state; screenshots in $out"
