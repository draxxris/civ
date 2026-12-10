# Ground textures

`asphalt.png` is the surface of a modern city's grid streets, drawn by
`shaders/city_ground.gdshader` (ground kind 4) in map space, with the lane markings and
crossings painted over it by the shader. It is colour only, 512 × 512, tiling, scaled so
its mean is the street's albedo.

It is built by `mise run art:ground-textures` (`tools/art/ground_textures.py`) from the
source in `tools/art/sources/ground/`, generated with an OpenAI image model
(gpt-image-2.6-flare) from a text prompt asking for seamless top-down worn asphalt, on
2026-12-05. The game reads it as a plain file (no Godot import step), like `Walls/*.png`.

`gravel.png` is a railroad's ballast: pale crushed stone seen from above, drawn by
`shaders/road.gdshader` in map space under the sleepers and rails. It is colour only,
512 × 512, tiling. The shader tints it with the ballast colour of each rail look and
divides it by the texture's linear mean (`GRAVEL_MEAN`), which the build prints; update
the constant if the texture changes.

It is built by the same task from `tools/art/sources/ground/gravel.png`, generated with
an OpenAI image model (gpt-image-2.6-flare) from a text prompt asking for a seamless
top-down layer of small crushed grey granite stones under flat light, on 2026-12-06.

`needles.png`, `leaves.png` and `fronds.png` are the leaf litter under tree crowns, where
no grass grows: shed needles under conifers, dead fronds under palms and bananas, and
broad fallen leaves under every other tree. Each tree model names its own litter in its
glTF node extras (`tools/art/trees/species.py`, `Species.litter`).
`shaders/litter.gdshaderinc` draws them in map space, as they are, a whole number of
tiles around the world. Near by, each tree lays its own patch, its texture turned a
quarter turn or mirrored and shifted by the tree's turn, blended with the next tree's
where their litter meets (`ChunkSunlight.CanopyShade`); far away the kinds mix by their
shares, unturned. They are colour only, 512 × 512, tiling; the
build halves the needles' saturation, since the model paints them a bright orange.

Both are built by the same task from sources generated with an OpenAI image model
(gpt-image-2.6-flare) on 2026-12-09, from text prompts asking for a seamless top-down
stylized, low-detail forest floor: thick fallen pine needles in rust-brown and tan with
darker umber gaps, and large fallen jungle leaves in brown, dark olive and faded
yellow-green on dark moist soil, under even light with no twigs, stones or grass.
`fronds.png` followed on 2026-12-10 from a prompt for fallen strap-shaped palm leaflets
and torn banana leaves in very dark green, deep forest green and dark brown on near-black
moist soil, in the same style and low contrast.
