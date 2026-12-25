// Soft puffs that rise from a mouth, swell and thin out (ImprovementRenderer.Effects.cs: smoke, dust, mist, exhaust, a
// geyser's burst and drifting dust). Each is a quad with its corners all at the origin; UV is the corner (-1..1), UV2 =
// (phase, random), COLOR four random numbers. The instance scales a unit column: 1 high and 1 across the mouth.
// INSTANCE_CUSTOM = (fog brightness, seed, share of the alpha taken away, 0). All from TIME.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 colour : source_color = vec4(0.7, 0.7, 0.7, 0.6);
uniform float period = 3.0;     // a puff's life, seconds
uniform float size_from = 0.6;  // of the mouth's radius
uniform float size_to = 2.0;
uniform float wind = 0.4;       // how far it drifts, as a share of the height
uniform float spread = 0.5;     // how far about the mouth they start, in radii
uniform float burst_every = 0.0;
uniform float burst_share = 1.0;

varying vec2 corner;
varying float shade;
varying float alpha;

void vertex() {
	float seed = INSTANCE_CUSTOM.g;
	float life = fract(TIME / period + UV2.x + seed);
	float born = TIME - life * period;
	float on = burst_every > 0.0 ? step(fract(born / burst_every + seed * 3.7), burst_share) : 1.0;
	float radius = length(MODEL_MATRIX[0].xyz);
	float height = length(MODEL_MATRIX[1].xyz);
	float angle = COLOR.r * 6.2832;
	vec3 place = MODEL_MATRIX[3].xyz;
	place.xz += vec2(cos(angle), sin(angle)) * radius * spread * sqrt(COLOR.g);
	// Down the wind, more the higher it is.
	place.xz += vec2(0.87, -0.5) * height * wind * pow(life, 1.4);
	place.xz += vec2(sin(life * 6.0 + COLOR.b * 6.28), cos(life * 5.0 + COLOR.a * 6.28)) * radius * 0.35 * life;
	place.y += height * (life * (1.3 - 0.3 * life)) * (0.8 + 0.4 * COLOR.b);
	float size = radius * mix(size_from, size_to, sqrt(life)) * (0.75 + 0.5 * COLOR.a) * on;
	corner = UV;
	shade = (0.86 + 0.28 * COLOR.b) * INSTANCE_CUSTOM.r;
	alpha = colour.a * (1.0 - INSTANCE_CUSTOM.b) * smoothstep(0.0, 0.1, life) * (1.0 - smoothstep(0.45, 1.0, life));
	VERTEX = (VIEW_MATRIX * vec4(place, 1.0)).xyz + vec3(UV, 0.0) * size;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float a = atan(corner.y, corner.x);
	// A lumpy edge, and lighter above.
	float d = length(corner) * (1.0 + 0.14 * sin(a * 5.0 + shade * 30.0) + 0.08 * sin(a * 9.0 + shade * 17.0));
	ALPHA = alpha * (1.0 - smoothstep(0.55, 1.0, d));
	ALBEDO = colour.rgb * shade * (0.9 + 0.18 * corner.y);
}
