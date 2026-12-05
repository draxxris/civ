// The ground under a city (CityRenderer.Ground.cs): 0 packed earth, 1 cobblestone, 2 concrete, 3 the trodden earth and
// straw at the foot of a building on earth, 4 asphalt streets (src/Ariel.Godot/Ground/asphalt.png, with lane markings and
// zebra crossings painted from the street coordinates CityRenderer.Strip gives it), 5 park lawn, 6 plaza paving, 7 a
// lane trodden into earth and 8 a lane of setts, the streets a town without a grid runs from its centre to each road. The
// lanes are one network (CityRenderer.Lanes.cs): round the centre a hub takes their smooth union, so edges and kerbs
// bend round each corner and the lanes meet once; beyond it each lane is a strip that widens to the road it meets. The
// mesh is draped
// on the height field; vertex colour is the fog shade and alpha the feathered rim. The patterns are procedural in map
// space, so every wrap copy shows the same ground, and fade to their mean colour where they get smaller than a pixel.
// Every ground weathers a little (weathering.gdshaderinc): the odd broad stain and lopsided blot, and on the paved
// grounds a few cracks from the crack atlas (src/Ariel.Godot/Weathering/cracks.png), one to a slab, so they stop at its
// joints.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert, specular_disabled;

uniform int ground_kind = 0;
// Pull each vertex this fraction of its view distance toward the camera, as ground_decal does, so the patch wins
// against the terrain where the coarse terrain lattice bulges above the sampled field.
uniform float depth_pull = 0.0025;
uniform sampler2D cracks_texture : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D asphalt_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one asphalt texture tile.
uniform float asphalt_tile = 0.05;
// Half a grid street's width (CityLayout.GridStreetHalfWidth), and the paint of its markings.
uniform float street_half_width = 0.025;
uniform vec3 paint = vec3(0.72, 0.71, 0.66);
// CityLayout.GridPitch: on a grid street, crossings lie at whole multiples of it along the street.
uniform float grid_pitch = 0.28;
// The lanes' directions (Hex.Directions order), and how far their union rounds the corners between them.
uniform vec2 lane_directions[6];
uniform float lane_fillet = 0.08;

varying vec2 ground_pos;
// On a street: the distance along it and the side across it (-1 to 1), and its length.
varying vec2 street;
varying float street_length;
// UV2. On a lane: x the mask of the city's lanes, y the half width on a lane's strip, 0 on the hub. On an asphalt
// street: x its length, y 1 on the grid (street_markings).
varying vec2 lane_info;

#include "res://shaders/hash.gdshaderinc"
#include "res://shaders/weathering.gdshaderinc"

// p is always a whole cell coordinate.
vec2 hash2(vec2 p) {
	return vec2(lattice_hash(ivec2(p), 51u), lattice_hash(ivec2(p), 52u));
}

float hash(vec2 p) {
	return lattice_hash(ivec2(p), 53u);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

// Distance to the nearest cell border (F2 - F1) and the id of the nearest cell.
vec3 voronoi(vec2 p) {
	vec2 cell = floor(p);
	float d1 = 8.0, d2 = 8.0;
	vec2 id = vec2(0.0);
	for (int j = -1; j <= 1; j++)
		for (int i = -1; i <= 1; i++) {
			vec2 c = cell + vec2(float(i), float(j));
			vec2 q = c + 0.15 + 0.7 * hash2(c);
			float d = length(p - q);
			if (d < d1) { d2 = d1; d1 = d; id = c; }
			else if (d < d2) { d2 = d; }
		}
	return vec3(d2 - d1, id);
}

// Loose straw lying flat: in each cell a few thin strands at random angles. Returns the straw colour and how much of
// the ground it covers, which is about density. Far away the strands blend into their mean cover.
vec4 straw(vec2 p, float density) {
	vec2 q = p * 70.0;
	float w = max(fwidth(q.x), 1e-4);
	float hit = 0.0;
	float tone = 0.0;
	vec2 cell = floor(q);
	for (int j = -1; j <= 1; j++)
		for (int i = -1; i <= 1; i++)
			for (int k = 0; k < 3; k++) {
				vec2 c = cell + vec2(float(i), float(j));
				// One independent stream per straw slot k and per property.
				ivec2 ic = ivec2(c);
				uint salt = uint(k) * 8u;
				vec2 h = vec2(lattice_hash(ic, 60u + salt), lattice_hash(ic, 61u + salt));
				if (lattice_hash(ic, 62u + salt) > density) continue;
				vec2 centre = c + h;
				float a = lattice_hash(ic, 63u + salt) * 6.2832;
				vec2 dir = vec2(cos(a), sin(a));
				vec2 d = q - centre;
				float along = dot(d, dir), across = abs(dot(d, vec2(-dir.y, dir.x)));
				float len = 0.6 + 0.5 * h.x;
				float m = (1.0 - smoothstep(0.07, 0.07 + w, across)) * (1.0 - smoothstep(len - w, len, abs(along)));
				if (m > hit) { hit = m; tone = h.y; }
			}
	// Mean cover of the strands for distant views, where single strands are smaller than a pixel.
	float near = clamp(1.5 - w * 3.0, 0.0, 1.0);
	hit = mix(density * 0.8, hit, near);
	tone = mix(0.5, tone, near);
	vec3 colour = mix(vec3(0.5, 0.39, 0.21), vec3(0.66, 0.54, 0.32), tone);
	return vec4(colour, hit);
}

// Small pebbles pressed into the earth: a light stone at the middle of some Voronoi cells, with a dark rim below it.
// Returns the pebble colour and its cover; it fades out where pebbles get smaller than a pixel.
vec4 pebbles(vec2 p) {
	vec2 q = p * 55.0;
	float w = max(fwidth(q.x), 1e-4);
	vec2 cell = floor(q);
	float best = 8.0;
	vec2 id = cell;
	for (int j = -1; j <= 1; j++)
		for (int i = -1; i <= 1; i++) {
			vec2 c = cell + vec2(float(i), float(j));
			float d = length(q - (c + 0.2 + 0.6 * hash2(c)));
			if (d < best) { best = d; id = c; }
		}
	float size = 0.12 + 0.16 * hash(id + 7.0);
	float keep = step(hash(id + 3.0), 0.12);
	float stone = (1.0 - smoothstep(size - w, size + w, best)) * keep;
	float near = clamp(1.6 - w * 3.0, 0.0, 1.0);
	vec3 colour = mix(vec3(0.34, 0.28, 0.21), vec3(0.46, 0.4, 0.32), hash(id + 11.0));
	return vec4(colour, stone * near);
}

// Broad stains: irregular blotches a few slabs across, where the ground is tinted toward `tint`, `amount` at most.
vec3 stained(vec3 albedo, vec2 p, vec3 tint, float amount) {
	float shape = value_noise(p * 2.3 + 41.0) * 0.6 + value_noise(p * 9.0 + 13.0) * 0.3 + value_noise(p * 37.0 + 3.0) * 0.1;
	float blot = smoothstep(0.68, 0.8, shape);
	return mix(albedo, albedo * tint, blot * amount);
}

// Packed earth: warm brown mottled at several scales, darker where it is damp or trodden, with fine grit, a few
// pebbles and a light, low-contrast scatter of straw. wear (0..1) darkens and thickens the straw, for the foot of a
// building.
vec3 earth(vec2 p, float n, float wear, float straw_density) {
	float broad = value_noise(p * 1.7 + 5.0);
	float mid = value_noise(p * 6.0 + 9.0);
	float grit = value_noise(p * 90.0) * 0.6 + value_noise(p * 210.0) * 0.4;
	float gw = clamp(1.4 - fwidth(p.x * 210.0) * 1.5, 0.0, 1.0);
	vec3 dry = vec3(0.4, 0.28, 0.17), dusty = vec3(0.5, 0.37, 0.23), damp = vec3(0.25, 0.17, 0.1);
	vec3 colour = mix(dry, dusty, smoothstep(0.35, 0.75, broad * 0.7 + mid * 0.3));
	float wet = smoothstep(0.55, 0.8, value_noise(p * 3.2 + 31.0) * 0.7 + n * 0.3);
	colour = mix(colour, damp, max(wet * 0.55, wear * 0.45));
	colour *= mix(1.0, 0.86 + 0.24 * grit, gw);
	vec4 pebble = pebbles(p);
	colour = mix(colour, pebble.rgb, pebble.a * (1.0 - wet * 0.6));
	colour = stained(colour, p, vec3(0.62, 0.58, 0.52), 0.6);
	colour *= 1.0 - 0.45 * stain_blots(p, 15.0, 0.025);
	vec4 st = straw(p, straw_density);
	return mix(colour, st.rgb, st.a * 0.45);
}

void vertex() {
	ground_pos = VERTEX.xz;
	street = UV;
	street_length = UV2.x;
	lane_info = UV2;
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	view.xyz *= 1.0 - depth_pull;
	POSITION = PROJECTION_MATRIX * view;
}

// Paint across a line of half width `hw` centred at 0, box-filtered over a pixel `w` wide so a line thinner than a
// pixel fades instead of breaking up.
float line(float x, float hw, float w) {
	return clamp((hw - abs(x)) / w + 0.5, 0.0, 1.0) * min(1.0, 2.0 * hw / w);
}

// How much paint lies on a street at (along, side): a dashed centre line, and a zebra crossing just short of each
// crossing: on the grid (`on_grid`) at every multiple of the grid pitch along it, elsewhere at each end of the street.
// `end` is the distance to the nearest crossing's centre line; nothing is painted inside a crossing.
float street_markings(vec2 s, float run, bool on_grid) {
	float hw = street_half_width;
	float across = s.y * hw;
	float cell = s.x / grid_pitch;
	float end = on_grid ? abs(cell - round(cell)) * grid_pitch : min(s.x, run - s.x);
	float wa = max(fwidth(across), 1e-5);
	float wl = max(fwidth(s.x), 1e-5);
	// Zebra: bars along the street, side by side across it, 0.01 deep, a little way out of the crossing.
	float zebra = line(end - (hw + 0.009), 0.005, wl) * line(fract(across / 0.0065) - 0.5, 0.25, wa / 0.0065);
	zebra *= step(abs(across), hw * 0.86);
	// Centre line: dashes 0.009 long every 0.018, beyond the crossings.
	float dash = line(fract(s.x / 0.018) - 0.5, 0.25, wl / 0.018) * line(across, 0.0007, wa);
	dash *= step(hw + 0.02, end);
	return max(zebra, dash);
}

float smooth_min(float a, float b, float k) {
	float h = max(k - abs(a - b), 0.0) / k;
	return min(a, b) - h * h * k * 0.25;
}

// Where a point lies in the lane network: x along its nearest lane, y across it (world units, signed), z the distance
// to the network's centre lines (the smooth union on the hub, so corners round off), w the half width there; and in
// `ruts`, x the least |across| / half width over the lanes the point lies along, y how plain the ruts are: they fade
// toward the centre, where the wheels coming from every lane churn the ground.
vec4 lane_frame(out vec2 ruts) {
	if (lane_info.y > 0.0) {
		ruts = vec2(abs(street.y) / lane_info.y, 1.0);
		return vec4(street.x, street.y, abs(street.y), lane_info.y);
	}
	int mask = int(lane_info.x + 0.5);
	vec2 p = street;
	float union_d = 1e3, nearest = 1e3;
	vec2 frame = vec2(0.0);
	float rut_side = 1e3;
	for (int i = 0; i < 6; i++) {
		if (((mask >> i) & 1) == 0) continue;
		vec2 u = lane_directions[i];
		float along = dot(p, u);
		float across = u.x * p.y - u.y * p.x;
		float d = along > 0.0 ? abs(across) : length(p);
		if (d < nearest) { nearest = d; frame = vec2(along, across); }
		union_d = union_d > 999.0 ? d : smooth_min(union_d, d, lane_fillet);
		if (along > 0.0) rut_side = min(rut_side, abs(across) / street_half_width);
	}
	ruts = vec2(rut_side, smoothstep(street_half_width * 1.5, street_half_width * 4.0, length(p)));
	return vec4(frame, max(union_d, 0.0), street_half_width);
}

// A ground's albedo with a crack from crack_cell over it: grime darkens a band round the crack by up to `grime`, and
// inside it the ground falls into shadow, lit again where broken aggregate shows.
vec3 cracked(vec3 albedo, vec3 crack, float grime) {
	albedo *= 1.0 - grime * crack.z;
	return mix(albedo, albedo * mix(0.08, 0.9, crack.y), crack.x);
}

void fragment() {
	vec2 p = ground_pos;
	float n = 0.6 * value_noise(p * 7.0) + 0.4 * value_noise(p * 31.0);
	vec3 albedo;
	float strength = 0.92;
	if (ground_kind == 0) {
		// Packed earth with a sparse scatter of straw, a little thicker in patches.
		float patches = smoothstep(0.6, 0.85, value_noise(p * 4.0 + 17.0));
		albedo = earth(p, n, 0.0, 0.02 + 0.12 * patches);
	} else if (ground_kind == 3) {
		// Trodden, darker earth and more straw at the foot of a building.
		albedo = earth(p, n, 1.0, 0.22);
		strength = 0.8;
	} else if (ground_kind == 4) {
		// Asphalt, worn paler in broad patches, with the odd oil blot and tar-sealed crack, under worn paint.
		albedo = texture(asphalt_texture, p / asphalt_tile).rgb * mix(0.92, 1.12, value_noise(p * 3.0));
		albedo = stained(albedo, p, vec3(1.2, 1.18, 1.15), 0.5);
		albedo *= 1.0 - 0.4 * stain_blots(p, 30.0, 0.02);
		albedo = cracked(albedo, crack_cell(cracks_texture, p * 7.0, 0.1, 93u), 0.15);
		float worn = smoothstep(0.25, 0.6, value_noise(p * 260.0) * 0.6 + value_noise(p * 40.0) * 0.4);
		albedo = mix(albedo, paint, street_markings(street, street_length, lane_info.y > 0.5) * mix(0.45, 0.9, worn));
		strength = 1.0;
	} else if (ground_kind == 5) {
		// Mown lawn with paler stripes and darker clumps.
		float stripes = 0.5 + 0.5 * sin(p.x * 160.0);
		albedo = vec3(0.3, 0.46, 0.18) * mix(0.82, 1.08, n) * mix(0.94, 1.04, stripes * clamp(1.0 - fwidth(p.x * 160.0), 0.0, 1.0));
		// Worn, yellowing patches where people walk and sit.
		albedo = stained(albedo, p, vec3(1.45, 1.05, 0.85), 0.55);
		strength = 1.0;
	} else if (ground_kind == 6) {
		// Large pale paving slabs in a running bond, with a darker border course.
		vec2 q = p * vec2(22.0, 22.0);
		q.x += 0.5 * mod(floor(q.y), 2.0);
		vec2 f = abs(fract(q) - 0.5);
		float w = max(fwidth(q.x), 1e-4);
		float seam = smoothstep(0.46, 0.46 + w * 1.5, max(f.x, f.y));
		albedo = vec3(0.74, 0.7, 0.62) * mix(0.9, 1.06, hash(floor(q))) * mix(0.92, 1.04, n);
		albedo = mix(albedo, vec3(0.46, 0.43, 0.38), seam * clamp(1.0 - w * 4.0, 0.0, 1.0));
		albedo = stained(albedo, p, vec3(0.8, 0.78, 0.74), 0.45);
		albedo *= 1.0 - 0.3 * stain_blots(p, 25.0, 0.02);
		albedo = cracked(albedo, crack_cell(cracks_texture, q, 0.04, 97u), 0.08);
		strength = 1.0;
	} else if (ground_kind == 7) {
		// A lane trodden into the earth: bare, darker, with two wheel ruts worn along it, frayed into the ground at its sides.
		vec2 ruts;
		vec4 lane = lane_frame(ruts);
		float side = lane.z / lane.w;
		// Paler than the ground round it, as the dust of a road is, like the road that leads in.
		albedo = mix(earth(p, n, 0.0, 0.0), vec3(0.7, 0.58, 0.41) * mix(0.88, 1.06, n), 0.7);
		float wa = max(fwidth(ruts.x), 1e-4);
		float rut = line(ruts.x - 0.4, 0.12, wa) * clamp(1.6 - wa * 4.0, 0.0, 1.0) * ruts.y;
		albedo *= 1.0 - 0.25 * rut * mix(0.5, 1.0, value_noise(p * 70.0));
		strength = 0.9 * (1.0 - smoothstep(0.6, 1.0, side + 0.3 * (n - 0.5)));
	} else if (ground_kind == 8) {
		// A lane of square setts in rows across it, laid tighter and greyer than the cobbles round it, with a kerb of
		// long stones down each side.
		// Rows keep their size where a lane widens; on the hub each lane's rows run to a mitre with the next lane's.
		vec2 ruts;
		vec4 lane = lane_frame(ruts);
		float bw = street_half_width;
		vec2 q = vec2(lane.x / (bw * 0.55), lane.y / bw * 2.0);
		q.y += 0.5 * mod(floor(q.x), 2.0);
		vec2 f = abs(fract(q) - 0.5);
		float w = max(max(fwidth(q.x), fwidth(q.y)), 1e-4);
		float joint = smoothstep(0.42, 0.42 + w * 1.5, max(f.x, f.y));
		float detail = clamp(1.6 - w * 2.0, 0.0, 1.0);
		vec3 stone = vec3(0.38, 0.37, 0.36) * mix(0.84, 1.12, hash(floor(q))) * mix(0.92, 1.05, n);
		albedo = mix(stone, vec3(0.22, 0.21, 0.19), joint * detail * 0.85);
		// The kerb follows the network's edge, a fixed width in from it.
		float inset = lane.w - lane.z;
		albedo = mix(albedo, vec3(0.66, 0.64, 0.6) * mix(0.9, 1.05, n), 1.0 - smoothstep(bw * 0.17, bw * 0.2, inset));
		albedo = stained(albedo, p, vec3(0.72, 0.68, 0.6), 0.5);
		albedo *= 1.0 - 0.3 * stain_blots(p, 20.0, 0.02);
		strength = smoothstep(0.0, bw * 0.03, inset);
	} else if (ground_kind == 1) {
		// Rounded setts in dark mortar.
		vec2 q = p * 26.0;
		vec3 v = voronoi(q);
		float w = max(fwidth(q.x), 1e-4);
		float mortar = 1.0 - smoothstep(0.05, 0.05 + 2.0 * w, v.x);
		float shade = mix(0.85, 1.12, hash(v.yz));
		vec3 stone = vec3(0.64, 0.6, 0.55) * shade * mix(0.92, 1.05, n);
		float detail = clamp(1.6 - w * 2.0, 0.0, 1.0);
		// Moss creeps into the mortar in damp patches.
		float moss = smoothstep(0.55, 0.75, value_noise(p * 3.5 + 23.0) * 0.7 + n * 0.3);
		vec3 joint = mix(vec3(0.36, 0.33, 0.29), vec3(0.27, 0.33, 0.18), moss);
		vec3 pattern = mix(stone, joint, mortar);
		albedo = mix(vec3(0.58, 0.54, 0.5) * mix(0.92, 1.05, n), pattern, detail);
		// Rounded tops catch a little light at their centres.
		albedo *= 1.0 + 0.12 * smoothstep(0.1, 0.5, v.x) * detail;
		albedo = stained(albedo, p, vec3(0.72, 0.68, 0.6), 0.55);
		albedo *= 1.0 - 0.3 * stain_blots(p, 20.0, 0.02);
		strength = 0.95;
	} else {
		// Poured concrete slabs with thin seams and weathered stains.
		vec2 q = p * 14.0;
		vec2 f = abs(fract(q) - 0.5);
		float w = max(fwidth(q.x), 1e-4);
		float seam = smoothstep(0.47, 0.47 + w * 1.5, max(f.x, f.y));
		float slab = mix(0.92, 1.06, hash(floor(q)));
		albedo = vec3(0.58, 0.58, 0.56) * slab * mix(0.88, 1.06, n);
		albedo *= mix(0.85, 1.0, value_noise(p * 4.0));
		albedo = mix(albedo, vec3(0.32, 0.32, 0.31), seam * clamp(1.0 - w * 4.0, 0.0, 1.0));
		// The odd water or rust stain, oil drip, and crack across a slab.
		albedo = stained(albedo, p, vec3(0.74, 0.7, 0.62), 0.6);
		albedo *= 1.0 - 0.35 * stain_blots(p, 27.5, 0.02);
		albedo = cracked(albedo, crack_cell(cracks_texture, q, 0.06, 99u), 0.1);
		strength = 0.97;
	}
	float edge = COLOR.a;
	float alpha = edge * strength * smoothstep(0.0, 0.3, edge + 0.25 * (n - 0.5));
	ALBEDO = albedo * COLOR.rgb;
	ALPHA = clamp(alpha, 0.0, 1.0);
	ROUGHNESS = ground_kind == 2 ? 0.8 : 0.95;
}
