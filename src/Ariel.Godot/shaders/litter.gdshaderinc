// Leaf litter: the ground under tree crowns, where no grass grows (the canopy's open sky, canopy_sky in
// terrain_common.gdshaderinc). Conifers shed a carpet of needles, broadleaf and jungle trees broad fallen leaves
// (canopy_needles); both are painted textures (src/Ariel.Godot/Ground, bound by SurfaceMaterials), tiled a whole number
// of times around the world so the wrap shows no seam. Their mipmaps give way to the average colour far away. Needs
// terrain_common.gdshaderinc (period).

uniform sampler2D needles_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D leaves_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

// The world size of one tile of each texture: a few needle clumps, or a handful of leaves, across a tree's crown.
uniform float needles_tile = 0.5;
uniform float leaves_tile = 0.6;

vec3 litter_sample(sampler2D litter, vec2 p, vec2 world, float tile) {
	// A whole number of tiles around the world, so the texture meets itself across the wrap.
	float scale = max(1.0, round(period / tile)) / period;
	// Gradients from the unbroken world position, so the mip level does not jump where p wraps.
	return textureGrad(litter, p * scale, dFdx(world) * scale, dFdy(world) * scale).rgb;
}

// The litter's colour at p (wrapped) and world (unbroken), where needles is the share of it that is shed needles.
vec3 leaf_litter(vec2 p, vec2 world, float needles) {
	if (needles >= 0.99) return litter_sample(needles_texture, p, world, needles_tile);
	if (needles <= 0.01) return litter_sample(leaves_texture, p, world, leaves_tile);
	return mix(litter_sample(leaves_texture, p, world, leaves_tile), litter_sample(needles_texture, p, world, needles_tile),
		needles);
}
