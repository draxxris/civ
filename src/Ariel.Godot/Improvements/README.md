# Improvement ground covers

`fields.png`, `vineyard.png` and `plantation.png` are the textures of the improvements' ground
covers: a farm's patchwork of crop fields, a winery's vine rows and a plantation's cotton rows.
`shaders/ground_cover.gdshader` paints them on the patches that `ImprovementRenderer.Covers.cs`
drapes over the terrain, one per GLB part named `cover_<texture>`. Each is 1024 × 1024, tiling,
colour only.

They are built by `mise run art:cover-textures` (`tools/art/cover_textures.py`) from the
sources in `tools/art/sources/improvements/farming/`, which were generated with an OpenAI image
model (gpt-image-2.6-flare) from text prompts asking for seamless top-down ground textures, on
2026-12-03. The fields source had its seams repainted by the same model (rolled half a tile, the
middle cross masked and filled in) so it tiles; the row sources are made to tile by the tool.

The game reads them as plain files (no Godot import step), like `Walls/*.png`.
