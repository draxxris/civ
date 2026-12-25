// The foam round a standing ship (Ships/ShipLapping): the coast's own surf (surf.gdshaderinc), lit like the water it lies
// on. `field` holds how far each point lies from the hull's waterline, 0 at it and 1 out of reach.
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, diffuse_lambert, specular_disabled;

#include "res://shaders/hash.gdshaderinc"
#include "res://shaders/surf_common.gdshaderinc"
#include "res://shaders/surf.gdshaderinc"

uniform sampler2D field : filter_linear, repeat_disable;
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
	float share = pow(max(1.0 - texture(field, UV).r, 0.0), hull_spread);
	float foam = cliff_surf(world, share, TIME, hull_churn, hull_streaks) * strength;
	if (foam <= 0.0) discard;
	ALBEDO = decode_colour(WATER_FOAM, !OUTPUT_IS_SRGB);
	ALPHA = foam;
	ROUGHNESS = 0.9;
}
