// What the ground and the years do to an improvement's surface, shared by every shader that draws one (improvement.gdshader and
// improvement_baked.gdshader): mud splashed up its foot, disrepair, and the shade at the ground.
uniform float splash_height = 0.09;
// How dark a wall's foot is, how far up it the darkening reaches (world units), and the curve it follows (higher is
// darker near the ground and fades out faster).
uniform float foot_darkness = 0.55;
uniform float foot_height = 0.09;
uniform float foot_curve = 1.6;
uniform vec3 splash_colour : source_color = vec3(0.68, 0.55, 0.39);
uniform vec3 moss_colour : source_color = vec3(0.22, 0.27, 0.12);

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float hash3(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// 1 on an upright face, 0 on a flat top or underside.
float upright_share(vec3 n) {
	return 1.0 - smoothstep(0.5, 0.85, abs(n.y));
}

// Splash and disrepair (wear: disrepair, splash) at a point at height above the ground, n its world normal. Branch-free, so its noise
// stays smooth across faces.
void weather(vec3 at, vec3 n, float height, vec2 wear_of, inout vec3 colour, inout float occlusion) {
	float upright = upright_share(n);
	vec2 spot = vec2(dot(at.xz, vec2(0.7071, 0.7071)) + at.x * 0.3, at.y);
	float ragged = (vnoise(spot * vec2(90.0, 60.0)) - 0.5) * 0.6 + (vnoise(spot * 320.0) - 0.5) * 0.35;
	float splashed = wear_of.y * upright * (1.0 - smoothstep(0.55, 1.0, height / splash_height + ragged));
	float specks = smoothstep(0.62, 0.8, vnoise(spot * 420.0)) * (1.0 - smoothstep(1.0, 1.8, height / splash_height + ragged));
	splashed = max(splashed, wear_of.y * upright * specks * 0.8);
	float grey = dot(colour, vec3(0.3, 0.55, 0.15));
	colour = mix(colour, splash_colour * (0.6 + 0.6 * vnoise(spot * 150.0)), splashed * 0.85);
	occlusion = mix(occlusion, 1.0, splashed * 0.5);
	float streaks = vnoise(vec2(dot(at.xz, vec2(-n.z, n.x)) * 140.0, at.y * 9.0));
	float stain = upright * smoothstep(0.35, 0.85, streaks);
	float moss = (1.0 - upright) * smoothstep(0.45, 0.75, vnoise(at.xz * 70.0) * 0.7 + vnoise(at.xz * 260.0) * 0.3);
	moss = max(moss, upright * (1.0 - smoothstep(0.0, splash_height * 0.8, height + ragged * 0.02)) * 0.7);
	vec3 weathered = mix(vec3(grey), colour, 0.55) * (0.86 - 0.2 * stain);
	weathered = mix(weathered, moss_colour * max(grey / 0.3, 0.5), moss * 0.75);
	colour = mix(colour, weathered, wear_of.x);
}

// Ground-level occlusion: walls and steep roofs darken toward their foot, by share of the usual. A flat top (a table, a roof's
// ridge) takes none.
float foot_shade(vec3 n, float height, float share) {
	float side = 1.0 - smoothstep(0.6, 0.95, n.y);
	return 1.0 - foot_darkness * share * side * pow(1.0 - smoothstep(0.0, foot_height, height), foot_curve);
}
