// Cheap value noise for the sea effects (Ships/SeaEffects).
float sea_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float sea_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(sea_hash(i), sea_hash(i + vec2(1.0, 0.0)), f.x),
		mix(sea_hash(i + vec2(0.0, 1.0)), sea_hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
