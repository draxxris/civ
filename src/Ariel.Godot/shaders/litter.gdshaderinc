// Leaf litter: the ground under tree crowns, where no grass grows (the canopy's open sky, canopy_sky in
// terrain_common.gdshaderinc). Each tree model names what it sheds (GlbTriangles.Litter): conifers a carpet of
// needles, palms and bananas their dark green and brown fronds and leaves, every other tree broad fallen leaves. All
// three are painted textures (src/Ariel.Godot/Ground, bound by SurfaceMaterials).
//
// Each tree lays its own patch: its texture turned a quarter turn or mirrored, and shifted, by the tree's own turn, so
// neighbouring trees' patches differ and the tiling does not run in rows through a wood. The canopy's owner image
// (canopy_owners_at) names the two trees whose litter lies thickest at each point and blends their two patches. The
// textures are tiled a whole number of times around the world, and quarter turns and mirrors keep that whole number,
// so no patch shows a seam where the world wraps. Far away, where a pixel spans more than a texel of the owner image,
// the patches give way to the canopy's smooth shares of each kind (canopy_litter), drawn unturned, which the texture's
// mipmaps take to its average colour. Needs terrain_common.gdshaderinc (period, canopy_owners_at).

uniform sampler2D needles_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D leaves_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D fronds_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

// The world size of one tile of each texture: a few needle clumps, a handful of leaves or a few fronds across a crown.
uniform float needles_tile = 0.5;
uniform float leaves_tile = 0.6;
uniform float fronds_tile = 0.7;

// Litter kinds, as Ariel.Client.Terrain.Litter numbers them.
const int LITTER_LEAVES = 0;
const int LITTER_NEEDLES = 1;
const int LITTER_FRONDS = 2;

// One of the eight quarter turns and mirrors of v: each maps whole tiles to whole tiles.
vec2 litter_orient(vec2 v, int orientation) {
	if ((orientation & 4) != 0) v.x = -v.x;
	int quarter = orientation & 3;
	if (quarter == 1) return vec2(-v.y, v.x);
	if (quarter == 2) return -v;
	if (quarter == 3) return vec2(v.y, -v.x);
	return v;
}

// A kind's litter at p (wrapped), with dx and dy the screen derivatives of the unbroken world position (taken by the
// caller outside any branch, so the mip level neither jumps where p wraps nor goes undefined). turn (0 to 31) turns,
// mirrors and shifts the texture; 0 leaves it as painted.
vec3 litter_sample(int kind, vec2 p, vec2 dx, vec2 dy, int turn) {
	float tile = kind == LITTER_NEEDLES ? needles_tile : kind == LITTER_FRONDS ? fronds_tile : leaves_tile;
	// A whole number of tiles around the world, so the texture meets itself across the wrap.
	float scale = max(1.0, round(period / tile)) / period;
	int orientation = turn & 7;
	vec2 shift = vec2(0.37, 0.71) * float(turn >> 3);
	vec2 uv = litter_orient(p * scale, orientation) + shift;
	vec2 ux = litter_orient(dx * scale, orientation), uy = litter_orient(dy * scale, orientation);
	if (kind == LITTER_NEEDLES) return textureGrad(needles_texture, uv, ux, uy).rgb;
	if (kind == LITTER_FRONDS) return textureGrad(fronds_texture, uv, ux, uy).rgb;
	return textureGrad(leaves_texture, uv, ux, uy).rgb;
}

// One tree's patch, from its litter code (ChunkSunlight.LitterCode): its kind in the low two bits, its turn above.
vec3 litter_patch(int code, vec2 p, vec2 dx, vec2 dy) {
	return litter_sample(code & 3, p, dx, dy, code >> 2);
}

// The litter mixed by the canopy's smooth shares of needles and fronds, the rest being broad leaves, unturned; a kind
// with no share here is not sampled.
vec3 litter_mix(vec2 p, vec2 dx, vec2 dy, vec2 shares) {
	float needles = shares.x, fronds = shares.y;
	float leaves = max(0.0, 1.0 - needles - fronds);
	vec3 colour = vec3(0.0);
	float total = 0.0;
	if (needles > 0.01) {
		colour += litter_sample(LITTER_NEEDLES, p, dx, dy, 0) * needles;
		total += needles;
	}
	if (fronds > 0.01) {
		colour += litter_sample(LITTER_FRONDS, p, dx, dy, 0) * fronds;
		total += fronds;
	}
	if (leaves > 0.01) {
		colour += litter_sample(LITTER_LEAVES, p, dx, dy, 0) * leaves;
		total += leaves;
	}
	return colour / max(total, 1e-4);
}

// The litter's colour at p (wrapped) and world (unbroken): each tree's own patch near by, the smooth mix of kinds
// (shares, canopy_litter) far away. dx and dy are as for litter_sample; texels is how many texels of the canopy images
// a pixel spans.
vec3 leaf_litter(vec2 p, vec2 world, vec2 dx, vec2 dy, vec2 shares, float texels) {
	float far = smoothstep(0.75, 1.5, texels);
	vec3 colour = vec3(0.0);
	if (far < 1.0) {
		ivec3 owners = canopy_owners_at(world);
		if (owners.z == 0) {
			far = 1.0;
		} else {
			float first = float(owners.z) / 255.0;
			colour = litter_patch(owners.x, p, dx, dy) * first;
			if (first < 0.999) colour += litter_patch(owners.y, p, dx, dy) * (1.0 - first);
		}
	}
	if (far > 0.0) colour = mix(colour, litter_mix(p, dx, dy, shares), far);
	return colour;
}
