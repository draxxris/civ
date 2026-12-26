#!/usr/bin/env bash
# Every `mise run test*` task runs through here, so that a run keeps its full output on disk and extra arguments reach
# `dotnet test`. Read the kept logs instead of running again to see more.
#
#   tools/test.sh default [--build] [dotnet test args]
#   tools/test.sh e2e|worldgen|verify|extractor [dotnet test args]
#   tools/test.sh project PROJECT [dotnet test args]
#
# A --filter narrows the task's own selection rather than replacing it; a bare name means FullyQualifiedName~name.
# Each run writes <name>.log (console output) and <name>.trx (every test's messages and standard output) to
# /var/tmp/ariel/test-results/<checkout>/<time>-<mode>/; the newest ten runs are kept.
set -u

mode="$1"
shift
project=
build=
case "$mode" in
  default) selection='Category!=Extractor&Category!=E2E&Category!=WorldGen&Category!=Verify' ;;
  e2e) selection='Category=E2E' ;;
  worldgen) selection='Category=WorldGen' ;;
  verify) selection='Category=Verify' ;;
  extractor) selection='Category=Extractor' ;;
  project)
    selection=
    project="${1:?test:project needs a project, such as tests/Ariel.Tests}"
    shift
    ;;
  *) echo "test.sh: unknown mode '$mode'" >&2; exit 2 ;;
esac
if [ "$mode" = default ] && [ "${1:-}" = --build ]; then
  build=1
  shift
fi

filter=
args=()
while [ $# -gt 0 ]; do
  case "$1" in
    --filter) filter="${2:?--filter needs a value}"; shift 2 ;;
    --filter=*) filter="${1#--filter=}"; shift ;;
    *) args+=("$1"); shift ;;
  esac
done
filtered="$filter"
if [ -n "$filter" ]; then
  case "$filter" in *=* | *~*) ;; *) filter="FullyQualifiedName~$filter" ;; esac
  [ -n "$selection" ] && filter="($selection)&($filter)"
else
  filter="$selection"
fi

checkout=$(basename "$PWD")
root="/var/tmp/ariel/test-results/$checkout"
results="$root/$(date +%Y%m%d-%H%M%S)-$$-$mode"
mkdir -p "$results" || exit 1
# Names start with the time, so the oldest sort first.
ls -1d "$root"/*/ | head -n -10 | xargs -r rm -rf

if [ -n "$build" ]; then
  DOTNET_gcServer=1 dotnet build Ariel.slnx 2>&1 | tee "$results/build.log"
  [ "${PIPESTATUS[0]}" = 0 ] || { echo "Build failed. Full output: $results/build.log" >&2; exit 1; }
fi

# Server GC is the single biggest GC win; disabling tiered compilation stops the suite from spending its first seconds
# in tier-0 code and re-JITting hot paths it only reaches a few times.
export DOTNET_gcServer=1 DOTNET_TieredCompilation=0

# Naming any logger replaces the metrics logger Directory.Build.targets sets, so name it again.
common=(--logger ArielTestMetrics --results-directory "$results")
[ -n "$filter" ] && common+=(--filter "$filter")

run() { # name, project or solution, extra args...
  local name="$1" target="$2" rc=0
  shift 2
  dotnet test "$target" "${common[@]}" "$@" ${args[@]+"${args[@]}"} > "$results/$name.log" 2>&1 || rc=$?
  echo "$rc" > "$results/$name.rc"
  cat "$results/$name.log"
}

case "$mode" in
  default)
    # One test host per project, all at once. Each project's output is buffered to its own file so the summaries stay
    # readable, then printed as soon as that project finishes.
    for path in tests/Ariel.Tests/Ariel.Tests.csproj tests/Ariel.Mods.Tests/Ariel.Mods.Tests.csproj \
      tests/Ariel.ContentImport.Tests/Ariel.ContentImport.Tests.csproj; do
      name=$(basename "$path" .csproj)
      run "$name" "$path" --no-build --logger "trx;LogFileName=$name.trx" &
    done
    wait
    ;;
  project) run project "$project" -nologo --logger trx ;;
  # One log for the solution; each project names its own .trx.
  *) run "$mode" Ariel.slnx --logger trx ;;
esac

fail=0
for rc in "$results"/*.rc; do
  [ "$(cat "$rc")" = 0 ] || { echo "FAILED: $(basename "$rc" .rc)" >&2; fail=1; }
done
# A filter that matches nothing exits 0, which reads as a pass.
if [ -n "$filtered" ] && [ "$fail" = 0 ] && ! grep -qE '^(Passed|Failed)! ' "$results"/*.log; then
  echo "No test matched --filter $filtered in the $mode selection." >&2
  fail=1
fi
echo "Full output and results (grep these rather than rerunning): $results"
exit $fail
