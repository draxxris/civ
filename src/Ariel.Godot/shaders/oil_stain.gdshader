// A little oil leaked onto the ground (ImprovementRenderer.Effects): wet and black where it drips, soaking away into a
// ragged brown edge. The mesh is a unit square (x and z from -1 to 1) that each instance lays along the slope; the stain
// keeps inside a radius of 1. INSTANCE_CUSTOM = (fog brightness, seed, how steeply the ground falls along X, and along Z):
// on a slope it runs downhill from the drip, which is at the middle.
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, specular_schlick_ggx, shadows_disabled;

uniform sampler3D cloud_noise : filter_linear, repeat_enable;
uniform vec3 oil_colour : source_color = vec3(0.05, 0.043, 0.042);
uniform vec3 soaked_colour : source_color = vec3(0.15, 0.125, 0.09);
// Towards the camera by this share of the distance, in depth only, as ground_decal.gdshader: the terrain's coarse
// lattice bulges over the flat patch.
uniform float depth_pull = 0.004;

varying float fog;
varying float seed;
varying vec2 at;
varying vec2 fall;

void vertex() {
	at = VERTEX.xz;
	fog = INSTANCE_CUSTOM.r;
	seed = INSTANCE_CUSTOM.g;
	fall = INSTANCE_CUSTOM.ba;
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	view.xyz *= 1.0 - depth_pull;
	POSITION = PROJECTION_MATRIX * view;
}

float grain(vec2 p, float scale) {
	return texture(cloud_noise, vec3(p.x * scale + seed, seed * 3.1, p.y * scale - seed)).r - 0.5;
}

void fragment() {
	vec2 p = at;
	float steep = min(length(fall), 0.6);
	if (steep > 0.02) {
		// Longer down the slope and narrower across it, reaching little above the drip.
		vec2 down = normalize(fall);
		float along = dot(p, down);
		vec2 across = p - down * along;
		p = down * (along > 0.0 ? along * (1.0 - 0.45 * steep) : along * (1.0 + 2.5 * steep)) + across * (1.0 + 1.1 * steep);
	}
	// Broad tongues, then a frayed edge.
	float wet = 0.62 - length(p) + grain(at, 0.45) * 0.95 + grain(at + 3.7, 1.7) * 0.28;
	float inside = 1.0 - smoothstep(0.8, 1.0, length(at));
	float soaked = smoothstep(0.0, 0.3, wet) * inside;
	float pool = smoothstep(0.24, 0.4, wet) * inside;
	if (soaked < 0.01) discard;
	ALBEDO = mix(soaked_colour, oil_colour, pool) * fog;
	ALPHA = mix(soaked * 0.6, 0.95, pool);
	ROUGHNESS = mix(0.95, 0.16, pool);
	SPECULAR = mix(0.1, 0.6, pool) * fog;
	// The wet middle lies in soft ripples that catch the light, with a ghost of colour where it thins.
	float e = 0.05;
	vec2 slope = vec2(grain(at + vec2(e, 0.0), 0.8) - grain(at - vec2(e, 0.0), 0.8), grain(at + vec2(0.0, e), 0.8) - grain(at - vec2(0.0, e), 0.8)) / e;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(-slope.x, 0.0, -slope.y, 0.0)).xyz * 0.07 * pool);
	vec3 rainbow = 0.5 + 0.5 * cos(TAU * (wet * 7.0 + vec3(0.0, 0.33, 0.67)));
	ALBEDO += rainbow * 0.025 * pool * (1.0 - smoothstep(0.4, 0.7, wet)) * fog;
}
