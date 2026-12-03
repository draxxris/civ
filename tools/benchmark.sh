#!/usr/bin/env bash
# Run the operational benchmarks in Release. Relative save paths (--load) resolve against the directory you ran mise
# from.
set -u
here="${MISE_ORIGINAL_CWD:-$PWD}"
# --bin DIR runs a build copied aside earlier (DIR holds Ariel.Benchmarks) instead of building this tree, to time two
# trees one after the other under the same cooling gate.
bin=""
if [[ "${1:-}" == --bin ]]; then bin="$(cd "$here" && realpath -m -- "$2")"; shift 2; fi
args=()
for arg in "$@"; do
  if [[ "$arg" == *.json ]]; then arg="$(cd "$here" && realpath -m -- "$arg")"; fi
  args+=("$arg")
done
if [[ -z "$bin" ]]; then
  exec dotnet run --project tools/Ariel.Benchmarks/Ariel.Benchmarks.csproj --configuration Release -- "${args[@]}"
fi
exec "$bin/Ariel.Benchmarks" "${args[@]}"
