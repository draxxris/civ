# Capture tools

Everything here is for looking at the game, not for playing it. The full list of
switches is in `src/Ariel.Godot/README.md`, under "Screenshots and smoke checks". The
code is in `src/Ariel.Godot/Debug/DebugOptions.cs`.

## One capture

```sh
mise run shot -- --focus hills --clean --pitch 30 --distance 9 --out-dir /var/tmp/ariel/shots --screenshot hills --stats
```

- `--focus hills|forest|jungle|road|peak|river|city` centres on the best patch of that
  kind. `--focus-tile col,row` centres on a tile.
- `--pitch`, `--yaw`, `--distance` set the camera. The defaults are 62, 0 and 18. A low
  pitch shows height.
- `--clean` removes the HUD, tooltips, hover, path preview, units, cities and labels.
- `--terrain-debug relief|bands|slope|lattice|cavity` (or a number) changes the ground
  view. `--wireframe` is the same as `lattice`.
- `--stats` writes `<name>.json` next to the PNG: props per set before and after
  thinning, triangles per layer, height range per relief class, FPS.
- `--seed`, `--world tiny|...` choose the map.

`mise run shot` captures on a private Xvfb display it starts and stops itself, because a
desktop throttles an unfocused game window to about one frame a second. Set
`ARIEL_SHOT_DESKTOP=1` to capture on your own display instead, to watch a run;
`--inspect` always opens there. With `--shots`, the first pose waits `--frames` (30 for a
scene) while the world builds and shaders compile, and each later pose `--pose-frames`
(default 3), since the camera jumps straight to it.

## A registered screen

```sh
mise run shot -- --stage game --world tiny --opponents 1 --open-screen diplomacy \
  --press partner:1,give:Gold:more --screenshot /var/tmp/ariel/shots/deal.png --frames 3
```

`--open-screen` opens a screen a mod or a base module registers (here the Diplomacy
module's), by its id or its owner's id, after meeting
every rival. `--press` then clicks controls by their element ids, in order. To capture a
mod that is not shipped, point `ARIEL_MODS` at a folder holding it.

`--overlays yields,borders` turns on exactly the map overlays named (`yields`, `grid`,
`borders`), as the checkboxes under the map would.

## Looking around by hand

Drop `--screenshot` and add `--inspect` to start on the same scene with the same pose
and no capture, then drive the camera: WASD or arrows to pan, Q and E to turn, Z and X
to tilt, the wheel to zoom.

```sh
mise run shot -- --inspect --stage world --clean \
  --scenario tools/shots/scenarios/cliffs-land-ramp.json --focus-tile 10,10 \
  --yaw 0 --pitch 20 --distance 6
```

Without `--inspect`, a capture switch, a `--scenario` or a game `--stage` (such as
`--stage map`, which then acts as `--inspect`) the run opens the mod manager and the setup
screen as a player sees them. A run that names what to start never builds the setup
screen: it goes straight to the game. Note that the wheel cannot go closer than a distance of 6,
while a capture pose can reach 1, so set `--distance` for close work.

## Many captures, one launch

`--shots tools/shots/poses/poses.json` takes a list of poses. A missing camera field
keeps the previous shot's value. Each shot has a `name` and optional `focus`,
`focusTile` `[col,row]`, `pitch`, `yaw`, `distance`, `terrainDebug` and `wireframe`. The
camera lists live in `tools/shots/poses/`; the scenes they frame live in
`tools/shots/scenarios/`.

## Tuning without rebuilding

- `--tuning HillsRise=0.4,HillsRadius=0.7` overrides any `TerrainTuning` value. An
  unknown name lists the valid names.
- `--tuning-file file.json` takes `{"HillsRise": 0.4}`.
- `--scatter-density-scale 0.5` scales forest and jungle density.
- `--scatter-keep tree=1,other=0.5` sets the fraction of props drawn after thinning.

Run twice with different values, then `mise run shot:compare -- a.png b.png ab.png`.

## Hand-made scenes

A `--scenario` run sizes the map to the scene: bounding box plus two tiles of margin
(three at the top when only an even row shift keeps the scene's cliff and river bits on
their edges), no wrapping, no opponents, every other tile cleared. Nothing the generator
made survives, so a capture shows the scene and nothing else, and the same file frames
the same way on any seed. Add `--world tiny` to go back to a generated world with the
scene laid over it. `--focus-tile` takes the coordinates the file was written with.

`--scenario tools/shots/scenarios/hills-forest-roads.json --world tiny` replaces the
generated map with a fixed scene. Use `tools/shots/scenarios/improvements.json` to
preview improvement icons, and `tools/shots/scenarios/resources.json --world small` to
see every map resource model on a tile it may spawn on. Use `tools/shots/scenarios/rivers-biomes.json`
with `--shots tools/shots/poses/rivers-poses.json` to check how rivers look: one river across
grass, plains, desert and tundra into a lake, plus short rivers whose tips end in ponds. Use
`tools/shots/scenarios/rivers-peaks.json` with `--shots tools/shots/poses/rivers-peaks-poses.json` for a
long river running corner to corner along the feet of peaks, through a gorge, past a spur and out to sea, as
the generator lays rivers. Use `tools/shots/scenarios/rivers-fork.json` with
`--shots tools/shots/poses/rivers-fork-poses.json` for a river fork: one trunk drains to the sea and splits at a single
vertex (tiles 6,4, 7,4 and 6,5) into two branches that end in ponds. The format is in
`src/Ariel.Godot/Debug/DebugScenario.cs`. Every tile is revealed and visible. Use
`--clean` to hide the starting units. Road paths can be point arrays for the default
road, or objects with a `path` and optional `route`. Set `routes` instead to assign one
route name per point:

```json
{"roads":[{"routes":["road","railroad"],"path":[[2,7],[3,7]]}]}
```

Add `"disrepair": true` to a roads object to lay its routes in disrepair. On a tile,
`"disrepair"` names what on it is in disrepair: `"route"`, `"improvement"`, or
`"route, improvement"`; `""` makes both sound again. Set it after (or with) the tile's
`route` and `improvement`.

The generated start can leave owned land under the scene. Set `"owner": null` in `fill`
(or on a tile) to clear it.

A tile can create a city through the `city` field:

```json
{"at":[5,5],"city":{"owner":0,"name":"Testburg","population":5,"buildings":["cities:walls"]}}
```

Owner and name are required. Population defaults to 1, and buildings default to an empty
list. The city clears the plot improvement and sets its owner. Unknown building ids stop
the run and appear in the error. A second city on the same tile stops the run. Use
`cities:high_walls` for the higher wall tier. A city with both buildings shows only High
Walls. Wall models remain visible with `--clean`. Omit `--clean` to inspect the city
token, label, and units inside the ring.

A scene can grant the local team technologies with `"techs": ["research:mining", ...]` (full
ids), for resources that must be traded or buildings that need them.
`tools/shots/scenarios/city-resources.json` puts a city among resources in every link state
(joined by road, unlinked, uncollected, an improvement in disrepair) for the city screen's
resources section: `mise run shot -- --stage city --world tiny --scenario
tools/shots/scenarios/city-resources.json --screenshot city-resources --frames 3`.

`tools/shots/scenarios/city-walls.json` puts walled cities against the ground that
shapes their walls: a coast, a river, a forest with a farm, and hills with a cottage.
Capture it with
`--shots tools/shots/poses/city-walls-poses.json --scenario tools/shots/scenarios/city-walls.json --clean`.

## Scenario maps as PNGs

`tools/shots/scenario_map.py` draws a scenario as a plan view, so a layout can be
checked without launching the client. It needs Python 3 and Pillow, like the scripts in
`tools/art`.

```sh
python3 tools/shots/scenario_map.py tools/shots/scenarios/*.json --out /var/tmp/ariel/maps
```

Each file becomes a PNG named after the scenario. Files that are not scenarios, such as
the camera lists in `tools/shots/poses/`, are skipped so a wildcard run still exits
clean. The map is the content's Tiny size, 52 by 32 tiles, unless `--world` or `--size`
says otherwise. The picture is trimmed to the tiles the scenario changes; `--full-map`
keeps the whole grid. Hexes are labelled with their column,row unless `--no-coords` is
given, and `--hex` sets the hex radius in pixels.

Grassland is green, plains yellow, desert pale yellow, tundra light grey, snow light
blue, marsh blue-green, every water tile the same blue and peaks very dark grey. `T`
marks forest or jungle, `C` a city, a faint triangle marks hill relief, and `H` marks a
tile whose tier is above what its own ground implies, which is a flat held up by a
terrace; a hill or a peak sits at its own tier and carries no `H`. Rivers are blue hex
borders, and cliff rock a thick grey line on the shared edge. Roads are dark brown lines
between the centres of neighbouring tiles that both carry a route, which is how the
client links them, so junctions and tile-by-tile chains come out right. Route types are
not distinguished.

Rock is drawn only where the scene says a step is: the edge carries a cliff bit and the
two tiles stand at different heights, read from `"kind"`, `"terrain"`, `"lake"` and any
explicit `"height"`. Nothing is inferred from relief or from water, so a stray bit draws
nothing. The scene is then judged by the same rules `mise run validate` applies, and
each violation is printed as a warning naming its tile and direction.

## Meshes from above

`mise run shot:mesh` draws the meshes the game builds for one region of a scenario, seen
from straight above, triangle by triangle and without textures. Reach for it when a
capture shows a seam, a kink or a piece of water in the wrong place: the textured render
hides the shape of the triangles, and this shows it, with the river paths drawn over them.

```sh
mise run shot:mesh -- tools/shots/scenarios/waterfalls.json --focus 9,9
mise run shot:mesh -- tools/shots/scenarios/waterfalls.json --focus 9,9 --fall --radius 0.4
mise run shot:mesh -- tools/shots/scenarios/waterfalls.json --focus 9,9 --layers river,courses
mise run shot:mesh -- --world standard --opponents 1 --seed 42 --focus 62,36
```

`--world SIZE` (with `--opponents N`, default 3, and `--seed N`) draws a generated world instead of a
scenario, set up as `mise run shot -- --world SIZE --opponents N --seed N` sets it up, with every
tile revealed; `--focus` is then required, in the map's own column and row.

`tools/Ariel.MeshPlot` sets the world up exactly as `mise run shot -- --scenario` does
(a scene-sized world, seed 1 unless `--seed` says otherwise) and runs the game's own
terrain, river and waterfall meshers, so the triangles are the ones on screen. It writes
them to JSON; `tools/shots/mesh_plot.py` draws that file. Both land in `/var/tmp/ariel/mesh/`
unless `--out` names the PNG.

- `--focus COL,ROW` is the centre tile, in the scenario's own coordinates, the same as a
  pose's `focusTile`. Without it the scenario's own focus is used.
- `--fall` centres on the brink of the waterfall nearest that tile.
- `--radius` is half the region's width, in tiles (1.5 by default). `--size` is the
  plot's width in pixels.
- `--layers` picks from `terrain` (the ground lattice, lighter is higher), `tiles` (hex
  outlines with column,row and height tier), `river` (blue water, tan bank, fainter where
  it fades), `falls` (red lip, white sheet, magenta veil, orange pool), `courses` (river
  paths with a dot per sample: cyan feeds a fall, orange leaves one) and `lips` (each
  brink in green, with an arrow the way it pours). The key is in a panel beside the plot.

North is up, as the capture camera sees it at yaw 0. The view is flat, so a height
problem, such as water sunk into the ground, does not show here.

## Cliff two-state sheet

`tools/shots/cliffs-two-states.py` captures `scenarios/cliffs-two-states.json` from one
`mise run shot --shots` launch under a private Xvfb display and assembles a two-column
contact sheet, by default `docs/screenshots/cliffs-two-states.png`. The poses cover both
ends of the land-to-land run, its corners up close, the wall from the low side, the bare
slope side, height and slope plans, and the peak in the land-to-ocean run. The scene
carries a hill at `10,9` and a peak at `10,16`.

```sh
python3 tools/shots/cliffs-two-states.py --out /var/tmp/ariel/sheet.png
python3 tools/shots/cliffs-two-states.py --only end,corner --tuning CliffFillet=0.4
```

The individual captures go to `/var/tmp/ariel/cliffs-two-states`. Pass `--shots-dir` to
change that, and `--skip-capture` to reassemble existing captures without launching the
game.

## Units

Set `"clearUnits": true` to remove the generated starting units. Use `units` to place
units:

```json
{"clearUnits":true,"units":[{"at":[7,5],"type":"warrior","owner":2,"health":40,"count":2}]}
```

`type` accepts a full id or a short name. `owner` defaults to 0, `health` to 100 and
`count` to 1. Several entries on one tile make a stack.
`tools/shots/scenarios/unit-banners.json` shows banners for four owners and damaged
stacks:

```sh
mise run shot -- --stage map --scenario tools/shots/scenarios/unit-banners.json --world tiny --pitch 50 --distance 8 --out-dir /var/tmp/ariel/banners --screenshot banners
```

## City buildings

A scenario city can set `"era"` (a full id, or a short name such as `"modern"`). This
sets the owner's current era, which picks the building style and the ground under the
buildings. The era belongs to the owner, so cities of different eras need different
owners.

`tools/shots/scenarios/cities.json` shows four eras (ancient, renaissance, industrial
and modern) at sizes 3, 8, 13 and 20. The left block has walls and the right block has
none. Capture it with
`--shots tools/shots/poses/cities-poses.json --scenario tools/shots/scenarios/cities.json --world tiny --clean --stats`.
The layout code is `src/Ariel.Client.Core/Terrain/CityLayout.cs`. `--stats` reports
`city_buildings` and `city_ground` triangles.

`tools/shots/scenarios/city-roads.json` shows map routes meeting city streets: a city of
each era at sizes 13 and 20 with a through route and spurs, a walled town, a city with no
route near it and a modern city met by a maglev and a highway. A route stops at the edge
of the city's ground and the city's own street runs on to its centre. Capture it with
`--shots tools/shots/poses/city-roads-poses.json --scenario tools/shots/scenarios/city-roads.json --world tiny --clean`.

## Routes

`tools/shots/scenarios/roads-all.json` lays one straight row of each land route type.
`disrepair.json` lays the same rows, sound for four tiles and then in disrepair, beside a
sound fort and sea fort and one of each in disrepair; capture it with
`--shots tools/shots/poses/disrepair-poses.json --world tiny --clean`.
`roads-transitions.json` has rows that change type every three tiles, a winding
railroad, two mixed junctions, and a railroad and a maglev over hills.
`roads-junctions-ground.json` and `roads-junctions-raised.json` have junctions of three
(Y and T), four and six arms for each type from paved road up. `roads-hills.json` has
railroads over two and three adjacent hills, over two hills with a valley between them,
and over a lone hill next to a highway. `roads-bridges.json` has every land route type
crossing one river.

```sh
mise run shot -- --shots tools/shots/poses/roads-poses.json --scenario tools/shots/scenarios/roads-all.json --world tiny --clean --out-dir /var/tmp/ariel/roads
mise run shot -- --shots tools/shots/poses/roads-transitions-poses.json --scenario tools/shots/scenarios/roads-transitions.json --world tiny --clean --out-dir /var/tmp/ariel/roads
mise run shot -- --shots tools/shots/poses/roads-junctions-ground-poses.json --scenario tools/shots/scenarios/roads-junctions-ground.json --world tiny --clean --out-dir /var/tmp/ariel/roads
mise run shot -- --shots tools/shots/poses/roads-junctions-raised-poses.json --scenario tools/shots/scenarios/roads-junctions-raised.json --world tiny --clean --out-dir /var/tmp/ariel/roads
mise run shot -- --shots tools/shots/poses/roads-hills-poses.json --scenario tools/shots/scenarios/roads-hills.json --world tiny --clean --out-dir /var/tmp/ariel/roads
mise run shot -- --shots tools/shots/poses/roads-bridges-poses.json --scenario tools/shots/scenarios/roads-bridges.json --world tiny --clean --out-dir /var/tmp/ariel/roads
```

`--stats` reports `roads` (draped ribbons) and `route_parts` (decks, supports and masts)
triangles. The curves come from `src/Ariel.Client.Core/Terrain/RoutePlan.cs` and the
heights from `RouteProfile.cs` in the same folder.

## Improvement models

`tools/shots/scenarios/improvements-all.json` places every improvement that has a 3D
model (land models in rows, water models on an ocean strip). Capture it with
`--shots tools/shots/poses/improvements-all-poses.json --scenario tools/shots/scenarios/improvements-all.json --world tiny --clean`.
It takes about two minutes. The models come from
`python3 tools/art/improvement_models.py`.

`tools/shots/scenarios/improvements-farming-forestry.json` lays out the farming and
forestry improvements (modelled in Blender by `mise run art:improvements-blender`) one tile
apart, with farms on hills, on a road, side by side and on river banks to check how their
field covers drape. Capture it with
`--shots tools/shots/poses/improvements-farming-forestry-poses.json --scenario tools/shots/scenarios/improvements-farming-forestry.json --clean`
(`c_*` close-ups, `d_*` low detail views).

`tools/shots/scenarios/watermills.json` puts watermills beside rivers of every shape: a
long meandering river, a lone edge, a river through a tile, a bend and a river on hills.
The wheel must stand in the water, parallel to the river. Capture it with
`--shots tools/shots/poses/watermills-poses.json --scenario tools/shots/scenarios/watermills.json --world tiny --clean`.

## Generated worlds

`mise run world:map` sets worlds up as a new game does (the path `WorldLayoutTests` takes, no turns, no AI),
then draws them. A standard-size world takes under a second, so every generator at nine seeds is about 17 s
including the build.

```sh
mise run world:map -- --generator all --world standard --seeds 1-9 --out /var/tmp/ariel/worlds
mise run world:map -- --generator world:inland_sea --world small --seeds 1,4,7 --players 6
mise run world:map -- --generator world:continents --seeds 1-3 --tuning /var/tmp/ariel/tune.json   # { "waterPercent": 60 }
mise run world:map -- --generator world:continents --seeds 1-3 --option continents=5
mise run world:map -- --generator world:europe --world tiny --seeds 1-3 --option starts=historical
mise run world:dump -- --list                     # generators with their options and smallest worlds, and world sizes
mise run world:dump -- --out DIR --seeds 1-3      # the JSON only
```

- `--generator ID|all`, `--world duel..gigantic` (default `standard`), `--seeds 1-9` or `1,4,7`, `--players N`
  (human included, default 4) and `--out DIR` (default `/var/tmp/ariel/worlds`) belong to the dump
  (`tools/Ariel.WorldDump`); `--hex PX`, `--width PX`, `--sheet-cols N`, `--sheet-width PX` and `--no-sheets` to
  the drawing (`tools/shots/world_map.py`, also runnable alone on dump files).
- `--tuning FILE.json` merges a partial `foundation:hex_overrides` object (`{ "waterPercent": 60, "noiseScale": 24 }`)
  over the loaded record for that run only: the dump adds a small in-process mod (`TuningMod`) that overrides the
  record the way any mod overrides another's content, so no content file or game code changes. An unknown field or a
  value of the wrong type is an error. The overrides are written to each world JSON (`tuning`), to `stats.json`, and
  printed as a `tuning: waterPercent=60 ...` line in every map and sheet header. A relative path is resolved from
  where you ran `mise run world:map`; for `world:dump` use an absolute path.
- `--option ID=VALUE` (repeatable) sets one of a map generator's own settings, the ones the setup screen shows on
  its Map tab, such as `continents=5` for Continental; `--list` prints each generator's options with their ranges or
  choices and defaults. The value is checked as a new game checks it: an unknown id, an out-of-range or off-step
  number or an unknown choice is an error. With several generators (`--generator all`) an option goes to each one
  that declares it and the others ignore it; an option no chosen generator declares is an error. Each world JSON
  records its generator's resolved values, defaults included (`options`), and so do `stats.json` and an
  `options: continents=5` line in every map and sheet header. A generator with no options records none.
- Output under `DIR/SIZE/`: `GENERATOR/seed-N.json` (plot arrays: terrain, kind, feature, bonus, river and cliff
  edge bits, level, area, lake, plus the start tiles and whose they are, `peoples`), `GENERATOR/seed-N.png` (the map with its stats beneath),
  `sheet-GENERATOR.png` (that generator's seeds in a grid), `overview.png` (seed 1 of each generator) and
  `stats.json`. The stats also go to stdout as JSON.
- Stats: land percentage, landmass count and the five largest, coastline complexity (land-water edges over
  4*sqrt(3)*sqrt(land tiles), so 1.0 is one round continent; definition in `tools/shots/world_stats.py`),
  terrain percentages, hills, peaks and forest as a share of land, river edges, lake tiles.
- Both scripts and `scenario_map.py` draw through the shared `tools/shots/hexmap` package (grid geometry,
  palette, `HexCanvas`).
