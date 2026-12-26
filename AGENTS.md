# Agent Guidelines

## Architecture & Code Quality

Design changes cleanly and modularly. Do not bolt on features as quick patches—if a
request does not fit the current architecture cleanly, stop and recommend a refactor
before implementing.

## Tooling (`mise` First)

Run `mise run help` at the start of every session to see supported tasks.

- Use `mise run <task>` instead of calling `tools/*.sh`, `tools/**/*.py`, `dotnet`, or
  `godot-mono` directly. Tasks encode required prerequisites (LFS assets, thermal
  gating, build flags).
- If a workflow lacks a task, add one to `mise.toml` rather than running raw scripts.

## Content Data

The `data/*.json` files are edited by hand and are the source of truth. The content
importer (`tools/Ariel.ContentImport`) is disabled: never re-enable it or copy its
output into `src/`, which would bring back content that was cut.

## Art Assets (git-lfs)

Models and terrain textures are stored in git-lfs. Fresh worktrees may only contain
pointer files, causing `"is not a GLB"` test failures or missing scatter models. Build
and test tasks depend on the hidden `assets` task (`git lfs checkout`, falling back to
`git lfs pull` only for missing objects). If you hit an LFS failure, run
`mise run assets`.

## Grounding 3D Models in Terrain

Every map model (trees, crops, resources, improvements, buildings, units, props) must
sit naturally in the terrain—never floating or pasted on. Apply this in the same change
that adds or edits a model:

- **Ground blending**: Add a soft, fading earth patch around trunks, stalks, and walls.
  Never use a hard slab or plinth.
- **Contact shading**: Darken the ground under/beside the base (contact shadow), darken
  the model's base (`foot_darkness` or baked AO), and cast sun shadows
  (`SunShadows.MakeCaster`).
- **Slope conformity**: Seat on terrain height with the foot slightly below ground to
  prevent slope gaps. Earth, rows, fences, and wires conform to slope; plants and walls
  stay upright.
- **Water**: Models in water get no earth patch, but must meet the water surface (foam,
  ripples, or wet base).

Use existing render paths instead of inventing new ones:

| Placement                | Ground Patch                           | Contact Shadow                                         |
| ------------------------ | -------------------------------------- | ------------------------------------------------------ |
| Improvements & resources | `ImprovementRenderer.Decals.cs` (auto) | `ImprovementRenderer.Shadows.cs`, `foot_darkness`      |
| Row crops                | `ImprovementRenderer.CropFeet.cs`      | `ImprovementRenderer.CropFeet.cs`                      |
| Trees, rocks, scatter    | Scatter set ground litter              | `ScatterInstance.Shadow`, `ScatterRenderer.DarkenBase` |
| City buildings & units   | City ground                            | `ContactShadows` (`CityRenderer.cs`, `UnitActor.cs`)   |

Parts named `ground*`, `cover*`, `contour*`, or `nodecal*` opt out of automatic decals
and must provide their own. Before presenting a model, verify its base in-game
(`mise run shot`) on both flat grass and a slope, close up and at gameplay zoom.

## Building Heights on Tiles

Buildings on tiles should strive for these heights above ground, in model units,
measured to the highest point, chimney or spire included. The town is the reference.

| Building                                 | Height                                  |
| ---------------------------------------- | --------------------------------------- |
| One-story residence                      | 0.33 (the town's small houses)          |
| One-story commercial or working building | 0.36 (a little bigger than a residence) |
| Two-story residence                      | 0.47 (the town's large house)           |
| Chapel or church                         | 0.94 (the town's church)                |

## Temporary Files

Put all temporary files in `/var/tmp/ariel`. Never use `/tmp` (RAM-backed tmpfs; large
saves or profiles can trigger OOM).

## Testing & Verification

- `mise run test`: Build and run the default suite (skips E2E, verify, extractor, and
  worldgen).
- `mise run test:nobuild`: Re-run default tests without rebuilding.
- `mise run test -- --filter NAME`: Run only matching tests (every `test*` task takes
  `dotnet test` arguments).
- **Test runs write log files: read them, never rerun just to see more output.** Every
  `test*` task keeps the console output (`.log`) and the SDK's XML report (`.trx`:
  failure messages, stack traces and each test's standard output) under
  `/var/tmp/ariel/test-results/<checkout>/<time>-<mode>/`. The run prints that folder;
  the newest ten are kept.
- `mise run test:worldgen`: World generation tests (`Category=WorldGen`). Run when
  changing `src/Ariel.Rules/World/`, map generators, `MapSpec`/`HexGrid`,
  terrain/relief, rivers, or cliffs.
- `mise run test:e2e`: End-to-end simulation tests.
- `mise run test:extractor`: Extractor tests.
- `mise run check:exit`: Cold-start terrain capture + 10 tiny-map runs under Xvfb
  (software rendering on purpose, see below); fails on hang (>180s), nonzero exit, or
  `Leaked unsafe reference`. Run when changing shutdown, `_ExitTree`, predelete, or
  engine worker tasks.

### Slow Verification Checks (CI Only)

`mise run check:verify`, `mise run test:verify`, and `ai:play` with
`--verify-read-epochs` or `--verify-modifier-cache` recompute cached answers and run
~100x slower.

- **Do not run them locally** unless explicitly asked. Use `mise run test` and targeted
  tests locally.
- **CI runs them on every push** (`.github/workflows/verify.yml`: `check:sync` +
  `check:verify`).
- After pushing changes to caches, write declarations, turn order, or AI planning, watch
  the CI run and fix any failure:
  ```sh
  gh run list --branch <branch> --workflow verify --limit 1
  gh run watch <id> --exit-status
  gh run view <id> --log-failed
  ```
  Failed runs upload the final AI save as the `verify-save` artifact
  (`gh run download <id>`).

### Running & Capturing the Game

Never run automated captures or benchmarks on the desktop's Wayland session, which
throttles unfocused windows to ~1 fps. Every task that runs the client unattended goes
through `tools/private-display.sh`: a private headless `weston` per run, whose Xwayland
lets Godot render on the GPU, with `Xvfb` as the fallback (no GPU, no `weston`, or it
does not start). `ARIEL_DISPLAY=weston|xvfb|desktop` forces one; don't start `Xvfb` or
`weston` by hand. The log's `Using Device` line names the renderer. Under `Xvfb`, Godot
renders with Mesa `llvmpipe` on the CPU (ignore `No DRI3 support detected` notices)—CPU
startup timings are accurate, but frame/shader times are not GPU timings, and times
recorded under `llvmpipe` are not comparable with GPU ones. `check:exit` stays on
`Xvfb`: the exit hang it guards against needs shader compilations still queued at exit,
which software rendering provokes.

Game tasks (`start:game`, `shot`, `benchmark:launch`, `check:exit`, `check:multiplayer`,
UI gallery) use the JIT-optimized client (`mise run build:game`, incremental via
`sources`/`outputs` into `*-optimized` folders so `mise run test` never clobbers it).
For debugging, use `mise run start:game:debug` / `build:game:debug`. Both variants
deploy into `src/Ariel.Godot/.godot/mono/temp/bin/Debug`.

```sh
mise run shot -- --stage setup --screenshot /var/tmp/ariel/shots/s.png --frames 3
ARIEL_TRACE_STARTUP=1 mise run benchmark:launch -- --runs 3 -- --stage map --world tiny \
    --screenshot /var/tmp/ariel/shots/m.png --frames 3
```

Use `--frames 3` for fast captures (skips the 60-frame default wait).

### Test Runtime Tracking

`.test-metrics/test-runtimes.jsonl` tracks rolling test times.
`tools/test-metrics/check.py` (run by `.githooks/pre-commit`) warns on tests >30s or
\>=50% slower.

## Performance & Allocations

Optimize allocations in player-facing wait paths (turn processing, map generation,
catalog loading):

- **60 FPS loops**: `GameView._Process` (`_map.Refresh`, `UpdateHover`) must early-out
  with zero allocations when state revision and pointer haven't changed.
- **No LOH allocations (>=85 KB)** in per-turn or per-frame paths.
- **Reuse buffers** as class fields (e.g. `TerrainRenderer`). Don't add `ArrayPool` or
  struct refactors without benchmark proof.
- **Measure**: Use `mise run benchmark` (`-- --terrain` for terrain) and record results
  in `docs/OPTIMIZE.md`.

## UI Skin Cache

`BrassSkin.Apply` paints 115 textures (~1s wall time cold) and caches PNGs in
`user://skin-cache/v<Version>/x<scale>/` (\<0.1s warm).

- **Worker-thread safety**: Closures passed to `SkinCache.Texture`/`Textures` run on
  worker threads—capture fields like `BrassSkin._scale` into locals first, and read
  other cached textures via `SkinCache.ImageOf` (never `GetImage`).
- **Bump `SkinCache.Version`** (`src/Ariel.Godot/Skin/SkinCache.cs`) whenever changing
  `BrassSkin`, `BrassPainter`, `ScrapedPaint`, `BackdropStyleBox`, or `BrushedStyleBox`.
  Keys are deterministic FNV-1a hashes of paint inputs; delete `skin-cache` in Godot
  user data to clear manually.

## Player Preferences

- **Setup choices persist**: World generation choices (map type and each map type's
  options) are remembered between launches in `ClientPreferences`, like the parallel AI
  planning setting. Players should never have to reselect them after a restart.
- **New setup options** for world generation pre-fill from the remembered value. A stale
  value falls back to that one option's default and never blocks starting a game.

## Naming, Commits & Sub-Agents

- **Codename**: `Ariel` (code, IDs, paths, developer docs).
- **Shipped name**: `Testamenta` (only user-visible product name).
- **Prohibited strings**: Never write `"AND"`, `"A New Dawn"`, `"Rise of Mankind"`, or
  `"RoM"` in shipped code, identifiers, text, or docs.
- **Commits**: Follow the `verbose-commits` skill.
- **Sub-agents**: Prefer background mode.
