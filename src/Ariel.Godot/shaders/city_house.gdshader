// City houses modelled in Blender (tools/art/city_buildings.py, CityRenderer.Lots.cs). The mesh carries geometry only: the
// kind of every face is its UV x, (kind + 0.5) / 16, and this shader paints the surface from it. The windows, doors,
// sills, eaves and chimneys are real geometry, so the shader only supplies colour and the fine pattern.
// Instance colour: rgb = the wall tint times fog, a = fog. Instance custom: rgb = the roof tint times fog, a = a
// seed in 0..1 that picks door paint. Kinds: 0 plaster or cob, 1 brick, 2 dressed stone, 3 oak, 4 glass, 5 thatch,
// 6 clay tile, 7 slate, 8 door, 9 weathered board, 10 chimney pot, 11 white paint; and for the street props
// (tools/art/city_props.py, CityRenderer.Props.cs) 12 cast iron, 13 a flickering flame, 14 a lamp's lit glass; and
// 15 a railway station's track ballast.
// Ambient occlusion darkens walls against roofs, eave undersides most, and every wall toward the foot of the house.
// Patterns are laid out in world units from the model's own coordinates (VERTEX times the instance scale) and fade to
// their average colour when a pixel spans more than a few courses, so far views do not shimmer.
// Thatch, plaster, dressed stone, clay tile and slate are the improvement and wall kits' textures (src/Ariel.Godot/
// Improvements, src/Ariel.Godot/Walls) over their mean brightness, so the wall and roof tints still set their colours;
// their height tilts the normal. Thatch runs in courses of straw down the slope, its upright faces (eave bands, fascias)
// showing the cut ends. Every house weathers by its seed: walls grime in streaks running down from the eaves and darken
// with damp toward the foot; roofs age grey in broad patches, streak where rain runs off, and on the oldest houses grow
// moss and lichen. Glass mirrors the sky (sky_sheen.gdshaderinc).
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

// CityLayout.BuildingScale: course and brick spacing grow with the buildings.
uniform float building_scale = 1.0;

uniform sampler2D thatch_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one thatch texture tile (about six courses), before building_scale.
uniform float thatch_tile = 0.08;
uniform float thatch_relief = 0.7;
uniform sampler2D plaster_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ashlar_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tile_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D slate_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one texture tile, before building_scale: plaster, dressed stone (eight courses), clay tile (eight
// courses), slate (about twelve).
uniform float plaster_tile = 0.12;
uniform float ashlar_tile = 0.06;
uniform float tile_tile = 0.058;
uniform float slate_tile = 0.069;
uniform float surface_relief = 0.6;
// How strongly a house shows its age: wall grime and damp, roof greying, moss and lichen.
uniform float weathering = 1.0;
// Ambient light reaching a wall, the underside of an eave, and the foot of a house, against 1 on a roof.
uniform float upright_occlusion = 0.7;
uniform float underside_occlusion = 0.3;
uniform float foot_occlusion = 0.5;
#include "res://shaders/surface_means.gdshaderinc"
#include "res://shaders/sky_sheen.gdshaderinc"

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

// A surface texture at uv: its brightness over its mean's (so `tint` keeps its colour), sharpened by `contrast`; and the
// view normal tilted by its height times `relief`, uv rising along `right` and `down` on a face of normal n. The relief
// fades where the texture is far below a pixel.
vec3 textured(sampler2D tex, vec3 mean, vec2 uv, vec3 tint, float contrast, float relief, vec3 n, vec3 right, vec3 down,
		mat4 to_view, inout vec3 view_normal, out float height) {
	vec3 luma = vec3(0.2126, 0.7152, 0.0722);
	vec4 texel = texture(tex, uv);
	height = texel.a;
	float shade = dot(texel.rgb, luma) * mix(joint_shade, 1.0, texel.a) / dot(mean, luma);
	float step_uv = 1.5 / 512.0;
	float du = texture(tex, uv + vec2(step_uv, 0.0)).a - texel.a;
	float dv = texture(tex, uv + vec2(0.0, step_uv)).a - texel.a;
	float fade = clamp(1.5 - length(fwidth(uv)) * 300.0, 0.0, 1.0);
	vec3 tilted = normalize(n - (right * du + down * dv) * relief * fade * 6.0);
	view_normal = normalize((to_view * vec4(tilted, 0.0)).xyz);
	return tint * max(mix(1.0, shade, contrast), 0.0);
}

// The world direction a wall's along_wall coordinate rises in.
vec3 wall_right(vec3 n) {
	return abs(n.x) > abs(n.z) ? vec3(0.0, 0.0, sign(n.x)) : vec3(-sign(n.z), 0.0, 0.0);
}

// A roof's weathering at point p on a slope running `along`: greyed in broad patches, rain runs down the slope, and on
// the oldest roofs moss in clumps and pale lichen in spots. `height` (0 in joints) keeps moss to the hollows.
vec3 roof_weather(vec3 colour, vec3 p, float along, float seed, float scale, float height) {
	vec3 luma = vec3(0.2126, 0.7152, 0.0722);
	vec2 q = vec2(along, p.y) / scale + seed * 17.0;
	float age = fract(seed * 3.71) * weathering;
	float grey_patch = smoothstep(0.4, 0.8, vnoise(q * 30.0) * 0.7 + vnoise(q * 90.0) * 0.3);
	vec3 aged = vec3(dot(colour, luma)) * vec3(1.0, 0.96, 0.9) * 0.85;
	colour = mix(colour, aged, (0.08 + 0.35 * age) * mix(0.3, 1.0, grey_patch));
	float run = smoothstep(0.55, 0.9, vnoise(vec2(along / scale * 160.0, p.y / scale * 8.0) + seed * 5.0));
	colour *= 1.0 - 0.2 * run * (0.4 + age);
	float moss = smoothstep(0.62, 0.85, vnoise(q * 22.0 + 3.0) * 0.75 + vnoise(q * 70.0) * 0.25) * smoothstep(0.5, 0.95, age);
	colour = mix(colour, vec3(0.13, 0.17, 0.06) * (0.7 + 0.5 * height), moss * mix(0.75, 0.4, height));
	float lichen = smoothstep(0.78, 0.9, vnoise(q * 260.0)) * smoothstep(0.3, 0.8, age);
	return mix(colour, vec3(0.62, 0.6, 0.42), lichen * 0.45);
}

// A wall's weathering: grime streaking down from the eaves, unevenly per house, and damp darkening toward the foot.
vec3 wall_weather(vec3 colour, float u, float high, float seed, float scale) {
	float age = (0.3 + 0.7 * fract(seed * 5.13)) * weathering;
	float streak = smoothstep(0.5, 0.9, vnoise(vec2(u / scale * 140.0 + seed * 31.0, high / scale * 7.0)));
	float grime = streak * mix(0.4, 1.0, vnoise(vec2(u / scale * 20.0, seed * 9.0)));
	colour *= 1.0 - 0.22 * grime * age;
	float rise = (0.02 + 0.025 * vnoise(vec2(u / scale * 30.0, seed * 3.0))) * scale;
	float damp = 1.0 - smoothstep(0.0, rise, high);
	return mix(colour, colour * vec3(0.7, 0.72, 0.66), damp * age);
}

// Thatch at local point p on a face of normal n: the albedo, and the view normal tilted by the straw's relief.
vec3 thatch(vec3 p, vec3 n, vec3 roof, float seed, float scale, mat4 to_view, inout vec3 view_normal) {
	float tile = thatch_tile * scale;
	if (abs(n.y) < 0.2) {
		// An upright face (eave band, fascia) shows the cut ends: dark, dense stubble in loose horizontal bundles.
		float u = along_wall(p, n) / scale;
		float stubble = vnoise(vec2(u * 900.0, p.y / scale * 300.0)) * 0.6 + vnoise(vec2(u * 260.0, p.y / scale * 60.0)) * 0.4;
		return roof * mix(0.38, 0.7, stubble);
	}
	vec2 h = normalize(n.xz + vec2(1e-5));
	vec3 across = vec3(-h.y, 0.0, h.x);
	float along = dot(p.xz, across.xz);
	// Down the slope (image rows run down the texture, and each course's fringe hangs at its foot); along X on a flat top.
	bool flat_top = abs(n.y) > 0.97;
	vec2 uv = flat_top ? vec2(p.x, p.z) / tile : vec2(along, -p.y / max(length(n.xz), 0.2)) / tile;
	vec3 down = flat_top ? vec3(0.0, 0.0, 1.0) : normalize(cross(across, n));
	float height;
	vec3 colour = textured(thatch_texture, thatch_mean, uv, roof, 1.15, thatch_relief, n,
		flat_top ? vec3(1.0, 0.0, 0.0) : across, down, to_view, view_normal, height);
	return roof_weather(colour, p, along, seed, scale, height);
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

	mat4 to_view = VIEW_MATRIX * MODEL_MATRIX;
	float seed = roof_tint.a;
	if (kind == 0) {
		vec3 view_normal = NORMAL;
		float height;
		vec2 uv = (upright ? vec2(u, -high) : local_pos.xz) / (plaster_tile * scale) + seed * 7.0;
		albedo = textured(plaster_texture, plaster_mean, uv, wall, 1.3, surface_relief, n, upright ? wall_right(n) : vec3(1.0, 0.0, 0.0),
			upright ? vec3(0.0, -1.0, 0.0) : vec3(0.0, 0.0, 1.0), to_view, view_normal, height);
		albedo *= 0.9 + 0.16 * mottle;
		NORMAL = view_normal;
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
		vec3 view_normal = NORMAL;
		float height;
		vec2 uv = (upright ? vec2(u, -high) : local_pos.xz) / (ashlar_tile * scale) + vec2(seed * 5.0, 0.0);
		vec3 base = vec3(0.72, 0.69, 0.62) * (0.94 + 0.1 * mottle) * fog;
		albedo = textured(ashlar_texture, ashlar_mean, uv, base, 1.1, surface_relief, n, upright ? wall_right(n) : vec3(1.0, 0.0, 0.0),
			upright ? vec3(0.0, -1.0, 0.0) : vec3(0.0, 0.0, 1.0), to_view, view_normal, height);
		NORMAL = view_normal;
		albedo = mix(albedo, albedo * vec3(0.78, 0.82, 0.7), 1.0 - smoothstep(-0.01, 0.014, high));
		rough = 0.9;
	} else if (kind == 3) {
		float grain = vnoise(vec2(u / (0.0016 * scale) + local_pos.z * 3.0, high / (0.03 * scale) + local_pos.x * 0.5));
		albedo = vec3(0.22, 0.14, 0.085) * (0.8 + 0.4 * grain) * fog;
		rough = 0.8;
	} else if (kind == 4) {
		// Glass seen into a dark room: deep blue with a pale sky streak across it.
		float streak = smoothstep(0.0, 1.0, vnoise(vec2((u + high * 0.6) / (0.012 * scale), 0.5)));
		albedo = mix(vec3(0.06, 0.08, 0.11), vec3(0.3, 0.4, 0.5), 0.2 * streak) * fog;
		vec3 world_up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
		EMISSION = sky_sheen(NORMAL, VIEW, world_up, streak) * 0.55 * fog;
		rough = 0.12;
		metal = 0.0;
	} else if (kind == 5) {
		vec3 view_normal = NORMAL;
		albedo = thatch(local_pos, n, roof, seed, scale, to_view, view_normal);
		NORMAL = view_normal;
		rough = 1.0;
	} else if (kind == 6 || kind == 7) {
		albedo = roof;
		if (upright && abs(n.y) < 0.05) {
			// A vertical face of a roof (gable cheek) is the wall's colour under boards.
			albedo = wall * 0.85;
		} else {
			// Courses down the slope, along X on a flat top, as thatch.
			vec2 h = normalize(n.xz + vec2(1e-5));
			vec3 across = vec3(-h.y, 0.0, h.x);
			float along = dot(local_pos.xz, across.xz);
			float slope = high / max(length(n.xz), 0.2);
			float size = (kind == 7 ? slate_tile : tile_tile) * scale;
			bool flat_top = abs(n.y) > 0.97;
			vec2 uv = (flat_top ? local_pos.xz : vec2(along, -slope)) / size + vec2(seed * 3.0, 0.0);
			vec3 right = flat_top ? vec3(1.0, 0.0, 0.0) : across;
			vec3 down = flat_top ? vec3(0.0, 0.0, 1.0) : normalize(cross(across, n));
			vec3 view_normal = NORMAL;
			float height;
			if (kind == 7) {
				albedo = textured(slate_texture, slate_mean, uv, roof, 1.0, surface_relief, n, right, down, to_view, view_normal, height);
			} else {
				albedo = textured(tile_texture, tile_mean, uv, roof, 1.0, surface_relief, n, right, down, to_view, view_normal, height);
			}
			NORMAL = view_normal;
			albedo = roof_weather(albedo, local_pos, along, seed, scale, height);
			rough = kind == 7 ? 0.5 : 0.75;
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
	} else if (kind == 12) {
		// Cast iron, painted near black, a little worn to the metal on its edges.
		albedo = vec3(0.07, 0.075, 0.08) * (0.85 + 0.3 * mottle) * fog;
		rough = 0.45;
		metal = 0.6;
	} else if (kind == 13) {
		// A flame: hot yellow at its root to orange at its tips, flickering.
		float flicker = 0.8 + 0.2 * sin(TIME * 13.0 + seed * 40.0) * sin(TIME * 7.3 + high * 300.0);
		vec3 hot = mix(vec3(1.0, 0.75, 0.25), vec3(1.0, 0.36, 0.08), smoothstep(0.0, 0.03, high));
		albedo = hot * 0.4 * fog;
		EMISSION = hot * 2.2 * flicker * fog;
		rough = 1.0;
	} else if (kind == 14) {
		// A lamp's glass, lit warm from inside.
		albedo = vec3(1.0, 0.86, 0.58) * 0.5 * fog;
		EMISSION = vec3(1.0, 0.82, 0.5) * 1.2 * fog;
		rough = 0.2;
	} else if (kind == 15) {
		// Track ballast: grey-brown stone chippings, as the railroad's bed (road.gdshader) where the track runs in.
		float chips = vnoise(local_pos.xz / (0.0012 * scale)) * 0.6 + vnoise(local_pos.xz / (0.004 * scale)) * 0.4;
		albedo = vec3(0.4, 0.37, 0.33) * (0.78 + 0.4 * chips) * fog;
		rough = 1.0;
	} else {
		albedo = vec3(0.88, 0.85, 0.78) * fog;
		rough = 0.6;
	}
	// Dirt thrown up at the foot of a wall, then grime and damp.
	if (kind <= 2) {
		albedo *= mix(0.66, 1.0, smoothstep(0.0, 0.016 * scale, high));
		if (upright) albedo = wall_weather(albedo, u, high, seed, scale);
	}
	// Ambient occlusion, as on the wall kits: the sky reaches a roof fully, a wall less, the underside of an eave least,
	// and less again toward the foot of the house, where the ground and the neighbours close in.
	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	occlusion *= mix(foot_occlusion, 1.0, smoothstep(0.0, 0.06 * scale, high));
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.25;
	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = metal;
}
