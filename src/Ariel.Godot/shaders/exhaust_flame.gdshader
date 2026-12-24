// An engine's flame or drive glow (Exhaust/ExhaustRig): a soft tube, brightest where it is seen face on and at the nozzle,
// fading to its tip. It flickers slowly: a fast flicker reads as noise at this size.
shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled;

uniform vec4 core_colour : source_color;
uniform vec4 tip_colour : source_color;
instance uniform float level = 1.0;

varying float along;

void vertex() {
	along = UV.y;
	float beat = sin(TIME * 9.0 - UV.y * 9.0 + NODE_POSITION_WORLD.x * 23.0);
	VERTEX.xy *= 1.0 + 0.07 * beat * UV.y;
}

void fragment() {
	float facing = clamp(abs(dot(normalize(NORMAL), VIEW)), 0.0, 1.0);
	float heart = pow(facing, 3.0) * (1.0 - smoothstep(0.0, 0.6, along));
	vec4 colour = mix(core_colour, tip_colour, smoothstep(0.05, 0.6, along));
	ALBEDO = mix(colour.rgb, core_colour.rgb, heart);
	float flicker = 1.0 + 0.08 * sin(TIME * 13.0 - along * 7.0);
	ALPHA = clamp(colour.a * pow(facing, 1.3) * pow(1.0 - along, 0.8) * 1.6 * flicker, 0.0, 1.0) * level;
}
