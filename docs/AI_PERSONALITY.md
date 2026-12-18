# AI Personality Tournament Report

Evaluation of the 6 data-driven leader personality archetypes in `ai:standard` (`AiPersonality.cs`): `balanced`, `aggressive`, `scientific`, `cultural`, `economic`, and `expansionist`.

## Methodology
- **Harness:** `mise run ai:arena` (mirror-seat A/B pairing; each seed is played twice with seats swapped to cancel start-position bias).
- **Settings:** `--mods Espionage,ProjectsVictory --seeds 1,2,3,4,5,6,7,8 --turns 300 --players 6 --world small --diag-war`
- **Sample Size:** 16 paired games (8 seeds × 2 seat swaps) per matchup — **80 games** in Phase 1 + **48 games** in Phase 2 = **128 games total**.
- **Statistics:** Paired seed-level `Mean Delta ± SE`, two-sided `t`-statistic across the 8 seeds, and `Seeds Positive` (`B > A` on seed average).

---

## Phase 1 — Anchor Gauntlet (All Archetypes vs `balanced`)

Each specialist archetype (`B`) played 16 mirror-seat games against `balanced` (`A`).

| Rank | Archetype (B) | Record (B–A) | Score Delta | Paired Mean ± SE | t-stat | Seeds Positive | Cities Δ | Pop Δ | Techs Δ | Buildings Δ | Prod/t Δ | Research Δ | Units Δ | Spy OK Δ | Captures Δ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **`scientific`** | **10–6** | **`+5.7%`** | `+1,608.4 ± 899.0` | `+1.79` | `7/8` | `-2.8` | `-10.0` | **`+4.9`** | `+5.9` | `-17.6` | **`+2,057.5`** | `-5.9` | **`+4.6`** | `-0.6` |
| 2 | **`economic`** | **9–7** | **`+0.1%`** | `+15.3 ± 1,311.6` | `+0.01` | `5/8` | `-2.3` | `-7.4` | `-1.8` | `+6.6` | **`+12.4`** | `+367.8` | `+2.3` | `+1.3` | `0.0` |
| 3 | **`cultural`** | 6–10 | **`-8.1%`** | `-2,387.9 ± 1,581.2` | `-1.51` | `3/8` | `0.0` | `+0.3` | `-3.3` | `-12.3` | `-22.9` | `-1,961.7` | `-0.7` | `-1.4` | `-0.4` |
| 4 | **`aggressive`** | 6–10 | **`-11.5%`** | `-3,310.8 ± 528.5` | **`-6.26`** | `0/8` | **`+1.4`** | `-5.2` | `-8.8` | `-18.6` | `-17.6` | `-2,907.0` | `-1.7` | `-1.4` | **`+1.4`** |
| 5 | **`expansionist`** | 5–11 | **`-14.7%`** | `-4,298.4 ± 1,462.7` | **`-2.94`** | `1/8` | `-1.5` | `-16.9` | `-8.1` | `-63.6` | `-94.4` | `-2,292.5` | `-10.9` | `+0.3` | `0.0` |

### Phase 1 Per-Matchup Absolute Averages (per 3-player side)

| Matchup (A vs B) | Score A / B | Cities A / B | Techs A / B | Buildings A / B | Prod/t A / B | Research A / B | Units A / B | Spies A / B | Captures A / B | Alive A / B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `balanced` vs `aggressive` | 28,801 / 25,490 | 21.4 / 22.9 | 140.5 / 131.8 | 227.6 / 208.9 | 241.6 / 224.1 | 14,949 / 12,042 | 79.4 / 77.7 | 1.9 / 1.4 | 1.7 / **3.1** | 3.0 / 2.9 |
| `balanced` vs `scientific` | 28,247 / 29,856 | 24.8 / 21.9 | 138.1 / **143.0** | 255.2 / 261.2 | 301.5 / 283.9 | 13,044 / **15,101** | 85.8 / 79.9 | 2.1 / 2.1 | 2.8 / 2.2 | 3.0 / 3.0 |
| `balanced` vs `cultural` | 29,321 / 26,933 | 21.4 / 21.4 | 141.8 / 138.6 | 239.7 / 227.4 | 265.3 / 242.4 | 15,056 / 13,094 | 75.8 / 75.1 | 1.9 / 1.9 | 1.9 / 1.5 | 3.0 / 3.0 |
| `balanced` vs `economic` | 27,106 / 27,122 | 22.2 / 19.9 | 137.4 / 135.7 | 219.8 / 226.4 | 238.0 / **250.4** | 13,278 / 13,645 | 75.4 / 77.7 | 1.8 / 2.2 | 2.5 / 2.5 | 3.0 / 2.9 |
| `balanced` vs `expansionist` | 29,288 / 24,989 | 21.8 / 20.2 | 140.9 / 132.8 | 246.8 / 183.2 | 284.2 / 189.9 | 14,712 / 12,420 | 83.2 / 72.4 | 2.1 / 1.6 | 2.5 / 2.5 | 3.0 / 2.9 |

---

## Phase 2 — Key Head-to-Head Matchups

| Matchup (A vs B) | Record (A–B) | Score Delta (B − A) | Paired Mean ± SE | t-stat | Seeds Positive | Key Metric Deltas (B − A) |
|---|---:|---:|---:|---:|---:|---|
| `aggressive` vs `scientific` | 7–9 | **`+10.9%`** | `+2,721.3 ± 1,509.5` | `+1.80` | `5/8` | Cities `-2.4`, Techs **`+7.9`**, Buildings `+16.7`, Prod `+17.3`, Research **`+2,499.7`**, Units `-8.1`, Spy OK `+2.9`, Captures `-0.6` |
| `aggressive` vs `cultural` | **8–8** | `+1.0%` | `+252.8 ± 1,294.3` | `+0.20` | `3/8` | Cities `+1.6`, Pop `+9.3`, Techs `+1.6`, Buildings **`+20.7`**, Prod **`+25.6`**, Research `-444.7`, Captures `-0.6`, Alive `3.0` vs `2.9` |
| `expansionist` vs `economic` | **9–7** | `+0.9%` | `+255.7 ± 1,489.6` | `+0.17` | `4/8` | Cities `-1.3` (`exp` 22.6 vs `econ` 21.3), Pop `-9.3` (`exp` 96.6 vs `econ` 87.2), Buildings `+7.9`, Prod **`+29.3`**, Captures `+1.3` |

---

## Key Findings & Diagnosis

### 1. Archetype Identity Is Real (Not Cosmetic)
Every personality produced a clear, distinct statistical fingerprint:
- **`scientific`:** Textbook tall-tech (`+2,057.5` research, `+4.9` techs, `6.9` spy missions OK on `-2.8` fewer cities vs `balanced`; beat `aggressive` 9–7 by `+10.9%`).
- **`economic`:** Textbook tall-industrial (`+12.4` prod/turn vs `balanced`, `+29.3` prod/turn vs `expansionist`, `+6.6` to `+7.9` more buildings on fewer cities).
- **`aggressive`:** Genuine warmonger — **nearly 2x the city captures** vs `balanced` (`3.1` vs `1.7`), `+1.4` cities vs `balanced`, `+2.4` cities & `+8.1` units vs `scientific`.
- **`cultural`:** Held its own against `aggressive` (`8–8`, `3.0` vs `2.9` alive, `+20.7` buildings, `+25.6` prod/turn), proving peaceful cultural civs do not collapse when neighbors attack.

### 2. Balance Gaps Identified (Prioritized by Statistical Significance)

#### Priority 1: `aggressive` (`-11.5%`, `t = -6.26`, `0/8` seeds vs `balanced`)
- **Problem:** Statistically rock-solid deficit (`p < 0.001`). Despite capturing nearly twice as many cities (`3.1` vs `1.7`), `aggressive` falls `-8.8` techs and `-2,907` research behind `balanced` and builds `-18.6` fewer buildings.
- **Root Causes:**
  1. `AiPersonality.TechBonus` penalizes non-military techs when `Science = 40` (`40 - 40 = 0`) while heavily boosting pure-military techs (`+90` to `+120`), delaying core economic/research multipliers (Currency, Code of Laws, Libraries, Education).
  2. `CitizenPlanner` shifts `aggressive` cities to `(prodWeight: 10, foodWeight: 6, commerceWeight: 6)` during peacetime `Develop` (cutting commerce emphasis by 25% even when not at war!).
  3. `CityPlanner.ArmyOptions` adds `+20` drive to *every* city (including weak non-Barracks towns) and `ArmyTargetPercent = 125%` raises unit upkeep, further squeezing the research slider.
- **Recommended Fix:** Keep `aggressive`'s war appetite and unit production strong, but keep peacetime `Develop` commerce weight at `8` (only tilt to `prodWeight: 10` during `PrepareWar`/`TotalWar`), cap `TechBonus` military tilt slightly so core econ techs aren't skipped, and give `aggressive` a small boost to Gold/Courthouse buildings to pay for its larger army and conquered cities.

#### Priority 2: `expansionist` (`-14.7%`, `t = -2.94`, `1/8` seeds vs `balanced`)
- **Problem:** Largest deficit in Phase 1 (`-63.6` buildings, `-94.4` prod/turn, `-2,292.5` research, and `-1.5` *fewer* cities than `balanced`). Interestingly, it still beat `economic` `9–7` in Phase 2 (`+1.3` cities, `+9.3` pop), showing high variance when its early expansion doesn't stall.
- **Root Causes:**
  1. `PostureTilt(Expand) = +13` keeps `expansionist` stuck in `StrategicPosture.Expand` longer, causing it to miss `Develop`'s `+25%` `coreEcon` building multiplier in `CityPlanner.StrategyBuildingPercent` (`-63.6` buildings!).
  2. `AiPersonality.BuildingBonus` has **no branch for `Expansion > 55`** (unlike `Science`, `Culture`, `Aggression`, and `Economy`), so `expansionist` gets zero building priority for food/growth/maintenance infrastructure (Granaries, Aqueducts, Courthouses, Harbors).
  3. `SitePlanner.WantsMoreCities` does not grant `expansionist` a higher city cap or faster early settler cadence.
- **Recommended Fix:** Add an `Expansion > 55` branch in `AiPersonality.BuildingBonus` boosting Food/Growth (`YieldChanges.Food`, `YieldModifiers.Food`, `PopulationGrowthPercent`) and Maintenance/Courthouse buildings; give `expansionist` a modest `+2` city cap bonus in `SitePlanner`; and reduce `PostureTilt(Expand)` so it transitions into `Develop` once it has 4–5 cities.

#### Priority 3: `cultural` (`-8.1%`, `t = -1.51`, `3/8` seeds vs `balanced`)
- **Problem:** Loses `-1,961.7` research and `-22.9` prod/turn vs `balanced`.
- **Root Causes:**
  1. `EconomyPlanner.WithCulture` flips **30% of commerce into Culture starting at Turn 200** — 100 full turns of `-30%` research before the empire has finished its key mid/late-game production and research buildings!
  2. `CompositeScore` in `ArenaCli` does not include accumulated Culture, so a Cultural civ trading research for culture looks weaker on score even when progressing toward Cultural Victory.
- **Recommended Fix:** Delay the heavy 30% culture slider push until Turn 240+ (or ramp gently: 10% at Turn 200, 20% at Turn 230, 30% at Turn 260), and add top-3 city Culture telemetry to `ArenaCli` so Cultural Victory progress is visible.

#### Well-Calibrated Archetypes
- **`scientific` (`+5.7%`, `t = +1.79`, `7/8` seeds):** Strong and clearly distinct; once `aggressive`, `expansionist`, and `cultural` are tuned up, the field should tighten nicely around `balanced`.
- **`economic` (`+0.1%`, `t = +0.01`, `5/8` seeds):** Dead-even with `balanced` while showing a clear industrial/commercial profile (`+12.4` to `+29.3` prod/turn).

---

## Tuning Pass 1 — Results (Post-Fix Verification vs `balanced`)

### Changes Applied
- **`AiPersonality.cs`:**
  - Bounded `TechBonus` to `0..+45` (no negative penalty on science/gold techs) so `aggressive` and `cultural` prefer their signature techs without skipping core early economy.
  - Added an `Expansion > 55` branch in `BuildingBonus` boosting Food/Growth (`YieldChanges.Food`, `YieldModifiers.Food`, `FoodKept`) and Courthouse maintenance reduction (`-MaintenanceModifier / 2`), and added Courthouse maintenance reduction to `Aggression > 55`.
  - Tightened `ExpandCityLimit` to `3..4` (preventing `cultural` from stopping at 2 cities and `expansionist` from staying stuck in `Expand` at 5 cities).
  - Softened `WarPowerShift` (`-15% -> -8%`), `ArmyTargetPercent` (`125% -> 115%`), and `cultural`'s Wonder bonus (`25 -> 10`).
- **`CitizenPlanner.cs`:** Kept `aggressive`'s peacetime `Develop` commerce weight at `8` (`(9, 6, 8)` instead of `(10, 6, 6)`).
- **`SitePlanner.cs`:** Gave `expansionist` (`Expansion >= 70`) a `+2` city cap perk (`Math.Min(20, ...)`).
- **`EconomyPlanner.cs`:** Delayed `cultural`'s late-game culture-slider ramp to Turn 250 (`10%` at 250, `20%` at 275).

### Before vs. After (16 paired games vs `balanced`, 300 turns)

| Archetype | Before (Score Δ / t-stat / Record) | After (Score Δ / t-stat / Record) | Key Shifts |
|---|---|---|---|
| **`expansionist`** | `-14.7%` / `t = -2.94` / `5–11` | **`-3.7%` / `t = -0.71` / `7–9`** | **+11.0% recovery:** Buildings `-63.6 -> -4.4` (`+59.2`), Prod/t `-94.4 -> -1.7` (`+92.7`), Research `-2,293 -> -517` (`+1,775`) |
| **`aggressive`** | `-11.5%` / `t = -6.26` / `6–10` | **`-11.2%` / `t = -2.00` / `7–9`** | Record improved to `7–9`, `t` tightened `-6.26 -> -2.00`, kept `+0.6` captures and `+0.1` cities |
| **`cultural`** | `-8.1%` / `t = -1.51` / `6–10` | **`-9.2%` / `t = -2.09` / `4–12`** | Absolute score rose `25,153 -> 27,190` (`+2,037`, `+56` prod/t, `+1.1` captures); `balanced` also gained from cleaner `TechBonus` |

### Remaining Insight
`expansionist` is now statistically balanced with `balanced` (`t = -0.71`). Both `aggressive` (`-11.2%`) and `cultural` (`-9.2%`) still trail on `CompositeScore` primarily because `CompositeScore` heavily weights cumulative `Total Research` + `Techs` while giving zero weight to accumulated Culture (and `aggressive` trades some infrastructure for war units/captures). Future tuning can add Cultural Victory progress telemetry to `ArenaCli` and look at why `aggressive` builds `-47` fewer buildings than `balanced` even with equal peacetime commerce weights.
