# Ariel

A super-moddable, hex-grid Civilization 4 clone. The base game (world, cities, units,
research, economy, government, relations and diplomacy between players, score and victory, and the computer player) is linked in from `src/Ariel.Rules`
and `src/Ariel.Ai`, composed by `src/Ariel.Composition`; everything else is a mod on the
same registration API. See [docs/DESIGN.md](docs/DESIGN.md).

Mods in `src/Mods`:

- Main mods, shipped and loaded by default: GreatPeople, Trade, RangedCombat (bombard and
  ranged support fire), AirCombat (air missions and interception), Barbarians (the hostile
  faction's spawns and raids), Religion (faiths, state religion, missionaries and
  inquisitions) and GlobalWarming (pollution that melts, dries and floods plots).
- Optional mods, enabled in the mod manager: Votes (world councils and the diplomatic
  victory), ProjectsVictory (team and world projects and the space race), Corporations,
  Espionage, Events, ScriptedWonders, Revolution, and the alternative
  research mod CardResearch. The browsable tech tree is part of the base Research module.

```
mise install                         # once per clone: .NET 10 SDK and Godot 4.7.2-stable .NET (godot-mono)
# Art under src/Ariel.Rules/World/art/ uses Git LFS; run `git lfs pull` after cloning.
mise run test                        # default suite; excludes E2E and extractor tests
mise run test:e2e                    # E2E simulation tests
mise run test:extractor              # source extraction and emitted-content tests
dotnet test Ariel.slnx                 # all tests, including E2E and extractor tests
mise run start:game                  # build the optimized client and start it
mise run start:game:debug            # the plain Debug client, for a debugger
```

For gameplay and renderer details, see
[src/Ariel.Godot/README.md](src/Ariel.Godot/README.md). For screenshot and visual-debug
workflows, see [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md). To look at terrain by
hand instead of capturing it, start an inspection window with
`mise run shot -- --inspect --stage world --clean --scenario <absolute path>`, then pan
with WASD, turn with Q and E, and tilt with Z and X.

`godot-mono` is a mise shim for `github:godotengine/godot@4.7.2-stable`
(`Godot_v4.7.2-stable_mono_linux_x86_64.zip`, renamed). Mise resolves it only from
inside this repo, and mise sets `DOTNET_ROOT` for it. Without `DOTNET_ROOT`, Godot
cannot find the .NET host and does not exit.

Smoke test (after `mise run build:game`; exits 0 after 200 frames):
`godot-mono --headless --path src/Ariel.Godot --quit-after 200`

To render without a window on the desktop on Linux, use the capture tasks (`mise run shot`),
or run a command on a private display with `tools/private-display.sh`: headless `weston` on
the GPU, else `Xvfb` with software rendering.

Mods are DLLs (plus `data/*.json`) in a `mods/` folder next to the client or in the user
data folder. The game ships its main mods in `mods/`, loaded by default, and its optional
mods in `optional-mods/`, off until enabled; both lists live in `build/Mods.props`, the
one place every host (the game, the tests and the tools) reads them from. Mod DLLs reference only `Ariel.Core`, `Ariel.Rules`, `Ariel.Ai` and other
mods' published API assemblies, never Godot types; visuals ship as data (`.pck` packs, plain
assets). A mod teaches the standard computer player its feature by registering an
`IAiPlanner` (see "Computer players" in [docs/DESIGN.md](docs/DESIGN.md)); a whole new
computer player implements `IPlayerAI`. A mod publishes an API for other mods by shipping an
assembly marked `[assembly: ModApi("<mod id>")]` and naming it in `mod.json` as `"api"`,
as the Trade mod does with `Ariel.Mods.Trade.Api`; every feature mod with
services publishes one, and so does every mod that keeps its own rows about base
definitions (content attachments, see [docs/content-schema.md](docs/content-schema.md)). The base game never references a mod's API: when its rules need an
answer from a feature, it owns a small seam that the mod answers (see "Mod APIs" in
[docs/DESIGN.md](docs/DESIGN.md)). A mod asks AI cities to build what its feature needs
through `IProductionWishes`, and adjusts what the AI thinks resources, buildings, units,
technologies and civics are worth through `IAiValuer<TSubject>` (see "Valuers"). Any mod can add kinds of memory between leaders in
`data/memory-kind.json`; the base game records and fades them (see "Relations"). A mod adds
interface the same way, without touching the client: it registers screens (with a top-bar
button), city screen rows, top-bar summary items, encyclopedia categories and notifications
that describe what to show, and the client draws them in its own skin (see "Mod screens").

### Environment variables

- `ARIEL_MODS`: path to an additional mods directory.
- `ARIEL_TRACE_STARTUP`: set to `1` for startup phase timings.
- `ARIEL_CONTENT_SOURCE`: path to source extraction data for extractor tests.

## Documentation

- **[docs/DESIGN.md](docs/DESIGN.md)**: Architectural design, core principles
  (a linked-in base game extended by mods), and subsystem contracts.
- **[docs/ROADMAP.md](docs/ROADMAP.md)**: Single source of truth for project roadmap:
  what is done (implemented systems and mechanics) and what needs to be done.
- **[docs/ESPIONAGE.md](docs/ESPIONAGE.md)**: Espionage rules, passive intelligence
  tiers, counter-espionage, and spy operations.
- **[docs/RESEARCH.md](docs/RESEARCH.md)**: Research formulas, calendar progression,
  technology trading gates, and research options.
- **[docs/MESH-WORKFLOW.md](docs/MESH-WORKFLOW.md)**: How map models are made: concept
  pictures to Blender models, generated rocks, and the checks in the game.

## Operational benchmarks

Run `mise run benchmark` to measure world generation/setup, a fifty-city turn, and
eight-player AI decisions at turn 100. Run
`dotnet run --project tools/Ariel.Benchmarks/Ariel.Benchmarks.csproj --configuration Release -- --terrain`
to benchmark CPU terrain meshing and scatter planning across standard, huge, and
gigantic maps. The console suite prints single-sample timings and result counts without
pass/fail thresholds. It reports AI preparation separately from decision time. Content
loading is outside the measurements. The first sample includes JIT costs. Compare
results on the same machine and build configuration.

The benchmark project is outside `Ariel.slnx` and has no test-framework dependency.
Regular `dotnet test` runs retain world correctness and AI simulation assertions,
without timing budgets.

## E2E tests

Long-running whole-game simulations use the `E2E` category. Run them with
`mise run test:e2e`. They are excluded from the default suite.

## Extractor tests

Tests that validate source extraction and generated content use the `Extractor`
category. Run them with `mise run test:extractor`; they are excluded from the default
suite. Run extractor tests when the source assets or importer change.

## Content

The `data/` folders are maintained by hand. `tools/Ariel.ContentImport` first produced
them and is now disabled.

## 3D terrain and nature art

The game features continuous 3D blended terrain with height blending, seamless textures,
and scattered 3D nature props:

- **Terrain textures:** Prepared using
  `tools/art/terrain_textures.py --selection <selection.json>`. The script creates
  seamless 1024×1024 RGBA textures with Lanczos resizing, smoothstep cross-feathers,
  pinned edge matching, and periodic Gaussian-subtracted height in the 8-bit alpha
  channel. Texture prompts, candidate selections, and post-processing details are
  documented in [tools/art/terrain_report.md](tools/art/terrain_report.md).
- **Scatter models:** Converted from the nature pack using
  `blender --background --python tools/art/convert_nature.py -- --source <dir>` based on
  the set mappings in [tools/art/nature_sets.json](tools/art/nature_sets.json). The
  converter simplifies geometries to strict triangle budgets (1,500 for trees, 300 for
  small props), embeds optimized albedo textures, sets alpha-cutoff masks, and writes
  snow-tinted variants as documented in
  [tools/art/nature_report.md](tools/art/nature_report.md).
- **Improvement models:** Modelled in Blender by `mise run art:improvements-blender`
  (`tools/art/improvements_blender/`, one module per group) and written to
  `src/Ariel.Rules/World/art/models/<improvement id suffix>.glb`. Each top-level node is one
  part that the client seats on the ground of the tile; a part named `ground*` tilts to
  the slope. Every other part gets a soft earth patch draped on the ground under its
  footprint (its vertices at or below 0.06), unless it is named `nodecal*`; patches on
  water are skipped. An improvement with a model drops its map icon and clears scatter
  props from its tile, unless the model's scene extras say `"clear": "centre"` (camps
  and lumbermills among trees).
- **Blender improvement models:** The farming, forestry, settlements (cottage to town),
  extraction, military, landmark, industry and water groups are modelled in Blender by
  `mise run art:improvements-blender` (`tools/art/improvements_blender/`: the runner
  `run.py`, one module per group, the modelling kits `kit_farm.py`, `kit_town.py` and
  `kit_works.py`, and the shared `surface.py`), each after a generated reference sheet in
  `tools/art/sources/improvements/<group>/`. They keep the GLB contract above and add a
  surface kind per face in the vertex colour alpha (the table in `surface.py`) and a baked
  ambient occlusion in the colour; the scene extra `"shader": "improvement"` draws them
  with `shaders/improvement.gdshader`, using the wall textures and the improvement
  textures in `src/Ariel.Godot/Improvements/` (`mise run art:improvement-textures`). A
  part named `cover_<texture>` is a flat patch draped over the tile and painted with
  `src/Ariel.Godot/Improvements/<texture>.png` (`mise run art:cover-textures`): the
  farm's crop fields, the winery's and plantation's rows.
- **Resource models:** Generated by `mise run art:resources` (`tools/art/resources/`:
  minerals, crops, fruit, land animals, sea life and sites). A land animal (`beasts/`)
  is sculpted as one skin and drawn on a simple smooth mesh, whose painted texture and
  normal map are baked from the sculpt (`hide.py`); its scene extra `footing` gives its
  feet, so the client keeps its body rigid on a slope and brings each leg to the ground
  (`ImprovementRenderer.Footing.cs`), and `reach` states the reach it is fitted to a
  corner or a pen by, more than it has, so it stays small there too. Each map resource
  (every bonus that some terrain or feature may carry; manufactured goods have none)
  gets a GLB at `src/Ariel.Rules/World/art/models/<bonus id suffix>.glb`, for example
  `wheat.glb` for `world:wheat`. A resource fills the tile's centre until something is
  built there, then moves, smaller, to a spot toward a tile corner (`BonusSpot` in
  `src/Ariel.Client.Core/Terrain/BonusSpot.cs`), skipping spots near a
  river, across the shore or on a steep face. An improvement whose scene extra
  `centreRoom` leaves an open middle (the fishing and whaling boats) keeps the resource
  at the centre, scaled to fit. Sea resources float at sea level. A model's scene
  extra `effects` adds moving steam, tar or gas bubbles or an oil slick, drawn by shaders
  (`ImprovementRenderer.Effects.cs`). The resource icons remain as the resource overlay. Preview them with
  `--scenario tools/shots/scenarios/resources.json --world small`.
- **Procedural trees:** The map's trees and undergrowth (the forests' firs, spruces, young
  firs, shrubs and rare red maples, snowy firs, dead trees, rainforest giants, coconut and
  date palms, ferns, bananas and jungle shrubs) and the modern city's park trees are grown
  by `mise run art:trees` (`tools/art/trees/`) and `mise run art:city-towers`. A species
  is a set of branch-growth parameters; each variant grows from its own seed into bark
  tubes and a few large toon-shaded crowns (toothed cone tiers for conifers, low toothed
  domes for broadleaves and shrubs) or frond cards for palms and ferns, which read cleanly
  at map distance. The client draws their painted colours ungraded. Preview them with
  `mise run art:trees -- --preview DIR`.
- **Attribution:** The remaining 3D nature scatter models (rocks, swamp grass and plants,
  the oasis bush) are based on the *Ultimate Stylized Nature* pack by Quaternius,
  dedicated to the public domain under the CC0 1.0 Universal Public Domain Dedication. The
  procedural trees' branch growth is ported from
  [ez-tree](https://github.com/dgreenheck/ez-tree) by Daniel Greenheck, under the MIT
  License (notice in `tools/art/trees/growth.py`).
  The rocks of the mines are arranged from *Rocks1 (AssetPack2)*, under a royalty-free
  license: "Free to use for all Commercial and Non-Commercial purposes", as its download
  page states. The pack's original files are not in this repository; rebuilding those
  models needs them in the folder that `ARIEL_ART_PACKS` names
  (`~/.local/share/ariel/art-packs` when it is not set).
- **Screenshots:** A visual showcase of the 3D blended terrain, mountain ridges, and
  feature scatter is captured in
  [docs/screenshots/terrain.png](docs/screenshots/terrain.png).
