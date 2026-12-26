// The foam where the sea meets what stands in it on a tile (ImprovementRenderer.Lapping.cs): the coast's own surf
// (lapping.gdshaderinc), narrow, its lines rolling in and its edge swelling, so that waves seem to break gently against
// it. A MultiMesh of one part's sheet; INSTANCE_CUSTOM.r = fog brightness.
shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, diffuse_lambert, specular_disabled;

#include "res://shaders/lapping.gdshaderinc"

uniform float lap_churn = 1.0;
uniform float lap_streaks = 0.9;
uniform float lap_spread = 0.35;
uniform float lap_surge = 0.4;

varying vec2 world;
varying float fog;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
	fog = INSTANCE_CUSTOM.r;
}

void fragment() {
	// The clock runs backwards, so the lines travel in.
	float foam = lapping(UV, world, -TIME, lap_churn, lap_streaks, lap_spread, lap_surge);
	if (foam <= 0.0) discard;
	ALBEDO = decode_colour(WATER_FOAM, !OUTPUT_IS_SRGB) * fog;
	ALPHA = foam;
	NORMAL = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	ROUGHNESS = 0.9;
}
