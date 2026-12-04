// Weathering marks shared by the city ground (city_ground.gdshader) and the wall kits (wall_masonry.gdshader): noise,
// stains and cracks. Include hash.gdshaderinc first. Every function fades its detail out where it gets smaller than a
// pixel.

float weather_noise(vec2 p, uint seed) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	ivec2 c = ivec2(i);
	return mix(mix(lattice_hash(c, seed), lattice_hash(c + ivec2(1, 0), seed), u.x),
		mix(lattice_hash(c + ivec2(0, 1), seed), lattice_hash(c + ivec2(1, 1), seed), u.x), u.y);
}

vec2 weather_point(ivec2 cell, uint seed) {
	return vec2(lattice_hash(cell, seed), lattice_hash(cell, seed + 1u));
}

// Cracks from the crack atlas (src/Ariel.Godot/Weathering/cracks.png, tools/art/crack_textures.py): CRACK_COLS x
// CRACK_ROWS cells, each one crack decal across a unit square. q is in cells, one to a slab: a cell holds a crack with
// chance `share`, picked from the atlas and turned or mirrored one of eight ways, so a crack stops at the slab's joints.
// Mipmaps thin a far crack into a faint line, so it never shimmers. Returns (cover, shade inside the crack, grime round
// it), each 0..1.
const float CRACK_COLS = 4.0;
const float CRACK_ROWS = 3.0;

vec3 crack_cell(sampler2D atlas, vec2 q, float share, uint seed) {
	// The derivatives first: they must be taken where every pixel of a quad still runs.
	vec2 dx = dFdx(q), dy = dFdy(q);
	ivec2 c = ivec2(floor(q));
	if (lattice_hash(c, seed) >= share) return vec3(0.0, 0.0, 0.0);
	vec2 f = fract(q);
	uint turn = uint(lattice_hash(c, seed + 1u) * 8.0);
	if ((turn & 1u) != 0u) { f.x = 1.0 - f.x; dx.x = -dx.x; dy.x = -dy.x; }
	if ((turn & 2u) != 0u) { f.y = 1.0 - f.y; dx.y = -dx.y; dy.y = -dy.y; }
	if ((turn & 4u) != 0u) { f = f.yx; dx = dx.yx; dy = dy.yx; }
	float pick = floor(lattice_hash(c, seed + 2u) * CRACK_COLS * CRACK_ROWS);
	vec2 size = vec2(CRACK_COLS, CRACK_ROWS);
	vec2 origin = vec2(mod(pick, CRACK_COLS), floor(pick / CRACK_COLS));
	vec3 t = textureGrad(atlas, (origin + f) / size, dx / size, dy / size).rgb;
	// The shade is stored times the cover; undo that so a thin far crack keeps its shade.
	return vec3(t.r, t.g / max(t.r, 1e-3), t.b);
}

// Stains: lopsided blots, a few cells in a hundred holding one. Each is stretched along a random direction, its rim
// broken by noise, with a smaller splash thrown off to one side. Returns how strong the stain is at p (0..1).
float stain_blots(vec2 p, float scale, float share) {
	vec2 q = p * scale;
	vec2 cell = floor(q);
	float w = max(fwidth(q.x), 1e-4);
	float blot = 0.0;
	for (int j = -1; j <= 1; j++)
		for (int i = -1; i <= 1; i++) {
			ivec2 c = ivec2(cell) + ivec2(i, j);
			if (lattice_hash(c, 101u) > share) continue;
			float r = 0.18 + 0.2 * lattice_hash(c, 102u);
			float stretch = 1.0 + 1.4 * lattice_hash(c, 103u);
			float a = lattice_hash(c, 104u) * 6.2832;
			vec2 axis = vec2(cos(a), sin(a));
			vec2 d = q - (vec2(c) + 0.5 + 0.3 * (weather_point(c, 105u) - 0.5));
			vec2 local = vec2(dot(d, axis) / stretch, dot(d, vec2(-axis.y, axis.x)));
			// A ragged rim: low and high frequency noise push the edge in and out unevenly.
			float rag = 0.55 * (weather_noise(q * 2.2 + vec2(c) * 3.1, 106u) - 0.5) + 0.25 * (weather_noise(q * 7.0, 107u) - 0.5);
			float e = length(local) / r + rag;
			// The splash: a small blot further along the stretch.
			vec2 s = local - vec2(1.3 * r * (lattice_hash(c, 108u) > 0.5 ? 1.0 : -1.0), 0.2 * r);
			float e2 = length(s) / (0.35 * r) + rag;
			float tone = 0.55 + 0.45 * lattice_hash(c, 109u);
			// Darkest toward the middle, with a slightly darker rim where the stain dried.
			float body = 1.0 - smoothstep(0.75, 1.0 + w * 2.0, e);
			float rim = smoothstep(0.6, 0.85, e) * body * 0.3;
			blot = max(blot, max(body * (0.7 + 0.3 * smoothstep(1.0, 0.0, e)) + rim, 1.0 - smoothstep(0.75, 1.0, e2)) * tone);
		}
	return clamp(blot, 0.0, 1.0) * clamp(1.5 - w * 3.0, 0.0, 1.0);
}
