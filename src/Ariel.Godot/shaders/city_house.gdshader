// City houses modelled in Blender (tools/art/city_buildings.py, CityRenderer.Lots.cs). The mesh carries geometry only: the
// kind of every face is its UV x, (kind + 0.5) / 16, and this shader paints the surface from it. The windows, doors,
// sills, eaves and chimneys are real geometry, so the shader only supplies colour and the fine pattern.
// Instance colour: rgb = the wall tint times fog, a = fog. Instance custom: rgb = the roof tint times fog, a = a
// seed in 0..1 that picks door paint. Kinds: 0 plaster or cob, 1 brick, 2 dressed stone, 3 oak, 4 glass, 5 thatch,
// 6 clay tile, 7 slate, 8 door, 9 weathered board, 10 chimney pot, 11 white paint.
// Patterns are laid out in world units from the model's own coordinates (VERTEX times the instance scale) and fade to
// their average colour when a pixel spans more than a few courses, so far views do not shimmer.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

// CityLayout.BuildingScale: course and brick spacing grow with the buildings.
uniform float building_scale = 1.0;

varying vec3 local_pos;
varying vec3 local_normal;
varying flat float kind_id;
varying flat vec4 roof_tint;

void vertex() {
	vec3 scale = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz));
	local_pos = VERTEX * scale;
	local_normal = NORMAL;
	kind_id = floor(UV.x * 16.0);
	roof_tint = INSTANCE_CUSTOM;
}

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

float resolved(float cells) {
	return 1.0 - smoothstep(0.3, 0.75, fwidth(cells));
}

// A wall's horizontal coordinate: along the face, whichever axis it runs on. Round walls use the angle around the axis.
float along_wall(vec3 p, vec3 n) {
	return abs(n.x) > abs(n.z) ? p.z * sign(n.x) : -p.x * sign(n.z);
}

void fragment() {
	float scale = building_scale;
	float fog = COLOR.a;
	vec3 wall = COLOR.rgb;
	vec3 roof = roof_tint.rgb;
	int kind = int(kind_id + 0.5);
	vec3 n = local_normal;
	vec3 albedo = wall;
	float rough = 0.85;
	float metal = 0.0;
	bool upright = abs(n.y) < 0.5;
	float u = along_wall(local_pos, n);
	float high = local_pos.y;
	float mottle = vnoise(vec2(u / (0.02 * scale), high / (0.02 * scale)));

	if (kind == 0) {
		float layers = vnoise(vec2(u / (0.05 * scale), high / (0.007 * scale)));
		albedo = wall * (0.82 + 0.22 * mottle + 0.12 * layers);
		rough = 1.0;
	} else if (kind == 1) {
		float cy = high / (0.0042 * scale);
		float row = floor(cy);
		vec2 across = upright ? vec2(u, 0.0) : local_pos.xz;
		float cx = (upright ? u : local_pos.x) / (0.0105 * scale) + 0.5 * mod(row, 2.0);
		float brick = band(cy, 0.0, 0.84) * band(cx, 0.0, 0.92);
		float tint = hash(vec2(floor(cx), row));
		vec3 bricks = wall * (0.8 + 0.4 * tint) * (0.92 + 0.14 * mottle);
		vec3 mortar = vec3(0.66, 0.62, 0.55) * fog;
		vec3 laid = mix(mortar, bricks, brick);
		albedo = upright ? mix(wall, laid, resolved(cy)) : wall * (0.85 + 0.2 * mottle);
	} else if (kind == 2) {
		// Dressed stone in courses of unequal blocks, each a little different.
		float cy = high / (0.0075 * scale);
		float row = floor(cy);
		float cx = (upright ? u : local_pos.x) / (0.02 * scale) + 0.37 * row;
		float block = band(cy, 0.0, 0.92) * band(cx, 0.0, 0.94);
		float tint = hash(vec2(floor(cx), row));
		vec3 base = vec3(0.72, 0.69, 0.62) * (0.86 + 0.26 * tint) * (0.94 + 0.1 * mottle) * fog;
		vec3 laid = mix(base * 0.6, base, block);
		albedo = mix(base, laid, resolved(cy));
		albedo = mix(albedo, albedo * vec3(0.78, 0.82, 0.7), 1.0 - smoothstep(-0.01, 0.014, high));
		rough = 0.9;
	} else if (kind == 3) {
		float grain = vnoise(vec2(u / (0.0016 * scale) + local_pos.z * 3.0, high / (0.03 * scale) + local_pos.x * 0.5));
		albedo = vec3(0.22, 0.14, 0.085) * (0.8 + 0.4 * grain) * fog;
		rough = 0.8;
	} else if (kind == 4) {
		// Glass seen into a dark room: deep blue with a pale sky streak across it.
		float streak = smoothstep(0.0, 1.0, vnoise(vec2((u + high * 0.6) / (0.012 * scale), 0.5)));
		albedo = mix(vec3(0.06, 0.08, 0.11), vec3(0.3, 0.4, 0.5), 0.35 * streak) * fog;
		rough = 0.12;
		metal = 0.2;
	} else if (kind == 5 || kind == 6 || kind == 7) {
		albedo = roof * (kind == 5 ? 0.86 : 1.0);
		if (upright && abs(n.y) < 0.05) {
			// A vertical face of a roof (gable cheek) is the wall's colour under boards.
			albedo = wall * 0.85;
		} else {
			vec2 h = normalize(n.xz + vec2(1e-5));
			float along = dot(local_pos.xz, vec2(-h.y, h.x));
			float slope = high / max(length(n.xz), 0.2);
			float course = kind == 7 ? 0.0055 : (kind == 6 ? 0.0072 : 0.0125);
			float width = kind == 7 ? 0.0068 : (kind == 6 ? 0.0085 : 0.006);
			float rows = slope / (course * scale);
			float row = floor(rows);
			float cols = along / (width * scale) + (kind == 5 ? 0.0 : 0.5 * mod(row, 2.0));
			float tile = hash(vec2(floor(cols), row));
			float fade = resolved(rows);
			vec3 base = roof * (0.82 + 0.3 * tile);
			float fr = fract(rows);
			float edge;
			if (kind == 5) {
				float strands = vnoise(vec2(along / (0.0016 * scale), slope / (0.02 * scale)));
				float ragged = vnoise(vec2(along / (0.01 * scale), row));
				edge = mix(0.74, 1.0, smoothstep(0.0, 0.35 + 0.3 * ragged, fr));
				base *= 0.8 + 0.36 * strands;
				rough = 1.0;
			} else {
				float gap = band(cols, 0.0, 0.93);
				edge = mix(0.55, 1.0, smoothstep(0.0, 0.3, fr)) * mix(0.75, 1.0, gap);
				edge *= mix(1.0, 0.8, smoothstep(0.9, 1.0, fr));
				rough = kind == 7 ? 0.5 : 0.75;
			}
			albedo = mix(roof * 0.9, base * edge, fade);
		}
	} else if (kind == 8) {
		float pick = fract(roof_tint.a * 7.31 + floor(local_pos.x * 40.0) * 0.17);
		vec3 paint = pick < 0.34 ? vec3(0.13, 0.26, 0.2) : (pick < 0.67 ? vec3(0.2, 0.17, 0.3) : vec3(0.3, 0.14, 0.1));
		if (wall.r > 0.8 && wall.g > 0.7) paint = vec3(0.3, 0.2, 0.12);
		float planks = band(u / (0.0055 * scale), 0.0, 0.9);
		albedo = paint * (0.75 + 0.25 * planks) * fog;
		rough = 0.6;
	} else if (kind == 9) {
		float grain = vnoise(vec2(u / (0.004 * scale), high / (0.04 * scale)));
		float planks = band((upright ? u : local_pos.x) / (0.008 * scale), 0.06, 1.0);
		albedo = vec3(0.4, 0.32, 0.24) * (0.7 + 0.3 * grain) * mix(0.8, 1.0, planks) * fog;
		rough = 0.95;
	} else if (kind == 10) {
		albedo = vec3(0.66, 0.34, 0.2) * (0.88 + 0.2 * mottle) * fog;
		rough = 0.7;
	} else {
		albedo = vec3(0.88, 0.85, 0.78) * fog;
		rough = 0.6;
	}
	// Dirt thrown up at the foot of a wall.
	if (kind <= 2) albedo *= mix(0.66, 1.0, smoothstep(0.0, 0.016 * scale, high));
	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = metal;
}
