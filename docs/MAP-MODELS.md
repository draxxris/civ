# Map Models

The improvements and resources whose map model has been rebuilt. Most followed
[workflow A](MESH-WORKFLOW.md#a-concept-to-blender): an image model draws designs, the developer
picks one, it is built in code, and the developer approves it in the game. Some resources were
built without a concept picture, and are listed apart.

To see which ones remain:

```sh
mise run art:models-remaining
```

The command compares the tables below with the improvements and resources in the game's data that
have a model. The remaining ones are not listed here, so that the list cannot go out of date.

**Add a row in the commit that finishes a model**, once the developer has approved it. A concept
alone is not enough: the command marks those "concepts drawn". Keep the id in backquotes in the
second column, because the command reads it. "Finished" is the day the model last changed or was
approved.

## Improvements built from a concept

"Group" is the group that builds the model: `mise run art:improvements-blender -- --group NAME`.

| Improvement | Id | Concepts | Group | Finished |
| --- | --- | --- | --- | --- |
| Camp | `improvement_improvement_camp` | [concepts](resource-concepts/improvement_improvement_camp) | `forestry` | 2026-12-22 |
| Cottage | `improvement_improvement_cottage` | [concepts](resource-concepts/improvement_improvement_cottage) | `settlements` | 2026-12-23 |
| Extraction Facility | `improvement_improvement_extraction_facility` | [concepts](resource-concepts/improvement_improvement_extraction_facility) | `water` | 2026-12-22 |
| Farm | `improvement_improvement_farm` | [concepts](resource-concepts/improvement_improvement_farm) | `farming` | 2026-12-22 |
| Fishing Boats | `improvement_improvement_fishing_boats` | [concepts](resource-concepts/improvement_improvement_fishing_boats) | `water` | 2026-12-22 |
| Geothermal Factory | `improvement_improvement_geothermal_borehole` | [concepts](resource-concepts/improvement_improvement_geothermal_borehole) | `industry` | 2026-12-22 |
| Hamlet | `improvement_improvement_hamlet` | [concepts](resource-concepts/improvement_improvement_hamlet) | `settlements` | 2026-12-23 |
| Lumbermill | `improvement_improvement_lumbermill` | [concepts](resource-concepts/improvement_improvement_lumbermill) | `forestry` | 2026-12-23 |
| Mine | `improvement_improvement_mine` | [concepts](resource-concepts/improvement_improvement_mine) | `extraction` | 2026-12-22 |
| Modern Mine | `improvement_improvement_modern_mine` | [concepts](resource-concepts/improvement_improvement_modern_mine) | `extraction` | 2026-12-22 |
| Offshore Platform | `improvement_improvement_offshore_platform` | [concepts](resource-concepts/improvement_improvement_offshore_platform) | `water` | 2026-12-22 |
| Orchard | `improvement_improvement_apple_farm` | [concepts](resource-concepts/improvement_improvement_apple_farm) | `farming` | 2026-12-22 |
| Pasture | `improvement_improvement_pasture` | [concepts](resource-concepts/improvement_improvement_pasture) | `farming` | 2026-12-22 |
| Plantation | `improvement_improvement_plantation` | [concepts](resource-concepts/improvement_improvement_plantation) | `farming` | 2026-12-22 |
| Quarry | `improvement_improvement_quarry` | [concepts](resource-concepts/improvement_improvement_quarry) | `extraction` | 2026-12-22 |
| Shaft Mine | `improvement_improvement_shaft_mine` | [concepts](resource-concepts/improvement_improvement_shaft_mine) | `extraction` | 2026-12-22 |
| Town | `improvement_improvement_town` | [concepts](resource-concepts/improvement_improvement_town) | `settlements` | 2026-12-23 |
| Village | `improvement_improvement_village` | [concepts](resource-concepts/improvement_improvement_village) | `settlements` | 2026-12-23 |
| Watermill | `improvement_improvement_watermill` | [concepts](resource-concepts/improvement_improvement_watermill) | `industry` | 2026-12-23 |
| Well | `improvement_improvement_well` | [concepts](resource-concepts/improvement_improvement_well) | `industry` | 2026-12-22 |
| Whaling Boats | `improvement_improvement_whaling_boats` | [concepts](resource-concepts/improvement_improvement_whaling_boats) | `water` | 2026-12-22 |
| Windmill | `improvement_improvement_windmill` | [concepts](resource-concepts/improvement_improvement_windmill) | `industry` | 2026-12-23 |
| Winery | `improvement_improvement_winery` | [concepts](resource-concepts/improvement_improvement_winery) | `farming` | 2026-12-22 |
| Woodcutter | `improvement_improvement_woodcutter` | [concepts](resource-concepts/improvement_improvement_woodcutter) | `forestry` | 2026-12-23 |
| Workshop | `improvement_improvement_workshop` | [concepts](resource-concepts/improvement_improvement_workshop) | `industry` | 2026-12-23 |

## Resources built from a concept

"Module" is the file or folder in `tools/art/resources` that builds the model:
`mise run art:resources -- --only ID`. The nine common minerals share one design, and so one folder of
concepts. No picture was drawn of the gems: they are uranium's crystals in other colours.

| Resource | Id | Concepts | Module | Finished |
| --- | --- | --- | --- | --- |
| Bauxite | `bauxite` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Coal | `coal` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Coffee | `coffee` | [concepts](resource-concepts/coffee) | `tallcrops` | 2026-12-22 |
| Copper | `copper` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Corn | `corn` | [concepts](resource-concepts/corn) | `tallcrops` | 2026-12-22 |
| Cotton | `cotton` | [concepts](resource-concepts/cotton) | `tallcrops` | 2026-12-22 |
| Cow | `cow` | [concepts](resource-concepts/cow) | `beasts` | 2026-12-22 |
| Deer | `deer` | [concepts](resource-concepts/deer) | `beasts` | 2026-12-22 |
| Dye (indigo) | `dye` | [concepts](resource-concepts/dye) | `tallcrops` | 2026-12-22 |
| Fur | `fur` | [concepts](resource-concepts/fur) | `beasts` | 2026-12-22 |
| Gems | `gems` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Gold | `gold` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Hemp | `cannabis` | [concepts](resource-concepts/cannabis) | `tallcrops` | 2026-12-22 |
| Horse | `horse` | [concepts](resource-concepts/horse) | `beasts` | 2026-12-22 |
| Iron | `iron` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Ivory | `ivory` | [concepts](resource-concepts/ivory) | `beasts` | 2026-12-22 |
| Lead | `lead` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Pig | `pig` | [concepts](resource-concepts/pig) | `beasts` | 2026-12-22 |
| Potatoes | `potato` | [concepts](resource-concepts/potato) | `tallcrops` | 2026-12-22 |
| Salt | `salt` | [concepts](resource-concepts/salt) | `salt` | 2026-12-23 |
| Sheep | `sheep` | [concepts](resource-concepts/sheep) | `beasts` | 2026-12-22 |
| Silver | `silver` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Spices | `spices` | [concepts](resource-concepts/spices) | `plants` | 2026-12-22 |
| Sugar | `sugar` | [concepts](resource-concepts/sugar) | `tallcrops` | 2026-12-22 |
| Tea | `tea` | [concepts](resource-concepts/tea) | `tallcrops` | 2026-12-22 |
| Tobacco | `tobacco` | [concepts](resource-concepts/tobacco) | `tallcrops` | 2026-12-22 |
| Uranium | `uranium` | [concepts](resource-concepts/minerals) | `minerals` | 2026-12-23 |
| Wine | `wine` | [concepts](resource-concepts/wine) | `plants` | 2026-12-22 |

## Resources built without a concept

These models are new too, but no concept was drawn for them. If one is to be improved, start it
at step 1 of the workflow, and move its row to the table above when it is finished.

| Resource | Id | Module | Finished |
| --- | --- | --- | --- |
| Ancient Relics | `ancienttemple` | `sites` | 2026-12-21 |
| Apple | `apple` | `plants` | 2026-12-22 |
| Banana | `banana` | `plants` | 2026-12-22 |
| Clam | `clam` | `sea` | 2026-12-21 |
| Crab | `crab` | `sea` | 2026-12-21 |
| Fish | `fish` | `sea` | 2026-12-21 |
| Fossils | `fossils` | `sites` | 2026-12-21 |
| Geothermal Energy | `thermal_vent` | `sites` | 2026-12-21 |
| Incense | `incense` | `groves` | 2026-12-22 |
| Lemons | `lemon` | `plants` | 2026-12-22 |
| Marble | `marble` | `minerals` | 2026-12-22 |
| Methane Ice | `methane` | `sites` | 2026-12-21 |
| Obsidian | `obsidian` | `minerals` | 2026-12-22 |
| Oil | `oil` | `sites` | 2026-12-21 |
| Olives | `olives` | `plants` | 2026-12-22 |
| Pearls | `pearls` | `sea` | 2026-12-21 |
| Rice | `rice` | `crops` | 2026-12-22 |
| Rubber | `rubber` | `groves` | 2026-12-22 |
| Shrimp | `shrimp` | `sea` | 2026-12-21 |
| Silk | `silk` | `groves` | 2026-12-22 |
| Stone | `stone` | `minerals` | 2026-12-21 |
| Whale | `whale` | `sea` | 2026-12-21 |
| Wheat | `wheat` | `crops` | 2026-12-22 |
