# Weathering marks

`cracks.png` is the crack atlas of the city's paved grounds (concrete, asphalt and plaza
paving), drawn by `shaders/city_ground.gdshader` through `crack_cell` in
`shaders/weathering.gdshaderinc`. It is a 4 × 3 sheet of 256-pixel cells, each one crack
across a unit square: red is the crack's cover, green the shade inside it (times the
cover), blue the grime round it. The shader picks a cell for some of the slabs and turns
or mirrors it, so a crack stops at the slab's joints.

It is built by `mise run art:crack-textures` (`tools/art/crack_textures.py`) from the
crack decals in `tools/art/sources/cracks/`, one crack per image on a transparent
background, generated with an OpenAI image model (gpt-image-2.6-flare) from text prompts
describing each crack's shape (through, diagonal, corner, dying, fork, struck, hairlines,
craze, ell, spall, fine, vertical), on 2026-12-04. Where a crack meets an image's border it
meets a slab's joint in the game. The game reads the atlas as a plain file (no Godot import
step), like `Walls/*.png`.
