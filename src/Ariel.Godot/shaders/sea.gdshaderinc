// The sea's own water, shared by the sea and lakes (water.gdshader) and by a river where it runs into them
// (river.gdshader), and the hand-over between the two at a mouth.
// At a mouth the river's channel runs out into the shore (TerrainField.Coasted), and both surfaces lie over it: the sea's
// sheet at sea level wherever the ground dips under it, and the river's strip drawn after it. Neither fades the other out.
// Both work out the same share of the water the sea draws itself (sea_share, from the coast, the ground's depth and how
// far the point lies in the river's own water, RiverNetwork.Channel, which both meshes carry per vertex); the
// sea draws that share of its alpha, and the river draws exactly what is left over it (sea_hand_over), in the sea's own
// colour over the river's bed fading into the ground the sea shows. The two add up to the sea's own pixel, so there is one
// body of water with no seam and nothing drawn twice.
// Needs terrain_common.gdshaderinc and water_surface.gdshaderinc.

// Coast and ocean stay close in colour (WATER_SHALLOW, WATER_DEEP); the ocean reads as deeper, not as a different sea.
uniform float deep_depth = 0.42;
// The shelf shading stops at the coast floor's depth (TerrainTuning.ShallowWater): the ocean floor drops away steeply at
// the coast's edge, and a shading that followed it would draw that step as a hard line. Out there the ocean's own share
// takes over.
uniform float shelf_depth = 0.15;
// Coast to ocean shading: a round blur of the tiles' ocean flags (ocean_share, the same kernel the sea floor's seabeds
// blend by), remapped over ocean_band, with a slow wander (ocean_wander, its share of the blur's range) so the line
// meanders like a seabed contour rather than tracing the hexes. Part of the depth shading is kept so coast water still
// darkens away from the shore.
uniform vec2 ocean_band = vec2(0.0, 1.0);
uniform float ocean_wander = 0.22;
uniform float coast_shelf = 0.3;
// The wind the sea's waves drift with (world units a second, see water_waves), and how much calmer they lie out at sea,
// where broad swells take over (water.gdshader).
const vec2 WIND = vec2(0.3, 0.12);
uniform float open_sea_calm = 0.5;
// The hand-over at a mouth, in world units inland of the land/water edge (land_water_edge): in a river's own water the
// sea draws none of the water from sea_from_edge inland and all of it from sea_to_edge out. A natural shore can lie
// within that band too, so away from rivers the sea always draws all of it.
uniform float sea_from_edge = 0.6;
uniform float sea_to_edge = 0.4;
// Depth (world units) under sea level over which the river hands the water over to the sea, from the waterline. Both
// read the depth from their own meshes, which differ a little; a broad band turns that into a soft blend, not a seam.
uniform float sea_hand_over_depth = 0.02;

// The sea's own colour (rgb) and opacity (a) over ground depth world units under it, before the sky, foam, ice and
// storms; deep is the share of the ocean's deep look.
vec4 sea_look(vec2 p, float depth, vec4 dp, bool linear, out float deep) {
	float shelf = smoothstep(0.0, deep_depth, min(depth, shelf_depth));
	float wander = (seeded_noise(p, 0.55, 91u) - 0.5) * ocean_wander;
	float ocean = smoothstep(ocean_band.x, ocean_band.y, ocean_share(p) + wander);
	deep = max(ocean * smoothstep(0.0, 0.1, depth), shelf * coast_shelf);
	vec3 bed = mix(material_sample(seabed_layer, p, dp, linear).rgb, material_sample(deep_seabed_layer, p, dp, linear).rgb, deep);
	vec3 colour = mix(decode_colour(WATER_SHALLOW, linear), decode_colour(WATER_DEEP, linear), deep);
	colour = mix(colour, bed, mix(WATER_BED_SHOW, 0.05, deep));
	return vec4(colour, mix(WATER_SHALLOW_ALPHA, 0.94, max(shelf, deep)));
}

// The share of the water that the sea draws itself, from its distance edge inland of the land/water edge, the depth of
// the ground under sea level and how far it lies in a river's own water (channel): all of it away from rivers.
float sea_share(float edge, float depth, float channel) {
	float share = smoothstep(sea_from_edge, sea_to_edge, edge) * smoothstep(0.0, sea_hand_over_depth, depth);
	return mix(1.0, share, channel);
}

// What a river draws over the sea at the hand-over so the two make up the sea's own pixel: the sea's colour sea_colour at
// opacity alpha over the ground, of which the sea draws share itself over the terrain; the river's bed (colour bed,
// coverage bed_cover) stands in for the ground over the rest, fading into the terrain's as the sea takes over. Returns
// the colour and alpha to draw: with T the terrain, sea and river together come to alpha * sea_colour + (1 - alpha) *
// mix(bed, T, share).
vec4 sea_hand_over(vec3 sea_colour, float alpha, vec3 bed, float bed_cover, float share) {
	float left = 1.0 - alpha * share;
	vec3 colour = alpha * (1.0 + share - alpha * share) * sea_colour + (1.0 - alpha) * left * bed;
	return vec4(colour, bed_cover * (1.0 - share) / max(left, 1e-4));
}
