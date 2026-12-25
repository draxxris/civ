# Releasing

A release is a Linux AppImage and a Windows installer, built by `.github/workflows/release.yml`.

1. Put the commit on `main`.
2. Tag it and push the tag: `git tag v0.1.0 && git push origin v0.1.0`. A prerelease suffix (`v0.1.0-rc.1`) marks the
   release as a prerelease.
3. The workflow tests, exports, starts a game in both packages and creates a **draft** release.
4. Try the downloads, then publish the draft on GitHub.

Running the workflow by hand (Actions → release → Run workflow) builds and checks the packages without a release; they
are attached to the run.

## Layout of a packaged game

The `.pck` holds only the scene and shaders. Everything else is plain files beside the executable, so mods and art can
be read and replaced as they are in the project: `rules/`, `mods/`, `optional-mods/`, the client's art folders and
`data_Ariel.Godot_*/` (the .NET assemblies). Code finds these through `src/Ariel.Godot/ClientFiles.cs`; a new client art
folder needs a `.gdignore` and an entry in `tools/release/package.sh`.

## Building locally

```sh
mise run release:package -- 0.1.0     # /var/tmp/ariel/release/{linux,windows}
mise run release:appimage -- 0.1.0    # /var/tmp/ariel/release/Testamenta-0.1.0-x86_64.AppImage
```

The Windows installer (`tools/release/installer.iss`) compiles only on Windows.

## Not done

- No code signing: Windows shows an "unknown publisher" warning on first run.
- `tools/release/icon.png` and `icon.ico` are placeholders.
- No macOS build.
