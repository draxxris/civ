// Steam rising from a map resource (ImprovementRenderer.Effects), raymarched in a box like a volcano's smoke
// (plume_volume.gdshader) but white, small and lit from below only at its very root. The mesh is a unit box (x and z
// from -0.5 to 0.5, y from 0 to 1) that each instance scales, so the box corners come from its transform. The steam rises
// from the middle of the box's floor. INSTANCE_CUSTOM = (fog brightness, seed, share of the density taken away, 0).
shader_type spatial;
render_mode blend_mix, unshaded, cull_back, depth_draw_never, shadows_disabled;

#include "res://shaders/volume_common.gdshaderinc"

uniform vec3 shade_colour : source_color = vec3(0.62, 0.67, 0.74);
uniform vec3 steam_colour : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 glow_colour : source_color = vec3(1.0, 0.45, 0.12);
// Optical depth across the column's core.
uniform float thickness = 9.0;
uniform int max_steps = 36;

varying float fog;
varying float seed;
varying float thin;

void vertex() {
	local_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	box_lo = (MODEL_MATRIX * vec4(-0.5, 0.0, -0.5, 1.0)).xyz;
	box_hi = (MODEL_MATRIX * vec4(0.5, 1.0, 0.5, 1.0)).xyz;
	fog = INSTANCE_CUSTOM.r;
	seed = INSTANCE_CUSTOM.g;
	thin = INSTANCE_CUSTOM.b;
}

// Extinction at p and the share of the column's height there (0 at the vent, 1 at the top).
float steam_density(vec3 p, vec3 vent, vec2 size, float time, out float h) {
	vec3 q = p - vent;
	h = q.y / size.y;
	if (h <= 0.0 || h >= 1.0) return 0.0;
	vec2 drift = normalize(wind.xz) * 0.45 * size.x * pow(h, 1.4);
	float radius = size.x * (0.2 + 0.5 * pow(h, 0.7));
	float r = length(q.xz - drift) / radius;
	vec2 n = cloud_noise_at(q, 0.95 / size.x, vec3(seed, seed * 1.7 - time * 0.3, seed * 2.3));
	float billow = clamp(n.x * 2.8 - 1.0 + (1.0 - h) * 0.35 - (1.0 - n.y) * 0.45, 0.0, 1.0);
	float ends = smoothstep(0.0, 0.05, h) * (1.0 - smoothstep(0.45, 1.0, h));
	return exp(-2.4 * r * r) * billow * ends * thickness * (1.0 - thin) / (0.4 * size.x);
}

void fragment() {
	vec3 vent = vec3(0.5 * (box_lo.x + box_hi.x), box_lo.y, 0.5 * (box_lo.z + box_hi.z));
	vec2 size = vec2(0.5 * (box_hi.x - box_lo.x), box_hi.y - box_lo.y);
	vec3 rd = normalize(local_pos - CAMERA_POSITION_WORLD);
	float span = box_exit(local_pos, rd, box_lo, box_hi);
	int steps = clamp(int(ceil(span / (size.x * 0.09))), 4, max_steps);
	float dt = span / float(steps);
	float t = dt * march_jitter(FRAGCOORD.xy);
	float transmittance = 1.0;
	vec3 light = vec3(0.0);
	for (int i = 0; i < max_steps; i++) {
		if (i >= steps || transmittance < 0.02) break;
		vec3 p = local_pos + rd * t;
		float h;
		float d = steam_density(p, vent, size, TIME, h);
		if (d > 0.001) {
			float hs;
			float shadow = steam_density(p + sun_direction * size.x * 0.25, vent, size, TIME, hs) * size.x * 0.3;
			vec3 lit = mix(shade_colour, steam_colour, exp(-shadow));
			lit = mix(lit, glow_colour, 0.7 * exp(-h * 16.0));
			float a = 1.0 - exp(-d * dt);
			light += transmittance * a * lit;
			transmittance *= 1.0 - a;
		}
		t += dt;
	}
	float alpha = 1.0 - transmittance;
	if (alpha < 0.003) discard;
	ALBEDO = light / alpha * fog;
	ALPHA = alpha;
}
