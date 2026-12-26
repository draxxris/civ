# Design

A deterministic Civilization-4-style game on a hex grid. A small kernel runs the
simulation, a statically linked base game supplies the rules every game needs, and mods
extend both through one registration API.

## Principles

1. **The base game is linked in; features are mods.** `Ariel.Rules` holds the rules
   modules: Foundation, World, Research, Economy, Cities, Military, Government, Peoples,
   Relations, Diplomacy and Victory. `Ariel.Ai` holds the computer player, the base
   module `ai`. Their content references each other, so none of them can be removed, and
   no mod can replace their code. A mod may replace their content catalogs (see
   Replacing content catalogs). Everything a game can run without is a mod: the main
   mods (Great People, Trade, RangedCombat, AirCombat, Barbarians, Religion and
   GlobalWarming) that ship loaded, and the optional feature mods. A test builds and
   plays the base modules with no mod installed.
2. **One registration API.** A base module registers terrain, techs, buildings, units,
   civics, map generators, commands, turn systems and state through the same
   `IModContext` a mod uses, and keeps its own content namespace (`cities:`,
   `military:`). Ids, load order and content identity do not depend on which assembly
   holds the code. When a mod needs a seam the base game lacks, the base game grows it
   for every mod.
3. **No content knowledge in the kernel or the client.** `Ariel.Core`,
   `Ariel.Client.Core` and `Ariel.Godot` never hard-code a content id or kind. Defaults
   and choices come from loaded content or registered services.
4. **Headless deterministic core.** `Ariel.Core` has no engine dependency, no floats in
   game state, no wall clock and no unordered iteration affecting state. The renderer is
   a view.
5. **Commands over the wire.** Multiplayer is lockstep: only player commands are
   exchanged, and every peer runs the same simulation.

## Projects

- `Ariel.Core`: the kernel. Geometry, RNG, plain game state (players, teams, plots,
  cities, units), content and service registries, the mod loader, requirements and
  modifiers, the simulation, turn order, commands, saves and hashes. It defines no
  content schema and no rule contract. It asks the loaded game seven questions through
  one required service, `IRuleset` (map size, player setup, content validation, option
  defaults, scouting).
- `Ariel.Rules`: the rules modules, one folder each with its code, `mod.json` manifest,
  `data/` sidecars and `art/`. `BaseRules` lists them. The build stages manifests and
  data to `rules/<Module>/` beside every host and symlinks `art/` there. `Contracts/`
  holds the service interfaces, state components, commands and domain events of the base
  game and of the seams mods fill; `Schema/` holds the content definitions
  (`Ariel.Content.Schema`). `GameRules` implements `IRuleset` and is the typed root of
  the base services. It references no mod assembly and not `Ariel.Ai`.
- `Ariel.Ai`: the computer player (see Computer players below), one base module with id
  `ai` whose manifest is staged to `rules/Ai/`. It references `Ariel.Core` and
  `Ariel.Rules` only, never a mod or a mod's API. It owns the seams through which mods
  teach the AI their features: planners (`IAiPlanner`), production wishes
  (`IProductionWishes`) and valuers (`IAiValuer<TSubject>`).
- `Ariel.Composition`: the composition root. `BaseGame` lists the base modules (the
  rules modules and `ai`) and hands mods the host's copies of `Ariel.Rules` and
  `Ariel.Ai` (`ModLoader.Share`); `GameContent` is the one place a host composes the
  base game with mods. Every host (the client, tools, tests) composes through it, so
  none has to remember a base module. No mod references it.
- `src/Mods/*`: mods, each its own DLL referencing `Ariel.Core` and `Ariel.Rules`, and
  `Ariel.Ai` when it contributes an AI planner, all with `Private="false"` because the
  host supplies them. The loader hands a mod the host's copies, so types are shared. A
  mod may also publish an API assembly in its `Api/` folder (see Mod APIs below);
  AirCombat, Barbarians, Corporations, Espionage, Events, GlobalWarming, GreatPeople,
  ProjectsVictory, RangedCombat, Religion, Revolution, ScriptedWonders, Trade and Votes
  do.
- `Ariel.Net`: lockstep sessions and reliable ordered transport. `InProcessHub` connects
  local peers.
- `tests/Ariel.Tests/TestRuleset`: a small test-only game with its own content
  definitions, city state and `IRuleset`. `Ariel.Tests` references the kernel only,
  which proves the kernel runs a complete game without the base game's domain.
- `Ariel.Client.Core`: engine-free selection, picking, commands and city screen data.
- `Ariel.Godot`: Godot view. Build separately with `mise run build:game`.
- `Ariel.Tests`: contract, rule, client, save/replay and lockstep tests.

The client uses the query contracts in `Ariel.Rules`, and shows what a mod adds through
the screen contract (see Mod screens below). It references no mod, neither a mod's API
nor its implementation, nor a test-ruleset assembly.

The shipped mods are listed once, in `build/Mods.props`: `ArielMainMods`, and
`ArielOptionalMods` (the optional feature mods, `ArielOptionalFeatureMods`, plus the
alternative rules mods, `ArielAlternativeMods`, which replace part of a base module).
Every host that stages mods, the game included, imports `build/ModPayloads.targets`,
which makes each listed mod a build-order project reference
(`ReferenceOutputAssembly="false"`), copies the main mods to `mods/` and, for a host
that sets `StageOptionalMods`, the optional mods to `optional-mods/`, removes any other
folder from those two, and links the base modules' `art/` under `rules/`. The client
discovers both folders: main mods load by default, and optional mods are installed but
off until the player enables them in the mod manager (`InstalledMod.EnabledByDefault`,
which stays off when a user or `ARIEL_MODS` copy of a shipped optional mod wins). A
saved profile always decides on its own. The sync check plays every optional feature mod
by default; the build writes that list into its assembly.

## Determinism

Authoritative state uses integer math. Rule code uses only simulation state and
`Simulation.Rng`, not clocks or engine APIs. String identities use ordinal comparisons.
Content follows ordinal id order. Ordered sequences retain their order in saves and
hashes.

Mods increase their manifest version whenever rule semantics change. Content hashes do
not hash DLL bytes.

## Map and plots

`MapSpec(int Width, int Height, bool Wrap)` describes a rectangular, pointy-top odd-row
map. `HexGrid` converts axial coordinates, offset coordinates and row-major `TileId`
values. Columns normalize across east–west wrap. Rows never wrap.

- `HexGrid.Neighbors` returns distinct neighbors in direction order, without
  self-neighbors. It returns a value type (`NeighborTiles`), so a `foreach` over it
  allocates nothing; LINQ over it boxes it once.
- Directions are east, northeast, northwest, west, southwest and southeast.
- `HexGrid.Distance` measures the shortest distance across wrap images.
- `HexGrid.Range` and `Ring` clip to the map and enumerate distinct tiles in ascending
  tile-index order.
- `Hex.DistanceTo`, `Hex.Range` and `Hex.Ring` describe the unbounded plane, not map
  topology.

`GameState.Plots[tile.Value]` stores terrain, height, feature, bonus, improvement,
route, river and cliff edge bits, owner, culture, visibility and area id. Culture uses
sorted player ids. Revealed and visible teams use compact `TeamMask` bitsets, without a
fixed team-count limit. Bitsets enumerate team ids in ascending order. Dense team ids
minimize their storage.

`Plot.Height` stores the tile's tier: deep water `-2`, coast or lake `-1`, flat land
`0`, hills or a raised flat `1`, peak `2`. `RiverEdges` and `CliffEdges` store six bits
in direction order. `GameState.SetRiver` and `SetCliff` mirror shared edges on both
plots, and off-map edges never carry either bit. A cliff bit is only the presence mask;
the raised side is derived by `GameState.CliffLifts` from the two heights, so no
separate lift mask is stored in live state. `SetCliff` only raises the named side, to
one tier above the other and never above a peak. The map rules live in `CliffRules` and
are reported by `mise run validate`; the game neither repairs nor refuses a map at load.

`IMapGenerator.Generate(MapSpec, Plot[], DeterministicRng, ContentDb)` fills every plot.
`IMapGenerator.PreviewLand(MapSpec, seed, ContentDb)` is the land step of that
generation and must return the same land/water mask for the same seed. It reads a fresh
stream, so a setup screen can draw a world's coastline without advancing the game's RNG;
the new-game screen does exactly that, on a worker thread, before the player commits to
a map. Cities and units retain canonical axial positions. The client renders one map
image, without duplicate wrap plots.

### Cliffs

A cliff is a step in the ground on the edge between two plots, at least one of them
land. `World` owns the rules; movement and the client read the plots. See
[cliff-rendering.md](cliff-rendering.md) for the capture workflow and the visual
acceptance checks.

- State. `Plot.Height` is authoritative and is part of the save, the state hash, the
  clone and the fog memory. `Plot.CliffEdges` is the six-bit presence mask in direction
  order, mirrored on the neighbour. `GameState.CliffLifts(tile)` derives the raised side
  by comparing the two heights; it is never stored in live state.
  `GameState.SetCliff( high, direction, present)` writes both presence bits and raises
  `high` to `min(low.Height + 1, Levels.Peak)`. It never lowers a height, so clearing a
  cliff leaves the height to be justified by another edge. Off-map edges never carry a
  cliff, and the rules make water never the high side. `RevealedPlotSnapshot` carries
  `Height`, the cliff bits and a derived `CliffLiftEdges` captured by
  `VisibilityService`, so fog remembers which way a step drops without revealing the far
  tile.
- Generation. `ContinentsGenerator` calls `CliffGenerator.Generate` after rivers and
  before features. It draws its noise from a restored copy of the RNG state, so cliff
  generation leaves every other random stream unchanged. It fills 20% of land/sea edges
  through ranked smooth noise (scale 6, two octaves, range 0–999), with a 400-point
  bonus for Hills and Peak. River mouths and sea-edge river endpoints stay beaches. Each
  coastal area keeps one beach, and islands of at most four tiles keep half their sea
  edges open. It then ranks land/land edges (scale 9, two octaves) with a relief bonus
  and a river bonus, lifts the higher side (Peak above Hills above Flat, then noise,
  then tile id) and fills 8% of the candidates. A candidate terrace is accepted only if
  the tile's existing cliffs still step (`StepsHold`) and the new mass has a legal slope
  out (`SlopesNear`). After terraces, the generator reconnects severed areas, thins
  terraces that stand too close, and clears the walls named by the slope report in
  bounded passes.
- Edge rules. Both plots carry the bit and the edge has a neighbour. Land/land with no
  peak: exactly one tier of difference; a flat raised to `1` counts as a hill, and two
  hills, two raised flats, or a hill and a raised flat have no step. Land/land with a
  peak: one or two tiers, the peak is always the high side and never the low side.
  Land/water: any land height against the water, with an explicit bit, lakes included;
  no step rule. Water/water: never. A plot's height must match its ground, except that a
  flat may stand at `1` while a land cliff drops from it.
- Spacing. Separate terraces need room to read as separate features. The raised side of
  one must be at least three hex steps from the raised side of another (two intermediate
  tiles along the shortest path); two raised tiles with one low tile between them are
  distance two and are illegal. Touching raised tiles are one mass, so a ridge, plateau
  or long bluff is allowed however long its rim runs. Coastal land high sides are not
  compared this way. `CliffRules.CliffSpacing` is the implementation.
- Slope and enclosure. A raised mass is the connected group of cliff-lifted land tiles.
  Every mass must have at least one uncliffed edge to ramp out of. Every uncliffed
  land-to-land step of the mass is a slope, one edge wide (0.5 world units either side
  of the midpoint) and `Lattice.CliffRamp` (1.6) long; its sweep must reach the ground
  below before it meets another face or another mass's slope. A mass walled in on every
  edge, and two slopes that meet in the gap between two raised tiles, are illegal. The
  control applies to any land tile that is the high side of a cliff, including a hill or
  peak that already stands high. `CliffRules.SlopeProblems` is the report, `SlopesHold`
  and `SlopesNear` let the generator ask locally, and `SlopeWalls` names the wall to
  clear.
- Walkability and access. A cliff may not cut a land area in two. The generator
  reconnects a severed area by opening the first cut edge, so `Plot.AreaId` still means
  "reachable on foot"; pathfinding, cities, barbarians and naval blockades need no
  special case. A start or city tile keeps one open sea edge (the beach rule) and, when
  every edge is walled, one land edge; `EnsureAccess` runs when starts and cities are
  placed. `mise run validate` reports a hand-made map that breaks any of these rules.
- Movement and sight. Cliffs block land units from boarding, landing, attacking, or
  walking across the edge. Ships cannot enter or leave a land tile across a cliff,
  including friendly cities. The Amphibious promotion does not bypass cliffs.
  `CanMoveAllTerrain` units and aircraft ignore them. Ranged attacks, aircraft, and
  coastal building/yield eligibility do not change. Pathfinding uses the same rules, and
  naval AI selects ports and landing edges with beach access. `VisibilityService` reads
  `Height` for sight: water and flat add 0, hills and raised flats add +1, peaks add +2.
  A terrain change after map creation (`ITerrainChanges`, used by the GlobalWarming mod)
  clears the cliffs on a tile that becomes water and settles the tile and its neighbours
  back to the height their ground implies.
- Look. `TerrainSnapshot` carries `Heights`, `Cliffs` and `CliffLifts`. `TerrainField`
  raises the lifted side by up to `CliffRise` (0.22) over its whole tile and eases bare
  neighbouring ground up to it over `CliffRamp` (1.6), but a ramp never crosses a cliff:
  the ground below a land/land cliff takes none of the rise, so the edge is a step
  rather than a shoulder. The blend is sharpened across the edge (`CliffSharpness` 45)
  and overlapping lifts combine with a maximum, so the ground never rises more than one
  rise above its normal height.
- Run ends. `BuildLiftScale` measures each run of lifted tiles from its caps. A
  multi-tile run tapers from `CliffEndScale` (0.64, about 0.14 world units at the
  default `CliffRise`) at an end tile to full height over up to `CliffEndTaper` (2.5)
  tiles along the run, shortened to the run's own half-length; a run of three or more
  reaches full height in its middle, while a two-tile run has no interior and both tiles
  sit at about 0.14. Beyond the end, the adjacent tile's ground eases from about 0.14 to
  0 (the current `CliffEndRamp` is 2.4 world units, a little over one tile), assuming
  flat land with no hill, peak or water. A single isolated lifted tile keeps full
  `CliffRise` (0.22); its bare adjacent ground ramps from 0.22 to 0 over `CliffRamp`
  (1.6). If the tile has no bare edge at all (every side is a cliff or the map edge),
  there is no ramp and the face drops the full 0.22.
- Face and rock wall. The field drops a cliff within one `PeakResolution` lattice step,
  and the mesh keeps its vertices on the lattice, so the face is a steep slope about
  0.064 world units wide; pulling vertices onto the cliff line would flip triangles that
  cross it. `DrawPoint` finds the cliff line, and the rock wall stands against it. At a
  corner where two cliff edges meet, the intended look is a slight smoothing, not a
  razor arris and not a broad rounded cove; `FilletAt` adds that fillet. A cliff with a
  bit but no height step draws no wall, and `mise run validate` reports it.
- Rock scatter. Every known cliff whose lifted side is known carries a wall from the
  lifted side. A coastal cliff (`EdgeRocks`) draws 22 columns per edge on the waterline,
  with sea stacks and surf only where the lower side is water. A land/land cliff
  (`LandEdgeRocks`) draws 48 pillar positions per edge; each pillar finds the drawn face
  with `DrawPoint`, stands `FaceOut` (0.03) outside it, probes the ground on several
  rings for its top and foot, and yields a wide, short plinth at its foot, so the wall
  is thickest at the ground and thins to pillars at the crest. Cliff rocks are exact
  scatter: they are never thinned. A land/land cliff whose lift is unknown stays bare,
  because a wall with nothing behind it reads worse than no wall.
- Colour. The mesh carries the sharp cliff share in `UV.x`; inside that band the palette
  transition drops its wander and narrows to the step's own width, so the raised top
  keeps its own ground instead of taking the colour of the tile below it. Ordinary props
  are kept off a cliff face when the cliff share is above 0.2 and the normal is steeper
  than 0.8.
- Rivers. Rivers run along hex edges in this ruleset, so a river edge may also carry a
  cliff: `RiverMesher` turns the channel downhill over the face, and the water shader
  foams where it does. The generator keeps river mouths and sea-edge river endpoints
  open and scores river edges higher (`RiverFallBonus`) so some rivers pour over a
  cliff.

## Teams and entity data

Players have `TeamId`, civics, culture and treasury. Each player defaults to a separate
team. Teams hold members, known techs, a research target, progress per tech and war
relations. `Simulation.TeamOf(player)` and `KnowsTech(player, tech)` provide rule
access. Changing a research target retains its progress. `GameState.SetWar` keeps the
war matrix symmetric; only the Relations module calls it during play (see Relations
below).

Cities include a generic `ProductionQueue` of
`ProductionOrder(Kind, ContentId, Progress)` entries. Cities owns feature queues, paused
item progress, completion snapshots, and normalized overflow. Test rules live in
`tests/Ariel.Tests/TestRuleset`. `GameState` contains plain data and rebuildable lookup
caches. Caches do not enter saves or hashes. `UnitById`, `UnitsAt`, `CityById` and
`CityAt` use indexes. Runtime edits use `AddCity`, `RemoveCity`, `AddUnit`, `RemoveUnit`
and `MoveUnit`. After bulk data edits, `RebuildIndexes` restores the caches.

## Mod registration

Each mod folder contains `mod.json`, the mod's DLL, the API assemblies it publishes or
compiles against (see Mod APIs) and optional JSON sidecars. Dependencies determine load
order. Ordinal mod ids break ties. Ids use `modid:name`. Registration requires the
owning namespace. `references` names the mods whose content a mod's rows name, and
`optionalReferences` the mods it names content of only when they are loaded: the mod
registers those files after `IModContext.IsLoaded(modId)`, and the loader neither
requires nor orders by them. Overrides can replace earlier content.

- `ctx.Content<T>()` returns `ModRegistry<T>` for any `ContentDef` subtype.
- `ContentDb.Get<T>()`, `Get<T>(id)` and `TryGet<T>(id, out item)` resolve generic
  content.
- `ctx.RegisterService<T>(name, service)` registers a non-content implementation under
  its shared interface.
- `ContentDb.Services.Get<T>()` returns implementations in mod-load and registration
  order. A contract that is itself `IHasId` (planners, production wishes, valuers,
  production kinds) is found by the implementation's own id, so a second implementation
  of it with an id already taken fails registration, during content load. Use it for
  seams with many implementations (`IModifierSource`, `IRequirementEvaluator`,
  `IProductionKind`) and for a mod's own service. The two many-implementation seams that
  clients and planners read, unit orders and support fire, are also bound as lists on
  `GameRules` (below).
- `sim.Service<T>()` (or `content.Services.Find<T>()`) returns the one service
  registered under `T`, or null when no loaded mod registered one, and throws when
  several did. It is the lookup for a contract one mod provides, above all an interface
  of a mod's published API. The answer is cached per contract type once content freezes
  (an array slot per type, no registry search), so planners and rule code may call it on
  hot paths and from parallel AI scoring.
- `sim.Rules()` (or `content.Rules()`) returns `GameRules`: one property per base
  service (`Units`, `Combat`, `CityYields`, `Visibility`, `Relations`, ...), a nullable
  property per base-owned seam one mod answers, and a list per seam many may answer (see
  "The base game's seams" under Mod APIs). It has no property typed by a mod's own
  service; a mod's service is found with `sim.Service<T>()`. `GameRules.Bind` fills them
  from the registry once, when content freezes, so rule code reads a field instead of
  searching the registry on every call. A base module still registers each service, so
  service identity stays in the content hash.
- A feature that gives units an order registers an `IUnitActionSource`, which offers
  ready-made `(id, label, command)` candidates for a unit. The client validates and
  lists every source's offers (`GameRules.UnitActions`) without naming the commands, so
  a mod adds an order without a client change. Artillery (the RangedCombat mod) and air
  missions (the AirCombat mod) use it, and so does the base game's mission support,
  which offers religion, corporation, spy and great person missions; cargo and
  promotions are still listed by the client itself and should move to sources.
- A feature that lets a unit hurt a tile without entering it registers an
  `ISupportFire`. AI assaults ask every kind in registration order
  (`GameRules.SupportFire`) for the command that fires a unit at the target, instead of
  naming bombardment and ranged strikes.
- The RangedCombat mod is the model for a military feature outside the base game. It
  owns the bombard and ranged-strike commands, their rules, its unit orders and its
  support fire. Military keeps what such fire acts on and offers it as entry points:
  `ICombatService.CityDefense`, `BombardResistance`, `DamageCityDefense`, `Collateral`
  and `RecordStrike`, and `IUnitService.Effect` and `SpendAttack`. The unit and building
  fields that describe the weapons and that the base game also reads (`BombardRate` and
  `BombRange`, which the computer player's siege and naval planning weigh, and
  `BombardDefense`, which city defence sums) stay in the base schema; the strike
  accuracy only this mod reads is its own `UnitRangedCombatDef` row
  (`BombAccuracyPercent`). Without the mod no fire is offered and siege units fight only
  in melee.
- The AirCombat mod follows the same model for aircraft (see Air combat under the
  military rules). It owns the air-mission command, rebasing, reconnaissance, air
  strikes, bombing and interception, the unit panel's mission orders, and the computer
  player's air planner and aircraft production. Military keeps where an aircraft may
  stand and offers `IUnitService.ValidateRebase`, `Rebase` and `Destroy`, and
  `ICombatService.CanDefend`, `AirStrikeModifier` and `AwardExperience`, beside the
  entry points ranged fire uses.
- A mission is something a unit does where it stands, usually to the city it stands in.
  A feature registers each kind as an `IMission` (`Subjects`, `Label`, `Validate`,
  `Terms`, `Resolve`), and the base game's `IMissionService` (`GameRules.Missions`, in
  Military) does what every mission shares: it checks that the unit is the player's,
  alive, able to act (moves left) and, unless the kind says `NeedsCity` is false, in a
  city; it rolls `MissionTerms.Chance` once, removes the unit as `MissionTerms.Fate`
  says, publishes `MissionResolved`, refreshes sight, and offers every legal mission in
  the unit's panel. A mission that needs no city reads `MissionOrder.Site`, the city the
  unit stands in or null, and `MissionResolved.City` is then -1; `MissionOrder.City` is
  the checked city of a mission that needs one. One command, `PerformMissionCommand`,
  carries them all. Religion (`religion:spread`, `religion:inquisition`,
  `religion:shrine`), the Corporations mod (`corporations:spread`), the Espionage mod
  (one `espionage:*` kind per spy mission) and the GreatPeople mod (one `great_people:*`
  kind per great person action) are built on it. A mission collects its own price and
  publishes its own event for what it changed. Planners still choose missions per
  feature: the contract says what is possible and on what terms, not what it is worth.
- `ITurnSystem` retains explicit `(Order, Id)` execution order.

Registries freeze after load. Definitions and their nested collections must not change
after that point. The content hash includes canonical definitions, loaded mod
ids/versions, command identities, service order and state-component identities.

### Replacing content catalogs

A mod that brings its own setting, such as a period game, names the catalogs it replaces
in `mod.json`: `"replaces": ["research:TechDef", "military:UnitDef"]`, the owning mod
and the row type. It works on a base module's catalogs and on another mod's.

- A replaced catalog's rows are not read or registered. The replacing mod depends on the
  owner and registers its own rows in its own namespace.
- Attachments to a replaced row are dropped, and a `{link:id}` in prose to one is left
  as text. Any other row that still names one fails the load, so the mod either
  overrides that row or replaces its catalog too. An overridden row's references to
  other rows may name what the overriding mod declares; its modifier keys and commerce
  types are still checked as the owning module's, so a mod adds those by amendment.
  Catalogs are closely linked: replacing the techs means replacing or overriding nearly
  everything that requires one.
- Two mods cannot replace one catalog.
- `"excludes"` names mods that cannot share a game with this one. The mod manager leaves
  them out while this mod is enabled, so choosing the setting is one choice.
- Setup defaults that name a replaced row fall back to a loaded one. A mod can register
  its own `ISetupPolicy`; the last policy with an answer wins.
- Eras: a `hidden` era is never the default start, for one that only supplies the
  technology and buildings a later start begins with. The client's set-up offers no
  choice of era. `calendarPercent` places the date apart from `startPercent`, which
  orders the eras.
- A game speed's turn increments are all in months (`months`) or all in days (`days`,
  with `months` 0), counted from 1 January of the rule constants' start year.
- Code that looks content up by id, such as city and route appearance, has no entry for
  new ids; the mod registers its own service for them.

`tests/Ariel.Mods.Tests/CatalogReplacementTests.cs` is a working example: its stand-in
conversion replaces every base catalog listed in its `Catalogs` table and is played by
the computer.

### Mod APIs

A mod publishes its own API so that other mods, the client and tests can build on it
without the base game naming it. The API is a separate assembly, by convention
`src/Mods/<Mod>/Api/Ariel.Mods.<Mod>.Api.csproj` (the mods' `Directory.Build.props`
keeps `Api/` out of the mod project). It holds the mod's service interfaces, commands,
domain events, saved state and content definitions, in the namespace `Ariel.Mods.<Mod>`,
references only `Ariel.Core`, `Ariel.Rules` and other mods' APIs, and is marked
`[assembly: ModApi("<mod id>")]`. The mod's manifest names it:
`"api": "Ariel.Mods.<Mod>.Api.dll"`. The mod implements the API and registers its
services under the API's interfaces.

The loader (`ModApis`) keeps exactly one copy of each API assembly in the process, so a
service registered under an API interface is found under that same type by every mod,
the client and the tests:

1. A copy already shared wins.
2. Otherwise the host's copy: if the context that loaded `Ariel.Core` (the default
   context, or Godot's own) resolves the name, because the host was compiled against the
   API, that copy is shared.
3. Otherwise the copy in a mod folder is loaded once into a shared API context.
   `ModLoader.FromDirectories` publishes the API every provider's manifest names before
   any mod code runs, so the provider's copy wins over its consumers' copies.

A mod's load context sends every reference that is an API (a file marked `ModApi`) to
that one copy; anything else a mod carries stays private to it. A consumer's build
copies the APIs it compiles against into its own folder (a normal project reference), so
it still loads when the provider is absent or disabled: the API types resolve and
`sim.Service<T>()` returns null. The client and tools reference the APIs they present,
so their output has the host copy. Copies in several mod folders are therefore expected
and harmless. An API built against a different version than the shared copy binds to the
shared copy anyway; change the API compatibly or bump the provider's manifest version.

Manifest fields and API use:

- Compiling against another mod's API needs no manifest entry. Treat the provider as
  optional: check `sim.Service<T>()` for null and degrade. The client reads both
  published APIs this way.
- List the provider in `dependencies` when the consumer cannot work without it, or must
  register after it (to override its content, for example). Loading then requires the
  provider, and it registers first. Services are looked up only after content freezes,
  so using a service alone never needs registration order.
- List the provider in `references` when the consumer's content refers to the provider's
  content ids. That too requires the provider, without ordering.
- Never make the base game reference a mod API. When base rules need an answer from a
  mod, the base game owns a small seam, named after the question it asks, and the mod
  implements it (below). Without the mod the base game applies its default. Base content
  names victories only by `VictoryIdentityDef`, which therefore stays in Foundation. No
  base row names a religion or a corporation, so neither has a base identity:
  `ReligionDef` is the Religion API's and `CorporationDef` the Corporations API's, and
  each type declares its leaf kind itself with `[ContentLeafKind]` (`religion`,
  `corporation`; Religion's `ReligionConditionDef` adds `religion-condition`, see
  content-schema.md); `ProjectDef` belongs to the ProjectsVictory API, while
  `VictoryDef` is the Victory module's, so a mod adds a victory as base content. The
  computer player follows the same rule: it knows no feature mod, and a feature mod
  contributes the planner that plays it (`IAiPlanner`), the production it wants
  (`IProductionWishes`) and what its content is worth to the AI (`IAiValuer<TSubject>`,
  all below).
- A mod's API interface may extend the seam it answers
  (`ITradeRouteService : ICityTradeLinks`, `IRevolutionService : ICityUnrest`), and the
  mod registers its service under both. A seam answered by a helper (a capital weight, a
  free-building grant) is registered on its own.

#### The base game's seams

Each seam lives in `Ariel.Rules/Contracts` beside the rules that ask it. A nullable
`GameRules` property means one mod answers; a list means every registered answer counts.

| Seam                                            | `GameRules`                                      | Asked by                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Answered by                                                                                                                                                  | Without an answer                                                                                                            |
| ----------------------------------------------- | ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| `IUnitTrainingRule`                             | `TrainingRules` (list)                           | production eligibility, for why a city may not train a unit beyond its requirements                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Corporations (executives with Realistic Guilds/Corporations, and an executive the training civilization's `CivilizationCorporationsDef` replaces or removes) | no unit is refused                                                                                                           |
| `IAirOperations`                                | `AirOperations`                                  | production eligibility (aircraft), the intercept activity                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | AirCombat                                                                                                                                                    | aircraft are refused with "Air operations are unavailable"; no unit can stand on intercept                                   |
| `IBuildingRule`                                 | `BuildingRules` (list)                           | production eligibility, for why a city may not build a building beyond its requirements; also the unit side through `IUnitTrainingRule`                                                                                                                                                                                                                                                                                                                                                                                                                                                                | Religion (a faith's buildings need it present or as the state religion; inquisitors need a state religion that allows them)                                  | no building is refused                                                                                                       |
| `IRazeProtection`                               | `RazeProtections` (list)                         | conquest, before the raze roll of a city the computer player takes, beside its own reasons (a former capital, a world wonder, a strategic resource)                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Religion (a holy city)                                                                                                                                       | only the base reasons keep a city                                                                                            |
| `ICitySiteSurvey`                               | `CitySites`                                      | the simulated start, for each nation's capital and further cities                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | the computer player (`ai`), with its `SitePlanner`                                                                                                           | the option does nothing: nations start with settlers                                                                         |
| `IAttitudeSource`                               | `AttitudeSources` (list)                         | Diplomacy's attitude, for every pair; `AttitudeGrowth.Of` grows a counter towards a limit as the base reasons do                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Religion (`religion:same_religion`, `religion:different_religion`, from its own counters)                                                                    | personality, borders, wars, agreements, deals, civics and memories alone                                                     |
| `IDealAppraiser`                                | `DealAppraiser`                                  | the Diplomacy screen, to predict a computer leader's answer to a deal                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | the computer player (`ai`)                                                                                                                                   | no prediction is shown                                                                                                       |
| `ICapitalWeight`                                | `CapitalWeights` (list)                          | Cities, when a lost capital moves                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Religion (one per faith), Corporations (one per branch), GreatPeople (two per settled great person)                                                          | size, yields, level and culture alone                                                                                        |
| `IFreeBuildingGrants`                           | `FreeBuildingGrants` (list)                      | Cities, for empire-wide free buildings                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | ScriptedWonders                                                                                                                                              | only constructed buildings grant                                                                                             |
| `ICityUnrest`                                   | `CityUnrest`                                     | Religion (inquisition compensation calms the city) and its planner, the great people planner                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | Revolution (the instability index)                                                                                                                           | no unrest; compensation is paid in gold                                                                                      |
| `ICityTradeLinks`                               | `TradeLinks`                                     | Religion, for natural spread                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | Trade                                                                                                                                                        | spread follows city connections only                                                                                         |
| `ITradeTerms`                                   | `TradeTerms` (list)                              | Relations (`MayTrade`, `FreeTrade`), so deals and trade routes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Diplomacy (embargoes in deals), Votes (sanctions, free trade)                                                                                                | teams at peace trade as their borders allow                                                                                  |
| `ICivicRestrictions`                            | `CivicRestrictions` (list)                       | Government, when a player changes civics                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Votes (forced civics)                                                                                                                                        | only requirements, anarchy and the cooldown limit a change                                                                   |
| `ICombatLeaders`                                | `CombatLeaders`                                  | Military, right after combat earns general points                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | GreatPeople (Great General births)                                                                                                                           | general points accumulate                                                                                                    |
| `IMovementBarrier`                              | `MovementBarriers` (list)                        | Military movement, before any unit moves without attacking                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | ScriptedWonders (border wonders, which bar only barbarians)                                                                                                  | nothing bars a move                                                                                                          |
| `IEmbarkRule`                                   | `EmbarkRules` (list)                             | Military movement, for a land or sea unit entering a plot its domain forbids (the cheapest `EntryCost` prices it, kept in the query's per-plot cost; routes do not count), for landing (`LandingEndsMoves`), for attacks from or onto such a plot (every `MayAttack` must allow), for whether an embarked unit has combat strength (`Defenceless` from any rule: it never defends, and an enemy entering its plot destroys it without a fight or capture) and, through `CanEmbark`, the pathfinder's guard against searching across water; also unloading and disbanding, which may leave cargo afloat | Embarkation (land units onto water once their team knows a technology)                                                                                       | no unit embarks: such plots are "Wrong domain" and land units only cross water as cargo                                      |
| `IRecurringCost`                                | `RecurringCosts` (list)                          | Economy's recurring costs, beside city maintenance, civics, units and supply; its total is added before inflation, so settlement, the forecast, AI affordability and the client total include it (ledger line `economy:feature_costs`)                                                                                                                                                                                                                                                                                                                                                                 | Infrastructure (route and fort upkeep)                                                                                                                       | Economy's own costs only                                                                                                     |
| `IDeficitRelief`                                | `DeficitReliefs` (list)                          | Economy's gold reconcile, every turn a nation ends in debt, before it disbands units; units are disbanded only while net gold stays negative after a source shed something                                                                                                                                                                                                                                                                                                                                                                                                                             | Infrastructure (puts routes and forts in disrepair)                                                                                                          | units are disbanded from the second turn in debt                                                                             |
| `IBuildUpkeep`                                  | `BuildUpkeep` (list, summed; hundredths of gold) | the client's worker build tooltip ("+0.10 gold per turn"); the AI worker planner subtracts it from a job's value (gold counted as commerce) and takes no priced job while net gold is negative                                                                                                                                                                                                                                                                                                                                                                                                         | Infrastructure (the upkeep a build adds or removes)                                                                                                          | builds show no price                                                                                                         |
| `IBuildingFounder`                              | `Founders` (list)                                | Cities: production eligibility for a building that names something to found (`BuildingDef.Founds`, a `LeafReference` such as `{"kind": "religion", "id": "religion:buddhism"}`), and every `BuildingCompleted`                                                                                                                                                                                                                                                                                                                                                                                         | Religion (founding wonders, kind `religion`), Corporations (its own headquarters and Master Guilds, kind `corporation`)                                      | such a building is refused with "Nothing founds what this building would found"; great people never construct one either way |
| `IContentCheck`                                 | (list, run once by `GameRules.Bind`)             | the load, once content freezes, for invariants that read other mods' rows                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Corporations (one founding building per corporation, no building or unit naming an undefined corporation, every executive trainable)                         | nothing is checked                                                                                                           |
| `ICityResourceSupply`                           | (list, read by `ResourceAccess.Supplied`)        | `ResourceAccess.Counts` and Cities' city bonus set, for every city use of a resource (never for trade: `ResourceAccess.TradeCounts`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Corporations (a branch's produced resource)                                                                                                                  | a city has only its network and deal copies                                                                                  |
| `IProductionCompletion`                         | (registry)                                       | Cities, for a finished order of a kind it does not own                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | ProjectsVictory (projects)                                                                                                                                   | nothing                                                                                                                      |
| `IVictoryCondition`                             | `VictoryConditions` (list)                       | the victory check, for each enabled `VictoryDef` by the condition its `Rule` names                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | Victory (conquest, domination, cultural, time), ProjectsVictory (the space race), Votes (the diplomatic victory)                                             | a victory naming an unregistered condition fails the load, so the victory is simply absent                                   |
| `ITimerKind`                                    | (registry, read by `ITimers`)                    | the Foundation timer store (Timers), for each timer by the kind it names                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Events, Espionage, Revolution                                                                                                                                | starting a timer of an unregistered kind throws                                                                              |
| `IUnitActionSource`, `ISupportFire`, `IMission` | `UnitActions`, `SupportFire`, `MissionKinds`     | the client, AI assaults, missions                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | base modules and mods                                                                                                                                        | see above                                                                                                                    |

Mods also consume each other's APIs directly, always as optional: Espionage asks the
Revolution API to incite a revolt, Revolution asks the GreatPeople API whether a golden
age calms a city, GreatPeople prices a trade mission from the Trade API, and Revolution
(religious tension) and GreatPeople (prophets' shrines) read the Religion API. Each
references the provider's `Api` project and treats a null `sim.Service<T>()` as
"absent".

#### Content attachments

A mod that has something to say about another module's definition attaches its own row
to it instead of asking for a field on the other module's schema. The row type derives
from `ContentAttachment<TTarget>` in the mod's API and is an ordinary `ContentDef` in
the attaching mod's namespace, with a `Target` naming the definition it is about. Trade
attaches `CivicTradeDef` to civics (`trade:mercantilism` about
`government:mercantilism`), Corporations `CivicCorporationsDef`, Religion
`CivicReligionDef` (state religion, inquisitions, spread and the state-religion
bonuses), Revolution `CivicRevolutionDef` and ProjectsVictory `CivicProjectsDef`.

The base schema keeps only the fields the base game reads, except fields kept for
planned work: the advanced start costs and points (`AdvancedStart*`) and the nuclear
fields (`AllowsNukes`, `AllowsNuclearStrikes`, `NukeImmune`, `NukeRange`,
`NukeModifier`, `NukeExplosionRand`), which wait for the roadmap's advanced start and
nuclear weapons. An attachment that keeps unread fields for rules its mod does not run
yet says so on its type (`CivicDiplomacyDef`, `CivicTradeDef`, `CivicRevolutionDef`,
`CivicProjectsDef`). A field that only a mod reads is that mod's attachment, one type
per (mod, target type) named `<Target><Mod>Def`. A rule constant only a mod reads is a
row about the base game's single `RuleConstantsDef` (`trade:rule_constants` about
`foundation:rule_constants`, type `RuleConstantsTradeDef`), and a setting that varies by
game speed, handicap, era or world size is a row about that speed, handicap, era or
world size, so a mod's numbers sit beside the row they vary with. A mod reads a
definition with no row as its type's `None`, whose values are the type defaults the base
field had, so a missing row changes nothing. A field two mods read stays with the mod
that owns the concept, and the other reads it through that mod's API, unless that would
make one mod's rules depend on the other being loaded: `InterceptionPercent` (AirCombat
interception and Espionage's spy interception) and `ConstructibleBuildings` (great
people's buildings and Religion's shrines, whose prophets also come from technologies)
stay in base. The mods' rows:

- Trade: route slots and profit (`BuildingTradeDef`, `TechTradeDef`, `YieldTradeDef`,
  `WorldSizeTradeDef`, `RuleConstantsTradeDef`).

- GreatPeople: which person a building or specialist produces, what a great person can
  do, golden age yields and length, and the per-speed and per-era great people percents
  (`BuildingGreatPeopleDef`, `UnitGreatPeopleDef`, `SpecialistGreatPeopleDef`,
  `YieldGreatPeopleDef`, `TechGreatPeopleDef`, `GameSpeedGreatPeopleDef`,
  `EraGreatPeopleDef`, `RuleConstantsGreatPeopleDef`).

- Religion: a building's faith and its need for a religion or a state religion, faith
  spread, state religion yields and shrines (`BuildingReligionDef`), missionaries'
  spreads and the inquisitor (`UnitReligionDef`), a trait's non-state religion commerce
  (`TraitReligionDef`), a leader's regard for shared and other faiths
  (`LeaderReligionDef`) and the spread, decay, inquisition and conversion constants
  (`RuleConstantsReligionDef`). What it adds to base rows amends them: the Shaolin
  Temple's promotion and the throne room's palace alternatives
  (`BuildingGrantsReligionDef`), the great prophet's shrines and the crusader's and
  Shaolin monk's promotions (`UnitGrantsReligionDef`), each civilization's religious
  buildings and units and its starting Folklore (`CivilizationReligionDef`) and the
  leaders' memory weights for accepted and refused faiths and their favourite civics
  among Religion's (`LeaderReligionDef`). The amending fields of buildings and units
  live in their own `Grants` types because Espionage amends `BuildingReligionDef` rows,
  and an amended row may not amend. GreatPeople, which skips shrines when a great person
  builds, reads `BuildingReligionDef` through the Religion API it already references.

- Corporations: executives' spreads, the per-handicap and per-world-size maintenance
  percents, and a civilization's overrides of the mod's own executives
  (`UnitCorporationsDef`, `HandicapCorporationsDef`, `WorldSizeCorporationsDef`,
  `CivilizationCorporationsDef`). It also registers `BuildingGreatPeopleDef` rows, the
  Great People mod's type, about its own founding buildings.

- Espionage: spies and counter-spies (`UnitEspionageDef`), and what it adds to base
  rows, which amend their targets (see "Content amendments"): espionage amounts, spy
  slots and free spies on buildings (`BuildingEspionageDef`), civics' espionage and spy
  specialist effects (`CivicEspionageDef`), traits' and specialists' espionage
  (`TraitEspionageDef`, `SpecialistEspionageDef`), a civilization's versions of the
  mod's spy units (`CivilizationEspionageDef`) and each leader's attitude to a caught
  spy (`LeaderEspionageDef`).

- Votes: a seat building's forced candidacy, in the `BuildingVotesDef` row that already
  names its council.

- AirCombat: mission range, strike limit, bombing, evasion and strike damage
  (`UnitAirCombatDef`, `ImprovementAirCombatDef`, `RuleConstantsAirCombatDef`).

- RangedCombat: strike accuracy (`UnitRangedCombatDef`).

- Barbarians: when barbarians first appear and how much unclaimed land or water feeds
  one (`HandicapBarbariansDef`, `GameSpeedBarbariansDef`, `EraBarbariansDef`).

- GlobalWarming: a feature's defence against warming (`FeatureGlobalWarmingDef`).

- Loading validates an attachment like any definition: `ModLoader.Json` rejects an
  unknown property, `Target` is a content reference to `TTarget` (a missing id or one of
  another kind fails), and the target's mod must be in the attaching mod's `references`
  or `dependencies`.

- When content freezes, `ContentDb` indexes one row per (attachment type, target). Two
  rows of one type about one definition fail the load, because the type's owner could
  not know which to read; another mod that wants to change an attached row overrides it
  by id, like any definition.

- Attachments are definitions, so they are in the content hash: changing attached data
  changes the hash that saves and multiplayer sessions compare.

- The owner reads its row with `content.Attachment<T>(target)`, which is null when no
  row exists (the row's defaults then apply). Presentation reads every row with
  `content.AttachmentsOf(target)`; a row that implements `IDescribedContent` describes
  itself on the civics screen and in the pedia.

The Diplomacy module reads `CivicDiplomacyDef` (`diplomacy:*` rows about Government's
civics) the same way: it came from a mod, and an attachment keeps its rows in its own
namespace and file, so any mod can still attach a row to its own civics.

Attachments replace typed fields where the reading module is a mod or, like Diplomacy,
attaches its rows to another module's definitions. A rule the base game applies to any
calculation is an open effect instead (Modifiers and ledgers).

#### Content amendments

An attachment is read by its own mod. When a mod's content belongs in a field every
reader of the target already reads (the espionage a building gives is one more amount in
its `CommerceChanges`, read by the city yield code, the pedia and the AI), the
attachment amends its target instead: a property marked `[AmendsTarget]` adds into the
target's property of the same name and type when content freezes, after the commerce
types are indexed and before attachments are indexed and content is hashed. The base row
names nothing of the mod, and without the mod nothing is added.

- A commerce vector is summed (over `CommerceTypes.Zero`, so the result carries every
  loaded type); an immutable array is appended to; an immutable dictionary is merged,
  and a key the target already has is an error unless both values are vectors, arrays or
  dictionaries, which combine the same way. Any other field fills in a target field that
  is empty (null), such as the promotion a base building grants when that promotion is a
  mod's; amending a set value is a load error, so an amendment only adds and never
  overrides: replacing a value is an override by id.
- Requirements take alternatives only. Every attachment has its own `Requirements`, so
  the amending field names its target field (`[AmendsTarget(nameof(Requirements))]`) and
  is a map from the id of a leaf that is already an alternative of one `any` group of
  the target's requirements to the requirements that join that group after its own. A
  key that names no such group, or several, is a load error; nothing is removed or
  tightened. Religion's `BuildingGrantsReligionDef` adds the Apadana Palace and the
  Alhambra beside the palace in the throne room's palace group, so without the mod the
  base row accepts the palace, the Great Palace and Versailles only.
- Rows apply in ordinal id order, so the result does not depend on mod load order. The
  amended definition keeps its id and owner; the target's reference attributes apply to
  the amending field, checked against the amending row's mod, which must declare every
  provider it names. The merged target is validated as its own mod registered it, never
  again with the additions, so a base row amended with a mod's ids still needs no
  reference to that mod.
- An amending row is still an attachment: one row per (type, target), and its target's
  mod must be referenced. Two mods that amend one definition use their own types. A row
  that amends another amending row is an error.
- A mod amends a definition of a mod it does not need by listing that mod in
  `optionalReferences` and registering the file only when `IModContext.IsLoaded` says
  the mod is there (Espionage amends the Religion mod's Alhambra and the Corporations
  mod's Mapster headquarters this way).
- The amended values are in the content hash. The merge runs once per content load, over
  only the amending rows (the amending properties of each type are found once and
  cached).

## Setup and presentation services

Mods register these contracts through `ctx.RegisterService<T>()`:

- `ISetupPolicy.Default(SetupField)` supplies an optional default content id.
  `SortOrder(SetupField, string id)` supplies an optional display order. Each field
  permits at most one default provider. Each choice permits at most one display-order
  provider. The client selects the first loaded choice when no default exists.
  Display-order ties use ordinal ids.
- `ISetupPolicy.GameOptions(ContentDb)` supplies optional setup game options.
  `GameCatalog.GameOptions` aggregates these options for the setup screen.
  `SimulationSettings.GameOptions` records enabled option choices. The single-player
  setup screen starts its checkboxes from the player's last choices
  (`MapSetupPreferences.GameOptions`, which keeps only those that differ from the
  option's default). `Simulation.IsOptionEnabled(string id)` checks option state during
  play. The setup screen displays checkboxes for implemented simulation options.
  Remaining option definitions in `src/Ariel.Rules/Foundation/data/game-option.json`
  remain deferred as a future pending item.
- Settings that only change how fast this computer runs a game are not game options.
  `ClientPreferences` (`user://preferences.json`) keeps them outside saves, the state
  hash and lobbies, and the setup screen shows them under "This computer". The only one
  is the experimental "Parallel AI planning" (see the AI waves section); each peer of a
  networked game chooses it independently, since it cannot change a result.
- `IProductionKind` supplies a queue-kind id, tab label, continuous-production flag,
  content candidates, and definition lookup. It also supplies base costs, eligibility
  visibility, validation, and production calculations. The client builds tabs and
  choices from all registered kinds in service order. Continuous kinds show no
  completion turns or progress bar. Cities registers building and unit kinds. Economy
  registers the process kind. Commands require an explicit kind or hurry id, except
  queue-removal commands.
- `ILedgerSourceLabel.Label(Simulation, string source)` supplies optional text for
  mod-owned ledger sources. The client uses the first non-null label in service order,
  then content names or generic text.
- `ITileAppearanceService` supplies optional terrain and feature metadata by full
  content id. `TileAppearance` stores integer RGB, tint percent, mark count, optional 3D
  scatter set name and density, and a terrain's ground spread (0..100, how far its
  ground reaches into neighbouring tiles). `TerrainSurface` enumerates procedural and
  system surfaces (`Cliff`, `Seabed`, `DeepSeabed`, `Unexplored`). Default interface
  methods `Surface(TerrainSurface)` and `Scatter(string feature, string terrain)` allow
  mods to supply surface textures and terrain-specific scatter variants (such as snowy
  pine trees on tundra/snow forests). The client uses the first non-null result in
  service order. Unknown terrain is gray, and unknown features have no marks or props.
- `IUnitAppearanceService.Art(Simulation, Unit)` names other art for a unit while its
  state calls for it, such as a soldier drawn as a boat while it stands embarked
  (`IUnitService.Carriage`). The answer is an id resolved like any content's art, from
  the owning mod's `art/models` and `art/icons` folders. `GameSession.ArtOf` takes the
  first non-null answer in service order, else the unit's own type. The map asks it
  whenever it redraws the units after a command (not every frame) and rebuilds a unit's
  model when the answer changes. A walk replay draws the art the unit has where it
  stands when the step is recorded; battle replays still draw the unit's own type.

`ICityWorkService.DefaultSpecialist(Simulation)` identifies the plain citizen role for
assignment controls. All presentation and setup queries must avoid state changes and RNG
use. Service implementations hold no mutable per-game state. Service identities enter
the content hash. Mods must change their manifest version when service behavior changes.

## Turn phases

`Ariel.Game.TurnPhase` defines shared order slots. Systems use these constants instead
of private numeric priorities. Systems with equal orders run by ordinal `Id`. Additional
orders can use the gaps between slots.

Orders from `PlayerBegin` through `Map - 1` require
`IPlayerTurnSystem.Run(Simulation, int player)`. The scheduler completes this interval
for one player before the next player, in ascending player-id order. Other orders use
`ITurnSystem.Run(Simulation)` once per boundary. The test ruleset's orders lie outside
the player interval.

| Constant             | Order | Work                                                |
| -------------------- | ----: | --------------------------------------------------- |
| `GameBegin`          |     0 | Global begin hooks                                  |
| `PlayerBegin`        |  1000 | Player timers and caches                            |
| `AssignWork`         |  1100 | City work assignments                               |
| `Gold`               |  2000 | Treasury settlement                                 |
| `Research`           |  2100 | Research and discoveries                            |
| `CommerceSpending`   |  2200 | Commerce a feature spends                           |
| `Economy`            |  2300 | Taxes, consumption, inflation                       |
| `CityGrowth`         |  4000 | Food, growth, starvation                            |
| `CityCulture`        |  4100 | City culture                                        |
| `CityPlotCulture`    |  4200 | Plot culture and borders                            |
| `CityProduction`     |  5000 | Production eligibility and work                     |
| `CityCompletion`     |  5100 | Completion effects                                  |
| `CityPostProduction` |  6000 | Decay and later city rules                          |
| `PlayerEnd`          |  7000 | Remaining player maintenance                        |
| `Units`              |  8000 | Units and worker progress                           |
| `Map`                |  9000 | Improvements and map updates                        |
| `Spawns`             |  9100 | Spawns (Barbarians at 9101)                         |
| `Environment`        |  9200 | Global warming (GlobalWarming mod), global founding |
| `Visibility`         |  9500 | Team sight                                          |
| `GameEnd`            |  9900 | Pre-end hooks                                       |

These slots follow `CvPlayer::doTurn` and the city pipeline: gold precedes research, and
growth and culture precede production. Cities processes all owned cities at each city
slot, in ascending city-id order. Completion commits effects in that same order. This
preserves the source pipeline's cross-city stage boundaries without parallel mutations.
New buildings cannot change already-settled gold or research in that turn.

The simultaneous engine resolves submitted commands before these slots. It resolves
global map work after player work, rather than before player activation as in
`CvGame::doTurn`. This boundary adaptation gives worker completions one defined
map-update point. It does not reproduce sequential activation or shuffled source player
order. Most slots reserve future work and do not yet contain systems.

`TurnEnded` follows `GameEnd`, before the turn counter increases. `TurnStarted` follows
the counter increase and precedes AI commands. Both events retain their existing
presentation semantics.

## Feature ruleset setup

The kernel requires exactly one registered `IRuleset`; `ContentDb.Ruleset` resolves it
at freeze. The base game's is `GameRules`, registered by Foundation. It requires
`SimulationSettings.WorldSize` and fails with a clear error without one. Settings
include `WorldSize`, `GameSpeed`, `Handicap`, `StartingEra`, and one entry in `Leaders`
per player. Empty speed, handicap, era, and generator ids resolve through mod-registered
`ISetupPolicy` services before generation. Explicit ids remain unchanged.
`Simulation.Settings` stores the resolved ids, and saves retain them. World supplies its
generator default. Foundation supplies the speed, handicap, era, and setup-screen
world-size defaults. The test ruleset supplies its own generator default. Without a
generator policy, Core selects the first loaded generator in ordinal id order. Core
never selects a world size implicitly. An optional `Civilizations` entry resolves a
leader shared by multiple civilizations. An incompatible selection fails before
generation.

Foundation resolves dimensions from `WorldSizeDef.GridWidth/GridHeight` times the source
landscape-cell scale of four. Standard therefore contains 84 × 52 = 4368 plots, with
east–west wrap. `State.Map` holds the effective map. `Settings.Map` is the literal map a
ruleset without world sizes uses, as the test ruleset does.

Foundation creates teams and grants civilization and handicap starting technologies.
Civilization free-unit classes resolve through `UnitOverrides`, including explicit
disabled classes. Era and handicap fields supply multipliers, extra
worker/defense/exploration grants, and starting gold. Role selection uses eligible land
units, known requirements, work rate, strength, movement, and exploration suitability.
It approximates `CvPlayer::addFreeUnitAI`, not the full military AI valuation. All
initial units share their player's start plot. Movement rules remain a Military task.

World scores radius-two and radius-three food and production, with coast and fresh-water
weights. It selects habitable starts with minimum wrapped spacing, then improves weak
starts with grass and forest near the center. Normalization never changes water, peaks,
or resource plots. Impossible spacing produces a setup error, not overlapping starts.
The harness `tests/Ariel.Mods.Tests/GameFactory.cs` creates full headless games through
this API.

### Late starts

A game that starts after the ancient era teaches every team all technologies of the
earlier eras (`PlayerRoster.AddEarlierTechs`, eras ordered by `StartPercent`), with or
without a simulated start, and so does a nation that joins later. Disabled and
repeatable technologies are left out. No discovery is announced, so nothing counts as
first discovered and no discovery reward is paid. Civics open up but nations still begin
on their starting civics. Barbarians, where they appear, copy what most teams know, so
these come to them too. Ancient starts are unaffected.

The computer player does not yet cope with this. In 60-turn industrial and modern games
some AI nations run out of gold and lose their army, and they found fewer cities than
without the grant, with or without a simulated start. Its early switch to every civic is
part of the cause; stopping the switch did not remove all of it.

### Simulated start

The game option `foundation:gameoption_simulated_start` (off by default; a mod turns it
on by overriding its `default`) starts every nation established. The starting era sets
the size: `EraDef.SimulatedStartCities` (capital included; zero switches it off for that
era) and `SimulatedStartDefenders` (city defenders per city).
`Foundation/SimulatedStart` runs inside `GameRules.Complete`, so every host builds the
same world from the same settings, after start selection and normalization, which it
does not change.

- Capitals are founded first, then one city per nation per round, in player order, so
  moving first does not win all the good land.
- A capital takes the best site within 2 tiles of the start position. Later cities go
  where the computer player would put them (`ICitySiteSurvey`, answered by `SitePlanner`
  with the whole map known). Every site passes `ICityCommandService.ValidateSite`, the
  rules a settler is held to, and lies on land the nation can walk from its start: no
  water crossing, so no overseas colonies, and every city can be joined by road.
- A nation gets as many cities as fit and there is no second attempt: a cramped nation
  has fewer. One with none keeps its settlers and starts as usual. Otherwise its
  settlers (every unit that can found) are not granted; its other starting units stand
  in the capital, which becomes `Player.StartingPlot`.
- Each nation's cities are joined along the shortest walks from the capital with the
  best route it knows, or before it knows any, the least route there is. The nation's
  team is shown those tiles, since trade only crosses land it has revealed.
- `GameRules.StartsWithCities` tells the computer player that the opening is over, so it
  holds settlers to the economy gates from the first turn. Without this, ancient-era
  nations kept adding cities and far more cities broke away. Some nations still run out
  of gold in ancient-era games.

Once all cities exist, their borders widen (`SimulatedStartCultureLevels`: 1 culture
level up to medieval, 2 from renaissance to modern, 3 after) and the nation is shown the
land they claim, since a border gives no sight. Then roads are laid, buildings given,
land improved and sizes set:

- **Buildings**: from eras before the starting one, so an ancient start has none. They
  are chosen by what they would change in the city, never by id: up to
  `SimulatedStartHappinessBuildings`, then `SimulatedStartHealthBuildings`, then
  `SimulatedStartCommerceBuildings` (at most 3, 3 and 2). Only ordinary buildings the
  city could produce count: no wonder or other limited building, seat of government or
  founder. None may cost the city food, and a commerce building none of its happiness or
  health. A nation's cities are ranked by one trial, and each city checks again before
  it is given one.
- **Improvements** (`SimulatedStartImprovesLand`): no improvement is named in code or
  era data. Among all builds that lay an improvement and that some worker unit performs,
  those the nation could make on the tile (`IWorkerBuildService.ValidateUnmanned`) are
  sorted by what they give: more food, more production at no loss of food, or a
  settlement line. A settlement line starts at an improvement that nothing upgrades
  into, that upgrades, and that gives commerce only (the cottage).
  `SimulatedStartSettlementGrowth` steps it up `ImprovementUpgrade` while the nation
  knows each stage (0 ancient and classical, 1 medieval and renaissance, 2 industrial, 3
  later). Improved tiles are left alone, a resource tile takes only an improvement that
  works it and also stands on open ground or hills, ground that needs no clearing comes
  first, and no gold or chop production changes hands. A kind the content lacks is
  skipped. A build counts when any worker unit in the content performs it, whether or
  not the nation has that unit. Overriding a base worker unit from a test mod to add a
  build failed reference validation, so a mod's own builds were given to a worker unit
  of its own.
- **Size**: `SimulatedStartPopulation` and `SimulatedStartCapitalPopulation` are
  ceilings (2 to 9 for cities and 3 more for capitals, ancient to future). Each city
  grows one size at a time, laying food until the size holds, and stays at the largest
  that held: no food deficit, no angry citizen, and either spare happiness or a
  citizen's food to spare, so one more unhappiness does not starve it. Other cities stay
  below their capital unless the capital holds only one. Shipped starts average from 2.0
  (ancient) to 8.9 (future) for cities and from 4.2 to 11.9 for capitals. Each city
  starts with half its growth threshold of food in store, so a passing shortfall (a tile
  changing hands as neighbours are founded) does not shrink it.
- **Production building**: `EraDef.ProductionBuilding` names the general production
  building an era introduces; a simulated start gives every city the one from the latest
  earlier era that names one, or the civilization's own version of it. Shipped: forge,
  foundry, factory, manufacturing plant and nanofactory. A city that building would
  leave unfed gets the one before it.

`SimulatedStartFoodTests` (E2E) plays these starts and fails on a first-turn food
deficit or angry citizen, or a city starving below its starting size in 30 turns.

Not done: resource hookup, and workers beyond what the era and handicap already grant
(none in the ancient era).

## World services

Clients and mods reach these contracts through `sim.Rules()`:

- `IPlotYieldService.Calculate(Simulation, int player, TileId)` returns
  `PlotYieldResult(YieldVector, Ledger)`.
- `IPlotYieldService.CalculateNature(Simulation, int? player, TileId, bool ignoreFeature = false)`
  returns natural potential; a null player uses no team's knowledge.
- `IWaterService.IsFreshWater(Simulation, TileId)` and
  `IsIrrigated(Simulation, int player, TileId)` return availability.
- `IResourceNetwork.ConnectedCount(Simulation, int player, int city, string bonus)`
  returns physical connected copies.
- `IWorkerBuildService.Validate(Simulation, int player, int unit, string build)` returns
  a rejection reason or null.
- `IWorkerBuildService.Start(Simulation, int player, int unit, string build)` applies a
  validated assignment.
- `IWorkerBuildService.RequiredWork(Simulation, TileId, string build)` returns the
  integer work threshold.
- `IWorkerBuildService.IsWorking(Simulation, int player, int unit)` checks active build
  orders.
- `IVisibilityService.Recompute(Simulation)` updates visible and revealed team masks.
- `IVisibilityService.CanSeePlot(Simulation, TileId observer, TileId target, int team, int range, bool aerial = false)`
  tests line of sight.
- `IVisibilityService.SnapshotOf(Simulation, TileId tile, int team)` returns
  last-observed plot state.
- `INavalBlockadeService.IsTileBlockaded(Simulation, TileId tile, int team)` and
  `IsCityBlockaded(Simulation, int city)` query naval blockades.
- `ITerrainChanges` (`GameRules.TerrainChanges`) is the entry point for a rule that
  reshapes plots after the map exists. `FeatureFits(Simulation, TileId, string feature)`
  says whether a feature may stand on a plot as it is. `Begin(Simulation)` opens an
  `ITerrainChangePass`; its `Change(TileId, string terrain, string? feature)` sets both,
  settles heights and cliffs (`CliffRules.AfterTerrainChange`), drops a feature that no
  longer fits and then publishes `TerrainChanged`, and disposing the pass rebuilds areas
  and lake flags once if any change turned land to water or back. World refreshes sight
  on `TerrainChanged`, and Military moves the units a flood strands to an adjacent plot
  the whole stack can stand on, or loses them. The caller clears whatever else the
  change means, such as the plot's improvement. Worker terrain changes do not go through
  it yet.
- `IPlotClearance` (`GameRules.PlotClearance`) is World's one rule for taking a
  `PlotPart` (route or improvement) off a plot, shared by pillage, air bombing and the
  dismantle builds. `Refusal(Simulation, TileId, PlotPart)` explains why it cannot
  (nothing there, a city plot, a goody hut or permanent improvement). `Remove` drops the
  plot's build progress and takes the route entirely or steps the improvement down to
  its `ImprovementPillage` replacement, returning a `PlotRemoval`. It publishes nothing
  and leaves sight to the caller when the improvement counted as a city.
- `IStartingPositionService.Select(Simulation, int count)` selects locations without
  mutation.
- `IStartingPositionService.Normalize(Simulation, IReadOnlyList<TileId>)` applies
  setup-only terrain changes.

Read-only queries never consume RNG or change authoritative state. Services hold no
per-game caches. Plot yields include terrain, relief, lakes, features, revealed
resources, improvements, routes, irrigation, technology changes, and registered plot
modifier sources. Feature river changes replace terrain river changes. Route synergy
suppresses smaller river contributions per yield, as in `CvPlot::calculateNatureYield`.
Nature clamps before improvement effects. Flat sources sum before percentage
multiplication, integer division, and the final nonnegative clamp. Ledger keys
`yield.flat.*` and `yield.percent.*` explain inputs. `world:food`, `world:production`,
and `world:commerce` hold final outputs. Cities owns city-center minima and
city-specific plot effects. Government and Peoples can contribute through
`IModifierSource` with `ModifierScope.Plot`.

The generator adapts `Continents.py` and `FractalWorld`: polar fractal land with 75%
water, separate relief, and latitude-based climate. Integer value noise replaces the
native fractal primitive. Priority-flood drainage connects high ground to water across a
temporary filled surface. River masks describe shared hex edges, not square-map river
directions. `SetRiver` maintains both sides. Flooded depressions can produce level
drainage steps. The drainage parent order prevents cycles. Connected water areas with at
most the configured lake size supply fresh water. Features and resources obey typed
placement restrictions. Resource density uses appearance, eligible tiles, player count,
class spacing, and clustering. Starting normalization can replace climate-selected
terrain near starts, but never invalidates a resource's terrain or feature. Goody huts
use improvement spacing and tiles-per rules. Starting eras can suppress all huts.

Networks use routes, city nodes, shared river edges, and technology-enabled coast/ocean
plots. Unowned plots require exploration. Physical resource networks and city
connections transit revealed peaceful foreign territory without Open Borders treaties
(`CvPlot::isTradeNetwork`). International city trade routes require an Open Borders
agreement (the Diplomacy module). Naval blockades by enemy warships within
`SHIP_BLOCKADE_RANGE` (default 3) on non-lake water sever water network tiles. Blockades
also prevent coastal cities from working water tiles and cancel trade routes. Autonomous
AI blockade planning is absent. Queries recompute components so ownership, pillage,
blockade, and technology changes take effect immediately. The `bonus` evaluator uses
connected counts. Vicinity requirements check bonus reveal, obsolescence, city
availability, and physical connectivity to local sources. Valid sources include city
centers, improved local plots, or active building grants.

`world:start_build` serializes the Core `StartBuildCommand`. Workers share plot progress
by build id. An assignment stores its original tile, so movement cancels the assignment
at the next worker phase. `IWorkerBuildService.IsWorking` checks active orders so legal
continuing work avoids repeat costs or abandonment. Build times apply terrain, speed,
and starting-era multipliers in sequence. Building on peak tiles applies
`PEAK_BUILD_TIME_MODIFIER` (+100%). Upgrading an existing route to a superior route
subtracts the existing route's base build time under `ROUTES_UPGRADE`, with a minimum
floor of one. Known technologies and AI handicap fields modify work rates. Completion
can remove a feature, create an improvement or route, change terrain, or consume a
worker. A feature effect can permit removal without its production technology. Such
removal grants no production. A build may instead name a `PlotPart` in
`BuildDef.Dismantles` or `BuildDef.Repairs`. `world:dismantle_route` and
`world:dismantle_improvement` take the part off through `IPlotClearance` (an improvement
steps down as pillage would), pay nothing and publish `PlotDismantled`; they work only
where `IPlotClearance.Refusal` allows and never in foreign territory.
`world:repair_route` and `world:repair_improvement` are legal only while that part is in
`Plot.Disrepair`, clear its bit and publish `PlotRepaired`. Previews project both. The
client labels them with the part's name ("Dismantle: Road"). The AI worker planner plans
repairs, ranking a plot in disrepair above new work (a decayed road on its planned
network counts as road work), and never dismantles. `FeatureProduction` names the
nearest owned city and the production grant. Cities must subscribe to apply overflow.
Improvement upgrades require worked turns or an outside-borders target, plus the
target's technology. City disorder or empire anarchy suspends discovery, mine
exhaustion, and normal upgrades. Genuinely unworked tiles retain the existing
outside-borders upgrade exception.

At `TurnPhase.Map`, `ImprovementTurnSystem` processes feature evolution and resource
discovery. Feature disappearance rolls (`FeatureDef.Disappearance`) can remove temporary
features. Adjacent feature growth and spread rolls (`FeatureDef.Growth`,
`FeatureDef.Spread`, `ImprovementDef.FeatureGrowth` on preserves) scale with game speed,
feature growth modifiers, and route penalties. Worked improved bonus-free tiles roll for
resource discovery. Resources never run out: no mine or deposit is ever used up.

Global warming is the GlobalWarming mod (`src/Mods/GlobalWarming`, id `global_warming`,
a main mod); without it the world never warms. Its turn system
(`global_warming:warming`) runs at `TurnPhase.Environment`. The mod keeps each feature's
warming defence in its own `FeatureGlobalWarmingDef` rows
(`data/feature-global-warming.json`, in its API `Ariel.Mods.GlobalWarming.Api`); the
base game keeps the rest of what it reads: the `GLOBAL_WARMING_*` rule constants and
`ICityWellbeingService.EnvironmentalUnhealth`. Global warming defense sums map features
(`FeatureGlobalWarmingDef.WarmingDefense`), doubled for players with active health
civics (`TREEHUGGER_DEFENSE_BONUS`), scaled by `GLOBAL_WARMING_FOREST` per land plot.
City pollution sums building unhealthiness (`GLOBAL_WARMING_UNHEALTH_WEIGHT`), bonus
unhealthiness (`GLOBAL_WARMING_BONUS_WEIGHT`), and dirty power
(`GLOBAL_WARMING_POWER_WEIGHT`). City wellbeing queries derive pollution from active
building and resource rules because city power outage state is absent. Warming rolls
consume probabilities and degrade random non-city plots. Degradation steps follow snow
to tundra or marsh, grass, plains, desert, and coast. Tile degradation clears
improvements (and a flooded plot's route) and changes the plot through
`ITerrainChanges`, one pass per turn, which publishes `TerrainChanged`. Deterministic
port RNG selection uses an ordinal non-city candidate array instead of native random map
coordinate retries.

Visibility runs at `TurnPhase.Visibility`, after founding, and after unit movement.
Line-of-sight elevation and feature occlusion (`TerrainDef.SeeFrom`,
`TerrainDef.SeeThrough`, `FeatureDef.SeeThrough`) block sight behind hills, peaks, and
dense features. High ground grants outer-ring vantage sight across lower terrain. Aerial
units and recon bypass terrain occlusion. Per-team fog-of-war plot snapshots
(`plot.RevealedSnapshots[team]`) preserve last-observed terrain, relief, height, cliff
bits and derived cliff lifts, features, bonuses, improvements, routes, and ownership.
Missing fog memory hides tiles until real observation or explicit map reveal, preventing
live state leaks. The client reads perceived snapshots for fogged tiles to hide unseen
mutations.

The optional **Infrastructure** mod (`src/Mods/Infrastructure`) charges upkeep for
routes and defensive works on a player's own plots, so paving every tile has a price:

- Prices are its own rows attached to the base content, in hundredths of a gold per plot
  per turn: `RouteInfrastructureDef` (cart path 5, road 10, paved 15, railroad and
  highway 20, electric railroad 25, maglev 35, jumplane 40, tunnel 50) and
  `ImprovementInfrastructureDef` (fort 50, sea fort 75, bunker 75, command center 100).
  Content without a row costs nothing.
- The charge (`IRecurringCost`) sums the sound parts on the player's plots, city plots
  aside, scales the sum by the game speed's `GoldModifier` and the
  `infrastructure:upkeep_percent` modifier key, and rounds down to whole gold once for
  the empire. Ledger source `infrastructure:upkeep` ("Infrastructure upkeep").
- `IBuildUpkeep` prices a build as the difference between the plot now and World's
  projection of it (`IWorkerBuildService.Projected`): a repair adds the part's price
  back, a dismantle or an upgrade's difference may be negative.
- Decay (`IDeficitRelief`) acts on every turn the player ends in debt, before units are
  disbanded, and puts parts in `Plot.Disrepair` until net gold is no longer negative. It
  builds one breadth-first tree per group of connected cities (from the lowest-id city,
  through working routes and city plots, neighbours by tile id) whose targets are the
  player's other cities and resource plots. In order it takes routes on no tree path,
  then defensive works (dearest first, then farthest from a city), then whole branches,
  resource spurs before city links, rebuilding the tree after each. It publishes
  `InfrastructureDecayed`, which a notice reports.

`military:pillage` (`PillageCommand`) validates cargo, domain, and, through
`IPlotClearance.Refusal`, what may come off the plot. On the unit owner's own plot it is
a dismantling: it works at peace on an improvement or a route, pays no gold and
publishes `PlotDismantled` instead of `PlotPillaged`. Military's `IUnitActionSource`
offers it as "Pillage", or "Dismantle: <name>" on an own plot. Wartime enemy pillaging
awards gold from `ImprovementDef.PillageGold` scaled by `pillage_percent` and steps
improvements down along `ImprovementDef.ImprovementPillage`. Pillaging routes removes
the route and emits `PlotPillaged`. `WorkerPlanner` prioritizes repairing ruins,
improvements with negative yields, and severed routes, and replacing pillaged
improvements to reconnect revealed resources.

`Plot.Kind`, `Plot.Height`, `Plot.CliffEdges`, `IsLake`, `ImprovementTurns`,
`BuildProgress`, `RevealedSnapshots`, player leader/start ids, and worker components
enter saves and state hashes. Heights are authoritative and live-state cliff lifts are
derived, so the map never stores a lift that disagrees with its heights; fog snapshots
carry the lift they derived when captured. The save schema is `4`; schema `3` and older
are rejected by the version check. Changed mod versions reject old content identities
unless the caller explicitly forces loading. Hand-authored geometry tuning lives in
`src/Ariel.Rules/Foundation/data/hex-overrides.json` and enters the content hash. The
importer writes only its declared definition families and rejects that reserved
filename. The committed `data/` sidecars are hand-maintained; the importer is disabled.

## City services

Cities registers the city query contracts. All queries are RNG-free and do not change
authoritative state. `Calculate(Simulation, int city)` returns ledgers through
`ICityYieldService`, `ICityWellbeingService`, `ICityGrowthService`,
`ICityProductionService`, `ICityMaintenanceService`, and `ICityGreatPeopleService`.
Production calculation additionally takes `(string kind, string content)`.
`ICityProductionService.Validate` returns structured requirement failures with the same
arguments. `ICityWorkService` supplies `Radius`, `WorkArea`, assignment validation, and
authoritative `Assign`. `ICityBuildingService` provides `EffectiveBuildings`,
`ActiveBuildings`, `CandidateBuildings` (constructed plus granted, which the active set
only narrows), `IsPowered`, `IsDirtyPower`, and `ProvidesPower`.
`CityBuildingRules.MayRun` asks whether any candidate matches, so a rule that adds
something per matching building can pass over a city without resolving its active set.
`ICityCaptureService` provides `Capture`, `ValidateRaze`, and `Raze`.

`CityYieldResult.Yields.Commerce` is raw whole commerce. `DirectCommerceHundredths`
bypasses sliders. `CommercePercent` contains additive percentage bonuses, not final
rates. Economy allocates raw commerce, adds direct contributions, and applies each
commerce modifier. Economy can register one
`ICityCultureSource.CultureHundredths(Simulation, int city)` provider for the final
culture rate. Without that provider, Cities applies culture modifiers to direct culture
only.

Commands use `cities:found_city`, `cities:set_city_work`, `cities:set_city_production`,
`cities:conscript`, and `cities:resolve_conquest_choice` identities. The Core types are
`FoundCityWithSettlerCommand`, `SetCityAssignmentsCommand`, `SetCityProductionCommand`,
`ConscriptCityCommand`, and `ResolveCityConquestCommand`. Queue kinds are
`cities:building` and `cities:unit`. Cities completes at most one item per city per
turn. Growth and culture precede production. Completion effects follow production work
in city-id order.

`ICityProductionService` handles order completion and surplus conversion. Surplus
production above the overflow cap converts into treasury gold. The overflow cap is the
maximum of item cost and current turn production. Surplus production scales back from
item-specific modifiers to city base yield production modifiers. The system multiplies
scaled surplus by unit, building, or project gold percentages. Invalid head orders in
the queue are removed and refund accumulated progress as gold.

`ICityBuildingService` resolves power states and active building lists.
`CityData.IsPowered` checks local power plants and area clean power sources. Local
plants supply power through `ProducesPower` or `PowerBonus` with connected resources.
Buildings with `AreaCleanPower` grant clean power to all team cities on the landmass
(`IsAreaCleanPower`). `CityData.IsDirtyPower` is true when all active local power
sources have `DirtyPower` and clean power is absent. Buildings with `RequiresPower` fail
construction validation and deactivate when unpowered. Clean area power blocks
construction of buildings with `NoPower`. Powered cities apply `PowerYieldModifiers` in
`BuildingEffects`. City wellbeing adds `PowerHealthChange` for power and
`DirtyPowerHealthChange` for dirty power.

Free buildings calculate dynamically from team `FreeBuilding` sources and completed
`EmpireFreeBuilding` wonders. Categories resolve through owner civilization overrides or
original civilization under assimilation. Grants appear in `CityData.EffectiveBuildings`
and `ActiveBuildings` without mutating `city.Buildings`. Building replacement is
non-destructive. Constructed buildings remain in city storage when replaced. A building
lists its replacers in `ReplacedBy`, by id or by class (the Forge names the Factory, so
a civilization's unique Factory replaces it too), as the source's `ReplaceBuildings`
lists them; the native rules read that list as "replaced by". A mod's building names the
base buildings it replaces in its own `ReplaceBuildings` instead (a religion's temple
and the Fire Pit), because a base row may not name it. An active replacer suppresses the
building in `CityBuildingRules.Active`. Suppressed buildings reactivate automatically if
the replacer becomes obsolete or is removed. `ProductionEligibility` blocks construction
of replaced buildings and checks `ExtendsBuildingClass` prerequisites.

`ICityCaptureService` executes city conquest during wartime. Captures calculate capture
gold from population and random rolls, scaled by elapsed ownership turns. Building
survival strips capitals and non-capturable buildings. Surviving buildings check
location validity, player class limits, and survival percentage rolls. Team culture
majority guarantees building survival on recapture. Capturing or razing a capital
relocates the victim capital automatically via `CityCapital.RelocateIfNeeded`. Size-1
cities that never grew auto-raze upon capture. Captures with less than 75% team culture
suffer civil disorder during `OccupationTurns`.

A razed city leaves ruins on its tile: the improvement `EraDef.CityRuins` of its
nation's era, stone (`world:city_ruins`) up to the industrial era and towers
(`world:city_ruins_arcology`) from the modern era on. The nation is the loser in the
turn the city fell, and its owner afterwards. Workers may build over ruins, and founding
a city clears them.

Human conquests set `PendingConquestChoice` and default to `Puppet` until resolved.
Players resolve conquests with `CityConquestOption.Annex`, `Puppet`, or `Raze`. Puppet
cities manage citizen assignments and production automatically via the governor AI.
Puppet cities reject manual queue, citizen assignment, hurry, and conscription commands.
Puppet governance reduces city-count maintenance by 50% and city-count unhappiness by
50%. Players can annex puppet cities at any time through `ResolveCityConquestCommand`.
AI conquests evaluate city counts, raze probabilities, and raze protections. Capitals,
wonders, holy cities, headquarters, and strategic resource cities are protected from
razing.

`ICityConscriptService` provides `Calculate`, `Validate`, and `Conscript` operations for
drafting. The city selects the highest-priority eligible unit with `Conscription > 0`
(respecting civilization overrides and assimilation). Conscription validates against
minimum nationality team culture on the city plot (`CONSCRIPT_MIN_CULTURE_PERCENT`,
default 50%), absence of civil disorder, adequate population
(`ConscriptMinCityPopulation = baseMin + unit.Cost / perCost`), and remaining player
draft quotas (`cities:max_conscript`). Executing a draft deducts population, spawns the
unit with zero moves and halved accumulated local production experience, marks
`DraftedThisTurn`, and increments `ConscriptAngerTurns` by `flatHurryAngerLength` scaled
by world size draft modifiers.

`CityRuleState` and `CityPlayerState` contain saved feature-rule state. `CityRuleState`
tracks `TurnAcquired`, `HighestPopulation`, `OccupationTurns`, `IsPuppet`, and
`PendingConquestChoice`. Modifier sources use City scope for local effects and Player
scope for player growth/maintenance percentages. City keys include `cities:happiness`,
`cities:health`, `cities:war_weariness`, `cities:food_kept_percent`,
`cities:growth_percent`, and `cities:extra_culture_level`. Specialist keys use
`cities:slots:<specialist-id>`, `cities:free:<specialist-id>`, and
`cities:free_specialists`. Other keys cover maintenance percentages, production
percentages, experience, and great-person percentages. Modifier calculations inspect
these keys during yield, wellbeing, and growth processing.

Food waste uses fixed-point recurrence with scale one billion. City-count maintenance
uses a fixed-point root with scale one trillion. These deterministic adaptations can
differ from native floating-point results near integer boundaries. Maintenance uses the
maximum wrapped hex distance as the map normalization.

Cultural spread uses shortest-path distance search bounded by city cultural radius.
Pathfinding blocks spread across impassable terrain, peaks, and hostile enemy borders.
The realistic culture option adds terrain and feature distance penalties plus river
crossing costs. Founding grants claim unobstructed first-ring plots immediately. Plot
ownership resolves among living cities whose cultural radius reaches the plot. Ownership
preserves an incumbent on ties, then selects the lowest player id. `DecayPlotCulture`
runs at `TurnPhase.Map + 2` on game-speed golden age halving intervals
(`CultureDecayTurns`). Plots with culture for non-barbarian players above
`CityFreeCultureGrowthFactor` and foreign city `CultureHundredths` are halved, allowing
cultural borders and city nationality to assimilate over time. When cities are founded
or captured, `CityRuleState.OriginalCivilization` records the origin civilization. Under
the assimilation game option (`foundation:gameoption_assimilation`), production
eligibility and conscription resolve unit and building class overrides against
`OriginalCivilization` rather than current owner civilization.

`ICityWellbeingService` calculates `cities:culture_anger` based on foreign living
players' plot culture on the city tile, with a +50% multiplier against teams at war and
complete suppression for same-team players. Foreign nationality unhappiness is further
modified by civic `ForeignerUnhappyPercent` under `government:foreigner_anger`.
Modifiers under `cities:extra_culture_level` (from traits, civics, or civilizations) are
additive and expand initial city founding culture and border radius. Governor weights
live in the hand-authored hex sidecar. The governor orders equal plot scores by tile id.
No feature mod references a test ruleset assembly. The client loads feature rules
through Core contracts.

## Research and economy services

Research registers `IResearchService` for cost ledgers, rate modifiers, eligibility,
queues, and team contributions. `research:set_research` uses `SetTeamResearchCommand`.
It accepts a target and optional queue, or one free-tech selection. `ResearchTeamState`
saves normalized overflow, repeat counts, free-tech credits and queues; the diffusion
bonus asks the Relations module which teams have met. Discoveries publish
`TechDiscovered`. Cities updates the current era through this event. Overflow applies on
the next contribution. Optional diffusion and timeline policies remain deferred.

Research also registers the browsable tech tree, `ITechTreePresentation`, and the setup
option that turns it on (`research:tech_tree`, off by default). The tree describes every
technology with its grid place, requirements, cost and progress, and whether the player
may research or select it now, so it follows any research selection policy a mod adds
(Card Research). The client shows it when the service answers.

Economy registers `IPlayerEconomyService` for player ledgers, city commerce ledgers,
rates, and rate validation. `economy:set_commerce_rates` uses `SetCommerceRatesCommand`.
City commerce keeps hundredths through allocation, direct contributions, percentage
modifiers, and process conversion. Gold settlement saves a commerce snapshot.
`IPlayerResearchSource` supplies that snapshot to Research. `ICityCultureSource`
supplies final culture to Cities. Queries never mutate state or consume RNG.
`IPlayerEconomyService.Forecast` returns an `IEconomyForecast` that reads every
rate-independent input once (each city's commerce inputs through `CityCommerce.Read`,
recurring costs, deal gold) and prices any rates with `NetGold(rates)`, through the same
`CityCommerce.Split` that `Calculate` uses, so the two cannot drift. The AI economy
planner searches its slider trials on it and issues one `SetCommerceRatesCommand` for
the rates it settles on.

`ICityProcessService` supplies eligibility and conversion for infinite `economy:process`
queue items. Processes use current production. Stored overflow remains available for
later finite production. `ICityHurryService` supplies payment previews and mutations
through `economy:hurry` and `HurryCityCommand`. Cities completes hurried items during
its normal completion phase. Whip anger duration dynamically incorporates building
modifiers (`cities:hurry_anger_percent`) with a 1-turn floor. When a building with
`HurryAngerModifier` completes in a city with active `HurryAngerTurns > 0`, the
remaining anger turns are retroactively rescaled by
`(100 + newModifier) / (100 + oldModifier)`. Player-wide building discounts contribute
to `economy:hurry_percent`. Each hurry increments `EconomyPlayerState.HurriedCount`,
multiplying per-turn inflation by `(100 + HurriedCount) / 100`. `HurriedCount` decays on
elapsed turn boundaries based on game speed and civic `HurryInflationModifier`.

`CorporationService.MaintenanceHundredths` calculates city corporate branch expenses:
base headquarter commerce (100 per unit of every commerce type it gives), resource
consumption scaled by world size (`WorldSizeCorporationsDef`), population scaling
`(population + 17) / 18`, handicap scaling (`HandicapCorporationsDef`), player civic
modifier (`corporations:maintenance_percent`, from the civic's `CivicCorporationsDef`,
selecting `RealisticMaintenancePercent` when Realistic Guilds/Corporations is on),
inflation pre-division `* 100 / (100 + inflation)` to balance subsequent economy
inflation, and realistic handicap scaling. `CityMaintenanceResult.CorporateHundredths`
exposes the uninflated base corporate cost, while `RecurringCosts` records
`economy:corporate_maintenance_hundredths` per city and `economy:corporate_maintenance`
in empire expenses.

Gold per turn that players exchange (the Diplomacy module's `TradeItemKind.GoldPerTurn`
deal items, through `IDiplomacyService.GoldPerTurn`) integrates into
`PlayerEconomy.Calculate`, contributing to `Income` (`economy:deal_income`), `Expenses`
(`economy:deal_expenses`), and `NetGold`. In `PlayerEconomy.Settle` (`TurnPhase.Gold`),
sliders automatically step down flexible allocations to keep `Treasury + NetGold >= 0`.
Domestic income and expenses apply immediately, while domestic deficit is held in
`EconomyPlayerState.UnpaidGold`. At `TurnPhase.Map + 1`, `DiplomacyDeals` executes
transfers with net-payment participant affordability validation (`CanSettle`).

At `TurnPhase.Map + 2`, `PlayerEconomy.ReconcileGold` reconciles `UnpaidGold` against
actual treasury following deal payments. If treasury remains negative after deal
transfers, `EconomyPlayerState.StrikeTurns` increments; when `StrikeTurns > 1`,
`DisbandForDeficit` forces removal of up to `StrikeTurns / 2` lowest-value units. Unit
valuation in `SelectDisbandUnit` scores units based on random seed, cost, experience,
level, city defense, extra cost, territory ownership (own territory score is divided by
6, prioritizing domestic units unless outweighed by extra cost), and AI role multipliers
(settlers ×20, workers ×10, explorers ×15, city defense ×6, spies ×12). Units with
`GoldenAge = true`, free units (`Cost <= 0`), and the sole garrison unit providing
military happiness are exempt. Disbanding halts early once `NetGold` reaches
non-negative equilibrium.

`IPlayerEconomyService.CommerceHundredths(sim, player, type)` is a player's output of
one commerce type this turn, in hundredths, summed over its cities' splits. The economy
banks and spends only the types it knows (gold pays the treasury, research feeds
Research, culture feeds city culture). A type a feature mod registers is the mod's to
read and spend: the Espionage mod reads its type there in the `CommerceSpending` phase
and keeps the points in its own state, so the economy names no espionage and has no
espionage phase or ledger.

Player modifier keys include `economy:max_rate:<type>`, `economy:upkeep_percent`,
`economy:inflation_percent`, and `economy:hurry_percent`. Team key
`research:cost_percent` changes research costs after the normal scaling steps.
`EconomyPlayerState` saves sliders, settlement snapshots, unpaid gold, strike turns,
hurried count and the inflation accumulator. `EconomyCityState` saves hurry anger. The
imported profile disables inflation. Enabled profiles use the source binomial formula
and momentum update after research.

## Military services

Military registers `IMovementService`, `IPathfindingService`, `ICombatService`,
`IUnitService` and `IUnitSupportService` through Core, and interacts with World's
`IVisibilityService`. Movement paths exclude the starting plot. Commands traverse until
movement expires or combat interrupts the path. A costly destination can consume the
remaining sub-moves. A\* minimizes total edge cost, not the number of turns. Route
movement and combat share the hex river-edge policy. Military recomputes World
visibility after movement and unit removal.

`IUnitService.Create(sim, owner, type, position, prepare)` is the one way rules and mods
bring a unit into play: city production and drafts, goody huts, captured civilians, free
units from technologies, religions and wonders, great people and generals, barbarians
and rebels. It allocates the id, adds the unit, initialises it (`Initialize`: free
promotions, initial experience, the creation turn and full movement), runs the caller's
`prepare` for what only the caller knows, recomputes team sight and discovers contacts,
and last publishes `UnitCreated`, so every subscriber sees a finished unit. Cities adds
the city's local experience in `prepare` and a draft halves it and spends the unit's
moves there; a captured civilian also arrives spent. `UnitCreated` is only an
announcement: nothing initialises a unit or refreshes sight from it. New-game setup and
debug scenes place units directly, as a save does, and Military initialises every unit
when a turn starts. `DogfoodTests` fails if rules, AI or mod code allocates a unit id
itself.

Command identities include:

- `military:move_unit` (`MoveUnitPathCommand`), `military:promote_unit`
  (`PromoteMilitaryUnitCommand`), `military:set_unit_activity`
  (`SetUnitActivityCommand`), `military:pillage` (`PillageCommand`),
  `military:upgrade_unit` (`UpgradeUnitCommand`), `military:disband_unit`
  (`DisbandUnitCommand`), and `military:raze_city` (`RazeCityCommand`).
- `military:bombard_city` (`BombardCityCommand`): Siege weapons expend movement to
  reduce defensive fortification bonuses (`DefenseDamage`) on an adjacent enemy city.
- `military:ranged_strike` (`RangedStrikeCommand`): Support fire up to `BombRange` hexes
  against visible enemy units or cities. Rolls against accuracy (`BombAccuracyPercent`),
  delivering damage to the top defender (capped at `CombatLimit`) plus collateral damage
  to stack companions, without reciprocal melee damage or risking the firing unit. Also
  applies city defense damage if targeting an enemy city.
- `military:load_unit` (`LoadUnitCommand`): Boards an eligible land unit onto a
  co-located transport ship possessing available `CargoCapacity` and matching cargo
  categories/domains.
- `military:unload_unit` (`UnloadUnitCommand`): Disembarks a cargo unit to the current
  tile (if valid) or an adjacent land tile, expending remaining movement.
- `military:set_unit_activity`: Added `UnitActivity.Intercept` (Combat Air Patrol) and
  `UnitActivity.Blockade` (Naval Blockade). Naval combat units on non-lake water can
  blockade within `SHIP_BLOCKADE_RANGE` (default 3), severing enemy water trade networks
  and coastal city sea work. Core exposes `INavalBlockadeService`. Autonomous AI naval
  blockade planning is absent.

Domain events include:

- `PlotPillaged(int Unit, int Player, TileId Plot, string? Improvement, string? ReplacementImprovement, string? Route, int Gold)`:
  Published when an improvement or route is pillaged off a plot not the unit owner's
  own.
- `PlotDismantled(int Unit, int Player, TileId Plot, string? Improvement, string? ReplacementImprovement, string? Route)`:
  Published when a player takes a route or improvement off their own plot, by a worker's
  dismantle build or a unit's pillage.
- `PlotRepaired(int Unit, int Player, TileId Plot, PlotPart Part)`: Published when a
  worker brings a route or improvement back from disrepair.
- `CityBombarded(int Unit, int City, int DefenseReduction, int TotalDefenseDamage)`:
  Published upon successful city defense bombardment.
- `GreatGeneralBorn(int Player, int Unit, string UnitType, int City)`: Dispatched when
  combat experience satisfies the general emergence threshold.

Saved extension components:

- `MilitaryUnitState`: `int? TransportId` (tracking vessel hosting this cargo unit),
  `string? AttachedLeaderUnitType` (attached warlord promotion identity), and
  `bool InterceptedThisTurn` (preventing multiple CAP interceptions in the same turn).
- `MilitaryPlayerState`: `long GeneralPoints` (accumulated combat XP),
  `int GreatGeneralsCreated` (lifetime count), `long GeneralThresholdModifier`
  (threshold inflation), and `bool Barbarian` (flag).
- `MilitaryGameState`: `ReconSights` (temporary turn reconnaissance visibility entries
  cleared on turn boundaries).
- `CityRuleState` (Cities): `int DefenseDamage` (accumulated wall/defense reduction) and
  `bool BombardedThisTurn` (suppressing natural defense healing).

Combat and system mechanics:

- **Combat resolution & odds preview**: Combat preview returns strengths, ledgers,
  firepower, round damage, first strikes, withdrawal, and success odds in millionths.
  The defender strength includes relative attack modifiers, including the reciprocal
  formula for negative totals. Combat is atomic. Saves between commands retain health,
  moves, experience fractions, activity, RNG, and current-turn combat reports.

- **Combat Great General emergence**: Military victories award combat experience to
  `playerState.GeneralPoints`. Reaching `GeneralThreshold(sim, player)` (scaled by game
  speed, era, and inflation modifiers) spawns a Great General in the player's best
  domestic city, increments `GreatGeneralsCreated`, and escalates both personal and team
  thresholds.

- **Warlord attachments & leader promotions**: Great Generals attaching via the
  `great_people:lead_unit` mission grant `military:leader`, record
  `AttachedLeaderUnitType`, and distribute bonus experience across the plot stack. Units
  with an attached leader qualify for exclusive `PromotionDef.Leader` promotions (e.g.
  Morale).

- **City defense damage & recovery**: City fortifications provide defensive percentage
  modifiers that are scaled down by accumulated `DefenseDamage` up to
  `MaximumCityDefenseDamage` (default 100). Cities that avoid enemy bombardment across a
  full turn cycle heal `CityDefenseDamageHealRate` defense damage during
  `TurnPhase.PlayerBegin`.

- **Cargo transports & amphibious warfare**: Transports expose `CargoCapacity` computed
  from unit definitions plus `cargo` promotion modifiers. Moving a transport
  simultaneously moves all carried units. If a transport is sunk, its cargo is lost; a
  disbanded transport puts its cargo on a plot beside it or its own, losing only cargo
  that finds none. Land units aboard naval transports may assault adjacent hostile
  coastal land directly; amphibious attacks suffer `-AmphibAttackModifier` unless the
  attacking unit holds the `military:amphibious` promotion.

- **Embarking (`IEmbarkRule`, `UnitCarriage`)**: With an embark rule registered, a land
  or sea unit may step alone onto a plot its domain forbids, such as a land unit onto
  water. `IUnitService.Carriage` says how a unit stands: `Native`, `Cargo` (it has a
  `TransportId`) or `Embarked` (off its domain with none). It is derived from the plot
  and the transport, never saved, so an embarking move writes only what any move
  declares (`UnitStateDomains.MoveWrites`). A transport on the plot always wins: a unit
  on its own boards it, and cargo stepping off its transport onto water boards another
  one there rather than embark. Embarking from land costs the rule's entry price like
  any step, so with a price of the full allowance it spends what is left of the turn.
  Cargo that steps or is unloaded onto water stands embarked, and a disbanded transport
  puts its cargo on a plot its domain allows before leaving it afloat; a flooded or
  expelled stack likewise prefers such a plot, and a flooded unit that may embark stays
  where it is. Stepping from an embarked plot onto one the domain allows lands the unit,
  ending its moves when any rule says so; the pathfinder counts that in its turn
  numbers. Embarked units cannot fortify (a flood that leaves a fortified unit afloat
  ends its fortification), defend their plot themselves unless a rule leaves them
  defenceless (`IEmbarkRule.Defenceless`), are visible as any unit, and may upgrade
  beside a city as cargo does. `MilitaryData.HasCombatStrength` (a type with strength
  that no rule leaves defenceless) is the one check for who defends
  (`CombatService.EligibleDefender`, so also collateral, flanking, ranged and air
  targets), which hostile plots are walls, the combat-limit check on entry, and capture:
  an enemy that enters a plot of defenceless embarked units destroys them all without a
  combat report and never creates their capture unit afloat. The AI counts such units in
  neither its threat nor its pressure (`AiContext.Defenceless`). The optional
  **Embarkation** mod (`src/Mods/Embarkation`) is the shipped rule. Its one row,
  `data/embarkation.json` (`EmbarkationRulesDef`, id `embarkation:rules`), names the
  technology a team must know (`tech`, Ship Building), the unit categories admitted
  (`categories`, empty for all) and excluded (`excludedCategories`), whether animals may
  embark (`animals`), whether a unit afloat is defenceless (`defenceless`, on by
  default) and the unit whose art draws an embarked unit (`boatArt`, the galley). Land
  units that cannot already move on all terrain embark onto any water plot for their
  full allowance, one plot a turn; landing ends their moves unless they have the
  amphibious effect; land units never attack from water or onto it. Afloat a land unit
  has no combat strength, as a civilian has none: a warship that enters its plot sinks
  it. An `IUnitAppearanceService` draws the unit as the boat while it stands embarked.
  Transports are unchanged and stay the better crossing: a unit boards one on the plot
  before it would embark.

- **Stealth & invisibility detection**: Units with `Invisibility` (e.g. Submarines,
  Spies) remain invisible to enemy teams unless an enemy unit possessing a matching
  `VisibleInvisibilityTypes` category is stationed within detection range. Invisible
  units do not wake sentry units and do not obstruct peaceful unit movement through
  their tile.

- **Flanking strikes & defender withdrawal**: Mounted units with flanking capabilities
  inflict collateral damage on siege weapons defending in the same tile when the
  attacker wins or withdraws, provided combat occurs outside a city. Defending units
  with withdrawal capabilities can trigger `CombatOutcome.DefenderWithdrawn` when
  surviving lethal combat, retreating to an adjacent safe tile.

- **Air missions & interception** (the AirCombat mod, below): Aircraft operate from
  friendly cities and carriers within `AirUnitCapacity` (default 8 per city). Missions
  include `Rebase` (up to `2 * AirRange`), `Recon` (revealing fog of war across the
  target area until next turn), `AirStrike` (bombarding units up to `AirCombatLimit`
  with collateral damage), and `AirBomb` (reducing city defenses by `BombardRate` or
  pillaging worked improvements). Defending interceptors on CAP or anti-air ground units
  roll interception chances; upon interception, 5 rounds of air-to-air combat occur,
  factoring in attacker evasion. Suicide aircraft are consumed after an uninterrupted
  attack. An intercepted aircraft survives an aborted mission unless interception damage
  kills it. Active city buildings scale direct and collateral air-strike damage through
  their combined `AirModifier`, before damage limits apply.

- **Barbarian spawns & naval piracy** (the Barbarians mod, below): Land spawns run just
  after `TurnPhase.Spawns`. `BarbarianSpawns.SpawnArea` also evaluates water areas,
  applying handicap setting `UnownedWaterTilesPerBarbarianUnit` against unowned coastal
  water plots. Spawning enforces bounds on the ratio of barbarian to civilized naval
  units, excludes freshwater lakes and tiles visible to players, and spawns adjacent to
  land. Barbarian naval raiders hunt visible fishing improvements and vulnerable
  merchant/transport shipping.

Training modifiers use `military:initial_experience` and `military:free_promotion:<id>`.
Promotion modifiers use Unit scope. Government and Peoples must avoid duplicate military
contributions when they supply full modifier sources.

### Air combat

Air missions are a main mod, `src/Mods/AirCombat` (`air_combat`), shipped and loaded by
default. Its API (`Ariel.Mods.AirCombat.Api`) publishes `IAirMissionService` (air range,
interception odds, validation, execution and the active reconnaissance sectors),
`AirMissionKind`, `AirMissionReport`, the `AirMissionResolved` event and
`AirMissionCommand` (`air_combat:air_mission`). Other mods read it through
`sim.Service<IAirMissionService>()`, null when the mod is not loaded. The mod also
registers `IAirOperations`, the unit panel's mission orders (`IUnitActionSource`, ids
`air_mission:<kind>:<tile>`), the air planner (`air_combat:planner` at
`AiPlannerOrder.Air`) and aircraft production wishes (`air_combat:aircraft`: at war, the
best aircraft at score 360 while the air wing is under a sixth of the land army).

The mission numbers only this mod reads are its own rows: a unit's `AirRange`,
`AirCombatLimit`, `BombRate` and `EvasionPercent` (`UnitAirCombatDef`), an improvement's
`AirBombDefense` (`ImprovementAirCombatDef`) and the `AirCombatDamage` constant
(`RuleConstantsAirCombatDef`).

What stays in the base game: the unit, promotion and building fields that describe
aircraft and that the base game or another mod reads (`AirCombat`,
`InterceptionPercent`, `AirUnitCap`, `AirModifier`, `AirUnitCapacity`); where an
aircraft may stand, with carriers and landing when a carrier sinks; the intercept
activity and `InterceptedThisTurn` with its per-turn reset; and
`MilitaryGameState.ReconSights`, which visibility reveals and the turn clears. The
`IAirOperations` seam (`GameRules.AirOperations`) answers interception odds; without the
mod aircraft cannot be trained and no unit can stand on intercept. The client draws no
air range on the map.

### Factions

A faction is a player the game runs that is not a nation. It is data: a `FactionDef`
(`Ariel.Rules/Schema`) is a content attachment to the `CivilizationDef` the faction
plays as, so a player is a faction's exactly when its civilization carries a row
(`content.Attachment<FactionDef>(civilization)`). No saved state says who a faction is,
and any number of factions can be loaded. Peoples owns the row type; a mod adds a
faction by registering a row, and its own rules decide when the faction's units appear
and how they move.

The base rules never ask which faction a player is. They ask `PlayerRules` for the
restriction they care about, each one dictionary lookup on frozen content (no
allocation, safe from parallel AI scoring):

| Row field                                              | Query                            | What the base rules do with it                                                                                                                                                           |
| ------------------------------------------------------ | -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| (the row exists)                                       | `IsNation` is false              | no economy settlement, score, victory, diffusion, espionage, religion founding or council seat; the player's turn is ended before it begins; rivals' planners do not count it as a rival |
| `Negotiates`                                           | `Negotiates`, `TeamNegotiates`   | false: never met, no deals, embargoes or leader memory, and absent from the diplomacy screen                                                                                             |
| `AlwaysAtWar`                                          | `AlwaysAtWar`, `TeamAlwaysAtWar` | war with every other team when its player appears; neither side can make peace                                                                                                           |
| `ResearchCostPercent`, `ResearchCostPercentWithOption` | `Faction(...)`                   | the research cost scale, and the scale that replaces it while a listed game option is on                                                                                                 |
| `HandicapFoe`                                          | `IsHandicapFoe`                  | the difficulty level's combat bonus and free early wins, the experience cap, and no general points                                                                                       |
| `Uprisings`                                            | `UprisingFaction`                | hostile villagers from goody huts and Revolution's rebels join this faction                                                                                                              |
| `BreakawayTurns`                                       | `Faction(...)`                   | a city the faction has held this many turns (scaled by game speed) breaks away as a new nation; zero means never                                                                         |
| `BreakawayGarrison`                                    | `Faction(...)`                   | how many free defenders a nation born from one of the faction's cities starts with                                                                                                       |
| `Leader`                                               |                                  | the leader the faction's player is created with                                                                                                                                          |

`IPeoplesService.EnsureFaction(sim, faction)` creates the faction's player on first use
(its own team, the row's civilization and leader, named by the civilization's short
description) and returns the same player for the rest of the game.
`PlayerRules.FactionPlayer` finds it without creating it.

### Players that join a running game

`IPeoplesService.AddPlayer(sim, NewPlayer)` adds a player mid-game and is the only way
rules do so; `EnsureFaction` goes through it. The player takes the next free id and a
team of its own unless `NewPlayer.Team` names one. A nation gets what a seat gets at
setup, from the same code (`PlayerRoster`): the default civic of every option, its
civilization's starting civics and starting technologies, plus any `NewPlayer.Techs`. A
faction's player gets neither and never takes a turn. The always-at-war restriction is
applied in both directions, so a faction is at war with teams that appear after it.
`PlayerJoined(Player, Team)` is published. The player's other state (economy, research,
government, military) is created lazily by its modules like any player's. Call it from a
global turn step or an event handler: a player added inside another player's turn steps,
or while computer players decide, would get a partial turn. A joined player has an id at
or above `SimulationSettings.PlayerCount`, so it is never a multiplayer seat. Without a
faction that fields uprisings, goody huts never release hostile villagers and a
Revolution rebellion releases pressure without fielding rebels.

### Cities that break away

`ICityCaptureService.Secede(sim, city, SecessionTerms)` turns a city into the capital of
a new nation and returns the new player. Nothing is fought over, so it is not a capture:

- The nation is `IPeoplesService.DrawNation`'s choice: the civilization the city
  remembers (`CityRuleState.OriginalCivilization`) if it is free, else the former
  owner's `DerivativeCivilization`, else a free playable civilization drawn at random,
  with one of its unused leaders. It joins through `AddPlayer` knowing what the former
  owner's team knew, led by the former owner's computer player (or, for a human, the
  lowest-numbered player's).
- The city keeps its people, food, buildings, work assignments and culture; it loses the
  former capital building and its production queue, and is settled, not occupied. It
  takes its own plot and every plot in its cultural reach that the former owner held and
  that is nearer to it than to any city the former owner keeps, with the former owner's
  culture.
- A faction's units in the city go over to the nation (`IUnitService.Transfer`); a
  nation's are put out to an adjacent plot as one stack and lost if there is none
  (`IUnitService.Expel`, the rule flooding uses). `SecessionTerms` may give the nation
  free defenders (`Garrison`) and may start it at war with the former owner; otherwise
  they start at peace. The defenders are the best city defender the new civilization can
  train with the technologies it starts with (its former owner's team's), chosen by the
  same rule that picks new-game setup's starting defenders (`RoleUnits.Best`); no
  defender qualifies, no units are created.
- `ValidateSecession` refuses a nation's capital and last city, a game with no free
  civilization, and a game with no computer player to lead the nation.
- `CitySeceded(City, PreviousOwner, Player)` is published, never `CityCaptured`: no
  capture gold, razing or war score follows. Timers, the victory check, and the
  Espionage and Revolution city state react to it as they do to a capture.

The base rule that uses it is `cities:faction_breakaway`, a global step at
`TurnPhase.GameEnd`: a city a faction has held for the faction's `BreakawayTurns` breaks
away with `BreakawayGarrison` free defenders (barbarians: 2) and no war of its own (an
always-at-war faction is at war with it regardless). The barbarians' row sets 20 turns.
The barbarian player has no computer player, so a city it holds does nothing until it
breaks away.

The Revolution mod uses it too: a nation's city left in revolt breaks away, at war with
the nation it left (see `docs/REVOLUTION.md`).

### Barbarians

The barbarians are a main mod, `src/Mods/Barbarians` (`barbarians`), shipped and loaded
by default. Its `data/faction.json` attaches the faction row `barbarians:barbarian` to
the base `peoples:barbarian` civilization: never met, always at war, research at 300%
(1200% with the raging options), the difficulty level's combat rules, and the faction
that fields uprisings. It runs two turn systems: `barbarians:behavior` at
`TurnPhase.GameBegin` (every barbarian unit attacks a neighbour it likely beats or
marches on the nearest enemy city; ships hunt ships and raid fishing boats) and
`barbarians:spawns` at `TurnPhase.Spawns + 1`, just after the phase's random events.
Each spawn turn the barbarians also learn every technology more than half the other
teams know. Its API (`Ariel.Mods.Barbarians.Api`) holds only its rows about the base
handicaps, game speeds and eras (`HandicapBarbariansDef`, `GameSpeedBarbariansDef`,
`EraBarbariansDef`), which tune spawning; its hand-authored `BarbarianRulesDef` scales
the handicaps' unowned land tiles per unit for the hex map as the mod loads them.

What stays in the base game is the `peoples:barbarian` civilization and leader and the
faction rules above, which serve any faction. Without the mod no faction is loaded.
Movement asks every `IMovementBarrier` in `GameRules.MovementBarriers` before any unit's
non-attack move, without asking whose unit it is; ScriptedWonders' border wonders answer
it and bar only faction land units.

## Government and Peoples services

`IGovernmentService` validates, previews (`CivicSwitchResult`) and adopts civic changes.
Its `Forecaster` says what a change would do to the budget, output and mood: it changes
the civics of a public copy of the game (`Simulation.ForkPreview`), reassigns the
citizens and asks the real rules, so mod civics need no code of their own. The civics
screen shows the result before the player confirms, and the computer player chooses by
it. `SetCivicsCommand` calls the service. Anarchy and cooldown timers live in
`GovernmentPlayerState`. `GovernmentStatus.IsAnarchy` and `IsDisorder` give other mods
one query. `IPeoplesService` exposes leader, civilization and trait data. Both mods
contribute through `IModifierSource`. Civic and trait keys use the owning consumer's
namespace: `cities:*`, `economy:*`, `world:*`, `military:*`, and `government:*`.
`RequirementContext.ProposedCivics` lets civic requirements see a pending cabinet
without mutating state.

A civic's plain modifiers are data. `CivicDef.Effects` lists `ModifierEffect` entries,
and Government's `CivicEffects` adds each one to every calculation of its scope for a
player who runs the civic, with the civic id as the ledger source. A civic therefore
gives any declared key, including one a mod defines and reads, without a schema or
Government change. The typed `CivicDef` fields that remain are rules that read more than
the calculation's subject: the capital, buildings, improvements, unit support, upkeep
and anarchy. Feature mods say what a civic means to them through attachments (Mod APIs).
A mod's new civic option is a `CivicOptionDef`; new players start on its `DefaultCivic`,
or else on its first civic without requirements.

Civics supply draft permissions and quotas under `cities:max_conscript` at Player scope,
with base quotas scaled by the active world size modifier (`getWorldSizeMaxConscript`)
and integer truncation. Leader traits (`TraitDef.ExtraCultureLevel`), civics, and
civilizations contribute additive modifiers under `cities:extra_culture_level`. Newly
founded cities inspect this modifier to expand initial plot culture and work territory
immediately upon founding.

## Religion

Religion is a main mod, `src/Mods/Religion`, shipped and loaded by default. It owns
religion definitions, founding, city presence, state choice, spread, decay, inquisitions
and shrine construction. Its API (`Ariel.Mods.Religion.Api`) publishes
`IReligionService` (presence, holy cities, adoption choices, odds and conversion costs),
`ReligionDef`, the state components, events, `SetStateReligionCommand`,
`ReligionMissions`, `ReligionMemories`, `CivicReligionDef` and its rows about buildings
(`BuildingReligionDef`: spread influence, state religion yields and the shrine's faith),
units (`UnitReligionDef`: missionary spread chances and the inquisitor), traits
(`TraitReligionDef`), leaders (`LeaderReligionDef`) and the rule constants
(`RuleConstantsReligionDef`: conversion anarchy, spread, decay and inquisition numbers).
Other mods read it through `sim.Service<IReligionService>()`, null when the mod is not
loaded.

Nothing about religion stays in the base game: removing the mod removes every faith,
religious building, unit, promotion, civic, condition, option, constant and attitude,
and a game without it saves no religion string.

- **The mod's own content.** Its faiths (`religion:buddhism`, ...) are `ReligionDef`
  rows, which declare the `religion` leaf kind (presence; parameter 1 the player's state
  religion; 2 the holy city), and `ReligionConditionDef` rows declare
  `religion-condition` (`religion:state_religion`, `religion:any_religion`).
  `ReligionRequirements` registers both evaluators. The temples, monasteries,
  cathedrals, shrines, religious wonders and founding wonders, the missionaries, the
  inquisitor and the faiths' promotions are the mod's own `BuildingDef`, `UnitDef` and
  `PromotionDef` rows (`religion:*`; the crusader promotion is `religion:crusader`, and
  the crusader unit stays Military's `military:crusader`). So are its game options
  (`religion:gameoption_religion_decay`, `religion:gameoption_no_inquisitions`,
  `religion:gameoption_limited_religions`, `religion:gameoption_pick_religion`;
  `religion:gameoption_multiple_religion_spread` and
  `religion:gameoption_no_natural_spread` are offered by its setup policy alone), the
  deferred victory `religion:victory_religious`. The source's placeholder technology for
  religions (`TECH_RELIGION`: no prerequisites, no tree position, no effect) is not
  shipped, and the importer drops it. Its civic category `religion:civicoption_religion`
  (shown as "Religion") and its nine civics, `religion:folklore` (the default) to
  `religion:free_church` (Reformation), are its own `CivicOptionDef` and `CivicDef`
  rows, registered like any mod's civics; so are the four buildings that need one of
  them (`religion:community_center`, `idol_shrine`, `propaganda_office`,
  `universal_church`). A category a mod adds sorts by its id, so the government screen
  and the civic planner take Religion after the Government module's categories. Base
  civics that forbade one of them (Liberalism forbade Intolerant, Theocracy forbade
  Secular, Personality Cult and Atheist) no longer can; the government checks every
  civic of a proposed cabinet, so Religion's civic forbids the base civic instead, which
  is the same rule, and the government screen shows such a refusal on either civic.
- **Its rows about base content**, listed under "Content attachments": the religion
  fields of buildings, units, traits, leaders and the rule constants, and the amendments
  that put its promotions, shrines, the throne room's palace alternatives, civilization
  overrides and starting civics (Folklore), and leader memory weights and favourite
  civics into base rows.
- **Generic seams it answers**: `IBuildingRule` and `IUnitTrainingRule` (a faith's
  buildings and the inquisitor), `IRazeProtection` (holy cities), `IAttitudeSource`
  (shared and other faiths, from its `religion:attitudes` counters), `IBuildingFounder`
  (founding wonders), `ICapitalWeight` (one per faith), `IAiBuildingExclusion` (the city
  planner leaves a faith's buildings to the religion planner), `IDescribedContent` on
  its trait rows (the leader briefing) and the generic `cities:unit_production_percent`
  and `cities:building_production_percent` production keys. Its planner runs at
  `AiPlannerOrder.Missions`.
- **Other mods** reach it only optionally. GreatPeople, Revolution and Votes ask
  `sim.Service<IReligionService>()` (null without the mod) or read its attachments, and
  Espionage, Votes and ScriptedWonders keep their rows about religious buildings and
  civics (Espionage's Propaganda Office and Personality Cult, Votes' resolution forcing
  Secular) under `data/religion/`, registered only when
  `IModContext.IsLoaded("religion")`.

What the base game keeps that mentions religion:

- Prose (pedia, help, strategy and names), icon atlas paths, and the names of unmapped
  source fields in `unsupported` lists.
- The `religion` key in the AI flavour weights of techs, buildings, civics, units and
  leaders: an open map that no rule reads without the mod's content.
- The Godot client's tooltip colour for the "Religions" pedia category, beside the
  "Corporations" one: a colour for a category a mod may add, unused without it.
- `VictoryIdentityDef` rows stay in Foundation for the victories other mods implement;
  the religious one, implemented by no mod, is Religion's own row.

The mod registers its rules, a `CityRazed` handler that records
`religion:razed_holy_city`, the AI's religion planner (`religion:planner` at
`AiPlannerOrder.Missions`), inquisitor production wishes, a founding-wonder valuer and a
civic valuer that rules out a state-religion civic for an empire without a faith, a
setup policy for its game options (religion decay, no inquisitions, multiple religion
spread), and its presentation: the Religion screen (`religion:screen`), the faiths in
the city screen's status block, a city-list tag (`ICityTag`), notices and the Religions
pedia category.

The mod's command is `religion:set_state_religion`. Missionaries, inquisitors and
prophets act through missions (`religion:spread`, `religion:inquisition`,
`religion:shrine`).

Domain events include:

- `InquisitionAttempt(int City, int Player, bool Success, IReadOnlyList<string> RemovedReligions, long CompensationGold)`:
  Published when an inquisition completes.
- `ReligionRemoved(int City, string Religion, string Reason)`: Published when a minority
  religion is purged or decays.

City presence, last state choice, conversion cooldown, holy cities, and founding turns
use saved extension components. Secular civics suppress the last choice without deleting
it. Conversion adds source-scaled anarchy to `GovernmentPlayerState`. Natural spread
runs immediately before the city post-production phase. All random draws use the
simulation RNG.

World supplies `ICityConnectionService` for physical routes, river trade, and unlocked
water trade. Its `Groups` splits cities into connected groups, each city joining the
first group whose first member reaches it; the default asks `Connected` pair by pair,
and the network answers with one flood per group. Deal resource accounting groups a
player's cities this way. Natural spread reads neither distance nor a faith's age; decay
counts a faith's age in elapsed turns since its founding.

Religion mechanics:

- **Founding**: Each religion has one world wonder, named after it, in the Religion
  mod's hand-written `data/founding-wonders.json`. The wonder requires the religion's
  founding technology. Completing it founds the religion: the completing city becomes
  the holy city, and its owner gets the religion's free missionaries. Discovering the
  technology founds nothing by itself. Once the religion is founded, no one can build
  its wonder, and barbarians never can. A founding wonder's `BuildingDef.Founds` names
  the religion (`{"kind": "religion", "id": "religion:buddhism"}`). The mod is the
  wonder's `IBuildingFounder` (`ReligionFounder`): Cities refuses barbarians and asks it
  whether the religion is founded already, and hands it the completed wonder.
- **Natural spread**: A city and a founded faith form an eligible pair when natural
  spread is on (the setup-only `religion:gameoption_no_natural_spread` is off), the city
  lacks the faith, its owner's civics let the faith in (`NoNonStateReligionSpread` bars
  every faith but the state religion), it holds no faith at all unless
  `religion:gameoption_multiple_religion_spread` is on (it is on by default), and a city
  that had the faith when the owner's pass began is trade-connected to it: same team or
  met and at peace, and joined by the city connection network or a trade route, foreign
  routes across open borders included. Each turn each eligible pair spreads when a draw
  in \[0, `NaturalSpreadMeanTurns` (30) x growth percent) falls below 100 plus the
  owner's civic `ReligionSpreadRate` sum (Prophets +50%), clamped at zero: a geometric
  wait of 33 turns at normal speed (110%), 22 under Prophets. Distance, the number and
  buildings of sources, the faith's spread factor and its age play no part. Cities are
  taken in id order and faiths in id order; a faith that arrives is checked against the
  next, so with multiple spread on a city may gain two in a turn, and a city that gains
  a faith passes it on from the next turn. `IReligionService.NaturalSpreadOdds` returns
  that draw without rolling it. `NaturalSpreadMeanTurns` is a Religion rule constant
  (`data/rule-constants-religion.json`, at least 1, checked when the game starts); the
  source's distance, count, threshold and young-faith spread constants are not imported.
- **Religion decay & attrition**: When `religion:gameoption_religion_decay` is enabled,
  cities with non-state minority religions lacking religious buildings roll for decay
  based on elapsed city turns and foreign pressure. Holy cities and the player's active
  state religion are immune. When decay triggers, minority religions and their
  associated buildings are purged, emitting `ReligionRemoved`.
- **Civic-gated Inquisitions**: Inquisitions are enabled when player civics grant
  `AllowInquisitions` (e.g., State Church) and blocked when any civic has
  `DisallowInquisitions` (e.g., Liberalism). Inquisitors validate against cities with
  non-state religions. Success purges minority religions and buildings
  (temples/monasteries), grants gold compensation (or reduces
  `RevolutionCityState.InstabilityIndex`), increases `HurryAngerTurns`, and leaves a
  `religion:inquisition` memory with the leaders who follow the purged faith or own its
  holy city.
- **Holy City relocation & extinction**: When an inquisition purges a holy city, if
  other cities in the world possess the religion, holy city status relocates to the
  highest-scoring candidate city; if no other city in the world has the faith, holy city
  status is extinguished (`-1` / `null`).

Religion contributes happiness, health, direct commerce, shrine commerce, state-building
commerce, production modifiers, and training experience. Religion requirements
distinguish city presence, state choice, and holy-city identity. Queries never consume
RNG or change state.

## Great People and Trade

`src/Mods/GreatPeople` owns city GP progress, historical class weights, births,
settlement, unit actions, Golden Age timers and Great General births. Its API
(`Ariel.Mods.GreatPeople.Api`) holds `IGreatPeopleService`, which supplies read-only
progress, rate ledgers, thresholds, settled specialists, timers, and available actions,
`ICityGreatPeopleService` (the city screen's view of the same calculation), the mission
ids (`GreatPersonMissions`), state and events. Cities no longer runs a birth system. The
mod answers two base seams: `ICombatLeaders` (combat adds general points to
`MilitaryPlayerState`, and the mod spends them on Great Generals at once, inside the
fight) and `ICapitalWeight` (settled great people weigh toward a new capital). Threshold
increases include both the personal increase and the team increase for the creator, as
in the source. Births use one simulation RNG draw, resolve civilization replacements,
and publish `UnitCreated` and `GreatPersonBorn`.

Great person actions are missions (`IMission`, see Mod registration), performed with
`PerformMissionCommand` and offered in the unit panel by the base mission support; the
mod registers no command of its own. Every one uses up the person
(`MissionUnitFate.Spent`) and needs moves left, its tooltip is the amount it yields, and
`GreatPersonUsed` reports what was done. `GreatPersonMissions` in the API names them.
Each kind validates, prices and resolves from `IGreatPeopleService.AvailableActions`,
the same calculation the planner previews at a destination, so an offer and its result
always agree.

- `great_people:join_city` (subject: the specialist), `hurry_production` (the building)
  and `culture_bomb` act on an own city that is not in disorder.
- `great_people:construct_building` (the building): Constructs special Great Person
  buildings (Academies by Scientists, Military Academies by Great Generals).
- `great_people:trade_mission` (the foreign city's id): Great Merchants can traverse
  peaceful foreign borders without open borders agreements. A trade mission in a foreign
  city awards instant gold calculated from distance and capital trade route profit.
- Needing no city: `great_people:discover_tech` (the technology), `golden_age` (empty,
  or the participants' unit ids separated by commas) and `lead_unit` (the id of a
  friendly combat unit on the same plot): Attaches a Great General, granting
  `military:leader`, setting `AttachedLeaderUnitType`, and distributing experience
  across the stack. Unlocks `PromotionDef.Leader` promotions (e.g. Morale).

Great People mechanics:

- **Combat Great General emergence**: Combat experience won in battle contributes to
  `playerState.GeneralPoints`. Reaching `GeneralThreshold(sim, player)` (scaled by game
  speed, era, and threshold modifiers) spawns a Great General in the player's best
  domestic city. Spawning increments `playerState.GreatGeneralsCreated` and increases
  both personal and team thresholds (`GREAT_GENERALS_THRESHOLD_INCREASE` and
  `GREAT_GENERALS_THRESHOLD_INCREASE_TEAM`), publishing `GreatGeneralBorn`.
- **Warlord attachments**: Attaching a Great General to a unit distributes bonus
  experience evenly across all eligible friendly combat units on the plot and enables
  elite leadership promotions.
- **Special building construction**: Allows Great Scientists to build Academies
  (`cities:academy`) and Great Generals to build Military Academies
  (`cities:military_academy`), verifying technology prerequisites and existing building
  instances.
- **Foreign trade missions**: Great Merchants can enter peaceful foreign territory
  without open borders treaties. Reaching a foreign city enables `"trade"`, granting
  instant treasury gold calculated from base trade values, speed settings, and capital
  trade route distance profit. Settlement contributes free-specialist keys, so Cities
  applies normal specialist yields, commerce, and modifiers. Discovery selects the
  highest eligible flavor score, with ordinal technology ties.
  `IResearchService.AddProgress` grants unmodified, capped research. Hurry adds capped
  production to the current eligible building. Cities completes it during the normal
  completion phase. Culture works use `ICityCultureService` to update city history,
  surrounding plots, and ownership immediately. Golden Ages consume distinct unit
  classes. The golden age mission's subject may list all participants, including the
  initiating unit. An empty subject selects nearest eligible units, then unit ids.
  Wonder completion also starts a Golden Age without increasing unit requirements.
  Golden Ages add threshold-based plot production and commerce through
  `IPlotYieldFinalizer`, and additive GP rate modifiers. Wonder-triggered timers retain
  their full duration until the next player turn. Unit-triggered timers include the
  current turn.

`src/Mods/Trade` derives active partners through `ICityConnectionService` and exposes
`ITradeRouteService` in its API (`Ariel.Mods.Trade.Api`); the service answers the base
seam `ICityTradeLinks`, along which religion spreads. Capacity includes initial,
technology, civic, local-building, coastal-building, global-building, and external
modifier contributions. Routes use partner population, wrapped hex distance, world-size
scaling, capital connection, overseas, building, civic, and foreign modifiers. Profit
and route yields retain hundredths. City aggregation truncates once per yield before the
ordinary city modifiers and Economy sliders. Routes select highest profit, then
same-team partners, then city ids. Each city uses a partner at most once. Physical
resource networks and city connections transit revealed peaceful foreign territory
without Open Borders treaties (`CvPlot::isTradeNetwork`). International city trade
routes require an Open Borders agreement (the Diplomacy module). Player naval blockades
by enemy warships within `SHIP_BLOCKADE_RANGE` (default 3) on non-lake water sever water
trade networks. Blockades also prevent coastal cities from working water tiles and
cancel trade routes. Autonomous AI naval blockade planning remains absent. Connectedness
economics and forced-trade diplomacy remain deferred. The imported profile sets
`INITIAL_TRADE_ROUTES` and `MAX_TRADE_ROUTES` to zero. Trade remains disabled unless a
profile overrides these values. External keys are `trade:slots`, `trade:profit_percent`,
`trade:foreign_profit_percent`, and `trade:yield_percent:<yield>`. GP accepts both the
existing `cities:great_people_percent` and `cities:great_people_rate_percent` in city
and player scopes. Mod versions change the content identity. Older city GP state needs a
migration before it can continue under the new owner.

## Score and victory

The Victory module (`victory`, `src/Ariel.Rules/Victory`) keeps score and ends games, so
a game with no mod at all can be won. Its contracts are in
`Contracts/VictoryContracts.cs`.

- Score (`IPlayerScores`, `GameRules.Scores`): a player's population, owned plots,
  technologies and world wonders, weighed by the first `victory:time`-ruled `VictoryDef`
  by id (2, 1, 4 and 5 points in the shipped data). Research diffusion's welfare factor
  and the victory screen read it.
- Outcome (`IVictoryService`, `GameRules.Victory`, saved as `VictoryGameState`): the
  first win stands, and play continues after it. `IsEnabled(identity)` answers the
  Foundation `victory` requirement leaf, so content gated on a victory (the council
  buildings, the space elevator) exists only while an enabled `VictoryDef` has that
  identity.
- The check: at `TurnPhase.GameEnd` (`victory:check`), and after a city is captured or
  razed, every enabled `VictoryDef` in priority order asks the `IVictoryCondition` its
  `Rule` names for a winner. The conditions share one `IVictoryStandings` per check: the
  civilization teams ranked by combined score (technologies counted once per team, ties
  to the lower team id), and each team's winner, its best-scoring living member. The
  first winner is recorded and published as `VictoryAchieved`.
- The base conditions: conquest (one team left alive of at least two), domination
  (shares of population and land), cultural (cities at a culture level, counting the
  level a city is eligible for) and time (the speed-scaled turn limit, decided only by
  the end-of-turn check). A mod adds another by registering an `IVictoryCondition` and
  shipping the `VictoryDef` that names it; a feature that decides a win itself (a
  council vote) records it with `IVictoryService.Award(condition, player)`. A
  `VictoryDef` whose `Rule` names no registered condition fails the load.

## Modular feature services

Modular feature services include ProjectsVictory, Corporations, Espionage, Events,
ScriptedWonders, Revolution, Embarkation and Infrastructure (which, like CardResearch,
publish no API). Each mod registers its contracts, commands, and saved extension state,
and publishes its contracts and content definitions in its own API assembly
(`src/Mods/<Mod>/Api`). `Ariel.Rules/Contracts` holds only the base game's contracts and
the seams mods answer.

Diplomacy is a base module (`diplomacy`, `src/Ariel.Rules/Diplomacy`), not a mod, and
not part of Relations. It elaborates the base game's relations (see Relations):
attitudes, agreements (open borders, defensive pacts) and bilateral deals. It keeps its
own content namespace, which its memory kinds, civic attachments, commands, saved state
(`diplomacy:state`), turn systems and screen have used since it was a mod, so those ids
did not change when it moved; and it depends on Government (civic attachments) and
Peoples (leader attitudes), which Relations, read by every module, should not. Its
contracts are in `Contracts/DiplomacyContracts.cs`: `IDiplomacyService`
(`GameRules.Diplomacy`), the deal and agreement types and their commands, which validate
treaty changes, deal proposals, execution and cancellation. Deal assets include
resources, gold, gold per turn, technology, an embargo on a third team, a peace treaty
and the two agreements; a treaty or agreement in a deal binds both sides. Between teams
at war a deal must carry a peace treaty and may carry no agreement. A deal is a trade, a
demand or a request for help (everything from the other side), and an answer may counter
a proposal with other terms. While an embargo deal lives the two teams neither deal nor
run trade routes (`Relations.MayTrade` asks `HasEmbargo`, then every mod's
`ITradeTerms`), and live deals between teams that may no longer trade are cancelled at
settlement. Team ids identify agreements; player ids identify deal participants.
Relations asks the service which agreements bind teams (open borders lets units pass, a
defensive pact calls the partner into a war against it and is never attacked by the AI,
and an offensive declaration dissolves the aggressor's pacts, `CallToArms`) and how
players regard each other (the attitude tier); Cities and Economy ask it what deals
exchange (`ResourceAccess`, deal gold per turn). A war ends the two teams' agreements
and deals (`WarDeclared`). Attitude adds personality, every `IAttitudeSource`
(Religion's shared and other faiths, when it is loaded), favourite civic, borders, war
and peace, war history, agreements, trade and civics, and every remembered count weighed
by the leader's `MemoryAttitudePercents` or else the memory kind's `AttitudePercent`.
Its own memory kinds are a technology received in a deal, a gift (`give_help`, limit 3),
a stopped active trade, embargoes (hired, accepted or refused), demands (made, accepted
or rejected) and refused help. The computer player's diplomacy (the `ai:diplomacy`
planner, the civic valuer and the deal appraiser the screen asks) lives in `Ariel.Ai`,
since the rules may not reference it.

ProjectsVictory owns team and world projects: eligibility and completion, team project
counts (`TeamProjectState`) and `ProjectDef` in its API (`IProjectService`). Project
definitions carry costs, technology and project prerequisites, instance limits, victory
links, spaceship flags, and thresholds. Projects enter the city production queue through
a registered production kind and completion handler. The mod adds the space race to the
base game's victories (Score and victory, below): its `projects_victory:space_race`
`VictoryDef` names the condition `projects_victory:spaceship`, won by the first team,
highest score first, to complete every spaceship project the victory links, and a
completed project asks the victory check again.

Votes runs the world councils (`Ariel.Mods.Votes.Api`: `VoteSourceDef`, `VoteDef`, the
`BuildingVotesDef` attachment and `IVotesService`). A building that names a council (the
United Nations, a UN mission, the Apostolic Palace) founds it, and its owner's team
always stands for election when its row says `ForceTeamVoteEligible`; one that requires
a state religion binds the council to its builder's faith, and then only that faith's
cities vote. Votes are citizens (or cities, or one per civilization, as the vote says),
with a bonus for members of the council's state religion. A voting member has votes; a
full member also keeps the council's religion and civic and has not defied it. Every
interval (scaled like training) the members meet, and either the secretary's term ends
and an election opens or the secretary puts one resolution: forced civics and free
trade, which stand while the council sits (`ICivicRestrictions`, `ITradeTerms`); open
borders or defensive pacts among all members (through the Diplomacy module); peace with,
sanctions on or war against one player; or the game's winner. The diplomatic victory is
the mod's own: its `votes:diplomatic` `VictoryDef` names the condition `votes:council`,
which the victory check never finds won; a passed victory vote records it through
`IVictoryService.Award`. With the victory off (or the game already won) the vote is
never put. Sanctions forbid trade between the members and the named team until it is a
full member again. A member may defy a resolution that binds it: the resolution fails
and the defier stops being a full member until it backs one that passes. A session opens
at the end of a turn and closes at the end of the next, so every member has a turn to
vote and the silent abstain. The computer player votes and proposes through
`votes:planner`. Not run: the nuclear ban (the game has no nuclear weapons), handing
over cities, the councils' free specialists and religion yields, and the unhappiness
defiance causes.

The Corporations mod runs the source's 36 corporation records: 21 corporations (the
seven classic ones and 14 later ones such as MallWart and MoonBean Coffee) and 15
guilds, the medieval corporations of one trade each. The importer emits their rules as
`CorporationDef` rows (`data/corporation.json`, `corporations:1`,
`corporations:masonguild`): the one id of each, which saves, the mod's rules and every
row that names a corporation use alike. The importer gives the source's corporation
class to the mod, so there is no Foundation identity. A guild differs only in data.
Before the import only seven hand-written rows existed, so the other 29 identities'
headquarters, executives and follow-up buildings were inert.

The mod owns the 36 founding buildings (21 headquarters and 15 Master Guilds), the 20
stores a branch lets a city build (franchises, restaurants, the Cereal Mills factory and
the like; `data/building.json`), their three building kinds
(`data/building-category.json`: `corporations:specialbuilding_corporation_hq`,
`..._guild_hq`, `..._corporate_store`) and the 36 executives (`data/unit.json`)
outright, with the ids `corporations:<source name>`: `corporations:corporation_1`,
`corporations:corporation_masonguild`, `corporations:corporation_mallwart_store`,
`corporations:cereal_mills_factory`, `corporations:executive_1`,
`corporations:moonbean_executive`. Their icons and models are in the mod's own `art/`
folder. The mod registers the `corporation` requirement leaf (a branch in the city, or
with parameter 2 the city being the corporation's headquarters, where executives are
trained, named as "the headquarters of Cereal Mills" or "the Masons Master Guild") and
offers the Realistic Guilds/Corporations option at setup through its own `ISetupPolicy`.
Without the mod the base game has no building that founds a corporation or needs one, no
unit that spreads one and no `corporation` leaf, and setup offers no such option. Its
`GameOptionDef` row (`foundation:gameoption_realistic_corporations`, default on) stays
in Foundation's data, as Religion's option rows do: an id takes the registering mod's
namespace and `GameRules.OptionDefault` reads the row, so moving it needs a namespace
for mod-owned option rows. Base rows cannot name these records, because a base module
cannot depend on a feature mod. So the source's great merchants, scientists, engineers,
artists and generals no longer list the headquarters among their
`ConstructibleBuildings` (they never built them anyway). A store replaces sixteen base
buildings in the source (the Red Curtains Theater the theatre, the MallWart store the
grocer), which the source lists on the base rows: the store's own row names them in
`BuildingDef.ReplaceBuildings`, which the city rules read exactly as the base row's
`ReplacedBy`, so the replacement holds without the base row knowing the store. The rows
other vocabularies keep about the mod's records are the mod's own.
`data/building-great-people.json` holds the great person each founding building's points
count towards. It is the Great People mod's attachment type, which this mod carries a
copy of. So it loads with or without that mod, and without it the rows are registered
but nothing reads them. `data/unit-corporations.json` holds the executives' spreads, and
`data/civilization-corporations.json` holds the barbarians' class overrides of seven
executives (`CivilizationCorporationsDef`). The mod's `RefuseUnit` applies those
overrides with the city's training civilization (`CityTraining.Civilization`), as Cities
applies a civilization's own overrides.

Guilds and corporations work in one of two modes, chosen by the game option
`foundation:gameoption_realistic_corporations`, shown as "Realistic Guilds/Corporations"
and on by default (`CorporationMode.Realistic`). With it on (the realistic mode) they
are founded, spread and closed by the game itself; with it off (the manual mode) players
found them by building and spread them with executives and gold. The paragraphs below
describe the manual mode first, then the realistic mode. A guild is a corporation of an
older era and follows exactly the same rules; only its founding building's name differs.

In the manual mode a corporation is founded in two steps. Its founding building becomes
available, and completing it in a city founds the corporation there. The founding
building is the mod's building whose `BuildingDef.Founds` names the corporation
(`{"kind": "corporation", "id": "corporations:1"}`): a headquarters for a corporation,
the Master Guild for a guild. "Guild Hall" stays the name of the common building that
the Guilds civic allows, which has nothing to do with them. What a corporation calls its
founding building is data: `CorporationDef.Seat`, "headquarters" or "Master Guild",
which the importer sets from the source's special building type and the corporations
screen, city panel, notices and encyclopedia read. Its own requirements say when: a
technology, and for a guild also a number of buildings of its trade across the empire.
Its world limit is one. The source's Master Guilds cost 300; the source left the 21
headquarters to a great person (cost -1), so the importer prices them at the median
national wonder of their era, 700 industrial and 1300 modern. Ariel takes 70% of each: a
Master Guild costs 210, an industrial headquarters 490 and a modern one 910. The mod is
their `IBuildingFounder` (`CorporationFounder`): beyond the building's requirements, the
city needs a connected prerequisite resource when the corporation consumes any, civics
that allow corporations and no competing headquarters, and nobody can build it once the
corporation is founded. Great people do not construct a founding building: founding is
production only, as with a religion's founding wonder. An executive's training
requirement names its corporation's headquarters (the `corporation` leaf with parameter
2), the city that completed the founding building, so executives are trained there; each
guild has its own executive, trained in its Master Guild. Load checks (`IContentCheck`)
refuse a corporation without exactly one buildable, technology-gated founding building,
a building or unit row that names a corporation the mod does not define (frozen
reference validation resolves `Founds`, the leaves and the spreads through the mod's
leaf kind), and an executive no city could ever train.

Spreading into a foreign city uses an executive's `corporations:spread` mission; an own
city can also be paid for without one. The computer player trains one executive at a
time in a headquarters it holds and spends it abroad (see the AI planner order below);
its own cities it pays for. An active branch adds the corporation's output per consumed
resource copy (in hundredths, summed and truncated per city), its flat yield and
commerce changes (which are the whole output of the four guilds that consume no
resource), the headquarters commerce per branch, and resource-based maintenance. It also
gives its city the corporation's `Happiness` and `Health` (`cities:happiness`, the
general `cities:health`) and its `MilitaryProductionPercent`
(`cities:military_production_percent`, Ultimate Soldiers' +15%). Civics can prohibit
local or foreign corporations. A branch requires an active branch owned by the spreading
player. In either mode a branch whose city can use no copy of the resources its
corporation consumes does nothing: no output, no headquarters income and no maintenance
(`ICorporationService.IsActive`). In the manual mode it stays, and works again when the
resource returns; a headquarters survives the loss of its resource and its capture.

Two corporations compete when either names the other in `CompetingCorporations` (the
guilds of one trade group) or they consume a common resource
(`CorporationService.Competes`): a new branch evicts its rivals' branches from the city
(`CorporationDisplaced`), and nobody opens a branch of, or founds, a rival in a
competitor's headquarters city. A guild branch needs nothing more than a corporation's.
The source asked a guild branch for its group's Guild Hall (Crafts, Servants or
Victuallers) in the city owner's empire, spread guilds with three guild masters (one per
group, trained at that hall) and forbade the halls with the realistic option; the owner
decided guilds are plain corporations of older eras, so the three halls, the three
masters and the hall prerequisite are not in Ariel (`PrereqBuildingClasses` is left
unread). A corporation is obsolete for a team that knows its `ObsoleteTech`
(Corporation, for every guild): its branches there stop working at once, and the team
can neither found it nor spread it nor receive it. When the team learns the technology
its branches close (`CorporationObsolete`), and a headquarters in the team loses its
founding building and dissolves the corporation as a razed one does. The source instead
keeps other teams' branches working without a headquarters and never allows re-founding;
Ariel's branches need a live headquarters, so the corporation dissolves and a team
without the technology may found it again.

A spread costs `ICorporationService.SpreadCost`: the base `SpreadCost` with inflation,
times `CORPORATION_FOREIGN_SPREAD_COST_PERCENT` (200) in another team's city, times (100
\+ `SpreadFactorPercent`)% for each active competitor there (200 for every source
corporation, so a takeover costs three times as much). An executive's spread is a
gamble, as in the source: its chance is the unit's `CorporationSpreads` value, halved in
another team's city, plus the share of corporations the city lacks of what remains to
100; the mission terms show it, the mission service rolls it once on the simulation RNG,
and the gold and the executive are spent either way. A paid spread in an own city does
not roll.

A corporation with `BonusProduced` (Diesel, Aluminum, Hemp, Marble, Horse, Glass) gives
the city of each active branch one copy of that resource per consumed copy (one when it
consumes none), once the team knows the resource's trade technology and while it is not
obsolete. It does so through the base seam `ICityResourceSupply`:
`ResourceAccess.Counts` adds supplied copies for every city use (happiness, health,
building and unit prerequisites, other corporations, so the Equestrians' horse feeds
Adventure Tours), and `ResourceAccess.TradeCounts` leaves them out for trade, since they
are not on the network. Production of an executive is refused through the base seam
`IUnitTrainingRule` in the realistic mode.

**The realistic mode** (`NaturalCorporations`, the `corporations:natural` turn system in
the Environment phase) replaces founding buildings, executives and paid spreads with
three steps each turn, in a fixed order, drawing from the simulation RNG in a stable
order (corporations by id, players and cities by id):

1. Decay. A branch outside the headquarters whose city can use no copy of the
   corporation's resources starts a `corporations:branch_decay` timer (Timers) of
   `BranchDecayTurns`; when it runs out and the city still has none, the branch closes
   (`CorporationWithdrawn`). A headquarters whose nation has no city that can use a copy
   starts a `corporations:headquarters_decay` timer of `HeadquartersDecayTurns`; when it
   runs out and the nation still has none, the corporation dissolves (its founding
   building is removed with its branches, `CorporationDissolved`), and that nation may
   not found it again for `FoundingCooldownTurns` (`corporations:founding_cooldown`, so
   a resource that comes and goes does not found and dissolve it over and over). Access
   that comes back cancels a running timer. Every turn count scales with the game pace.
2. Founding. A nation can found an unfounded corporation
   (`ICorporationService.NaturalFoundingCity`) when it knows the technologies of the
   founding building, the corporation is not obsolete for it, its civics allow
   corporations, it waits out no cooldown, and one of its cities can use a copy of a
   resource the corporation consumes and is no competitor's headquarters. Each such
   nation founds it with chance 1/M a turn, M being `FoundingMeanTurns` (30) scaled to
   the pace: the wait is geometric with mean M. Nations are tried in player order and
   the first success founds it, so it has one founder. The headquarters is the nation's
   city that can use the most copies of its resources, then the most populous, then the
   lowest id; it gets the founding building (`CorporationFounded`, no
   `BuildingCompleted`, nothing to pay), and earns the headquarters income as in the
   manual mode.
3. Spread (`ICorporationService.NaturalSpreadOdds`). A city of a nation can take a
   branch when it has none, the corporation is founded and not obsolete for the owner,
   the owner's civics do not ban it (all corporations, or foreign ones when the
   headquarters is another team's), the city can use a copy of a resource it consumes
   and it is no competitor's headquarters. Each city holding an active branch reaches it
   with the source's influence (100, plus each usable copy, plus
   `CORPORATION_RESOURCE_BASE_INFLUENCE` (25) divided among the consumed resources, for
   each consumed resource it has; divided by `CompetitorInfluenceDivisor` (10) per
   active competitor there, zero in a competitor's headquarters) times the corporation's
   `NaturalSpreadPercent`, plus `FREE_TRADE_CORPORATION_SPREAD_MOD` (25%) across a
   free-trade border, divided by max(1, `CORPORATION_SPREAD_DISTANCE_DIVISOR` (100) x
   distance / the map's longest distance - `SpreadDistanceFloor` (5)); the strongest
   reach counts. That is raised by `SupplyPercentPerCopy` (50%) per copy the city can
   use, up to `SupplyCopiesCap` (10) copies, and divided by 1 + corporations already in
   the city / `CrowdingDivisor` (2). The branch opens when a draw in \[0,
   `CORPORATION_SPREAD_RAND` (2500) x pace percent / 100) falls below that. A city takes
   at most one branch a turn. For example, a Cereal Mills (`NaturalSpreadPercent` 60)
   headquarters with one corn has influence 107 and reach 64; a city with one corn a
   tenth of the map's longest distance away (divisor 5) gets 64 / 5 x 150% = 18 in 2500,
   about 0.7% a turn at normal pace, and one within six hundredths of it (divisor 1) 96,
   about 3.8%.

The three steps read one turn's memo (`NaturalCorporations.Pass`): each city's usable
copies of every consumed resource, gathered when the city is first asked about and kept
for the rest of the pass, each player's cities and the holders as spread began. Decay
and founding share it, and spread shares it too unless something was founded that turn:
decay only starts and ends timers, which no resource count reads, while a founding adds
a building and a branch, so spread then gathers its own. Each step reads in read spans
(`Simulation.OpenReadSpan`) that close before every write (holding the timers, a
founding, a new branch), so the cities' resource queries share their owners'
connectivity floods and city group layouts.

A guild that consumes no resource (Apothecaries', Artists', Carpenters' and Clerks')
cannot be gated by a resource, so its `FoundingBuildingClasses` names the buildings of
its trade its Master Guild asks for (four apothecaries, theatres, siege workshops or
libraries, counted across the empire as that requirement counts them): a nation with the
technology and those buildings may found it, and lose it when it no longer holds them.
Its branches spread to every city of a nation whose civics allow it.

No founding building can be built in this mode, and production says why ("Founded
automatically with Realistic Guilds/Corporations: a nation with Organic Chemistry and
Wheat or Corn or Rice or Potatoes connected"). A paid spread and an executive's mission
are refused with "Guilds and corporations spread on their own with Realistic
Guilds/Corporations". Maintenance reads `RealisticMaintenancePercent` as before.

The mode follows the source's realistic corporations (`CvGame::doFoundCorporation`,
`CvCity::doCorporation`) where the owner's design allows, and differs where it decides:

- The source checks every third turn (scaled to the pace) whether more than two teams
  know the technology and founds in the world's best city by influence and a random
  term. Ariel tries each nation with a mean wait instead, so one nation can found alone
  and founding is not a race of the whole world's cities.
- The source spreads from every city connected to the corporation; Ariel from each city
  holding an active branch, with no trade-network requirement, and multiplies by the
  nation's supply of the resource where the source multiplies by the player's corporate
  influence (which the source raises with civics Ariel models as maintenance).
- The source decays a branch whose influence falls below the corporation's average.
  Ariel closes branches and headquarters for lost resources, after a grace, instead.
- The source gives Mapster no `iSpread`, so it could never spread on its own; Ariel
  gives it 50, the value of Red Curtains, which consumes the same resources.
- The source gives a guild that consumes no resource full influence in every city, so it
  may be founded anywhere once enough teams know the technology (the founder need not
  know it) and spreads everywhere. Ariel asks the founding nation for the technology and
  for the trade buildings its Master Guild names.

The source constants the mode reads are checked at load (`SourceConstantCheck`); the
numbers it adds are `data/corporation-rules.json` (`CorporationRulesDef`), validated
when the mod loads.

Espionage allocates whole points from saved commerce output across met rival teams by
player-set weights. An unset weight is zero, and unspent points stay held and visible.
Passive thresholds unlock demographics, city visibility, research inspection, and city
investigation. The mod registers its own commerce type, and its allocation system reads
the player's output of it (`EspionageCommerce.Hundredths`) in the `CommerceSpending`
phase. Spy missions spend points and use a calculated success chance; running a mission
lowers the attacker's own investment, so later missions cost more. Counter- espionage
raises both cost and risk for a fixed number of turns. Fomented unhappiness is a timer
on the city (Timers). All numbers come from `data/espionage-rules.json`. Saved team,
player, and city state tracks points, weights, remainders, and timers.

Events roll eligible triggers per turn with the simulation RNG. Trigger definitions set
eligibility, chance, repeat policy, and cooldown. Pending events hold a player choice.
Options can change treasury, research, city stores, happiness, health, and plot yields.
The lasting changes are timers (Timers) whose key is the option and whose holder is the
event's player, city and plot. A timed option counts its duration from the turn it is
answered and still applies on its expiry turn. Unresolved events use a default option.
AI players resolve events automatically. An option's `Outcome` text tells the player
what the choice did: once an option is pressed, the events screen shows a result page
built from this turn's `EventResolved` events for the local player, and the resolution
notice ends with the same text. Neither waits for the player, so unattended and AI turns
never stop on it, and another player's or an AI's choice is never shown.

ScriptedWonders adds completion, periodic, combat, and modifier effects to selected
buildings, and answers the base game's empire free buildings (`IFreeBuildingGrants`) and
the base game's movement barriers with its wonders that keep barbarians out
(`IMovementBarrier`). City-local timers survive saves and capture. Inactive wonders
pause their timers, while completed effects do not repeat. Revolution tracks city
instability from wellbeing, distance, religion, civics, anarchy, garrisons, Golden Ages,
and natural recovery. Thresholds can trigger mutiny or rebellion; a rebellion and an
incited revolt leave unrest, a timer on the city. Mutiny adds unhappiness; Warning is a
display-only alert. Players can suppress instability with gold, priced by the reduction,
or with a military garrison. A city with no legal rebel tile does not rebel. A city left
in revolt for `SecessionTurns` breaks away as a new nation through the base game's
secession. A spy-incited revolt adds instability through the Revolution service. The
service answers the base seam `ICityUnrest` with the instability index, so inquisition
compensation calms a city, and the Religion mod's planner and the great people planner
read it.

## Client presentation

`Ariel.Client.Core` supplies the base game's screen models and validated commands:
units, cities (commerce, wellbeing and ledgers), the encyclopedia, saves and
notifications. Unit actions come from every `IUnitActionSource`, so corporation and spy
missions appear on their units without the client knowing them. Everything else a mod
shows, it describes itself through the screen contract below.

## Mod screens

A mod adds interface the way it adds rules: it registers services that describe what to
show, and the client draws them; a base module may too (Diplomacy's screen). The
contract lives in `Ariel.Rules`, namespace `Ariel.Presentation`
(`src/Ariel.Rules/Presentation/`), and names no UI toolkit. Mods reference nothing new
for it.

| Contract              | What it adds                                                                                                     | Where the client shows it                                         |
| --------------------- | ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `IGameScreen`         | a whole screen: `Button(ctx)` (null hides it), `Describe(ctx)` returning a `ScreenView`, `Order` for the top bar | a top-bar button and a modal                                      |
| `ICityPanel`          | rows for a city's screen, in a `CityPanelSlot`: `Stats` (the figures grid), `Status` or `Details`                | the city screen                                                   |
| `IPlayerSummaryItem`  | one element for the top bar's player summary, or null                                                            | the top bar                                                       |
| `IPediaSource`        | a category of encyclopedia pages (`PediaItem`: a definition, cost, notes, the technology that unlocks it)        | the encyclopedia, and the tech tree's unlocks when `ListsUnlocks` |
| `INotificationSource` | a `Notice` for a domain event, with a city or tile to go to and a tone                                           | the turn feed                                                     |
| `ICityTag`            | a short tag after a city's name, or null                                                                         | the city list                                                     |

Every contract is `IHasId`, so a duplicate registration fails at load. The base game
describes the event first; a mod's source is asked only for events it does not.

**Vocabulary.** A view is a tree of `ViewElement` records, each with an id unique among
its siblings: `Heading`, `Paragraph` (text with a `Tone`, a `TextSize`, an optional icon
and tooltip), `ListItem` (an icon slot beside a title and a dim detail line), `StatLine`
(label and value), `ActionButton`, `Picker` of `PickerOption`s, `Table` of `TableRow`s
(a row may be selectable), and the containers `Row` (flows left to right), `Section`
(optional title) and `Columns` (weighted, each scrolls). Tones are semantic (`Dim`,
`Accent`, `Good`, `Bad`, `Warn`); the renderer picks the colours. Text is plain;
`Labels` (`Name`, `Player`, `Team`, `Source`, `Plain`, `Humanize`, `Signed`) gives every
mod the same readable names.

**Layout.** A `ScreenView` has a title, a width and a body, which scrolls when it is
taller than the screen (a body of `Columns` scrolls per column instead). Its optional
`Header` and `Footer` stay pinned above and below the body, for what must always be in
view: the Religion screen pins its summary line above the faiths and its "No state
religion" button below them. `ScreenView.Elements` lists header, body and footer in
document order, and the `ViewWalk` overloads that take a `ScreenView` (`All`, `Find`,
`ActionOf`, `Text`) walk the whole screen, so a host, a capture's `--press` or a test
finds a pinned control like any other. The Godot client draws each region with its own
renderer and hides an empty one.

**Interaction.** A control carries a `ScreenAction`, one of two:

- `SubmitCommand(command)` sends a game command, the mod's own or any other, through the
  session's normal path: validated, recorded and sent to peers like a click on the map.
  The host refuses a command for another player. `ActionButton.Disabled` holds the
  reason a control is off, shown as its tooltip. A stale button, pressed after the world
  moved, is validated again and fails with the rules' reason.
- `ChangeState(next)` replaces the screen's local state, a small immutable string map
  (`ScreenState`: `Get`, `Int`, `With`, `Without`). It is the player's alone, never
  enters the simulation or its hash, survives closing and reopening the screen, and is
  forgotten when another game loads. A describe reads it as `ctx.Local`. Selection, tabs
  and a draft (the diplomacy deal being composed) live here.

`ScreenContext` gives a describe the simulation, the local player, the selected unit and
city, and the local state. Describing must not change the game or draw on its random
numbers, like every presentation query.

**Host.** `ScreenHost` (`GameSession.Screens`, in `Ariel.Client.Core`) is headless: it
lists the screens in `Order` then registration order, keeps which one is open and each
one's state, and presses actions. It describes the open screen again only when its
inputs move: the simulation, the world revision, the selected unit or city, or the local
state. `IsStale` compares stored integers, so a frame loop may ask every frame without
allocating. `ViewWalk` walks a view in document order, gives each button, picker option
and selectable table row a slot, and builds a key of what it draws. Tests drive screens
through the host with `ViewWalk.ActionOf(view, id)` and `ViewWalk.Text`.

**Renderer.** `ViewRenderer` (`src/Ariel.Godot`) draws any view in the brass skin. It
rebuilds its widgets only when the key changed; otherwise it keeps them and takes the
fresh actions by slot, so a button pressed after a quiet change acts with the current
command. Column scroll positions survive a rebuild. The top bar gets one button per
screen whose `Button` is not null, rebuilt when the content changes. The city screen and
the player summary use the same renderer.

**Developer flags.** `--open-screen <id>` opens a screen after the game starts (an exact
id, or a mod id with one screen) and meets every rival first; `--press <id>[,<id>...]`
then presses controls by id. An unknown screen prints the registered ids.

The shipped feature mods describe all of their interface this way, and so do the
Diplomacy base module (screen with the deal composer, attitude labels) and the Victory
base module (the victory screen with the score table, the victory pedia and the victory
notice): Corporations (screen, city panel, pedia, notices), Espionage (screen, notices),
ProjectsVictory (project pedia, notices), Events (screen while an event waits, with the
result of this turn's choices, pedia, notices), Revolution (stability panel with
suppression, unrest summary, notices), GreatPeople (city figures, settled great people,
golden age summary), Trade (routes panel) and ScriptedWonders (wonder panel, notices).
The test mod `tests/TestMods/Bulletin` adds one of each contract and nothing else.

## Computer players

`src/Ariel.Ai` is part of the base game: the module `ai` registers `ai:standard` under
`IPlayerAI`, its saved intent (`ai:team_state`, `ai:player_state`) and its commands. It
cannot be disabled. Select it through `SimulationSettings.PlayerAis`. A mod can still
register a different computer player under `IPlayerAI`.

### Planners and the planner seam

A turn of the standard AI is a list of planners. Each one is an `IAiPlanner` (`Id`,
`Order`, `Plan(AiContext)`) registered as a service:
`context.RegisterService<IAiPlanner>("planner", new MyPlanner())`. `StandardAi.Decide`
runs every registered planner in ascending `Order`, then ordinal `Id`; the sorted list
is computed once per content set (`AiCatalog.Planners`), and two planners with one id
fail the content load. The AI's own planners register the same way, at the slots
`AiPlannerOrder` publishes, a hundred apart:

| Order | Planner                                         | Order | Planner                                 |
| ----: | ----------------------------------------------- | ----: | --------------------------------------- |
|    50 | `ai:strategy` (war and peace, then the posture) |  1000 | `ai:cities` (renews cached views first) |
|   100 | `ai:research`                                   |  1100 | `ai:workers`                            |
|   300 | `ai:civics`                                     |  1200 | (`air_combat:planner`)                  |
|   400 | `ai:diplomacy`                                  |  1300 | `ai:military`                           |
|   500 | `ai:settlers`                                   |  1500 | (`revolution:planner`)                  |
|   600 | `ai:citizens` (renews cached views first)       |  1600 | `ai:economy`                            |
|   700 | (`religion:planner`)                            |  1700 | `ai:hurry`                              |

Feature mods fill the gaps, and three mods fill slots the AI keeps for them: the Votes
mod runs `votes:planner` at `Diplomacy + 50` (after `ai:diplomacy`), the Religion mod
the 700 slot (state religion, missionaries and inquisitors) with `religion:planner`, and
the Revolution mod the 1500 slot (suppressing unrest with a garrison or gold) with
`revolution:planner`. The Corporations mod runs `corporations:planner` at
`Religion + 100` (walks executives to foreign cities, as the religion planner walks
missionaries once its own cities have the faith, and pays for branches in its own
cities, one branch a turn either way and none while income is negative; in the realistic
mode it does nothing, as there are no executives or paid spreads) and the GreatPeople
mod runs `great_people:planner` at `Religion + 200`, so corporations spread before the
great people planner looks at the empire's units, and both act before cities choose
production (where a headquarters, which founds a corporation, competes). The Espionage
mod runs `espionage:planner` (spending weights, spy moves and missions) at
`Military + 100`, so spies move after the army has chosen its targets. That ordering
lives in those numbers; a mod that must run before or after another contributed planner
says so in its own value.

How a mod adds AI behaviour:

1. Reference `Ariel.Ai` (with `Private="false"`, like `Ariel.Rules`).
2. Implement `IAiPlanner` with an id in the mod's namespace and an `Order` from
   `AiPlannerOrder`. One instance serves every player of every game, and players' AI
   turns can run at the same time on forked simulations, so the planner keeps no mutable
   fields: `Plan` builds a per-turn object and works there.
3. In `Plan`, read the game through `AiContext` and act with `ctx.Issue(command)`, which
   validates and applies through the normal command path and renews the context's cached
   views, so later planners see the effect. Take only units nobody claimed
   (`ctx.HasActed`) and claim the ones used (`ctx.MarkActed`). Decide from simulation
   state and `sim.Rng` only, and break ties by ordinal id.
4. Register it in the mod's `Register`. Without the mod the planner is simply absent.

`AiContext` is public on purpose and small: the player and its team (`Sim`, `PlayerId`,
`Self`, `Team`, `Turn`, `Grid`, `Leader`), cached `Cities` and `Units`, `CampaignCities`
(rival cities the army can reach), `Def`, `Alive`, `Tile`, `Reach` (a `UnitReach`: the
unit's landmass, or anywhere when an `IEmbarkRule` lets it embark; a cheap filter before
`FindPath`, never a promise of a path), `CanEmbark`, `Embarked` (afloat on its own,
where a soldier does not fortify), `Defenceless` (embarked with no combat strength: no
threat), `Service<T>`, `Issue`, `MoveToward`, `Refresh` (after a mutation outside
`Issue`), `Derived` (a value a valuer gathers once and keeps until the next command or
`Refresh`, for one weighing many subjects against the same state), the acted-unit
ledger, `GoldReserve`, how a war is going (`WarScore`, `WantsPeace`), `Strength`
(military power to compare players by), `CivicValue` (a civic on the civic planner's
scale) (the treasury the economy planner keeps in hand). `PlannerPoints` gives the
points per yield and commerce the city planner ranks content in, so a contributed
planner values things on the same scale. Everything else (roles, threat maps, city
views, campaign targets, the shared site, army and production plans) stays internal to
the built-in planners.

Planners still choose what a feature's actions are worth themselves. War and peace are
the AI's own, decided inside `ai:strategy` after the strategic advice and before the
posture, so every later planner reads a posture that already reflects this turn's
preparation, declaration or peace (slot 200 is left to contributed planners): the war
planner issues the base commands and weighs targets by `Relations.DispositionToward` and
`Allied`, which the Diplomacy module answers. It picks the rival whose nearby cities are
worth most (`CitySubject`) among those it is strong enough to beat, saves the choice as
a war preparation (`prepare_war`), gathers the army at its border city and declares once
enough soldiers stand there. A team's war score (`ai:team_state`) counts the cost of
units each side destroyed and the cities it took; peace comes when the war is lost in
power or score, or when a long war has stopped paying. The AI's own diplomacy planner
(`ai:diplomacy`) answers, counters and proposes deals (swaps, tribute, help, embargoes,
peace for tribute) and signs agreements; it also answers `IDealAppraiser`, so the
screen's prediction of a computer leader's answer is the rule the planner applies.

### Production wishes

A planner acts with units it already has; what cities build is the city planner's
choice. A mod that needs its own units or buildings tells the city planner through a
second seam, `IProductionWishes` (`Id`, `Wishes(AiContext, City)`), registered like a
planner: `context.RegisterService<IProductionWishes>("wishes", new MyWishes())`. Each
`ProductionWish(Kind, ContentId, Score)` names a production kind, what to produce and
its rank. The city planner asks every source, by ordinal id (two with one id fail the
content load), each time it scores a city's options, so a source sees what earlier
choices this turn already queued. It keeps a wish only when the player could plausibly
build it (the technology, civilization and obsolescence prefilters of its own options)
and the city can produce it, then ranks it with its own scored options, highest score
first, ties by ordinal id. Emergency defenders, settlers, workers and explorers still
come first, and processes last.

The score is on the city planner's ranking scale, not raw `PlannerPoints`: a building
scores its value in planner points times 1000 over its cost plus 60; an attacker for a
short army 80 to about 300; naval and siege units in a war 170 to 390; the AirCombat
mod's aircraft in a war 360; an inquisitor 500 plus 1000 over its cost. The Espionage
mod's `espionage:spies` wishes for spies at 150 plus 1000 over their cost, one per six
cities once a rival is known. The Corporations mod's `corporations:executives` asks a
headquarters the player holds for one executive at a time, rated like a building whose
yield is one more branch's headquarters income (about 125), and only while the player
can afford a branch and a foreign city it may enter, on the same landmass within ten
tiles, could take one; in the realistic mode it wishes for none, and a founding building
is worth nothing to the city planner. A wish source keeps no mutable fields, never
issues a command and never draws from the RNG.

### Valuers

A wish adds an option the city planner would never consider; a valuer changes how much
the AI wants something it already considers. A mod implements `IAiValuer<TSubject>`
(`Id`, `int Adjust(AiContext, in TSubject)`) for one subject and registers it under the
closed interface:
`context.RegisterService<IAiValuer<TechSubject>>("tech_valuer", new MyValuer())`. The
planner that owns the choice adds what every valuer of that subject returns to its own
score for the candidate, before it thresholds, ranks or divides by cost. A planner a mod
contributes asks the same way, through `AiContext.Adjustment(in subject)`, so one
registration answers every planner that values that subject.

| Subject                                 | Asked by                                                                                                                                    | Scale of an adjustment                                                                                                                                                                                                                                                                                |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ResourceSubject(Resource, Held, Plot)` | city site scoring (`SitePlanner`), the worker's choice of plot and of build (`WorkerPlanner`), deals (`ai:diplomacy`)                       | `PlannerPoints` of a source gained, given `Held` usable copies without it; the AI's own worth is about 30 plus 8 per happiness and 6 per health. Site scoring and the worker's plot order weigh plots on half this scale and add half; the worker's build value adds it in full; deals add it as gold |
| `BuildingSubject(Building, City)`       | the city planner, in parallel for every building it rates                                                                                   | `PlannerPoints`, added to the building's value in that city before its specialisation percent and its cost                                                                                                                                                                                            |
| `UnitSubject(Unit, City)`               | the city planner's pick of one unit per role (`AiOptions.Best`): defenders, attackers, siege, ships, aircraft, settlers, workers, explorers | the role's rating: quality (strength squared × 100 / cost, about 5 to 150) for soldiers, minus cost for civilians, plus personality                                                                                                                                                                   |
| `TechSubject(Tech)`                     | the research planner, in parallel for every selectable technology and for every step of a goal route                                        | value points before the remaining cost divides them: 40, three times the flavors, up to 400 for unlocks, plus resources and abilities                                                                                                                                                                 |
| `CitySubject(City)`                     | the war planner, for each rival city it weighs as a target                                                                                  | target points: 10 per citizen, 25 per wonder, 8 per revealed resource in reach; 40 is worth about four citizens                                                                                                                                                                                       |
| `CivicSubject(Civic)`                   | the civic planner, for every civic, the held one included                                                                                   | the civic score (about 8 per happiness): it ranks candidates and is added to their forecast value, where `Measured` asks only for what a forecast misses; 45 plus 60 per anarchy turn adopts                                                                                                          |

Adjustments are additive points rather than multipliers. A sum does not depend on the
order valuers run in, two mods' adjustments combine predictably, and a mod can make a
candidate count where the AI's own score is zero, which no percentage could. The cost is
that a valuer must know its subject's scale, which each subject's documentation gives.

Rules:

- A valuer keeps no mutable fields, decides from the simulation and the subject, never
  issues a command and never draws from the RNG. The resource, building and technology
  valuers run from parallel scoring threads; the AI calls every valuer as if they might.
- The result is an integer. The AI asks a subject's valuers by ordinal id, sums them in
  a `long` and clamps the sum to ±`AiValuation.Limit` (1,000,000), so no sum can
  overflow a planner's score.
- Two valuers of one subject with one id fail the content load. Valuers of different
  subjects are different seams; one id may serve both.
- `AiCatalog` caches each subject's valuers, ordered, once per content set. With none
  registered, `AiContext.Adjustment` returns 0 after one array-length test and builds
  nothing; a resource adjustment counts what the player holds only when a resource
  valuer exists.
- A civic's score enters the review the AI keeps until its next review turn or until its
  civics, techs, wars, cities or era change (`CivicPlanner.Dependencies`), so a civic
  valuer that reads other state is heard at the next review.
- Building and unit valuers adjust the city planner's own options; a production wish
  carries its own score and is not adjusted.
- `CitizenPlanner` asks no valuer: the Cities governor (Rules) assigns citizens, and the
  AI only reorders for production when it needs soldiers. Free technologies are still
  chosen by cost.

The base game registers no valuer. The Corporations mod values its own civic data
(`corporations:civic_valuer`): a civic that bans corporations or foreign corporations
costs what the affected branches in the player's cities produce, and a change to
`corporations:maintenance_percent` (from the `CivicCorporationsDef` attachment or a
civic effect) gains or costs that share of their maintenance. A ban also costs the
corporations the player could still get, in either mode: for each corporation not
obsolete for it and not already in all its cities, half (`ProspectPercent`) of what a
branch is worth (`CorporationPlanner.Worth`) in each of its cities that could hold one
(one that can use a copy of its resources; every city for a guild that consumes none).
An unfounded corporation counts when the player could found it: in the realistic mode
when it could be founded there apart from its civics (`NaturalFoundingCity`'s test), in
the manual mode when the player knows the founding technologies, or at half that again
(`ResearchablePercent`) when it can research them now. A foreign ban costs only the
prospects headquartered in another team. All of it is gathered once per AI segment
(`AiContext.Derived`), the same for every civic weighed.

The Trade mod (`trade:civic_valuer`) runs the real route selection for each of the
player's cities twice: with the civic in its option, and with that option empty. It adds
the difference in route yields. A ban on foreign trade therefore costs what domestic
routes cannot make up, nothing while another held civic already bans it, and the same
whether the player runs it or not. The computer player (`ai:diplomacy_civic_valuer`)
prices how other leaders regard a player running the civic: 5 points per point of
attitude from each computer leader the team has met that holds a city, through those
leaders' civics' `attitudeChanges`. How the player's own leader regards others (the
civic's own `attitudeChanges` and `globalRelationsChange`) is not priced; it steers that
leader's diplomacy but gains its empire nothing. Revolution and ProjectsVictory register
no civic valuer, since no rule reads their civic rows.

How a mod adjusts the AI:

1. Reference `Ariel.Ai` (with `Private="false"`).
2. Implement `IAiValuer<TSubject>` for the subject, with an id in the mod's namespace,
   returning points on the subject's scale (0 for anything the mod has no view on).
3. Register it in the mod's `Register`. The test mod `tests/TestMods/ResourceVariety` is
   a complete example: one resource valuer, +200 for a resource the player lacks and
   −200 for one it holds, makes the AI settle, improve and trade for variety.

### What the built-in planners do

Specialized planners handle empire governance and military campaigns:

- **Civilian & empire planners**: `CitizenPlanner`, `ProductionPlanner`,
  `WorkerPlanner`, `ResearchPlanner`, `CivicsPlanner`, `CommercePlanner`,
  `SettlerPlanner`, and `ExplorerPlanner`.
- **Multi-theater combined arms campaigns (`AttackPlanner`, `MilitaryPlanner`)**:
  Partitions free combat units by landmass (`AreaId`), forming separate coordinated task
  forces per theater. Staging rings form 2 hexes outside target enemy cities. Before
  melee units attack, the AI sequences support fire: siege weapons execute
  `BombardCityCommand` against city defenses, and ranged units execute
  `RangedStrikeCommand` to soften stack defenders. Defensive reinforcement lines score
  candidate defenders by threat differential, moving surplus garrisons to border cities
  along road corridors.
- **Naval warfare & amphibious sealift (`NavalPlanner`)**: Classifies naval vessels into
  `NavalExplorer`, `NavalCombat`, and `NavalTransport`. Transports coordinate amphibious
  invasions: gathering at friendly coastal embarkation cities, loading waiting
  melee/siege troops up to `CargoCapacity`, sailing to enemy beachheads on foreign
  landmasses, and disembarking or attacking from sea. Warships escort transports, patrol
  coastal waters, and bombard coastal cities.
- **Air warfare management (`AirPlanner`, contributed by the AirCombat mod)**:
  Dynamically rebases bombers and fighters forward to theater cities within range of
  target objectives. Flies aerial reconnaissance (`AirRecon`) to expose enemy stacks and
  fogged frontier plots. Conducts `AirBomb` missions against city defenses and strategic
  tile improvements, executes `AirStrike` missions against clustered enemy defenders,
  and maintains Combat Air Patrol (`UnitActivity.Intercept`) to intercept incoming enemy
  airstrikes.
- **Religion (`ReligionPlanner`, contributed by the Religion mod)**: Adopts the state
  religion worth the most, dispatches missionaries to unconverted domestic cities and
  then nearby friendly foreign ones, and sends inquisitors (asked for through the mod's
  production wishes) to purge minority religions from unstable cities under state church
  civics.
- **Great people (`GreatPersonPlanner`, contributed by the GreatPeople mod)**:
  Dynamically scores Great Person actions: evaluates empire-wide value of Golden Ages
  (scaled by population and revolution instability) versus immediate technology bulbing,
  special building construction, or trade missions. It asks each own city only for its
  city actions, each soldier's tile only for leading, and its own tile for the rest,
  from the same pieces as `GreatPersonActions.Available`. A trade mission weighs a route
  to every foreign city, and scores at most 6,600, so trade missions are weighed only
  when no choice scoring above that could be taken; a choice that could not be taken
  changed nothing, so the order is the one the whole list sorts to.
- **Corporations (`CorporationPlanner`, contributed by the Corporations mod)**: Spreads
  founded corporations and guilds to the empire's own cities while income allows.
  Founding goes through the city planner: the mod's `HeadquartersValuer` rates a
  buildable headquarters or Master Guild by a founding bonus plus the corporation's net
  worth. Worth counts a branch's yields, commerce and maintenance, and (`Extras`) its
  happiness and health at the civic planner's weights (8 and 6), its military production
  percent as production of a ten-production city, and its produced resource's happiness
  and health; spreads are only paid when the treasury covers the city's real
  `SpreadCost`, and an obsolete corporation is not spread. `CorporationCivicValuer`
  weighs a ban by the same terms.
- **Espionage (`EspionagePlanner`, contributed by the Espionage mod)**: Points the
  espionage weights at an enemy, else the nearest known rival, walks spies to its cities
  and runs the best affordable mission; `SpyWishes` asks cities for spies.
- **Stability (`StabilityPlanner`, contributed by the Revolution mod)**: Every third
  turn suppresses unrest at the warning tier or worse, with a free garrison when one
  qualifies, otherwise with gold.

Decisions use integer scores and ordinal content-id ties. War checks use only
`Simulation.Rng`. Planners apply ordinary commands through `Simulation.TryApply` during
`Decide`, then return an empty command sequence. This explicit sequential policy lets
later decisions see founding, movement and production changes in the same turn. Calling
`Decide` therefore takes the AI turn; it is not a read-only preview.

The AI has no hidden per-game caches. Immutable content indexes can be shared between
games. The war planner applies the base game's `relations:declare_war` and
`relations:make_peace` commands and reads war-start turns from the saved relations
component, so it follows the same validation as any other caller.

World exposes `IWorkerBuildService.Preview` for remote build legality, resulting yields
and required work. Plot modifier queries accept a proposed plot, so civic and trait
improvement effects enter the preview without state mutation. Military path queries
reuse modifier ledgers within one search. Their integer heuristic accounts for
fractional routes. Neither query cache survives a command or enters saves.

### Parallel candidate scoring and intra-planner concurrency

Candidate evaluation within single-player planners parallelizes read-only scoring using
`ParallelScoring.Select` across candidate thresholds:

- `SitePlanner`: candidate city founding plots and full-map tile valuations.
- `CityPlanner`: city view snapshots and building production candidate options.
- `ResearchPlanner`: candidate research technologies.
- `WorkerPlanner`: candidate tile improvement jobs for each worker.
- `MilitaryPlanner`: pathfinding for defensive reinforcements.
- `AttackPlanner`: reachability of candidate assault and staging hexes.

Evaluation callbacks must not issue commands, mutate simulation state, or draw from
`Simulation.Rng`; the valuers they ask (see Valuers) follow the same rules. Results
populate preallocated arrays matching input indices, preserving identical candidate
evaluation results regardless of thread scheduling. Candidates are sorted
deterministically using descending integer scores with ordinal/entity ID tie-breaking
(e.g. `StringComparer.Ordinal` on content IDs, or ascending `Tile.Value` / `Unit.Id`).

To prevent thread-pool oversubscription when multiple players plan concurrently,
`ParallelScoring.Select` checks `Simulation.IsParallelAiTurn`. When true (during
multi-player speculative waves), intra-planner candidate loops execute serially.
Candidate parallelism is reserved for single-player turns.

### Read-only city query optimizations

City and worker planning perform intensive read-only queries against empire state.
Several query paths avoid redundant traversal:

- `CityReadScope`: a `[ThreadStatic]` per-thread memoization scope keyed by simulation
  instance caches building activity, power status, and modifier grants during read-only
  city calculations (such as citizen specialist and tile assignments in
  `CitizenPlanner`). It provides zero-overhead memoization without mutating game state
  or leaking across threads.
- Read epochs (`Simulation.OpenReadEpoch`, `Simulation.ReadEpoch`): a kernel seam with
  no rules knowledge. The caller that opens one promises not to write the game state
  until it disposes the handle; drawing from the RNG stream is allowed, since rules
  derive nothing from it. The kernel ends the open epoch before every write it makes:
  each `TryApply` (before validation), each `AdvanceTurn`, each wholesale state
  replacement (`CompleteTurnWork`, a speculative commit's restore), and when an AI
  player's `Decide` returns. No epoch opens inside a command. Epoch values are never
  reused. A planning `AiContext` (`AiContext.ForTurn`) holds one epoch per segment and
  renews it after each command it issues, so `CityReadScope` keeps one scope per thread
  per epoch and an AI segment resolves each city's buildings, power and grants once
  instead of once per query. `ReadEpochMemo<TKey, TValue>` is the kernel's table for
  such answers: one per thread, emptied when the thread asks under another simulation or
  epoch, and bypassed outside an epoch. `ModifierSink.Collect` keeps the sums of the
  open epoch in one by `ModifierContext` (value equality, entities by reference) and
  hands out copies, which callers may add to; modifier sources only read the state, so
  the same context sums the same. `ResourceNetwork.ConnectedCounts` keeps each (player,
  city) flood's counts in one, which every city view and every exporter's city group
  asks again. Diplomacy keeps each player's city group layout (the groups, the capital's
  last, and their members' counts), which every resource query of a city whose owner
  exports a wanted resource asks, so the groups are flooded once per epoch or span
  instead of once per query. Military keeps `CombatCalculator.TotalCityDefense` per
  (city, buildings ignored) and `MilitaryData.Buildings` (a city's working buildings, in
  ordinal order) per city in one each, because every combat preview against a unit in a
  city asks both. `Simulation.VerifyReadEpochs` hashes the state at an epoch's start and
  end and throws on a difference, and also throws when a rejected command changed the
  state or the RNG; `hash-trace --verify-read-epochs` turns it on for a whole game.
- Read spans (`Simulation.OpenReadSpan`): the same promise for one bracketed query on
  one thread. While a span is open, `ReadEpoch` reports it on the thread that opened it
  only, so the epoch memos above serve that query; other threads see nothing. A span
  opens only when neither an epoch nor a span is open, may open inside a command because
  its opener disposes it before returning, and is ended by every kernel write like an
  epoch. The outermost `CityReadScope` query opens one, and so do
  `ICityProductionService.Calculate` and `IPlayerEconomyService.Calculate`, so a turn
  system's or a command's city calculation gathers each modifier sum and connected
  resource count once. Read-only passes over many cities open one span around the whole
  pass: global warming weighing every city's environmental unhealth (which itself runs
  in one `CityReadScope`), and an AI planning command's evaluation in `Validate`.
  Verification hashes spans like epochs (about 100 s per turn at turn 451, so verify
  short runs).
- Kept modifier contributions: across writes, inside kernel work, each modifier source's
  lines are kept until a write it may read, from writers' and readers' state domain
  declarations (Modifiers and ledgers, "Kept contributions, state domains and write
  windows").
- Resource network symmetry: an edge between two plots answers the same from either
  side. Route and water modes, city nodes, access and blockades are properties of a
  single plot. The river test reads the shared edge from the plot it floods from and the
  corner edges from both, and `GameState.SetRiver` mirrors every bit onto the neighbour.
  `RiverGenerationTests` checks the mirroring on every generator. Reachability is
  therefore an equivalence for one player and one query, so one flood could serve every
  city it reaches.
- Lazy `ResourceNetwork.Modes`: route and transport mode checks are resolved lazily per
  query on first access rather than traversed upfront.
- `INavalBlockadeService.BlockadedTiles`: computes and caches the complete set of
  blockaded water tiles once per query instead of repeating hex-distance checks per
  candidate plot.

### State cloning and simulation forking

To support concurrent turn planning without full-save canonical JSON serialization
overhead:

- `GameState.Clone()`: performs an in-memory deep copy of the simulation state.
  `Plot.Clone()` copies plot attributes, culture arrays, team visibility masks, and
  shallow-copies immutable `RevealedPlotSnapshot` records while sharing the immutable
  `HexGrid`. Player, unit, team, and city records are cloned directly into pre-allocated
  collections and reindexed.
- `ExtensionState.Clone()`: clones attached extension component instances using UTF-8
  JSON round-trips (`JsonSerializer.SerializeToUtf8Bytes` and
  `JsonSerializer.Deserialize`) with `CanonicalJson.Options`, copying only entities that
  define non-empty extension dictionaries.
- `Simulation.ForkSpeculative()`: creates an isolated speculative `Simulation` with a
  cloned `GameState`, restored `DeterministicRng` matching the source RNG state, and
  top-level command recording enabled.

### Wave-based speculative parallel turns (`AiTurnSpeculator`)

`Simulation.RunAi()` delegates turn execution to `AiTurnSpeculator.Run(this)`. Waves are
opt-in: `Simulation.AiWaveLimit` caps a wave's width and defaults to 1, which runs every
AI player in turn on the authoritative simulation, each planner scoring its candidates
in parallel (`ParallelScoring`). The width is a per-process setting, not state: it is
not saved, not hashed and not synchronised, so each peer of a networked game may choose
its own. The game client offers it as the experimental "Parallel AI planning" preference
(`ClientPreferences`, `user://preferences.json`, shown on the setup screen under "This
computer", off by default). `GameSession` and `MultiplayerGame.Create` apply it to every
simulation they run, including a loaded save, and `Simulation.AiWaveLimitFor` maps it to
a width: a quarter of the processors, from two to four. `hash-trace --waves N|max` (so
`mise run ai:play -- --waves N`) sets it in the tools. Wider waves were slower on every
game measured in Pass 15 of `docs/OPTIMIZE.md`, from a 2-player 100-turn game to a
14-player turn-552 save: most later plans conflicted and were discarded, and forks score
serially. A wave equals sequential play by specification, so the width changes wall time
only. `mise run check:sync` keeps one run at unlimited width (`hash-trace --waves max`)
to hold the speculator to that. When waves are enabled:

- **Speculative waves**: uncommitted AI players are partitioned into waves. Players on
  the same team or at war with earlier players in the wave are excluded from the same
  wave to avoid direct interactions. Within each wave, the first remaining player
  ($p_0$) executes directly against the authoritative `Simulation`, while following
  independent players ($p_1, \\dots, p\_{m-1}$) plan concurrently on isolated
  speculative forks of the wave-start state.
- **Deterministic commit order**: plans commit strictly in ascending `Player.Id` order.
  Each committed plan replays its recorded `GameCommand` sequence against the
  authoritative simulation via `TryApply`, verifying that pre-command and post-command
  RNG states match the fork execution and that per-player state digests remain
  identical.
- **Conflict detection**:
  - *Active mutation footprint proximity*: a cumulative active mutation footprint tracks
    tiles where earlier players moved units (including intermediate path steps),
    founded, captured, or razed cities, or modified plot ownership, improvements,
    routes, or features. Stationary units (such as fortified garrisons) and unchanged
    border plots are excluded from the footprint unless their unit state (health,
    experience, promotions, activity) mutates. A spatial conflict occurs if any tile in
    a candidate plan's active footprint is within 5 hexes (`ActiveFootprintRadius = 5`)
    of an earlier player's cumulative active footprint.
  - *Global entity-aggregate conflicts*: a conflict occurs if an earlier player altered
    entity counters (`NextCityId`, `NextUnitId`), entity membership or ownership, unit
    health/experience/promotions/type, city buildings/population/extensions, or power
    inputs. This prevents stale reads for global evaluations (such as `WarPlanner`
    military power calculations or world wonder constraints).
  - *RNG and diplomacy conflicts*: a conflict occurs if an earlier player drew from
    `Simulation.Rng` and the candidate plan also used RNG, or if team relations
    (`Team.Wars`) or global extension components changed.
- **Wave relaunch on conflict**: if a speculative plan encounters any spatial,
  aggregate, RNG, or diplomatic conflict, or if command replay diverges, the
  authoritative simulation restores from a pre-commit checkpoint, re-applies already
  verified plans, and immediately relaunches a new speculative wave for the remaining
  uncommitted players against the updated authoritative state.

### Serial work reduction and calculation reuse

To minimize serial latency during AI player turns and the surrounding simulation, work
is reduced across eight optimization areas:

- **Calculation reuse within planning segments (`AiContext.Segment`)**: Planners
  evaluate decisions in a fixed sequence within an unchanged planning segment. A context
  segment caches role counts, queued production counts, city view snapshots, production
  eligibility dictionaries, nearest-city queries, and campaign targets geography.
  Repeated queries within the segment reuse memoized results instead of repeating linear
  entity scans or service queries.
- **Path query reuse and local search structures (`AiContext.FindPath`)**: Exact
  pathfinding queries (keyed by unit ID, destination tile, and attack mode) are cached
  within the segment. Garrison selection carries its reachability path directly into the
  resulting movement command, eliminating duplicate searches. Within A\*
  (`PathfindingService`), each search borrows its thread's `PathSearch`: map-sized cost,
  parent and stamp arrays, the open queue, and the movement query's plot facts
  (`PlotFactTable`). An entry counts only when its stamp is the current search's, so
  nothing is cleared or allocated between searches; a search opened inside another on
  the same thread gets its own set. One `MovementService.MovementQuery` serves a whole
  search (and `ValidatePath` a whole path): it keeps each plot's entry error,
  zone-of-control facts and regular step cost, so a plot reached from six neighbours is
  judged once; `CanStep` is the search's only movement call. The plot checks skip empty
  plots without enumerating their units (`GameState.HasUnitsAt`). An exhausted
  non-attack search can hand back the tiles it reached (`IPathfindingService.FindPath`
  with an `out` reach); the segment keeps that set per unit and answers a later
  non-attack query for a goal outside it with no path, without searching. Attack
  searches never record a reach, since an attack may end on a tile a move cannot enter.
- **First reachable tile in order (`AttackPlanner.FirstReachable`)**: Campaign staging
  and target tiles are tried in their ranked order, and the first tile every unit of the
  force reaches wins, instead of searching every tile and then picking the first.
  `ParallelScoring.All` tests a force's units in parallel and stops at the first
  failure; it runs sequentially inside a parallel AI turn. After a successful
  `ReviewCampaignGoalsCommand`, `CampaignTargets.Reviewed` takes the dependency digest
  the review stored for the first theater instead of computing it again: the review
  writes only the private `ai:intent` domain, which the digest does not read. Sealift
  asks only whether a theater has a target (`CampaignTargets.HasPrimaryTarget`): the
  held goal's city and a fresh choice are looked up first, and the dependencies (a whole
  player economy) are digested only when exactly one of them exists.
- **Candidate pruning and allocation reduction**: Cheap legality and budget checks
  precede expensive evaluations. In `CityPlanner`, unaffordable wonder candidates are
  rejected before evaluating production eligibility or building values. In
  `WorkerPlanner`, tile candidates skip improvement previews if the tile already has an
  identical improvement, obsolete build, or equal/better route. In `AiOptions.Best`, the
  top legal choice is selected directly via score comparisons and ordinal content-ID
  ties without allocating a sorted ranking buffer. Garrison selection sorts city
  priority once for both defensive passes and materializes only requested defenders
  before commands.
- **Kept sight (`SightLedger`, `VisibilityService.Recompute`)**: each simulation keeps
  its sight between recomputes: the distinct observers (team, tile, radius, air or
  ground) among units, cities and reconnaissance, the plots each sees, and for every
  team and plot how many observers see it. A recompute lists the observers in the state,
  withdraws those that are gone, tests line of sight only from new ones and from those
  within reach of a plot whose terrain, relief or feature changed or whose team's water
  sight changed, and updates only plots whose count crossed zero. A move is thus two
  observers, not every unit and city. See-from and see-through levels are kept per plot
  (`SightLevels`) until the plot changes.
  - The ledger trusts nothing it did not see: before use it compares every plot's
    visible teams and the team ids with what it last left, and starts over from the
    state on any difference (a host edit, a load, a fork, a new team). A plot some team
    sees but has not revealed is revealed again, as a recompute from scratch would.
  - Plot memories of plots a team saw before are captured again only when a `StateWatch`
    over what memories record (plot fields, cities, eras, techs) says something may have
    been written since the last recompute; plain moves, citizen, queue and treasury
    changes leave them alone.
  - Under `Simulation.VerifyWrites` every recompute is compared with sight computed from
    the state itself, and every memory left alone with a fresh capture.
  - A unit's sight change sums only the promotions that change sight.
- **Kept contact scan (`ContactScan`)**: a full scan meets every unmet pair sharing a
  tile, so while no pair becomes newly unmet, a scan visits only tiles where a unit
  arrived or a plot's owner team changed (and their neighbours) and tiles a team newly
  sees, in the same order. Under `VerifyWrites` a full dry scan follows and must find
  nothing left to meet.
- **Spatial threat indexing and settlement geography**: In `AiContext`, repeated
  whole-map enemy scans are replaced by a spatial threat grid (`ThreatStrength`). Enemy
  combat units populate tile-strength buckets once per segment that queries threats, and
  threat queries sum values within a radius over the grid. In
  `SitePlanner.BuildGeography`, city exclusion masks and a nearest-owned-city distance
  field are precomputed, replacing repeated whole-city distance scans during site
  eligibility scoring.
- **Strategic goal retention**: Unchanged civic and primary land campaign evaluations
  are retained rather than re-scored every turn.
- **Continuing civilian missions**: Valid settler and worker destinations are retained
  across turns, bypassing destination enumeration, scoring, and candidate ranking.
- **Sorting and allocation reduction**: Nearest-city queries use distance/ID tuple
  minima, eliminating ordered-iterator allocations.

### Cache lifetimes and invalidation boundaries

All caching mechanisms adhere to strict lifetime and isolation boundaries:

- **Segment-local caches (`AiContext.Segment`)**: Segment caches are strictly local to a
  single planning pass on a specific simulation instance. Caches are invalidated and
  replaced immediately upon any successful command execution via `AiContext.Issue`, as
  well as on explicit `Refresh`. Synchronous command callbacks (movement, visibility,
  promotions, cargo transport, diplomacy, city capture, and tile ownership) finish
  before the next command or query.
- **Bounded path cache**: To prevent unbounded memory growth, `AiContext.FindPath` caps
  cached routes at $\\min(256, \\max(1, \\text{units}) \\times 8)$ per unchanged
  segment. Subsequent queries fall back deterministically to uncached A\* search.
- **Call-local visibility memoization**: The lazy level arrays, the team capability
  dictionary, the observer table and the seen-before flags in
  `VisibilityService.Recompute` belong entirely to that single invocation. They are
  discarded before `Recompute` returns and are never stored on the service, in state, or
  across threads.
- **Mid-turn entity refresh and stale-cache bug fixes**:
  - *Zero-health enemy filtering*: `AiContext.Enemies` explicitly filters
    `u.Health > 0`. Because `CombatService.Collateral` can leave zero-health units in
    `State.Units`, this repairs stale enemy state and prevents dead units from exerting
    threat or attracting attacks.
  - *Per-command entity refresh*: Discarding and replacing the segment on successful
    `Issue` updates `Cities` and `Units` mid-turn. Planners observe live state following
    captures, civilian captures, and city foundings rather than stale turn-start
    snapshots.

### Persistent strategic goals and civilian missions

Rather than remaining volatile caches, strategic intent and civilian travel missions are
modelled as authoritative game state:

- **Authoritative state component (`AiPlayerState`)**: Registered under
  `ai:player_state`, this component stores active civic goals, primary land campaign
  city targets (or explicit absence) per requested land area, and travelling civilian
  mission records. It stores no entity references, service results, scores, or path
  routes. It is cloned, serialized to JSON, canonically hashed, and restored via
  standard Core extension state contracts. Older saves without the component start with
  empty intent.
- **Speculative wave safety and command replay**: Intent changes are executed through
  replayable `AiPlanningCommand` records (`ReviewCivicGoalCommand`,
  `ReviewCampaignGoalsCommand`, `PrepareWorkerMissionsCommand`,
  `PrepareSettlerMissionsCommand`). During validation—both on speculative forks and
  during authoritative wave commit—the command recomputes detached decision data from
  current state dependencies and verifies that the canonical `ExpectedIntent` digest
  matches the command's recorded digest. If authoritative dependencies changed (e.g.
  from an earlier player's actions in the wave), validation fails with
  `AI intent changed`, preventing any state write and triggering a speculative wave
  relaunch.
- **Periodic strategic review and immediate invalidation**: Civic and primary land
  campaign goals have a maximum lifetime of 3 turns, staggered by player ID
  (`turn + 3 - (turn + playerId) % 3`) to distribute re-evaluation across turns without
  consuming RNG. Immediate invalidation occurs upon relevant state transitions:
  - War declaration or peace treaty.
  - City loss, acquisition, capture, or destruction.
  - Destruction or acquisition of a targeted campaign city.
  - Technology acquisition.
  - Economic emergencies: treasury falling below reserve, unpaid unit gold, economic
    strike, or negative net income.
  - For civics, anarchy and revolution cooldown are captured as Boolean thresholds
    (`> 0`) in the dependency digest, preventing countdown turns from prematurely
    invalidating stable goals.
- **Civilian mission persistence and live safety checks**:
  - Settler and worker missions store unit ID, unit type, mission kind, target tile,
    optional build ID, creation turn, and a fixed 12-turn expiry. Valid continuation
    does not extend the 12-turn deadline.
  - Both origin and destination tiles are checked for hostile threat (radius 3 for
    settlers, 2 for workers). Any detected threat immediately overrides the mission and
    triggers a retreat step toward a friendly city. Settler destinations must be safe,
    replacing the former wait-for-escort policy.
  - Workers recheck build permissions, technology, obsolescence, budget, domain, and
    reachability each turn. Settlers recheck spacing, founding terrain, ownership,
    domain, and reachability. Paths are recomputed through live movement validation;
    routes are never persisted.
  - Multi-batch worker fallback recovery: `WorkerPlanner.ChooseJob` evaluates candidate
    tiles in ordered batches of 8. If all candidates in the top batch are path-blocked,
    subsequent batches are evaluated until reachable work is found or candidates are
    exhausted, preventing workers from idling or retreating when reachable jobs exist.
  - Mission cleanup immediately clears records for dead, captured, zero-health,
    transported, or role-changed units, as well as completed builds or city foundings.

### Policy changes, transparent optimizations, and bug fixes

To maintain clear behavioral accounting, changes are separated into three distinct
categories:

- **Transparent optimizations**: Calculation reuse in `AiContext.Segment`, exact path
  query caching, local A\* table consolidation, early wonder-budget pruning, worker
  build checks before preview, `AiOptions.Best` selection, once-per-recompute visibility
  level memoization, spatial threat bucketing, and settlement geography masks. These
  preserve exact score arithmetic, candidate rankings, ties, RNG consumption, and state
  hashes.
- **Stale-cache bug fixes**: Filtering zero-health units in `AiContext.Enemies` and
  refreshing `Cities`/`Units` after successful commands. These correct stale-state
  anomalies in collateral damage, capture, and founding turns.
- **Deliberate policy changes**: Strategic inertia (up to 3-turn retention of civic and
  land campaign goals), civilian mission persistence (12-turn fixed missions bypassing
  destination search), safe settler destination requirements (retreating instead of
  waiting for escort), and multi-batch worker candidate search (evaluating batches of 8
  to find reachable jobs when the top 8 are blocked).

### Search compatibility, unmeasured gains, and architecture limits

- **Deferred shared searches and unsuccessful candidates**: Broader path sharing (such
  as reverse Dijkstra distance fields or multi-unit shared routes) was evaluated and
  deferred. Movement costs in the simulation are directional (elevation slope, river
  crossings, bridge technology), depend on unit-specific capabilities (domain,
  double-move promotions, impassable terrain filters, transport capacity), and are
  restricted by dynamic diplomatic borders (open borders, wars, zone of control).
  Furthermore, sharing searches across units or multiple goals alters goal-directed A\*
  tie-breaking and equal-cost parent selection. Priority queue and buffer pooling were
  also deferred pending demonstrable allocation benefit.
- **Unmeasured runtime gains**: All performance gains are documented as removed
  redundant work (scans, sorts, queries, allocations, and re-evaluations). Elapsed
  execution time, memory allocations, and speedup ratios remain unmeasured; no
  percentage speedup is claimed.
- **Operational trade-offs and limits**:
  - *Threat grid allocation*: In `AiContext.ThreatStrength`, allocating an
    `int[Grid.Count]` array per segment that queries threats introduces allocation and
    initialization overhead on large maps with many commands, representing an unmeasured
    trade-off against eliminated linear scans.
  - *Worker fallback search*: Evaluating candidate improvement tiles in batches of 8
    until reachable work is found, combined with full mission re-evaluation upon
    invalidation (`PrepareWorkerMissionsCommand`), adds search work on turns where top
    candidate tiles are blocked.
  - *Speculative replay validation*: Recomputing detached decision data and verifying
    `ExpectedIntent` digests during command validation adds CPU verification overhead
    during speculative wave commits.
  - *Explorer requirement index*: `CityPlanner.NeedsExplorer` indexes `ctx.Cities[0]`;
    safe because production planning runs after puppet annexation, but any future
    command that removes all cities inside the city loop must guard against empty
    `Cities`.
  - *Settler destination spacing*: `SitePlanner.LegalDestination` checks distance
    against cities directly rather than sharing the `BuildGeography` exclusion mask.
  - *Campaign goal scope*: `ReviewCampaignGoalsCommand` persists goals only for land
    area IDs requested by active free-soldier theaters in `AttackPlanner`; areas without
    free soldiers drop saved goals.

### Do computer players found corporations and guilds?

`mise run ai:corporations -- [--seed N] [--players N] [--turns N] [--era ID] [--game-option ID=BOOL] [--load SAVE [--force]] [--save PATH]`
plays an all-AI game (or continues a save) and reports each founding with its turn and
founder, then for every AI player the civics that ban corporations and, for each
founding building whose technology the player knows, in how many of its cities
production can build it, why it cannot in the others, and in how many it is queued.
`--force` loads a save made by other content.

Findings with both modes (5 players, small world, seeds 1 to 4, industrial and modern
starts, 150 turns, then seeds 1 industrial and 2 modern continued 100 turns; no AI knows
a corporation or guild technology at turn 1). "Before" is the tree without the realistic
mode, guild simplification and prospect valuation; "players" counts AI players with
cities, minors included:

| Run                 | Founded in 8 games, before                  | Founded in 8 games, after                                                                                  | Banning all corporations at turn 151, before / after |
| ------------------- | ------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Realistic (default) | 5 corporations, no guild (turns 142 to 150) | 80: 66 guilds, 14 corporations (first at turns 60 to 84), 13 to 30 branches (headquarters included) a game | 3 of 71 / 1 of 71                                    |
| Manual              | 4 corporations, no guild (turns 139 to 150) | 7: 4 guilds, 3 corporations (turns 106 to 149)                                                             | 4 of 71 / 0 of 64                                    |

At turn 251 the realistic continuations hold 21 (7 guilds, 14 corporations; 46 branches)
and 18 corporations (the guilds are obsolete there; 51 branches), against 2 and 0
before; 1 of 8 and 5 of 9 players ban all corporations, against 5 of 11 and 7 of 9. The
manual continuations found 5 and 6 corporations (before 1 and 0), with 2 of 11 and 4 of
11 players banning, against 6 of 11 and 9 of 10.

- In the realistic mode guilds appear about ten turns after the first AI learns their
  technology (Masons and Carpenters around turn 61), corporations as their technologies
  come. Spread is slow, as the source's: a game holds one to three branches per founded
  corporation after 150 turns, two to three after 250.
- In the manual mode guilds need no Guild Hall any more, and the AIs built four Master
  Guilds in eight games; the wonder gate (population 4 and production x 40 at least the
  cost) and the trade buildings still keep founding late.
- A ban now costs the corporations a player could still found or receive
  (`CorporationCivicValuer`, half a branch's worth per city that could hold one), so the
  drift to Hive, Planned and Marxist civics is weaker: no 150-turn game lost its
  corporations to it, but in the modern continuation 5 of 9 players still ban by turn
  251, where those civics are worth more to them.
- The saved late games (`ai450.json`, turn 451, and `p14/t550.json`, turn 552) predate
  this work and show nothing founded.

## Relations

Contact, war and peace between teams, and what players remember of each other, are the
base game's: the Relations module (`relations`, `src/Ariel.Rules/Relations`) owns them,
because every other module reads them and none of them is their natural owner. What
players negotiate on top of that (agreements, attitudes and deals) is the Diplomacy
module's (see Modular feature services), which Relations asks. Its contracts are in
`Contracts/RelationContracts.cs`; `GameRules.Relations` is `IRelationsService`.

- Contact. `HasMet`, `EstablishContact` and `DiscoverContacts` (current sight, not
  revealed history: a team meets the teams whose units or borders it sees or touches).
  Barbarians meet no one. Contact is discovered when a unit is created, a city is
  founded, a turn starts, sight is renewed (`MilitaryData.Sight`), and by the
  `relations:turn` system at `TurnPhase.Visibility + 1`, after team sight and before the
  end-of-turn hooks, so a mod's own end-of-turn bookkeeping already sees this turn's
  contacts. First contact creates the pair's `TeamRelation` in `RelationsState` and
  publishes `TeamsMet`; it widens the open write window first, since a move declares
  only units and sight. `DiscoverContacts` scans in tile order and offers each occupant
  to each observer in ascending team order. It considers only teams that take part in
  the scan (owning a unit or a plot, or seeing a plot) and have yet to meet another such
  team they could meet. With no such team, it returns at once.
- War and peace. `DeclareWarCommand` (`relations:declare_war`) and `MakePeaceCommand`
  (`relations:make_peace`) are the only way a war starts or ends; the client and the AI
  both issue them, and nothing else calls `GameState.SetWar` during play. A war needs
  contact and no peace treaty younger than `RelationRules.PeaceCooldownTurns` (10);
  peace needs a war at least `MinimumWarTurns` (12) old. `TeamRelation` keeps the
  contact turn, the start of the current war or peace, the last treaty and each side's
  offensive wars. A declaration reads the defender's friends first, then asks the
  Diplomacy module which teams it calls to arms (`IDiplomacyService.CallToArms`, which
  also settles the agreements it breaks), starts the war, records the memories, and
  starts each obliged ally's war (not offensive, no memories). Every war publishes
  `WarDeclared` and every treaty `PeaceSigned`.
- Border passage. `MayEnter(team, owner)` is true for a team's own territory and, at
  peace, with an Open Borders agreement (`IDiplomacyService.HasOpenBorders`). Movement,
  research diffusion and the Trade mod's foreign routes ask it; foreign territory is
  closed at peace until the teams sign one.
- Dispositions. `DispositionToward(from, toward)` is how a player regards another
  (`Disposition`: Furious to Friendly): the tier of the Diplomacy module's attitude. The
  war planner and the friends a war declaration offends read it. `Allied` asks the
  Diplomacy module for a defensive pact: the war planner never attacks an ally.
- Exchanges. The Diplomacy module (`GameRules.Diplomacy`) answers what running deals
  between players add: the copies of a resource a city can use (`ResourceAccess`,
  `BuildingEffects`; trade questions use `ResourceAccess.TradeCounts`, which leaves out
  copies a city supplies itself) and the gold per turn the economy books as
  `economy:deal_income` and `economy:deal_expenses`. Without a deal a city uses its
  connected copies and no gold changes hands.

### Memory

The memory ledger records that one player remembers an act by another, as a count per
kind, in `RelationsState.Memories`. `IRelationsService.Remember(from, toward, kind)`
records one; `Memories(from, toward)` reads them. Teammates and barbarians remember
nothing of each other. A kind is content, `MemoryKindDef`:

- `Decay`: each turn every remembered kind loses one count with a chance of one in this
  many turns, scaled by the game speed's pace, unless the remembering leader's
  `LeaderDef.MemoryDecays` names its own. Memories fade in `relations:turn`, once a turn
  and never on turn 0, rolled in player order and then in ordinal order of the kind's
  leader-table name.
- `Limit`: most counts one player keeps of the kind about another (0 is none).
- `AttitudePercent`: attitude per count for a leader whose
  `LeaderDef.MemoryAttitudePercents` does not name the kind.
- `Key`: the name leader tables use, by default the id without its namespace
  (`relations:declared_war` is `declared_war`).

Each owner registers the kinds it records, from a `data/memory-kind.json` array loaded
with `MemoryKinds.Load`, which checks them: Relations registers `declared_war` (by every
member of the defending team), `declared_war_on_friend` (by third parties at least
Pleased with a defender who have met the aggressor), `razed_city` (by the player it was
captured from); Religion registers `inquisition` and `razed_holy_city` (by followers of
the razed holy city's religion, from its own `CityRazed` handler); Espionage
`spy_caught` (by the owner of the city where a spy was caught); the Diplomacy module
`traded_tech_to_us`, `give_help` (limit 3) and `stopped_trading`. A mod adds a kind the
same way and records it with `sim.Rules().Relations.Remember`; it needs no reference to
the Diplomacy module. `tests/TestMods/MemoryKind` is a complete example. Whoever forms
an opinion reads the ledger: the Diplomacy module turns each count into attitude by the
leader's weight for the kind or else the kind's own.

## Requirements

`Requirement` supports `All`, `Any`, `Not` and `Leaf(Kind, Id, Count?, Param?)`. A bare
string denotes a `tech` leaf. Multiple composite clauses in one object form an `All`
expression.

```json
{
  "all": ["research:bronze_working"],
  "any": [
    { "kind": "bonus", "id": "world:copper", "count": 1 },
    { "kind": "bonus", "id": "world:iron", "count": 1 }
  ],
  "not": { "kind": "civic", "id": "government:pacifism" }
}
```

Each owning mod registers one `IRequirementEvaluator` per leaf kind. Loading rejects
unknown kinds and duplicate evaluators, including requirements nested in custom
definitions. `RequirementContext` supplies the simulation, player and optional city,
plot or unit. Evaluation returns success and failure explanations. Successful
alternatives discard failed branches. Empty `All` succeeds. Empty `Any` fails.
Evaluators must not change state. An evaluator answers a leaf two ways: `Evaluate`
returns null or the failure's explanation, and `Passes` returns whether the leaf holds,
true exactly when `Evaluate` returns null, without building the explanation. The bare
checks (`RequirementService.Passes`, `PassesKind` and `Refuses`), which the AI asks of
every candidate it weighs, ask `Passes`; the explained ones (`Evaluate`, `EvaluateKind`)
ask `Evaluate`. `Passes` defaults to asking `Evaluate`, so an evaluator whose
explanation costs anything (a content name looked up, a string built) overrides it with
the bare test. An evaluator that also implements `IDescribedRequirementEvaluator` says
what a leaf asks for from content alone, as a phrase completing "Requires ...", which
its parameter may choose: the corporation leaf reads "a branch of Cereal Mills" or, with
parameter 2, the corporation's seat ("the headquarters of Cereal Mills", "the Masons
Master Guild"). A failed leaf is then explained as "Requires" and that phrase, and the
pedia lists the phrase among the prerequisites; other kinds keep the generic "Required
kind: id" reason.

## Modifiers and ledgers

`IModifierSource.Contribute(ModifierContext, ModifierSink)` contributes to a plot, city,
player, team or unit calculation. The calculating mod calls `ModifierSink.Collect`, then
applies its own formula.

`YieldVector` holds food, production and commerce. `CommerceVector` holds an amount per
commerce type (see Commerce types below). Sources contribute flat vectors, percent
vectors and namespaced integer effects such as `military:combat_percent`. Percentages
add before integer multiplication and division. Division truncates toward zero.

### Commerce types

Commerce types are a registered set, not a fixed four. A content row whose type
implements `ICommerceType` (the economy's `CommerceDef`) is a commerce type; any mod
registers its own in its namespace. The foundation registers gold, research and culture
(`data/commerce.json`); the Espionage mod registers espionage
(`espionage:commerce_espionage`). Each type has a short `Key` (`gold`), unique among the
loaded types and separate from its id, so a row can move to another mod without changing
a vector, a ledger key or the saved state, and an `Order`, the order the slider, the
city screen and the ledgers list the types in. When references are validated,
`ContentDb.Commerce` indexes the loaded types in that order (`CommerceTypes`); each
type's position is its slot.

`CommerceVector` is a fixed-capacity value (at most eight types, an inline array of
longs, never allocating) that carries its own keys as an interned `CommerceLayout`.
Vectors with one layout combine slot by slot; vectors of two layouts combine through a
merge each layout keeps per pair, and a key a vector does not carry reads as zero, so
`{gold: 5}` equals `{gold: 5, research: 0}`. Carrying its keys lets a vector read and
write JSON without the database: content sidecars, saves, state clones, hashes and
commands all use the static serializer options. A vector writes every key it carries,
zeros included, named as the original four properties were (`Gold`, or `gold` under a
camel case policy), so state that starts from `CommerceTypes.Zero` keeps the saved shape
and the state hash of the four-slot struct. Loading rejects a vector in content that
names a type no loaded mod registers, or a type from a mod its definition's mod does not
reference; the typed modifier keys are `commerce.flat.<key>` and
`commerce.percent.<key>` for every loaded type.

`CommerceDef` carries what was positional: `InitialPercent` (the initial percents sum to
100), `TakesRemainder` (exactly one type, gold, gets the unallocated hundredths of the
slider split and every deficit cut), `FloorAtZero` (research and culture never go below
zero in a city), `DeficitCut` (the order settlement cuts a type's rate into the
remainder type when the treasury runs short; null never cuts) and `AiPoints` (the
computer player's points for one unit). The economy reads them through
`GameRules.Commerce`, a `CommerceRoster` built and checked when content freezes, and
loops over the types: the city split, the per-type ledgers
(`economy:<key>_split_hundredths`, `cities:direct_<key>_hundredths`,
`cities:specialist_<key>_hundredths:all`, ...), rate validation with its
`economy:max_rate:<key>` maximum, and settlement. Modules read the foundation's types by
role through `FoundationCommerce` (`vector.Gold`, `vector.Research`, ...): gold pays the
treasury, research feeds Research and culture feeds city culture; the Espionage mod
reads its own type through `EspionageCommerce` (`vector.Espionage`). The slider command
and the player state carry the open vector; `SetRates` stores it over
`CommerceTypes.Zero`, so the state names every loaded type even when a command leaves
one out. The client draws one rate box per type except the remainder type and one city
stat row per type besides gold and research. The AI economy planner funds only gold,
research and culture and values flat commerce of every type by its points.

The sink produces a `Ledger` with ordered `(Source, Key, Amount)` lines and totals by
key. Typed keys separate flat and percent units. Each calculating mod owns effect-key
meanings, final formulas and rounding boundaries. Test-ruleset civilization and civic
bonuses are modifier sources, not special cases in the turn systems.

Content can carry modifiers as data. A `ModifierEffect` is
`{scope, key, target, amount}`; `ModifierSink.Apply` routes the typed vector keys (the
six yield keys and two per loaded commerce type: `yield.flat.food`,
`commerce.percent.research`, ...) to the typed vectors and every other key to a ledger
line, keyed `key:target` when the effect has a target. A non-typed key must be declared
by a `ModifierKeyDef` from the module that reads it (`data/modifier-key.json`). The
declaration gives the unit (`flat`, `percent`, `flag`, `hundredths`), whether the key
needs a target, and the label the client shows, in which `{target}` stands for the
target's name. Reference validation rejects an undeclared key, a target on an untargeted
key or a typed key, a missing target on a targeted key, and a key whose provider the
content's mod does not reference. Effects are part of their definition, so they are in
the content hash. A key nobody reads is legal and inert; the computer player values only
the keys it knows (Computer players).

### Kept contributions, state domains and write windows

Every turn system and AI planner sums a city's ledger again, and almost always from the
same inputs. Inside kernel work, `ModifierSink.Collect` therefore keeps each source's
lines for each context and uses them again until something that source may read is
written. The kernel knows no module: it tracks named parts of the state, and modules
declare both sides.

- **State domains.** A module registers a domain over fields of the canonical state
  (`IModContext.RegisterStateDomain(name, paths)`, id `module:name`), for example
  `cities:work` over `Cities/*/Worked`, `Cities/*/Specialists` and the city state's
  `ManualWork` and `AvoidGrowth`. A path uses `*` for every array element or object
  property. A field belongs to at most one domain; overlapping registrations are
  rejected. Everything no domain names is the remainder. At most 64 domains, one bit
  each. A domain may also hold the **order of an id-keyed list** (`StateDomain.Orders`):
  which place each element has, but not which elements the list holds nor their fields.
  The kernel registers one, the private `kernel:unit_order` over `Units`, because an
  upgrade removes its unit and adds it again at the end of the list, and no field path
  can name that. Verification strips an order by sorting the list by `Id`, so a reorder
  passes and an added or removed element still fails. No field path may hold an ordered
  list or its elements' ids. It is private because no kept reader depends on the unit
  order: each one that walks the units counts them, sums integers over them, tests
  whether any matches or collects them into a set. A **private** domain
  (`RegisterPrivateStateDomain`) holds fields that no modifier source or kept query
  reads, nor anything either asks: turn systems, commands, their validation, unit
  calculations (which are never kept) and planners may read them, in any module. Every
  reader therefore counts it as unread without naming it. Examples are the AI's saved
  intent (`ai:intent`), research progress (`research:progress`), the government timers
  (`government:timers`), revolution instability (`revolution:instability`) and
  great-people points (`great_people:progress`). One exception is allowed: a source may
  see a private domain through a derived threshold whose writers widen before it changes
  (see "Thresholds that readers see" below), as revolution's source sees the mutiny
  tier.

- **Writers declare what they write.** `GameCommand.WriteDomains` and
  `ITurnSystem.WriteDomains` name the domains a command's `Apply` or a system's `Run`
  writes. Null, the default, means anything.

- **Readers declare what they never read.** `IStateReader.UnreadDomains(ContentDb)`,
  which `IModifierSource` extends, names the domains a source never reads, directly or
  through any rule it calls, in the calculations the kernel keeps (city, player and team
  ones). What a source reads for a unit or plot calculation, such as the unit itself,
  does not count, because those are never kept. Null, the default, declares nothing. A
  source that calls other modules' providers may declare only what every provider
  declares too (`StateDomainRegistry.UnreadByAll`). The seams it calls bound what their
  implementations read: `ICityResourceSupply` and `IFreeBuildingGrants` default to never
  reading `CityStateDomains.NeverReadByBuildings`: the tallies
  (`CityStateDomains.Tallies`: work, queue, growth, culture, plot culture, production,
  conscript anger, hurry anger and the treasury) and what a plain unit move writes
  (`UnitStateDomains.MoveWrites`: units, sight and worker orders).
  `CityStateDomains.UnreadThroughBuildings` intersects a source's own list with those
  providers' lists. An id no loaded module registered declares nothing. That is why the
  Cities module's building effects can name the AI's domain, and the Cities and
  ScriptedWonders sources can name Cities domains, without depending on those modules
  being loaded.

- **Scopes a source contributes to.** `IModifierSource.ContributesTo(scope)`, true by
  default, says whether a source may add anything to a calculation of that scope.
  `ModifierSink.Collect` asks a source only for its scopes, and under verification asks
  a skipped one anyway and throws if it adds a line. Trade, revolution, conscription,
  great people and hurry anger add only to city calculations; promotions and building
  promotions only to unit ones. A reader that collects a nested calculation, as
  Corporations' maintenance collects the owner's player ledger, may declare only what
  every other source of that scope declares:
  `ModifierSources.UnreadThroughCalculation(own, content, scope, self)`. The reader's
  own contribution is left out, since its declaration already covers it. Two sources
  that each collect the other's scope this way would recurse, so neither may. A source
  that reads the rest of its own calculation, as trade routes read the city's trade
  modifiers, sums it with `ModifierSink.Collect(context, except: itself)`: the same kept
  contributions and verification, without asking itself, and never kept by the open
  epoch as the whole calculation. A calculation that builds its own sink around the
  sources, as a plot's yields do, asks them with `ModifierSink.AddSources(context)`:
  only the sources of the context's scope, with the same check of the skipped ones.

- **Plot declarations.** A plot calculation is never collected or kept as contributions,
  so `IStateReader` does not cover it, and a plot path reads less than a city one
  (civics weigh units and city sizes for a city, not for a plot).
  `IPlotStateReader.UnreadForPlots` says what a part of the plot yield calculation never
  reads there: a source that contributes to plots, a finalizer (`IPlotYieldFinalizer`)
  or irrigation (`IWaterService`). World keeps a player's yields of a plot
  (`PlotYieldService.Calculate`) in a kept query whose reader declares
  `WorldStateDomains.NeverReadByPlotYields` (the tallies, units, sight, worker orders
  and reveals) as far as every part declares it (`StateDomainRegistry.UnreadByAll` with
  a declaration selector). A part that declares nothing leaves only the private domains.
  Timers, civics, traits, the golden age finalizer and irrigation declare it; buildings,
  religion and the scripted wonders add nothing to plots and say so through
  `ContributesTo`.

- **Kept queries.** A rule's own derived answer can be kept across writes the same way:
  `KeptQuery<TKey, TValue>` keeps an answer per key with the write stamp it was computed
  at, under a reader's declaration (`IStateReader`), the same windows, kernel spans and
  verification, and `Simulation.KeptAnswers` empties its tables with the modifier cache.
  It suits an answer that is costly, asked from many separate read spans between writes,
  and immutable, since every caller and thread shares the value. Cities keeps whether a
  team's area has clean power, and whether a city powers itself and how cleanly
  (`CityData.IsAreaCleanPower`, `IsPowered`, `IsDirtyPower`). The reader declares what
  building effects declare: those answers follow running buildings, grants and
  resources. The same declaration (`CityData.BuildingsReader`) keeps a city's effective
  and running buildings (`CityData.EffectiveBuildings`, `CityData.Active`), its resource
  set (`BuildingEffects.Available`), vicinity resource answers (`CityRequirements`) and
  single resource counts (`ResourceAccess.Count`). World keeps the resource network's
  flood per player and city (`ResourceNetwork.ConnectedCounts` and `ConnectedTiles`,
  which also answers whether two cities connect) under
  `CityStateDomains.NeverReadByBuildings`, and production eligibility keeps one
  world-wide table of building class owners for wonder and class limits. A collection
  answer passes a content comparer (`KeptAnswerEquality`), since verification compares a
  reused answer with a fresh one. These answers matter most to AI scoring threads: each
  thread's own read scope is cold after every command, while a kept answer is shared by
  every thread and survives the planner's production choices, citizen reassignments and
  plain moves.

- **Watched state.** A rule that keeps derived data in the state itself and brings it up
  to date, rather than an answer per key, asks a `StateWatch` over its reader's
  declaration: `Mark` takes the write stamp when the data is current, and `Unchanged`
  later says whether nothing the reader reads was written since, inside the same kernel
  work, with no open window writing it. Sight uses it to leave plot memories alone
  between plain moves; under `VerifyWrites` it captures them again and throws on any
  difference.

- **Shared worker previews.** A legal build's preview (resulting yields and work) and a
  plot's present yields depend on the player, tile and build, not on the worker, so
  `PrepareWorkerMissionsCommand`'s evaluation shares them between its workers. The
  contract exposes the legality parts separately for this:
  `IWorkerBuildService.ValidateAt` (the worker's legality) and `ValidatePlot` (the
  player, tile and build alone, which `ValidateAt` always includes). resources.
  Corporations keeps each city's active branches and their resource counts
  (`CorporationService.ActiveIn`, `corporations:active_branches`) under the same
  declaration, since they follow branches, foundings, civics, techs and resources but
  never population or the treasury, which only the branches' maintenance reads; a city's
  effects recomputed after growth, and a headquarters counting its active branches, ask
  no resource query again. It also keeps each player's maintenance modifier
  (`corporations:maintenance_modifier`) under what every player-ledger source declares.
  Religion keeps each player's state-religion building commerce
  (`religion:state_religion_commerce`), which every city with a state-religion building
  adds, under `ReligionEffects`' own declaration.

- **A step that usually writes nothing** declares an empty list and widens before the
  write it sometimes makes: global warming weighs every city and rolls, and widens only
  before it degrades a plot; the timer expiry steps widen only when a timer ends; the
  golden-age step only when a golden age counts down; the hurry and conscription anger
  decays widen by their anger domain only before they lower a city's turns. Its own
  reads, and every reader after it, then keep their answers on the turns it writes
  nothing. Rolls draw on the random stream, which is not state any reader sees.

- **Widening before a rare broad write.** A declared writer whose usual work stays in
  its domains, but which now and then writes more, calls `Simulation.WidenWriteWindow()`
  just before the broad write. From then on the window counts as writing everything,
  exactly as an undeclared one. A city that completes an order, a team that discovers a
  technology, a great person born, a faith that spreads or decays and a wonder that
  completes all widen this way. Widening outside any window does nothing.
  `Simulation.WidenWriteWindow(domains)` widens by the named domains only, for a rare
  write that touches a little more: a move that reveals a plot for the first time widens
  by `world:revealed`, which the resource network reads, and readers that never read it
  keep their answers. Pass the same list instance each time; an unregistered id widens
  to everything.

- **Thresholds that readers see.** A source may read a domain only through a value
  derived from it and still count the domain unread, if every declared writer of that
  domain widens before the derived value changes. Each such contract is written on the
  domain's constant in `CityStateDomains` or on the writer:

  - `cities:culture`: readers see the culture level (the work-area radius, culture-level
    requirements). `CityCulture.Accumulate` widens when the level index changes.
  - `cities:plot_culture`: readers see the plot owner. `CityCulture.Resolve` widens
    before it changes an owner.
  - `revolution:instability`: readers see the mutiny tier. `RevolutionService.Update`
    widens when the tier flips.
  - `military:units`: readers of kept calculations see units only through naval
    blockades (`INavalBlockadeService`, which the resource network asks, reads only
    units whose activity is `Blockade`: their type (a ship that may pillage), position,
    activity, transport, owner and whether their health is above zero). A declared
    writer widens before it changes what a blockade reads of such a unit: moving one
    ends its blockade, a unit that falls to zero health stops blockading, setting an
    activity widens when a blockade starts or ends, and upgrading a blockader changes
    its type. The domain holds types, positions, moves left, hit points, experience,
    promotions and the Military unit state. A reader that counts units in a city, as
    `CivicEffects` does for military happiness, reads the domain.
  - `government:timers`: readers see whether anarchy lasts, and the timer system widens
    on its last turn. `cities:occupation`: readers see whether the city is in occupation
    or disorder, and `SettleConquest` widens when that ends.

- **Write windows.** The kernel opens a window around each command's `Apply`, each turn
  system's `Run`, and its own bookkeeping: start, turn order and rollover. Closing a
  window stamps the domains it declared, or the remainder if it declared nothing, with a
  new write stamp. While a window is open, a source that reads what the window declares
  is computed fresh and not kept. An event that any subscriber handles widens the open
  window to everything, because a subscriber may write anything. An event published
  outside any window dispatches inside an undeclared window of its own. The kernel's own
  bookkeeping declares too: marking a player's turn ended (`Simulation.MarkTurnEnded`),
  planning the turn order and passing a segment write only `kernel:turn_progress`
  (`KernelStateDomains`: `Players/*/EndedTurn` and `TurnOrder`), a private domain every
  registry holds before any module registers. The rollover's own window (turn ended and
  started, the turn number) and wholesale state replacement (`CompleteTurnWork`, a
  speculative restore) count as writing everything. A nested window adds what it wrote
  to the outer window. `AdvanceTurn` or `RunAi` inside a command sets the open windows
  aside and counts as writing everything on both sides.

- **Kernel spans.** Contributions are kept only inside kernel work: `TryApply`,
  `AdvanceTurn`, `RunAi`, `RunAiPlayer`, `StartGame` and pending turn work. A host may
  edit the state directly between calls, so entering and leaving the outermost span
  counts as writing everything, and leaving it empties the cache. Keeping answers across
  that boundary was designed, built and measured in docs/OPTIMIZE.md, Pass 45, and not
  committed:

  - **The design.** An opt-in host promise (`KeepAnswersBetweenCalls`, not saved, off
    for tests, tools and the kernel's forks) that the host never writes the state
    between calls. Its rare direct edits go through one API, a kernel span around an
    undeclared window (`EditDirectly`). Under `VerifyWrites` or `VerifyReadEpochs`,
    leaving the outermost span hashes the state and the next entry compares, which
    catches any broken promise.

  - **The direct-edit paths.** The headless runner only hashes, saves and profiles
    between turns. The client changes its simulation only through its command channel,
    apart from the capture and debug paths: `Main.PrepareDebugStage`,
    `RevealEverything`, `DebugScenario.Apply` and `TerrainShowcase.Prepare`. Tests edit
    freely.

  - **Why it keeps nothing.** The ledgers the AI turns leave are almost all renewed
    before the next chain asks for them:

    - by the last AI players' broad commands (deals, ranged strikes, missions, peace,
      conquest, moves that fight);
    - or by earlier players' chain steps that widen: completions, faith spreads,
      finished builds, discoveries and timers that end.

    At turn 401 with eight players, and at turn 551 with four, every ledger that was
    cold at the chain start became a stale miss instead, one for one.

  - **Forks.** The client plays AI turns as background turn work on a fork, so it would
    gain only between its human's commands. A fork cannot take over the cache either,
    because `ModifierContext` holds the simulation and city objects.

- **The cache.** `Simulation.ModifierCache` maps (source index, `ModifierContext`) to
  the source's lines and the write stamp they were made at. An entry is used while no
  domain the source may read, and not the remainder, was stamped later. Reused lines
  rebuild the typed vectors exactly. Only city, player and team calculations without a
  `ProposedPlot` are kept. Entries are per context, so a reader that asks about a city
  as a whole names it with `ModifierContext.ForCity` (owner's view, the city's plot, the
  player's team) and shares the entries every other such reader made; a context that
  left out the plot or the team would be its own entry that every source computes again.
  Unit and plot calculations come from combat and placement previews, often of a probe
  unit asked about once, so they are summed directly. An undeclared source is still
  kept, but any write outside the private domains invalidates it. Memory is bounded at
  32,768 entries: a full table is emptied and refills. It is also emptied on state
  replacement and at the end of the outermost kernel span.

- **Stamps are global, not per owner.** A write by one player invalidates every player's
  kept entries that read its domains, even when the entries never read that player's
  state. Write stamps per owner (team) were designed and measured in docs/OPTIMIZE.md,
  Passes 28 and 41, and not built:

  - Almost no stale miss follows other players' writes alone. Pass 41 measured 5 of
    4,023 stale misses a turn in an 8-player game at turn 401, and none of 3,367 in a
    4-player game at turn 551. A declared foreign write almost never touches what a kept
    reader reads. The foreign writes that do invalidate entries are fights, strikes,
    deals and peace. They write the remainder, and with it shared state (the combat
    history, plot owners, the deal list, relations) or a second team, so an honest stamp
    for them is global anyway.
  - In the 4-player game, no kept contribution of one team is read while another team
    acts. Each owner's contexts are read in its own AI turn and chain step, with the
    rollover or its own writes in between.
  - The costly sources read other players' state: civic anger reads every nation's
    civics and city count, available resources read other teams' wars through the deal
    list, and shrines and headquarters walk every city.
  - Proving a reader's owner set would need a read recorder in every mutable entity
    getter, owner masks on every memo, and per-owner entity indexes.

  A reader that reads another player's state therefore needs no declaration today. Any
  per-owner design must start with that recorder.

- **Stamps are not per city either.** A completion, a faith spread or a worker's build
  in one city widens its player's whole chain step, and every city's entries go stale.
  Per-city stamps were measured in docs/OPTIMIZE.md, Pass 29, and not built: with every
  such widening treated as city-local they would keep about 2.5% of the stale misses,
  because the same entries are nearly always invalidated by a discovery, the rollover or
  a map system too. They would need write declarations on event subscribers (a handled
  `BuildingCompleted` widens to everything), per-city stamps checked by city contexts, a
  reader contract saying which sources see other cities' buildings and through which
  definition fields, and per-city window verification. Pass 43 measured them again at
  eight players, for the declared tally writers (work assignments, growth, culture,
  production and anger): about 14% of the stale misses a turn, but under 3% of their
  time, since nearly all fall on sources that cost almost nothing to recompute. Once the
  simple city sources declared what they read and the anger decays stopped stamping calm
  turns, per-city stamps would keep 2 to 3% of the misses and under 1% of the time.

- **Thread model.** Writes, windows and stamps happen only on the thread that runs the
  kernel. AI scoring threads (`ParallelScoring`) read one simulation inside a read
  epoch, when no window opens or closes. They share the cache, which is a
  `ConcurrentDictionary` of immutable entries published whole, so a reader sees an entry
  or nothing. Two threads that compute the same entry store equal lines. Speculative
  forks have caches of their own.

- **Verification.** `Simulation.VerifyWrites` (`hash-trace --verify-modifier-cache`,
  `mise run ai:play -- --verify-modifier-cache`) computes every reused contribution
  again where it is used and throws on any difference. It also checks every declared
  window, by hashing the state without its declared domains before and after, to have
  written nothing else. Either side of a wrong declaration then fails loudly where a run
  exercises it. Every declared window serializes the state twice, so the cost grows with
  the number of declared windows: a 451 + 4 run takes about a minute, and new8 (150
  turns) over 20 minutes.

- **Declared today.**

  - Writers (commands): `SetCityAssignmentsCommand` (`cities:work`),
    `SetCityProductionCommand` and `MoveCityQueueCommand` (`cities:queue`), and the AI's
    planning, forget, prune and war-preparation commands (`ai:intent`). The commands the
    computer players issue every turn:
    - `SetCommerceRatesCommand` writes `economy:treasury`, where the rates live.
    - `SetTeamResearchCommand` writes `research:progress`; a free technology is a
      discovery, which widens.
    - `PromoteMilitaryUnitCommand` writes `military:units` and `world:sight`
      (`UnitStateDomains.UnitsAndSight`): promotions, level and health, and the sight it
      recomputes, whose first reveals and contacts widen as after a move.
    - `SetUnitActivityCommand` writes `military:units`, and widens to everything when a
      blockade starts or ends.
    - `UpgradeUnitCommand` writes `UnitStateDomains.UpgradeWrites`: `military:units`
      (the type, capped experience, moves, free promotions and Military unit state),
      `world:sight`, `economy:treasury` and `kernel:unit_order`. Upgrading a blockader
      widens to everything first.
    - `StartBuildCommand` writes `economy:treasury` and `world:worker_orders`.
    - `SetEspionageWeightCommand` writes `espionage:points`.
  - Unit moves: `MoveUnitPathCommand` writes `UnitStateDomains.MoveWrites`:
    `military:units` (positions, moves left, health, promotions, the Military unit
    state), `world:sight` (visible teams and plot memories) and `world:worker_orders`.
    `MovementService.MoveStep` widens to everything before it moves a blockading unit,
    fights, or captures a city or civilians. A goody hut and a first contact widen
    before they write. A first reveal widens by `world:revealed` (`Plots/*/Revealed`).
  - Writers (the per-player turn chain): every step declares.
    - `cities:puppet_work` writes `cities:work`, `cities:reset_drafts` the private
      `cities:drafts` (whether each city drafted, the player's draft count) and
      `cities:defense_recovery` the private `cities:defense` (defense damage, bombarded
      this turn). Only draft validation and combat, a unit calculation, read those.
    - `world:workers` writes the private `world:plot_work` (build progress and
      improvement upgrade turns), `military:units` (the workers' moves) and
      `world:worker_orders`. A build that completes widens first.
    - `foundation:timers_turn_end` and `great_people:golden_age_timers` write nothing
      unless a timer ends or a golden age counts down, and widen then.
    - `military:units` (the unit refresh) writes `military:units`: moves, healing and
      the Military unit state. It moves no unit, heals but never kills, and changes only
      a sentry's or a fortified unit's activity, so a blockade sees nothing of it.
      Initializing a unit that has no Military state yet (free promotions, initial
      experience) widens to everything.
    - `cities:assign_work` writes `cities:work`, and `cities:growth` writes
      `cities:growth` and `cities:work`.
    - `cities:culture` writes `cities:culture`, and `cities:borders` writes
      `cities:plot_culture` and `cities:work`.
    - `cities:production` and `cities:completion` write `cities:production`,
      `cities:queue` and `economy:treasury`; completion widens once an order completes.
    - `cities:conquest_timers` writes `cities:occupation`.
    - `economy:gold` and `economy:inflation` write `economy:treasury`.
    - `cities:conscript_anger` and `economy:anger` declare nothing, and widen by
      `cities:conscript_anger` or `economy:hurry_anger` just before lowering a city's
      anger turns. A city without the Cities city state widens the conscription decay to
      everything before one is added.
    - The `research:progress` and `government:timers` systems write the private domains
      of the same names.
    - Each mod's turn system writes its own private domain: `corporations:maintenance`
      (with `economy:treasury`), `espionage:allocation`, `great_people:births`,
      `revolution:instability`, Religion's city turns and `scripted_wonders:city_turns`.
  - Readers:
    - `BuildingEffects`, `TraitEffects`, `ReligionEffects` and `ScriptedWonderService`
      never read any of `CityStateDomains.NeverReadByBuildings`: the tallies and the
      move's domains.
    - `CityHurry` reads only the hurry anger among them.
    - `CivicEffects` reads population and the units in a city, so it leaves out growth,
      both anger domains and the move's domains.
    - `TimerModifiers` never reads `CityStateDomains.NeverReadByBuildings`: it follows
      the stored timers, the turn and city owners.
    - `CityStateDomains.AllPublic` names every public domain the base rules register
      (the tallies, the move's domains and the revealed plots). `CityConscript` declares
      it without `cities:conscript_anger`. `GreatPeopleEffects` (settled great people
      and golden age turns, both in the remainder) and `RevolutionService` (instability,
      a private domain, through the mutiny tier) declare all of it.
    - Trade's `TradeEffects` reads city sizes, and declares the rest of
      `NeverReadByBuildings` as far as the building seams and every other source of the
      city, player and team calculations whose trade lines it weighs declare it too:
      `ModifierSources.UnreadThroughCalculation` over the three scopes. With today's
      sources that is work, queue, culture, plot culture and production. It reaches the
      other sources through `ModifierSink.Collect(context, except: itself)`, so it
      shares their kept contributions.
    - The Corporations mod's `CorporationEffects` declares `NeverReadByBuildings`
      without growth (maintenance reads population) and the treasury (inflation is in
      the economy's player state), through the building seams and the player ledger's
      other sources. With today's sources that is work, queue, culture, plot culture and
      production. Inflation and player timers with effects rest on inspection;
      `--verify-modifier-cache` covers them where a run exercises them.
  - Writers (the map phase): `global_warming:warming` and `foundation:timers` write
    nothing unless a plot degrades or a timer ends. `world:improvements` writes
    `world:plot_work`, and widens before a feature grows or disappears, a resource is
    found or exhausted, or an upgrade completes.
  - Undeclared:
    - Readers: the unit-only sources that declare only their scopes (promotions and
      building promotions); unit calculations are never kept. Every source of a city
      calculation declares something.
    - Writers: the other global systems, and every command not listed. Three kinds of
      write keep them undeclared, and each needs more than a declaration
      (docs/OPTIMIZE.md, Pass 27):
      - Entity membership: creating or removing a unit (training, disbanding, combat
        deaths, great person births, units a mission or wonder creates) changes which
        units the list holds, and `NextUnitId`. The order domain does not cover that:
        verification would need to compare two trees with an element on one side only,
        and `CivicEffects` counts the units in a city, so membership is not private.
      - Broad writes by nature: deals, peace, great person missions and ranged attacks
        write what kept readers read (trades, wars, buildings, techs, units).
      - The once-a-turn map systems (barbarians, corporations, councils, events,
        diplomacy, relations, religious attitudes, victory and others): several write
        only their own state or nothing, but declaring them keeps no answer, because the
        rollover window follows them and the chain's completions, faith spreads and
        discoveries have already widened before them.
      - The rollover window: the turn ends and starts and the turn number changes, which
        every turn-based reader sees.
  - An undeclared source still counts private domains as unread, so it survives their
    writes. The Corporations resource supplier (`CorporationResourceSupply`) declares
    nothing itself, but the `ICityResourceSupply` seam's default binds it. It meets that
    by inspection, and `--verify-modifier-cache` passes on a fresh corporation-heavy
    game. If a supplier ever needs those fields, it must override the default with null;
    building effects then fall back to recomputing after every such write.
  - A new source or writer needs no declaration to be correct; a declaration only lets
    its answers survive more writes.

### Timers

Everything that "lasts N turns" is a timer in the base game's one store, `ITimers`
(`GameRules.Timers`, a Foundation service; contracts in `Contracts/TimerContracts.cs`),
not a feature's own "until turn N" field, modifier source and pruning. It lives in
Foundation because nothing about it is specific to cities: Foundation is what every
other module already references, and Cities (the modifier source) and the mods read it
from there. A `GameTimer` has:

- a `Kind`, the id of a registered `ITimerKind`, and an optional `Key` that tells apart
  timers of one kind and holder (an event option's id); the ledger source of its
  modifier lines is the key, or else the kind;
- a `TimerHolder`: any of `Player`, `City`, `Plot`, `Unit`, and `Team` with `Rival` for
  a pair (something one team has against another); unused parts are null;
- an `ExpiresTurn`, the first turn it no longer applies (0: never), a `Value` (a number
  the kind keeps with it, such as a cost percentage) and optional `Effects`, modifiers.

A timer is active while `Turn < ExpiresTurn`. `Find(sim, kind, holder, key)`, `IsActive`
and `Active` answer "is it on", and `GameTimer.TurnsRemaining(turn)` "how long is left";
`ITimers.Expiry(sim, turns, lead)` is the standard expiry,
`Turn + lead + GamePace.Scale(turns)`. Queries are a pass over the live timers, which
are few. The store is saved as `TimerState` (`foundation:timers`) in start order.

**A kind is registered like a victory condition or a mission**: a service implementing
`ITimerKind : IHasId` (`ctx.RegisterService<ITimerKind>("name", kind)`); two kinds with
one id fail at load, and starting a timer of an unregistered kind throws. `TimerKind` is
the ready-made base. The kind declares the rules, so no caller re-implements them:

| Declared on the kind                                                                  | Choices                                                                                                                                                                                                                                                                    |
| ------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Stacking`: what starting a timer does when one of its kind, key and holder is stored | `Replace` (the new one wins and counts as started again), `Prolong` (like Replace, but a running timer is never shortened: the later expiry wins), `Stack` (both are kept)                                                                                                 |
| `OnOwnerChange`: a city-held timer when the city is captured or breaks away           | `End` (the default: a conquest must not hand the loser's penalties to the winner), `Keep`, `Transfer` (held by the new owner). A destroyed city always ends its timers                                                                                                     |
| `Expiry`: when a timer that ran out is dropped                                        | `TurnStart` (`foundation:timers`, `TurnPhase.GameBegin`), or `OwnerTurnEnd` (`foundation:timers_turn_end`, `TimerSystems.TurnEndOrder`, the end of the last turn it applies, in its holder's owner's turn) for a timer whose end a rule of the owner's own turn depends on |

**Hooks** are overridable on the kind (`Started`, `Changed` when a timer replaced or
prolonged another, `Ended` with a `TimerEnd` reason: `Expired`, `Cancelled`,
`HolderLost`), and the same moments are published as `TimerStarted`, `TimerChanged` and
`TimerEnded` events, so a mod can react to a kind it does not own. Hooks run after the
store is updated, so they may start or cancel timers.

**Lifecycle**: every pass runs in start order (timer ids rise with each start), so
expiry and hook order are deterministic and use no RNG. Passes allocate nothing when
nothing ends. A city or unit that no longer exists ends its timers at the next turn
start with `HolderLost`; a city that is captured, seceded or razed does so at once
through `CityCaptured`, `CitySeceded` and `CityRazed`. Nothing publishes a unit's
removal or a player's elimination, so the turn-start pass catches the unit, and a
player's timers simply run out.

**Modifiers**: one `IModifierSource` (`cities:timer_modifiers`) adds each active timer's
`Effects` to the calculations of the effect's own scope that the holder takes part in. A
plot effect applies to `Plot`, a city effect to `City` or, with no city, to every city
`Player` owns, a player effect to `Player`, a unit effect to `Unit`.

**How a mod adds a timed thing**:

```csharp
// Register the kind once, in Register.
context.RegisterService<ITimerKind>("blessing",
    new TimerKind("mymod:blessing") { Stacking = TimerStacking.Prolong });

// Start it where the thing happens. A repeat prolongs the first.
sim.Rules().Timers.Start(sim, new GameTimer
{
    Kind = "mymod:blessing", Holder = TimerHolder.OfCity(city.Id),
    ExpiresTurn = sim.Rules().Timers.Expiry(sim, turns: 5),
    Effects = [new() { Scope = ModifierScope.City, Key = "cities:happiness", Amount = 2 }],
});

// Ask: is it on, how long is left.
var left = timers.Find(sim, "mymod:blessing", TimerHolder.OfCity(city.Id))?.TurnsRemaining(sim.State.Turn);
```

A timer with no `Effects` only limits an action (a cooldown). To react to a start or an
end, subclass `TimerKind` and override `Started` / `Ended`, or subscribe to
`TimerEnded`.

On the store: an event option's lasting happiness, health and plot yields (Events,
`events:option_effect`, `Stack`), a spy's fomented unhappiness (Espionage,
`espionage:foment_unhappiness`, `Replace`), the unrest a rebellion or an incited revolt
leaves (Revolution, `revolution:unrest`, `Prolong`), the cooldown before a city may
rebel again (Revolution, `revolution:rebellion_cooldown`, `Replace`, no modifiers), a
team's counter-espionage against a rival (Espionage, `espionage:counter_espionage`,
`Replace`, held by the pair of teams, the cost percentage in `Value`) and the disorder a
spy incites (Espionage, `espionage:revolt`, `Replace`, `OwnerTurnEnd`: its hooks set and
clear the city's disorder flag, which stays a flag because `GovernmentStatus.IsDisorder`
is hot).

Not on it, because each is a counter that runs down or accumulates, or a record of when
something began, rather than a plain "ends on turn N" timer:

- Hurry and conscription anger (`HurryAngerTurns`, `ConscriptAngerTurns`) are pooled
  counters. Each use adds turns, the anger grows in steps with the turns left, and hurry
  anger rescales when an anger-modifying building completes.
- Occupation (`OccupationTurns`) counts down in the city's own turn-end step, is shown
  as "N turns remaining" by the city screen and the conquest panel, and is read as a
  plain integer by the AI planners.
- A golden age (`GoldenAgeTurns`) is a countdown ticked at the owner's turn end, which
  stacks by adding length and can start a turn late (`FirstGoldenAgeTurn`). It also sets
  the base golden-age flag, and the same counter drives a modifier source and a yield
  finalizer. Turned into an expiry turn, the remaining count shown while it has not
  started and the moment it stops applying would differ by a turn, so it stays.
- Anarchy, the civic change cooldown (`AnarchyTurns`, `RevolutionTimer`), religion's
  `ConversionTimer` and the councils' `Timer` and `SecretaryTimer` are counters that
  decrement each turn and whose invariants tie them together (the cooldown never drops
  below the anarchy left).
- Counters that accumulate while a condition holds (`RevoltTurns`, `StrikeTurns`, the
  attitude histories) and "since turn" records (the last peace treaty and
  `HasBindingPeace`, a deal's `StartedTurn` and its ten binding turns, an event's last
  firing and the once-only rule, `TurnAcquired` and the faction breakaway) are state
  other rules also read as history, not an expiry.

## Events and extension state

`ctx.Subscribe<TEvent>(name, handler)` registers deterministic event handlers.
`Simulation.Events.Publish(record)` dispatches handlers synchronously in registration
order. Nested publications enter a FIFO queue after the current dispatch.

Core and mod event records cover:

- Core lifecycle: `TurnStarted`, `TurnEnded`, `TechDiscovered`, `CityFounded`,
  `CityGrown`, `BuildingCompleted`, `UnitCreated`, and `CombatResolved`.
- Advanced systems: `GreatPersonBorn`, `GreatGeneralBorn`, `InquisitionAttempt`,
  `ReligionRemoved`, `CityBombarded`, and the AirCombat mod's `AirMissionResolved`.

`Published` holds current-turn presentation events. `PreviousTurn` retains the last
completed turn. These lists are neither saved nor hashed. Loading does not republish
events or rerun AI.

`ctx.RegisterStateComponent<T>(name)` registers a concrete state type under a stable id.
Game, player, team, city and unit objects each expose
`Extensions.Set<T>(content, instance)` and `Get<T>(content)`. Attached instances remain
mutable. Saves and hashes include their canonical JSON data.

Registered state components across mods include:

- Game: `ReligionGameState` (founded holy cities), `EspionageGameState` (global
  espionage points), `MilitaryGameState` (temporary recon sights), `VictoryGameState`
  (`victory:game_state`, the recorded win) and `TimerState` (`foundation:timers`, every
  timer).
- Player: `EconomyPlayerState` (sliders, inflation, settlement), `GovernmentPlayerState`
  (anarchy, cooldowns), `ReligionPlayerState` (state religion, cooldown),
  `GreatPeoplePlayerState` (Golden Age timers), `MilitaryPlayerState` (combat general
  points, thresholds), and `EspionagePlayerState` (point allocations).
- City: `EconomyCityState` (hurry anger), `ReligionCityState` (city religion list),
  `RevolutionCityState` (instability indices), and `CityRuleState` (accumulated defense
  damage, turn bombardment status).
- Unit: `MilitaryUnitState` (activity, transport vessel reference, attached warlord
  leader type, air interception exhaustion).

State components use exact registered types, integer numbers and JSON-serializable
properties. Fields require `JsonInclude`. Runtime state belongs in components, not
shared service instances. Floating-point schemas fail during registration. Sorted string
sets and dictionaries retain ordinal comparers after loading. Unordered arrays, custom
converters, opaque objects and computed properties need care: the mod owns their
deterministic serialization contract.

## Saves and multiplayer

`SaveGame.Save(Simulation)` returns versioned JSON with content identity, settings, full
state and four RNG words. `SaveGame.Load(ContentDb, json, force: false)` checks the
schema and content identity, restores state, and rebuilds indexes. Forced loading
bypasses content mismatch only. It cannot restore unknown component types or unsupported
schemas. Schema changes need explicit migrations. Component authors must version and
migrate their own data contracts. To support pre-rename saves across namespace renames
(`Civ.*` to `Ariel.*`), `ContentDb` computes both canonical and legacy content hashes so
pre-rename saves with identical definitions load successfully without `force: true`.

Runtime environment variables use the `ARIEL_` prefix:

- `ARIEL_MODS`: optional additional mod search root.
- `ARIEL_TRACE_STARTUP`: enables startup phase timings.
- `ARIEL_CONTENT_SOURCE`: specifies the root of the source extraction for extractor test
  suites.

`StateHasher` hashes canonical state JSON and RNG words with FNV-1a. Canonical JSON
sorts object properties ordinally, preserves array order and rejects non-integer
numbers. Content identity uses SHA-256 over canonical content data.

Commands travel as registered JSON type/data envelopes. AI runs on every peer and
submits ordinary validated commands locally.

`SimulationSettings.TurnMode` decides how players share a turn. `Simultaneous` (the
default) moves everyone at once. `Sequential` moves one player at a time. `Dynamic`
moves players at peace together and separates teams at war, as a greedy grouping of
teams in id order. At each turn start `TurnOrder.Plan` splits the players who still have
to move into segments. Players already ended, such as barbarians and rebels, are left
out. The plan is saved in `GameState.TurnOrder` and kept until the turn ends, so a war
declared mid-turn changes the next turn's plan. When a segment starts, its AI players
move. A run of segments with only AI players plans as one ordered speculative batch,
which gives the same result as running the segments one after another. The next segment
starts once every player of the active one has ended, and the turn advances after the
last.

`Simulation.TrySubmit` applies a command a player issued, from a front end or the
network, and rejects it unless it is that player's move: a human moves only in its own
segment. Players who join after the turn was planned are bound by no segment. Commands
the rules issue themselves (turn systems, AI, effects) use `TryApply` and are never
gated.

The client's `GameSession` controls one seat, `LocalPlayer`, and changes the simulation
only through an `ICommandChannel`. `LocalCommandChannel` applies each command at once. A
networked channel queues commands and applies them, from every peer, when the front end
calls `GameSession.Pump` each frame. The session reacts to whatever was applied, whoever
issued it: it reads new events, drops stale selections, and re-issues standing go-to
orders as ordinary commands when a new turn begins. Only a local game ends the turns of
human players nobody controls.

Lockstep peers exchange content hashes before any tick runs. A mismatch raises an
explicit content error. Peers then submit command batches and exchange state hashes
after each tick. A state mismatch raises `Desync`. The handshake identifies content, not
initial setup. State hashes detect setup divergence.

### Multiplayer sessions

`Ariel.Net` carries lockstep over an `ITransport`. `TcpTransport` is a star for LAN and
direct IP: clients connect to the host, which relays their messages and stamps the true
sender. Each link has its own reader, writer and heartbeat tasks. They run on the thread
pool whichever thread opened the transport, never on a game thread's synchronization
context, which Godot drains only between frames. A long frame or turn on the game thread
therefore never looks like a lost connection. Received messages queue until `Poll`.
`Dispose` lets each link send what it has queued and end its stream cleanly, waiting at
most a second, so a last message before quitting still arrives.

`Ariel.Client.Core/Multiplayer` holds the engine-free session layer. In the `Lobby`, the
host owns the `LobbyState` (setup, seats, peers, chat) and broadcasts it after every
request. On start, the host sends every peer either the resolved `SimulationSettings`,
as canonical JSON, or the save it loaded. `MultiplayerGame` builds the simulation, the
`LockstepSession` and a `GameSession` over a `LockstepChannel`.

Lockstep membership changes at ticks the host chooses, which no peer can have run yet:

- A seated peer that leaves stays a member up to the last batch the host received from
  it. Its player passes to the AI through `SetPlayerControlCommand`, a built-in command
  allowed out of turn, so every peer switches at the same step.
- When the host leaves, the game ends for every guest. A guest first runs the ticks it
  already holds the host's batches for, so it ends where the host did, then reports the
  problem (`LockstepChannel.FailAfterHeldTicks`). It refuses new commands meanwhile.
- A peer that connects later takes back a seat the AI holds. The host makes it a member
  from `LockstepSession.NextSubmit`. When its own game reaches that tick
  (`SnapshotBefore`), it sends the joiner the save and every batch it holds from that
  tick on, and the joiner continues with `LockstepSession.Resume`.
- After a desync, every peer writes its save to `user://desync`, and the host sends
  everyone the same kind of snapshot to restart from (`LockstepSession.Restart`).
  `mise run check:desync-diff -- A.json B.json` prints where two such saves differ.

An optional turn timer runs on the host's clock. When it runs out, the host submits
`EndTurnCommand`s for the humans still moving, so the result stays deterministic. A
command applies some ticks after it is issued, so every `EndTurnCommand` the client
sends names its `Turn`. A copy that arrives after the turn rolled over, such as a second
press, is refused instead of ending the next turn. `mise run check:sync` checks
determinism across processes, thread counts, save/reload, background turns and
speculative AI waves. `mise run check:multiplayer` plays a host and a guest client
against each other over localhost. Each side reports its hash in chat when it reaches
the target turn and leaves only after the other side has reported.

### Background turns and replayed moves

AI moves and the turn rollover run off the game thread, in single player and multiplayer
alike. With `Simulation.DeferTurnWork` set, the command that ends a turn or hands a
player to the AI only passes finished segments. AI moves and the rollover remain, and
`HasPendingTurnWork` reports them, derived from the turn order and who has ended. The
game thread runs nothing else in the meantime:

- `GameSession` (built with `backgroundTurns`) calls `BeginTurnWork`, which copies the
  state, RNG and this turn's events. It runs `TurnWork.Run` on a pool thread and takes
  the result back with `CompleteTurnWork` in a later `Pump`. The front end reads the
  untouched original the whole time, so nothing races. The local player's commands are
  refused until the work is back, and the end-turn button reads "Others moving...".
- A command that applies while work is pending runs that work in place first, so a
  deferred game plays out exactly like one that runs the work inside the command.
  `CompleteTurnWork` refuses a result if any command applied after the copy was made.
- `LockstepChannel` runs no tick while work is pending; it only keeps receiving.
  Lockstep hashes between ticks, so every peer must defer the same way, and
  `MultiplayerGame` always does.
- A save made while work is pending holds everything needed to finish it. The loading
  session simply carries on.

Moves are replayed on the map in the order they happened. `MilitaryData.MoveUnit`
publishes a `UnitMoved` presentation event for every plot a unit (or its cargo) enters.
The session turns these into `StepPlayback`s, queued with `BattlePlayback`s as
`MapPlayback`. The map renderer gives each moving unit a walker that leaves its stack
and plays its steps one after another, with every unit walking at once. A battle waits
for the steps queued before it, and steps queued after a battle wait for that battle.
Steps the local player cannot see, and units without a 3D model, skip to where they
ended up. Long walks speed up so a walker never takes much longer than six steps.
`ARIEL_FIXED_FPS=60 mise run shot -- ...` captures such animations at fixed simulated
time, even when the desktop throttles the window.

## Feature content mods

`src/Ariel.Rules/` contains the rules modules Foundation, World, Research, Economy,
Cities, Military, Government, Peoples, Relations and Diplomacy, and `src/Ariel.Ai/` the
base module `ai`. `src/Mods/` contains the main mods GreatPeople, Trade, RangedCombat,
AirCombat, Barbarians, Religion and GlobalWarming, and the optional mods Votes,
ProjectsVictory, Corporations, Espionage, Events, ScriptedWonders, Revolution and
CardResearch (see `build/Mods.props`). Each manifest declares content providers in
`references` and load-order needs in `dependencies`; a base module's manifest names no
assembly. Base module ids always satisfy a mod's requirement and never appear in the mod
manager. ModLoader checks provider presence before registration and typed references
after all mods register. The post-registration pass runs before freeze and content
hashing. Unknown sidecar properties fail load.

`Ariel.Content.Schema` holds immutable definitions. The schema includes costs, grouped
requirements, vectors, indexed effects, class limits, civilization overrides, and AI
weights. Definitions retain English text, eras, icon references, and unsupported-field
paths. Religion and victory identities have executable definitions in Foundation; the
Religion mod owns the playable religion definitions. Corporations and guilds have no
base identity: the Corporations mod's definitions are their only records. The schema
lives in `src/Ariel.Rules/Schema`. See [content-schema.md](content-schema.md) for
definition types, units, scopes, and importer decisions.

## 3D terrain rendering

The client renders continuous 3D blended terrain instead of flat per-hex meshes.
Neighbouring tiles blend smoothly in height and material across hex boundaries, mountain
peaks merge into continuous ranges, and 3D nature props scatter organically with edge
thinning and species mixing across borders.

```mermaid
flowchart TB
    subgraph Core["Ariel.Client.Core/Terrain (engine-free math)"]
        Noise["PeriodicNoise / WarpGrid<br/>wrap-safe periodic noise & baked 2D domain warp"]
        Blend["HexBlend<br/>dual-triangle barycentric weights"]
        Snap["TerrainSnapshot<br/>layers, relief, heights, cliffs, rivers, sight, features"]
        Field["TerrainField<br/>HeightAt, SurfaceHeightAt, NormalAt"]
        Chunks["TerrainChunks<br/>4x4 tile partition & 64-bit dirty signatures"]
        Mesher["TerrainMesher<br/>global triangle lattice (k = 9, or 27 near peaks/cliffs)"]
        Ray["TerrainRay<br/>slope ray marching & bisection picking"]
        Palette["TerrainPalette<br/>layers, surfaces, feature styles, scatter sets"]
        Planner["ScatterPlanner<br/>global jittered lattice, thinning, mixing, clearings"]
    end
    subgraph View["Ariel.Godot (presentation)"]
        TR["TerrainRenderer<br/>chunk MeshInstance3D x3 wrap copies, parallel meshing"]
        TDT["TileDataTexture<br/>tileA, tileB, packed 16-bit warp grid, palette strip"]
        TT["TerrainTextures<br/>Texture2DArray with height in alpha"]
        TS["terrain.gdshader<br/>height blend, slope cliff rock, drifting clouds"]
        WS["water.gdshader<br/>vertex-depth, ripples, shore foam, drifting clouds"]
        SR["ScatterRenderer<br/>MultiMesh x3 copies, SHA-256 deduplication, hash thinning"]
    end
    Palette --> Snap
    Noise --> Field
    Blend --> Field
    Snap --> Field
    Field --> Mesher
    Chunks --> Mesher
    Field --> Ray
    Field --> Planner
    Blend --> Planner
    Snap --> TDT
    Mesher --> TR
    TT --> TS
    TDT --> TS
    TDT --> WS
    TS --> TR
    WS --> TR
    Planner --> SR
```

### Engine-free terrain math (`Ariel.Client.Core/Terrain`)

Terrain math is fully decoupled from Godot and deterministically unit-tested in
`Ariel.Client.Core`:

- `PeriodicNoise` & `WarpGrid`: Periodic value and ridged noise lattices wrap modulo the
  cylindrical map period ($W \\sqrt{3}$). `WarpGrid` precomputes a 2D domain-warp
  displacement field that is sampled bilinearly on the CPU and as an RGBA8 texture in
  the shaders, giving tile boundaries an organic appearance without cylindrical wrap
  seams.
- `HexBlend`: Dual-triangle barycentric blending. Tile centres form a triangular
  lattice. Every world point lies within exactly one "corner triangle" formed by three
  mutually adjacent tile centres. Its barycentric coordinates $\\lambda$ are continuous
  across triangle borders ($\\lambda = 0$ on the opposite vertex). Weights are sharpened
  via $w_k = \\lambda_k^s / \\sum \\lambda_j^s$ ($s = 4$ for materials, $s = 6$ for peak
  heights).
- `TerrainSnapshot`: Immutable snapshot of local-team terrain perception containing tile
  layers, feature ground indices, relief classes (`Hidden`, `DeepWater`, `ShallowWater`,
  `Flat`, `Hills`, `Peak`), stored heights, mirrored 6-bit river and cliff masks,
  derived cliff lifts, crater flags, sight (`Hidden`, `Fogged`, `Visible`), owner,
  terrain ids and features.
- `TerrainField`: Pure deterministic function of world coordinates $(x, z)$ and the
  `TerrainSnapshot`:
  - `HeightAt(x, z)`: Blends relief profiles using warped corner-triangle weights.
    Unexplored tiles stay at flat 0.0 to prevent leaking unseen terrain relief. Deep
    water is $-0.45 \\pm 0.02$ noise, shallow water/lakes are $-0.15 \\pm 0.02$ noise,
    flat land is $0.03 + 0.03 \\cdot \\text{fbm}$, hills stand on a $0.05$ saddle and
    rise up to $0.33$ over their mounds with $0.04$ fbm, and peaks rise from a $0.38$
    saddle by up to $1.15$ with up to $0.22$ ridged noise and $0.09$ fine rock relief,
    merging adjacent peaks into continuous ridges. Rivers carve down by up to $0.075$
    within a band along mirrored river edges. Cliff-raised land adds up to `CliffRise`
    (0.22): a sharp step along a cliff edge and a 1.6 ramp on a bare edge, combined with
    a maximum so lifts never stack.
  - `SurfaceHeightAt(x, z)`: Visible ground or water elevation. Submerged terrain ($\<
    0$) is clamped to 0 near water for seating surface units, tokens, and path previews,
    while the seabed stays at `HeightAt`.
  - `NormalAt(x, z)`: Unit surface normal evaluated by central differences of
    `HeightAt`.
- `TerrainChunks`: Partitions the map into world-space rectangular chunks of $4 \\times
  4$ tiles ($4\\sqrt{3} \\times 6$ world units). Computes a 64-bit dirty signature over
  each chunk's tiles and an influence ring (accounting for domain warp, blend radius,
  normal step, river carving, heights, cliff bits and lifts, and the cliff ramp). A
  chunk whose influence ring contains a peak or a cliff resolves at 27; every other
  chunk at 9. When world state changes, only chunks with modified signatures are
  rebuilt.
- `TerrainMesher`: Generates chunk meshes on a single global equilateral-ish triangle
  lattice at resolution $k = 9$ by default (step $\\sqrt{3}/k$ in $x$, $1.5/k$ in $z$,
  alternating row offsets, about 81 vertices per hex), and at $k = 27$ around peaks and
  cliffs. Because lattice vertices are globally indexed and divide chunk bounds exactly,
  chunk borders and the cylindrical wrap seam share identical vertex positions and
  normals without cracks. Vertices never leave the lattice; a cliff drop falls within
  one $k = 27$ step, so the face is a steep slope that wide.
- `TerrainRay`: Slope ray marching (step 0.05) with 8 rounds of bisection against
  `HeightAt` or `SurfaceHeightAt`. Accurately picks the visible 3D slope under the
  cursor rather than intersecting a flat $y = 0$ plane.
- `TerrainPalette`: Content-driven layer lookup mapping terrain and surface IDs to
  texture array indices and fallback RGB colours, plus feature ground tint styles and
  scatter model configurations.
- `ScatterPlanner`: Generates 3D prop candidates on a global jittered lattice (spacing
  ~0.2) dividing the map period. Evaluates the warped corner-triangle weights to sample
  cumulative density $\\sum w_k \\cdot \\text{density}\_k$; features thin smoothly at
  borders (forest fading into plains) and mix species across boundaries (pines and palms
  between forest and jungle). Avoids water, river troughs, cloud-covered tiles,
  designated clearings (city centres, improvements, unit tokens), and cliff faces (cliff
  share above 0.2 with a normal below 0.8). Cliff rocks and sea stacks are added as
  exact props after the ordinary lattice, so they are never thinned.

### Godot presentation (`Ariel.Godot`)

The Godot view translates the engine-free math into GPU-rendered visuals compliant with
`gl_compatibility`:

- `TerrainRenderer`: Manages one lit ground `MeshInstance3D`, one water `MeshInstance3D`
  and one river surface per chunk across 3 horizontal wrap copies ($[-P, 0, P]$) for
  seamless east-west cylindrical wrap. When chunks are invalidated, CPU meshing runs in
  parallel via `Parallel.For`.
- `TileDataTexture`: Packs tile state into two RGBA8 textures sampled via `texelFetch`:
  - `tileA`: R = terrain layer, G = feature ground, B = owner + 1, A = river edge mask
    (refreshed on world changes).
  - `tileB`: R = sight, G = overlay mark (workable/worked/locked), B = hover flag, A =
    255 on a peak tile (relief) (refreshed on selection, sight, or hover changes without
    rebuilding meshes).
  - Also generates a 16-bit packed domain-warp texture and a $256 \\times 4$ palette
    strip (layer colours, feature ground tints, owner colours, water tints).
- `TerrainTextures`: A mipmapped `Texture2DArray` (1024×1024 RGBA8 per slice) storing
  albedo in RGB and high-frequency surface height in alpha.
- Shaders (`terrain.gdshader` and `water.gdshader`):
  - `terrain.gdshader`: Soft corner-triangle ground blends whose centre line wanders.
    Each tile claims a point with $\\ln\\lambda$ plus its own seeded noise (up to 0.4
    world units of shift), its terrain's spread (lush ground such as grass grows into
    dry ground such as desert) and its texture height; a softmax of the claims
    ($\\lambda^s e^{s \\cdot \\text{shift}}$) gives the colour weights over a 0.35-unit
    band. Water layers get no noise or texture-height term, so seabeds only fade.
    Forest-floor shade and fog stay soft; transitions to cliff rock on steep slopes, and
    above the hills on peak tiles only, so a hill on lifted ground keeps its own
    texture; the palette transition narrows inside the cliff share in `UV.x`, so a
    raised top keeps its own ground; renders owner borders, territory glow, river
    channels, work-tile overlay marks, and hover outline; draws unexplored tiles as
    stylised, slowly drifting dual-layer clouds.
  - `water.gdshader`: Translucent water surface at $y = 0$. Reads terrain depth from
    vertex `UV2.x = -HeightAt` and the cliff share from `UV2.y = CliffAt` without
    depth-texture fetches; renders multi-frequency ripples, shore foam, surf and foam
    streaks at the foot of a cliff, shallow/deep water gradients, seabed texturing, fog
    darkening, and drifting cloud cover.
- Ground marker shaders, all drawn on terrain-draped meshes and animated with `TIME`:
  - `selection.gdshader`: The marker under the selected unit: a bevelled gold ring, a
    dashed inner ring, turning chevrons, glow and a drop shadow.
  - `path.gdshader`: The go-to route. Ribbon vertices carry UV (across, distance along),
    which drives a dark-edged core and chevrons that flow toward the destination; black
    vertices mark waypoint pips with a radial UV.
  - `destination.gdshader`: The route's end: a ring in the route colour, four inward
    chevrons, an outward ripple, and a centre dot (a cross for an attack).
- `ScatterRenderer`: Batches chunk props into `MultiMesh` instances shared across the
  three wrap copies:
  - Deduplicates GPU textures across GLB models via SHA-256 image hashes.
  - Applies hash-stable per-instance thinning (`KeepProp` using deterministic 32-bit
    integer mixing of tile, model index, and float coordinates) to sustain high
    framerates on large maps without prop flickering during chunk updates. Exact props
    (cliff rocks and sea stacks) bypass thinning so a wall keeps no gaps.
  - Distance culling with `VisibilityRangeEnd = 34f`.
  - Modulates instance vertex colours for fog darkening (1.0 for visible, 0.55 for
    fogged).

### Mod appearance contract & asset discovery

The presentation contract in `Ariel.Rules` and client catalog in `Ariel.Client.Core`
provide extension points for 3D art:

- `TileAppearance`: Extended record
  `TileAppearance(int Rgb, int TintPercent = 0, int Marks = 0, string? Scatter = null, int ScatterDensity = 0, int Spread = 50)`.
- `TerrainSurface`: Enum defining system and procedural surfaces (`Cliff`, `Seabed`,
  `DeepSeabed`, `Unexplored`).
- `ITileAppearanceService`: Interface offering default methods
  `string? Surface(TerrainSurface surface) => null;` and
  `TileAppearance? Scatter(string feature, string terrain) => null;`. Mods override
  these to specify procedural surface textures and terrain-specific scatter variants
  (e.g. snowy pine trees on tundra/snow forests).
- `GameCatalog.TexturePath(string? id)`: Resolves texture PNGs from
  `<mod>/art/terrain/<name>.png`.
- `GameCatalog.ScatterModels(string? set)`: Discovers sorted `.glb` models from
  `<mod>/art/scatter/<suffix>/*.glb`.
- `GameCatalog.ModelPath(string? id)`: Resolves `<mod>/art/models/<name>.glb`. Units and
  improvements share it. `ImprovementRenderer` treats each top-level node of an
  improvement model as one part. It seats each part upright on the ground at the part's
  offset from the tile centre, or tilts it to the surface when its name starts with
  `ground`. The scene extras `"clear"` value (`tile` by default, or `centre`) decides
  whether scatter props are removed from the whole tile or only from its centre. It
  batches parts into MultiMeshes per model and part, and uses instance colour for fog.
  For each part that is not `ground*` or `nodecal*`, it takes the convex hull of the
  vertices at or below y = 0.06 as the part's footprint. On every rebuild it drapes all
  footprints into one transparent mesh (`shaders/ground_decal.gdshader`): a fan over the
  hull grown by a margin, then two feathered rings that fade to zero alpha. Every vertex
  is seated on the ground height, with a lift that grows with slope, and is tinted dark
  earth times the fog shade. Footprints whose centre is on water are skipped. The map
  stats report its size as `improvement_ground`.
