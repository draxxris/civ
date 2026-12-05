# City ground textures

`asphalt.png` is the surface of a modern city's grid streets, drawn by
`shaders/city_ground.gdshader` (ground kind 4) in map space, with the lane markings and
crossings painted over it by the shader. It is colour only, 512 × 512, tiling, scaled so
its mean is the street's albedo.

It is built by `mise run art:ground-textures` (`tools/art/ground_textures.py`) from the
source in `tools/art/sources/ground/`, generated with an OpenAI image model
(gpt-image-2.6-flare) from a text prompt asking for seamless top-down worn asphalt, on
2026-12-05. The game reads it as a plain file (no Godot import step), like `Walls/*.png`.
