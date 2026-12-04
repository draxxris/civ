# City wall textures

`rubble.png`, `ashlar.png`, `slate.png`, `wood.png` and `paving.png` are the surface textures
of the city wall kits (paving is the pale flagstones of the wall walks and tower tops), drawn by `shaders/wall_masonry.gdshader`. Each holds the colour in RGB and
a height map in alpha (mortar joints and board gaps low), 512 × 512, tiling.

They are built by `mise run art:wall-textures` (`tools/art/wall_textures.py`) from the
sources in `tools/art/sources/walls/`, which were generated with an OpenAI image model (rubble regenerated in grey the same day)
(gpt-image-2.6-flare) from text prompts describing each surface, on 2026-12-03 (paving on 2026-12-04).
`tools/art/sources/walls/reference.png` is the generated reference sheet that the
Blender kits (`tools/art/walls_blender.py`) follow.

The game reads them as plain files (no Godot import step), like `Water/water_normal.png`.
