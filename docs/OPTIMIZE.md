# Performance and Optimization Log

This document provides instructions for executing operational benchmarks and profiling
workloads, followed by a chronological record of performance optimizations implemented
across the codebase.

______________________________________________________________________

## Benchmarking and Profiling Instructions

### Operational Benchmark Workloads

Benchmarks are executed via `mise run benchmark` with flags selecting specific
scenarios:

```sh
# 1. Quick startup check (standard world, seed 42, 4 players)
mise run benchmark -- --quick

# 2. Expanded startup check (standard and gigantic worlds, seeds 1, 42, 987654, 4 players)
mise run benchmark -- --startup

# 3. World generation and session startup (isolates generation and session start, skips catalog rebuilds)
mise run benchmark -- --world

# 4. Operational turn and AI workloads (8-player game, 99-turn preparation, turn-100 decisions)
mise run benchmark

# 5. Lockstep state hash (fresh gigantic world, then standard 8-player game at turn 100)
mise run benchmark -- --hash

# 5b. State copy for AI forks (standard 8-player game at turn 100)
mise run benchmark -- --clone

# 5c. What a turn allocates, by type (same game, turns 100-104)
mise run benchmark -- --allocations

# 6. Whole AI turns on a gigantic world (8 players, turns 21-30 timed, final hash printed)
mise run benchmark -- --gigantic

# 7. Borders phase on the standard 8-player game at turn 100 (hashes before and after printed)
mise run benchmark -- --borders
```

#### Workload Descriptions

- **`--quick`**: Loads the catalog once, performs paired serial/preparation catalog
  rebuilds, generates a standard world (seed 42), starts the session, founds a city, and
  measures cold/warm production queries.
- **`--startup`**: Performs paired serial/preparation catalog rebuilds, then measures
  world generation, session startup, city founding, and production choices across
  standard ($84 \\times 52$) and gigantic ($200 \\times 120$) worlds for seeds 1, 42,
  and 987654.
- **`--world`**: Loads the catalog once and focuses exclusively on world generation
  (plot allocation, terrain, rivers, features, bonuses, goodies) and `GameSession.Start`
  (including initial opponent AI setup) across standard and gigantic maps for seeds 1,
  42, and 987654. It skips catalog rebuilds, founding, and turn simulation.
- **Default (no flag)**: Runs multi-turn simulation benchmarks, including the 50-city
  turn workload and the 8-player scenario with turn-100 AI decision evaluation
  (`decisions.RunAi()`).
- **`--hash`**: Times 100 `Simulation.ComputeHash` calls on a fresh eight-player
  gigantic world, then on an eight-player standard world played to turn 100, and reports
  time, allocated bytes and gen-2 collections per hash.
- **`--clone`**: Times 50 `GameState.Clone` calls on an eight-player standard world
  played to turn 100, the part of each spent copying extension components through their
  JSON contract, and five whole turns to set both against.
- **`--allocations`**: Plays the same game through turns 100-104 and lists the 40 types
  that allocate the most per turn, from the runtime's allocation samples. It names
  types, not call sites.
- **`--gigantic`**: Plays an eight-player AI game on a gigantic world, times turns
  21-30, and reports time and allocated bytes per turn, gen-2 collections, and the final
  state hash, which must not change under a pure optimization.
- **`--borders`**: Plays the standard eight-player game to turn 100, then times the
  `cities:borders` phase (culture spread, plot ownership and work assignment) on fresh
  copies of that state, printing the state hash before and after.

### Profiling and Diagnostic Tracing

#### Startup Phase Tracing

To inspect elapsed timings for mod discovery, assembly loading, sidecar parsing,
validation, canonical hashing, world generation stages, and starting positions:

```sh
ARIEL_TRACE_STARTUP=1 mise run start:game
# Or with the benchmark harness:
ARIEL_TRACE_STARTUP=1 mise run benchmark -- --quick
# Whole client launches on a private display, timed from process start to each mark
# (catalog loaded, world built, in-game screen, first map refresh, capture), median of runs:
ARIEL_TRACE_STARTUP=1 mise run benchmark:launch -- --runs 3 -- --stage map --world tiny \
    --screenshot /var/tmp/ariel/shots/m.png --frames 3
```

`benchmark:launch` prints which display it used. On `weston` the client renders on the
GPU; on `xvfb` (the fallback, or `ARIEL_DISPLAY=xvfb`) it renders on llvmpipe
(software), so the marks after the first map refresh measure software rendering (see
Pass S1). Numbers recorded under llvmpipe are not comparable with GPU ones. Every launch
timing recorded in this file under Xvfb is an llvmpipe one: to compare with it, run with
`ARIEL_DISPLAY=xvfb`.

#### Renderer Rebuild Tracing

To trace Godot renderer stage timings (snapshot capture, worker mesh generation, native
array packing, surface uploads, and scatter planning/rebuilds):

```sh
mise run build:game
mise exec -- godot-mono --path src/Ariel.Godot -- --stage map --world tiny --seed 1 --opponents 0 --trace-performance
```

The `--` separates Godot arguments from game runtime arguments.

#### Turn Profiler

To see where a long AI game's time goes, by turn system, AI planner, AI seam, command
and kernel step, with a per-turn curve:

```sh
# One game, profiled: report on stderr, files in the directory.
mise run ai:play -- --seed 3 --players 4 --turns 100 --profile /tmp/ariel/profile
# The same switch as an environment variable; ai:eval writes one profile per sample.
ARIEL_PROFILE=/tmp/ariel/profile mise run ai:play -- --seed 3 --turns 100
ARIEL_PROFILE=/tmp/ariel/eval-profile mise run ai:eval -- --seeds 1 --turns 100
# A later start, to reach late-game rules within 100 turns.
mise run ai:play -- --seed 3 --players 4 --turns 100 --era foundation:era_industrial --profile DIR
# Continue a saved late game for 40 more turns, profiled, and write where it ended.
mise run ai:play -- --load /tmp/ariel/ai330.json --turns 40 --profile DIR --save /tmp/ariel/out.json
```

The run prints `final turn T hash H` on stderr, so two builds continuing the same save
can be compared by hash as well as by their final saves (`mise run check:desync-diff`).

A host attaches a `SimulationProfiler` to `Simulation.Profiler`; nothing is measured,
read or allocated without one, and a profiled game plays exactly as an unprofiled one
(tests in `SimulationProfilerTests` and `AiPlannerTests`). The directory receives:

- `report.txt`: the run's wall time, allocation and collector pauses, the per-turn curve
  (first recorded turn, turn 10, every 25th, the last), then every entry sorted by cost:
  kind, total ms, calls, mean µs, MiB allocated by the measuring thread, id.
- `totals.csv`: the same entries, unrounded.
- `turns.csv`: one row per advance
  (`turn,wall_ms,systems_ms,ai_ms,allocated_bytes, gc_pause_ms,gen2,cities,units`). A
  row is the rollover into that turn plus that turn's AI moves; the first row includes
  JIT compilation.
- `turn-entries.csv`: every entry's calls, ms and bytes per turn, for finding what
  grows.

How to read the kinds: `TurnSystem` is each registered system by id (a player-interval
system counts one call per player); `AiPlanner` is each planner by id, per player;
`AiSeam` is each valuer and production wish source inside a planner; `Command` is each
top-level command type; `Rule` is a shared rules step nested inside its callers
(`modifiers:collect`, `world:sight_recompute`, `relations:discover_contacts`); `Kernel`
is the AI waves as a whole (`kernel:ai_turns`, wall time), their parallel planning
(`kernel:wave_plan`), direct turns, forks, commits and speculation bookkeeping, and
`kernel:state_hash`, which is the harness hashing each turn (lockstep peers pay it too).
Entries are inclusive and summed over every thread they ran on: AI planners, seams and
the commands AI players issue also run on parallel forks, and a wave's commit replays
those commands, so those sums are processor time and can exceed the wall time. A `Rule`
entry can also nest inside itself: a city's `modifiers:collect` that gathers a player
ledger counts the inner collection twice under the same id, so a `Rule` total is an
upper bound on that step's own cost.

`mise run benchmark` has no profiler switch. Profile with `ai:play` or `ai:eval`.

### Controlled Measurement Methodology

To ensure repeatable and reliable performance comparisons:

1. **Release Builds**: Always measure Release configurations
   (`dotnet build --configuration Release`).
2. **Disable Tiered JIT Transition Effects**: Set `DOTNET_TieredCompilation=0` so short
   microbenchmarks avoid dynamic tier-0 to tier-1 recompilation jitter:
   ```sh
   env -u ARIEL_TRACE_STARTUP DOTNET_TieredCompilation=0 mise run benchmark -- --world
   ```
   Short `ai:play` loads (8 turns after a save) are just as sensitive: hot methods reach
   tier 1 at different turns from run to run, and with `DOTNET_PROCESSOR_COUNT=1` much
   later, so a single-threaded planner can differ by 30% between two identical runs and
   by 3× between the parallel and one-processor runs (Pass 25). Compare planners and
   rules with `DOTNET_TC_CallCountingDelayMs=0` (tier-up at once, flat per-turn curves)
   next to the default, and prefer allocation, which tiering does not move.
3. **Disable Active Tracing**: Opt-in traces (`ARIEL_TRACE_STARTUP=1` or verbose
   loggers) introduce I/O overhead. Disable them during timing comparisons.
4. **Warmup and Sampling**: Use at least one warmup iteration followed by multiple
   sequential sample runs (typically 3 to 5 runs), reporting the median of medians
   rather than isolated runs.
5. **Exact Hash Verification**: Every benchmark must assert bit-for-bit determinism.
   Content SHA-256 hash, generated plot/RNG hash, session hash, and founded state hash
   must match the baseline across all samples.
6. **Allocation Tracking**: Track managed bytes using `GC.GetTotalAllocatedBytes(true)`,
   which queries precise runtime allocation counters without triggering a forced garbage
   collection.

______________________________________________________________________

## Chronological Optimization Timeline

```
[Pass 1: Oct 17, 2026] Engine Invalidation, Content Hashing, & Off-Thread Terrain
                       (Commit: 821d3a1)
       │
       ▼
[Pass 2: Oct 17, 2026] AI Multithreading & Speculative Parallel Waves
                       (Commits: d6d73ab, 0685342, b81909f, 4282ff6, f064004, 482ecc4)
       │
       ▼
[Pass 3: Oct 17, 2026] AI Serial Work Reduction & Spatial Indexing
                       (Commits: c339ee2, e6239f8, da5fa32, 9ff9998, 193567e, 3dc5495)
       │
       ▼
[Pass 4: Oct 17, 2026] World Generation Geometry & River Traversal
                       (Commit: 7b12754)
       │
       ▼
[Pass 5: Oct 18, 2026] Idle CPU: Terrain Ray Pick Caching & Unit Height Sampling
                       (Commit: 47b932f)
       │
       ▼
[Pass 6: Oct 18, 2026] Startup Latency: Theme Overlap & Lazy Content Hash
                       (Commit: 7f865e4)
       │
       ▼
[Pass 7: Oct 26, 2026] HUD Invalidation on Clicks & In-Place Panel Updates
                       (Commits: 877fb7a, 70ab679, 003cd30, 1ad1904, 4b6fd9d)
       │
       ▼
[Pass 8: Nov 11, 2026] Lockstep State Hash Without Copies
                       (Commits: a17020e, 4c63893)
       │
       ▼
[Pass 9: Nov 11, 2026] AI Threat Grid Reuse
                       (Commit: 4cb9780)
       │
       ▼
[Pass 10: Nov 11, 2026] Culture Reach Cached Across a Batch of Plots
                        (Commit: 4eb56de)
       │
       ▼
[Pass 11: Nov 12, 2026] Work Reassigned Only Where Borders Move
                        (Commit: reassign work only where borders move)
       │
       ▼
[Pass 13: Nov 22, 2026] Turn Profiler and Long AI Game Costs
                        (Commits: 5016ba5 .. 8c23637)
       │
       ▼
[Pass 17: Nov 23, 2026] City Ledgers Kept Across Writes
                        (Commits: 19663fc5 .. b2f834ca)
       │
       ▼
[Pass 18: Nov 23, 2026] The Per-Player Turn Chain Declared
                        (Commits: bbdb6759 .. e3f3b182)
       │
       ▼
[Pass 19: Nov 23, 2026] AI Military Planning
                        (Commits: 2674fe14 .. 3055c377)
       │
       ▼
[Pass 21: Nov 23, 2026] Content Amendments & Mixed Commerce Layouts (Cost Check)
       │
       ▼
[Pass 22: Nov 24, 2026] Late-Game Turns: Shared Read Spans and Kept Answers
                        (Commits: 2f2c6ac8 .. b788e312)
       │
       ▼
[Pass 25: Nov 26, 2026] The Great Person Planner and the Parallel-Run Rise
                        (Commits: 6c2ef3de .. a7a47262)
       │
       ▼
[Pass 31: Dec 2, 2026] Incremental Sight
                       (Commits: c46ae0d7 .. 4adaf7a2)
       │
       ▼
[Pass 32: Dec 2, 2026] Once-a-Turn Map Systems
                       (Commits: 2ff36197 .. 89eccae4)
       │
       ▼
[Pass 33: Dec 2, 2026] The Lockstep Hash Without the Reorder
                       (Commits: fb04b3e9 .. 09cc2da9)
       │
       ▼
[Pass 34: Dec 2, 2026] Cheaper Ledger Rebuilds (Shared Network Floods)
                       (Commits: 509a41ce .. 40d4d297)
       │
       ▼
[Pass 35: Dec 2, 2026] Barbarian Behaviour
                       (Commits: 0dd19d83 .. 86c7dd55)
       │
       ▼
[Pass 36: Dec 2, 2026] The Civics and Research Planners
                       (Commits: 294ba3af .. 95baf029)
       │
       ▼
[Pass 37: Dec 3, 2026] City Work Choice and Growth (Cheaper Plot and City Answers)
                       (Commits: ecd39bfe .. a2c39d4d)
       │
       ▼
[Pass 38: Dec 3, 2026] Unit Calculations and the Military Planner's Remainder
                       (Commits: 30829fd2 .. 4671df03)
       │
       ▼
[Pass 39: Dec 3, 2026] Kept Plot Yields (City Yields Measured, Not Kept)
                       (Commits: 3188c7a7 .. fd367a25)
       │
       ▼
[Pass 40: Dec 3, 2026] Doomed AI Work (Searches and Commands Bound to Fail)
                       (Commits: 468f8405 .. 24fd83ce)
       │
       ▼
[Pass 41: Dec 3, 2026] Owner Stamps at Eight Players (Measured, Not Built)
                       (Commits: documentation only)
       │
       ▼
[Pass 42: Dec 3, 2026] Production Choice, Idle Caravans and Worker Checks
                       (Commits: 478fab29 .. fea45d97)
       │
       ▼
[Pass 43: Dec 3, 2026] Own and Global Writers (Declared Sources, Quiet Anger Decays)
                       (Commits: deadac8f .. a1e94d54)
       │
       ▼
[Pass 44: Dec 3, 2026] Bare Requirement Leaves, Irrigation Floods and Worker Previews
                       (Commits: 0dcccf46 .. 9316a314)
       │
       ▼
[Pass 45: Dec 3, 2026] Answers Kept Between Kernel Calls (Measured, Not Built)
                       (Commits: documentation only)
       │
       ▼
[Pass 46: Dec 3, 2026] Cheaper Building Ledger Recomputes (Replacers, Built Lines, Floods)
                       (Commits: 61566f1d .. 07dd3cd7)
       │
       ▼
[Pass 47: Dec 3, 2026] Cheaper Unit Moves (Boarding Checks, Observer Listing, Self-Check)
                       (Commits: a4d51ad6 .. 291d7d53)
       │
       ▼
[Pass 48: Dec 3, 2026] Production Choice's Expansion Check and Bounded Reinforcement Searches
                       (Commits: 0b54e139 .. 8fd9ceff)
       │
       ▼
[Pass 49: Dec 16, 2026] Content Lookup Closures, Modifier Cache Vectors, and City Rating Pre-Warm
                        (Commit: 1a5ede29)
       │
       ▼
[Pass 50: Dec 16, 2026] Once-a-Turn Map Systems (Improvements and Global Warming)
                        (Commit: c40694f7)
       │
       ▼
[Pass 51: Dec 16, 2026] Speculative AI Waves (Fnv1a64 Bookkeeping, Plot Copy Constructor, Warm SightLedger, Narrower Conflicts)
                        (Commits: fc7b9d8b, 7401f678, 22af4b4a)
       │
       ▼
[Pass 52: Dec 16, 2026] Copy-on-Write ModifierSink, CityReadScope Reuse, and Indexed Requirement Loops
                        (Commit: 49b39046)
       │
       ▼
[Pass 53: Dec 16, 2026] Lazy Plot Collections and 8-Player Speculative Wave Analysis
                        (Commit: 9a30c1de)
       │
       ▼
[Pass 54: Dec 16, 2026] Remaining Requirement Loops, CityData.Effect Keys, and Large-Empire Economy
                        (Commit: 5bbe2942)
       │
       ▼
[Pass 55: Dec 16, 2026] HexGrid.Range Struct Enumerator and CityPlanner Desired Garrison Cache
                        (Commit: 1ea88f52)
       │
       ▼
[Pass 56: Dec 25, 2026] Late-Game Turns: Deal Indexing & Pruning, Attitude Tier Fast Path, Strategic Resources, Contact Scan, and Air Interception
                        (Commit: ddabdba3)
       │
       ▼
[Pass 57: Dec 25, 2026] SightLedger Dirty-Team Bitmasks & Visibility Bit-Scans
                        (Commit: 3acf824e)
       │
       ▼
[Pass 58: Dec 25, 2026] Air Interception Distance Guard, Strike Target Reuse, and Military Promotion Short-Circuit
                        (Commit: f87f30f1)
       │
       ▼
[Pass 59: Dec 25, 2026] Per-Player Turn Systems: Zero-City Short-Circuit & Allocation-Free Owner Loops
                        (Commit: 13ab0fef)
       │
       ▼
[Pass 60: Dec 25, 2026] Diplomacy Proposals Private State Domain (`diplomacy:proposals`)
```

______________________________________________________________________

### Pass 1: Engine Invalidation, Content Hashing, and Off-Thread Terrain Preparation

- **Date**: 2026-10-17
- **Primary Commit**: `821d3a1` (*Optimize terrain geometry preparation, content
  hashing, and map invalidation*)

#### 1. Map Renderer Rebuild Reduction

- **Motivation**: `GameSession.Submit` increments `WorldRevision` on every successful
  command, while selection and UI events increment `Revision`. `MapRenderer` was
  rebuilding terrain height fields, signatures, snapshots, and textures even for
  non-world actions (e.g. selection, menu toggles, rejected actions).
- **Changes**:
  - In `src/Ariel.Godot/TerrainRenderer.cs` and `src/Ariel.Godot/MapRenderer.cs`,
    decoupled world terrain refreshes from non-world simulation revisions
    (`RefreshWorld` vs. `RefreshOverlay`).
  - Keyed terrain snapshot and signature rebuilds strictly on
    `GameSession.WorldRevision`.
  - Non-world actions (Tab, Escape, selection changes) no longer trigger terrain
    rebuilds.
  - Uploaded overlay marks (`tileB`) once after overlay generation without touching land
    geometry.
- **Measurements**:
  - Tested on tiny world with 117 terrain chunks under Vulkan Forward+ via 20 UI actions
    (10 Tab, 10 Escape):
    - **Terrain stage rebuild time**: dropped from **8.00 ms median** (2–14 ms range) to
      **0.00 ms** (zero snapshot/signature rebuilds).
    - **Overlay upload**: median 0.11 ms.
    - Token stage medians remained 4.5 ms before vs. 4.785 ms after (confirming terrain
      isolation).

#### 2. Startup Content Hashing Optimization

- **Motivation**: Startup profiling revealed that `ContentDb.Freeze` spent >1.3s
  creating intermediate `JsonElement` syntax trees for each definition and serializing
  full canonical JSON strings into `Digest` buffers.
- **Changes**:
  - In `src/Ariel.Core/Content/ContentDb.cs`, serialized content definitions as UTF-8
    byte fragments using a custom `HashDefinition` converter, eliminating intermediate
    `JsonElement` allocations while preserving runtime type dispatch and root writer
    depth.
  - In `src/Ariel.Core/Game/CanonicalJson.cs`, modified `Digest` to stream canonical
    UTF-8 directly into `ArrayBufferWriter<byte>` and hash the span directly, avoiding
    intermediate string allocations, UTF-8 decodes, and UTF-8 re-encodings.
- **Measurements**:
  - Measured across 20 catalog rebuilds
    (`ARIEL_TRACE_STARTUP=1 mise run benchmark -- --quick`):
    - **Catalog hash/freeze median**: fell from 365.31 ms to 266.43 ms (**27.1%
      reduction**).
    - **Total freeze median**: fell from 397.75 ms to 284.36 ms (**28.5% reduction**).
    - **Per-build memory allocations**: fell from 315.61 MiB to 257.35 MiB (**58.26 MiB
      / 18.5% reduction**).
    - **First catalog load**: fell from 2,568 ms to 2,099 ms median (**18.3%
      reduction**).
    - Content hash remained exactly bit-for-bit identical
      (`D2A65A5162647FA8CA9D3837EC5666C6283B9682EA1AD8FB17F0DD1204DE948E`).

#### 3. Off-Thread Terrain Geometry Preparation

- **Motivation**: `TerrainRenderer.RebuildWorld` spent significant main-thread time
  converting raw mesher vertex, normal, UV, and index data into Godot surface arrays.
- **Changes**:
  - In `src/Ariel.Godot/TerrainRenderer.cs`, parallelized ground, water, and river
    surface preparation across worker threads inside the existing `Parallel.For` loop
    using `SurfaceData` and `PreparedChunk` records.
  - Workers compute vertex positions, normals, UVs, colors, wet masks, and front-face
    indices concurrently.
  - The main thread exclusively handles native `Godot.Collections.Array` packing,
    `ArrayMesh` construction, material assignments, and scene tree node updates.
  - Gated diagnostic stopwatches and per-chunk logging behind `MapRenderer.LogTimings`.
- **Measurements**:
  - Measured across 3 runs on huge world (672 chunks, seed 1, zero opponents):
    - **Main-thread managed preparation**: dropped from **205.81 ms to 0.00 ms** (moved
      to workers, totaling 468.95 ms summed worker intervals).
    - **Terrain total time**: decreased from 1,932.71 ms to 1,792.75 ms (**139.96 ms /
      7.2% reduction**).
    - **Map refresh total**: decreased from 2,147.20 ms to 1,944.26 ms (**9.5%
      reduction**).
    - Native array packing and surface upload remained 124.28 ms before vs. 147.55 ms
      after.
    - Record-sequence SHA-256 matched identically
      (`B53018458D3645BBAFB800D73968D4401FF687B15CCE56A087403C1766F9E05B`).

______________________________________________________________________

### Pass 2: AI Multithreading and Speculative Parallel Turns

- **Date**: 2026-10-17
- **Primary Commits**:
  - `d6d73ab`: *Parallelize read-only candidate scoring in the standard AI planners*
  - `0685342`: *Run independent AI turns in speculative parallel waves*
  - `b81909f`: *Track complete unit mutations in speculative turns and bound
    concurrency*
  - `4282ff6`: *Document AI multithreading performance results*
  - `f064004`: *Invalidate speculative plans after global entity changes*
  - `482ecc4`: *Document AI multithreading architecture and safety invariants*

#### Architecture and Safety Invariants

1. **Intra-Planner Parallel Candidate Scoring**:
   - `ParallelScoring.Select` in `SitePlanner`, `CityPlanner`, `ResearchPlanner`,
     `WorkerPlanner`, `MilitaryPlanner`, and `AttackPlanner` evaluates independent
     read-only candidate items concurrently across worker threads above candidate
     thresholds.
   - Candidates are scored without mutating simulation state or drawing from
     `Simulation.Rng`. Results sort deterministically by score with ordinal/entity ID
     tie-breaking.
   - Scoring runs serially during speculative turns (`Simulation.IsParallelAiTurn`) to
     prevent threadpool oversubscription.
2. **Read-Only Query Memoization**:
   - `[ThreadStatic] CityReadScope` caches building activity, power status, and
     modifiers during citizen allocation.
   - `ResourceNetwork.Modes` evaluates transport connections lazily per query.
   - `INavalBlockadeService.BlockadedTiles` resolves blockaded water plots once per
     query rather than per plot.
3. **Fast In-Memory State Cloning**:
   - `GameState.Clone()`, `Plot.Clone()`, and `ExtensionState.Clone()` produce
     independent simulation copies for `Simulation.ForkSpeculative()` without full-save
     canonical normalization.
4. **Wave-Based Speculative Parallel Turns**:
   - `Simulation.RunAi()` delegates to `AiTurnSpeculator`, partitioning uncommitted AI
     players into speculative waves.
   - Player $p_0$ plans directly against the authoritative simulation; players $p_1
     \\dots p\_{m-1}$ plan concurrently on isolated state forks.
   - Plans commit sequentially in ascending `Player.Id` order by replaying recorded
     `GameCommand` sequences against authoritative state.
5. **Safety and Conflict Guards**:
   - **Active Mutation Footprint**: Plans conflict if any tile in an earlier player's
     active mutation footprint (unit moves, city founding/capture/razing, border
     changes, improvements, routes) lies within 5 hexes (`ActiveFootprintRadius = 5`) of
     a candidate plan's footprint. Moving settlers and explorers expand footprints by
     radius 3.
   - **Global Entity-Aggregate Protection**: Changes to entity counters (`NextCityId`,
     `NextUnitId`), entity membership/ownership, unit health/XP/promotions, city
     buildings/population/extensions, or power inputs trigger global entity-aggregate
     conflicts for subsequent plans in the wave.
   - **RNG and Diplomacy Consistency**: Rejects plans if RNG draws or team war relations
     diverge.
   - **Fingerprint Verification**: Plan commit verifies that pre/post-command RNG
     streams and state digests match the fork execution.

#### Measurements and Results

- **Fifty-City Turn (turn 2, 50 cities)**:
  - Baseline execution: **83,120.65 ms** (~83.1 s).
  - Multithreaded execution: **2,139.04 ms** (~2.14 s).
  - Improvement: **97.43% reduction (38.86× speedup)**.
- **8-Player Preparation Benchmark (99 turns setup)**:
  - Baseline execution: exceeded 90 minutes of CPU time without completing (terminated).
  - Multithreaded execution: completed in **231,096.19 ms** (3 minutes 51.10 seconds).
- **Turn-100 `RunAi()` Decisions (8 players, 41 cities, 114 units)**:
  - Execution time: **1,802.43 ms** (no baseline available due to baseline timeout).

______________________________________________________________________

### Pass 3: AI Serial Work Reduction and Spatial Indexing

- **Date**: 2026-10-17
- **Primary Commits**:
  - `c339ee2`: *Reuse AI planning calculations and index spatial queries*
  - `e6239f8`: *Reuse exact AI paths within unchanged planning segments*
  - `da5fa32`: *Prune rejected AI choices and reuse candidate eligibility*
  - `9ff9998`: *Cache sight levels within each visibility recomputation*
  - `193567e`: *Retain AI strategic goals and safe civilian destinations*
  - `a295bf0`: *Validate AI isolation and intent replay across independent games*
  - `3dc5495`: *Document AI serial optimization architecture, cache boundaries, and
    benchmark limits*

#### Architectural Work Reductions

1. **Calculation Reuse**: `AiContext.Segment` memoizes unit role counts, queued
   production counts, city views, production eligibility, nearest-city queries, and
   campaign targets across unchanged planning segments.
2. **Path Query Reuse**: `AiContext.FindPath` caches exact queries up to $\\min(256,
   \\max(1, \\text{units}) \\times 8)$ entries per segment. `PathfindingService`
   combines cost and parent maps into a single local table, eliminating dictionary
   growth allocations.
3. **Candidate Pruning**: Wonder budgets and worker prerequisite filters skip candidate
   evaluations and yield previews; `AiOptions.Best` selects top legal candidates without
   allocating sorted ranking lists.
4. **Visibility Memoization**: `VisibilityService.Recompute` caches directional terrain
   sight levels per plot and team water sight in call-local arrays and dictionaries.
5. **Spatial Indexing**: Tile-bucket threat strength grids (`ThreatStrength`) replace
   repeated whole-map enemy unit scans; settlement exclusion masks and nearest-city
   distance fields replace per-candidate city distance scans.
6. **Strategic Goal Retention**: Unchanged civics and primary land campaigns are
   retained for up to 3 turns; valid settler and worker travel destinations are retained
   for up to 12 turns.

#### Measurement Status

- Operational gains were verified through algorithmic inspection of removed scans,
  sorts, allocations, and re-evaluations. Dedicated before-and-after wall clock
  benchmark tables were not recorded for these serial commits (documented as unmeasured
  runtime gains in `tools/Ariel.Benchmarks/README.md`).

______________________________________________________________________

### Pass 4: World Generation Geometry and River Traversal

- **Date**: 2026-10-17
- **Primary Commit**: `7b12754` (*Optimize world generation geometry and river
  traversal*)
- **Baseline Revision**: `fc7e514df97345fdda5d861be7dacac626e011c3`

#### Implementation Changes

1. **Hexagonal Grid Intervals (`src/Ariel.Core/HexGrid.cs`)**:
   - Replaced sorted range tree construction with direct enumeration of row intervals
     (`RangeRows`, `RangeColumns`).
   - Each row produces clipped column intervals in ascending tile order.
   - Wrapped intervals split at the seam; full-width intervals emit each column once;
     intermediate arithmetic uses `long` to prevent radius overflow.
   - `HexGrid.Neighbors`: Skips the per-query `HashSet` deduplication when geometry
     ensures directions cannot produce duplicate tiles (retained for wrapped maps of
     width 1 or 2).
2. **River Traversal Deduplication (`src/Ariel.Rules/World/ContinentsGenerator.cs`)**:
   - River drainage generation terminates early upon reaching an already drawn drainage
     suffix, as each tile has a single parent.
   - A generation-local bitmap records completed paths.
   - Bounded direction loops replace captured LINQ closures for each river edge.
3. **Harness & Verification (`tools/Ariel.Benchmarks`,
   `tests/Ariel.Tests/HexGridTests.cs`)**:
   - Added `--world` benchmark option for isolated world generation and session startup
     timings.
   - Added independent breadth-first range verification tests covering bounded, wrapped,
     narrow, and single-row maps.

#### Benchmark Measurements

Controlled comparison settings: Fedora 44 x64, Intel Core i7-7700HQ, .NET SDK 10.0.401,
`DOTNET_TieredCompilation=0`, 4 players, east–west wrapped map. Values report medians of
three process medians.

##### 1. World Generation Workload

*Includes plot allocation, terrain, rivers, features, bonuses, and goodies. Excludes
catalog rebuilds, player setup, and AI.*

| World                |   Seed | Before ms | After ms | Time Delta | Before MiB | After MiB | Allocation Delta |
| :------------------- | -----: | --------: | -------: | ---------: | ---------: | --------: | ---------------: |
| **Standard 84×52**   |      1 |     69.97 |    54.98 | **-21.4%** |      11.99 |      6.34 |       **-47.1%** |
| **Standard 84×52**   |     42 |     63.46 |    54.03 | **-14.9%** |      11.85 |      6.33 |       **-46.6%** |
| **Standard 84×52**   | 987654 |     61.72 |    46.60 | **-24.5%** |      12.69 |      6.35 |       **-50.0%** |
| **Gigantic 200×120** |      1 |    311.04 |   309.79 |  **-0.4%** |      58.84 |     35.15 |       **-40.3%** |
| **Gigantic 200×120** |     42 |    320.29 |   377.74 |     +17.9% |      59.77 |     35.18 |       **-41.1%** |
| **Gigantic 200×120** | 987654 |    402.11 |   364.39 |  **-9.4%** |      60.00 |     35.33 |       **-41.1%** |

*Note: Gigantic seed 42 wall-clock increase reflected host scheduling and CPU
contention; allocation reduction remained uniformly ~41%.*

##### 2. Full Session Startup Workload

*Includes generation, player setup, starting site selection, and initial opponent AI.*

| World                |   Seed | Before ms | After ms | Time Delta | Before MiB | After MiB | Allocation Delta |
| :------------------- | -----: | --------: | -------: | ---------: | ---------: | --------: | ---------------: |
| **Standard 84×52**   |      1 |    244.93 |   322.63 |     +31.7% |     100.97 |     91.38 |        **-9.5%** |
| **Standard 84×52**   |     42 |    250.68 |   242.86 |  **-3.1%** |      83.04 |     74.10 |       **-10.8%** |
| **Standard 84×52**   | 987654 |    247.86 |   244.10 |  **-1.5%** |      95.50 |     85.24 |       **-10.7%** |
| **Gigantic 200×120** |      1 |   1467.85 |  1339.56 |  **-8.7%** |     279.27 |    241.28 |       **-13.6%** |
| **Gigantic 200×120** |     42 |   1253.19 |  1091.04 | **-12.9%** |     288.90 |    250.10 |       **-13.4%** |
| **Gigantic 200×120** | 987654 |   1215.94 |  1127.57 |  **-7.3%** |     294.62 |    255.57 |       **-13.3%** |

##### Correctness and Determinism

- Content hash matched baseline:
  `58BF65EEC063C432AF274B66DC6400087BFFED318F955AF7121F89A1010F6008`.
- Generated plot/RNG hashes (standard: seeds 1, 42, 987654; gigantic: seeds 1, 42,
  987654):
  - `F6436E2BE45A3B35585BA2A6535BF37EEB421AA27533A3CF2C1C19DED6575E68`
  - `2B182D6951E35D73E6AA2731FCB16608EAABA3E8E252E1E8516D74A801AAAD31`
  - `3B64D6B8A97CED32F2C7B34C668C4DE4D4061EB6AE384E0A34039F6B3428F526`
  - `0282F40B80F873E914539A92F63CC3BDAFDB8885C68914DF6650120F66BD599C`
  - `08EA1DAA7B56715204DAFF29AA462308EEFCF9CF0318A8B2F58946422D0B5FBB`
  - `0A63FED13BBADAF6F0818E15DFA17FEE1AB9B78E0E7C44D6BDFC5B5BD43DE5E1`
- Session hashes matched baseline in identical order:
  - `46F651468826615C`, `D90B5CF7C47CD23D`, `46DFA66041914FFE`, `CDFD92CD292B0C64`,
    `1AD5F7CBE2AF0F16`, `BD3C3D8FE93FB0FB`.

______________________________________________________________________

### Pass 5: Idle CPU Reduction, Terrain Ray Pick Caching, and Unit Height Sampling

- **Date**: 2026-10-18
- **Primary Commit**: `47b932f` (*Reduce idle CPU by caching terrain picks and skipping
  stationary ground samples*)

#### Root Causes

- Profiling identified two sources of excessive CPU work during stationary idle
  gameplay.
- First, `GameView.HoveredHex` executed terrain ray picking every frame with a
  stationary pointer.
- Second, `UnitActor.UpdateGroundPose` evaluated two identical terrain height queries
  every frame for each stationary unit.
- A 10-second .NET sampled-thread-time trace before the change attributed about 23% of
  sampled thread time to the call `TerrainRay.Pick` Below.
- This trace value measures sampled thread time, not the percentage of total process
  CPU.

#### Implementation Changes

1. **Terrain Pick Caching (`src/Ariel.Godot/GameView.cs`)**:
   - The engine now caches the terrain pick result.
   - The cache key stores pointer coordinates, camera transform, camera FOV, viewport
     size, world revision, UI interception state, and forced hover.
   - When one of these input properties changes, the view recomputes the ray pick.
   - When the session revision changes, hover descriptions and move previews still
     update.
2. **Stationary Ground Pose Sampling (`src/Ariel.Godot/UnitActor.cs`)**:
   - In `src/Ariel.Godot/UnitActor.cs`, `UpdateGroundPose` inspects procedural motion
     (`Shake` and `Lunge`).
   - When procedural motion is zero, the method avoids height difference computation.
   - Unit animation and the 60 FPS target frame rate remain unchanged.

#### Measurements and Evidence

- The team collected measurements on Godot Vulkan Forward+ with an NVIDIA GeForce GTX
  1050 Ti.
- The test environment ran a standard map with default seed 1 in a stationary 1280x720
  window.
- Each sample recorded process `utime+stime` from `/proc/PID/stat` over 10 seconds after
  startup.
- The values are normalized to one CPU core.
- Process CPU utilization decreased from 38.8% before the change to 18.8% after the
  change.
- The engine maintained approximately 60 FPS in both runs.
- These values represent single local samples.
- They do not constitute a controlled benchmark or a guaranteed reduction on other
  hardware.

#### Validation

- The command `dotnet build src/Ariel.Godot` completed with zero warnings and zero
  errors.
- The command `mise run test` passed 1,315 tests (37 Core, 147 Mod, and 1,131 Engine
  tests).
- The default test run excludes end-to-end tests and extractor tests.
- The change added no new automated tests.
- The team performed no interactive regression tests and no GPU profiling.

______________________________________________________________________

### Pass 6: Startup Latency through Theme Overlap and a Lazy Content Hash

- **Date**: 2026-10-18
- **Primary Commit**: `7f865e4` (*Cut cold startup to 3.6 s by overlapping the catalog
  and caching the skin*)

#### Implementation Changes

1. **Theme Painted While the Catalog Loads (`src/Ariel.Godot/Main.cs`)**:
   - The automatic startup paths (headless, `--screenshot`, `--fps-probe`,
     `--skip-mod-manager`) call `BeginModStartup()` before
     `Ui.InstallTheme(GetWindow())`.
   - The 2.3-2.7 s procedural brass-theme painting therefore runs while the catalog
     loads on the thread pool, instead of strictly after it.
   - The interactive path keeps the original order because `BeginModStartup()` opens the
     mod manager, which builds `Control` nodes immediately and needs the theme installed
     first.
   - A startup that fails before the load begins (no usable mods, a damaged mod profile,
     an invalid selection) skips the theme: it has already queued its own quit, and
     painting would only delay the exit by about 2.7 s.
2. **Lazy, Prefetched Content Digest (`src/Ariel.Core/Content/ContentDb.cs`,
   `src/Ariel.Client.Core/GameCatalog.cs`)**:
   - `Freeze()` no longer computes the SHA-256 digest inline. It captures the definition
     array for the digest input under the `content hash input` trace phase, assigns a
     fresh `Lazy<string>` (`LazyThreadSafetyMode.ExecutionAndPublication`), then freezes
     the registries under `registry freeze`.
   - `ContentDb.ContentHash` is computed on first read under its own `content hash`
     trace phase. Registry enumeration order is ordinal before and after the freeze, so
     the digest is byte-identical; the content-hash test literals in
     `tests/Ariel.Tests/ContentHashTests.cs` pass unchanged.
   - `ContentDb.PrefetchContentHash()` starts the digest on the thread pool, and
     `GameCatalog.Load` calls it once content is frozen. Freezing itself still never
     spawns background work, so tests and benchmarks that build catalogs directly stay
     single-threaded.

#### Measurements

- Machine: Fedora 44 x64, 8 cores, NVIDIA GeForce GTX 1050 Ti, .NET SDK 10.0.402, Debug
  build.
- Command:
  `ARIEL_TRACE_STARTUP=1 godot-mono --path src/Ariel.Godot -- --stage setup --screenshot /tmp/shots/a-after.png`,
  timed from process start to the `screenshot ...: Ok` line, one launch at a time with
  `sleep 20` between launches.
- **Before**: theme 2,272.73 ms; `catalog load` 2,372.03 ms (content freeze 1,218.14 ms,
  of which 1,156.39 ms was the inline digest); total **8.60 s**, **8.69 s** (median 8.65
  s, traced run 7.50 s).
- **After**: theme 2,703.18 ms, now overlapping the catalog; `catalog load`
  1,454.04-1,557.93 ms (registry freeze 83.86-114.02 ms, digest 1,379.27-1,409.88 ms on
  the thread pool); total **6.19 s**, **6.38 s**, **6.50 s** (median 6.38 s, traced run
  6.23 s).
- Cold launch is about 2.3 s shorter (-26%). The theme painting is roughly 0.4 s slower
  while the catalog's worker threads run, which the overlap absorbs.
- The interactive mod-manager path gains nothing: it still paints the theme serially
  before the mod manager appears.

#### Validation

- `dotnet build Ariel.slnx -c Debug --no-restore` completed with zero warnings and zero
  errors.
- `mise run test` passed 1,297 tests (37 content-import, 122 core, and 1,138 mod tests).
- Setup-screen screenshots are byte-identical across runs of one build. Between the old
  and new order, 0.55% of pixels differ, confined to thin plate strokes and glyph edges
  (maximum channel delta 55); layout, colours and text are unchanged.
- The changes added no new automated tests, and no E2E, extractor, world-generation, or
  benchmark runs were performed.

#### Painted Skin Texture Cache

- All 109 skin textures (27 plate frames, 34 icons, 3 backdrop layers, 45 scrape-overlay
  layers) are written to `user://skin-cache/v1/x1/` as PNGs by the launch that paints
  them, and loaded from there by every later launch. Keys are FNV-1a hashes of the paint
  inputs, and `SkinCache.Version` has to be bumped whenever the painting changes.
- Measured with
  `ARIEL_TRACE_STARTUP=1 godot-mono --path src/Ariel.Godot -- --stage setup --screenshot /tmp/shots/s.png --frames 3`,
  one launch at a time with `sleep 30` between launches:
  - **Theme**: cold **2,845.28 ms**, **2,892.56 ms**, **2,907.31 ms** (2,829.6-2,883.9
    ms of it inside `SkinCache`); warm **130.69 ms**, **136.67 ms**, **151.64 ms**
    (115.2-131.9 ms inside `SkinCache`), and **343.01 ms** when the cache files were not
    in the page cache (immediately after a build).
  - **Cache on disk**: 524,889 bytes in 109 files.
- End-to-end launch numbers are only worth reading from an unthrottled display. On this
  Wayland session a game window that is not in front renders at about 1 fps, so
  launch-to-screenshot totals from it are frame-quantised and useless: the same build
  measured 5.5-5.9 s both cold and warm. Measure on a virtual X server instead, which
  still reaches the real GPU: `Xvfb :99 -screen 0 1600x900x24 -nolisten tcp &` then
  `DISPLAY=:99 ARIEL_TRACE_STARTUP=1 godot-mono --path src/Ariel.Godot -- --stage setup --screenshot /tmp/shots/s.png --frames 3`
  - **Launch to screenshot**, same command on `DISPLAY=:99`: original code **6,390 ms**;
    this build with an empty `skin-cache` **5,180 ms** (theme 2,757.22 ms painted,
    `catalog load` 1,299.25 ms); this build with a warm `skin-cache` **3,560 ms** (theme
    135.45 ms loaded, `catalog load` 1,158.49 ms). So the whole startup work landed
    **6.39 s -> 3.56 s (-44%)**, of which the texture cache is the last 1.6 s.
  - The cache saves less than the 2.62 s it removes from the theme because painting
    already overlaps the catalog load (see the overlap change above), so part of the 2.9
    s was being hidden.
- Setup-screen screenshots: the painting launch and the pre-cache build are
  byte-identical. A cached launch is byte-identical to the painting one once the scrape
  overlays' tile phase is pinned, which shows the textures themselves round-trip
  exactly: `BrushedStyleBox` seeds that phase from a canvas-item RID, and the cached
  launch renders loading-screen frames the painting launch hides behind its 2.9 s block
  (a measured 38 RIDs earlier), so its overlays land at other offsets.
- A cache that is missing, unreadable, truncated or corrupt is repainted and
  overwritten: a launch with one corrupt frame, one truncated overlay layer and one
  unreadable backdrop layer painted 9 textures, loaded 100, and exited 0.

______________________________________________________________________

### Pass 7: HUD Invalidation on Clicks

- **Date**: 2026-10-26
- **Primary Commits**:
  - `877fb7a`: *Stop bumping the session revision when a click changes nothing*
  - `70ab679`: *Give each HUD panel its own refresh gate instead of one rebuild switch*
  - `003cd30`: *Make the session invalidation tests table-driven*
  - `1ad1904`: *Keep the top bar's widgets and update them in place*
  - `4b6fd9d`: *Keep the left panel's widgets and update them in place*

#### Implementation Changes

1. **Guarded Session Revision Bumps (`src/Ariel.Client.Core/GameSession.cs`)**:

   - `GameSession.Revision` was previously incremented unconditionally on every
     selection and message call, causing whole-HUD rebuilds even when clicking an
     already-selected unit or empty tile.
   - Guarded every mutation point so `Revision` only increments when session state
     actually changes:
     - `SetMessage`: requires different text.
     - `SelectAt`: compares the picked unit and city against current selection; still
       bumps when cycling multi-unit stacks.
     - `SelectUnit` and `SelectCity`: compare requested ID and require the other half of
       the selection to be empty.
     - `ClearSelection`: returns immediately when nothing is selected.
     - `SelectNextUnit`: computes the next candidate unit before comparing.
     - `Submit`: left deliberately unguarded so rejected commands still record error
       messages, prune dead selections, and collect notifications; `EndTurn` continues
       to bump unconditionally through `Submit` and `ContinueOrders`.

2. **Per-Panel Refresh Gates (`src/Ariel.Godot/GameUi.cs`)**:

   - `GameUi.Refresh` previously treated any `Revision` change as an instruction to
     clear and rebuild the entire HUD tree (top bar, left panel or city screen, feed,
     and all three dialogs).
   - Dialogs were emptied on every revision change even while closed, destroying scroll
     offsets, widget instances, and canvas item RIDs.
   - Replaced the single monolithic rebuild pass with independent refresh gates per
     panel. The gates below describe the version this pass shipped; the follow-up pass
     that removed the last two residuals gated every simulation-reading panel on
     `WorldRevision` instead of `Revision`, which moves on a mere selection or message.
     That pass is recorded in `docs/completed-plans/2026-10-26-hud-invalidation.md`, and
     the gates it left in place are:
     - **Top bar**: `WorldRevision` changed. It renders nothing a selection touches.
     - **Left panel**: `Revision` changed (while city screen is closed).
     - **City screen**: city open state or identity changed, or `WorldRevision` changed;
       a local input (tab, filter, unavailable toggle) redraws only the choice list from
       the cached description.
     - **Research dialog**: research dialog open state changed, or (`WorldRevision`
       changed and dialog is open).
     - **Government dialog**: `_governmentRevision` changed, or (`WorldRevision` changed
       and dialog is open).
     - **Modal**: `_modalRevision` changed, or (the modal renders what moved and the
       city screen is closed). The espionage modal follows the selection, so it still
       reads `Revision`; the pedia and load modals read no session state at all.
     - **Feed**: `WorldRevision` changed.
   - The conquest modal is settled before the dialog gates are read, because
     `UpdateConquestModal` manages pending conquest states and may toggle the modal; the
     top bar then renders the conquest list the same call worked out.
   - Closed dialogs hide rather than clearing their children. Reopening the research
     dialog with an unchanged session reuses existing child controls, preserving scroll
     position and geometry.
   - `NeedsRefresh` only compares stored keys, keeping the 60 Hz frame path
     allocation-free.

3. **Persistent Top Bar Updated In Place (`src/Ariel.Godot/GameUi.cs`)**:

   - The top bar flow container and all 19 constituent widgets are constructed once in
     `InitTop` and retained as persistent fields: turn/date/era, golden age, gold,
     research button, three commerce rate groups (label and callback buttons), civics
     button, and ten panel buttons (Conquest, Religion, Corporations, Espionage, Events,
     Diplomacy, Pedia, Tech Tree, Save, Load).
   - `RefreshTop` updates properties in place: `Ui.Set` writes label/button text only
     when differing; `Ui.Tint` overrides theme colour only when differing; research
     button removes font colour override once a technology is chosen.
   - The ten panel buttons are created once in canonical order; `RefreshTop` toggles
     `Visible`, maintaining flow row child order and layout stability without recreating
     nodes.
   - Conquest bookkeeping runs once per world change before the dialog gates are
     evaluated, and the same call's conquest list drives the button's visibility and
     tooltip. Availability checks for corporations, espionage, events, and tech tree run
     once per world change to drive button visibility, because none of them renders
     anything a selection changes.

4. **Persistent Left Panel Skeleton Updated In Place
   (`src/Ariel.Godot/GameUi.Left.cs`)**:

   - The left panel skeleton is constructed once in `InitLeft` and retained as fields:
     scroll container, VBox, empty-selection label, unit section (48 px icon,
     name/stats, moves/health, health bar, XP line, promotions label, Orders heading,
     order grid, and hint), separator, Cities heading, and city list container.
   - `RefreshLeft` writes properties in place: `Ui.Set` updates text, icon texture
     updates only when differing, health bar value updates only when differing, and fill
     tint stylebox override updates only when tint changes (cached in a field to avoid
     per-click allocations).
   - `FillUnitRow` encapsulates the unit row update in a single helper to support future
     stacked unit lists.
   - Dynamic sub-panels rebuild only when their structural identity keys change:
     - **Order grid**: keyed on selected unit ID plus action IDs and labels. When key
       matches, existing buttons update `Disabled` and `TooltipText` in place without
       recreating nodes.
     - **City list**: keyed on ordered ID, name, population, and religion badge of human
       cities. When key matches, existing buttons and canvas item RIDs remain untouched.
   - Key strings are computed only inside `RefreshLeft` on revision changes, never on
     the 60 Hz frame path.

#### Measurements

- End-to-end and per-click HUD numbers are only meaningful from an unthrottled display.
  A Wayland session throttles unfocused game windows to ~1 fps, quantising frame
  timings. Measure on a virtual X server with GPU access instead:
  `Xvfb :99 -screen 0 1600x900x24 -nolisten tcp &`
  `DISPLAY=:99 godot-mono --path src/Ariel.Godot -- --trace-performance --stage map --world small`
- Test workload: Xvfb :99, 1600x900 (1280x720 window), Debug build, warm skin cache,
  `--trace-performance --stage map --world small`. Ten map clicks alternating between
  the initial unit stack and empty tiles (so every click alters selection), followed by
  two repeat clicks on the final tile.
- **HUD Update per Selection Click (top + left)**:
  - Base commit (`70ab679` / pre-refactor baseline): **6.38–41.08 ms** (median **16.06
    ms**, n=10; earlier full-HUD rebuilds measured 6–48 ms, median 16.5 ms).
  - After (`4b6fd9d`): **0.34–18.60 ms** (median **2.40 ms**, **-85.1%** median
    reduction).
- **Top Bar Refresh Alone**:
  - Base commit: **4.95–9.88 ms** (median **6.08 ms** across 20 refreshes; up to 27.72
    ms during selection toggles).
  - After (`1ad1904` / `4b6fd9d`): **0.27–0.95 ms** (median **0.42 ms**, **-93.1%**
    median reduction across 20 refreshes).
- **Left Panel Component Split**:
  - Total left panel time dropped from **1.40–26.30 ms** to **0.03–17.59 ms**.
  - A timing probe isolated the cost: `GameSession.DescribeUnit` (untouched by this
    work) takes **0.13–6.16 ms** when a unit is selected and 0 ms with empty selection.
  - Excluding `DescribeUnit`, the left panel's own UI work:
    - Empty selection: dropped from **1.23–1.69 ms** to **0.11–0.38 ms** (**-77.5%**).
    - Unit selected: dropped from **3.30–3.94 ms** to **0.08–0.18 ms** (**-95.4%**);
      rebuilt order buttons on stack selection changes took 1.87–1.90 ms.
- **Repeat Clicks & Dialogs**:
  - Repeat clicks on the same tile or empty ground produce no `ui update:` line at all,
    as `Revision` does not bump.
  - Closed dialogs are never cleared or rebuilt on selection clicks (`dialogs 0.00 ms`).
  - Opening the research dialog costs 18.74 ms (top and left 0.00 ms), closing costs
    0.05 ms, and reopening with an unchanged session costs **0.07 ms** (reusing existing
    child nodes, down from 14–23 ms full rebuilds).
- **Scrape Texture & Scroll Retention**:
  - The top bar retains 19 persistent children across clicks; the left panel retains its
    scroll container and 23 descendants.
  - Preserving canvas item RIDs prevents `BrushedStyleBox` scrape overlay re-seeding:
    - Religion button plate: differing pixels across selection clicks dropped from **594
      px** on base to **0 px**.
    - Top bar total: differing pixels dropped from **10,246 px** (of 104,960) to **15
      px**.
    - Left panel: differing pixels across clear and re-selection of the same unit
      dropped from **123 px** to **0 px**.
  - Scroll retention: in a 20-city scenario scrolled to offset 115, a map click on the
    base rebuild recreated `ScrollContainer` and reset scroll to 0.0; the persistent
    panel preserves the `ScrollContainer` instance, keeps scroll at **115**, and skips
    city list rebuilds (`cityrebuild 0`).

#### Residuals (Stopping Rule)

The following items were deliberately kept out of scope per the plan's stopping rule.
Items 2 and 3 were removed by the follow-up pass recorded in
`docs/completed-plans/2026-10-26-hud-invalidation.md`; the list below is what is still
open:

1. **Map dynamic layer**: Still rebuilds per `Revision` bump.
2. **Panel identity keys**: String formatting for `OrderKey` and city list identity keys
   allocates on revision-change paths (never on the 60 Hz frame path).
3. **End turn invalidation**: `ContinueOrders` unconditionally bumps `Revision` and
   `WorldRevision` on every end turn, even if no units moved.
4. **Government and modal dialogs**: The government dialog still rebuilds on every open
   and on every world change while open; the pedia builds once per open and then updates
   its tabs, list and article in place.

#### Validation

- `dotnet build Ariel.slnx` completed with zero warnings and zero errors.
- `mise run test` passed 1,309 tests (37 content-import, 122 core, 1,150 mod tests), 0
  failed.
- Session invalidation test suite
  (`tests/Ariel.Mods.Tests/SessionInvalidationTests.cs`): 12 table-driven cases (silent
  theory with 5 rows, bumping theory with 4 rows, and 3 dedicated facts for rejected
  submit, stack cycling, and end turn). Verified on pre-fix baseline (`8c483aa`) that
  all 6 silent/end-turn cases fail by exactly one extra revision bump. The later review
  pass replaced the two theories with shared-session facts, so the file now holds six
  facts that assert the same cases without a string switch.
- Visual regressions verified via `mise run shot:compare` across tour stages; pixel
  differences between base and refactored builds match the magnitude of same-build runs
  and are confined to procedural scrape phases seeded by canvas item RIDs. Text,
  colours, tooltips, and layouts remain identical.
- States verified unreachable with current capture tooling: golden age, anarchy, pending
  events, ruleset without corporations/espionage, unit with no actions (Sleep/Wake
  always validate), and unit with promotions (requires combat experience or
  `IUnitService.Create` free promotions).

### Pass 8: Lockstep State Hash Without Copies

- **Date**: 2026-11-11
- **Primary Commits**:
  - `a17020e`: *Hash the canonical state bytes where they are written*
  - `4c63893`: *Keep the state hash buffers for gigantic worlds*

#### Implementation Changes

Lockstep hashes the whole state on every tick that applies commands. `StateHasher`
serialized the state into a fresh array, canonicalized it, decoded the canonical bytes
into a string, then encoded the string again to run FNV-1a over it: three state-sized
copies per hash, all on the large object heap.

- `CanonicalJson` serializes into a reused per-thread buffer and passes the canonical
  bytes straight to a finishing function (string decode, SHA-256 or FNV-1a).
- `CanonicalJson.Fnv1a64` replaces the string round trip in `StateHasher`.
- The reused serializer and canonical buffers are dropped after use only above 64 MB,
  well past a gigantic world's state (about 7 MB at turn 1), so every shipped size keeps
  reusing them.

#### Measurements

`mise run benchmark -- --hash`, 100 samples after one warm-up hash, with before and
after measured back to back:

| World                                       | Metric                         |    Before |    After |
| :------------------------------------------ | :----------------------------- | --------: | -------: |
| Standard, 8 players, turn 100 (2.0 MB JSON) | Time per hash                  |  14.90 ms | 13.03 ms |
|                                             | Allocated per hash             |  8,923 KB |   827 KB |
|                                             | Gen-2 collections (100 hashes) |        14 |        0 |
| Gigantic, 8 players, turn 1 (7.0 MB JSON)   | Time per hash                  |  61.66 ms | 56.02 ms |
|                                             | Allocated per hash             | 31,002 KB | 2,327 KB |
|                                             | Gen-2 collections (100 hashes) |        29 |        0 |

The hash values are unchanged (`11110498118ABED7` and `F36B7E720365C85E`), and
`mise run test` passes. A first cut capped the reused buffers at 8 MB, which a fresh
gigantic world fills exactly and a later one would overflow, regrowing them on every
hash.

### Pass 9: AI Threat Grid Reuse

- **Date**: 2026-11-11
- **Primary Commit**: `4cb9780`: *Refill one threat grid per turn instead of allocating
  one per command*

`AiContext` rebuilt its whole-map threat grid (`int[Grid.Count]`, 94 KB on a gigantic
map, so a large-object-heap allocation) after every command an AI issued. The context
now owns one array that each segment clears and refills. Segments never overlap:
parallel scoring joins before `Issue` or `Refresh` replaces one.

`mise run benchmark -- --gigantic`, back to back:

| Metric (turns 21-30)         |   Before |    After |
| :--------------------------- | -------: | -------: |
| Allocated per turn           | 483.4 MB | 481.4 MB |
| Gen-2 collections (10 turns) |       15 |       13 |
| Time per turn                |   486 ms |   501 ms |

The final hash is unchanged (`8DE653BF50D0B641`). At turn 30 each AI has only a few
workers and settlers, so about 20 grid allocations a turn go away. The saving grows with
the number of workers and settlers issuing commands; the turn-time difference is noise.

### Pass 10: Culture Reach Cached Across a Batch of Plots

- **Date**: 2026-11-11
- **Primary Commit**: `4eb56de`: *Reuse each city's culture reach across a batch of plot
  resolutions*

Settling a plot's owner asks, for every player with culture on it, whether one of that
player's cities reaches the plot. Each answer evaluated the city's culture levels and
ran a fresh culture-distance search, for every plot of every spreading city.
`CultureRanges` now keeps each city's levels, radius and distances for one batch (one
city's spread, one decay pass), and drops a city's distances whenever a plot changes
owner to or from a team at war with that city's owner, since only that changes what
blocks its culture.

`mise run benchmark -- --borders` (36 cities, turn 100). The state hashes before and
after the phase (`11110498118ABED7`, `121AA603D84F93B6`) are unchanged.

| Measured part of the borders phase |            Before |             After |
| :--------------------------------- | ----------------: | ----------------: |
| Culture spread and plot ownership  |   1.44 ms, 1.4 MB |   0.37 ms, 0.4 MB |
| Whole phase, with work assignment  | 11.21 ms, 15.3 MB | 11.28 ms, 14.3 MB |

The spread-only figures come from a diagnostic run with work assignment disabled. About
97% of the phase is `ICityWorkService.Assign`, which runs again for every city after it
spreads, and at this state changes no assignment. That is the next target here.

### Pass 11: Work Reassigned Only Where Borders Move

- **Date**: 2026-11-12
- **Primary Commit**: *Reassign worked plots only in cities a spread's new borders
  reach*

Every city that spread culture then chose its worked plots again from scratch: its
wellbeing, and the full plot yield of every plot in its radius. Spreading culture
changes one input of that choice, which plots the player owns, and it rarely changes
any. A 150-turn, six-player AI game (seed 1) spread culture 2,096 times; 6 of the
reassignments changed an assignment, and every one of those followed a plot changing
owner in that player's spread. Two were a sibling city taking up a plot a lower-id city
had just claimed. A spread now reassigns only the spreading player's cities within work
radius of a plot whose owner changed, which also reaches siblings that spread earlier in
the phase or not at all.

`mise run benchmark -- --borders` (35 cities, turn 100). The state hashes before and
after the phase (`9ABF26A5B877B926`, `63CD73EB061A7F48`) are unchanged.

| Measured part of the borders phase |            Before |           After |
| :--------------------------------- | ----------------: | --------------: |
| Whole phase, with work assignment  | 16.42 ms, 19.0 MB | 2.80 ms, 0.5 MB |

### Measurement: Extension State Copies in AI Forks (No Change Made)

- **Date**: 2026-11-12

Each speculative AI fork copies the game state, and `ExtensionState.Clone` copies every
mod state component by serializing it to JSON and reading it back. The proposal was a
typed copy hook per component, with the JSON round trip as the fallback. It was measured
first and rejected: the copies are too small a share of a turn to pay for a second copy
path that must stay equal to the save contract.

`mise run benchmark -- --clone` (standard world, turn 100: 4,368 plots, 9 players, 35
cities, 104 units; 50 samples after one warm-up).

| Measured part                          |       Time | Managed bytes |
| :------------------------------------- | ---------: | ------------: |
| `GameState.Clone`                      |    1.81 ms |      5,360 KB |
| Extension components within that clone |    0.21 ms |        300 KB |
| One whole turn (turns 100-104)         | 1,263.4 ms |   2,439.6 MiB |

Extension copies are 11% of a clone's time and 6% of its bytes. A turn of this game
makes about 26 clones (counted with a temporary counter over turns 100-104: the
per-player forks and the speculator's own snapshots). Together they are 3.7% of the
turn, and the extension copies in them 0.4%. Removing the JSON round trip entirely could
not be seen in a turn time. The clones also account for about 140 MiB of the 2.4 GiB a
turn allocates, so the rest of the turn is where further work on turn processing should
look.

### Pass 12: Sight Lines and Network Searches Without Per-Call Buffers

- **Date**: 2026-11-12

A turn-100 turn of a standard eight-player game allocated 2.4 GiB. The new
`mise run benchmark -- --allocations` profile named two sources for over half of it.

- **Resource network searches** (`ResourceNetwork`): every connectivity query allocated
  a map-sized mode array and two map-sized flag arrays, and a turn makes about 22,000
  queries: 382 MiB of `NetworkMode[]` and most of 306 MiB of `bool[]`. A search now
  borrows one set of buffers kept per thread (`Search`, cleared per query, with a fresh
  set for a search opened inside another), stores a mode in a byte, and reads team techs
  and blockades without LINQ.
- **Sight lines** (`SightLine`, `VisibilityService`): every step of every ray built a
  list of four candidates and three LINQ iterators, and each sight test a closure: about
  430 MiB together. The ray now walks the four candidates on the stack and takes its
  tile rule as a struct (`ISightStep`). The elevation lookups also built their
  constant's name by concatenation on every call and now use literals.

Results are unchanged: the 60-turn seed-7 AI game saves an identical state, and
`mise run check:sync` matches on all 101 turn hashes.

| Workload                                  |         Before |       After |
| :---------------------------------------- | -------------: | ----------: |
| Standard turn 100-104, allocated per turn |    2,439.6 MiB | 1,194.6 MiB |
| Standard turn 100-104, time per turn      | 1,233-1,263 ms |  907-921 ms |
| Gigantic turns 21-30, allocated per turn  |       481.4 MB |    431.0 MB |

The gigantic "before" is the Pass 9 figure, so that row also spans later changes.

What the profile shows next, per turn: `System.String` 201 MiB (likely the
`"cities:" + key` and `"military:" + key` modifier names built on every lookup),
`RevealedPlotSnapshot` 75 MiB (every visible plot is captured again on every sight
recompute), and about 80 MiB of LINQ closures over `TechDef` and `TerrainDef` lookups.
None was changed here; each needs its call sites found and its own measurement.

### Measurement: Base Victory Module and Timed Effects Store (No Regression)

- **Date**: 2026-11-21

Score and victory moved into the base game (`victory`), and Events, Espionage and
Revolution now keep their timed modifiers in one Cities store
(`cities:timed_effect_modifiers`, which returns at once for any scope other than plot,
city and player). `mise run benchmark`, single samples, run back to back on the same
machine before (`513df09`) and after. The games are not identical: main-mod games now
score, check victory each turn and apply research diffusion welfare, so the turn-100
position differs.

| Workload                                       |             Before |              After |
| :--------------------------------------------- | -----------------: | -----------------: |
| Fifty-city turn (turn 2)                       |           1,204 ms |           1,244 ms |
| Eight-player preparation (99 turns, save/load) |          69,150 ms |          70,247 ms |
| Eight-player AI decisions at turn 100          |             254 ms |         330-488 ms |
| World generation, seeds 1 / 42 / 987654        | 393 / 235 / 436 ms | 398 / 297 / 266 ms |

The turn and preparation figures are within 3% and inside the run-to-run spread. The AI
decision sample moved between 330 and 488 ms over two runs of the same build, so that
row reflects the different turn-100 position and noise more than either change.

### Measurement: Mod-Only Content Fields as Attachments (No Regression)

- **Date**: 2026-11-21

Base-schema fields that only a mod reads moved into that mod's attachment rows, read
with `ContentDb.Attachment<T>(id)` (two dictionary lookups) where the rules used to read
a property. The games are identical: a 200-turn, six-player AI game (seed 11) differs
from the one before only in its content hash and module versions. `mise run benchmark`,
single samples, run back to back on the same idle machine, twice for each build: before
(`993c22a`, in a separate worktree) and after. A first "before" run, taken while the
machine was busy, read 1,935 ms and 128,923 ms for the first two rows and is not used.

| Workload                                       |             Before |              After |
| :--------------------------------------------- | -----------------: | -----------------: |
| Fifty-city turn (turn 2)                       |       940 / 921 ms |     1,105 / 935 ms |
| Eight-player preparation (99 turns, save/load) | 49,679 / 64,012 ms | 50,677 / 49,977 ms |
| Eight-player AI decisions at turn 100          |       204 / 177 ms |       172 / 182 ms |
| World generation, seed 1 (42, 987654 alike)    |       309 / 285 ms |       419 / 286 ms |

Every row falls inside the spread between two runs of one build; the attachment lookups
cost nothing measurable.

### Measurement: General Timers (No Regression)

The timed-effects store became the Foundation's general timer store, and the rebellion
cooldown, counter-espionage and spy revolts moved onto it. Seeds 1 (four players, 120
turns) of `mise run ai:play` before and after differ only in module versions and in the
moved state components; the three timers that were live in the compared state carry the
same holder, expiry turn and modifiers. `mise run benchmark`, single samples, on a busy
machine (load average about 8). "Before" is the tree at `e317abf`, taken first, while
the machine was hotter; "after" is the final tree.

| Workload                                       |    Before |     After |
| :--------------------------------------------- | --------: | --------: |
| Fifty-city turn (turn 2)                       |  2,031 ms |    939 ms |
| Eight-player preparation (99 turns, save/load) | 56,007 ms | 50,653 ms |
| Eight-player AI decisions at turn 100          |    253 ms |    275 ms |
| World generation, seed 1                       |       n/a |    311 ms |

The latest recorded idle figure for the fifty-city turn is 921 to 1,105 ms (previous
section). The machine's load, not the change, set the "before" column; timer queries are
a pass over a handful of timers and a turn with nothing to expire allocates nothing.

### Pass 13: Turn Profiler and Long AI Game Costs

- **Date**: 2026-11-22
- **Commits**: `5016ba5`, `8f182fe`, `7d25936`, `8d4aafb`, `f35cf8c`, `202e187`
  (profiler and tooling); `6eb72f2`, `de952e8`, `6d8feda`, `9d88c13`, `604af14`,
  `708d2bc`, `8c23637` (optimizations)

Long AI games were reported to take hours over 350 to 500 turns. Nothing measured where
a turn's time went, so this pass first added the turn profiler (see "Turn Profiler"
above), then measured and removed the largest costs it showed. Every optimization leaves
the game byte-identical: each commit's 100-turn final save matches the one before it
(`mise run check:desync-diff`), the final tree's saves match `b424234`'s for all three
subjects below, and `mise run check:sync -- --seed 3 --players 4 --turns 100` matches
all 101 turn hashes on the final tree, the same 101 hashes that `b424234` prints.

#### Method and Machine

- AMD Ryzen AI 5 PRO 340 (12 threads), Release builds through `mise run ai:play`.
- Main subject: seed 3, four AI players, small world, ancient start, default mod set
  (the main mods and every optional feature mod), 100 turns. No 300-turn run was made.
  The 300-turn figures below are extrapolated from the 100-turn curves.
- Supplementary subjects, same seed and 100 turns: an industrial-era start
  (`--era foundation:era_industrial`), which reaches 30 cities and late-game rules, and
  eight players on a standard world.
- "Before" is `b424234` (main) with only the profiler patches applied, in a separate
  worktree. "After" is the final tree. Both play the identical game.
- Other agents shared the machine (load average 0.5 to 5 during the runs). Wall times of
  a 20-second game vary by 1 to 2 seconds between back-to-back runs. The commit tables
  therefore lead with calls and bytes, which are deterministic. The ancient-start wall
  time is the mean of three alternating runs of each build.

#### Baseline: What a Turn Costs

The mandated game does not take hours. 100 turns took 20.4 s (three runs: 20.4, 19.9 and
21.3 s) and allocated 19.6 GiB. The AIs founded few cities: 4 until turn 50, then 19
cities and 71 units at turn 100. A turn at turn 100 costs about 0.3 s.

| Advance | Wall ms | Turn systems ms | AI waves ms | Allocated MiB | GC pause ms | Cities | Units |
| ------: | ------: | --------------: | ----------: | ------------: | ----------: | -----: | ----: |
|       2 |   988.7 |            61.0 |        81.1 |         339.3 |        51.1 |      4 |     4 |
|      10 |   159.5 |            36.0 |        84.5 |          69.8 |        16.3 |      4 |     4 |
|      25 |   216.9 |            66.7 |       121.7 |          69.8 |        14.6 |      4 |     9 |
|      50 |    88.9 |            17.0 |        58.1 |          80.7 |        11.8 |      4 |    20 |
|      75 |   252.8 |            77.1 |       167.2 |         352.7 |        53.0 |     13 |    43 |
|     100 |   368.1 |            84.4 |       273.6 |         527.7 |       102.3 |     19 |    71 |

Row 2 is the first advance and includes compiling. Turn time follows the game's size,
not the turn number. The curves alone say little about the shape of that growth. A fit
of turn time (advances 10 to 101) to cities and units goes from R² 0.68 with linear
terms to 0.93 with squared terms in the industrial start. It goes only from 0.83 to 0.85
for eight players, and from 0.65 to 0.69 for the ancient start, where single turns are
mostly noise. The four costs below grow faster than the game. That conclusion comes from
the code's structure, read from the code and confirmed by call counts. It does not come
from the curve:

1. **Sight and contacts per move step.** Every step of every move recomputed every
   team's sight from every unit and city (units × observers). It then scanned every plot
   of the map for contacts and built two sorted sets per plot (steps × map size).
2. **Per-city modifier ledgers.** Each city query rebuilds the city's ledger from every
   modifier source: about 130,000 city ledgers in the 100 industrial turns. Building
   effects add every building of the owner's other cities to each ledger (cities
   squared). Each ledger also gathered a whole player ledger for corporate maintenance.
3. **Great people.** Each idle great person scores every city on the map every turn.
   Each foreign city costs three ledgers for the profit of its trade mission.
4. **Allocation.** The industrial game allocated 1.5 GiB per turn at 30 cities. The AI
   plans its players on parallel threads, and each collection pauses all of them: 13.6 s
   of pauses in 82 s.

Top entries of the baseline, ancient start (processor time summed over threads):

| Entry                              | Calls | Total ms | Allocated MiB |
| :--------------------------------- | ----: | -------: | ------------: |
| `kernel:ai_turns` (AI waves, wall) |   100 |   12,875 |         6,497 |
| `MoveUnitPathCommand`              | 1,796 |    8,932 |         4,950 |
| `ai:military`                      |   709 |    8,254 |         4,337 |
| `relations:discover_contacts`      | 4,895 |    7,865 |         4,787 |
| `ai:settlers`                      |   709 |    3,598 |         1,765 |
| `ai:citizens`                      |   709 |    3,147 |         1,723 |
| `world:sight_recompute`            | 5,053 |    2,511 |         1,514 |
| `ai:civics`                        |   709 |    2,328 |           571 |
| `ai:economy`                       |   709 |    2,280 |         1,952 |
| `ai:cities`                        |   709 |    1,809 |         1,114 |

Top entries of the industrial start (82.4 s, 145 GiB):

| Entry                              | Calls | Total ms | Allocated MiB |
| :--------------------------------- | ----: | -------: | ------------: |
| `kernel:ai_turns` (AI waves, wall) |   100 |   59,081 |        43,339 |
| `great_people:planner`             |   890 |   35,084 |        41,290 |
| `ai:military`                      |   890 |   19,177 |        20,282 |
| `ai:citizens`                      |   890 |   16,325 |        16,105 |
| `ai:cities`                        |   890 |   12,130 |        11,934 |
| `MoveUnitPathCommand`              | 2,535 |   11,112 |         8,112 |
| `ai:economy`                       |   890 |   10,546 |        11,135 |
| `SetCityAssignmentsCommand`        | 7,484 |    8,477 |         8,892 |
| `relations:discover_contacts`      | 6,531 |    7,977 |         6,600 |
| `world:sight_recompute`            | 6,986 |    4,387 |         2,683 |

Turn systems are not in these lists, because each system is smaller than the largest AI
entries. Together they are the largest share of a late industrial turn: 490 of 850 ms at
turn 100, against 351 ms of AI waves (253 of 532 ms after this pass). Over the whole
industrial game they took 20.9 s and allocated 29.5 GiB, and over the ancient game 5.0 s
and 4.7 GiB. The top systems, before and after this pass (time on the turn's own
thread):

| Industrial start         | Calls | Before ms | Before MiB | After ms | After MiB |
| :----------------------- | ----: | --------: | ---------: | -------: | --------: |
| `cities:production`      |   425 |     3,797 |      5,620 |    1,839 |     2,262 |
| `cities:growth`          |   425 |     3,213 |      5,496 |    1,998 |     2,390 |
| `global_warming:warming` |   100 |     2,180 |      3,218 |      760 |       975 |
| `cities:assign_work`     |   425 |     2,089 |      3,058 |    1,175 |     1,329 |
| `great_people:births`    |   425 |     1,955 |      2,827 |      666 |       810 |
| `economy:gold`           |   425 |     1,316 |      1,964 |    1,131 |     1,221 |
| `military:units`         |   425 |     1,161 |      1,789 |    1,169 |     1,780 |
| `economy:reconcile_gold` |   100 |     1,064 |      1,641 |      777 |       857 |
| All turn systems         |       |    20,875 |     30,165 |   13,005 |    14,791 |

| Ancient start            | Calls | Before ms | Before MiB | After ms | After MiB |
| :----------------------- | ----: | --------: | ---------: | -------: | --------: |
| `barbarians:behavior`    |   100 |       919 |      1,054 |      424 |       363 |
| `cities:production`      |   472 |       656 |        753 |      460 |       353 |
| `world:improvements`     |   100 |       570 |        147 |      608 |       110 |
| `cities:growth`          |   472 |       509 |        611 |      486 |       355 |
| `cities:assign_work`     |   472 |       314 |        338 |      266 |       182 |
| `military:units`         |   472 |       249 |        317 |      312 |       313 |
| `economy:gold`           |   472 |       270 |        249 |      291 |       191 |
| `global_warming:warming` |   100 |       283 |        344 |      148 |       124 |
| All turn systems         |       |     4,995 |      4,820 |    3,868 |     2,455 |

The city systems read city ledgers throughout, so the modifier commits below cut the
industrial ones by 40 to 50%. `barbarians:behavior` moves units, so it most likely gains
from the sight and contact commits. Its time was not broken down further. Single
ancient-start systems below 400 ms are within run-to-run noise.

A diagnostic run timed each modifier source; that timing was not committed. Its
per-source times sum to 70 s of the game's processor time in modifier collection, an
upper bound, because a city collection that gathers a player ledger counts the player
sources inside it as well. The largest sources were `BuildingEffects` (30.5 s, 40 GiB),
`CivicEffects` (17.5 s), `CorporationEffects` (8.7 s, in a game with no corporation) and
`BuildingMilitaryEffects` (5.8 s). Only 23 of 658 great-person evaluations led to an
action. The rest scored every city and stayed idle.

#### Optimizations

Each commit message records its own before and after. Figures are processor time summed
over threads, from the subject named.

| Commit    | Change                                                       | Subject    | Before                  | After                   |
| :-------- | :----------------------------------------------------------- | :--------- | :---------------------- | :---------------------- |
| `6eb72f2` | Contact discovery skips plots with no unit and no owner      | ancient    | 8,089 ms, 4.5 GiB       | 728 ms, 0.2 GiB         |
| `de952e8` | Sight tests and captures each plot once per team             | ancient    | 2,945 ms, 1.4 GiB       | 2,034 ms, 0.8 GiB       |
| `6d8feda` | Sight keeps a plot memory that already holds what is seen    | ancient    | 2,034 ms, 779 MiB       | 1,867 ms, 499 MiB       |
| `9d88c13` | A path renews sight once when its last step just did         | ancient    | 5,053 recomputes        | 3,007 recomputes        |
| `604af14` | Building effects name only non-zero lines                    | industrial | 30.5 s, 40.0 GiB        | 25.6 s, 21.2 GiB        |
| `708d2bc` | Civic effects resolve running buildings once per calculation | industrial | 17.5 s, 23.0 GiB        | 12.5 s, 15.9 GiB        |
| `8c23637` | No player ledger for a city without corporations             | industrial | 730,615 ledgers, 60.5 s | 589,093 ledgers, 39.4 s |

The first three rows come from a temporary scope that timed only the calls made inside
moves (4,656 per game). That scope was not committed, so its call counts differ from the
committed `Rule` entries in the baseline tables (4,895 contact scans and 5,053 sight
recomputes). Those also count callers outside movement: combat, cargo, upgrades,
missions and city capture. The `8c23637` times are `modifiers:collect` totals, which
nest (see "Turn Profiler"). Before the commit, each city collection held a player
collection that counted twice, so the 60.5 s overstates the real cost. The drop of
141,522 nested player collections is exact.

One change was measured and dropped. It asked each city only for the great-person
actions that depend on going there, which skips the technology choice. It saved nothing
measurable (32.3 s before, 31.8 s after): the cost was in trade profits, not discovery.

#### Results

| Subject (100 turns, seed 3)              | Wall before | Wall after | Allocated before | Allocated after | GC pauses before | GC pauses after |
| :--------------------------------------- | ----------: | ---------: | ---------------: | --------------: | ---------------: | --------------: |
| Four players, small, ancient (mean of 3) |      20.5 s |     16.9 s |         19.6 GiB |        11.3 GiB |            3.4 s |           2.0 s |
| Four players, small, industrial          |      82.4 s |     57.4 s |        145.0 GiB |        88.9 GiB |           13.6 s |           6.8 s |
| Eight players, standard, ancient         |      53.2 s |     34.0 s |         58.9 GiB |        31.4 GiB |           19.3 s |          10.3 s |

Per-turn wall time before and after:

| Advance | Ancient before | Ancient after | Industrial before | Industrial after | 8 players before | 8 players after |
| ------: | -------------: | ------------: | ----------------: | ---------------: | ---------------: | --------------: |
|      10 |         160 ms |        110 ms |            398 ms |           273 ms |           433 ms |          230 ms |
|      25 |         217 ms |        157 ms |            324 ms |           267 ms |           234 ms |          266 ms |
|      50 |          89 ms |        168 ms |            689 ms |           488 ms |           297 ms |          215 ms |
|      75 |         253 ms |        165 ms |            887 ms |           633 ms |           543 ms |          334 ms |
|     100 |         368 ms |        206 ms |            850 ms |           532 ms |           959 ms |          494 ms |

Single turns vary by tens of milliseconds between runs, so compare the totals above. At
turn 100 the eight-player game allocated 1,252 MiB before and 666 MiB after. It paused
for collection for 402 ms before and 188 ms after.

Top entries after, industrial start:

| Entry                              |   Calls | Total ms | Allocated MiB |
| :--------------------------------- | ------: | -------: | ------------: |
| `kernel:ai_turns` (AI waves, wall) |     100 |   42,513 |        27,633 |
| `modifiers:collect`                | 589,093 |   37,679 |        39,547 |
| `great_people:planner`             |     890 |   20,227 |        22,983 |
| `ai:military`                      |     890 |   14,407 |        16,529 |
| `ai:citizens`                      |     890 |   11,476 |         8,419 |
| `ai:cities`                        |     890 |   10,705 |        10,290 |
| `ai:economy`                       |     890 |    8,616 |         7,277 |
| `SetCityAssignmentsCommand`        |   7,484 |    5,099 |         4,097 |
| `MoveUnitPathCommand`              |   2,535 |    2,209 |           772 |
| `world:sight_recompute`            |   4,451 |    2,071 |           591 |

Top entries after, ancient start (one run, 16.7 s):

| Entry                              |   Calls | Total ms | Allocated MiB |
| :--------------------------------- | ------: | -------: | ------------: |
| `kernel:ai_turns` (AI waves, wall) |     100 |    9,718 |         3,842 |
| `modifiers:collect`                | 114,049 |    6,178 |         3,886 |
| `ai:military`                      |     709 |    4,031 |         1,679 |
| `ai:citizens`                      |     709 |    2,860 |         1,141 |
| `ai:economy`                       |     709 |    2,323 |         1,534 |
| `ai:cities`                        |     709 |    2,021 |           978 |
| `ai:civics`                        |     709 |    1,972 |           459 |
| `ai:settlers`                      |     709 |    1,771 |           626 |
| `SetCityAssignmentsCommand`        |   2,626 |    1,372 |           570 |
| `MoveUnitPathCommand`              |   1,796 |    1,359 |           350 |
| `world:sight_recompute`            |   3,007 |    1,181 |           320 |
| `relations:discover_contacts`      |   2,849 |      447 |           138 |

The baseline ancient table has no `modifiers:collect` row because that scope (`202e187`)
came after it. Fewer contact scans run after `9d88c13`, because a path that just renewed
sight no longer renews it again.

`mise run benchmark` (single samples), at the start of the pass (`b424234`) and on the
final tree:

| Workload                                       |             Before |              After |
| :--------------------------------------------- | -----------------: | -----------------: |
| Fifty-city turn (turn 2)                       |             913 ms |             877 ms |
| Eight-player preparation (99 turns, save/load) |          50,076 ms |          31,712 ms |
| Eight-player AI decisions at turn 100          |             262 ms |             255 ms |
| World generation, seeds 1 / 42 / 987654        | 467 / 308 / 253 ms | 245 / 184 / 234 ms |

World generation is untouched by this pass. Its difference is machine noise.

#### Extrapolation to 300 Turns

These are extrapolations, not measurements. Each per-turn cost is anchored at the mean
of advances 92 to 101. Cities are assumed to keep growing at their turn 51 to 101 rate.
The first table caps them at 7.5 cities per player. That is where the small-world
industrial game stopped growing (30 cities from turn 75 on), so the cap is 30 cities on
the small world and 60 on the standard world. The linear bound scales turn cost with
cities, and the squared bound with cities squared. Units are left out. The industrial
game ended its wars and fell from 79 to 30 units, so no unit trend can be read from
these curves.

| Subject                       | 100 turns, measured | 300 turns, linear | 300 turns, squared | Turn 300, squared |
| :---------------------------- | ------------------: | ----------------: | -----------------: | ----------------: |
| Ancient, 4 players, before    |              20.4 s |             115 s |              165 s |            770 ms |
| Ancient, 4 players, after     |              16.7 s |              76 s |              108 s |            482 ms |
| Industrial, 4 players, before |              82.4 s |             247 s |              247 s |            820 ms |
| Industrial, 4 players, after  |              57.4 s |             159 s |              159 s |            506 ms |
| Standard, 8 players, before   |              53.2 s |             380 s |              622 s |          3,163 ms |
| Standard, 8 players, after    |              34.0 s |             209 s |              337 s |          1,688 ms |

The industrial game has already reached its cap, so both of its bounds equal its flat
rate.

The cap is the assumption that decides the answer. The eight-player standard game was
still gaining 0.5 cities per turn at turn 100, at 33 cities, so nothing measured shows
where it stops. Without a cap, at that rate (132 cities at turn 300, 232 at turn 500):

| Subject, no cap             | 300 turns, linear | 300 turns, squared | 500 turns, linear | 500 turns, squared |
| :-------------------------- | ----------------: | -----------------: | ----------------: | -----------------: |
| Standard, 8 players, before |             9 min |             24 min |            27 min |              2.1 h |
| Standard, 8 players, after  |             5 min |             13 min |            14 min |              1.1 h |
| Ancient, 4 players, before  |             3 min |              8 min |             9 min |             43 min |
| Ancient, 4 players, after   |             2 min |              5 min |             6 min |             27 min |

The uncapped ancient rows assume 79 cities on a small world at turn 300, more than the
industrial game ever held there, so they are a loose ceiling. With the cap, the worst
case is about 10 minutes for 300 turns before this pass and under 6 after. No run
reproduced games that take hours. They do fit squared growth wherever cities keep
growing past turn 100: an uncapped eight-player game reaches about 2 hours over 500
turns before this pass and 1 hour after. Long wars would add unit-driven sight costs on
top. Active corporations are a cost these games never triggered.

#### Corporation Branch (Unmerged) Compared

No corporation was founded in any of these games, so this compares only the paths that
run while no corporation exists. The cost of active corporations is not measured here.

The corporation rules on `worktree-agent-a1512cf58901b57f1` (tip `449a89e`) were
measured with the same profiler patches, in a separate worktree. Each game ran with
Corporations loaded (the default set) and without it (`--optional` naming the other six
feature mods). The branch's per-branch-city rules ran only on their empty paths.

| Game (100 turns, seed 3)    | Main, with Corporations | Branch, with | Branch, without |
| :-------------------------- | ----------------------: | -----------: | --------------: |
| Ancient start: wall         |                  20.4 s |       20.9 s |          20.8 s |
| Ancient start: allocated    |                19.6 GiB |     19.6 GiB |        18.8 GiB |
| Industrial start: wall      |                  82.4 s |       82.0 s |          74.8 s |
| Industrial start: allocated |               145.0 GiB |    144.9 GiB |       129.3 GiB |

The branch costs nothing measurable over main. Every entry is within run-to-run noise,
and the games are identical. The corporation entries themselves (planner, valuers and
maintenance) total under 70 ms per game. Loading Corporations at all cost about 8 s and
16 GiB per industrial game, on main and on the branch alike. That cost was
`CorporationEffects` gathering a player ledger for every city calculation. Commit
`8c23637` removes it here.

The branch and this pass both change `BuildingEffects.cs`, `CorporationService.cs` and
`AiContext.cs`, but their hunks do not overlap. `git merge-tree` merges the two tips
without conflict. The branch's `BuildingEffects` change adds resources a city's own
rules supply (`ResourceAccess.Supplied`) to `Available`, which `604af14` does not touch.
Its `MaintenanceHundredths` still sums only the corporations in
`CorporationCityState.Corporations` (through `Present`). The early return of `8c23637`
for a city with none therefore stays correct after a merge. The cost of active
corporations, per branch city per turn, is still unmeasured. It needs a game that founds
some.

#### Still Slow, Ranked

1. **Per-city modifier ledgers.** `modifiers:collect` takes 38 s of processor time and
   40 GiB in the industrial game, over about 590,000 collections at 64 µs each. Every
   query rebuilds a city's ledger from all sources, and building effects walk every
   building of the owner's other cities, so the cost grows with cities squared. The
   structural fix is a ledger cached per city and invalidated by a state revision
   (buildings, civics, techs, ownership, population). A smaller step is a read scope
   spanning one turn system or one AI segment. Either needs every source's inputs named
   for invalidation, which is more than one clean commit. The 38 s is the ceiling of the
   gain. `8c23637` removed the one known nested collection for cities without
   corporations. A source that reaches a player calculation some other way would still
   be counted twice.
2. **Turn systems on the turn's own thread.** They take 13 s of the industrial game and
   253 of 532 ms of a turn at turn 100, the largest part of a late turn. Unlike AI
   planning, they run on one thread and nothing overlaps them. `cities:growth`,
   `cities:production`, `cities:assign_work`, `military:units` and `economy:gold` lead,
   at 1.1 to 2.0 s each. The city systems spend their time mostly in city ledgers, so
   item 1 would shrink them. Running independent players' city systems in parallel would
   need the rules to show that those players' cities never read one another.
3. **Great-person planning** (20 s). An idle great person scores every city on the map
   every turn, and each foreign city's trade profit gathers three ledgers. Caching the
   trade profit per partner within one evaluation would remove most of it. Scoring trade
   missions only for the few best partners would remove more, but it changes AI choices.
4. **Sight per move step.** `world:sight_recompute` takes 2 s and grows with units
   squared. An incremental recompute for the moving team alone would make it linear.
   Every team's plot memories must still refresh at each recompute, though, so it needs
   per-team observer counts per plot. Not attempted.
5. **AI planners' fixed cost.** `ai:military`, `ai:citizens`, `ai:cities` and
   `ai:economy` each take 3 to 15 ms per player per turn. The economy planner tries
   slider settings by issuing commands and recalculating, and each issued command renews
   the AI context's cached views.
6. **Allocation in general.** The industrial game still allocates 0.7 GiB per turn at 30
   cities, and collector pauses are still 10 to 20% of a turn.

Pass 14 below measured the late game these 100-turn runs could not reach. Item 1 is no
longer the largest cost there, and items 2 and 3 shrank by an order of magnitude. Pass
14 gives the new ranking.

### Pass 14: The Late Game, Corporations and Save Continuation

- **Date**: 2026-11-23
- **Commits**: `f0931c9` (tooling); `6476e52`, `a1f4ba8`, `1420193`, `833dacb`,
  `8fb21e0`, `927a9f6`, `013cf71`, `e853955`, `35c72a6`, `cb1626d`, `ef252c2`,
  `5085f9d`, `29cea16` (optimizations)

The owner's hours-long games were six-player AI games with the optional feature mods
loaded. Pass 13 measured only the first 100 turns. This pass continued the real slow
game from its saves, measured where late turns go, and removed the largest costs. Each
optimization leaves the game byte-identical, as described under "Verification".

#### Method and Saves

- Same machine as Pass 13, Release builds, other agents sharing it (load average 1 to
  4). The tables lead with processor time, calls and bytes. Wall times of single turns
  vary by about 10%.
- `mise run ai:play -- --load SAVE --turns N --profile DIR --save OUT` continues a save
  with the profiler attached (`f0931c9`). It prints `final turn T hash H` on stderr. The
  option has no automated test. Every measurement below exercised it, and so did a
  determinism check that reloads every 2 turns.
- Content: the default optional set (Votes, ProjectsVictory, Corporations, Espionage,
  Events, ScriptedWonders, Revolution) on `main` merged with the corporation source-rule
  branch (`449a89e`). The saves were made on that branch and loaded without forcing:
  their content hash matches this tree.
- "Before" is `f0931c9`, the merged tree with only the `--load` tooling, run from a
  separate worktree. "After" is the final tree.

| Save                    | Turn | Cities | Units | Players | Buildings per city | Deals (all, active) |
| :---------------------- | ---: | -----: | ----: | ------: | -----------------: | ------------------: |
| `/tmp/ariel/ai.json`    |  251 |     32 |   147 |      14 |               10.7 |                1, 0 |
| `/tmp/ariel/ai330.json` |  331 |     35 |   178 |      14 |               19.3 |               23, 6 |
| `/tmp/ariel/ai450.json` |  451 |     38 |   234 |      14 |               35.6 |              76, 13 |

The game is seed 3, six AI players, small continents world, ancient start. Its 14
players include barbarians and minor players. The turn-100 reference is a new game with
the same settings (`--seed 3 --players 6 --turns 100`), not a load of the same game. The
saves are local files from that game and are not in the repository, so the numbers below
are reproducible only with copies of them.

**No corporation or guild exists in any of these saves.** The same holds after
continuing `ai450.json` for 100 more turns to turn 551 on the optimized tree. By then
the AIs know 33 to 108 techs each and have built 26 Artist Guilds, which are ordinary
buildings, but no Guild Hall, Master Guild or headquarters. A 120-turn modern-era game
(`--era foundation:era_modern`, 107 to 115 techs) founded none either. The slowdown
below therefore follows buildings per city (10.7, then 19.3, then 35.6), deals and
units. Corporations do not cause it. To measure active corporations anyway, a scratch
script (`/tmp/ariel/p14/inject.py`, not committed) wrote a synthetic save,
`ai450corp.json`, from `ai450.json`. It founds eight corporations and guilds (Cereal
Mills, Creative Constructions, Mining Inc, Civilized Jewelers, East West Traders, Mobby
Meats, the Bakers and Masons guilds) in the capitals of the six major empires and opens
101 branches in their 32 cities, three per city. The injection bypasses the site rules
(resources, guild halls, headquarters conflicts, two headquarters in one city), so its
numbers show what such branches cost. They do not show what an AI game would found.

#### Baseline: The Late Game Is Not Linear

Per-turn wall time, mean of the continued advances (the first advance, which compiles,
excluded):

| Turns continued                 | Mean wall before | Mean wall after | Systems before / after | AI before / after | Allocated per turn before / after | Collector pauses per turn before / after |
| :------------------------------ | ---------------: | --------------: | ---------------------: | ----------------: | --------------------------------: | ---------------------------------------: |
| New game, 2-101 (same settings) |           225 ms |          207 ms |             44 / 41 ms |      159 / 156 ms |                     204 / 161 MiB |                               47 / 44 ms |
| `ai.json`, 252-271              |         2,172 ms |          902 ms |           560 / 168 ms |    1,600 / 721 ms |                 3,170 / 1,105 MiB |                             347 / 210 ms |
| `ai330.json`, 332-371           |        10,552 ms |        1,537 ms |         2,761 / 318 ms |  7,779 / 1,206 ms |                13,484 / 2,107 MiB |                             982 / 239 ms |
| `ai450.json`, 452-471           |        46,678 ms |        3,842 ms |        13,689 / 819 ms | 32,976 / 3,010 ms |                48,883 / 4,709 MiB |                           3,599 / 597 ms |
| `ai450corp.json`, 452-455       |        61,058 ms |        5,023 ms |        11,826 / 792 ms | 49,218 / 4,217 ms |                64,554 / 6,038 MiB |                           4,899 / 803 ms |

Whole runs, as the profiler reports them: 40 turns from turn 331 took 428 s before and
67 s after, and 20 turns from turn 451 took 957 s before and 82 s after. A turn at turn
330 cost 32 times a turn at turn 100 before (10.6 s against 0.33 s for advances 92 to
101), and a turn at turn 450 cost 144 times as much. City counts barely move (23, then
32, 36 and 38), so late-game size explains little of it. Two per-call costs grew with
buildings per city:

1. **Modifier collections.** `modifiers:collect` averaged 64 µs per call in Pass 13's
   industrial game. Here it averaged 876 µs at turn 331 and 2,462 µs at turn 451. It
   took 1,128 s of processor time in the 20 turns from turn 451. Nearly all of it was
   rebuilding one city's running buildings (`CityData.Active`), about 154,000 times
   every four turns at turn 331, because each collection opens and closes its own city
   read scope. Rebuilding a city's running set cost about 400 µs, nearly all of it the
   power check. That check reads the connected resources of every city in the area, and
   with a resource deal running it asked the deal rules once per resource.
2. **Per-pair scans.** A building set was resolved with a scan of every pair of
   buildings for replacement. Building effects looked up every building's extra commerce
   for every building of every other city. Both scans grew with the square of 36
   buildings.

Before, the largest entries over 20 turns from turn 451 (processor time over all
threads):

| Entry                              | Calls before | Before ms | Before MiB | After ms | After MiB |
| :--------------------------------- | -----------: | --------: | ---------: | -------: | --------: |
| `modifiers:collect`                |      457,940 | 1,127,532 |    677,720 |   78,565 |    39,457 |
| `kernel:ai_turns` (AI waves, wall) |           20 |   683,831 |    281,634 |   62,589 |    27,909 |
| `ai:cities`                        |          992 |   450,081 |    203,480 |   49,222 |    22,190 |
| `ai:military`                      |          992 |   400,263 |    213,406 |   23,417 |    12,999 |
| `great_people:planner`             |          992 |   244,379 |    110,904 |   12,495 |     4,547 |
| `ai:economy`                       |          992 |   210,445 |    152,454 |   25,691 |    16,951 |
| `ai:citizens`                      |          992 |   145,717 |     74,060 |   26,531 |     9,594 |
| `military:units`                   |          280 |   117,087 |     69,487 |    3,201 |     2,750 |
| `ai:civics`                        |          992 |    74,696 |     25,931 |   19,955 |     3,541 |
| `SetCityAssignmentsCommand`        |        3,372 |    71,193 |     36,171 |   10,162 |     4,079 |

On the final tree `modifiers:collect` makes 258,437 collections in those 20 turns, about
half as many as before, mostly because of `5085f9d`.

Turn systems on the turn's own thread, the same 20 turns:

| System                   | Calls | Before ms | Before MiB | After ms | After MiB |
| :----------------------- | ----: | --------: | ---------: | -------: | --------: |
| `military:units`         |   280 |   117,087 |     69,487 |    3,201 |     2,750 |
| `cities:production`      |   280 |    28,632 |     21,151 |    2,555 |     1,787 |
| `great_people:births`    |   280 |    22,031 |     15,111 |      953 |       638 |
| `cities:growth`          |   280 |    20,010 |     20,714 |    3,369 |     2,612 |
| `economy:gold`           |   280 |    14,568 |     12,200 |    1,848 |     1,377 |
| `cities:assign_work`     |   280 |    12,463 |     10,354 |    1,652 |     1,107 |
| `global_warming:warming` |    20 |    12,451 |      9,079 |    1,343 |       863 |
| `religion:city_turns`    |   280 |    11,416 |      6,461 |      921 |       508 |
| `barbarians:behavior`    |    20 |     8,522 |      3,883 |      306 |       176 |
| `revolution:instability` |   280 |     6,157 |      5,397 |      998 |       598 |

#### Active Corporations and the Optional Mods

From `ai450corp.json`, 4 turns, before and after (processor time):

| Entry                       |   Calls | Before ms | After ms |
| :-------------------------- | ------: | --------: | -------: |
| `modifiers:collect`         | 138,031 |   431,977 |   27,697 |
| `ai:civics`                 |     235 |   141,526 |    6,140 |
| `corporations:civic_valuer` |  10,854 |   122,096 |      398 |
| `corporations:planner`      |     235 |     8,881 |    2,131 |
| `corporations:executives`   |      74 |     1,611 |      390 |

The final tree makes 79,092 collections there. The before count, 138,031, is from before
`5085f9d`.

Active branches made a turn about 30% dearer than the same save without them, both
before (61.1 s against 46.7 s) and after (5.0 s against 3.8 s). Ranked by cost before
this pass:

1. **The corporations civic valuer** (122 s in 4 turns). It weighed every city's
   branches and maintenance again for each civic the planner scored. Each city's
   maintenance gathered a whole player calculation, and each player calculation rebuilt
   every city's running buildings for anarchy modifiers.
2. **Branch effects in city calculations.** `CorporationEffects` took 18.4 s of 48.4 s
   of collection time in an instrumented run after the first eight optimizations. Per
   branch city it asked the resource counts once for each active branch
   (`ConsumedBonusCount`), then again in maintenance, and it gathered the player's
   maintenance modifier as well (`x:corp_maintenance` 12.4 s, `x:corp_consumed` 6.9 s
   over 51,102 calls). `IsActive` (51,102 calls, 88 ms) and the headquarters branch
   count (4,464 calls, 155 ms) cost little.
3. **`corporations:planner`** (8.9 s before, 2.1 s after). `HeadquartersValuer` (4,159
   calls, 12 ms in 20 turns) and `ExecutiveWishes` (`corporations:executives`, 1.0 s in
   20 turns after) are minor.

Over 20 turns of the corporation save on the final tree, every optional mod's entries
together took 15.0 s of 104 s: `corporations:planner` 9.5 s, `corporations:civic_valuer`
2.1 s, `revolution:instability` 1.3 s, `corporations:executives` 1.0 s,
`espionage:planner` 0.9 s, `revolution:planner` 0.2 s. `votes:planner`,
`espionage:spies`, `events:turn`, `scripted_wonders:city_turns`, `espionage:allocation`,
`revolution:rebellions`, `votes:sessions` and `corporations:maintenance` were each 20 ms
or less. In the plain save before this pass, `revolution:instability` was the largest
(6.2 s in 20 turns), and its city ledgers made it so.

#### Optimizations

Each row is measured on the same save and turn count before and after its commit, with a
byte-identical final save. "330" continues `ai330.json` for 4 turns, "450" continues
`ai450.json` for 4 turns, "corp" continues `ai450corp.json` for 4 turns, and "550"
continues the turn-551 save for 4 turns. Times are processor time for the entry named.

| Commit    | Change                                                         | Subject | Measure                     |           Before |           After |
| :-------- | :------------------------------------------------------------- | :------ | :-------------------------- | ---------------: | --------------: |
| `6476e52` | One batched resource query for a city's traded resources       | 330     | `modifiers:collect`; run    |   45.3 s; 47.6 s |  36.4 s; 39.5 s |
| `a1f4ba8` | Power is asked only of a city holding a building that needs it | 330     | `modifiers:collect`; run    |   36.4 s; 39.5 s |  20.8 s; 22.5 s |
| `1420193` | Grants resolve only cities that built a granting building      | 330     | `modifiers:collect`; run    |   20.8 s; 22.5 s |  18.2 s; 19.2 s |
| `833dacb` | A scripted wonder is not resolved in a city without it         | 330     | `modifiers:collect`; run    |   18.2 s; 19.2 s |  14.6 s; 14.2 s |
| `8fb21e0` | The replacement scan visits only buildings that replace        | 330     | set resolution; run         |    6.5 s; 14.2 s |   5.0 s; 13.8 s |
| `927a9f6` | Empty per-building maps are passed over in building effects    | 330     | `modifiers:collect`; MiB    | 13.9 s; 16.9 GiB | 10.3 s; 8.9 GiB |
| `013cf71` | One city-group layout per resource count under exports         | 450     | `modifiers:collect`; run    |   24.3 s; 24.0 s |  22.5 s; 22.6 s |
| `e853955` | Only cities whose buildings reach others are resolved          | 450     | `modifiers:collect`         |           22.5 s |          20.3 s |
| `35c72a6` | Only cities that could run an anarchy building are resolved    | corp    | `modifiers:collect`         |           46.8 s |          38.0 s |
| `cb1626d` | Branch values gathered once per AI segment for all civics      | corp    | `corporations:civic_valuer` |            4.3 s |           0.5 s |
| `ef252c2` | One resource query per branch city for outputs and maintenance | corp    | `modifiers:collect`; run    |   37.7 s; 31.9 s |  28.7 s; 26.4 s |
| `5085f9d` | Promotions validated only for the unit's combat type           | 450     | collections; `ai:military`  |   105,135; 7.2 s |   54,028; 5.7 s |
| `29cea16` | Hunting odds reckoned once per enemy tile                      | 550     | `ai:military`; run          |  114.1 s; 85.5 s |  24.5 s; 38.5 s |

The temporary instrumentation that found these is not committed. It covered time per
modifier source and scope, the parts of `CityData.Active`, the deal arithmetic, and
sampled call stacks of collections. One change was measured and dropped: memoizing
`ConnectedCounts` and city connections in the city read scope saved 1.5 s of 23 s. Each
city calculation asks every owned city's network only once, so the memo had nothing to
share, and it would have made World depend on the Cities read scope.

Every change keeps the result by construction. Each one either skips work that adds only
zero lines, or tests a necessary condition first: the running set only narrows the
constructed and granted buildings. The rest reuse a value that does not depend on the
loop variable, within a read that issues nothing. The ScriptedWonders pre-check changes
only which exception a save with an unknown building id raises.

#### Verification

- Final saves of the full continuations are byte-identical to the `f0931c9` baseline:
  `ai330.json` + 40 turns (turn 371, hash `2eea532a9f68e438`), `ai450.json` + 20 turns
  (turn 471, `6eedba278a9d2381`), `ai.json` + 20 turns (turn 271, `e23a15c0e47ebab3`),
  the new 100-turn game (turn 101, `9bf38cf7bc3e5245`), and `ai450corp.json` + 4 turns
  (turn 455, `24a7278a6d3bddb2`).
- On the final tree, `ai450corp.json` + 4 turns prints the same hash with
  `--reload-every 2`, with `--background` and with `DOTNET_PROCESSOR_COUNT=1`. This
  covers the paths `mise run check:sync` never reaches: active branches,
  `AiContext.Derived`, deal groups.
- Repeating a 4-turn continuation reproduces its hash, with or without temporary
  instrumentation.

#### Results and the 450-Turn Estimate

| Run (profiled, headless)        |  Before |  After |
| :------------------------------ | ------: | -----: |
| New game, 100 turns             |  24.4 s | 21.5 s |
| `ai.json`, 20 turns from 251    |  50.8 s | 21.6 s |
| `ai330.json`, 40 turns from 331 | 428.3 s | 67.1 s |
| `ai450.json`, 20 turns from 451 | 956.5 s | 82.4 s |
| `ai450corp.json`, 4 turns       | 287.9 s | 26.2 s |

A turn at turn 450 now costs 14 times a turn at turn 100 (3.8 s against 0.27 s), against
144 times before. The estimate integrates per-turn wall time between four anchors:
advances 92 to 101 of the new game, and the mean turns from 251, 331 and 451. It
interpolates log-linearly, because the cost grew about fivefold per 100 turns before.

| 450-turn six-player game, headless | Turns 1-100 | 100-250 | 250-350 | 350-450 |         Total |
| :--------------------------------- | ----------: | ------: | ------: | ------: | ------------: |
| Before                             |        24 s |   133 s |   481 s | 2,176 s |  about 48 min |
| After                              |        22 s |    75 s |   116 s |   232 s | about 7.5 min |

Past turn 450 the armies grow: the continued game holds 614 units by turn 551. The
before curve, extrapolated at fivefold per 100 turns, would cost about 200 s per turn by
turn 550 and several hours for turns 450 to 550. That fits the reported hours. Turns
with active corporations cost about 30% more than this estimate, and the Godot client
adds its own work. On the final tree, turns 552 to 555 take 8 to 9 s each (13 s for the
first, which compiles). Before the last commit they took 17 to 23 s.

#### Still Slow, Ranked

From the final tree, 4 turns from turn 551 (38 cities, 619 units, 38.5 s) and 20 turns
from turn 451:

1. **AI military planning with large armies.** `ai:military` took 24.5 s of processor
   time in 4 turns at turn 551. After `29cea16` it still previews combat for every
   hunter and tile in reach, and against every defender on that tile
   (`CombatService.BestDefender`). That cost grows with units squared.
2. **City calculations under resource exports.** `modifiers:collect` still averages 170
   to 290 µs per call. Its largest part is a city's available resources while its owner
   exports a resource: the export arithmetic traverses the network of every owned city
   (`ConnectedCounts`) for each city calculation, about 600 µs per city with deals. One
   traversal per network per read would need a cache that outlives one calculation.
3. **The per-city ledger cache (not built).** A ledger cached per city across
   calculations would need a state revision that every mutation bumps. Core has none:
   turn systems and commands write state directly, and about 20 modifier sources read
   inputs beyond the city (units on the tile, deals, other players' civics, timers),
   while AI forks plan in parallel. Its gain is bounded by `modifiers:collect`: 79 s of
   processor time, summed over threads, in the 20 turns from 451, against 82 s of wall
   time. Realistically it would save 30 to 50% of that, and it would mean touching every
   writer of city, player and team state.
4. **AI planners' fixed cost.** `ai:cities` (49 s in 20 turns from 451), `ai:citizens`
   (27 s), `ai:economy` (26 s), `ai:civics` (20 s) and `corporations:planner` (9.5 s
   with branches) lead. Each is now within a factor of two of the collections it makes.
5. **Collector pauses.** These are 16% of a late turn after this pass (597 of 3,842 ms
   at turn 451), against 8% before. Allocation fell tenfold, from 48.9 to 4.7 GiB per
   turn, but the AI threads still pause together.

### Pass 15: Turn Processing from Two Analyses

- **Date**: 2026-11-23
- **Commits**: `2e12f467`, `c0fc4b74`, `e2628324`, `08bd2df9`, `bb8398f1`, `61a2c023`,
  `274bd64c`, `0e6e067e`, `1ee3383f`, `db6640c6`, `312b2397`

The owner's priority was faster turns. Two independent analyses of the Pass 14 tree
proposed 32 candidates: fifteen from one (F1 to F15) and seventeen from the other (N1 to
N17). This pass checked each claim in the code, built the ones that held, and measured
each one on its own. Every accepted change leaves every final state byte-identical.

#### Method, Saves and Hashes

- Same machine as Pass 14, Release builds, other agents sharing it (load average 0 to
  2). One heavy run at a time.
- Each step was measured with `mise run ai:play -- --load SAVE --turns 4 --profile DIR`.
  The figure is the mean wall time of the later turns, leaving out the first, which
  compiles. The same binary varies by about 5% on this machine, and by up to 20% when
  one turn is an outlier: same-binary runs from turn 451 spanned 1,498 to 1,868 ms.
  Small gains were therefore judged on the profiler entry they target, and on repeat
  runs.
- "451" continues `ai450.json` (Pass 14's save) for 4 turns. "552" continues the
  turn-551 save from Pass 14 for 4 turns. "New game" is
  `--seed 3 --players 6 --turns 100`.
- Each `mod.json` bump changes the content hash, which a save must match to load. The
  measurement saves were therefore copied with the current tree's `ContentHash` and
  `Mods` header after every bump (a scratch script, not committed). Their game state was
  not touched.
- Reference hashes, unchanged by every commit: 451 + 4 turns `975963b591c0c71e`; 451 +
  20 turns `6eedba278a9d2381`; 552 + 4 turns `11d283f0b52d0e80`; new game
  `9bf38cf7bc3e5245`. On the final tree, `--verify-read-epochs` printed the same hashes
  for 451, 552 (with `--background`) and the new game. Pass 14's synthetic save with
  corporation branches (`ai450corp.json` + 4 turns, reheaded) printed Pass 14's
  `24a7278a6d3bddb2` with it, which covers active branches under the kernel memos.

#### Accepted

Turn walls are per later turn. Entries are processor time summed over threads, per 4
turns. Each "before" is the previous row's tree.

| Commit     | Candidate         | Change                                                                |          451 turn (ms) | 552 turn (ms) | Entry evidence                                                        |
| :--------- | :---------------- | :-------------------------------------------------------------------- | ---------------------: | ------------: | :-------------------------------------------------------------------- |
| (baseline) |                   | Pass 14 tree, `main` at `43c616cf`                                    |                  4,148 |         7,837 | 5,030 / 9,626 MiB per turn; collector 676 / 1,027 ms                  |
| `2e12f467` | F1                | AI players run in turn by default (`AiWaveLimit = 1`)                 |                  2,506 |         5,011 | new game 22.2 → 14.7 s                                                |
| `c0fc4b74` | F2 (N8 step 2)    | No heal rate for a unit already at full health                        |                  2,411 |         4,169 | `military:units` 755 → 172 (451), 5,182 → 610 (552)                   |
| `e2628324` | F4 (N2)           | Cached `Ledger`, lazy totals, `ModifierSink.Total`                    |                  2,277 |         3,956 |                                                                       |
| `08bd2df9` | F5                | A movement query derives per-unit step inputs once                    |                  2,254 |         3,388 | `ai:military` 5,987 → 3,613 (552)                                     |
| `bb8398f1` | F8 (N4 steps 1-2) | Best defender from defence strength alone                             |                  2,258 |         3,319 | `ai:military` 3,613 → 3,294; collections 46,623 → 42,537 (552)        |
| `61a2c023` | F3                | Kernel read epochs; one city read scope per AI segment                |                  1,804 |         2,621 | `ai:cities` 2,709 → 1,113 (451)                                       |
| `274bd64c` | N3                | Modifier sums kept per read epoch (generalised to every scope)        |         1,655 to 1,818 |         2,484 | collections 18,867 → 12,128 (451), 42,537 → 23,171 (552)              |
| `0e6e067e` | F7 (N5)           | Commerce sliders priced on an economy forecast                        |                  1,661 |         2,273 | `ai:economy` 991 → 254 (451), 1,078 → 255 (552)                       |
| `1ee3383f` | N6                | City groups with one flood per group; deals scanned once              | 1,763 → 1,518 to 1,584 | 2,302 → 2,099 | 1,197 → 1,069 MiB (451)                                               |
| `db6640c6` | (new)             | Connected resource counts kept per read epoch (`ReadEpochMemo`)       |         1,498 to 1,553 |         1,990 | exporter path inside epochs 1,226 → 711 (451)                         |
| `312b2397` | N11 (half)        | The citizen planner asks garrison and threat without a full city view |         1,502 to 1,616 |         1,976 | `ai:citizens` 946 to 1,108 → 794 to 847 (451), 880 to 958 → 707 (552) |

The `1ee3383f` row is measured against a fresh run of `0e6e067e`, taken back to back,
which explains why its "before" differs from the row above. Those notes:

- **F1.** The speculative waves cost more than they saved at every size measured (seed
  3, 100 turns, total wall, equal hashes in every pair):

  | Game                      | Max waves | Width 1 | Width 2 |
  | :------------------------ | --------: | ------: | ------: |
  | 2 players                 |    11.9 s |  11.7 s |         |
  | 4 players                 |    15.6 s |  13.2 s |         |
  | 6 players                 |    22.2 s |  14.7 s |  17.6 s |
  | 8 players                 |    29.7 s |  16.8 s |         |
  | 8 players, standard world |    31.1 s |  16.9 s |  22.2 s |

  On the final tree the gap remains: 6 players 14.0 to 14.5 s at width 1 against 20.0 s
  at max, 8 players 15.8 s against 27.9 s, 451 1,541 to 1,564 ms per turn against 2,339
  ms. Waves stay available as an experimental, off-by-default preference, "Parallel AI
  planning (experimental)" on the setup screen under "This computer"
  (`"ParallelAiPlanning": true` in `user://preferences.json`; it asks for a quarter of
  the processors, two to four, so not the unlimited width measured above). The
  preference is per machine and never enters saves, hashes or lobbies. The lockstep
  tools still exercise waves. `hash-trace --waves N|max` selects the width, and
  `mise run check:sync` runs a fifth process with `--waves max`. Tests that are about
  waves pin `AiWaveLimit = int.MaxValue`.

- **F3 and N3.** The first analysis wanted one read scope per AI segment, held by the
  kernel. The second wanted a city sink cached in the Cities read scope. Both are built
  on one kernel seam, the read epoch (see DESIGN.md), which knows no rules. A debug
  guard, `Simulation.VerifyReadEpochs` (`hash-trace --verify-read-epochs`), hashes the
  state at each end of an epoch and throws on a difference. Its first run found that AI
  planners draw RNG outside commands, so an epoch promises the state and not the RNG
  stream.

- **F7.** The risks the first analysis left unchecked were checked: no subscriber reacts
  to a commerce-rate command, the recorded command list is compared nowhere, and
  `ResearchEconomyTests` checks that the forecast equals `Calculate` for 60 random rate
  vectors per player, with a process city, a city in disorder and an occupied city.

- **N6 and the epoch memo.** A temporary probe at 451 put `AvailableResourceCounts` at
  5.1 s of processor time per 4 turns over 7,508 calls, 2.2 s of it in group building.
  N6 made group membership one flood per group, through a default method on
  `ICityConnectionService` that a replacement service still answers pair by pair, and
  scanned the deals once. The remaining cost was each group member's own flood, which
  the epoch memo now shares within an AI segment. A memo of the whole group layout was
  tried on top and dropped: it reused 756 of 1,357 builds at about 0.1 ms each.

#### Rejected and Deferred

Every candidate that was not accepted, with its numbers. "Deferred" means measured only
as an upper bound, or not attempted.

| Candidate                                       | Verdict   | Evidence                                                                                                                                                                                                                                                                                      |
| :---------------------------------------------- | :-------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| N1 (trade routes)                               | Rejected  | Premise false. `MAX_TRADE_ROUTES` is `"0"` in the Foundation rule constants, so `TradeRouteService.Calculate` returns on its first line. City `TradeEffects` took 13 to 16 ms per 4 turns at 552 over 4,306 to 6,545 calls.                                                                   |
| N7 (`MayRun` for free promotions)               | Rejected  | 552: 2,302 → 2,280 ms; 451: 1,763 → 1,870 ms (noise). This matches the first analysis's prototype. Unit `BuildingMilitaryEffects` is now 625 ms per 4 turns at 552, and the running set it needs is already in the read scope.                                                                |
| F6 (batched eligibility)                        | Rejected  | F3 absorbed it. `ValidateBatch` only shares the city read scope, which epochs already share. A prototype that primed each city's buildings through it before scoring took `ai:cities` from 900 to 950 up to 1,195 ms at 451, because it serialised validation that `ParallelScoring` spreads. |
| N9 (`ProvidesPower` early exit)                 | Rejected  | `ai:cities` 945 → 900 ms (451) and 612 → 657 ms (552); walls within noise. The resource answer it skips is already kept in the read scope.                                                                                                                                                    |
| N13 (maintenance)                               | Rejected  | 451 wall 1,657 ms (one 2,340 ms outlier), 552 wall 2,009 against 1,990 ms. `economy:gold` 472 to 495 → 501 (451) and 638 → 612 (552); `ai:civics` 530 to 574 → 531 and 503 → 444; `ai:economy` 199 to 212 → 227 and 176 → 189. Mixed, within noise.                                           |
| N17a (`Array.IndexOf` in naval entry)           | Rejected  | `ai:military` 1,225 to 1,356 → 1,267 ms (451), 2,419 to 2,674 → 2,317 ms (552); walls 1,677 and 2,005 ms. Within noise: naval units rarely test a land tile.                                                                                                                                  |
| N11, second half                                | Not taken | Skipping the automatic assignment when production is emphasised changes which commands are issued.                                                                                                                                                                                            |
| F9, N2 steps 3-4 (zero-value keys)              | Deferred  | Not measured. It spans building lines, `CityYields.AddPlot` and `PlotYieldService.AddThresholds`; the building lines alone took 416 ms per 4 turns at 451 in the probe.                                                                                                                       |
| N4 step 3 (one preview for the chosen defender) | Deferred  | Not measured. F8 took defender choice off the full calculation; `UnitOrders.Odds` still previews the chosen defender once more.                                                                                                                                                               |
| F10 (promotion keys)                            | Deferred  | Unit `PromotionEffects`: 53 ms per 4 turns at 552.                                                                                                                                                                                                                                            |
| F11 (scripted wonders per unit)                 | Deferred  | Unit `ScriptedWonderService`: 427 ms per 4 turns at 552 over 16,230 calls.                                                                                                                                                                                                                    |
| F12 (yes/no eligibility)                        | Deferred  | Not measured. Part of `ai:cities`: 587 ms per 4 turns at 552.                                                                                                                                                                                                                                 |
| F13 (combat preview lookups)                    | Deferred  | Not measured. Inside `ai:military`.                                                                                                                                                                                                                                                           |
| F14 (wave traces)                               | Moot      | Waves are off by default (F1).                                                                                                                                                                                                                                                                |
| F15 (kernel linear scans)                       | Deferred  | Not measured.                                                                                                                                                                                                                                                                                 |
| N8 step 1 (unit effects once)                   | Deferred  | F2 took `military:units` to 172 ms (451) and 610 ms (552). This step is bounded by that.                                                                                                                                                                                                      |
| N10 (civic effects)                             | Deferred  | City `CivicEffects`: 308 ms per 4 turns at 552.                                                                                                                                                                                                                                               |
| N12 (great person planner)                      | Deferred  | `great_people:planner`: 177 ms (451) and 194 ms (552) per 4 turns, from 2,370 and 6,331 ms before this pass.                                                                                                                                                                                  |
| N14 (`UInt128` combat odds)                     | Deferred  | Not measured. F8 removed odds from defender choice.                                                                                                                                                                                                                                           |
| N15 (sea yields, state religion)                | Deferred  | City `ReligionEffects`: 277 ms per 4 turns at 552.                                                                                                                                                                                                                                            |
| N16 (corporation branches)                      | Deferred  | No corporation exists in the measured saves (Pass 14), so nothing could show a gain.                                                                                                                                                                                                          |
| N17b (culture anger players)                    | Deferred  | Not measured.                                                                                                                                                                                                                                                                                 |

#### Where the Analyses Disagreed

- **Waves.** Only the first analysis measured the speculative waves, and it found that
  they cost more than they save (F1). The second analysis measured with waves on
  throughout. The first was right at every size tried.
- **Trade routes (N1).** The second analysis ranked this "very high". The first
  analysis's per-source timing showed it at 16 ms. The content switches trade routes
  off, so the first was right.
- **Free promotions (N7).** The second analysis expected a medium-high gain, and the
  first had prototyped it with none. Measured here with none.
- **Where the reuse lives (F3 against N3).** The first analysis wanted a kernel span and
  the second a Cities-scope cache. Both were built on the kernel span, so that World
  (connected resource counts) and Core (modifier sums) reuse it without a dependency on
  Cities.

#### Results

Final tree, three runs each, per later turn:

| Run                 | Before (Pass 14 tree) |                  After | Systems before / after |      AI before / after | Allocated per turn before / after | Collector per turn before / after |
| :------------------ | --------------------: | ---------------------: | ---------------------: | ---------------------: | --------------------------------: | --------------------------------: |
| 451, 4 turns        |              4,148 ms |      1,541 to 1,564 ms |       740 / 722-762 ms |     3,393 / 740-758 ms |                 5,030 / 1,008 MiB |                    676 / 76-88 ms |
| 552, 4 turns        |              7,837 ms |      1,981 to 2,066 ms |     2,042 / 886-915 ms | 5,779 / 1,042-1,095 ms |                 9,626 / 1,536 MiB |                1,027 / 120-125 ms |
| 451, 20 turns       |              3,765 ms |      1,154 to 1,168 ms |       810 / 565-584 ms |     2,943 / 560-564 ms |           4,710 / 1,018-1,049 MiB |                    604 / 75-78 ms |
| New game, 100 turns |        22.2 s (total) | 13.4 to 14.5 s (total) |                        |                        |                      161 / 41 MiB |                         45 / 4 ms |

A turn at 451 is 2.7 times faster and a turn at 552 is 3.9 times faster. Turn systems
are now half of a late turn.

`mise run benchmark`, Pass 14 tree against the final tree:

| Benchmark                                      |                 Before |                  After |
| :--------------------------------------------- | ---------------------: | ---------------------: |
| World generation, seeds 1, 42, 987654          | 283.6, 190.8, 258.2 ms | 258.6, 182.0, 227.9 ms |
| Fifty-city turn                                |                 324 ms |                 262 ms |
| Eight-player preparation (99 turns, save/load) |              31,366 ms |              13,192 ms |
| Eight-player AI decisions at turn 100          |                 192 ms |                  52 ms |

#### Still Slow, Ranked

From the final tree, 4 turns at 451 and at 552 (processor time per 4 turns):

1. **City building effects outside read epochs.** `modifiers:collect` is 4.4 s (451) and
   5.9 s (552). City `BuildingEffects` made up 84% of it at 451 in the probe after N6,
   and 68% at 552 on the final tree (4,006 of 5,912 ms). Most of that is a city's
   available resources while its owner exports one. Turn systems collect outside any
   epoch (2,600 of 3,971 calls at 451, 1.2 to 1.4 s), and every one floods each member
   of each group ahead of the city. One flood per group would need proof that the
   network's edges are symmetric. `RiverEdge` is not written symmetrically, which is why
   the group copies take the largest count over members. A read epoch around each turn
   system's read phase would need those systems split into a read pass and a write pass.
2. **AI military with large armies.** `ai:military` is 1.3 s (451) and 2.5 s (552), the
   largest planner. It still previews combat per hunter, tile and defender (F13, N14).
3. **City turn systems.** `cities:growth` (0.8 to 1.1 s), `cities:production` (0.6 to
   0.9 s), `economy:gold` (0.5 to 0.7 s) and `cities:assign_work` (0.5 to 0.6 s) run
   outside epochs, so each recalculates its city's ledgers.
4. **AI city and citizen planners.** `ai:cities` (1.0 and 0.6 s) and `ai:citizens` (0.9
   and 0.7 s). F12 and the second half of N11 would trim them.
5. **Unit-scope sources.** `BuildingMilitaryEffects` (625 ms) and
   `ScriptedWonderService` (427 ms) at 552, over 16,230 unit collections (F11).

### Pass 16: Repeated Reads Inside One Query

- **Date**: 2026-11-23
- **Commits**: `b5bbc0c9`, `2c544728`, `5f0f631d`

This pass profiled the Pass 15 tree again, from the late saves, from a new game, and
from an eight-player game on a standard map through turn 150. It took the three exact
changes the profile supported. Every final state is byte-identical.

#### Method, Saves and Hashes

- Same machine and Release builds as Pass 15. Other agents shared the machine; the load
  average was 0.3 to 5 during the runs quoted here. Base and candidate builds were run
  alternately (`git checkout REV -- src tests`, then rebuild), never one after the other
  in blocks.
- Late runs continue the Pass 14 saves for 8 turns: "451" is `ai450.json`, "552" the
  turn-551 save. The figure is the mean wall time of the last 6 turns. The first two
  turns after a load include JIT tiering; on the new code the second is about 400 ms
  slower, and the gap disappears with `DOTNET_TieredCompilation=0`.
- "New game" is `--seed 3 --players 6 --turns 100`. "New8" is
  `--seed 3 --players 8 --world foundation:worldsize_standard --turns 150`. Both give
  the total wall.
- Entries are processor time summed over threads per 8 turns (late runs) or per game.
- Saves were re-headed after every `mod.json` bump, as in Pass 15.
- Reference hashes, unchanged by every commit: 451 + 4 `975963b591c0c71e`, 451 + 20
  `6eedba278a9d2381`, 552 + 4 `11d283f0b52d0e80`, new game `9bf38cf7bc3e5245`,
  corporation save + 4 `24a7278a6d3bddb2`. Added for this pass: 451 + 8
  `f8a688851542c921`, 552 + 8 `b26ccf369976e5e1`, new8 `a9ba4f3b5780707a`.

#### Baseline: Where a Turn Went

The Pass 15 tree (`29ce4192`), three alternating runs at 451 and 552 and two for the new
games. Pass 15 gave the same tree 1,541 to 1,564 ms per turn at 451 and 1,981 to 2,066
ms at 552, from 4 turns with the first left out. The figures here are lower because they
average turns 3 to 8 of 8, after JIT tiering has settled; they are not comparable across
the two passes.

| Run          |         Turn wall | Allocated per turn | Modifier collections |
| :----------- | ----------------: | -----------------: | -------------------: |
| 451, 8 turns | 1,209 to 1,239 ms |            985 MiB |               22,375 |
| 552, 8 turns | 1,736 to 1,755 ms |          1,475 MiB |               43,420 |
| New game     |    13.7 to 14.4 s |             41 MiB |               64,691 |
| New8         |    24.7 to 24.9 s |             96 MiB |              203,428 |

The largest entries (processor time):

| Entry                   | 451, 8 turns | 552, 8 turns | New game |     New8 |
| :---------------------- | -----------: | -----------: | -------: | -------: |
| `modifiers:collect`     |     6,575 ms |     9,358 ms | 2,556 ms | 4,043 ms |
| `ai:military`           |        1,878 |        3,787 |    2,064 |    3,038 |
| `ai:cities`             |        1,310 |        1,138 |      933 |    1,542 |
| `cities:growth`         |        1,265 |        1,678 |      610 |      988 |
| `ai:citizens`           |        1,234 |        1,256 |      793 |    1,200 |
| `cities:production`     |          974 |        1,324 |          |      744 |
| `ai:civics`             |          817 |          812 |      663 |    1,141 |
| `economy:gold`          |          749 |          959 |          |          |
| `world:sight_recompute` |          652 |          802 |    1,443 |    2,781 |
| `MoveUnitPathCommand`   |          533 |          726 |    1,030 |    2,309 |
| `religion:city_turns`   |          523 |          555 |          |          |
| `military:units`        |          298 |          868 |          |          |
| `world:improvements`    |          106 |              |      929 |    1,322 |
| `barbarians:behavior`   |          140 |          181 |          |    1,056 |
| `kernel:state_hash`     |          329 |          239 |    1,608 |    5,170 |

Findings:

- **The same sums, asked again within one step.** A temporary probe counted, per 4 turns
  at 451, the collections that repeated one made earlier in the same system or command:
  677 of 829 in `cities:growth`, 227 of 364 in `cities:production`, 152 city and 260
  player collections of their totals in `economy:gold`, 152 of 304 in
  `cities:assign_work`, 234 of 386 in the `SetCityAssignmentsCommand` apply, and 839 of
  1,800 in `military:units` (2,437 of 4,971 at 552). About 3.4 s of collection ran
  outside any read epoch, against 0.9 s inside.
- **Collecting a city is mostly its resources.** Of 6,070 City `BuildingEffects`
  collections over 8 turns at 451, `Bonuses` took 2,482 ms (63%), local effects 492,
  active buildings 437 and global effects 391. Inside it, the exporter path
  (`AvailableResourceCounts`) took 2,764 ms; network floods
  (`ResourceNetwork.ConnectedCounts`, uncached) ran 27,082 times for 2,111 ms, 78 µs
  each, and each `Reach` spent 17 µs of it resetting its search (813 of 3,040 ms).
- **The early game has no superlinear term.** New8 turns rise from about 90 ms to 230 to
  290 ms by turn 150, in step with units and cities. The largest early costs are sight
  (19 ms per turn in new8), unit paths, AI planners and `kernel:state_hash`.
- **The state hash is a fifth of a tool run.** `kernel:state_hash` is 34.5 ms per turn
  in new8 (21% of its wall). Only lockstep multiplayer and the tools hash every turn, so
  a single-player game never pays it; a multiplayer game does.
- **World generation and start are small.** `mise run benchmark` on the base: generation
  309.65, 203.91 and 294.71 ms for seeds 1, 42 and 987654; fifty-city turn 289.54 ms;
  eight-player preparation 14,481 ms; AI decisions at turn 100 57.60 ms.

#### Accepted

Alternating runs, per later turn (mean of the last 6 of 8):

| Commit     | Change                                                       |       451 turn |       552 turn | Entry evidence (per 8 turns)                                                                                                                                    |
| :--------- | :----------------------------------------------------------- | -------------: | -------------: | :-------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| (baseline) | Pass 15 tree, `29ce4192`                                     |       1,220 ms |       1,743 ms | 985 / 1,475 MiB per turn                                                                                                                                        |
| `b5bbc0c9` | Thread-local read spans share a query's modifier sums        | 1,025 to 1,075 | 1,512 to 1,515 | collections 22,375 → 17,963 (451), 43,420 → 38,982 (552); `cities:production` 974 → 465, `economy:gold` 749 → 330, `ai:civics` 817 → 373 (451); 821 / 1,265 MiB |
| `2c544728` | A refreshed unit's moves are asked again only after a change | 1,018 to 1,066 | 1,461 to 1,476 | `military:units` 301 to 330 → 175 (451), 906 to 1,120 → 576 (552); its allocation halves; collections → 16,352 / 34,341                                         |
| `5f0f631d` | One network flood answers a city's religion spread links     | 1,012 to 1,045 | 1,434 to 1,473 | `religion:city_turns` 579 to 610 → 355 to 360 (451), 714 to 722 → 324 to 360 (552); 805 / 1,221 MiB                                                             |

- **Read spans (`b5bbc0c9`).** Pass 15's read epochs made memos live only inside an AI
  segment. A read span is the same promise held by one thread: it opens around the
  outermost `CityReadScope` query, `ICityProductionService.Calculate` and
  `IPlayerEconomyService.Calculate`, only when nothing is open, and the kernel ends it
  at its next write (see DESIGN.md). Opening inside a command is allowed, because a
  command's own writes end it. `--verify-read-epochs` checks spans too; it takes about
  100 s per turn at 451.
- **Unit refresh (`2c544728`)** and **religion spread (`5f0f631d`)** move the walls by
  less than the noise (1 to 3%). They were kept on their entries, which are
  deterministic in calls and allocation and fall by 40 to 50%.

#### Rejected

| Candidate                               | Evidence                                                                                                                                                                                                                                                                                                                            |
| :-------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Validation inside a read epoch          | `TryApply` kept or opened an epoch around `Validate`, aimed at `ReviewCivicGoalCommand` and `ReviewCampaignGoalsCommand` (287 and 280 ms of validation per 4 turns at 451). Collections 17,961 → 17,118 (451) and 38,981 → 37,727 (552); walls 1,027 → 1,017 and 1,511 → 1,479 ms. Within noise, and it widens the kernel contract. |
| Early game (all three commits together) | Not a candidate but a check: new game 13.7 / 14.4 → 12.7 / 13.5 s, new8 24.7 / 24.9 → 25.0 / 26.0 s, alternating. Within noise; allocation fell 41 → 37 and 96 → 87 MiB per turn.                                                                                                                                                   |

#### Results

Alternating runs of the base and the final tree (three at 451 and 552, two otherwise),
load 0.3 to 5:

| Run          |            Before |             After | Change | Systems before / after |    AI before / after | Allocated per turn before / after |
| :----------- | ----------------: | ----------------: | -----: | ---------------------: | -------------------: | --------------------------------: |
| 451, 8 turns | 1,209 to 1,239 ms | 1,012 to 1,045 ms |   −16% |   583-594 / 450-469 ms | 576-602 / 515-523 ms |                     985 / 805 MiB |
| 552, 8 turns | 1,736 to 1,755 ms | 1,434 to 1,473 ms |   −17% |   808-824 / 603-609 ms | 898-902 / 801-830 ms |                 1,475 / 1,221 MiB |
| New game     |    13.7 to 14.4 s |    12.7 to 13.5 s |  noise |                        |                      |                       41 / 37 MiB |
| New8         |    24.7 to 24.9 s |    25.0 to 26.0 s |  noise |                        |                      |                       96 / 87 MiB |
| Corporations | 1,323 to 1,366 ms | 1,214 to 1,318 ms |  noise |   610-631 / 509-537 ms | 670-693 / 634-709 ms |                   1,076 / 855 MiB |

"Corporations" is Pass 14's synthetic save with corporation branches, 4 turns, the mean
of the last 2. Its collections fell from 14,318 to 9,612 per 4 turns.

`ai:cities` rose in every pair: 1,310 to 1,337 → 1,384 to 1,483 ms per 8 turns at 451,
1,138 → 1,244 to 1,285 at 552, and 662 → 877 to 975 per 4 turns on the corporation save,
with the same calls and allocation. It runs inside AI epochs, where no span opens. The
cause was not found; the turn walls fall regardless.

`mise run benchmark`, single samples (load about 4 before, 3 to 5 after):

| Benchmark                                      |                    Before |                     After |
| :--------------------------------------------- | ------------------------: | ------------------------: |
| World generation, seeds 1, 42, 987654          | 309.65, 203.91, 294.71 ms | 351.75, 218.55, 294.48 ms |
| Fifty-city turn                                |                 289.54 ms |                 248.35 ms |
| Eight-player preparation (99 turns, save/load) |                 14,481 ms |                 12,548 ms |
| Eight-player AI decisions at turn 100          |                  57.60 ms |                  44.99 ms |

World generation is unchanged code; its spread is load.

Verification on the final tree: the five reference hashes printed again, and
`--verify-read-epochs` (which now checks spans) printed the same hashes for 451 + 4 (7
minutes) and the new game (17 minutes). `mise run check:sync`, `mise run test`,
`mise run test:worldgen` and `mise run build:game` pass.

#### Still Slow, Ranked

From the final tree, per 8 turns at 451 and 552:

1. **A city's ledger, rebuilt by each turn system.** `modifiers:collect` is still 5.0 to
   5.5 s (451) and 7.6 to 8.0 s (552). Each turn system reads a city in its own span, so
   eight systems each collect every city about once per turn, about 1 ms each, most of
   it resource floods (27,082 per 8 turns at 451, 78 µs each). The structural step is a
   city ledger kept across systems, invalidated by a kernel write revision, or turn
   systems split into a read pass and a write pass so one span covers the reads. One
   flood per group would also need the network's edges proved symmetric, which
   `RiverEdge` does not guarantee.
2. **AI military.** `ai:military` 1.5 s (451) and 3.6 to 3.8 s (552), the largest
   planner. It previews combat per hunter, tile and defender (Pass 15 F13, N14).
3. **City turn systems.** `cities:growth` (1.1 to 1.3 s and 1.6 s), `cities:assign_work`
   (0.7 and 0.9 s) and the `SetCityAssignmentsCommand` apply (0.7 and 0.8 s) still
   recalculate work and wellbeing per city; item 1 would cover most of them.
4. **AI city and citizen planners.** `ai:cities` (1.4 and 1.3 s) and `ai:citizens` (1.2
   to 1.3 and 1.3 to 1.5 s).
5. **Network search reset.** 17 µs per `Reach` (813 ms per 8 turns at 451), clearing
   map-sized arrays and rescanning the team's techs. Clearing only the touched tiles
   would cut it, but it was not measured on its own.
6. **Per-turn systems not yet examined.** `global_warming:warming` (one call per turn,
   595 to 682 ms per 8 turns at 451 and 822 to 892 at 552, about 75 to 110 ms per turn),
   `great_people:births` (386 to 439 and 556 to 573), `revolution:instability` (361 to
   406 and 514 to 546), `cities:culture` (363 to 421 and 519 to 549) and
   `relations:discover_contacts` (254 to 270 and 283 to 293). None was attempted; each
   should be checked for work that need not run every turn.
7. **The early game.** Sight (19 ms per turn in new8), unit paths, `world:improvements`
   and barbarian behaviour. Each is linear in units or plots; none was measured as a
   candidate. In multiplayer, `kernel:state_hash` (34.5 ms per turn in new8) is larger
   than any of them.

### Pass 17: City Ledgers Kept Across Writes

- **Date**: 2026-11-23
- **Commits**: `19663fc5`, `88d9b563`, `d1f2ea0b`, `aae3eca6`, `f3c8cc3f`, `71d661a2`,
  `258f53d1`, `aafb69ee`

This pass addresses item 1 of the Pass 16 "Still Slow" list: every turn system and AI
planner rebuilt each city's modifier ledger. The fix is structural. The kernel records
what may have been written, modules declare what writers write and what readers never
read, and `ModifierSink.Collect` keeps each source's lines across writes that cannot
affect them. The contract is in DESIGN.md under "Modifiers and ledgers", in the
subsection "Kept contributions, state domains and write windows". Every final state is
byte-identical.

#### Method, Saves and Hashes

- Same machine, saves and subjects as Pass 16. Other agents shared the machine, with a
  load average of 2 to 13 during the runs. The base tree (`8a86ce03`, extracted with
  `git archive`) and the final tree were run alternately, one subject at a time. Figures
  are the mean wall time of the last 6 of 8 turns ("skip2"), plus profile entries summed
  over 8 turns. Under this load, single runs vary by 10 to 20%. Only differences that
  repeat across pairs are reported as changes.
- Reference hashes on the final code: 451 + 4 `975963b591c0c71e`, 451 + 20
  `6eedba278a9d2381`, 552 + 4 `11d283f0b52d0e80`, new game `9bf38cf7bc3e5245`,
  corporations save + 4 `24a7278a6d3bddb2`, 451 + 8 `f8a688851542c921`, 552 + 8
  `b26ccf369976e5e1`, new8 `a9ba4f3b5780707a`. All eight match.

#### Choosing the Design

The candidates were tested by probes on the base tree at 451 + 8. Each probe compared
the ledger a collection produced with the previous one for the same context:

- 4,968 of 5,695 city collections (4.3 s) produced the same ledger as the previous one;
  81 differed. The repeated work was real.
- A single kernel write revision, which keeps a ledger only until the next write of any
  kind, would have served 5% of that time. Writes are too frequent: citizen
  reassignment, queue edits, AI intent commits and unit moves happen between almost any
  two reads.
- Declaring the cheap, frequent writers (work assignment, culture, production, gold,
  rates, AI intent) would serve 49%. Adding growth, moves and military units would serve
  62%, and every timer system 78%. The benefit depends on which writes a source may
  ignore, so the invalidation has to be per source and per state domain.
- So the kernel tracks named state domains with a stamp each, plus a stamp for the
  undeclared remainder, and keeps lines per source and context. Declarations are opt-in
  and conservative: an undeclared writer writes everything, and an undeclared source
  reads everything. Correctness never depends on a module declaring anything. Turn
  systems were not split into read and write passes; that would change every system's
  structure and still miss the AI's interleaved commands.

#### What Was Built

1. **Write windows and state domains** (`19663fc5`). Domains are registered paths of
   canonical state fields. Windows open around every command `Apply`, every turn system
   `Run`, and the kernel's own bookkeeping, and stamp what they declare. Handled events
   widen a window; nested and suspended windows compose. Kernel spans bound the reuse,
   so host edits between calls are always seen.
2. **The per-source cache** (`88d9b563`, `71d661a2`, `aafb69ee`). A
   `ConcurrentDictionary` keyed by (source index, context), shared by AI scoring
   threads, with immutable entries. Bounded at 32,768 entries and emptied when full, on
   state replacement, and at the end of the outermost kernel span. Two fixes followed
   measurement:
   - `ConcurrentDictionary.Count` takes every bucket lock, so reading it on each store
     serialised the parallel scoring threads. Modifier collection rose from 3.5 to 23.0
     s over new8, and from 5.9 to 7.4 s per 8 turns at 451, until the cache counted its
     own additions.
   - Unit and plot calculations, mostly one-off combat and placement previews, cost more
     to keep than they saved: `ai:military` took 3.5 s at 552 on the base tree and 6.5 s
     with them kept. Only city, player and team calculations are kept now.
3. **Verify mode** (`d1f2ea0b`). `Simulation.VerifyWrites`, exposed as
   `--verify-modifier-cache` on `hash-trace` and `ai:play`, recomputes every reused
   contribution and compares it line by line. It also checks every declared window, by
   hashing the state without its declared domains, to have written nothing else.
   `WriteWindowTests` use it to catch a lying writer and a lying source.
4. **Declarations through providers** (`aae3eca6`).
   `IStateReader.UnreadDomains(ContentDb)` lets a source that calls other modules'
   providers declare only what all of them declare (`UnreadByAll`). Private domains are
   counted unread by every reader. An event published outside any window now dispatches
   inside one, which closed a stamping gap found in review.
5. **The first declaration batch** (`f3c8cc3f`). `cities:work` and `cities:queue` cover
   the most frequent city writes. `ai:intent` (private) covers the AI's planning
   commits. `BuildingEffects`, the most expensive source, declares both city domains
   unread. It calls the resource suppliers and building-grant providers, so those seams
   (`ICityResourceSupply`, `IFreeBuildingGrants`) now bound their implementations to the
   same promise by default. The Corporations supplier meets it by inspection, and the
   verify mode checks it. Corporations' own source, `CorporationEffects`, stays
   undeclared.

Probe at 451 + 2, with miss reasons split, after each step:

| Step                                                            | Source time | Stale (written since) | Computed while a window wrote |
| :-------------------------------------------------------------- | ----------: | --------------------: | ----------------------------: |
| Cache, nothing declared                                         |    2,649 ms |                849 ms |                      1,689 ms |
| Work, queue and intent declared, Corporations supplier blocking |    2,623 ms |                753 ms |                      1,761 ms |
| With the seam contracts                                         |    2,360 ms |                474 ms |                      1,656 ms |

`BuildingEffects` fell from 1,985 to 1,537 ms per 2 turns. Most of what remains is reads
inside undeclared turn systems: `cities:growth` 390 ms, `great_people:births` 244,
`global_warming:warming` 179, `cities:culture` 166, `revolution:instability` 158,
`cities:production` 145 and `economy:gold` 101. A source that reads what an open window
may write is computed directly.

#### Results

All figures are from the final code (`b2f834ca`), with base and final run alternately in
three pairs. The third pair ran at load 8 to 11 and is left out. The first two ran at
load 2 to 5:

| Subject, per 8 turns unless stated                               | Base (pairs 1, 2) | Final (pairs 1, 2) |          Change |
| :--------------------------------------------------------------- | ----------------: | -----------------: | --------------: |
| 451, `modifiers:collect` (summed over threads)                   |  5,384 / 5,417 ms |   3,829 / 4,321 ms |     −20 to −29% |
| 451, wall per turn                                               |  1,015 / 1,037 ms |   1,026 / 1,011 ms | none measurable |
| 451, allocation per turn                                         |           805 MiB |            767 MiB |             −5% |
| 552, `modifiers:collect` (summed over threads)                   |  8,254 / 7,677 ms |   6,140 / 6,322 ms |     −18 to −26% |
| 552, wall per turn                                               |  1,494 / 1,514 ms |   1,462 / 1,487 ms |             −2% |
| 552, allocation per turn                                         |         1,221 MiB |          1,176 MiB |             −4% |
| Corporations save, wall per turn (2 turns, before the scope fix) |          1,287 ms |           1,313 ms |    within noise |
| New game, total (before the scope fix)                           |            14.9 s |             13.9 s |    within noise |
| New8, total (before the scope fix)                               |            23.9 s |             25.0 s |    within noise |

Collection time is summed over the AI's scoring threads, so much of the saving was
parallel time. Wall time per late turn moved by 2% or less, which is inside this
machine's noise. The pass cut work and allocation; it did not make late turns visibly
faster. The early game gains nothing either: it has few cities, and most of its writes
come from undeclared systems and unit moves.

`mise run benchmark` ran alternately on both trees at load 8 to 10, on `71d661a2`
(before the scope fix). Its single samples varied by up to a factor of two between the
two base runs: fifty-city turn 354 and 794 ms, eight-player preparation 14.1 and 17.4 s.
The final tree fell within that spread, at 277 and 261 ms and 20.7 and 14.2 s. No change
can be read from it.

Memory: the cache is emptied at the end of every outermost kernel call (a command, a
turn, one AI player's turn), so it never outlives one of them. A temporary counter on
the final code recorded the process-wide peak:

- fewer than 1,024 entries at 451 + 8 and at 552 + 8;
- fewer than 1,536 entries over new8;
- the 32,768-entry bound never reached in any of them.

Each entry is a key, a stamp and an array of references to existing ledger lines, so the
cache stays well under a megabyte. Allocation per turn fell, because reused
contributions allocate no new lines.

#### Network Floods

The resource network's edges are symmetric. Route and water modes, city nodes, access
and blockades are properties of a single plot. `RiverEdge(from, to)` reads the shared
edge from `from` only (bit `d`), and the corner edges at both shared vertices from both
plots. The reverse query reads bit `d + 3` of `to` instead, and `GameState.SetRiver`
always sets both bits. The only way to break the mirroring is the public
`Plot.RiverEdges` setter. The rules use it only on detached copies, but loading a save
or a scenario also goes through it, so a hand-edited save could carry an unmirrored bit.
`RiverGenerationTests.Generated_river_edges_are_mirrored_on_both_plots` checks every
generator. Reachability for one player and one query is therefore an equivalence, and
one flood could serve every city it reaches. That sharing was not built in this pass. It
is a candidate for the collection cost that remains.

#### Verification

All on the final code (`b2f834ca`) unless stated:

- The eight reference hashes, as listed under "Method, Saves and Hashes".
- The verify mode printed the reference hashes, with no difference and no undeclared
  write:
  - 451 + 20: 118 s.
  - 552 + 8: 69 s.
  - The corporations save + 4: 37 s.
  - New8, 150 turns: 489 s.
  - Before the scope fix, also on 451 + 4, 552 + 4 and the new game.
- `mise run test`, `mise run test:worldgen`, `mise run test:e2e`, `mise run check:sync`
  and `mise run build:game` pass.

#### Still Slow, Ranked

From the final tree at 552, per 8 turns:

1. **Ledgers read inside undeclared turn systems.** `modifiers:collect` is still 6.1 to
   6.3 s. Most of the remaining misses are reads by growth, great-people births, global
   warming, culture, revolution, production and gold while their own undeclared window
   is open. The next step is declaring those systems:

   - culture (`Culture` and the city state's culture fields);
   - production and gold (`Treasury` and the settlement fields);
   - growth (`FoodStored`, `Population`).

   Each needs a domain and a reader-side audit. Building effects read population and
   culture levels through grants and requirements, so the audit decides which
   declarations pay.

2. **AI military.** 4.0 s at 552, unchanged by this pass.

3. **Unit moves.** `MoveUnitPathCommand` writes units, sight and revealed plots, and the
   resource flood reads `Revealed`. A narrower domain for unit positions alone would
   keep ledgers across most moves.

4. **Corporations.** `CorporationEffects` is undeclared, so in a game with corporations
   every write recomputes it. Its module can declare it when its rework settles.

5. The Pass 16 items 2 to 7 are unchanged.

______________________________________________________________________

### Pass 18: The Per-Player Turn Chain Declared

- **Date**: 2026-11-23
- **Commits**: `bbdb6759`, `e3f3b182`, then the documentation

This pass takes item 1 of the Pass 17 "Still Slow" list. A city ledger read inside an
undeclared turn system was computed fresh and not kept, because the system's open window
could write anything. The per-player turn systems now declare what they write, and the
expensive readers declare what they never read. The kernel gained one call,
`Simulation.WidenWriteWindow()`, so a writer can declare its usual narrow work and still
make a rare broad write correctly. The contract is in DESIGN.md under "Kept
contributions, state domains and write windows". Every final state is byte-identical to
the base tree.

#### Method, Saves and Hashes

- Base: local main `6ef62fa9`, extracted with `git archive`. Final: `e3f3b182`. Both ran
  through `mise run ai:play`, with the Pass 17 saves re-headed for each tree's mod
  versions (the saves carry the mod list and content hash, nothing else changes).

- **The reference hashes changed before this pass.** On `6ef62fa9`, the 451 and 552
  saves give different hashes from those Pass 17 recorded. Re-heading the same saves for
  `ce3ebee0` (the Pass 17 final) reproduces `975963b591c0c71e` for 451 + 4, so the
  corporations rework merged after Pass 17 changed the game, not this pass. The new game
  and new8 hashes did not move. The base tree's hashes are the reference here:

  | Run                                                                   | Hash               |
  | :-------------------------------------------------------------------- | :----------------- |
  | 451 + 4                                                               | `cdbaae3fdd3dcf9f` |
  | 552 + 4                                                               | `1c63057a8c1acaae` |
  | 451 + 8                                                               | `76141f26f69a16bb` |
  | 552 + 8                                                               | `b6c0b5d1882915c7` |
  | 451 + 20                                                              | `d5550242b8b66104` |
  | Corporations save (turn 161, from the game below) + 4                 | `ff5dd4ff155114ef` |
  | New game (seed 3, 6 players, 100 turns)                               | `9bf38cf7bc3e5245` |
  | New8 (seed 3, 8 players, standard world, 150 turns)                   | `a9ba4f3b5780707a` |
  | Corporation-heavy game (seed 3, 4 players, industrial era, 160 turns) | `8018d1530a207f69` |

- Load average 1 to 2.5 during every timed run. Wall figures are the mean of the last 6
  of 8 turns. Base and final ran alternately, one subject at a time.

- `perf` is not available on this machine, so the profile is the built-in `--profile`
  plus temporary probes in `Modifiers.cs` and the write-window code, never committed.
  The probes count source time by miss reason: computed while an open window declared a
  domain the source reads ("open"), written since it was kept ("stale"), and never kept
  this span ("cold").

#### Where the Misses Were

Probe at 451, per turn, on the base tree and on the final tree. The probe adds its own
overhead, so only the split matters:

| Miss reason                     |       Base |      Final |
| :------------------------------ | ---------: | ---------: |
| Open window                     |     240 ms |      51 ms |
| Stale                           |      85 ms |      80 ms |
| Cold                            |      27 ms |      51 ms |
| **Total source time on a miss** | **352 ms** | **182 ms** |

"Cold" rose because ledgers that used to miss as "open" are now first computed, and
kept, in a later system. The cache is emptied at the end of every outermost kernel span,
so a cold miss once per span is inherent. The base's largest "open" misses were the
systems Pass 17 listed: growth, great-people births, global warming, culture,
revolution, production and gold.

A second probe timed the resource network flood inside `BuildingEffects`. It was about
13% of that source's cost at 451. Sharing one flood per connected group (Pass 17,
"Network Floods") would save less than the declarations, so declarations came first and
the flood sharing was not built.

#### What Was Built

1. **Widening a declared window** (`bbdb6759`). `Simulation.WidenWriteWindow()` turns
   the open window into an undeclared one from that point on, so its close stamps
   everything. Event dispatch already did this internally; the call makes it public. A
   test covers a command that writes culture, widens and then writes the treasury.
2. **Domains and writer declarations** (`e3f3b182`). New public domains:
   `cities:growth`, `cities:culture`, `cities:plot_culture`, `cities:production`,
   `cities:conscript_anger`, `economy:treasury` and `economy:hurry_anger`. New private
   domains, which no modifier source reads: `cities:occupation`, `government:timers`,
   `research:progress`, `great_people:progress`, `revolution:instability`,
   `religion:conversion`, `scripted_wonders:progress`, `espionage:points` and
   `corporations:maintenance` (declaration only; no Corporations rule or data changed).
   Each per-player turn system declares its domains. Rare broad writes widen first:
   - an order completing (`cities:completion`);
   - a technology discovered (and research while a selection policy is loaded);
   - a great person born, or a city that has no great-people state yet;
   - a faith spreading or decaying;
   - a scripted wonder completing or spawning a unit;
   - a conquered city leaving occupation.
3. **Thresholds** (`e3f3b182`). Some readers see a domain only through a derived value.
   Building effects see culture only as the culture level, and plot culture only as the
   plot owner. Revolution's source sees instability only as the mutiny tier. Readers see
   the government timers only as whether anarchy lasts. They count those domains as
   unread, and the writers widen before the derived value changes:
   - `CityCulture.Accumulate` computes the level index before and after and widens when
     it moves.
   - `CityCulture.Resolve` widens before it changes a plot's owner.
   - `RevolutionService.Update` widens when the tier flips.
   - The government timers widen on the last anarchy turn.
4. **Reader declarations** (`e3f3b182`). `CityStateDomains.Tallies` lists the nine city
   and economy domains above. `BuildingEffects`, `TraitEffects`, `ReligionEffects` and
   `ScriptedWonderService` declare all of them unread. `CityHurry` reads only hurry
   anger. `CivicEffects` reads population, so it leaves out growth and both anger
   domains. Each goes through `CityStateDomains.UnreadThroughBuildings`, which
   intersects the list with what the resource suppliers and building-grant providers
   declare. Those seams now default to `Tallies`.

`CorporationEffects` stays undeclared. It reads population and collects a nested player
ledger, so its audit needs its module's owner. `MoveUnitPathCommand` stays undeclared
too: the resource flood reads `Revealed`, and a unit-position domain needs that read
separated first.

`global_warming:warming` was declared and then rejected. It was the largest "open" miss
left (28 ms per turn at 451 under the probe), and it writes nothing on most turns, so it
was declared as writing nothing and widened before a plot degrades. All nine reference
hashes matched under `--verify-modifier-cache`. In two alternating pairs at each of 451
and 552, the system's own time did not move: 52 to 59 ms per turn at 451 and 73 ms at
552 on both trees. Its cost is the warming arithmetic and the cities' environmental
unhealth, not ledgers the cache could keep, so the declaration was taken out.

#### Results

Final code `e3f3b182`. Base and final ran alternately at load 1 to 2.5:

| Subject                                                     |                     Base |                    Final |          Change |
| :---------------------------------------------------------- | -----------------------: | -----------------------: | --------------: |
| 552 + 8, wall per turn (three pairs)                        | 1,465 / 1,537 / 1,575 ms | 1,386 / 1,421 / 1,467 ms |       −5 to −7% |
| 552 + 8, turn systems per turn                              |       649 / 682 / 701 ms |       584 / 605 / 613 ms |     −10 to −13% |
| 552 + 8, `modifiers:collect` per turn (summed over threads) |       558 / 603 / 613 ms |       410 / 421 / 429 ms |     −27 to −30% |
| 552 + 8, allocation per turn                                |                1,204 MiB |                1,119 MiB |             −7% |
| 451 + 8, wall per turn (two pairs)                          |         1,051 / 1,002 ms |         1,007 / 1,013 ms | none measurable |
| 451 + 8, `modifiers:collect` per turn                       |                   322 ms |                   229 ms |            −29% |
| 451 + 8, allocation per turn                                |                  795 MiB |                  727 MiB |             −9% |
| Corporations save + 4, wall per turn (one pair)             |                   714 ms |                   681 ms |    within noise |
| New game, 100 turns, wall per turn (two pairs)              |             132 / 142 ms |             140 / 145 ms |    within noise |

A later set of pairs at load 3 to 6, on a tree that differed only by the rejected
warming declaration, gave the same picture. At 451 the wall times were 1,112 and 1,064
ms on the base tree and 1,041 and 1,014 ms on the final one. At 552 they were 1,468 and
1,554 ms against 1,487 and 1,462 ms. Allocation and `modifiers:collect` moved as in the
table. Under that load a 451 gain of about 5% cannot be told from noise, and it is not
claimed.

At 552 the systems that changed most per turn were growth (128 to 104 ms), culture (42
to 21 ms) and gold (28 to 16 ms). AI time did not move. The early game gains nothing: it
has few cities, and most of its ledger reads follow unit moves, which stay undeclared.

#### Verification

All on the final code:

- The nine reference hashes under `--verify-modifier-cache` match the base tree: 451 +
  4,
  - 8 and + 20; 552 + 4 and + 8; the corporations save + 4; the new game; new8; and the
    fresh corporation-heavy game (seed 3, 4 players, industrial era, 160 turns). No
    reused contribution differed and no declared window wrote outside its domains. New8
    under verify now takes over 20 minutes: every declared window hashes the state
    twice.
- `mise run test`, `mise run test:e2e`, `mise run test:worldgen` and
  `mise run check:sync` pass.

#### Still Slow, Ranked

From the final tree at 552, per turn:

1. **AI military.** `ai:military` is 315 to 370 ms per turn and the largest planner. It
   was read but not profiled or changed in this pass. A per-phase timing of
   `MilitaryPlanner.Plan` (promotions, garrisons, hunting, `AttackPlanner.Plan`, the
   navy) is the next step.
2. **Ledgers still missed.** `modifiers:collect` is about 420 ms per turn summed over
   threads. The largest misses left:
   - `MoveUnitPathCommand` (stale, needs `Revealed` separated from the flood);
   - `cities:completion` (it widens on most turns, because some city completes an
     order);
   - `cities:growth` (open: building effects are not the only reader of population).
3. **Corporations.** `CorporationEffects` is undeclared. In a corporation game, every
   write outside the private domains recomputes it.
4. **Network floods.** One flood per connected group instead of one per city remains a
   candidate. It is worth about 13% of `BuildingEffects`.
5. **Global warming.** About 73 ms per turn at 552, in its own arithmetic and the
   environmental-unhealth reads, not in cached ledgers.
6. The Pass 16 items 2 to 7 are unchanged.

`mise run benchmark` was not run in this pass. The alternating `ai:play` pairs above are
the measurement.

### Pass 19: AI Military Planning

- **Date**: 2026-11-23
- **Commits**: `2674fe14`, `6ba93dd8`, `56e90f17`, `6aed4c36`, `3055c377`, then the
  documentation

This pass takes item 1 of the Pass 18 "Still Slow" list: `ai:military`, 315 to 370 ms
per turn at 552 and the largest AI planner. Most of its time was path searches, and most
of a search was judging the same plot again from each neighbour. Campaign tile choice
also searched every candidate tile when it needed only the first that the force reaches.
Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- Base: local main `2c1cc8cd`, extracted with `git archive`. Final: `3055c377`. Both ran
  through `mise run ai:play`, with the 451 and 552 saves re-headed for each tree's mod
  versions.

- Reference hashes, taken on `2c1cc8cd` before any change. They equal the Pass 18 table,
  plus two new subjects:

  | Run                                                                   | Hash                                                         |
  | :-------------------------------------------------------------------- | :----------------------------------------------------------- |
  | 451 + 4 / + 8 / + 20                                                  | `cdbaae3fdd3dcf9f` / `76141f26f69a16bb` / `d5550242b8b66104` |
  | 552 + 2 / + 4 / + 8                                                   | `f99c86a9e8c56860` / `1c63057a8c1acaae` / `b6c0b5d1882915c7` |
  | Corporations save + 4                                                 | `ff5dd4ff155114ef`                                           |
  | New game (seed 3, 6 players, 100 turns)                               | `9bf38cf7bc3e5245`                                           |
  | New4 (seed 3, 4 players, 100 turns)                                   | `37d0476f6aa2778c`                                           |
  | New8 (seed 3, 8 players, standard world, 150 turns)                   | `a9ba4f3b5780707a`                                           |
  | Corporation-heavy game (seed 3, 4 players, industrial era, 160 turns) | `8018d1530a207f69`                                           |

- The profile is `--profile` plus temporary `ProfileKind.AiSeam` probes around each
  phase of `MilitaryPlanner.Plan`, inside `AttackPlanner`, the pathfinder and the
  segment's `Issue`. No probe is committed.

- Base and final ran alternately (base, final, final, base) per subject, at load 0.8 to
  4.7. Per-turn figures are means over the later turns of each run.

#### Where the Time Went

At 552 + 8 on the base tree:

- **Path searches**: 5,095 searches over 1.5 million edges, 7.0 s of processor time
  (summed over threads). `MovementService.CanEnter` was 5.2 s of it, and its
  zone-of-control scans 3.3 s: each edge rebuilt the unit's movement facts and scanned
  the units on both tiles, though `HasControl` itself was only 0.2 s.
- **Campaign tile choice**: `AttackPlanner.FirstReachable` searched all 380 to 400
  candidate tiles for every unit of the force and then took the first tile they all
  reached, about 4,600 searches in all.
- **Failed naval searches**: 113 searches that flooded a unit's whole reach and failed,
  231 ms; the same unit then searched again for other goals outside that reach.
- **Campaign dependencies**: the review's validation digests the campaign dependencies,
  which include a whole player economy calculation, and the first theater digested them
  again on the same state, about 484 ms.
- **Best defender**: 8,188 defense previews, 206 ms, mostly `TotalCityDefense` (every
  building of every city of the owner) and the city's working buildings, resolved twice
  more per preview.
- Smaller items: promotions (`ExperienceNeeded` builds a unit ledger, 10,227 calls,
  about 230 ms), and the issue cost inside the planner (1.1 to 1.4 s per 8 turns, mostly
  `MoveUnitPathCommand`'s sight recompute and the review validation).

#### What Was Built

1. **One movement query per search** (`2674fe14`). `MovementService.MovementQuery` takes
   `(Simulation, Unit)` and keeps, per plot, its entry error, whether the unit is in
   control there, whether the plot is controlled, and its regular step cost. The search
   calls only `CanStep(from, neighbour, attack)`; the checks run in the same order as
   before, so the same plot always gives the same answer. `ValidatePath` uses one query
   for the whole path. `InControl` is a loop with no LINQ. Military mod 1.32.0 to
   1.33.0.
2. **First reachable tile in order** (`6ba93dd8`). `FirstReachable` tries the tiles in
   their ranked order and returns the first that every unit reaches.
   `ParallelScoring.All` tests the units in parallel and stops at the first failure, or
   runs sequentially in a parallel AI turn. Searches per 8 turns fell from about 4,600
   to 523. Ai mod 1.17.3 to 1.18.0.
3. **A unit's known reach** (`56e90f17`). An exhausted non-attack search returns the
   tiles it reached through a new `IPathfindingService.FindPath` overload with an `out`
   reach. `AiContext.Segment` keeps it per unit and answers a later non-attack query
   outside it with no path. The segment is replaced after every command, so the reach
   never outlives the state it was found on. `mil:navy` at 552 + 8 fell from 323 to 177
   ms.
4. **The review's dependencies reused** (`6aed4c36`). After a successful
   `ReviewCampaignGoalsCommand`, `CampaignTargets.Reviewed` takes the digest the review
   stored in the first theater's goal. The review writes only the private `ai:intent`
   domain, which the digest does not read. A temporary assertion recomputed the digest
   after all 425 reviews on seven subjects, and every one was equal. `mil:attack`
   allocation at 552 + 8 fell from 643 to 480 MiB.
5. **City defense and working buildings per read epoch** (`3055c377`).
   `CombatCalculator.TotalCityDefense` is kept per (city, buildings ignored) and
   `MilitaryData.Buildings` per city, each in a `ReadEpochMemo`. Outside an epoch both
   compute afresh. Best-defender allocation fell from 175 to 106 MiB over 8 turns.

#### Rejected and Deferred

- **Skipping the defender's ledger in `BestDefender`**: a defense call that returns only
  the current strength. Allocation went from 167 to only 158 MiB, and the time change
  was noise. Reverted.
- **Pre-validating upgrades**: 680 to 1,367 `UpgradeUnitCommand`s are rejected per 8
  turns (47 to 106 ms). Skipping them would drop the rejected commands' tiles that the
  speculative waves record for conflict detection, so it was not attempted.
- **Declaring `MoveUnitPathCommand`'s domains**: it would keep the economy across unit
  moves, worth at most about 200 ms per 8 turns of the economy recomputed outside an
  epoch. It needs `Revealed` separated from the resource flood and an audit of the city
  sources (the Pass 18 item). Deferred.
- **A read-epoch memo of `PlayerEconomy.Calculate`**: the economy is rarely asked twice
  inside one epoch; the repeats are in validations, which run outside it. Not built.
- **Shortcuts in `ExperienceNeeded`**: no exact bound lets a promotion check skip the
  unit ledger. Not built.

#### Results

Final code `3055c377`. Base and final ran alternately; each cell gives the base's two
runs, then the final's two:

| Subject                                  |             Base |            Final |       Change |
| :--------------------------------------- | ---------------: | ---------------: | -----------: |
| 552 + 8, `ai:military` per turn          | 359.5 / 366.1 ms | 187.9 / 188.7 ms |         −48% |
| 552 + 8, AI per turn                     |     810 / 811 ms |     618 / 625 ms |         −23% |
| 552 + 8, wall per turn                   | 1,434 / 1,434 ms | 1,244 / 1,283 ms |  −11 to −13% |
| 552 + 8, allocation per turn             |        1,120 MiB |          953 MiB |         −15% |
| 451 + 8, `ai:military` per turn          | 131.4 / 132.5 ms | 102.2 / 107.7 ms |  −19 to −22% |
| 451 + 8, AI per turn                     |    499 to 502 ms |    477 to 478 ms |          −4% |
| 451 + 8, wall per turn                   |   989 / 1,007 ms |     973 / 983 ms | within noise |
| 451 + 8, allocation per turn             |          727 MiB |   697 to 699 MiB |          −4% |
| New4 (100 turns), `ai:military` per turn |   13.7 / 16.4 ms |   11.2 / 12.1 ms |  −20 to −25% |
| New4, wall total                         |    10.2 / 10.8 s |    10.2 / 10.7 s | within noise |
| New8 (150 turns), `ai:military` per turn |   24.9 / 26.6 ms |   15.7 / 17.9 ms |  −33 to −37% |
| New8, AI per turn                        |      78 to 82 ms |      66 to 69 ms |         −16% |
| New8, wall total                         |    22.6 / 23.4 s |    22.1 / 23.3 s | within noise |
| New8, allocation per turn                |           82 MiB |           75 MiB |          −9% |

The late game gains the most: at 552 the forces are large, the candidate tiles many, and
the zone-of-control scans long. The early game spends little time in military planning,
so its wall time does not move.

#### Verification

All on the final code:

- The nine reference hashes match the base tree, and so do 552 + 2 and new4.
- 552 + 8 gives `b6c0b5d1882915c7` with `--waves max` and with
  `DOTNET_PROCESSOR_COUNT=1`.
- `--verify-read-epochs` prints the base hash for 552 + 2, `--verify-modifier-cache` for
  552 + 2, and both together for 552 + 4. New4 also printed its base hash under
  `--verify-read-epochs` on the tree before `3055c377`.
- `mise run test`, `mise run test:e2e`, `mise run test:worldgen` and
  `mise run check:sync` pass.

#### Still Slow, Ranked

At 552 + 8, from the probes taken during the pass (after the change each figure belongs
to), summed over the 8 turns:

1. **Unit moves.** `MoveUnitPathCommand` recomputes sight on every move, and it is
   undeclared, so each move drops every kept ledger. Most of the planner's issue cost
   (1.1 to 1.4 s per 8 turns) is here.
2. **The economy outside epochs.** The campaign review's validation digests the
   dependencies, with a player economy, outside any epoch. Declaring the unit moves
   would let the economy stay kept across them.
3. **Promotions.** `ExperienceNeeded` builds a unit ledger per check, about 230 ms per 8
   turns.
4. **Rejected upgrades.** 47 to 106 ms per 8 turns, held by the speculative waves'
   conflict tracking.
5. **The attacker's ledgers in `BestDefender`**, about 85 ms per 8 turns.
6. **Campaign moves**: the moves themselves, after the tile choice, are now most of
   `mil:attack`.
7. The Pass 18 items 2 to 6 are unchanged.

`mise run benchmark` was not run in this pass. The alternating `ai:play` pairs above are
the measurement.

### Pass 21: Registered Commerce Types (Regression Check)

This pass was not an optimization. It checks that replacing the four-slot
`CommerceVector` with registered commerce types (an interned key layout plus an inline
array of eight amounts) costs nothing where players wait. The base was `9d87de83` (an
archive copy) and the change was `cbdd46e4` plus the validation fix below. Base and
change ran alternately, two runs each. The machine was thermally throttled throughout,
so world generation, which the change does not touch, serves as the noise control.

| Subject (`mise run benchmark`)                 |               Base |             Change |
| :--------------------------------------------- | -----------------: | -----------------: |
| World generation, seed 1 (noise control)       |   441.8 / 361.8 ms |   365.8 / 415.5 ms |
| Fifty-city turn                                |   255.3 / 367.8 ms |   251.9 / 318.5 ms |
| Eight-player preparation (99 turns, save/load) | 13,806 / 13,979 ms | 14,623 / 13,485 ms |
| Eight-player AI decisions at turn 100          |     49.0 / 52.8 ms |     93.1 / 60.8 ms |

These differences are within the noise. The 93 ms AI-decision sample came from a run
whose world-generation control was also slow.

Content loading (`mise run benchmark -- --quick`, the median of five paired catalog
builds) found one regression, which was fixed:

| Catalog build allocation | Managed bytes |
| :----------------------- | ------------: |
| Base                     |     137.3 MiB |
| Change, first version    |     181.8 MiB |
| Change, final            |     141.3 MiB |

- **The cause**: the new load-time check walked every content definition with
  `ContentReferences.Find<CommerceVector>`, which builds a diagnostic path string for
  every property and boxes every struct. Disabling the check returned allocation to
  139.6 MiB.
- **The fix**: `ContentReferences.AnyInvalid<T>` walks the same values with no paths,
  and descends only into members whose declared type can hold a `T`, judged once per
  type. Only a definition that fails pays for the walk that names paths.
- **The remainder**: the final 4 MiB (about 3%) is the 1.7 MiB check plus the wider
  vector, whose layout reference and eight slots weigh 72 bytes against the old 32.
  Catalog wall time did not move: serial builds ran 316 / 326 ms on the base and 230 /
  226 ms on the change, a gap within this machine's spread.
- **Hashes**: the session, generated and founded hashes match the base. The content hash
  changes because a content vector now serializes only the keys it carries, and a
  default vector as `{}`.

### Pass 21: Content Amendments and Mixed Commerce Layouts (Cost Check)

This pass checks what merging amending attachments into their targets costs at content
load. The Espionage mod amends 47 buildings, 8 civics, a trait, 3 specialists, a
civilization, 134 leaders and, with their mods, the Alhambra, the Mapster headquarters
and the spy specialist's great person row. The merge runs once per content build. It is
the `content amendments` phase of `ARIEL_TRACE_STARTUP=1` (Release
`Ariel.SyncCheck hash-trace`, then five content builds in one test process):

| Content build                                               |  Amendments | Whole build |
| :---------------------------------------------------------- | ----------: | ----------: |
| First in a process (cold JIT), five processes               | 9.2–10.6 ms |  463–495 ms |
| Second to fifth in one process (warm)                       |  0.9–2.2 ms |  157–225 ms |
| Without the Espionage mod (no amending rows; phase skipped) |        0 ms |  413–448 ms |

The first version scanned every registry, with a sort, to find each row's target, and
merged empty maps through reflection. Finding the candidate registries once per target
type and skipping empty maps made no measurable change (10.2–11.0 ms before, 9.2–10.6 ms
after, within this machine's spread): the cold cost is first-call reflection and JIT.
The content hash is unchanged.

Mixed commerce layouts in play. Without the Espionage mod every vector carries the three
base keys. With it, the state and the amended rows carry four keys while the other base
rows carry three, so their sums go through the merge each layout pair caches, where the
base game (`34d54cc5`, an archive copy) had four keys everywhere. Profiled 100-turn
four-player AI games (`mise run ai:play -- --seed 3 --players 4 --turns 100 --profile`)
ran alternately, base then change, two runs each:

| Game                                           | Side   | Profiled time |     Managed bytes | `modifiers:collect` |
| :--------------------------------------------- | :----- | ------------: | ----------------: | ------------------: |
| All optional mods (Espionage loaded)           | Base   | 11.8 / 11.3 s | 2,421 / 2,430 MiB |    1,111 / 1,196 ms |
|                                                | Change | 11.7 / 10.2 s | 2,422 / 2,431 MiB |    1,134 / 1,114 ms |
| Without Espionage (`--optional` the other six) | Base   | 10.1 / 10.4 s | 2,420 / 2,424 MiB |    1,122 / 1,137 ms |
|                                                | Change | 10.5 / 11.2 s | 2,416 / 2,408 MiB |    1,131 / 1,065 ms |

Every difference is within the run-to-run spread, and allocation moves by at most 0.7%.
The cached merge costs nothing a player would notice. The games' hashes differ between
base and change because the change removes the economy's saved espionage total (and,
without the mod, the espionage commerce type); each side repeats its own hash.

______________________________________________________________________

### Pass 20: Unit Moves

- **Date**: 2026-11-23
- **Commits**: `f8990d3d`, `8991958c`, `8b67773d`, `cc880c76`, then the documentation

This pass takes item 1 of the Pass 19 "Still Slow" list. Unit moves were undeclared, so
each one dropped every kept city ledger. They now declare what they write. The profile
showed that most of a move's cost was never that invalidation, though. It was the sight
recompute and contact scan that run after every step, so those were made cheaper first.
Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- Base: local main `9d87de83`, extracted with `git archive`. Final: `cc880c76`, also
  extracted, so that verification and timing could run while work went on in the
  worktree. Both ran through `mise run ai:play`.

- Saves:

  - The Pass 19 saves 451 (`/tmp/ariel/ai450.json`) and 552 (`/tmp/ariel/p14/t550.json`)
    are re-headed for each tree's mod versions. They still load and play, but their
    hashes differ from Pass 19's, because content has changed since.
  - The old corporations save no longer loads (the corporations rework moved its
    content). It was regenerated on the base tree from the corporation-heavy game (seed
    3, 4 players, industrial era, 160 turns).
  - A fresh 450-turn game (seed 3, 4 players), "f450", was added, saved by the base tree
    and only re-headed for the final one.

- Reference hashes, taken on `9d87de83` before any change:

  | Run                                                                   | Hash                                                         |
  | :-------------------------------------------------------------------- | :----------------------------------------------------------- |
  | 451 + 4 / + 8                                                         | `72a399046f62437a` / `691f32d857ee6def`                      |
  | 552 + 2 / + 4 / + 8                                                   | `ea6e57d55f8c33d3` / `2335395d42482563` / `6f4469fb16cb816f` |
  | f450 + 8                                                              | `364708b54d575545`                                           |
  | Corporations save (turn 161) + 4                                      | `f9566b6a2521a2ac`                                           |
  | New4 (seed 3, 4 players, 100 turns)                                   | `37d0476f6aa2778c`                                           |
  | New4 for 160 turns                                                    | `b92e571e38672a53`                                           |
  | New8 (seed 3, 8 players, standard world, 150 turns)                   | `a9ba4f3b5780707a`                                           |
  | Corporation-heavy game (seed 3, 4 players, industrial era, 160 turns) | `30d7fbff18d96f13`                                           |

- Timing ran in alternating pairs (base, final, final, base), per subject. Pair A ran an
  interim build (the observer skip and a first draft of the contact scan) and is not
  quoted below. Pair B ran the worktree just before `cc880c76`, with all four changes in
  their final form, at load 1.9 to 4.1. Pair C ran the extracted final tree and added
  new8, at load 3 to 12 because other agents shared the machine, so it is quoted only
  for new8. The profile is the built-in `--profile`, plus temporary probes that were not
  committed.

#### Where the Time Went

At 552 + 8 on the base tree, with probes:

- **The ceiling of declaring moves.** A deliberately unsound probe declared the move as
  writing only the private `ai:intent` domain. Under `--verify-modifier-cache` it threw
  at the first move, so the window really was narrow. Kept ledgers reused rose only from
  34,235 to 36,422 (+6%), and `modifiers:collect` fell from 4.6 to 4.3 s summed over
  threads. In new4 they rose 18% and collection fell by 6%. Few ledgers are read again
  between two moves, so even a perfect declaration cannot show in wall time.
- **The move itself.** There were 290 move commands, 872 ms in all, and 501 sight
  recomputes, 995 ms (the turn system's runs included). In a probed run of the same 8
  turns (900 ms of recomputes, probe overhead included):
  - re-revealing from every unit, 612 ms (142 MB), mostly stacked units revealing the
    same disk again, and a LINQ sum of each unit's promotions;
  - the clearing pass, 182 ms, which enumerated each plot's team mask through an
    allocating iterator;
  - the cities, 104 ms;
  - capturing each still-visible plot a second time from the same state.
- **Contact discovery**, 294 ms and 170 MB over 8 turns: sorted sets per tile, and two
  dictionary lookups for every team looked up. In these games many teams never meet:
  teams of seceded or minor players. So there is almost always some pair still to meet,
  and an early exit alone does not help.

Pass 19 put most of the 1.1 to 1.4 s of military issue cost on the invalidation. It was
the recompute.

#### What Was Built

1. **Sight without repeated work** (`f8990d3d`).
   - An observer is skipped when one of the same team, tile and kind of sight, with at
     least its radius, was already revealed in the call (`RecomputeLevels.Adds`). Sight
     only widens with the radius: a wider range tests more tiles and is less strict at
     the edge.
   - The clearing pass notes which teams saw each plot (`SawBefore`). Revealing such a
     plot again only marks it revealed.
   - A unit's sight change sums only the promotions that change sight.
   - World mod 1.20.3 to 1.21.0.
2. **Contacts between teams that can still meet** (`8991958c`).
   - `ContactScan` finds the present teams (owning a unit or plot, or seeing a plot)
     that have yet to meet another present team they could meet, and returns at once
     when there are none.
   - It skips a tile with no such occupant, and gathers only such teams as observers.
   - Occupants and observers are flags by team id, offered in the same ascending order
     as the sets. Player and plot-owner teams are looked up once per scan.
   - Relations mod 1.4.0 to 1.5.0.
3. **Widening by domains** (`8b67773d`). `Simulation.WidenWriteWindow(domains)` adds
   only the named domains to the open window, for a rare write that touches a little
   more.
4. **Unit moves declared** (`cc880c76`).
   - New domains: `military:units` (positions, moves left, Military unit state),
     `world:sight` (visible teams, plot memories), `world:revealed` and
     `world:worker_orders`.
   - `MoveUnitPathCommand` declares units, sight and worker orders.
   - It widens by `world:revealed` on a first reveal, which the resource network reads.
   - It widens to everything before:
     - moving a blockading unit;
     - combat;
     - capturing a city or civilians;
     - a goody hut;
     - a first contact.
   - Readers see units only through naval blockades, now stated on
     `INavalBlockadeService`: a threshold, like Pass 18's.
   - `CityStateDomains.NeverReadByBuildings` (the tallies plus the move's domains) is
     the default for the building seams. Building, trait, religion and wonder effects
     and hurry anger declare it.
   - `CivicEffects` counts units in a city, so it does not declare it.
   - `IStateReader.UnreadDomains` now says that declarations cover kept calculations
     only, since unit calculations read the unit and are never kept.
   - A probe counted 288 of 290 move windows closing narrow at 552 + 8.
   - Military 1.34.0, Cities 1.40.0, Economy 1.6.0, Peoples 1.10.0, Religion 2.7.0 and
     ScriptedWonders 2.7.0.

#### Results

Each cell gives the base runs, then the final runs, per 8 turns (new games: whole game)
unless stated:

| Subject                                |              Base |              Final |       Change |
| :------------------------------------- | ----------------: | -----------------: | -----------: |
| 552 + 8, `world:sight_recompute`       |    991 / 1,000 ms |       589 / 600 ms |         −40% |
| 552 + 8, `MoveUnitPathCommand`         |      846 / 862 ms |       542 / 549 ms |         −36% |
| 552 + 8, `relations:discover_contacts` |      297 / 296 ms |       226 / 240 ms |         −21% |
| 552 + 8, contact allocation            |            170 MB |              67 MB |         −60% |
| 552 + 8, sight allocation              |            205 MB |              99 MB |         −52% |
| 552 + 8, wall per turn                 |  1,359 / 1,346 ms |   1,316 / 1,303 ms |          −3% |
| 552 + 8, allocation per turn           |         1,260 MiB | 1,234 to 1,236 MiB |          −2% |
| f450 + 8, `world:sight_recompute`      |      409 / 334 ms |       307 / 327 ms | within noise |
| f450 + 8, wall per turn                |  1,063 / 1,010 ms |   1,043 / 1,043 ms | within noise |
| New8, `world:sight_recompute` (pair C) |  2,734 / 2,979 ms |   2,209 / 2,296 ms |         −21% |
| New8, `MoveUnitPathCommand` (pair C)   |  2,317 / 2,443 ms |   2,011 / 2,069 ms |         −14% |
| New8, wall total (pair C)              |     22.3 / 22.5 s |      22.3 / 22.6 s | within noise |
| New4, wall total                       |     10.7 / 10.1 s |       10.1 / 9.5 s | within noise |
| Kept ledgers reused, 552 + 8           |   34,229 / 34,261 |    34,668 / 34,641 |        +1.2% |
| Kept ledgers reused, f450 + 8          |   36,289 / 36,326 |    37,604 / 37,586 |        +3.5% |
| Kept ledgers reused, new4              |   63,662 / 63,608 |    66,338 / 66,433 |        +4.3% |
| Kept ledgers reused, new8 (pair C)     | 256,480 / 256,072 |  269,220 / 269,065 |          +5% |

The sight and contact changes are what saves time, most at 552, where stacks are large;
at f450 the two base runs differ by more than the trees do. In new4 the sight and
contact figures moved by as much between two runs of one tree as between the trees, so
they are not quoted. The declaration raises reuse by 1 to 5% and moves
`modifiers:collect` by less than its spread between runs. Its value is structural: a
move no longer stamps the remainder. That leaves other undeclared writers and readers as
the ledgers' limit, not moves.

#### Rejected and Deferred

- **Sight for the mover's team only**: other teams' sight inputs (their units, the
  terrain, their techs) can change between recomputes without one, and every recompute
  refreshes all teams' plot memories, which are saved. Hashes would change. Not built.
- **Promotion checks** (stretch, by inspection, not probed this pass). The AI plans
  inside a read epoch per segment, so a unit's ledger is already built once per segment.
  The remaining builds are the first check of each unit after each command. No exact
  bound lets a check skip the ledger: the percent key has no lower bound across sources.
  Keeping unit calculations across writes cost more than it saved in Pass 17. Not built.
- **Rejected upgrades** (stretch): still held by the speculative waves' conflict
  tracking (Pass 19). Not attempted.
- **`CorporationEffects`** (stretch). On the corporations save + 4, a probe put the
  source at 105 ms over 4 turns (nested collections included), about 5% of wall. Its
  maintenance collects the whole player ledger, so its declaration could only be what
  every player-scope source declares. Several are undeclared (`TimerModifiers`,
  revolution, conscription, golden ages), so that is empty today. Deferred until those
  sources declare.
- **A garrison threshold** for `CivicEffects` and revolution, which count units in
  cities. The reuse ceiling above shows it cannot pay. Not built.

#### Verification

All on the final code:

- Every reference hash above matches the base tree.
- `--verify-modifier-cache` passes on 552 + 8, 451 + 8, f450 + 8, the corporations save
  \+ 4, new4, the corporation-heavy game and new8.
- `--verify-read-epochs` passes on 552 + 4, new4, the corporations save + 4 and the
  corporation-heavy game.
- `--waves max` and `DOTNET_PROCESSOR_COUNT=1` give the base hashes on 552 + 8 and new4.
- `MoveWriteWindowTests` checks under verification that a plain move stamps only its
  domains, a first reveal adds `world:revealed` only, and a blockader's move stamps
  everything. `WriteWindowTests` covers widening by domains.
- The blockade threshold rests on inspection of `NavalBlockades` and on the writer-side
  test above: the AI plans no blockades, so no verified run had a blockading unit for
  the reader side to catch.
- `mise run test`, `mise run test:e2e`, `mise run test:worldgen` and
  `mise run check:sync` pass.

#### Still Slow, Ranked

At 552 + 8 on the final tree:

1. **Ledgers read inside undeclared writers.** `modifiers:collect` is still about 4.5 s
   summed over threads. Moves are no longer the limit. The rest are the other unit
   commands (promote, upgrade, load), the global systems and the undeclared sources:
   `TimerModifiers`, revolution, conscription, golden ages and Corporations.
2. **Sight recompute**, about 75 ms per turn: line-of-sight tests from each distinct
   observer, and every plot memory captured once per call.
3. **Contact scan**, about 30 ms per turn, while teams that never meet stay present.
4. The Pass 19 items 3 to 6 (promotions, rejected upgrades, `BestDefender` ledgers,
   campaign moves) and the Pass 18 items 2 to 6 are unchanged.

`mise run benchmark` was not run in this pass. The alternating `ai:play` pairs above are
the measurement.

______________________________________________________________________

### Pass 22: Late-Game Turns: Shared Read Spans and Kept Answers

- **Date**: 2026-11-24
- **Commits**: `2f2c6ac8`, `c5b9ad8d`, `8007c007`, `449d7add`, `b788e312` (mod
  versions), then the documentation

This pass starts from the Pass 20 "Still Slow" list. The profile found that ledgers
missed in undeclared readers were real but no longer the largest cost. Larger was the
same work repeated across many separate read spans between two writes: environmental
unhealth, power, and the AI planning commands' evaluation. Every final state is
byte-identical to the base tree.

#### Method, Saves and Hashes

- Base: local main `49720f60`, extracted with `git archive` into `/tmp/ariel/p22/base`
  (source, tools and tests only, to save space on `/tmp`). Final: `b788e312`. Both ran
  through `mise run ai:play`.

- Saves: the older saves no longer load (the Pass 19 552 save fails on the economy's
  removed espionage total), so two were regenerated on the base tree from a fresh game
  (seed 3, 4 players, all optional mods, so corporations are active): f450 (450 turns)
  and f550 (f450 + 100 turns). Each has 36 cities and 15 players, with 200 to 310 units.
  They were re-headed for the final tree's mod versions; only the header changes.

- Reference hashes, taken on `49720f60` before any change. All match on the final tree:

  | Run                                 | Hash                                                         |
  | :---------------------------------- | :----------------------------------------------------------- |
  | Seed 3, 4 players, 160 turns        | `9193354cacdc6ad3`                                           |
  | Seed 1, 4 players, 100 turns        | `3c57df1d21022b54`                                           |
  | Seed 5, 8 players, 150 turns (new8) | `93e196e52544961c`                                           |
  | f450 + 2 / + 4 / + 8                | `488a32661652251e` / `191b615ad8ce1579` / `c3d92c075e81feb0` |
  | f550 + 2 / + 4 / + 8                | `468fe40998ac6c3e` / `ddb5f7be9db01be5` / `e2946b4dc3104320` |

- The profile is the built-in `--profile`, plus temporary probes that were not
  committed. One probe split every modifier source's time on a miss by reason (open
  window, stale since a named writer, cold) and by turn. The others timed stages of
  growth, wellbeing, warming, power and command validation. The first turn of a loaded
  save carries compilation and cold caches (collection took 2.1 s on it against about
  0.4 s on later turns), so every figure below leaves out the first two turns.

#### Where the Time Went

At f550, per turn, turns 553 to 557. Each probe ran on the tree of its time: the ledger
split and warming on the base tree, power after steps 1 and 2, the economy after step 3
and command validation after step 4 (so the review figures there already include its
span):

- **Ledger misses** (probe time, inflated by the probe): open 123 ms, stale 126 ms and
  cold 73 ms. `CorporationEffects` was the largest source on a miss at 151 ms, ahead of
  `BuildingEffects` at 113 ms. Its misses followed citizen reassignments, growth,
  culture, gold, production and moves, because it declared nothing. The largest writer
  behind misses was global warming, at 61 ms.
- **Global warming**, 117 ms per turn and 85 MB. Almost all of it was the
  environmental-unhealth query, one read span per city plus up to five more inside it.
  Each span rebuilt its owner's player ledgers, building grants and resource networks.
  Its ledger misses could not be removed by declaring it: the undeclared map systems
  before it, and any city that completes an order in the last players' chains, stamp
  everything first (Pass 18 found the same).
- **Power**, about 270 ms (area clean power) plus 170 ms (a city's own sources) per
  turn, summed over threads, with 160 and 70 MB. Wellbeing, building and yield queries
  all ask for power, each in its own span outside the AI's epochs. The area answer
  resolves the running buildings of every city the team has in that area.
- **The economy outside epochs**: 34 calls per turn, about 95 ms: 15 settlements, one
  per player (29 ms), 14 from `ReviewCivicGoalCommand` (39 ms) and 5 from
  `ReviewCampaignGoalsCommand` (30 ms). The reviews plan inside `Validate`, outside any
  epoch.
- **Command validation**: only the AI planning commands cost anything:
  `PrepareWorkerMissionsCommand` 71 ms, `ReviewCivicGoalCommand` 57 ms and
  `ReviewCampaignGoalsCommand` 33 ms per turn. Every other command type validated in
  under 2 ms per turn each, about 6 ms together.
- The Pass 20 items were small here: sight recompute 28 ms per turn, the contact scan 13
  ms, rejected upgrades 37 validations in 1.7 ms.

#### What Was Built

1. **Warming in one read span** (`2f2c6ac8`). `GlobalWarmingSystem.WarmingValue` opens
   one span around the city loop. `CityWellbeingService.EnvironmentalUnhealth` runs in
   one `CityReadScope`, as `Calculate` does. Global warming 1.2.0.
2. **Source scopes and the corporation declaration** (`c5b9ad8d`):
   - `IModifierSource.ContributesTo(scope)`: `Collect` asks a source only for the scopes
     it contributes to, and verification asks a skipped source anyway.
   - `ModifierSources.UnreadThroughCalculation` gives a reader of a nested calculation
     what every other source of that scope declares.
   - Trade, revolution, conscription, great people and hurry anger are city-only.
     Promotions and building promotions are unit-only.
   - `TimerModifiers` declares `NeverReadByBuildings`.
   - `CorporationEffects` declares `NeverReadByBuildings` without growth and the
     treasury, through the building seams and the player ledger's sources. Today that is
     work, queue, culture, plot culture and production.
   - Corporations 8.1.0, Trade 2.6.0, Revolution 2.13.0, Great People 3.8.0, Economy
     1.9.0, Military 1.35.0.
3. **Kept queries and power** (`8007c007`). `KeptQuery<TKey, TValue>` generalizes the
   modifier cache to a rule's own derived answer. The answer is kept per key with its
   write stamp, under a reader's declaration, the same windows and spans, and
   verification. Area clean power and a city's own power, now a (powered, dirty) pair,
   go through it with building effects' declaration. Cities 1.44.0.
4. **Planning evaluation in one read span** (`449d7add`). `AiPlanningCommand.Validate`
   evaluates inside `OpenReadSpan`, so the plan's queries share the economy, ledgers and
   building scopes. AI 1.20.0.

Probe at f550 after step 2, per turn: ledger misses outside the cold ones fell from 248
to 141 ms. `CorporationEffects` on a miss fell from 151 to 62 ms.

#### Results

Base and final ran alternately (base, final, final, base) at load 1.6 to 4.8, 8 turns
each. Figures are per turn over the last 6 turns; each cell gives the two runs:

| Subject                                                  |              Base |             Final |       Change |
| :------------------------------------------------------- | ----------------: | ----------------: | -----------: |
| f550 + 8, wall per turn                                  |  1,289 / 1,315 ms |  1,096 / 1,010 ms |  −15 to −23% |
| f550 + 8, turn systems                                   |      629 / 639 ms |      511 / 475 ms |  −19 to −26% |
| f550 + 8, AI                                             |      622 / 634 ms |      543 / 517 ms |  −13 to −18% |
| f550 + 8, `modifiers:collect` (summed over threads)      |      418 / 423 ms |      327 / 305 ms |  −22 to −28% |
| f550 + 8, `global_warming:warming`                       |      101 / 102 ms |        20 / 19 ms |         −81% |
| f550 + 8, `cities:growth`                                |      115 / 114 ms |        71 / 68 ms |         −39% |
| f550 + 8, `ai:citizens`                                  |       99 / 100 ms |        50 / 48 ms |         −51% |
| f550 + 8, `ai:civics`                                    |        67 / 71 ms |        43 / 42 ms |         −38% |
| f550 + 8, allocation per turn                            | 1,277 / 1,285 MiB | 1,014 / 1,014 MiB |         −21% |
| f450 + 8, wall per turn                                  |  1,055 / 1,062 ms |      926 / 916 ms |         −13% |
| f450 + 8, turn systems                                   |      475 / 489 ms |      424 / 399 ms |  −11 to −18% |
| f450 + 8, AI                                             |      524 / 522 ms |      456 / 456 ms |         −13% |
| f450 + 8, allocation per turn                            |           931 MiB |           712 MiB |         −23% |
| New8 (150 turns), wall total (one run each, load 4 to 5) |            19.6 s |            19.4 s | within noise |
| New8, allocation per turn                                |            58 MiB |            55 MiB |          −5% |

The late game gains most, where cities are many and corporations are running. Early in
the game warming has no cities to weigh and power is rare, so new8 does not move.

#### Rejected and Deferred

- **Declaring global warming**: rejected again, for the reason under "Where the Time
  Went". Sharing one read span cut the system by 81% instead.
- **A kept player economy**: a `KeptQuery` over `PlayerEconomy.Calculate` whose reader
  declares nothing (so it survives only private writes). It served one reuse outside an
  epoch per turn. The reviews compute the economy only in `Validate`, so there was no
  earlier answer to reuse. Reverted; the planning span (step 4) took the cost instead.
- **Splitting population from `cities:growth`**: after step 2 the remaining growth
  misses were about 33 ms per turn under the probe (corporations 22, civics 10). Domain
  stamps are global, so one city growing would stale every population reader for the
  rest of that player's growth window. The first read per city is already stale, from
  the treasury that gold and inflation stamp just before growth. Not built.
- **Narrowing the completion widen**: completing a building changes buildings, which are
  in the remainder. A trained unit publishes `UnitCreated` and recomputes sight. Both
  are broad. About 9 ms per turn under the probe. Not built.
- **A read span around every command's validation**: only the AI planning commands cost
  anything to validate (step 4), and `Validate` has no read-only contract to rely on.
  Not built.
- **Sight recompute, contact scan, promotions, rejected upgrades** (Pass 20 items 2 to
  4): 27 to 50 ms, 13 to 19 ms, and under 2 ms per turn at these saves. Not attempted.

#### Verification

All on the final code:

- Every reference hash above matches the base tree. f550 + 8 also gives
  `e2946b4dc3104320` with `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`, and seed 1
  (4 players, 100 turns) with `--waves max` gives `3c57df1d21022b54`.
- `--verify-modifier-cache` and `--verify-read-epochs` together pass on f550 + 4 and
  f450 + 4. `--verify-modifier-cache` passes on seed 3 (4 players, 160 turns), checked
  on the tree with step 2. The corporation and timer declarations rest on inspection for
  inflation and for player timers with effects; verification covers them where these
  runs exercise them.
- `WriteWindowTests` covers skipped scopes, a lying scope, the nested-calculation helper
  and kept queries (reuse, recompute, outside kernel work, a lying reader).
- `mise run test`, `mise run test:e2e`, `mise run test:worldgen`, `mise run check:sync`
  and `mise run build:game` pass.

#### Still Slow, Ranked

At f550 + 8 on the final tree, per turn:

1. **Modifier collection**, about 300 to 330 ms summed over threads. Cold misses (the
   first read of each city per kernel span) are the largest part. After them come
   growth's open window (corporations and civics read population), the kernel's own
   writes, warming's reads and completions.
2. **AI city and worker planning**: `ai:cities` 134 to 140 ms and `ai:workers` about 99
   ms summed over threads. `PrepareWorkerMissionsCommand`'s evaluation is 71 ms of
   serial work per turn, now in one read span.
3. **Growth and work assignment**: `cities:growth` about 70 ms and `cities:assign_work`
   56 to 61 ms, mostly wellbeing, yields and the citizen choice.
4. **Unit refresh** (`military:units`, about 48 ms), **natural corporations** (about 43
   ms) and **religion turns** (about 43 ms).
5. The Pass 20 items 2 to 4 are unchanged and small at these saves.

`mise run benchmark` was not run in this pass. The alternating `ai:play` runs above are
the measurement.

______________________________________________________________________

### Pass 23: AI City and Worker Planning

- **Date**: 2026-11-25
- **Commits**: `892802e5`, `937c3899`, `ec259276`, `8dc50783`, `7387485a` (mod
  versions), then the documentation

This pass takes item 2 of the Pass 22 "Still Slow" list: `ai:cities` and `ai:workers`.
Most of the city planner's time was production eligibility, and most of that was
whole-empire answers that every scoring thread recomputed after every command. Most of
the worker planner's time was previewing the same tiles and builds again for each
worker. Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- Base: local main `ee4c39ea`, extracted with `git archive` into `/tmp/ariel/p23/base`.
  Final: `7387485a`. Both ran through `mise run ai:play`.
- Saves: s450 (turn 451) and s550 (turn 551), fresh from seed 3, 4 players, on the base
  tree, with corporations and religion active. Each has about 40 cities and 420 units at
  551\. They were re-headed for the final tree's mod versions (World 1.22.0, Cities
  1.49.0, AI 1.22.0); only the header changes.

#### Where the Time Went

At s550 + 4 on the base tree, summed over threads, for the four turns:

- **Production eligibility in `Rate`**: 8,098 building checks at 720 µs each, 5.8 s.
  Requirements were 4.0 s of it: the vicinity `bonus` leaf (1,264 calls, about 440 µs: a
  city's whole resource set, a network flood and its work area) and the empire-wide
  `building-class` leaf (590 calls at 2.1 ms: every owned city's effective buildings).
  World wonder and class limits scanned every city's buildings per candidate (370 µs).
- **Resource network floods**: 11,800 at 290 µs, 3.4 s. On one processor there were
  still 9,992, so the per-thread memo's cold threads explained only part; most floods
  followed the end of an epoch after a command.
- **`BuildingWorth`**: 545 µs per call, nearly all `ProvidesPower` resolving a city's
  resource set and power-free running buildings for buildings that use no resource.
- **Worker missions**: 55,600 previews per four turns. Validation was 6 µs each, and
  41,500 failed on the plot's location rules alone; the 14,000 that passed spent 42 µs
  each on the proposed plot's yields. About three in four repeated a tile and build an
  earlier worker of the same evaluation had already previewed.
- **The AI's options**: 2.9 ms per player turn, mostly `RequirementService.EvaluateKind`
  enumerating leaves through nested LINQ iterators.

#### What Was Built

1. **Kept floods** (`892802e5`). `ResourceNetwork.ConnectedCounts` asks a `KeptQuery` on
   an epoch-memo miss, and `ConnectedTiles` is kept too, both under
   `CityStateDomains.NeverReadByBuildings`, the promise building effects already make
   for the same counts. `KeptAnswerEquality` gives verification content comparers for
   dictionaries, sequences and sets. World 1.22.0.
2. **Kept eligibility answers** (`937c3899`). Under the building effects declaration
   (`CityData.BuildingsReader`, formerly `PowerReader`): `CityData.EffectiveBuildings`
   and `Active` per city, `BuildingEffects.Available` per city, vicinity resources per
   (city, resource, count) and `ResourceAccess.Count` per (player, city, resource).
   Building class limits read one kept world table of class owners.
   `CityBuildingService.ProvidesPower` resolves the resource set only for a
   resource-powered building. Cities 1.49.0.
3. **Requirement kinds without iterators** (`ec259276`). `RequirementService.HasKind`
   replaces `Leaves(...).Any(...)` in `EvaluateKind`. The AI's options build fell from
   87 to 46 MiB per four turns.
4. **Shared worker previews** (`8dc50783`). `IWorkerBuildService` gains `ValidateAt`
   (Preview's legality alone) and `ValidatePlot` (the player, tile and build part).
   `WorkerPlanner.BestBuildAt` asks the plot part once per tile and build, the worker's
   own legality, then one shared preview per tile and build and one present yield per
   tile, for one mission evaluation. AI 1.22.0.

Probe totals at s550 + 4 after each step (summed over threads, four turns):

| Step                                         | Eligibility checks |     Floods or previews |   `ai:cities` | `ai:workers` |
| :------------------------------------------- | -----------------: | ---------------------: | ------------: | -----------: |
| Base                                         |           5,826 ms |          11,800 floods |      1,440 ms |       721 ms |
| Kept floods                                  |           3,964 ms |                        |      1,085 ms |       517 ms |
| Kept building sets                           |           2,101 ms |                        |        717 ms |              |
| Class owners, resource sets, vicinity, power |      888 to 986 ms |                        | 497 to 545 ms |              |
| Shared previews                              |                    | yields 14,070 to 4,344 |               |       397 ms |

#### Results

Base and final ran alternately (base, final, final, base), 8 turns each, at load 1.9 to
4.0. Figures are per turn over the last 4 turns (turns 553 to 555 still carry
compilation and cold caches after a load); each cell gives the two runs:

| Subject                                                     |              Base |            Final |       Change |
| :---------------------------------------------------------- | ----------------: | ---------------: | -----------: |
| s550 + 8, wall per turn                                     |  1,081 / 1,211 ms |     827 / 853 ms |  −24 to −30% |
| s550 + 8, turn systems                                      |      445 / 507 ms |     361 / 358 ms |  −19 to −29% |
| s550 + 8, AI                                                |      574 / 651 ms |     420 / 474 ms |  −17 to −35% |
| s550 + 8, `ai:cities`                                       |      176 / 196 ms |       70 / 73 ms |         −60% |
| s550 + 8, `ai:workers`                                      |        73 / 93 ms |       53 / 58 ms |  −21 to −43% |
| s550 + 8, `ai:citizens`                                     |        49 / 53 ms |       28 / 28 ms |         −43% |
| s550 + 8, `modifiers:collect` (summed over threads)         |      296 / 344 ms |     235 / 223 ms |  −21 to −35% |
| s550 + 8, `cities:production`                               |        43 / 49 ms |       13 / 14 ms |         −70% |
| s550 + 8, `great_people:births`                             |        56 / 69 ms |       29 / 27 ms |         −50% |
| s550 + 8, allocation per turn                               | 1,034 / 1,032 MiB |    631 / 629 MiB |         −39% |
| s550 + 8, wall per turn over the last 6 turns               |  1,118 / 1,275 ms |   987 / 1,026 ms |  −12 to −20% |
| s450 + 8, wall per turn                                     |      786 / 821 ms |     846 / 804 ms | within noise |
| s450 + 8, `ai:cities`                                       |      106 / 117 ms |       87 / 85 ms |         −19% |
| s450 + 8, allocation per turn                               |     582 / 581 MiB |    431 / 431 MiB |         −26% |
| s550 + 6 on one processor, wall per turn (turns 553 to 557) |  5,257 / 5,457 ms | 2,805 / 3,263 ms |  −40 to −49% |

The kept floods and building sets serve turn systems too: production, great-people
births, revolution and culture fell at 550, because they read the same resource and
building answers between declared writes.

At s450, `ai:civics` (40 / 41 to 54 / 48 ms), `ai:economy` (24 / 29 to 31 / 31 ms) and
`great_people:planner` (one final run, 132 ms against 92 to 100) were slower in the
parallel runs, with unchanged allocation. On one processor all three fell (at s550,
`ai:civics` 229 / 218 to 169 / 209 ms, `great_people:planner` 431 / 477 to 302 / 370
ms). The kept answer table never filled (a temporary counter on its clear at s450 + 4
stayed at zero). The cause is not known; it is listed below.

#### Rejected and Deferred

- **Per-category class-owner answers**: the first form of the limits change kept the
  owners per class. It computed 721 times in 1,460 asks per four turns, because each
  class was asked only a few times between writes, and limits fell only from 410 to 317
  ms. Replaced by one world table, 127 ms.
- **A short-circuiting boolean eligibility path** (cheap checks first, requirements
  stopping at the first failure): after the kept answers, requirements were about 0.4 s
  per four turns summed over threads, and the planner-thread share of `Rate` 139 to 174
  ms. Not built.
- **Keeping the site table across production choices**: `SitePlanner` rebuilds its
  whole-map tables after every command, and a city's expansion check cost 1.9 ms (25 ms
  per turn). Its plot values ask the mods' resource valuers, whose reads no declaration
  bounds, so it cannot be a kept answer. Not built.
- **The economy in `ReviewCivicGoalCommand`**: its dependencies digest asks
  `PlayerEconomy.Calculate`, 7.5 ms and 2.4 MB per player turn, almost all cold city
  ledgers at the start of the player's kernel span (Pass 22 item 1). Not attempted.
- **Keeping the economy or the worker evaluation across turns**: kept answers end with
  the outermost kernel span by design. Not attempted.

#### Verification

All on the final code:

- Every reference hash above matches the base tree.
- `--verify-modifier-cache` and `--verify-read-epochs` together pass on s550 + 2 (on the
  tree before the worker change), s550 + 4 and s450 + 4.
- s550 + 8 gives `23bb41d03ee121d7` with `--waves max` and with
  `DOTNET_PROCESSOR_COUNT=1`; seed 1 (4 players, 100 turns) with `--waves max` gives
  `348b462d1ec219fa`.
- `mise run test:e2e`, `mise run test:worldgen`, `mise run check:sync` and
  `mise run build:game` pass. The first `mise run test` passed 2293 of 2295. The two
  failures were `LobbyTests.Starting_gives_every_peer_the_same_world_and_a_seat_to_play`
  and `MultiplayerGameTests.A_player_who_returns_takes_their_seat_back_in_sync` ("the
  game did not get there", a wall-clock wait), with the load average at 30 to 45. A full
  unfiltered re-run of `tests/Ariel.Mods.Tests` on the same tree passed 2370 of 2370.

#### Still Slow, Ranked

At s550 + 8 on the final tree, per turn:

1. **Modifier collection**, about 225 to 235 ms summed over threads, mostly cold ledgers
   at the start of each kernel span (Pass 22 item 1), which also makes the civic
   review's economy cost 7.5 ms per player turn.
2. **`great_people:planner`**, about 95 to 100 ms, now ahead of `ai:cities`, and
   `ai:military` (75 to 105 ms).
3. **The unexplained parallel-run rise** of `ai:civics`, `ai:economy` and
   `great_people:planner` at s450 described under "Results".
4. **Site scoring after every command** (about 25 ms per turn) and the AI's options
   (about 2 ms per player turn).
5. **Growth and work assignment**: `cities:growth` about 35 to 39 ms and
   `cities:assign_work` 40 to 45 ms.

`mise run benchmark` was not run in this pass. The alternating `ai:play` runs above are
the measurement.

### Pass 24: Corporations and Religion in the Late Game

- **Date**: 2026-11-25
- **Commits**: `b61b26ca` (natural turn), `d4fa811c` (kept branches), `54124fa8`
  (religion), `e2d05801` (city group layouts), then mod versions and documentation

A measurement-only report on local main `ee4c39ea` found `corporations:natural` the only
new turn system above 10 ms in the late game (about 40 ms and 25 MiB a turn at turn 551,
13 of 36 corporations founded), a corporation share of modifier collection, and two
religion reads that grow with the square of a player's cities. Every final state is
byte-identical to the base tree.

#### Method, Saves and Hashes

- Base: `ee4c39ea`, its `Ariel.SyncCheck` build copied aside before any change; final:
  the tree after `e2d05801`, built through `mise run ai:play`.

- Saves: s450 (turn 451) and s550 (turn 551) of seed 3, 4 players, 40 cities at s550;
  big300, made on the base tree for scaling (seed 5, 8 players, large world, industrial
  start, 300 turns: 87 cities, 101 branches, 14 faith placements).

- Probes: temporary profiler scopes (not committed) around the resource query and its
  parts (`TradeCounts`, `Supplied`, `ConnectedCounts`, `CityGroups`, `Remaining`), the
  natural turn's stages, `ActiveIn`, the headquarters count, the maintenance collect and
  the religion pieces.

- Reference hashes, taken on `ee4c39ea` before any change. All match on the final tree:

  | Run                          | Hash                                                         |
  | :--------------------------- | :----------------------------------------------------------- |
  | s450 + 4 / + 8               | `4313ee853653eacd` / `d5fb48fb74d90628`                      |
  | s550 + 2 / + 4 / + 8         | `8a7c12e45e220159` / `a58adbc1e9f6647d` / `23bb41d03ee121d7` |
  | Seed 3, 4 players, 160 turns | `e49124006d830b87`                                           |
  | Seed 1, 4 players, 100 turns | `348b462d1ec219fa`                                           |
  | Seed 5, 8 players, 150 turns | `7d049d95e0352b35`                                           |

- The profile is `--profile` plus temporary `AiSeam` and `Rule` probes, none committed:
  around each phase of `CityPlanner.Plan`, `Choose`, `Rate` and `BuildingWorth`, each
  check of `ProductionEligibility.Building`, each requirement leaf kind, the resource
  network flood, `ResourceAccess`, vicinity resources, the worker planner's phases and
  the preview's validation, yields and work. Another agent shared the machine (load 2 to
  9 during probes), so the probes compare summed calls, time and allocation within one
  run more than across runs.

  | s550 + 4 / + 8 | `a58adbc1e9f6647d` / `23bb41d03ee121d7` | | Seed 3, 4 players, 160
  turns | `e49124006d830b87` | | Seed 1, 4 players, 100 turns | `348b462d1ec219fa` | |
  Seed 5, 8 players, 150 turns | `7d049d95e0352b35` | | Seed 7, 6 players, 120 turns,
  medieval start (10 faith placements) | `d2445a6884cfe867` | | Seed 5, 4 players, 120
  turns, industrial start (8 guilds founded) | `dcb5af4daedc2c1e` | | The same with
  Realistic Guilds/Corporations off (2 founded by hand) | `19d7c4b0a8d1d51e` |

  `--game-option` has no effect on `--load` (the save carries its settings), so only the
  fresh industrial game covers the manual mode.

#### Where the Time Went

At s550, per warm turn, with the probes:

- **The resource query** cost about 0.4 ms and 0.2 MiB a city. Most of it is not the
  corporations: when the owner exports any wanted resource, the query builds the owner's
  city group layout (one flood per group) and floods every member city for its copies,
  all outside any read span. The natural turn made 113 such queries a turn (45 ms):
  every city was asked twice, once for decay and founding and once by spread's fresh
  pass.
- **`CorporationEffects` on a miss**: the headquarters' `Count(IsActive)` 26 ms (207
  headquarters recomputes a turn, each a resource query per branch city), `ActiveIn` 24
  ms (444 city recomputes) and the nested player collect for the maintenance modifier 10
  ms, summed over threads.
- **Religion**: the whole turn system was 7 to 8 ms; the state-religion building sum 5.4
  ms (9 recomputes, 0.6 ms each), the spread flood 3.7 ms (40 floods), `DomesticDecay`'s
  per-pair tests 2.3 ms (6 calls). `Eligible` already tests held and blocked faiths
  before it floods, so skipping the flood for such cities was already the case.
- **Outside the brief**: the same layout and member floods cost about 200 ms a turn
  inside the AI's epochs, through `BuildingEffects`' resource counts (see "Still Slow").

#### What Was Built

1. **The natural turn** (`b61b26ca`). Decay, founding and spread share one pass unless
   something was founded (decay only holds timers, which no resource count reads; a
   founding adds a building and a branch, so spread then starts its own pass, as
   before). Each stage reads in read spans that close before every write: decay reads
   every condition first and then holds the timers in the same order, founding and
   spread close the span around each founding or new branch. The pass keeps the cities
   in id order and per player, and the branch reads no longer copy the branch set. Every
   lazily gathered count still reflects the state at its first ask, and the draws are
   the same. Corporations 8.4.0.
2. **Kept branches** (`d4fa811c`). `ActiveIn` is a `KeptQuery` per city under the
   building effects' declaration (it never reads population or the treasury, which only
   maintenance reads), so a city's effects recomputed after growth reuse it, and the
   headquarters counts its active branches from those kept answers: a resource's count
   does not depend on which others are asked, so this equals counting `IsActive`. The
   player's maintenance modifier is a `KeptQuery` per player under what every
   player-ledger source declares.
3. **Religion** (`54124fa8`). `DomesticDecay` asks the spread pass's memoised flood
   instead of one flood per pair of the owner's cities, and `Forget` drops a decayed
   city's flood so it is asked again as before. The owner's state-religion building
   commerce is a `KeptQuery` per player under `ReligionEffects`' declaration. Religion
   2.18.0.
4. **City group layouts per epoch** (`e2d05801`). Diplomacy keeps each player's
   `CityGroups` in a `ReadEpochMemo`, so inside an epoch or span the groups are flooded
   once. The memo's tables are per thread, so the layout's lazily gathered member counts
   need no lock. Diplomacy 3.5.0.

#### Results

Base and final ran alternately (base, final, final, base) at load 1.5 to 1.6, s550 for 8
turns and big300 for 6, leaving out the first two turns; summed-thread profiler figures,
each cell giving the two runs:

| Subject                             |                        Base |                       Final |           Change |
| :---------------------------------- | --------------------------: | --------------------------: | ---------------: |
| s550, `corporations:natural`        |    39.7 / 42.0 ms, 25.9 MiB |     10.2 / 12.6 ms, 6.6 MiB | −72%, −75% alloc |
| s550, `religion:city_turns`         | 6.9 / 7.6 ms, 5.5 / 5.8 MiB | 6.8 / 6.7 ms, 5.2 / 5.4 MiB |              −5% |
| s550, `modifiers:collect`           |       324 / 342 ms, 251 MiB |       320 / 321 ms, 237 MiB |   −3%, −6% alloc |
| s550, `corporations:civic_valuer`   |       5.0 / 4.8 ms, 3.0 MiB |       3.3 / 3.7 ms, 2.0 MiB |             −30% |
| s550, turn systems                  |                473 / 516 ms |                451 / 455 ms |       −5 to −12% |
| s550, wall per turn                 |            1,117 / 1,132 ms |            1,077 / 1,094 ms |              −3% |
| s550, allocation per turn           |           1,025 / 1,021 MiB |               985 / 986 MiB |              −4% |
| big300, `corporations:natural`      |  124.5 / 119.9 ms, 61.2 MiB |    34.6 / 34.2 ms, 12.6 MiB | −72%, −79% alloc |
| big300, `modifiers:collect`         |   1,301 / 1,307 ms, 997 MiB |   1,189 / 1,196 ms, 945 MiB |   −9%, −5% alloc |
| big300, `corporations:civic_valuer` |    18.7 / 19.1 ms, 11.4 MiB |       9.4 / 8.8 ms, 5.8 MiB |             −51% |
| big300, `religion:city_turns`       |      2.0 / 2.3 ms, 2.50 MiB |      2.2 / 2.5 ms, 2.66 MiB |     within noise |
| big300, turn systems                |            1,426 / 1,435 ms |            1,289 / 1,277 ms |             −10% |
| big300, wall per turn               |            2,933 / 2,957 ms |            2,776 / 2,747 ms |              −6% |
| big300, allocation per turn         |           2,741 / 2,747 MiB |           2,639 / 2,629 MiB |              −4% |

The natural turn scales with the city count both before and after, but at about a
quarter of the cost. At big300 religion is light (14 faith placements in 87 cities), so
its quadratic shapes did not show there either way: the two religion fixes rest on the
s550 probes, with no after-measurement that isolates them. The religion turn's
allocation rises slightly at big300: a pass flood allocates its answer, where the
per-pair test reused one search; it is one flood per city instead of one per pair.

#### Rejected and Not Built

- **Asking only the resources a stage needs** instead of all 36 corporations'. Measured
  on the final tree with the first four corporations' resources only: the pass's queries
  fell from 10.1 to 4.3 ms a turn. The real subsets are much larger (founding asks every
  unfounded corporation's, spread and decay every founded one's), so the gain is
  estimated at 2 to 3 ms, and a shared pass would need per-resource merging of partial
  answers. Not built.
- **An invalidation-based memo across turns** (counts kept until a corporation is
  founded or a branch opens or closes): resource counts also change with routes, deals,
  techs, wars and blockades, so it would not be sound. The kept `ActiveIn` is the sound
  form of it for the city calculations.
- **One religion flood per connected component** (reuse a city's flood for every
  same-owner city it reaches): sound only if the network's edges are symmetric, which
  rests on rivers' edges being stored on both plots. Not proven; the flood is 3.7 ms at
  s550. Not built.
- **Skipping the flood for cities whose faiths are all held or blocked**: already so
  (`Eligible` tests those first).

#### Verification

All on the final code:

- Every reference hash above matches the base tree. s550 + 8 also gives
  `23bb41d03ee121d7` with `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`, and seed 1
  (4 players, 100 turns) with `--waves max` gives `348b462d1ec219fa`.
- `--verify-modifier-cache` and `--verify-read-epochs` together pass on s550 + 4 (23
  minutes at load 7 to 70). `--verify-read-epochs` alone passes on s550 + 8 (branches 40
  to 43, so spreads closed and reopened their spans) and on the seed 5 industrial game
  from turn 80 to 95 (5 guilds founded). `--verify-modifier-cache` passes on the seed 5
  industrial game with Realistic Guilds/Corporations on and off.
- After the version bumps the old saves no longer load (the content hash changes). A
  save is re-headed by replacing its `ContentHash` with the one `hash-trace` prints and
  the three `Mods` versions; re-headed s550 + 4 still gives `a58adbc1e9f6647d`.
- `mise run test`, `mise run test:e2e`, `mise run test:worldgen`, `mise run check:sync`
  and `mise run build:game` pass.

#### Still Slow, Ranked

1. **City group layouts and member floods inside AI epochs**: about 200 ms a turn at
   s550 on the base tree (not probed again after step 4), summed over threads, through
   `BuildingEffects.Available`'s resource counts. Step 4 shares the layout within an
   epoch, but each AI epoch still floods every city once for its counts. A kept per-city
   count under the network's declaration would remove most of it; that is base
   resource-network work, not this pass's.
2. **Modifier collection** in general (about 320 ms at s550, 1.2 s at big300).
3. **`corporations:natural`**, now 10 to 13 ms at s550 and 34 ms at big300: one resource
   query per city a turn, linear in cities.
4. **Religion** stays under 8 ms; its flood is one per city per player turn.

### Pass 25: The Great Person Planner and the Parallel-Run Rise

- **Date**: 2026-11-26
- **Commits**: `6c2ef3de` (route effects), `b9afed17` (planner), `a7a47262`
  (connection), `b2f5f9b1` (mod versions), then the `ai:play --bin` tool and the
  documentation

This pass takes items 2 and 3 of the Pass 23 "Still Slow" list: `great_people:planner`
(about 95 to 100 ms a turn at turn 551) and the unexplained rise of `ai:civics`,
`ai:economy` and `great_people:planner` in parallel runs. The planner turned out to be
dominated by Trade's route profit, not by its own logic; the rise is JIT tier-up timing.
Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- Base: local main `f0d650cb`, its `Ariel.SyncCheck` build copied aside before any
  change. Final: the tree after the tool commit. The alternating results and the game
  totals ran through `mise run ai:play -- --bin DIR`, which this pass adds for timing a
  copied build; the reference hashes and the first tier-up experiments at s450 ran the
  copied binary's `hash-trace` directly.

- Saves: s450 (turn 451) and s550 (turn 551), fresh from seed 3, 4 players, on the base
  tree (40 cities, 420 units at 551); they give the Pass 24 hashes. Re-headed copies for
  the final tree's versions (World 1.23.0, Trade 2.7.0, Great People 3.12.0) give the
  same hashes as the originals.

- Reference hashes, taken on `f0d650cb` before any change. All match on the final tree:

  | Run                                            | Hash                                    |
  | :--------------------------------------------- | :-------------------------------------- |
  | s450 + 4 / + 8                                 | `4313ee853653eacd` / `d5fb48fb74d90628` |
  | s550 + 4 / + 8                                 | `a58adbc1e9f6647d` / `23bb41d03ee121d7` |
  | Seed 3, 4 players, 160 turns                   | `e49124006d830b87`                      |
  | Seed 1, 4 players, 100 turns                   | `348b462d1ec219fa`                      |
  | Seed 5, 8 players, 150 turns                   | `7d049d95e0352b35`                      |
  | Seed 7, 6 players, 150 turns, medieval start   | `5a3db1cab7f4df42`                      |
  | Seed 5, 4 players, 120 turns, industrial start | `dcb5af4daedc2c1e`                      |

  The two later starts are the great-person games: the planner weighed 286 and 406 great
  people (and caravans), with trade missions, hurrying, joining, construction, great
  works, leading, golden ages and technologies all scored.

- Probes: temporary profiler scopes (not committed) around the planner's phases, each
  part of `GreatPersonActions.Available`, the trade mission's parts, the route profit's
  parts and each scope of the route effects.

#### Where the Time Went

At s550 + 8 on the base tree, summed over the eight turns: the planner weighed 43 units,
40 of them caravans (`military:med_caravan`) that never found a choice to take (every
trade mission paid less than a golden age is worth), so each was weighed again every
turn.

- **Trade missions**: 1,415 route profits, 955 ms and 334 MB, of the planner's 1,190 ms.
  Of that, `TradeData.Effects` was 700 ms: it asked every modifier source directly for
  the city, player and team calculations, bypassing both the epoch memo and the kept
  contributions. `ResourceNetwork.Connected` (the capital bonus) flooded the network
  again on each call, 164 ms.
- **Everything at every city**: the planner asked `Available` at every city in the
  world, so the technology choice (`Discovery`, 38 ms), the golden-age partners and the
  team's trade mission modifier (55 ms) were computed once per city per person.
- **City actions** (construction checks, hurry): 67 ms; the hurry score computing the
  order's cost a second time, 39 ms.
- In the great-person games, under the probes, the planner took 1.6 s (medieval, 150
  turns) and 1.9 s (industrial, 120 turns), of which the route profit was 1.0 and 1.1 s.

#### What Was Built

1. **Route effects from the kept contributions** (`6c2ef3de`).
   `ModifierSink.Collect(context, except)` sums every source but one from the same kept
   per-source contributions, asks and verification; the open epoch does not keep it as
   the whole calculation. `ModifierSink.Lines` reads the lines without a `Ledger`
   snapshot. `TradeData.Effects` uses it with the same contexts as before, leaving out
   the route yields source. Trade 2.7.0. In the ruleset's `MAX_TRADE_ROUTES` of 0 only
   trade missions ask it, but a ruleset with routes asks it from every city's route
   yields.
2. **The planner** (`b9afed17`). Own cities ask only their city actions
   (`GreatPersonActions.OwnCityActions`), soldiers' tiles only lead actions, and its own
   tile the rest; `TradeTerms` reads the capital and trade-mission modifier once per
   person, and the route profit is skipped without a trade multiplier. Trade missions
   score at most 6,600, so choices above that are tried first in the sorted order and
   trade missions are weighed only if none could be taken. Great People 3.12.0.
3. **Connections from the kept flood** (`a7a47262`). `ResourceNetwork.Connected` looks
   the second city up in `ConnectedTiles`, the kept flood under the network's
   declaration, instead of flooding. World 1.23.0. Six alternating runs at s550 with
   tier-up pinned: planner 51 to 55 ms against 59 to 60 ms, 40.0 against 43.7 MiB.

The caravans still weigh their missions each turn. The first caravan of a player pays
for every foreign city's city-scope ledger cold (about 20 ms at s550), and the next ones
reuse those contributions (2 to 4 ms each).

#### Results

Base and final ran alternately (base, final, final, base), 8 turns each, at load 1.2 to
1.9, with the default JIT and with `DOTNET_TC_CallCountingDelayMs=0` (pinned). Figures
are per turn over the last 6 turns, summed over threads; each cell gives the two runs:

| Subject                                    |                       Base |                     Final |                              Change |
| :----------------------------------------- | -------------------------: | ------------------------: | ----------------------------------: |
| s550, `great_people:planner`, pinned       |   79.6 / 81.9 ms, 64.9 MiB |  52.5 / 49.6 ms, 40.0 MiB |                    −37%, −38% alloc |
| s550, `great_people:planner`, default      |   97.6 / 96.6 ms, 63.6 MiB |  58.5 / 63.3 ms, 40.5 MiB |                                −37% |
| s450, `great_people:planner`, pinned       |   77.2 / 75.8 ms, 59.0 MiB |  52.9 / 55.1 ms, 43.0 MiB |                    −29%, −27% alloc |
| s450, `great_people:planner`, default      | 130.6 / 135.3 ms, 58.5 MiB | 113.8 / 94.2 ms, 42.6 MiB |                                −22% |
| s550, `modifiers:collect`, pinned          |  185.3 / 186.8 ms, 156 MiB | 218.0 / 213.3 ms, 174 MiB | +16% (now counts the route effects) |
| s550, AI, pinned                           |               377 / 383 ms |              359 / 347 ms |                                 −7% |
| s550, wall per turn, pinned                |               648 / 660 ms |              641 / 620 ms |                                 −3% |
| s550, allocation per turn                  |                    604 MiB |                   575 MiB |                                 −5% |
| s450, AI, pinned                           |               303 / 293 ms |              281 / 276 ms |                                 −7% |
| s450, allocation per turn                  |              418 / 419 MiB |                   401 MiB |                                 −4% |
| s550, `ai:cities`, pinned                  |             63.4 / 61.8 ms |            66.4 / 64.1 ms |                      +4%, see below |
| s450, `ai:cities`, pinned                  |             60.5 / 58.1 ms |            65.2 / 61.1 ms |                      +6%, see below |
| Medieval game (150 turns), planner total   |             903 ms, 810 MB |            774 ms, 582 MB |                    −14%, −28% alloc |
| Industrial game (120 turns), planner total |         1,432 ms, 1,284 MB |            830 ms, 700 MB |                    −42%, −45% alloc |

`modifiers:collect` rises because the route effects' sums now go through it; before,
they ran inside the planner uncounted. The two game totals are one run each of both
builds with the default JIT, at load 2 to 3.

`ai:cities` (which runs after the great person planner, on parallel threads) was higher
in both final runs of both saves, with the same allocation. Six more alternating s550
runs of the trees before and after step 3 put it at 60.3 to 63.3 ms before and 63.8 to
67.0 ms after, in the quiet runs, and a probed run after step 3 at 63.7 ms. Step 3's
kept floods are the likely link (the network asks 420 connections and 214 floods a turn
at s550), but no probe isolated a cause; it is 2 to 4 ms against the planner's 25 to 30
ms.

#### The Parallel-Run Rise

`ai:civics`, `ai:economy` and `great_people:planner` never use `ParallelScoring`, so at
the default `--waves 1` they run on one thread in both modes: contention inside them is
impossible. On the base tree:

- **Same binary, same mode**: three parallel s450 + 8 runs gave the planner 111, 119 and
  141 ms with equal allocation, which already spans Pass 23's 92 to 132 ms.
- **Per turn**: in a parallel run the planner fell from 328 ms (turn 453) to 62 ms (turn
  459\) for the same work, 172 route profits each turn. On one processor it stayed at 180
  to 260 ms. At s550 the one-processor run took 282 ms against 88 ms parallel.
- **The JIT**: with `DOTNET_TieredCompilation=0` the planner was flat at about 90 ms
  (s450) and 102 to 104 ms (s550) in both modes, and `ai:civics` and `ai:economy`
  matched across modes too. With `DOTNET_TC_CallCountingDelayMs=0` (tier 1 with profile
  guidance at once) all three were flat and fastest in both modes: planner 73 to 74 ms
  at s450, 78 to 83 ms at s550. With `DOTNET_TieredPGO=0` the one-processor run stayed
  slow (175 ms), so the delay is in reaching tier 1, not in the profile.
- **Caches and epochs**: modifier collections and reuses per turn were the same in the
  parallel and one-processor runs (2,947 against 2,937 collects, 4,689 against 4,597
  reuses at s550), and allocation was equal. No cache or epoch was lost.
- **Convergence**: a default s450 + 24 run settled at 84 ms over its last 22 turns.

So the rise is when the hot methods reach tier 1. The runtime delays tier-1 promotion
while new methods keep being compiled at tier 0, and a short load keeps compiling new
code paths for several turns. Pass 23 added code paths (the kept queries' generic
instantiations), which most likely moved that point within an 8-turn run; its base tree
was not rebuilt to show it. It is not contention, a shared cache or a lost read epoch,
and it costs nothing in a long game.

#### Rejected and Not Built

- **A planner cache of route profits** across the planner's moves: the profit reads the
  foreign city's whole ledger, which a kept answer could only hold under what every
  modifier source declares. The cold part is the shared modifier-collection cost at the
  start of each player's chain (Pass 22 item 1). Not built.
- **Sharing the player and team contexts** of the route effects with the plain ones (no
  city): it would change which cache entries the sources' lines come from, resting on no
  source reading the city in a player calculation. The player and team scopes cost 3.8
  ms a turn together at s550, against 36 ms for the city scope. Not built.
- **Skipping trade missions in a ruleset without routes**: the mission's gold still uses
  the route profit. Not built.
- **The hurry score's second cost calculation** (about 5 ms a turn at s550): the action
  does not carry the cost, and `GreatPersonAction` is the public contract. Not built.

#### Verification

All on the final code:

- Every reference hash above matches the base tree. s550 + 8 also gives
  `23bb41d03ee121d7` with `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`; seed 1 (4
  players, 100 turns) with `--waves max` gives `348b462d1ec219fa`, and the industrial
  game with `--waves max` `dcb5af4daedc2c1e`.
- `--verify-modifier-cache` and `--verify-read-epochs` together pass on s550 + 4 and
  s450 + 4; `--verify-modifier-cache` passes on s550 + 2 after step 1 and on the whole
  industrial game (120 turns).
- With `MAX_TRADE_ROUTES` at 0 the route effects run only from trade missions. The
  nested call from the route yields source inside a city calculation (a ruleset with
  routes), and the extra kept entries it would make against the 32,768 cap, were not
  exercised; they rest on inspection. At s550 the modifier cache never reached its cap.
- `WriteWindowTests` covers the sum without one source: the left-out source is never
  asked, the others' kept contributions are reused, and an epoch never keeps it as the
  whole sum.
- `mise run test`, `mise run test:e2e`, `mise run test:worldgen`, `mise run check:sync`
  and `mise run build:game` pass.

#### Still Slow, Ranked

1. **Cold ledgers at the start of each player's chain** (Pass 22 item 1): about 36 ms a
   turn of the planner's remaining 50 ms at s550 is foreign cities' city ledgers for the
   first caravan of each player, and the same cold cost runs through every planner.
2. **Caravans that never act** are weighed again each turn (40 of 43 weighings at s550).
   Remembering why a unit found nothing would need an answer kept across turns.
3. **`modifiers:collect`** in general, now about 215 ms a turn at s550 with tier-up
   pinned.
4. **A connection miss allocates the whole reached set** (`ConnectedTiles`), where the
   flood used to read this thread's buffers. On large maps one network's set can reach
   the large object heap; only the small s550 map (21 by 21) was measured.

### Pass 26: Modifier Collection in the Late Game

- **Date**: 2026-11-26
- **Commits**: `9854783c` (unit refresh declared), `6afc746d` (building and civic
  effects), `74c455b8` (one city context), `4a038455` (mod versions), then the
  documentation

This pass takes item 3 of the Pass 25 "Still Slow" list, `modifiers:collect`. Probes put
it at about 390 to 420 ms a turn at s550, summed over threads. Most of that cost was
recomputing contributions that came back unchanged: 99% of stale recomputes made the
same lines. So the lever is how precisely writes invalidate kept contributions. Most of
that work needs the rollover and map systems declared. That is a structural change, so
this pass reports it rather than building it. Every final state is byte-identical to the
base tree.

#### Method, Saves and Hashes

- **Builds**:

  - Base: `032354d2`. Its `Ariel.SyncCheck` build was copied aside before any change.
  - Final: the tree after `4a038455`, copied aside the same way.
  - Timing ran through `mise run ai:play -- --bin DIR`.

- **Saves**: s450 (turn 451) and s550 (turn 551), fresh from seed 3 with 4 players, on
  the base tree. Copies re-headed for the final versions give the same hashes. Those
  versions are Cities 1.50.0, Government 2.9.0, Military 1.38.0, Great People 3.13.0 and
  Trade 2.8.0.

- **Reference hashes**: unchanged from Pass 25, and all match on the final tree:

  | Run                                            | Hash                                    |
  | :--------------------------------------------- | :-------------------------------------- |
  | s450 + 4 / + 8                                 | `4313ee853653eacd` / `d5fb48fb74d90628` |
  | s550 + 4 / + 8                                 | `a58adbc1e9f6647d` / `23bb41d03ee121d7` |
  | Seed 3, 4 players, 160 turns                   | `e49124006d830b87`                      |
  | Seed 1, 4 players, 100 turns                   | `348b462d1ec219fa`                      |
  | Seed 5, 8 players, 150 turns                   | `7d049d95e0352b35`                      |
  | Seed 7, 6 players, 150 turns, medieval start   | `5a3db1cab7f4df42`                      |
  | Seed 5, 4 players, 120 turns, industrial start | `dcb5af4daedc2c1e`                      |

- **Probes**: temporary profiler scopes, not committed. They recorded:

  - the outermost caller and the context kind of each collect;
  - each source's hits and misses, with the reason for a miss: cold in the span, an open
    window, or stale;
  - the writer behind each remainder stamp;
  - a stale recompute's lines compared with the kept ones;
  - timing inside `BuildingEffects` and inside Diplomacy's resource counts.

  Probe timings run high, so the experiments below are judged by counts.

#### Where the Time Went

These figures are per turn at s550 on the base tree, measured with the probes on.

- **By context**: 3,629 outer collects a turn.

  | Context           | Calls |       Time |  Allocation |
  | :---------------- | ----: | ---------: | ----------: |
  | City (kept)       |   952 | 230–300 ms | 100–110 MiB |
  | Unit (never kept) | 2,035 |      82 ms |      61 MiB |
  | Player            |   404 |      26 ms |           — |
  | Team              |   239 |       2 ms |           — |

- **By caller**:

  - `great_people:planner` 56 ms, over 631 calls (207 of them the route effects);
  - `military:units` 46 ms;
  - `ai:military` 38 ms;
  - `ai:civics` 32 ms;
  - `great_people:births` 30 ms;
  - `cities:assign_work` 28 ms;
  - `global_warming:warming` 21 ms.

- **By source**: about 8,050 kept hits against 8,600 misses. The costliest misses:

  | Source               | Misses | Cost per miss |
  | :------------------- | -----: | ------------: |
  | `BuildingEffects`    |    684 |  about 200 µs |
  | `CivicEffects`       |    944 |   about 54 µs |
  | `CorporationEffects` |    944 |   about 32 µs |

- **Why a miss**:

  - Cold, once per span (`cities:assign_work`, births): about 50 ms.
  - An open window (warming, growth, world improvements and workers): about 70 ms.
  - Stale: about 140 ms. Stale recomputes made the same lines 4,168 times a turn and
    different lines 34 times.

- **Remainder stamps**: about 182 a turn, from about 40 undeclared writers:

  - the 16 direct end-turn stamps;
  - six per-player chain systems at 15 each: defense recovery, puppet work, draft reset,
    the turn-end timers, the golden-age timers and the unit refresh;
  - the AI's commands: commerce rates, unit activity, builds, research, promotions and
    upgrades;
  - every rollover and map system.

- **Inside a `BuildingEffects` miss**:

  - The parts cost about 88 µs for the running set, 104 µs for the effective set, 120 µs
    for the local lines, 68 µs for the global lines and 199 µs for the available
    bonuses.
  - Within the available bonuses, Diplomacy's resource exchanges took 405 ms over 8
    turns (1,789 calls).
  - Nearly all of that was member cities' `ConnectedCounts`: 6,113 calls, 378 ms and 67
    MB. These go stale together with the buildings.

#### What Was Built

1. **The unit refresh declared** (`9854783c`). Military 1.38.0.
   - `military:units` writes only moves, healing and the Military unit state, so it now
     declares `military:units`. That domain now includes `Units/*/Health`.
   - Giving a unit its Military state for the first time (free promotions, initial
     experience) widens the window first.
   - The blockade contract now lists what a blockade reads: position, activity,
     transport, and health falling to zero. A refresh moves no unit and never kills.
   - Under the probes, the refresh's own collects fell from 53 ms and 40 MiB to 18 ms
     and 11 MiB a turn.
2. **Skipping work that adds no line** (`6afc746d`). Cities 1.50.0, Government 2.9.0.
   - `BuildingEffects` calls `Global` only for buildings that reach other cities.
   - It also skips the extra-bonus merge and the slot, free-specialist and vicinity
     sorts when they are empty.
   - `CivicEffects` skips specialist commerce and the building loop for civics that have
     neither.
   - The lines and their order are unchanged.
3. **One city context** (`74c455b8`). Great People 3.13.0, Trade 2.8.0.
   - Kept entries are keyed by the whole context. Births, the planner and Trade's route
     effects named a city without its plot or team, so every source computed those
     entries again.
   - `ModifierContext.ForCity` names a city as a whole, and every such reader now uses
     it.
   - Misses fell from 8,617 to 8,384 a turn, and `BuildingEffects` misses from 686 to
     645\.
   - A source's new lines are now copied from a span.

#### Results

How the runs were made:

- Base and final alternated: base then final on each save, in two rounds.
- Each run was 8 turns, at load 1.3 to 1.5, with `DOTNET_TC_CallCountingDelayMs=0`.
- Figures are per turn over the last 6 turns, summed over threads. Each cell gives both
  runs.

| Subject                   |                        Base |                       Final |           Change |
| :------------------------ | --------------------------: | --------------------------: | ---------------: |
| s550, `modifiers:collect` | 213.5 / 215.5 ms, 174.2 MiB | 172.7 / 171.9 ms, 132.6 MiB | −20%, −24% alloc |
| s550, collect calls       |                       3,483 |                       3,482 |             same |
| s550, `military:units`    |    36.9 / 41.1 ms, 39.8 MiB |       8.7 / 9.3 ms, 9.8 MiB |             −77% |
| s550, wall per turn       |                623 / 626 ms |                585 / 589 ms |              −6% |
| s550, allocation per turn |                     575 MiB |                     527 MiB |              −8% |
| s450, `modifiers:collect` | 141.8 / 142.3 ms, 104.9 MiB |  119.6 / 124.4 ms, 85.6 MiB | −14%, −18% alloc |
| s450, `military:units`    |    13.3 / 12.9 ms, 14.3 MiB |       4.8 / 4.9 ms, 4.9 MiB |             −63% |
| s450, wall per turn       |                460 / 461 ms |                435 / 445 ms |              −4% |
| s450, allocation per turn |                     402 MiB |                     377 MiB |              −6% |

The `modifiers:collect` figures here are the profiler's own, without probes. That is why
they are lower than the probed 390 to 420 ms the pass started from.

#### Rejected and Not Built

Each of these was measured and then reverted:

- **Declaring the other undeclared chain systems**: defense recovery, puppet work, draft
  reset, and the turn-end and golden-age timers.
  - The test was an unsound experiment in which these systems stamped nothing.
  - No kept hit was gained, because the rollover and map systems stamp the remainder in
    between anyway.
- **Declaring the AI's commands**:
  - With the six most frequent commands and the direct end-turn stamps all suppressed,
    `BuildingEffects` misses fell only from 684 to 571, which is −7% of all misses.
  - With every command suppressed, misses fell 29%, but the hash diverged.
- **Keeping `GrantCategories`** under the buildings' declaration: 3,963 of its 7,419
  computes still ran inside open windows, and allocation did not drop.
- **Array bookkeeping in `CityBuildingRules.Selection`**: it saved about 1 KB a call and
  nothing measurable. The running set's cost is power and requirements.
- **The `MayRun` gates**:
  - Adding one to `BuildingMilitaryEffects` made it slower (253 to 299 ms) and allocate
    more.
  - Removing the one in the global loop raised allocation from 47 to 72 MB.
- **Trimming the resource exchanges**: their cost is member cities' connected counts.
  Those are the resource network's kept answers going stale, so there is nothing local
  to trim.

#### Structural Finding

- **The cost**: stale recomputes take about 140 ms a turn under the probes, and 99% of
  them return the same lines.

- **The cause**: mainly remainder stamps between the per-player chains. They come from:

  - the rollover and map systems (34 writers for the `ai:civics` reads alone);
  - the AI's commands.

  A single remainder stamp invalidates every kept contribution.

- **The fix**: making these writes precise needs one of two changes:

  - declare every rollover and map system and every AI command, each with a contract
    like those of Pass 18;
  - or split the remainder into finer domains.

  Either one is a refactor of the write model, not a cache.

#### Verification

All on the final code:

- Every reference hash matches the base.
- s550 + 8 gives `23bb41d03ee121d7` with `--waves max` and with
  `DOTNET_PROCESSOR_COUNT=1`. Seed 1 with `--waves max` gives `348b462d1ec219fa`.
- `--verify-modifier-cache` and `--verify-read-epochs`, each run alone, pass on s550 + 2
  and s450 + 4.
- `--verify-modifier-cache` passes over the whole seed 5, 8-player, 150-turn game.
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:worldgen`
  and `mise run build:game` pass.
- **Resting on inspection**, because no AI game exercises them:
  - The blockade side of the unit refresh's declaration. The AI plans no blockades, so
    no run had a blockading unit. A refresh moves no unit, its heal rate is never
    negative, and it changes the activity only of a sentry or a fortified unit.
  - The readers of unit health that count the unit domain as unread. Each one tests only
    `Health > 0` or `Health <= 0` (blockades, sight, the revolution garrison count), and
    a refresh never takes a unit across zero.
  - `ForCity` giving the same lines as the old contexts. No source reads the context's
    team. Plot reads happen only in plot scope, or default to the city's own tile.

#### Still Slow, Ranked

1. **Remainder stamps**, the structural finding: about 140 ms a turn of stale recomputes
   at s550, under the probes.
2. **Unit calculations are never kept**: 2,035 a turn, costing 82 ms and 61 MiB under
   the probes.
3. **The resource network's connected counts** inside `BuildingEffects` misses (Pass 24
   item 1): about 50 ms a turn.
4. **Cold city ledgers** at the start of each span (Pass 22 item 1): about 50 ms.

______________________________________________________________________

### Pass 27: An Honest Write Model

- **Date**: 2026-11-26
- **Commits**: `d513901b` (kernel turn progress), `33664110` (the AI's everyday
  commands), `53fbccab` (workers, improvements, warming), `33dc3298` (the rest of the
  turn chain), `193e0f4c` (mod versions), then the documentation

This pass takes the structural finding of Pass 26: writers that declare nothing stamp
the state's remainder, and every such stamp invalidates every kept contribution and kept
answer. It makes those writers declare what they write, in the existing places
(`GameCommand.WriteDomains`, `ITurnSystem.WriteDomains`, `Simulation.WidenWriteWindow`),
with five new domains where a writer's footprint fell outside every domain. The
undeclared ("remainder") stamps fell from about 170 to 43 a turn at s550. Every final
state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `b9dc7bf7`; final `193e0f4c`. Each `Ariel.SyncCheck` build was copied
  aside and run through `mise run ai:play -- --bin DIR`.
- **Saves**: s450 (turn 451) and s550 (turn 551), fresh from seed 3 with 4 players on
  the base tree. Copies re-headed for the final content hash and versions give the same
  hashes. The versions are Cities 1.51.0, Economy 1.10.0, Military 1.39.0, Research
  1.14.0, World 1.24.0, Foundation 1.30.0, Espionage 5.5.0, Global Warming 1.3.0 and
  Great People 3.14.0.
- **Reference hashes**: unchanged from Pass 25 (s450 + 4 / + 8 `4313ee853653eacd` /
  `d5fb48fb74d90628`, s550 + 4 / + 8 `a58adbc1e9f6647d` / `23bb41d03ee121d7`, and the
  five whole games). All match on the final tree.
- **Probes**: temporary, never committed. They recorded:
  - every write stamp, by writer, and whether it stamped domains or the remainder;
  - a footprint of every undeclared window: the state serialized before and after, and
    each changed field path mapped to its domain or the remainder;
  - each source's and kept query's hits and misses, and for a stale miss the set of
    writers stamped since the kept entry, with the domains each stamped that the reader
    reads;
  - explicit widenings by call site, and widenings by a handled event.
- **Counterfactual**: a script replayed each stale miss's writer set against a candidate
  set of declarations and the readers' declared unread domains, to rank batches before
  building them.

#### The Inventory

Remainder stamps a turn at s550, over the 3 probed turns of s550 + 4.

| Writer                                                                                                                                                                                                                  |        Before |  After | Declares now                                                                                               |
| :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------: | -----: | :--------------------------------------------------------------------------------------------------------- |
| Ending an AI player's turn (`AiTurnSpeculator`)                                                                                                                                                                         |          18.7 |      0 | `kernel:turn_progress` (new, private)                                                                      |
| Turn order: planning, passing a segment                                                                                                                                                                                 |           2.7 |      0 | `kernel:turn_progress`                                                                                     |
| `cities:defense_recovery`                                                                                                                                                                                               |            15 |      0 | `cities:defense` (new, private)                                                                            |
| `cities:puppet_work`                                                                                                                                                                                                    |            15 |      0 | `cities:work`                                                                                              |
| `cities:reset_drafts`                                                                                                                                                                                                   |            15 |      0 | `cities:drafts` (new, private)                                                                             |
| `foundation:timers_turn_end`                                                                                                                                                                                            |            15 |      0 | nothing; widens when a timer ends                                                                          |
| `great_people:golden_age_timers`                                                                                                                                                                                        |            15 |      0 | nothing; widens while a golden age counts down                                                             |
| `world:workers`                                                                                                                                                                                                         |            15 |    2.3 | `world:plot_work` (new, private), `military:units`, `world:worker_orders`; widens when a build completes   |
| `SetCommerceRatesCommand`                                                                                                                                                                                               |           5.0 |      0 | `economy:treasury`                                                                                         |
| `SetTeamResearchCommand`                                                                                                                                                                                                |           3.3 |      0 | `research:progress`                                                                                        |
| `PromoteMilitaryUnitCommand`                                                                                                                                                                                            |           3.3 |      0 | `military:units` (now holding promotions), `world:sight`                                                   |
| `SetUnitActivityCommand`                                                                                                                                                                                                |           3.3 |      0 | `military:units`; widens when a blockade starts or ends                                                    |
| `StartBuildCommand`                                                                                                                                                                                                     |           2.0 |      0 | `economy:treasury`, `world:worker_orders`                                                                  |
| `SetEspionageWeightCommand`                                                                                                                                                                                             |     about 0.3 |      0 | `espionage:points`                                                                                         |
| `global_warming:warming`                                                                                                                                                                                                |             1 |      0 | nothing; widens before a plot degrades                                                                     |
| `world:improvements`                                                                                                                                                                                                    |             1 |      1 | `world:plot_work`; widens before a feature, resource or improvement changes, which happens every late turn |
| `foundation:timers`                                                                                                                                                                                                     |             1 |      1 | nothing; widens when a timer ends, which happens every late turn                                           |
| Widening declared writers: completion, research, religion, births                                                                                                                                                       |            11 |     11 | unchanged                                                                                                  |
| Still undeclared commands: ranged strike, bombard, upgrade, mission, deals, peace                                                                                                                                       |           8.7 |    8.7 | none                                                                                                       |
| Still undeclared systems: barbarians (2), culture decay, faction breakaway, natural corporations, diplomacy (2), gold reconciliation, events, relations, religious attitudes, rebellions, victory, councils, visibility |            15 |     15 | none                                                                                                       |
| Kernel: rollover, entering and leaving the outermost span                                                                                                                                                               |           3.6 |    3.6 | none (structural)                                                                                          |
| **Total**                                                                                                                                                                                                               | **about 170** | **43** |                                                                                                            |

Before this pass, every row invalidated every kept reader. After it, a declared row
invalidates only the readers that read its domains: the new private domains and the
research and espionage domains invalidate none, the unit and sight domains only
`CivicEffects`, Corporations' effects and the undeclared sources (trade, great people,
revolution, conscription), and the treasury only Corporations' effects and the
undeclared sources.

What the footprints showed of the undeclared writers:

- The five chain steps wrote nothing at all on the probed turns, apart from clearing
  flags already clear.
- The rates live in the Economy player state, inside `economy:treasury`. The economy
  step already writes them under that domain when a player runs out of gold, so the
  readers that declare the treasury unread were already verified against rate changes.
- A promotion writes `Units/*/Promotions`, which was in the remainder. It now belongs to
  `military:units`. No reader that counts that domain unread reads promotions; unit
  calculations, which do, are never kept.
- `UpgradeUnitCommand` removes the unit and adds it again at the end of the unit list.
  Every later unit moves up one place, so the whole list differs field by field.

#### What Changed in the Caches

Per turn at s550, under the probes (whose timings run high).

| Subject                                          |           Base |          Final |
| :----------------------------------------------- | -------------: | -------------: |
| Remainder stamps                                 |            170 |             43 |
| Kept contribution hits                           |          8,967 |          9,588 |
| Misses, cold                                     |          1,448 |          1,448 |
| Misses, inside an open window                    |          2,642 |          2,050 |
| Misses, stale, same lines                        |          4,717 |          4,695 |
| Misses, stale, different lines                   |             26 |             26 |
| `BuildingEffects` misses (cold / window / stale) | 188 / 94 / 402 | 188 / 36 / 356 |
| Kept-query hits                                  |          7,453 |          7,744 |
| Kept-query misses, stale / window                |    1,650 / 890 |    1,492 / 535 |

- Batch 1 (end of turn and the six commands) cut `BuildingEffects` stale misses from 395
  to 298, as the counterfactual predicted (about 65 ms of probed recomputes).
- Batch 2 removed global warming's misses inside its own window (about 50 ms probed).
  Its reads now keep their answers, but many of those answers had already gone stale in
  the chain before it, so part of the gain moved into the stale column.
- Batch 3 (the rest of the chain) gained no hit, as Pass 26 found and the counterfactual
  predicted. It is there because the model should be honest, and it costs nothing.

#### Results

How the runs were made: base and final alternated, base then final on each save, in two
rounds. Each run was 8 turns, at load 1.8 to 2.8, with
`DOTNET_TC_CallCountingDelayMs=0`. Figures are per turn over the last 6 turns, summed
over threads. Each cell gives both runs.

| Subject                        |                        Base |                       Final |                  Change |
| :----------------------------- | --------------------------: | --------------------------: | ----------------------: |
| s550, `modifiers:collect`      | 176.4 / 168.7 ms, 132.6 MiB | 147.8 / 145.5 ms, 116.6 MiB | −14 to −16%, −12% alloc |
| s550, `global_warming:warming` |    19.0 / 18.9 ms, 13.5 MiB |    17.2 / 16.5 ms, 12.0 MiB |        −10%, −11% alloc |
| s550, wall per turn            |                585 / 582 ms |                555 / 554 ms |                     −5% |
| s550, allocation per turn      |                     527 MiB |                     507 MiB |                     −4% |
| s450, `modifiers:collect`      |  115.2 / 118.7 ms, 85.6 MiB |   93.5 / 100.2 ms, 68.2 MiB | −16 to −19%, −20% alloc |
| s450, wall per turn            |                427 / 431 ms |                404 / 417 ms |               −3 to −5% |
| s450, allocation per turn      |                     377 MiB |                     358 MiB |                     −5% |

The number of collects is unchanged (3,482 a turn at s550): the work saved is
contributions reused instead of recomputed.

#### Rejected and Not Built

- **Declaring `UpgradeUnitCommand`**: about 72 `BuildingEffects` misses a turn at s550
  have it as their only cause, the largest single cause left. But the upgrade moves the
  unit to the end of the list, and a field-path domain cannot name a collection's order
  or membership. A path over `Units` would overlap every unit domain. Upgrading in place
  would change the unit order, and so the hash.
- **The map and rollover systems**: declaring all of them, even the rollover window
  itself, gains about 15 ms of probed recomputes in the counterfactual. An entry kept in
  the chain is nearly always invalidated already by a completion, a faith spread or a
  discovery, which widen on purpose. The rollover window ends one turn and starts the
  next, changes the turn number and dispatches their events, so it writes everything a
  turn-based reader sees.
- **Narrowing `world:improvements`**: it widens on the first feature that changes, every
  late turn, and its later reads of player ledgers then compute fresh (about 20 ms
  probed). Reading the ledgers once before the tile loop would change when they are read
  relative to its writes, which cannot be shown identical without more work than the
  gain.
- **Deals, peace and great person missions**: they write what kept readers read
  (resource trades, wars, buildings and techs), so a truthful declaration of them is the
  remainder anyway.

#### Verification

All on the final code:

- Every reference hash matches the base. s550 + 8 gives `23bb41d03ee121d7` with
  `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`. Seed 1 with `--waves max` gives
  `348b462d1ec219fa`.
- Each run alone, under a 10 GiB memory cap:
  - `--verify-modifier-cache` on s550 + 2, s450 + 4, s450 + 4 with `--waves max` and
    s550
    - 2 with `--waves max`;
  - `--verify-read-epochs` on s550 + 2 and s450 + 4;
  - `--verify-modifier-cache` over whole games: the industrial start (seed 5, 4 players,
    120 turns, 10 minutes), the medieval start (seed 7, 6 players, 150 turns, 20
    minutes) and seed 5 with 8 players over 150 turns (24 minutes).
- New tests:
  - ending a turn writes only the kernel's private turn progress;
  - a promotion writes only units and sight, an activity only units, and ending a
    blockade widens to everything;
  - puppet work, the draft reset and defense recovery, given every field they reset,
    write only their declared domains (a wrong declaration fails it).
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:worldgen`
  and `mise run build:game` pass.
- **Resting on inspection**, because no AI game exercises them:
  - Starting a blockade through `SetUnitActivityCommand`: it is the same widening as
    ending one, which a test covers.
  - The Cities player state created on its first draft reset, which widens.

#### Still Slow, Ranked

1. **Stamps are global, entries are per city**: a completion, a faith spread, a
   discovery or a great person in one city or team invalidates every city's entries, and
   99% of the recomputes return the same lines. Closing this needs write stamps per
   owner (a window declaring its domains for one player or team) and readers that
   declare which owners a context reads. That is the next refactor of the write model;
   it needs a per-reader contract for cross-player reads (wonders, corporations,
   trades), and so is not built here.
2. **Unit list order**: upgrades, and every unit created or removed, change the units'
   membership or order. They need a membership domain that a field path cannot express.
3. **Unit calculations are never kept** (Pass 26 item 2): 2,035 a turn.
4. **Cold city ledgers** at the start of each span: about 50 ms under the probes.

______________________________________________________________________

### Pass 28: Write Stamps per Owner (Measured, Not Built)

- **Date**: 2026-11-26
- **Commits**: this section only. No code changed, so every hash is the base tree's.

This pass took item 1 of the Pass 27 list: make write stamps per owner instead of
global. A write by one player would then stop invalidating another player's kept
contributions and kept answers. The plan was to start from an inventory and a design,
then build the cleanest increment. The inventory showed that owner stamps cannot reach
most of the stale misses, and that their read sets cannot be proven in this codebase
without hooks across the whole state access model. Under the architecture rule in
AGENTS.md, the pass therefore stops at the design and records its data.

#### Method, Saves and Hashes

- **Base**: `3f03abbc`. The saves are `s450-f` and `s550-f` from Pass 27, which carry
  this tree's content hash. s550 + 4 gives `a58adbc1e9f6647d`, as in Pass 25.
- **Probes**: the Pass 27 probe, plus owner attribution. It was never committed; it is
  kept in the scratch directory as `p28/probe28.patch`.
  - Each write window carries an owner: a command's `Player`, the player of a per-player
    chain step, or global for everything else (the systems before the chain, the map
    systems, the rollover, the kernel's own stamps and event windows).
  - Each stale miss records its context's player and team, and the owner of every writer
    stamped since the kept entry.
  - Each top-level window with an owner records a footprint: the state serialized before
    and after. Every changed path is classed as the actor's own entity, another owner's
    entity, or shared state. Players, cities, units and teams are matched by id, and
    other owners' relative order is compared as well.
- **Runs**: s550 + 4 for the miss classes (3 probed turns), and s550 + 3 for the
  footprints and the same-or-different split (2 probed turns). Probe timings run about
  three times the profiler's, so the inventory is judged by counts.

#### The Inventory

The stale misses are classed by who wrote since the kept entry. The figures are per turn
at s550.

| Class | Meaning                                             |      Misses | Probed ms |
| :---- | :-------------------------------------------------- | ----------: | --------: |
| F     | every writer is another player                      | 1,102 (23%) |      53.5 |
| O     | some writer is the context's own player             | 2,164 (46%) |     132.5 |
| G     | some writer is global: the rollover or a map system | 1,465 (31%) |     101.8 |

- **By scope**:
  - City contexts: F 665, O 1,900, G 1,120.
  - Player contexts: F 276, O 254, G 288.
  - Team contexts: F 161, O 10, G 57.
- **The ceiling**: owner stamps with perfect read sets could save only the F class. Even
  if every rollover and map-system stamp were also made harmless, it would grow only to
  43%: 1,865 F misses, plus 189 with no writer left.
- **Same or different lines**: every F miss recomputed the same lines, 1,168 a turn over
  the footprint run. Different lines came only from O (16.5 a turn) and G (11).
- **Kept queries**: about 350 a turn of their stale misses are F. The largest are
  connected counts (69), active branches (58), active buildings (57), available
  resources (53), effective buildings (53) and connected tiles (40).

The writers behind the F class:

| Source               | Foreign writer                                                |    Misses | Probed ms |
| :------------------- | :------------------------------------------------------------ | --------: | --------: |
| `BuildingEffects`    | `UpgradeUnitCommand` (the only writer in every one)           |        66 |      20.1 |
| `BuildingEffects`    | a move's first reveal (`world:revealed`)                      |        16 |      11.9 |
| `BuildingEffects`    | `MakePeaceCommand`                                            |        33 |       6.7 |
| `BuildingEffects`    | `ProposeDealCommand` and `ExecuteDealCommand`                 |        10 |       7.8 |
| `BuildingEffects`    | `PerformMissionCommand`, bombard and ranged strike            |  about 33 |       5.7 |
| `CivicEffects`       | declared unit and sight writes: moves, promotions, activities | about 150 |       4.5 |
| `CorporationEffects` | declared unit and sight writes, commerce rates                | about 105 |       4.0 |

Upgrades alone account for 398 stale misses a turn (24.3 ms probed) across all owners.
Of `BuildingEffects`' 72 of them, 66 are foreign. About 390 of the 398 are in sources
that never read units, the treasury or sight.

#### What the Writers Touch

The footprints show which windows write only their actor's state:

- **Only the actor's entities**: every per-player chain step but borders, workers and a
  completion that widens, and most of the AI's commands. The commands include
  assignments, production, promotions, activities, commerce rates, research, builds,
  planning and the upgrade. The upgrade removes the unit and adds it again at the end of
  the list, but other owners' units keep their relative order.
- **Shared state**:
  - Borders write plot culture (`Plots/*/Culture`).
  - Workers write plot build progress.
  - Moves write plot visibility, reveals and revealed snapshots, all of them inside
    `Plots`.
  - A completion that widens writes `NextUnitId` and revealed snapshots.
- **Two owners**:
  - Deals write Diplomacy's and Relations' global state, and the partner's treasury.
  - Peace, missions, bombards and ranged strikes write their target by nature.

So stamps can be attributed: by the actor, by the chain's player, or by a writer that
widens to another owner or to global before it touches them.

#### What the Readers Read

Every costly source reads other players' state, and nothing reads it through one place:

- **`CivicEffects`**: civic anger (`CivicAnger`) reads every other nation's civics and
  city count, for every city. Its read set is always every player.
- **`BuildingEffects`**: the available resources ask Diplomacy's
  `AvailableResourceCounts`. That reads the owner's own network, the shared deal list
  and, for every live deal, whether its two parties' teams are at war. So
  `BuildingEffects` reads its own player's state, shared state, and other teams' wars,
  which change only through war and peace, writes that involve both teams. Its F share
  is reachable in principle.
- **`ReligionEffects`**: shrine income counts every city in the world that holds the
  religion.
- **Corporations**: headquarters and branch rules walk every city.
- **The resource network**: reads the city on a plot, of any owner, and plot reveals by
  team.
- **How the state is reached**:
  - `State.Cities` is enumerated at 116 sites, `State.Units` at 44, and entity
    `Extensions` at 199.
  - Owner filters are written as `State.Cities.Where(c => c.Owner == p)`, so even a
    reader of its own cities walks every owner's membership.
- **What would hide reads from a recorder**: `ReadEpochMemo` (modifier sums, connected
  counts), `CityReadScope.Memo`, `[ThreadStatic]` search buffers, and nested `KeptQuery`
  answers. All of them return answers whose reads happened under another computation.

#### The Design, as Drafted

This is what owner stamps would take, written down so that a later pass can start from
it.

- **The owner unit is the team.** Team state (techs, research) belongs to every member,
  and teams usually hold one player. A window carries a team mask, where 0 means global:

  - a command gets its actor's team;
  - a per-player chain step gets its player's team;
  - everything else is global.

  A writer that touches another team calls `WidenWriteOwners(team)` first, as
  `WidenWriteWindow` works today. That covers a deal partner, a war target and a
  captured city. A handled event widens the window to global.

- **The stamps**:

  - Today's global `_restStamp` and `_domainStamps[64]` stay.
  - Two flat arrays are added, allocated at load: `_teamRestStamps[teams]` and
    `_teamDomainStamps[teams * 64]`. Eight teams take 4 KiB.
  - Domains are classed by their paths. A domain under `Players`, `Cities`, `Units` or
    `Teams` is owner-partitioned. Any other domain is shared and always stamps globally:
    plots, global extension state and counters.

- **The readers**:

  - `IStateReader` gains `ReadTeams(context)`, a team mask that defaults to every team.
  - A kept entry stores its mask.
  - `WrittenSince(unread, stamp, teams)` keeps today's global test, then tests each team
    column in the mask. The cost is the popcount times the read domains, with no
    allocation.

- **Proving the write side**: like today's window check.

  - Serialize before and after.
  - Remove the window's teams' entities, matched by id, and compare the other owners'
    relative order.
  - Strip the declared shared domains, then compare.

- **Proving the read side**: a thread-static recorder, active only under verification,
  notes the team of each entity read.

  - Every mutable getter of `City`, `Unit`, `Player`, `Team` and `ExtensionState`
    reports to it, gated by a `static readonly` flag that the JIT folds away.
  - The getters of the entity lists report every team.
  - Memos and kept answers store their recorded masks and add them to the outer
    recorder.
  - A computation whose recorded teams fall outside its declared mask throws.

- **Migration**:

  1. Add the stamps, with every reader declaring every team, so nothing changes.
  2. Add the recorder and per-owner entity indexes (`CitiesOf`, `UnitsOf`).
  3. Move the costly sources' own-owner reads onto those indexes.
  4. Declare the narrower masks one source at a time, each passing both verify modes.

#### Why It Was Not Built

1. **The ceiling is small.**
   - The F class is 23% of the stale misses and about 53 ms a turn probed. Probes run
     about three times high, so that is about 15 to 20 ms real, or 3% of an s550 turn.
2. **True read sets shrink it further.**
   - Civic anger makes `CivicEffects` read every player.
   - Shrine and headquarters cities read every city.
   - `BuildingEffects` stays reachable. It holds about 39 ms of the 53 probed, and the
     upgrade accounts for 20 ms of that. A narrower change captures the upgrade's share
     without read sets (below).
3. **The proof needs hooks across the state access model.**
   - There is no read choke point. Recording means hooks in every mutable getter of the
     four entity types and of `ExtensionState`.
   - It also means owner masks threaded through every memo and kept answer.
   - Owner filters would have to move to per-owner indexes, so that an own-only reader
     stops walking every owner's membership.
   - That touches about 360 sites and changes how the state is accessed. It is a
     refactor of its own, not a pass on the write model.
4. **Most stale misses are not foreign.**
   - **46% follow the player's own writes.** A completion, a faith spread, a worker's
     build or a discovery widens the whole chain step for all of that player's cities.
     For `BuildingEffects` these cost 39, 27, 20 and 13 ms probed.
   - Owners at city grain would need each chain step's window split per city.
   - **31% follow the rollover and map systems**, the Pass 27 structural item.

#### Recommendations, Ranked

1. **Give the unit list's order a domain of its own** (Pass 27 item 2).
   - The upgrade would declare `military:units`, `economy:treasury`, `world:sight` and
     the new order domain.
   - Verification would compare `Units` matched by id, with the order as that domain's
     one field.
   - `BuildingEffects`, `TraitEffects`, `ReligionEffects`, `TimerModifiers` and
     `ScriptedWonderService` declare units, the treasury and sight unread, so they would
     keep their entries across upgrades by any owner.
   - Before building it, check the blockade contract on `military:units`: kept readers
     see units through blockades, so the upgrade of a blockading unit must widen.
   - It would cover about 390 upgrade-only misses a turn (24 ms probed, 20.9 ms of it in
     `BuildingEffects`): about half of what owner stamps could reach, for a small kernel
     change and no read sets.
   - The finding that an upgrade writes only its actor's entities rests on 5 footprinted
     windows. The verify mode would test it in every run.
2. **Narrow the chain's widenings to what they change.** This is the O class. One
   example is a completed building with no reach beyond its city and no resource, power
   or wonder effect. Such a widening could declare its city's domains and leave other
   cities' entries standing. That needs a per-city declaration contract on the
   completion and faith-spread writers. It is not a per-reader one.
3. **Owner stamps later, after their prerequisite.** First comes owner-indexed entity
   access, with a read recorder at the `GameState` boundary, as a pass of its own. The
   design above then applies unchanged.

#### Verification

- No code changed, so every reference hash is the base tree's. s550 + 4 was confirmed on
  the base: `a58adbc1e9f6647d`.
- The probe ran only in the working tree, and that tree was restored before this section
  was committed.

______________________________________________________________________

### Pass 29: The Unit List's Order, and Per-City Widenings (Measured)

- **Date**: 2026-11-26
- **Commits**: `79d8728b` (the unit order domain and the upgrade's declaration), then
  the documentation

This pass took the two recommendations of Pass 28. The first, a state domain for the
unit list's order so that upgrades can declare what they write, is built. The second,
narrowing the per-player chain's widenings to the city they change, was inventoried and
measured. Its ceiling is about 2.5% of the stale misses, and it needs a reader contract
across modules, so under the architecture rule in AGENTS.md it stops at the design.
Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `a00d06c0`; final `79d8728b`. Each `Ariel.SyncCheck` build was copied
  aside and run through `mise run ai:play -- --bin DIR`.
- **Saves**: s450 and s550 from Pass 28, which carry the base tree's content hash. The
  final tree bumps Military to 1.40.0, so its copies were re-headed with the new content
  hash and version. The re-headed s550 + 4 gives `a58adbc1e9f6647d`, as the original
  does.
- **Reference hashes**: unchanged from Pass 25, all nine matching on base and final.
- **Probes**: the Pass 28 probe, plus a tag on each widening that names its city and
  what it completed (a building, a unit, a faith that arrives or leaves, a worker's
  build and the city working its plot), and the context's city on each stale miss. Never
  committed; kept in the scratch directory as `p29/probe29.patch`, with the
  counterfactual `p29/citycf.py`. Runs: s550 + 4, 3 probed turns. Probe timings run
  about three times the profiler's.

#### Task 1: The Unit List's Order

`UpgradeUnitCommand` removes its unit and adds a converted one under the same id, which
goes to the end of `GameState.Units`. A field path cannot name that. The kernel now has
order domains:

- `StateDomain.Orders` names id-keyed lists whose element order the domain holds, and
  nothing else: not which elements the list holds, nor their fields.
- `Strip` sorts such a list by `Id`, so window verification compares it matched by id: a
  reorder passes, while an added or removed element, or any field outside the declared
  domains, still fails.
- Registration rejects a field path that holds an ordered list or names its elements'
  ids, and two orders of one list.
- The kernel registers `kernel:unit_order` over `Units`, private in every registry.
  Every kept reader that walks the units counts them, sums integers over them, tests
  whether any matches, or collects them into a set, so none depends on the order. That
  rests on inspection of every `Units` walk in the rules and mods;
  `--verify-modifier-cache` checks it wherever a run upgrades.

What the upgrade writes, from its code and the Pass 28 footprints:

- the owner's treasury (`economy:treasury`);
- the unit's type, moves, experience (capped by `MaxExperienceAfterUpgrade`), free
  promotions and Military unit state. Type and experience were in the remainder, and
  `military:units` now holds them. Type is written only by unit creation, which is
  undeclared, and by the upgrade; experience also by combat, goody huts and missions,
  which widen or are undeclared;
- sight, which it recomputes; first reveals and contacts widen as after a move;
- the unit list's order.

It declares exactly those (`UnitStateDomains.UpgradeWrites`).

The blockade contract: a blockade reads its unit's definition (whether it is a ship that
may pillage), and the upgrade keeps the unit's Military state, so a blockading unit
stays blockading under a new type. `UnitUpgrades.Apply` therefore widens to everything
first when the unit blockades, the Pass 27 pattern. The contract on `military:units` now
names the type.

The writers that add or remove units cannot share the domain: training, disbanding,
combat deaths, great person births, and units a mission or a wonder creates. They change
the list's membership and `NextUnitId`. Verification would have to compare two trees
with an element on one side only, and `CivicEffects` counts the units in a city, so
membership is not private. Most of them sit in windows that widen anyway: a completion,
a fight, a birth.

| Writer               | Stamps a turn at s550, before |      After | Declares now                                                             |
| :------------------- | ----------------------------: | ---------: | :----------------------------------------------------------------------- |
| `UpgradeUnitCommand` |                 1.7 remainder | 1.7 domain | `military:units`, `world:sight`, `economy:treasury`, `kernel:unit_order` |

Per turn at s550, under the probes:

| Subject                                |                 Base |         Final |
| :------------------------------------- | -------------------: | ------------: |
| Remainder stamps                       |                 42.7 |          41.0 |
| Kept contribution hits                 |                9,579 |         9,982 |
| Misses, cold / inside an open window   |        1,448 / 2,050 | 1,448 / 2,050 |
| Misses, stale, same lines              |                4,705 |         4,301 |
| `BuildingEffects` stale misses         |  346 (180 ms probed) |  272 (162 ms) |
| Misses whose only writer is an upgrade | 398 (24.3 ms probed) |    9 (0.5 ms) |
| Kept-query hits / stale misses         |        7,759 / 1,499 | 7,837 / 1,324 |

The 9 left are readers that do read units: `CivicEffects`, Corporations' effects and the
undeclared sources.

Results, base and final alternated on each save, two rounds, 8 turns each at load 0.8 to
1.3 with `DOTNET_TC_CallCountingDelayMs=0`. Per turn over the last 6 turns, summed over
threads; each cell gives both runs.

| Subject                   |                        Base |                       Final |                    Change |
| :------------------------ | --------------------------: | --------------------------: | ------------------------: |
| s550, `modifiers:collect` | 147.9 / 147.4 ms, 116.6 MiB | 144.0 / 143.7 ms, 114.7 MiB |        −2.5%, −1.7% alloc |
| s550, wall per turn       |                549 / 546 ms |                550 / 550 ms |              within noise |
| s550, allocation per turn |                     507 MiB |                     505 MiB |                     −0.4% |
| s450, `modifiers:collect` |    95.5 / 97.4 ms, 68.3 MiB |    96.7 / 95.0 ms, 67.0 MiB | within noise, −1.9% alloc |
| s450, wall per turn       |                408 / 408 ms |                404 / 403 ms |                       −1% |
| s450, allocation per turn |                     358 MiB |                     356 MiB |                     −0.6% |

The probed saving (24 ms) became about 4 ms real at s550: the probe's timings run high,
and many of the entries an upgrade invalidated were invalidated again by a later
widening before anyone read them.

#### Task 2: Per-City Widenings

The inventory: the widenings of the per-player chain over 3 probed turns at s550.

| Widening              | Windows widened a turn | What it wrote                       |
| :-------------------- | ---------------------: | :---------------------------------- |
| `cities:completion`   |                    5.7 | 18 buildings and 7 units in 3 turns |
| `religion:city_turns` |                    2.3 | 16 faiths arriving, 5 leaving       |
| `research:progress`   |                    2.7 | discoveries, team-wide              |
| `world:workers`       |                    2.3 | 10 finished builds                  |

Every completion also publishes `BuildingCompleted`, which four subscribers handle
(founding, hurry anger, scripted wonders, golden ages), so the event bus widens the
window to everything even when the order did not.

There is no per-city ledger validated per city: the modifier cache keys entries by
(source, context), and kept queries by their own key, but both test validity against the
global stamps.

The counterfactual (`p29/citycf.py`) replayed every stale miss of a city context. It
counted a miss as saved when every writer since its entry noted cities, every noted city
was another city, and every noted write was of an allowed kind. That assumes a perfect
per-city reader contract, which does not exist.

| Writes treated as city-local                                                                         | Saved misses a turn | Probed ms |
| :--------------------------------------------------------------------------------------------------- | ------------------: | --------: |
| Buildings with no reach beyond their city, judged by their definition fields (8 of the 10 completed) |                30.3 |       9.0 |
| Every completed building                                                                             |                37.3 |       9.9 |
| Buildings and units                                                                                  |                46.7 |      11.0 |
| Every completion, faith spread and decay, and worker build                                           |               107.3 |      26.2 |

Out of 4,325 stale misses a turn (294 ms probed). The completion window's own in-window
misses add at most 37 a turn (9 ms probed). Kept queries are untimed: at most 229 of
their 1,321 stale misses a turn have only city-tagged writers.

Why the 46% of Pass 28 does not convert: an own widening is rarely the only writer. For
`BuildingEffects` the remaining writers are discoveries (75 of its misses a turn), the
rollover and map systems (53 each) and moves that reveal (53). Of the ten buildings
completed, the papermill gives a resource to the network and the school of law speeds
production in every city, so 8 are city-local by their definition fields. That judgement
rests on the fields, not on a proven reader contract.

What per-city stamps would take:

- **Event subscribers declare.** `Subscribe<T>(name, handler, writeDomains)`, so that a
  handled event no longer widens to everything, and each subscriber widens before its
  real write: a founding, a golden age, a scripted wonder's units, hurry anger.
- **Per-city stamps.** `long[] _cityStamps`, indexed by city id and grown by doubling (a
  few KiB, never on the large object heap), and a per-domain stamp for writes scoped to
  a city. `WidenWriteWindow(city, domains)` names city-partitioned domains (all paths
  under `Cities/*/`, plus a new `cities:buildings` over `Cities/*/Buildings`).
  `WrittenSince` and `WritingNow` take the context's city. A city context ignores
  another city's stamp, and player and team contexts and kept queries treat it as a full
  write. The checks stay array-indexed and allocation-free.
- **A reader contract.** A source opts in by saying it sees other cities' buildings only
  through a building "reach" predicate: free resources, global and area effects, class
  limits, power, free buildings granted elsewhere, shrines, headquarters and trade
  connections. That predicate spans Cities, Religion, Corporations, ScriptedWonders,
  GreatPeople, Economy and the resource network. This is a reader-side read set, which
  Pass 28 found cannot be proven without a read recorder; `--verify-modifier-cache`
  would only test it empirically.
- **Per-city verification.** The window check strips the city-scoped domains only within
  the cities the window names, matching `Cities` by id.

Against that, the realistic gain is about 9 ms probed: 3 ms real, or 0.5% of an s550
turn. Faith spreads cannot be city-local, because shrine income counts every city that
holds the faith. Worker builds cannot either, because improvements and routes feed the
resource network.

#### Rejected and Not Built

- **Per-city stamps** (above): the ceiling is too small for a kernel, event-bus and
  cross-module contract change.
- **Narrowing the failed completion**: `CityProduction.Complete` widens before its check
  that the order is still valid. The invalid branch writes only the queue, the treasury
  and the pending commit, all declared, so the widening could move after it. The probe
  saw no such completion in 3 turns, so it would gain nothing measurable for a Cities
  version bump. It is free to build later.
- **Splitting the completion window per city**: every read in a completing city follows
  its own widening, so per-city nested windows would keep nothing more.
- **Upgrading in place**: keeping the unit's place in the list would change the unit
  order, and with it the hash.

#### Verification

All on the final code:

- Every reference hash matches the base. s550 + 8 gives `23bb41d03ee121d7` with
  `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`. Seed 1 with `--waves max` gives
  `348b462d1ec219fa`.
- Each run alone, under a 10 GiB memory cap, on the re-headed saves:
  - `--verify-modifier-cache` on s450 + 4 and s550 + 2, each also with `--waves max`;
  - `--verify-read-epochs` on s550 + 2 and s450 + 4;
  - `--verify-modifier-cache` over whole games: the industrial start (seed 5, 4 players,
    120 turns, 9 minutes), the medieval start (seed 7, 6 players, 150 turns, 17 minutes)
    and seed 5 with 8 players over 150 turns (22 minutes).
- New tests:
  - an upgrade with capped experience writes only units, sight, the treasury and the
    unit order. Without the order domain it fails verification, and so does a disband
    declared with it;
  - upgrading a blockader widens to everything;
  - an order domain's registration rules, and `Strip` matching a list by id.
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:worldgen`
  and `mise run build:game` pass.
- **Resting on inspection**: upgrading a blockader in a real game (no AI game
  blockades), which the test covers.

#### Still Slow, Ranked

1. **The rollover and map systems** (31% of stale misses, Pass 28 class G) and
   **discoveries**: the writers that block most of what remains, and structural.
2. **Owner stamps**, after owner-indexed entity access and a read recorder (Pass 28).
3. **Unit membership**: creation and removal need a membership domain, a two-tree
   comparison in verification, and `NextUnitId`. Most of them happen in windows that
   widen anyway.
4. **Unit calculations are never kept** (Pass 26 item 2).

### Pass 30: The Military Planner

- **Date**: 2026-11-26
- **Commits**: `a4f8ad59` (neighbors without allocating), `2384c065` (path search
  buffers and movement checks), `bba6dbb2` (sealift's target question), then the
  documentation

This pass profiled `ai:military` by phase. It found three costs that could be removed
without changing behaviour: the neighbor arrays every path search and contact scan
allocated, the fresh buffers each path search built, and the economy that sealift
digested only to learn whether a campaign had a target. The largest remaining costs are
structural: the sight recompute and contact scan each move triggers, and the economy
behind campaign review. Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `37c04cd8`; final `bba6dbb2`. Each `Ariel.SyncCheck` build was copied
  aside and run through `mise run ai:play -- --bin DIR`, with
  `DOTNET_TC_CallCountingDelayMs=0`.
- **Saves**: s450 and s550 from Pass 28. The final tree bumps Military to 1.41.0 and AI
  to 1.23.0, so its copies were re-headed with the new content hash and versions.
- **Reference hashes**: unchanged from Pass 25, all nine matching on base and final.
- **Probes**: a phase tag around each step of `MilitaryPlanner.Plan` (`m:*`), campaign
  review and selection (`a:*`), `ExperienceNeeded` (`m:xpneeded`), and each phase's path
  searches and issued moves. Never committed. Probe timings ran under machine load of 4
  to 14 from other jobs, so the phase tables lean on allocation and call counts.

#### Where the Time Went

Per turn at s550 (last 6 of 8 turns), probed base, with the final's allocation. The
final probed run was loaded (its unchanged phases read up to 2.7 times base), so its
milliseconds are not shown; the unprobed totals are under Results.

| Phase                                       | Base ms | Base MiB | Final MiB | Calls (base / final) |
| :------------------------------------------ | ------: | -------: | --------: | -------------------: |
| `ai:military`, all                          |    87.8 |     64.6 |      48.8 |              14 / 14 |
| Attack (with its moves)                     |    29.7 |     20.8 |      20.6 |                      |
| Moves the planner issues (sight, contacts)  |    32.7 |     10.9 |       9.9 |              21 / 21 |
| Campaign review (validation economy)        |    12.2 |     15.8 |      15.8 |                      |
| Rest                                        |    13.8 |      7.1 |       6.4 |                      |
| Support and ranged strike                   |    10.0 |      7.1 |       7.0 |                      |
| Sealift                                     |     9.2 |     14.3 |       0.2 |                      |
| Navy                                        |     8.4 |      2.7 |       2.4 |                      |
| Promotions, before and after (unit ledgers) |    10.1 |      9.7 |       9.3 |                      |
| `ExperienceNeeded`                          |     5.7 |      8.7 |       8.3 |            865 / 832 |
| Upgrades (about 80 of 82 rejected)          |     3.8 |      1.9 |       1.9 |                      |
| Path searches                               |     5.2 |      2.9 |       2.8 |              44 / 44 |
| Combat odds                                 | under 2 |          |           |                      |

Over the whole medieval game (seed 7, 6 players, 150 turns), where paths matter more.
The probed base run's ms are shown for scale. The final probed run's ms are left out:
load changed between the runs (`world:sight_recompute`, unchanged code, read 19% lower),
and the unprobed runs under Results show the planner's time flat on this game.

| Phase                         | Base ms | Base MiB | Final MiB | Calls (base / final) |
| :---------------------------- | ------: | -------: | --------: | -------------------: |
| `ai:military`                 |   1,941 |      942 |       815 |                  989 |
| Path searches                 |     539 |      182 |        99 |                2,365 |
| Moves the planner issues      |     856 |      357 |       337 |                1,574 |
| Scout                         |     342 |      132 |       114 |                  989 |
| Garrison                      |     288 |      112 |        92 |                  989 |
| Sealift                       |      36 |       38 |         2 |                  989 |
| `relations:discover_contacts` |     648 |      301 |       244 |                4,657 |
| `ExperienceNeeded`            |     147 |      166 |       148 |      27,463 / 24,123 |

That game rarely assaults: one assault in 150 turns. Its combat is hunting and ranged
strikes, so its military cost is paths and moves.

#### What Was Built

- **Neighbors without allocating** (`a4f8ad59`): `HexGrid.Neighbors` returns
  `NeighborTiles`, a value type with a struct enumerator, instead of an array. It walks
  `Hex.Directions` in order and skips off-map tiles. On a wrapping map narrower than 3
  it skips the tile itself and repeats, as the array did. Every `foreach` caller keeps
  its order, and contact discovery and path search stop allocating per tile.
- **Path search buffers** (`2384c065`): `PathfindingService` takes a per-thread
  `PathSearch` with cost, parent and generation-stamp arrays, the open queue, the
  touched list and a `PlotFactTable`. That is the pattern `ResourceNetwork.Search`
  follows (Pass 12). The movement query takes that table, so plot facts no longer go
  into a fresh dictionary each search. A nested search on the same thread gets its own
  buffers.
- **Movement checks** (`2384c065`): `InControl`, `HostilePlot` and `AutoLoadTransport`
  check `HasUnitsAt` before walking a plot's units. `TerrainEntry` and the domain checks
  take the tile, so a friendly coastal city comes from `CityAtTile` instead of
  `Array.IndexOf`. `PeakEntry` loops over the team's techs instead of using LINQ.
- **Sealift's target question** (`bba6dbb2`): sealift asked `SelectPrimaryTargetCity`
  only whether an area had a target. That checked the kept campaign goal's dependency
  digest, which computes the whole `PlayerEconomy`. `CampaignTargets.HasPrimaryTarget`
  answers the same yes or no. When the kept goal and a fresh choice agree, it is that
  answer. Only when they disagree does it test whether the goal is still reusable, age
  first and digest last, exactly as selection would. Selection also tests the goal's age
  before its digest.
- **Promotions**: `Promote` returns for a unit without a combat type before asking for
  its experience threshold, and checks moves before the threshold.

#### Rejected and Not Built

- **A movement query memo per read epoch**: only 4% of searches repeat a unit within an
  epoch.
- **A net-gold-only economy for campaign review**: building the economy's lines costs
  about 3 ms. The rest is `CityYields` over the modifier ledgers, which the planner
  shares with every other reader.
- **Pruning reinforcements by an admissible distance bound**: about 3% of the medieval
  military cost, and it needs a new pathfinder API.
- **Skipping the second promotion pass for unchanged experience, or bounding
  `ExperienceNeeded`**: not provable without keeping unit ledgers (rejected in Passes 19
  and 20).
- **Checking upgrades before issuing them**: speculative waves record a rejected
  command's tiles, so an issued command cannot be dropped without changing the plan.
- **Sight only for the mover, or incremental sight**: the dominant remaining cost, and a
  structural refactor that Pass 20 already rejected.
- **Interning `"military:" + key` in `MilitaryData.Effect`**: too small to measure.

#### Results

Per turn over the last 6 of 8 turns, JIT pinned, profiler on, two alternating rounds at
load 2.6 (base, final, final, base):

| Subject            |                     Base |                               Final |
| :----------------- | -----------------------: | ----------------------------------: |
| s450 `ai:military` | 35.0 / 37.5 ms, 30.1 MiB | 26.9 / 27.3 ms, 19.4 MiB (**-25%**) |
| s550 `ai:military` | 89.7 / 86.4 ms, 64.6 MiB | 75.3 / 73.6 ms, 48.8 MiB (**-15%**) |
| s450 wall time     |             410 / 420 ms |              388 / 398 ms (**-5%**) |
| s550 wall time     |             577 / 561 ms |              543 / 541 ms (**-5%**) |
| s450 managed bytes |                  356 MiB |                             338 MiB |
| s550 managed bytes |                  505 MiB |                             479 MiB |

Two later rounds at loads of 4 to 9 agree on allocation, but not on time: one base round
at each save came in far slower (708 ms and 811 ms), and a final s450 round came in
above its base (437 ms against 413 ms). Load drove both.

Whole games, base, final, final, base, at loads of 4 to 9:

| Game                                   |     Base wall |    Final wall | Base bytes | Final bytes |       `ai:military` base / final |
| :------------------------------------- | ------------: | ------------: | ---------: | ----------: | -------------------------------: |
| Medieval, seed 7, 6 players, 150 turns | 16.4 / 15.2 s | 16.0 / 16.0 s |  10.90 GiB |   10.46 GiB | 1,746 / 1,600 → 1,586 / 1,606 ms |
| Seed 5, 8 players, 150 turns           | 12.4 / 12.1 s | 11.3 / 11.1 s |   7.00 GiB |    6.66 GiB | 1,415 / 1,357 → 1,202 / 1,186 ms |

On the medieval game the wall time is within noise, but allocation falls 4%. The
8-player game allocates 5% less. Its wall time read 9% lower, but
`world:sight_recompute`, whose code did not change, fell as much, so most of that is
load.

#### Verification

All on the final code:

- Every reference hash matches the base. s550 + 8 gives `23bb41d03ee121d7` with
  `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`. Seed 1 with `--waves max` gives
  `348b462d1ec219fa`. s550 + 2 gives `8a7c12e45e220159` on base and final.
- Each run alone, under a 10 GiB memory cap, on the re-headed saves:
  `--verify-modifier-cache` on s550 + 2 (also with `--waves max`) and on s450 + 4, and
  `--verify-read-epochs` on s550 + 2 and s450 + 4.
- New tests:
  - `NeighborTiles` yields each direction's first distinct tile, never the tile itself,
    over seven map shapes including narrow wraps, and allocates nothing in a `foreach`;
  - a reused path search carries nothing into the next: a flood that fails reports only
    reachable tiles, each of which a later search finds, and the first search repeats
    exactly;
  - `HasPrimaryTarget` agrees with target selection through war, capture and revelation.
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:worldgen`
  and `mise run build:game` pass.

#### Still Slow, Ranked

1. **Sight and contacts per move**: each move the planner issues recomputes the owner's
   sight and scans for contacts. That is about a third of `ai:military` at s550 and
   nearly half on the medieval game. It needs incremental or mover-only sight, which is
   structural.
2. **Campaign review's economy**: validation computes `PlayerEconomy`, which
   `CityYields` and cold modifier ledgers dominate. That cost is shared with every
   reader.
3. **Unit ledgers are never kept** (Pass 26 item 2), so promotions and
   `ExperienceNeeded` rebuild them: about 10 ms a turn at s550.
4. **Rejected upgrades**: about 80 of 82 a turn at s550. The waves hold them, so the
   planner cannot drop them.

### Pass S1: Automation Launches Skip the Setup Screen

- **Date**: 2026-12-02
- **Commits**: `3373ec78` (the launch plan, `mise run benchmark:launch` and this
  section)

The S passes are startup passes, numbered apart from the turn-time passes. Every
automated launch (a capture of the map or a scenario, the stage tour, the multiplayer
smoke check, the FPS probe, `--inspect`) used to build the new-game screen once the
catalog loaded, render its map preview on the main thread, and only then start the game
from the command line's options, freeing the screen a frame later. That decision was
spread over `ShowSetup`, `AutomaticStartup` and the theme-order branch. It is now made
once at boot by a `LaunchPlan`, and only a player's launch and a capture of the setup
stage build the setup screen.

#### Method

- **Tool**: `mise run benchmark:launch` (new, `tools/launch-time.py`). It starts a
  private Xvfb (`-displayfd`) and a private Godot user-data directory (so the shared
  skin cache, mod profile and preferences are never touched; `--cold` gives each run an
  empty one), and stamps every output line with the milliseconds since launch. Marks:
  `loaded` (catalog frozen), `world` (world generated, traced runs only), `view` (first
  HUD update: the in-game screen is built), `refresh` (first map refresh), `shot`
  (capture written), `exit`. `--compare DIR` alternates runs with a built copy of
  `src/Ariel.Godot` taken before the change, so both see the same machine load.
- **Machine**: 12 threads, AMD Radeon 840M, Debug build (the client always runs the
  Debug assemblies from `.godot/mono/temp/bin/Debug`). Other agents ran concurrently:
  load average 4.5 to 7.3 during the alternating runs, 19 to 31 during a first baseline
  that was discarded.
- **Xvfb renders on llvmpipe.** Xvfb has no DRI3, so Vulkan cannot present from the GPU
  and Godot picks device 1, `llvmpipe` (software). `--gpu-index 0` selects RADV, finds
  no present queue and falls back to the Wayland desktop, where the window is throttled.
  So the frames after the first map refresh (shader compilation and drawing) cost about
  4 s of software rendering in every capture. AGENTS.md said Xvfb used the real GPU; it
  is corrected.
- **Workloads**, `--frames 3`, 4 alternating runs each:
  `--stage map --world tiny --seed 1 --opponents 0 --screenshot ...` and
  `--scenario tools/shots/scenarios/hills-forest-roads.json --clean --screenshot ...`.

#### Where the Time Went

Between `loaded` and `view` the old flow built the whole `SetupScreen` (option lists,
the leader list and briefing, game options) and, in its `_Ready`, drew the map preview
synchronously: `MapPreview.Land` lays out a Standard world's land for the default seed
and `MapSilhouetteImage` paints it, all on the main thread before world generation for
the actual game could start.

#### What Was Built

1. **`LaunchPlan`** (`src/Ariel.Client.Core/LaunchPlan.cs`): a pure decision from a
   `LaunchRequest` (headless, `--skip-mod-manager`, unattended, capture, stage,
   multiplayer) to an entry (`SetupScreen`, `SetupCapture`, `LobbyCapture`,
   `MultiplayerSmoke`, `Game`) and whether the mod manager opens. It also answers
   whether the theme can be painted while the catalog loads and whether there is a setup
   screen to return to. A multiplayer smoke side outranks its closing capture (which has
   no stage, so it would read as a setup capture); headless and `--skip-mod-manager`
   with no destination still build the setup screen.
2. **`Main`** computes the plan once in `_Ready` (again for each stage of the
   `--screenshots` tour) and `Enter()` builds that entry. `ShowSetup` only builds the
   screen; `AutomaticStartup` is gone. A game that fails to start in a launch with no
   setup screen now prints the error and exits 1 instead of waiting forever on the
   status label (that included a failed multiplayer smoke side).
3. **`--stage <game stage>` alone acts as `--inspect`** (`DebugOptions.Normalized`): it
   names what to start as plainly as a capture does. It used to open the mod manager and
   ignore the stage. `setup` and `lobby` are unchanged.
4. **Tooling**: `check:multiplayer` depends on `build:game` instead of calling
   `dotnet build`, and starts its Xvfb with `-displayfd` instead of the fixed `:97`, so
   it cannot collide with another run.

#### Results

Alternating runs, this tree against a copy of the base build, load 4.5 to 7.3. Medians
in milliseconds from launch:

| Workload            | Mark                                        |  Base |    S1 |       Change |
| :------------------ | :------------------------------------------ | ----: | ----: | -----------: |
| Map, tiny world     | `loaded`                                    | 1,422 | 1,406 |    same work |
|                     | `loaded` to `view` (median of per-run gaps) | 1,816 | 1,641 |     **-175** |
|                     | `view`                                      | 3,298 | 3,042 |         -256 |
|                     | `refresh`                                   | 4,144 | 3,978 |         -166 |
|                     | `shot`                                      | 8,367 | 8,322 | within noise |
| Scenario, `--clean` | `loaded` to `view` (median of per-run gaps) | 1,766 | 1,537 |     **-229** |
|                     | `view`                                      | 3,321 | 2,944 |         -377 |
|                     | `refresh`                                   | 5,020 | 4,775 |         -245 |
|                     | `shot`                                      | 7,957 | 7,966 | within noise |

The setup screen cost about 0.2 s of the main thread on every automated launch. The
launch-to-screenshot totals do not show it: the 3.4 to 4.4 s of llvmpipe rendering after
the first refresh varies by more than that from run to run.

#### Rejected

- **Hiding the setup screen instead of not building it**: it would still render the
  preview and build every control.
- **Per-call-site `if` checks on `_debug`** (the old shape): the entry is one decision,
  now testable without Godot.

#### Verification

- `LaunchPlanTests` (11 cases) pins every entry: a player's launch, headless and
  `--skip-mod-manager`, game-stage captures, setup and lobby captures, the multiplayer
  side outranking its capture, and unattended runs without a capture.
- The `--clean` scenario capture is byte-identical between base and S1, and so is the
  setup capture. Map captures differ between any two runs of the same build (clouds
  move), so they were compared by eye: same map, HUD and units. The lobby capture
  differs only in its random port and seed.
- `mise run check:multiplayer` reaches turn 4 in sync on both peers (hash
  `dea868dd50d34854`), with screenshots of the game. The `--screenshots` tour wrote
  setup, map, city, civics, research, path and world; terrain and rivers were captured
  separately (llvmpipe takes minutes to draw the revealed terrain stage at 90 frames).
  `--headless --quit-after 200` loads the catalog and exits 0. `--stage map` alone opens
  the game and refreshes the map.
- `mise run test` and `mise run build:game` pass.

#### Still Slow, Ranked

1. **Rendering under Xvfb is software** (llvmpipe): about 4 s of every capture, and
   minutes for a revealed Standard world. A GPU-backed headless display would remove
   most of it; it is outside the game.
2. **Launch to `loaded`** (about 1.4 s): engine and .NET start, mod discovery, catalog
   load (`content reference validation` about 0.47 s, `mod preparation` 0.63 s, both
   Debug-build numbers).
3. **`loaded` to `view`** (about 1.6 s on a tiny world): world generation and
   `GameSession.Start`, then `GameView` construction, not yet traced in detail.
4. **Terrain build** (`refresh` minus `view`, about 0.9 s on a tiny world; 15 to 19 s of
   worker time on a revealed Standard world).
5. **The setup screen's synchronous map preview** still delays a player's setup screen.

### Pass S2: Terrain Textures and Cloud Noise Prepared While the World Generates

- **Date**: 2026-12-02
- **Commits**: `be6ac95b`

Pass S6 later moved the start of these jobs from the catalog load to the first game's
start: on the setup screen they slowed its first frame by about 0.16 s.

With the setup screen gone from automated launches (Pass S1), the gap between the
catalog load and the in-game screen is world generation on a worker, then `GameView`
construction on the main thread. New `StartupTrace` phases (`game session start`,
`debug stage`, `game view`, `game view map renderer`, `game view interface`) split it,
and temporary phases inside `MapRenderer` and `TerrainRenderer` (not committed) split
the renderer.

#### Method

`mise run benchmark:launch -- --runs 5 --compare <copy of the S1 build> -- --stage map --world tiny --seed 1 --opponents 0 --screenshot ... --frames 3`,
alternating builds, load average 6 to 15. The tool now runs one untimed warm-up launch
per build before a warm series (the first launch on an empty private data directory
paints the skin and fills the shader cache, which had landed in the first timed run of
whichever build went first), and it prints the gap between consecutive marks of each
run, which machine load moves less than the totals. Phase timings come from
`ARIEL_TRACE_STARTUP=1` runs.

#### Where the Time Went

`game view` took 1.58 s of main thread at load 19 (0.82 s after this pass at load 9):
`game view map renderer` 1.47 s, `game view interface` 0.10 s. Inside the renderer:

| Step (main thread)                                                                            |                        ms |
| :-------------------------------------------------------------------------------------------- | ------------------------: |
| `TerrainTextures`: decode, convert, size and mipmap 18 terrain PNGs (1024²) one after another |                       513 |
| `HazeRenderer`: build the 64³ cloud noise (`CloudNoise.Build`) and upload it                  |                       290 |
| Shader loads for the terrain, water, river and road materials (`GD.Load<Shader>`)             | about 93 each, 450 in all |
| `TerrainField`, `TerrainChunks`                                                               |                    53, 34 |

Neither the textures nor the noise depend on the game: only on the content (the terrain
palette) or on nothing at all.

#### What Was Built

1. **`ViewAssets`** (`src/Ariel.Godot/ViewAssets.cs`), one per catalog, created next to
   the `IconCache` when the catalog loads. Its constructor builds the `TerrainPalette`
   and starts two worker tasks: the terrain texture layers and the cloud noise bytes.
   `TerrainTextures` and `CloudNoise` upload them on first use on the main thread and
   keep the textures, so a view rebuilt for a loaded save of another map reuses them
   instead of decoding again.
2. **`TerrainTextures`** is now static: `LoadLayers` decodes the layers in parallel
   (images only, no rendering server), `Create` uploads the array and releases the
   images.
3. **`HazeRenderer`** takes the noise texture instead of building it into a static, and
   `TerrainRenderer` takes the palette and the texture array from `ViewAssets`. The
   assets pass through `GameView` and `MapRenderer`.
4. Trace phases: `terrain texture layers` and `cloud noise` (workers),
   `terrain textures wait and upload` and `cloud noise wait and upload` (main thread).

#### Results

| Measure                                          |       S1 |             S2 |             Change |
| :----------------------------------------------- | -------: | -------------: | -----------------: |
| `loaded` to `view`, median of 5 alternating runs | 2,453 ms |       1,963 ms | **-490 ms (-20%)** |
| `view` (launch to in-game screen)                | 4,569 ms |       3,977 ms |            -592 ms |
| Terrain textures on the main thread (traced)     |   513 ms | 54 ms (upload) |            -459 ms |
| Cloud noise on the main thread (traced)          |   290 ms |  2 ms (upload) |            -288 ms |

On the workers the layers took 235 ms and the noise 536 ms, both finished before the
view asked for them (world generation and session start take 0.45 to 0.55 s). The
launch-to-screenshot total stays dominated by llvmpipe rendering (5.3 to 6.0 s after the
first refresh, varying by ±1 s).

#### Rejected

- **Preloading the shaders on worker threads at boot**
  (`ResourceLoader.LoadThreadedRequest` for every `res://shaders/*.gdshader`): the later
  `GD.Load` still took 140 to 158 ms per large shader (slower, not faster). The
  rendering server runs a shader's compile on the main thread whichever thread loads it.
- **Starting the textures at boot instead of at catalog load**: the palette comes from
  the catalog, and the catalog load already fills every core.

#### Verification

- Clean scenario captures (`hills-forest-roads.json`, `rivers-biomes.json`) are
  byte-identical to the base build.
- `mise run test` and `mise run build:game` pass.

#### Still Slow, Ranked

1. **Shader loads on the main thread**, about 450 ms in `game view map renderer`.
2. **`refresh` minus `view`**, about 1.3 to 1.4 s on a tiny world: the first terrain and
   scatter build.
3. **llvmpipe rendering** of the first frames under Xvfb (Pass S1).

### Pass S3: Shaders Compiled While the World Generates

- **Date**: 2026-12-02
- **Commits**: `af02dde9`

Pass S2 left about 450 ms of shader work inside `game view map renderer`. Temporary
phases inside `TerrainRenderer.Material` showed where it is: `GD.Load<Shader>` plus the
first `ShaderMaterial` to take the shader cost 92 to 97 ms each for terrain, water and
river and 78 ms for road, while setting the uniforms cost 0.1 to 2 ms. Loading a shader
alone, without a material, costs 1 to 18 ms: the rendering server compiles it on the
main thread when the first material binds it, and Godot's on-disk shader cache (warm in
these runs) does not remove that part.

#### Method

As Pass S2:
`mise run benchmark:launch -- --runs 6 --compare <copy of the S2 build> -- --stage map --world tiny --seed 1 --opponents 0 --screenshot ... --frames 3`,
warm private data directory, at load average 18 to 43 (other agents' runs were at their
peak; the gaps within a run are the figures to read).

#### What Was Built

`ShaderWarmup` (`src/Ariel.Godot/ShaderWarmup.cs`), owned by `Main`: the shaders in
`res://shaders`, largest file first, and per step one `GD.Load<Shader>` plus one
`ShaderMaterial` that takes it, both kept so the weakly held resource cache keeps the
compiled shader. `Main._Process` takes one step per frame while a world generates
(`_starting` or `_startingMultiplayer`), after polling, so a finished world is never
kept waiting for a step. The main thread is idle then, and the world generator leaves
cores free. Each step has a `shader warmup <path>` trace phase.

#### Results

| Measure                                          |       S2 |       S3 |             Change |
| :----------------------------------------------- | -------: | -------: | -----------------: |
| `loaded` to `view`, median of 6 alternating runs | 2,229 ms | 1,735 ms | **-494 ms (-22%)** |
| `view` (launch to in-game screen)                | 4,893 ms | 4,128 ms |            -765 ms |
| `game view map renderer`, traced, load 10        | 1,041 ms |   261 ms |            -780 ms |

A traced run at load 33 compiled river, road, terrain and water (165 to 335 ms each
under that load) during the 833 ms `game session start`, then the view compiled the
rest.

#### Rejected

- **Warming up during the catalog load as well**, which is the longer idle window: in
  five alternating runs against S2 the catalog finished later in every run (median
  `loaded` 2,167 ms against 1,685 ms) and the in-game screen came no earlier (median
  `view` 3,809 against 3,261 ms). The compile competes with the catalog's worker
  threads, and a step of up to 350 ms delays noticing that the load finished.
- **Loading the shaders on worker threads** (Pass S2, Rejected).

#### Verification

- The setup capture and the clean `hills-forest-roads.json` scenario capture are
  byte-identical to the base build. The warm-up allocates rendering server resources
  before the game view, so the RIDs of later canvas items shift; HUD captures whose
  scrape overlays are seeded from a canvas item RID (Pass 6) can differ in those
  overlays' phase.
- `mise run test` and `mise run build:game` pass.

#### Still Slow, Ranked

1. **`refresh` minus `view`**, 1.2 to 1.6 s on a tiny world: the first terrain and
   scatter build.
2. **The catalog load**, 0.8 to 1.4 s of the 1.7 to 2.4 s to `loaded`.
3. **llvmpipe rendering** of the first frames under Xvfb (Pass S1).

### Pass S4: Content Reference Validation on the Thread Pool

- **Date**: 2026-12-02
- **Commits**: `b98cad6a`

With the game view's main-thread work cut (S2, S3), the catalog load is the largest
piece of game code before the world exists (0.7 to 0.9 s of the 1.4 to 1.7 s to `loaded`
at low load; the engine and runtime take the first 0.6 to 1.1 s before `Main._Ready`,
now shown by a `main ready` trace mark). Inside the load, `content reference validation`
was 236 to 300 ms of serial work.

#### Where the Time Went

Temporary phases (not committed), load 11: commerce indexing 9 ms, the target id sets 6
ms, the reference walk over all 3,011 definitions 168 ms when first parallelised (about
200 ms serial), modifier effects 32 ms, commerce vectors 19 ms. Both walks are
reflective (`ContentReferences.Enumerate` and `Find<ModifierEffect>`), build a path
string per property, and read only content that nothing writes while references are
validated. A probe of the parallel walk's per-definition times summed to 876 ms of
processor time across threads; the slowest single definitions took 20 to 29 ms (the
first of each type pays for its reflection).

#### What Was Built

`ContentDb.CheckEach` runs a per-definition check with `Parallel.For` and merges each
definition's errors into the existing sorted set afterwards, in id order. The reference
walk and the modifier effect walk use it. Because the errors are a sorted set, the
message is the serial one. A check that throws (a reference property that is not a
string, sequence or map) records its exception, and the first one in id order is
rethrown with its original stack, as the serial walk would have thrown it, not as an
`AggregateException`.

#### Results

Five alternating traced runs against the S3 build, load 10 to 17:

| Measure                             |                  S3 |                  S4 |             Change |
| :---------------------------------- | ------------------: | ------------------: | -----------------: |
| `content reference validation`      | 267 ms (263 to 298) | 148 ms (142 to 172) | **-119 ms (-45%)** |
| `catalog load`                      | 846 ms (840 to 890) | 715 ms (692 to 791) |     -131 ms (-15%) |
| `loaded` (launch to catalog frozen) |            1,709 ms |            1,599 ms |            -110 ms |

The content hash cannot change: validation reads content and writes nothing.

#### Rejected

- **Parallelising `content commerce validation`** (19 ms) and
  `content requirement validation` (30 to 57 ms): too small for the thread pool's start
  cost and the code it would take.

#### Verification

- `ReferenceValidationTests`: 40 dangling references in 40 definitions give exactly the
  40 lines, once each, in ordinal order.
- The existing reference error tests (`CorporationRulesTests`, `ModContentTests`) and
  `mise run test` pass.

#### Still Slow, Ranked

1. **Engine and runtime start**, 0.6 to 1.1 s before `Main._Ready` (Vulkan on llvmpipe,
   audio, .NET host, loading `Main.cs`).
2. **`mod preparation`**, 0.28 to 0.37 s (already parallel), and the other catalog
   phases (`registry freeze` 30 to 85 ms, `content requirement validation` 30 to 60 ms,
   mod registration about 70 ms in all).
3. **The first terrain build** (`refresh` minus `view`, 0.7 to 0.9 s).

### Pass S5: The Setup Screen's First Map Picture Off the Main Thread

- **Date**: 2026-12-02
- **Commits**: `perf(client): render the setup screen's first map picture on a worker`

A player's launch (and `--stage setup`) builds the setup screen right after the catalog
loads. A new `setup screen` trace phase (construction, entering the tree and `_Ready`)
measured 425 to 1,285 ms at load 20 to 29, of which 184 to 564 ms was the first map
picture, drawn synchronously in `_Ready`: `MapPreview.Land` lays out the land of a
Standard world and `MapSilhouetteImage` paints it. The picture sits on the Map tab, and
the screen opens on the Leader tab, so nobody sees it on the first frame.

#### Where the Time Went

Temporary phases (not committed), load 20: constructor 215 ms (option lists and field
controls about 125 ms, the settings layout 31 ms, the leader list and briefing 57 ms),
then adding the screen to the tree 332 ms, of which the picture was 209 ms.

#### What Was Built

The constructor ends by starting the first picture on a worker through the existing
asynchronous path (`StartPreview`, the one a changed choice uses), and `_Ready` no
longer draws it. `SetupScreen.PreviewShown` fires when a picture or its note replaces
the previous one; a capture of the setup stage (`LaunchEntry.SetupCapture`) starts
counting its frames from that event, so the capture still contains the picture.

#### Results

Five alternating traced runs against the same tree with the synchronous picture, load 15
to 17:

| Measure                                                      | Synchronous picture |                  S5 |                                   Change |
| :----------------------------------------------------------- | ------------------: | ------------------: | ---------------------------------------: |
| `setup screen` (main thread, catalog loaded to screen built) | 511 ms (392 to 673) | 369 ms (347 to 425) |                       **-142 ms (-28%)** |
| `loaded` to setup capture written                            |              776 ms |              764 ms | same (the capture waits for the picture) |

#### Verification

- The setup capture is byte-identical to the base build.
- `mise run test` and `mise run build:game` pass.

#### Still Slow, Ranked

1. **The setup screen's controls**, about 350 ms of main thread at moderate load, much
   of it first-use JIT of the Debug build's control and skin code.
2. **Engine and runtime start** (Pass S4).

______________________________________________________________________

### Pass S6: View Assets Start With the First Game, Not on the Setup Screen

- **Date**: 2026-12-02
- **Commits**:
  `perf(client): start the view assets with the first game, not the setup screen`

Measuring the setup screen from end to end showed S2 had slowed it. S2 started the
terrain texture layers (`Parallel.For` over every layer) and the cloud noise on worker
threads as soon as the catalog loaded. On a player's launch that is exactly when the
setup screen builds and draws its first frame, so both jobs competed with it for every
core. In one traced run, `cloud noise` took 468 ms, `content hash` 539 ms (242 ms
without the jobs) and `setup screen` 286 ms. The view assets now start when the first
game starts (`Main.PrepareViewAssets`, called by `Start`, `StartMultiplayer` and every
`GameView` construction), so they still overlap world generation. A catalog reloaded
from the mod manager drops them and prepares its own.

#### Method

A temporary probe was patched into the base build (`7a7a80f2`) and into this tree. It
printed the setup screen's first five `_Process` frames and the moment the map picture
was shown. Runs alternated, warm, using `--stage setup --screenshot ... --frames 3`.
Times are in milliseconds after `loaded`. The S5 `shot` mark is not a player's number:
the capture counts its frames from the worker's picture.

#### Results

| Measure, medians                           |           Base | S1 to S5 (load 5.4 to 7.1) |           Base | S6 (load 4.9 to 5.9) |
| :----------------------------------------- | -------------: | -------------------------: | -------------: | -------------------: |
| `loaded` to the setup screen's first frame |            254 |                        418 |            361 |              **197** |
| `loaded` to the map picture shown          | before frame 1 |                  about 500 | before frame 1 |                  224 |
| `loaded` to the capture written            |            378 |                        641 |            492 |                  429 |
| `loaded` (from launch)                     |          1,516 |                      1,402 |          1,727 |                1,604 |

The two base columns come from separate sessions. Only the alternating pairs compare.
Before S6 the first frame came 164 ms after the base's; with S6 it comes 164 ms before.

A tiny-world map capture is unchanged, since there the game starts the moment the
catalog loads (3 alternating runs, load 6.5 to 7.3): `loaded` to `view` went from 2,231
ms (base) to 1,200 ms, and `refresh` from 5,054 to 4,221 ms.

Cold launches to the setup screen (`--cold`, 3 alternating runs, load 4.4 to 4.9) are
unchanged: `loaded` is 3,438 ms for both and `loaded` to capture is 391 ms against 392
ms. The trace shows why: the catalog is built by 2.2 s, but the theme is painted on the
main thread (`ui theme`: 1,925 ms for 115 textures) and finishes at 3.3 s, so the theme
is the whole critical path of a cold launch.

#### Rejected

- **Lowering the jobs' priority** instead of deferring them: the thread pool has no
  priorities, and a setup screen can stay open for minutes, so there is nothing to gain
  by starting the jobs early.

#### Verification

- The `--clean` scenario capture and the setup capture are byte-identical to the base
  build at this commit.
- `mise run check:multiplayer` reaches turn 4 in sync (hash `dea868dd50d34854`).
- The full `--screenshots` tour (`mise run shot -- --screenshots --out-dir ...`) exits 0
  and writes all nine stages, from setup through terrain and rivers.
- `mise run test` and `mise run build:game` pass.

______________________________________________________________________

### Startup Passes S1 to S6 Together

- **Date**: 2026-12-02
- **Commits**: `3373ec78`, `be6ac95b`, `af02dde9`, `b98cad6a`, `e5327b9a`, `06523254`
  (and `2ad0a4fc`, which restores tests)

#### Results

`mise run benchmark:launch -- --runs 3 --compare <base>`. Runs alternate between this
tree and a built copy of `7a7a80f2`, the commit before S1. Medians in milliseconds:

| Workload                               | Mark                              |   Base |  After |                              Change |
| :------------------------------------- | :-------------------------------- | -----: | -----: | ----------------------------------: |
| Tiny map, S1 to S5, load 18 to 26      | `loaded` to `view` (per-run gaps) |  3,058 |  1,832 |                          **-1,226** |
|                                        | `refresh`                         |  7,226 |  5,781 |                          **-1,445** |
|                                        | `shot`                            | 13,761 | 12,157 | -1,604 (llvmpipe varies by seconds) |
| Tiny map, S1 to S6, load 6.5 to 7.3    | `loaded` to `view` (per-run gaps) |  2,231 |  1,200 |                          **-1,031** |
|                                        | `refresh`                         |  5,054 |  4,221 |                            **-833** |
| Setup screen, warm, S1 to S6 (Pass S6) | `loaded` to first frame           |    361 |    197 |                            **-164** |
|                                        | `loaded`                          |  1,727 |  1,604 |                      -123 (Pass S4) |
| Setup screen, cold, S1 to S6           | `loaded`                          |  3,438 |  3,438 |          none: theme painting bound |

#### Verification

- Content and world hashes: the base commit was checked out into a temporary worktree.
  Both trees ran `mise run benchmark -- --quick` and `--world` to files, and the hash
  lines were diffed. All 18 lines match: the content hash (`50EC3A4B…AA9D21E0`), the
  `--quick` generated, session and founded hashes (`161DE2A5FFA06959`), and the six
  generated and session hash pairs of `--world`.

#### Still Slow, Ranked

1. **Rendering under Xvfb is software** (llvmpipe): 4 to 6 s after the first refresh in
   every capture. This is outside the game.
2. **Cold launch: the theme painting** (`ui theme` 1.9 s on the main thread) finishes
   about 1.1 s after the catalog. Painting the 115 textures in parallel would need
   `BrassSkin` split into a list of paint jobs and a style pass that consumes them.
   Today each style paints inline, and icons composite scrape sets. It only pays off
   once per `SkinCache.Version` and scale.
3. **Engine and .NET start to `main ready`** (0.6 to 1.3 s), then the catalog load (mod
   preparation 0.38 s, the Debug build's JIT). The client always runs the Debug
   assemblies. An optimized client build was tried but gave no clear result, because
   MSBuild does not rebuild when only that property changes; it needs a clean build to
   measure.
4. **Scatter models load on the main thread** during the first map refresh. A probe
   timed the tiny world at load 17 to 28: 11 GLB models took about 290 ms, about half of
   it `GltfDocument.AppendFromFile` and `GenerateScene` (28 to 36 ms for the first rock
   and the first tree, 13 to 14 ms for each later tree). The models a map needs are
   known only once its scatter is planned, after the world exists. Warming during world
   generation in the S3 way would mean guessing among the catalog's 90 models (about 2
   to 3 s of loading) in roughly 0.5 s. Loading the planned models on a worker would
   need the mesh cache moved to `ViewAssets` and proof that `GltfDocument` and its
   texture creation are safe off the main thread.
5. **The terrain's first build**: PrepareWater runs every field query for every vertex,
   even on chunks with no wet vertex. This is worker CPU (about 840 ms summed on a tiny
   world, inside a workers phase of about 370 ms wall), so an early-out would save
   perhaps 100 ms of wall time, and the terrain images would have to stay identical.
6. **The setup screen's controls** take about 290 to 350 ms of the main thread (Pass
   S5).

______________________________________________________________________

### Pass S7: The Skin Painted on the Thread Pool

- **Date**: 2026-12-02
- **Commits**: `5d5fb961`

On a cold launch (first run, a `SkinCache.Version` bump, a new UI scale), the theme is
the whole critical path. `ui theme` took 1.65 to 1.75 s on the main thread, and the
catalog finished on workers more than a second earlier.

#### Where the Time Went

A temporary probe in `SkinCache` timed one cold launch (load 9.5): 2,199 ms of painting
and 259 ms of PNG writing for 115 textures. By kind, the 10 scrape sets took 1,324 ms
(106 to 184 ms each), the 28 tiled plates 770 ms, the 34 icons 87 ms and the backdrop 18
ms. Every texture is painted into a byte array and becomes an `Image` only at the end,
and nothing reads Godot state, so the painting can run anywhere.

#### What Was Built

- **`SkinCache` schedules the work.**
  - `SkinCache.Texture` and `SkinCache.Textures` replace `Image` and `Images`. They
    return the `ImageTexture`s at once, still on the main thread and in the same order,
    so the scrape sets' order-based seeds and every key stay the same.
  - Inside a session, each request's loading or painting (and its PNG write) runs on the
    thread pool. `End` waits for them all and fills the textures in request order with
    `SetImage`.
  - With no session open, a request is filled before it returns, as before.
  - An explicit open flag replaces the "`_root` is not null" test, which also read as
    closed when the cache directory could not be created.
  - A paint that throws is rethrown by `End` once the other requests have finished.
- **Dependencies**: an icon that composites a scrape set (a scroll bar's arrow cells)
  reads the set's images through `SkinCache.ImageOf`. This waits on the set's job, which
  was always queued earlier, so it cannot deadlock.
- **`BrassSkin`**: the icons copy `_scale` into a local, because `Apply` resets it
  before `End` and the paint now runs after that.
- **Warm launches**: cached PNGs are decoded on the pool too.
- **AGENTS.md**: the skin cache section gives the new numbers and the rule that paint
  functions run on workers.

#### Results

Four alternating runs against the base build (`7a7a80f2`), `--stage setup`, traced.
Medians:

| Launch | Load       | Measure                                                        |     Base |       S7 |          Change |
| :----- | :--------- | :------------------------------------------------------------- | -------: | -------: | --------------: |
| Cold   | 2.5 to 3.0 | `loaded` (launch to catalog loaded, setup screen next)         | 2,998 ms | 2,416 ms | **-582 (-19%)** |
|        |            | `ui theme` (main thread)                                       | 1,696 ms | 1,000 ms |        **-41%** |
|        |            | `catalog load` (workers, now sharing the cores with the paint) |   745 ms | 1,169 ms |            +424 |
| Warm   | 4.1 to 9.7 | `ui theme` (115 PNGs loaded)                                   |    93 ms |    66 ms |            -29% |
|        |            | `loaded`                                                       | 1,576 ms | 1,545 ms |    within noise |

The cold launch is now bound by both the paint and the catalog, which share the cores.

#### Verification

- **Cache contents are byte-identical**, so `SkinCache.Version` is unchanged. One cold
  launch of each build was kept, and `diff -r` of the two `skin-cache` trees found no
  difference: the 115 x1 files from a setup capture, plus the x3 files from the widget
  gallery's `--replica` view. The x3 run is the one that would catch a scale captured
  late.
- **Captures**:
  - The gallery captures (x1 and x3 replica, cold) are byte-identical to the base.
  - The `--clean` scenario capture is byte-identical to the base, cold and warm.
  - The warm setup capture is byte-identical to the base.
  - The cold setup capture differs from the base's cold capture only in the scrape
    overlay phases, which are seeded by canvas item RIDs (the Pass 6 precedent). The
    base's own cold and warm captures already differed that way. With S7 the cold
    capture is byte-identical to the warm one.
- `mise run test` and `mise run build:game` pass.

#### Rejected

- **Splitting `BrassSkin` into a list of paint jobs and a separate style pass**: the
  style code already makes every request through `SkinCache`. Scheduling there needed no
  change to how the styles are built, only empty textures that `End` fills.

______________________________________________________________________

### Pass S8: Dry Chunks Skip the Water's Per-Vertex Queries

- **Date**: 2026-12-03
- **Commits**: `e61dfd67`

`TerrainRenderer.PrepareWater` ran five field queries for every vertex of every chunk:
sea floor, near water, cliff share, river channel and sunlight. It then dropped the
whole surface when no triangle was flooded. It now decides which vertices are flooded
first (sea floor and near water) and returns before the other three queries when no
triangle is wet. A wet chunk gets the same arrays as before, computed by the same calls.

#### Results

A temporary probe timed each `PrepareWater` call (CPU time summed over the worker
threads, in one run of each world):

| World                                  | Dry chunks | Wet chunks | Flood test (all chunks) | Rest of a wet chunk's work |                Saved |
| :------------------------------------- | ---------: | ---------: | ----------------------: | -------------------------: | -------------------: |
| Tiny (`--stage map --world tiny`)      | 114 of 117 |          3 |                  397 ms | 42 ms (42% of their total) | 100 to 240 ms of CPU |
| Standard, revealed (`--stage terrain`) |  22 of 294 |        272 |                  24.8 s |                6.0 s (24%) |   about 1.7 s of CPU |

The tiny world's saving is estimated from the share the skipped queries take in wet
chunks (24% to 42%). That is 3% to 7% of a tiny world's terrain preparation CPU and
under 1% of a revealed Standard world's (225 s summed, 23 s across the workers under
load). The flood test itself (`SeaFloorAt` and `NearWater`) costs most of the water's
preparation, so it is the place to look next.

#### Rejected

- **Loading whole scatter models on a worker** (Still Slow item 4 in the combined
  section). `ScatterRenderer` queued each planned model's full load on one serial
  worker, right after the scatter plan, and the main thread waited for them in
  `Rebuild`. Two captures, a tiny map and a revealed Standard world, hung in their first
  terrain refresh and were killed after 15 and 5 minutes. No stack could be taken. The
  likely cause is the texture readbacks in the extraction (`GetImage` in `ShareTexture`
  and `GradeFoliage`): a rendering-server call that returns a value from another thread
  waits for the main thread, which was waiting for the load. Pass S10 moves only the
  parse, which did not hang.

#### Verification

- The `--clean` captures of three scenarios (`hills-forest-roads`, `coasts-biomes`,
  `rivers-biomes`) are byte-identical to the build before this change.
- `mise run test` and `mise run build:game` pass.

______________________________________________________________________

### Pass S9: The Debug Build, the JIT and What Is Left (Measurements Only)

- **Date**: 2026-12-03
- **Commits**: none in code; this section only

These are measurements for the remaining items, with a proposal for the one that pays.

#### An Optimized Client Build

The client always runs the Debug assemblies from `.godot/mono/temp/bin/Debug`, which the
C# compiler marks to disable JIT optimization. Each variant was built with
`--no-incremental`, because MSBuild does not rebuild when only `Optimize` changes (the
reason the earlier attempt was inconclusive). A copy of each was kept, `Ariel.Core.dll`
size confirmed the variant (376,320 bytes Debug, 358,912 optimized), and 8 alternating
tiny-map captures were traced (load 14 to 31, first run of each dropped). Medians:

| Phase                                   |  Debug | `Optimize=true` |          Change |
| :-------------------------------------- | -----: | --------------: | --------------: |
| `main ready` (after process start)      | 813 ms |          877 ms |    within noise |
| `catalog load`                          | 753 ms |          711 ms |             -42 |
| `game session start` (world generation) | 632 ms |          555 ms |             -77 |
| `game view`                             | 582 ms |          548 ms |             -34 |
| First map refresh, `terrain`            | 999 ms |          681 ms | **-318 (-32%)** |
| of which `scatter rebuild`              | 281 ms |          193 ms |             -88 |

Code that runs once (the catalog, the screens) barely moves: tier-0 JIT costs about what
minimal-optimization JIT does. Code that loops does move: the terrain build is a third
faster, so a revealed Standard world (15 to 19 s of worker time) would gain the most,
and so would turn processing.

**Proposal, not implemented here.** Pass S12 later built the separate folders. No change
fit the build cleanly at the time:

- **`-p:Optimize=true` on `build:game` alone**: `mise run test` builds the same
  libraries into the same `bin/Debug` without it. MSBuild ignores the property in its
  up-to-date check, so the game would silently run whichever variant was compiled last.
- **Separate output folders for an optimized variant**: needs the obj/bin layout changed
  in `Directory.Build.props`, the Godot SDK's `IntermediateOutputPath` overridden, and
  `build/ModPayloads.targets` (which hard-codes `bin/$(Configuration)/net10.0`) taught
  the new layout.
- **`Optimize=true` for every Debug build**: the simplest option, and the tests would
  likely speed up too. The cost is that stepping through the game or the tests in a
  debugger shows optimized code.

The choice between the last two is a project decision.

#### Where the Startup Time Goes: the JIT

A temporary probe added `System.Runtime.JitInfo.GetCompilationTime(currentThread: true)`
to each trace phase (one warm run, load about 6):

| Phase                 |   Wall | JIT on that thread |
| :-------------------- | -----: | -----------------: |
| `catalog load`        | 669 ms |       241 ms (36%) |
| `setup screen`        |  85 ms |        49 ms (57%) |
| `game session start`  | 518 ms |       308 ms (60%) |
| `game view interface` | 103 ms |        68 ms (66%) |
| `game view`           | 567 ms |       132 ms (23%) |

All threads together had JIT-compiled 12,043 methods, in 1.32 s of compilation, by the
time the in-game screen was up. The setup screen now costs 85 ms, not the 290 to 350 ms
in the Still Slow list. Most of that drop is Pass S6: the earlier readings were taken
while the view-asset jobs filled every core. More than half of what remains is JIT, so
the setup-screen item is really a JIT item.

Three ways to take the JIT off the critical path were tried:

- **ReadyToRun**: `dotnet publish -r linux-x64 -p:PublishReadyToRun=true` produced
  precompiled `Ariel.*` assemblies (`Ariel.Core.dll` 966 KB), copied over a build's
  Debug folder. JIT time per phase was unchanged (for example `game session start` 270
  to 328 ms against 278 to 293 ms). A probe showed why this is likely. The game assembly
  is in Godot's `PluginLoadContext`, which is not collectible, but its
  `Assembly.Location` is empty, so it was loaded from memory, and code loaded from
  memory cannot use ReadyToRun images. Whether an exported game loads its assemblies
  from files, and so would benefit, is untested.
- **Multicore JIT** (`ProfileOptimization.StartProfile`): no profile was ever written,
  probably for the same reason.
- **Pre-JIT on two background threads** (`RuntimeHelpers.PrepareMethod` over the
  non-generic methods of the six `Ariel.*` assemblies, 18,000 methods in 0.75 to 0.99 s
  each), 3 alternating runs each, load 6 to 7:
  - `game session start` JIT dropped from 273–313 ms to 184–226 ms.
  - `game view` JIT dropped from 114–116 ms to 51–54 ms.
  - `catalog load` rose 30 to 50 ms, because the threads competed with its workers.
  - Net, about 60 to 100 ms off catalog loaded to in-game screen, for 1.7 s of
    background CPU and a reflection sweep of the whole code base. Generic instantiations
    and library code are still compiled on demand.
  - Not adopted: the saving is within the noise of an end-to-end launch at this
    machine's load.

#### Scatter Models and the Water

These are covered by Pass S8. Loading the models on a worker hung, and the water
early-out was kept.

#### A Shutdown Hang and Crash That Predate These Passes

Two captures of S7 builds hung after writing their screenshot. To check whether S7
caused this, `benchmark:launch` gained `--timeout` and the following runs were made:

- **Tiny map**: 30 alternating pairs of this tree (S8) and the build before S7, through
  the same harness that had hung (one Xvfb for all runs), load 9 to 38. None of the 60
  runs hung. One run of the pre-S7 build crashed at exit (code -11).
- **Earlier pre-S7 crash**: in an earlier set of 24 runs, one pre-S7 run crashed at exit
  (code 139). It printed `Leaked unsafe reference` errors for scatter
  `StandardMaterial3D` and `ArrayMesh` objects and leaked rendering-device RIDs, which
  normal runs do not.
- **Revealed Standard world** (`--stage terrain`): the hang reproduces every time, in
  every build. It happened once each in the S8 tree, the build before S7 and the base
  commit `7a7a80f2` from before S1. Each wrote its screenshot and then did not exit
  within 7 to 10 minutes.

So the exit hang and the exit crash both predate these passes. Installing a .NET stack
tool was not permitted here and `ptrace` is restricted, so no stack was taken. Pass S11
later took the stacks, found the hang's cause, an engine race on queued pipeline
compilations, and fixed it.

#### Still Slow, Ranked

1. **Rendering under Xvfb is software** (llvmpipe), outside the game.
2. **The exit hang after a revealed Standard world** (see above): it reproduces in every
   build and blocks any unattended run that does not kill the client. Fixed in Pass S11.
3. **The Debug build's unoptimized JIT**: about a third of the terrain build and about
   12% of world generation. See the proposal above. Fixed in Pass S12.
4. **The JIT on the critical path**: about 60% of world generation and the interface,
   and a third of the catalog load. ReadyToRun cannot help while the game assembly is
   loaded from memory.
5. **The flood test of the water** (`SeaFloorAt`, `NearWater`): about three quarters of
   the water's preparation CPU (Pass S8).
6. **Engine and .NET start**, 0.65 to 0.9 s to `main ready`, outside the game code.

______________________________________________________________________

### Pass S10: Scatter Models Parsed While the Terrain Prepares

- **Date**: 2026-12-03
- **Commits**: `c3d7cd91`

The first map refresh loaded every planned scatter model on the main thread inside
`ScatterRenderer.Rebuild`. Earlier probes put about half of each load in
`GltfDocument.AppendFromFile` and `GenerateScene`. Moving the whole load to a worker
hung (Pass S8), so only that half moves now.

#### What Was Built

- **`ScatterRenderer.Prefetch`**: `TerrainRenderer` calls it right after the scatter
  plan. It queues each planned model's parse (read the document, generate its scene
  outside the tree) on one serial worker, in the order `Rebuild` will ask for the
  models. The parse then overlaps the terrain's preparation, during which the main
  thread is blocked anyway.
- **`Load`** takes a queued scene, waiting for it if needed. The extraction (surface
  tools, materials, texture sharing and the foliage grade, which read textures back from
  the rendering server) and `DarkenBase` stay on the main thread.
- A model nobody queued is parsed on the main thread, as before. The mesh converter
  extension is registered from the main thread before the first parse.

#### Results

12 alternating tiny-map captures against the build before this change
(`benchmark:launch --timeout 120`). The load was not recorded for these pairs; it was 29
shortly after. Medians:

| Measure                                        |   Before |    S10 |   Change |
| :--------------------------------------------- | -------: | -----: | -------: |
| `scatter rebuild` (main thread, first refresh) |   291 ms | 132 ms | **-55%** |
| First map refresh, `terrain`                   |   916 ms | 668 ms | **-27%** |
| `view` to `refresh` (median of per-run gaps)   | 1,142 ms | 889 ms |     -253 |

An earlier set of 4 pairs at load 5 gave `scatter rebuild` 190 to 108 ms and `view` to
`refresh` 847 to 805 ms. The saving grows with load because the parse then has more of
the preparation's wait to hide in.

#### Verification

- **No hangs**: none of the 16 tiny-map runs of this build hung or failed. A revealed
  Standard world (`--stage terrain`) wrote its capture, then showed the exit hang that
  every build has (Pass S9).
- **Captures**: the `--clean` captures of `hills-forest-roads` and `rivers-biomes` are
  byte-identical to the build before. The `terrain-features` capture differed in 279
  pixels by at most 3 levels, the same as two runs of the unchanged build differ from
  each other (it animates).
- The full `--screenshots` tour exits 0 with all nine stages, and
  `mise run check:multiplayer` reaches turn 4 in sync.
- `mise run test` and `mise run build:game` pass.

______________________________________________________________________

### Pass S11: The Exit Hang Was an Engine Race on Queued Pipeline Compilations

- **Date**: 2026-12-03
- **Commits**: `2d31c0a4`

Pass S9 found that a revealed Standard world (`--stage terrain`) hung after writing its
capture, in every build back to the base. This pass finds the cause, fixes it and adds a
check.

#### Where Shutdown Waited

- `dotnet-stack` showed no managed frame on the main thread, so the wait was in the
  engine.
- `gdb` (as the client's parent, interrupted 20 s after the capture) put the main thread
  in a condition wait called from `main()`. The binary is stripped, so the frame was
  found from its disassembly: it lies between the movie-writer messages and
  `Unregister Types` in `Main::cleanup`. The inlined code is
  `WorkerThreadPool::exit_languages_threads`, waiting in its first loop for every worker
  to report idle.
- The pool's fields, read in the hung process: 12 threads, run level 1 (pre-exit), **3
  idle**, and both task queues empty. All 12 workers sat in their idle wait in
  `_thread_function`.

#### The Race

`_handle_runlevel` counts a worker as idle only when the normal and the low-priority
task queues are both empty. A worker woken by the exit request while low-priority tasks
still wait goes back to sleep without counting. As those tasks drain, only the workers
that run them pass the check again, at most `max_low_priority_threads` of them (3 of 12
here). Nothing wakes the other nine, so the count stops at 3 and `Main::cleanup` waits
forever. The engine's 4.7.2 tag and its master branch have the same code.

The renderer queues a low-priority task for every specialized pipeline it compiles in
the background (`PipelineHashMapRD::compile_pipeline` with `p_high_priority` false for
non-ubershader keys). A breakpoint just before the exit request, in the build without
the fix, found 5 tasks named `PipelineCompilation` in the low-priority queue. A task
waits there only while the 3 allowed to run at once are running. A capture of a large
scene taken 3 frames after it first draws quits while these still wait, most of all on
llvmpipe. The `--screenshots` tour likely exited because it renders long enough for them
to finish. A player who closes the game right after a large map first appears could hit
the same hang.

#### What Was Built

- **`WorkerPoolDrain.Wait`** posts an empty low-priority task to the pool and waits for
  it. Low-priority tasks start in order: one waits in the queue only while the maximum
  number of them runs, and each that finishes starts the next. So once the marker has
  run, the low-priority queue is empty.
- **`Main._ExitTree`** (and `UiGallery._ExitTree`) call it. The scene tree has left by
  then, so no frame is drawn to queue more compilations, and every worker can count
  itself idle.
- **`mise run check:exit`** captures the revealed terrain stage on a cold start through
  `tools/launch-time.py` and fails unless the client exits within 180 s.

#### Measurements

| Build             | Runs (cold, `check:exit`) |                           Capture to exit |
| :---------------- | ------------------------: | ----------------------------------------: |
| Without the drain |                         1 | killed at 180 s (140 s after the capture) |
| With the drain    |                         4 |                  2.4 to 5.3 s, all exit 0 |

Machine load was 11 to 24 during these runs. The drain waits for compilations that are
already queued, a few seconds on llvmpipe and less on a GPU.

#### Verification

- **Negative control**: with the `Wait` call commented out, `check:exit` timed out and
  failed. With it, all 4 runs passed.
- **Captures**: the `--clean` captures of `hills-forest-roads`, `rivers-biomes` and
  `coasts-biomes` are byte-identical to the build before. The `--stage terrain` capture
  is not deterministic in any build: two runs of one build differ in 11 to 16% of
  pixels, so it cannot be compared byte for byte.
- The UI gallery capture exits 0.
- `mise run test` and `mise run build:game` pass.
- **Not addressed**: the rare crash at exit (code -11 or 139, with
  `Leaked unsafe reference` errors) from Pass S9 was not reproduced and is a separate
  problem. Pass S13 later found its likely cause and fixed that.

______________________________________________________________________

### Pass S12: The Client Runs an Optimized Build in Folders of Its Own

- **Date**: 2026-12-03
- **Commits**: `94b34a35`

Pass S9 measured the client's Debug build against an optimized one and left the choice
of build layout open. The project chose separate output folders for an optimized
variant, and this pass builds them.

#### What Was Built

- **`ArielOptimized=true`** (`Directory.Build.props`): `mise run build:game` passes it,
  and it reaches every project the game references, mods included. It sets `Optimize`
  together with `OutputPath` and `IntermediateOutputPath` under `Debug-optimized`, so
  the flag and the folder cannot disagree. Without the property every path stays the
  default, so the tests, tools, coverage and mutation runs do not move.
- **The Godot project moves only its intermediates**, to
  `.godot/mono/temp/obj/Debug-optimized`. The editor build of the engine loads
  assemblies from `.godot/mono/temp/bin/Debug` and nowhere else
  (`_get_expected_build_config` in `godotsharp_dirs.cpp`). The configuration stays
  `Debug` because the Godot SDK adds `TOOLS` and the editor assembly only for `Debug`.
- **`build/ModPayloads.targets`** stages each mod from the folder its build used
  (`ArielBuildFolder`) instead of a hard-coded `bin/$(Configuration)/net10.0`.
- **Tasks**: every game task (`start:game`, `shot`, `benchmark:launch`, `check:exit`,
  `check:multiplayer`, the gallery) depends on `build:game`, so it runs the optimized
  client. New `build:game:debug` and `start:game:debug` build and run the plain Debug
  client for a debugger.

**The two client variants share one folder.** The engine's single load folder holds
whichever variant was built last. Each task rebuilds its own variant into it, and a raw
`godot-mono --path src/Ariel.Godot` runs whichever is there.

#### Measurements

8 alternating warm pairs, tiny map (`benchmark:launch --compare` against a copy of the
plain Debug build), load 5 to 7. Medians:

| Measure                                      |    Debug | Optimized |         Change |
| :------------------------------------------- | -------: | --------: | -------------: |
| First map refresh, `terrain`                 |   628 ms |    546 ms | **-82 (-13%)** |
| of which `scatter rebuild`                   |   127 ms |     87 ms |            -40 |
| Terrain preparation, CPU summed over workers | 2,178 ms |  1,917 ms |           -12% |
| `game session start` (world generation)      |   845 ms |    808 ms |            -37 |
| `catalog load`                               |   665 ms |    644 ms |            -21 |
| Launch to first map refresh                  | 3,378 ms |  3,210 ms |     -168 (-5%) |

The saving is smaller than Pass S9's -32% on the terrain refresh. That measurement
predates Pass S10, which took the model parse out of `scatter rebuild`, and ran at load
14 to 31, where CPU-bound phases likely gain more. Code that runs once (the catalog, the
screens) moves little, as Pass S9 found; looping code (terrain preparation, turn
processing) gains most.

#### Verification

- **No stale variant**: `mise run test`, `build:game`, `test`, `build:game:debug`,
  `build:game`, `build:game:debug` and `build:game` were run in turn. After each, all 47
  Ariel assemblies in the load folder (the game, its libraries, every mod and optional
  mod) were hashed against the expected variant's compiler output: no difference at any
  step. A switch back recompiled nothing. After a source file of `Ariel.Core` was
  touched, `test` recompiled only the Debug `Ariel.Core`, and the next `build:game`
  recompiled only the optimized one.
- **Same output from both variants**: the `--clean` captures of `hills-forest-roads`,
  `rivers-biomes` and `coasts-biomes`, a cold setup capture and a cold gallery capture
  are byte-identical between the Debug and the optimized client. The 115 skin-cache
  textures painted cold are identical too, so `SkinCache.Version` is unchanged.
- **The tour cannot be compared byte for byte**: two runs of the optimized client
  already differ in eight of the nine `--screenshots` stages (the in-game views
  animate), by about as much as the optimized client differs from Debug. Only `setup` is
  identical in all three runs.
- **Exit paths** (these runs also cover Pass S11's drain): the `--screenshots` tour
  exits 0 with all nine stages, `mise run check:multiplayer` reaches turn 4 in sync,
  `mise run check:exit` passes, and a `--headless --quit-after 200` run exits 0.
- **Same game state**: `mise run check:multiplayer` (world generation and 4 turns on
  both peers, optimized) ends on hash `dea868dd50d34854`, the same as a Debug run of the
  same check during the earlier passes.
- `mise run build:game` passes. `mise run test` failed in 2 of its last 4 full runs, on
  one networking timing test,
  `TcpTransportTests.A_busy_game_thread_does_not_stall_the_links_it_opened` (a timeout
  over loopback, machine load about 20). It passed in the other 2 runs and in 3 runs of
  its class alone. These passes changed no test, `Ariel.Net` or `Ariel.Core` code.

______________________________________________________________________

### Pass S13: The Crash at Exit, Most Likely a Late .NET Finalizer

- **Date**: 2026-12-03
- **Commits**: `9ccde5d6`, `85afc8e3`, `d446f0f4`

Pass S9 saw two exits in about 84 crash (code -11 and 139) after
`Leaked unsafe reference` errors for scatter materials and meshes. Pass S11 left it
open.

#### Cause

The natural crash did not reproduce here (none in 86 tiny-map exits of the build before
this change, at load 11 to 109), so the cause below was shown on a probe that forces it.
It is linked to Pass S9's crashes by the same error, the same exit codes and the same
kinds of object.

- Each C# wrapper of a reference-counted engine object (material, mesh, image) holds one
  reference to it until the wrapper is disposed. A wrapper the game drops is released by
  its finalizer, on the .NET finalizer thread, some time after a garbage collection
  finds it unreachable. `ScatterRenderer.Extract`, for example, drops the wrappers of
  every parsed model's source mesh and materials.
- At shutdown the engine disposes the wrappers it still tracks
  (`DisposablesTracker.OnGodotShuttingDown`), through weak references that a collection
  clears. A wrapper already found unreachable but not yet finalized is skipped. The
  engine then prints `Leaked unsafe reference` for its object, and the finalizer runs
  later, while or after the engine tears down.
- gdb on a crashing probe run put the fault on the `.NET Finalizer` thread, locking a
  mutex at address `0x1a8`: a lock inside an object that is already gone, most likely
  the C# glue's unsafe-reference bookkeeping (judged from nearby strings in the stripped
  binary). An abort follows from the engine's own crash handler; why some runs end with
  -6 and others with -11 was not established.

The crash needs a collection shortly before exit and a finalizer thread that lags, which
load makes likelier. That fits its rarity.

#### Reproduction

A temporary probe made the lag certain: at exit it collected and queued a finalizer that
slept a random 50 to 600 ms, holding the other finalizers behind it. Of 24 tiny-map
runs, **8 crashed** (6 with -6, 2 with -11) and 12 printed `Leaked unsafe reference`:
for `Image` objects in all 12, and for the source meshes of scatter models (`Rock_1`,
`PineTree_4`, ...) in one, the same kind of object as in Pass S9.

#### What Was Built

- **`WrapperRelease.Run`**, called from `NOTIFICATION_PREDELETE` of `Main` (and of
  `UiGallery`), when the scene tree is deleted at exit. It frees the owner's children,
  the whole game, then collects and waits for the pending finalizers, twice. Every
  wrapper the game dropped is then released while the engine is whole. What stays
  reachable the engine disposes itself, as before.
- **Worker jobs at exit.** Of the client's background tasks, only two touch engine
  objects. The view assets' terrain layers decode and resize engine images on workers,
  and are only collected when the first game view is built, so a quit while the first
  world generates could leave them running into shutdown: `Main` now waits for them and
  releases the images (`ViewAssets.Dispose`) before `WrapperRelease.Run`. This comes
  from reading the code; no run caught the job still going at quit. The scatter model
  parses (`ScatterRenderer.Prefetch`) need nothing: the same terrain refresh that starts
  them rebuilds every dirty chunk and so consumes and frees every one before it returns,
  unless it throws. The skin cache's jobs are joined when its session ends, and the rest
  (game start, catalog load, map preview, cloud noise, joining a game) run engine-free
  code of `Ariel.Client.Core` and `Ariel.Net`.
- The screenshot `Image` is disposed after it is saved (`Main`, `UiGallery`).
- **`check:exit`** also runs 10 warm tiny-map captures, and both parts fail a run that
  prints `Leaked unsafe reference` (new `--fail-on` switch of `tools/launch-time.py`),
  not only one that exits nonzero or late. The warning sign shows far more often than
  the crash. The untimed warm-up launch now fails the task too, since it is the warm
  part's one exit that paints the skin.

#### Results

| Build                                                        | Runs | Crashed | `Leaked unsafe reference` |
| :----------------------------------------------------------- | ---: | ------: | ------------------------: |
| Before, probe on                                             |   24 |       8 |                        12 |
| After, probe on                                              |   24 |       0 |                         0 |
| Before, tiny-map captures (load 11 to 109)                   |   86 |       0 |                         0 |
| After (`9ccde5d6`), tiny-map captures (load 42 to 53)        |   61 |       0 |                         0 |
| After (final), setup captures                                |   10 |       0 |                         0 |
| After (final), `--headless --quit-after 200`                 |   10 |       0 |                         0 |
| After (final), map stage quit 40 to 440 frames in            |   10 |       0 |                         0 |
| After (final), `check:exit` (cold terrain, warm-up, 10 tiny) |   12 |       0 |                         0 |

With the fix, every probe finalizer finished before the engine shut down, and no run
hung in the wait for finalizers. Without the probe the crash is too rare to measure
here, so the natural rows show only that the fix does no harm; the probe rows carry the
evidence.

#### Verification

- **Captures**: the `--clean` captures of `hills-forest-roads`, `rivers-biomes` and
  `coasts-biomes`, a cold setup capture and a gallery capture are byte-identical to the
  build before.
- **Exit paths**, each run once on the final build: the `--screenshots` tour exits 0
  with all nine stages and no `Leaked unsafe reference`, and
  `mise run check:multiplayer` reaches turn 4 in sync (hash `dea868dd50d34854`, as
  before). The cold terrain capture runs once per `check:exit`.
- `mise run build:game` and `mise run check:exit` pass. `mise run test` passes; one run
  at load 50 failed
  `TcpTransportTests.A_busy_game_thread_does_not_stall_the_links_it_opened`, a timing
  test of networking code this pass does not touch, which passed on the rerun.

______________________________________________________________________

### Pass S14: Worked Tiles Keep Their Layouts Between Map Refreshes

- **Date**: 2026-12-22
- **Base**: `f06027fb`

`MapRenderer.BuildLand` runs on every world revision and planned the buildings, crop
rows and fields of every farm, plantation, winery and orchard again each time, though
almost none had changed.

#### What Was Built

1. **`WorkedGround`** (`src/Ariel.Client.Core/Terrain/WorkedGround.cs`, engine-free)
   keeps every layout from one refresh to the next. A refresh compares by value what
   each tile's layout was planned from with what is there now, and plans only where they
   differ. There is no hash and nothing to invalidate by hand. It works in three stages
   (buildings, then crops and patchwork, then roadside fields); a stage that comes to
   the same result leaves the tiles beside it alone.
2. **`WorkedTile`** holds everything a layout depends on (its site, the routes,
   buildings and fields on and round the tile) and the planning, moved there from
   `MapRenderer.Fields.cs`. The planning can read only those members and the height
   field, so an input left out of the comparison has nowhere to hide. Fog, disrepair and
   scale are not in `WorkedSite`.
3. **`TerrainField.SameGround` and `SameGroundAt`** compare two height fields: the whole
   map's tile data at once, and, when that differs, the tiles, cliff heights and river
   pieces about one tile. The last two can change with an edit far away. Only tiles by
   water, a river or unknown ground ask.

#### Results

Tiny wrapping world with 163 worked tiles, 43 of them on roads or railroads, some by a
river or the sea, across the wrap seam (1,948 crop cells, 329 fields). Optimized client
under Xvfb, a temporary probe around the two calls in `BuildLand`, a new height field
before every refresh of the new build. Medians of the later 30 of 60 refreshes, ranges
over three to five runs (two for planning everything), load average 5 to 25.

| Refresh                           |                          Before |                     After |
| :-------------------------------- | ------------------------------: | ------------------------: |
| Nothing changed                   |           128–133 ms, 4,024 KiB | 0.14–0.20 ms, under 1 KiB |
| A tile far off revealed or hidden | not measured (plans everything) |       0.49–0.63 ms, 5 KiB |
| One tile's improvement changed    |           131–133 ms, 4,034 KiB |           2.2 ms, 150 KiB |
| Everything planned, code warm     |           128–133 ms, 4,024 KiB |     129–130 ms, 3,720 KiB |
| First build (one sample a run)    |           329–424 ms, 4,239 KiB |     335–609 ms, 3,926 KiB |

The first build plans everything as before; its spread is the machine's load and the
JIT.

`ImprovementRenderer.Rebuild`, which seats every plant and builds the decals and
shadows, takes **250 to 270 ms** a refresh on the same scene when the machine is quiet
(340 to 570 ms on the first build): twice what the planning took, and now nearly all of
the two. This pass leaves it as it is.

#### Verification

- A hash over every site's crop, cells, fields and yard was the same in both builds
  after all refreshes, before and after the edit of one tile.
- Nine captures of the scene, before and after: two are identical in every pixel, and in
  the others pixels differ only in the areas that also differ between two captures of
  the old build, where the water moves.
- `WorkedGroundTests`: nothing planned when nothing changed; exactly the touched tiles
  planned for each of 25 edits, neighbours and the wrap seam included; kept layouts
  equal to fresh ones after every step of three random edit sequences; heights and river
  answers equal wherever `SameGroundAt` says so. Ignoring the river pieces or the cliff
  heights fails a test each.
- `mise run test` (2,556 tests) passes.

#### Still Slow

`ImprovementRenderer.Rebuild`. It draws all sites in shared batches, so keeping its work
needs batches split by area, or kept transforms per site.

______________________________________________________________________

### Pass 31: Incremental Sight

- **Date**: 2026-12-02
- **Commits**: `c46ae0d7` (`StateWatch`), `ed5af5c0` (kept sight), `8c030fa9` (kept
  contact scan), `2be97b94` (mod versions, `ai:play --force`), `827980ac` (Verify test),
  `4adaf7a2` (design notes), then this documentation

This pass takes item 1 of the Pass 30 "Still Slow" list: every move recomputed every
team's sight from scratch and scanned the whole map for contacts. Both are now kept per
simulation and brought up to date from what changed. A move costs two observers' sight
tests instead of every unit's and city's. Plot memories are captured again only after a
write they record, and the contact scan visits only the tiles where something arrived.
Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `7a7a80f2` (main); final `827980ac`. Each `Ariel.SyncCheck` build was
  copied aside and run through `mise run ai:play -- --bin DIR`, with
  `DOTNET_TC_CallCountingDelayMs=0` for timing.

- **Saves**: s450, seed 3 with 4 players for 450 turns on main (final turn 451, hash
  `4a1480b28e86f45a` when written). The final tree bumps World and Relations, so it
  loads the save with the new `ai:play --load SAVE --force` instead of a re-headed copy.

- **Games**: new8 (seed 5, 8 players, 150 turns), the medieval game (seed 7, 6 players,
  medieval start, 150 turns) and seed 1 with `--waves max` (6 players, 100 turns).

- **Reference hashes**, base and final alike:

  | Run                                                          | Hash                                    |
  | :----------------------------------------------------------- | :-------------------------------------- |
  | new8                                                         | `fcacd17546e183f6`                      |
  | s450 + 4 / + 8                                               | `539d3b0ab3da63b6` / `eb87e3047d0640fe` |
  | s450 + 8, `--waves max`, and with `DOTNET_PROCESSOR_COUNT=1` | `eb87e3047d0640fe`                      |
  | s450 + 2, `--waves max`                                      | `6bca2aceb8dfd73d`                      |
  | Medieval game                                                | `3f9fd3d23e112b75`                      |
  | Seed 1, `--waves max`                                        | `e0dc247fe43b2334`                      |
  | new8 for 60 turns                                            | `5213f937f6038ed6`                      |

  The hashes of earlier passes come from older content and no longer reproduce on main,
  on either tree.

- **Probes** (temporary, never committed): profiler scopes around the phases of
  `VisibilityService.Recompute`, and a count of the recomputes whose plot memories could
  have been left alone, with the window or domain that prevented it.

#### Where the Time Went

new8 on the base tree, probed, 4,165 recomputes, 3,386 ms summed:

| Phase                                                             |        ms | MiB | Share |
| :---------------------------------------------------------------- | --------: | --: | ----: |
| Capturing every visible plot's memory again (the "clearing" pass) |     1,297 | 119 |   38% |
| Sight tests from every unit                                       |     1,259 | 147 |   37% |
| Sight tests from every city                                       |       733 |  47 |   22% |
| Call-local level arrays and the rest                              | about 100 | 245 |    3% |

Almost every recompute follows one unit's move: one observer left a tile and one reached
another, yet every observer in the game was tested again and every memory recaptured.
The memories recorded the same state in most calls. Of the 4,165 recomputes, 2,188 (53%)
followed only writes that memories do not record. The rest followed undeclared or
widened windows:

| Window open or stamped since the last recompute                                    | Recomputes |
| :--------------------------------------------------------------------------------- | ---------: |
| `barbarians:behavior` (undeclared; each barbarian move recomputes)                 |        545 |
| `world:improvements` (widens when a plot changes)                                  |        290 |
| The remainder stamped (kernel entry, rollover, earlier wide windows)               |        240 |
| `world:workers` (widens when a build completes)                                    |        228 |
| `cities:completion`                                                                |        161 |
| `world:visibility`, `kernel:rollover`                                              |   150 each |
| `barbarians:spawns`, ranged strikes, moves that fought or met, founding, breakaway |        213 |

`relations:discover_contacts` was 1,135 ms over 3,786 scans (186 MiB). Each scan built
plot-sized arrays and visited every owned or occupied tile, since in these games some
pair of teams can almost always still meet.

#### What Was Built

1. **`StateWatch`** (`c46ae0d7`): the kernel's write stamps, which are internal to Core,
   exposed for one reader declaration, as `KeptQuery` exposes them per answer. `Mark`
   takes the stamp inside kernel work. `Unchanged` says whether nothing the reader reads
   was written since, and no open window is writing it. `TeamMask` also gains
   `BlockCount` and `Block`, so a plot's teams can be compared with a record without
   enumerating them.
2. **Kept sight** (`ed5af5c0`):
   - `SightLedger`, one per simulation, keeps the distinct observers (team, tile,
     radius, air or ground) among units, cities and reconnaissance, the plots each sees,
     and for every team and plot how many observers see it (`ushort` per team, reused).
   - A recompute lists the observers in the state, which costs no sight test. It
     withdraws those that are gone and tests sight only from new ones. It also retests
     those within one step past their radius of a plot whose terrain, relief or feature
     changed, and those whose team's water sight changed. Only plots whose count crossed
     zero for some team are updated. A move is two observers, and a stack moving off a
     tile leaves its observer standing while one unit remains.
   - **The ledger trusts nothing it did not see.** Before use it compares every plot's
     visible teams, and the team ids, with what it last left. On any difference it
     starts over from the state: a host's edit, a load, a fork, a new team. A plot some
     team sees but has not revealed (only a host edit leaves one) is touched, so it is
     revealed again as a recompute from scratch would. Observers are listed afresh each
     time, so units created, killed, captured, promoted, upgraded or embarked, cities
     founded, captured or lost, and reconnaissance cleared need no notice. Team sharing
     needs none either: a unit's team is read through its owner each time, and no rule
     but sight writes `Visible`, so open borders and espionage are not sight inputs.
   - **Memories.** The memories of plots a team saw before are captured again only when
     a `StateWatch` over what they record says something may have been written since the
     last recompute. They record plots, cities and their owners' eras, and teams'
     technologies. The reader declares unread units, sight, reveals, worker orders, the
     city tallies except growth, and the treasury.
   - `SightLevels` keeps each plot's see-from and see-through level until the plot
     changes. Water sight is read from the content's water-sight technologies.
   - **Verification**: under `VerifyWrites`, every recompute is compared with sight
     computed from the state itself, and every memory left alone with a fresh capture. A
     stale memory throws and names the plot.
3. **Kept contact scan** (`8c030fa9`): a full scan meets every unmet pair that shares a
   tile. So while every pair unmet now was unmet at the last scan, a contact can only
   arise on a tile where a unit arrived (new, moved or changed team), next to which one
   arrived or a plot's owner team changed, or which a team newly sees. `ContactScan`
   records owner teams, plot sight and unit tiles in one pass and visits only those
   tiles, ascending, with the same test. It visits every tile when it has nothing to
   compare with, when the plots or team ids change, or when a pair becomes newly unmet
   (a team appears, begins to negotiate or loses a relation). Under `VerifyWrites` a
   full dry scan follows and throws on any pair it passed over.
4. **Tools** (`2be97b94`): World 1.24.0 to 1.25.0 and Relations 1.5.0 to 1.6.0.
   `ai:play --load SAVE --force` loads a save written under other mod versions, which
   replaces the re-heading script of earlier passes.

#### Results

Four runs per tree, alternating base, final, final, base twice. Machine load from other
agents ran at 17 to 43 throughout, so wall times varied by a factor of two between runs
of one tree. Each entry's share of its own run's wall time, and allocation, did not, and
those are the figures to trust.

new8, whole game:

| Subject                                     |                        Base |                       Final |    Change |
| :------------------------------------------ | --------------------------: | --------------------------: | --------: |
| `world:sight_recompute` share of wall       |               11.1 to 11.7% |                 3.4 to 4.0% |  **-68%** |
| `world:sight_recompute` allocation          |                     558 MiB |                      16 MiB |  **-97%** |
| `MoveUnitPathCommand` share of wall         |                 9.5 to 9.9% |                 2.3 to 2.5% |  **-75%** |
| `MoveUnitPathCommand` allocation            |                     462 MiB |                      47 MiB |      -90% |
| `ai:military` share of wall                 |               11.2 to 11.6% |                 7.0 to 7.6% |  **-36%** |
| `ai:military` allocation                    |                     653 MiB |                     384 MiB |      -41% |
| `relations:discover_contacts` share of wall |                 3.4 to 3.8% |                 0.9 to 1.0% |  **-74%** |
| `relations:discover_contacts` allocation    |                     186 MiB |                      23 MiB |      -88% |
| Managed bytes                               |            6.87 to 6.91 GiB |            6.16 to 6.21 GiB |  **-10%** |
| Wall (loaded, for scale)                    | 24.0 / 40.8 / 44.6 / 29.8 s | 43.1 / 15.1 / 33.0 / 23.2 s |           |
| Calls (recomputes / scans)                  |               4,165 / 3,786 |               4,165 / 3,786 | unchanged |

The same runs in milliseconds: sight 2,727 to 5,169 against 508 to 1,728, and contacts
866 to 1,651 against 138 to 417. The shares say the sight recompute and the contact scan
together fell from about 15% of a run to under 5%.

For wall time, base and final then ran side by side, three rounds each, so that both saw
the same load (17 to 23, with a verification run beside them). Process wall time,
startup included:

| Game     |                 Base |                Final |         Change |
| :------- | -------------------: | -------------------: | -------------: |
| new8     | 31.6 / 27.3 / 32.2 s | 28.5 / 24.7 / 30.0 s | **-7 to -10%** |
| s450 + 8 | 12.9 / 10.5 / 11.6 s | 12.4 / 10.2 / 11.0 s |      -3 to -5% |

s450 + 8, per turn over the last 6 turns:

| Subject                               |                               Base |                            Final |          Change |
| :------------------------------------ | ---------------------------------: | -------------------------------: | --------------: |
| `world:sight_recompute`               |   99 / 104 / 170 / 153 ms, 7.6 MiB |    20 / 39 / 37 / 24 ms, 0.3 MiB | **-75 to -80%** |
| `world:sight_recompute` share of wall |                       8.0 to 10.8% |                      2.7 to 3.1% |            -70% |
| `MoveUnitPathCommand`                 |   86 / 127 / 165 / 203 ms, 8.8 MiB |    16 / 30 / 37 / 21 ms, 0.9 MiB |      about -80% |
| `ai:military`                         | 148 / 174 / 281 / 268 ms, 28.6 MiB | 64 / 110 / 122 / 67 ms, 21.5 MiB |      about -55% |
| `relations:discover_contacts`         |      44 / 55 / 83 / 95 ms, 4.6 MiB |      7 / 15 / 14 / 8 ms, 0.4 MiB |      about -85% |
| Allocation per turn                   |                            341 MiB |                          330 MiB |             -3% |
| Wall per turn (loaded)                |     1,050 / 956 / 2,114 / 1,831 ms |     726 / 1,295 / 1,386 / 750 ms |                 |

#### Rejected and Not Built

- **Gating the whole recompute on write stamps**: only incremental when nothing sight
  reads was written since. It would fall back to a full recompute on the 47% of calls
  that follow a wide window (barbarian moves, completions, workers). The ledger checks
  terrain and its own record itself, so its observer and sight-test savings hold on
  every call, inside kernel work or out. Only the memories depend on declarations.
- **Hooking the writers** (`UnitMoved`, terrain events) to learn what changed: a handled
  event widens every move window to everything and would undo Pass 20. Listing the
  observers each time costs no sight test.
- **Copying the ledger into AI forks**: a fork's first recompute starts over, and a
  start tests every observer's whole disk, where the old recompute skipped plots the
  team already saw. Forks run only with `--waves`. Measured on s450 + 8 with
  `--waves max` (836 recomputes, 806 scans, summed over threads, at loads of 22 to 27),
  sight still fell from 2,805 / 6,378 ms to 930 / 1,472 ms, and its allocation from 154
  to 35 MiB. Contacts fell from 1,170 / 2,100 to 290 / 466 ms. Copying would save part
  of the rest.
- **Keying the stamp check on the barbarian system**: `barbarians:behavior` is
  undeclared, so the 545 recomputes inside it capture memories again. Declaring it is
  Pass 27 work (it writes units, plots and cities), not sight's.
- **A test for a pair that becomes newly unmet**: the contact scan's fallback to a full
  scan when a team begins to negotiate or loses a relation rests on inspection and on
  the dry full scan under verification; no test reaches it.
- **Scanning contacts only from newly visible plots**: wrong. A unit that steps next to
  another team's unit, or onto a tile that team already sees, also makes contact.

#### Verification

All on the final code:

- Every reference hash above matches the base tree, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on s450 + 8.
- `--verify-modifier-cache` passes on s450 + 4, s450 + 2 with `--waves max`, and over
  new8's first 60 turns (16 minutes, hash `5213f937f6038ed6` as on an unverified base
  run), when most contacts are made. These runs recheck every kept recompute, every
  memory left alone and every kept contact scan. `--verify-read-epochs` passes on s450 +
  4\.
- New tests:
  - `IncrementalSightTests` compares kept sight with a loaded copy whose sight starts
    over, after each of: moves, a stack splitting, a promotion, an aircraft, a death, a
    removal, a feature, a peak, a raised hill, water sight gained and lost, a city
    founded, captured and lost, reconnaissance, and host edits of sight and reveals.
  - Inside kernel work, a declared growth write makes the next move capture the city's
    memory again, and a memory made stale under a sight declaration throws at the next
    move.
  - A Verify-category test plays eight AI turns with `VerifyWrites` against an
    unverified game.
  - `ContactScanTests`: a unit arriving, a border growing and reconnaissance each meet
    as a full scan does.
- `mise run test`, `mise run test:verify`, `mise run test:e2e`, `mise run check:sync`
  and `mise run build:game` pass.

#### Still Slow, Ranked

A probed final run of new8 (load about 20) split the 868 ms of `world:sight_recompute`
as follows. The ledger started over 4 times in 4,165 recomputes.

| Phase                                             |  ms | Share |
| :------------------------------------------------ | --: | ----: |
| Capturing memories again after wide windows       | 444 |   51% |
| The ledger's check of every plot (`Begin`)        | 251 |   29% |
| Listing observers and testing new ones (`Update`) | 144 |   17% |
| Applying the plots that changed                   |  17 |    2% |

1. **Memories captured inside undeclared and widened windows**: 47% of recomputes in
   new8 still capture every visible plot's memory again, and that is half of what sight
   now costs. Most run inside `barbarians:behavior`, which declares nothing, and in the
   worker and improvement steps when a plot changes. Declaring barbarian behaviour, or
   capturing again only the plots a wide window changed, would remove most of it.
2. **The ledger's own check**: about 60 µs a recompute, comparing every plot's sight,
   reveals and terrain with its record. It grows with the map, so on a larger map it
   would lead. Inside kernel work no rule but sight writes sight, so write stamps could
   skip the check between plain moves.
3. **`ai:military`** is now about 7% of new8's wall time, led by attack planning, path
   searches and campaign review (Pass 30 items 2 to 4).
4. **`kernel:state_hash`**, the harness's per-turn hash, was 15% of the base profile of
   new8. Lockstep peers pay it too.

______________________________________________________________________

### Pass 32: Once-a-Turn Map Systems

- **Date**: 2026-12-02
- **Commits**: `2ff36197` (feature growth), `566d8f15` (barbarian spawn plots),
  `89eccae4` (mod versions), then the documentation

This pass takes the global turn systems that run once a turn on the turn thread, where
every millisecond is the player's wait: `world:improvements`, `barbarians:behavior`,
`barbarians:spawns`, `global_warming:warming`, `world:visibility` and `victory:check`.
Two of them did avoidable work on every plot: feature growth weighed every growing
feature on every bare plot, and barbarian spawning asked LINQ about each plot's
watchers, units and nearby nations. Both now ask only what can change the answer. The
rest of these systems' cost is elsewhere: sight and contacts after each move or feature
change, failed path searches, and city ledgers gone stale. Every final state is
byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base is main at `7a7a80f2`; final is `89eccae4`. Each `Ariel.SyncCheck`
  build was copied aside and run through `mise run ai:play -- --bin DIR` with
  `DOTNET_TC_CallCountingDelayMs=0`. The alternating timing runs used `566d8f15`, which
  differs from the final only in the two mod versions.

- **Saves**: s450, a fresh seed 3, 4-player game at turn 451 made on the base tree. The
  final tree bumps World to 1.25.0 and Barbarians to 2.4.0, so its copy was re-headed
  with the new content hash and versions. Only the header changes.

- **Reference hashes**: main has moved since Pass 30 (embarkation, river and terrain
  work), so the older hashes no longer apply. These were taken on the base build, and
  all match on the final build:

  | Run                                            | Hash               |
  | :--------------------------------------------- | :----------------- |
  | Seed 5, 8 players, 150 turns                   | `fcacd17546e183f6` |
  | s450 + 8                                       | `eb87e3047d0640fe` |
  | Seed 3, 4 players, 160 turns                   | `4470fca8d8cf1422` |
  | Seed 1, 4 players, 100 turns                   | `79cd0d5fd17ccced` |
  | Seed 7, 6 players, 150 turns, medieval start   | `3f9fd3d23e112b75` |
  | Seed 5, 4 players, 120 turns, industrial start | `97ac31795a854b73` |

- **Probes**: temporary profiler scopes, never committed:

  - `world:improvements` split into the worked-plot sets, feature growth, resources and
    upgrades, then feature growth split by plot kind (featured, city, bare) with summed
    timestamps, and the `FeatureChanged` publish timed alone;
  - `barbarians:spawns` by area, candidate scan and unit choice, and the water scan;
  - `barbarians:behavior` by land and sea unit, attack scan, path search and move;
  - environmental unhealth split into the city ledger, the running buildings and the
    rest (power);
  - `victory:check` by condition and the standings.

- **Equality check for spawning**: a temporary build evaluated the old and the new spawn
  predicates (land and water) on every plot at every spawn run and threw on any
  difference. It ran the 8-player game, s450 + 8 and the medieval start (92, 8 and 110
  runs) without a difference. No barbarian ship acted in the probed runs, so the hashes
  alone would not cover the water predicate.

- **Load**: other agents ran Ariel games throughout, at load averages of 15 to 27 on 12
  cores. The same base build's `world:improvements` read anywhere from 770 to 2,070 ms
  over the 8-player game, so the tables below lead with allocation and call counts.

#### Where the Time Went

The 8-player game (seed 5, 150 turns, 2,560 plots), probed base, over the whole game:

| System or part                                               |         ms |   MiB |         Calls |
| :----------------------------------------------------------- | ---------: | ----: | ------------: |
| `world:improvements`                                         |      1,284 | 127.1 |           150 |
| — feature growth (all plots)                                 |      1,084 | 122.2 | 384,000 plots |
| — the `FeatureChanged` publish (a full sight recompute each) | 150 to 200 |  36.6 |           290 |
| — resources, upgrades, worked-plot sets                      |         70 |   4.8 |               |
| `barbarians:behavior`                                        |        753 | 192.7 |           150 |
| — land units' moves (sight and contacts each)                |        541 | 124.0 |           475 |
| — path searches to the nearest enemy city                    |        107 |  26.7 |           475 |
| — attack scan (six movement queries a unit)                  |         86 |  39.1 |           480 |
| `barbarians:spawns`                                          |        393 | 109.2 |           150 |
| — water candidates                                           |        129 |  64.6 |            92 |
| — land candidates                                            |         69 |   7.7 |            83 |
| — land unit types (requirements)                             |         67 |   9.5 |            83 |
| `global_warming:warming`, all of it weighing the cities      |        278 |  94.7 |           150 |

- **Feature growth** was the largest single cost. For every bare plot without a city it
  asked each of the eleven features whether it could grow there. Each feature enumerated
  the plot's units (a `SortedDictionary` enumerator), and boxed `NeighborTiles` into
  LINQ for the coast and adjacency tests. It also read two rule constants for every plot
  and feature. Yet a feature that neither grows anywhere nor stands on a neighbour has
  zero probability and draws nothing.
- **Spawning** tested every plot's watchers by enumerating its `TeamMask` and each
  seeing team's members, enumerated the units on it, and scanned every unit in the game
  for the starting distance, with a rule constant read per plot.
- **Barbarian behavior** is mostly not the mod's own work. In the 8-player game its
  moves are 72% of it, and each move recomputes sight and contacts. At s450 the four
  barbarian land units' path searches took 383 of 488 ms over 8 turns, about 5 ms each
  once warm and 2.3 MiB each, and no unit moved. They are failed floods. The four units
  are two workers and two great generals the barbarians hold, two plots from the nearest
  enemy city on a landmass with 41 cities. `Act` sends every land unit on an attack path
  to that city, but a unit without combat strength can never make the final attack step,
  so the search reaches every plot it can before it returns null, every turn.
- **Warming** is all `WarmingValue`. Split per city (8-player game, 3,092 calls): the
  city ledger took 582 ms and 76.4 MiB, power and the rest 91 ms, the running buildings
  1 ms. At s450 the ledger took 461 of 559 ms. Warming runs after the per-player chains
  and the map systems, whose writes have left the ledgers stale, and the rollover after
  it stales them again, so it rebuilds them for itself.
- **`world:visibility`** is `world:sight_recompute` itself, owned by the sight work in
  another pass, and was not touched.
- **`victory:check`**, about 1 ms a turn: cultural victory 67 ms and 31 MiB over the
  game (each city's culture level), the standings 47 ms, domination 46 ms (a terrain
  lookup per plot), the spaceship 25 ms.

#### What Was Built

1. **Feature growth asks only features that can grow** (`2ff36197`):
   - `FeatureTurnRules` keeps, once a turn, the features that grow or spread, in their
     ordinal order. The others never passed `CanGrow`.
   - It gathers a bare plot's neighbouring features once and skips a feature unless it
     grows anywhere or stands next door. Otherwise its probability is zero, so it never
     reached the random draw.
   - The two growth rule constants are read once a turn.
   - A plot asks `HasUnitsAt` and `CityAtTile` once, not the units' enumerator per
     feature.
   - `Placement.FeatureValid` and `Geography.Coast` loop over `NeighborTiles` instead of
     boxing it. World generation shares them.
   - The random draws are the same draws in the same order, and the event and widening
     on each change are untouched.
2. **Spawn plots without per-plot LINQ** (`566d8f15`):
   - `BarbarianSpawns.Watchers` sorts the teams once a run: those with a nation member,
     whose sight bars a ship, and those of nations only, whose sight bars a land unit. A
     plot asks its `TeamMask` for those ids.
   - `SpawnArea` lists the nations' unit tiles and the minimum starting distance once.
     Nothing moves while it picks candidates.
   - The plot tests use `HasUnitsAt` and `CityAtTile`, and `CoastalWater` loops over
     `NeighborTiles`.
   - The candidates and their order are the same.
3. **Mod versions** (`89eccae4`): World 1.25.0 and Barbarians 2.4.0, as earlier passes
   bumped for behaviour-preserving rule changes.

After step 1, probed, feature growth on bare plots fell to about 250 ms over the game,
plus 150 to 200 ms of sight recomputes from the 290 feature changes, with 3 MiB of its
own allocation.

#### Results

Base and final alternated (base, final, final, base), JIT tier-up pinned, profiler on,
at load averages of 17 to 27. Each cell gives both runs:

| Subject                        |                      Base |                  Final |                   Change |
| :----------------------------- | ------------------------: | ---------------------: | -----------------------: |
| 8-player, `world:improvements` | 770 / 1,039 ms, 126.9 MiB | 568 / 395 ms, 44.0 MiB |  −26 to −62%, −65% alloc |
| 8-player, `barbarians:spawns`  |     385 / 556 ms, 100 MiB | 343 / 275 ms, 59.5 MiB |  −11 to −51%, −40% alloc |
| 8-player, allocation           |                 7,047 MiB |      6,931 / 6,965 MiB |                    −1.4% |
| Medieval, `world:improvements` |           477 ms, 148 MiB |   348 / 373 ms, 64 MiB |  −22 to −27%, −57% alloc |
| Medieval, `barbarians:spawns`  |           269 ms, 121 MiB |   241 / 273 ms, 71 MiB | within noise, −41% alloc |
| Medieval, allocation           |                11,234 MiB |    11,027 / 11,086 MiB |                    −1.6% |
| s450 + 8, `world:improvements` |    232 / 104 ms, 10.1 MiB |  149 / 100 ms, 6.0 MiB |               −41% alloc |
| s450 + 8, `barbarians:spawns`  |       84 / 32 ms, 5.3 MiB |    43 / 45 ms, 2.3 MiB |               −57% alloc |

The medieval base column is the second base run; the first ran at nearly twice the load
of the rest (52.6 s against 22 to 24 s for the whole game) and is left out. The 8-player
ranges are wide for the same reason; the allocation, which load does not move, falls by
two thirds for the improvements and by two fifths for spawning.

Per turn on the 8-player game, `world:improvements` went from about 5 to 7 ms to about
2.6 to 3.8 ms under this load. Of what remains, about 1 to 1.3 ms is the sight recompute
each feature change triggers.

#### Rejected and Not Built

- **One sight recompute after all feature changes**: each `FeatureChanged` recomputes
  sight for the whole map, about 1 ms a turn. Recomputing once at the end is not exact:
  a feature that disappears can open a line of sight that a later growth closes, and a
  plot revealed in between stays revealed and remembered, which the hash sees. Sight is
  another pass's work.
- **Path searches in barbarian behavior**: skipping the search for a unit that cannot
  attack would be exact only if no such search can ever succeed, for example onto a city
  left without defenders. That needs the movement rules' answer for the goal, which
  belongs to `MovementService`, shared with unit moves that another pass owns. Not built
  here; see Still Slow.
- **One movement query for the barbarian attack scan**: the scan builds a
  `MovementQuery`, with a fresh unit ledger, for each of six neighbours, about 0.6 ms a
  turn in the 8-player game. Sharing one needs a new `IMovementService` call, in files
  another pass is changing. Not built.
- **Cheaper warming**: the weighing needs the cities' health penalties, which come from
  the full city ledger. It is stale because of the writes around it, not because of
  anything warming does: the map systems before it widen on every feature, resource and
  upgrade change, and Pass 27 already rejected narrowing them.
- **Victory**: about 1 ms a turn, a third of it each city's culture level. Too small for
  the change it would need.
- **Hoisting the land unit types out of the area loop** in spawning: about 0.4 ms a
  turn, and their requirements could in principle read what an earlier area's spawn
  changed.
- **The per-player city systems** (`cities:growth`, `cities:assign_work`,
  `economy:gold`, `cities:production`, `research:progress`): their cost is the city
  ledgers, yields, wellbeing and the player economy that Passes 16 to 27 worked on. No
  local win appeared; the one loop looked at, food wastage, runs only a few steps for a
  real surplus.

#### Verification

All on the final code:

- Every reference hash above matches the base. s450 + 8 gives `eb87e3047d0640fe` with
  `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`.
- The spawn predicates matched the old ones on every plot of every spawn run of three
  games (see Method).
- `--verify-read-epochs` and `--verify-modifier-cache`, each alone, pass on s450 + 2. No
  write declaration or kept cache changed.
- `mise run test`, `mise run test:worldgen`, `mise run check:sync`, `mise run test:e2e`
  and `mise run test:verify` pass. The first `check:sync` reported a desync at turn 97
  although all five final hashes matched. Its traces in the shared
  `/var/tmp/ariel/sync-check` were rewritten after it compared them, and were identical
  by then, so another agent's run had most likely overwritten them mid-check. A rerun
  with no other sync check active passed.

#### Still Slow, Ranked

Per turn, under the load above:

1. **Barbarian civilians searching attack paths**: at s450, about 20 ms a turn and 9 MiB
   for four barbarian workers and great generals that never move. Each searches an
   attack path to the nearest enemy city, which a unit without combat strength can never
   finish, and floods its landmass before failing. Either `Act` should not send such a
   unit on an attack path (a rule change, so a mod version and new hashes), or the
   search should refuse at once a goal the final step can never enter.
2. **Warming's city ledgers**: 17 to 35 ms a turn at s450, 2 ms in the 8-player game,
   rebuilt from stale. This is the Pass 26 structural finding again: the map systems
   before it stamp the plot itself.
3. **Sight per move and per feature change**: about 72% of `barbarians:behavior` in the
   8-player game, and 1 to 1.3 ms a turn of `world:improvements`. It needs incremental
   sight.
4. **The barbarian attack scan**: six movement queries, each with a unit ledger, per
   unit a turn.
5. **`victory:check`**: about 1 ms a turn, mostly culture levels.

______________________________________________________________________

### Pass 33: The Lockstep Hash Without the Reorder

- **Date**: 2026-12-02
- **Commits**: `fb04b3e9` (benchmark: saved games, copied builds, warm-up), `d017bd07`
  (canonical bytes straight from the serializer), `0a61bbe7` (team masks and ordinal
  collections without copies), `09cc2da9` (empty sorted collections without walking
  them), then the documentation

Lockstep hashes the whole state after every tick that applies commands. The serializer
was never the cost: it wrote the s550 state in about 5 ms of a 33 ms hash. The rest was
the canonicalizer that ran after it. It rewrote every byte and buffered each object's
values at every nesting level until it had sorted the keys. The serializer now writes
canonical key order itself, and one read proves the output canonical. FNV-1a then runs
over the serializer's own buffer. The canonical bytes are unchanged, and with them every
hash, digest and save.

#### Method, Saves and Hashes

- **Builds**: base `ae59d2ae` (with `fb04b3e9`'s benchmark harness built in, so both
  sides warm up and load saves alike); final `09cc2da9`. Each `Ariel.Benchmarks` and
  `Ariel.SyncCheck` build was copied aside and run with
  `mise run benchmark -- --bin DIR` and `mise run ai:play -- --bin DIR`.
- **Workloads**: `mise run benchmark -- --hash` (fresh gigantic world, standard world at
  turn 100) and `mise run benchmark -- --hash --load s550.json` (four players, turn 551,
  1.9 MB canonical). Each times 100 `ComputeHash` calls after two seconds of warm-up,
  and then plain serialization of the same state.
- **Saves**: s550, a four-player game that `ai:play` played to turn 551 on a later main
  (content `5747EAB0…`), copied to `/var/tmp/ariel/lockstep`. This pass's base tree has
  other content (`3DF73BFB…`), so a copy was re-headed with that content hash and its
  mod versions (as in Pass 30). On the base tree, base and final agree: seed 5, 8
  players, 150 turns gives `7d049d95e0352b35`, and the re-headed s550 + 8 gives
  `91939e87c5f2fdb9`. Both final saves are byte-identical to base.
- **Reference hashes**: the four code commits replayed on main `7a7a80f2` reproduce
  main's references exactly: seed 5, 8 players, 150 turns gives `fcacd17546e183f6`, and
  the original s550 + 8 gives `d1082481e02b0b5a`. The `--hash` values are
  `1C15292A4A8DE3C8` (gigantic), `B05CEDC651DA10EC` (turn 100) and `EAAD3677F7B25957`
  (s550) on both builds.
- **Load**: other agents kept the machine at a load of 7 to 50 throughout, so single
  runs vary by up to 3×. The tables give medians and minima of alternating rounds, and
  allocation, which load does not move.

#### Where the Time Went

s550, base, from the benchmark and probes that were not committed (FNV and a bare
`Utf8JsonReader` pass timed over the 1.9 MB canonical bytes):

| Step                                                        |       ms |
| :---------------------------------------------------------- | -------: |
| `ComputeHash`, all                                          |    27–33 |
| Serialize the state (`Utf8JsonWriter` into a reused buffer) |      5–6 |
| FNV-1a over the canonical bytes                             |      1.8 |
| A plain `Utf8JsonReader` pass over the same bytes           |      2.3 |
| Canonicalizer (the rest)                                    | about 20 |

The canonicalizer copied each value once per enclosing object, because an object's
values went into a scratch buffer until its names were sorted. A deeply nested state was
therefore copied many times over. Allocation (1,045 KB a hash) came from
`SortedDictionary` walk stacks, LINQ re-sorts of collections that were already sorted,
and `TeamMaskConverter`'s array copy.

#### What Was Built

- **Canonical order from the serializer** (`d017bd07`): `CanonicalContract` derives
  write-only options from `CanonicalJson.Options`:

  - A type-info modifier lists each object contract's properties in ordinal name order.
  - Dictionaries that the source options write with the built-in converter, keyed by a
    string or an integer, write entries in ordinal order of the key text. They sort in a
    pooled buffer, and integer keys compare by `DecimalText` without being formatted.
  - A converter implementing the new `ICanonicalOrderConverter<T>` writes through its
    canonical order. `CommerceVectorConverter` opts in: a vector built in play keeps its
    layout order (`Gold`, `Research`, `Culture`), which made every fresh game need the
    reorder, while a loaded one takes the save's sorted order. That difference was
    invisible in late saves and would have cost multiplayer games, which do not start
    from one.

  `Options` itself is untouched, so loading, the save codec's derived options and
  `ExtensionState.Clone` behave exactly as before.

- **Proof instead of a rewrite**: `CanonicalCheck` reads the output once and confirms
  three things: it is compact; every object's names are non-descending and plain ASCII;
  and every number is an integer. Non-integer numbers throw, as before. Under those
  conditions the old canonicalizer, now `CanonicalReorder` and moved unchanged, returns
  its input byte for byte. Output that fails the check still goes through the reorder.
  That covers a mod converter writing keys out of order, escaped or non-ASCII names, or
  a `JsonElement` member. A mistake in the contracts can cost speed, never a different
  hash, as long as they change only order; tests guard the tokens.

- **One path for every canonical use**: `Serialize`, `Digest` and `Fnv1a64` share it, so
  saves (`SaveGame.Save`) and the AI's speculation digests take the same shortcut.

- **Converters without copies** (`0a61bbe7`, `09cc2da9`): `TeamMaskConverter` writes its
  words directly under the default number handling. Every plot has two masks.
  `OrdinalCollectionConverter` writes a collection that holds `StringComparer.Ordinal`
  as it enumerates, instead of re-sorting it. Empty sorted collections and dictionaries
  are written as `{}` or `[]` without enumeration, because a `SortedDictionary`
  allocates its walk stack even when empty and a gigantic world has 24,000 plots
  carrying several.

#### Rejected and Not Built

- **Unrolling or vectorising FNV-1a**: the hash is one serial multiply chain, and no
  regrouping keeps the exact value. At 1.8 ms on s550 it is now about a sixth of the
  hash.
- **Proof by construction alone**, without the check: classifying every converter and
  contract as canonical or not would skip the 2.3 ms read. But mods register arbitrary
  state components and converters, and a wrong classification would silently change
  hashes, saves and desync tooling. The check makes order a speed question only.
- **Source-generated serializer metadata**: serialization is the floor here, not the
  cost (5 ms of the old 30). Generation would also need every mod's component types
  declared ahead of time.
- **Fusing FNV into the check's read, or hashing on a second thread**: it would save up
  to about 1.8 ms. But it would tie the hash into the check, and the string and SHA-256
  finishers need the bytes whole anyway. A worker thread would compete with the AI
  waves.
- **Avoiding `SortedDictionary` walk stacks for non-empty collections**: the
  collection's own enumerator allocates them, and there is no allocation-free in-order
  walk short of changing the state's collection types.

#### Results

`mise run benchmark -- --hash`, alternating base and final at loads of 7 to 30. Rounds:
s550 5 + 3, the generated worlds 4 + 3. Medians are over the quieter rounds (5 for s550,
4 for the generated worlds), with minima beside them:

| Workload                               | Metric                        |     Base |   Final |   Change |
| :------------------------------------- | :---------------------------- | -------: | ------: | -------: |
| s550, 4 players, turn 551 (1.9 MB)     | Time per hash, median         |  31.2 ms | 14.3 ms | **-54%** |
|                                        | Time per hash, minimum        |  15.4 ms | 9.98 ms | **-35%** |
|                                        | Allocated per hash            | 1,045 KB |  328 KB | **-69%** |
| Standard, 8 players, turn 100 (2.0 MB) | Time per hash, median         |  30.2 ms | 12.9 ms | **-57%** |
|                                        | Time per hash, minimum        |  17.8 ms |  9.6 ms | **-46%** |
|                                        | Allocated per hash            |   820 KB |  195 KB | **-76%** |
| Gigantic, 8 players, turn 1 (7.0 MB)   | Time per hash, median         |  68.8 ms | 37.2 ms | **-46%** |
|                                        | Time per hash, minimum        |  56.2 ms | 29.1 ms | **-48%** |
|                                        | Allocated per hash            | 2,323 KB |   33 KB | **-99%** |
|                                        | Gen-2 collections, 100 hashes |      0–1 |       0 |          |

In the same runs plain serialization took 3–10 ms on s550 and the standard world, and
12–15 ms on the gigantic world. In the quietest final rounds a hash cost about 6.5 ms
more than plain serialization of the same state: 10.8 against 4.2 ms, and 9.6 against
3.0 ms. The check and FNV account for about 4 ms of that, as probed. The other 2–3 ms is
not yet explained (see Still Slow). The serialized size and every hash are identical
between builds.

#### Verification

All on the final code:

- `--hash` values, seed 5 × 150 turns and s550 + 8 match base, and both final saves are
  byte-identical to base (see Method).
- `mise run check:sync` (101 turn hashes across five process setups),
  `mise run check:multiplayer` (host and guest at turn 4, hash `dea868dd50d34854`),
  `mise run test:e2e` and `mise run test` pass on the final code. One
  `TcpTransportTests` timing test failed once at load 50 and passed alone.
- New tests:
  - `CanonicalJsonTests` hold `Serialize`, `Digest` and `Fnv1a64` to the general reorder
    on a range of inputs: contracts out of order; dictionaries keyed by int, long,
    ulong, short and byte, some typed by interface; empty collections; unicode and
    escaped strings; escaped and non-ASCII names; polymorphic members; `JsonElement` and
    `JsonNode` members; integral doubles; and converters writing keys backwards, twice
    or with whitespace. They also pin which of those skip the reorder, the check's
    verdicts on hand-written JSON, float rejection, and `DecimalText` against formatted
    numbers.
  - `CanonicalStateBytesTests`, with every optional feature mod loaded, require a fresh
    8-player world and a played industrial game, before and after a save round trip, to
    be canonical as serialized, with bytes and `ComputeHash` equal to the reorder's.
  - Late games are covered by the byte-identical saves after s550 + 8 and the 150-turn
    game, and by the s550 `--hash` value. No committed test holds a 500-turn state,
    because none exists in the repository.

#### Still Slow, Ranked

1. **Serialization itself**: now about half of each hash. Converters call
   `JsonSerializer.Serialize` again for extension components and dictionary values, and
   each nested call sets up its own write stack.
2. **The unexplained 2–3 ms**: the gap between a hash and plain serialization is about
   6.5 ms, against about 4 ms for the check and FNV. The canonical write options are the
   likely place: the dictionary converter's per-entry serializer calls, or the reordered
   contracts. A probe comparing the two options on the same state would show which.
3. **FNV-1a and the check**: about 4 ms per 2 MB, serial by nature. Fusing them would
   save up to 1.8 ms (see Rejected).
4. **Sorted collection walk stacks**: most of the remaining 195–328 KB a hash on played
   games. The fix would change the state's collection types.
5. **Hashing every applied tick**: the hash still covers the whole state after each
   command tick. An incremental hash over changed entities would be a different
   protocol, and every pass's base/final comparison depends on these values.

______________________________________________________________________

### Pass 34: Cheaper Ledger Rebuilds (Shared Network Floods)

- **Date**: 2026-12-02
- **Commits**: `509a41ce` (constant yield keys), `7c3ac2ed` (kept wonder city),
  `3b91ae82` (one flood per network), `97804afb` (promotion lines), `40d4d297` (mod
  versions), then the documentation

This pass takes `modifiers:collect`, the largest late-game cost. A fresh inventory on
current main found what Passes 26 to 29 found: about 3,300 stale recomputes a turn at
s550, more than 99% of them returning the same lines, spread over many writers. No one
writer blocks more than about 5% of them, so another stamp partition would not pay. This
pass makes each recompute cheaper instead, and a cheaper recompute pays whichever writer
caused it. The largest part of a `BuildingEffects` recompute was flooding the resource
network again for every city. Each player's cities now share one flood per network, kept
with the other kept answers. The other changes remove per-call allocation: yield keys,
promotion lines, and the Leonardo and Great Wall lookups that every unit calculation
made. Allocation falls by about a quarter on late turns. Every final state is
byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base is `90ad8cec` (Pass 32 documented); final is `40d4d297`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.

- **Saves**: s550, a seed 3, 4-player game at turn 551, made on main `7a7a80f2`. s450 is
  the re-headed turn-451 save from Pass 32. Both were re-headed for the base tree (World
  1.25.0, Barbarians 2.4.0) and again for the final tree, which bumps World to 1.26.0,
  Diplomacy to 3.6.0, Military to 1.42.0 and Scripted Wonders to 2.9.0. Only the header
  changes.

- **Reference hashes**: taken on the base build, and all match on the final build:

  | Run                                                           | Hash                                    |
  | :------------------------------------------------------------ | :-------------------------------------- |
  | s550 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `d1082481e02b0b5a`                      |
  | s450 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `eb87e3047d0640fe`                      |
  | s550 + 2 / s450 + 4                                           | `0be53e80e9eea083` / `539d3b0ab3da63b6` |
  | Seed 5, 8 players, 150 turns                                  | `fcacd17546e183f6`                      |
  | Seed 7, 6 players, 150 turns, medieval start                  | `3f9fd3d23e112b75`                      |
  | Seed 5, 4 players, 120 turns, industrial start                | `97ac31795a854b73`                      |

- **Probes**: temporary, never committed, run on s550 + 5 and read over turns 554 to
  556:

  - every stamp's writer, with a mark on a window that widened by domains or to
    everything;
  - each outer collect's scope and calling system or planner;
  - each source's hits and misses, with the reason for a miss: cold, inside an open
    window, or stale. A stale miss also recorded whether its lines changed, and every
    writer since its entry that wrote what the source reads;
  - a counterfactual that removed chosen writers from each stale miss's writer set;
  - the parts of a `BuildingEffects` miss, connected-count floods by caller, the city
    groups, and the scripted wonders' unit lookups.

- **Load**: other agents ran Ariel games throughout, at load averages of 13 to 67 on 12
  cores. Probe timings ran 2 to 5 times the profiler's own and swung twofold between
  runs, so the tables below lead with counts and allocation.

#### Where the Time Went

Per turn at s550 on the base tree, unprobed: `modifiers:collect` ran 3,120 calls, 126
MiB and 300 to 470 ms. That is about 25% of the turn's allocation.

- **By scope** (probed): city calculations, 686 outer collects, about two thirds of the
  time and 67 MiB. Unit calculations, 2,064, a fifth of the time and 47.5 MiB. Player
  calculations, 160 outer and 163 nested, and team calculations, 32, are small.

- **Misses**: 3,288 stale a turn, of which 3,270 returned the same lines.
  `BuildingEffects` per city context: 457 hits, 179 stale, 43 cold and 7 inside a
  window. That is about 229 recomputes a turn, each at about 1 ms probed: over half of
  all city time.

- **Who causes the stale misses**: no writer stands out. The counterfactual found:

  - Declaring every map system and the rollover as writing nothing a ledger reads would
    save 128 stale misses a turn (115 of them in `ai:civics`, right after the rollover),
    about 4% of them. Pass 27 found the same.
  - The largest writers that are the last one standing in front of a hit: a move's first
    reveal (160 misses), a border's new plot owner (151), a completion (128), a
    discovery (58), a faith spreading (50). Each of these writes what `BuildingEffects`
    reads, through the resource network (reveals, plot owners) or directly (buildings,
    techs).

- **Inside a `BuildingEffects` recompute** (probed, under load):

  | Part                | Share | Notes                                                  |
  | :------------------ | ----: | :----------------------------------------------------- |
  | Available resources |   40% | the city's network flood; its kept counts go stale too |
  | Local lines         |   25% | about 36 running buildings, 40 KB of allocation each   |
  | Effective buildings |   13% | a kept query, stale together                           |
  | Running buildings   |   13% | a kept query, stale together                           |
  | Global lines        |    9% |                                                        |

  - Connected counts flooded the network once per city, 346 times a turn, about 1 ms
    each probed. Cities share few networks: the four nations' 13, 9, 6 and 6 cities lie
    in 2, 1, 2 and 1 groups, and all 282 cities in the game in 82 groups.
  - Resource deals' city groups flooded the same networks again: 31 times a turn, at
    about twice the cost of one city's flood.

- **Unit calculations** are never kept (Pass 17). Of their cost, the scripted wonder
  source took 41% and 17.5 MiB. For Leonardo's upgrade discount it walked and sorted
  every city, and resolved the holder city's running buildings on every call.
  `PromotionEffects` built 34 keys and an array per promotion per call.

- **Every yield line** (`ModifierSink.AddYield`) built its three keys by concatenation
  before dropping the zero ones. Buildings, traits, civics and plot yields all add
  yields this way.

**The turn-553 spike.** The original profile showed `modifiers:collect` at 1.83 s on
turn 553, over 3,286 calls. It is not avoidable invalidation, and no era change or
discovery is behind it. The base build reproduces the call count on that turn (3,279 to
3,290 calls) with as many reused contributions as any other turn (4,958 to 5,002,
against about 4,300 to 4,700). The time comes from tiering and load:

- with tier-up pinned (`DOTNET_TC_CallCountingDelayMs=0`), turn 553 costs 266 to 442 ms,
  the same as the turns after it;
- without the pin, it costs 729 ms, against 430 to 480 ms in steady state, and the turn
  after it is still high;
- the original run also had no pin, and ran at a load at which the whole turn took 6.4
  s.

#### What Was Built

1. **Constant yield keys** (`509a41ce`): `AddYield` writes its lines under the six
   literal keys the sink already switches on. The lines, their order and the vectors are
   unchanged. Measured alone at s550, the turn's allocation fell from 508 to 411 MiB
   (−19%). Only about 4 MiB of that is inside `modifiers:collect`; the rest is in the
   yield and economy readers that build sinks of their own.
2. **The kept wonder city** (`7c3ac2ed`), Scripted Wonders 2.9.0:
   - `ActiveCity` reads the team's first active wonder city from a `KeptQuery` keyed by
     team and wonder.
   - The reader is the service itself, which already declares `NeverReadByBuildings` as
     a building grant provider over the same activity test.
   - The fresh answer is the lowest active city id, found in one pass: the same city.
3. **One flood per network** (`3b91ae82`), World 1.26.0, Diplomacy 3.6.0:
   - `KeptQuery.Keeps(sim)` says whether an answer asked now would be kept or reused. A
     rule whose kept answer is broader than one caller's question asks it first.
   - `ResourceNetwork` keeps a player's `Layout` under the flood's own declaration. A
     layout is the player's cities in id order, grouped exactly as `Groups` groups them,
     with each city's connected counts. It floods once per network, from the group's
     first city.
   - Members share the first city's counts. The network's edges are symmetric: modes
     belong to one plot, and river edges are mirrored on both plots (the Pass 17 note
     "Network Floods"). With `VerifyWrites`, every member is flooded alone as well, and
     a difference throws.
   - Where nothing would be kept, the city alone is flooded, as before: outside kernel
     work, or while a window writes what the flood reads, such as an undeclared map
     system.
   - `ICityConnectionService.PlayerGroups` gives the player's cities grouped. The
     network answers it from the kept layout, and Diplomacy's `CityGroups` asks it.
4. **Promotion lines once per definition** (`97804afb`), Military 1.42.0: a promotion's
   non-zero lines are built once, in a `ConditionalWeakTable` keyed by its frozen
   definition. The sink drops zero lines, so the lines and their order are those adding
   every field made.
5. **Mod versions** (`40d4d297`).

Probed after the changes, per turn at s550:

- Floods fell from 346 single-city floods and 31 group builds to about 86 single-city
  floods and 66 layouts. The single-city floods are almost all in undeclared windows
  such as `corporations:natural`.
- The scripted wonder source's allocation fell from 17.5 to 0.4 MiB a turn.
- A `BuildingEffects` recompute is now led by its local lines; the available resources
  fell from 40% to about 25% of it.

#### Results

Base and final alternated (base, final, final, base), 8 turns each, figures per turn
over the last 6 turns, profiler on. Each cell gives both runs. The s550 rows are from
the quietest round, at load averages of 4.2 to 4.5; the s450 rows from a round at 5 to
6:

| Subject                   |                  Base |                  Final |                  Change |
| :------------------------ | --------------------: | ---------------------: | ----------------------: |
| s550, `modifiers:collect` | 223 / 223 ms, 126 MiB | 168 / 173 ms, 90.4 MiB | −23 to −25%, −28% alloc |
| s550, collect calls       |         3,120 / 3,116 |          3,118 / 3,118 |                    same |
| s550, wall per turn       |          761 / 787 ms |           700 / 710 ms |              −8 to −10% |
| s550, allocation per turn |               508 MiB |                379 MiB |                    −25% |
| s450, `modifiers:collect` |  117 / 117 ms, 65 MiB | 104 / 101 ms, 55.2 MiB | −11 to −14%, −15% alloc |
| s450, wall per turn       |          538 / 522 ms |           498 / 495 ms |               −5 to −7% |
| s450, allocation per turn |               342 MiB |                265 MiB |                    −22% |

An earlier round at load averages of 18 to 21 agreed on allocation (s550 505 to 376 MiB)
and on s550 collect time (465 / 389 to 315 / 327 ms), but its s450 times swung too far
to read. In that round `military:units` fell from 16.2 to 7.3 MiB a turn, `ai:economy`
from 42.0 to 25.8 MiB, and `ai:military` from 72.6 to 49.9 MiB.

#### Rejected and Not Built

- **Another stamp partition** (per team, per owner or per city): the counterfactual's
  ceiling for the map systems and the rollover is 128 stale misses a turn, about 4%. The
  writers left standing alone in front of a hit block 50 to 160 misses each, and each
  writes what `BuildingEffects` reads.
- **Declaring borders' new plot owners as a domain**: `BuildingEffects` reads plot
  owners through the resource network, so no expensive reader could declare it unread.
- **Keeping whole unit calculations**: Pass 17 measured them slower kept, and the
  sources that cost most there are now cheap.
- **Cold city ledgers**: entering the outermost kernel span stamps everything, since a
  host may have edited the state, so a ledger kept across spans would be stale anyway.
- **`BuildingMilitaryEffects`**: its cost is opening a city read scope (nine empty
  dictionaries) and a kept query lookup per unit in a city. That is about 3 MiB a turn,
  too little for a change to the shared scope.
- **`CityBuildingRules.Selection`**: its cost is requirements, as Pass 26 found.
- **Sharing `ConnectedTiles` per network**: 83 recomputes a turn, and the set must be a
  per-city `HashSet`. A smaller gain than the counts, and not built.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on both saves.
- Each run alone, under a 10 GiB memory cap: `--verify-modifier-cache` on s550 + 2, s450
  \+ 4 and s550 + 2 with `--waves max`, and `--verify-read-epochs` on s550 + 2 and s450 +
  4\. A whole game under `--verify-modifier-cache` (seed 5, 8 players, 150 turns) ends on
  the reference hash `fcacd17546e183f6`. Under `--verify-modifier-cache`, every city
  that shares a network's counts was also flooded alone, and none differed.
- New tests:
  - the kept layout's groups and counts equal each city flooded alone and the pairwise
    groups, across a wall that splits a network, with verification on;
  - Leonardo's discount is kept inside kernel work and checked against a fresh answer,
    and a host edit between kernel calls is seen.
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:verify`
  and `mise run test:worldgen` pass.
- **Resting on inspection**: members share the first city's counts because the network's
  river edges are mirrored on both plots. The map generators are tested for this and
  saves the game writes keep it; a hand-edited save that breaks it is not covered
  outside `VerifyWrites`.

#### Still Slow, Ranked

Per turn at s550 on the final tree:

1. **Stale `BuildingEffects` recomputes**: about 229 a turn, still about half of city
   collection time. The writers are spread out; a move's first reveal, a border's new
   owner and a completion block most. Owner stamps would need a read recorder first
   (Pass 28).
2. **Local building lines**: now the largest part of a recompute, about 36 buildings
   each with about 15 number fields checked per city.
3. **Effective and running building sets**: kept queries that go stale with the ledger
   and resolve requirements again.
4. **Connected counts in undeclared windows**: about 86 single-city floods a turn,
   mostly in `corporations:natural`, which declares nothing.
5. **Unit calculations**: 2,064 a turn, now about 30 MiB. What remains is the city read
   scope per unit and the trait, religion and civic sources.

______________________________________________________________________

### Pass 35: Barbarian Behaviour

- **Date**: 2026-12-02
- **Commits**: `0dd19d83` (attack paths refused at once), `d497f431` (enterable
  neighbours), `bc5897e5` (barbarian write declaration), `86c7dd55` (mod versions), then
  this documentation

This pass takes `barbarians:behavior` and what it drives: item 1 of the Pass 32 "Still
Slow" list (barbarian civilians flooding the map with attack-path searches that cannot
succeed), item 4 (six movement queries a unit in the attack scan), and item 1 of the
Pass 31 list (memories captured again inside barbarian behaviour, which declared no
writes). The first two are fixed and the third is cut back, all without a rule change:
memory captures inside barbarian behaviour fall by about a quarter, and most of the rest
follow a fight. Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `cced62ee` (Passes 31 to 33); final `86c7dd55`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR`, with `DOTNET_TC_CallCountingDelayMs=0` for timing.

- **Saves**: s450 and s550, the seed 3, 4-player saves at turns 451 and 551 that earlier
  passes made on main. Both trees load them with `--load SAVE --force`.

- **Reference hashes**, base and final alike:

  | Run                                                         | Hash               |
  | :---------------------------------------------------------- | :----------------- |
  | new8 (seed 5, 8 players, 150 turns)                         | `fcacd17546e183f6` |
  | s450 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `eb87e3047d0640fe` |
  | s550 + 8                                                    | `d1082481e02b0b5a` |
  | Medieval start (seed 7, 6 players, 150 turns)               | `3f9fd3d23e112b75` |

- **Where barbarians act**: in new8 from turn 61 and in the medieval game from turn 43,
  with land units marching and fighting (78 and 104 marches that end in an attack or
  attacks next door). Both also hold a few barbarian civilians (17 and 60 path searches
  over the game). In s450 and s550 the barbarians hold only four civilians each (two
  workers and two great generals), which never move. No barbarian ship acted in any of
  these games, so the ship paths rest on unit tests.

- **Probes** (temporary, never committed): profiler scopes around each barbarian unit,
  its attack scan, its path search (civilian or not), its march and its attack; sight
  recomputes and memory captures inside and outside barbarian behaviour; for each
  capture inside it, why the memory watch failed (a window widened, the remainder
  stamped, the first recompute of the run); and a stack sample at each widening of the
  barbarian window.

- **Equality check for the refusal**: a temporary build ran the full search after every
  refusal and threw if it found a path. new8, the medieval game, s450 + 8 (also with
  `--waves max`) and s550 + 8 passed; it refused 20, 61, 32 and 32 searches.

#### Where the Time Went

Probed base, whole run:

| Game     | `barbarians:behavior` | Civilian path searches |           Attack scan |  Marches and assaults | Memory captures inside |
| :------- | --------------------: | ---------------------: | --------------------: | --------------------: | ---------------------: |
| new8     |      724 ms, 90.8 MiB |     17: 14 ms, 2.0 MiB | 480: 162 ms, 38.4 MiB | 458: 392 ms, 25.3 MiB |  545 of 545 recomputes |
| Medieval |   1,243 ms, 191.1 MiB |   60: 197 ms, 49.7 MiB | 608: 254 ms, 69.0 MiB | 531: 504 ms, 31.8 MiB |             657 of 657 |
| s450 + 8 |      690 ms, 79.2 MiB |   32: 521 ms, 66.5 MiB |  32: 157 ms, 12.6 MiB |                  none |                   none |
| s550 + 8 |     858 ms, 107.1 MiB |   32: 600 ms, 79.5 MiB |  32: 249 ms, 27.6 MiB |                  none |                   none |

- **The civilians' searches.** `Act` sends every land unit on an attack path to the
  nearest enemy city. A unit with no strength, or one that has attacked, can never make
  the attacking step, so the search reached every plot of the landmass before it
  returned null, every turn: 2 MiB a search at s450, 75% of the system's time and 84% of
  its allocation there.
- **The attack scan** asked `CanEnter` for each of six neighbours. Each call built a
  `MovementQuery`, and with it the unit's ledger: about 80 KB a unit.
- **Memories.** With no declaration the system's window counted as writing everything,
  so every sight recompute after a barbarian move captured every visible plot's memory
  again: every one of the 545 recomputes inside the system in new8 (176 ms probed).

#### What Was Built

1. **An attack path whose goal refuses the attack fails at once** (`0dd19d83`). A search
   reaches an attack's goal only by the step that attacks it, and every check of that
   step but the cliff, the embark rules and the zone of control reads only the plot
   entered (`MovementService.PlotEntry` with `attack`). `MovementQuery.AttackEntry` asks
   that once, and `PathfindingService.FindPath` returns null before searching when it
   refuses, unless the unit already stands on the goal. The answer is the same for every
   caller, the AI's attack paths included; no rule changed, so the barbarian AI still
   asks.
2. **Enterable neighbours from one query** (`d497f431`).
   `IMovementService.EnterableNeighbors` returns the neighbours `CanEnter` admits, in
   `HexGrid.Neighbors` order. Its default implementation asks `CanEnter` for each, and
   `MovementService` answers with one query, as `ValidatePath` already does. Barbarian
   land units use it for the attack scan, and ships for their hunt and their drift.
   Combat previews and best defenders only read, so asking all six first changes no
   answer. The method owns the query, so no query outlives a write: a ship's pillage and
   its sailing run between its scans.
3. **Barbarian behaviour declares what a move writes** (`bc5897e5`). Every write the
   system makes is a move by the movement rules inside its window, which widen it before
   a fight, a capture, a goody or a first reveal exactly as for `MoveUnitPathCommand`.
   So `BarbarianBehavior.WriteDomains` is `UnitStateDomains.MoveWrites`. A ship's
   pillage is a command, with its own undeclared window, which stamps the remainder when
   it closes.
4. **Mod versions** (`86c7dd55`): Military 1.41.0 to 1.42.0, Barbarians 2.4.0 to 2.5.0.

Probed again on the final tree, memory captures inside barbarian behaviour fell from 545
to 406 in new8 and from 657 to 476 in the medieval game. Of the 406 left, 350 came after
the window had widened for a fight or a capture, which happened in 57 of the roughly 90
turns with barbarian units, and 56 were the first recompute of a run, after the
rollover's stamps. A widening lasts until the system's window closes, so after the first
fight of a turn every later barbarian move captures memories again.

#### Results

Base and final alternated (base, final, final, base) on each game, profiler on, JIT
tier-up pinned, at load averages of 6 to 14. Per turn over the last 6 of 8 turns for the
saves, whole game otherwise. Each cell gives both runs.

| Subject                         |                     Base |                   Final |                      Change |
| :------------------------------ | -----------------------: | ----------------------: | --------------------------: |
| s450, `barbarians:behavior`     | 29.3 / 22.8 ms, 10.2 MiB |  1.2 / 0.9 ms, 0.41 MiB |        **-96%, -96% alloc** |
| s450, its share of wall         |               4.2 / 3.7% |            0.17 / 0.17% |                             |
| s450, allocation per turn       |        329.5 / 330.1 MiB |       319.5 / 320.2 MiB |                     **-3%** |
| s550, `barbarians:behavior`     | 28.3 / 66.0 ms, 14.1 MiB |  1.4 / 1.3 ms, 0.48 MiB | **-95 to -98%, -97% alloc** |
| s550, allocation per turn       |        476.1 / 473.0 MiB |       462.1 / 462.3 MiB |                     **-3%** |
| new8, `barbarians:behavior`     |   407 / 311 ms, 90.7 MiB |  256 / 275 ms, 70.2 MiB | -12 to -37%, **-23% alloc** |
| Medieval, `barbarians:behavior` |  390 / 392 ms, 190.5 MiB | 279 / 363 ms, 104.5 MiB |  -7 to -29%, **-45% alloc** |
| Medieval, managed bytes         |      10,098 / 10,122 MiB |     10,034 / 10,083 MiB |                       -0.5% |

Probed, the parts moved as follows:

| Part                                       |                   Base |                   Final |
| :----------------------------------------- | ---------------------: | ----------------------: |
| s450, civilian path searches (32)          |       521 ms, 66.5 MiB |           4 ms, 0.3 MiB |
| s450, attack scan per turn after the first | 3.7 to 9.3 ms, 1.6 MiB | 1.0 to 2.5 ms, 0.40 MiB |
| Medieval, civilian path searches (60)      |       197 ms, 49.7 MiB |           1 ms, 0.3 MiB |
| Medieval, attack scan (608)                |               69.0 MiB |                35.4 MiB |
| new8, attack scan (480)                    |               38.4 MiB |                21.6 MiB |
| new8, memory captures inside the system    |            545, 176 ms |             406, 131 ms |

On the late saves barbarian behaviour drops from 3 to 4% of each turn's wall time to
under 0.2%. In the active games it was never large; the saving there is mostly
allocation.

#### Rejected and Not Built

- **Not asking for the path in `Act`** (a unit that cannot attack skips the search):
  exact too, but a rule change in the barbarian AI, and the movement-side refusal gives
  the same answer for every caller without one.
- **Per-unit write windows**: the 350 captures after a widening (133 ms probed over
  new8, under 1 ms a turn) would go if each unit's move ran in its own window. A mod
  cannot open one: `OpenWriteWindow` is internal to Core, and the write model there is
  another pass's work. Moving through `MoveUnitPathCommand` instead would open one per
  move, but a command applied outside any other command is recorded and counted as a
  top-level command (`TryApply`), which was not examined, and its validation builds one
  more unit ledger per move.
- **Refusing a goal that refuses a move without attack**: such a search still floods,
  but its failure returns the reach set that callers keep to answer later searches.
  Refusing early would drop it.
- **Sharing the attacker's ledger across best defender and preview**: those are
  `ICombatService` calls, made only for neighbours with enemy units, which few scans
  have.

#### Verification

All on the final code:

- Every reference hash above matches the base tree.
- `--verify-modifier-cache` passes on new8 from a turn-60 save for 20 turns (turns 61 to
  80, with barbarians marching and making 20 attacks; hash `0c58a00f36a4024e`, as
  unverified). These runs check every window that declared its writes against the state
  before and after, so every barbarian turn that did not widen checked the declaration.
  `--verify-read-epochs` passes on the same 20 turns (same hash) and on s450 + 4
  (`539d3b0ab3da63b6`, as in Pass 31); `--verify-modifier-cache` passes on s550 + 2 and
  on s450 + 2 with `--waves max` (`6bca2aceb8dfd73d`, as in Pass 31).
- New tests:
  - `MilitaryRulesTests`: a worker, and a warrior that has attacked, find no attack path
    to an enemy city, while a fresh warrior finds one ending in it; `EnterableNeighbors`
    equals the neighbours each `CanEnter` admits, with and without attack.
  - `BarbarianWriteWindowTests`: barbarian behaviour run in its declared window inside
    kernel work under `VerifyWrites`. A march writes only move domains, a fight widens
    to everything, and a worker sent against a city stays put.
  - `BarbarianRulesTests`: a barbarian ship drifting to coastal water writes only move
    domains, and its pillage stamps everything through its own window.
  - Declaring units alone fails the march and drift tests.
- **Resting on inspection**: a barbarian ship attacking a ship, and a barbarian
  capturing a civilian or a city, inside the declared window. They widen it through
  `MoveStep`'s existing widenings, as a move command's does.
- `mise run test`, `mise run test:e2e`, `mise run test:verify` and `mise run check:sync`
  (seed 1, 101 turn hashes, `e0dc247fe43b2334` as in Pass 31) pass.

#### Still Slow, Ranked

1. **Memories after a barbarian fight**: once a barbarian fights or captures, its window
   counts as writing everything until the system ends, and every later barbarian move
   captures memories again. About 350 captures over new8. Per-unit windows, which need a
   kernel entry point for a turn system's steps, would remove them.
2. **Barbarian moves' sight and contacts**: marches and assaults are now the largest
   part of the system in the active games (about 360 of 665 ms probed in new8). This is
   sight's cost per move, shared with every unit move.
3. **The rest of the attack scan, and armed units' path searches**: 147 ms and 21.6 MiB,
   and 122 ms and 23.3 MiB, probed over new8: 40% of the system's time and 64% of its
   allocation. The scan still collects the attacker's ledger for each best defender and
   preview next to an enemy, and the search is an ordinary attack path to the nearest
   enemy city each turn.
4. **The sea raiders' target scan**: `ActSea` tests every plot on the map for a target
   each ship each turn. No ship acted in these games, so it was not measured.
5. **Warming's city ledgers** (Pass 32 item 2) are unchanged.

______________________________________________________________________

### Pass 36: The Civics and Research Planners

- **Date**: 2026-12-02
- **Commits**: `294ba3af` (research cost pass), `4d9f65b9` (civic adoption without
  explanations), `179767ae` (research planner), `59be1efa` (civic planner and valuers),
  `1892a9fd` (adopted civics first), `b15abb75` (mod versions), `a9501637` (this
  documentation), then `95baf029` (no cost pass without a choice)

This pass takes `ai:civics` and `ai:research`, which rose to the top of the AI planners
in the 8-player game after Passes 31 to 35 (2,607 and 1,572 ms, 614 and 292 MiB in one
profiled run). Nothing in either planner re-collected the economy per candidate. The
research planner priced every technology through a full cost calculation that re-read
the team's factors each time. The civic review asked the rules to validate and explain
dozens of cabinets it then discarded, and one valuer scanned every player and city for
every civic. Both are fixed. The largest part of the civic review, the player's economy
that its dependencies digest reads, is in city yields and is left alone. Every final
state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `3c66fe5e` (Passes 31 to 33 and 35); final `b15abb75` for the
  timings, and the tree after `95baf029` for the hashes and the probed table. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR`, with `DOTNET_TC_CallCountingDelayMs=0` for timing.

- **Saves**: s450 and s550, the seed 3, 4-player saves at turns 451 and 551. Both trees
  load them with `--load SAVE --force`.

- **Reference hashes**, base and final alike:

  | Run                                                         | Hash               |
  | :---------------------------------------------------------- | :----------------- |
  | new8 (seed 5, 8 players, 150 turns)                         | `fcacd17546e183f6` |
  | s450 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `eb87e3047d0640fe` |
  | s550 + 8                                                    | `d1082481e02b0b5a` |
  | Medieval start (seed 7, 6 players, 150 turns)               | `3f9fd3d23e112b75` |
  | Industrial start (seed 5, 4 players, 120 turns)             | `97ac31795a854b73` |

- **Probes** (temporary, never committed): profiler scopes around the civic review's
  evaluation, its dependencies digest, the economy status inside it, the candidate loop,
  each score, each valuer adjustment and each validation; around the research planner's
  choice, its scoring, its goal routes, each value, each cost and each eligibility
  check; and inside the economy status, `PlayerEconomy.Forecast`'s city commerce,
  recurring costs and deal gold, cold and warm.

#### Where the Time Went

new8 on the base tree, probed, summed over threads for the whole game (1,213 civic
reviews, 687 of them weighing every civic; 245 research choices):

- **Research costs**: 6,929 `CalculateCost` calls at 90 µs and 40 KB each, 624 ms and
  279 MiB, nearly all of `ai:research` (276 MiB). Only the base cost and the era's
  percent depend on the technology. The rest (handicap, map, speed, start era, team
  size, the team's modifier ledger, revolution, the realistic timescale's scan of every
  technology and era, the faction percent) and the explanation lines were rebuilt for
  each candidate and each goal step.
- **Research eligibility**: 61,250 `ValidateSelection` calls, 311 ms and 92 MiB, most of
  them refusals that built a failure list.
- **Research values**: each selectable technology was weighed twice, once to score it
  and once for the goal routes (6,872 values, 96 ms).
- **The economy in the civic digest**: 1,217 `PlayerEconomy.Calculate` calls, 666 ms and
  285 MiB, 42% of `ai:civics`. At s550 + 8 it is 527 of 682 ms and 260 of 291 MiB (5.4
  ms and 2.7 MB a review). A divergent probe that left it out removed 270 MiB from
  new8's total allocation, with 56 MiB more in `ai:citizens`: it mostly does not warm
  ledgers a later planner would build anyway.
- **Validation of candidates**: 33,926 `Validate` calls (49 a weighing), 208 ms and 144
  MiB. Most were refused, and each refusal evaluated every requirement branch of every
  civic in the cabinet, the retained ones first, and joined the failures into a message
  the planner never read.
- **Scores**: 55,647 at 8 µs, 6.4 of it in the four civic valuers. The diplomacy valuer
  (2.3 µs, 900 B each) walked every player, its contacts and the whole city list through
  closures for every civic weighed.

The digest is saved in the AI's intent (`CivicGoal.Dependencies`) and so in the hashed
state. Every review writes it, so it must be computed every review, economy bit
included.

#### What Was Built

1. **A cost pass per team** (`294ba3af`). `ResearchCosts.TeamCosts` reads the team's
   factors once and applies them to any technology in the same order, truncating after
   each step as before; `CalculateCost` goes through it too, so both keep one path and
   one line order. `IResearchService.Costs` returns it as `IResearchCosts`, immutable
   and shared across scoring threads; the tech tree screen prices its nodes with it.
   `IResearchService.CanSelect` and `RequirementService.Passes` answer eligibility
   without building failure lists, stopping at the first deciding branch.
2. **Civic adoption without explanations** (`4d9f65b9`, `1892a9fd`).
   `IGovernmentService.CanAdopt` shares `Validate`'s checks through one private path;
   without an explanation it asks the civics being adopted before the retained ones
   (only acceptance is asked, so the order cannot change it) and uses `Passes`.
   `IGovernmentService.ValidateRevolution` names the player-level refusal (anarchy,
   cooldown) that `Validate` gives every change first.
3. **The research planner** (`179767ae`, `95baf029`). Selectable technologies are
   weighed once, in parallel as before, and the values seed the goal routes; costs come
   from one pass per choice, built only when something is selectable (as before, a team
   with nothing to choose prices nothing); eligibility asks `CanSelect`; the pick is a
   loop over the candidates in ordinal order keeping the first of the highest scores, as
   the ordinal tie-break did.
4. **The civic planner and valuers** (`59be1efa`). A review in anarchy or cooldown skips
   the weighing. Options and their civics come from `AiCatalog.CivicOptions`; candidates
   rank in one reused list and `CanAdopt` replaces `Validate`; each score reads the city
   count, scale and war state once per planner. `DiplomacyCivicValuer` gathers the
   judging leaders' attitude changes into a per-civic table once per segment
   (`AiContext.Derived`), which now looks a held value up before building a factory.
5. **Mod versions** (`b15abb75`): AI 1.24.0, Research 1.15.0, Government 2.10.0.

Probed over new8 after the change:

| Part                                 |                    Base |                 Final |
| :----------------------------------- | ----------------------: | --------------------: |
| `ai:research`                        |         765 ms, 285 MiB |        168 ms, 46 MiB |
| `ai:civics`                          |       1,577 ms, 591 MiB |       978 ms, 448 MiB |
| Civic candidate loop (687 weighings) |         756 ms, 276 MiB |       369 ms, 132 MiB |
| Candidate validation                 | 33,926, 208 ms, 144 MiB | 33,580, 89 ms, 63 MiB |
| `ai:diplomacy_civic_valuer`          |        128 ms, 49.9 MiB |        14 ms, 6.8 MiB |
| Economy status in the digest         |         666 ms, 285 MiB |       493 ms, 287 MiB |

Only about 10 weighings a game fall in anarchy or a cooldown (54,837 scores against
55,647), so that skip is small.

#### Results

Base and final alternated (base, final, final, base) on each game, profiler on, JIT
tier-up pinned, at load averages of 9 to 39 (other agents' builds and games). Per turn
over the last 6 of 8 turns for the saves, whole game for new8. Each cell gives both
runs. Under this load the times moved by up to 3× between identical runs (s550 base, 101
against 313 ms), so allocation and each planner's share of the AI time are the measures
to trust.

| Subject                              |                          Base |                       Final |          Change |
| :----------------------------------- | ----------------------------: | --------------------------: | --------------: |
| new8, `ai:research`                  | 456 / 1,455 ms, 271 / 326 MiB |   264 / 683 ms, 46 / 51 MiB |  **-83% alloc** |
| new8, `ai:research` share of AI time |                    7.0 / 7.4% |                  3.0 / 4.1% | **-45 to -57%** |
| new8, `ai:civics`                    |     1,226 / 3,527 ms, 595 MiB |   1,458 / 2,695 ms, 446 MiB |  **-25% alloc** |
| new8, `ai:civics` share of AI time   |                  18.8 / 18.0% |                16.6 / 16.3% |     -10 to -12% |
| new8, managed bytes per turn         |               41.0 / 40.8 MiB |             37.4 / 37.3 MiB |         **-9%** |
| s550, `ai:civics`                    |    100.9 / 313.1 ms, 36.9 MiB |    74.0 / 64.2 ms, 35.1 MiB |       -5% alloc |
| s550, `ai:civics` share of AI time   |                  15.0 / 13.7% |                15.0 / 13.7% |            none |
| s550, `ai:research`                  |  9.5 / 21.2 ms, 1.6 / 1.9 MiB | 2.5 / 2.1 ms, 0.2 / 0.3 MiB |  **-85% alloc** |
| s450, `ai:civics`                    |     83.7 / 142.2 ms, 26.3 MiB |    61.7 / 35.2 ms, 24.7 MiB |       -6% alloc |
| s450, `ai:research`                  | 15.5 / 21.5 ms, 1.3 / 1.5 MiB |       3.1 / 1.7 ms, 0.2 MiB |  **-86% alloc** |

The late saves choose research rarely (14 choices in 8 turns at s550) and weigh civics
on about two thirds of their reviews, so there the civic review is its economy status:
the civic loop, validation and valuers shrank, but they were under a quarter of it.

#### Rejected and Not Built

- **Leaving the economy out of the digest, or asking it only when the digest could
  change the decision**: the digest is written into the hashed intent on every review,
  so either changes the state.
- **A cheaper exact net gold**: `PlayerEconomy.Forecast` gives `Calculate`'s net gold
  from the same arithmetic without the ledger lines, but costs the same. Probed at s550,
  in one read span: `Forecast` 4.2 to 4.6 ms and 2.7 MB cold, then `Calculate` and
  `Forecast` each still 1.8 to 2.1 ms and 2.1 MB warm. Nearly all of it is the per-city
  `CityCommerce.Read` (not split further), about 170 µs and 190 KB a city at about 11
  cities a player; recurring costs and deal gold are under a tenth. `Read` calls
  `CityYields.Calculate`, which assembles the city's modifier sink, every worked plot's
  yields and a ledger on each call. That is city yield and ledger ground, which another
  pass is reworking.
- **Keeping the review or the research choice across turns**: kept answers end with the
  outermost kernel span by design, and research is chosen only when the current choice
  ends. Nothing in this pass is kept across reads.
- **The corporation valuer's prospects**: gathered once per weighing through
  `AiContext.Derived`, 47 MiB over new8 (about 70 KB a weighing) in the corporations'
  founding checks. Not attempted.
- **Content tables of civic effect totals**: a score's own arithmetic is about 1.7 µs
  (95 ms over new8). Not built.

#### Verification

On the final code (`95baf029`) unless noted:

- Every reference hash above matches the base tree, on `b15abb75` and again on
  `95baf029`.
- `--verify-read-epochs` and `--verify-modifier-cache` together pass on s450 + 4
  (`539d3b0ab3da63b6`, as in Pass 31), on `b15abb75`.
- New tests:
  - `ResearchRulesTests`: the cost pass equals `CalculateCost`, and `CanSelect` equals
    `ValidateSelection`'s success, for every technology, human and computer teams, four
    eras, speeds, turns and known sets; `Passes` equals `Evaluate`'s success for leaves,
    `Not`, empty and nested `All` and `Any` expressions.
  - `GovernmentPeoplesTests`: `CanAdopt` equals `Validate`'s acceptance for every civic
    and every pair across options, with few and many technologies and in anarchy, where
    every `Validate` gives the revolution refusal.
- `mise run test` and `mise run check:sync` (seed 1, 101 turn hashes,
  `e0dc247fe43b2334`) pass on both; `mise run test:e2e` and `mise run test:verify` pass
  on `b15abb75`.

#### Still Slow, Ranked

1. **City commerce rebuilt within a read span**: the civic review's economy status is
   about 5 ms and 2.7 MB a review at s550, three quarters of `ai:civics`, because
   `CityCommerce.Read` (by way of `CityYields.Calculate`, as far as the probes reached)
   builds each city's result again on every call, warm or not. Memoising it within a
   span would serve the economy planner's forecast and every other reader of city
   commerce too.
2. **Candidate validation**: still 63 MiB over new8, about 1.9 KB a cabinet: the
   proposed cabinet's sorted copy and the requirement evaluators' failure strings, which
   their contract (`IRequirementEvaluator.Evaluate` returns the explanation) builds even
   when only success is asked.
3. **The corporation valuer's prospects** (47 MiB over new8), once per weighing.
4. **The diplomacy and corporation valuers' table per segment**: built once per review;
   keeping them across reviews needs a read declaration for contacts, civics and
   branches.

______________________________________________________________________

### Pass 37: City Work Choice and Growth (Cheaper Plot and City Answers)

- **Date**: 2026-12-03
- **Commits**: `ecd39bfe` (plot yields), `c24fed1c` (city answers once per read scope),
  `4261ef5a` (work radius once per choice), `a2c39d4d` (mod versions), then this
  documentation

This pass takes the city work choice and growth: `ai:citizens`, `cities:growth`,
`cities:assign_work` and `SetCityAssignmentsCommand` (applied inside the planner). The
first three allocated about 1.4 GiB of the 5.2 GiB in the 8-player game. Each city
chooses its worked plots about three times a turn: in `cities:assign_work`, after
growth, and when the citizen planner's automatic command is applied. Each choice
computes the full yield of every plot in the city's radius, and each city yield computes
its worked plots again. Most of a plot yield's allocation was bookkeeping no caller
reads. In the late game, city yields and wellbeing were also rebuilt on every ask inside
one read span, and they built source names for lines they never wrote. Pass 36 found the
same rebuild under `ai:civics`, so memoising city yields was taken here as well. The
game makes the same choices as before, with about a quarter less allocation. Every final
state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base `fb6fc2de` (the merge of Pass 36); final `a2c39d4d`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.

- **Saves**: s450 and s550, the seed 3, 4-player saves at turns 451 and 551, loaded with
  `--load SAVE --force` (the final tree bumps five mod versions).

- **Reference hashes**: taken on the base build, and all match on the final build:

  | Run                                                         | Hash                                    |
  | :---------------------------------------------------------- | :-------------------------------------- |
  | new8 (seed 5, 8 players, 150 turns)                         | `fcacd17546e183f6`                      |
  | s450 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `eb87e3047d0640fe`                      |
  | s550 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `d1082481e02b0b5a`                      |
  | s550 + 2 / s450 + 4 (the verification runs)                 | `0be53e80e9eea083` / `539d3b0ab3da63b6` |
  | Medieval start (seed 7, 6 players, 150 turns)               | `3f9fd3d23e112b75`                      |
  | Industrial start (seed 5, 4 players, 120 turns)             | `97ac31795a854b73`                      |

  These are the hashes Passes 34 and 36 recorded.

- **Probes** (temporary, never committed): profiler scopes around a work choice and its
  candidates, each plot yield, its modifier source loop, each source by type, its
  thresholds and its final ledger, each city yield with its plots, global sea changes,
  specialists and city ledger, each wellbeing with its city ledger, and growth's
  calculation and work choice.

- **Load**: other agents ran Ariel games throughout, at load averages of 12 to 25 on 12
  cores. Raw times swung up to threefold between identical runs, so the tables lead with
  allocation and with the quietest pair of runs.

#### Where the Time Went

new8 on the merged tree before Pass 36, probed, summed over the whole game:

| Probe                                |        Calls |             MiB | Notes                                                                          |
| :----------------------------------- | -----------: | --------------: | :----------------------------------------------------------------------------- |
| Plot yield                           |      162,893 |           1,168 | about 7 KB each, of 5,682 MiB in the game                                      |
| Its modifier sources                 |      166,788 |             591 | 72 B of it per source is a fresh context                                       |
| Its thresholds                       |      166,788 |             329 | a ledger snapshot and a key concatenated per line                              |
| Its final ledger                     |      166,788 |              93 | read by no hot caller                                                          |
| Civic, trait and religion plot paths | 166,788 each | 130 to 150 each | sorted civics and traits per call; religion looked up the state religion first |
| Work choice                          |       10,292 |             886 | candidates 726 MiB, nearly all plot yields                                     |
| City yield                           |       26,160 |           1,175 | nested: its plots and its city ledger                                          |
| Wellbeing                            |       27,357 |             512 | about 19 KB each                                                               |

- **Who asks for plot yields**: almost all are work choices (about 15 plots each) and
  the worked plots of city yields. The worker planner caches its own.
- **The late game** (s550 + 8, probed): city yields took 3,247 calls at about 1 ms and
  311 KB each. Of that, the worked plots took 738 MiB over 8 turns:
  - each running building built its sea and river source names for every worked plot,
    though few buildings change either: about 36 buildings, 2 names, 20 plots;
  - each water plot walked and sorted every city the owner has and named every
    building's global sea change: 250 MiB over 8 turns;
  - `Specialists.Contribute` built a ledger snapshot of the whole city calculation for
    each specialist, and a source name for each building and specialist pair.
- **Wellbeing** at s550 spent about half its time in its own lines rather than the city
  ledger: a ledger snapshot of the city calculation, a sort of the owner's cities to
  count them, three-part key concatenation per line, and a set of every city and unit
  owner, built for each city whose plot holds any culture.
- **Repeated asks inside one scope**: no city answer was kept within a read span or
  epoch. The economy's forecasts asked yields of every city again for each forecast
  (Pass 36 measured about 170 µs and 190 KB a city), and the citizen planner asked
  wellbeing again after the economy had.

#### What Was Built

1. **Cheaper plot yields** (`ecd39bfe`), World 1.27.0, Government 2.11.0, Peoples
   1.16.0, Religion 2.19.0:
   - The thresholds scan the sink's lines once under three constant keys.
   - One modifier context serves every source of a plot calculation.
   - `PlotYieldResult` builds its ledger on first read, from the finished sink. It keeps
     its public shape and constructor; no hot caller reads the ledger.
   - `PeoplesService.Traits` keeps each leader's sorted traits per content database.
     `CivicEffects` sorts held civics in one array. `ReligionEffects` returns before the
     state religion when the calculation has no city.
2. **City answers once per read scope** (`c24fed1c`), Cities 1.52.0:
   - `CityReadScope` keeps each city's yields, wellbeing and growth for the scope. The
     scope lives only inside one read-only query, span or epoch, never across a write,
     and the results are immutable records. Scopes are per thread and per simulation, so
     speculative forks share nothing.
   - City yields build a building's sea or river source name only for a non-zero change,
     and gather the owner's global sea changes once per calculation.
   - `Specialists.Contribute` picks the specialist change lines once without a ledger
     snapshot (nothing it adds is one), and names a building's specialist line only when
     it writes one. A zero commerce vector is still added, since adding it can widen the
     sink's commerce layout.
   - Wellbeing reads the city sink's lines directly, counts the owner's cities without
     sorting, uses constant keys, and asks whether a player is alive only for a foreign
     player with culture on the city plot, in the same player order.
3. **The work radius once per choice** (`4261ef5a`): the centre and radius are measured
   once per candidates, prune and validate call, the governor weights once per choice,
   and the candidates are value structs sorted in place by score, plot, then specialist.
   Plots are distinct and repeated specialist slots are alike, so the order is total and
   the unstable sort picks the same citizens.
4. **Mod versions** (`a2c39d4d`).

#### Results

Profiler on, `DOTNET_TC_CallCountingDelayMs=0`. The saves ran alternately (base, final,
final, base), 8 turns each, figures per turn over the last 6 turns. Raw times are from
the quietest pair (base run 1 at load 12, final run 3 at load 19); the other pair ran at
loads near 20 with times two to three times higher on both trees. Allocation agreed
within 3% across all four runs of each save.

| Subject                                                             |                   Base |                  Final |             Change |
| :------------------------------------------------------------------ | ---------------------: | ---------------------: | -----------------: |
| s550, allocation per turn                                           |          327 / 332 MiB |          231 / 238 MiB |               −29% |
| s550, wall per turn (quietest pair)                                 |                 505 ms |                 447 ms |               −11% |
| s550, `cities:growth`                                               |      27.7 ms, 27.7 MiB |      21.4 ms, 15.5 MiB |   −23%, −44% alloc |
| s550, `cities:assign_work`                                          |      31.0 ms, 20.4 MiB |      26.8 ms, 16.5 MiB |   −14%, −19% alloc |
| s550, `ai:citizens`                                                 |      34.7 ms, 20.5 MiB |      27.0 ms, 15.0 MiB |   −22%, −27% alloc |
| s550, `SetCityAssignmentsCommand`                                   |       13.3 ms, 9.6 MiB |        8.3 ms, 5.1 MiB |   −38%, −47% alloc |
| s550, `ai:economy`                                                  |      30.7 ms, 25.7 MiB |      20.6 ms, 10.4 MiB |   −33%, −60% alloc |
| s550, `ai:civics`                                                   |      38.4 ms, 23.6 MiB |      32.6 ms, 15.4 MiB |   −15%, −35% alloc |
| s550, `economy:gold` / `cities:production` / `cities:culture` alloc | 13.1 / 16.4 / 11.1 MiB |    5.5 / 9.8 / 4.4 MiB | −58% / −40% / −60% |
| s450, allocation per turn                                           |          240 / 242 MiB |          166 / 168 MiB |               −31% |
| s450, `cities:growth` / `assign_work` / `ai:citizens` alloc         | 22.5 / 16.4 / 18.4 MiB | 13.1 / 12.6 / 12.3 MiB | −42% / −23% / −33% |

The new8 game, one run each at loads 14.5 and 12.9, whole game:

| Subject                                                       |                Base |              Final |             Change |
| :------------------------------------------------------------ | ------------------: | -----------------: | -----------------: |
| Profiled time                                                 |              17.7 s |             15.7 s |               −11% |
| Allocation                                                    |           5,157 MiB |          3,969 MiB |               −23% |
| `ai:citizens`                                                 |   1,067 ms, 553 MiB |    795 ms, 362 MiB |   −25%, −35% alloc |
| `cities:growth`                                               |     729 ms, 497 MiB |    564 ms, 312 MiB |   −23%, −37% alloc |
| `cities:assign_work`                                          |     621 ms, 316 MiB |    498 ms, 204 MiB |   −20%, −35% alloc |
| `SetCityAssignmentsCommand`                                   |     492 ms, 313 MiB |    343 ms, 167 MiB |   −30%, −47% alloc |
| `ai:economy`                                                  |     807 ms, 358 MiB |    569 ms, 172 MiB |   −29%, −52% alloc |
| `ai:civics`                                                   |   1,235 ms, 412 MiB |  1,184 ms, 339 MiB |    −4%, −18% alloc |
| `economy:gold` / `cities:production` / `cities:culture` alloc | 215 / 252 / 164 MiB | 149 / 163 / 99 MiB | −31% / −35% / −40% |

`modifiers:collect` moved little (691 to 610 MiB in new8, 85 to 82 MiB a turn at s550):
its stale recomputes are now the larger part of what a work choice costs.

#### Rejected and Not Built

- **Kept plot yields** (a `KeptQuery` per player and plot): the comment on
  `ModifierSink.Kept` records plot calculations being kept and dropped once. A plot
  yield reads techs, plot owners through irrigation, and every plot source, and the
  writes between a city's three choices a turn (research, borders, moves) touch most of
  them. Not built without a counterfactual first.
- **Skipping the planner's automatic assignment** when it would repeat growth's: its
  inputs (wellbeing, blockades, other cities' worked plots, ownership) can change
  between the two, and proving they did not is a kept answer over the whole work area.
- **Passing growth's or the planner's wellbeing into the work choice**: the choice
  clears the worked plots and specialists before it reads wellbeing, and wellbeing reads
  specialists, so the earlier value is not provably the same.
- **Skipping sources that do not contribute to plots** through the `ContributesTo`
  table: eight sources declare no plot contribution, but after the shared context they
  cost almost nothing (about 0.1 µs each), and the declarations are not verified for
  plots today.
- **Instance scratch buffers** in the work choice: the rules services are shared by all
  fork threads, so the buffers would be shared mutable state.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on both saves.
- Each run alone, under a 10 GiB memory cap: `--verify-modifier-cache` on s550 + 2, s450
  \+ 4 and s550 + 2 with `--waves max`, and `--verify-read-epochs` on s550 + 2 and s450 +
  4\. Every run ends on its reference hash.
- New tests:
  - a financial leader's commerce threshold adds its extra commerce from the threshold
    on, with the trait's threshold line and the extra yield line in the ledger;
  - inside one read span each city answer is the same instance, and after it a
    population change and a new work assignment are seen.
- `mise run test`, `mise run check:sync`, `mise run test:e2e` and `mise run test:verify`
  pass, as does `mise run test:worldgen` (plot yields are World code). One loaded run of
  `mise run test` had a single `Ariel.Tests` failure that was not captured; the suite
  passed on every run since, alone and in full.

#### Still Slow, Ranked

At s550 on the final tree, per turn:

1. **Stale city ledgers**: the first ask of a city's ledger in each system pays its
   `BuildingEffects` recompute (Pass 34 item 1). `cities:assign_work` and the citizen
   planner are where many of these land.
2. **Plot yields in the work choice**: about three choices per city per turn, each
   weighing every plot of the radius in full. A kept plot yield needs the counterfactual
   above.
3. **Wellbeing**: still about 300 µs a call of its own at s550, in its modifier lines,
   specialists and environment scan.
4. **City yields across spans**: probed at s550 + 8 on the final tree, the economy's
   `CityCommerce.Read` ran 1,909 times in 8 turns at about 450 µs and 133 KB each, about
   as much as a city yield computed afresh (2,888 of those, 490 µs each). The read-scope
   memo removes repeats inside one span or epoch, but most of these reads fall in
   separate spans, so `ai:civics` and `ai:economy` still pay a full city yield for most
   of them. Keeping city yields across writes (a `KeptQuery` over the city ledger,
   worked plots and plot yields, with verification) is the next step.

______________________________________________________________________

### Pass 38: Unit Calculations and the Military Planner's Remainder

- **Date**: 2026-12-03
- **Commits**: `30829fd2` (shared trait lists and trait promotion keys), `4bf079a5`
  (cheaper unit sources), `b63347ca` (no epoch copy outside an epoch), `8e2d7f4c` (trait
  lists per content database, and their test), `4671df03` (mod versions), then the
  documentation

This pass takes unit calculations, which Passes 26, 27, 29, 30 and 34 list as never
kept, and what remains of `ai:military`. A unit calculation is repeated far more often
than it changes: 72% of them return exactly the lines the same unit's last calculation
did in the same kernel call. Keeping them across writes was built and measured: on
stamps it serves a fifth of the calculations at best, and it saved no allocation and no
time, so it was not kept. What did pay was making every calculation cheaper. The
building source no longer opens a city read scope for a unit, the leader's traits and
each trait's free promotion keys are built once, and the civic and religion sources stop
allocating to sort what they test. Those last changes reach city calculations too.
Allocation falls by 6% at s450 and s550 and by 10% over whole games. `ai:military`
allocates 14 to 19% less, but its time is mostly moves, path searches and the campaign
review's economy, which this pass leaves alone. Every final state is byte-identical to
the base tree.

#### Method, Saves and Hashes

- **Builds**: base `fb6fc2de` (Passes 31 to 36 merged); final `4671df03`. A third build
  at `30829fd2` (the trait lists alone) attributes the whole-game gain. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.

- **Saves**: s450 and s550 as in Pass 34, loaded with `--load SAVE --force`. The final
  tree bumps Peoples to 1.16.0, Cities to 1.52.0, Government to 2.11.0 and Religion to
  2.19.0.

- **Reference hashes**: taken on the base build. All match on the final build and are
  the Pass 34 values:

  | Run                                                           | Hash                                    |
  | :------------------------------------------------------------ | :-------------------------------------- |
  | s550 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `d1082481e02b0b5a`                      |
  | s450 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `eb87e3047d0640fe`                      |
  | s550 + 2 / s450 + 4 (the verification runs)                   | `0be53e80e9eea083` / `539d3b0ab3da63b6` |
  | Seed 5, 8 players, 150 turns                                  | `fcacd17546e183f6`                      |
  | Seed 7, 6 players, 150 turns, medieval start                  | `3f9fd3d23e112b75`                      |
  | Seed 5, 4 players, 120 turns, industrial start                | `97ac31795a854b73`                      |

- **Probes** (temporary, never committed):

  - every unit calculation's time and allocation, split by the epoch it ran in and by
    source, with the calling method from a stack walk;
  - a counterfactual: for each unit calculation inside kernel work, whether the same
    unit had a calculation earlier in the same kernel call with the same lines, and
    whether a kept entry would have survived under two declarations. The writer that
    blocked a survivor was also recorded;
  - a phase tag around each step of `MilitaryPlanner.Plan` (`m:*`), the resting and
    naval steps (`r:*`, `w:*`), the campaign review's parts (`a:*`), every path search
    the planners issue (`mt:*`, tagged with the calling method and whether it found a
    path), and every command the AI issues, accepted or rejected with its reason.

- **Load**: other agents ran Ariel games throughout, at load averages of 3 to 20 on 12
  cores, so the probed milliseconds below are for proportion only, and the results lead
  with allocation.

#### Where the Time Went

**Unit calculations** at s550 + 8, base tree: 16,452 in 8 turns, about 2,050 a turn.
About 5,000 of them run in the rollover outside any read epoch (`UnitTurnSystem.Refresh`
asks each unit's maximum moves, 1.2 calculations a unit). The rest are the AI's:
`ExperienceNeeded` in both promotion passes (about 830 a turn), movement queries for
path searches (about 300), upgrade prices (about 95) and healing. Each source's
allocation over the 8 turns:

| Source                    |  MiB | Why                                                                  |
| :------------------------ | ---: | :------------------------------------------------------------------- |
| `BuildingMilitaryEffects` | 31.7 | a city read scope and a key concatenated per free promotion          |
| `TraitEffects`            | 19.1 | the leader's traits sorted again, each grant sorted and concatenated |
| `ReligionEffects`         | 18.7 | the state religion found, through sorted civics, before the city     |
| `CivicEffects`            | 13.1 | the held civics sorted through LINQ                                  |
| `BuildingEffects`         |  7.4 | a city read scope opened to add nothing to a unit                    |
| `PromotionEffects`        |  5.5 |                                                                      |
| `ScriptedWonderService`   |  4.9 |                                                                      |

**Would keeping pay?** The counterfactual, over the same 16,452 calculations:

- 4,101 were a unit's first calculation in its kernel call. Of the other 12,351, 11,845
  (72% of all) had exactly the lines of that unit's previous calculation, on the same
  plot.
- A kept entry that reads `military:units`, as an honest unit calculation must when it
  reads the unit's promotions, would have served 1,015 (6%). Every move, fortification
  and promotion writes that domain.
- A kept entry that declares units unread, with the unit's position pinned by the key,
  would have served 3,288 (20%). The rest were blocked by the first reveal of a move
  (2,193, through the building resource network that `BuildingMilitaryEffects` reads),
  undeclared mission and deal commands (1,479 and 1,477), the rollover (838) and state
  religion changes (205).

**The military planner** at s550 + 8, probed, on the base tree; the 8-player game for
comparison (both under load, so for proportion only):

| Phase                   | s550, ms over 8 turns | 8-player, ms over 150 turns | Notes                                                                  |
| :---------------------- | --------------------: | --------------------------: | :--------------------------------------------------------------------- |
| `ai:military`           |                   908 |                         920 |                                                                        |
| Resting units' moves    |                   339 |                          25 | 521 searches and moves at s550                                         |
| Navy                    |                   227 |                           4 | warships: exploring 59, ports 55, finding a transport 28               |
| Scouts and exploring    |                     2 |                         322 | 694 of the explorers' 1,486 searches find no path                      |
| Attack                  |                   143 |                         141 | the campaign review's economy is 113 of it at s550                     |
| Garrisons               |                    21 |                         134 |                                                                        |
| Upgrades                |                    37 |                         112 | 3,451 rejected in the 8-player game, 3,393 for want of a training city |
| Promotions, both passes |                    73 |                          86 | unit calculations                                                      |

- **The campaign review's economy**: each review digests the player's economy status,
  whose net gold needs `PlayerEconomy`. At s550 that is 2.8 ms and 1.6 MiB a review, 40
  reviews in 8 turns: 64 MiB, about a third of `ai:military`'s allocation there. Its
  cost is city yields and commerce.
- **Rejected upgrades** are rejected for "No eligible nearby training city" (3,393 of
  3,451 in the 8-player game). Finding that out is the validation itself: the production
  check of every city within three plots. An `UpgradeUnitCommand` names no plot, so a
  rejected one adds nothing to the speculative waves' footprint; dropping it would be
  sound, but only a second validation could tell which to drop.
- **Fruitless searches**: the explorers' failed searches flood what the unit can reach,
  about 140 µs each, 99 ms over the 8-player game. The segment already remembers a
  failed flood's reach for the same unit.

#### What Was Built

1. **Shared trait lists and trait promotion keys** (`30829fd2`, `8e2d7f4c`), Peoples
   1.16.0:
   - `PeoplesService.Traits` returns each leader definition's traits in id order from a
     table per content database, since the lists hold that database's trait definitions.
     Every calculation of every scope asks them, city calculations included.
   - `TraitEffects` looks up a unit's combat type in a per-trait table of free promotion
     keys, built in promotion id order once per grant that names the type: the lines and
     their order are those of the loop it replaced.
2. **Cheaper unit sources** (`4bf079a5`), Cities 1.52.0, Government 2.11.0, Religion
   2.19.0:
   - `BuildingEffects.ContributesTo` names city and player calculations, so unit and
     team calculations no longer ask it. Only player-scope readers derive declarations
     from the sources of a scope (`UnreadThroughCalculation`, in Corporations), so no
     declaration changes.
   - `BuildingMilitaryEffects` builds each building's free promotion key once.
   - `CivicEffects` sorts a copy of the held civic ids instead of an ordered LINQ query.
   - `ReligionEffects` finds the unit's city before the state religion and returns when
     there is none, and `ReligionData.StateReligion` tests the held civics unsorted,
     without a `HeldCivic` record per civic.
3. **No epoch copy outside an epoch** (`b63347ca`): `ModifierSink.Collect` copies a
   fresh sum for the read epoch only when one is open. The rollover's calculations run
   outside any epoch.
4. **Mod versions** (`4671df03`).

After the changes, over the 8-player game, the unit calculations' sources allocate 75
MiB, of which `BuildingMilitaryEffects` (28 MiB, its city read scope) and `CivicEffects`
(22 MiB, the sorted copy) are most.

#### Rejected and Not Built

- **Keeping unit calculations across writes** (measured, not built). The prototype kept
  a unit's calculation where it stands, keyed on the unit and its plot, with honest
  declarations: `PromotionEffects` and `CivicEffects` read units and were asked again
  after every move; the scripted wonders' unit effects became a source of their own that
  reads units, since a barbarian's border penalty looks at the units around it;
  `BuildingMilitaryEffects` declared the building seams' domains. Every hash matched on
  s550 + 8 and the 8-player game; it was not run under the verify switches. It reused
  2,875 more contributions a turn at s550 and changed nothing measurable: 310.5 and
  309.7 MiB a turn against 309.3 and 310.2 without it, 4.54 to 4.56 GiB against 4.54 to
  4.55 GiB over the 8-player game, and no faster in either. The sources it would spare
  are now cheap, and what stops reuse is undeclared writers, not unit moves. Pass 17
  measured the same.
- **Sharing one ledger within a planner**: within a read epoch the calculation is
  already shared. The repeats come after a command ends the epoch, where only a stamp
  can prove a ledger still good.
- **Skipping the upgrade price when an upgrade adds no strength**: exact, but a probe
  found no such option in 1,050 priced at s550.
- **Validating upgrades before issuing them**: the rejection costs the validation it
  would duplicate, and validation outside `TryApply` would skip the deferred turn work
  that runs before a command.
- **Keeping loaded transports per segment for warships**: about 0.16 ms a warship, and
  most warships move right after, which ends the segment.
- **The campaign review's economy**: needed for every review, since new goals store the
  digest; its cost is city yields, which another agent is working on.

#### Results

Base and final alternated (base, final, final, base). Per turn over the last 6 of 8
turns, profiler on; each cell gives both runs:

| Subject                               |              Base |             Final |       Change |
| :------------------------------------ | ----------------: | ----------------: | -----------: |
| s550, allocation per turn             | 331.1 / 330.4 MiB | 310.2 / 310.4 MiB |          −6% |
| s550, `ai:military` allocation        |          25.2 MiB |          21.6 MiB |         −14% |
| s550, `modifiers:collect` allocation  |   85.2 / 85.1 MiB |   78.8 / 78.9 MiB |          −7% |
| s550, wall per turn (load 2.9 to 3.1) |      498 / 655 ms |      480 / 560 ms | within noise |
| s450, allocation per turn             | 240.9 / 241.4 MiB | 224.7 / 224.6 MiB |          −7% |
| s450, `ai:military` allocation        |   14.2 / 14.1 MiB |          12.0 MiB |         −15% |

Whole games, profiler on. The 8-player game alternated base, traits only, final, final,
traits only, base at loads of 4.7 to 7.5; the medieval game base, final, final, base at
4.0 to 4.6:

| Game                                     |            Base |     Traits only |                   Final |
| :--------------------------------------- | --------------: | --------------: | ----------------------: |
| 8-player, allocation                     | 5.05 / 5.08 GiB | 4.87 / 4.87 GiB |  4.54 / 4.54 GiB (−10%) |
| 8-player, `modifiers:collect` allocation |   701 / 713 MiB |   634 / 637 MiB |    531 / 532 MiB (−25%) |
| 8-player, `ai:military` allocation       |   339 / 340 MiB |   311 / 312 MiB |          275 MiB (−19%) |
| 8-player, `ai:military` share of wall    |      8.0 / 8.5% |      8.5 / 8.3% |              8.4 / 8.3% |
| 8-player, wall                           | 10.10 / 11.84 s | 11.29 / 11.78 s |         11.75 / 11.53 s |
| Medieval, allocation                     | 8.16 / 8.17 GiB |                 | 7.40 / 7.38 GiB (−9.5%) |
| Medieval, `ai:military` allocation       |         502 MiB |                 |    412 / 409 MiB (−18%) |
| Medieval, wall                           | 16.59 / 14.14 s |                 |         15.96 / 14.68 s |

The trait lists alone give about a third of the whole-game saving. The 8-player wall
times followed the falling load (the first base run was the quietest) and show no change
either way; `ai:military`'s share of the wall is flat. Its time is moves, path searches
and the review's economy, which this pass did not change.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on both saves.
- Each run alone, under a 10 GiB memory cap
  (`systemd-run --user --scope -p MemoryMax=10G`): `--verify-modifier-cache` on s550 +
  2, s550 + 2 with `--waves max` and s450 + 4, and `--verify-read-epochs` on s550 + 2
  and s450 + 4. Under the first, `BuildingEffects` is still asked for every unit and
  team calculation it is now skipped for, and added nothing.
- New test: `GovernmentPeoplesTests` adds every leader in content as a player and checks
  its shared trait list against its sorted definition, and each combat type's free
  promotion lines against the per-grant loop they replaced.
- `mise run test`, `mise run check:sync` (seed 1, 101 turn hashes, `e0dc247fe43b2334`),
  `mise run test:e2e` and `mise run test:verify` pass.

#### Still Slow, Ranked

1. **The campaign review's economy**: 2.8 ms and 1.6 MiB a review at s550, about a third
   of `ai:military`'s allocation there, and the same economy status that Pass 36 found
   behind three quarters of `ai:civics`. Memoising city yields or commerce would serve
   both.
2. **Moves and path searches**: resting units' moves at s550 and scouting in the
   8-player game are the largest phases. A move costs its sight and contacts (Pass 31)
   and the command; the explorers' failed searches are 99 ms over the 8-player game.
3. **Rejected upgrades**: 3,451 in the 8-player game, 3,393 of them for want of a
   training city, each found by a production check of every city within three plots. A
   cheaper necessary condition for a training city (the team knows the unit's
   technology) could skip most of them, with a test that it never skips an upgrade
   validation would accept.
4. **Unit calculations' remaining sources**: `BuildingMilitaryEffects`' city read scope
   outside an epoch, and `CivicEffects`' sorted copy, about 50 MiB over the 8-player
   game. Keeping is not the lever (above); undeclared mission and deal commands are what
   block reuse of every kind.

______________________________________________________________________

### Pass 39: Kept Plot Yields (City Yields Measured, Not Kept)

- **Date**: 2026-12-03
- **Commits**: `3188c7a7` (plot calculations ask only plot sources), `99975fe6` (kept
  plot yields), `fd367a25` (mod versions), then this documentation

This pass takes item 4 of the Pass 37 list: city yields rebuilt across read spans, under
`CityCommerce.Read`, `PlayerEconomy` and the planners built on them. The plan was a
`KeptQuery` over whole city yields. A probe found that 89% of city yield recomputes do
return the same answer, but a whole city yield carries the full city ledger, and that
ledger honestly reads units, other cities' sizes and the treasury, which the game writes
between nearly every pair of reads. The honest ceiling is 4 to 21% of recomputes, and
none of `ai:civics`'s. So whole city yields, and the player economy above them, are not
kept; the measurements are below. One level down the picture is different: 70% of plot
yield computations follow only writes that no part of a plot calculation reads. A
player's yields of a plot are now a kept answer, under a plot-specific read declaration
that every part of the plot calculation makes. Every final state is byte-identical to
the base tree.

#### Method, Saves and Hashes

- **Builds**: base `22c11764` (the merge of Pass 37); final `fd367a25`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.

- **Saves**: s450 and s550, the seed 3, 4-player saves at turns 451 and 551, loaded with
  `--load SAVE --force`.

- **Reference hashes**: taken on the base build, and all match on the final build:

  | Run                                                         | Hash                                    |
  | :---------------------------------------------------------- | :-------------------------------------- |
  | new8 (seed 5, 8 players, 150 turns)                         | `fcacd17546e183f6`                      |
  | s450 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `eb87e3047d0640fe`                      |
  | s550 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `d1082481e02b0b5a`                      |
  | s550 + 2 / s450 + 4 (the verification runs)                 | `0be53e80e9eea083` / `539d3b0ab3da63b6` |
  | Medieval start (seed 7, 6 players, 150 turns)               | `3f9fd3d23e112b75`                      |
  | Industrial start (seed 5, 4 players, 120 turns)             | `97ac31795a854b73`                      |

- **Probes** (temporary, never committed; the patch is kept in the scratch directory as
  `cityyields/probe.patch`):

  - the writer behind every write stamp, with its domains or the remainder, and a mark
    on a window that widened;
  - every city yield computed past the read-scope memo, with its caller, the open
    window, whether the answer equals the previous one for that city, whether the city's
    own worked plots, specialists, size and disorder changed, and the parts' cost
    (ledger, plots, specialists, the rest);
  - a simulated kept query for each of eight candidate declarations, at city level keyed
    by city (some also keyed by the city's own worked plots, specialists and size), and
    at plot level keyed by player and plot. Each counted hits, misses inside an open
    window, stale misses with the first writer standing in the way, and hits whose
    answer differed (none did, in any hypothesis);
  - `CityCommerce.Read`'s calls, time and allocation by caller.

- **Load**: other agents ran Ariel games throughout, at load averages of 10 to 28 on 12
  cores. The tables lead with counts and allocation.

#### Where the Time Went

s550 + 8 on the base tree, probed, over 8 turns:

| Probe                                     |  Calls |     Time | MiB | Notes                                                                                                     |
| :---------------------------------------- | -----: | -------: | --: | :-------------------------------------------------------------------------------------------------------- |
| City yield computed (past the scope memo) |  2,889 | 1,614 ms | 379 | 559 µs each probed                                                                                        |
| Its city ledger                           |  2,889 |   633 ms | 136 | kept contributions, recomputed when stale                                                                 |
| Its centre and worked plots               |  2,889 |   666 ms | 190 | one plot yield each                                                                                       |
| Its specialists, totals and ledger        |  2,889 |   293 ms |  53 |                                                                                                           |
| `CityCommerce.Read`                       |  1,909 |   850 ms | 255 | `ai:civics` 344 calls (89 MiB), `ai:economy` 344 (60), `economy:gold` 344 (29), `cities:culture` 318 (31) |
| Plot yield                                | 46,682 |   830 ms | 214 | 17.8 µs each; work choices and city yields ask most                                                       |

Of the city yields computed past the memo in turns 553 to 559 (2,326, the first two
turns left out), 2,100 equalled the previous answer for the same city. The repeated work
is real.

#### Why Whole City Yields Are Not Kept

A kept answer's reader may declare unread only what every rule it asks declares. A city
yield collects the whole city ledger, so its reader is bounded by every source that
contributes to cities. Today `CityConscript`, `GreatPeopleEffects`, `RevolutionService`
and `TradeEffects` declare nothing, and even with them declared, `CivicEffects` reads
the military units on the city's tile (military happiness) and every city size of the
owner (the largest-city civics), and `CorporationEffects` reads city sizes and the
treasury (branch maintenance and inflation). Those lines are part of the yield's ledger,
which `CityCommerce.Calculate` and `CityProduction` copy into their own.

Simulated kept queries over the 2,326 recomputes, per caller (hits, then misses inside
an open window):

| Declaration                                               | Honest today?                                                |        Hits | `ai:civics` | `ai:economy` | `ai:cities` |   `cities:growth` |
| :-------------------------------------------------------- | :----------------------------------------------------------- | ----------: | ----------: | -----------: | ----------: | ----------------: |
| H0: private domains only                                  | yes                                                          |     99 (4%) |           0 |           33 |          46 | 0 (275 in window) |
| H1: queue, culture, plot culture, production              | needs the four sources declared                              |   277 (12%) |           0 |           36 |         169 |           0 (275) |
| H6: H1 plus work, worked plots and specialists in the key | needs the four sources declared and an own-city key contract |   485 (21%) |           0 |           36 |         276 |           0 (275) |
| H3: also units, sight, treasury, anger and growth         | no: civics and corporations read them                        | 1,234 (53%) |           0 |          132 |         276 |               228 |

- **The writes in the way**, under H6: unit moves (447 misses), production (134, which
  writes the treasury), borders (134), commerce rates (80), promotions (40), and the
  deal, mission and war commands that write everything. Inside an open window, growth,
  gold and production write what a city yield reads while they run (784 misses).
- **`ai:civics` gets no hit under any declaration, H3 included.** Under H6 the first
  writer standing in front of each of its reads is the player's production step (134,
  which writes the treasury), its border step (132, which widens when a plot changes
  owner), commerce rates (14) or a move (9). Under H3 it is a completion (194, which
  widens), then borders, religion's city turns, the government timers and research. The
  per-player turn chain always runs between the previous ask of a city and the civic
  review's, and Pass 27 found the chain's widenings unavoidable, so nothing kept can
  serve these reads.
- **What the honest ceiling would buy**: H6's 485 hits at about 330 µs each, probed (a
  city yield less its plot yields), come to about 160 ms over the 7 probed turns, some
  20 ms a turn. They need a new kind of declaration (reads of work only through the
  context city's own fields) on four sources, plus an audit of them. Not built.
- **A kept player economy** sits on city commerce for every city and inherits all of the
  above; Pass 22 measured it before and found one reuse a turn. Not built.

#### What Was Built

1. **Plot calculations ask only plot sources** (`3188c7a7`). A plot's yields asked every
   modifier source, including the city-only ones, so no plot answer could depend on
   fewer than all of them.
   - `ModifierSink.AddSources` asks every source that contributes to the context's scope
     (`IModifierSource.ContributesTo`). Under `VerifyWrites` it asks the skipped ones
     too and throws if one adds a line, as `Collect` does.
   - `BuildingEffects`, `ReligionEffects` and `ScriptedWonderService` add nothing to
     plots and now say so.
   - The skipped sources all return before adding anything for a plot, so every plot's
     lines and their order are unchanged.
2. **Kept plot yields** (`99975fe6`):
   - `IPlotStateReader` (Core) says what a part of a plot calculation never reads there:
     a source that contributes to plots, a finalizer, or irrigation. `IStateReader`
     covers only the kept city, player and team calculations, and a plot path reads less
     than a city one. `CivicEffects` reads units and city sizes for cities, not for
     plots, and declaring it per scope is what lets moves leave plot yields standing
     (37% of plot computations would be kept under today's city declarations, against
     70%).
   - `WorldStateDomains.NeverReadByPlotYields`: a turn's tallies, units, sight, worker
     orders and reveals.
   - `PlotYieldService.Calculate` keeps its answer per player and plot in a `KeptQuery`
     whose reader declares that list as far as every plot source, finalizer and water
     service declares it (`StateDomainRegistry.UnreadByAll` now takes a declaration
     selector). A part that declares nothing leaves only the private domains. Kept
     results are compared by yields and ledger lines under `VerifyWrites`. Worker
     previews of a proposed plot are never kept.
   - The parts, by inspection of their plot paths: `WaterService` (plots, the cities on
     them, techs), `TimerModifiers` (stored timers and the turn), `CivicEffects` (held
     civics and the plot's improvement), `TraitEffects` (the leader's traits and the
     improvement) and the golden age finalizer (golden age turns).
   - Forks are separate simulations with their own kept answers, so speculative waves
     share nothing.
3. **Mod versions** (`fd367a25`): World 1.28.0, Cities 1.53.0, Government 2.12.0,
   Peoples 1.17.0, Religion 2.20.0, Scripted Wonders 2.10.0, Great People 3.15.0.

The plot probe, over s550 + 8 (46,682 plot yields):

| Declaration                                   |         Hits |  Stale | In a window | Cold |
| :-------------------------------------------- | -----------: | -----: | ----------: | ---: |
| Today's city declarations of the plot sources | 17,285 (37%) | 20,601 |       8,196 |  600 |
| Tallies, units, sight, worker orders          | 31,008 (66%) | 14,750 |         324 |  600 |
| The same and reveals (built)                  | 32,589 (70%) | 13,169 |         324 |  600 |

The stale misses that remain follow writers that widen to everything: completions,
border changes, discoveries, missions and deals. Most of them change nothing a plot
yield reads; a narrower widening there is the lever left (whether those recomputes
returned the same yields was not recorded).

#### Results

Profiler on, `DOTNET_TC_CallCountingDelayMs=0`. The saves ran alternately (base, final,
final, base), 8 turns each, figures per turn over the last 6 turns, at load averages of
10 to 14. Allocation agreed within 1% across the runs of each save; wall time did not
(the last s450 pair ran at about twice the time of the first on both trees).

| Subject                                                                     |                 Base |                Final |             Change |
| :-------------------------------------------------------------------------- | -------------------: | -------------------: | -----------------: |
| s550, allocation per turn                                                   |    236.7 / 236.8 MiB |    218.3 / 218.8 MiB |                −8% |
| s550, wall per turn                                                         |         594 / 620 ms |         600 / 609 ms |    none measurable |
| s550, `cities:growth` alloc                                                 |             15.4 MiB |             11.3 MiB |               −27% |
| s550, `ai:citizens` / `ai:economy` alloc                                    |      15.0 / 10.4 MiB |       13.1 / 8.8 MiB |        −13% / −15% |
| s550, `SetCityAssignmentsCommand` / `economy:gold` / `cities:culture` alloc |  5.1 / 5.5 / 4.4 MiB |  3.6 / 3.7 / 2.5 MiB | −29% / −33% / −43% |
| s550, `ai:civics` / `cities:assign_work` alloc                              |      15.4 / 16.5 MiB |      15.5 / 16.6 MiB |               none |
| s550, `CityCommerce.Read` (probed, 8 turns)                                 | 1,909 calls, 255 MiB | 1,909 calls, 190 MiB |               −25% |
| s450, allocation per turn                                                   |    168.4 / 166.2 MiB |    153.2 / 152.2 MiB |                −9% |
| s450, wall per turn (first pair, load 11)                                   |               586 ms |               552 ms |  −6%, not repeated |
| new8, allocation (whole game, one run each)                                 |            3,962 MiB |            3,808 MiB |                −4% |

`ai:civics` and `cities:assign_work` do not move: each reads right after a stretch that
widens (the player's turn chain, and the rollover with its map systems), so their plot
yields are stale anyway, as their city yields are. The gain is in the readers that
follow other readers within a player's turn: growth after work assignment, the citizen
and economy planners, and the assignments the citizen planner applies. new8's two runs
differed by a factor of two in wall time at loads 14 and 16, so only its allocation is
given.

#### Rejected and Not Built

- **A kept whole city yield**: see "Why Whole City Yields Are Not Kept". The honest
  ceiling is H1 or H6, at most about 20 ms a turn at s550, with no `ai:civics` hit.
- **A city yield without the full ledger**, so that its reader could declare less: the
  ledger is part of the answer, copied into commerce and production results, and the
  explanation screens show it.
- **Per-city keys for work and growth** (H3's 53%): civics' largest-city rule reads
  every city size of the owner, so one city's growth changes another's yield, and the
  key cannot name it. Owner or city stamps need the read recorder Pass 28 describes.
- **A kept player economy**: built on city commerce for every city, with the same
  readers.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on both saves.
- Each run alone, under a 10 GiB memory cap: `--verify-modifier-cache` on s550 + 2, s450
  \+ 4, s550 + 2 with `--waves max` and over the whole industrial start, and
  `--verify-read-epochs` on s550 + 2 and s450 + 4. Every run ends on its reference hash.
  Under `--verify-modifier-cache` every reused plot yield was computed again and
  compared, and every plot calculation asked its skipped sources.
- New tests:
  - a kept plot yield survives move, reveal, production, growth and work windows under
    verification, is per player, follows a feature an undeclared window writes, and is
    forgotten with the kernel span (it fails if irrigation declares nothing);
  - a calculation that adds its sources itself skips a city-only source, verification
    asks it, and catches one that adds to plots;
  - plot declarations combine as reader declarations do.
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:verify`
  and `mise run test:worldgen` pass.
- **Resting on inspection**: the five plot declarations are checked by verification only
  where the runs exercise them. Irrigation carriers and civic and trait improvement
  changes are common in the late saves. Plot timers (from events) and the golden age
  finalizer were not confirmed to occur in any verified run; their plot paths read only
  the stored timers and the turn, and the player's golden age turns, all in the
  remainder.

#### Still Slow, Ranked

At s550 on the final tree, per turn:

1. **The first city reads after a widening stretch**: `ai:civics`'s economy status, and
   `cities:assign_work`'s work choices, come right after the player's chain or the
   rollover, so their city ledgers and plot yields are stale and kept answers cannot
   help. The lever is a cheaper recompute (Pass 34 item 1), or narrower widenings in the
   chain (completions, borders), which Passes 27 and 28 measured.
2. **`CityCommerce.Read`**: still about 100 KB a call. On the base tree the city ledger
   took about 47 KB of a city yield and the specialists about 10 KB; the final tree's
   split was not probed. `ai:civics`'s reads did not get cheaper (89 and 90 MiB over 8
   turns), since their plot yields are stale too.
3. **Irrigation**: `WaterService.IsIrrigated` allocates a `bool` array the size of the
   map per call. Kept plot yields ask it less often, but each miss still pays it.
4. **The four undeclared city sources** (conscription, great people, revolution, trade):
   any kept answer that collects a city ledger is bounded by them.

______________________________________________________________________

### Pass 40: Doomed AI Work (Searches and Commands Bound to Fail)

- **Date**: 2026-12-03
- **Commits**: `468f8405` (refuse a goal the unit may not enter), `85bd212d` (upgrades
  the team lacks the technology for), `f3203ec0` (loaded transports in one pass),
  `ca28d8c7` (agreements and spy missions validated first), `24fd83ce` (mod versions),
  then the documentation

This pass takes AI work that cannot succeed: path searches that flood everything a unit
can reach to find no path, and commands the rules refuse. Pass 38 counted both. A probe
of the 8-player game and s550 found which refusals are common and why. Almost every
failed flood had a goal the unit may not stand on, mostly a revealed peak an explorer
was sent to. Almost every refused upgrade was to a unit whose technology the team lacks.
The pathfinder now refuses such goals before searching. The military planner skips such
upgrades before pricing them, through a test the rules expose that is false only when
validation must refuse. The diplomacy and espionage planners ask a command's own
validation before issuing it, which keeps the read epoch a refused command would end.
Every final state is byte-identical to the base tree. Failed floods fall by two thirds
in the 8-player game and by 85% at s550, refused commands by 79% and 43%, and
`ai:military` allocates 18% less over the 8-player game. Wall time is within noise under
the load other agents put on the machine.

#### Method, Saves and Hashes

- **Builds**: base `25d4b7fe` (Passes 31 to 38 merged); final `24fd83ce`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.
- **Saves**: s450 and s550 as in Pass 34, loaded with `--load SAVE --force`. The final
  tree bumps Military to 1.43.0, AI to 1.25.0 and Espionage to 5.6.0.
- **Reference hashes**: the final build matches the Pass 38 values for every run (the
  base build was rerun for s550 + 8, s450 + 8 and the 8-player game, and matched too):
  s550 + 8 `d1082481e02b0b5a` and s450 + 8 `eb87e3047d0640fe` (each also with
  `--waves max` and with `DOTNET_PROCESSOR_COUNT=1`), the 8-player game
  `fcacd17546e183f6`, the medieval start `3f9fd3d23e112b75`, the industrial start
  `97ac31795a854b73`, and the verification runs s550 + 2 `0be53e80e9eea083` and s450 + 4
  `539d3b0ab3da63b6`.
- **Probes** (temporary, never committed): every command an AI planner issues through
  `AiContext.Issue`, accepted or refused, with its reason (the only other direct
  `TryApply` in the AI and the mods is a barbarian ship pillaging fishing boats, a turn
  system's); every path search, tagged by the calling phase and, when it failed, by how
  (another landmass, a refused attack, a goal whose own entry refuses, or a flood); the
  failure lines of the city production check behind each refused upgrade; each resting
  unit's move, with its distance, path length and whether the unit moved or had searched
  the same goal from the same plot before; and the warship and transport steps of the
  naval planner.
- **Load**: other agents ran Ariel games throughout, at load averages of 6 to 14 on 12
  cores. Probed milliseconds are for proportion only, and the results lead with counts
  and allocation.

#### Where the Waste Was

**Refused commands**, base tree:

| Command and reason                                                            | 8-player game | s550 + 8 |
| :---------------------------------------------------------------------------- | ------------: | -------: |
| `UpgradeUnitCommand`: no eligible nearby training city                        |         3,393 |      486 |
| `UpgradeUnitCommand`: no moves left                                           |            58 |       22 |
| `SignOpenBordersCommand`: neither team has the enabling technology            |           333 |        0 |
| `RangedStrikeCommand`: target out of range, or none                           |           261 |       20 |
| `FoundCityWithSettlerCommand`: too close to a city, or bad terrain            |           215 |       16 |
| `SetUnitActivityCommand`: the unit cannot fortify                             |            87 |      141 |
| `PerformMissionCommand`: insufficient espionage points, or the city in revolt |             0 |       67 |
| Others (peace too recent, production already queued, puppets)                 |            31 |       22 |

The refused upgrades cost about 0.1 ms each, probed, and the open borders and spy
missions 0.17 and 0.6 ms. The rest cost a few microseconds each, 10 ms in all.

**Why upgrades fail**: the production check of the unit's own city for the target, at
each refusal for want of a training city. In the 8-player game 3,087 of 3,393 named a
technology the team lacks (bronze working, metal casting, archery, feudalism,
engineering and others), and 306 only a connected resource. At s550, 240 of 486 named a
technology and 246 only a resource (copper, iron, obsidian, horses). The planner prices
every candidate before issuing it, so a refused upgrade also costs its price, a unit
calculation.

**Failed path searches**, base tree. Each search that failed was classified by the
goal's own entry for the unit and by whether any neighbour could step onto it:

| Caller and cause                                                           | 8-player game | s550 + 8 |
| :------------------------------------------------------------------------- | ------------: | -------: |
| Explorers: a peak or an enemy on the goal (it refuses entry)               |           150 |        0 |
| Naval explorers: wrong domain, a terrain technology, an impassable feature |             0 |       51 |
| Other moves: closed borders, an enemy on the goal                          |             0 |        8 |
| Explorers: the goal enterable but walled off                               |            78 |        4 |
| Warships: the goal enterable but walled off                                |             0 |        2 |
| Refused afterwards from the unit's remembered reach                        |           542 |      164 |

Floods into peaks were 509 of the 543 probed milliseconds the explorers' failed floods
took in the 8-player game. The remembered reach (Pass 30) caught later goals of the same
unit cheaply once one flood had failed.

**Finding a transport to escort**: each warship asked `CargoUnits` of every transport
the player owns, and each call scans every unit in the world: 176 calls at s550 and 71
ms, probed.

**Resting units' moves** at s550: 521 searches in 8 turns, every one found a path and
moved the unit, and none repeated a unit, goal and plot. The units are not stuck; other
phases move them out of cities and they come back. There was no repeated search to
remove, so nothing was built here.

#### What Was Built

1. **A goal the unit may not enter is refused without a search** (`468f8405`), Military
   1.43.0. A move that does not attack enters its goal through the goal's own entry
   (`MovementQuery.PlotEntry`), which never reads the plot the step comes from. When it
   refuses, no step can reach the goal, so `PathfindingService.FindPath` returns null at
   once, beside the Pass 35 refusal of attack goals. It reports no reach, which the AI
   segment already tolerates; the contract on `IPathfindingService` says so. Pass 35
   rejected this refusal because the failed flood's reach answers the unit's later
   goals. The probes settle it: a later goal is refused by its own entry (about 10 µs)
   or by a reach a later walled-off flood leaves, and the floods that remain are no more
   than before for explorers in the 8-player game (78) and 4 more at s550, against 150
   and 59 removed.
2. **Upgrades the team lacks the technology for are not priced** (`85bd212d`), Military,
   AI:
   - `RequirementService.Refuses` decides a requirement from one kind of leaf, with
     every other leaf unknown: an `all` fails when one child surely fails, an `any` when
     every child does, and a `not` when its child surely passes. It refuses only where
     the full evaluation fails whatever the other leaves answer. `EvaluateKind` is not
     sound here: under a `not` it fails where the full requirement can pass.
   - `IUnitService.MayUpgrade` is false only when validation must refuse: no moves left,
     no target that can be trained, or target requirements that fail on the owner's
     technologies alone. A training city must belong to the unit's owner, and a
     technology leaf asks only that owner's team, so no city could train the target.
   - `MilitaryPlanner.Upgrades` asks it before `UpgradePrice`. Dropping a candidate is
     exact: its command would have been refused, and a refusal changes neither the gold
     left nor the units upgraded. The upgrades issued in the loop write neither
     technologies nor other units' moves. The remaining side effect of a refusal is the
     read epoch it ends, which the epoch contract makes invisible.
3. **Loaded transports in one pass** (`f3203ec0`), AI: the planning segment gathers
   every transport some living unit is aboard, any owner's, the units `CargoUnits`
   counts, and keeps the set until the next successful command. Warships test their
   transports against it.
4. **Agreements and spy missions validated first** (`ca28d8c7`), AI, Espionage 5.6.0:
   the diplomacy planner asks `IDiplomacyService.ValidateAgreement` before signing open
   borders or a defensive pact, and the espionage planner asks
   `IMissionService.Validate` before each mission. These are the commands' own
   validations, asked in the same state. The only difference is the read epoch the
   refused command would have ended.
5. **Mod versions** (`24fd83ce`).

**What a refused command touches.** Passes 19, 20 and 30 left rejected upgrades in place
because "speculative waves record a rejected command's tiles". A wave's trace records
the plots a refused command names (`AiTurnSpeculator.CommandTiles`, through its public
`Hex` and `TileId` properties), and `UpgradeUnitCommand`, `SignOpenBordersCommand` and
`PerformMissionCommand` name none. A fork records only accepted commands for replay, and
AI turns run with deferred turn work off. So a refusal changes the state, the RNG, the
plan and the footprint not at all, and dropping one is exact. Its one effect is to end
the planner's read epoch (`AiContext.Issue` renews it), and the read epoch contract,
checked by `--verify-read-epochs`, makes that invisible to every answer.

After the changes, the same probes: refused commands 4,378 → 900 in the 8-player game
(upgrades 3,451 → 306, all for a connected resource; open borders 333 → 0) and 774 → 445
at s550 (upgrades 508 → 246, spy missions 67 → 0). Failed floods 228 → 78 in the
8-player game and 65 → 10 at s550. Goals refused by their own entry are 388 and 204.
That is more than the floods they replace, since they no longer leave a reach behind to
refuse the unit's later goals; a refusal costs about 10 µs, probed, against 1 to 3 ms
for a flood under the same load. Finding a transport took 13 ms against 71 ms over the
176 calls at s550, probed, under different loads.

#### Rejected and Not Built

- **Refusing upgrades that lack a connected resource**: 306 of the 8-player game's
  remaining refusals and 246 at s550. A resource is a city's, through its trade network,
  so only the full training city check answers it. That check reads units (class limits,
  training rules), which the upgrades issued in the same loop write, so it cannot be
  asked before pricing without a proof that no earlier upgrade changes it. Asked at
  issue time instead, it would save only the epoch, not the price.
- **Filtering peaks out of the explorers' targets**: it would change which four
  candidates `ExplorerPlanner.Explore` takes and which it records, so it changes play.
- **Explorers' walled-off goals**: 78 floods in the 8-player game, about 0.4 ms each,
  probed. Knowing a goal is walled off without a flood needs connected regions under the
  unit's movement rules, which change with every move.
- **Validating every command in `AiContext.Issue`**: it would keep the epoch for every
  refusal, but double the validation of every accepted command, most of them moves.
- **Ranged strikes out of range, settlers too close, units that cannot fortify**: a few
  microseconds each, about 10 ms in all over the 8-player game.
- **Resting units' moves**: no repeated searches (above).

#### Results

Base and final alternated (base, final, final, base) at loads of 6.8 to 10.1, profiler
on. Per turn over the last 6 of 8 turns; each cell gives both runs:

| Subject                              |              Base |             Final |       Change |
| :----------------------------------- | ----------------: | ----------------: | -----------: |
| s550, `ai:military` allocation       |   17.3 / 17.2 MiB |   16.5 / 16.5 MiB |          −5% |
| s550, `espionage:planner` allocation |   1.03 / 1.03 MiB |   0.79 / 0.79 MiB |         −23% |
| s550, allocation per turn            | 232.6 / 227.3 MiB | 226.8 / 228.8 MiB | within noise |
| s550, wall per turn                  |      439 / 979 ms |      855 / 628 ms |         load |
| s450, `ai:military` allocation       |     8.8 / 8.9 MiB |     7.8 / 7.9 MiB |         −11% |
| s450, allocation per turn            | 165.8 / 163.3 MiB | 163.9 / 162.4 MiB |          −1% |

Whole 8-player game (seed 5, 150 turns):

| Subject                     |            Base |           Final | Change |
| :-------------------------- | --------------: | --------------: | -----: |
| `ai:military` allocation    |   267 / 265 MiB |   219 / 219 MiB |   −18% |
| Allocation                  | 3.79 / 3.77 GiB | 3.74 / 3.73 GiB |    −1% |
| `ai:military` share of wall |      8.5 / 7.3% |      6.9 / 6.8% |        |
| Wall                        |   10.3 / 17.1 s |   12.2 / 10.7 s |   load |

The load moved by a factor of two between runs: the last base game took 17.1 s against
10.3 s, and at s550 the unchanged `modifiers:collect` read 296 ms a turn in the last
base run against 130 ms in the first. The counts and allocations above are what the pass
removed. In probed processor time under load, the floods removed were 509 ms of the
8-player game and the refused upgrades 327 ms, besides their prices.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on both saves.
- Each run alone, under a 10 GiB memory cap
  (`systemd-run --user --scope -p MemoryMax=10G`): `--verify-modifier-cache` on s550 +
  2, s550 + 2 with `--waves max` and s450 + 4, and `--verify-read-epochs` on s550 + 2
  and s450 + 4.
- New and changed tests:
  - `RequirementRefusalTests` checks `Refuses` against `Passes` over generated trees of
    known and unknown technologies and an option leaf that takes both answers, including
    the `not` case that `EvaluateKind` gets wrong;
  - every unit and each of its upgrades, in a city, without technologies and with all:
    `MayUpgrade` false implies validation refuses;
  - a peak and an enemy's plot are refused without a reach, while an attack still
    reaches the enemy;
  - the buffer reuse test floods to grassland walled in by peaks, and a search finds a
    path to exactly the tiles the reported reach holds.
- `mise run test`, `mise run check:sync` (seed 1, 101 turn hashes, `e0dc247fe43b2334`),
  `mise run test:e2e` and `mise run test:verify` pass.

#### Still Slow, Ranked

1. **Refused upgrades for want of a resource**: 306 in the 8-player game and 246 at
   s550, each a production check of the nearby cities after a price. A team-level
   necessary condition for resources (the owner has no city on a network with the
   resource) would need the resource network to say so cheaply.
2. **Moves**: resting units' moves at s550 and the explorers in the 8-player game are
   real moves, each paying its sight, contacts and command (Pass 31). Cheaper moves, not
   fewer, are the lever.
3. **Explorers' walled-off goals**: 78 floods in the 8-player game.
4. **The campaign review's economy** (Pass 38, item 1), unchanged.

______________________________________________________________________

### Pass 41: Owner Stamps at Eight Players (Measured, Not Built)

- **Date**: 2026-12-03
- **Commits**: this section only. No code changed, so every hash is the base tree's.

This pass took up Pass 28's owner stamps again, for the 8-player game. A window would
declare that it writes its domains for one team, and a kept reader would declare which
teams a context reads, so that one player's writes stop invalidating every other
player's kept contributions and kept answers. The premise was a profile of `p8-400 + 8`
in which `modifiers:collect` took about 484 ms a turn, against about 170 ms at s550. The
plan was to probe first, as the task asked, and to build only if other owners' writes
now caused a large share of the stale misses. They cause almost none. Read honestly,
other owners' writes alone account for about 5 stale contributions a turn at p8 and none
at s550. Even an attribution that cannot be made honest stays under 50 ms probed. Under
the architecture rule in AGENTS.md, the pass therefore stops at the measurements.

#### Method, Saves and Hashes

- **Base**: `efc3f286`, with Passes 31 to 39 merged. The `Ariel.SyncCheck` build was
  copied aside and run through `mise run ai:play -- --bin DIR` with
  `DOTNET_TC_CallCountingDelayMs=0`.
- **Saves**:
  - `p8-400` is seed 5 with 8 players at turn 401: 41 cities and about 305 units, 12 AI
    turns and 13 chain players a turn. It was written before Pass 39's version bumps, so
    it loads with `--force`.
  - `s550` is the 4-player seed 3 save at turn 551.
  - Both were copied to the scratch directory.
- **Reference hashes on the base**: p8-400 + 8 gives `62e8a9e840c0338b`, the same as the
  tree before Pass 39. s550 + 8 gives `d1082481e02b0b5a`. Every probe run ended on the
  same hashes.
- **Probe**: never committed. It is kept in the scratch directory as
  `/var/tmp/ariel/owners/probe/probe41.patch`.
  - **Window owners**: a command's window belongs to its player's team, and a per-player
    chain step's to its player's team. Everything else is global: systems before and
    after the chain, the rollover, event windows and the kernel's own writes.
  - **Shadow stamps**: kept per owner next to the real ones. Index 0 is global, and each
    team has its own column.
  - **Shared domains**: a domain with a path outside `Players`, `Cities`, `Units` and
    `Teams` is shared, as Pass 28 designed. Plots, global extension state and counters
    are shared, so a declared write to `world:sight` or `cities:plot_culture` stamps
    globally whoever made it.
  - **Three attributions** for an owned window that writes the remainder (undeclared,
    widened, or widened by an event):
    - *Strict*: it is global.
    - *Honest*: the state is serialized when the window opens undeclared, or when it
      widens. When it closes, every team whose player, city, unit or team entry changed
      gets a remainder stamp in its own column. A change outside those lists stamps the
      shared domain that holds it, or the global remainder when no domain holds it. This
      is the write-side proof Pass 28 drafted, run as a measurement.
    - *Loose*: it is credited to the actor alone. This is only an upper bound, since it
      credits deals, strikes and captures to one side.
  - **Classes**: each stale contribution miss is classed by the writers stamped since
    its entry in the read domains. F means every writer belongs to a team other than the
    context's: the city owner's or the viewing player's. G means some writer is global.
    O means the rest, own writes. G is tested before O, so a miss with both counts as G.
  - **Acting team**: the team whose AI turn or chain step is running. Kept-query keys do
    not name an owner, so kept-query stale misses are classed against the acting team.
    That is an upper bound, since a world-wide answer reads every owner.
  - The probe also counted kept contribution reads of another team's context made while
    a team acts.
  - Probed times are processor time summed over threads, inclusive of nested
    calculations, and inflated by the probe. Kept-query and contribution milliseconds
    overlap, so they must not be added.
- **Load**: other agents ran Ariel games throughout, at load averages of 2 to 20 on 12
  cores. The figures below are counts, and the timings are given with their load.

#### Is Collection Dominant at Eight Players?

Base tree profiles, per turn over the last 6 of 8 turns:

| Run                                                   | Load         |     Wall | `modifiers:collect` | Share | Collect alloc | Calls |
| :---------------------------------------------------- | :----------- | -------: | ------------------: | ----: | ------------: | ----: |
| p8-400, first run                                     | 4.7 to 10    |   692 ms |            178.0 ms |   26% |      52.4 MiB | 2,941 |
| p8-400, second run                                    | 19.5 to 20.4 |   821 ms |            198.9 ms |   24% |      52.2 MiB | 2,928 |
| s550, first run                                       | about 10     |   860 ms |            255.9 ms |   30% |      79.3 MiB | 3,047 |
| s550, second run                                      | 19.2         | 1,001 ms |            313.2 ms |   31% |      79.3 MiB | 3,044 |
| p8-400, the profile behind this pass (before Pass 39) | about 19     | 1,701 ms |            484.0 ms |   28% |      49.3 MiB | 2,940 |

The profile behind this pass made the same collects, with the same allocation and a
similar share of the turn, as today's p8 runs. Its wall time was about twice that of
today's run at the same load, and this pass did not isolate why (that profile ran on the
tree before Pass 39, under other agents' work). On this base, collection takes a quarter
of a p8 turn and less than it does at s550, so eight players did not make global stamps
dominant.

#### The Inventory

Per turn, over turns 402 to 408 of p8-400 + 8 and 552 to 558 of s550 + 8. The first turn
of each is left out.

| Subject                                                                        |             p8-400 |              s550 |
| :----------------------------------------------------------------------------- | -----------------: | ----------------: |
| Kept contribution hits                                                         |              6,804 |             4,495 |
| Misses: cold / inside an open window                                           |      1,217 / 1,822 |       766 / 2,056 |
| Misses, stale                                                                  |              4,023 |             3,367 |
| F, strict                                                                      |  5 (0.0 ms probed) |                 0 |
| F, honest                                                                      |         5 (0.0 ms) |                 0 |
| F, loose only (credits remainder windows and shared domains to the actor)      |      712 (48.7 ms) |      0.7 (0.0 ms) |
| G: a global writer since                                                       |    1,182 (87.6 ms) |   1,263 (88.8 ms) |
| O: own writes                                                                  |   2,124 (189.4 ms) |  2,103 (321.0 ms) |
| Kept-query stale misses (acting team): F strict / F honest only / F loose only | 10.7 / 0.3 / 146.6 | 28.4 / 3.6 / 23.1 |
| Kept-query stale misses (acting team): own or global / no acting team          |        1,776 / 216 |       2,104 / 254 |

- **Misses inside an open window**: none came from another team's window, at p8 or at
  s550.
- **The honest F class** is 0.1% of the stale misses at p8. Pass 28's design, with
  remainder windows global, could save these and nothing more.
- **The loose F class** is 18% at p8 and 0 at s550. Its writers, counted once per miss
  for the last writer in each column (from the same run):
  - plain foreign moves: 440. They are declared, but their sight and reveal domains lie
    in `Plots`, which is shared, so they stamp globally;
  - widened moves (fights, captures, goody huts): 162;
  - ranged strikes: 154;
  - deal proposals, executions and cancellations: 113, 94 and 21;
  - peace: 91.
- **Kept queries**: other-owner-only is a small class under every attribution. The one
  honest figure that is not trivial is s550's acting-team F-strict class: 28.4 misses a
  turn, at 66 ms probed. That time includes nested answers and calculations, and the
  acting team only bounds the reader's owner from above. A world-wide answer such as
  building class owners reads every owner. In a run that classed kept-query misses by
  whether one owner column alone had been written since, the keys were building class
  owners, connected tiles, resource counts, vicinity bonuses and the corporations'
  maintenance modifier.

#### What the Remainder Windows Touched

The honest footprints show why the loose class cannot be credited to one team. At p8,
28.6 owned windows a turn wrote the remainder. 17.7 of them changed shared state outside
any domain, and none changed only shared domains. They touched 28.7 team entries in all.
The shared paths, as counts a turn:

- `Extensions/military:combat_history/Combats` (6.7): every fight;
- `Plots/*/Owner` (4.1), `Plots/*/Improvement` (2.9) and `Plots/*/Route` (1.9): captures
  and pillage;
- the diplomacy deal list and its next id (about 4): deals;
- relations memories and relations (2.3): peace, and wars declared or ended;
- `NextUnitId` (1.4): captured civilians and units created.

Each of these is global state, or a second team's, or both. A fight or a strike always
writes its target's units and the combat history. So an honest stamp for these windows
is global, as Pass 27 found for deals, peace and missions.

#### Why s550 Has No Foreign Class

The acting-team counts give the mechanism:

- **At s550**, no kept contribution of one team is read while another team acts: 0 a
  turn, against 8,045 own-team reads and 582 outside any team's work. Each owner's
  contexts are read only in its own AI turn and its own chain step. Between two such
  reads the rollover always runs (G), or only the owner's own writes happen (O).
- **At p8**, there are wars, and the planners do read rivals' cities: 2,473 hits, 972
  stale misses and 492 cold misses a turn. The stale ones follow the rollover, a map
  system, or the fights and deals listed above.

Pass 28 counted 1,102 foreign-only misses at s550. The mechanism measured here is that
today's s550 has no cross-team reads, so it can have no foreign class under any
attribution or declaration. Pass 28's count therefore implies cross-team reads on its
own save (an older seed 3 game, on an older tree), which this pass did not check, and
the difference is otherwise unexplained. Pass 28 also credited every command's window to
its player, the loose attribution here. Where cross-team reads do happen (p8), a
declared foreign write almost never touches what a kept reader reads. What foreign
writes still invalidate comes through the remainder or shared domains, which are
honestly global.

#### What Owner Stamps Would Still Need

Pass 28's design stands as drafted: team masks on windows, team columns of stamps, a
`ReadTeams` declaration on readers, and the read recorder with owner-indexed entity
access needed to prove it. Building it would now buy:

- **Honestly**: about 5 contributions and 11 kept answers a turn at p8, and about 32
  kept answers at s550 (66 ms probed, inclusive, an upper bound). That is about 1% of
  the stale misses, and some of those reads belong to world-wide answers that read every
  owner anyway.
- **At the loose bound**: 712 contributions (48.7 ms probed) and 147 kept answers (33
  ms) at p8, and nothing at s550. Pass 29 saw a 24 ms probed saving become about 4 ms
  real, so this bound is perhaps 10 to 15 ms a turn, about 2% of a p8 turn. Reaching it
  would also need:
  - honest two-team declarations on fights, strikes, deals and peace;
  - a domain for the combat history;
  - a membership domain for units added and removed (Pass 29 item 3);
  - plot owners, improvements and routes kept out of the shared remainder.

#### Why It Was Not Built

1. **The honest ceiling is almost zero.** 5 of 4,023 stale contribution misses a turn at
   p8, and 0 of 3,367 at s550.
2. **The rest of the foreign class is not one team's.** Every remainder window that the
   loose attribution credits to its actor changes shared state or a second team: the
   combat history, plot owners, deals, relations, `NextUnitId`.
3. **Collection is not dominant at eight players.** It takes 24 to 26% of a p8 turn on
   this base, less in absolute terms than at s550. The 484 ms profile made the same
   collects with the same allocation. Why its wall time was about twice today's at a
   similar load was not isolated.
4. **The prerequisite is unchanged.** A read recorder at every mutable entity getter,
   owner masks through every memo and kept answer, and owner-indexed access at the
   costly sources. That is a refactor of the state access model, and with nothing to
   gain it would only add verification cost.

#### Recommendations, Ranked

At p8-400 on the base tree, per turn:

1. **Own writes (class O, 2,124 stale contributions).** The largest writers, counted
   once per miss:

   - the player's own moves: 466 plain and 102 widened. They write units, which
     `CivicEffects`, corporations' effects and the undeclared city sources read.
   - assignments (294), `economy:anger` (276) and `cities:conscript_anger` (235);
   - religion's city turns, widened (168);
   - borders (122) and completions (106), both widened.

   This is Pass 29's per-city lever and Pass 39's item 1. Per-city stamps for work and
   anger, or narrower widenings in the chain, would reach more than owner stamps can.

2. **The rollover and map systems (class G, 1,182).** The rollover (669) and natural
   corporations (513). These are structural, as Passes 27 and 29 found: an entry kept
   across the chain is nearly always stale after the rollover anyway.

3. **Fights at war (the loose class, about 712 at p8 and only at war).** The honest
   lever is narrower windows for fights and strikes, not owner stamps:

   - a domain for `military:combat_history`;
   - unit membership (Pass 29 item 3);
   - captures widening only when a plot changes owner.

   The bound is 10 to 15 ms a turn at p8.

4. **Owner stamps**: only if a future save shows many cross-team reads after declared
   foreign writes alone. The probe's acting-team and footprint counts are the test to
   rerun.

#### Verification

- No code changed, so every reference hash is the base tree's. p8-400 + 8 gives
  `62e8a9e840c0338b` and s550 + 8 gives `d1082481e02b0b5a`, on the copied base build and
  in every probe run.
- The probe ran only in the working tree, which was restored before this section was
  written (`git status` clean).

______________________________________________________________________

### Pass 42: Production Choice, Idle Caravans and Worker Checks (Bare Eligibility Answers)

- **Date**: 2026-12-03
- **Commits**: `478fab29` (bare production eligibility), `40ea041a` (shared route
  profits), `40a9ffaf` (bare one-kind requirement checks), `da89d110` (worker legality
  split), `fea45d97` (mod versions), then this documentation

This pass takes `ai:cities` (production choice) and `great_people:planner`, and then
`ai:workers`, on the 8-player turn-401 save (p8-400), where the great person planner had
become the third largest AI planner. Probes found three kinds of repeated work. Most of
the city planner's time went to production checks, and nine in ten of them refused, but
each one still built every failure with its explanation. The great person planner priced
the same trade routes once for each idle caravan. And the worker planner checked every
plot again for every worker, after it had already shared the plot's answer. Each check
now has a bare yes/no form taken from the same check sequence. Each player's caravans
share one route price per city until the next command, and workers ask only their own
part of the check. Every final state is byte-identical to the base tree. Whole-run
allocation falls by 9 to 11%. `ai:cities` allocates 53 to 58% less in the two whole
games.

#### Method, Saves and Hashes

- **Builds**: base `43b326fa` (Passes 31 to 40 merged); final `fea45d97`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.

- **Saves**: p8-400 (seed 5, 8 players, turn 401), s450 and s550, loaded with
  `--load SAVE --force`. The final tree bumps World to 1.29.0, Cities to 1.54.0, Economy
  to 1.11.0, Military to 1.44.0, Peoples to 1.18.0, AI to 1.26.0, Barbarians to 2.6.0
  and Great People to 3.16.0.

- **Reference hashes**: taken on the base build, and all match on the final build:

  | Run                                                           | Hash                                    |
  | :------------------------------------------------------------ | :-------------------------------------- |
  | p8-400 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `62e8a9e840c0338b`                      |
  | p8-400 + 2 (the verification run)                             | `27f7a0db0a2d9d93`                      |
  | s450 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1`   | `eb87e3047d0640fe`                      |
  | s550 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1`   | `d1082481e02b0b5a`                      |
  | s550 + 2 / s450 + 4 (the verification runs)                   | `0be53e80e9eea083` / `539d3b0ab3da63b6` |
  | new8 (seed 5, 8 players, 150 turns)                           | `fcacd17546e183f6`                      |
  | Medieval start (seed 7, 6 players, 150 turns)                 | `3f9fd3d23e112b75`                      |
  | Industrial start (seed 5, 4 players, 120 turns)               | `97ac31795a854b73`                      |

- **Probes** (temporary, never committed): profiler scopes around the city planner's
  phases (views, the head check, emergency, expansion, the options build, rating every
  building, wishes, issuing), the parts of `Rate`, each check of
  `ProductionEligibility.Building` with the first and the only failure of each refusal,
  the site planner's economy and site table, the great person planner's phases, a log of
  every caravan's trade weighing (turn, player, unit), the route profit's effects and
  route parts, and the worker planner's mission evaluation down to the plot check, the
  worker check, the shared preview and the present yields.

- **Load**: other agents ran Ariel games and test suites throughout, at load averages of
  4 to 27 on 12 cores. Probed milliseconds moved by a factor of two between identical
  runs, so the tables lead with counts and allocation.

#### Where the Time Went

p8-400 + 8, probed, summed over threads for the eight turns: on the base tree, except
the three worker rows, probed at `40a9ffaf` (before the worker change):

| Probe                                          |          Calls |               MiB | Notes                                                             |
| :--------------------------------------------- | -------------: | ----------------: | :---------------------------------------------------------------- |
| `Rate`'s production check                      |          8,218 |              59.8 | 789 passed; 7,429 refusals each built every failure               |
| … its requirements                             |          9,141 |              28.2 | every eligibility caller; `Evaluate` allocates at each node       |
| … its wonder capacity                          |          9,141 |              22.9 | resolved the city's buildings for every candidate, limited or not |
| … its class limits / upgrade / existing copy   |          9,141 | 11.2 / 12.1 / 7.7 |                                                                   |
| The plausible options (`AiOptions`)            |             61 |              24.2 | technology leaves of every building and unit by `EvaluateKind`    |
| Expansion: the economy / the site table        |        90 / 78 |        21.0 / 4.1 | after each production command                                     |
| Caravan trade weighings                        |             40 |              90.4 | 1,352 route profits, 539 distinct                                 |
| … the route effects                            |          1,352 |              73.2 | the foreign city's ledger, cold for the first caravan             |
| Worker `ValidateAt` after a shared plot answer |          7,096 |              16.6 | each checked the plot again                                       |
| Worker previews / plot checks                  | 3,755 / 17,186 |       31.3 / 14.9 | shared per tile and build already                                 |

- **Refusals**: of the 7,498 refusals by any caller, the first failure was a requirement
  4,736 times (corporation 1,220, building class 1,110, bonus 864, civic 830), an
  existing building 1,924 times, a replacement 480 and wonder capacity 335. 1,980 asked
  of a building the city had built.
- **Caravans**: every weighing was a `military:trade_caravan` that found nothing to do:
  one of player 2's every turn, and four of player 6's every turn, one after the other
  with no command between them. Each priced the route from every foreign city at peace
  (about 34) to its capital.

**Why the great person planner is large at p8-400**: not the player count as such. Its
cost is idle caravans times foreign cities at peace times the price of a route, and the
first price of each foreign city in a player's turn costs about 140 KB against about 14
KB for the next caravan's (measured here). The cold part is the foreign city's ledger,
whose sources the players in between wrote (inferred from Pass 25, not probed here).
Foreign cities per caravan are about the same at both saves: about 34 at p8-400, and
1,415 profits for 40 weighings, about 35, at s550 in Pass 25. What differs is whether
idle caravans exist: p8-400 has five a turn, and s550 on the final tree has none in
eight turns, so the planner allocates 2.5 MiB a turn there against 13 MiB at p8-400. The
planner scans no other units or cities per decision beyond that loop.

#### What Was Built

1. **Bare production eligibility** (`478fab29`):
   - `ProductionEligibility` runs one check sequence into a `Verdict`. Explaining
     (`Validate`), it collects every failure in the same order and text as before.
     Deciding (`Allows`), it records only that a check refused, and `Open` skips the
     remaining checks. Requirements decide through `RequirementService.Passes`, which
     fails exactly when `Evaluate` lists a failure. A building the city has built is
     refused first, before the requirements; the existence check later in the sequence
     refuses it anyway.
   - `WonderCapacity` returns before resolving the city's buildings when the candidate
     has no world, team or player limit, since then no capacity check applies. This
     serves the explaining path too.
   - `ICityProductionService.CanProduce` exposes the bare answer, as
     `IResearchService.CanSelect` does for technologies (Pass 36). Every caller that
     read only `Success` asks it: `AiContext.CanProduce`, the production head drop and
     completion, puppet production, conscription, hurrying, unit upgrades and the great
     person hurry action. Callers that read the failures (`IsCostOnly`, the command, the
     city screen) keep `Validate`.
2. **Shared route profits** (`40ea041a`). `GreatPersonActions.TradeTerms` keeps each
   destination's route profit to the capital, worked out on first ask; the profit
   depends on the two cities alone. The planner takes its `TradeTerms` from
   `AiContext.Derived`, which drops it with the segment at the next successful command,
   so a player's caravans price each route once while nothing writes. A fork has its own
   context, so speculative waves share nothing.
3. **Bare one-kind requirement checks** (`40a9ffaf`). `RequirementService.PassesKind`
   returns `EvaluateKind(...).Success` and stops at the first deciding branch. In an
   `all`, branches without the kind are neutral; in an `any`, those branches count when
   they pass whole; a `not` negates its child. Six callers read only `Success` and use
   it: `AiOptions`, the worker planner's builds, the civic gate in `CityBuildingRules`,
   `TraitEffects`, `MilitaryData` and the barbarians' unit choice.
4. **Worker legality split** (`da89d110`). `IWorkerBuildService.ValidateWorker` makes
   the checks `ValidateAt` makes beyond `ValidatePlot`: the worker's owner, orders and
   abilities, and the build's prerequisites. `ValidateAt` is null exactly when both
   parts are, so `BestBuildAt` asks only `ValidateWorker` once the shared plot answer
   allows the build. The build prerequisites use `Passes`.
5. **Mod versions** (`fea45d97`).

Probe totals at p8-400 + 8 on the final tree, against the base above:

| Probe                                     |                              Base |                 Final |
| :---------------------------------------- | --------------------------------: | --------------------: |
| `Rate`'s production check                 |             8,218 calls, 59.8 MiB | 8,218 calls, 17.7 MiB |
| The plausible options                     |                          24.2 MiB |               6.7 MiB |
| Route profits                             | 1,352, 90 MiB (effects and route) |           539, 75 MiB |
| Worker check after the shared plot answer |             7,096 calls, 16.6 MiB |  7,096 calls, 1.0 MiB |

#### Results

Profiler on, `DOTNET_TC_CallCountingDelayMs=0`. p8-400 ran alternately (base, final,
final, base), 8 turns each, at load averages of 9.5 to 10.7; figures are per turn over
the last 6 turns, summed over threads, and each cell gives both runs. Planner allocation
counts the planner's own thread only. Rating buildings runs on pool threads, so
whole-run allocation is the measure for `ai:cities`.

| Subject                                         |                        Base |                       Final |             Change |
| :---------------------------------------------- | --------------------------: | --------------------------: | -----------------: |
| p8-400, allocation per turn                     |           163.3 / 163.4 MiB |           145.9 / 146.5 MiB |               −11% |
| p8-400, wall per turn                           |                515 / 363 ms |                635 / 344 ms |               load |
| p8-400, `ai:cities`                             | 57 / 40 ms, 12.2 / 11.5 MiB |   56 / 31 ms, 8.3 / 7.9 MiB |         −32% alloc |
| p8-400, `great_people:planner`                  |        44 / 30 ms, 14.9 MiB | 46 / 26 ms, 13.0 / 13.2 MiB |         −12% alloc |
| p8-400, `ai:workers`                            |   53 / 27 ms, 7.0 / 5.1 MiB |   74 / 25 ms, 6.1 / 4.2 MiB |         −15% alloc |
| p8-400 on one processor, allocation per turn    |                   160.6 MiB |                   143.8 MiB |               −10% |
| p8-400 on one processor, wall per turn          |                      715 ms |                      581 ms | −19%, one run each |
| p8-400 on one processor, `ai:cities`            |             74 ms, 13.9 MiB |              56 ms, 8.7 MiB |   −24%, −37% alloc |
| p8-400 on one processor, `great_people:planner` |             57 ms, 14.9 MiB |             50 ms, 13.0 MiB |   −12%, −13% alloc |
| p8-400 on one processor, `ai:workers`           |              67 ms, 7.8 MiB |              58 ms, 5.8 MiB |   −13%, −26% alloc |
| s550 + 8, allocation per turn                   |                   210.6 MiB |                   190.7 MiB |  −9%, one run each |
| s550 + 8, `ai:cities`                           |             60 ms, 12.0 MiB |              46 ms, 7.1 MiB |         −41% alloc |

Whole games, one run each of the industrial start and two alternating runs of new8:

| Subject                                  |              Base |             Final |                        Change |
| :--------------------------------------- | ----------------: | ----------------: | ----------------------------: |
| new8, allocation                         | 3,665 / 3,654 MiB | 3,286 / 3,278 MiB |                          −10% |
| new8, `ai:cities` allocation             |     453 / 455 MiB |     215 / 204 MiB |                          −54% |
| new8, `ai:cities` share of wall          |        9.2 / 9.6% |        8.3 / 7.3% |                               |
| new8, `ai:workers` allocation            |     152 / 153 MiB |     126 / 120 MiB |                          −19% |
| new8, `cities:production` allocation     |           142 MiB |            88 MiB |                          −38% |
| new8, wall                               |     11.9 / 17.7 s |     18.6 / 15.1 s |                          load |
| Industrial start, allocation             |         4,384 MiB |         3,915 MiB |                          −11% |
| Industrial start, `ai:cities`            | 2,054 ms, 416 MiB | 1,084 ms, 176 MiB |                    −58% alloc |
| Industrial start, `great_people:planner` |   960 ms, 215 MiB |   540 ms, 160 MiB |                    −25% alloc |
| Industrial start, `ai:workers`           | 1,311 ms, 208 MiB |   754 ms, 136 MiB |                    −35% alloc |
| Industrial start, wall                   |            21.1 s |            15.0 s | load 7.7 to 9.3, one run each |

`cities:production` falls because the head drop and completion ask the bare answer. In
new8 the great person planner weighs almost nothing (1 MiB in the whole game). Wall
times under this load are not comparable: new8's two base runs took 11.9 and 17.7 s.

#### Rejected and Not Built

- **Keeping the expansion check across production choices**: `CanExpand` asks the player
  economy and the site table after every production command, 21 and 4 MiB over eight
  turns at p8-400. A production command can change the economy (processes turn
  production into gold), and Pass 23 rejected keeping the site table, whose plot values
  ask resource valuers no declaration bounds. Not built.
- **A bound on a trade mission's gold** before pricing the route: the route profit's
  percentage takes the foreign city's `trade:` modifiers, which have no bound. Not
  built.
- **Asking only the modifier sources that write `trade:` keys** for the route effects:
  it needs a new declaration on every modifier source, in the write model another pass
  is changing. Not attempted.
- **Changing when the plausible options are built** (once per player turn, not per
  segment): later choices would see a different list. Not attempted.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on p8-400, s450 and s550.
- `--verify-modifier-cache` and `--verify-read-epochs` together, each run alone under a
  10 GiB memory cap: p8-400 + 2, s550 + 2 and s450 + 4, each on its reference hash.
- New tests:
  - `CityRulesTests` checks `CanProduce` against `Validate` for every building, unit and
    process in every city of a played industrial game, with one city crowded with a
    third of the catalog (a check skipped only in the bare path fails it);
  - `RequirementRefusalTests` checks `PassesKind` against `EvaluateKind` for generated
    trees, empty and null requirements and every building and unit requirement, for
    technology, civic and game option leaves;
  - `WorldRulesTests` checks that `ValidatePlot` and `ValidateWorker` together allow
    exactly what `ValidateAt` allows, for every worker, plot within two tiles and build
    of a played industrial game (dropping the prerequisites from `ValidateWorker` fails
    it).
- `mise run test`, `mise run check:sync` (seed 1, 101 turn hashes, `e0dc247fe43b2334`),
  `mise run test:e2e`, `mise run test:verify` and `mise run test:worldgen` pass.

#### Still Slow, Ranked

At p8-400 on the final tree, per turn:

1. **Idle caravans' cold route prices**: 539 route profits over eight turns, 75 MiB,
   nearly all of it the first price of each foreign city in a player's turn. The lever
   is either remembering across turns that a caravan found nothing (a kept answer across
   turns, which the kernel does not offer) or cheaper cold ledgers (Pass 39, item 1).
2. **The expansion check's economy**: 21 MiB over eight turns, for the reasons under
   "Rejected".
3. **Worker previews**: 3,755 proposed plot yields over eight turns, 31 MiB, each never
   kept (Pass 39), and 17,186 plot checks, 15 MiB, whose improvement rules compute the
   plot's natural yields.
4. **The remaining production checks**: 17.7 MiB over eight turns, mostly requirement
   leaves that build their failure text even when only the answer is wanted
   (`IRequirementEvaluator.Evaluate` returns the explanation).
5. **City views**: 11.6 MiB over eight turns, each city's yields and wellbeing after a
   command.

______________________________________________________________________

### Pass 43: Own and Global Writers (Declared Sources, Quiet Anger Decays)

- **Date**: 2026-12-03
- **Commits**: `deadac8f` (the four city sources declare what they read), `50c35acd`
  (the anger decays write nothing on calm turns), `a1e94d54` (version bumps), then the
  documentation

Pass 41 left one large class of stale modifier-ledger misses: those that follow a
player's own writes or a global writer. At p8-400 that was 2,124 and 1,182 misses a
turn. Its counts pointed at per-city stamps, since work assignments, the anger decays
and the chain's widenings each touch one city or a few. This pass probed every stale
miss again. For each one it recorded whether recomputing gave the same lines. It also
recorded what each writer since the kept entry had really changed: the context's own
city, other cities, state outside the cities, or nothing the source reads. Then it
priced each candidate change by the probed time of the misses it would keep, as well as
by their count.

Count and time point at different sources. Almost every miss a per-city stamp could save
falls on a source that costs almost nothing to recompute. The costly source,
`BuildingEffects` in city calculations, is renewed by many writers that change state
outside the cities. Two small changes were built, both in the existing write model and
without a kernel change:

- the last four undeclared city sources declare what they read;
- the hurry and conscription anger decays stop stamping their domains on turns no city
  has anger.

Together they remove 15% of the stale misses and 56% of the in-window recomputes at p8.
Wall time does not change measurably. Per-city stamps, map-phase declarations and
narrower chain widenings were measured and not built. The reasons are below.

#### Method, Saves and Hashes

- **Base**: `903cbb74`, with Passes 31 to 41 merged.
- **Builds**: the `Ariel.SyncCheck` builds were copied aside and run through
  `mise run ai:play -- --bin DIR`, with `DOTNET_TC_CallCountingDelayMs=0` for timings.
  Each build was made by `mise run ai:play` itself, since `build:project` builds Debug.
  The final copy reuses 23% (p8) and 36% (s550) more contributions than the base copy,
  so they are different builds.
- **Saves**: `p8-400` (seed 5, 8 players, turn 401, 41 cities), `s550` and `s450` from
  the scratch directory, loaded with `--force`.
- **Reference hashes on the base**:
  - p8-400 + 8 gives `62e8a9e840c0338b`, as before Pass 39.
  - s550 + 8 gives `d1082481e02b0b5a`.
- **Probe**: never committed; kept in the scratch directory as
  `/var/tmp/ariel/ownwrites/probe/probe43.patch` and `Simulation.Probe43.cs`, with the
  analysis scripts beside them. Probe runs end on the reference hashes.
  - **Footprints**: each top-level write window serializes the state when it opens and
    when it closes. Every changed path is mapped to its domain or to the remainder. For
    the `Cities` list the change is recorded per city id; everything else counts as
    outside the cities.
  - **Each stale contribution miss** records:
    - its scope and source;
    - whether the recomputed lines equal the kept ones;
    - every window closed since the entry that wrote what the source reads, labelled by
      what it really changed: `self` (the context's city), `other` (other cities only),
      `out` (state outside the cities) or `none` (nothing the source reads, such as a
      no-op command or a step with nothing to do). A label also says whether the window
      widened.
  - **Counterfactuals** are computed offline from these labels. A change keeps a miss
    when every writer since its entry is one the change would no longer stamp for that
    reader.
  - **Mean cost**: probed times moved 2.4 times between runs under other agents' load.
    The tables therefore give shares, and a "mean cost" that weights each miss by its
    source's mean probed recompute time.
  - **Owners**: class G is taken from writer names (the map systems, the rollover and
    the kernel). The foreign class is Pass 41's, about 0.1% of stale misses.
  - **Other kinds**: the probe also times cold misses, in-window recomputes and
    calculations that are never kept.
- **Load**: other agents' games ran throughout, at load averages of 7 to 44 on 12 cores.

#### The Inventory, Priced

Per turn over 7 turns (the first left out), on the base tree. "Same" counts misses whose
recompute equalled the kept lines.

| Subject                                                                 |          p8-400 |          s550 |
| :---------------------------------------------------------------------- | --------------: | ------------: |
| Stale misses (same lines)                                               |   4,021 (3,993) | 3,368 (3,351) |
| `BuildingEffects` city misses: count / share of stale probed time       |       210 / 66% |     187 / 54% |
| Kept by: map phase and rollover declared and unread                     | 139, 7% of time |       130, 5% |
| Kept by: chain widenings removed outright (a ceiling)                   |        436, 20% |      496, 25% |
| Kept by: fights, deals, missions and conquest removed                   |        320, 14% |       163, 7% |
| Kept by: windows that changed nothing a reader reads (no-op)            |         432, 3% |       460, 5% |
| Kept by: per-city stamps for every city-local writer (perfect contract) |         681, 9% |       690, 9% |
| Kept by: map, chain widenings, per-city and no-op together              |      1,493, 45% |    1,612, 53% |

- **Same lines**: 99.3% of the stale misses at p8 and 99.5% at s550 recomputed the same
  lines. Staleness here is almost entirely conservative.

- **What renews `BuildingEffects`**: each city entry is renewed about five times a turn.
  At p8 the writers present, as misses a turn:

  - borders that widen because a plot changes owner (55, writing `Plots/*/Owner`) and
    ranged strikes (39);
  - completions in other cities (43) and faith spreads (39);
  - deals (35 proposed, 18 executed) and great person missions (29);
  - discoveries (34) and worker builds (30);
  - once a turn for every city (41), the map phase and the rollover together.

  No single writer accounts for more than about 8% of its time.

- **The map phase and rollover always come together.** `kernel:rollover` and
  `corporations:natural` were each present in 669 misses a turn at p8 and 691 at s550,
  always in the same misses. `corporations:natural` changed nothing those readers read
  in 476 of them, but it was never the only writer. Declaring it alone keeps nothing.
  Keeping the 139 misses would need every map system's writes declared and unread:

  - deal settlement turns;
  - histories, relation memories and religious attitudes;
  - events and timers;
  - features and barbarian spawns;
  - the rollover's turn number and combat history.

- **Per-city stamps for the declared tally writers**: work assignments, growth, culture,
  production, queue changes and the anger decays.

  - They would keep 577 misses a turn at p8, 14% of the stale misses but 3% of their
    time.
  - None of those are `BuildingEffects` misses, because it already declares the tallies
    unread.
  - The rest fall on conscription, great people, revolution, trade, civics and hurry
    anger. Each costs a few microseconds to recompute.

The levers in sequence, as a share of stale misses and of their mean-cost time:

| Step                                                 | p8-400 kept a turn | Time | s550 kept a turn | Time |
| :--------------------------------------------------- | -----------------: | ---: | ---------------: | ---: |
| 1. Declare conscription, great people and revolution |          594 (15%) | 0.4% |        546 (16%) | 0.3% |
| 2. Then the anger decays stop stamping calm turns    |           145 (4%) | 2.0% |         155 (5%) | 3.2% |
| 3. Then per-city stamps for the tally writers        |          91 (2.3%) | 0.7% |       105 (3.1%) | 0.9% |
| Per-city stamps alone, for comparison                |          577 (14%) | 2.9% |        609 (18%) | 4.3% |

Steps 1 and 2 are declarations in the existing write model. Each is verified by the
window check and `--verify-modifier-cache`. They are what this pass built. Step 3 would
need the kernel change Pass 29 designed: per-city stamps, a per-city reader contract and
per-city window verification. It would buy under 1% of the stale time.

#### What Was Built

1. **The four undeclared city sources declare what they read** (`deadac8f`). These
   sources (Pass 39 item 4) were invalidated by every write outside the private domains:
   - **New list**: `CityStateDomains.AllPublic` names every public domain the base rules
     register: the tallies, what a plain move writes, and the revealed plots. A domain a
     mod registers later is not in it, so a source that declares the list counts such a
     domain as read.
   - **`CityConscript`** reads the conscription anger turns, content and the game speed.
     It declares `AllPublic` without `cities:conscript_anger`. A draft is undeclared and
     a decay declares the anger, so both still renew it.
   - **`GreatPeopleEffects`** reads settled great people and golden age turns, both in
     the remainder. **`RevolutionService`** reads instability, a private domain, through
     the mutiny tier. Both declare all of `AllPublic`.
   - **`TradeEffects`** reads city sizes. It declares the rest of `NeverReadByBuildings`
     as far as the building seams, and the other sources of the city, player and team
     calculations whose trade lines it weighs, declare it too. Today that is work,
     queue, culture, plot culture and production. DESIGN.md said trade never used the
     cache. It always did, as an undeclared source, and that line is corrected.
   - Every source of a city calculation now declares something. A test holds that.
2. **The anger decays write nothing on calm turns** (`50c35acd`):
   - `economy:anger` and `cities:conscript_anger` used to declare their anger domains,
     so each player's chain stamped both every turn.
   - Now they declare an empty list and widen by the anger domain only just before
     lowering a city's turns. The decay is computed as before (`Math.Max(0, t - 1)`),
     and a write happens only when that changes the value.
   - The conscription decay used to create a missing Cities city state through
     `CityData.Edit`. It now reads the state without creating it, and widens to
     everything before adding one, as the draft reset does.
3. **Versions** (`a1e94d54`): Cities 1.54.0, Economy 1.11.0, Great People 3.16.0,
   Revolution 2.14.0, Trade 2.9.0.

#### Results

Probed counts on p8-400 + 8, per turn over turns 402 to 408, base and final:

| Subject                                                             |      Base |     Final |      Change |
| :------------------------------------------------------------------ | --------: | --------: | ----------: |
| Kept contribution hits                                              |     6,801 |     8,384 |        +23% |
| Stale misses                                                        |     4,021 |     3,425 |        -15% |
| In-window recomputes (a source reading what the open window writes) |     1,822 |       809 |        -56% |
| Cold misses                                                         |     1,217 |     1,217 |           0 |
| Stale misses of conscription, great people, revolution              |  352 each |  206 each |        -41% |
| Stale misses of trade / hurry anger                                 | 285 / 245 | 236 / 210 | -17% / -14% |
| Stale misses of `BuildingEffects` (city)                            |       210 |       210 |           0 |

The in-window recomputes fell most. The undeclared sources were recomputed inside every
declared window: each work assignment, each growth step and each production step. The
inventory predicted 739 fewer stale misses, and 596 were measured, because the change
also moved where entries are made. Each of the three simple sources went from 352 stale
misses, 304 in-window recomputes and 148 hits a turn to 206, 9 and 588. Entries now made
where they used to be recomputed inside a window turn into hits, and sometimes into
later stale misses. Probed time is not compared, because the two runs ran at different
loads.

Alternating profiled runs, base then final, 8 turns each: three rounds on p8-400 and two
on s550. Per turn over the last 6 turns, at load averages of 18 to 26 from other agents'
games:

| Subject                                                 |                   Base |                  Final |                                           Change |
| :------------------------------------------------------ | ---------------------: | ---------------------: | -----------------------------------------------: |
| p8-400, `modifiers:collect` share of wall               |  26.4% / 25.3% / 26.1% |  26.8% / 25.6% / 25.0% |                                     within noise |
| p8-400, `modifiers:collect` allocation                  | 51.9 / 52.1 / 52.0 MiB | 51.3 / 51.4 / 51.4 MiB |                                            -1.2% |
| p8-400, contributions reused (`modifiers:reused` calls) |  6,985 / 6,975 / 6,957 |  8,587 / 8,629 / 8,635 |                                             +23% |
| p8-400, wall per turn                                   |     669 / 736 / 847 ms |   1,846 / 744 / 703 ms | within noise (the 1,846 ms run met a load spike) |
| s550, `modifiers:collect` share of wall                 |          31.5% / 30.6% |          31.3% / 29.6% |                                     within noise |
| s550, `modifiers:collect` allocation                    |        79.0 / 79.1 MiB |        77.9 / 78.2 MiB |                                            -1.3% |
| s550, contributions reused                              |          4,329 / 4,354 |          5,919 / 5,906 |                                             +36% |
| s550, wall per turn                                     |       1,258 / 1,132 ms |           919 / 924 ms |                    not attributable at this load |
| Allocation per turn (p8 / s550)                         |          162 / 208 MiB |          161 / 208 MiB |                                     within noise |

The real saving is what the inventory priced: a few milliseconds a turn. The sources
these changes keep cost almost nothing to recompute. The s550 wall times fell, but at
loads that varied between runs, and the collection share did not move, so the fall is
not claimed.

#### Rejected and Not Built

- **Per-city stamps** (Pass 28 recommendation 2, Pass 29's design). After steps 1 and 2
  they keep 91 misses a turn at p8 (2.3%) for 0.7% of the stale time, and none of them
  in `BuildingEffects`. The building completions and faith spreads that per-city stamps
  would also need to cover change buildings and religions. `BuildingEffects` reads those
  across cities: wonders, area effects, free resources, shrines. Their per-city share
  therefore rests on the reader contract Pass 29 found unprovable. Even granting a
  perfect contract for every city-local writer, they reach 9% of the stale time.
- **Declaring the map phase and the rollover.** About 7% (p8) and 5% (s550) of the stale
  time, and only if every one of about ten map systems and the rollover declares its
  real writes and every reader declares them unread. That means new domains for deal
  settlement, histories, relation memories, religious attitudes, events, the turn number
  and the combat history. The rollover's turn number is read by every turn-based source.
  `corporations:natural` alone keeps nothing, as the inventory shows.
- **Narrower chain widenings**: borders, completions, faith spreads, discoveries and
  worker builds.
  - Removing them outright is a 20 to 25% ceiling. The real writes are plot owners,
    buildings, religions, techs and improvements, which `BuildingEffects` reads, so a
    narrower domain keeps the costly entries only with a per-city contract.
  - A completion also publishes `BuildingCompleted`, whose subscribers widen to
    everything (Pass 29).
- **No-op `SetCityAssignmentsCommand`s.** 159 misses a turn at p8 follow only an
  assignment that changed nothing, for about 1 ms probed. The fix is for the AI not to
  issue them, which is the city planner's code; it is listed below.

#### Verification

- Every reference hash matches the base on the final build (copied aside):

  | Run                                                                   | Hash               |
  | :-------------------------------------------------------------------- | :----------------- |
  | p8-400 + 8                                                            | `62e8a9e840c0338b` |
  | s550 + 8; also with `--waves max` and with `DOTNET_PROCESSOR_COUNT=1` | `d1082481e02b0b5a` |
  | s450 + 8; also with `--waves max`                                     | `eb87e3047d0640fe` |
  | Seed 5, 8 players, 150 turns                                          | `fcacd17546e183f6` |
  | Medieval start (seed 7, 6 players, 150 turns)                         | `3f9fd3d23e112b75` |
  | Industrial start (seed 5, 4 players, 120 turns)                       | `97ac31795a854b73` |

- Each run alone under a 10 GiB memory cap, matching the base's hash:

  - `--verify-modifier-cache`: p8-400 + 2, s550 + 2, s450 + 4 (also with `--waves max`)
    and the whole industrial start;
  - `--verify-read-epochs`: p8-400 + 2 and s550 + 2.

- New tests:

  - `CitySourceDeclarationTests`: every city source declares something. Conscription
    reads only its anger among the public domains, and great people and revolution read
    none. Trade never reads work, queue or production. A verified game in which both
    angers and a golden age count down plays as an unverified one. Declaring the
    conscription anger unread makes it fail.
  - `AngerDecayWriteWindowTests`: a decay with no anger stamps nothing, and one with
    anger stamps its own domain alone under `VerifyWrites`. A city without the Cities
    state widens to everything. Removing the widen makes the window check fail.

- `mise run test`, `mise run test:verify`, `mise run test:e2e` and `mise run check:sync`
  pass.

#### Still Slow, Ranked

At p8-400 on the final tree, per turn, in probed time:

1. **Cold city ledgers at each turn's first chain step.** Leaving the outermost kernel
   span empties the modifier cache and the kept answers. The host may edit the state
   between calls (DESIGN.md, "Kernel spans").
   - Each `AdvanceTurn` therefore begins its chain cold: 41 `BuildingEffects` city
     misses at 2 to 3 ms each, including their cold kept answers (resource floods,
     building sets). That is 79 to 110 ms probed, about as much as every stale miss
     together.
   - In an all-AI turn, only the state hash runs between the AI turns that end one
     `AdvanceTurn` and the chain that starts the next.
   - Keeping answers across that boundary needs a host contract that the state was not
     edited directly, or a cheap way to check it. The state hash costs 13 to 38 ms, so
     hashing on entry and exit would eat most of the gain.
2. **`BuildingEffects` stale misses** (210 a turn, 54 to 66% of stale time). The writers
   that renew it are diffuse (above). The lever is a cheaper recompute (Pass 34) rather
   than fewer invalidations.
3. **In-window recomputes during `cities:growth`.** Civic effects of the player ledger
   are recomputed while growth writes populations: about 54 a turn, at about 0.3 ms
   each. Nested per-city windows inside the growth step would not help, because the
   player ledger reads every city's population.
4. **No-op work assignments from the AI** (159 stale misses a turn, about 1 ms): for the
   city planner, not the write model.
5. **The map phase and rollover, declared together** (7% of stale time, above).

______________________________________________________________________

### Pass 44: Bare Requirement Leaves, Irrigation Floods and Worker Previews

- **Date**: 2026-12-03
- **Commits**: `0dcccf46` (irrigation flood and plot yield parts), `a4cb4998` (allowed
  build previews), `b181cce2` (bare evaluator answers), `d1187ec4` (bare answers where
  only success is read), `f1682044` (happiness margin alone), `9316a314` (mod versions),
  then this documentation

This pass takes three items from Pass 42's remaining list at p8-400: requirement leaves
that built their failure text when only the answer was wanted, worker previews and plot
checks, and city views rebuilt after commands. Probes showed the first and third were
smaller than they looked. Failure text was a small part of the bare requirement checks'
allocation; most of it was the leaves' own reads. City views mostly follow real writes,
and the existing reuse already catches the repeats. The worker items hid a larger cost.
Every improved plot's yields asked for irrigation, whether or not irrigation changed
them, and each irrigation flood allocated a map-sized array. That cost every plot
calculation 48 MiB over eight turns at p8-400. The evaluator contract now has a bare
answer, irrigation is asked only where it adds yield and floods into a reused buffer,
and an allowed build is previewed without checking it again. Every final state is
byte-identical to the base tree. Whole-run allocation falls by 7 to 9%.

#### Method, Saves and Hashes

- **Builds**: base `9027a795` (Passes 31 to 42 merged); final `9316a314`. Each
  `Ariel.SyncCheck` build was copied aside and run through
  `mise run ai:play -- --bin DIR` with `DOTNET_TC_CallCountingDelayMs=0`.

- **Saves**: p8-400, s450 and s550, loaded with `--load SAVE --force`. The final tree
  bumps AI to 1.27.0, World to 1.30.0, Cities to 1.55.0, Economy to 1.12.0, Military to
  1.45.0, Research to 1.16.0, Government to 2.13.0, Foundation to 1.31.0, Barbarians to
  2.7.0, Corporations to 8.5.0, Great People to 3.17.0 and Espionage to 5.7.0.

- **Reference hashes**: the same as Pass 42's, and all match on the final build:

  | Run                                                           | Hash               |
  | :------------------------------------------------------------ | :----------------- |
  | p8-400 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1` | `62e8a9e840c0338b` |
  | p8-400 + 2 with both verify switches                          | `27f7a0db0a2d9d93` |
  | s450 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1`   | `eb87e3047d0640fe` |
  | s550 + 8, also `--waves max` and `DOTNET_PROCESSOR_COUNT=1`   | `d1082481e02b0b5a` |
  | new8 (seed 5, 8 players, 150 turns)                           | `fcacd17546e183f6` |
  | Medieval start (seed 7, 6 players, 150 turns)                 | `3f9fd3d23e112b75` |
  | Industrial start (seed 5, 4 players, 120 turns)               | `97ac31795a854b73` |

- **Probes** (temporary, never committed): each bare requirement leaf by kind and answer
  (`Passes` and `Refuses`); every top-level explained `Evaluate` by its caller (a stack
  frame); the worker planner's shared plot check, preview and present yields; the
  preview's legality, proposed yields and work; the plot calculation's parts (nature,
  improvement, modifier sources one by one, thresholds, finalizers); natural yields in
  worker checks, and how many asked a minimum of zero; city view builds with their
  yields and wellbeing, and each caller of `ViewOf`; and city yield and wellbeing
  computations counted per read epoch, with epochs renewed while still open counted as
  the same state.

- **Load**: other agents ran Ariel games and test suites throughout, at load averages of
  4 to 36 on 12 cores. Only the quiet p8-400 pair, at load 4.4 to 5.5, gives wall times
  to trust; the others are shown with their load and are dominated by it. The tables
  lead with counts and allocation.

#### Where the Allocation Went

p8-400 + 8, probed, summed over threads for the eight turns, on the base tree:

| Probe                                              |  Calls |  MiB | Notes                                                                |
| :------------------------------------------------- | -----: | ---: | :------------------------------------------------------------------- |
| Plot yields' improvement part (every caller)       | 17,482 | 48.0 | the irrigation flood's map-sized array, asked of every improved plot |
| Worker previews                                    |  3,755 | 30.8 | mostly proposed yields, then the legality checked again              |
| Worker plot checks                                 | 17,186 | 15.6 | natural yields 9.7 of it                                             |
| … natural yields                                   |  8,179 |  9.7 | 4,193 for improvements that ask no minimum                           |
| Bare requirement leaves                            |        | 25.4 | civic 9.8, bonus 8.0, building class 4.0, technology 2.3             |
| Explained requirement checks read only for success |  4,042 |  6.0 | research eligibility 3,027 (4.7), promotions 1,015 (1.3)             |
| City view builds                                   |    625 | 30.6 | yields 15.6, wellbeing 14.0                                          |
| … the economy planner's unrest check               |        |  6.0 | reads only the happiness margin                                      |

- **Requirement leaves**: most of a leaf's cost was its own reads, not the failure text.
  A civic leaf boxed an enumerator over the player's civics. A bonus leaf's cost was
  nearly all the resource count it asks.
- **City views**: yields were worked out 2,796 times first in their read epoch and 188
  times again in the same epoch on another thread. AI contexts renewed 192 epochs with
  no write in between (the citizens and cities planners refresh), and counting those as
  one epoch found only 36 more repeats. The city planner's views, about 500 of the 625,
  come right after the citizens planner's assignment commands, so the state is new and
  no reuse is missed. The unrest check and the capital gate read only the margin. The
  war planner's staging count built one view in eight turns.

#### What Was Built

1. **Irrigation and plot yield parts** (`0dcccf46`):
   - An improvement's river, irrigation, route and bonus parts are added only when they
     are non-zero, since a zero vector adds no ledger line. Irrigation is asked only of
     improvements it changes. The parts' source names are built once per improvement.
   - The irrigation flood keeps a per-thread mark buffer and queue, stamped per flood
     instead of cleared, as the resource network's search keeps its buffers. Fresh water
     checks the plot and its neighbours without enumerating a range.
     `TeamCapabilities.Any` walks a team's technologies for a capability without a
     closure.
   - Natural yields read the plot with the feature to use, instead of a copied natural
     plot. A worker check works them out only for an improvement that asks a positive
     minimum, since nature clamps at zero, and asks fresh water once.
2. **Allowed build previews** (`a4cb4998`). `IWorkerBuildService.PreviewAllowed` gives
   the yields and work of a build `ValidateAt` allows, and `Preview` is the legality
   check followed by it. The planner asks it once `ValidatePlot` and `ValidateWorker`
   allow the build (Pass 42 showed `ValidateAt` is null exactly then). A held mission's
   legality asks `ValidateAt` instead of a whole preview.
3. **Bare evaluator answers** (`b181cce2`). `IRequirementEvaluator.Passes` is true
   exactly when `Evaluate` returns null, and the bare checks (`Passes`, `PassesKind`,
   `Refuses`) ask it. Its default asks `Evaluate`, so mod evaluators keep working. Every
   built-in evaluator overrides it: the predicate evaluators answer by their predicate,
   `CityRequirements` decides once and explains that answer, `BuildingRequirement`
   counts without closures, and the bonus leaf stops at the first city that holds the
   count. `ICityRequirementService` gains the same member. The civic predicate walks the
   civics without boxing, and the corporation leaf asks `HasBranch` instead of copying
   the city's corporations.
4. **Bare answers where only success is read** (`d1187ec4`). An inventory of the
   explained callers switched eight requirement callers to `Passes`: conscription, role
   units, culture levels, goody technologies, the barbarians' unit choice, natural
   corporations, a finished build's feature production, and `CityCommerce.Convert`.
   `IResearchService.CanResearch` (and `CanSelect` on it) serves research progress, the
   next selection, the great person discovery choice, the corporation civic valuer and
   spy missions. `IUnitService.CanPromote` serves the military planner's promotion
   choice. After this, only command validation explains (production 134 times in eight
   turns); research and promotions explain 30 and 5 times.
5. **Happiness margin alone** (`f1682044`). `AiContext.HappyMargin` reads the view's
   margin when the segment holds the view, else the city's wellbeing. The unrest check
   and the capital gate ask it, and the war planner's staging count asks the city's
   threat directly.
6. **Mod versions** (`9316a314`).

Probe totals at p8-400 + 8 on the final tree, against the base above:

| Probe                                  |                   Base |                 Final |
| :------------------------------------- | ---------------------: | --------------------: |
| Plot yields' improvement part          | 17,482 calls, 48.0 MiB | 17,361 calls, 3.3 MiB |
| Worker previews                        |  3,755 calls, 30.8 MiB |  3,755 calls, 9.7 MiB |
| Worker plot checks                     | 17,186 calls, 15.6 MiB | 17,186 calls, 7.0 MiB |
| Natural yields in worker checks        |   8,179 calls, 9.7 MiB |  2,064 calls, 1.3 MiB |
| Bare requirement leaves                |               25.4 MiB |              23.6 MiB |
| … civic / technology / bonus           |    9.8 / 2.3 / 8.0 MiB |   5.0 / 0.0 / 6.7 MiB |
| Explained checks read only for success |   4,042 calls, 6.0 MiB |     35 calls, 0.0 MiB |
| City views, plus the unrest check      |               30.6 MiB |              28.8 MiB |

The building class leaves rose from 4.0 to 11.6 MiB. That is the same work charged to
another leaf: a city's building lists are worked out once per read epoch and thread, and
whichever check asks first pays. Now that other leaves ask less, the class leaf is often
first. The unrest check saved little because the city's wellbeing, which it still needs,
was most of the view.

#### Results

Profiler on, `DOTNET_TC_CallCountingDelayMs=0`. p8-400 ran alternately (base, final,
base, final) at load 4.4 to 5.5. Figures are per turn over the last 6 turns, summed over
threads, and each cell gives both runs. The first alternating set ran at load 15 to 21
and gave the same allocation, but wall times twice as long, swinging with the load.

| Subject                                        |                      Base |                     Final |            Change |
| :--------------------------------------------- | ------------------------: | ------------------------: | ----------------: |
| p8-400, allocation per turn                    |         146.3 / 146.2 MiB |         133.4 / 133.7 MiB |               −9% |
| p8-400, wall per turn                          |              344 / 342 ms |              336 / 331 ms |         −2 to −3% |
| p8-400, `ai:workers`                           | 29 / 28 ms, 4.1 / 4.2 MiB | 24 / 24 ms, 3.2 / 3.1 MiB |        −24% alloc |
| p8-400, `ai:citizens`                          |             9.4 / 9.5 MiB |             8.4 / 8.5 MiB |              −11% |
| p8-400, `ai:military` / `great_people:planner` |           13.2 / 13.0 MiB |           12.6 / 12.4 MiB |               −5% |
| p8-400 on one processor, allocation per turn   |                 144.0 MiB |                 130.9 MiB |               −9% |
| p8-400 on one processor, wall per turn         |                    327 ms |                    320 ms | −2%, one run each |
| p8-400 on one processor, `ai:workers`          |                   5.7 MiB |                   3.9 MiB |              −32% |
| s550 + 8, allocation per turn                  |                 186.8 MiB |                 172.9 MiB | −7%, one run each |
| s550 + 8, `ai:workers`                         |                  10.6 MiB |                   4.1 MiB |              −61% |

Whole games, two alternating runs of new8 and one run of the industrial start:

| Subject                                                      |                Base |               Final |                      Change |
| :----------------------------------------------------------- | ------------------: | ------------------: | --------------------------: |
| new8, allocation                                             |   3,281 / 3,283 MiB |   3,071 / 3,059 MiB |                         −7% |
| new8, `ai:workers` allocation                                |       135 / 121 MiB |       105 / 103 MiB |                        −18% |
| new8, `ai:citizens` allocation                               |       338 / 338 MiB |       307 / 306 MiB |                         −9% |
| new8, `ai:cities` allocation                                 |       233 / 206 MiB |       181 / 178 MiB |                        −19% |
| new8, wall                                                   |       31.1 / 15.4 s |       23.3 / 14.1 s |               load 20 to 33 |
| Industrial start, allocation                                 |           3,922 MiB |           3,558 MiB |                         −9% |
| Industrial start, `ai:workers` / `ai:citizens` / `ai:cities` | 135 / 381 / 172 MiB | 100 / 332 / 149 MiB |          −26% / −13% / −13% |
| Industrial start, wall                                       |              12.4 s |              11.8 s | load 15 to 17, one run each |

`ai:citizens` falls because its work choice asks plot yields, whose irrigation part now
floods only where it adds yield, and without the array. `ai:workers` falls for that
reason too, and for the previews and natural yields.

#### Rejected and Not Built

- **Splitting `Evaluate` into a bare test and a separate explanation**: the explaining
  path would then test every failing leaf twice. Callers that explain are commands and
  screens, so the cost is small, but the default `Passes` gives the same contract with
  no double work. Not built.
- **Keeping one epoch across `AiContext.Refresh` when nothing wrote**: `Refresh` is
  public and documented for use after a mutation, and the probe found only 36
  computations it would save. Not built.
- **Cheaper bonus leaves**: 3,221 failing bonus leaves still cost 5.6 MiB. That is
  `ResourceAccess.Count`, the trade network's count, not the evaluator. Not attempted.
- **Avoiding the sorted collections' enumerators**: walking a team's technologies or a
  player's civics allocates the enumerator's internal stack, because both are sorted
  collections. Changing the state's collection types is not this pass's to do. Not
  attempted.

#### Verification

All on the final code:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on p8-400, s450 and s550, and p8-400 + 2 with
  `--verify-modifier-cache` and `--verify-read-epochs` together.
- New tests:
  - `RequirementEvaluatorTests` checks every registered evaluator's `Passes` against its
    `Evaluate`. It covers every content leaf, plus each definition an evaluator names
    under counts 0 and 2 and parameters 1 and 2. It also checks
    `RequirementService.Passes` against `Evaluate` for every content requirement.
    Subjects are each player, city and some units of a played industrial game (with
    corporation branches and the optional Corporations, Espionage and Projects mods),
    and players without cities. Making an evaluator's `Passes` answer differently from
    its `Evaluate` fails it;
  - `WorldRulesTests` checks `PreviewAllowed` against `Preview` for allowed builds of a
    played game. It also checks fresh water and irrigation against a plain breadth-first
    search for every plot and player, with every team but one carrying irrigation;
  - `ResearchRulesTests` checks `CanResearch` against `Validate` for every technology;
  - `MilitaryRulesTests` checks `CanPromote` against validating the promotion action for
    the units of a played game and every promotion;
  - `AiCalculationTests` checks `HappyMargin` against the view's margin for the cities
    of a played game.
- `mise run test`, `mise run check:sync` (seed 1, 101 turn hashes, `e0dc247fe43b2334`),
  `mise run test:e2e`, `mise run test:verify`, `mise run test:worldgen` and
  `mise run build:game` pass.

#### Still Slow, Ranked

At p8-400 on the final tree, over eight turns:

1. **Idle caravans' cold route prices** and **the expansion check's economy**: unchanged
   from Pass 42.
2. **City views after the citizens planner's commands**: about 23 MiB, real work on new
   state. The lever is cheaper city yields and wellbeing (Pass 39), not reuse.
3. **Building class and bonus leaves**: 11.6 and 6.7 MiB. These are the city building
   lists and trade network counts they read, whichever leaf asks first in a scope.
4. **Worker previews' proposed yields**: 9.7 MiB, mostly the plot's modifier sources
   asked of a proposed plot (`CivicEffects` was 9.6 MiB over all plot calculations in
   the base probe).
5. **Sorted collection walks**: the team's technologies in plot yields and capability
   checks, and the civics in civic leaves (5 MiB), each allocate an enumerator stack.

______________________________________________________________________

### Passes 31 to 44 Together: Before and After on a Quiet Machine

- **Date**: 2026-12-03
- **Builds**: base `7a7a80f2` (main before Pass 31); final `05ae057a` (Passes 31 to 44
  and the startup passes merged). Each `Ariel.SyncCheck` Release build was copied aside
  and run through `mise run ai:play -- --bin DIR`.

Every pass from 31 to 44 was measured while four to six other agents shared the machine,
at load averages of 4 to 67. Their allocation figures and call counts hold; their
milliseconds do not compare across passes. These runs were taken after all of this
session's agents had stopped, at load averages of 0.9 to 1.6 (6.6 for the first run),
and are the wall-time record for the session.

#### Method

- **Whole game**: `--seed 5 --players 8 --turns 150` (new8), profiler on, default tiered
  compilation, so the figure includes the JIT as a player sees it. Three rounds of base,
  final, final, base.
- **Late save**: s550 (seed 3, 4 players, turn 551, 43 cities, about 520 units, made on
  the base tree), `--turns 30`, `DOTNET_TC_CallCountingDelayMs=0`, the last 20 turns
  averaged. Base, final, final, base. The final build loads it with `--force`.
- **Hashes**: identical on both builds in every run: new8 `fcacd17546e183f6`, s550 + 8
  `d1082481e02b0b5a`, s550 + 30 `f73b99181859f337`.
- The eight-player turn-401 save (p8-400) was made on the Pass 38 tree, so the base
  build cannot load it and it is not in this comparison.

#### Results

| Workload                  | Measure                     |           Base |          Final |   Change |
| :------------------------ | :-------------------------- | -------------: | -------------: | -------: |
| s550, turns 562 to 581    | Wall per turn               |   614 / 616 ms |   345 / 345 ms | **-44%** |
|                           | Turn systems per turn       |   233 / 235 ms |   161 / 162 ms |     -31% |
|                           | AI per turn                 |   364 / 366 ms |   173 / 174 ms |     -52% |
|                           | Allocation per turn         |  571 / 572 MiB |  192 / 193 MiB |     -66% |
| new8, 150 turns           | Profiled time (6 runs each) | 19.5 to 20.3 s | 13.0 to 14.1 s | **-32%** |
|                           | Process wall, start to exit | 21.2 to 21.9 s | 14.5 to 15.6 s |     -30% |
|                           | Managed allocation          |      7,145 MiB |      3,169 MiB |     -56% |
|                           | Collector pauses            |          0.9 s |          0.5 s |     -44% |
| s550 + 8, default tiering | Process wall, start to exit | 11.4 to 11.7 s |   8.9 to 9.6 s |     -20% |

The 8-turn late-save runs without pinned tiering never reach a steady state: the turn
times still fall at the eighth turn on both builds, so only their totals are listed.

#### Where It Came From

By the passes' own measurements, the largest shares were incremental sight and the kept
contact scan (Pass 31), cheaper modifier rebuilds (Pass 34), the per-scope city yields
and the work choice (Pass 37), and the planners' bare eligibility answers (Passes 36,
40, 42 and 44). Passes 41 and 43 found that the write model's stale misses no longer
come from other players and that the remaining ones are cheap; the largest open item
there is the cold kernel span at the start of every turn chain (Pass 43).

#### Still Slow, Ranked

1. **Cold ledgers at the start of each turn chain**: about 80 to 110 ms a turn of
   `BuildingEffects` city ledgers rebuilt after the kernel span empties (Pass 43). Pass
   45 measured this again on a quiet machine: 25 to 31 ms a turn probed, and keeping
   answers across the span boundary keeps none of it.
2. **Moves**: sight, contacts and the command itself for every unit move (Passes 31, 35,
   40).
3. **The economy behind civics, campaign review and expansion**: city commerce rebuilt
   on new state after every command (Passes 36, 38, 39, 42).
4. **The lockstep hash**: serialization is now half of each hash (Pass 33).

______________________________________________________________________

### Pass 45: Answers Kept Between Kernel Calls (Measured, Not Built)

- **Date**: 2026-12-03
- **Commits**: this section and the DESIGN.md note only. No code changed, so every hash
  is the base tree's.

Pass 43 ranked first the cold city ledgers at the start of each turn chain. Leaving the
outermost kernel span empties the modifier cache and the kept answers, because a host
may edit the state directly between calls. Each `AdvanceTurn` therefore asked about 41
`BuildingEffects` city ledgers cold. This pass designed a host contract that lets kept
answers survive the boundary, built it with a check that catches a broken promise, and
probed what it kept.

It keeps nothing. Every ledger that used to be cold at the start of the chain is now
stale at the same point, one for one, at both saves. The entries the AI turns leave
behind are invalidated before the chain asks for them:

- usually by the last AI players' own undeclared commands (deals, ranged strikes,
  missions, peace, conquest);
- otherwise by an earlier player's chain step that widens to everything (a completion, a
  faith spread, a worker's finished build, a discovery, a timer that ends).

The contract would add a public API and a promise every host must keep, for no measured
gain. Under the architecture rule in AGENTS.md, it was not committed.

#### Method, Saves and Hashes

- **Base**: `ca5b6545` (main, with Passes 31 to 44 and the startup passes).
- **Contract build**: the base plus the contract described below, with `hash-trace`
  (`mise run ai:play`) opting in. Both `Ariel.SyncCheck` Release builds were copied
  aside and run through `mise run ai:play -- --bin DIR`.
- **Saves**: `p8-400` (seed 5, 8 players, turn 401, 41 cities) and `s550` (seed 3, 4
  players, turn 551, 43 cities), copied to the scratch directory and loaded with
  `--force`.
- **Hashes**: the contract build matches the base in every run: p8-400 + 8
  `62e8a9e840c0338b`, p8-400 + 30 `56406d21a3d494a9`, s550 + 8 `d1082481e02b0b5a` and
  s550 + 30 `f73b99181859f337`.
- **Probe**: never committed. It is kept in the scratch directory as
  `/var/tmp/ariel/coldspan/probe/probe45-with-contract.patch` (contract and probe
  together), `contract-only.patch`, `Simulation.Probe45.cs` and the analysis script
  `an45.py`.
  - Every write stamp records its writer, the domains it stamped and the phase of the
    turn: before the chain, the player chain, the map phase, the rollover, or the AI
    turns.
  - Every modifier miss is counted by scope and phase. A `BuildingEffects` city miss
    also records whether it was cold or stale, the phase its entry was made in, and
    every writer since then that stamped something the source reads.
  - An environment switch turns the contract off in the same binary, so both modes were
    probed with one build.
  - The first turn after loading is left out, so each run covers 7 turns.
- **Load**: the timing rounds ran at load averages of 0.2 to 1.3 on 12 cores.

#### The Contract That Was Built and Measured

- **Opt-in host promise.** A property, `Simulation.KeepAnswersBetweenCalls`, says that
  between kernel calls the host reads the state and never writes it.
  - It is off by default, so tests and tools that arrange a game by editing its state
    keep today's behaviour.
  - With it, leaving the outermost span neither stamps nor empties the tables, and
    entering it does not stamp. Kept contributions, kept query answers and state watch
    marks therefore carry over to the next call.
  - Reads between calls still neither use nor fill the tables (`KeepsAnswers` stays
    "inside kernel work").
  - Like `AiWaveLimit`, it is neither saved nor hashed, so a host sets it again after
    every load. The kernel's own forks start without it.
- **One API for direct edits.** `Simulation.EditDirectly()` returns a scope: kernel work
  inside an undeclared write window. Existing stamping then invalidates everything,
  nothing kept is used during the edit, and the edit may issue commands.
- **Verification.** Under `VerifyWrites` or `VerifyReadEpochs`, leaving the outermost
  span hashes the state (`StateHasher.Hash`, without the random stream), and the next
  entry hashes it again and throws on any difference. This is stricter than recomputing
  kept answers at entry: it catches any direct edit, whether or not a kept answer would
  have been reused. `KeptQuery` answers cannot be recomputed there anyway, because the
  table stores no compute delegate.
- **The direct-edit paths, enumerated:**
  - **`hash-trace`** (ai:play, check:sync). Between turns it only hashes, saves and
    profiles; none of these writes. A reload makes a new simulation, and background turn
    work comes back through `CompleteTurnWork`, which replaces the state and forgets
    everything.
  - **The client** (`GameSession`). Every change goes through its `ICommandChannel`, and
    its own citizen edits work on copies.
    - A load or a multiplayer restart makes a new simulation, so the session would carry
      the setting over as it does `AiWaveLimit`.
    - Multiplayer seat changes are commands (`SetPlayerControlCommand`).
    - The only direct edits are the capture and debug paths: `Main.PrepareDebugStage`
      (contacts, the conquest flag, reveals and visible plots), `Main.RevealEverything`,
      `DebugScenario.Apply` and `TerrainShowcase.Prepare`. `Validate` and `MeshPlot`
      also call `DebugScenario.Apply`. All of these would go through `EditDirectly`.
  - **Tests.** Many edit the state between commands. `WriteWindowTests` even asserts
    that nothing is reused across such an edit, and the client tests arrange sessions
    the same way. They keep the default.
  - **Forks.** Speculative and background-turn forks are new simulations with empty
    tables. A fork's tables cannot be handed over either. `ModifierContext` holds
    references to the simulation and the city, so its entries name another simulation's
    objects.
- **Where it could matter at all.** The shipped client plays AI turns as background turn
  work on a fork, which starts empty, so the client would gain only between the human
  player's own commands. The headless runs and the timing below are the best case.

#### What the Probe Found

Per turn, over turns 402 to 408 (p8-400) and 552 to 558 (s550), `BuildingEffects` city
misses in the player chain. Times are probed and include the kept answers each recompute
asks again (resource floods, building sets).

| Subject                                                                 |         p8-400 |           s550 |
| :---------------------------------------------------------------------- | -------------: | -------------: |
| Base: cold misses                                                       | 35.1 (24.5 ms) | 36.9 (30.1 ms) |
| Contract: cold misses                                                   |              0 |              0 |
| Contract: stale misses of entries made in the AI turns                  | 35.1 (24.7 ms) | 36.9 (30.7 ms) |
| ... renewed by AI commands after the entry was made, and by chain steps | 20.3 (15.9 ms) | 27.1 (25.5 ms) |
| ... renewed by AI commands only                                         |   1.1 (1.3 ms) |   2.6 (2.3 ms) |
| ... renewed by chain or pre-chain steps only                            |  13.7 (7.5 ms) |   7.1 (2.9 ms) |
| Kept hits in the chain, all scopes: base / contract                     |  2,371 / 2,377 |  2,764 / 2,764 |
| Kept hits in the whole turn: base / contract                            |  5,258 / 5,264 |  5,211 / 5,212 |

- **The entries are already dead when the turn starts.** 61% of the carried entries at
  p8 (70% of their time) and 80% at s550 (91% of their time) were renewed by a later AI
  player's command before `AdvanceTurn` began. Those commands are the broad writes Pass
  27 left undeclared (deals, ranged strikes, missions, peace and conquest) and moves
  that fight.

- **The chain renews the rest.** The players' chains run one after another, so player p
  asks for its city ledgers after players 0 to p-1 have run every step. These writers
  were present in the chain misses of carried entries, as a share of their time:

  | Writer                                                           | p8-400 | s550 |
  | :--------------------------------------------------------------- | -----: | ---: |
  | `cities:completion` (widens when an order completes)             |    86% |  77% |
  | `religion:city_turns` (faith spreads)                            |    74% |  41% |
  | `world:workers` (a finished build)                               |    70% |  17% |
  | `research:progress` (a discovery)                                |    49% |  20% |
  | `foundation:timers` (before the chain; widens when a timer ends) |    46% |  67% |
  | `cities:borders` (a plot changes owner)                          |    28% |  30% |
  | `great_people:births`                                            |    16% |  30% |

  `BuildingEffects` reads what each of them writes: buildings across cities, religions,
  improvements through the resource network, techs and plot owners.

- **Not even a ceiling.** Suppose every chain step stamped nothing `BuildingEffects`
  reads, which Pass 43 bounded at 20 to 25% of the stale time and could not make honest
  without per-city contracts. Even then the contract would add 7.5 ms (p8) and 2.9 ms
  (s550) probed a turn: the carried entries that only chain steps renew.

- **Pass 43's figure, corrected.** It probed 79 to 110 ms a turn under loads of 7 to 44
  and with a probe that serialized the state around every window. On a quiet machine the
  same misses cost 24.5 ms (p8) and 30.1 ms (s550) probed. There were 35 to 37 of them a
  turn, not 41. More importantly, they were never a boundary cost: with the boundary
  removed they are the same number of stale misses.

#### Wall Time

Alternating runs, base then contract, two rounds of each save, `--turns 30`,
`DOTNET_TC_CallCountingDelayMs=0`, profiler on, the last 20 turns averaged:

| Workload                 | Measure                        |              Base |          Contract |       Change |
| :----------------------- | :----------------------------- | ----------------: | ----------------: | -----------: |
| p8-400, turns 412 to 431 | Wall per turn                  |  261.7 / 255.6 ms |  253.8 / 259.0 ms | within noise |
|                          | Allocation per turn            | 132.5 / 132.5 MiB | 131.6 / 131.3 MiB | within noise |
|                          | `modifiers:collect`, 30 turns  |  2,774 / 2,829 ms |  2,748 / 2,814 ms | within noise |
|                          | Contributions reused, 30 turns | 195,651 / 195,503 | 195,772 / 195,784 |        +0.1% |
| s550, turns 562 to 581   | Wall per turn                  |  343.3 / 344.7 ms |  341.2 / 344.0 ms | within noise |
|                          | Allocation per turn            | 193.2 / 192.6 MiB | 192.1 / 192.6 MiB | within noise |
|                          | Contributions reused, 30 turns | 187,659 / 187,635 | 187,639 / 187,657 |            0 |

#### Rejected and Not Built

- **The host contract** (above). It is safe and its check is exact, but it keeps nothing
  at either save. The cost would be real:

  - a public property and a direct-edit API;
  - a promise that the client, the tools and every future host must keep;
  - the capture paths rewritten through `EditDirectly`;
  - a stale answer in a lockstep client wherever the promise breaks unverified.

  The design is recorded in DESIGN.md ("Kernel spans") in case narrower writers make
  carried entries survive later.

- **Handing kept answers to background turn work**, which is where the client plays AI
  turns: modifier contexts hold the simulation and city objects, so a fork cannot use
  them, and translating keys would buy no more than the contract buys headless.

- **Declaring the AI's broad commands or narrowing the chain's widenings** to let the
  carried entries live: these are the per-city contracts and undeclared broad writes
  that Passes 27, 29 and 43 measured and rejected. This pass adds that the boundary adds
  at most 3 to 8 ms probed a turn even on top of them.

#### Still Slow, Ranked

1. **`BuildingEffects` stale misses**: about 25 to 31 ms a turn probed in the chain
   alone (this pass) and 54 to 66% of all stale time (Pass 43). They are renewed by
   broad writes that really change what the source reads, so the lever is a cheaper
   recompute (Pass 34), not fewer invalidations.
2. **Moves**: sight, contacts and the command itself for every unit move (Passes 31, 35,
   40).
3. **The economy behind civics, campaign review and expansion**: city commerce rebuilt
   on new state after every command (Passes 36, 38, 39, 42).
4. **The lockstep hash**: serialization is now half of each hash (Pass 33).

______________________________________________________________________

### Pass 46: Cheaper Building Ledger Recomputes (Replacers, Built Lines and Shared Floods)

- **Date**: 2026-12-03
- **Commits**: `61566f1d` (a building's own replacers), `1a55c024` (vicinity floods only
  for a qualifying plot), `a814af44` (`ModifierSink.AddLines`), `fde0773e` (built
  building lines), `c221630c` (kept reaching buildings), `83e2c771` (shared connected
  plots), `245004fa` (mod versions), `ffd07340` (several-key test), `07dd3cd7` (lookup
  without a closure), then the documentation

Passes 43 and 45 left one modifier cost on top: stale `BuildingEffects` city ledgers, 54
to 66% of all stale recompute time. Real broad writes renew them, so this pass makes
each recompute cheaper instead of rarer. Pass 34 had ranked the local building lines
first, about 36 buildings with about 15 number fields each. Probed by phase, the number
fields turned out to be about 1% of a recompute. The cost was resolving building sets:
asking every building whether each replacing building of the set replaced it. With that
fixed, a recompute costs about half as much. The rest of the pass builds each building's
lines once per definition, keeps the player's buildings that reach other cities, and
stops two kinds of network flood. Every final state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base is `8e50fcec` (main, Pass 45 documented); final is `07dd3cd7`. Each
  `Ariel.SyncCheck` Release build was copied aside and run through
  `mise run ai:play -- --bin DIR`.

- **Saves**: `s550` (seed 3, 4 players, turn 551, 43 cities) and `p8-400` (seed 5, 8
  players, turn 401, 41 cities), copied to the scratch directory and loaded with
  `--force`. The final tree bumps Cities to 1.56.0 and World to 1.31.0.

- **Reference hashes**: every one matches on the final build:

  | Run                                                           | Hash                                                         |
  | :------------------------------------------------------------ | :----------------------------------------------------------- |
  | s550 + 30 / p8-400 + 30                                       | `f73b99181859f337` / `56406d21a3d494a9`                      |
  | s550 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `d1082481e02b0b5a`                                           |
  | p8-400 + 8 (also `--waves max`) / s450 + 8                    | `62e8a9e840c0338b` / `eb87e3047d0640fe`                      |
  | s550 + 2 / p8-400 + 2 / s450 + 4                              | `0be53e80e9eea083` / `27f7a0db0a2d9d93` / `539d3b0ab3da63b6` |
  | Seed 5, 8 players, 150 turns                                  | `fcacd17546e183f6`                                           |
  | Seed 7, 6 players, 150 turns, medieval start                  | `3f9fd3d23e112b75`                                           |
  | Seed 5, 4 players, 120 turns, industrial start                | `97ac31795a854b73`                                           |

- **Probe**: never committed. It is kept as
  `/var/tmp/ariel/buildings/probe/probe46.patch` (base tree, with per-building and
  building-set laps), `probe46-final.patch` (final tree) and `Probe46min.cs` (the timer,
  which keeps only the phase laps so both trees pay the same overhead).

  - It times each `BuildingEffects` city recompute and its phases: the running set, the
    bonuses (with the available resources), the local lines, the lines from the owner's
    other cities, the counted set and the bonus lines.
  - Runs were `--turns 8` and `--turns 1` with `DOTNET_TC_CallCountingDelayMs=0`. The
    figures are the difference divided by 7, so the cold first turn is left out.

- **Load**: the probe runs in the table ran at load averages of 0.4 to 0.9 (an earlier
  pair at 6 to 7 agreed within 3 ms a phase), the timing rounds at 1.1 to 2.1, on 12
  cores.

#### Where the Time Went

A first, finer probe of the base tree at s550 + 8 split the local lines and the building
sets. It ran without pinned tiering and includes the cold first turn, and its
per-building laps inflate the local lines, so only its proportions are used:

- The 15 number fields took 12.5 ms of about 1,300 ms of recomputes over the run: about
  1%.
- `CityBuildingRules.Selection.HasReplacer` took about 1.1 s inclusive over 356,000
  calls. It was most of every building set resolved (the running set, the counted set
  and the free grants' source sets), and those sets lie under every phase but the bonus
  lines. Three of four buildings in the content have no replacer at all, yet each was
  checked against every replacing building of its set.
- The vicinity bonuses took about 200 ms over the run, most of it flooding the city's
  network for its connected plots (after the replacer fix, the floods were 122 of 136
  ms). Only four buildings have vicinity bonuses, but the flood came first, before any
  plot was checked.
- The building's tech lines walked the team's whole tech set for every building with a
  tech map: about 30 µs a building.

Per turn, `BuildingEffects` city recomputes, probed, base against final:

| Phase                               |   s550 base |  s550 final | p8-400 base | p8-400 final |
| :---------------------------------- | ----------: | ----------: | ----------: | -----------: |
| Recomputes a turn                   |         238 |         238 |         255 |          255 |
| Running set                         |     10.0 ms |      4.3 ms |     12.9 ms |       5.3 ms |
| Bonuses (available resources)       |     10.7 ms |      8.7 ms |     15.1 ms |      15.6 ms |
| Local lines (vicinity included)     |     16.0 ms |      6.3 ms |     12.5 ms |       3.8 ms |
| Lines from the owner's other cities |     10.9 ms |      2.4 ms |      5.8 ms |       2.6 ms |
| Counted set                         |     15.8 ms |      4.4 ms |     10.5 ms |       2.9 ms |
| Whole recompute                     | **64.2 ms** | **28.0 ms** | **57.7 ms** |  **31.0 ms** |

The bonuses are now the largest phase. They are the player's network layout (Pass 34),
which is stale together with the ledger and floods once per network.

#### What Was Built

1. **A building's own replacers** (`61566f1d`): `CityBuildingRules.ReplacersOf` gives
   the content's replacers of a building in ordinal id order. It is built once per
   content database by inverting `ReplaceBuildings` (ids and classes set to true) and
   `ReplacedBy`, with each pair checked by `Replaces`. `HasReplacer` visits those the
   set holds, in the set's own order. With cyclic replacements, which building is asked
   first decides the answer, so the same activity checks must run in the same sequence;
   they do. A test compares the running and counted sets with the old scan for all 256
   subsets of eight buildings whose replacements and extensions form cycles. Reversing
   the visiting order fails it.

2. **Vicinity floods only for a qualifying plot** (`1a55c024`): `VicinityBonuses.Has`
   checks a plot's validity (owner, bonus, an improvement that makes it valid) before
   asking for the city's connected plots. A plot still counts only when both hold. At
   s550 + 8 the floods fell from 864 to 391.

3. **`ModifierSink.AddLines`** (`a814af44`): the private `Append` that adds kept
   contributions becomes public. It adds a sink's lines and updates the typed vectors
   from them, as the add calls that made them did.

4. **Built building lines** (`fde0773e`, `07dd3cd7`): `BuildingLines` holds a
   definition's lines in contribution order, built once per definition and content
   database. They are made by the sink's own add calls on a sink with the content's
   commerce types, as a city calculation's sink starts. The parts are:

   - yields, power yields, and the commerce and numbers;
   - the lines for each bonus, vicinity bonus and tech the building names, in ordinal
     order, with all-zero keys left out;
   - specialists, kept commerce, and the global, per-class and area lines.

   A city calculation adds them with `AddLines`. The bonus and tech maps visit the
   building's own keys against the city's bonuses and the team's ordinal tech set, so
   the shared keys come in the same order as from the city's side. The counted set is
   resolved only when a candidate keeps commerce after obsolescence, since it is a
   subset of the candidates.

5. **The player's reaching buildings, kept** (`c221630c`): every recompute walked all
   the cities of the game to find the owner's and resolved each one's running set to
   find the few buildings with global or area lines. `Reaching` gives them, with the id
   of the city that runs each, in the old order. It is kept as
   `cities:reaching_buildings` under the running sets' own reader, so the player's
   cities share it.

6. **Shared connected plots** (`83e2c771`): where answers are kept, a city's connected
   plots come from the kept flood of its network's first city (`Layout.Leader`). That
   flood reaches the same plots, as Pass 34 relied on for the counts. With
   `VerifyWrites` the member is flooded as well, and a difference throws.

**The reference.** The field-by-field adders are kept as
`BuildingEffects.ContributeReference`. Under `Simulation.VerifyWrites`, every city
calculation also runs it and throws unless the lines, their order and the four typed
vectors match. `--verify-modifier-cache` therefore checks every recompute on a late
save. `BuildingLinesTests` turns it on:

- over a played industrial start, at three turns;
- over the same game with buildings added that reach every kind of line;
- over a probe building with several keys in every map. The shipped buildings name at
  most one tech each, so without it reversing the tech lines passed.

Reversing the tech, bonus or vicinity lines, or dropping the per-class, area or
kept-commerce lines, fails the tests.

#### Results

Base and final alternated (base, final, final, base), two rounds per save, `--turns 30`,
`DOTNET_TC_CallCountingDelayMs=0`, profiler on, last 20 turns averaged, load averages of
1.1 to 2.1:

| Workload                 | Measure                              |                Base |               Final |   Change |
| :----------------------- | :----------------------------------- | ------------------: | ------------------: | -------: |
| s550, turns 562 to 581   | Wall per turn                        |      341.5–346.4 ms |      285.4–288.9 ms | **-16%** |
|                          | Turn systems per turn                |      159.7–162.4 ms |      118.1–119.9 ms |     -26% |
|                          | AI per turn                          |      172.2–174.8 ms |      157.4–160.3 ms |      -8% |
|                          | Allocation per turn                  |     192.6–193.3 MiB |     150.7–151.1 MiB |     -22% |
|                          | `modifiers:collect` per turn         |      112.8–114.8 ms |        70.9–72.6 ms |     -37% |
|                          | Collect calls / reused contributions | 3,677 / 6,319–6,323 | 3,677 / 6,322–6,326 |     same |
| p8-400, turns 412 to 431 | Wall per turn                        |      253.5–261.7 ms |      226.4–228.2 ms | **-12%** |
|                          | Turn systems per turn                |      112.7–115.4 ms |        92.7–93.2 ms |     -18% |
|                          | AI per turn                          |      131.4–136.6 ms |      123.9–124.9 ms |      -7% |
|                          | Allocation per turn                  |     132.1–132.5 MiB |     109.5–110.0 MiB |     -17% |
|                          | `modifiers:collect` per turn         |        77.8–79.9 ms |        54.7–56.9 ms |     -29% |

The call counts and reused contributions are the same: nothing was kept that was not
kept before, and each recompute simply costs less. The turn systems gain more than the
AI, because the turn chain asks the ledgers stale after every broad step (Pass 45).

#### Rejected and Not Built

- **One selection for the running and counted sets.** When no candidate needs power both
  resolve the same set, and one `Selection` could answer both. Sharing its activity memo
  changes the answer for cyclic content: the cycle test's first failure was exactly
  that.
- **Fewer invalidations**: Passes 43 and 45 measured them as real broad writes.
- **The player-scope hurry lines**: about 2.5 ms a turn, left as they are.

#### Verification

All on the final build:

- Every reference hash above matches the base, including `--waves max` on s550 + 8 and
  p8-400 + 8, and `DOTNET_PROCESSOR_COUNT=1` on s550 + 8.
- Each switch in a process of its own, under a 12 GB address-space cap (some overlapped
  the test suites): `--verify-modifier-cache` on s550 + 2, p8-400 + 2, s450 + 4 and s550
  \+ 2 with `--waves max`; `--verify-read-epochs` on s550 + 2 and p8-400 + 2. The saves
  load the Espionage mod, the mixed commerce layout case (Pass 21). Every built city
  ledger was compared with the reference, and the shared connected plots and the
  reaching buildings were recomputed and compared.
- New and extended tests: `BuildingSelectionTests`, `BuildingLinesTests` (two tests),
  and the kept-layout test in `DiplomacyRulesTests`, which also checks every city's
  connected plots against its own flood.
- `mise run test`, `mise run check:sync`, `mise run test:e2e`, `mise run test:verify`
  and `mise run test:worldgen` pass.
- **Resting on inspection**: the built commerce lines take the content's commerce types
  in the content's order. A city calculation's sink starts with them (`Collect`), and a
  building vector's keys are among them, so the sink's layout never changes. A sink
  started without commerce types would order a partial vector's lines by its own keys;
  no city calculation makes one, and `VerifyWrites` would catch it.

#### Still Slow, Ranked

1. **The network layout floods** behind the available resources: about 10 to 15 ms a
   turn probed, stale with the ledgers and flooding once per network per player. This
   phase did not change.
2. **Building set resolution**: the running and counted sets, now about 5 and 3 to 6 ms
   a turn probed, still resolve requirements and grants on every stale recompute.
3. **Moves**, **the economy behind civics, campaign review and expansion** and **the
   lockstep hash**, as Pass 45 ranked them.

______________________________________________________________________

### Pass 47: Cheaper Unit Moves (Boarding Checks, Observer Listing and the Ledger's Self-Check)

- **Date**: 2026-12-03
- **Commits**: `a4d51ad6` (boarding candidates cheapest check first), `98a86560`
  (unchanged units' observers without a lookup), `ddcd4afe` (the ledger's plot check
  skipped after declared writes), `8289cba4` (what every team sees of a plot, once per
  plot), `b34ab441` (sight promotions once per listing), `30110e30` (negotiating teams
  once per contact scan), `291d7d53` (mod versions), then the documentation

Pass 40 left moves as the lever in `ai:military`: resting units and explorers make real
moves, and each pays its command, sight and contacts. Pass 31 had left two items in
sight: memories captured again inside wide windows, and the ledger's check of every
plot. This pass probed a move by phase. The largest phase was in neither list: a step
onto a plot asked every unit standing there whether it would take the mover aboard, and
on water each refusal scanned every unit in the world twice. With that and the sight
ledger's two per-recompute costs cut, a move costs half as much at s550. Every final
state is byte-identical to the base tree.

#### Method, Saves and Hashes

- **Builds**: base is `38efc0b1` (main, Pass 46 documented); final is `291d7d53`. Each
  `Ariel.SyncCheck` Release build was copied aside and run through
  `mise run ai:play -- --bin DIR`.

- **Saves**: `s550` (seed 3, 4 players, turn 551) and `p8-400` (seed 5, 8 players, turn
  401), as in Pass 46, and `s450`, copied to `/var/tmp/ariel/moves` and loaded with
  `--force`. The final tree bumps Military to 1.46.0, World to 1.32.0 and Relations to
  1.7.0.

- **Reference hashes**: every one matches on the final build:

  | Run                                                           | Hash                                    |
  | :------------------------------------------------------------ | :-------------------------------------- |
  | s550 + 30 / p8-400 + 30 (all eight timing runs of each)       | `f73b99181859f337` / `56406d21a3d494a9` |
  | s550 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `d1082481e02b0b5a`                      |
  | p8-400 + 8 (also `--waves max`) / s450 + 8                    | `62e8a9e840c0338b` / `eb87e3047d0640fe` |
  | p8-400 + 2 with `--verify-modifier-cache`                     | `27f7a0db0a2d9d93`                      |
  | Seed 5, 8 players, 150 turns (four runs)                      | `fcacd17546e183f6`                      |
  | Seed 7, 6 players, 150 turns, medieval start                  | `3f9fd3d23e112b75`                      |
  | Seed 5, 4 players, 120 turns, industrial start                | `97ac31795a854b73`                      |

- **Probe**: never committed, kept as `/var/tmp/ariel/moves/probe47.patch` (base tree),
  `probe47b.patch` (later trees) and `Probe47.cs` (the timer). It laps each phase of
  `MovementService.Move` and its steps, `ValidatePath`, the parts of
  `VisibilityService.Recompute` and `SightLedger.Update`, the contact scan's phases,
  every command's validation and application, the AI's path searches by caller and its
  refresh after each command. It also names the window open, and the writer that stamped
  what plot memories read, at each recompute that captured memories again. Laps count
  from turn 562 (s550) or 412 (p8-400) of a 30-turn run with
  `DOTNET_TC_CallCountingDelayMs=0`; figures are per turn over those 20 turns.

- **Load**: averages of 2.2 to 4.4 on 12 cores while timing, as recorded before each
  run.

#### Where the Time Went

A move, probed, per turn (s550: 96 moves and 120 steps a turn; p8-400: 38 moves and 53
steps):

| Phase                                      |   s550 base | s550 final | p8-400 base | p8-400 final |
| :----------------------------------------- | ----------: | ---------: | ----------: | -----------: |
| Whole move command (applied)               |     32.2 ms |    15.0 ms |      9.9 ms |       7.2 ms |
| Boarding: the transport a step boards      | **11.9 ms** |     1.0 ms |      0.1 ms |       0.1 ms |
| Sight and contacts after each step         |     16.8 ms |    10.6 ms |      8.1 ms |       5.8 ms |
| of which the ledger's plot check (`Begin`) |      3.8 ms |     1.0 ms |      2.6 ms |       1.1 ms |
| of which listing observers                 |      8.7 ms |     5.0 ms |      2.6 ms |       1.5 ms |
| of which memories captured again           |      3.5 ms |     3.8 ms |      3.9 ms |       4.1 ms |
| of which the contact scan                  |      5.6 ms |     5.4 ms |      2.7 ms |       2.7 ms |
| Moving the unit and its cargo              |      1.6 ms |     1.7 ms |      0.5 ms |       0.6 ms |
| A step's movement query (unit ledger)      |      1.2 ms |     1.2 ms |      0.7 ms |       0.4 ms |

Sight and contacts also run outside moves (promotions, loads, turn systems), so their
rows count every recompute, 136 and 65 a turn.

- **Boarding.** A land unit that steps onto water with units on it (with Embarkation
  loaded, an embarked unit crossing a fleet) asks each of them, owner's first, whether
  it would carry it. At s550 19% of steps did, past about 23 units each: 10,700
  candidates in 20 turns, of which 10,698 were warships with no room. Each refusal ran
  `LoadError` in order: the mover's cargo (a scan of all 600 units), then the
  transport's capacity against its cargo (a unit ledger and a second scan). The scans
  were 205 of the 229 probed milliseconds.
- **Listing observers.** Pass 31 lists every unit's observer on each recompute. The
  listing cost 65 us at s550: a content lookup by type name, two lookups for the owner's
  team and a dictionary lookup by observer key, per unit. After the cache below, an
  experiment that left out the promotions' sight change cut the listing from 109 to 16
  ms over the run: what remains is `SortedSet.Contains` for each of the 11 sight
  promotions on each promoted unit.
- **The ledger's own check**, about 30 us a recompute at s550 and 40 us at p8-400.
- **Memories captured again**: 252 of 2,717 recomputes at s550 and 272 of 1,293 at
  p8-400, about 290 us each. At p8-400 they followed real broad writes: the worker and
  improvement steps, the rollover, corporations, religion and victory checks, and
  undeclared diplomacy commands (missions, deals, civics). None followed a plain move.
- **The rest of the AI's move**: validating the path is about 1 ms a turn, the AI's
  refresh after a command 0.6 ms. Path searches are planning: 3,604 at s550 in 20 turns,
  1,015 ms summed over threads, of which 533 ms were `MilitaryPlanner.Reinforce` scoring
  every candidate's path to a city in parallel, once per garrison slot.

#### What Was Built

1. **Boarding candidates, cheapest check first** (`a4d51ad6`), Military:
   - `UnitService.FirstBoardable` returns the first candidate, in the order given, whose
     `LoadError` is null. Its `MayLoad` runs the same checks reordered: the two units
     and their definitions, then the transport's capacity (nothing fits when it is not
     positive), and only then the cargo scans, the mover's once per call. Each check
     only reads, so the order cannot change the answer. The capacity is asked, not
     inferred from the definition: a trireme has no room of its own, and a promotion's
     cargo effect gives it some.
   - `MovementService.LoadableTransport` (which the path search reaches through a plot's
     entry) and `UnitService.CarrierAt` use it. `LoadError` keeps its order and its
     messages, which `ValidateLoad` returns to a human player.
2. **Unchanged units' observers without a lookup** (`98a86560`), World. The ledger
   remembers, per index of the unit list, the unit there, its type's kind of sight and
   the observer it was noted under. A unit's type and owner are init-only, so the same
   object at the same index keeps its kind of sight; when its key is the one it was
   noted under, that observer, which the last update saw and so kept, is marked seen
   directly. Other units are noted as before, in the same order. Indices past the list's
   end are forgotten, and starting over forgets everything, so a remembered observer is
   always one the ledger holds. Owners' teams come from an array filled once per update.
3. **The ledger's plot check skipped after declared writes** (`ddcd4afe`), World.
   `Begin` compares every plot's visible teams, reveals and terrain with the ledger's
   record, to catch host edits, restored states and reshaped plots. A `StateWatch` mark
   taken at `Commit` now leaves that check out while nothing it compares can have been
   written:
   - Terrain, relief and features lie in no state domain, so only an undeclared or
     widened window writes them.
   - Inside kernel work only a recompute writes visible teams (the other writers are a
     debug scenario, scenario setup and two client tools, all outside kernel work), and
     it commits what it wrote. Reveals only grow, which cannot leave a plot seen but
     unrevealed.
   - A host edit is outside kernel work, where no mark holds; a speculative wave's
     restore stamps everything.
   - The reader lists its unread domains explicitly (units, sight, reveals, worker
     orders, plot work, the city, economy and research domains, and the kernel's turn
     progress and unit order), so a domain a mod adds counts as read.
   - The plots reference and the team bound are still checked on every call. Under
     `VerifyWrites` the check runs anyway and throws on any difference.
4. **What every team sees of a plot, once per plot** (`8289cba4`), World. `PlotLook`
   holds the plot's city, its owner's era, the technology that reveals its resource and
   its cliff lifts; a full capture of memories reads it once per plot. It did not
   measurably change the capture's cost (table above): the cost is the per-team
   comparison itself.
5. **Sight promotions once per listing** (`b34ab441`), World: the listing takes the
   content's table of sight promotions once, not per promoted unit.
6. **Negotiating teams once per contact scan** (`30110e30`), Relations: `FindUnmet`
   asked whether a team negotiates (every member's faction) once per pair; now once per
   team. The unmet pairs fell from 2.1 to 1.3 ms a turn at s550, probed, and the scan's
   allocation by half.
7. **Mod versions** (`291d7d53`).

#### Results

Base and final alternated (base, final, final, base), two rounds per save, `--turns 30`,
`DOTNET_TC_CallCountingDelayMs=0`, profiler on, last 20 turns averaged, loads 2.2 to
4.4:

| Workload                 | Measure                              |            Base |           Final |       Change |
| :----------------------- | :----------------------------------- | --------------: | --------------: | -----------: |
| s550, turns 562 to 581   | Wall per turn                        |  286.1–291.3 ms |  269.4–272.6 ms |      **-6%** |
|                          | AI per turn                          |  157.4–160.1 ms |  140.6–142.8 ms |         -11% |
|                          | `ai:military` per turn               |    60.5–62.6 ms |    44.3–46.9 ms |     **-26%** |
|                          | `MoveUnitPathCommand` (96 a turn)    |    31.4–31.9 ms |    14.1–14.7 ms |     **-55%** |
|                          | `world:sight_recompute` (136 a turn) |    17.2–17.7 ms |    10.5–10.8 ms |         -39% |
|                          | `relations:discover_contacts`        |      5.6–5.7 ms |      5.2–5.5 ms |          -5% |
|                          | Allocation per turn                  | 150.8–150.9 MiB | 147.3–148.2 MiB |          -2% |
| p8-400, turns 412 to 431 | Wall per turn                        |  225.5–228.9 ms |  226.1–230.5 ms | within noise |
|                          | `ai:military` per turn               |    23.3–24.6 ms |    21.9–22.5 ms |          -8% |
|                          | `MoveUnitPathCommand` (38 a turn)    |      9.1–9.7 ms |      6.9–7.1 ms |         -25% |
|                          | `world:sight_recompute` (65 a turn)  |     9.5–10.1 ms |      7.3–7.7 ms |         -23% |
|                          | `relations:discover_contacts`        |      2.5–2.8 ms |      2.7–2.8 ms | within noise |

Whole 8-player game (seed 5, 150 turns), base, final, final, base, default tiering:

| Measure                                           |          Base |         Final |       Change |
| :------------------------------------------------ | ------------: | ------------: | -----------: |
| `MoveUnitPathCommand` (2,039 calls)               |  465 / 492 ms |  398 / 362 ms |         -20% |
| `world:sight_recompute` (4,165 calls)             |  679 / 722 ms |  572 / 590 ms |         -17% |
| `world:sight_recompute` / contact scan allocation |   17 / 26 MiB |    9 / 13 MiB |  -47% / -50% |
| Profiled time                                     | 14.3 / 15.1 s | 14.4 / 14.1 s | within noise |

The boarding change is most of s550's gain and none of p8-400's: the four-player game's
late navies stack about 23 ships on a plot, where the eight-player game's rarely meet
embarked units. At p8-400 the ledger's check and listing are the gain, about 2.5 ms a
turn, under the noise of its 227 ms turn.

#### Rejected and Not Built

- **Reusing the planner's path in the command**: validating the path costs about 1 ms a
  turn at s550, and the AI already passes the path it searched.
- **One movement query across a move's steps**: about 1.2 ms a turn, and a step writes
  the unit (moves left, position) that the query's ledger and plot facts read.
- **Caching a unit's sight change**: the promotions are a mutable `SortedSet` that rules
  both add to and remove from, so no cheap key says they are unchanged. It is the
  largest part of the remaining listing (about 4 ms a turn at s550).
- **Capturing again only the plots a wide window changed**: the kernel does not say
  which plots a window wrote, and the windows that force a full capture are real broad
  writes.
- **Gating the contact scan's plot pass on the sight ledger's touched plots**: owners
  and sight are compared plot by plot (about 2.6 ms a turn at s550). The scan would have
  to trust a record kept by another module across every caller (turn start, founding,
  moves). Not built.
- **An index of cargo by transport** for `CargoUnits` (moving a unit scans every unit
  for its cargo, 1.7 ms a turn): the transport id is plain unit state that many rules
  write.

#### Verification

All on the final build:

- Every reference hash above matches the base, including `--waves max` on s550 + 8 and
  p8-400 + 8 and `DOTNET_PROCESSOR_COUNT=1` on s550 + 8.
- Each switch in a process of its own under a 10 GiB memory cap
  (`systemd-run --user --scope -p MemoryMax=10G`): `--verify-modifier-cache` on s550 + 2
  (`0be53e80e9eea083`), p8-400 + 2 (`27f7a0db0a2d9d93`), s450 + 4 (`539d3b0ab3da63b6`)
  and s550 + 2 with `--waves max`; `--verify-read-epochs` on s550 + 2 and p8-400 + 2.
  Under these switches every recompute compares kept sight with sight computed from the
  state, runs the skipped plot check and throws on a difference, and compares every
  memory left alone with a fresh capture.
- New tests:
  - `MilitaryRulesTests`: a step boards exactly the first unit whose load command
    validates, past a battleship that carries only aircraft, a trireme without room, a
    full cog and another team's cog, to a trireme whose room comes only from a
    promotion, then the next cog. Short-circuiting on the definition's cargo fails it.
  - `IncrementalSightTests`: a unit removed and put back at its old index on the same
    plot, another unit at that index, dead and moved, each match a fresh recompute
    (keeping entries past the list's end fails it); a peak raised by undeclared kernel
    work between moves is followed (skipping the check unconditionally fails it); sight
    written under a sight declaration throws at the next move.
- `mise run test` (2,079 tests), `mise run test:worldgen`, `mise run check:sync` (seed
  1, 101 turn hashes, `e0dc247fe43b2334`), `mise run test:e2e`, `mise run test:verify`
  and `mise run check:multiplayer` pass. `mise run build:game` builds, and
  `mise run shot -- --stage map --scenario tools/shots/scenarios/unit-banners.json`
  captures the units as before. The client's moves are the same `MoveUnitPathCommand`
  the AI issues (`GameSession`), so they take the same code; the multiplayer check plays
  moves on two peers to the same state.

#### Still Slow, Ranked

At s550 a move now costs about 150 us, and its sight and contacts about 110 us of it.

1. **`MilitaryPlanner.Reinforce`'s path searches**: about 27 ms a turn summed over
   threads at s550, every candidate's path to the city searched again after each
   reinforcement's move. Pass 30 rejected pruning them by a distance bound at 3% of the
   medieval game's military cost; at s550 they are a larger share.
2. **Memories captured again after broad writes**: about 4 ms a turn on either save,
   inherent per-team comparisons. Declaring the diplomacy commands (deals, missions,
   civics) would remove some of the recaptures at p8-400.
3. **The contact scan's plot pass** and **the sight promotions' `Contains`**, each about
   3 to 4 ms a turn at s550.
4. **Moves, the economy behind civics, campaign review and expansion**, and **the
   lockstep hash**, as Pass 45 ranked them.

______________________________________________________________________

### Pass 48: Production Choice's Expansion Check and Bounded Reinforcement Searches

- **Date**: 2026-12-03
- **Commits**: `0b54e139` (a path search bounded by cost), `8595f461` (reinforcements
  searched only as far as they could win), `23845bfa` (the site table before the
  economy), `cd039763` (empire building classes counted once per player), `8fd9ceff`
  (mod versions), then the documentation

Pass 47 left two targets: `ai:cities`, the largest AI planner at p8-400 (about 29 ms a
turn), and the reinforcement path searches of `MilitaryPlanner.Reinforce`, about 27 ms a
turn summed over threads at s550. Probes by phase found that the city planner's largest
serial phase was not valuing buildings but the expansion check it makes before them:
every one worked out the player economy and then flooded the map twice for a site table
that found no site, 262 times out of 262 at s550 and 265 out of 265 at p8-400. Asked in
the other order, with the floods left to the candidates that use them, the check costs a
fifth of what it did. The reinforcement searches were not repeated per garrison slot, as
Pass 47 supposed: 11 of the 12 calls at s550 were a city's first slot. They were floods,
one per candidate soldier, most of which could not win. A search bounded by the cost
that could still win finds the same path. Every final state is byte-identical to the
base tree.

#### Method, Saves and Hashes

- **Builds**: base is `763d6341` (main, Pass 47 documented); final is `8fd9ceff`. Each
  `Ariel.SyncCheck` Release build was copied aside and run through
  `mise run ai:play -- --bin DIR`.

- **Saves**: `s550` (seed 3, 4 players, turn 551), `p8-400` (seed 5, 8 players, turn
  401\) and `s450`, copied to `/var/tmp/ariel/p48` and loaded with `--force`. The final
  tree bumps AI to 1.28.0, Cities to 1.57.0, Military to 1.47.0 and Embarkation to
  1.1.0.

- **Reference hashes**: every one matches on the final build:

  | Run                                                             | Hash                                    |
  | :-------------------------------------------------------------- | :-------------------------------------- |
  | s550 + 30 / p8-400 + 30 (all eight timing runs of each)         | `f73b99181859f337` / `56406d21a3d494a9` |
  | s550 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`)   | `d1082481e02b0b5a`                      |
  | p8-400 + 8 (also `--waves max`, and `DOTNET_PROCESSOR_COUNT=1`) | `62e8a9e840c0338b`                      |
  | s450 + 8                                                        | `eb87e3047d0640fe`                      |
  | Seed 5, 8 players, 150 turns (five runs)                        | `fcacd17546e183f6`                      |
  | Seed 7, 6 players, 150 turns, medieval start (five runs)        | `3f9fd3d23e112b75`                      |
  | Seed 5, 4 players, 120 turns, industrial start                  | `97ac31795a854b73`                      |

- **Probes**: never committed, kept as `/var/tmp/ariel/p48/probe48a.patch` to
  `probe48d.patch` with the timer `Probe48.cs`. They lap each phase of
  `CityPlanner.Plan` (views, the head check, emergency, expansion, the options build,
  rating, wishes, issuing), each check of `ProductionEligibility.Building` on the bare
  path, the class owners' kept query by outcome, `WantsMoreCities`' economy and sites,
  the site table's parts, `AiOptions`, each requirement leaf kind of
  `RequirementService.Passes`, and `Reinforce`: its candidates and searches, each
  candidate's path against the previous slot's, and, in the same call, the candidates
  searched again one by one in full, bounded by the final pick's value, and bounded in
  the order built. Laps count from turn 562 (s550) or 412 (p8-400) of a 30-turn run with
  `DOTNET_TC_CallCountingDelayMs=0`. Laps inside the parallel rating contend on the
  probe's lock, so those were also run with `DOTNET_PROCESSOR_COUNT=1`, or ranked by
  allocation.

- **Load**: averages of 1.9 to 3.0 on 12 cores while timing, as recorded before each
  run.

#### Where the Time Went

`CityPlanner.Plan`, probed, milliseconds and MiB over 20 turns on the planner's own
thread:

| Phase                                                               |          s550 base |     s550 final |        p8-400 base |   p8-400 final |
| :------------------------------------------------------------------ | -----------------: | -------------: | -----------------: | -------------: |
| Whole production choice (`Choose`)                                  |    408 ms, 119 MiB | 312 ms, 77 MiB |    459 ms, 128 MiB | 275 ms, 53 MiB |
| Expansion check (`CanExpand`)                                       | **112 ms, 46 MiB** |   21 ms, 5 MiB | **199 ms, 81 MiB** |   23 ms, 7 MiB |
| Rating every building (parallel, wall)                              |             134 ms |         126 ms |             117 ms |         115 ms |
| The plausible options (`AiOptions`, about 1.5 builds a player-turn) |             100 ms |         105 ms |              97 ms |          95 ms |
| City views (yields and wellbeing, once a turn)                      |              78 ms |          73 ms |              74 ms |          68 ms |
| `NeedsChoice` (head check, garrison, escort)                        |              69 ms |          49 ms |              54 ms |          36 ms |
| Emergency defender                                                  |              21 ms |          23 ms |              10 ms |          10 ms |

- **The expansion check.** `CanExpand` asks `SitePlanner.WantsMoreCities`, which after
  the opening worked out the player economy (`NetGold`, 0.3 ms and 160 KB at s550, 0.45
  ms and 270 KB at p8-400) and only then the distinct sites. In 262 asks at s550 and 265
  at p8-400 the sites answered "none" every time. The site table found no candidate plot
  in 214 of its 232 builds at s550 and all 281 at p8-400, yet each first built its
  geography, the plots too near a city and two map floods for the distances to own and
  rival cities, 55 and 86 ms, for candidates it then did not score. Single processor, 20
  turns:

  | Part                                                    |                     s550 |                    p8-400 |
  | :------------------------------------------------------ | -----------------------: | ------------------------: |
  | The economy (`NetGold`)                                 | 262 calls, 74 ms, 41 MiB | 265 calls, 118 ms, 69 MiB |
  | The site table, asked when the economy allowed          | 191 calls, 57 ms, 10 MiB |  241 calls, 84 ms, 13 MiB |
  | of which the geography (exclusions and distance floods) |                    55 ms |                     86 ms |
  | of which listing candidates                             |                    11 ms |                     13 ms |

- **Rating.** Of 49,872 buildings rated at s550, 46,257 were refused, 12,964 already
  built and 26,676 on a requirement. By allocation the checks were requirements 59 MiB,
  class limits 38 MiB, wonder capacity 16 MiB, upgrades 13 MiB, building rules 12 MiB
  and the existence check 12 MiB. The class limits' kept owner table was filled 333
  times for 126 distinct write stamps (about 100 KB a fill): the rating threads miss it
  together. Among requirement leaves, the empire-wide building class count
  (`building-class` with `param` 1) cost most per ask: 3,068 asks, 43 ms and 32 MiB on
  one processor, about 10 KB each, as each sorted the player's cities and resolved every
  city's buildings.

- **Reinforcements.** At s550, 12 `Reinforce` calls in 20 turns, 11 of them a city's
  first slot, searched 640 candidates' paths: 58 ms of planner wall, 186 ms and 79 MiB
  when the same searches ran one by one. At p8-400, 25 of 30 calls were later slots, and
  all 275 of their candidates' paths were identical to the previous slot's, but all its
  path work is 6 ms over 20 turns. Replayed one by one and bounded by the value of the
  eventual pick, the s550 searches cost 54 ms; replayed one by one in the built order
  (greatest gain, then nearest), each bounded by the best value so far, 56 ms and 28.5
  MiB. The built code differs in its batches: it searches the first four in full, then
  the rest in parallel against that one bound.

#### What Was Built

1. **A path search bounded by cost** (`0b54e139`), Military:
   - `IPathfindingService.FindPathWithin(sim, unit, destination, maxCost)` returns the
     path `FindPath` finds for a move that does not attack when it costs at most
     `maxCost`, else null. `PathfindingService` skips every plot whose estimate (cost
     plus the minimum step times the distance still to go) exceeds the bound.
   - Why it is exact: while every step costs at least the minimum step the estimate
     assumes, the estimates the search takes plots in never fall. Every plot left out
     would have been taken after the goal, and each kept plot's cheapest offer and
     parent, and so the path and its turns, are the same. If the whole search's path
     costs more than the bound, the bounded search finds none.
   - Only an embarked step can cost less than the minimum: an embark rule prices the
     plot. A unit that may embark is searched without the bound unless every rule's
     floor, `IEmbarkRule.LeastEntryCost` (default 1), reaches the minimum step.
     Embarkation charges the whole allowance and declares it. A bounded search that
     meets a step below the minimum throws, as a rule then charged below its declared
     floor; a step behind a pruned plot goes unseen.
   - The other premise, that one step changes the distance to the goal by at most one,
     holds on bounded and wrapped maps alike (`HexGrid.Distance` is the shortest
     distance over the wrap's images), and a test pins it.
2. **Reinforcements searched only as far as they could win** (`8595f461`), AI. A
   candidate's value is its threat gain less its path's cost. `BestReinforcement` orders
   candidates by gain, then distance, then id, and searches the first four in full, in
   parallel, until one has a path. It then searches every other in parallel with
   `AiContext.FindPathWithin`, bounded by its gain less the best value so far. A
   candidate the bound leaves out cannot reach that value. The pick, its tie to the
   lowest id and its path are those of the full comparison. `AiContext.FindPathWithin`
   answers from a path the segment already holds or the unit's learned reach. Bounded
   answers are not kept, since a bounded null says nothing about a dearer path.
3. **The site table before the economy** (`23845bfa`), AI. `WantsMoreCities` checks the
   treasury, then the distinct sites, then the economy's balance. Each part only reads,
   so the answer is the same in any order. The segment's `Geography` splits into
   `Excluded`, which listing candidates needs, and `Distances`, built only when there
   are candidates to score.
4. **Empire building classes counted once per player** (`cd039763`), Cities.
   `CityData.EmpireClassCounts` counts every class among the effective buildings of the
   player's cities. It is memoized in the `CityReadScope`, as each city's buildings are,
   and kept by a `KeptQuery` under the same `BuildingsReader` as `EffectiveBuildings`.
   The class requirement reads it.
5. **Mod versions** (`8fd9ceff`).

#### Results

Profiler on, `DOTNET_TC_CallCountingDelayMs=0`, 30 turns from each save, figures per
turn over the last 20, two rounds of base, final, final, base. Planner rows are the
planner's own thread.

| Save   | Measure                |                      Base |                     Final |                Change |
| :----- | :--------------------- | ------------------------: | ------------------------: | --------------------: |
| s550   | Wall per turn          |            267.9–273.4 ms |            265.0–269.2 ms | -1.5%, ranges overlap |
|        | AI per turn            |            139.8–142.4 ms |            134.1–137.8 ms |                 -3.5% |
|        | `ai:cities`            | 27.3–27.5 ms, 8.3–8.4 MiB | 21.6–22.2 ms, 5.9–6.0 MiB |  **-21%**, -29% alloc |
|        | `ai:military`          |              44.5–45.5 ms |              42.6–45.0 ms |          within noise |
|        | Managed bytes per turn |           147.5–148.1 MiB |           142.5–143.0 MiB |                 -3.4% |
| p8-400 | Wall per turn          |            223.8–232.5 ms |            217.1–220.1 ms |                   -3% |
|        | AI per turn            |            120.3–125.6 ms |            113.2–114.5 ms |                   -6% |
|        | `ai:cities`            | 28.7–30.2 ms, 8.0–8.2 MiB |     20.0–20.5 ms, 4.2 MiB |  **-31%**, -48% alloc |
|        | `ai:military`          |              21.7–22.5 ms |              22.2–22.8 ms |          within noise |
|        | Managed bytes per turn |           108.7–109.0 MiB |           104.9–105.2 MiB |                 -3.5% |

The reinforcement searches are a small part of the planner's wall: at s550 they ran in
parallel in 58 ms of 20 turns, about 3 ms a turn, and `ai:military` moves within noise
with twelve processors. Their work summed over threads falls by about 70% in the probe's
sequential replay (186 to 56 ms, 79 to 28 MiB), which counts where the searches run one
after another: on one processor or when the AI players plan in speculative waves
(`--waves`). On one processor (`DOTNET_PROCESSOR_COUNT=1`, s550 + 30, base, final,
final, base, the header confirming `processors=1`):

| Measure                |                      Base |                     Final | Change |
| :--------------------- | ------------------------: | ------------------------: | -----: |
| `ai:military` per turn |    45.7–46.6 ms, 20.0 MiB |    43.0–44.2 ms, 19.0 MiB |    -5% |
| `ai:cities` per turn   | 25.5–26.2 ms, 9.5–9.6 MiB | 19.9–20.7 ms, 7.0–7.1 MiB |   -22% |
| AI per turn            |            138.7–139.4 ms |            131.3–131.5 ms |  -5.5% |
| Wall per turn          |            265.0–266.8 ms |            260.6–261.4 ms |    -2% |

Whole games, base, final, final, base, per turn over all 150 turns:

| Game                   | Measure       |                   Base |                  Final |       Change |
| :--------------------- | :------------ | ---------------------: | ---------------------: | -----------: |
| Seed 5, 8 players      | `ai:cities`   | 4.59–4.72 ms, 1.24 MiB | 4.11–4.26 ms, 1.12 MiB |         -10% |
|                        | Wall per turn |           55.4–55.8 ms |           54.5–55.3 ms | within noise |
| Seed 7, medieval start | `ai:cities`   | 6.62–6.72 ms, 1.74 MiB | 5.88–6.00 ms, 1.44 MiB |         -11% |
|                        | Wall per turn |           72.5–72.6 ms |           71.8–72.1 ms | within noise |

The early games have sites to find, so there the economy is still asked after them;
`ai:cities` does not rise where both are asked.

#### Rejected and Not Built

- **Reusing a candidate's search across a city's garrison slots**, as Pass 47 proposed:
  at s550 only 1 of 12 calls was a later slot. At p8-400, where 25 of 30 were, every
  repeated path was identical, but all its reinforcement searching is 6 ms over 20
  turns. A move writes units and sight, which a path reads, so the reuse would need a
  declared reader for the search, and an identical answer on two saves is not a proof.
- **Pruning candidates by a distance bound without searching** (Pass 30): the bounded
  search subsumes it. A candidate whose bound is below its estimate at the start
  searches nothing beyond its own plot's neighbours.
- **Filling the class owner table once per write stamp**: its 333 fills for 126 stamps
  come from the rating threads missing together. Coalescing the fills means changing
  `KeptQuery`'s concurrency for every kept query. Not attempted.
- **Keeping the threat and pressure grids across production commands**: `NeedsChoice`
  rebuilds the pressure grid after every production command, about 30 ms over 20 turns
  at s550, though a production command writes only the queue. Keeping it needs a
  declared reader for an AI segment value, a new mechanism in the AI context. Not built.
- **A cheaper options build**: about 0.8 ms per build, built about 1.5 times per
  player-turn. Over 119 builds at s550 the building filter (636 buildings) took 57 ms,
  the units 30 ms and the limited classes 20 ms. Nothing kept across players or turns
  answers it exactly. Not built.
- **Valuing a building before checking it can be built**: valuation costs about 4 us
  against the check's 11 us, and the refusals far outnumber the buildings worth too
  little. Not built.

#### Verification

All on the final build:

- Every reference hash above matches the base, including `--waves max` and
  `DOTNET_PROCESSOR_COUNT=1` on s550 + 8 and p8-400 + 8 (the run's header reading
  `processors=1`).
- `--verify-modifier-cache` and `--verify-read-epochs` together on p8-400 + 2
  (`27f7a0db0a2d9d93`) and s550 + 2 (`0be53e80e9eea083`), each on its reference hash:
  every kept empire class count is computed again and compared.
- `mise run test` (2,082 tests, before the distance test was added),
  `mise run check:sync` (seed 1, 101 turn hashes, `e0dc247fe43b2334`),
  `mise run test:e2e` and `mise run test:verify` pass.
- New tests:
  - `MilitaryRulesTests`: for 16 soldiers of a played industrial game to every city, the
    bounded search at, just over, just under, half and below each path's cost returns
    the whole search's path (steps, cost and turns) or null exactly when the path costs
    more.
  - `EmbarkRuleTests`: water priced at one sub-move, below the minimum step, with the
    default floor: the bounded search equals the whole search (dropping the fallback
    fails it); a rule declaring a floor it breaks throws; a rule pricing water at its
    declared floor is searched with the bound.
  - `MilitaryRulesTests`: one step changes the distance to any goal by at most one, for
    every tile, neighbour and goal of a bounded map and two wrapped maps.
  - `CityRulesTests`: the empire class requirement matches counting the cities afresh
    for every player and leaf of a played industrial game, before and after the first
    player's cities gain the buildings counted.

#### Still Slow, Ranked

At s550 `ai:cities` is now about 22 ms a turn and at p8-400 about 20 ms.

1. **Rating every building**: about 6 ms a turn of planner wall, three to four times
   that summed over threads. The refusals' requirement leaves (resource and vicinity
   leaves allocate about 1.4 KB each), the class owner table's duplicate fills, and the
   per-check scope and closure allocations.
2. **The plausible options**, about 5 ms a turn, and **the city views**, about 3.5 ms a
   turn.
3. **The pressure grid after each production command** (`NeedsChoice`, about 1.5 ms a
   turn).
4. **`ai:military`** stays the largest planner at s550 (about 44 ms a turn); its
   reinforcement searches are no longer a lever. When none of the first four candidates
   has a path, the full searches go four at a time, batch after batch, where the base
   searched all at once; all 12 s550 calls found a pick in the first batch, so this was
   not measured.

______________________________________________________________________

### Pass 49: Content Lookup Closures, Modifier Cache Vectors, and City Rating Pre-Warm

- **Date**: 2026-12-16
- **Commit**: `1a5ede29` (*perf(sim): reduce turn allocations in content lookup,
  modifiers, and city rating*)

#### What Was Built

1. **Zero-allocation `ContentDb.Get<T>()` fast path**
   (`src/Ariel.Core/Content/ContentDb.cs`):
   - Moved the slow registration path into `private Registry<T> Register<T>()` so the C#
     compiler no longer hoists `<>c__DisplayClass11_0<T>` onto the heap on every
     cache-hit lookup (~3 MiB/turn).
2. **Cached sorted culture levels** (`src/Ariel.Rules/Cities/CityData.cs`):
   - Cached sorted `CultureLevelDef[]` per `(ContentDb, gameSpeed)` (skipping filtering
     when no levels have requirements) and fixed `CityData.Level` to compute `Levels`
     once instead of twice.
3. **Pre-summed vectors on `ModifierCache.Entry` and lazy `ModifierSink.Total`**
   (`src/Ariel.Core/Content/ModifierCache.cs`, `Modifiers.cs`, `Commerce.cs`):
   - Added `operator -` to `YieldVector` and `CommerceVector`, stored pre-summed typed
     vectors on `ModifierCache.Entry`, and added `ModifierSink.AddCached` to skip
     per-line key parsing on cache hits.
   - `ModifierSink.Total(string key)` now short-circuits on empty sinks and uses a
     zero-allocation linear scan on the first query before allocating `_totals`;
     `ModifierSink.Copy` pre-sizes `_lines`.
4. **Pre-warmed building-class owners and cleaner eligibility**
   (`src/Ariel.Rules/Cities/ProductionEligibility.cs`, `CityProduction.cs`,
   `CityContracts.cs`, `src/Ariel.Ai/CityPlanner.cs`):
   - Skipped `CityData.ResolveBuilding` on unit substitution checks, replaced LINQ
     `Count` closures in `Limits` with `for` loops, and added
     `ICityProductionService.WarmEligibility` called before `ParallelScoring.Select` in
     `CityPlanner.Scored`.

#### Results

- **`mise run benchmark -- --allocations`** (8-player, turns 100–104): **27 MiB/turn →
  23 MiB/turn (-14.8%)**; all `<>c__DisplayClass11_0<T>` closures and
  `OrderedIterator<CultureLevelDef, int>` dropped out of the top 40 allocating types.
- **50-turn industrial-era `ai:play --profile`** (seed 3, 4 players, hash
  `3eb2432b32149a1e` unchanged):
  - Total allocated: **1,068 MiB → 941 MiB (-11.9%)**
  - `kernel:ai_turns`: **2,898 ms → 2,764 ms (-4.6%)**, **426.4 → 383.2 MiB (-10.1%)**
  - `ai:citizens`: **390 ms → 342 ms (-12.3%)**, `ai:military`: **456 ms → 402 ms
    (-11.8%)**
  - `cities:growth`: **363 ms → 329 ms (-9.4%)**, `cities:assign_work`: **251 ms → 226
    ms (-10.0%)**
  - `cities:borders`: **42 ms → 33 ms (-21.4%)**, `victory:check`: **43 ms → 32 ms
    (-25.6%)**
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 51: Speculative AI Waves (`--waves max`)

- **Date**: 2026-12-16
- **Commits**: `fc7b9d8b` (`Fnv1a64` bookkeeping & `_before` reuse), `7401f678` (`Plot`
  copy constructor & conflict counters), `22af4b4a` (warm `SightLedger` cloning &
  removing `City.Extensions` from `EntityAggregates`)

#### What Was Built

1. **Zero-string speculative wave bookkeeping**
   (`src/Ariel.Core/Game/AiTurnSpeculator.cs`):
   - Switched `WaveBaseline.EntityAggregates`, `WaveBaseline.Digests`,
     `UnitRecord.State`, and `SpeculativePlan.Fingerprint` from
     `CanonicalJson.Serialize` / SHA-256 `Digest` strings to streaming `ulong`
     `CanonicalJson.Fnv1a64` hashes.
   - Reused a single `_before` dictionary on `PlayerTrace` across commands and added
     `kernel:conflict:<reason>` profiler counters.
2. **Direct `Plot` copy constructor** (`src/Ariel.Core/Game/Plot.cs`):
   - Moved collection initialization into `public Plot()` and added
     `private Plot(Plot other)` so `Plot.Clone()` avoids allocating 3 discarded
     `SortedDictionary`s + 2 `TeamMask`s per plot and avoids ~13,000 contended
     `Interlocked.Increment(ref s_areaRevision)` calls per wave.
3. **Warm `SightLedger` cloning on forks** (`src/Ariel.Core/Game/Simulation.cs`,
   `src/Ariel.Rules/World/SightGeometry.cs`, `SightLedger.cs`, `WorldModule.cs`):
   - Added `ISpeculativeForkListener` invoked from `Simulation.ForkSpeculative()` and
     implemented `SightLedger.CloneTo` / `SightLevels.Clone()` so forks keep incremental
     sight.
4. **Removed `City.Extensions` from `EntityAggregates`**
   (`src/Ariel.Core/Game/AiTurnSpeculator.cs`):
   - Profiling showed 43 of 78 conflicts (55%) were from `City.Extensions` on an earlier
     player's own cities; removing it halved total conflicts while keeping `check:sync`
     and `AiSpeculationTests` green.

#### Results

- **50-turn industrial-era `ai:play --waves max --profile`** (seed 3, 4 players, hash
  `3eb2432b32149a1e` unchanged; `mise run check:sync` 61/61 hashes match):
  - Total profiled wall time: **8.8 s → 7.4 s (-15.9%)** (`--waves 1`: 5.8 s)
  - `kernel:ai_turns`: **4,991 ms → 3,576 ms (-28.4%)**
  - `kernel:fork`: **921 ms / 305 MiB → 479 ms / 154 MiB (-48% / -50%)**
  - `world:sight_recompute`: **717 ms / 49.0 MiB → 256 ms / 1.8 MiB (-64% / -96%)**
  - Total allocated: **2,338 MiB → 1,757 MiB (-24.9%)**
  - Speculative conflicts / wasted AI runs: **78 / 163 → 38 / 76 (-51%)**

______________________________________________________________________

### Pass 52: Copy-on-Write `ModifierSink`, `CityReadScope` Reuse, and Indexed Requirement Loops

- **Date**: 2026-12-16
- **Commit**: `49b39046` (*perf(sim): add copy-on-write ModifierSink, reuse
  CityReadScope, and use indexed requirement loops*)

#### What Was Built

1. **Copy-on-write `ModifierSink._lines` and direct `.Total(...)` calls**
   (`src/Ariel.Core/Content/Modifiers.cs`, `CityMaintenance.cs`, `CityGrowth.cs`,
   `RecurringCosts.cs`, `TradeRouteService.cs`, `GreatPeopleService.cs`,
   `WorkerBuildService.cs`, `CorporationService.cs`):
   - `ModifierSink.Copy()` now shares `_lines` copy-on-write via `EnsureMutable()`,
     eliminating `List<LedgerLine>` copies on read-epoch hits.
   - Switched hot-path `.Ledger.Total(...)` callers to `ModifierSink.Total(...)` to
     avoid building full `Ledger` + `SortedDictionary` snapshots.
2. **Indexed requirement loops and `[ThreadStatic]` `CityReadScope` reuse**
   (`src/Ariel.Core/Content/Requirements.cs`,
   `src/Ariel.Rules/Cities/CityReadScope.cs`):
   - Replaced `foreach` over `IReadOnlyList<Requirement>` in `Passes` and `Decide` with
     indexed `for` loops.
   - Reused the `[ThreadStatic]` `CityReadScope` across epoch transitions via
     `Reset(...)` instead of allocating 14 fresh `Dictionary` instances per epoch.

#### Results

- **`mise run benchmark -- --allocations`** (8-player, turns 100–104): **23 MiB/turn →
  21 MiB/turn** (down from 27 MiB/turn baseline, **-22.2% total**). All `CityReadScope`
  `Dictionary<City, ...>` types dropped out of the top 40.
- **50-turn industrial-era `ai:play --profile`** (seed 3, 4 players, hash
  `3eb2432b32149a1e` unchanged):
  - Total allocated: **939 MiB → 885 MiB (-5.8%)** (down from 1,068 MiB baseline,
    **-17.1% total**)
  - `modifiers:collect`: **192.9 → 177.1 MiB (-8.2%)**
  - `cities:growth`: **89.1 → 81.6 MiB (-8.4%)**, `ai:citizens`: **82.0 → 74.6 MiB
    (-9.0%)**, `cities:assign_work`: **53.4 → 49.0 MiB (-8.2%)**
  - Total profiled time: **5.7 s** (down from 7.3 s baseline, **-21.9% total**)
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 53: Lazy `Plot` Collections and 8-Player Speculative Wave Analysis

- **Date**: 2026-12-16
- **Commit**: `9a30c1de` (*perf(core): lazily allocate Plot collections to cut
  GameState.Clone overhead*)

#### What Was Built

1. **Lazy `Plot` `SortedDictionary` fields** (`src/Ariel.Core/Game/Plot.cs`,
   `AiTurnSpeculator.cs`):
   - Backed `BuildProgress`, `Culture`, and `RevealedSnapshots` with nullable fields
     allocated on first access, exposed `Plot.HasBuildProgress`, and skipped allocating
     empty dictionaries in `Plot(Plot other)` and `PlotRecord`.
2. **8-player speculative wave evaluation (measured, state-merge reverted)**:
   - Benchmarked 50 industrial-era turns on 8 players (seed 5, hash `cc027a663d08f674`).
   - Even with lazy `Plot` collections and an experimental state-merge commit (which cut
     `kernel:commit` by 65%, 1,781 → 617 ms, but diverged on cross-team
     `RevealedSnapshots` and was reverted), `kernel:wave_plan` alone took **5,833 ms**
     vs **4,306 ms** for `--waves 1`'s entire `kernel:ai_turns` due to 171 conflicts
     (102 `footprint`, 54 `entity aggregates`, 13 `global state`, 2 `city id`) forcing
     1,066 AI runs for 400 player-turns.

#### Results

- **50-turn 8-player industrial-era `ai:play --waves max --profile`** (seed 5, hash
  `cc027a663d08f674` unchanged):
  - `kernel:fork`: **2,448 ms / 485.5 MiB → 1,861 ms / 339.9 MiB (-24.0% / -30.0%)**
  - `kernel:commit_snapshot`: **642 ms / 307.1 MiB → 498 ms / 206.8 MiB (-22.4% /
    -32.7%)**
  - Total allocated: **5,247 MiB → 4,584 MiB (-12.6% / -663 MiB)**
  - GC pauses: **3.8 s → 2.9 s (-23.7%)**
  - Wall time: **15.3 s → 14.5 s** (`--waves 1`: **9.1 s**, 1,403 MiB, 0.2 s GC)

______________________________________________________________________

### Pass 54: Remaining Requirement Loops, `CityData.Effect` Keys, and Large-Empire Economy

- **Date**: 2026-12-16
- **Commit**: `5bbe2942` (*perf(sim): eliminate remaining Requirement enumerators, cache
  CityData.Effect keys, and parallelize large-empire economy*)

#### What Was Built

1. **Remaining `RequirementService` indexed loops**
   (`src/Ariel.Core/Content/Requirements.cs`):
   - Replaced the remaining `foreach` loops over `IReadOnlyList<Requirement>` in
     `Decide(Any)`, `PassesKind`, and `HasKind` with indexed `for` loops.
2. **Cached `CityData.Effect` keys** (`src/Ariel.Rules/Cities/CityData.cs`):
   - Cached `"cities:" + key` in `EffectKeys` to eliminate hot-path string
     concatenations.
3. **Parallel large-empire economy** (`src/Ariel.Rules/Economy/PlayerEconomy.cs`):
   - Parallelized read-only per-city `CalculateCity` and `commerce.Read` calls when a
     player owns at least 10 cities and is not in a parallel AI wave, preserving
     deterministic summation order.

#### Results

- **50-turn 8-player industrial-era `ai:play --waves 1 --profile`** (seed 5, hash
  `cc027a663d08f674` unchanged):
  - Total allocated: **1,403 MiB → 1,306 MiB (-6.9% / -97 MiB)**
  - `ai:cities`: **699 ms / 69.4 MiB → 600 ms / 36.8 MiB (-14.2% / -47.0%)**
  - `ai:workers`: **536 ms / 57.7 MiB → 467 ms / 47.5 MiB (-12.9% / -17.7%)**
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 55: `HexGrid.Range` Struct Enumerator and `CityPlanner` Desired Garrison Cache

- **Date**: 2026-12-16
- **Commit**: `1ea88f52` (*perf(core,ai): add HexGrid.Range struct enumerator and cache
  CityPlanner desired garrisons*)

#### What Was Built

1. **Zero-allocation `HexGrid.Range` struct enumerator** (`src/Ariel.Core/HexGrid.cs`):
   - Added `public readonly struct RangeTiles : IEnumerable<TileId>` with a value-type
     `Enumerator` (matching `NeighborTiles`) and returned it from
     `HexGrid.Range(TileId, int)`, eliminating `<RangeRows>d__29` iterator state-machine
     allocations on `foreach`.
2. **`CityPlanner` desired garrison cache** (`src/Ariel.Ai/CityPlanner.cs`):
   - Precomputed `_desiredGarrison` per non-puppet city once in `Plan()` before the
     `SetCityProductionCommand` loop resets the AI segment and pressure grid.

#### Results

- **50-turn 8-player industrial-era `ai:play --waves 1 --profile`** (seed 5, hash
  `cc027a663d08f674` unchanged):
  - Total allocated: **1,306 MiB → 1,284 MiB** (down from 1,403 MiB pre-Pass 54, **-8.5%
    / -119 MiB**)
  - `economy:gold`: **275 ms** (with parallel threshold raised to 10 cities)
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 50: Once-a-Turn Map Systems (Improvements and Global Warming)

- **Date**: 2026-12-16
- **Commit**: `c40694f7` (*perf(world): reduce per-tile scan overhead in improvements
  and global warming*)

#### What Was Built

1. **Flat tile bitmask and cheaper upgrade modifier lookup**
   (`src/Ariel.Rules/World/WorkerBuildService.cs`,
   `src/Ariel.Rules/World/FeatureTurnRules.cs`):
   - Replaced the two per-turn `HashSet<TileId>` sets (`worked` and `productiveWorked`)
     in `ImprovementTurnSystem.Run` with a single `byte[]` bitmask (`worked`,
     `productive`, `city center`).
   - Switched `AdvanceUpgrade` from `ModifierSink.Collect(...).Ledger.Total(...)` to
     `.Total(...)`, avoiding full `Ledger` and `SortedDictionary` allocations.
   - In `FeatureTurnRules.Advance`, checked the city-center bitmask flag instead of
     `CityAtTile` and skipped `HasUnitsAt` and the growing-feature loop on bare tiles
     with no adjacent features when no feature can grow anywhere.
2. **Lazy candidate array and unsorted city sum in global warming**
   (`src/Mods/GlobalWarming/GlobalWarmingSystem.cs`):
   - Deferred building the non-city candidate tile array and opening
     `ITerrainChangePass` until a warming roll actually succeeds, using a `bool[]` city
     mask instead of per-tile `CityAt` lookups.
   - Removed the unnecessary `.OrderBy(c => c.Owner).ThenBy(c => c.Id)` in
     `WarmingValue` (`Int128` summation is exact and order-independent).
3. **Lockstep state hash (`kernel:state_hash`)**:
   - Confirmed `StateHasher.Hash` is already streaming UTF-8 directly into FNV-1a
     (Passes 8 and 33) and is only called in `tools/Ariel.SyncCheck/HashTrace.cs`
     (sync-check harness) and lockstep multiplayer, not during normal single-player
     turns. Left unchanged.

#### Results

- **50-turn industrial-era `ai:play --profile`** (seed 3, 4 players, hash
  `3eb2432b32149a1e` unchanged):
  - `world:improvements`: **161 ms → 103 ms (-36.0%)**, **4.4 → 3.9 MiB**
  - `global_warming:warming`: **109 ms → 86 ms (-21.1%)**
  - Total 50-turn profiled time (Pass 48 baseline → Pass 50): **7.3 s → 5.8 s
    (-20.5%)**, total allocated **1,068 MiB → 939 MiB (-12.1%)**
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 51: Speculative AI Waves (`--waves max`)

- **Date**: 2026-12-16
- **Commits**: `fc7b9d8b` (`Fnv1a64` bookkeeping & `_before` reuse), `7401f678` (`Plot`
  copy constructor & conflict counters), `22af4b4a` (warm `SightLedger` cloning &
  removing `City.Extensions` from `EntityAggregates`)

#### What Was Built

1. **Zero-string speculative wave bookkeeping**
   (`src/Ariel.Core/Game/AiTurnSpeculator.cs`):
   - Switched `WaveBaseline.EntityAggregates`, `WaveBaseline.Digests`,
     `UnitRecord.State`, and `SpeculativePlan.Fingerprint` from
     `CanonicalJson.Serialize` / SHA-256 `Digest` strings to streaming `ulong`
     `CanonicalJson.Fnv1a64` hashes.
   - Reused a single `_before` dictionary on `PlayerTrace` across commands and added
     `kernel:conflict:<reason>` profiler counters.
2. **Direct `Plot` copy constructor** (`src/Ariel.Core/Game/Plot.cs`):
   - Moved collection initialization into `public Plot()` and added
     `private Plot(Plot other)` so `Plot.Clone()` avoids allocating 3 discarded
     `SortedDictionary`s + 2 `TeamMask`s per plot and avoids ~13,000 contended
     `Interlocked.Increment(ref s_areaRevision)` calls per wave.
3. **Warm `SightLedger` cloning on forks** (`src/Ariel.Core/Game/Simulation.cs`,
   `src/Ariel.Rules/World/SightGeometry.cs`, `SightLedger.cs`, `WorldModule.cs`):
   - Added `ISpeculativeForkListener` invoked from `Simulation.ForkSpeculative()` and
     implemented `SightLedger.CloneTo` / `SightLevels.Clone()` so forks keep incremental
     sight.
4. **Removed `City.Extensions` from `EntityAggregates`**
   (`src/Ariel.Core/Game/AiTurnSpeculator.cs`):
   - Profiling showed 43 of 78 conflicts (55%) were from `City.Extensions` on an earlier
     player's own cities; removing it halved total conflicts while keeping `check:sync`
     and `AiSpeculationTests` green.

#### Results

- **50-turn industrial-era `ai:play --waves max --profile`** (seed 3, 4 players, hash
  `3eb2432b32149a1e` unchanged; `mise run check:sync` 61/61 hashes match):
  - Total profiled wall time: **8.8 s → 7.4 s (-15.9%)** (`--waves 1`: 5.8 s)
  - `kernel:ai_turns`: **4,991 ms → 3,576 ms (-28.4%)**
  - `kernel:fork`: **921 ms / 305 MiB → 479 ms / 154 MiB (-48% / -50%)**
  - `world:sight_recompute`: **717 ms / 49.0 MiB → 256 ms / 1.8 MiB (-64% / -96%)**
  - Total allocated: **2,338 MiB → 1,757 MiB (-24.9%)**
  - Speculative conflicts / wasted AI runs: **78 / 163 → 38 / 76 (-51%)**

______________________________________________________________________

### Pass 52: Copy-on-Write `ModifierSink`, `CityReadScope` Reuse, and Indexed Requirement Loops

- **Date**: 2026-12-16
- **Commit**: `49b39046` (*perf(sim): add copy-on-write ModifierSink, reuse
  CityReadScope, and use indexed requirement loops*)

#### What Was Built

1. **Copy-on-write `ModifierSink._lines` and direct `.Total(...)` calls**
   (`src/Ariel.Core/Content/Modifiers.cs`, `CityMaintenance.cs`, `CityGrowth.cs`,
   `RecurringCosts.cs`, `TradeRouteService.cs`, `GreatPeopleService.cs`,
   `WorkerBuildService.cs`, `CorporationService.cs`):
   - `ModifierSink.Copy()` now shares `_lines` copy-on-write via `EnsureMutable()`,
     eliminating `List<LedgerLine>` copies on read-epoch hits.
   - Switched hot-path `.Ledger.Total(...)` callers to `ModifierSink.Total(...)` to
     avoid building full `Ledger` + `SortedDictionary` snapshots.
2. **Indexed requirement loops and `[ThreadStatic]` `CityReadScope` reuse**
   (`src/Ariel.Core/Content/Requirements.cs`,
   `src/Ariel.Rules/Cities/CityReadScope.cs`):
   - Replaced `foreach` over `IReadOnlyList<Requirement>` in `Passes` and `Decide` with
     indexed `for` loops.
   - Reused the `[ThreadStatic]` `CityReadScope` across epoch transitions via
     `Reset(...)` instead of allocating 14 fresh `Dictionary` instances per epoch.

#### Results

- **`mise run benchmark -- --allocations`** (8-player, turns 100–104): **23 MiB/turn →
  21 MiB/turn** (down from 27 MiB/turn baseline, **-22.2% total**). All `CityReadScope`
  `Dictionary<City, ...>` types dropped out of the top 40.
- **50-turn industrial-era `ai:play --profile`** (seed 3, 4 players, hash
  `3eb2432b32149a1e` unchanged):
  - Total allocated: **939 MiB → 885 MiB (-5.8%)** (down from 1,068 MiB baseline,
    **-17.1% total**)
  - `modifiers:collect`: **192.9 → 177.1 MiB (-8.2%)**
  - `cities:growth`: **89.1 → 81.6 MiB (-8.4%)**, `ai:citizens`: **82.0 → 74.6 MiB
    (-9.0%)**, `cities:assign_work`: **53.4 → 49.0 MiB (-8.2%)**
  - Total profiled time: **5.7 s** (down from 7.3 s baseline, **-21.9% total**)
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 53: Lazy `Plot` Collections and 8-Player Speculative Wave Analysis

- **Date**: 2026-12-16
- **Commit**: `9a30c1de` (*perf(core): lazily allocate Plot collections to cut
  GameState.Clone overhead*)

#### What Was Built

1. **Lazy `Plot` `SortedDictionary` fields** (`src/Ariel.Core/Game/Plot.cs`,
   `AiTurnSpeculator.cs`):
   - Backed `BuildProgress`, `Culture`, and `RevealedSnapshots` with nullable fields
     allocated on first access, exposed `Plot.HasBuildProgress`, and skipped allocating
     empty dictionaries in `Plot(Plot other)` and `PlotRecord`.
2. **8-player speculative wave evaluation (measured, state-merge reverted)**:
   - Benchmarked 50 industrial-era turns on 8 players (seed 5, hash `cc027a663d08f674`).
   - Even with lazy `Plot` collections and an experimental state-merge commit (which cut
     `kernel:commit` by 65%, 1,781 → 617 ms, but diverged on cross-team
     `RevealedSnapshots` and was reverted), `kernel:wave_plan` alone took **5,833 ms**
     vs **4,306 ms** for `--waves 1`'s entire `kernel:ai_turns` due to 171 conflicts
     (102 `footprint`, 54 `entity aggregates`, 13 `global state`, 2 `city id`) forcing
     1,066 AI runs for 400 player-turns.

#### Results

- **50-turn 8-player industrial-era `ai:play --waves max --profile`** (seed 5, hash
  `cc027a663d08f674` unchanged):
  - `kernel:fork`: **2,448 ms / 485.5 MiB → 1,861 ms / 339.9 MiB (-24.0% / -30.0%)**
  - `kernel:commit_snapshot`: **642 ms / 307.1 MiB → 498 ms / 206.8 MiB (-22.4% /
    -32.7%)**
  - Total allocated: **5,247 MiB → 4,584 MiB (-12.6% / -663 MiB)**
  - GC pauses: **3.8 s → 2.9 s (-23.7%)**
  - Wall time: **15.3 s → 14.5 s** (`--waves 1`: **9.1 s**, 1,403 MiB, 0.2 s GC)

______________________________________________________________________

### Pass 54: Remaining Requirement Loops, `CityData.Effect` Keys, and Large-Empire Economy

- **Date**: 2026-12-16
- **Commit**: `5bbe2942` (*perf(sim): eliminate remaining Requirement enumerators, cache
  CityData.Effect keys, and parallelize large-empire economy*)

#### What Was Built

1. **Remaining `RequirementService` indexed loops**
   (`src/Ariel.Core/Content/Requirements.cs`):
   - Replaced the remaining `foreach` loops over `IReadOnlyList<Requirement>` in
     `Decide(Any)`, `PassesKind`, and `HasKind` with indexed `for` loops.
2. **Cached `CityData.Effect` keys** (`src/Ariel.Rules/Cities/CityData.cs`):
   - Cached `"cities:" + key` in `EffectKeys` to eliminate hot-path string
     concatenations.
3. **Parallel large-empire economy** (`src/Ariel.Rules/Economy/PlayerEconomy.cs`):
   - Parallelized read-only per-city `CalculateCity` and `commerce.Read` calls when a
     player owns at least 10 cities and is not in a parallel AI wave, preserving
     deterministic summation order.

#### Results

- **50-turn 8-player industrial-era `ai:play --waves 1 --profile`** (seed 5, hash
  `cc027a663d08f674` unchanged):
  - Total allocated: **1,403 MiB → 1,306 MiB (-6.9% / -97 MiB)**
  - `ai:cities`: **699 ms / 69.4 MiB → 600 ms / 36.8 MiB (-14.2% / -47.0%)**
  - `ai:workers`: **536 ms / 57.7 MiB → 467 ms / 47.5 MiB (-12.9% / -17.7%)**
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Pass 55: `HexGrid.Range` Struct Enumerator and `CityPlanner` Desired Garrison Cache

- **Date**: 2026-12-16
- **Commit**: `1ea88f52` (*perf(core,ai): add HexGrid.Range struct enumerator and cache
  CityPlanner desired garrisons*)

#### What Was Built

1. **Zero-allocation `HexGrid.Range` struct enumerator** (`src/Ariel.Core/HexGrid.cs`):
   - Added `public readonly struct RangeTiles : IEnumerable<TileId>` with a value-type
     `Enumerator` (matching `NeighborTiles`) and returned it from
     `HexGrid.Range(TileId, int)`, eliminating `<RangeRows>d__29` iterator state-machine
     allocations on `foreach`.
2. **`CityPlanner` desired garrison cache** (`src/Ariel.Ai/CityPlanner.cs`):
   - Precomputed `_desiredGarrison` per non-puppet city once in `Plan()` before the
     `SetCityProductionCommand` loop resets the AI segment and pressure grid.

#### Results

- **50-turn 8-player industrial-era `ai:play --waves 1 --profile`** (seed 5, hash
  `cc027a663d08f674` unchanged):
  - Total allocated: **1,306 MiB → 1,284 MiB** (down from 1,403 MiB pre-Pass 54, **-8.5%
    / -119 MiB**)
  - `economy:gold`: **275 ms** (with parallel threshold raised to 10 cities)
- `mise run test` (2,428 tests) passed.

______________________________________________________________________

### Passes 31 to 48 Together

- **Date**: 2026-12-03
- **Builds**: base `7a7a80f2` (main before Pass 31), the same copied build as "Passes 31
  to 44 Together"; final `f8ba024b` (through Pass 48). Run through
  `mise run ai:play -- --bin DIR`, base, final, final, base, at load averages of 2.2 to
  5.2.

| Workload                             | Measure               |              Base |             Final |   Change |
| :----------------------------------- | :-------------------- | ----------------: | ----------------: | -------: |
| s550 + 30, last 20 turns, JIT pinned | Wall per turn         |      618 / 621 ms |      266 / 269 ms | **-57%** |
|                                      | Turn systems per turn |      236 / 238 ms |      121 / 122 ms |     -49% |
|                                      | AI per turn           |      364 / 369 ms |      135 / 137 ms |     -63% |
|                                      | Allocation per turn   |           571 MiB |           143 MiB |     -75% |
| new8, 150 turns, default tiering     | Profiled time         |     20.4 / 20.8 s |     14.2 / 14.3 s | **-31%** |
|                                      | Managed allocation    | 7,120 / 7,161 MiB | 3,131 / 3,133 MiB |     -56% |
|                                      | Collector pauses      |             0.9 s |             0.5 s |     -44% |

Every run ended on the reference hash: s550 + 30 `f73b99181859f337`, new8
`fcacd17546e183f6`. Passes 45 to 48 moved the late game (345 to 267 ms a turn) and left
the 150-turn game where Pass 44 had it: its turns are small, and the JIT and the first
turns' setup are a larger share of it.

______________________________________________________________________

## Comprehensive Performance Summary

The following table aggregates all recorded performance measurements across optimization
passes:

| Optimization Pass & Focus Area                                                          | Primary Commit          | Workload / Operation                                                                                               | Metric                                                                          |                                 Before |                                       After |                               Improvement |
| :-------------------------------------------------------------------------------------- | :---------------------- | :----------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------ | -------------------------------------: | ------------------------------------------: | ----------------------------------------: |
| **Pass 1: Renderer Invalidation**                                                       | `821d3a1`               | Non-world UI actions (20 actions, tiny map)                                                                        | Terrain rebuild time                                                            |                                8.00 ms |                                     0.00 ms |                    **-100% (eliminated)** |
| **Pass 1: Startup Content Hashing**                                                     | `821d3a1`               | Catalog freeze (20-rebuild median)                                                                                 | Wall time                                                                       |                              365.31 ms |                                   266.43 ms |                                **-27.1%** |
|                                                                                         |                         | Catalog total freeze                                                                                               | Wall time                                                                       |                              397.75 ms |                                   284.36 ms |                                **-28.5%** |
|                                                                                         |                         | Catalog build allocation                                                                                           | Managed bytes                                                                   |                             315.61 MiB |                                  257.35 MiB |                    **-18.5% (-58.3 MiB)** |
|                                                                                         |                         | First catalog load                                                                                                 | Wall time                                                                       |                               2,568 ms |                                    2,099 ms |                                **-18.3%** |
| **Pass 1: Terrain Geometry Off-Thread**                                                 | `821d3a1`               | Huge world (672 chunks, seed 1)                                                                                    | Main-thread managed prep                                                        |                              205.81 ms |                                     0.00 ms |                     **-100% (offloaded)** |
|                                                                                         |                         | Huge world terrain total                                                                                           | Wall time                                                                       |                            1,932.71 ms |                                 1,792.75 ms |                                 **-7.2%** |
|                                                                                         |                         | Huge world map refresh                                                                                             | Traced wall time                                                                |                            2,147.20 ms |                                 1,944.26 ms |                                 **-9.5%** |
| **Pass 2: AI Multithreading**                                                           | `d6d73ab`, `0685342`    | Fifty-city turn (turn 2, 50 cities)                                                                                | Turn execution time                                                             |                           83,120.65 ms |                                 2,139.04 ms |              **-97.43% (38.86× speedup)** |
|                                                                                         |                         | 8-player 99-turn preparation                                                                                       | Elapsed time                                                                    |                      >90 min (timeout) |                               231,096.19 ms |                     **Finished (3m 51s)** |
|                                                                                         |                         | Turn-100 8-player AI decisions                                                                                     | `RunAi()` duration                                                              |                           *Unrecorded* |                                 1,802.43 ms |                      *Baseline timed out* |
| **Pass 3: AI Serial Work Reduction**                                                    | `c339ee2`, `3dc5495`    | A\* pathfinding, spatial threat grid, goal reuse                                                                   | Operational work                                                                |                   Linear scans / sorts |                            Cached / indexed |                *Unmeasured runtime gains* |
| **Pass 4: World Generation**                                                            | `7b12754`               | Standard world generation (84×52, 3 seeds)                                                                         | Managed bytes                                                                   |                        11.85–12.69 MiB |                               6.33–6.35 MiB |                      **-46.6% to -50.0%** |
|                                                                                         |                         | Standard world generation (84×52, 3 seeds)                                                                         | Wall time                                                                       |                         61.72–69.97 ms |                              46.60–54.98 ms |                      **-14.9% to -24.5%** |
|                                                                                         |                         | Gigantic world generation (200×120, 3 seeds)                                                                       | Managed bytes                                                                   |                        58.84–60.00 MiB |                             35.15–35.33 MiB |                      **-40.3% to -41.1%** |
|                                                                                         |                         | Gigantic world generation (200×120, 3 seeds)                                                                       | Wall time                                                                       |                       311.04–402.11 ms |                            309.79–377.74 ms | **-0.4% to -9.4%** *(seed 42 Contention)* |
|                                                                                         |                         | Standard session startup (84×52, 3 seeds)                                                                          | Managed bytes                                                                   |                       83.04–100.97 MiB |                             74.10–91.38 MiB |                       **-9.5% to -10.8%** |
|                                                                                         |                         | Gigantic session startup (200×120, 3 seeds)                                                                        | Managed bytes                                                                   |                      279.27–294.62 MiB |                           241.28–255.57 MiB |                      **-13.3% to -13.6%** |
|                                                                                         |                         | Gigantic session startup (200×120, 3 seeds)                                                                        | Wall time                                                                       |                         1,215–1,468 ms |                              1,091–1,340 ms |                       **-7.3% to -12.9%** |
| **Pass 5: Idle CPU Reduction**                                                          | `47b932f`               | Stationary idle (Vulkan Forward+, 1050 Ti)                                                                         | Process CPU (1 core)                                                            |                                  38.8% |                                       18.8% |                     **-51.5% (-20.0 pp)** |
| **Pass 6: Startup Latency**                                                             | `7f865e4`               | Cold launch to setup screen (8 cores)                                                                              | Wall time                                                                       |                                 8.65 s |                                      6.38 s |                                **-26.2%** |
|                                                                                         |                         | Theme painting (overlapped with catalog)                                                                           | Wall time                                                                       |                            2,272.73 ms |                                 2,703.18 ms |            +18.9% *(absorbed by overlap)* |
|                                                                                         |                         | Catalog load                                                                                                       | Wall time                                                                       |                            2,372.03 ms |                                 1,454.04 ms |                                **-38.7%** |
|                                                                                         |                         | Content digest (critical path)                                                                                     | Wall time                                                                       |                            1,156.39 ms |                                        0 ms |           **-100% (prefetched off path)** |
|                                                                                         |                         | Launch to setup screen (Xvfb, warm skin cache)                                                                     | Wall time                                                                       |                                 6.39 s |                                      3.56 s |                                **-44.3%** |
|                                                                                         |                         | Launch to setup screen (Xvfb, empty skin cache, first run)                                                         | Wall time                                                                       |                                 6.39 s |                                      5.18 s |                                **-18.9%** |
| **Pass 7: HUD Invalidation**                                                            | `4b6fd9d`               | Selection click (HUD)                                                                                              | Median time                                                                     |                               16.06 ms |                                     2.40 ms |                                **-85.1%** |
|                                                                                         |                         | Top bar refresh alone                                                                                              | Median time                                                                     |                                6.08 ms |                                     0.42 ms |                                **-93.1%** |
|                                                                                         |                         | Left panel (unit selected, excl. DescribeUnit)                                                                     | Wall time                                                                       |                           3.30–3.94 ms |                                0.08–0.18 ms |                                **-95.4%** |
|                                                                                         |                         | Left panel (no selection, excl. DescribeUnit)                                                                      | Wall time                                                                       |                           1.23–1.69 ms |                                0.11–0.38 ms |                                **-77.5%** |
|                                                                                         |                         | Unchanged selection click (repeat click)                                                                           | UI update lines                                                                 |                                 1 line |                                     0 lines |                    **-100% (eliminated)** |
|                                                                                         |                         | Research dialog reopen (unchanged session)                                                                         | Wall time                                                                       |                               14.00 ms |                                     0.07 ms |                                **-99.5%** |
|                                                                                         |                         | Religion plate scrape pattern delta on click                                                                       | Differing pixels                                                                |                                 594 px |                                        0 px |                        **-100% (stable)** |
| **Pass 8: Lockstep State Hash**                                                         | `a17020e`, `4c63893`    | Standard turn-100 8-player `ComputeHash`                                                                           | Managed bytes per hash                                                          |                               8,923 KB |                                      827 KB |                                **-90.7%** |
|                                                                                         |                         | Standard turn-100 8-player `ComputeHash`                                                                           | Wall time per hash                                                              |                               14.90 ms |                                    13.03 ms |                                **-12.6%** |
|                                                                                         |                         | Gigantic turn-1 8-player `ComputeHash`                                                                             | Managed bytes per hash                                                          |                              31,002 KB |                                    2,327 KB |                                **-92.5%** |
| **Pass 9: AI Threat Grid Reuse**                                                        | `4cb9780`               | Gigantic 8-player turns 21-30                                                                                      | Managed bytes per turn                                                          |                               483.4 MB |                                    481.4 MB |                                 **-0.4%** |
| **Pass 10: Culture Reach Cache**                                                        | `4eb56de`               | Turn-100 culture spread and plot ownership (36 cities)                                                             | Wall time                                                                       |                                1.44 ms |                                     0.37 ms |                                **-74.3%** |
| **Pass 13: Long AI Games**                                                              | `6eb72f2`..`8c23637`    | 100-turn 4-player AI game, ancient start (seed 3)                                                                  | Wall time                                                                       |                                 20.5 s |                                      16.9 s |                                **-17.6%** |
|                                                                                         |                         | 100-turn 4-player AI game, industrial start (seed 3)                                                               | Wall time                                                                       |                                 82.4 s |                                      57.4 s |                                **-30.3%** |
|                                                                                         |                         | 100-turn 4-player AI game, industrial start (seed 3)                                                               | Managed bytes                                                                   |                              145.0 GiB |                                    88.9 GiB |                                **-38.7%** |
|                                                                                         |                         | 100-turn 8-player AI game, standard world (seed 3)                                                                 | Wall time                                                                       |                                 53.2 s |                                      34.0 s |                                **-36.1%** |
|                                                                                         |                         | Eight-player preparation (`mise run benchmark`)                                                                    | Wall time                                                                       |                              50,076 ms |                                   31,712 ms |                                **-36.7%** |
| **Pass 14: The Late Game**                                                              | `6476e52`..`29cea16`    | Six-player AI game, 40 turns from turn 331 (saved game)                                                            | Wall time (profiled)                                                            |                                428.3 s |                                      67.1 s |                                **-84.3%** |
|                                                                                         |                         | Six-player AI game, 20 turns from turn 451 (saved game)                                                            | Wall time (profiled)                                                            |                                956.5 s |                                      82.4 s |                                **-91.4%** |
|                                                                                         |                         | Same, per turn at turns 452-471                                                                                    | Managed bytes per turn                                                          |                             48,883 MiB |                                   4,709 MiB |                                **-90.4%** |
|                                                                                         |                         | Turn-451 save with 101 corporation branches, 4 turns                                                               | Wall time (profiled)                                                            |                                287.9 s |                                      26.2 s |                                **-90.9%** |
|                                                                                         |                         | 450-turn six-player game (estimated from four anchors)                                                             | Wall time                                                                       |                           about 48 min |                               about 7.5 min |                                  **-84%** |
| **Pass 15: Turn Processing**                                                            | `2e12f467`..`312b2397`  | Six-player AI game, per turn at turns 452-455 (saved game)                                                         | Wall time (profiled)                                                            |                               4,148 ms |                              1,541–1,564 ms |                                **-62.7%** |
|                                                                                         |                         | Same, per turn at turns 553-556 (saved game)                                                                       | Wall time (profiled)                                                            |                               7,837 ms |                              1,981–2,066 ms |                                **-74.1%** |
|                                                                                         |                         | Same, per turn at turns 452-471 (saved game)                                                                       | Managed bytes per turn                                                          |                              4,710 MiB |                                   1,049 MiB |                                **-77.7%** |
|                                                                                         |                         | 100-turn six-player AI game, ancient start (seed 3)                                                                | Wall time (profiled)                                                            |                                 22.2 s |                                 13.4–14.5 s |                          **-35% to -40%** |
|                                                                                         |                         | Eight-player preparation (`mise run benchmark`)                                                                    | Wall time                                                                       |                              31,366 ms |                                   13,192 ms |                                **-57.9%** |
| **Pass 16: Repeated Reads**                                                             | `b5bbc0c9`..`5f0f631d`  | Six-player AI game, per turn at turns 454-459 (saved game)                                                         | Wall time (profiled)                                                            |                         1,209–1,239 ms |                              1,012–1,045 ms |                                  **-16%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | Wall time (profiled)                                                            |                         1,736–1,755 ms |                              1,434–1,473 ms |                                  **-17%** |
|                                                                                         |                         | Same, per turn at turns 454-459 (saved game)                                                                       | Managed bytes per turn                                                          |                                985 MiB |                                     805 MiB |                                **-18.3%** |
|                                                                                         |                         | Eight-player preparation (`mise run benchmark`)                                                                    | Wall time                                                                       |                              14,481 ms |                                   12,548 ms |                                **-13.3%** |
| **Pass 17: Kept City Ledgers**                                                          | `19663fc5`..`b2f834ca`  | Six-player AI game, 8 turns from turn 451 (saved game)                                                             | `modifiers:collect` CPU                                                         |                         5,384–5,417 ms |                              3,829–4,321 ms |                           **-20 to -29%** |
|                                                                                         |                         | Same, 8 turns from turn 552 (saved game)                                                                           | `modifiers:collect` CPU                                                         |                         7,677–8,254 ms |                              6,140–6,322 ms |                           **-18 to -26%** |
|                                                                                         |                         | Same, per turn at turns 454-459 (saved game)                                                                       | Managed bytes per turn                                                          |                                805 MiB |                                     767 MiB |                                 **-4.7%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | Wall time (profiled)                                                            |                         1,494–1,514 ms |                              1,462–1,487 ms |                        -2% (within noise) |
| **Pass 18: Turn Chain Declared**                                                        | `bbdb6759`..`e3f3b182`  | Six-player AI game, per turn at turns 555-560 (saved game)                                                         | Wall time (profiled)                                                            |                         1,465–1,575 ms |                              1,386–1,467 ms |                             **-5 to -7%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | `modifiers:collect` CPU                                                         |                             558–613 ms |                                  410–429 ms |                           **-27 to -30%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | Managed bytes per turn                                                          |                              1,204 MiB |                                   1,119 MiB |                                 **-7.1%** |
|                                                                                         |                         | Same, per turn at turns 454-459 (saved game)                                                                       | Managed bytes per turn                                                          |                                795 MiB |                                     727 MiB |                                 **-8.6%** |
| **Pass 19: AI Military Planning**                                                       | `2674fe14`..`3055c377`  | Six-player AI game, per turn at turns 555-560 (saved game)                                                         | `ai:military` time                                                              |                             360–366 ms |                                  188–189 ms |                                  **-48%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | Wall time (profiled)                                                            |                               1,434 ms |                              1,244–1,283 ms |                           **-11 to -13%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | Managed bytes per turn                                                          |                              1,120 MiB |                                     953 MiB |                                **-14.9%** |
|                                                                                         |                         | Same, per turn at turns 454-459 (saved game)                                                                       | `ai:military` time                                                              |                             131–133 ms |                                  102–108 ms |                           **-19 to -22%** |
| **Pass 20: Unit Moves**                                                                 | `f8990d3d`..`cc880c76`  | Six-player AI game, 8 turns from turn 552 (saved game)                                                             | `world:sight_recompute`                                                         |                           991–1,000 ms |                                  589–600 ms |                                  **-40%** |
|                                                                                         |                         | Same, 8 turns from turn 552 (saved game)                                                                           | `MoveUnitPathCommand`                                                           |                             846–862 ms |                                  542–549 ms |                                  **-36%** |
|                                                                                         |                         | Same, per turn at turns 555-560 (saved game)                                                                       | Wall time (profiled)                                                            |                         1,346–1,359 ms |                              1,303–1,316 ms |                                   **-3%** |
|                                                                                         |                         | 150-turn 8-player AI game, standard world (seed 3)                                                                 | `world:sight_recompute`                                                         |                         2,734–2,979 ms |                              2,209–2,296 ms |                                  **-21%** |
| **Pass 22: Late-Game Turns**                                                            | `2f2c6ac8`..`b788e312`  | Four-player AI game, per turn at turns 554-559 (saved game)                                                        | Wall time (profiled)                                                            |                         1,289–1,315 ms |                              1,010–1,096 ms |                           **-15 to -23%** |
|                                                                                         |                         | Same                                                                                                               | `global_warming:warming`                                                        |                             101–102 ms |                                    19–20 ms |                                  **-81%** |
|                                                                                         |                         | Same, per turn at turns 454-459 (saved game)                                                                       | Wall time (profiled)                                                            |                         1,055–1,062 ms |                                  916–926 ms |                                  **-13%** |
| **Pass 23: AI City and Worker Planning**                                                | `892802e5`..`7387485a`  | Four-player AI game, last 4 of 8 turns from turn 551 (saved game)                                                  | Wall time (profiled)                                                            |                         1,081–1,211 ms |                                  827–853 ms |                           **-23 to -30%** |
|                                                                                         |                         | Same                                                                                                               | `ai:cities`                                                                     |                             176–196 ms |                                    70–73 ms |                                  **-61%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per turn                                                          |                              1,034 MiB |                                     630 MiB |                                  **-39%** |
|                                                                                         |                         | Same, one processor, 6 turns from turn 551                                                                         | Wall time (profiled)                                                            |                         5,257–5,457 ms |                              2,805–3,263 ms |                           **-40 to -47%** |
| **Pass 25: Great Person Planner**                                                       | `6c2ef3de`..`a7a47262`  | Four-player AI game, last 6 of 8 turns from turn 551, tier-up pinned                                               | `great_people:planner`                                                          |                               80–82 ms |                                    50–53 ms |                                  **-37%** |
|                                                                                         |                         | Same                                                                                                               | Planner managed bytes per turn                                                  |                               64.9 MiB |                                    40.0 MiB |                                  **-38%** |
|                                                                                         |                         | 120-turn 4-player industrial-start game (seed 5)                                                                   | `great_people:planner` total                                                    |                               1,432 ms |                                      830 ms |                                  **-42%** |
| **Pass 26: Modifier Collection**                                                        | `9854783c`..`74c455b8`  | Four-player AI game, last 6 of 8 turns from turn 551, tier-up pinned                                               | `modifiers:collect` CPU                                                         |                             214–216 ms |                                  172–173 ms |                                  **-20%** |
|                                                                                         |                         | Same                                                                                                               | Wall time (profiled)                                                            |                             623–626 ms |                                  585–589 ms |                                   **-6%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per turn                                                          |                                575 MiB |                                     527 MiB |                                   **-8%** |
| **Pass 27: Honest Write Model**                                                         | `d513901b`..`33dc3298`  | Four-player AI game, last 6 of 8 turns from turn 551, JIT pinned                                                   | `modifiers:collect` CPU                                                         |                             169–176 ms |                                  146–148 ms |                           **-14 to -16%** |
|                                                                                         |                         | Same, from turn 451                                                                                                | `modifiers:collect` CPU                                                         |                             115–119 ms |                                   94–100 ms |                           **-16 to -19%** |
|                                                                                         |                         | Same, from turn 551                                                                                                | Remainder stamps per turn                                                       |                                    170 |                                          43 |                                  **-75%** |
| **Pass 28: Owner Stamps (not built)**                                                   | docs only               | Four-player AI game from turn 551, probed                                                                          | Stale misses only other players caused                                          |                  1,102 of 4,731 a turn |                                           — |                       measured, not built |
| **Pass 29: Unit Order Domain**                                                          | `79d8728b`              | Four-player AI game, last 6 of 8 turns from turn 551, JIT pinned                                                   | `modifiers:collect` CPU                                                         |                             147–148 ms |                                      144 ms |                                 **-2.5%** |
|                                                                                         |                         | Same, probed                                                                                                       | Stale misses with an upgrade as only writer                                     |                             398 a turn |                                    9 a turn |                                  **-98%** |
| **Pass 30: Military Planner**                                                           | `a4f8ad59`..`bba6dbb2`  | Four-player AI game, last 6 of 8 turns from turn 551, JIT pinned                                                   | `ai:military` CPU                                                               |                               86–90 ms |                                    74–75 ms |                                  **-15%** |
|                                                                                         |                         | Same, from turn 451                                                                                                | `ai:military` CPU                                                               |                               35–38 ms |                                       27 ms |                                  **-25%** |
|                                                                                         |                         | Same, from turn 551                                                                                                | Wall time (profiled)                                                            |                             561–577 ms |                                  541–543 ms |                                   **-5%** |
|                                                                                         |                         | 150-turn 8-player game (seed 5)                                                                                    | Managed bytes                                                                   |                               7.00 GiB |                                    6.66 GiB |                                   **-5%** |
| **Pass 31: Incremental Sight**                                                          | `c46ae0d7`..`4adaf7a2`  | 150-turn 8-player game (seed 5)                                                                                    | `world:sight_recompute` share of wall                                           |                             11.1–11.7% |                                    3.4–4.0% |                                  **-68%** |
|                                                                                         |                         | Same                                                                                                               | Sight + contacts allocation                                                     |                                744 MiB |                                      39 MiB |                                  **-95%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes                                                                   |                          6.87–6.91 GiB |                               6.16–6.21 GiB |                                  **-10%** |
|                                                                                         |                         | Same, base and final side by side                                                                                  | Wall time                                                                       |                            27.3–32.2 s |                                 24.7–30.0 s |                            **-7 to -10%** |
|                                                                                         |                         | Four-player AI game, last 6 of 8 turns from turn 451                                                               | `world:sight_recompute`                                                         |                              99–170 ms |                                    20–39 ms |                           **-75 to -80%** |
| **Pass 32: Once-a-Turn Map Systems**                                                    | `2ff36197`..`89eccae4`  | 150-turn 8-player game (seed 5), alternating runs at load 17 to 27                                                 | `world:improvements`                                                            |                770–1,039 ms, 126.9 MiB |                        395–568 ms, 44.0 MiB |               **-26 to -62%, -65% alloc** |
|                                                                                         |                         | Same                                                                                                               | `barbarians:spawns`                                                             |                    385–556 ms, 100 MiB |                        275–343 ms, 59.5 MiB |               **-11 to -51%, -40% alloc** |
|                                                                                         |                         | 150-turn 6-player medieval-start game (seed 7)                                                                     | `world:improvements`                                                            |                        477 ms, 148 MiB |                          348–373 ms, 64 MiB |               **-22 to -27%, -57% alloc** |
| **Pass 33: Lockstep Hash**                                                              | `d017bd07`..`09cc2da9`  | Four-player turn-551 save `ComputeHash` (1.9 MB)                                                                   | Wall time per hash (median)                                                     |                                31.2 ms |                                     14.3 ms |                                  **-54%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per hash                                                          |                               1,045 KB |                                      328 KB |                                  **-69%** |
|                                                                                         |                         | Standard turn-100 8-player `ComputeHash`                                                                           | Wall time per hash (median)                                                     |                                30.2 ms |                                     12.9 ms |                                  **-57%** |
|                                                                                         |                         | Gigantic turn-1 8-player `ComputeHash`                                                                             | Managed bytes per hash                                                          |                               2,323 KB |                                       33 KB |                                  **-99%** |
| **Pass 34: Cheaper Ledger Rebuilds**                                                    | `509a41ce`..`40d4d297`  | Four-player AI game, last 6 of 8 turns from turn 551, JIT pinned, load 4.2 to 4.5                                  | `modifiers:collect` CPU                                                         |                        223 ms, 126 MiB |                        168–173 ms, 90.4 MiB |               **-23 to -25%, -28% alloc** |
|                                                                                         |                         | Same                                                                                                               | Wall time (profiled)                                                            |                             761–787 ms |                                  700–710 ms |                            **-8 to -10%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per turn                                                          |                                508 MiB |                                     379 MiB |                                  **-25%** |
|                                                                                         |                         | Same, from turn 451, load 5 to 6                                                                                   | Managed bytes per turn                                                          |                                342 MiB |                                     265 MiB |                                  **-22%** |
| **Pass 35: Barbarian Behaviour**                                                        | `0dd19d83`..`86c7dd55`  | Four-player AI game, last 6 of 8 turns from turn 451, JIT pinned                                                   | `barbarians:behavior`                                                           |                 22.8–29.3 ms, 10.2 MiB |                        0.9–1.2 ms, 0.41 MiB |                                  **-96%** |
|                                                                                         |                         | Same, from turn 551                                                                                                | `barbarians:behavior`                                                           |                 28.3–66.0 ms, 14.1 MiB |                        1.3–1.4 ms, 0.48 MiB |                           **-95 to -98%** |
|                                                                                         |                         | Same, from turn 451                                                                                                | Managed bytes per turn                                                          |                                330 MiB |                                     320 MiB |                                   **-3%** |
|                                                                                         |                         | 150-turn 6-player medieval-start game (seed 7)                                                                     | `barbarians:behavior` allocation                                                |                              190.5 MiB |                                   104.5 MiB |                                  **-45%** |
| **Pass 36: Civics and Research Planners**                                               | `294ba3af`..`95baf029`  | 150-turn 8-player AI game (seed 5), JIT pinned                                                                     | `ai:research` allocation                                                        |                            271–326 MiB |                                   46–51 MiB |                                  **-83%** |
|                                                                                         |                         | Same                                                                                                               | `ai:civics` allocation                                                          |                                595 MiB |                                     446 MiB |                                  **-25%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per turn                                                          |                          40.8–41.0 MiB |                               37.3–37.4 MiB |                                   **-9%** |
|                                                                                         |                         | Four-player AI game, last 6 of 8 turns from turn 551                                                               | `ai:research` allocation per turn                                               |                            1.6–1.9 MiB |                                 0.2–0.3 MiB |                                  **-85%** |
| **Pass 37: City Work Choice and Growth**                                                | `ecd39bfe`..`a2c39d4d`  | 150-turn 8-player AI game (seed 5), JIT pinned                                                                     | Managed bytes, whole game                                                       |                              5,157 MiB |                                   3,969 MiB |                                  **-23%** |
|                                                                                         |                         | Same                                                                                                               | `ai:citizens` + `cities:growth` + `cities:assign_work` allocation               |                              1,366 MiB |                                     878 MiB |                                  **-36%** |
|                                                                                         |                         | Four-player AI game, last 6 of 8 turns from turn 551                                                               | Managed bytes per turn                                                          |                            327–332 MiB |                                 231–238 MiB |                                  **-29%** |
|                                                                                         |                         | Same, quietest pair (load 12 and 19)                                                                               | Wall time (profiled)                                                            |                                 505 ms |                                      447 ms |                                  **-11%** |
|                                                                                         |                         | Same, from turn 451                                                                                                | Managed bytes per turn                                                          |                            240–242 MiB |                                 166–168 MiB |                                  **-31%** |
| **Pass 38: Unit Calculations**                                                          | `30829fd2`..`4671df03`  | 150-turn 8-player AI game (seed 5), JIT pinned                                                                     | `modifiers:collect` allocation                                                  |                            701–713 MiB |                                 531–532 MiB |                                  **-25%** |
| **Pass 39: Kept Plot Yields**                                                           | `3188c7a7`..`fd367a25`  | Four-player AI game, last 6 of 8 turns from turn 551, JIT pinned                                                   | Managed bytes per turn                                                          |                        236.7–236.8 MiB |                             218.3–218.8 MiB |                                   **-8%** |
|                                                                                         |                         | Same                                                                                                               | `cities:growth` allocation                                                      |                               15.4 MiB |                                    11.3 MiB |                                  **-27%** |
|                                                                                         |                         | Same, probed over 8 turns                                                                                          | `CityCommerce.Read` allocation                                                  |                                255 MiB |                                     190 MiB |                                  **-25%** |
|                                                                                         |                         | Same, from turn 451                                                                                                | Managed bytes per turn                                                          |                            166–168 MiB |                                 152–153 MiB |                                   **-9%** |
|                                                                                         |                         | Same, probed, from turn 551                                                                                        | Whole city yields keepable under an honest declaration                          |                    4–21% of recomputes |                                           — |                       measured, not built |
| **Pass 40: Doomed AI Work**                                                             | `468f8405`..`24fd83ce`  | 150-turn 8-player AI game (seed 5), JIT pinned                                                                     | Commands the rules refuse                                                       |                                  4,378 |                                         900 |                                  **-79%** |
|                                                                                         |                         | Same                                                                                                               | Path searches that flood to no path                                             |                                    228 |                                          78 |                                  **-66%** |
|                                                                                         |                         | Same                                                                                                               | `ai:military` allocation                                                        |                            265–267 MiB |                                     219 MiB |                                  **-18%** |
|                                                                                         |                         | Four-player AI game, 8 turns from turn 551                                                                         | Commands the rules refuse                                                       |                                    774 |                                         445 |                                  **-43%** |
| **Pass 41: Owner Stamps at 8 Players (not built)**                                      | docs only               | Eight-player AI game from turn 401, probed                                                                         | Stale misses only other teams caused, honest attribution                        |                      5 of 4,023 a turn |                                           — |                       measured, not built |
|                                                                                         |                         | Same, crediting remainder windows to the actor (upper bound)                                                       | Same                                                                            |                    712 of 4,023 a turn |                                           — |                       measured, not built |
|                                                                                         |                         | Four-player AI game from turn 551, probed                                                                          | Same, honest attribution                                                        |                      0 of 3,367 a turn |                                           — |                       measured, not built |
| **Pass 42: Bare Eligibility Answers**                                                   | `478fab29`..`fea45d97`  | 150-turn 8-player AI game (seed 5), JIT pinned                                                                     | `ai:cities` allocation                                                          |                            453–455 MiB |                                 204–215 MiB |                                  **-54%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes, whole game                                                       |                        3,654–3,665 MiB |                             3,278–3,286 MiB |                                  **-10%** |
|                                                                                         |                         | Eight-player AI game, last 6 of 8 turns from turn 401                                                              | Managed bytes per turn                                                          |                        163.3–163.4 MiB |                             145.9–146.5 MiB |                                  **-11%** |
|                                                                                         |                         | Same, probed over 8 turns                                                                                          | Trade route profits priced                                                      |                                  1,352 |                                         539 |                                  **-60%** |
|                                                                                         |                         | 120-turn 4-player industrial-start game (seed 5)                                                                   | `ai:cities` / `great_people:planner` / `ai:workers` allocation                  |                    416 / 215 / 208 MiB |                         176 / 160 / 136 MiB |                    **-58% / -25% / -35%** |
| **Pass 43: Own and Global Writers**                                                     | `deadac8f`..`a1e94d54`  | Eight-player AI game from turn 401, probed                                                                         | Stale contribution misses a turn                                                |                                  4,021 |                                       3,425 |                                  **-15%** |
|                                                                                         |                         | Same                                                                                                               | In-window recomputes a turn                                                     |                                  1,822 |                                         809 |                                  **-56%** |
|                                                                                         |                         | Same, profiled, JIT pinned, load 18 to 26                                                                          | Contributions reused a turn                                                     |                            6,957–6,985 |                                 8,587–8,635 |                                  **+23%** |
|                                                                                         |                         | Four-player AI game from turn 551, same                                                                            | Contributions reused a turn                                                     |                            4,329–4,354 |                                 5,906–5,919 |                                  **+36%** |
|                                                                                         |                         | Same, both saves                                                                                                   | `modifiers:collect` share of wall                                               |                                 25–32% |                                      26–31% |                              within noise |
|                                                                                         |                         | Eight-player game from turn 401, probed                                                                            | Per-city stamps after both changes                                              | 91 of 3,425 misses, 0.7% of stale time |                                           — |                       measured, not built |
| **Pass 44: Bare Requirement Answers and Plot Checks**                                   | `0dcccf46`..`9316a314`  | Eight-player AI game, last 6 of 8 turns from turn 401                                                              | Managed bytes per turn                                                          |                        146.2–146.3 MiB |                             133.4–133.7 MiB |                                   **-9%** |
|                                                                                         |                         | Same, probed over 8 turns                                                                                          | Plot yields' improvement part allocation                                        |                               48.0 MiB |                                     3.3 MiB |                                  **-93%** |
|                                                                                         |                         | Same, probed over 8 turns                                                                                          | Worker previews allocation                                                      |                               30.8 MiB |                                     9.7 MiB |                                  **-69%** |
|                                                                                         |                         | 150-turn 8-player AI game (seed 5), JIT pinned                                                                     | Managed bytes, whole game                                                       |                        3,281–3,283 MiB |                             3,059–3,071 MiB |                                   **-7%** |
|                                                                                         |                         | 120-turn 4-player industrial-start game (seed 5)                                                                   | Managed bytes / `ai:workers` allocation                                         |                        3,922 / 135 MiB |                             3,558 / 100 MiB |                            **-9% / -26%** |
| **Pass S1: Automation Launch Plan**                                                     | `3373ec78`              | Tiny map capture, catalog loaded to in-game screen (Xvfb)                                                          | Wall time (median)                                                              |                               1,816 ms |                                    1,641 ms |                                 **-9.6%** |
|                                                                                         |                         | Scenario capture, catalog loaded to in-game screen                                                                 | Wall time (median)                                                              |                               1,766 ms |                                    1,537 ms |                                **-13.0%** |
| **Pass S2: View Assets Off-Thread**                                                     | `be6ac95b`              | Tiny map capture, catalog loaded to in-game screen (Xvfb)                                                          | Wall time (median)                                                              |                               2,453 ms |                                    1,963 ms |                                **-20.0%** |
|                                                                                         |                         | Terrain textures + cloud noise on the main thread (traced)                                                         | Wall time                                                                       |                                 803 ms |                                       56 ms |                                **-93.0%** |
| **Pass S3: Shader Warm-Up**                                                             | `af02dde9`              | Tiny map capture, catalog loaded to in-game screen (Xvfb)                                                          | Wall time (median)                                                              |                               2,229 ms |                                    1,735 ms |                                **-22.2%** |
|                                                                                         |                         | `game view map renderer` (traced, load 10)                                                                         | Wall time                                                                       |                               1,041 ms |                                      261 ms |                                **-74.9%** |
| **Pass S4: Parallel Reference Check**                                                   | `b98cad6a`              | Content reference validation (game launch, traced)                                                                 | Wall time (median)                                                              |                                 267 ms |                                      148 ms |                                **-44.6%** |
|                                                                                         |                         | Catalog load (game launch, traced)                                                                                 | Wall time (median)                                                              |                                 846 ms |                                      715 ms |                                **-15.5%** |
| **Pass S5: Async Setup Picture**                                                        | `e5327b9a`              | Catalog loaded to setup screen built (main thread, traced)                                                         | Wall time (median)                                                              |                                 511 ms |                                      369 ms |                                **-27.8%** |
| **Startup S1 to S5 Together**                                                           | `3373ec78`..`e5327b9a`  | Tiny map capture, launch to first map refresh (Xvfb)                                                               | Wall time (median)                                                              |                               7,226 ms |                                    5,781 ms |                                **-20.0%** |
| **Pass S6: View Assets With the Game**                                                  | `06523254`              | Setup capture, catalog loaded to the screen's first frame                                                          | Wall time (median)                                                              |                                 361 ms |                                      197 ms |                                **-45.4%** |
| **Startup S1 to S6, Cold Setup**                                                        | `3373ec78`..`06523254`  | Cold launch to catalog loaded (theme painting bound)                                                               | Wall time (median)                                                              |                               3,438 ms |                                    3,438 ms |                                      0.0% |
| **Pass S7: Skin Painted in Parallel**                                                   | `5d5fb961`              | Cold launch to catalog loaded (setup)                                                                              | Wall time (median)                                                              |                               2,998 ms |                                    2,416 ms |                                **-19.4%** |
|                                                                                         |                         | `ui theme`, cold (main thread)                                                                                     | Wall time (median)                                                              |                               1,696 ms |                                    1,000 ms |                                **-41.0%** |
| **Pass S8: Dry Chunks Skip Water**                                                      | `e61dfd67`              | `PrepareWater` CPU, tiny world (117 chunks, probe)                                                                 | CPU time (summed)                                                               |                         ~540 to 680 ms |                                      438 ms |                          **-19% to -36%** |
| **S9: Optimized Build (measured)**                                                      | none (proposal)         | Tiny map, first map refresh `terrain` (8 alternating runs)                                                         | Wall time (median)                                                              |                                 999 ms |                                      681 ms |                                **-31.8%** |
|                                                                                         |                         | Tiny map, `game session start`                                                                                     | Wall time (median)                                                              |                                 632 ms |                                      555 ms |                                **-12.2%** |
| **Pass S10: Scatter glTF Parse Off-Thread**                                             | `c3d7cd91`              | Tiny map, first refresh `scatter rebuild` (main thread)                                                            | Wall time (median)                                                              |                                 291 ms |                                      132 ms |                                **-54.6%** |
|                                                                                         |                         | Tiny map, first map refresh `terrain`                                                                              | Wall time (median)                                                              |                                 916 ms |                                      668 ms |                                **-27.1%** |
| **Pass S11: Exit Hang Fixed**                                                           | `2d31c0a4`              | Revealed Standard world capture, cold (`check:exit`)                                                               | Capture to exit                                                                 |                          hung (killed) |                                2.4 to 5.3 s |                       **No longer hangs** |
| **Pass S12: Optimized Client Build**                                                    | `94b34a35`              | Tiny map, first map refresh `terrain` (8 alternating pairs)                                                        | Wall time (median)                                                              |                                 628 ms |                                      546 ms |                                **-13.1%** |
|                                                                                         |                         | Tiny map, launch to first map refresh                                                                              | Wall time (median)                                                              |                               3,378 ms |                                    3,210 ms |                                 **-5.0%** |
| **Pass S13: Crash at Exit Fixed**                                                       | `9ccde5d6`              | Tiny-map exits with a lagging finalizer (probe, 24 runs)                                                           | Crashed runs                                                                    |                                      8 |                                           0 |               **No crash with the probe** |
| **Pass S14: Kept Worked-Tile Layouts**                                                  | on `f06027fb`           | Map refresh, 163 worked tiles, nothing changed                                                                     | Layout planning (median)                                                        |                          128 to 133 ms |                             0.14 to 0.20 ms |                                **-99.8%** |
|                                                                                         |                         | Same, one tile's improvement changed                                                                               | Layout planning (median)                                                        |                          131 to 133 ms |                                      2.2 ms |                                **-98.3%** |
|                                                                                         |                         | Same, nothing changed                                                                                              | Managed bytes                                                                   |                              4,024 KiB |                                 under 1 KiB |                                **-99.9%** |
| **Passes 31 to 44 together**                                                            | `7a7a80f2` → `05ae057a` | Four-player AI game, turns 562 to 581 from a turn-551 save, quiet machine, JIT pinned                              | Wall time per turn                                                              |                             614–616 ms |                                      345 ms |                                  **-44%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per turn                                                          |                                571 MiB |                                     192 MiB |                                  **-66%** |
|                                                                                         |                         | 150-turn 8-player AI game (seed 5), quiet machine                                                                  | Profiled time                                                                   |                            19.5–20.3 s |                                 13.0–14.1 s |                                  **-32%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes                                                                   |                              7,145 MiB |                                   3,169 MiB |                                  **-56%** |
| **Pass 45: Answers Kept Between Kernel Calls (not built)**                              | docs only               | Eight-player AI game from turn 401, probed, quiet machine                                                          | `BuildingEffects` city ledgers cold at the chain start, kept by a host contract |                  35.1 a turn (24.5 ms) |                  0 kept (all stale instead) |                       measured, not built |
|                                                                                         |                         | Same, and the four-player game from turn 551, JIT pinned, 2 rounds                                                 | Wall per turn, last 20 of 30 turns                                              |                   256–262 / 343–345 ms |                        254–259 / 341–344 ms |                              within noise |
| **Pass 46: Cheaper Building Ledger Recomputes**                                         | `61566f1d`..`07dd3cd7`  | Four-player AI game, turns 562 to 581 from a turn-551 save, JIT pinned, 2 rounds                                   | Wall per turn                                                                   |                         341.5–346.4 ms |                              285.4–288.9 ms |                                  **-16%** |
|                                                                                         |                         | Same                                                                                                               | `modifiers:collect` / managed bytes per turn                                    |                   113–115 ms / 193 MiB |                          71–73 ms / 151 MiB |                           **-37% / -22%** |
|                                                                                         |                         | Eight-player AI game, turns 412 to 431 from a turn-401 save, same                                                  | Wall per turn                                                                   |                         253.5–261.7 ms |                              226.4–228.2 ms |                                  **-12%** |
|                                                                                         |                         | Same                                                                                                               | `modifiers:collect` / managed bytes per turn                                    |                     78–80 ms / 132 MiB |                          55–57 ms / 110 MiB |                           **-29% / -17%** |
|                                                                                         |                         | Both saves, probed over 7 turns                                                                                    | `BuildingEffects` city recompute time a turn                                    |                         64.2 / 57.7 ms |                              28.0 / 31.0 ms |                           **-56% / -46%** |
| **Pass 47: Cheaper Unit Moves**                                                         | `a4d51ad6`..`291d7d53`  | Four-player AI game, turns 562 to 581 from a turn-551 save, JIT pinned, 2 rounds                                   | `MoveUnitPathCommand` per turn                                                  |                           31.4–31.9 ms |                                14.1–14.7 ms |                                  **-55%** |
|                                                                                         |                         | Same                                                                                                               | `ai:military` / `world:sight_recompute` per turn                                |               60.5–62.6 / 17.2–17.7 ms |                    44.3–46.9 / 10.5–10.8 ms |                           **-26% / -39%** |
|                                                                                         |                         | Same                                                                                                               | Wall per turn                                                                   |                         286.1–291.3 ms |                              269.4–272.6 ms |                                   **-6%** |
|                                                                                         |                         | Eight-player AI game, turns 412 to 431 from a turn-401 save, same                                                  | `MoveUnitPathCommand` / `world:sight_recompute` per turn                        |                  9.1–9.7 / 9.5–10.1 ms |                        6.9–7.1 / 7.3–7.7 ms |                           **-25% / -23%** |
|                                                                                         |                         | Same                                                                                                               | Wall per turn                                                                   |                         225.5–228.9 ms |                              226.1–230.5 ms |                              within noise |
| **Pass 48: Expansion Check and Bounded Reinforcement Searches**                         | `0b54e139`..`8fd9ceff`  | Four-player AI game, turns 562 to 581 from a turn-551 save, JIT pinned, 2 rounds                                   | `ai:cities` per turn                                                            |                           27.3–27.5 ms |                                21.6–22.2 ms |                                  **-21%** |
|                                                                                         |                         | Same                                                                                                               | Wall per turn                                                                   |                         267.9–273.4 ms |                              265.0–269.2 ms |                                 **-1.5%** |
|                                                                                         |                         | Eight-player AI game, turns 412 to 431 from a turn-401 save, same                                                  | `ai:cities` per turn                                                            |                           28.7–30.2 ms |                                20.0–20.5 ms |                                  **-31%** |
|                                                                                         |                         | Same                                                                                                               | Wall per turn                                                                   |                         223.8–232.5 ms |                              217.1–220.1 ms |                                   **-3%** |
|                                                                                         |                         | Four-player game, `Reinforce` searches replayed one by one by a probe (20 turns)                                   | Path search time / bytes                                                        |                        186 ms / 79 MiB |                            56 ms / 28.5 MiB |                           **-70% / -64%** |
|                                                                                         |                         | Four-player game on one processor, same turns, 2 rounds                                                            | `ai:military` per turn                                                          |                           45.7–46.6 ms |                                43.0–44.2 ms |                                   **-5%** |
| **Passes 31 to 48 together**                                                            | `7a7a80f2` → `f8ba024b` | Four-player AI game, turns 562 to 581 from a turn-551 save, JIT pinned                                             | Wall time per turn                                                              |                             618–621 ms |                                  266–269 ms |                                  **-57%** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes per turn                                                          |                                571 MiB |                                     143 MiB |                                  **-75%** |
|                                                                                         |                         | 150-turn 8-player AI game (seed 5)                                                                                 | Profiled time                                                                   |                            20.4–20.8 s |                                 14.2–14.3 s |                                  **-31%** |
| **Pass 49: Content Lookup Closures, Modifier Cache Vectors, and City Rating Pre-Warm**  | `1a5ede29`              | 8-player allocation benchmark, turns 100–104                                                                       | Managed bytes per turn                                                          |                                 27 MiB |                                      23 MiB |                                **-14.8%** |
|                                                                                         |                         | 50-turn 4-player industrial-start AI game (seed 3)                                                                 | Total managed bytes                                                             |                              1,068 MiB |                                     941 MiB |                                **-11.9%** |
|                                                                                         |                         | Same                                                                                                               | `kernel:ai_turns`                                                               |                               2,898 ms |                                    2,764 ms |                                 **-4.6%** |
| **Pass 50: Once-a-Turn Map Systems (Improvements and Global Warming)**                  | `c40694f7`              | 50-turn 4-player industrial-start AI game (seed 3)                                                                 | `world:improvements`                                                            |                                 161 ms |                                      103 ms |                                **-36.0%** |
|                                                                                         |                         | Same                                                                                                               | `global_warming:warming`                                                        |                                 109 ms |                                       86 ms |                                **-21.1%** |
|                                                                                         |                         | Same (Pass 48 baseline → Pass 50)                                                                                  | Total profiled time                                                             |                                  7.3 s |                                       5.8 s |                                **-20.5%** |
| **Pass 51: Speculative AI Waves (`--waves max`)**                                       | `fc7b9d8b`..`22af4b4a`  | 50-turn 4-player industrial-start AI game (seed 3, `--waves max`)                                                  | `kernel:ai_turns`                                                               |                               4,991 ms |                                    3,576 ms |                                **-28.4%** |
|                                                                                         |                         | Same                                                                                                               | `kernel:fork` / `world:sight_recompute`                                         |                           921 / 717 ms |                                479 / 256 ms |                           **-48% / -64%** |
|                                                                                         |                         | Same                                                                                                               | Total managed bytes / conflicts                                                 |                         2,338 MiB / 78 |                              1,757 MiB / 38 |                         **-24.9% / -51%** |
| **Pass 52: Copy-on-Write `ModifierSink`, `CityReadScope` Reuse, and Requirement Loops** | `49b39046`              | 8-player allocation benchmark, turns 100–104                                                                       | Managed bytes per turn                                                          |                                 23 MiB |                                      21 MiB |             **-8.7% (-22.2% vs Pass 48)** |
|                                                                                         |                         | 50-turn 4-player industrial-start AI game (seed 3)                                                                 | Total managed bytes                                                             |                                939 MiB |                                     885 MiB |             **-5.8% (-17.1% vs Pass 48)** |
|                                                                                         |                         | Same (Pass 48 baseline → Pass 52)                                                                                  | Total profiled time                                                             |                                  7.3 s |                                       5.7 s |                                **-21.9%** |
| **Pass 53: Lazy `Plot` Collections**                                                    | `9a30c1de`              | 50-turn 8-player industrial-start AI game (seed 5, `--waves max`)                                                  | `kernel:fork` / `commit_snapshot`                                               |                         2,448 / 642 ms |                              1,861 / 498 ms |                       **-24.0% / -22.4%** |
|                                                                                         |                         | Same                                                                                                               | Total managed bytes / GC                                                        |                      5,247 MiB / 3.8 s |                           4,584 MiB / 2.9 s |                       **-12.6% / -23.7%** |
| **Pass 54: Requirement Loops, Effect Keys & Large-Empire Economy**                      | `5bbe2942`              | 50-turn 8-player industrial-start AI game (seed 5, `--waves 1`)                                                    | Total managed bytes                                                             |                              1,403 MiB |                                   1,306 MiB |                       **-6.9% (-97 MiB)** |
|                                                                                         |                         | Same                                                                                                               | `ai:cities` / `ai:workers`                                                      |                           699 / 536 ms |                                600 / 467 ms |                       **-14.2% / -12.9%** |
| **Pass 55: `HexGrid.Range` Struct Enumerator & Garrison Cache**                         | `1ea88f52`              | 50-turn 8-player industrial-start AI game (seed 5, `--waves 1`)                                                    | Total managed bytes                                                             |                              1,306 MiB |                                   1,284 MiB |              **-1.7% (-8.5% vs Pass 53)** |
| **Pass 56: Late-Game Diplomacy, Strategic Resources, Contacts & Air Interception**      | —                       | 1200-turn small-world AI save (`s3-t1100.json`, 59 players, 89 cities, 1,361 units), turns 1101–1110 (`--waves 1`) | Wall time (10 turns) / Turn 1110                                                |                      85.0 s / 8,029 ms |                           25.4 s / 1,606 ms |         **-70.1% (3.3×) / -80.0% (5.0×)** |
|                                                                                         |                         | Same                                                                                                               | Managed bytes / GC pause (10 turns)                                             |                    27,609 MiB / 27.9 s |                           3,672 MiB / 0.8 s |                       **-86.7% / -97.1%** |
|                                                                                         |                         | Same                                                                                                               | `ai:diplomacy` / `ai:strategic_resources`                                       |                      60,020 / 6,800 ms |                               1,963 / 76 ms |         **-96.7% (30.6×) / -98.9% (89×)** |
|                                                                                         |                         | Same                                                                                                               | `relations:discover_contacts` / `air_combat:planner`                            |                       1,022 / 1,185 ms | 505 / 1,187 ms (alloc 157→19 / 309→241 MiB) |                 **-50.6% / -22.0% alloc** |
|                                                                                         |                         | Same                                                                                                               | Save size / Stored deals (turn 1110)                                            |                         14 MB / 21,848 |                              6.4 MB / 1,268 |                         **-54% / -94.2%** |
| **Pass 57: `SightLedger` Dirty-Team Bitmasks & Bit-Scans**                              | —                       | Same (`s3-t1100.json`, turns 1101–1110, `--waves 1`)                                                               | `world:sight_recompute` (3,000 calls)                                           |                               2,284 ms |                                    1,926 ms |                                **-15.7%** |
|                                                                                         |                         | Same                                                                                                               | Wall time (10 turns) / Turn 1110                                                |                      25.4 s / 1,606 ms |                           24.5 s / 1,514 ms |                         **-3.5% / -5.7%** |
| **Pass 58: Air Interception, Strike Target Reuse & Promotion Skip**                     | —                       | Same (`s3-t1100.json`, turns 1101–1110, `--waves 1`, pinned JIT)                                                   | `AirMissionCommand` / `air_combat:planner` alloc                                |                      177.8 / 242.0 MiB |                            89.5 / 147.7 MiB |                       **-49.7% / -39.0%** |
|                                                                                         |                         | Same                                                                                                               | `modifiers:collect` calls / alloc                                               |                    186,807 / 1,072 MiB |                           172,379 / 965 MiB |                        **-7.7% / -10.0%** |
|                                                                                         |                         | Same                                                                                                               | Wall time (10 turns) / Turn 1110 (pinned JIT)                                   |                                      — |                           18.3 s / 1,295 ms |                                         — |
| **Pass 59: Per-Player Turn Systems & Owner Loops**                                      | —                       | Same (`s3-t1100.json`, turns 1101–1110, `--waves 1`, pinned JIT)                                                   | Wall time (10 turns) / Turn 1110                                                |                      18.3 s / 1,295 ms |                           17.8 s / 1,262 ms |                         **-2.7% / -2.5%** |
|                                                                                         |                         | Same                                                                                                               | Turn 1110 systems / `research:progress`                                         |                           398 / 595 ms |                                370 / 563 ms |                         **-7.0% / -5.4%** |
| **Pass 60: `diplomacy:proposals` Private State Domain**                                 | —                       | Same (`s3-t1100.json`, turns 1101–1110, `--waves 1`, pinned JIT)                                                   | `ai:citizens` / alloc                                                           |                     925 ms / 146.2 MiB |                           757 ms / 93.9 MiB |                       **-18.2% / -35.8%** |
|                                                                                         |                         | Same                                                                                                               | `modifiers:collect` / total alloc                                               |                      965.5 / 3,514 MiB |                           904.9 / 3,441 MiB |                         **-6.3% / -2.1%** |
|                                                                                         |                         | Same                                                                                                               | Turn 1110 wall / AI                                                             |                         1,262 / 841 ms |                              1,227 / 780 ms |                         **-2.8% / -7.2%** |

## Minimap on a late Gigantic map (2026-12-24)

`mise run benchmark -- --minimap`, 4 logical CPUs, Release. 24,000 tiles with every land
tile owned and roaded, 212 cities and 4,012 units. Median of fifteen; the minimap
collects and paints after every change to the world.

|                                            | explored, little in sight | every tile in sight |
| ------------------------------------------ | ------------------------- | ------------------- |
| Collect                                    | 9.7 ms                    | 9.2 ms              |
| Paint, small (default layers)              | 5.6 ms                    | 6.2 ms              |
| Paint, small, with routes and one resource | 8.7 ms                    | 11.0 ms             |
| Paint, large (default layers)              | 7.8 ms                    | 8.6 ms              |

Markers were first drawn as Godot canvas commands, one or two per marker, repeated for
each wrapped copy. With 4,000 synthetic units and 212 cities that took 170–177 ms per
change in the engine. They are now stamped into the picture from pre-smoothed sprites,
and the engine draws one texture.

## Crop rows that bend with roads (2026-12-25)

`ContourRows`, which lays out a crop on one tile with a road. Averages over 384 road
layouts, Debug build, planner reused. There is no benchmark task for it: the figures
come from a temporary test, and two runs on a shared desktop differed by up to 2.7
times, so read the times as rough.

Reusing the planner's storage, skipping squares a contour does not cross and taking
fewer roots (layouts unchanged, checked cell by cell on vine-sized and ridge-sized
rows):

| Joined rows        | Before   | After  |
| ------------------ | -------- | ------ |
| Time per tile      | 5.3 ms   | 3.5 ms |
| Allocated per tile | 1,196 KB | 5 KB   |

Bent against straight (`RoadsideRows`), which is what these crops used before:

| Crop size | Straight   | Bent        | Bent allocations |
| --------- | ---------- | ----------- | ---------------- |
| Vine      | 0.4–1.2 ms | 3.5–4.4 ms  | 5 KB             |
| Wheat     | 0.4–1.0 ms | 4.2–11.3 ms | 6 KB             |
| Bush      | 0.5–1.7 ms | 3.6–6.4 ms  | 9 KB             |
| Tree      | 0.4–0.5 ms | 2.6–3.0 ms  | 3 KB             |

Still open: the straight planner runs on every call, as the fallback to compare against.
A layout is planned only when something about the tile changes, never per frame.

## Layout cache for roads through improvements: measured, not built (2026-12-26)

Proposal: reuse one layout per (route look, improvement, route directions). That key
does not fix a layout: each pair of tiles bends its route differently and each model is
turned by its own tile. A Release-build probe over 3360 tiles (8 models, road and
railroad, every set of 2 or 3 directions, 6 random bends and turns each):

| Per road tile                                                   | Mean    |
| --------------------------------------------------------------- | ------- |
| Ground raster (`TileGround`), needed to check a cached spot too | 1.33 ms |
| Search (`RoadClearing.Cleared`), all a cache could save         | 0.87 ms |

A spot planned from the key alone (made-up bends) fit the real tile for 50% of moved
parts with one candidate and 67% with three. The saving is therefore under 0.6 ms a
tile, and only on first load or a changed tile, since `WorkedGround` already keeps
layouts. Tiles that took a cached spot would also differ from today's layouts.

## Civic forecasting and simulated-start setup (2026-12-26)

### Existing costs before optimization

- **Civic forecasting in 6-player AI games**: Earlier measurements showed mean turn time
  rising from ~85–180 ms to 130–280 ms, worst turns from 0.2–0.4 s to 0.5–1.5 s, and
  per-turn allocations up 50–65% because each civic review cloned the entire `GameState`
  (all plots, units, teams, cities, extensions) and `SightLedger`.
  - On 6-player Ancient-start Standard (seed 42, 150 turns, Release): `ai:civics` took
    2,397–4,269 ms and 955–971 MiB (28% of all game allocations, ~47% of AI
    allocations); worst turn allocated 76.8–78.1 MiB.
  - On 6-player Industrial simulated-start Standard (seed 7, 60 turns, Release):
    `ai:civics` took 3,867–5,019 ms and 1,610–1,616 MiB (46% of AI time, 63% of AI
    allocations); worst turn took 875.7 ms (cool) / 1,410.5 ms (warm) and allocated
    343.2–343.4 MiB.
- **Simulated-start setup (12 players, Huge map, Future era, seed 42, `--turns 0`)**:
  Earlier measurements showed ~7.8 s against ~3.8 s with the option off. Paired on this
  machine (Release, `--bin`, no build): 11.30 s with simulated start against 4.49 s with
  the option off (+6.81 s; cool run: 6.34 s vs 2.46 s, +3.88 s). Startup trace breakdown
  of `SimulatedStart.Found`: `land` 60%, `welfare` 18%, `founding` 13%, `fit 1` +
  `commerce` + `fit 2` 6%.

### Changes made (state hashes unchanged)

1. **Player-scoped preview fork (`GameState.CloneForPlayer`,
   `Simulation.ForkPlayerPreview`)**: `CivicForecaster` now clones only the target
   player and its cities, sharing plots, units, teams, other players/cities, game-wide
   extensions, turn order, and skipping `SightLedger.CloneTo` and `TurnSystems`
   re-sorting.
2. **Single-pass economy + forecast (`PlayerEconomy.CalculateWithForecast`,
   `CityCommerce.SplitGold`)**: `CivicForecaster.Measure` reads each city's commerce
   inputs, recurring costs, and deal gold once instead of twice, skips ledger dictionary
   allocations when `detail == false`, and computes `FullRate` gold hundredths without
   per-city array allocations.
3. **Skip redundant `CityWork.AssignPlayer` on anarchy preview**: `CivicForecaster`
   skips reassigning citizens when re-evaluating the same cabinet with different
   `AnarchyTurns`.
4. **`CivicPlanner` early-out and `Empire.TotalPop`**: Move `!losing && !Due(first)`
   before scoring every civic in every option (avoiding all civic-valuer calls on
   non-due turns) and cache total population in `Empire`.
5. **City work and simulated-start setup**:
   - `CityWork.Candidates`: precompute tiles worked by other cities instead of scanning
     all cities per tile, and run `SupplyFood` in-place without `GetRange` list
     allocations.
   - `SimulatedStart`: reuse `LandLinks.Region` per connected land component; bound
     `SitePlanner` BFS distances (`ContestedRange + 1` for rivals, `SearchRadius` for
     own cities in a survey) and compute `PlotValue` on demand when surveying;
     pre-filter buildings per player (civ overrides and obsolete tech), memoize
     `CanProduce` per city, and reuse `Read(city)` across skipped candidates in
     `SimulatedStartBuildings`; pre-filter builds per player, cache `WorkArea`, use one
     `CityReadScope` per `Pick`, avoid double `Projected()` / unused `RequiredWork()` /
     per-call `new PlotYieldService`, only invalidate neighbors on `CarriesIrrigation`,
     reuse `Holds(..., out bool angry)`, and only dirty overlapping same-owner cities in
     `SimulatedStartLand`; only re-iterate shrinking players in
     `SimulatedStartSizes.Fit`.

### Before / after results (paired `--bin` Release runs, identical final state hashes)

| Workload                                                                           | Metric                                    | Before                         | After                          | Change                       |
| ---------------------------------------------------------------------------------- | ----------------------------------------- | ------------------------------ | ------------------------------ | ---------------------------- |
| 6p Ancient Standard, 150 turns (seed 42, hash `78044dab19bddd84`)                  | `ai:civics` time / alloc                  | 4,269 ms / 955.4 MiB           | 1,378 ms / 342.2 MiB           | **-67.7% / -64.2%**          |
| Same                                                                               | `kernel:ai_turns` time / alloc            | 15,728 ms / 2,057.8 MiB        | 9,531 ms / 1,414.0 MiB         | **-39.4% / -31.3%**          |
| Same                                                                               | Turn wall mean / alloc mean / alloc max   | 200.6 ms / 21.6 MiB / 76.8 MiB | 138.4 ms / 17.6 MiB / 41.5 MiB | **-31.0% / -18.5% / -46.0%** |
| Same                                                                               | `corporations:civic_valuer` calls         | 40,765                         | 19,867                         | **-51.3%**                   |
| 6p Industrial simulated-start Standard, 60 turns (seed 7, hash `71d8a0f76c451603`) | `ai:civics` alloc                         | 1,610.3 MiB                    | 636.8 MiB                      | **-60.5%**                   |
| Same                                                                               | `kernel:ai_turns` alloc                   | 2,543.6 MiB                    | 1,628.3 MiB                    | **-36.0%**                   |
| Same (cool runs, `base-ind-60` vs `opt3-ind-60`)                                   | Turn wall mean / max                      | 219.1 ms / 875.7 ms            | 182.0 ms / 524.1 ms            | **-16.9% / -40.2%**          |
| Same                                                                               | Turn alloc mean / max                     | 64.7 MiB / 343.2 MiB           | 46.6 MiB / 163.0 MiB           | **-28.0% / -52.5%**          |
| Same                                                                               | `corporations:civic_valuer` calls / alloc | 11,486 / 27.7 MiB              | 4,277 / 7.4 MiB                | **-62.8% / -73.3%**          |
| 12p Huge Future simulated start, `--turns 0` (seed 42, hash `54c5050b2020ea40`)    | Wall time / simulated-start overhead      | 11.30 s (+6.81 s)              | 10.50 s (+6.01 s)              | **-7.1% (-11.7% overhead)**  |
| Same                                                                               | User CPU time                             | 13.64 s                        | 12.45 s                        | **-8.7%**                    |
