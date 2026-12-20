# Client

## Build and run

Run these commands from the repository root:

```sh
mise run start:game          # builds the optimized client, then starts it
mise run start:game:debug    # the plain Debug client, for a debugger
```

`mise run build:game` builds the client with JIT optimization on (`ArielOptimized=true`,
see `Directory.Build.props`). That variant builds the libraries and mods it references
into `bin/Debug-optimized` and `obj/Debug-optimized` folders of their own, apart from
the Debug build that `mise run test` makes. `mise run build:game:debug` builds the plain
Debug client. The engine loads assemblies from one folder only,
`.godot/mono/temp/bin/Debug`, so each build task puts its variant there, and `godot-mono
--path src/Ariel.Godot` runs whichever was built last.

The build copies the shipped mods (`build/Mods.props`) into the client output
directory: the main mods under `mods/<Name>` and the optional mods under
`optional-mods/<Name>`. Each folder contains a DLL, `mod.json`, data, and available art. The
client reads these manifests before it loads mod assemblies. After selection, the client
loads the selected mods and freezes their content once. The client does not reference
the legacy ruleset assembly.

The client merges manifests from all available mods directories. Missing directories are
harmless. Mods must supply compatible manifests and all required content providers.

For each stable manifest ID, the first copy in this priority order wins:

1. The optional `ARIEL_MODS` directory.
2. The `mods` directory inside `OS.GetUserDataDir()` (`user://mods`).
3. Bundled candidates, in this order:
   - `mods` beside the client assembly.
   - `mods` inside `AppContext.BaseDirectory`.
   - The project directory `res://mods`.
4. Bundled optional candidates, in the same three locations under `optional-mods`.

Equivalent paths, including directory links, count as one root at their highest
priority. Within one root, ordinal folder order resolves duplicate IDs. Bundled
candidate order resolves ties between bundled roots. The output list uses ordinal
manifest ID order.

A winning copy replaces the entire mod: its manifest, assembly, data, and art. The
client never fills missing files from a losing copy. Only the winning manifest supplies
dependencies and content references. Unrelated IDs from lower-priority roots remain
available. `ARIEL_MODS` adds or replaces mods by ID. It does not hide other installed
mods. The engine-free `GameCatalog.Load(string)` API still loads one directory without
these host search rules.

## Mod manager

1. Start the client normally to open **Mods** before any mod assembly loads.
2. Select the mods that you trust.
3. Select **Continue** to save the profile and open game setup.

Each row shows the mod name, version, stable ID, selection state, chosen source, and
full source path. For duplicate IDs, the row also lists overridden sources and paths.
Those copies do not load. Required dependencies and content providers enter the
selection automatically. The **Required by** text explains each requirement. To disable
a required mod, first disable the mods that require it. Content references can form
cycles. Ordered dependencies cannot form cycles. Missing providers and dependency cycles
block Continue until you correct the selection. Invalid manifests appear as diagnostics
with their full paths. Other valid mods remain selectable. An invalid winning manifest
reserves every readable ID, even when metadata after the ID has a syntax error. The
reserved IDs stay visible as blocked sources. The client does not substitute
lower-priority code. To continue, repair the manifest or disable those IDs and the mods
that require them. An invalid lower-priority copy does not block a valid winner. If no
ID is readable, the client reports the invalid folder but cannot associate it with an
installed ID.

The profile is `user://mod-profile.json` in the Godot user-data directory, separate from
saved games. It stores explicit choices as manifest IDs, not folder names. With no
profile, every installed mod starts selected except the bundled optional mods, which
stay off until you enable them; a user or `ARIEL_MODS` copy of a bundled optional mod
stays off too. With a profile, new mods stay
disabled unless another selected mod requires them. Missing saved IDs remain visible
until you disable them or reset the selection. A broken profile blocks Continue. Each
reset button (default mods, enable all, disable all) replaces its choices without silently enabling mod code. The client saves
the profile before it loads assemblies. A save error leaves the manager open.

Mod selection controls which code loads. Game options control features within the loaded
ruleset. Card Research and Tech Tree remain default-off game options even when their
mods load.

Game setup offers **Mods (restart required)** after the catalog loads. This manager
saves the next selection and quits. Start the client again to apply that selection. It
does not unload assemblies or rebuild the active catalog. A load error also returns to
this restart-only manager because some assemblies can remain in memory. A
dependency-valid selection can still lack the content for game setup. The client reports
this error without starting a game.

Headless runs, screenshot runs, FPS probes, and `--skip-mod-manager` bypass the startup
screen but honor the profile. With no profile they use the default selection (every
installed mod but the bundled optional ones), plus the mod whose screen `--stage` or
`--open-screen` names.
Invalid profiles or selections make these runs exit with code 1. For an isolated smoke
run, use a separate Godot user-data directory through `XDG_DATA_HOME` on Linux.

### Environment variables

- `ARIEL_MODS`: optional additional mod discovery root.
- `ARIEL_TRACE_STARTUP`: set to `1` to output startup phase timings on stderr.
- `ARIEL_GRAPHICS`: a preferences file whose graphics settings an unattended run uses
  instead of the defaults (see "Preferences of this computer").
- `ARIEL_AUDIO`: set to `1` to play sound in an unattended run, which is otherwise silent.

## Preferences of this computer

`user://preferences.json` in the Godot user-data directory holds choices about how this
computer runs the game. They are not game options: they never enter a save, the state hash or
a multiplayer lobby, so peers of one game may differ. A missing or damaged file means the
defaults. The setup screen shows the AI planning choice under "This computer"; the
Settings dialog (the setup screen's Settings button, or Menu → Settings in a game) holds
the rest. Each change is saved immediately:

- **Parallel AI planning (experimental)**, off by default (`"ParallelAiPlanning": true`).
  It plans several AI players at once in speculative waves (`Simulation.AiWaveLimit`, a
  quarter of the processors from two to four wide) and keeps the plans that do not
  conflict. It can be faster on a machine with many cores but is usually slower (see
  `docs/OPTIMIZE.md`, Pass 15), and it never changes the outcome of a game. It applies to
  games you start or load afterwards, in single player and as a host or guest.
- **Volume**, **Music**, **Game sounds** and **Interface**: percentages, 80, 60, 80 and 60 by
  default (`"MasterVolume"`, `"MusicVolume"`, `"EffectsVolume"`, `"InterfaceVolume"`). Each
  sets an audio bus; zero mutes it. See `docs/AUDIO.md` for what plays and where its files go.
- **Graphics** (`"Graphics": {...}`):
  - Shadows: Off, Low (a 2048 atlas, one split) or High (default; 4096, two splits).
  - Scenery: Sparse, Normal (default) or Dense. Changing it redraws the map, keeping the
    camera.
  - Fog and clouds, and Glow: on by default.
  - Render scale: 50, 67, 75, 85 or 100% (default). Below 100% upscales with FSR.
  - Anti-aliasing: Off (default), FXAA, MSAA 2× or MSAA 4×.
  - Window: Windowed (default) or Fullscreen.
  - VSync: on by default.

  Unattended runs (captures, benchmarks, probes) ignore the saved graphics and use the
  defaults, so their output never depends on this computer. To capture a setting, set
  `ARIEL_GRAPHICS` to a preferences file whose `Graphics` section the run uses instead.

## Controls

- WASD or arrow keys: move the camera across the ground, relative to the view. W moves
  away from the camera whichever way it faces, D to the right of the screen, and so on.
- Mouse wheel: change the zoom, between a distance of 6 and 44.
- Middle-button drag: move the camera; the ground follows the cursor, in the view's
  frame.
- Q and E: turn the camera left and right (70° per second while held).
- Z and X: tilt the camera towards the horizon and towards straight down (45° per
  second, stopping at 5° and 89°).
- Left click: select a unit or city. Repeated clicks cycle through a stack.
- Right click: move the selected unit along the preview path, or attack an enemy at war.
- Tab: select the next awake unit with movement remaining.
- B: found a city with the selected settler.
- F: fortify the selected unit.
- R: open the research panel.
- C: open the civics panel.
- Enter or Space: end the turn.
- Esc: close a panel, clear the selection, or else open the menu (save, load, settings,
  exit to the main menu, quit).

The unit panel lists legal worker builds and earned promotions. Move orders continue at
the next turn boundary until the unit arrives or the route becomes invalid. Opponents
use a registered AI service. Without one, the client ends their turns automatically.

The city screen shows food, yields, commerce, happiness, health, specialists, buildings,
and the production queue. Click a city tile to change its citizen assignment. The queue
buttons add, remove, or move entries. Unavailable production choices show requirement
failures in tooltips. The civics panel stages one choice per option and previews the
complete revolution before adoption.

## Widget skin and gallery

All stock controls use the painted-brass skin in `Skin/`. The reference is
`docs/references/ui.png`. `Ui.Theme` holds the shared theme. `Ui.InstallTheme` sets it
on the window and merges it into Godot's default theme. The merge is necessary because
panels under a CanvasLayer or a 3D node do not get the window's theme. New controls get
the skin with no extra code.

All skin sizes are in units (game pixels). `BrassSkin.Apply` and `Ui.MakeTheme` take a
scale in pixels per unit. The game uses 1. A larger scale paints the same material with
more detail.

- `BrassPainter` paints each plate. The rim is a polished bevel that slopes outwards, so
  it is bright on the top and left and dark bronze at the bottom. Inside the rim, the
  paint ends in a lip that catches the light, then a dark groove. A soft drop shadow
  falls down and to the right. A plate is a 9-slice texture. Its middle tiles without
  seams.
- `ScrapedPaint` paints the overlay: matte paint on cast metal. It has a fine pitted
  relief lit from the top left, darker and thinner patches with irregular edges, and
  scuffs of fine brown scratches. Bands along the rim add worn zones at the ends and
  scratches along the top and bottom. The overlay is painted at three or more pixels per
  unit and averaged down.
- `BrushedStyleBox` draws the plate, then tiles the overlay at 1:1, so the overlay does
  not stretch. Each control starts the tiles at its own random offset, so no two buttons
  show the same scrapes. List rows and tabs are many boxes on one control. Their offset
  also comes from the position of the box in the content, so each row and each tab has
  its own scrapes. A row keeps its scrapes while the list scrolls.
- `ListRim` draws the border of an ItemList again, on top of the rows: a solid outline,
  the rim, and the lip and groove where the paint meets it. An ItemList clips its rows
  at its outer edge, so without it a scrolled row covers the border. With it, rows slide
  under the border.
- A disabled widget is unlit: the paint is grey and darker, the brass rim is dull grey
  pewter, the glow is gone and the shadow is faint. Its text and the dropdown arrow are
  dark grey (`BrassSkin.TextDisabled`).
- `BackdropStyleBox` paints the ground behind the widgets. It has soft warm and cool
  clouds, short streaks that rise to the right, and a fine grain. It has no rim and no
  brushwork. The three layers tile with different periods, so the pattern does not
  repeat on screen.
- The scroll bar is one brass frame. The track is open at both ends, and the arrow cells
  close it. Each cell has a brass chevron and a brass rule.
- The font is Noto Serif (`Fonts/`), a variable font, at weight 400. It is the default
  font of the theme.
- A TabContainer page uses the softer well of the text areas.
- `BrassSkin` sets the plates, icons and colours for these controls: Button,
  OptionButton and its PopupMenu, CheckBox (check and radio), ProgressBar, TabBar and
  TabContainer, ItemList, the scroll bars and LineEdit.
- `Ui.Bar` keeps its colour as a meaning (for example, food or damage). It gets a darker
  painted fill in that colour.

The widget gallery shows every skinned control in each of its states. It loads no mods:

```sh
mise run start:ui-gallery

xvfb-run -a godot-mono --rendering-driver opengl3 --path src/Ariel.Godot --resolution 1180x760 \
  res://UiGallery.tscn -- --screenshot /var/tmp/ariel/gallery.png --popup
```

`--popup` opens the dropdown before the capture. `--frames N` sets the frame wait
(default 30).

`--replica` shows the widgets of `docs/references/ui.png` at their positions and sizes
in the reference, skinned at scale 3. Use a 1672x1000 window. The top 1672x757 is the
size of the reference, so crops of it compare one to one. Below it are widgets that the
reference does not show (a text area, a text field and a horizontal scroll bar), at the
same scale:

```sh
mise run start:ui-replica
```

An ItemList with `AutoHeight` is a plain list. With a fixed height, it scrolls. The
dropdown popup uses the same panel, row highlight and scroll bar as the list.

## Screenshots and smoke checks

The screenshot option saves a viewport capture after the requested number of ready
frames, then quits. Use an absolute output path. The client creates its parent
directory.

```sh
timeout 30 xvfb-run -a godot-mono --headless --path src/Ariel.Godot --quit-after 200

xvfb-run -a -s "-screen 0 1600x900x24" env LIBGL_ALWAYS_SOFTWARE=1 \
  godot-mono --rendering-driver opengl3 --path src/Ariel.Godot --resolution 1600x900 \
  -- --screenshot /var/tmp/ariel/setup.png --stage setup --frames 60
```

Screenshot stages: `setup`, `map`, `map-city`, `city`, `research`, `civics`, `path`,
`world`, `terrain`, `rivers`, `peak` and `wrap`. `map-city` founds a city before
capture. `city` also opens its city screen and adds three eligible queue entries.
`terrain` showcases a snow-capped mountain range, softened ground transitions, and
scattered nature props. `rivers` focuses on generated river bends and mouths without
changing the map. `peak` focuses on the first mountain, and `wrap` on the east-west
seam.

A stage that names no base dialog may name a registered screen: `--stage diplomacy`,
`corporations`, `espionage` or `events` opens that module's or mod's screen, after meeting every rival
so there is something to show (see `--open-screen` and `--press` below).

These switches apply only to unattended runs and go after `--` on the Godot command
line. `mise run shot -- <switches>` builds and runs with them. See also
`tools/shots/README.md` for worked examples.

An unattended run is a capture (`--screenshot`, `--shots`), an FPS probe, `--inspect`,
a `--scenario`, a multiplayer smoke side (`--mp`), or a `--stage` in the game (anything
but `setup` and `lobby`, which then acts as `--inspect`). Anything else starts as a
player does: the mod manager appears, then the setup screen, and every switch below is
ignored. An unattended run skips the mod manager, because it cannot answer a prompt, and
it builds only the screen its switches name: the setup screen for a `setup` capture, the
multiplayer lobby for a `lobby` capture, and otherwise the game, straight from the
switches, without building the setup screen first. `LaunchPlan`
(`src/Ariel.Client.Core/LaunchPlan.cs`) makes that choice once at boot. A game that fails
to start ends an unattended run with exit code 1.

### Run and output

- `--screenshot <path|name>`: save one capture, then quit. A bare name (no slash) goes
  to `--out-dir`. Use an absolute path otherwise.
- `--screenshots`: run every stage above in turn. Each goes to
  `docs/screenshots/<stage>.png`, or to `--out-dir`. Interface stages (`setup`, `map`,
  `city`, `civics`, `research`, `conquest`, and the mod screens `corporations`,
  `diplomacy`, `espionage` and `events`) go to
  `docs/screenshots/gui/<stage>.png` instead.
- `--inspect`: start the game and stay open, with every other switch applied, so the
  camera and the terrain debug views can be driven by hand. No capture is taken and the
  window closes only when you close it. Use it to look at a scene before capturing it:
  `mise run shot -- --inspect --stage world --clean --scenario <abs path> --focus-tile 10,10 --yaw 0 --pitch 20 --distance 6`.
  Relative `--scenario`, `--tuning-file`, `--out-dir` and `--shots` paths resolve
  against the project folder that `mise run shot` uses, so pass absolute paths when
  calling `godot-mono` directly.
- `--shots <file.json>`: take several captures in one launch. Each entry has a `name`
  and optional `focus`, `focusTile` `[col,row]`, `pitch`, `yaw`, `distance`,
  `terrainDebug` and `wireframe`. A missing camera field keeps the previous shot's
  value.
- `--out-dir <dir>`: where captures and stats go. The default is `docs/screenshots`,
  which holds the committed images (interface captures in `gui/`, road sheets in
  `roads/`), so set this for test captures.
- `--stage <name>`: the stage for `--screenshot`. It defaults to `setup`, or to `map`
  when a scene switch below is used.
- `--open-screen <id>`: open a screen a mod registers once the game has started: an exact
  screen id (`diplomacy:screen`) or the id of a mod with one screen (`espionage`). Every
  rival is met first. An unknown screen prints the registered ids and exits with 1.
- `--press <id>[,<id>...]`: press controls of the open screen by element id, in order, as
  clicks would: `--world tiny --opponents 1 --open-screen espionage --press rival:1`.
- `--overlays <name>[,<name>...]`: turn on exactly these map overlays (`yields`, `grid`,
  `borders`) as the checkboxes under the map would; `--overlays yields,borders` shows the
  yield icons with the default borders kept.
- `--frames N`: ready frames to wait before each capture (the first, with `--shots`).
  The default is 60, or 30 with a scene switch, and 90 in the stage tour.
- `--pose-frames N`: frames each later `--shots` pose waits before its capture. The
  default is 3: the first capture has already built the world and compiled its
  shaders, and the camera jumps straight to each pose.
- `--stats`: print and save `<name>.json` beside each capture: props per scatter set
  before and after thinning, triangles per layer, height minimum, maximum and mean per
  relief class, and FPS.
- `--fps-probe`: needs a rendered display. It uses a huge map, VSync off and a 1600 ×
  900 window, and reports average and 1%-low FPS at the default zoom and at maximum
  zoom-out (120 warm-up frames, then 300 sampled frames each).

### Game setup

- `--world <size>`: world size by id or name, for example `tiny`, `small`, `huge`.
- `--map-generator <generator>`: registered generator by id, short id, or display name.
  The default comes from the loaded ruleset. The setup screen also offers a **World
  layout** selector that discovers registered maps automatically. `continents` selects
  Continental, the existing fractal layout with several landmasses. `inland_sea` selects
  land around a central sea. `king_of_the_hill` selects a central land hub, eight
  spokes, and an outer land rim with water between the spokes. `world:great_plains` (`great_plains`) creates broad,
  flat land with scattered lakes, fewer hills, and no peaks. `earth` and `europe` draw
  real geography (Europe with North Africa, not wrapping), with the famous rivers and
  mountain ranges, from standard and tiny worlds up; the setup screen offers only the
  world sizes a layout fits. Their **Starts** setting can start each people in its
  homeland and draw the opponents from the peoples of the map. All layouts reuse the same
  climate, resource, river, relief, and start-position rules, and vary with the seed.
- `--setup-tab map`: a `setup` capture opens the setup screen's **Map** tab, where the
  chosen generator's settings sit above the world picture. With `--map-generator` it
  shows that generator: `mise run shot -- --stage setup --setup-tab map --map-generator
  continents --screenshot /var/tmp/ariel/shots/setup-map.png --frames 3`.
- `--seed N`: map seed. The default is 1.
- `--opponents N`: number of opponents. The default is 3.
- `--turns N`: end this many turns before capture.
- `--reveal`: explore the whole map for the human team without making distant units
  visible.
- `--dump-scenario <file.json>`: once the map is ready (after any `--scenario`), write the
  whole map as a scene file: every tile's terrain, relief, height, feature, lake flag, river
  and cliff bits, with the map size in `"// size"`, over a fill that clears the world it is
  replayed on, so `--world` with the file shows exactly the dumped map. Draw a generated world as a flat plan
  with `mise run shot:map -- <file.json> --size COLUMNSxROWS --full-map`.
- `--save-to <file.json>`: once the game has launched, save it there.
- `--load-save <file.json>`: once the game has launched (and after any `--save-to`), load
  that save as the Load screen would. A save of another map or seed rebuilds the game view.
- `--scenario <file.json>`: replace the generated map with a hand-made scene. The format
  is described in `src/Ariel.Client.Core/DebugScenario.cs` and examples are
  `tools/shots/scenarios/hills-forest-roads.json` and
  `tools/shots/scenarios/improvements.json`. It reveals every tile and makes every tile
  visible. A scene is an unattended run: it starts straight into the world, with no mod
  manager and no setup screen.
  - **The scene gets a world of its own.** Unless `--world` names one, the map is the
    scene's bounding box plus two tiles of margin (at least 8 × 6, never wrapping), with
    no opponents, and every tile is cleared to flat ground before the scene lands: no
    generated relief, river, resource, feature, cliff or unit survives. Every pair of
    numbers in the file is read as a column and row — tile `at`, `focus`, unit positions
    and road points — and those coordinates are shifted so the scene sits two tiles in
    from the corner, or three rows down when an even shift is the one the scene needs: a
    direction index (a cliff or river bit) names a different neighbour on an even row
    than on an odd one, so an odd row shift would land every diagonal bit on the wrong
    edge. `--focus-tile` keeps taking the coordinates as written in the file. Rects are
    not read as positions: they clear a whole map, so a 200 × 200 rect does not stretch
    the world. A file with no positions at all keeps the generated map. A tile can
    contain
    `"city":{"owner":0,"name":"Testburg","population":5,"buildings":["cities:walls"]}`.
    Owner and name are required. Population defaults to 1, and buildings default to an
    empty list. The city clears the plot improvement and sets its owner. Unknown
    building ids stop the run and appear in the error. A second city on the same tile
    stops the run. Without `--clean`, city tokens, labels, and units remain visible.
  - **Heights and cliffs.** A tile names `"height"`, the terrain tier it stands at, and
    `"cliff"`, which edges carry a wall: `true` for all of them, `false` to clear them,
    or an edge bit mask in `Hex.Directions` order, lifted on the named tile. A tile that
    names its terrain, relief (`kind`) or lake takes the height that ground implies, and
    an explicit `"height"` wins; cliffs are set last and raise their high side one tier
    above the low one. `mise run validate -- <file>` reports a scene whose cliffs and
    heights disagree.

### Camera and view

- `--focus <kind>`: centre on the best patch of `hills`, `forest`, `jungle`, `road`,
  `peak`, `river` or `city`. "Best" is the matching tile with the most matching tiles
  within two steps. Ties go to the lowest tile id.
- `--focus-tile col,row`: centre on a tile, in offset coordinates.
- `--pitch DEG`, `--yaw DEG`, `--distance N`: camera pose. The defaults are 62, 0
  (looking north) and 18. Pitch is clamped to 5–89 and distance to 1–120. The player's
  wheel is narrower, 6–44, so a capture can stand closer than play allows; the first
  wheel notch in an `--inspect` run pulls such a pose back to 6.
- `--zoom D`: change the initial camera distance by D, for example `--zoom -8` to move
  closer. `--distance` is applied after it.
- `--clean`: hide the HUD, tooltips, hover outline, path preview, units, cities and
  labels.

### Terrain debug views

- `--terrain-debug <mode>`: a number or a name. 0 `normal`, 1 `weights` (blend weights
  as colour), 2 `hidden` (hidden weight), 3 colour only, 4 `relief` (white ground,
  lighting only), 5 `bands` (height colour with contour lines every 0.05), 6 `slope`
  (green flat to red steep), 7 `lattice` (the mesh triangles), 8 `cavity` (blue valleys,
  red ridges). A lattice cavity of ±4 shows full colour.
- `--wireframe`: the same as `--terrain-debug lattice`. The compatibility renderer has
  no wireframe mode, so the shader draws the lines. It assumes the default lattice of 9
  steps per tile column.

### Tuning overrides

- `--tuning Name=value,Name=value`: replace values in `TerrainTuning`
  (`src/Ariel.Client.Core/Terrain/TerrainField.cs`), for example
  `HillsRise=0.4,HillsRadius=0.7`. Names are not case sensitive. An unknown name stops
  the run and lists the valid names.
- `--tuning-file <file.json>`: the same, as `{"HillsRise": 0.4}`. `--tuning` wins when
  both set a name.
- `--scatter-density-scale F`: multiply forest, jungle and other feature scatter
  density. Rock density is not affected.
- `--scatter-keep tree=F,other=F`: the fraction of props drawn after the deterministic
  thinning that protects the frame rate. The defaults are `tree=0.667` and `other=0.5`.

## Rendering and limits

The terrain is a lit 3D height field in chunks of 4 × 4 tiles, with a translucent water
surface at sea level. Each mountain tile has a pointed summit, a lower shoulder summit
and erosion gullies between sharp spurs. The height, footprint, flank steepness and
gully pattern change from tile to tile, so no two mountains look the same. Neighboring
mountain tiles join with a sharp ridge that dips to a saddle between their summits, so a
line of mountains reads as one range. Near a river, the terrain is drawn down to the
river's valley floor. The water is level from bank to bank, and a mountain beside a
river stands a little lower and slopes more steeply from its summit to the bank. The
shader adds snow above a ragged snow line and leaves steep faces as bare rock. The snow
frays into patches and rills, fills rock crevices first and reaches further down the
gullies. A per-vertex cavity value from the mesh darkens gullies and lightens ridges on
mountains. Scatter foliage textures get a muted olive grade at load time. Terrain
shaders blend tile textures and draw fog, unexplored clouds, borders, hover outlines,
and work-tile overlays from two per-tile data textures. Visibility, borders, and hover
changes update these textures without rebuilding meshes.

Where land meets the sea or a lake without a cliff, the terrain shader draws each land's
own shore along the waterline (`shaders/shore.gdshaderinc`, chosen by
`TileAppearance.Shore`): dune sand with beach grass behind grassland, shell sand on the
plains, salt-crusted sand in the desert, mudflats along marsh, shingle on tundra and shore
ice under snow. The shore meets the ground the way a riverbed does: a soft blend whose
middle wanders along the coast and is frayed by the ground texture's own relief. It runs
a little way under the translucent water before the sea floor takes over. Use
`tools/shots/scenarios/coasts-biomes.json` with `--shots tools/shots/poses/coasts-poses.json`
to look at every shore.

River meshes follow curved channels and use a separate shader for the water and the
riverbed along the banks: sand and pebbles, or mud where the terrain's appearance asks
for it (`TileAppearance.Riverbed`). The water's surface is shared with the sea and lakes
(`shaders/water_surface.gdshaderinc`): one set of colours and the same normal map
(`Water/`), drifted downstream on rivers and with the wind at sea; the bed shows through the shallows and fades out as the water
deepens (each vertex carries its depth), and the sky shows in it toward grazing angles. The channel is carved flat-bottomed with steep banks,
and bank normals lean toward the water so the river reads as sunk into the ground. The
drawn course only follows its rules edges loosely: each free hex-corner node moves onto a
smoothed course through the corners up to `RiverNetwork.SmoothHops` links along its river,
at most `RiverNetwork.MaxNodeShift` off its corner (nodes on cliffs and water stay put). A river
that ends on land in plain sight widens into a small pond, one body of water with the
river, its bed running on round the pond's lobed shore. The bed thins raggedly into the
ground, with clumps of grass reaching into it. Visual connectors join disconnected
river marks without changing gameplay river masks. A world change rebuilds only the chunks whose tiles changed. Feature marks,
routes, and icons use batched triangle meshes and an icon atlas. Each route type has its
own look (`RouteLooks` in `src/Ariel.Client.Core/Terrain/RoutePlan.cs`). Cart paths,
roads, paved roads, highways and both railroads are ribbons draped on the terrain
(`shaders/road.gdshader`). The maglev and the jumplane are 3D decks on piers or legs.
Electric railroads get portal masts and a contact wire (`MapRenderer.RouteParts.cs`,
`shaders/route_structure.gdshader`). Cart paths and roads meet at the tile centre, each
path drawn only in its own wedge around the centre so the translucent paths never stack
where they overlap. The other types run in one smooth curve through a tile, and at a
junction the side links merge into that curve. Where the paths of a junction overlap,
each point belongs to the path whose centre line is nearest (`RouteJunction`). Each path
draws only its own points, so the paths join as one surface and edge lines and curbs
stop at the mouth of each spur. The rails and the through road's centre line are drawn
again on top, so they run through the junction. Where two types meet, the width eases
from one to the other and the surfaces crossfade along a ragged front at the shared
edge. `RouteProfile` (`src/Ariel.Client.Core/Terrain/RouteProfile.cs`) sets the height
of every route path over the terrain:

- Railroads and electric railroads keep a gentle grade (`RailBed.cs`). Before a hill
  they climb onto a concrete viaduct on steel legs, in one straight ramp up to the
  hill's apex. Between two neighbouring hills they run in one straight span from apex to
  apex. Beyond the last hill they come back down in one straight ramp. The bend at the
  foot of each ramp is rounded.

- Where a ground route meets a maglev or a jumplane, the ground route climbs and the
  deck comes down. They meet halfway at the shared edge, and the deck outline changes
  into the viaduct outline across the crossfade.

- A ground route that crosses a river goes onto a bridge. Cart paths and roads get a
  wooden trestle, paved roads and highways a stone arch bridge, and railroads a steel
  truss bridge. Maglevs and jumplanes need no bridge. An improvement with a `.glb` in
  its mod's `art/models` folder is drawn as 3D parts seated on the terrain, instead of
  its icon. A revealed map resource with a `.glb` (named after its id, such as
  `wheat.glb`) is drawn the same way on a spot off the tile centre (`BonusSpot`), clear
  of rivers and on the right side of the shore. Scatter props keep that spot clear. City
  tiles show no resource model. City building models with a positive `cityRing` scene
  extra are wall kits, modelled in Blender by `tools/art/walls_blender.py`
  (`mise run art:walls`): a curtain module, a tower and a gate. The `wall_masonry` shader textures them with the rubble, ashlar,
  slate and timber images in `src/Ariel.Godot/Walls` (`mise run art:wall-textures`),
  chosen per face by the vertex colour's alpha. Only the highest completed tier appears,
  in the tile's fog shade. `CityWallPlan` (in `Ariel.Client.Core/Terrain`) plans each
  city's own irregular outline from the city seed: corners reach past the tile edge and
  rectangular bastions jut out, but only over dry, gentle, seen ground that is not a
  river, peak, wood or another city; elsewhere the wall pulls back onto the city tile.
  The outline does not depend on the tier, so upgrading keeps the shape. Towers stand on
  the outward corners, the gate faces front-left, and the buildings and the city ground
  fill the outline. Hidden tiles show no ring. Units stand closer to the center inside a
  ring. The
  renderer shares each mesh across three horizontal copies for the east-west seam.
  Camera movement does not rebuild the map. Commands rebuild the changed presentation
  layers. The Standard map contains 84 × 52 hexes without one scene node per hex.

- Unit stacks show one representative icon and a count. Selection still cycles through
  every unit.

- The map dims explored tiles outside current sight. The rules do not store historical
  terrain snapshots.

- Production eligibility and city ledgers can cause a short delay when opening or
  changing a city screen.

- Queue reordering uses existing production commands. It rejects entries that are no
  longer eligible.

- The unavailable-production filter shows the first 40 blocked choices per category.

- Go-to orders belong to the client session and do not enter simulation saves.
