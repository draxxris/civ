#!/usr/bin/env bash
# Run the Godot client for a capture. Relative file arguments are resolved against the directory you ran from,
# because Godot runs with its own working directory.
#   mise run shot -- --focus hills --clean --out-dir /var/tmp/ariel/shots --screenshot hills
set -euo pipefail
here="${MISE_ORIGINAL_CWD:-$PWD}"
args=()
engine=()
screen_w=1600
screen_h=900
prev=""
for arg in "$@"; do
  if [[ "$prev" == "--size" ]]; then
    if [[ "$arg" =~ ^([0-9]+)x([0-9]+)$ ]]; then
      w="${BASH_REMATCH[1]}"; h="${BASH_REMATCH[2]}"
      (( w > screen_w )) && screen_w=$w
      (( h > screen_h )) && screen_h=$h
      engine+=(--resolution "$arg")
    else
      echo "shot: --size expects WxH (e.g. 1280x720 or 2560x1440), got '$arg'" >&2
      exit 2
    fi
    prev=""
    continue
  fi
  if [[ "$arg" == "--size" ]]; then
    prev="--size"
    continue
  fi
  case "$prev" in
    --out-dir|--shots|--scenario|--tuning-file) arg="$(cd "$here" && realpath -m -- "$arg")" ;;
    --screenshot) [[ "$arg" == */* ]] && arg="$(cd "$here" && realpath -m -- "$arg")" ;;
  esac
  args+=("$arg"); prev="$arg"
done
# ARIEL_FIXED_FPS=N steps the engine N frames per simulated second however slowly frames really render, so captures
# of animations (walks, battles) land at the same moment on a throttled desktop as on an unthrottled one.
[[ -n "${ARIEL_FIXED_FPS:-}" ]] && engine+=(--fixed-fps "$ARIEL_FIXED_FPS")
# ARIEL_MOVIE=file.avi records every frame with the engine's movie maker (set ARIEL_FIXED_FPS to the clip's rate).
[[ -n "${ARIEL_MOVIE:-}" ]] && engine+=(--write-movie "$ARIEL_MOVIE")
# Captures run on a display of their own (tools/private-display.sh). ARIEL_SHOT_DESKTOP=1 uses the current display
# instead, to watch one; --inspect, which stays open for the camera, always does.
[[ -n "${ARIEL_SHOT_DESKTOP:-}" || " ${args[*]} " == *" --inspect "* ]] && export ARIEL_DISPLAY=desktop
exec "$(dirname "$0")/../private-display.sh" --size "${screen_w}x${screen_h}" \
  godot-mono --path src/Ariel.Godot "${engine[@]}" -- "${args[@]}"
