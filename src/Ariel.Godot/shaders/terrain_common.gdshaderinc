// Shared by terrain.gdshader, water.gdshader and river.gdshader. Repeats the engine-free blend in Ariel.Client.Core/Terrain exactly:
// WarpGrid.Sample, HexBlend.CornerTriangle, HexBlend.Weights and TerrainSnapshot.ClampedTile. Uses only texelFetch on
// RGBA8 data textures and a mipmapped albedo/height array on the Compatibility renderer (no depth or screen reads).

// Per tile, offset coordinates (col, row), one texel per tile.
// tile_a: R = terrain layer, G = feature ground, B = owner + 1, A = river edge bits (Hex.Directions order).
uniform sampler2D tile_a : filter_nearest, repeat_disable;
// tile_b: R = sight (0 hidden, 1 fogged, 2 visible), G = overlay mark (1 workable, 2 worked, 3 locked), B = hover,
// A = 255 on a tile of peak relief.
uniform sampler2D tile_b : filter_nearest, repeat_disable;
// Domain warp grid: R,G = dx and B,A = dz, each a 16-bit value mapping [0, 65535] to [-1, 1].
uniform sampler2D warp_grid : filter_nearest, repeat_disable;
// Colour table (sRGB bytes): row 0 layer colours, row 1 feature ground tints (A = strength),
// row 2 owner colours (index = owner + 1), row 3 water tints per layer (A = strength),
// row 4 ragged-edge strength per layer (A; 0 for water, so seabeds only fade into each other), R = 1 for deep ocean,
// row 5 feature looks (R = ground pattern, G = its strength, B = haze kind, A = haze density), row 6 feature haze colours,
// row 7 texture turn per layer (R = largest hex-tiling turn, 0..1 of 180°; G = mud riverbed; B = shore kind; A = the
// steepest bend of a ground whose pattern runs in unbroken lines, 0..½ of 180°, or 0 for hex tiling: see flowed_sample).
uniform sampler2D palette : filter_nearest, repeat_disable;
// RGB = sRGB albedo, A = linear height. No source_color hint: decode RGB only (see decode_colour), leaving height unchanged.
uniform sampler2DArray terrain_textures : filter_linear_mipmap, repeat_enable;
uniform int cliff_layer = 0;
uniform int seabed_layer = 0;
uniform int deep_seabed_layer = 0;
uniform int unexplored_layer = 0;
uniform int snow_layer = 0;
uniform float uv_freq = 0.38;
// Ground transitions are soft blends whose centre line wanders, instead of a fade along the straight hex edge. Each tile's
// claim on a point is its log barycentric weight plus its own wrap-safe noise field, its spread (palette row 0 alpha) and
// its texture height; a softmax of the claims gives the colour weights. Distances are world units (hex outer radius 1),
// measured at a hex edge's midpoint.
// ground_reach: furthest the noise moves a transition from the hex edge.
// ground_creep: extra distance the most spreading ground (grass) pushes into the least spreading one (desert).
// ground_detail: how far texture height frays the transition into tufts.
// ground_blend: width of the transition, from 10% to 90% of the neighbour's colour.
uniform float ground_reach = 0.4;
uniform float ground_creep = 0.12;
uniform float ground_detail = 0.12;
uniform float ground_blend = 0.35;
// cliff_blend: the same 10% to 90% width inside a cliff band, where the ground colour has to agree with the sharp step
// the height field makes on that edge.
uniform float cliff_blend = 0.2;
uniform float ground_noise_frequency = 1.4;

uniform ivec2 map_size = ivec2(1, 1);
uniform bool wrap_x = true;
uniform float period = 1.0;
uniform float sharpness = 4.0;
uniform float warp_amplitude = 0.3;
uniform ivec2 warp_size = ivec2(1, 2);
uniform vec2 warp_step = vec2(1.0, 1.0);
uniform float warp_z_min = 0.0;

#include "res://shaders/hash.gdshaderinc"

const float SQRT3 = 1.7320508075688772;

vec3 srgb_to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));
}

// Colour data is stored as sRGB. Pass `!OUTPUT_IS_SRGB` as `linear`: Forward+ and Mobile light in linear space, but the
// Compatibility renderer lights and outputs in sRGB space, like its source_color textures. Decoding there would show
// every texture as its linearised value (mid-grey rock nearly black, sand neon orange) and out of step with the props.
vec3 decode_colour(vec3 c, bool linear) {
	return linear ? srgb_to_linear(c) : c;
}

int byte_of(float v) {
	return int(round(v * 255.0));
}

vec4 palette_entry(int index, int row, bool linear) {
	vec4 c = texelFetch(palette, ivec2(index, row), 0);
	return vec4(decode_colour(c.rgb, linear), c.a);
}

// Canonical x in [0, period) on wrapping maps, so all three wrap copies sample identically.
float wrap_world_x(float x) {
	return wrap_x ? x - period * floor(x / period) : x;
}

vec2 warp_texel(int col, int row) {
	vec4 b = round(texelFetch(warp_grid, ivec2(col, row), 0) * 255.0);
	return vec2(b.r * 256.0 + b.g, b.b * 256.0 + b.a) / 65535.0 * 2.0 - 1.0;
}

// WarpGrid.Sample: bilinear, wrapping in x over the period, clamping in z.
vec2 warp_sample(vec2 p) {
	float u = (p.x - period * floor(p.x / period)) / warp_step.x;
	float fu = floor(u);
	int c0 = min(int(fu), warp_size.x - 1);
	int c1 = c0 + 1 == warp_size.x ? 0 : c0 + 1;
	float tx = u - fu;
	float v = clamp((p.y - warp_z_min) / warp_step.y, 0.0, float(warp_size.y - 1));
	int r0 = min(int(v), warp_size.y - 2);
	float tz = v - float(r0);
	vec2 top = mix(warp_texel(c0, r0), warp_texel(c1, r0), tx);
	vec2 bottom = mix(warp_texel(c0, r0 + 1), warp_texel(c1, r0 + 1), tx);
	return mix(top, bottom, tz);
}

// HexBlend.CornerTriangle: barycentric λ of the triangle of tile centres containing q; base and upper identify the hexes.
vec3 corner_lambda(vec2 q, out ivec2 base, out bool upper) {
	float aq = SQRT3 / 3.0 * q.x - q.y / 3.0;
	float ar = 2.0 * q.y / 3.0;
	float fi = floor(aq), fj = floor(ar);
	base = ivec2(int(fi), int(fj));
	float fq = aq - fi, fr = ar - fj;
	upper = fq + fr >= 1.0;
	return upper ? vec3(fq + fr - 1.0, 1.0 - fq, 1.0 - fr) : vec3(1.0 - fq - fr, fq, fr);
}

ivec2 corner_hex(ivec2 base, bool upper, int k) {
	if (upper) return k == 0 ? base + ivec2(1, 1) : k == 1 ? base + ivec2(0, 1) : base + ivec2(1, 0);
	return k == 0 ? base : k == 1 ? base + ivec2(1, 0) : base + ivec2(0, 1);
}

// HexBlend.Weights: λ^s, normalised.
vec3 blend_weights(vec3 lambda, float s) {
	vec3 l = pow(max(clamp(lambda, 0.0, 1.0), vec3(1e-6)), vec3(s));
	float sum = l.x + l.y + l.z;
	return sum > 0.0 ? l / sum : vec3(1.0 / 3.0);
}

// Odd-row offset column of an axial hex: q + floor(r / 2) (HexGrid.ToOffset).
int offset_col(ivec2 hex) {
	return hex.x + int(floor(float(hex.y) * 0.5));
}

int wrap_col(int col) {
	return wrap_x ? col - map_size.x * int(floor(float(col) / float(map_size.x))) : clamp(col, 0, map_size.x - 1);
}

// TerrainSnapshot.ClampedTile: rows beyond the north and south edge clamp to the nearest row.
ivec2 clamped_texel(ivec2 hex) {
	return ivec2(wrap_col(offset_col(hex)), clamp(hex.y, 0, map_size.y - 1));
}

// Outward unit normals of the six hex edges, in Hex.Directions order (E, NE, NW, W, SW, SE).
const vec2 EDGE_NORMAL[6] = vec2[6](
	vec2(1.0, 0.0), vec2(0.5, -0.8660254), vec2(-0.5, -0.8660254),
	vec2(-1.0, 0.0), vec2(-0.5, 0.8660254), vec2(0.5, 0.8660254));
const ivec2 DIRECTION[6] = ivec2[6](
	ivec2(1, 0), ivec2(1, -1), ivec2(0, -1), ivec2(-1, 0), ivec2(-1, 1), ivec2(0, 1));

// Hex.FromPixel: cube rounding of the unwarped world position (banker's rounding like Math.Round).
ivec2 containing_hex(vec2 p) {
	float q = SQRT3 / 3.0 * p.x - p.y / 3.0;
	float r = 2.0 * p.y / 3.0;
	float s = -q - r;
	float rq = roundEven(q), rr = roundEven(r), rs = roundEven(s);
	float dq = abs(rq - q), dr = abs(rr - r), ds = abs(rs - s);
	if (dq > dr && dq > ds) rq = -rr - rs;
	else if (dr > ds) rr = -rq - rs;
	return ivec2(int(rq), int(rr));
}

vec2 hex_centre(ivec2 hex) {
	return vec2(SQRT3 * (float(hex.x) + float(hex.y) * 0.5), 1.5 * float(hex.y));
}

bool on_map(ivec2 hex) {
	return hex.y >= 0 && hex.y < map_size.y && (wrap_x || (offset_col(hex) >= 0 && offset_col(hex) < map_size.x));
}

ivec2 texel_of(ivec2 hex) {
	return ivec2(wrap_col(offset_col(hex)), hex.y);
}

int owner_of(ivec2 hex) {
	return on_map(hex) ? byte_of(texelFetch(tile_a, texel_of(hex), 0).b) : 0;
}

// Owner border line width, shared by the terrain and the river surface drawn over it.
uniform float border_width = 0.075;
uniform bool show_borders = true;
uniform bool show_grid = false;
// Water depth over which the lines pass from the floor to the water surface; the two lie too close there to tell apart.
const float LINE_HAND_OVER_DEPTH = 0.02;

float band(float distance, float width) {
	return 1.0 - smoothstep(width * 0.7, width, distance);
}


// Hover outline coverage at offset d from the hovered hex centre.
float hover_outline(vec2 d) {
	float edge = 1.0;
	for (int k = 0; k < 6; k++) edge = min(edge, SQRT3 * 0.5 - dot(d, EDGE_NORMAL[k]));
	return smoothstep(0.02, 0.035, edge) * (1.0 - smoothstep(0.075, 0.09, edge));
}

// Geometry-only grid, clipped by perceived sight. Derivatives keep its thin strokes stable at different zoom levels.
float grid_outline(vec2 d) {
	float edge = 1.0;
	for (int k = 0; k < 6; k++) edge = min(edge, SQRT3 * 0.5 - dot(d, EDGE_NORMAL[k]));
	float aa = max(fwidth(edge), 0.002);
	return show_grid ? 1.0 - smoothstep(0.018, 0.018 + aa, edge) : 0.0;
}

// Shared terrain/water shading. The river lets the same underlying lines through via tile_lines.
vec3 map_overlays(vec2 p, vec3 colour, bool linear) {
	ivec2 hex = containing_hex(p);
	if (!on_map(hex)) return colour;
	vec4 b = texelFetch(tile_b, texel_of(hex), 0);
	int sight = byte_of(b.r);
	if (sight == 0) return colour;
	int mark = byte_of(b.g);
	if (mark == 1) colour = mix(colour, vec3(1.0), 0.16);
	else if (mark == 2) colour = mix(colour, vec3(1.0, 0.32, 0.01), 0.42);
	else if (mark == 3) colour = mix(colour, vec3(0.0), 0.5);
	vec2 d = p - hex_centre(hex);
	colour = mix(colour, vec3(0.08), grid_outline(d) * 0.65);
	int owner = owner_of(hex);
	if (!show_borders || owner == 0) return colour;
	float border = 0.0, glow = 0.0;
	for (int k = 0; k < 6; k++) {
		float edge = SQRT3 * 0.5 - dot(d, EDGE_NORMAL[k]);
		if (owner_of(hex + DIRECTION[k]) != owner) {
			border = max(border, band(edge, border_width));
			glow = max(glow, 1.0 - smoothstep(0.0, 0.32, edge));
		}
	}
	vec3 own = palette_entry(owner, 2, linear).rgb * (sight == 1 ? 0.72 : 1.0);
	colour = mix(colour, own, glow * 0.3);
	return mix(colour, own, border);
}

// Coverage of the owner border, grid and hover lines, so surfaces over the terrain can let them through.
float tile_lines(vec2 p) {
	ivec2 hex = containing_hex(p);
	if (!on_map(hex)) return 0.0;
	vec4 b = texelFetch(tile_b, texel_of(hex), 0);
	if (byte_of(b.r) == 0) return 0.0;
	vec2 d = p - hex_centre(hex);
float lines = max(b.b > 0.5 ? hover_outline(d) : 0.0, grid_outline(d));
	int owner = owner_of(hex);
	if (!show_borders || owner == 0) return lines;
	for (int k = 0; k < 6; k++)
		if (owner_of(hex + DIRECTION[k]) != owner) lines = max(lines, band(SQRT3 * 0.5 - dot(d, EDGE_NORMAL[k]), border_width));
	return lines;
}

// The grid, owner border and hover lines painted on a surface over the terrain at its own position, as the terrain
// paints them under it: returns the colour toward which to mix, with its coverage in a; hover is the hover outline's
// coverage, which glows. A raised surface (a road ribbon) paints the lines itself rather than letting the terrain's show
// through: seen at a slant, the terrain behind a pixel of the ribbon is not the point under it.
vec4 tile_line_paint(vec2 p, bool linear, out float hover) {
	hover = 0.0;
	ivec2 hex = containing_hex(p);
	if (!on_map(hex)) return vec4(0.0);
	vec4 b = texelFetch(tile_b, texel_of(hex), 0);
	int sight = byte_of(b.r);
	if (sight == 0) return vec4(0.0);
	vec2 d = p - hex_centre(hex);
	vec4 paint = vec4(vec3(0.08), grid_outline(d) * 0.65);
	int owner = owner_of(hex);
	if (show_borders && owner != 0) {
		float border = 0.0;
		for (int k = 0; k < 6; k++)
			if (owner_of(hex + DIRECTION[k]) != owner) border = max(border, band(SQRT3 * 0.5 - dot(d, EDGE_NORMAL[k]), border_width));
		vec3 own = palette_entry(owner, 2, linear).rgb * (sight == 1 ? 0.72 : 1.0);
		if (border > paint.a) paint = vec4(own, border);
	}
	if (b.b > 0.5) hover = hover_outline(d);
	return paint;
}

// Sight-only version of blend_tiles: the fogged and hidden shares at p, without any material sampling.
void sight_blend(vec2 p, out float fogged, out float hidden) {
	ivec2 base;
	bool upper;
	vec3 weights = blend_weights(corner_lambda(p + warp_sample(p) * warp_amplitude, base, upper), sharpness);
	fogged = 0.0;
	hidden = 0.0;
	for (int k = 0; k < 3; k++) {
		int sight = byte_of(texelFetch(tile_b, clamped_texel(corner_hex(base, upper, k)), 0).r);
		if (sight == 0) hidden += weights[k];
		else if (sight == 1) fogged += weights[k];
	}
	fogged /= max(1.0 - hidden, 1e-8);
}

// Water rounds over instead of following the hex edges and corners of the ground blend: a tile weighs (1 - d²/R²)² at
// a point, d the distance of the warped point from its hex's centre, so the blend is radially symmetric and a lone ocean
// tile reads as a round pool.
float water_round_weight(vec2 q, ivec2 hex, float reach) {
	vec2 d = q - hex_centre(hex);
	float w = max(0.0, 1.0 - dot(d, d) / (reach * reach));
	return w * w;
}

// The sea floor's seabeds (blend_ground) blend by the three corners of the corner triangle. No other hex centre lies
// closer than 1.5 to any point of the triangle (the nearest, across an edge's midpoint, is exactly 1.5 away), so at that
// reach the three corners alone give the full round kernel, continuous across triangle borders.
const float FLOOR_REACH = 1.5;
// The sea's coast to ocean shading takes the broader blur of the containing hex and its six neighbours: no tile further
// out lies closer than 2 to any point of the hex, so seven taps stay continuous across hex borders up to that reach.
const float OCEAN_REACH = 2.0;

// Share of deep ocean at p: the tiles' ocean flags (palette edge row R) under the broad round kernel.
float ocean_share(vec2 p) {
	vec2 q = p + warp_sample(p) * warp_amplitude;
	ivec2 hex = containing_hex(q);
	float ocean = 0.0, total = 0.0;
	for (int k = -1; k < 6; k++) {
		ivec2 tile = k < 0 ? hex : hex + DIRECTION[k];
		float w = water_round_weight(q, tile, OCEAN_REACH);
		int layer = byte_of(texelFetch(tile_a, clamped_texel(tile), 0).r);
		ocean += w * texelFetch(palette, ivec2(layer, 4), 0).r;
		total += w;
	}
	// The containing hex lies within 1 of the point, so total > 0.
	return ocean / total;
}

// Distance (world units) inland of the land/water edge, from the shares land and water of the seen corners in the warped
// barycentric blend (at an edge's midpoint ln(land/water) changes by 4/√3 a world unit), negative out over the water:
// 2 where no seen corner is water, -2 where none is land.
float shares_edge(float land, float water) {
	if (water <= 0.0) return 2.0;
	if (land <= 0.0) return -2.0;
	return (log(land) - log(water)) * SQRT3 / 4.0;
}

// shares_edge at p. Water layers have no ragged edge (palette edge row, A = 0); unexplored tiles do not vote.
float land_water_edge(vec2 p) {
	ivec2 base;
	bool upper;
	vec3 lambda = corner_lambda(p + warp_sample(p) * warp_amplitude, base, upper);
	float land = 0.0, water = 0.0;
	for (int k = 0; k < 3; k++) {
		ivec2 t = clamped_texel(corner_hex(base, upper, k));
		if (byte_of(texelFetch(tile_b, t, 0).r) == 0) continue;
		if (texelFetch(palette, ivec2(byte_of(texelFetch(tile_a, t, 0).r), 4), 0).a < 0.5) water += lambda[k];
		else land += lambda[k];
	}
	return shares_edge(land, water);
}

vec3 fog_tone(vec3 c) {
	float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
	return mix(vec3(l), c, 0.55) * 0.72;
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

// Value noise in [0, 1] that repeats every period in x (a whole number of cells per period).
float periodic_noise(vec2 p, float frequency) {
	return seeded_noise(p, frequency, 0u);
}

float periodic_fbm(vec2 p, float frequency) {
	return periodic_noise(p, frequency) * 0.57 + periodic_noise(p, frequency * 2.0) * 0.29 + periodic_noise(p, frequency * 4.0) * 0.14;
}

// Cellular noise that repeats every period in x: distance to the nearest and second-nearest jittered cell point (in
// cells) and a random value for the nearest cell; offset points from p to the nearest point (in cells).
vec3 periodic_cells(vec2 p, float frequency, uint seed, out vec2 offset) {
	int cells = max(1, int(round(period * frequency)));
	vec2 u = p * (float(cells) / period);
	vec2 f = floor(u);
	float first = 8.0, second = 8.0, value = 0.0;
	offset = vec2(0.0);
	for (int j = -1; j <= 1; j++)
		for (int i = -1; i <= 1; i++) {
			vec2 c = f + vec2(float(i), float(j));
			int x = int(mod(c.x, float(cells)));
			if (x >= cells) x -= cells;
			ivec2 cell = ivec2(x, int(c.y));
			vec2 point = c + vec2(lattice_hash(cell, seed), lattice_hash(cell, seed + 7u)) * 0.8 + 0.1;
			float d = length(u - point);
			if (d < first) {
				second = first;
				first = d;
				value = lattice_hash(cell, seed + 13u);
				offset = point - u;
			} else if (d < second) second = d;
		}
	return vec3(first, second, value);
}

// A rounded stone of the given radius (in cells) around a cell point: coverage, and a gentle dome shade, a little lit on
// the side toward the sun (north-west, like the terrain's light) and a little dark on the far side.
vec2 stone(vec3 cell, vec2 offset, float radius) {
	float cover = 1.0 - smoothstep(radius * 0.78, radius, cell.x);
	// offset points from p to the stone's centre, so it points away from the sun on the lit side.
	float facing = dot(offset / max(radius, 1e-4), vec2(0.6, 0.6));
	return vec2(cover, 1.0 + 0.26 * facing - 0.17 * smoothstep(radius * 0.5, radius, cell.x));
}

// A ragged transition between two grounds, as the share of the nearer one: claim is how far inside its reach the point
// lies (positive inside), width the transition from 10% to 90%, and footprint the same units per pixel, so far away the
// transition widens to a couple of pixels and its frayed edge does not shimmer. smoothstep rises from 10% to 90% over
// 0.61 of its span.
float ragged_band(float claim, float width, float footprint) {
	float span = max(width, 2.0 * footprint) / 0.61;
	return smoothstep(-0.5 * span, 0.5 * span, claim);
}

// The texture scale has an integer number of repeats across the period, so a period shift in world x is an integer
// shift in texture space.
vec2 terrain_uv(vec2 p, float frequency) {
	return p * (max(1.0, round(period * frequency)) / period);
}

// Hex-tiling cells per texture repeat. Each cell shows the texture with its own random offset and rotation, so the
// repeat of one image does not show. Must be a whole number so the cells also repeat with the map period.
const float HEX_CELLS = 2.0;
// How far the hex blend weights are sharpened before texture height decides the seams between cells.
const float HEX_SHARPEN = 4.0;

// The texture seen from one hex-tiling cell: turned about the cell centre by up to ±turn·180° and offset, both chosen
// by the cell's wrapped id, so the same cell one map period away looks the same.
vec4 hex_cell_sample(int layer, vec2 uv, vec2 dx, vec2 dy, ivec2 cell, int cells_x, float turn) {
	ivec2 id = ivec2(int(mod(float(cell.x), float(cells_x))), cell.y);
	if (id.x >= cells_x) id.x -= cells_x;
	uint seed = uint(layer) * 9781u + 17u;
	float angle = (lattice_hash(id, seed) * 2.0 - 1.0) * turn * PI;
	vec2 offset = vec2(lattice_hash(id, seed ^ 0x68bc21ebu), lattice_hash(id, seed ^ 0x02e5be93u));
	vec2 centre = vec2(float(cell.x) + 0.5 * float(cell.y), float(cell.y) * SQRT3 * 0.5) / HEX_CELLS;
	mat2 r = mat2(vec2(cos(angle), sin(angle)), vec2(-sin(angle), cos(angle)));
	return textureGrad(terrain_textures, vec3(r * (uv - centre) + centre + offset, float(layer)), r * dx, r * dy);
}

// Ground whose pattern runs in lines (sea floor ripples, palette row 7 A > 0) takes one continuous texture map instead
// of hex tiling, so its lines never break at a cell seam: the texture is pushed across its lines by a broad, wrap-safe
// field, and each line follows that field as one unbroken curve. The push only moves lines along the texture's v axis,
// so they never cross. A is the steepest bend, 0..½ of 180°: the field's slope reaches about tan(A·180°). The texture's
// own repeat runs along each line rather than across a grid of cells.
const float FLOW_FREQUENCY = 0.11;
float texture_flow(vec2 world) {
	return (seeded_noise(world, FLOW_FREQUENCY, 61u) - 0.5) * 1.4 + (seeded_noise(world, FLOW_FREQUENCY * 2.3, 62u) - 0.5) * 0.6;
}

vec4 flowed_sample(int layer, vec2 uv, vec2 dx, vec2 dy, vec2 p, float curve, float uv_per_world) {
	// Value noise of this mix changes by up to about 2.2·frequency a world unit, so this amplitude gives slopes near
	// tan(curve·180°) at their steepest.
	float reach = tan(curve * PI) / (2.2 * FLOW_FREQUENCY);
	vec2 at = uv + vec2(0.0, texture_flow(p) * reach * uv_per_world);
	return textureGrad(terrain_textures, vec3(at, float(layer)), dx, dy);
}

// Hex-tiled texture sample (after Mikkelsen, "Practical Real-Time Hex-Tiling", 2022): three cells of a triangular
// lattice blend with sharpened weights, and texture height decides which cell's ground lies on top at the seams.
// dp = screen derivatives of p (dFdx, dFdy), taken by the caller outside any branch.
vec4 hex_tiled(int layer, vec2 p, vec4 dp) {
	float repeats = max(1.0, round(period * uv_freq));
	vec2 uv = p * (repeats / period);
	vec2 dx = dp.xy * (repeats / period), dy = dp.zw * (repeats / period);
	int cells_x = int(repeats * HEX_CELLS);
	vec4 turns = texelFetch(palette, ivec2(layer, 7), 0);
	if (turns.a > 0.0) return flowed_sample(layer, uv, dx, dy, p, turns.a, repeats / period);
	float turn = turns.r;
	// Lattice coordinates on the basis (1, 0), (½, √3/2): a shift in x moves only the first, by whole cells per period.
	vec2 st = uv * HEX_CELLS;
	vec2 skew = vec2(st.x - st.y / SQRT3, st.y * 2.0 / SQRT3);
	vec2 cell = floor(skew);
	vec2 f = skew - cell;
	ivec2 c = ivec2(cell);
	ivec2 v0, v1, v2;
	vec3 w;
	if (f.x + f.y < 1.0) {
		v0 = c; v1 = c + ivec2(1, 0); v2 = c + ivec2(0, 1);
		w = vec3(1.0 - f.x - f.y, f.x, f.y);
	} else {
		v0 = c + ivec2(1, 1); v1 = c + ivec2(0, 1); v2 = c + ivec2(1, 0);
		w = vec3(f.x + f.y - 1.0, 1.0 - f.x, 1.0 - f.y);
	}
	vec4 a = hex_cell_sample(layer, uv, dx, dy, v0, cells_x, turn);
	vec4 b = hex_cell_sample(layer, uv, dx, dy, v1, cells_x, turn);
	vec4 e = hex_cell_sample(layer, uv, dx, dy, v2, cells_x, turn);
	w = pow(w, vec3(HEX_SHARPEN)) * (vec3(a.a, b.a, e.a) + 0.15);
	w /= max(w.x + w.y + w.z, 1e-6);
	return a * w.x + b * w.y + e * w.z;
}

// Most a patch partner covers the base ground: a faint hint of it, not a splotch.
uniform float patch_opacity = 0.16;

// A layer's ground, with its patch partner (palette row 4: G = patch layer + 1, B = share) showing through in places.
// The partner's texture height frays the patch edges.
vec4 material_sample(int layer, vec2 p, vec4 dp, bool linear) {
	vec4 sample_colour = hex_tiled(layer, p, dp);
	vec4 edge = texelFetch(palette, ivec2(layer, 4), 0);
	int partner = byte_of(edge.g) - 1;
	float share = edge.b;
	if (partner >= 0 && share > 0.0) {
		uint seed = uint(layer) * 131u + 900u;
		float n = seeded_noise(p, 0.6, seed) * 0.65 + seeded_noise(p, 1.8, seed + 1u) * 0.35;
		// Value noise of this mix is roughly normal around ½; this threshold covers about the share of the ground.
		float threshold = 0.5 + 0.2 * (1.0 - 2.0 * share);
		float reach = n - threshold;
		if (reach > -0.1) {
			vec4 other = hex_tiled(partner, p, dp);
			// Fine noise and texture heights fray the edge into tufts; the partner only tints the base ground.
			float fray = (seeded_noise(p, 5.0, seed + 3u) - 0.5) * 0.35 + (other.a - sample_colour.a) * 0.5;
			float cover = smoothstep(-0.3, 0.3, reach * 3.0 + fray);
			sample_colour = mix(sample_colour, other, cover * patch_opacity);
		}
	}
	return vec4(decode_colour(sample_colour.rgb, linear), sample_colour.a);
}

// A layer's texture height at p relative to its own mean there (its coarsest mips, sampled with a footprint many times
// the pixel's), around 0.5: frays an edge into the ground's own tufts equally for every ground, so a texture that is high
// all over does not push its ground further in.
float ground_relief(int layer, vec2 p, vec4 dp, bool linear) {
	return material_sample(layer, p, dp, linear).a - material_sample(layer, p, dp * 256.0, linear).a + 0.5;
}

// Broad, gentle colour drift over the land so wide areas of one ground are not even: brightness, and a shift
// between drier (warmer) and lusher (greener) tones.
uniform float macro_strength = 1.0;
vec3 macro_variation(vec2 p, vec3 colour) {
	float light = seeded_noise(p, 0.3, 801u);
	float lush = seeded_noise(p, 0.2, 803u);
	float l = dot(colour, vec3(0.2126, 0.7152, 0.0722));
	vec3 tone = mix(colour * vec3(1.03, 1.0, 0.94), colour * vec3(0.96, 1.03, 0.97), smoothstep(0.3, 0.7, lush));
	vec3 varied = mix(vec3(l), tone, 1.0 + (lush - 0.5) * 0.12) * mix(0.9, 1.08, smoothstep(0.2, 0.8, light));
	return mix(colour, max(varied, vec3(0.0)), macro_strength);
}

// Noise in [-1, 1] for one tile's ground claim. Each tile has its own field, seeded by its canonical texel so wrap copies
// agree, so two neighbours disagree and their shared edge wanders.
float ground_noise(vec2 p, ivec2 texel) {
	uint seed = uint(texel.x) * 73856093u ^ uint(texel.y) * 19349663u;
	float f = ground_noise_frequency;
	float n = seeded_noise(p, f, seed) * 0.53 + seeded_noise(p, f * 2.0, seed ^ 0x9e3779b9u) * 0.29
		+ seeded_noise(p, f * 4.0, seed ^ 0x85ebca6bu) * 0.18;
	return clamp((n - 0.5) * 4.5, -1.0, 1.0);
}

// Feature ground patterns (FeatureGround order) in palette row 5.
const int GROUND_POOLS = 1;
const int GROUND_FERTILE = 2;
const int GROUND_SPRING = 3;
const int GROUND_BLIGHT = 4;
const int GROUND_FLOES = 5;
const int GROUND_SQUALL = 6;
const int GROUND_CRATER = 7;
// Broad enough that forest shade and feature patterns have no visible hex outline.
const float SHADE_SHARPNESS = 2.0;

int ground_pattern(int feature_ground) {
	return byte_of(texelFetch(palette, ivec2(feature_ground, 5), 0).r);
}

// Shares of the feature ground patterns at p under the broad shade weights over seen tiles, each times its strength:
// a = (pools, fertile, spring, blight), b = (floes, squall, crater, peak relief). The last is the share of peak tiles,
// which is what mountain paint and mountain light key on; altitude alone cannot tell a mountain from a hill on lifted
// ground.
void feature_shares(vec2 p, out vec4 a, out vec4 b) {
	ivec2 base;
	bool upper;
	vec3 soft = blend_weights(corner_lambda(p + warp_sample(p) * warp_amplitude, base, upper), SHADE_SHARPNESS);
	a = vec4(0.0);
	b = vec4(0.0);
	float seen = 0.0;
	for (int k = 0; k < 3; k++) {
		ivec2 t = clamped_texel(corner_hex(base, upper, k));
		vec4 tile = texelFetch(tile_b, t, 0);
		if (byte_of(tile.r) == 0) continue;
		seen += soft[k];
		vec4 look = texelFetch(palette, ivec2(byte_of(texelFetch(tile_a, t, 0).g), 5), 0);
		int pattern = byte_of(look.r);
		float w = soft[k] * look.g;
		if (pattern == GROUND_POOLS) a.x += w;
		else if (pattern == GROUND_FERTILE) a.y += w;
		else if (pattern == GROUND_SPRING) a.z += w;
		else if (pattern == GROUND_BLIGHT) a.w += w;
		else if (pattern == GROUND_FLOES) b.x += w;
		else if (pattern == GROUND_SQUALL) b.y += w;
		else if (pattern == GROUND_CRATER) b.z += w;
		b.w += soft[k] * tile.a;
	}
	a /= max(seen, 1e-8);
	b /= max(seen, 1e-8);
}

// Distance from p to the nearest river edge of its own hex, or 2 when the hex has none.
float river_edge_distance(vec2 p) {
	ivec2 hex = containing_hex(p);
	if (!on_map(hex)) return 2.0;
	int bits = byte_of(texelFetch(tile_a, texel_of(hex), 0).a);
	vec2 d = p - hex_centre(hex);
	float best = 2.0;
	for (int k = 0; k < 6; k++)
		if ((bits & (1 << k)) != 0) best = min(best, SQRT3 * 0.5 - dot(d, EDGE_NORMAL[k]));
	return best;
}

// Feature ground patterns over the blended ground colour. glow is light the ground gives off (fallout specks), wet the
// share of standing water (glossy) at p.
vec3 feature_ground(vec2 p, vec3 land, vec4 a, vec4 b, bool linear, out vec3 glow, out float wet) {
	glow = vec3(0.0);
	wet = 0.0;
	float lum = dot(land, vec3(0.2126, 0.7152, 0.0722));
	if (a.x > 0.001) {
		// Pools: small, dark, still pools in the hollows of a wandering field, ringed by black mud; tussocks between
		// stay green. A coarse field decides where pools gather, a fine one gives them ragged shores.
		float n = seeded_noise(p, 5.5, 41u) * 0.5 + seeded_noise(p, 12.0, 42u) * 0.32 + seeded_noise(p, 27.0, 53u) * 0.18;
		float gather = smoothstep(0.25, 0.75, seeded_noise(p, 1.6, 54u));
		float level = 1.0 - 0.5 * a.x * mix(0.55, 1.15, gather);
		float pool = smoothstep(level, level + 0.025, n);
		float mud = smoothstep(level - 0.07, level, n) * (1.0 - pool);
		vec3 water = decode_colour(vec3(0.2, 0.25, 0.22), linear) * mix(0.7, 1.05, seeded_noise(p, 16.0, 43u));
		vec3 tussock = land * decode_colour(vec3(0.86, 0.95, 0.72), linear);
		land = mix(land, tussock, 0.5 * a.x);
		land = mix(land, land * 0.5, mud * 0.85);
		land = mix(land, water, pool);
		wet = max(wet, pool * 0.6);
	}
	if (a.y > 0.001) {
		// Fertile: lush green growth and dark wet silt, thickest along the tile's river.
		float riverside = 1.0 - smoothstep(0.05, 0.75, river_edge_distance(p));
		float strength = a.y * mix(0.55, 1.0, riverside);
		float patches = smoothstep(0.3, 0.7, seeded_noise(p, 2.6, 44u) * 0.7 + seeded_noise(p, 9.0, 45u) * 0.3);
		vec3 lush = decode_colour(vec3(0.33, 0.52, 0.18), linear) * (0.75 + 0.5 * lum);
		vec3 silt = decode_colour(vec3(0.34, 0.29, 0.2), linear) * (0.8 + 0.4 * lum);
		vec3 fertile = mix(lush, mix(lush, silt, 0.6), (1.0 - patches) * (0.4 + 0.6 * riverside));
		land = mix(land, fertile, strength * 0.85);
	}
	if (a.z > 0.001) {
		// Spring: a small pool of clear water at the hex centre in a ring of damp, green ground.
		ivec2 hex = containing_hex(p);
		if (on_map(hex) && ground_pattern(byte_of(texelFetch(tile_a, texel_of(hex), 0).g)) == GROUND_SPRING) {
			vec2 d = p - hex_centre(hex);
			float wobble = (seeded_noise(p, 5.0, 46u) - 0.5) * 0.1;
			float r = length(d * vec2(1.0, 1.2)) + wobble;
			float pool = 1.0 - smoothstep(0.3, 0.315, r);
			float damp = (1.0 - smoothstep(0.3, 0.62, r)) * (1.0 - pool);
			vec3 water = mix(decode_colour(vec3(0.12, 0.5, 0.5), linear), decode_colour(vec3(0.04, 0.26, 0.34), linear),
				1.0 - smoothstep(0.0, 0.3, r));
			vec3 sand = land * decode_colour(vec3(0.7, 0.62, 0.5), linear);
			vec3 green = decode_colour(vec3(0.33, 0.45, 0.2), linear) * (0.8 + 0.4 * lum);
			land = mix(land, mix(sand, green, smoothstep(0.34, 0.42, r) * seeded_noise(p, 9.0, 47u)), damp * a.z);
			land = mix(land, water, pool);
			wet = max(wet, pool + damp * 0.3);
		}
	}
	if (a.w > 0.001) {
		// Blight: bleached, sickly yellow ground with dark scorch blotches and a few faintly glowing specks.
		vec3 sick = vec3(lum) * decode_colour(vec3(1.08, 1.02, 0.56), linear);
		float scorch = smoothstep(0.55, 0.8, seeded_noise(p, 3.4, 48u) * 0.65 + seeded_noise(p, 11.0, 49u) * 0.35);
		vec3 blighted = mix(sick, sick * decode_colour(vec3(0.42, 0.36, 0.26), linear), scorch);
		land = mix(land, blighted, a.w * 0.8);
		float speck = smoothstep(0.86, 0.95, seeded_noise(p, 26.0, 50u)) * (1.0 - scorch);
		glow = decode_colour(vec3(0.55, 0.75, 0.12), linear) * speck * a.w * 0.6;
	}
	if (b.y > 0.001) {
		// Squall: the storm's cloud shadow darkens the shore around it.
		land *= 1.0 - 0.45 * b.y;
	}
	if (b.z > 0.001) {
		// Crater: dark ash and cinders over the volcano's flanks, in streaks.
		float streak = seeded_noise(p * vec2(1.0, 0.45), 5.0, 51u) * 0.6 + seeded_noise(p, 13.0, 52u) * 0.4;
		vec3 ash = decode_colour(vec3(0.2, 0.18, 0.17), linear) * mix(0.7, 1.3, streak);
		land = mix(land, ash, b.z * mix(0.55, 0.85, smoothstep(0.35, 0.65, streak)));
	}
	return land;
}

// Hidden tiles supply only cloud coverage, never their true material. Sight and water tint retain geometric weights.
// Ground colour is a softmax of the tiles' claims, ln λ plus a bounded shift. Along a corner-triangle border the opposite
// vertex has λ = 0, so its claim falls to -∔: it contributes nothing on either side and the colour is continuous.
// cliff is the sharp cliff share at the point: inside that band the transition drops its wander and narrows to the step's
// own width, so the raised side keeps its ground up to the hex edge instead of taking the colour of the tile below it.
void blend_ground(vec2 p, bool linear, float rock_weight, float snow_weight, float cliff, vec4 looks_a, vec4 looks_b,
		out vec3 land, out vec4 water_tint, out float fogged, out float hidden, out vec3 weights, out vec3 glow, out float wet) {
	ivec2 base;
	bool upper;
	vec2 q = p + warp_sample(p) * warp_amplitude;
	vec3 lambda = corner_lambda(q, base, upper);
	weights = blend_weights(lambda, sharpness);
	// The round water kernel of each seen water corner (0 for land and hidden corners).
	vec3 water_round = vec3(0.0);
	bvec3 water_corner = bvec3(false);
	// At an edge midpoint (λ = ½, ½) ln λA - ln λB changes by 4/√3 per world unit, so a claim difference d moves the edge
	// by d·√3/4. Nearer the hex corners ln λ is steeper and the same claims move edges less.
	const float CLAIM_PER_UNIT = 4.0 / SQRT3;
	vec3 colours[3];
	vec3 claims = vec3(-1e4);
	// World size of a pixel. Claims can swap corners at triangle borders, so take derivatives of p, not of the claims.
	vec2 fp = fwidth(p);
	vec4 dp = vec4(dFdx(p), dFdy(p));
	float footprint = 2.0 * max(fp.x, fp.y);
	water_tint = vec4(0.0);
	fogged = 0.0;
	hidden = 0.0;
	// Rock shows only on steep faces and under snow; skip its texture elsewhere.
	vec4 rock_sample = rock_weight > 0.0 || snow_weight > 0.0 ? material_sample(cliff_layer, p, dp, linear) : vec4(0.0, 0.0, 0.0, 0.5);
	vec3 rock = rock_sample.rgb;
	vec3 snow = snow_weight > 0.0 ? material_sample(snow_layer, p, dp, linear).rgb : vec3(0.0);
	// Snow settles in the rock's low crevices first, so thin cover follows the stone. Below it, a frost lightens the bare
	// rock. Height shifts the coverage rather than thresholding it, so the fade stays broad and survives mipmapping.
	float snow_mask = smoothstep(0.18, 0.82, snow_weight + (0.5 - rock_sample.a) * 0.55);
	float frost = 0.2 * smoothstep(0.0, 0.5, snow_weight);
	vec3 soft = blend_weights(lambda, SHADE_SHARPNESS);
	vec4 shade = vec4(0.0);
	float soft_seen = 0.0;
	int cached_layer = -1;
	vec4 cached_material = vec4(0.0);
	for (int k = 0; k < 3; k++) {
		colours[k] = vec3(0.0);
		ivec2 t = clamped_texel(corner_hex(base, upper, k));
		int sight = byte_of(texelFetch(tile_b, t, 0).r);
		if (sight == 0) {
			hidden += weights[k];
			continue;
		}
		soft_seen += soft[k];
		vec4 a = texelFetch(tile_a, t, 0);
		int layer = byte_of(a.r);
		// Neighbouring corners of the same ground share one sample: inside a region of one terrain that is all three.
		vec4 material;
		if (layer == cached_layer) material = cached_material;
		else {
			material = material_sample(layer, p, dp, linear);
			cached_layer = layer;
			cached_material = material;
		}
		float spread = texelFetch(palette, ivec2(layer, 0), 0).a;
		// Two noises in [-1, 1] differ by up to 2, the spreads by up to 1: each term's largest edge shift is its uniform.
		float ragged = texelFetch(palette, ivec2(layer, 4), 0).a;
		if (ragged < 0.5) {
			water_corner[k] = true;
			water_round[k] = water_round_weight(q, corner_hex(base, upper, k), FLOOR_REACH);
		}
		float shift = ragged * (0.5 * ground_reach * ground_noise(p, t) + ground_detail * material.a) + ground_creep * spread;
		claims[k] = log(max(lambda[k], 1e-6)) + shift * (1.0 - cliff) * CLAIM_PER_UNIT;
		vec3 c = mix(material.rgb, rock, rock_weight);
		vec4 slime = palette_entry(layer, 3, linear);
		colours[k] = mix(c, slime.rgb, slime.a);
		// Feature ground (forest floor) is shade under props, not ground: it fades softly instead of following the edge.
		vec4 tint = palette_entry(byte_of(a.g), 1, linear);
		shade += soft[k] * vec4(tint.rgb * tint.a, tint.a);
		if (sight == 1) fogged += weights[k];
		water_tint += weights[k] * slime;
	}
	land = vec3(0.0);
	glow = vec3(0.0);
	wet = 0.0;
	if (hidden < 1.0 - 1e-5) {
		float highest = max(claims.x, max(claims.y, claims.z));
		// At least the edge width, widened to a few pixels far away so the ragged edge does not shimmer.
		// Softmax: exp(s·claim) = λ^s · e^(s·shift), the sharpened blend weights with the noise moving the transition.
		// Across an edge the claim difference changes by CLAIM_PER_UNIT per world unit, and 10% to 90% is a difference of
		// 2·ln 9 / s. Far away the width grows to a few pixels so the wandering line does not shimmer. A cliff takes the
		// width down to the face's own, because the colour there has to agree with the step in the ground.
		float width = mix(ground_blend, cliff_blend, cliff);
		float s = 2.0 * log(9.0) / (max(width, footprint) * CLAIM_PER_UNIT);
		// Hidden corners keep a claim of -1e4, so their weight underflows to zero.
		vec3 adjusted = exp(s * (claims - vec3(highest)));
		adjusted /= adjusted.x + adjusted.y + adjusted.z;
		// The sea floor: the water corners keep their share against the land, so the shore stays where it was, but split it
		// among themselves by the round water kernel (water_round_weight, FLOOR_REACH), so seabeds round over into each
		// other. A trace of the edge blend keeps the split defined where every water corner lies beyond the kernel's reach,
		// which happens only where the water's own share has faded to nothing.
		vec3 water_adjusted = vec3(water_corner) * adjusted;
		float water_total = water_adjusted.x + water_adjusted.y + water_adjusted.z;
		vec3 round_split = water_round + 1e-4 * water_adjusted;
		float round_total = round_split.x + round_split.y + round_split.z;
		if (round_total > 0.0) adjusted = adjusted - water_adjusted + round_split * (water_total / round_total);
		land = colours[0] * adjusted.x + colours[1] * adjusted.y + colours[2] * adjusted.z;
		land = macro_variation(p, land);
		// Shade, water tint and fog use smooth geometric weights over the revealed corners, not the ragged ground edge.
		shade /= max(soft_seen, 1e-8);
		land = land * (1.0 - shade.a) + shade.rgb;
		land = feature_ground(p, land, looks_a, looks_b, linear, glow, wet);
		// Snow caps by altitude cover whatever the summit tile is made of; fog then tones them like the ground.
		land = mix(land, mix(land, snow, 0.55), frost);
		land = mix(land, snow, snow_mask);
		float geometric_seen = max(1.0 - hidden, 1e-8);
		water_tint /= geometric_seen;
		fogged /= geometric_seen;
		land = mix(land, fog_tone(land), fogged);
		glow *= (1.0 - fogged) * (1.0 - hidden);
	}
}

void blend_tiles(vec2 p, bool linear, float rock_weight, float snow_weight, out vec3 land, out vec4 water_tint, out float fogged, out float hidden, out vec3 weights) {
	vec4 a, b;
	feature_shares(p, a, b);
	vec3 glow;
	float wet;
	// Surfaces drawn over the ground take the unsharpened blend: they hide the transition anyway.
	blend_ground(p, linear, rock_weight, snow_weight, 0.0, a, b, land, water_tint, fogged, hidden, weights, glow, wet);
}

// Two wrap-safe scrolling samples of the cloud layer, plus periodic coverage noise. Fully hidden means full cover.
vec4 clouds(vec2 p, float hidden, float time, bool linear) {
	vec2 slow_p = p + vec2(time * 0.05, time * 0.012);
	vec2 fast_p = p + vec2(-time * 0.11, time * 0.03);
	vec3 slow = decode_colour(texture(terrain_textures, vec3(terrain_uv(slow_p, 0.12), float(unexplored_layer))).rgb, linear);
	vec3 fast = decode_colour(texture(terrain_textures, vec3(terrain_uv(fast_p, 0.19).yx + vec2(0.23, 0.49), float(unexplored_layer))).rgb, linear);
	float n = periodic_fbm(slow_p, 0.22) * 0.65 + periodic_fbm(fast_p, 0.55) * 0.35;
	vec3 colour = mix(slow, fast, 0.35) * mix(0.8, 1.12, n);
	float cover = smoothstep(0.3, 0.7, hidden + (n - 0.5) * 0.4);
	return vec4(colour, cover);
}

// Ground, water and props in the shadow the terrain casts (ChunkSunlight; the sun never moves, so it is worked out when a
// chunk is built) darken toward the cool shade of a mountain face turned from the sun by this much.
// ScatterRenderer.CastShade dims props to match.
uniform float cast_shadow = 0.5;

// The shade of the terrain's cast shadow for the sunlight a point gets (1 in full sun).
vec3 cast_shade(float sunlight) {
	return mix(vec3(1.0 - cast_shadow) * vec3(0.94, 0.97, 1.04), vec3(1.0), sunlight);
}

// The light the tree crowns let through to the ground here (CanopyShadeTexture): one layer per terrain chunk, a chunk's
// layer spanning canopy_chunk_size from its north-west corner, chunks in rows from z = canopy_z0. The mip level comes
// from the texels a pixel spans of the unbroken world position, so it does not jump at a chunk's edge.
uniform sampler2DArray canopy_shade : hint_default_white, filter_linear_mipmap, repeat_disable;
uniform ivec2 canopy_chunks = ivec2(1, 1);
uniform vec2 canopy_chunk_size = vec2(6.9282, 6.0);
uniform float canopy_z0 = -3.0;
// The trees whose litter patches meet here (CanopyShadeTexture), unfiltered, in the same layout as canopy_shade.
uniform sampler2DArray canopy_owners : filter_nearest, repeat_disable;

// A point's place in the canopy layout: its chunk's layer in z, and where it lies across that chunk (0 to 1) in xy.
vec3 canopy_place(vec2 p) {
	vec2 q = vec2(wrap_world_x(p.x), p.y - canopy_z0) / canopy_chunk_size;
	ivec2 cell = clamp(ivec2(floor(q)), ivec2(0), canopy_chunks - 1);
	return vec3(q - vec2(cell), float(cell.y * canopy_chunks.x + cell.x));
}

vec4 canopy(vec2 p) {
	vec2 g = p * vec2(textureSize(canopy_shade, 0).xy) / canopy_chunk_size;
	float lod = max(0.0, log2(max(length(dFdx(g)), length(dFdy(g)))));
	return textureLod(canopy_shade, canopy_place(p), lod);
}

// The trees whose own litter patches meet here, as bytes (ChunkSunlight.CanopyShade): the litter codes of the two whose
// litter lies thickest, and the first's share of the blend between their patches; a zero share where no litter lies.
ivec3 canopy_owners_at(vec2 p) {
	vec3 place = canopy_place(p);
	ivec2 size = textureSize(canopy_owners, 0).xy;
	ivec2 texel = clamp(ivec2(floor(place.xy * vec2(size))), ivec2(0), size - 1);
	vec4 owners = texelFetch(canopy_owners, ivec3(texel, int(place.z)), 0);
	return ivec3(round(owners.rgb * 255.0));
}

float canopy_light(vec2 p) {
	return canopy(p).r;
}

// The sky the tree crowns leave open over the ground here: 0 under the middle of a crown, 1 in the open.
float canopy_sky(vec2 p) {
	return canopy(p).g;
}

// How much of the leaf litter here is shed needles (under conifers) and fallen fronds (under palms), the rest being
// broad leaves: (1, 0) under conifers only.
vec2 canopy_litter(vec2 p) {
	return canopy(p).ba;
}
