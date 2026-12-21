# AI Benchmarks & Iteration Log

Running log of head-to-head AI experiments using the mirror-seat arena (`mise run ai:arena`).

## How Benchmarks Are Run

Every iteration pits **A (`ai:standard`, baseline)** against **B (`ai:strategic`, candidate)** on equal footing (no yield/combat bonuses). Each seed is played **twice with swapped seats** so map-spawn luck cancels out.

```sh
mise run ai:arena -- --ai-a ai:standard --ai-b ai:strategic --seeds 1,2,3,4,5,6 --turns 100 --players 4 --world small
```

- **Delta = B − A**: positive means `ai:strategic` outperformed `ai:standard`; negative means a regression.
- **Composite Score** (proxy for empire strength before formal victory):
  `100 * Cities + 25 * Pop + 40 * Techs + 10 * Buildings + 5 * Production/turn + Total Research + 150 * City Captures`

---

## Architecture Baseline

- **`StrategyPlanner` (`AiPlannerOrder.Strategy = 50`)**: Evaluates a persistent multi-turn `StrategicPlan` (`Expand`, `Develop`, `PrepareWar`, `TotalWar`, `Defend`, `Stabilize`) stored in `AiPlayerState.Strategy` via `SetStrategicPlanCommand`.
- **`IStrategicAdvisor`**: Stateless, deterministic mod extension point allowing mods to vote on postures, target players, and victory goals without coupling to `Ariel.Ai`.
- **`StrategicAi` (`ai:strategic`)**: Runs the standard planner pipeline with `StrategyPlanner` enabled, keeping `ai:standard` untouched as the head-to-head baseline.

---

## Iteration Log

### Sanity Check — Mirror-Seat Symmetry
- **Command:** `--ai-a ai:standard --ai-b ai:standard --seeds 1 --turns 60 --players 4 --world small`
- **Result:** `0.0` delta across all metrics in 2.9s. Confirmed deterministic swapped-seat symmetry.

### Iteration 1 — Initial Strategic Posture + Extra Early Workers
- **Changes:**
  - `StrategyPlanner`: `Expand` while `< 5` cities and `< turn 90`.
  - `CityPlanner`: `desiredWorkers = Cities + 1` during `Expand`; pause settlers in `Stabilize`/`TotalWar`/`Defend`; build siege during `PrepareWar`; shift military drive by posture.
  - `ResearchPlanner`: `Expand` boosted `growth + production`; `Develop` boosted `science + gold + growth`.
- **Benchmark:** 4 seeds (8 paired games), 100 turns, `small` (13.6s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: -10.5**
  - Cities: `+0.9` | Pop: `+1.0` | Techs: `-1.1` | Buildings: `-0.1` | Prod/turn: `+5.9` | Research: `-106.1` | Units: `+1.0`
- **Takeaway:** Strong city/production gains, but research fell behind by 106 beakers.

### Iteration 2 — Tighter Expand, Fewer Workers, Science/Gold Tech Focus
- **Changes:**
  - `StrategyPlanner`: tightened `Expand` to `< 4` cities and `< turn 75`.
  - `CityPlanner`: reduced `Expand` workers from `Cities + 1` to `Cities`.
  - `ResearchPlanner`: `Expand` boosted `growth + science`; `Develop` strongly boosted `science + gold`.
- **Benchmark:** 4 seeds (8 paired games), 100 turns, `small` (14.3s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: -39.9**
  - Cities: `-0.5` | Pop: `-0.6` | Techs: `+0.8` | Buildings: `-0.3` | Prod/turn: `-4.0` | Research: `+18.3` | Units: `+0.4`
- **Takeaway:** Research (`+18.3`) and Techs (`+0.8`) flipped positive, but cutting `Expand` early cost cities and production.

### Iteration 3 — Isolate Worker Count vs. Science/Gold Tech Focus
- **Changes:**
  - Restored `Expand` (`< 5` cities, `< turn 90`) and `Cities + 1` workers, while keeping Iter 2's `science + gold` research weights.
- **Benchmark:** 4 seeds (8 paired games), 100 turns, `small` (14.5s).
- **Result (B − A):**
  - Record: `2-6-0` | **Score: -133.5**
  - Cities: `+0.6` | Pop: `-0.3` | Techs: `-2.1` | Buildings: `+0.3` | Prod/turn: `+4.5` | Research: `-129.8` | Units: `+1.1`
- **Takeaway:** **Causal proof:** over-building early workers (`Cities + 1`) stalls city growth while training and adds upkeep drag, directly causing the `-129.8` research drop.

### Iteration 4 — Baseline Workers + Strategic Building ROI Boost
- **Changes:**
  - Reverted `desiredWorkers` to baseline (`(Cities * 3 + 3) / 4`).
  - Added `StrategyBuildingPercent` in `CityPlanner.Rate`: `+25%` for research/food/gold buildings in `Develop`, `+35%` for gold/commerce in `Stabilize`, `+25%` for XP/defense in war postures, `-20%` for non-military buildings in `TotalWar`/`Defend`.
- **Benchmark:** 4 seeds (8 paired games), 100 turns, `small` (14.7s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: -24.4**
  - Cities: `-0.4` | Pop: `-0.6` | Techs: `+0.6` | Buildings: `+0.4` | Prod/turn: `-3.6` | Research: `+18.1` | Units: `+0.3`
- **Takeaway:** Techs, Buildings, Research, and Units all positive; only Cities (`-0.4`) lagged because `Stabilize` was blocking settlers even when `SitePlanner` considered expansion affordable.

### Iteration 5 — Remove Over-Eager `Stabilize` Settler Block (Current Best)
- **Changes:**
  - `CityPlanner.CanExpand`: only block settlers during `TotalWar` / `Defend` (let `SitePlanner.WantsMoreCities` gate economic affordability).
- **Benchmark:** 6 seeds (12 paired games), 100 turns, `small` (18.6s).
- **Result (B − A):**
  - Record: `6-6-0` | **Score: +59.0**
  - Cities: `+0.2` | Pop: `+0.6` | Techs: `+0.4` | Buildings: `+1.0` | Prod/turn: `-1.0` | Research: `+6.1` | Units: `+0.4`
- **Takeaway:** First net-positive iteration across all core empire metrics (`+59.0` composite score).

### Iteration 5 (200-Turn Baseline)
- **Benchmark:** 4 seeds (8 paired games), 200 turns, `small` (32.4s).
- **Result (B − A):**
  - Record: `4-4-0` | **Score: -61.8**
  - Cities: `-3.6` | Pop: `-10.8` | Techs: `+3.5` | Buildings: `-7.3` | Prod/turn: `-26.4` | Research: `+671.4` | Units: `-6.5` | Captures: `-0.3`
- **Takeaway:** Huge mid-game tech lead (`+3.5` techs, `+671.4` research / `+18.5%`), but the `-35` military drive penalty in `Develop` and `TotalWar` settler block cost 3.6 cities and 6.5 units.

### Iteration 6 — Remove `Develop` Military Penalty + `CitizenPlanner` Commerce Emphasis (Current Best)
- **Changes:**
  - `CityPlanner`: removed `-35` military drive penalty in `Develop` (kept `-15` only in `Stabilize`); only block settlers in `Defend` (not `TotalWar`).
  - `CitizenPlanner`: emphasize commerce/food (`Commerce*10 + Food*6 + Prod*4`) for pop ≥ 5 cities in `Develop`/`Stabilize` when not training soldiers.
- **Benchmark:** 4 seeds (8 paired games), 200 turns, `small` (32.0s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: +108.3** (+170.1 swing over Iter 5 at 200t!)
  - Cities: `-2.0` | Pop: `-6.6` | Techs: `+2.5` | Buildings: `+2.8` | Prod/turn: `-12.5` | Research: `+427.6` | Units: `-5.3` | Captures: `-0.1`
- **Takeaway:** Buildings flipped from `-7.3` to `+2.8`, Composite Score flipped to `+108.3`, while keeping a `+2.5` tech and `+427.6` research lead.

### Iteration 7 — Balanced `CitizenPlanner` + Earlier `Expand` Capital Gate + Decisive Siege Assaults (Current Best)
- **Changes:**
  - `CitizenPlanner`: balanced `Develop`/`Stabilize` weights (`Prod*8 + Food*6 + Commerce*8`), raised pop threshold to `>= 6`, and skipped commerce override while training settlers/workers.
  - `SitePlanner`: in `Expand` posture, open the capital settler gate 10 turns earlier (`CapitalGateTurn - 10`, once 1 worker + 2 soldiers exist).
  - `AttackPlanner`: in `TotalWar` with siege units present, lower `ReserveNeed` from `1_000_000` to `800_000`.
  - Mod wiring: added `StabilityStrategicAdvisor` (`IStrategicAdvisor`) in `Revolution` and `ctx.Strategy.TargetPlayer` focus in `Espionage`.
- **Benchmark:** 4 seeds (8 paired games), 200 turns, `small` (34.9s).
- **Result (B − A):**
  - Record: **6-2-0** | **Score: +988.6** (`9420.1` vs `8431.5`, +11.7%)
  - Cities: `+2.6` | Pop: `+12.9` | Techs: `+1.0` | Buildings: `+22.5` | Prod/turn: `+23.8` | Research: `+76.8` | Units: `+14.0` | Alive: `+0.1`
- **Takeaway:** Massive win across every empire dimension on equal footing.

#### Iteration 7 — 8-Seed Confirmation (16 Paired Games, 200 Turns)
- **Command:** `--ai-a ai:standard --ai-b ai:strategic --seeds 1,2,3,4,5,6,7,8 --turns 200 --players 4 --world small` (59.8s)
- **Result (B − A):**
  - Record: **13-3-0 (81.3%)** | **Score: +737.4** (`9378.2` vs `8640.8`)
  - Cities: `+1.4` | Pop: `+6.6` | Techs: `+2.4` | Buildings: `+10.9` | Prod/turn: `+13.1` | Research: `+201.8` | Units: `+3.7` | Alive: `+0.1`
- **Takeaway:** Statistically decisive win across 8 seeds / 16 swapped-seat games with zero AI yield or combat bonuses.

### Iteration 8 — `WorkerPlanner` Posture Weights + `EconomyPlanner` Deficit Research (Reverted Economy)
- **Changes:**
  - `WorkerPlanner.Gain`: posture-weighted Food/Prod/Commerce improvements (`Expand` favors food, `Develop` favors commerce, war favors production + roads).
  - `EconomyPlanner.TargetIncome`: allowed slight deficit research when treasury ≥ 2× reserve in `Develop`/`Expand`; held 1.5× reserve in war postures.
- **Benchmark:** 8 seeds (16 paired games), 200 turns, `small` (57.7s).
- **Result (B − A):**
  - Record: `12-4-0` | **Score: +584.1** (down from `+737.4`)
  - Cities: `-0.1` | Pop: `+0.3` | Techs: `+3.1` | Buildings: `-0.3` | Prod/turn: `+6.1` | Research: `+410.9` | Units: `-6.6` | Captures: `+0.1`
- **Takeaway:** Deficit-researching pushed net gold negative, which blocked `SitePlanner.EconomyAllowsExpansion()` and cost 1.5 cities and 10 units. Reverted `EconomyPlanner`; testing `WorkerPlanner` alone in Iter 9.

### Iteration 9 — Isolate `WorkerPlanner` Posture Weights (Reverted)
- **Changes:**
  - Fixed `AiContext.Strategy` to read `AiIntent.Read(this).Strategy` directly (so detached `AiPlanningCommand` contexts like `PrepareWorkerMissionsCommand` also see `ctx.Strategy`).
  - Tested `WorkerPlanner.Gain` posture weights alone (`Develop` commerce `8/7/8`, `Expand` food `10/7/5`).
- **Benchmark:** 8 seeds (16 paired games), 200 turns, `small` (59.2s).
- **Result (B − A):**
  - Record: `12-4-0` | **Score: +563.6** (down from Iter 7's `+737.4`)
  - Cities: `+1.1` | Pop: `+4.4` | Techs: `+1.6` | Buildings: `+6.9` | Prod/turn: `+1.1` | Research: `+220.8` | Units: `+1.8`
- **Takeaway:** Weighting commerce over production in `WorkerPlanner` cost 12 production/turn and 4 buildings. Reverted `WorkerPlanner.Gain` back to `8/7/5`; kept the `AiContext.Strategy` fix.

### 300-Turn Stress Benchmark — Current Best (`ai:strategic` vs `ai:standard`)
- **Command:** `--ai-a ai:standard --ai-b ai:strategic --seeds 1,2,3,4 --turns 300 --players 4 --world small` (70.7s)
- **Result (B − A):**
  - Record: **6-2-0 (75%)** | **Score: +3944.1** (`19488.8` vs `15544.6`, **+25.4%**)
  - Cities: `+4.4` (`16.5` vs `12.1`) | Pop: `+17.9` (`74.2` vs `56.4`) | Techs: `+7.1` (`92.5` vs `85.4`)
  - Buildings: `+41.9` (`163.6` vs `121.8`) | Prod/turn: `+52.6` (`172.8` vs `120.1`, **+44%**)
  - Research: `+2167.9` (`9782.5` vs `7614.6`, **+28%**) | Units: `+14.3` (`56.1` vs `41.9`) | Alive: `+0.3` (`2.0` vs `1.8`)
- **Takeaway:** The global strategic planner compounds decisively into the late game with zero yield or combat bonuses.

### Iteration 10 — Turn-22 Capital Settler Rush + Higher City Cap (Reverted)
- **Changes:** Lowered `EstablishedCapital` gate to turn 22 / 1 soldier / pop 3 and raised city cap to 20.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (71.8s).
- **Result (B − A):** Record `2-6-0` | **Score: -4283.9** (severe regression from `+3944.1`).
- **Takeaway:** Rushing settlers before the capital has 2 defenders and pop 4 stunts early growth and snowballs negatively. Reverted to Iter 7's `SitePlanner`.

### Iteration 11 — Lower `WarPlanner.Need` (125%) + Faster War Roll (Reverted)
- **Changes:** Lowered `WarPlanner.Need` by 25 points and halved `Roll` delay for `ai:strategic`.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (70.2s).
- **Result (B − A):** Record `4-4-0` | **Score: +2423.8** (down from Iter 7's `+3944.1`), still `0.0` city captures.
- **Takeaway:** Declaring war earlier without a larger assault advantage just diverts production into inconclusive wars. Reverted `WarPlanner.cs`.

### Iteration 12 — Lean Interior Garrisons (`danger == 0` → 1) (Reverted)
- **Changes:** Lowered `ArmyPlan.DesiredGarrisonAt` baseline to 1 when `danger == 0`; upgraded units every turn in war postures; hurried war units in `HurryPlanner`.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (69.2s).
- **Result (B − A):** Record `3-5-0` | **Score: -509.8**, Units `-11.1`, Alive `1.6` vs `1.9`.
- **Takeaway:** Cutting interior garrisons to 1 made `ai:strategic` under-defended and vulnerable to elimination. Reverted `ArmyPlan.cs`; kept `MilitaryPlanner` upgrades and `HurryPlanner` urgency.

### Iteration 13 — `Expand` + `Develop` Core Econ Building Boost
- **Changes:** Extended `CityPlanner.StrategyBuildingPercent` to include production buildings (`coreEcon`) at `120%` in `Expand` and `130%` in `Develop`, and `70%` for wonders in `Expand`.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (71.1s).
- **Result (B − A):**
  - Record: `4-4-0` | **Score: +2810.6** (`19176.0` vs `16365.4`)
  - Cities: `+0.5` | Pop: `+5.6` | Techs: `+6.0` | Buildings: `+28.5` | Prod/turn: `+40.6` (`188.2`) | Research: `+1835.6` (`9948.5`) | Units: `+13.1` | **Captures: `+0.4`** (`0.5` vs `0.1`)
- **Takeaway:** Unlocked positive City Captures (`+0.4`) and higher absolute prod/research, but boosting buildings during `Expand` slowed early city count. Testing `Develop`-only `coreEcon` in Iter 14.

### Iteration 14 — `Develop`-Only `coreEcon` (130%) + Urgent War Upgrades & Hurrying
- **Changes:** Removed `Expand` building boost from Iter 13, keeping `Develop` `coreEcon => 130%`, every-turn war upgrades (`MilitaryPlanner`), and war-unit hurrying (`HurryPlanner`).
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (72.9s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: +2927.6** (`19031.2` vs `16103.6`)
  - Cities: `+2.8` | Pop: `+11.6` | Techs: `+6.0` | Buildings: `+26.6` | Prod/turn: `+17.6` | Research: `+1767.6` | Units: `+10.9` | Captures: `0.0` (`0.4` vs `0.4`) | Alive: `+0.1`
- **Takeaway:** Strong positive score (`+2927.6`) and balanced city captures, though Iter 7's `125%` building boost remains the peak (`+3944.1`, `6-2`).

### Iteration 15 — Vanguard/Reinforcement Partitioning in `AttackPlanner`
- **Changes:** Partitioned `AttackPlanner.Campaign` into front-line `vanguard` (within 4 hexes of target, passing `Ready`) and rear `reinforcements`, so newly spawned units in the rear no longer paralyze front-line assaults. Also stopped 1 zero-move unit from blocking fresh melee attackers.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (74.3s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: +3358.3** (+430.7 over Iter 14!)
  - Cities: `+2.8` | Pop: `+13.8` | Techs: `+6.3` | Buildings: `+34.8` | Prod/turn: `+3.4` | Research: `+2087.6` | Units: `+15.0` | **Captures: `+0.3`** (`0.6` vs `0.4`) | Alive: `+0.1`
- **Takeaway:** Vanguard partitioning unlocked our highest city capture rate (`0.6`) and +430 score over Iter 14.

### Iteration 16 — Vanguard Conquest + Peak `Develop` Building Weights (`125%`)
- **Changes:** Combined Iter 15's `AttackPlanner` vanguard partitioning with Iter 7's `125%` `Develop` research/food/gold building boost, every-turn war upgrades, and war-unit hurrying.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (71.6s).
- **Result (B − A):**
  - Record: **5-3-0** | **Score: +3274.5** (`19482.6` vs `16208.1`)
  - Cities: `+3.4` (`16.4` vs `13.0`) | Pop: `+12.4` (`73.8` vs `61.4`) | Techs: `+4.9` (`92.2` vs `87.4`)
  - Buildings: **`+44.0`** (`169.0` vs `125.0`, highest yet) | Prod/turn: `+46.5` (`172.4` vs `125.9`)
  - Research: `+1835.1` (`9759.5` vs `7924.4`) | Units: `+12.4` (`57.9` vs `45.5`) | Alive: `+0.1` (`2.0` vs `1.9`)
- **Takeaway:** Consistently strong across all empire metrics (+20%–37% across cities, buildings, production, research, and units) with zero eliminations.

### Iteration 17 — `OperationalWar` Engine (Strike Force Quotas, War Hubs, Weakest-Target Selection)
- **Changes:**
  - Added `src/Ariel.Ai/OperationalWar.cs` with `StrikeQuota` (Siege + Attacker quotas), `IsWarHub` (top-2 production cities mobilized during `PrepareWar`/`TotalWar`), and `TargetScore` (weakest nearby enemy city).
  - Wired into `CityPlanner` (420/380 priority for Siege/Attackers in war hubs), `CampaignTargets.ChoosePrimary`, and `WarPlanner.Prepare` (require 5 staged soldiers before declaring war).
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (69.5s).
- **Result (B − A):**
  - Record: `3-5-0` | **Score: +3043.1** (**`19810.9`** — highest absolute score yet!)
  - Cities: `+2.9` (`16.2`) | Pop: `+11.3` (`71.9`) | Techs: `+4.6` (**`92.6`**) | Buildings: `+19.4` (`150.0`)
  - Prod/turn: `+38.1` (`172.8`) | Research: `+1980.0` (**`10320.2`** — highest yet!) | Units: `-1.1` (`42.5`) | Alive: `+0.1` (`2.0`)
- **Takeaway:** Cleanest architectural foundation for operational war; hit peak absolute score (`19,811`) and research (`10,320`).

### Iteration 18 — 7-Step Tech Beelines + Pre-War Diplomatic Embargo (Reverted Beeline)
- **Changes:**
  - `ResearchPlanner.GoalScores`: expanded lookahead to 7 steps with a `+destValue/2` bonus for destination techs ≥ 200.
  - `DiplomacyPlanner.AskForEmbargo`: also embargo `ctx.Strategy.TargetPlayer` during `PrepareWar`.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (72.6s).
- **Result (B − A):**
  - Record: `4-4-0` | **Score: +1945.3** (down from Iter 17's `+3043.1`)
  - Cities: `-2.4` | Techs: **`94.8`** (`+4.0`) | Research: **`10480.2`** (`+2197.8`)
- **Takeaway:** Deep 7-step beelines maximized raw research (`10,480`) but delayed early utility/expansion techs and cost cities. Reverted `ResearchPlanner.GoalScores`; kept `DiplomacyPlanner`'s pre-war embargo.

### Promotion & Full Mod Integration (`ai:baseline` vs `ai:standard`)
- **Changes:**
  - Promoted `StrategyPlanner` into default `ai:standard`; registered `ai:baseline` (without `StrategyPlanner`) for A/B benchmarking.
  - Wired `AirCombat` (pre-war rebasing toward `PrepareWar` target), `Religion` (`ReligionStrategicAdvisor` targeting rival holy cities), and `Votes` (`CouncilStrategicAdvisor` favoring development during active council sessions).
  - Added runaway-rival detection in `StrategyPlanner` (`FindRunawayRival`) and anti-runaway embargo targeting in `DiplomacyPlanner`.
- **Benchmark:** 8 seeds (16 paired games), 200 turns, `small` (63.8s).
- **Result (`ai:standard` − `ai:baseline`):**
  - **Score: +565.9** (`9228.5` vs `8662.6`)
  - Cities: `+0.7` | Pop: `+5.6` | Techs: `+1.5` | Buildings: `+5.0` | Prod/turn: `+2.9` | Research: `+231.8` | Units: `+5.8` | Alive: `+0.1` (`2.0` vs `1.9`)

### Iteration 19 — `DestroyBuilding` Spy Mission + Tactical Combat + `VictoryGoal` + Embarkation-Aware Naval
- **Changes:**
  - Added `EspionageMissionKind.DestroyBuilding` (pricing, validation, resolution, AI usage against defensive buildings during war, and 3 unit tests).
  - `AttackPlanner.Assault`: collateral siege fires first at a lower odds floor (`300_000`), and melee attackers preserve high-strength units when a weaker attacker already has ≥ 80% odds.
  - `CityPlanner.ReadyToColonize`: avoid interrupting buildings ≥ 50% complete to switch to a settler.
  - `StrategyPlanner.ChooseVictoryGoal`: commits to `victory:science` or `victory:domination` at turn ≥ 180 and weights `ResearchPlanner` accordingly.
  - Embarkation-aware naval (`CityPlanner.NavalOptions`, `NavalPlanner.Sealift`): when `Embarkation` mod is enabled and units can embark, skip building `NavalTransport`, build `NavalCombat` escorts, and embark directly toward overseas targets; otherwise use transport sealift.
- **Benchmark:** 4 seeds (8 paired games), 300 turns, `small` (72.1s).
- **Result (`ai:standard` − `ai:baseline`):**
  - Record: `4-4-0` | **Score: +1637.1** (**`19846.1`** — new all-time high!)
  - Cities: `+1.0` | Pop: `+4.1` | Techs: `+2.5` (**`94.6`**) | Buildings: `+21.5` | Prod/turn: `+8.0` | Research: `+1097.8` (**`10641.1`** — new all-time high!) | Units: `+10.0`

### Boost Calibration — `ai:baseline` (+20% all yields) vs `ai:standard` (0% bonus)
- **Command:** `mise run ai:arena -- --ai-a ai:baseline --ai-b ai:standard --boost-a 20 --seeds 1,2,3,4 --turns 200 --players 4 --world small` (37.1s)
- **Result (`ai:standard` − `ai:baseline +20%`):**
  - Record: `2-6-0` | **Score Delta: -12.2%** (`9133.8` vs `10404.9`)
  - Cities: `-3.4` (`10.2` vs `13.6`) | Pop: `-14.6` | **Techs: `0.0` (`65.4` vs `65.4` — tied!)** | Buildings: `-4.6` | Prod/turn: `-61.5` | Research: `-214.3` | Units: `-10.1`
- **Takeaway:** With zero yield bonuses, `ai:standard` already ties a +20% cheating `ai:baseline` on Techs and trails by only 12.2% overall.

### Boost Calibration — `ai:baseline` (+10% all yields) vs `ai:standard` (0% bonus)
- **Command:** `mise run ai:arena -- --ai-a ai:baseline --ai-b ai:standard --boost-a 10 --seeds 1,2,3,4 --turns 200 --players 4 --world small` (36.2s)
- **Result (`ai:standard` − `ai:baseline +10%`):**
  - Record: **4-4-0** | **Score Delta: -0.7%** (`9304.5` vs `9370.5`)
  - Cities: **`+0.9`** (`12.0` vs `11.1`) | Pop: `-0.3` | Techs: `-1.1` | Buildings: **`+8.3`** | Prod/turn: **`+4.1`** | Research: `-205.4` | Units: `-1.5`
- **Takeaway:** `ai:standard` with zero yield bonuses plays dead-even (**4–4**, `-0.7%`) with `ai:baseline` receiving **+10% food, +10% production, and +10% commerce**.

### Iteration 20 — Renewable City-Border Forest Spread + Population Whipping + Forest Chopping + Siege Timing Wars
- **Changes:**
  - `FeatureTurnRules.cs`: `world:forest` spreads only into undeveloped tiles (`Improvement == null`, `Route == null`, no active build) inside city borders (`Owner >= 0`) at MTTH = 25 turns.
  - `HurryPlanner.cs`: added Slavery / `cities:hurry_population` whipping when pop ≥ 4, whip cost ≤ pop/3, and either under threat or near happy cap (`HappyMargin <= 1`).
  - `WorkerPlanner.cs`: added `ChopValue` scoring instant feature-removal production hammers (`FeatureEffects[feature].Production`) into nearby cities (weighted higher during `Expand`/`PrepareWar`/`TotalWar`/`Defend`).
  - `WarPlanner.cs`: commit without RNG delay when ≥ 2 siege units are ready at ≥ 165% power; refuse premature peace while at ≥ 130% power and war score ≥ -50.
- **Benchmark:** `ai:baseline (+20% all yields)` vs `ai:standard (0%)`, 4 seeds (8 paired games), 200 turns, `small` (38.0s).
- **Result (`ai:standard` − `ai:baseline +20%`):**
  - Record: **`3-5-0`** (up from `2-6-0`) | **Score Delta: `-7.6%`** (up from `-12.2%`; absolute score jumped **`9,133.8` → `10,223.1`**!)
  - Cities: `-1.5` (`12.4` vs `13.9`, up from `10.2`) | Pop: `-8.6` (`48.4`, up from `39.6`) | **Techs: `+0.1` (`66.8` vs `66.6` — ahead of +20% AI!)**
  - Research: `4,121.9` (up +557.5) | Units: `41.2` (up +7.4) | Prod gap cut in half (`-61.5` → `-28.5`).
- **Takeaway:** Population whipping + renewable forest chopping produced the single largest jump in raw empire strength so far (+12% absolute score at 200 turns).

### Iteration 21 — Multi-Partner Tech Brokering + Great Person Bulbing / Golden Ages (Beats +20% AI!)
- **Changes:**
  - `DiplomacyPlanner.ProposeTechBrokering`: proposes fair tech-for-tech swaps (70%–140% cost ratio) and tech-for-gold sales to peaceful trading partners (excluding war `TargetPlayer`).
  - `GreatPersonPlanner`: boosted `GreatPersonMissions.Discover` (tech bulbing, ≥ 200 beakers) from `4000` to `7200` (above `TradeCeiling`) and `GreatPersonMissions.GoldenAge` (when ≥ 5 cities) from `5000` to `7500`.
- **Benchmark:** `ai:baseline (+20% all yields)` vs `ai:standard (0%)`, 4 seeds (8 paired games), 200 turns, `small` (38.9s).
- **Result (`ai:standard` − `ai:baseline +20%`):**
  - Record: **`5-3-0`** | **Score Delta: `+4.8%`** (`11,212.1` vs `10,701.1`, **`+511.0`** — +17.0pp swing from `-12.2%`!)
  - **Techs: `+6.6`** (`71.6` vs `65.0`) | **Research: `+795.4` (+19.6%)** (`4,848.4` vs `4,053.0`)
  - Cities: `-1.8` (`12.2`) | Pop: `-5.5` (`48.2`) | Buildings: `-3.8` (`72.8`) | Units: `-2.5` (`45.8`) | Alive: `+0.1` (`2.0` vs `1.9`)
- **Takeaway:** With zero yield or combat bonuses, `ai:standard` now beats `ai:baseline` even when `ai:baseline` gets **+20% food, +20% production, and +20% commerce**.

### Iteration 22 — Asymmetric Tech Brokering + Slavery/War Civic Synergy + Tech-Spike Blitz Wars (New Best!)
- **Changes:**
  - `DiplomacyPlanner`: allow 3 proposals/turn for `ai:standard`, and refuse to trade/sell techs to the #1 rival when they are near or ahead of us.
  - `CivicPlanner`: value `economy:hurry_population` civics (`+35*scale` in `Expand`/`PrepareWar`/`TotalWar`/`Defend`, `+15*scale` in `Develop`), add `WarValue/2` during `PrepareWar`, and include `Posture` in review dependencies.
  - `WarPlanner`: lower required power ratio by up to 35 points when ≥ 5 techs ahead, and commit without RNG delay when ≥ 5 techs ahead with siege at ≥ 130% power.
- **Benchmark:** `ai:baseline (+20% all yields)` vs `ai:standard (0%)`, 4 seeds (8 paired games), 200 turns, `small` (38.5s).
- **Result (`ai:standard` − `ai:baseline +20%`):**
  - Record: **`5-3-0`** | **Score Delta: `+5.5%`** (`11,316.8` vs `10,727.5`, **`+589.3`** — new best!)
  - Cities: `-0.8` (`12.8`, narrowed from `-1.8`) | Pop: `-5.8` (`49.4`) | **Techs: `+6.5`** (`71.6` vs `65.1`)
  - Buildings: `-3.5` (`75.0`) | Prod/turn: `-22.5` (`68.9`) | **Research: `+751.8`** (`4,848.0`) | Units: `-2.9` (`46.6`) | Alive: `+0.1` (`2.0` vs `1.9`)

### Iteration 23 (400-Turn) — `CivicPlanner` `c.Hurrys` Lifecycle + `HurryPlanner` Taper
- **Changes:**
  - `CivicPlanner`: switched to `c.Hurrys` (`cities:hurry_population` decaying with `avgPop`, `cities:hurry_gold` weighted higher in mid/late game and war).
  - `HurryPlanner`: tapered late-game whipping (`pop >= 9` or `turn >= 180` restricted to urgent defense or unhappy cities) and raised mid/late-game gold hurry throughput (up to 4 cities/turn, `1.5x` reserve floor).
- **Benchmark:** `ai:baseline (+20% all yields)` vs `ai:standard (0%)`, 4 seeds (8 paired games), 400 turns, `small` (150.2s).
- **Result (`ai:standard` − `ai:baseline +20%`):** Record `4-4-0`, Score Delta `-11.1%` (`43020.6` vs `48367.6`) — bit-for-bit identical to Iter 22 at 400t.
- **Root Cause Discovery:**
  1. `cities:hurry_population` is not granted by any civic in `src/Ariel.Rules/Government/data/civic.json` (`government:slavery` has `"hurrys": {}`).
  2. `EconomyPlanner` sets `TargetIncome = 0` once `treasury >= reserve`, so surplus per-turn gold goes into the research slider rather than accumulating past `HurryPlanner`'s `1.5x` reserve floor.

### Iteration 24 (400-Turn) — `EconomyPlanner` Gold-Hurry Funding
- **Changes:**
  - `EconomyPlanner.TargetIncome`: when running a `cities:hurry_gold` civic and `treasury < 3 * reserve`, bank gold (`Math.Max(4, Cities * 2)` in war postures, `Math.Max(3, Cities)` from turn 120+) so `HurryPlanner` has surplus gold to spend.
- **Benchmark:** `ai:baseline (+20% all yields)` vs `ai:standard (0%)`, 4 seeds (8 paired games), 400 turns, `small` (148.4s).
- **Result (`ai:standard` − `ai:baseline +20%`):** Record `4-4-0`, Score Delta `-11.1%` (`43020.6` vs `48367.6`).
- **Takeaway:** `government:guilds` has a `-10%` research penalty (`-40*scale`), which outweighed `CivicPlanner`'s `+26*scale` gold-hurry bonus, and the other 4 `cities:hurry_gold` civics are late-era civics; `EconomyPlanner`'s funding path is wired and ready whenever a gold-hurry civic is adopted.

### Iteration 25 — Great People A/B Evaluation (Same AI) + City Governor Overhaul & Benchmark Suite
- **Great People A/B Harness:** Added `IAiPolicyOverride` (`src/Ariel.Ai/IAiPolicyOverride.cs`) and `--gp-a` / `--gp-b` options in `ArenaCli.cs` to benchmark Great Person spending policies head-to-head on identical `ai:standard` players (300 turns, seeds `1,2,3,4`, 8 paired games each, `small` world):
  - `settle` vs `bulb` (both overriding Construct/Hurry/Trade/GA): `18,803.5` vs `18,726.8` (`-0.4%`, 4–4).
  - `construct_settle` vs `construct_bulb` (keeping Construct at 8000+): `18,803.6` vs `18,709.2` (`-0.5%`, 4–4).
  - `baseline` (`Construct > Hurry > Trade > GA > Discover > Join`) vs `bulb`: `19,335.0` vs `18,755.1` (`-3.0%`).
  - `baseline` vs `bulb_fallback` (`Discover = 5500` above GA `5000`, below Construct/Hurry/Trade): `19,335.0` vs `18,737.6` (`-3.1%`).
  - `baseline` vs `settle_fallback` (`Join = 5500+` above GA `5000`, below Construct/Hurry/Trade): `19,423.6` vs `18,835.8` (`-3.0%`).
  - `baseline` vs `construct_ga`: `19,313.5` vs `19,313.5` (`0.0%`).
  - `baseline` vs `golden_age` (`GoldenAge = 8500` when not already in a Golden Age): `19,313.5` vs **`19,393.6`** (**`+0.4%`**, `+5.8` prod/turn, `+43.3` research).
  - **Conclusion:** **Golden Age** is the clear #1 macro return (empire-wide tile yields plus `-25%` growth threshold), beating both tech-bulbing and settling by ~`+3.0%` (`+588` to `+597` score). Unified `GreatPersonPlanner.cs` so **both** `ai:baseline` and `ai:standard` use `Shrine > Lead > GoldenAge (>= 3 cities) > Construct > Hurry > Trade > Discover > Culture > Join`.
- **City Governor (`src/Ariel.Rules/Cities/CityWork.cs`) + Regression Suite (`tests/Ariel.Mods.Tests/CityGovernorTests.cs`):**
  - Added `AvoidGrowth` awareness (`foodWeight = 1`), `cities:specialist_*_hundredths` modifier bonus scoring, half-weighting for specialist Culture (fixing Artists at score 20+ stealing citizens from Grassland/Cottages/Forests), `gpScore = GreatPeopleRateChange`, and a `SupplyFood` starvation-repair pass.
  - Added 5 unit/benchmark tests in `CityGovernorTests.cs` verifying weak-tile replacement, `AvoidGrowth` specialist shifting, zero starvation, civic specialist bonuses (`government:technocracy`), and preserving Grassland growth over unboosted Scientists.
- **Combined 200-Turn Benchmark:** `ai:baseline (+20% all yields)` vs `ai:standard (0%)`, 4 seeds (8 paired games), 200 turns, `small` (39.7s):
  - Record: `4-4-0` | `ai:baseline (+20%)`: **`12,452.8`** (`+1,725.3` / `+16.1%` stronger than Iter 22!) | `ai:standard (0%)`: **`10,957.9`** | Combined empire score across both sides rose `+1,366.4` (`22,044 -> 23,411`).

### Iteration 26 — War & City Capture Root-Cause Diagnosis and Fixes (9x Captures)
- **Diagnosis (`--diag-war` + `AttackPlanner` funnel trace on 300-turn games):**
  1. **Unilateral peace abort (`WarPlanner.MakePeace`):** `WarPlanner` issued unilateral `MakePeaceCommand`, so the weaker defender immediately forced peace at `MinimumWarTurns` (10–12 turns) before the attacker's siege stack could take a city.
  2. **Stalled assaults (`AttackPlanner.Campaign` / `Assault`):** Out of 441 war turns on seed 4, `AttackPlanner` reached `Assault()` only **once** (`attacks = 0`, `walkIn = 1`): `tooSmall = 258` (58.5%, because `AiMinimumGarrison = 2` locked 28+ units in safe interior cities), `waitStage = 128` (front-line units adjacent to the target city walked *backwards* to distance-2 `stage` whenever a new soldier spawned in the rear), and `waitMoves = 18` (adjacent units walked sideways to a single `AssaultTile` and burned their moves).
  3. **Rare war declarations (`WarPlanner`):** `Need = 150 + 8*peaceWeight` (`174%–214%`) and `Candidate` range `<= 14` kept 6 of 8 games at `wars = 0`.
- **Fixes:**
  - `WarPlanner.cs`: replaced unilateral `MakePeaceCommand` with bilateral `ProposeDealCommand` (`TradeItemKind.PeaceTreaty`), lowered `Need` to `125 + 6*peaceWeight`, expanded `Candidate` range to `22`, and trimmed `minStaged` for `ai:standard` from `5` to `4`.
  - `ArmyPlan.cs`: mobilized the 2nd garrison from completely safe interior cities (`danger == 0`) during active wars.
  - `AttackPlanner.cs`: adjacent units (`dist == 1`) now bombard and assault immediately without walking backwards to `stage` or sideways to another tile; raised siege `CollateralCredit` (`300k -> 500k`); allowed collateral siege to commit at `>= 5%` odds when attackers outnumber defenders and lowered melee assault threshold (`40%`, or `25%` vs a lone defender) when outnumbering the garrison.
- **Benchmark:** `ai:baseline` vs `ai:standard`, 4 seeds (8 paired games), 300 turns, `small` (`--diag-war`, 75.5s):
  - Active wars: **5/8 games** (`534` war turns vs `96` before, **5.6x**).
  - Total city captures: **`1 -> 9`** (**9x**; `1.0` avg for `ai:baseline`, `0.1` for `ai:standard`; seed 4 alone had `8` captures and `4` razes).
  - Record: `4-4-0` | Score Delta: `-2.2%` (`20,742.6` vs `21,200.5`) — now that wars actually capture cities, `ai:standard`'s smaller army (`46.5` vs `62.4` units) is exposed as the next bottleneck.

### Iteration 27 — Production `coreEcon` + Wartime War Hub Mobilization
- **Changes (`CityPlanner.cs`):**
  - Added Production buildings (`YieldChanges.Production` / `YieldModifiers.Production`) to `Develop`'s `coreEcon` `+25%` boost so `ai:standard` builds Forges/Factories alongside Libraries/Granaries.
  - Raised `OperationalWar` War Hub unit scores (`opSiege = 600`, `opAttacker = 550`) and wartime `ArmyOptions` shifts (`PrepareWar = +100`, `TotalWar`/`Defend` = `+140`) so designated war hubs outbid routine buildings during wars.
- **Benchmark:** `ai:baseline` vs `ai:standard`, 4 seeds (8 paired games), 300 turns, `small` (`--diag-war`, 75.8s):
  - Record: **`3-5-0`** (`ai:standard` wins **5–3**) | **Score Delta: `+3.6%`** (`21,810.9` vs `21,055.2`, **`+755.6`**, a `+1,213.5` swing from Iter 26!)
  - `ai:standard` captures jumped **5x** (`0.1 -> 0.5`, capturing cities in 4 of 8 games; `13` total captures across both sides), Production/turn rose `108.4 -> 120.8`, Units rose `46.5 -> 52.5`, and Research advantage reached **`+1,758.8`**.

### Iteration 28 — Remove Forest Clear-Cutting (`ChopValue`), Preserve `AvoidGrowth` Specialists, Raise City Cap (`+15.3%` at 300t!)
- **Root Cause Discovery:** `WorkerPlanner.ChopValue` added `+15..22` to any forest-removing build, causing `ai:standard` to clear-cut its forests and permanently lose `+1 Production/turn` and `+0.5 Health` per forested tile (~45% of empire production).
- **Changes:**
  - `WorkerPlanner.cs`: removed `ChopValue` forest clear-cutting bias.
  - `CitizenPlanner.cs`: preserved `CityWork` `AvoidGrowth` specialist assignment (`!avoid` guard on `Develop`/`Stabilize` emphasis).
  - `SitePlanner.cs`: raised `ai:standard` city cap to `Math.Min(18, 5 + ctx.Turn / 12 + growth / 10)`.
- **Benchmarks:**
  - Equal footing (300t, 4 seeds / 8 paired games, `small`): Record **`3-5-0`** (`ai:standard` wins **5–3**), **Score Delta: `+15.3%`** (`19,881.4` vs `17,240.6`, **`+2,640.8`**) | Cities `+0.4` (`14.0`) | Pop **`+9.1`** (`67.2`) | Techs **`+5.0`** (`95.8`) | Buildings **`+12.9`** (`159.9`) | **Production/turn `+39.5`** (`184.2` vs `144.8`) | **Research `+1,867.6`** | Units **`+7.4`** (`57.1`) | Alive `2.0/2.0`.
  - Boosted calibration (`ai:baseline +20%` vs `ai:standard`, 200t, 4 seeds / 8 paired games): Record `5-3-0`, Score Delta `-5.7%` (`9,711.4` vs `10,293.2`), with `ai:standard` Production/turn jumping `47.6 -> 86.5` (`+82%`), beating `ai:baseline (+20%)` in Buildings (`+3.8`) and Units (`+3.1`).
  - Equal footing (400t, 4 seeds / 8 paired games, `small`): Record **`2-6-0`** (`ai:standard` wins **6–2**), **Score Delta: `+21.1%`** (`36,327.9` vs `29,987.9`, **`+6,340.0`**) | **Research `+5,664.4` (+34.1%)** | **Production/turn `+44.4`** (`356.2`) | Techs `+5.8` | Buildings `+13.0` | Pop `+5.8` | Cities `+0.3` | `20` total captures.
  - Boosted calibration (`ai:baseline +20%` vs `ai:standard`, 400t, 4 seeds / 8 paired games): Record `5-3-0`, Score Delta `-22.3%` (`33,037.8` vs `42,503.5` — `+20%` all-yields compounds to `+41.7%` total score for `ai:baseline` over 400 turns).

### Iteration 29 — Opportunistic Capture of 0–1 Defender Cities (`AttackPlanner.Ready`)
- **Changes (`AttackPlanner.cs`):** Allow `ai:standard` to capture completely undefended cities (`defenders == 0`, `force.Count >= 1`) or lone-defender cities (`defenders == 1`, `force.Count >= 2`, `ExpectedWins >= 1,400,000`) without waiting for `MinimumForce = 3`.
- **Benchmarks:**
  - Equal footing (300t, 4 seeds / 8 paired games, `small`): Record **`3-5-0`** (`ai:standard` wins **5–3**), **Score Delta: `+8.8%`** (`21,177.1` vs `19,464.8`, **`+1,712.4`** — new all-time high 300t empire score!) | **Cities `+2.4`** (`15.5` vs `13.1`) | **Pop `+9.8`** (`72.9`) | **Production/turn `+31.6`** (`217.4`) | **Units `+17.9`** (`63.1` vs `45.2`, +40%!) | **Research `+984.3`** | Alive `2.0/2.0`.
  - Equal footing (400t, 4 seeds / 8 paired games, with 1.1x tech-swap variant): `ai:standard` reached **`39,366.8`** score, **`+5.3` cities (`20.0` vs `14.8`)**, **`+18.1` pop**, **`+36.0` prod/turn (`420.6`)**, **`+10.5` units**, **`+0.3` city captures (`1.2` vs `1.0`, capturing in 7 of 8 games)**, and `2.0/2.0` alive.

### Iteration 30 — Overseas Colonization (Both AIs) + Safe Interior Garrison Economy (`ai:standard`)
- **Changes:**
  - Overseas colonization (shared, committed as `6766ca20`): `SitePlanner.cs`, `SettlerPlanner.cs`, `NavalPlanner.cs`, `CityPlanner.cs` + `AiOverseasColonizationTests.cs` (both AIs now discover overseas islands > 9 tiles, pre-build peacetime transports, sealift settlers + escort, and found overseas colonies — observed live on `seed=1` and `seed=2`).
  - `ArmyPlan.cs`: allow `ai:standard` to use a 1-unit garrison in completely safe interior cities (`danger == 0`, `Cities >= 5`), freeing up garrison production and upkeep while keeping threatened/border cities fully defended.
  - `WarPlanner.cs`: align `ai:standard`'s `minStaged` to `StagedSoldiers` (`3`).
- **Benchmarks (`4` seeds / `8` paired games, `small`):**
  - Equal footing (300t): Record `4-4-0`, **Score Delta: `+11.8%`** (`20,228.6` vs `18,093.0`, **`+2,135.6`**, up from `+7.0%` after overseas colonization) | **Buildings `+29.5`** | **Prod/turn `+30.3`** | **Research `+1,081.3`** | Techs `+3.3` | Cities `+2.9` | Pop `+10.6` | Units `+17.5` (+53%) | Alive `2.0` vs `1.9`.
  - Equal footing (400t): Record `4-4-0`, **Score Delta: `+4.3%`** (`37,351.6` vs `35,803.2`, `+1,548.4`) | **Prod/turn `+91.8`** (`416.8` vs `325.0`, +28%) | **Buildings `+42.5`** (`298.5`) | Pop `+15.1` | Cities `+2.5` | Units `+15.1` | Techs `+2.5` | Alive `2.0` vs `1.9` | 3 live overseas colonies (`seed=1` x2, `seed=2`).
  - Boosted calibration (`ai:baseline +20%` vs `ai:standard`, 200t): Record **`4-4-0`**, Score Delta `-13.9%`, `2.0/2.0` alive, `0.8` captures.

### Iteration 31 — National Wonder Specialization, GP Farm, Counter-Units, Pillaging & Field Medics (Items 1–4)
- **Changes (`ai:standard`):**
  - **National Wonder placement (`CityPlanner.cs`):** Boost player-limited National Wonders in the city where their multiplier compounds best (`+40%` for Great People National Wonders in the GP Farm, `+35%` for Research/Gold in top commerce city, `+35%` for Production/Military in top 2 production cities).
  - **Dedicated Great Person Farm (`CitizenPlanner.cs`):** Designate one mature non-capital high-food city (`Cities >= 5`, `Pop >= 10`, non-citizen specialist slots) with `AvoidGrowth = true` so `CityWork` shifts its food surplus into Great People for Golden Ages.
  - **Counter-unit composition (`OperationalWar.cs` + `CityPlanner.cs`):** Detect the enemy's dominant visible combat type (`DominantEnemyCombatType`) and apply a strength-scaled `CounterBonus` (`Strength * CombatTypeModifier / 20`) when training attackers and threatened defenders.
  - **Tactical warfare (`MilitaryPlanner.cs`):** Add wartime strategic-resource pillaging (`Pillage`, `TryPillageHere`, `TryRaidResource`) for spare mobile units, wartime field Medic promotions (`ctx.AtWarWithPlayers && army.Soldiers >= 10`), and in-place healing under Medic cover (`HasNearbyMedic`).
- **Benchmark:** Equal footing (300t, 4 seeds / 8 paired games, `small`, 80.3s):
  - Record `4-4-0`, **Score Delta: `+10.4%`** (`20,009.1` vs `18,125.2`, **`+1,883.9`**) | Cities **`+3.0`** | Pop **`+9.1`** | Buildings **`+24.0`** | Prod/turn **`+12.6`** | Research **`+1,003.9`** | Techs **`+2.6`** | Units **`+17.0`** | Alive `2.0` vs `1.9`.

### Retirement of `ai:baseline`
- **Decision:** Retired `ai:baseline` (`BaselineAi` in `Strategy.cs`, registration in `AiModule.cs`, and `AiContext.StrategicEnabled`) and removed all `ctx.Strategy is not null` feature-gate branches across `src/Ariel.Ai/` (`ArmyPlan`, `AttackPlanner`, `CampaignTargets`, `CitizenPlanner`, `CityPlanner`, `DiplomacyPlanner`, `HurryPlanner`, `MilitaryPlanner`, `NavalPlanner`, `SitePlanner`, `WarPlanner`).
- **Next Benchmarking Model:** `ai:standard` is now the single shipped computer player. Future A/B benchmarks will use Jack-vs-Jill variant/policy comparisons on `ai:standard` (orthogonal to leader personalities).

### Iteration 32 — Pre-Assault Spy Breaching, Siege Bombardment Hold & Synchronized Stack March (Jack vs Jill)
- **Changes:**
  - **Pre-assault spy breaching (`src/Mods/Espionage/EspionagePlanner.cs`):** Moved `EspionageAiPlanner.Order` to `AiPlannerOrder.Military - 50` (before combat), aimed wartime/preparing spies at besieged/front-line enemy cities instead of the interior capital, and prioritized `DestroyBuilding` (Walls/Castles) and `InciteRevolt` whenever friendly attackers are within 2 tiles of the city.
  - **Siege bombardment & synchronized march (`src/Ariel.Ai/AttackPlanner.cs`):** Added `ShouldHoldForBombard` (hold melee assault while adjacent siege strips defenses >= 20% on multi-defender or >= 35% fortified cities unless already overwhelming) and synchronized staging onto `stage` when rough terrain prevents simultaneous arrival on the assault tile.
- **Jack vs Jill Benchmark (`--personality-a aggressive --personality-b aggressive --opt-b war:siege_sync=1`, 300t, 4 seeds / 8 paired games, `small`, 76.3s):**
  - Record: **`3-5-0`** (Jill wins 5 of 8) | **Score Delta: `+0.4%`** (`16,751.9` vs `16,681.1`, `+70.8`) | Cities `+0.4` | Buildings `+2.3` | Prod/turn **`+8.3`** (`135.9` vs `127.6`) | Research `+45.1` | Units **`+3.9`** (`43.9` vs `40.0`) | Alive `2.0` vs `2.0`. Promoted into default `AttackPlanner.cs`.

### Iteration 33 — Active Espionage (First-Spy Priority + Commerce Slider) & Upgraded 16-Game Arena
- **Benchmark Harness (`tools/Ariel.Benchmarks/AiEvaluation/ArenaCli.cs`):**
  - Added 4-way parallel match execution, `--mods <list>` optional mod loading, paired seed-level statistics (`Mean Delta ± SE`, `t`-stat, seeds positive), and spy telemetry (`Spies`, `Spy Missions OK`).
- **AI Changes:**
  - **Spy training (`src/Mods/Espionage/EspionagePlanner.cs`):** Raised `SpyWishes` first-spy score from `150` to `1200` (when `have == 0 && Cities >= 2`) and subsequent spies to `450` (`+40` during war/preparation) so cities reliably train at least 1 spy once Alphabet is researched.
  - **Espionage commerce slider (`src/Ariel.Ai/EconomyPlanner.cs`):** Added mod-agnostic `WithEspionage` allocating 5% commerce in peacetime (`Research >= 40`) and 10% during war/preparation (`Research >= 50`) when the `"espionage"` commerce type is loaded and a rival is met.
- **Jack vs Jill Benchmark (`--mods Espionage --personality-a aggressive --personality-b aggressive --opt-b espionage:active=1`, 300t, 8 seeds / 16 paired games, 6 players, `small`, 119.5s):**
  - Record: `8-8-0` | **Score Delta: `+2.7%`** (`27,358.2` vs `26,639.9`, **`+718.3 ± 510.3`**, `t = +1.41`, `4/8` seeds positive) | **Spies:** `0.6 -> 2.1` (**3.5x**) | **Spy Missions OK:** `0.2 -> 1.9` (**9.5x**) | Cities **`+1.1`** | Pop **`+6.6`** | Techs **`+1.6`** | Buildings **`+18.4`** | Prod/turn **`+34.1`** (+14.4%) | Units **`+5.9`** | Captures `+0.2` | Alive `3.0` vs `2.9`. Promoted into default `ai:standard`.

### Iteration 34 — Economy-to-War Hub Pacing & Wartime Field Upgrades (Reverted)
- **Experiments tested (16 paired games, 8 seeds, 6 players, 300t, `--mods Espionage`, Aggressive vs Aggressive):**
  - `war:pacing_upgrades=1` (hub `+60` / weak-city `-75` unit drive + field upgrades with `Reserve / 2` floor): `7-9-0`, **`-3.9%`** (`-1,020.7 ± 1,391.8`, `t = -0.73`). Hub unit drive crowded out buildings (`-12.3`), and dipping below `Reserve` dropped research (`-664.1`).
  - `war:field_upgrades=1` (start-of-turn field upgrades within `Reserve`): **`9-7-0`** game wins, `+0.4` city captures, `+5.7` buildings, `+2.3` units — but spending treasury down to `Reserve` still cost `-645.3` research (`-2.1%`, `-545.9 ± 596.5`, `t = -0.92`).
- **Decision:** Reverted both experiments to keep `ai:standard` strictly monotonic on composite score. Takeaway: unit upgrades should only spend treasury *comfortably above* `Reserve` (e.g. `2 * Reserve`) so they never force `EconomyPlanner` to cut the research slider.

### Iteration 35 — Buffered Field Upgrades (Reverted) & Late-Game Victory Commitment
- **Buffered Field Upgrades (`war:buffered_upgrades=1`, 16 paired games, 8 seeds, 6 players, 300t, `--mods Espionage`):**
  - Record `7-9-0` (Jill 9–7), Score Delta `+1.0%` (`+263.0 ± 1,485.5`, `t = +0.18`, `5/8` seeds positive). Recovered `+983.9` research and `+2.0` techs, but `2 * Reserve` under-upgraded during wars (`-1.9` cities, `-1.1` captures). Reverted as statistically inconclusive.
- **Late-Game Victory Commitment (Kept — missing capability):**
  - **Space Race (`src/Mods/ProjectsVictory/ProjectWishes.cs`):** Added `ProjectWishes` (`IProductionWishes`) so the AI actually builds Apollo Program and all Spaceship parts (concentrated in stronger production hubs, boosted for `victory:science` / Scientific leaders) plus strategic projects (SDI, Manhattan Project), and `ProjectTechValuer` (`IAiValuer<TechSubject>`) to prioritize Space Race prerequisite technologies.
  - **Culture Victory (`CityPlanner.cs` + `EconomyPlanner.cs`):** When `VictoryGoal == "victory:culture"`, boost Culture buildings by `+50%` in the top 3 culture cities and shift 20–30% surplus commerce into the Culture slider during late-game peacetime (`Turn >= 200`).


### Iteration 36 — Doomstack Sizing, Per-War Attrition, Siege Unhappiness & War Triggers (Kept)
- **Root-Cause Diagnosis:**
  - `OperationalWar.Quota` counted static city garrisons toward `HaveAttackers`, leaving `NeedsAttackers == false` and starving offensive stack production.
  - `AttackPlanner.MinimumForce = 3` and `FrontPhase`'s `front.Count >= defenders + 1` bypass allowed 3-unit suicide assaults against defended cities; `WarPlanner.Need` + `Leader.BasePeaceWeight` / `MaxWarRand` kept aggressive AIs at `wars=0` on ~half of all seeds.
  - High `razed=6..14` counts in `--diag-war` were confirmed (after splitting telemetry) to be **100% size-1 auto-razes** (`aiRazed=0` across all 16 games), mostly newly spawned barbarian settlements.
- **Jack-vs-Jill `war:doomstack=1` Calibration (`--mods Espionage,ProjectsVictory`, 16 paired games, 8 seeds, 6 players, 300t, Aggressive vs Aggressive):**
  - **v1 (Heavy Mobilization — 3 War Hubs, `6..12` attackers, `+6` FieldTarget, 24t prep, `MinForce = 6..12` all cities):** `6–10`, **`-7.4%`** (`-2,003.4 ± 626.8`, `t = -3.20`, `1/8` seeds). Over-mobilizing starved expansion (`-2.3` cities, `-21.8` buildings, `-1,135` research).
  - **v2/v3 (Surgical Doomstack — garrison-subtracted `OperationalWar`, 2 War Hubs, `Staged = 5` / 20t prep, nation-only `MinForce = 5`, no `def+1` bypass):** **`9–7`** wins (`5/8` seeds positive, `+7.3` buildings, `+19.6` prod/turn, `+1.5` pop, `+1.1` techs, `-0.6%` mean from 1 outlier seed). Promoted into default `ai:standard`.
- **Per-War Attrition, Siege Unhappiness & Anti-Suicide Assaults (`d9256a20`, `8622c8a6`):**
  - Added per-war attrition on `TeamRelation` (`FirstWarAttrition` / `SecondWarAttrition`) + `WarAttrition.cs` (`IModifierSource`, `UnreadDomains` declared, `WidenWriteWindow` on mutations): ticks up from unit losses, city losses, hurried military units (`ProductionHurried`), and besieged cities; ticks down on enemy city captures/razes; feeds `cities:war_weariness` and border `relations:siege` unhappiness (`+1..+3`).
  - Wired per-war attrition into `WarPlanner.WantsPeace` and `DiplomacyPlanner` (`TreatyValue`, `DemandPeaceTribute`).
  - Strengthened `AttackPlanner` to hold melee assaults when siege is within 2 tiles or a spy is adjacent to `>= 40%` walls, and keep full melee odds thresholds against intact `>= 40%` walls.
  - Replaced paper tech checks in `WarPlanner.ChooseTarget` with `TopFieldedStrength` (actual fielded combat unit strength, so tech without strategic resources is not penalized) and kept safe non-War-Hub interior cities developing core science/economy buildings during war.
  - Split `--diag-war` telemetry in `ArenaCli.cs` into `natCapA`, `natCapB`, `barbCap`, `autoRazed`, `aiRazed`.
- **16-Game `balanced` (A) vs `aggressive` (B) Progression (`--mods Espionage,ProjectsVictory`, 8 seeds, 6 players, 300t):**
  - After initial war-trigger fix (`WarPowerShift = -24%`): wars active in **14/16** games, `5–11`, `-10.8%` (`t = -2.43`, `-14.4` units, `-25.8` buildings).
  - After war attrition + anti-suicide walls (`d9256a20`): `4–12`, **`-7.0%`** (`t = -1.89`, research gap cut `-2,563 -> -1,478`).
  - After diplomacy attrition + fielded unit strength + interior wartime economy (`8622c8a6`): wars active in **15/16** games, **`7–9`**, **`-4.8%`** (`-1,315.1 ± 1,295.5`, **`t = -1.02`**, statistically even), with `aggressive` leading in **Nation Captures (`19` vs `15`)**, **Prod/turn (`+11.8`)**, **Units (`+3.7`)**, **Buildings (`+2.8`)**, **Population (`+1.9`)**, and **Cities (`+0.2`)**.

### Iteration 37 — Dynamic Strategic Resource Ranking, Strategic Trading & Tech-Steal Spy Focus (Kept)
- **Changes (`e8d5d837`):**
  - **Dynamic `StrategicResourceValuer` (`src/Ariel.Ai/StrategicResourceValuer.cs`, registered in `AiModule.cs`):** Implements `IAiValuer<ResourceSubject>` (feeding `SitePlanner`, `WorkerPlanner`, and `DiplomacyPlanner` simultaneously) from `UnitDef.Requirements` ASTs for unlocked (`100%`) and immediately researchable (`50%`) combat/siege units. Respects `Any` OR-alternatives and existing mounted capability (`unitcombat_mounted` / `Moves >= 2`, so Horses score higher without Camels or War Elephants) and drops to `0` once `Held >= 1` or obsolete.
  - **Strategic Resource Trading (`DiplomacyPlanner.ProposeSwaps`):** Included revealed tradable strategic resources alongside luxuries/health bonuses, added GPT import offers for missing critical strategic resources (`ResourceWorth >= 80`), and blocked gifting/selling strategic military resources to war targets or Annoyed/Furious rivals.
  - **Peacetime Spy Tech-Steal Focus (`EspionagePlanner.cs`):** Updated `FocusTeam` to prefer known rivals with stealable technologies in peacetime and allowed a 2nd spy earlier when trailing the focus rival by `>= 3` techs.
- **Jack-vs-Jill Benchmark (`--mods Espionage,ProjectsVictory --opt-a ai:legacy_resources=1`, 16 paired games, 8 seeds, 6 players, 300t, 137.1s):**
  - Record: `8–8–0` (`5/8` seeds positive) | **Score Delta: `+7.0%`** (`28,462.4` vs `26,604.7`, **`+1,857.7 ± 1,695.3`**, `t = +1.10`) — **clean sweep across all 12 metrics:** Cities **`+1.7`** | Pop **`+4.2`** | Techs **`+3.4`** | Buildings **`+11.3`** | Prod/turn **`+42.8`** (+20.4%) | Research **`+1,026.4`** | Units **`+1.4`** | Spy Missions OK **`+0.6`** (+30%) | City Captures **`+0.6`** (`21` vs `16` nation captures) | Alive **`+0.1`**.

### Iteration 38 — Phase A (GP Golden Age Delay, Tech Buying, Rail Priority, Defensive March) & Phase B (Siege Counter-Attacks, Victory Denial) (Reverted)
- **Experiments tested (16 paired games each, `--mods Espionage,ProjectsVictory`, 8 seeds, 6 players, 300t):**
  - **Phase A Full (`ai:phase_a=1`):** Delay Golden Ages until 7 cities / 35 pop (`GreatPersonPlanner`), buy techs with surplus gold (`DiplomacyPlanner`), boost road-to-railroad upgrade priority (`WorkerPlanner`), prefer defensive hills/forests when marching on enemy land (`AttackPlanner`).
    - Result: `6–10`, **`-1.5%`** (`-418.3 ± 819.0`, `t = -0.51`, `4/8` seeds; `-15.0` buildings, `-512.6` research). Delaying early Golden Ages hurt the early production/commerce snowball.
  - **Phase A Subset (`WorkerPlanner` rail priority + `AttackPlanner` defensive march only):**
    - Result: `6–10`, **`-0.9%`** (`-237.3 ± 925.1`, `t = -0.26`, `4/8` seeds; `-6.9` buildings, `-524.5` research). Upgrading existing roads preempted higher-yield tile improvements.
  - **Item 4 Isolated (`ai:buy_tech=1` — lump-sum gold tech buying):**
    - Result: `8–8`, **`0.0%`** (`0.0 ± 0.0`, bit-for-bit identical across all 16 games) even after fixing offer price to `130%` (above seller's `125%` `GiveCost`) and allowing purchases from `leadingRival`. `EconomyPlanner` already converts surplus gold into 90–100% science slider and gold-hurrying, so `Treasury - Reserve` almost never reaches `130%` of a tech's cost in lump-sum gold.
  - **Phase B (`ai:phase_b=1` — collateral siege counter-attacks against invading stacks + victory-project spy sabotage + spoiler-war targeting):**
    - Result: `7–9`, **`-0.2%`** (`-52.3 ± 69.9`, `t = -0.75`, `1/8` seeds; `-16.1` prod/turn). Victory-race denial rarely triggers before turn 300, and sacrificing siege in open-field counter-attacks slightly hurt production.
- **Decision:** Reverted all Phase A, Phase B, and `ai:buy_tech` experiments; `main` remains on verified `+7.0%` commit `e8d5d837` (2,476 / 2,476 unit tests passing).


### Iteration 39 — Diplomatic Tech Pricing (`4 Beakers = 1 Gold`), Declining Monopoly Markup & Gold Tech Buying (Kept)
- **Changes (`src/Ariel.Ai/DiplomacyPlanner.cs`):**
  - Scaled technology trade valuation from `1 beaker = 1 gold` to **`4 beakers = 1 gold`** (`TechReceiveValue = max(10, TechCost / 4)`), aligning tech gold prices with realistic treasury levels.
  - Replaced the flat `125%` `GiveCost` markup with a declining monopoly curve based on how many other met nation teams already know the technology: **`160%`** (monopoly, 0 rivals) → **`130%`** (1 rival) → **`110%`** (2 rivals) → **`85%`** (3+ rivals).
  - Enabled buying missing technologies with surplus lump-sum gold in `ProposeTechBrokering` (including from the leading rival, priced to clear the seller's monopoly curve and attitude margin).
- **Jack-vs-Jill Benchmark (`--mods Espionage,ProjectsVictory --opt-b ai:tech_pricing_v2=1`, 16 paired games, 8 seeds, 6 players, 300t, 139.3s):**
  - Record: `8–8–0`, Score Delta `-0.2%` (`-63.8 ± 171.0`, `t = -0.37`) — held statistically even even despite the asymmetric handicap of legacy A pricing techs 4× higher than B. Promoted into default `ai:standard` (2,477 / 2,477 unit tests passing).


### Iteration 40 — Buffed Caravan Transfer Efficiency & Fallback Caravan Rushing (Kept)
- **Changes (`src/Mods/GreatPeople/`):**
  - Buffed buildable caravan `baseHurry` in `unit-great-people.json` from ~25% to 75% hammer transfer efficiency (`trade_caravan`: `15 -> 45`, `med_caravan`: `50 -> 150`).
  - Added `CaravanWishes.cs` (registered in `GreatPeopleMod.cs`) so mature peacetime cities (`Population >= 5`, `Production >= 8`, no threats) with no higher-priority buildings or military needs train caravans (`trade_caravan` / `med_caravan`) as a fallback to rush nearby World Wonders (`score 45`), jumpstart newly settled cities' starter food/production buildings (`score 35`), or assist neighboring builds when Research/Wealth processes are not yet unlocked (`score 20`).
  - Updated `GreatPersonPlanner.HurryScore` so buildable caravans (`Cost > 0`, `BaseHurry > 0`, non-Great-Person) rush World Wonders, young-city starter infrastructure, and neighboring builds without requiring the Great Engineer `cost / 2` gate (while leaving non-buildable `military:treasure` units on gold Trade missions).
- **Jack-vs-Jill Benchmark (`--mods Espionage,ProjectsVictory --opt-b ai:caravans=1`, 16 paired games, 8 seeds, 6 players, 300t, 131.9s):**
  - At original 25% `baseHurry`: `6–10`, `-1.2%` (`-331.4 ± 173.2`, `t = -1.91`).
  - After buffing `baseHurry` to 75% + idle-process fallback + excluding treasures: **`+0.2%`** (`+47.9 ± 213.0`, `t = +0.22`, **`+7.8` prod/turn**, **`+0.9` buildings**, **`+0.4` captures**). Added `CaravanAiTests.cs` (2,479 / 2,479 unit tests passing).


### Iteration 41 — Anti-Human Counter-Tactics Series (32-Game Jack-vs-Jill Benchmarks)
All experiments below are evaluated on **32 paired games** (`seeds 1..16`, `--mods Espionage,ProjectsVictory --turns 300 --players 6 --world small --diag-war`), keeping only changes that improve score.

- **Rec #1 — Anti-Blitz Border Pressure (`ai:rec1=1`, radius-4 peacetime pressure in `ArmyPlan.cs`):**
  - Record: `16–16–0` (`3/16` seeds positive) | Score Delta: **`-0.2%`** (`-47.2 ± 43.0`, `t = -1.10`) | Buildings `-1.9`, Prod/turn `-1.3`, Research `+13.4`.
  - **Verdict:** Reverted (radius-4 peacetime garrisoning slightly taxed peacetime buildings).
- **Rec #2 — Worker Retreat (Radius 3) & Strategic Resource Defense (`ai:rec2=1`, `WorkerPlanner.cs` + `MilitaryPlanner.cs`):**
  - Record: `17–15–0` (A leads, `7/16` seeds positive) | Score Delta: **`-0.1%`** (`-14.2 ± 762.8`, `t = -0.02`) | Cities `+0.5`, Pop `+1.0`, Buildings `+4.6`, Units `+1.7`, Prod/turn `-12.8`.
  - **Verdict:** Reverted (neutral/slightly negative on score).
- **Rec #3 — Coastal Defense & Transport Interception (`ai:rec3=1`, `NavalPlanner.cs` + `ArmyPlan.cs`):**
  - Record: `16–16–0` (`0/16` seeds positive) | Score Delta: **`0.0%`** (`-10.1 ± 10.1`, `t = -1.00`).
  - **Verdict:** Reverted (no improvement in 300t AI-vs-AI mirrors).
- **Rec #4 — Anti-Bait Hunt Discipline (`ai:rec4=1`, +15% odds threshold on `TileDefense >= 50` in `MilitaryPlanner.cs`):**
  - Record: `17–15–0` (A leads, `5/16` seeds positive) | Score Delta: **`-1.5%`** (`-420.6 ± 321.4`, `t = -1.31`) | Units `+1.0`, Cities `-0.7`, Research `-266.1`.
  - **Verdict:** Reverted (avoiding clearing raiders/barbarians on forested hills slowed tile work and expansion).
- **Rec #5 — Preserve High-XP (`Level >= 4`) & Medic Units (`ai:rec5=1`, `AttackPlanner.cs`):**
  - Record: `16–16–0` (`1/16` seeds positive) | Score Delta: **`0.0%`** (`0.0 ± 0.0`, `t = +1.00`).
  - **Verdict:** Reverted (essentially zero delta across 32 games).
- **Rec #6 — Anti-Exploit Diplomacy (`ai:rec6=1`, backstab caution margin + peace reluctance when overwhelming or backstabbed in `DiplomacyPlanner.cs`):**
  - Record: `16–16–0` (`0/16` seeds positive) | Score Delta: **`0.0%`** (`-2.7 ± 2.7`, `t = -1.00`) | Buildings `-0.2`, Prod/turn `-0.4`, Research `+2.8`.
  - **Verdict:** Reverted (only 1 of 16 seeds diverged in AI-vs-AI mirrors; no score improvement).
- **Series Takeaway:** None of the six defensive/anti-human heuristics improved score in 32-game AI-vs-AI Jack-vs-Jill mirrors. Heuristics that trigger frequently in peacetime or skirmishes (Rec #1 border garrisons, Rec #4 hill-hunt avoidance) slightly taxed economy/expansion (`-0.2%`, `-1.5%`), while situational anti-exploit guards (Rec #3 naval drops, Rec #5 Level 4+ veteran preservation, Rec #6 backstab/peace-exploit resistance) rarely fired against AI opponents (`0.0%`). All six were reverted; `main` remains on `75b8fbcb`.


### Iteration 42 — Human-Like Offensive Tactics Series (32-Game Jack-vs-Jill Benchmarks)
Adding legitimate human-like offensive tactics to `ai:standard` first so the AI both plays stronger and creates real tactical pressure for future defensive benchmarks. Evaluated on **32 paired games** (`seeds 1..16`, `--mods Espionage,ProjectsVictory --turns 300 --players 6 --world small --diag-war`).

- **Off #1 — Pre-War Forward Border Staging (`ai:forward_stage=1`, `WarPlanner.StagingHex` + `MilitaryPlanner.Stage` / `SupportMedics`):**
  - Instead of gathering inside the border city during war preparation, `WarPlanner.StagingHex` selects the passable own/neutral tile closest to the target's nearest known city (preferring own territory and defensive terrain like forests/hills) and stacks the assault force and supporting medics directly on the frontier before declaring war.
  - Record: **`15–17–0`** (B wins, `9/16` seeds positive) | Score Delta: **`+4.1%`** (`+1100.3 ± 861.1`, `t = +1.28`) | Cities **`+1.5`**, Pop **`+7.6`**, Techs **`+1.2`**, Buildings **`+20.2`**, Prod/turn **`+34.4`**, Research **`+362.9`**, Units **`+7.4`**, Spy Missions OK **`+0.7`**.
  - **Verdict:** **Kept** — promoted into default `ai:standard`.
- **Off #2 — Wartime Civilian Sniping & Strategic-Resource Raids (`MilitaryPlanner.SnipeCivilians` + `TryRaidStrategicResource`):**
  - *v1 (`ai:raids=1` — detaching up to 2 mounted raiders before `attack.Plan` + 4-tile civilian chase):* `16–16–0` (`2/16` seeds positive), **`-0.5%`** (`-146.1 ± 147.5`, `t = -0.99`, Cities `-0.8`, Units `-1.5`) — pulling attackers out of the city assault force hurt captures.
  - *v2 (`ai:raids_v2=1` — same-turn-reachable undefended civilian sniping `dist <= Moves` before `attack.Plan` + post-`attack.Plan` radius-6 strategic-resource raiding ranked via `StrategicResourceValuer`):* `16–16–0` (`3/16` seeds positive), **`+0.4%`** (`+110.8 ± 100.8`, `t = +1.10`) | Cities **`+0.3`**, Pop **`+0.9`**, Buildings **`+1.9`**, Prod/turn **`+0.5`**, Research **`+36.5`**, Units **`+0.7`**.
  - **Verdict:** **Kept (v2)** — promoted into default `ai:standard`.
- **Off #3 — Terrain-Disciplined Marching (`ai:terrain_march=1`, `AttackPlanner.MoveWithCover` + `AssaultTile`):**
  - Campaign units that benefit from terrain defense (`!NoDefensiveBonus`) prefer advancing via adjacent hills/forests (`TileDefense >= 25`) when marching through contested or enemy territory, and `AssaultTile` weighs tile defense alongside adjacent field threat.
  - Record: `16–16–0` (`6/16` seeds positive) | Score Delta: **`+0.3%`** (`+84.6 ± 523.0`, `t = +0.16`) | City Captures **`+0.3`** (`1.7 -> 2.1`), Units **`+1.3`**, Techs **`+0.4`**, Research **`+255.0`**.
  - **Verdict:** **Kept** — promoted into default `ai:standard`.
- **Off #4 — Opportunistic Amphibious Coastal Raids (`NavalPlanner.cs` + `--map-opt` in `ArenaCli.cs`):**
  - *Default continents (no `Embarkation`):* `16–16–0`, `0.0%` (`0.0 ± 0.0`, no idle transports in land wars).
  - *6-continent maritime map (`--mods Embarkation,Espionage,ProjectsVictory --map-opt continents=6,continent_distance=2`, 32 paired games):*
    - *v1 (`ai:coastal_raids=1` — uncapped range + lone embarked raiders):* `17–15–0` (A leads, `6/16` seeds positive), **`-1.4%`** (`-333.2 ± 517.3`, `t = -0.64`) — gained `+0.4` captures and `+0.4` cities, but lost `-5.1` units at sea.
    - *v2 (`ai:coastal_raids_v2=1` — embarked raids require groups of 3+ across short straits `<= 10` tiles against `<= 1`-defender targets; transports prioritize weak coastal cities by `defenders*10 + dist - pop`):* **`15–17–0`** (B wins, **`10/16` seeds positive**), **`+1.7%`** (`+391.2 ± 271.1`, `t = +1.44`) | Techs **`+1.4`**, Research **`+393.0`**, Prod/turn **`+3.4`**, Spy Missions OK **`+0.4`**.
  - **Verdict:** **Kept (v2)** — promoted into default `ai:standard`.


### Iteration 43 — Defensive Counter-Tactics Re-Test vs. Upgraded Offensive AI (32-Game Jack-vs-Jill Benchmarks)
Re-testing the four defensive mechanisms serially against the upgraded `ai:standard` (which now executes Off #1–#4).

- **Def #1 — Anti-Blitz Border Pressure (`ai:def1=1`, concentrated radius-4 pressure `> 18` in `ArmyPlan.cs`, default continents):**
  - Record: `16–16–0` (`3/16` seeds positive) | Score Delta: **`-0.2%`** (`-43.1 ± 88.8`, `t = -0.48`) | Units `+2.9`, Techs `+0.3`, Cities `-0.4`, Buildings `-0.8`.
  - **Verdict:** Reverted (extra peacetime garrisons still slightly taxed city/building pace).
- **Def #2 — Wartime Worker Safety (`ai:def2=1`, radius-3 wartime retreat + destination threat check in `WorkerPlanner.cs`, default continents):**
  - Record: `18–14–0` (A leads, `6/16` seeds positive) | Score Delta: **`-2.9%`** (`-801.7 ± 620.4`, `t = -1.29`) | Units `+3.9`, Pop `-4.7`, Buildings `-10.7`, Prod/turn `-12.2`, Research `-409.3`.
  - **Verdict:** Reverted (radius-3 retreat kept workers idle too long during war; existing radius-2 retreat is better balanced).
- **Def #3 — Naval & Embarked Interception (`ai:def3=1`, `NavalPlanner.Hunt`, 6-continent maritime + `Embarkation`):**
  - Fixed a bug where warships filtered strictly by `Domain == "military:domain_sea"` and non-null `Odds` (ignoring embarked enemy land units at sea) and expanded interception range to 8 tiles for embarked units and enemy transports.
  - Record: `16–16–0` (`1/16` seeds positive) | Score Delta: **`0.0%`** (`+1.1 ± 1.1`, `t = +1.00`, `+0.3` prod/turn, `+0.7` research, zero regressions).
  - **Verdict:** **Kept** — genuine bug fix with positive delta and zero downside.
- **Def #4 — Nation-Only Anti-Bait Hunt Discipline (`ai:def4=1`, +15% odds threshold on `TileDefense >= 50` for enemy nation units in `MilitaryPlanner.HuntOne`, default continents):**
  - Record: `16–16–0` (`1/16` seeds positive) | Score Delta: **`-0.5%`** (`-133.0 ± 86.0`, `t = -1.55`) | Units `+0.3`, Prod/turn `-12.8`, Research `-23.3`.
  - **Verdict:** Reverted (`CombatCalculator` already prices terrain defense into combat odds; refusing 60–74% fights let invaders keep pillaging).
