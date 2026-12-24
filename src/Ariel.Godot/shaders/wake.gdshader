// A ship's wake (Ships/ShipWake): two bright arms of foam along the ribbon's edges and churned water between them near the
// hull. UV = (across -1..1, distance travelled), UV2.x = distance behind the stern (0 along the hull), COLOR.a = freshness.
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

#include "res://shaders/sea_noise.gdshaderinc"

void fragment() {
	float x = abs(UV.x);
	float grain = sea_noise(vec2(UV.x * 5.0, UV.y * 13.0)) * 0.6 + sea_noise(vec2(UV.x * 13.0 + 7.0, UV.y * 31.0)) * 0.4;
	float swell = sea_noise(vec2(sign(UV.x) * 3.0, UV.y * 6.0));
	// The arms wander and break into short crests, more of them as the wake ages.
	float out_at = x + (swell - 0.5) * 0.22;
	float arms = smoothstep(0.45, 0.76, out_at) * (1.0 - smoothstep(0.8, 1.0, out_at));
	arms *= smoothstep(0.3, 0.68, grain * 0.6 + swell * 0.4 + 0.35 * COLOR.a * COLOR.a);
	float churn = (1.0 - smoothstep(0.15, 0.7, x)) * (1.0 - smoothstep(0.25, 1.6, UV2.x));
	float foam = clamp(arms * (0.5 + grain) + churn * smoothstep(0.28, 0.68, grain) * 1.3, 0.0, 1.0);
	ALBEDO = vec3(0.93, 0.98, 1.0);
	ALPHA = foam * COLOR.a * 0.9;
}
