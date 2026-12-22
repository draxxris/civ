# Agent Guidelines

## Architecture & Code Quality

Always build code cleanly, modularly, and with proper architecture and separation of
concerns. Never simply bolt on a feature because it was requested. If you cannot find an
easy way to build it naturally, and you would recommend a refactor to make the whole
thing clean, stop your work ahead of time and say so.

## Tooling: Use mise Tasks, Not Raw Commands

Run `mise run help` first, every time. It lists the tasks this repository actually
supports, and each task encodes prerequisites that calling the underlying command
directly throws away.

- Never call `tools/*.sh`, `tools/**/*.py`, `dotnet`, or `godot-mono` directly when a
  mise task covers the job. Use `mise run test`, `mise run shot`, `mise run benchmark`,
  and so on.
- If a job has no task, add one to `mise.toml` and call that, rather than putting a raw
  script invocation into a runbook or an agent prompt.

## Art Assets (git-lfs)

Models and terrain textures are git-lfs files. A fresh worktree can hold only their
pointer files, which fails model tests with "is not a GLB" and leaves the game without
scatter models. The build and test tasks depend on the hidden `assets` task, which fills
them in from the shared local LFS store (`git lfs checkout`, no network) and fetches
only what the store lacks. If you see that failure, run `mise run assets`; do not report
it as a known failure.

## Models in the World Must Sit in the Terrain

Every model placed on the map (tree, crop, resource, improvement, building, unit, prop)
must interact with the ground it stands on, subtly, so it never looks like it floats or was
pasted on. This is part of making the model, not polish: do it without being asked, in the
same change that adds or alters the model.

A new or changed model is not finished until all of these hold:

- **The ground changes at its base.** Trunks, stalks and walls get a soft patch of worn or
  worked earth, slightly darker than the terrain, right around the foot. It must fade out at
  its edge. Never use a slab, plinth or bed of dirt as a "foundation".
- **It has contact shading.** The ground darkens under and beside the foot (a contact
  shadow), the model's own base darkens toward the ground (baked ambient occlusion or
  `foot_darkness`), and the model casts the sun's shadow.
- **It follows the terrain.** It is seated on the height under it and bends or shears with
  the slope. Earth, rows, fences and wires curve with the ground; plants and walls stay
  upright. The foot runs slightly below the surface so no gap shows on a slope.
- **Water is the exception.** Models standing in water get no earth. They still need to meet
  the surface (foam, ripples, or a wet base).

Use what exists rather than adding a new mechanism:

| What is placed | Earth at the base | Contact shadow |
| --- | --- | --- |
| Improvement and resource parts | `ImprovementRenderer.Decals.cs` (automatic) | `ImprovementRenderer.Shadows.cs`; the improvement shader's `foot_darkness` |
| Crops in rows | `ImprovementRenderer.CropFeet.cs` | the same file |
| Trees, rocks and other scatter | the scatter set's ground litter | `ScatterInstance.Shadow`, `ScatterRenderer.DarkenBase` |
| City buildings and units | the city ground | `ContactShadows` (`CityRenderer.cs`, `UnitActor.cs`) |

Parts named `ground*`, `cover*`, `contour*` or `nodecal*` opt out of the automatic earth, so
such a part must bring its own. A new renderer or placement path must draw both through
`ContactShadows` and the ground patches, and set `SunShadows.MakeCaster`.

Before showing a model to the developer, take in-game shots (`mise run shot`) on flat grass
and on a slope, close up and at gameplay zoom, and look at the base of the model in each. A
Blender preview or grey sheet does not show this.

## Temporary Files

Write temporary files to `/var/tmp/ariel`. Do not use `/tmp`: it is a RAM-backed tmpfs
here, so large saves, profiles and extracted trees count against memory and can trigger
the out-of-memory killer.

## Testing

Run tests using `mise`:

- `mise run test`: Runs the default test suite (skips E2E, extractor, and world
  generation tests).
- `mise run test:nobuild`: Re-runs the default test suite without rebuilding first.
- `mise run test:worldgen`: Runs world generation tests (`Category=WorldGen`). Run this
  whenever modifying world generation code (e.g., `src/Ariel.Rules/World/`, map generator
  registrations, `MapSpec`/`HexGrid` layout, terrain/relief generation, or river and
  cliff generation).
- `mise run test:e2e`: Runs end-to-end simulation tests.
- `mise run test:verify`: Runs the verification tests (`Category=Verify`): real AI turns with
  a speed-up cache's checker on, such as read epochs. Slower than the default suite and not
  run by it; CI runs it on every push (see below).
- `mise run test:extractor`: Runs extractor tests.
- `mise run check:exit`: Captures the revealed terrain stage on a cold start under Xvfb,
  then a tiny map 10 times. It fails on a client that does not exit within 180 s, exits
  nonzero or prints `Leaked unsafe reference`. Run it when changing shutdown, `_ExitTree`
  or predelete code, or anything that queues engine worker tasks (docs/OPTIMIZE.md,
  Passes S11 and S13).

### Slow Checks Run in CI, Not in the Development Loop

The verification checks are slow by design: they recompute every kept or cached answer
the game reuses and fail on any mismatch. A verified AI game runs roughly a hundred times
slower than a plain one (150 late-game turns took over half an hour). They catch a stale
cache, a missed write declaration or nondeterminism, which no fast test sees, but they do
not belong in rapid development.

- **Do not run them locally while developing** unless the developer asks: `mise run
  check:verify`, `mise run test:verify`, and `mise run ai:play` with
  `--verify-read-epochs` or `--verify-modifier-cache`. Run the default suite (`mise run
  test`) and the targeted tests for your change instead.
- **CI runs them on every push** (`.github/workflows/verify.yml`): `mise run check:sync`,
  then `mise run check:verify` (the verification tests and a 20-turn industrial-era AI
  game with both checkers on). A newer push to a branch cancels the older run.
- **Pushing does not notify an agent.** After pushing work that touches caches, write
  declarations, turn order or AI planning, watch the run in the background, report its
  result, and fix a failure:

  ```sh
  gh run list --branch <branch> --workflow verify --limit 1   # the run's id
  gh run watch <id> --exit-status                             # blocks until done; nonzero on failure
  gh run view <id> --log-failed                               # the failing step's log
  ```

  A failed run keeps the AI game's final save as the `verify-save` artifact (`gh run
  download <id>`), to replay locally with the checker that failed.

### Running and Testing the Game

Run and test the game using a virtual framebuffer (`Xvfb`) instead of directly on a
Wayland desktop, unless the developer specifically requests otherwise. Wayland throttles
unfocused or background windows to ~1 fps, making startup benchmarks, frame rates, and
automated screenshots inaccurate. `Xvfb` runs without window throttling. It has no DRI3,
so Vulkan cannot present from the GPU there and Godot falls back to llvmpipe, a software
renderer (the log says `Using Device #1: ... llvmpipe`): the CPU-side startup phases are
measured faithfully, but the first rendered frames (shader compilation and drawing) are
far slower than on the GPU.

The game tasks (`start:game`, `shot`, `benchmark:launch`, `check:exit`,
`check:multiplayer`, the UI gallery) run the **optimized client** that `mise run
build:game` builds. Its code is JIT-optimized, and its assemblies and those of
everything it references (mods included) build into `*-optimized` folders of their own,
so a `mise run test` build never overwrites them or leaves them stale. For a debugger,
use `mise run start:game:debug` (or `build:game:debug`), the plain Debug client. The
engine loads assemblies from one folder only
(`src/Ariel.Godot/.godot/mono/temp/bin/Debug`), so the two client variants take turns
there: each task rebuilds its own variant into it, and a raw `godot-mono --path
src/Ariel.Godot` runs whichever was built last.

The mise tasks start a private Xvfb display of their own (`Xvfb -displayfd`), so
concurrent runs never collide:

```sh
mise run shot -- --stage setup --screenshot /var/tmp/ariel/shots/s.png --frames 3
# Launch timings (catalog loaded, world built, in-game screen, first map refresh, capture), median of runs:
ARIEL_TRACE_STARTUP=1 mise run benchmark:launch -- --runs 3 -- --stage map --world tiny \
    --screenshot /var/tmp/ariel/shots/m.png --frames 3
```

Notes:

- The `--frames 3` flag skips the standard 60-frame delay before taking a screenshot,
  letting capture runs complete in a few seconds. Omit `--frames 3` only when you need
  to measure sustained frame timing over time.
- You can safely ignore the Mesa notice
  `No DRI3 support detected - required for presentation` under `Xvfb`. Rendering falls
  back to llvmpipe (see above), which is fine for screenshots and for the CPU-side
  startup phases, but not for frame rates or first-frame timings.

### Test Metrics and Runtime Tracking

- `.test-metrics/test-runtimes.jsonl`: Stores rolling execution times for test runs.
- `tools/test-metrics/check.py`: Inspects `.test-metrics/test-runtimes.jsonl` to detect
  runtime regressions and flag slow tests (e.g., single runs exceeding 30 seconds or
  times increasing by 50% or more). This script runs automatically via
  `.githooks/pre-commit` to produce informational warnings.

## Sub-Agents

Always prefer background mode when launching sub-agents.

## Product Rules

Never write "AND", "A New Dawn", "Rise of Mankind", or "RoM" in shipped code,
identifiers, text, or documentation.

## Nomenclature

- **Ariel** is the codename used in code, IDs, paths, and developer prose.
- **Testamenta** is the shipped name and the only user-visible product name at release.
  Changing the release name must not require touching the codename.
- No other product name appears in shipped code, identifiers, text, or documentation.

## Git Commits

Follow the commit standards described in the `verbose-commits` skill for all git
commits.

## Performance and Allocations

Focus on reducing memory allocations where players actively wait (such as turn
processing, map generation, and catalog loading), rather than optimizing purely to
reduce GC pauses. In .NET, small temporary objects that die quickly are cheap for the
garbage collector; the CPU overhead of allocating and constructing them in the first
place is the real bottleneck.

Key rules:

- **Keep 60 FPS frame loops allocation-free**: In `GameView._Process`, `_map.Refresh`
  and `UpdateHover` run every frame. Both must immediately early-out if the state
  revision or pointer position hasn't changed.
- **Avoid Large Object Heap (LOH) allocations**: Do not allocate arrays of 85 KB or
  larger during per-turn or per-frame code paths, as LOH collections cause noticeable GC
  pauses.
- **Reuse buffers instead of allocating each call**: Store reusable field buffers on
  classes (like `TerrainRenderer` does with `_copies` and `_marks`). Do not introduce
  `ArrayPool` or refactor classes into structs without benchmark evidence proving
  wall-clock speed improvements.
- **Measure allocations**: Use `GC.GetTotalAllocatedBytes(true)` (integrated in
  `StartupBenchmarks`) and run benchmarks with `mise run benchmark` or
  `mise run benchmark -- --terrain`. Record benchmark results in `docs/OPTIMIZE.md`.

## UI Skin Cache

`BrassSkin.Apply` renders 115 UI textures. Painting them takes about 2.2 seconds of
processor time, spread over the thread pool (about 1 second of wall time on a cold
launch), so `SkinCache` saves them as PNG files in
`user://skin-cache/v<Version>/x<scale>/`. Subsequent launches load these pre-rendered
textures in under 0.1 seconds.

Important rules:

- **Paint functions run on worker threads**: the function passed to `SkinCache.Texture`
  or `SkinCache.Textures` must use only its own inputs and images. Copy fields such as
  `BrassSkin._scale` into locals before the closure; the textures returned stay empty
  until `SkinCache.End` fills them. Read another cached texture's pixels through
  `SkinCache.ImageOf`, never `GetImage`.

- **Version bumps**: If you change painting or rendering logic in `BrassSkin`,
  `BrassPainter`, `ScrapedPaint`, `BackdropStyleBox`, or `BrushedStyleBox`, you **must**
  bump `SkinCache.Version` in `src/Ariel.Godot/Skin/SkinCache.cs`. The cache does not
  invalidate automatically; without a version bump, the game will load old cached
  textures.
- **Deterministic cache keys**: Texture cache keys are FNV-1a hashes based on the paint
  inputs rather than counters or run-specific hashes, ensuring files never conflict or
  load incorrectly.
- **Clearing the cache**: You can manually clear the cache by deleting the `skin-cache`
  folder in the Godot user data directory.
