# Ariel Godot Client

## Build & Run

Run from the repository root:

```sh
mise run start:game          # JIT-optimized client (ArielOptimized=true)
mise run start:game:debug    # Plain Debug client for debugging
```

`build:game` compiles into separate `*-optimized` folders so `mise run test` never
overwrites it, and uses `mise` `sources`/`outputs` to skip no-op rebuilds. Both client
variants deploy into `.godot/mono/temp/bin/Debug`, which is where
`godot-mono --path src/Ariel.Godot` loads from.

## Mod Discovery & Loading

The build copies shipped mods (`build/Mods.props`) into `mods/<Name>` and
`optional-mods/<Name>` (DLL, `mod.json`, data, art). The client merges manifests across
roots and freezes loaded content once. For duplicate manifest IDs, the highest-priority
root wins and replaces the entire mod (no partial file merging):

1. `ARIEL_MODS` directory (if set)
2. `user://mods` (`OS.GetUserDataDir()`)
3. Bundled `mods/` (beside client assembly → `AppContext.BaseDirectory` → `res://mods`)
4. Bundled `optional-mods/` (same three locations)

### Mod Manager & Profile

- Interactive launches open **Mods** before loading assemblies. Choices save to
  `user://mod-profile.json` by manifest ID.
- Required dependencies and content providers auto-select; dependency cycles, missing
  providers, or invalid winning manifests block Continue.
- With no profile, all installed mods start enabled except bundled optional mods.
  Changing mods after catalog load requires a restart.
- Unattended runs (`--screenshot`, `--shots`, `--scenario`, `--inspect`, `--fps-probe`,
  `--mp`, `--skip-mod-manager`, or an in-game `--stage`) bypass the UI but still honor
  `user://mod-profile.json` (exiting 1 on invalid profiles). Use `XDG_DATA_HOME` for
  isolated runs.

### Environment Variables

- `ARIEL_MODS`: Extra mod discovery root.
- `ARIEL_TRACE_STARTUP=1`: Print startup phase timings to stderr.
- `ARIEL_GRAPHICS`: Path to a preferences JSON whose `Graphics` section overrides
  defaults in unattended runs.
- `ARIEL_AUDIO=1`: Enable audio in unattended runs (silent by default).

## Local Preferences (`user://preferences.json`)

Machine-local settings (excluded from saves, hashes, and multiplayer):

- **Parallel AI planning** (`ParallelAiPlanning`, default `false`): Speculative multi-AI
  planning waves; identical outcomes.
- **Audio**: `MasterVolume` (80), `MusicVolume` (60), `EffectsVolume` (80),
  `InterfaceVolume` (60). See `docs/AUDIO.md`.
- **Graphics**: Shadows (`Off`/`Low`/`High`), Scenery (`Sparse`/`Normal`/`Dense`),
  Fog/clouds, Glow, Render scale (`50`–`100%`, FSR below 100%), AA
  (`Off`/`FXAA`/`MSAA 2x`/`4x`), Windowed/Fullscreen, VSync. Unattended runs ignore
  saved graphics unless `ARIEL_GRAPHICS` is set.

## Controls

- **Camera**: `WASD`/arrows or middle-drag to pan, mouse wheel to zoom (distance 6–44),
  `Q`/`E` to yaw, `Z`/`X` to pitch (5°–89°).
- **Units & Cities**: Left-click to select (cycles stacks), right-click to move/attack,
  `Tab` next awake unit, `B` found city, `F` fortify.
- **Panels & Turn**: `R` research, `C` civics, `Enter`/`Space` end turn, `Esc` close
  panel / clear selection / menu.

## UI Skin & Widget Gallery

Stock controls use the painted-brass skin in `Skin/` (reference:
`docs/references/ui.png`, font: Noto Serif in `Fonts/`). `Ui.InstallTheme` merges
`Ui.Theme` into Godot's default theme so CanvasLayer and 3D-child panels inherit it
automatically.

Key components: `BrassPainter` (9-slice beveled plates), `ScrapedPaint`
(pitted/scratched overlay), `BrushedStyleBox` (1:1 tiled overlay with
per-control/per-row offsets), `ListRim` (border drawn over scrolled `ItemList` rows),
`BackdropStyleBox` (3-layer non-repeating background), and `SkinCache`
(`user://skin-cache/v<Version>/x<scale>/`).

```sh
mise run start:ui-gallery    # All skinned controls in every state (no mods)
mise run start:ui-replica    # Reference-sheet layout at scale 3 (1672x1000)
```

## Idle gestures

A standing unit now and then does one thing. `Idle/IdleScheduler.cs`, one per unit,
waits a few seconds, picks one of the unit's gestures by weight (never the same twice
running where it has more than one), plays it to the end and waits again; moving,
turning, fighting or dying cancels it and its parts ease back. A unit off the screen
starts none. Ambient motion (rotors, radar, hover bob, exhaust puffs, funnel smoke) is
not a gesture.

| Gesture                                                                                                                                                                                                                      | Units                                                                                                | Code                      |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------- |
| Turret turns and barrels lift                                                                                                                                                                                                | `turretAnimation`                                                                                    | `TurretRig.Gesture`       |
| One track carriage pitches nose down                                                                                                                                                                                         | `carriage_*` meshes                                                                                  | `Idle/CarriageGesture.cs` |
| Lean, gun lift or foot shift (or several)                                                                                                                                                                                    | legged, with `modelIdle`                                                                             | `WalkRig.Idle.cs`         |
| Front wheels steered and straightened                                                                                                                                                                                        | a `puff_*` marker and wheels                                                                         | `Idle/SteerGesture.cs`    |
| Ship's turrets train about, raise their barrels, or all train to one side                                                                                                                                                    | ships with `turret_*` nodes                                                                          | `Idle/ShipGunGesture.cs`  |
| Missile hatches open; a periscope rises as the boat settles; a carrier's elevator rides down; the close-in guns swing and spin; a signal lamp blinks; bolt throwers train round, each its own way; oars take a stroke or two | ships with `hatch_*`, `periscope_*`, `elevator_*`, `ciws_*`, `lamp_*`, `ballista_*` or `oar_*` nodes | `Idle/ShipGestures.cs`    |

A ship's turrets keep inside arcs measured from its model (`Ships/ShipTurretArcs.cs`):
the barrels (`barrel_N`, a child of `turret_N`) are raised and swung out until they
would meet the hull, its fittings or another gun house. Rigging too thin to be seen does
not count. An art script makes the barrels a part of their own with
`ship.elevating(pivot)`.

To add one, derive from `Idle/IdleGesture.cs` (or `PoseGesture` for one that goes into a
pose, holds and undoes it) and add it to the list in `UnitActor`'s constructor, only
where the model has its parts.

## Ship animations

A unit with `shipAnimation` in its data is moved by `Ships/ShipRig.cs`: an idle bob,
turning, a wake under way, its attack (`Ships/ShipAttackStyle.cs`) and sinking. Effects
are CPU-driven MultiMesh pools (`Ships/SeaEffects.cs`), not GPU particles, so they also
render on llvmpipe.

| `attack`    | What it shows                                          |
| ----------- | ------------------------------------------------------ |
| `none`      | unarmed: no blow of its own                            |
| `arrows`    | a volley from the near side                            |
| `broadside` | the near side's guns, black-powder smoke               |
| `guns`      | turrets and fixed guns, arcing shells                  |
| `railgun`   | a charge glow, then a fast rod and its streak          |
| `torpedo`   | a track of white water and bubbles, then a tall column |

`sinking` is `capsize`, `founder` or `dive` (submarines). The model supplies the moving
parts by node name, written by the builder in `tools/art/units/`:

| Node                                                                               | Used for                                                                                                                       |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `muzzle*` (empty, `Ship.marker`)                                                   | where arrows and guns leave from; its side of the hull picks the near side. Guns all set in the bows make the ship fire bow-on |
| `turret_N` with `muzzle*` children                                                 | trained on the target; rests the way its muzzles point                                                                         |
| `oar_left_N`, `oar_right_N`                                                        | rowed under way, each about its own pivot (the oarlock)                                                                        |
| `hatch_N` with a `swing` child (`ship.hatch_lid`)                                  | opened while idle, about the axis the child's position names                                                                   |
| `periscope_N`, `elevator_N` with a `travel` child (`ship.moving`, `ship.cut_deck`) | raised or lowered while idle, by the child's position                                                                          |
| `ciws_N` with a `gatling_N` child (`ship.ciws`)                                    | swung about the upright and spun while idle                                                                                    |
| `lamp_N`, `lantern_N` (empty; `ship.searchlight`, `ship.stern_lantern`)            | a lamp blinked while idle; a lantern's flame, always lit                                                                       |

Every ship that lies still has foam round its hull (`Ships/ShipLapping.cs`,
`shaders/ship_lap.gdshader`): the coast's own surf (`shaders/surf.gdshaderinc`), fed
with the distance to the hull's waterline. It fades out as the ship gets under way. Tile
models in the sea (scene extra `water`) get the same foam, narrower, round each part
that cuts the surface (`ImprovementRenderer.Lapping.cs`, `shaders/tile_lap.gdshader`);
foam is never modelled into them.

The wake follows the outline the hull cuts in the water (`Ships/ShipWaterline.cs`,
measured from the triangles), so it starts at the stem whatever overhangs it. Parts
named `oar_*`, `sail*`, `flag*` and `propeller*` are left out of that outline; the hull
must reach below the water (`ModelDraft`). An oar's blade is taken to be the end
furthest outboard of its pivot, and splashes where it goes in at the start of each
stroke.

A new way of fighting is a new `ShipAttack` value and style. `mise run shot:anim`
records review clips.

## Unattended CLI Switches (Screenshots & Smoke Checks)

Pass switches after `--` (e.g. `mise run shot -- <switches>`). `LaunchPlan`
(`src/Ariel.Client.Core/LaunchPlan.cs`) routes unattended runs straight to the requested
stage without building intermediate screens.

### Capture & Output

- `--screenshot <path|name>`: Capture one PNG and quit (bare names go to `--out-dir`).
- `--screenshots`: Run the full built-in stage tour into `docs/screenshots/` (UI stages
  under `gui/`).
- `--shots <file.json>`: Capture multiple poses in one launch (`name`, `focus`,
  `focusTile`, `pitch`, `yaw`, `distance`, `terrainDebug`, `wireframe`).
- `--anim <file.json>`: Play the file's scripted moves and battles over the `--scenario`
  scene (`Debug/DebugAnimation.cs`), hide the HUD and quit. `mise run shot:anim` records
  the clips in `tools/shots/anim/` with it.
- `--inspect`: Open directly into the scene with all switches applied and stay open for
  manual camera control.
- `--out-dir <dir>`: Output directory (default `docs/screenshots`).
- `--stage <name>`: `setup`, `map`, `map-city`, `city`, `research`, `civics`, `path`,
  `world`, `terrain`, `rivers`, `peak`, `wrap`, base dialogs (`conquest`, `pedia`,
  `techtree`, `load`, `menu`, `settings`), or a registered screen (`diplomacy`,
  `corporations`, `espionage`, `events`).
- `--open-screen <id>` / `--press <id>[,...]`: Open a registered screen (meeting rivals
  first) and click controls by element ID.
- `--overlays yields,grid,borders`: Set exact map overlays.
- `--minimap political,cities,resource=world:iron`: Show exactly these minimap views and
  layers; `--minimap-large`, `--minimap-resources` open the large map and the resource
  list.
- `--frames N`: Ready frames before capture (default 60; 30 for scenes; 90 for stage
  tour).
- `--pose-frames N`: Frames between `--shots` poses (default 1).
- `--stats`: Save `<name>.json` (scatter counts, triangles, height ranges, FPS)
  alongside each PNG.
- `--fps-probe`: Huge-map benchmark (VSync off, 1600×900, default & max zoom-out, 120
  warmup + 300 sampled frames).

### World & Scenario Setup

- `--world <size>`: `duel`..`gigantic`.
- `--map-generator <id>`: `continents`, `inland_sea`, `king_of_the_hill`,
  `great_plains`, `earth`, `europe`, etc.
- `--setup-tab map`: Open the setup screen's Map tab.
- `--seed N` (default 1), `--opponents N` (default 3), `--turns N`, `--reveal`.
- `--scenario <file.json>`: Load a hand-made scene
  (`src/Ariel.Client.Core/DebugScenario.cs`). Sizes the map to the scene's bounding box
  \+ margin unless `--world` is given; clears generated terrain/units and reveals all
  tiles. Validate cliff/height rules with `mise run validate -- <file>`.
- `--dump-scenario <file.json>`: Dump the current map as a replayable scenario JSON.
- `--save-to <file.json>` / `--load-save <file.json>`: Save or load a game after launch.

### Camera, Debug & Tuning

- `--focus hills|forest|jungle|road|peak|river|city` or `--focus-tile col,row`.
- `--pitch DEG` (5–89, default 62), `--yaw DEG` (default 0), `--distance N` (1–120,
  default 18), `--zoom D`, `--clean`.
- `--terrain-debug <mode>` / `--wireframe`: `0`/`normal`, `1`/`weights`, `2`/`hidden`,
  `3` colour, `4`/`relief`, `5`/`bands`, `6`/`slope`, `7`/`lattice` (`--wireframe`),
  `8`/`cavity`.
- `--tuning Key=val,...`, `--tuning-file <file.json>`, `--scatter-density-scale F`,
  `--scatter-keep tree=F,other=F` (defaults `0.667`, `0.5`).

## Rendering Architecture & Limits

- **Terrain**: 4×4-tile chunks of lit 3D heightfields with three horizontal copies for
  east-west wrapping. Per-tile data textures drive fog, clouds, borders, hover, and
  work-tile overlays without mesh rebuilds. Only modified chunks rebuild on world
  changes.
- **Coasts & Rivers**: Per-biome shores (`shaders/shore.gdshaderinc`) blend softly into
  translucent water (`shaders/water_surface.gdshaderinc`). River channels smooth along
  hex corners (`RiverNetwork`), end in lobed ponds when terminating on land, and carve
  flat-bottomed valleys.
- **Routes**: Draped ribbons (`shaders/road.gdshader`) for ground routes, 3D
  viaducts/decks (`RouteProfile`, `RailBed`, `MapRenderer.RouteParts.cs`) for
  railroads/maglev/jumplane, and per-type river bridges.
- **Models**: Improvements and revealed resources with `.glb` files in their mod's
  `art/models` render as 3D parts seated on terrain (`BonusSpot`). City walls
  (`CityWallPlan`, `wall_masonry` shader) form irregular outlines over valid ground and
  show the highest completed tier.
- **Known limits**: Unit stacks display one representative icon + count; explored tiles
  outside sight dim without storing historical terrain snapshots; unavailable production
  lists cap at 40 entries per category; go-to orders are session-only.
