// Small bits thrown from a point, falling (ImprovementRenderer.Effects.cs: sparks, sawdust, a wheel's splash
// and a tumbling pebble). Each is a quad with its corners all at the origin; UV is the corner (-1..1), UV2 = (phase,
// random), COLOR four random numbers. The instance scales: 1 across = how far they are thrown, 1 high = how high they are
// thrown (or, for drops, how far they fall). INSTANCE_CUSTOM = (fog brightness, seed, bit size or 0 for the
// kind's own, 0). All from TIME.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 colour : source_color = vec3(1.0);
uniform float period = 1.0;
uniform float gravity = 2.0;     // only the arc's shape: the height is the instance's
uniform float bit_size = 0.008;
uniform float outward = 1.0;
uniform float burst_every = 0.0;
uniform float burst_share = 1.0;
uniform float glow = 0.0;
uniform bool drop = false;       // falls from the top instead of being thrown up
uniform bool roll = false;       // bounces where it lands, and rolls on

varying vec2 corner;
varying float bright;
varying float alpha;

void vertex() {
	float seed = INSTANCE_CUSTOM.g;
	float life = fract(TIME / period + UV2.x + seed);
	float born = TIME - life * period;
	float on = burst_every > 0.0 ? step(fract(born / burst_every + seed * 3.7), burst_share) : 1.0;
	float radius = length(MODEL_MATRIX[0].xyz);
	float height = length(MODEL_MATRIX[1].xyz);
	float angle = COLOR.r * 6.2832;
	float one = INSTANCE_CUSTOM.b > 0.0 ? INSTANCE_CUSTOM.b : bit_size;
	vec2 way = vec2(cos(angle), sin(angle)) * (0.35 + 0.65 * COLOR.g);
	vec3 place = MODEL_MATRIX[3].xyz;
	if (drop) {
		if (roll) {
			// Down the face in two bounces, one way, and lies a moment.
			float t = min(life / 0.4, 1.0);
			float hop = t < 0.55 ? 1.0 - pow(t / 0.55, 2.0) : 0.3 * (1.0 - pow((t - 0.775) / 0.225, 2.0));
			way = normalize(vec2(0.55, 0.83) + way * 0.4);
			place.xz += way * radius * outward * t;
			place.y += height * (hop - 1.0) + one * 0.5;
		} else {
			place.y -= height * min(life * life * 1.6, 1.0);
		}
	} else {
		place.xz += way * radius * outward * life;
		place.y += height * (4.0 * life * (1.0 - life * (0.55 + 0.25 * gravity))) * (0.55 + 0.65 * COLOR.b);
	}
	corner = UV;
	bright = INSTANCE_CUSTOM.r * (0.85 + 0.3 * COLOR.a);
	alpha = on * (1.0 - smoothstep(roll ? 0.75 : 0.8, roll ? 0.95 : 1.0, life));
	float size = one * (roll || drop ? 1.0 : 0.7 + 0.6 * COLOR.a) * on;
	VERTEX = (VIEW_MATRIX * vec4(place, 1.0)).xyz + vec3(UV.x, UV.y * (drop && !roll ? 1.6 : 1.0), 0.0) * size + vec3(0.0, 0.0, one);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float d = length(corner);
	ALPHA = alpha * (1.0 - smoothstep(0.75, 1.0, d));
	ALBEDO = colour * bright * (roll ? 0.8 + 0.5 * max(corner.y - corner.x, 0.0) : 1.0);
	EMISSION = colour * glow * bright;
}
