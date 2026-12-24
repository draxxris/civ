# Screenshots & Visual Inspection

All ways to capture, plot, and preview the game and its 3D assets—via `mise` tasks. For the full list of Godot client CLI switches, see `src/Ariel.Godot/README.md` (`src/Ariel.Godot/Debug/DebugOptions.cs`).

## Overview

```mermaid
flowchart LR
    InGame["mise run shot (Godot + weston or Xvfb)"] --> Sheet["shot:sheet / shot:compare"]
    Scen["Scenario JSON"] --> Map2D["shot:map (2D hex plan)"]
    Scen --> Mesh2D["shot:mesh (2D triangle plot)"]
    World["world:dump"] --> World2D["world:map (2D world PNGs)"]
    Glb["GLB Models"] --> Blender["art:preview-glb / art:resource-sheet / shot:models"]
```

---

## 1. In-Game Screenshots (`mise run shot`)

`mise run shot` runs `build:game` (skipped automatically when C# sources are up to date), and launches `godot-mono` via `tools/shots/shot.sh` on a private display (`tools/private-display.sh`, avoiding Wayland's ~1 fps background-window throttling). The display is a headless `weston` with Xwayland, so the game renders on the GPU, or `Xvfb` (CPU rendering) when there is no GPU or weston is missing or does not start. `ARIEL_DISPLAY=weston|xvfb|desktop` forces one; use `desktop` (or `ARIEL_SHOT_DESKTOP=1`) to watch on your desktop display.

```sh
# Single capture
mise run shot -- --focus hills --clean --pitch 30 --distance 9 --size 1280x720 \
  --out-dir /var/tmp/ariel/shots --screenshot hills --frames 3 --stats

# Registered UI screen + clicking controls
mise run shot -- --stage game --world tiny --opponents 1 --open-screen diplomacy \
  --press partner:1,give:Gold:more --screenshot /var/tmp/ariel/shots/deal.png --frames 3

# Interactive inspection (no capture; WASD/arrows pan, Q/E yaw, Z/X pitch, wheel zoom)
mise run shot -- --inspect --stage world --clean \
  --scenario tools/shots/scenarios/cliffs-land-ramp.json --focus-tile 10,10 \
  --yaw 0 --pitch 20 --distance 6
```

Key flags:
- `--size WxH`: Sets the private display and Godot viewport resolution (e.g. `1280x720`, `2560x1440`).
- `--shots <poses.json>`: Captures multiple poses in one launch (`name`, `focus`, `focusTile`, `pitch`, `yaw`, `distance`, `terrainDebug`, `wireframe`; omitted fields carry over). First pose waits `--frames` (default 60; 30 for scenes; pass `--frames 3` for fast captures); subsequent poses wait `--pose-frames` (default 1). PNG encoding runs asynchronously on background threads.
- `--focus hills|forest|jungle|road|peak|river|city` or `--focus-tile col,row`.
- `--pitch`, `--yaw`, `--distance` (defaults: 62, 0, 18).
- `--clean`: Hides HUD, tooltips, hover, paths, units, cities, and labels.
- `--overlays yields,grid,borders`: Enables exact map overlays.
- `--terrain-debug relief|bands|slope|lattice|cavity` (or `--wireframe`).
- `--tuning Key=val,...`, `--tuning-file file.json`, `--scatter-density-scale F`, `--scatter-keep tree=F,other=F`: Live overrides without rebuilding.
- `--stats`: Writes `<name>.json` (prop counts, triangle counts, height stats, FPS) beside each PNG.

### Animation clips (`mise run shot:anim`)

Records each file in `tools/shots/anim/` (a scenario plus an `anim` script, see `src/Ariel.Godot/Debug/DebugAnimation.cs`)
with Godot's movie maker at 30 fps, as looping H.264 MP4s in a close and a gameplay-zoom view, under
`/var/tmp/ariel/shots/anim/`. A scripted battle or move is staged, not decided by the rules.

```sh
mise run shot:anim                                   # every clip, both views
mise run shot:anim -- frigate_death --view close     # one clip, one view
```

### Post-Processing
- **Contact sheet**: `mise run shot:sheet -- --out /var/tmp/ariel/sheet.png [--cols N] [--width PX] [--label] <dir|pngs...>` (`tools/shots/sheet.py`).
- **Side-by-side diff**: `mise run shot:compare -- before.png after.png diff.png` (`tools/shots/compare.sh`).

### Scenarios (`--scenario`)

Scenario JSON files (`src/Ariel.Client.Core/DebugScenario.cs`, examples in `tools/shots/scenarios/`, pose lists in `tools/shots/poses/`) build a clean, scene-sized map (bounding box + margin, no wrapping, no opponents, all tiles visible). Add `--world tiny` to overlay the scenario on a generated world instead.

- `fill` / `tiles`: `terrain`, `kind`, `height`, `feature`, `bonus`, `improvement`, `route`, `river`, `cliff`, `lake`, `owner` (`null` clears generated ownership), `disrepair` (`"route"`, `"improvement"`, `"route, improvement"`, or `""`).
- `roads`: Point arrays or objects with `path`, `route` (or per-point `routes`), and optional `"disrepair": true`.
- `city`: `{"owner": 0, "name": "Testburg", "population": 5, "era": "modern", "buildings": ["cities:walls"]}` (`cities:high_walls` for higher tier; walls stay visible with `--clean`).
- `techs`: Array of full tech IDs granted to the local team.
- `clearUnits` / `units`: `[{"at": [7, 5], "type": "warrior", "owner": 2, "health": 40, "count": 2}]`.

---

## 2. 2D Hex Map & Mesh Plotters (No Godot Render)

Fast headless Python/Pillow plotters for inspecting layouts and geometry without booting Godot.

### Scenario Plan View (`mise run shot:map`)
`tools/shots/scenario_map.py` draws scenario JSONs as top-down hex plans with tile coordinates (`col,row`), terrain colors, relief (`T` forest/jungle, `C` city, `H` terraced flat, faint triangle for hills), rivers, cliffs, roads, and `validate` rule warnings.

```sh
mise run shot:map -- tools/shots/scenarios/*.json --out /var/tmp/ariel/maps
```

Options: `--world`, `--size WxH`, `--full-map`, `--no-coords`, `--hex PX`.

### Triangle-by-Triangle Mesh Plot (`mise run shot:mesh`)
`tools/shots/mesh_plot.py` invokes `tools/Ariel.MeshPlot` (running the game's actual C# terrain, river, and waterfall meshers) and plots the exact triangles from straight above—useful for debugging seams, kinks, and water placement without textures.

```sh
mise run shot:mesh -- tools/shots/scenarios/waterfalls.json --focus 9,9
mise run shot:mesh -- tools/shots/scenarios/waterfalls.json --focus 9,9 --fall --radius 0.4 --layers river,falls,courses
mise run shot:mesh -- --world standard --opponents 1 --seed 42 --focus 62,36
```

Layers (`--layers`): `terrain`, `tiles`, `river`, `falls`, `courses`, `lips`. Outputs go to `/var/tmp/ariel/mesh/` unless `--out` is set.

### Generated World Maps (`mise run world:map`)
Generates worlds headlessly via `tools/Ariel.WorldDump` and renders PNGs, per-generator contact sheets, an overview sheet, and `stats.json` via `tools/shots/world_map.py` (sharing `tools/shots/hexmap/` with `scenario_map.py`).

```sh
mise run world:map -- --generator all --world standard --seeds 1-9 --out /var/tmp/ariel/worlds
mise run world:map -- --generator world:continents --seeds 1-3 --option continents=5
mise run world:map -- --generator world:continents --seeds 1-3 --tuning /var/tmp/ariel/tune.json
mise run world:dump -- --list
```

Options: `--generator ID|all`, `--world duel..gigantic`, `--seeds 1-9|1,4,7`, `--players N`, `--option ID=VALUE`, `--tuning FILE.json`, `--hex PX`, `--width PX`, `--sheet-cols N`, `--sheet-width PX`, `--no-sheets`.

---

## 3. Blender Model Previews & Sheets

All Blender tasks run through `tools/art/blender.sh` (which detects Blender's bundled `numpy` or caches a version-matched install once in `/var/tmp/ariel/blender-deps/`).

- **Arbitrary GLB 4-angle preview (`mise run art:preview-glb`)**: Renders one or more `.glb` files from 4 angles (front, 3/4, side, top) into one contact sheet in a single Blender process. Uses Workbench by default (~2s); pass `--cycles` for denoised Cycles.
  ```sh
  mise run art:preview-glb -- src/Ariel.Rules/World/art/models/cow.glb --out /var/tmp/ariel/cow-preview.png
  ```
- **Resource/improvement reference sheet (`mise run art:resource-sheet`)**: Renders near + gameplay-zoom panels on plain grey (`tools/art/resources/sheet_blender.py`). Pass `--fast` for Workbench (~4s); default is denoised Cycles at 24 samples (`--samples N`, `--no-denoise`).
  ```sh
  mise run art:resource-sheet -- cow /var/tmp/ariel/cow.png --fast
  ```
- **Unit 5-view sheets (`mise run shot:models`)**: Renders 5 views, composite sheet, and metadata JSON for unit GLBs (`--units NAME ...`).
- **Inline builder previews**: `art:improvements-blender`, `art:city-buildings`, `art:city-props`, `art:city-towers`, and `art:trees` accept `--preview DIR` to render Workbench previews alongside export.

---

## 4. UI Widget Gallery

Skinned controls without loading mods:

```sh
mise run start:ui-gallery    # Interactive gallery of all skinned controls
mise run start:ui-replica    # Reference-sheet layout at scale 3 (1672x1000)
```
