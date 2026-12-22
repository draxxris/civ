// Fat bubbles in a pool of tar (ImprovementRenderer.Effects): each swells slowly out of the surface as a glossy dome,
// strains, then bursts and sinks into a low ring that spreads and fades, and the next comes up somewhere else. A
// bubble's place and size follow from TIME alone. Each is a dome of radius 1 at the origin; UV2 = (phase, direction) and
// COLOR four random numbers, the same over one dome. The instance's transform scales a unit pool: 1 in radius.
// INSTANCE_CUSTOM = (fog brightness, seed, 0, 0).
shader_type spatial;
render_mode cull_back, specular_schlick_ggx, shadows_disabled;

// Much lighter than the pool, or the bubbles are lost on it.
uniform vec3 tar_colour : source_color = vec3(0.36, 0.29, 0.24);
// Where the skin of a full bubble thins and light comes through it.
uniform vec3 thin_colour : source_color = vec3(0.68, 0.55, 0.42);
// The sky a bubble's skin mirrors toward its rim: black on black, only its shine shows it.
uniform vec3 sky_colour : source_color = vec3(0.62, 0.7, 0.8);
// Toward the sun; set by the renderer.
uniform vec3 sun_direction = vec3(-0.612, 0.5, -0.612);
// Seconds per bubble, before its own slowness.
uniform float cycle = 5.0;
// Share of the cycle a bubble swells for before it bursts.
uniform float swell = 0.8;
// The largest bubble's radius as a share of the pool's.
uniform float bubble_size = 0.3;

varying float fog;
varying float thin;
varying float spent;

void vertex() {
	float clock = TIME / (cycle * mix(0.75, 1.4, COLOR.r)) + UV2.x + INSTANCE_CUSTOM.g;
	float life = fract(clock);
	float turn = floor(clock);
	float angle = (UV2.y + turn * 0.382) * TAU;
	float out_to = sqrt(fract(COLOR.g + turn * 0.618)) * 0.9;
	float grow = min(life / swell, 1.0);
	float burst = clamp((life - swell) / (1.0 - swell), 0.0, 1.0);
	float sunk = smoothstep(0.0, 0.25, burst);
	float size = bubble_size * mix(0.4, 1.0, COLOR.b * COLOR.b) * length(MODEL_MATRIX[0].xyz);
	// It rises flat and rounds up; its burst throws a ring outward, highest halfway out.
	float wide = size * mix(sqrt(grow), 1.0 + 0.7 * burst, sunk);
	float dome = VERTEX.y * mix(0.25, 0.95, grow * grow) * (1.0 + 0.04 * sin(TIME * 7.0 + COLOR.a * TAU) * grow);
	float reach = length(VERTEX.xz);
	float off = (reach - 0.72) / 0.16;
	// All but the ring's crest lies under the pool's surface.
	float ring = 0.3 * exp(-off * off) * (1.0 - burst) - 0.16;
	float high = size * mix(dome * sqrt(grow), ring, sunk);
	vec3 centre = (MODEL_MATRIX * vec4(cos(angle) * out_to, 0.0, sin(angle) * out_to, 1.0)).xyz;
	vec3 world = centre + vec3(VERTEX.x * wide, high - 0.001 - 0.004 * step(0.99, reach), VERTEX.z * wide);
	thin = grow * grow * (1.0 - sunk) * smoothstep(0.2, 0.9, VERTEX.y);
	spent = sunk * (0.35 + 0.65 * burst);
	fog = INSTANCE_CUSTOM.r;
	NORMAL = normalize(mix(NORMAL, vec3(NORMAL.x * 0.35, 1.0, NORMAL.z * 0.35), sunk));
	VERTEX = (inverse(MODEL_MATRIX) * vec4(world, 1.0)).xyz;
	// The pool is scaled the same both ways across, so only the height needs undoing.
	NORMAL.y *= length(MODEL_MATRIX[1].xyz) / length(MODEL_MATRIX[0].xyz);
}

void fragment() {
	ALBEDO = mix(mix(tar_colour, thin_colour, thin * 0.8), vec3(0.01), spent) * fog;
	ROUGHNESS = 0.12;
	SPECULAR = 0.7 * fog;
	vec3 n = normalize(NORMAL);
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	vec3 mirrored = reflect(-VIEW, n);
	float sky = smoothstep(-0.1, 0.9, dot(mirrored, up)) * pow(1.0 - clamp(dot(n, VIEW), 0.0, 1.0), 1.5);
	float glint = smoothstep(0.93, 0.97, dot(mirrored, (VIEW_MATRIX * vec4(sun_direction, 0.0)).xyz));
	EMISSION = (sky_colour * sky * 0.7 + vec3(1.0, 0.97, 0.9) * glint * 0.9) * (1.0 - spent) * fog;
}
