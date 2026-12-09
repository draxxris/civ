#!/usr/bin/env bash
# Generate worlds and draw them: Ariel.WorldDump writes one JSON per world and lists the files, world_map.py draws them.
# Options for the dump (--generator --world --seeds --players --tuning --option) go to it, --out to both, the rest to
# the drawing.
#   mise run world:map -- --generator all --world standard --seeds 1-9 --out /var/tmp/ariel/worlds
set -euo pipefail
here="${MISE_ORIGINAL_CWD:-$PWD}"
out=/var/tmp/ariel/worlds
dump=(); draw=()
while (($#)); do
  case "$1" in
    --tuning) dump+=("$1" "$(cd "$here" && realpath -m -- "${2:?--tuning needs a value}")"); shift 2 ;;
    --generator|--world|--seeds|--players|--option) dump+=("$1" "${2:?$1 needs a value}"); shift 2 ;;
    --out) out="$(cd "$here" && realpath -m -- "${2:?--out needs a value}")"; shift 2 ;;
    *) draw+=("$1"); shift ;;
  esac
done
dotnet build tools/Ariel.WorldDump -v quiet -nologo > /dev/null
mapfile -t files < <(dotnet run --no-build --project tools/Ariel.WorldDump/Ariel.WorldDump.csproj -- --out "$out" "${dump[@]}")
((${#files[@]})) || { echo "world:map: no worlds were written" >&2; exit 1; }
exec python3 tools/shots/world_map.py "${files[@]}" --out "$out" "${draw[@]}"
