# Improvement Models

The improvements whose map model has been rebuilt from a chosen concept picture, as
[workflow A](MESH-WORKFLOW.md#a-concept-to-blender) describes: an image model draws four designs,
the developer picks one, it is built in Blender, and the developer approves it in the game.

To see which ones remain:

```sh
mise run art:improvements-remaining
```

The command compares the table below with the improvements in the game's data that have a model.
The remaining ones are not listed here, so that the list cannot go out of date.

**Add a row in the commit that finishes a model**, once the developer has approved it. A concept
alone is not enough: the command marks those "concepts drawn". Keep the id in backquotes in the
second column, because the command reads it.

## Finished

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
