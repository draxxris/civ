#!/usr/bin/env bash
# Wrap the Linux export (tools/release/package.sh) in an AppImage.
# usage: tools/release/appimage.sh VERSION [OUT]
set -euo pipefail
version=${1:?usage: appimage.sh VERSION [OUT]}
version=${version#v}
out=$(realpath -m "${2:-/var/tmp/ariel/release}")
[ -x "$out/linux/Testamenta.x86_64" ] || { echo "appimage: run release:package first" >&2; exit 1; }

tool=/var/tmp/ariel/appimagetool-1.9.0
if [ ! -x "$tool" ]; then
    mkdir -p /var/tmp/ariel
    curl -sSfL --retry 3 -o "$tool.part" \
        https://github.com/AppImage/appimagetool/releases/download/1.9.0/appimagetool-x86_64.AppImage
    chmod +x "$tool.part"
    mv "$tool.part" "$tool"
fi

appdir=$out/Testamenta.AppDir
rm -rf "$appdir"
mkdir -p "$appdir/usr/lib"
cp -a "$out/linux" "$appdir/usr/lib/testamenta"
cp tools/release/icon.png "$appdir/testamenta.png"
cp tools/release/testamenta.desktop "$appdir/"
cat >"$appdir/AppRun" <<'RUN'
#!/bin/sh
exec "$(dirname "$(readlink -f "$0")")/usr/lib/testamenta/Testamenta.x86_64" "$@"
RUN
chmod +x "$appdir/AppRun"
# Extract-and-run: CI runners have no FUSE to mount the tool's own AppImage with.
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$tool" --no-appstream "$appdir" "$out/Testamenta-$version-x86_64.AppImage"
rm -rf "$appdir"
