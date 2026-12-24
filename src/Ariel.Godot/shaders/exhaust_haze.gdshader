// The heat behind a stealth engine (Exhaust/ExhaustRig): no flame, only what lies behind it rippling, barely blurred.
// The screen texture holds opaque surfaces only, so over water (which is blended) it would show the bed instead: there
// the ripples are drawn as faint light and shade and nothing is bent.
shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled;

#include "res://shaders/sea_noise.gdshaderinc"

uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
instance uniform float level = 1.0;
instance uniform float over_water = 0.0;

varying vec3 around;
varying float along;

void vertex() {
	along = UV.y;
	around = VERTEX * vec3(1.0, 1.0, 4.0);
}

void fragment() {
	float facing = clamp(abs(dot(normalize(NORMAL), VIEW)), 0.0, 1.0);
	// Ripples carried slowly back from the nozzle.
	vec2 p = vec2(around.x + around.y * 0.7, along * 4.5 - TIME * 2.2);
	vec2 wave = vec2(sea_noise(p * 1.3), sea_noise(p * 1.3 + 17.0)) - 0.5;
	float strength = smoothstep(0.0, 0.55, facing) * (1.0 - smoothstep(0.45, 1.0, along)) * level;
	// A ripple's size on the ground, so it bends as much when seen from far off.
	vec2 bend = wave * strength * 0.15 * PROJECTION_MATRIX[0][0] / max(-VERTEX.z, 0.1) * vec2(1.0, 1.8);
	vec2 px = 1.8 / VIEWPORT_SIZE;
	vec2 at = SCREEN_UV + bend;
	vec3 behind = (texture(screen, at + px).rgb + texture(screen, at - px).rgb
			+ texture(screen, at + vec2(px.x, -px.y)).rgb + texture(screen, at + vec2(-px.x, px.y)).rgb) * 0.25;
	// Hot air also gathers and spreads the light a little, which shows where there is little detail to bend.
	float crest = smoothstep(0.08, 0.36, wave.x);
	behind *= 1.0 + 0.3 * clamp(wave.y * 2.0, -0.5, 1.0);
	ALBEDO = mix(behind + vec3(0.1 * crest), vec3(0.92, 0.96, 1.0), over_water);
	ALPHA = mix(smoothstep(0.02, 0.22, strength), strength * crest * 0.24, over_water);
}
