// Electrical sparks (ImprovementRenderer.Effects.cs): now and then a point spits a short burst of hot streaks, which fly,
// fall and die within half a second. Each is a quad with its corners all at the origin, stretched along its velocity; UV
// is the corner (-1..1), UV2 = (number, random), COLOR four random numbers. The instance's scale is how hard they are
// thrown (1 across, 1 high). INSTANCE_CUSTOM = (fog brightness, seed, 0, 0). All from TIME.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform float every = 3.2;     // seconds between chances of a burst
uniform float share = 0.75;    // of which this many happen
uniform float gravity = 1.1;

varying vec2 corner;
varying vec3 light;
varying float fading;

float chance(float a, float b) {
	return fract(sin(a * 12.9898 + b * 78.233) * 43758.5453);
}

void vertex() {
	float seed = INSTANCE_CUSTOM.g;
	float clock = TIME / every + seed * 7.0;
	float burst = floor(clock);
	// Each burst starts at its own moment, and throws its sparks in a ragged run.
	float since = (fract(clock) - 0.6 * chance(burst, seed)) * every - 0.22 * UV2.y * UV2.y;
	float life = 0.18 + 0.34 * COLOR.a;
	float on = step(chance(burst, seed + 0.37), share) * step(0.0, since) * step(since, life);
	float angle = (COLOR.r + chance(burst, UV2.x)) * 6.2832;
	float across = length(MODEL_MATRIX[0].xyz) * (1.0 + 2.8 * COLOR.g);
	float up = length(MODEL_MATRIX[1].xyz) * (6.0 * chance(burst, UV2.x + 0.5) - 1.0);
	vec3 thrown = vec3(cos(angle) * across, up, sin(angle) * across);
	vec3 place = MODEL_MATRIX[3].xyz + thrown * since + vec3(0.0, -0.5 * gravity * since * since, 0.0);
	vec3 velocity = thrown + vec3(0.0, -gravity * since, 0.0);

	vec3 centre = (VIEW_MATRIX * vec4(place, 1.0)).xyz;
	vec3 flight = (VIEW_MATRIX * vec4(velocity, 0.0)).xyz;
	vec2 along = length(flight.xy) > 1e-5 ? normalize(flight.xy) : vec2(0.0, 1.0);
	float aged = clamp(since / life, 0.0, 1.0);
	float length_half = clamp(length(velocity) * 0.08, 0.012, 0.042) * (1.0 - 0.5 * aged);
	// Never thinner than about a pixel, far off.
	float width_half = max(0.0036, -centre.z * 0.00065) * (1.0 - 0.4 * aged);
	vec2 offset = along * UV.x * length_half + vec2(-along.y, along.x) * UV.y * width_half;

	vec3 hot = mix(vec3(1.0, 0.92, 0.7), vec3(1.0, 0.27, 0.0), smoothstep(0.05, 0.4, aged));
	hot = mix(hot, vec3(0.8, 0.12, 0.0), smoothstep(0.6, 1.0, aged));
	light = hot * mix(5.0, 1.6, smoothstep(0.05, 0.4, aged)) * INSTANCE_CUSTOM.r;
	fading = (1.0 - smoothstep(0.7, 1.0, aged)) * on;
	corner = UV;
	VERTEX = centre + vec3(offset, 0.0) * on;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	// Bright at the head, fading down the tail.
	float along = smoothstep(-1.0, 0.1, corner.x) * (1.0 - smoothstep(0.8, 1.0, corner.x));
	ALBEDO = light;
	ALPHA = fading * along * (1.0 - smoothstep(0.7, 1.0, abs(corner.y)));
}
