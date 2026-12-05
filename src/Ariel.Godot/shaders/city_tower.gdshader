// Modern city towers and blocks modelled in Blender (tools/art/city_towers.py, CityRenderer.Modern.cs). A building is a
// stack of storey-high kit pieces; the mesh carries geometry only and the kind of every face is its UV x,
// (kind + 0.5) / 16. Kinds: 0 concrete, 1 brick, 2 limestone, 3 render, 4 window glass, 5 curtain-wall glass,
// 6 dark metal (mullions, spandrels, canopies), 7 roof gravel, 8 steel, 9 timber staves, 10 beacon, 11 shop glass,
// 12 stone cladding in the facade tint, 13 roof-garden lawn, 14 tree foliage, 15 helipad.
// Instance colour: rgb = the facade tint times fog, a = fog. Instance custom: rgb = the glass tint times fog, a = a seed
// in 0..1. Patterns use each piece's own coordinates (VERTEX times the instance scale); every piece is a whole number
// of storeys and the brick and stone courses divide the storey, so courses run on unbroken from one piece to the next.
// Glass mirrors the sky (sky_sheen.gdshaderinc); concrete and render stain in streaks under each storey's ledge.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

// CityLayout.StoreyHeight(Modern): the height of one kit piece, and a whole number of brick and stone courses.
uniform float storey = 0.048;
// Ambient light reaching a facade and the underside of a ledge or canopy, against 1 on a roof.
uniform float upright_occlusion = 0.7;
uniform float underside_occlusion = 0.3;
// How strongly concrete and render stain where rain runs off the ledges.
uniform float staining = 1.0;
#include "res://shaders/sky_sheen.gdshaderinc"

varying vec3 local_pos;
varying vec3 local_normal;
varying flat float kind_id;
varying flat vec4 accent;

void vertex() {
	vec3 scale = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz));
	local_pos = VERTEX * scale;
	local_normal = NORMAL;
	kind_id = floor(UV.x * 16.0);
	accent = INSTANCE_CUSTOM;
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

// 1 while a pattern's cells are a few pixels across, fading to 0 (its average colour) when they shrink further.
float resolved(float cells) {
	return 1.0 - smoothstep(0.3, 0.75, fwidth(cells));
}

float along_wall(vec3 p, vec3 n) {
	return abs(n.x) > abs(n.z) ? p.z * sign(n.x) : -p.x * sign(n.z);
}

// Laid masonry: courses `per` to a storey, units `len` long, each a little different; mortar is darker.
vec3 courses(vec3 base, float u, float y, float per, float len, float joint, vec3 mortar) {
	float cy = y / (storey / per);
	float row = floor(cy);
	float cx = u / len + 0.5 * mod(row, 2.0);
	float unit = band(cy, 0.0, 1.0 - joint) * band(cx, 0.0, 1.0 - joint * 0.6);
	vec3 laid = mix(mortar, base * (0.84 + 0.3 * hash(vec2(floor(cx), row))), unit);
	return mix(base, laid, resolved(cy));
}

void fragment() {
	float fog = COLOR.a;
	vec3 facade = COLOR.rgb;
	vec3 glass_tint = accent.rgb;
	int kind = int(kind_id + 0.5);
	vec3 n = local_normal;
	bool upright = abs(n.y) < 0.5;
	float u = upright ? along_wall(local_pos, n) : local_pos.x;
	float y = upright ? local_pos.y : local_pos.z;
	float mottle = vnoise(vec2(u, y) / 0.03);
	vec3 albedo;
	vec3 world_up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	// Rain off each storey's ledge stains the facade below it in streaks, fading down the storey.
	float below_ledge = 1.0 - fract(local_pos.y / storey);
	float stain = smoothstep(0.45, 0.85, vnoise(vec2(u / 0.0025 + accent.a * 41.0, floor(local_pos.y / storey) * 3.1)))
		* smoothstep(0.3, 1.0, below_ledge) * staining * (upright ? 1.0 : 0.0);
	float rough = 0.9;
	float metal = 0.0;
	if (kind == 0) {
		// Precast panels: a fine joint every half storey up and every few metres along.
		float joints = (1.0 - band(u / 0.03, 0.0, 0.97)) + (upright ? 1.0 - band(y / (storey * 0.5), 0.0, 0.96) : 0.0);
		albedo = facade * (0.9 + 0.14 * mottle) * mix(1.0, 0.82, clamp(joints, 0.0, 1.0) * resolved(u / 0.03));
		albedo *= 1.0 - 0.25 * stain;
	} else if (kind == 1) {
		vec3 mortar = vec3(0.6, 0.57, 0.52) * fog;
		albedo = upright ? courses(facade * (0.94 + 0.1 * mottle), u, y, 7.0, 0.0145, 0.16, mortar) : facade * 0.9;
	} else if (kind == 2) {
		vec3 lime = vec3(0.8, 0.75, 0.64) * (0.94 + 0.1 * mottle) * fog;
		albedo = upright ? courses(lime, u, y, 4.0, 0.026, 0.08, lime * 0.72) : lime;
		rough = 0.85;
	} else if (kind == 12) {
		albedo = upright ? courses(facade * (0.94 + 0.1 * mottle), u, y, 4.0, 0.026, 0.08, facade * 0.72) : facade;
		rough = 0.85;
	} else if (kind == 13) {
		float beds = vnoise(local_pos.xz / 0.012);
		albedo = mix(vec3(0.3, 0.44, 0.2), vec3(0.42, 0.36, 0.24), smoothstep(0.62, 0.7, beds)) * (0.85 + 0.25 * vnoise(local_pos.xz / 0.003)) * fog;
		rough = 1.0;
	} else if (kind == 14) {
		albedo = mix(vec3(0.16, 0.32, 0.13), vec3(0.3, 0.45, 0.18), vnoise(vec2(u / 0.004, local_pos.y / 0.004) + accent.a * 17.0)) * fog;
		rough = 1.0;
	} else if (kind == 15) {
		// A helipad: dark deck, a white ring and a white H, centred on the crown.
		vec2 p = local_pos.xz;
		float r = length(p);
		float ring = smoothstep(0.004, 0.0, abs(r - 0.038));
		float h = step(abs(p.x), 0.012) * step(abs(p.y), 0.016) * (step(0.008, abs(p.x)) + step(abs(p.y), 0.002));
		albedo = mix(vec3(0.22, 0.23, 0.25), vec3(0.9, 0.88, 0.8), clamp(ring + h, 0.0, 1.0)) * fog;
		rough = 0.7;
	} else if (kind == 3) {
		albedo = facade * (0.88 + 0.16 * mottle + 0.06 * vnoise(vec2(u, y) / 0.006));
		albedo *= 1.0 - 0.2 * stain;
		rough = 1.0;
	} else if (kind == 4 || kind == 11) {
		// A window into a room: dark, with a pale sky streak; a few panes lit warmer; shopfronts brighter.
		float pane = hash(vec2(floor(u / 0.012), floor(local_pos.y / storey) + accent.a * 91.0));
		float streak = smoothstep(0.2, 0.9, vnoise(vec2((u + y * 0.7) / 0.02, accent.a * 13.0)));
		vec3 dark = kind == 11 ? vec3(0.2, 0.25, 0.27) : vec3(0.07, 0.09, 0.12);
		albedo = mix(mix(dark, glass_tint * 0.5, 0.35), vec3(0.42, 0.5, 0.58), 0.35 * streak);
		albedo = mix(albedo, vec3(0.5, 0.42, 0.3), kind == 11 ? 0.3 : step(0.93, pane) * 0.5);
		albedo *= fog;
		EMISSION = sky_sheen(NORMAL, VIEW, world_up, streak) * (kind == 11 ? 0.35 : 0.55) * fog;
		rough = 0.1;
		metal = 0.0;
	} else if (kind == 5) {
		// Curtain-wall glass: the building's tint, brighter toward the top of each pane where it mirrors the sky.
		float sky = smoothstep(0.0, 1.0, fract(local_pos.y / storey));
		float streak = vnoise(vec2((u + y * 0.5) / 0.05, accent.a * 7.0));
		float pane = vnoise(vec2(floor(u / 0.0125), floor(local_pos.y / storey)));
		albedo = glass_tint * (0.6 + 0.25 * sky * streak + 0.15 * pane);
		EMISSION = sky_sheen(NORMAL, VIEW, world_up, streak * 0.7 + pane * 0.3) * mix(vec3(1.0), glass_tint / max(fog, 0.05), 0.35) * 0.6 * fog;
		rough = 0.08;
		metal = 0.2;
	} else if (kind == 6) {
		albedo = vec3(0.27, 0.29, 0.31) * (0.92 + 0.12 * mottle) * fog;
		rough = 0.45;
		metal = 0.55;
	} else if (kind == 7) {
		albedo = vec3(0.44, 0.43, 0.41) * (0.84 + 0.22 * vnoise(local_pos.xz / 0.004)) * fog;
		rough = 1.0;
	} else if (kind == 8) {
		albedo = vec3(0.6, 0.62, 0.64) * (0.92 + 0.1 * mottle) * fog;
		rough = 0.35;
		metal = 0.7;
	} else if (kind == 9) {
		float staves = band(atan(local_pos.z, local_pos.x) * 9.0, 0.0, 0.9);
		albedo = vec3(0.42, 0.3, 0.2) * (0.75 + 0.25 * staves) * (0.85 + 0.2 * vnoise(vec2(u / 0.003, y / 0.03))) * fog;
	} else if (kind == 10) {
		albedo = vec3(0.85, 0.12, 0.08) * fog;
		EMISSION = vec3(0.9, 0.1, 0.05) * fog;
	} else {
		albedo = facade;
	}
	// Ambient occlusion: the sky reaches roofs fully, facades less, the undersides of canopies and ledges least.
	vec3 nn = local_normal;
	AO = nn.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, nn.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -nn.y));
	AO_LIGHT_AFFECT = 0.25;
	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = metal;
}
