// Modern city buildings (CityRenderer.Modern.cs): unit boxes scaled to their size. The houses are Blender models drawn by
// city_house.gdshader.
// Instance colour: rgb = albedo times fog, a = fog. Instance custom: xyz = part size in world units, w = material kind:
// 0 concrete (floor slabs, plinth, coping), 3 ribbon windows (block), 4 glass curtain wall (tower).
// Windows are counted down from the top of the part, one row per storey, so a part sunk into a slope loses only its
// lowest row. Every pattern fades to its average colour when a pixel spans more than a few cells.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

// CityLayout.BuildingScale: window and mullion spacing grow with the buildings.
uniform float building_scale = 1.0;

varying vec3 local_pos;
varying vec3 local_normal;
varying flat vec4 part;

void vertex() {
	part = INSTANCE_CUSTOM;
	local_pos = VERTEX * part.xyz;
	local_normal = NORMAL;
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

void fragment() {
	float scale = building_scale;
	vec3 albedo = COLOR.rgb;
	float fog = COLOR.a;
	int kind = int(part.w + 0.5);
	bool wall = abs(local_normal.y) < 0.5;
	float rough = 0.85;
	float metal = 0.0;
	if (wall) {
		float u = abs(local_normal.x) > 0.5 ? local_pos.z : local_pos.x;
		float down = part.y - local_pos.y;
		float high = local_pos.y;
		float mottle = vnoise(vec2(u / (0.02 * scale), high / (0.02 * scale)));
		if (kind == 3) {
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
		} else {
			albedo *= 0.9 + 0.16 * mottle;
			rough = 0.95;
		}
		// Grounding: dirt thrown up at the foot of the wall.
		albedo *= mix(0.7, 1.0, smoothstep(0.0, 0.012 * scale, high));
	} else if (kind >= 3 && kind <= 4 && local_normal.y > 0.5) {
		// Flat roofs of modern buildings: grey membrane, not glass.
		albedo = vec3(0.36, 0.36, 0.38) * fog;
	}
	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = metal;
}
