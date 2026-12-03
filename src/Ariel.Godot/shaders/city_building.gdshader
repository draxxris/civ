// City buildings (CityRenderer.cs). Each instance is a unit part (box, roof, cone, ...) scaled to its size.
// Instance colour: rgb = albedo times fog, a = fog. Instance custom: xyz = part size in world units, w = material kind:
// walls: 0 plain cob, 1 timber framing on plaster, 2 brick courses with sash windows and doors, 3 ribbon windows (modern
// block), 4 glass curtain wall, 8 bare brick (chimneys); roofs: 5 thatch, 6 clay tiles, 7 slate.
// Windows are counted down from the top of the part, one row per storey, so a part sunk into a slope loses only its
// lowest row. Roof courses run down the slope: its direction and length come from the face normal and the height below
// the ridge, so one routine serves gable, hip, pyramid and cone parts. Every pattern fades to its average colour when a
// pixel spans more than a few courses, so far views do not shimmer.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

// CityLayout.BuildingScale: window, beam, brick and tile spacing grow with the buildings.
uniform float building_scale = 1.0;

varying vec3 local_pos;
varying vec3 local_normal;
varying vec3 roof_normal;
varying flat vec4 part;

void vertex() {
	part = INSTANCE_CUSTOM;
	local_pos = VERTEX * part.xyz;
	local_normal = NORMAL;
	// The normal of the scaled part, which the unit mesh's normal is not once the part is stretched.
	roof_normal = normalize(NORMAL / max(part.xyz, vec3(1e-4)));
}

// 1 inside [lo, hi] of a repeating cell, softened by the pixel footprint so far views do not shimmer.
float band(float t, float lo, float hi) {
	float f = fract(t);
	float w = max(fwidth(t), 1e-4);
	return smoothstep(lo - w, lo + w, f) * (1.0 - smoothstep(hi - w, hi + w, f));
}

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// 1 while a pattern with this many cells per unit is still resolved, 0 once a pixel spans about a cell.
float resolved(float cells) {
	return 1.0 - smoothstep(0.3, 0.75, fwidth(cells));
}

void fragment() {
	float scale = building_scale;
	vec3 albedo = COLOR.rgb;
	float fog = COLOR.a;
	int kind = int(part.w + 0.5);
	bool roof = kind >= 5 && kind <= 7;
	bool wall = abs(local_normal.y) < 0.5 && !roof;
	float rough = 0.85;
	float metal = 0.0;
	if (roof) {
		if (abs(local_normal.y) < 0.05) {
			// Gable ends: boards under the roof's colour.
			float boards = band(local_pos.x / (0.008 * scale) + local_pos.z / (0.008 * scale), 0.1, 0.9);
			albedo *= 0.8 + 0.12 * boards;
		} else {
			vec2 h = normalize(roof_normal.xz + vec2(1e-5));
			float along = dot(local_pos.xz, vec2(-h.y, h.x));
			float slope = (part.y - local_pos.y) / max(length(roof_normal.xz), 0.2);
			float course = kind == 7 ? 0.0055 : (kind == 6 ? 0.0072 : 0.0125);
			float width = kind == 7 ? 0.0068 : (kind == 6 ? 0.0085 : 0.006);
			float rows = slope / (course * scale);
			float row = floor(rows);
			float cols = along / (width * scale) + (kind == 5 ? 0.0 : 0.5 * mod(row, 2.0));
			float tile = hash(vec2(floor(cols), row));
			float fade = resolved(rows);
			vec3 base = albedo * (0.82 + 0.3 * tile);
			float fr = fract(rows);
			float edge;
			if (kind == 5) {
				// Thatch: bundles whose butt ends are ragged, with strands running down the slope.
				float strands = vnoise(vec2(along / (0.0016 * scale), slope / (0.02 * scale)));
				float ragged = vnoise(vec2(along / (0.01 * scale), row));
				edge = mix(0.78, 1.0, smoothstep(0.0, 0.35 + 0.3 * ragged, fr));
				base *= 0.82 + 0.34 * strands;
				rough = 1.0;
			} else {
				// Tiles and slate: each course lies over the one below, lit on its upper edge and dark under its lip.
				float gap = band(cols, 0.0, 0.93);
				edge = mix(0.55, 1.0, smoothstep(0.0, 0.3, fr)) * mix(0.75, 1.0, gap);
				edge *= mix(1.0, 0.8, smoothstep(0.9, 1.0, fr));
				rough = kind == 7 ? 0.5 : 0.75;
			}
			vec3 shaded = base * edge;
			albedo = mix(albedo * 0.9, shaded, fade);
			// Ridge cap along the top, and a dark fascia along the eaves.
			float cap = 1.0 - smoothstep(0.004 * scale, 0.007 * scale, slope);
			albedo = mix(albedo, albedo * 1.25 + vec3(0.04) * fog, cap * 0.8);
			albedo = mix(albedo, albedo * 0.55, 1.0 - smoothstep(0.0015 * scale, 0.004 * scale, local_pos.y));
		}
	} else if (wall) {
		float u = abs(local_normal.x) > 0.5 ? local_pos.z : local_pos.x;
		float down = part.y - local_pos.y;
		float high = local_pos.y;
		float mottle = vnoise(vec2(u / (0.02 * scale), high / (0.02 * scale)));
		if (kind == 0) {
			// Cob: mottled earth in rough layers.
			float layers = vnoise(vec2(u / (0.05 * scale), high / (0.006 * scale)));
			albedo *= 0.8 + 0.25 * mottle + 0.15 * layers;
			rough = 1.0;
		} else if (kind == 1) {
			albedo *= 0.9 + 0.16 * mottle;
			// Dark oak beams: posts, a rail at every storey and one brace pattern.
			float posts = band(u / (0.022 * scale), 0.0, 0.16);
			float rails = band(down / (0.04 * scale), 0.0, 0.12);
			albedo = mix(albedo, vec3(0.2, 0.13, 0.08) * fog, max(posts, rails));
		} else if (kind == 2 || kind == 8) {
			// Brick courses with lighter mortar and a tint of their own for every brick.
			float cy = high / (0.0042 * scale);
			float row = floor(cy);
			float cx = u / (0.0105 * scale) + 0.5 * mod(row, 2.0);
			float brick = band(cy, 0.0, 0.84) * band(cx, 0.0, 0.92);
			float tint = hash(vec2(floor(cx), row));
			vec3 bricks = albedo * (0.8 + 0.4 * tint) * (0.92 + 0.14 * mottle);
			vec3 mortar = vec3(0.66, 0.62, 0.55) * fog;
			vec3 laid = mix(mortar, bricks, brick);
			albedo = mix(albedo, laid, resolved(cy));
			if (kind == 2) {
				float rows = band(down / (0.036 * scale), 0.3, 0.72);
				float cols = band(u / (0.024 * scale), 0.3, 0.7);
				float opening = rows * cols;
				float frame = band(down / (0.036 * scale), 0.26, 0.76) * band(u / (0.024 * scale), 0.26, 0.74);
				float sill = band(down / (0.036 * scale), 0.72, 0.8) * band(u / (0.024 * scale), 0.22, 0.78);
				albedo = mix(albedo, vec3(0.88, 0.85, 0.78) * fog, max(max(frame - opening, sill), 0.0));
				// Two panes of glass, split by the glazing bar.
				float bar = band(u / (0.024 * scale), 0.47, 0.53);
				albedo = mix(albedo, vec3(0.1, 0.12, 0.15) * fog, opening * (1.0 - 0.6 * bar));
				albedo = mix(albedo, vec3(0.88, 0.85, 0.78) * fog, opening * bar * 0.6);
				rough = mix(rough, 0.3, opening);
				// One door per house on the +Z face (a terrace has a door per house), over the ground floor window.
				if (local_normal.z > 0.5) {
					float len = max(part.x, 1e-3);
					float houses = max(1.0, floor(len / (0.055 * scale) + 0.5));
					float cell = (local_pos.x / len + 0.5) * houses;
					float dw = 0.016 * scale / (len / houses);
					float jamb = band(cell, 0.5 - dw * 0.6, 0.5 + dw * 0.6) * (1.0 - smoothstep(0.027 * scale, 0.029 * scale, high));
					float leaf = band(cell, 0.5 - dw * 0.5, 0.5 + dw * 0.5) * (1.0 - smoothstep(0.025 * scale, 0.027 * scale, high));
					float pick = hash(vec2(floor(cell), part.x * 31.0));
					vec3 paint = pick < 0.34 ? vec3(0.14, 0.26, 0.2) : (pick < 0.67 ? vec3(0.2, 0.17, 0.3) : vec3(0.28, 0.14, 0.1));
					albedo = mix(albedo, vec3(0.8, 0.77, 0.7) * fog, jamb);
					albedo = mix(albedo, paint * fog, leaf);
				}
			}
		} else if (kind == 3) {
			float rows = band(down / (0.03 * scale), 0.22, 0.72);
			float mullions = 1.0 - band(u / (0.018 * scale), 0.0, 0.08);
			float glass = rows * mullions;
			albedo = mix(albedo, vec3(0.2, 0.27, 0.34) * fog, glass);
			rough = mix(rough, 0.15, glass);
			metal = 0.3 * glass;
		} else if (kind == 4) {
			float floors = band(down / (0.03 * scale), 0.0, 0.1);
			float mullions = band(u / (0.016 * scale), 0.0, 0.08);
			float frame = max(floors, mullions);
			albedo = mix(albedo, albedo * 0.55 + vec3(0.12) * fog, frame);
			rough = mix(0.12, 0.6, frame);
			metal = 0.45 * (1.0 - frame);
		}
		// Grounding: dirt thrown up at the foot of the wall, and the roof's shadow under the eaves.
		albedo *= mix(0.62, 1.0, smoothstep(0.0, 0.014 * scale, high));
		if (kind != 3 && kind != 4) albedo *= mix(0.78, 1.0, smoothstep(0.0, 0.01 * scale, down));
	} else if (kind >= 3 && kind <= 4 && local_normal.y > 0.5) {
		// Flat roofs of modern buildings: grey membrane, not glass.
		albedo = vec3(0.36, 0.36, 0.38) * fog;
	}
	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = metal;
}
