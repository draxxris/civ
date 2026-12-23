# Improvement textures

Two sets of textures for the terrain improvement models made in Blender
(`mise run art:improvements-blender`, `tools/art/improvements_blender/`). The game reads
them as plain files (no Godot import step), like `Walls/*.png`.

## Surface textures

`thatch.png`, `plaster.png` and `tile.png` are surface kinds drawn by
`shaders/improvement.gdshader` together with the city wall textures in `Walls/` (rubble,
ashlar, slate, wood). Each holds the colour in RGB and a height map in alpha, 512 × 512,
tiling. A face's vertex colour is its average colour, so the shader divides each texture by
its mean (`shaders/surface_means.gdshaderinc`, shared with the city houses' thatch, which
`tools/art/improvements_blender/surface.py` reads and checks); update it if a texture changes.

They are built by `mise run art:improvement-textures` (`tools/art/improvement_textures.py`)
from the sources in `tools/art/sources/improvements/textures/`, which were generated with an
OpenAI image model (gpt-image-2.6-flare) from text prompts describing each surface, on
2026-12-03.

## Ground covers

`fields.png`, `vineyard.png`, `plantation.png` and `mud.png` are the textures of the improvements'
ground covers: a farm's patchwork of crop fields, a winery's vine rows, a plantation's cotton rows
and the trampled mud of a fort's yard.
`shaders/ground_cover.gdshader` paints them on the patches that `ImprovementRenderer.Covers.cs`
drapes over the terrain, one per GLB part named `cover_<texture>`. Each is 1024 × 1024, tiling,
colour only.

`trodden.png` is the dry earth worn bare in the tribal village (`cover_trodden`), which tiles too. It has no
source picture: `mise run art:cover-textures -- --only trodden` draws it by code.

`salt.png` is the crust of the salt resource, which lies on the ground the same way. It does not
tile: it is one picture of the whole crust, and its alpha is the crust's broken edge. It is drawn
by code, with no source picture, together with the model: `mise run art:resources -- --only salt`
(`tools/art/resources/salt.py`).

`dig.png` is the loose earth strewn round the dig site's banks, also one picture with a broken edge
drawn by code with its model: `mise run art:improvements-blender -- --only exploretemple`
(`tools/art/improvements_blender/dig_site.py`).

A farm does not use `fields.png` as one patch. Its model asks for fields (scene extras
`{"fields": "fields"}`), and the game lays them out itself, tile by tile (`FieldPlan`): whole
rectangular fields on one lattice fixed to the map, kept off rivers, roads, water, the farm's
buildings and tiles that are not farmed, so neighbouring farms join into one patchwork. A farm
with a road through it has rows of fields along the road instead (`RoadsideRows`).
`ImprovementRenderer.Fields.cs` paints each field with one crop cut from `fields.png`; its
`FieldSwatches` table lists, in texels, the pieces of the texture that hold a single crop
(wheat, green rows, ploughed earth), so it must be updated if the texture is redrawn. The
layout is procedural; the crops are the texture's. The groundwater well still lays a small
patch of the whole texture, as before.

The others are built by `mise run art:cover-textures` (`tools/art/cover_textures.py`) from the
sources in `tools/art/sources/improvements/farming/`, which were generated with an OpenAI image
model (gpt-image-2.6-flare) from text prompts asking for seamless top-down ground textures, on
2026-12-03. The fields source had its seams repainted by the same model (rolled half a tile, the
middle cross masked and filled in) so it tiles; the row sources are made to tile by the tool.
The mud source (`tools/art/sources/improvements/military/mud.png`) was generated and made to tile
the same way on 2026-12-05, with a feathered mask, and the brightness of the repainted cross's rows
and columns was then evened to its surroundings.
