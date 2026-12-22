#!/usr/bin/env bash
# Run Blender with numpy available in its Python environment without re-running `uv pip install` on every call
# and without breaking when Blender bundles its own Python (e.g. Python 3.13 in Blender 5.x).
set -euo pipefail

blender_bin="$(command -v blender)"
cache_root="/var/tmp/ariel/blender-deps"
mkdir -p "$cache_root"

# Key the probe cache by resolved binary path + mtime so upgrades re-probe automatically.
real_bin="$(readlink -f "$blender_bin" 2>/dev/null || echo "$blender_bin")"
mtime="$(stat -c '%Y' "$real_bin" 2>/dev/null || echo 0)"
key="$(printf '%s:%s' "$real_bin" "$mtime" | sha256sum | cut -c1-16)"
stamp="$cache_root/probe-$key"

if [[ ! -f "$stamp" ]]; then
  py_info="$("$blender_bin" -b --factory-startup --python-expr \
    'import sys, importlib.util; h = 1 if importlib.util.find_spec("numpy") else 0; print(f"{sys.version_info.major}.{sys.version_info.minor} {h}")' \
    2>/dev/null | grep -E '^[0-9]+\.[0-9]+ [01]$' | tail -n1 || true)"
  if [[ -n "$py_info" ]]; then
    printf '%s\n' "$py_info" > "$stamp"
  else
    printf '3.14 0\n' > "$stamp"
  fi
fi

read -r py_ver has_numpy < "$stamp"

if [[ "$has_numpy" == "1" ]]; then
  exec "$blender_bin" -b --factory-startup --python-exit-code 1 "$@"
fi

deps_dir="$cache_root/py$py_ver"
if [[ ! -d "$deps_dir/numpy" ]]; then
  uv pip install --quiet --python "$py_ver" --target "$deps_dir" numpy==2.4.6
fi
PYTHONPATH="$deps_dir${PYTHONPATH:+:$PYTHONPATH}" exec "$blender_bin" -b --factory-startup --python-use-system-env --python-exit-code 1 "$@"
