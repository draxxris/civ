// What anything drawing surf needs, the terrain or not (a ship's foam): the colour decode and the noise that wraps with the
// map. Needs hash.gdshaderinc.
uniform float period = 1.0;

vec3 srgb_to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));
}

// Colour data is stored as sRGB. Pass `!OUTPUT_IS_SRGB` as `linear`: Forward+ and Mobile light in linear space, but the
// Compatibility renderer lights and outputs in sRGB space, like its source_color textures. Decoding there would show
// every texture as its linearised value (mid-grey rock nearly black, sand neon orange) and out of step with the props.
vec3 decode_colour(vec3 c, bool linear) {
	return linear ? srgb_to_linear(c) : c;
}

// Value noise in [0, 1] that repeats every period in x. The seed picks an independent field.
float seeded_noise(vec2 p, float frequency, uint seed) {
	int cells = max(1, int(round(period * frequency)));
	vec2 u = p * (float(cells) / period);
	vec2 f = floor(u);
	vec2 t = u - f;
	t = t * t * (3.0 - 2.0 * t);
	// GLSL leaves % of negative ints undefined, so wrap in float (exact for these small integers).
	int x0 = int(mod(f.x, float(cells)));
	if (x0 >= cells) x0 -= cells;
	int x1 = x0 + 1 == cells ? 0 : x0 + 1;
	int y = int(f.y);
	float a = lattice_hash(ivec2(x0, y), seed), b = lattice_hash(ivec2(x1, y), seed);
	float c = lattice_hash(ivec2(x0, y + 1), seed), d = lattice_hash(ivec2(x1, y + 1), seed);
	return mix(mix(a, b, t.x), mix(c, d, t.x), t.y);
}
