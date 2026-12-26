# Map Models

Every improvement and resource that has a map model, whether it has been rebuilt, and
whether its size is right. Most rebuilt ones followed
[workflow A](MESH-WORKFLOW.md#a-concept-to-blender): an image model draws designs, the
developer picks one, it is built in code, and the developer approves it in the game.
Some resources were built without a concept picture, and are listed apart.

```sh
mise run art:models-remaining        # what is in work and what is not started
mise run art:model-sizes -- --over   # what is over a size limit
mise run art:model-sizes -- --write  # measure every model and fill in "Size check"
```

Both commands read the tables: keep the id in backquotes. They fail when a model has no
row, and the second also when a "Size check" is out of date.

**Status** is one of these. Set it in the commit that changes it.

- **Done**: the developer has approved the model. What is wanted later may follow.
- **In work**: being built or changed now, and what is being changed.
- **Not started**: still the old model.

**Size check** is written by the command. "High" is the bulk height, which 90% of the
model's area stays below, seen from above; "wide" is how far from the tile's middle 95%
of that area lies. One steeple or fence post so does not count. The tile's nearest edge
is 0.87 from its middle, and a soldier is 0.94 tall.

- Improvements and minerals: at most **0.45 high and 0.80 wide**.
- Towers (windmill, windfarm, windtrap, well, groundwater well, forest preserve): the
  tallest point at most 0.94, and 0.80 wide.
- "Accepted": over a limit, but approved as it is (`ACCEPTED` in
  `tools/art/model_sizes.py`).
- "By eye": models on water, plants, animals and sites, which have no fixed limit.

"Finished" is the day the model last changed or was approved.

## Improvements built from a concept

"Group" is the group that builds the model:
`mise run art:improvements-blender -- --group NAME`.

| Improvement                       | Id                                            | Concepts                                                                  | Group         | Finished   | Size check                                            | Status |
| --------------------------------- | --------------------------------------------- | ------------------------------------------------------------------------- | ------------- | ---------- | ----------------------------------------------------- | ------ |
| Aquatic Forcefield                | `improvement_improvement_sea_fort`            | [concepts](resource-concepts/improvement_improvement_sea_fort)            | `water`       | 2026-12-23 | by eye                                                | Done   |
| Bunker                            | `improvement_improvement_bunker`              | [concepts](resource-concepts/improvement_improvement_bunker)              | `military`    | 2026-12-23 | OK: 0.33 high, 0.79 wide                              | Done   |
| Camp                              | `improvement_improvement_camp`                | [concepts](resource-concepts/improvement_improvement_camp)                | `forestry`    | 2026-12-22 | OK: 0.29 high, 0.77 wide                              | Done   |
| City Ruins, ancient to industrial | `city_ruins`                                  | [concepts](resource-concepts/city_ruins)                                  | `landmarks`   | 2026-12-23 | OK: 0.40 high, 0.78 wide                              | Done   |
| City Ruins, modern and later      | `city_ruins_arcology`                         | [concepts](resource-concepts/city_ruins_arcology)                         | `landmarks`   | 2026-12-23 | OK: 0.42 high, 0.76 wide                              | Done   |
| Climate Farm                      | `improvement_improvement_climate_farm`        | [concepts](resource-concepts/improvement_improvement_climate_farm)        | `industry`    | 2026-12-23 | **too wide**: 0.33 high, 0.83 wide                    | Done   |
| Cottage                           | `improvement_improvement_cottage`             | [concepts](resource-concepts/improvement_improvement_cottage)             | `settlements` | 2026-12-23 | OK: 0.36 high, 0.62 wide                              | Done   |
| Dig Site                          | `improvement_improvement_exploretemple`       | [concepts](resource-concepts/improvement_improvement_exploretemple)       | `landmarks`   | 2026-12-23 | **too tall**: 0.53 high, 0.77 wide                    | Done   |
| Extraction Facility               | `improvement_improvement_extraction_facility` | [concepts](resource-concepts/improvement_improvement_extraction_facility) | `water`       | 2026-12-23 | by eye                                                | Done   |
| Farm                              | `improvement_improvement_farm`                | [concepts](resource-concepts/improvement_improvement_farm)                | `farming`     | 2026-12-22 | OK: 0.32 high, 0.73 wide                              | Done   |
| Fishing Boats                     | `improvement_improvement_fishing_boats`       | [concepts](resource-concepts/improvement_improvement_fishing_boats)       | `water`       | 2026-12-23 | by eye                                                | Done   |
| Forest Preserve                   | `improvement_improvement_forest_preserve`     | [concepts](resource-concepts/improvement_improvement_forest_preserve)     | `forestry`    | 2026-12-23 | **too wide**: tower 0.93 high, 0.84 wide              | Done   |
| Geothermal Factory                | `improvement_improvement_geothermal_borehole` | [concepts](resource-concepts/improvement_improvement_geothermal_borehole) | `industry`    | 2026-12-22 | accepted, too wide: 0.31 high, 0.85 wide              | Done   |
| Groundwater Well                  | `improvement_improvement_groundwater_well`    | [concepts](resource-concepts/improvement_improvement_groundwater_well)    | `industry`    | 2026-12-23 | OK: tower 0.76 high, 0.73 wide                        | Done   |
| Hamlet                            | `improvement_improvement_hamlet`              | [concepts](resource-concepts/improvement_improvement_hamlet)              | `settlements` | 2026-12-23 | OK: 0.40 high, 0.77 wide                              | Done   |
| Hybrid Forest                     | `improvement_improvement_hybrid_forest`       | [concepts](resource-concepts/improvement_improvement_hybrid_forest)       | `forestry`    | 2026-12-23 | OK: 0.37 high, 0.79 wide                              | Done   |
| Industrial Complex                | `improvement_improvement_5factory`            | [concepts](resource-concepts/improvement_improvement_5factory)            | `industry`    | 2026-12-23 | **too tall and too wide**: 0.46 high, 0.86 wide       | Done   |
| Industry                          | `improvement_improvement_3factory`            | [concepts](resource-concepts/improvement_improvement_3factory)            | `industry`    | 2026-12-23 | **too wide**: 0.42 high, 0.84 wide                    | Done   |
| Jungle Camp                       | `improvement_improvement_jungle_camp`         | [concepts](resource-concepts/improvement_improvement_jungle_camp)         | `forestry`    | 2026-12-23 | OK: 0.44 high, 0.64 wide                              | Done   |
| Lumbermill                        | `improvement_improvement_lumbermill`          | [concepts](resource-concepts/improvement_improvement_lumbermill)          | `forestry`    | 2026-12-23 | OK: 0.45 high, 0.72 wide                              | Done   |
| Mine                              | `improvement_improvement_mine`                | [concepts](resource-concepts/improvement_improvement_mine)                | `extraction`  | 2026-12-22 | OK: 0.41 high, 0.79 wide                              | Done   |
| Modern Mine                       | `improvement_improvement_modern_mine`         | [concepts](resource-concepts/improvement_improvement_modern_mine)         | `extraction`  | 2026-12-22 | **too wide**: 0.32 high, 0.83 wide                    | Done   |
| Offshore Platform                 | `improvement_improvement_offshore_platform`   | [concepts](resource-concepts/improvement_improvement_offshore_platform)   | `water`       | 2026-12-23 | by eye                                                | Done   |
| Orchard                           | `improvement_improvement_apple_farm`          | [concepts](resource-concepts/improvement_improvement_apple_farm)          | `farming`     | 2026-12-22 | **too wide**: 0.27 high, 0.81 wide                    | Done   |
| Pasture                           | `improvement_improvement_pasture`             | [concepts](resource-concepts/improvement_improvement_pasture)             | `farming`     | 2026-12-22 | OK: 0.31 high, 0.77 wide                              | Done   |
| Plantation                        | `improvement_improvement_plantation`          | [concepts](resource-concepts/improvement_improvement_plantation)          | `farming`     | 2026-12-22 | **too tall**: 0.64 high, 0.72 wide                    | Done   |
| Quarry                            | `improvement_improvement_quarry`              | [concepts](resource-concepts/improvement_improvement_quarry)              | `extraction`  | 2026-12-22 | accepted, too wide: 0.36 high, 0.82 wide              | Done   |
| Shaft Mine                        | `improvement_improvement_shaft_mine`          | [concepts](resource-concepts/improvement_improvement_shaft_mine)          | `extraction`  | 2026-12-22 | **too tall and too wide**: 0.75 high, 0.84 wide       | Done   |
| Submerged Town                    | `improvement_improvement_submerged_town`      | [concepts](resource-concepts/improvement_improvement_submerged_town)      | `water`       | 2026-12-25 | by eye                                                | Done   |
| Town                              | `improvement_improvement_town`                | [concepts](resource-concepts/improvement_improvement_town)                | `settlements` | 2026-12-23 | OK: 0.42 high, 0.74 wide                              | Done   |
| Tribal Village                    | `goody_hut`                                   | [concepts](resource-concepts/goody_hut)                                   | `landmarks`   | 2026-12-23 | OK: 0.28 high, 0.60 wide                              | Done   |
| Village                           | `improvement_improvement_village`             | [concepts](resource-concepts/improvement_improvement_village)             | `settlements` | 2026-12-23 | **too wide**: 0.43 high, 0.81 wide                    | Done   |
| Watermill                         | `improvement_improvement_watermill`           | [concepts](resource-concepts/improvement_improvement_watermill)           | `industry`    | 2026-12-23 | OK: 0.45 high, 0.34 wide                              | Done   |
| Well                              | `improvement_improvement_well`                | [concepts](resource-concepts/improvement_improvement_well)                | `industry`    | 2026-12-22 | OK: tower 0.65 high, 0.62 wide                        | Done   |
| Whaling Boats                     | `improvement_improvement_whaling_boats`       | [concepts](resource-concepts/improvement_improvement_whaling_boats)       | `water`       | 2026-12-23 | by eye                                                | Done   |
| Windfarm                          | `improvement_improvement_desertwindmill`      | [concepts](resource-concepts/improvement_improvement_desertwindmill)      | `industry`    | 2026-12-23 | **too tall and too wide**: tower 1.41 high, 0.81 wide | Done   |
| Windmill                          | `improvement_improvement_windmill`            | [concepts](resource-concepts/improvement_improvement_windmill)            | `industry`    | 2026-12-23 | **too tall**: tower 1.05 high, 0.63 wide              | Done   |
| Windtrap                          | `improvement_improvement_windtrap`            | [concepts](resource-concepts/improvement_improvement_windtrap)            | `industry`    | 2026-12-23 | OK: tower 0.92 high, 0.73 wide                        | Done   |
| Winery                            | `improvement_improvement_winery`              | [concepts](resource-concepts/improvement_improvement_winery)              | `farming`     | 2026-12-22 | OK: 0.31 high, 0.79 wide                              | Done   |
| Woodcutter                        | `improvement_improvement_woodcutter`          | [concepts](resource-concepts/improvement_improvement_woodcutter)          | `forestry`    | 2026-12-23 | OK: 0.35 high, 0.75 wide                              | Done   |
| Workshop                          | `improvement_improvement_workshop`            | [concepts](resource-concepts/improvement_improvement_workshop)            | `industry`    | 2026-12-23 | OK: 0.36 high, 0.78 wide                              | Done   |

## Improvements kept as they were

The developer turned down new concepts for these and approved the model they had, with
small changes at most.

| Improvement    | Id                                      | Group            | Finished   | Size check                                            | Status |
| -------------- | --------------------------------------- | ---------------- | ---------- | ----------------------------------------------------- | ------ |
| Command Center | `improvement_improvement_future_bunker` | `command_center` | 2026-12-23 | accepted, too tall and too wide: 0.53 high, 0.84 wide | Done   |
| Fort           | `improvement_improvement_fort`          | `military`       | 2026-12-23 | OK: 0.42 high, 0.71 wide                              | Done   |

## Improvements not finished

These still have their old models. When one is finished, move its row to the table above
and give it its concepts and date.

| Improvement | Id  | Group | Size check | Status |
| ----------- | --- | ----- | ---------- | ------ |

## Resources built from a concept

"Module" is the file or folder in `tools/art/resources` that builds the model:
`mise run art:resources -- --only ID`. The nine common minerals share one design, and so
one folder of concepts. No picture was drawn of the gems: they are uranium's crystals in
other colours.

| Resource     | Id         | Concepts                               | Module      | Finished   | Size check               | Status |
| ------------ | ---------- | -------------------------------------- | ----------- | ---------- | ------------------------ | ------ |
| Bauxite      | `bauxite`  | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.41 high, 0.52 wide | Done   |
| Coal         | `coal`     | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.41 high, 0.53 wide | Done   |
| Coffee       | `coffee`   | [concepts](resource-concepts/coffee)   | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Copper       | `copper`   | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.39 high, 0.53 wide | Done   |
| Corn         | `corn`     | [concepts](resource-concepts/corn)     | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Cotton       | `cotton`   | [concepts](resource-concepts/cotton)   | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Cow          | `cow`      | [concepts](resource-concepts/cow)      | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Deer         | `deer`     | [concepts](resource-concepts/deer)     | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Dye (indigo) | `dye`      | [concepts](resource-concepts/dye)      | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Fur          | `fur`      | [concepts](resource-concepts/fur)      | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Gems         | `gems`     | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.40 high, 0.52 wide | Done   |
| Gold         | `gold`     | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.44 high, 0.54 wide | Done   |
| Hemp         | `cannabis` | [concepts](resource-concepts/cannabis) | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Horse        | `horse`    | [concepts](resource-concepts/horse)    | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Iron         | `iron`     | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.42 high, 0.54 wide | Done   |
| Ivory        | `ivory`    | [concepts](resource-concepts/ivory)    | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Lead         | `lead`     | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.43 high, 0.55 wide | Done   |
| Pig          | `pig`      | [concepts](resource-concepts/pig)      | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Potatoes     | `potato`   | [concepts](resource-concepts/potato)   | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Salt         | `salt`     | [concepts](resource-concepts/salt)     | `salt`      | 2026-12-23 | by eye                   | Done   |
| Sheep        | `sheep`    | [concepts](resource-concepts/sheep)    | `beasts`    | 2026-12-22 | by eye                   | Done   |
| Silver       | `silver`   | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.41 high, 0.55 wide | Done   |
| Spices       | `spices`   | [concepts](resource-concepts/spices)   | `plants`    | 2026-12-22 | by eye                   | Done   |
| Sugar        | `sugar`    | [concepts](resource-concepts/sugar)    | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Tea          | `tea`      | [concepts](resource-concepts/tea)      | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Tobacco      | `tobacco`  | [concepts](resource-concepts/tobacco)  | `tallcrops` | 2026-12-22 | by eye                   | Done   |
| Uranium      | `uranium`  | [concepts](resource-concepts/minerals) | `minerals`  | 2026-12-23 | OK: 0.44 high, 0.54 wide | Done   |
| Wine         | `wine`     | [concepts](resource-concepts/wine)     | `plants`    | 2026-12-22 | by eye                   | Done   |

## Resources built without a concept

These models are new too, but no concept was drawn for them. If one is to be improved,
start it at step 1 of the workflow, and move its row to the table above when it is
finished.

| Resource          | Id              | Module     | Finished   | Size check               | Status                     |
| ----------------- | --------------- | ---------- | ---------- | ------------------------ | -------------------------- |
| Ancient Relics    | `ancienttemple` | `sites`    | 2026-12-21 | by eye                   | Done                       |
| Apple             | `apple`         | `plants`   | 2026-12-22 | by eye                   | Done                       |
| Banana            | `banana`        | `plants`   | 2026-12-22 | by eye                   | Done                       |
| Clam              | `clam`          | `sea`      | 2026-12-21 | by eye                   | Done                       |
| Crab              | `crab`          | `sea`      | 2026-12-21 | by eye                   | Done                       |
| Fish              | `fish`          | `sea`      | 2026-12-21 | by eye                   | Done                       |
| Fossils           | `fossils`       | `sites`    | 2026-12-21 | by eye                   | Done                       |
| Geothermal Energy | `thermal_vent`  | `sites`    | 2026-12-21 | by eye                   | Done                       |
| Incense           | `incense`       | `groves`   | 2026-12-22 | by eye                   | Done                       |
| Lemons            | `lemon`         | `plants`   | 2026-12-22 | by eye                   | Done                       |
| Marble            | `marble`        | `minerals` | 2026-12-22 | OK: 0.34 high, 0.71 wide | Done                       |
| Methane Ice       | `methane`       | `sites`    | 2026-12-21 | by eye                   | Done                       |
| Obsidian          | `obsidian`      | `minerals` | 2026-12-22 | OK: 0.40 high, 0.45 wide | Done                       |
| Oil               | `oil`           | `sites`    | 2026-12-21 | by eye                   | Done                       |
| Olives            | `olives`        | `plants`   | 2026-12-22 | by eye                   | Done                       |
| Pearls            | `pearls`        | `sea`      | 2026-12-21 | by eye                   | Done                       |
| Rice              | `rice`          | `crops`    | 2026-12-22 | by eye                   | Done                       |
| Rubber            | `rubber`        | `groves`   | 2026-12-22 | by eye                   | Done                       |
| Shrimp            | `shrimp`        | `sea`      | 2026-12-21 | by eye                   | Done                       |
| Silk              | `silk`          | `groves`   | 2026-12-22 | by eye                   | Done                       |
| Stone             | `stone`         | `minerals` | 2026-12-21 | OK: 0.40 high, 0.71 wide | Done                       |
| Whale             | `whale`         | `sea`      | 2026-12-23 | by eye                   | Done; to be improved later |
| Wheat             | `wheat`         | `crops`    | 2026-12-22 | by eye                   | Done                       |
