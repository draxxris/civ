// Bare sand on the ground about the foot of a route's support or under a fallen span (MapRenderer.RouteParts.cs), draped
// on the height field and blended into the terrain, as the worn earth under the improvements is (ground_decal.gdshader).
// COLOR = sRGB sand colour. UV.x runs from 0 at the middle of the patch to 1 at its rim. Fog tones it per pixel, as it
// does the terrain under it.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert, specular_disabled;

#include "res://shaders/terrain_common.gdshaderinc"

// Pull each vertex this fraction of its view distance toward the camera. It changes depth only (the screen position
// stays), so the patch wins against the terrain where the coarse terrain lattice bulges above the sampled field.
uniform float depth_pull = 0.0025;

varying vec3 world_pos;

void vertex() {
	world_pos = VERTEX;
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	view.xyz *= 1.0 - depth_pull;
	POSITION = PROJECTION_MATRIX * view;
}

void fragment() {
	vec3 albedo = decode_colour(COLOR.rgb, !OUTPUT_IS_SRGB);
	float fogged, hidden;
	sight_blend(world_pos.xz, fogged, hidden);
	// Two octaves of noise make the sand uneven and let its rim wander: it thins outward and frays instead of tracing
	// a circle.
	float n = 0.65 * periodic_noise(world_pos.xz, 9.0) + 0.35 * periodic_noise(world_pos.xz, 23.0);
	float core = 1.0 - smoothstep(0.55, 1.0, UV.x + 0.3 * (n - 0.5));
	albedo *= mix(0.88, 1.06, n);
	ALBEDO = mix(albedo, fog_tone(albedo), fogged);
	ALPHA = clamp(core * mix(0.85, 1.0, n), 0.0, 1.0) * (1.0 - smoothstep(0.85, 1.0, UV.x));
	ROUGHNESS = 0.95;
}
