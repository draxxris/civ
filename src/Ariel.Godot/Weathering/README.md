# Weathering marks

`cracks.png` is the crack atlas of the city's paved grounds (concrete, asphalt and plaza
paving), drawn by `shaders/city_ground.gdshader` through `crack_cell` in
`shaders/weathering.gdshaderinc`. It is a 4 × 4 sheet of 256-pixel cells, each one crack
across a unit square: red is the crack, green the grime round it. The shader picks a cell
for some of the slabs and turns or mirrors it, so a crack stops at the slab's joints.

It is drawn by `mise run art:crack-textures` (`tools/art/crack_textures.py`), seeded, so
the same atlas comes out every run. The game reads it as a plain file (no Godot import
step), like `Walls/*.png`.
