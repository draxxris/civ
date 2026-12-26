// The foam round a standing ship (Ships/ShipLapping): the coast's own surf (lapping.gdshaderinc), lit like the water it
// lies on.
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, diffuse_lambert, specular_disabled;

#include "res://shaders/lapping.gdshaderinc"

// White water against the hull and the lines running out from it: stronger lines than a cliff's, to read from the
// gameplay camera round something this small.
uniform float hull_churn = 1.0;
uniform float hull_streaks = 0.9;
// Bends how the share falls with distance: below 1 holds the white water further out.
uniform float hull_spread = 0.35;
instance uniform float strength = 0.0;

varying vec2 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

void fragment() {
	float foam = lapping(UV, world, TIME, hull_churn, hull_streaks, hull_spread, 0.0) * strength;
	if (foam <= 0.0) discard;
	ALBEDO = decode_colour(WATER_FOAM, !OUTPUT_IS_SRGB);
	ALPHA = foam;
	ROUGHNESS = 0.9;
}
