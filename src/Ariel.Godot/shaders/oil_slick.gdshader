// Oil spread over the sea (ImprovementRenderer.Effects): a flat patch on the water, black where it lies thick, breaking
// up at a wandering edge into tongues and islands that thin to a rainbow film. It creeps and swirls slowly. The mesh is a unit
// square (x and z from -1 to 1, at y = 0) that each instance scales; the slick keeps inside a radius of 1. INSTANCE_CUSTOM = (fog brightness, seed, 0,
// 0). Drawn after the water, which it covers.
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, specular_schlick_ggx, shadows_disabled;

uniform sampler3D cloud_noise : filter_linear, repeat_enable;
uniform vec3 oil_colour : source_color = vec3(0.045, 0.038, 0.042);

varying float fog;
varying float seed;
varying vec2 at;

void vertex() {
	at = VERTEX.xz;
	fog = INSTANCE_CUSTOM.r;
	seed = INSTANCE_CUSTOM.g;
}

float billow(vec2 p, float scale, float drift) {
	return texture(cloud_noise, vec3(p.x * scale + seed, seed * 3.1 + TIME * drift, p.y * scale - seed)).r;
}

// How thick the oil lies: above 0 where there is any.
float oil(vec2 p) {
	vec2 warp = vec2(billow(p, 0.35, 0.008), billow(p + 5.3, 0.35, 0.008)) - 0.5;
	vec2 q = p + warp * 0.55;
	// Its edges creep out and draw back in slow swells.
	float swell = 0.075 * sin(TIME * 1.15 - length(q) * 5.0 + seed * 20.0) + 0.045 * sin(TIME * 0.7 + atan(q.y, q.x) * 3.0 + seed * 9.0);
	return 0.76 - length(q) + (billow(q, 0.5, 0.045) - 0.5) * 0.9 + swell;
}

void fragment() {
	float thick = oil(at);
	float inside = 1.0 - smoothstep(0.86, 1.0, length(at));
	float film = smoothstep(0.0, 0.05, thick) * inside;
	float body = smoothstep(0.03, 0.13, thick) * inside;
	if (film < 0.01) discard;
	// Bands of colour where the film is thin, and a ghost of them drifting over the black.
	float bands = thick * 9.0 + billow(at, 0.9, 0.02) * 1.6;
	vec3 rainbow = 0.5 + 0.5 * cos(TAU * (bands + vec3(0.0, 0.33, 0.67)));
	float veil = smoothstep(0.5, 0.75, billow(at + 2.7, 0.6, 0.015)) * 0.05;
	ALBEDO = mix(mix(vec3(0.12, 0.13, 0.17), rainbow * 0.6, 0.6), oil_colour + rainbow * veil, body) * fog;
	ALPHA = mix(film * 0.5, 0.96, body);
	// Slow swells in the skin catch the light.
	float e = 0.03;
	float here = billow(at, 0.7, 0.03);
	vec2 slope = vec2(billow(at + vec2(e, 0.0), 0.7, 0.03) - here, billow(at + vec2(0.0, e), 0.7, 0.03) - here) / e;
	NORMAL = normalize((VIEW_MATRIX * vec4(-slope.x * 0.12, 1.0, -slope.y * 0.12, 0.0)).xyz);
	ROUGHNESS = 0.12;
	SPECULAR = 0.6 * fog;
}
