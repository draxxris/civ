// Terrain improvement models modelled in Blender (tools/art/improvement_kit.py; ImprovementRenderer picks this shader
// for a model whose scene extras say "shader": "improvement"). The vertex colour is the face's colour (times the
// instance fog shade) and its alpha names the surface kind, alpha = 1 - kind / 16:
// 0 plain, 1 plaster, 2 fieldstone, 3 boards, 4 logs, 5 thatch, 6 shingles, 7 clay tiles, 8 glass, 9 metal,
// 10 foliage, 11 cloth or hide, 12 hay, 13 panels, 14 door, 15 glow.
// The geometry carries the shape (recessed doors and windows, eaves, beams); the shader adds each kind's fine pattern
// as brightness over the colour, laid out in the part's own coordinates, and fades it to its average where a pixel
// spans several courses so far views do not shimmer. Ambient occlusion keeps the models from looking evenly lit: the
// sky light reaches flat tops fully, upright faces less, undersides (eaves, overhangs) least, and less again toward a
// part's foot and in a pattern's joints. It shades only the ambient light, so faces the sun reaches stay bright.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

uniform float upright_occlusion = 0.6;
uniform float underside_occlusion = 0.3;
uniform float foot_occlusion = 0.5;

varying vec3 local_pos;
varying vec3 local_normal;
varying flat float kind_id;

void vertex() {
	local_pos = VERTEX;
	local_normal = NORMAL;
	kind_id = (1.0 - COLOR.a) * 16.0;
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

// 1 inside [lo, hi) of each unit cell of t, softened by the pixel footprint.
float band(float t, float lo, float hi) {
	float f = fract(t);
	float w = max(fwidth(t), 1e-4);
	return smoothstep(lo - w, lo + w, f) * (1.0 - smoothstep(hi - w, hi + w, f));
}

// 1 while cells of t are resolved on screen, falling to 0 when a pixel spans most of a cell.
float resolved(float cells) {
	return 1.0 - smoothstep(0.25, 0.7, fwidth(cells));
}

void fragment() {
	vec3 colour = COLOR.rgb;
	int kind = int(kind_id + 0.5);
	vec3 n = normalize(local_normal);
	vec3 p = local_pos;
	bool upright = abs(n.y) < 0.6;
	// Coordinates across a face: along it and up it on upright faces; the ground plane on flat ones.
	float u = abs(n.x) > abs(n.z) ? p.z * sign(n.x) : -p.x * sign(n.z);
	vec2 face = upright ? vec2(u, p.y) : p.xz;
	// On a sloped roof: across the slope (along the ridge) and up it.
	vec2 slope_dir = normalize(n.xz + vec2(1e-5));
	vec2 roof = vec2(dot(p.xz, vec2(-slope_dir.y, slope_dir.x)), p.y / max(length(n.xz), 0.25));
	float shade = 1.0;
	float joints = 1.0;  // ambient occlusion of the pattern's joints
	float rough = 0.85;
	float metal = 0.0;
	vec3 emit = vec3(0.0);
	float mottle = vnoise(face / 0.02);

	if (kind == 1) {
		shade = 0.86 + 0.14 * mottle + 0.06 * vnoise(face / 0.006);
		rough = 0.95;
	} else if (kind == 2) {
		// Fieldstone: courses of rounded stones of uneven length, each a little different, in dark mortar.
		float cy = face.y / 0.014;
		float row = floor(cy);
		float cx = face.x / (0.02 + 0.008 * hash(vec2(row, 3.0))) + 0.5 * row;
		float tint = hash(vec2(floor(cx), row));
		vec2 cell = vec2(fract(cx), fract(cy)) - 0.5;
		float stone = 1.0 - smoothstep(0.32, 0.5, max(abs(cell.x) * 0.9, abs(cell.y)));
		float fade = resolved(cy);
		shade = mix(0.92, mix(0.55, 0.8 + 0.4 * tint, stone) * (0.94 + 0.12 * mottle), fade);
		joints = mix(1.0, mix(0.6, 1.0, stone), fade);
		rough = 0.95;
	} else if (kind == 3 || kind == 14) {
		// Boards: upright planks on walls (along X on flat faces) with grain and dark gaps.
		float across = (upright ? face.x : p.x) / (kind == 14 ? 0.008 : 0.011);
		float plank = band(across, 0.07, 1.0);
		float tint = hash(vec2(floor(across), 7.0));
		float grain = vnoise(vec2(across * 6.0, (upright ? face.y : p.z) / 0.03));
		float fade = resolved(across);
		shade = mix(0.9, mix(0.55, 0.84 + 0.24 * tint, plank) * (0.88 + 0.2 * grain), fade);
		joints = mix(1.0, mix(0.65, 1.0, plank), fade);
		rough = 0.9;
	} else if (kind == 4) {
		// Logs: rounded horizontal courses, dark between them.
		float cy = face.y / 0.017;
		float round_ = sin(fract(cy) * 3.14159);
		float grain = vnoise(vec2(face.x / 0.05, cy * 3.0));
		float fade = resolved(cy);
		shade = mix(0.85, (0.5 + 0.55 * round_) * (0.9 + 0.2 * grain), fade);
		joints = mix(1.0, 0.55 + 0.45 * round_, fade);
		rough = 0.9;
	} else if (kind == 5 || kind == 12) {
		// Thatch and hay: fine strands down the slope in ragged courses.
		float rows = roof.y / (kind == 5 ? 0.016 : 0.012);
		float strands = vnoise(vec2(roof.x / 0.0018, roof.y / 0.02));
		float ragged = vnoise(vec2(roof.x / 0.012, floor(rows)));
		float edge = mix(0.72, 1.0, smoothstep(0.0, 0.3 + 0.35 * ragged, fract(rows)));
		float fade = resolved(rows);
		shade = mix(0.9, edge * (0.8 + 0.36 * strands), fade);
		joints = mix(1.0, edge, fade);
		rough = 1.0;
	} else if (kind == 6 || kind == 7) {
		// Shingles (staggered flat rows) and clay tiles (rounded channels).
		bool tiles = kind == 7;
		float rows = (upright ? face.y : roof.y) / (tiles ? 0.012 : 0.01);
		float row = floor(rows);
		float cols = (upright ? face.x : roof.x) / (tiles ? 0.013 : 0.011) + (tiles ? 0.0 : 0.5 * mod(row, 2.0));
		float tint = hash(vec2(floor(cols), row));
		float lap = mix(0.6, 1.0, smoothstep(0.0, 0.35, fract(rows)));
		float side = tiles ? 0.55 + 0.45 * sin(fract(cols) * 3.14159) : mix(0.7, 1.0, band(cols, 0.06, 1.0));
		float fade = resolved(rows);
		shade = mix(0.9, lap * side * (0.82 + 0.3 * tint), fade);
		joints = mix(1.0, lap, fade);
		rough = tiles ? 0.75 : 0.85;
	} else if (kind == 8) {
		float streak = vnoise(vec2((face.x + face.y * 0.6) / 0.012, 0.5));
		shade = 0.8 + 0.7 * streak;
		rough = 0.15;
		metal = 0.2;
	} else if (kind == 9) {
		shade = 0.9 + 0.12 * vnoise(face / vec2(0.05, 0.004));
		rough = 0.45;
		metal = 0.55;
	} else if (kind == 10) {
		// Foliage: clumps of leaves catching the light, deep between them.
		float clump = vnoise(p.xz / 0.012 + p.y / 0.015);
		float leaf = vnoise(p.xy / 0.005 + p.zx / 0.006);
		shade = 0.72 + 0.4 * clump + 0.18 * leaf;
		joints = 0.6 + 0.4 * clump;
		rough = 0.9;
	} else if (kind == 11) {
		shade = 0.88 + 0.12 * mottle + 0.06 * vnoise(face / 0.004);
		rough = 0.95;
	} else if (kind == 13) {
		// Panels: a seamed grid of large flat sheets.
		float sx = face.x / 0.05, sy = face.y / 0.04;
		float seam = band(sx, 0.03, 1.0) * band(sy, 0.04, 1.0);
		shade = mix(0.97, mix(0.72, 1.0, seam), resolved(sx));
		rough = 0.5;
	} else if (kind == 15) {
		emit = colour * 1.4;
		rough = 0.4;
	}
	if (kind == 14) shade *= 0.9;

	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	occlusion *= mix(foot_occlusion, 1.0, smoothstep(-0.01, 0.07, p.y)) * joints;
	ALBEDO = colour * shade * mix(0.82, 1.0, smoothstep(-0.01, 0.05, p.y));
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.0;
	ROUGHNESS = rough;
	METALLIC = metal;
	EMISSION = emit;
}
