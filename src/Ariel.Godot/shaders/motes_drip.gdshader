// A drop of something thick at a tap (ImprovementRenderer.Effects.cs): it swells slowly, hangs, creeps down drawing a
// thread out behind it, settles and is gone until its next turn. One quad with its corners all at the origin; UV is the
// corner (-1..1), COLOR four random numbers. The instance's origin is the tap and 1 high of its scale the way down.
// INSTANCE_CUSTOM = (fog brightness, seed, drop size or 0 for the kind's own, phase). All from TIME.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 colour : source_color = vec3(1.0);
uniform float period = 32.0;   // seconds from one drop of a tap to the next
uniform float bit_size = 0.016;

varying vec2 place;            // from the drop's middle, in view space
varying flat vec4 drop;        // half width, half height above and below its middle, the thread's half width
varying flat float thread;     // from the drop's middle up to the tap
varying float bright;
varying flat float alpha;

void vertex() {
	float time = fract(TIME / period + INSTANCE_CUSTOM.g + INSTANCE_CUSTOM.a) * period;
	float one = INSTANCE_CUSTOM.b > 0.0 ? INSTANCE_CUSTOM.b : bit_size;
	float way = length(MODEL_MATRIX[1].xyz);
	float swell = smoothstep(0.0, 4.0, time);        // seconds 0 to 4
	float hang = smoothstep(4.0, 5.8, time);         // to 5.8
	float fall = clamp((time - 5.8) / 4.6, 0.0, 1.0); // to 10.4
	float down = fall * fall * (1.6 - 0.6 * fall);
	float settle = smoothstep(10.4, 11.6, time);
	float size = one * mix(0.25, 1.0, swell);
	// Sagging under its own weight before it lets go.
	float sag = one * (0.5 * swell + 0.9 * hang);
	vec3 tap = MODEL_MATRIX[3].xyz;
	vec3 middle = tap - vec3(0.0, mix(sag, way - one * 0.5, down), 0.0);
	float stretched = 1.0 + 0.35 * hang * (1.0 - settle) + 0.2 * sin(fall * 3.14159);
	float above = size * mix(stretched * 1.45, 0.6, settle);
	float below = size * mix(stretched, 0.6, settle);
	float wide = size * mix(1.0 - 0.1 * hang, 1.35, settle);
	// The thread thins as it is drawn out, and breaks.
	float neck = one * 0.3 * (1.0 - smoothstep(0.15, 0.6, fall));

	vec3 at = (VIEW_MATRIX * vec4(middle, 1.0)).xyz;
	vec3 from = (VIEW_MATRIX * vec4(tap, 1.0)).xyz;
	thread = max(from.y - at.y, 0.0);
	vec2 corner = vec2(UV.x * wide * 1.1, UV.y > 0.0 ? max(thread, above * 1.1) : -below * 1.1);
	place = corner;
	drop = vec4(wide, above, below, neck);
	bright = INSTANCE_CUSTOM.r * (0.85 + 0.3 * COLOR.a);
	alpha = smoothstep(0.0, 0.6, time) * (1.0 - settle);
	VERTEX = at + vec3(corner, one);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float d = length(place / vec2(drop.x, place.y > 0.0 ? drop.y : drop.z));
	float body = 1.0 - smoothstep(0.75, 1.0, d);
	float strand = place.y > 0.0 && place.y < thread && drop.w > 0.0 ? 1.0 - smoothstep(0.6, 1.0, abs(place.x) / drop.w) : 0.0;
	ALPHA = alpha * max(body, strand);
	ALBEDO = colour * bright;
}
