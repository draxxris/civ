#!/usr/bin/env bash
# Export the game for Linux and Windows into <out>/linux and <out>/windows, each a folder that runs as it is.
# The .pck holds the scene and shaders; content, art and sounds are plain files beside the executable, where
# src/Ariel.Godot/ClientFiles.cs looks for them.
# usage: tools/release/package.sh VERSION [OUT]
set -euo pipefail
version=${1:?usage: package.sh VERSION [OUT]}
out=$(realpath -m "${2:-/var/tmp/ariel/release}")
game=src/Ariel.Godot
mkdir -p /var/tmp/ariel
export Version=${version#v} # MSBuild reads it, in this build and in the publish the export runs

# A pointer file left by git-lfs would ship as a model or texture that does not load.
pointers=$(grep -rlI '^version https://git-lfs' src --include='*.png' --include='*.glb' --include='*.ogg' \
    --include='*.wav' --include='*.mp3' || true)
[ -z "$pointers" ] || { echo "package: art files are still git-lfs pointers:" >&2; head <<<"$pointers" >&2; exit 1; }

# The export writes a .uid file beside every script and shader that has none; take those away again afterwards.
uids=$(mktemp /var/tmp/ariel/uids.XXXXXX)
git ls-files --others --exclude-standard -- "$game/*.uid" >"$uids"
trap 'git ls-files --others --exclude-standard -- "$game/*.uid" | grep -vxFf "$uids" | xargs -r rm -f; rm -f "$uids"' EXIT

# Build first: the game project stages rules/, mods/ and optional-mods/ (build/ModPayloads.targets) next to its DLL.
dotnet build "$game" -c ExportRelease -v quiet -nologo
built=$game/.godot/mono/temp/bin/ExportRelease

stage() { # preset folder executable data-folder
    local dir=$out/$2
    rm -rf "$dir"
    mkdir -p "$dir/licenses"
    godot-mono --headless --path "$game" --export-release "$1" "$dir/$3"
    # The export reports some failures only in its log, so check for what it should have written.
    for made in "$dir/$3" "$dir/${3%.*}.pck" "$dir/$4/Ariel.Godot.dll"; do
        [ -e "$made" ] || { echo "package: the $1 export did not write $made" >&2; exit 1; }
    done
    # The content folders hold symlinks into the source tree; copy what they point at.
    cp -rL "$built/rules" "$built/mods" "$built/optional-mods" "$dir/"
    find "$dir/rules" "$dir/mods" "$dir/optional-mods" -name '*.pdb' -delete
    (cd "$game" && find Fonts Symbols Water Walls Improvements Ground Weathering models Sound -type f \
        \( -name '*.png' -o -name '*.glb' -o -name '*.ttf' -o -name '*.ogg' -o -name '*.wav' -o -name '*.mp3' \) \
        -exec cp --parents -t "$dir" {} +)
    cp tools/release/NOTICES.txt icon-workbench/logos/VALKNUT-LICENSE.md "$dir/licenses/"
    cp "$game/Fonts/OFL.txt" "$dir/licenses/NotoSerif-OFL.txt"
}

stage Linux linux Testamenta.x86_64 data_Ariel.Godot_linuxbsd_x86_64
stage Windows windows Testamenta.exe data_Ariel.Godot_windows_x86_64
