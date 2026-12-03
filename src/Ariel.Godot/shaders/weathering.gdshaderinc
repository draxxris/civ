// Weathering marks shared by the city ground (city_ground.gdshader) and the wall kits (wall_masonry.gdshader): cracks
// and stains. Include hash.gdshaderinc first. Every function fades its detail out where it gets smaller than a pixel.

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

// Distance from p to the nearest border between Voronoi cells (exact, so borders are straight segments), and a random
// value shared by the two cells on either side of that border.
vec2 voronoi_border(vec2 p, uint seed) {
	vec2 n = floor(p), f = fract(p);
	vec2 mg = vec2(0.0), mr = vec2(0.0);
	float md = 8.0;
	for (int j = -1; j <= 1; j++)
		for (int i = -1; i <= 1; i++) {
			vec2 g = vec2(float(i), float(j));
			vec2 r = g + weather_point(ivec2(n + g), seed) - f;
			float d = dot(r, r);
			if (d < md) { md = d; mr = r; mg = g; }
		}
	float bd = 8.0, pair = 0.0;
	float mine = lattice_hash(ivec2(n + mg), seed + 2u);
	for (int j = -2; j <= 2; j++)
		for (int i = -2; i <= 2; i++) {
			vec2 g = mg + vec2(float(i), float(j));
			vec2 r = g + weather_point(ivec2(n + g), seed) - f;
			if (dot(mr - r, mr - r) < 1e-5) continue;
			float d = dot(0.5 * (mr + r), normalize(r - mr));
			if (d < bd) { bd = d; pair = fract(mine + lattice_hash(ivec2(n + g), seed + 2u)); }
		}
	return vec2(bd, pair);
}

// Cracks: long, straight, slightly jagged hairlines along some of the borders of a coarse Voronoi tiling `scale` cells
// to a unit, each border kept with chance `share`, so a crack runs a long way, turns at a sharp angle now and then and
// stops. A rarer, finer level adds the odd short branch. Returns the crack cover (0..1), about a pixel wide.
float crack_lines(vec2 p, float scale, float share) {
	float cover = 0.0;
	for (int level = 0; level < 2; level++) {
		float s = scale * (level == 0 ? 1.0 : 3.0);
		vec2 q = p * s;
		// A sharp jitter at two small scales, so a segment zigzags without bending.
		q += 0.012 * (vec2(weather_noise(q * 14.0, 91u), weather_noise(q * 14.0, 92u)) - 0.5)
			+ 0.006 * (vec2(weather_noise(q * 45.0, 94u), weather_noise(q * 45.0, 95u)) - 0.5);
		vec2 b = voronoi_border(q, level == 0 ? 93u : 97u);
		float keep = step(b.y, level == 0 ? share : share * 0.2);
		float w = max(fwidth(q.x), 1e-4);
		float line = 1.0 - smoothstep(0.25 * w, 1.0 * w, b.x);
		float near = clamp(1.6 - w * 30.0, 0.0, 1.0);
		cover = max(cover, line * keep * near * (level == 0 ? 1.0 : 0.6));
	}
	return cover;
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
