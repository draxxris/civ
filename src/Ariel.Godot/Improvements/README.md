# Improvement textures

`thatch.png`, `plaster.png` and `tile.png` are surface textures of the terrain improvement
models made in Blender (`tools/art/improvement_blender.py`), drawn by
`shaders/improvement.gdshader` together with the city wall textures in `Walls/` (rubble,
ashlar, slate, wood). Each holds the colour in RGB and a height map in alpha, 512 × 512,
tiling; the shader tints them per face.

They are built by `mise run art:improvement-textures` (`tools/art/improvement_textures.py`)
from the sources in `tools/art/sources/improvements/textures/`, which were generated with an
OpenAI image model (gpt-image-2.6-flare) from text prompts describing each surface, on
2026-12-03. The reference sheets the models follow are in
`tools/art/sources/improvements/<group>/`.

The game reads them as plain files (no Godot import step), like `Walls/*.png`.
