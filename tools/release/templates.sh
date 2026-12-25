#!/usr/bin/env bash
# Install the two Godot export templates a release needs (about 1.2 GB to download, 190 MB kept).
# usage: tools/release/templates.sh
set -euo pipefail
version=4.7.2-stable # matches the godot tool in mise.toml and Godot.NET.Sdk in Ariel.Godot.csproj
dest="${XDG_DATA_HOME:-$HOME/.local/share}/godot/export_templates/${version/-/.}.mono"
files=(linux_release.x86_64 windows_release_x86_64.exe windows_release_x86_64_console.exe version.txt)
missing=0
for file in "${files[@]}"; do [ -f "$dest/$file" ] || missing=1; done
[ "$missing" = 1 ] || exit 0
mkdir -p "$dest" /var/tmp/ariel
archive=$(mktemp /var/tmp/ariel/templates.XXXXXX)
trap 'rm -f "$archive"' EXIT
curl -sSfL --retry 3 -o "$archive" \
    "https://github.com/godotengine/godot/releases/download/$version/Godot_v${version}_mono_export_templates.tpz"
unzip -o -j -q "$archive" "${files[@]/#/templates/}" -d "$dest"
