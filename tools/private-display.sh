#!/usr/bin/env bash
# Run a command on a display of its own, so that the game never opens a window on the desktop: a desktop throttles a
# window it does not focus to about one frame a second. Every task that runs the client unattended goes through here.
#   tools/private-display.sh [--size WxH] COMMAND [ARG...]     (the display is WxH, 1600x900 unless given)
#
# The display is a private headless weston, whose Xwayland lets the game render on the GPU. Xvfb, where Mesa renders on
# the CPU, is the fallback: with no GPU, no weston, or a weston that does not start. ARIEL_DISPLAY=weston|xvfb|desktop
# forces one; desktop uses the current display, to watch a run.
#
# The command gets DISPLAY, no WAYLAND_DISPLAY, and ARIEL_PRIVATE_DISPLAY=weston|xvfb|desktop, naming what it got. Its
# exit code is passed on. Only the server started here is stopped.
set -euo pipefail

size=1600x900
if [[ "${1:-}" == --size ]]; then size="$2"; shift 2; fi
[[ "$size" =~ ^[0-9]+x[0-9]+$ && $# -gt 0 ]] || { echo "usage: private-display.sh [--size WxH] COMMAND [ARG...]" >&2; exit 2; }

wanted="${ARIEL_DISPLAY:-auto}"
case "$wanted" in
  auto|weston|xvfb|desktop) ;;
  *) echo "private-display: ARIEL_DISPLAY expects weston, xvfb or desktop, got '$wanted'" >&2; exit 2 ;;
esac

server=""
child=""
scratch=""
cleanup() {
  # weston takes its Xwayland and helper clients down with it.
  if [[ -n "$server" ]]; then kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; server=""; fi
  if [[ -n "$scratch" ]]; then rm -rf "$scratch"; scratch=""; fi
}
stop() {
  if [[ -n "$child" ]]; then kill "$child" 2>/dev/null || true; wait "$child" 2>/dev/null || true; fi
  exit "$1"
}
trap cleanup EXIT
trap 'stop 129' HUP
trap 'stop 130' INT
trap 'stop 143' TERM

# Each run gets its own weston with its own runtime directory, so parallel runs share nothing and none of them can reach
# the desktop's compositor.
start_weston() {
  command -v weston >/dev/null && command -v Xwayland >/dev/null || return 1
  local number=""
  mkdir -p /var/tmp/ariel
  scratch=$(mktemp -d /var/tmp/ariel/weston.XXXXXX)
  env -u DISPLAY -u WAYLAND_DISPLAY XDG_RUNTIME_DIR="$scratch" weston --no-config --backend=headless --renderer=gl \
    --width="${size%x*}" --height="${size#*x}" --idle-time=0 --socket=ariel --xwayland \
    --log="$scratch/weston.log" >"$scratch/weston.err" 2>&1 & server=$!
  for _ in $(seq 100); do
    number=$(sed -n 's/.*xserver listening on display \(:[0-9]*\).*/\1/p' "$scratch/weston.log" 2>/dev/null || true)
    [[ -n "$number" && -S "$scratch/ariel" ]] && break
    kill -0 "$server" 2>/dev/null || break
    sleep 0.05
  done
  if [[ -z "$number" ]] || ! kill -0 "$server" 2>/dev/null; then
    tail -n 5 "$scratch"/weston.* >&2 || true
    cleanup
    return 1
  fi
  export DISPLAY="$number" ARIEL_PRIVATE_DISPLAY=weston
}

start_xvfb() {
  command -v Xvfb >/dev/null || return 1
  mkdir -p /var/tmp/ariel
  scratch=$(mktemp -d /var/tmp/ariel/xvfb.XXXXXX)
  # Xvfb picks a free display and writes its number to fd 3 once it accepts clients.
  Xvfb -displayfd 3 -screen 0 "${size}x24" -nolisten tcp 3>"$scratch/display" 2>/dev/null & server=$!
  for _ in $(seq 100); do [[ -s "$scratch/display" ]] && break; sleep 0.05; done
  [[ -s "$scratch/display" ]] || { echo "private-display: Xvfb did not start" >&2; exit 1; }
  export DISPLAY=":$(head -n1 "$scratch/display")" ARIEL_PRIVATE_DISPLAY=xvfb
}

has_gpu() { compgen -G '/dev/dri/renderD*' >/dev/null; }

case "$wanted" in
  desktop) export ARIEL_PRIVATE_DISPLAY=desktop ;;
  weston) start_weston || { echo "private-display: headless weston did not start" >&2; exit 1; } ;;
  xvfb) start_xvfb || { echo "private-display: Xvfb is not installed" >&2; exit 1; } ;;
  auto)
    if ! { has_gpu && start_weston; } && ! start_xvfb; then
      echo "private-display: neither weston nor Xvfb is available; using the current display, where an unfocused window may run at 1 fps" >&2
      export ARIEL_PRIVATE_DISPLAY=desktop
    fi ;;
esac
[[ "$ARIEL_PRIVATE_DISPLAY" == desktop ]] || unset WAYLAND_DISPLAY

# In the background, so that a signal to this script is handled at once and passed on.
"$@" <&0 & child=$!
status=0
wait "$child" || status=$?
child=""
exit "$status"
