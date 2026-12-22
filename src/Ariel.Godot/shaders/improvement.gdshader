// Terrain improvements modelled in Blender (tools/art/improvements_blender; ImprovementRenderer draws a model with this
// shader when its scene extras say "shader": "improvement"). Each vertex colour's rgb is the face's average colour
// (linear albedo, darkened by the ambient occlusion baked into each corner, and multiplied by the instance fog shade);
// its alpha names the surface kind, alpha = 1 - kind / 16 (the table in tools/art/improvements_blender/surface.py):
//    0 plain (paint, cloth)   4 wood boards   8 glow           12 smooth metal
//    1 rubble stone           5 thatch        9 brick          13 logs
//    2 ashlar                 6 plaster      10 ribbed metal   14 foliage
//    3 slate                  7 clay tile    11 glass          15 panels
// Kinds 1 to 7 lay a texture over the colour: the city wall textures (src/Ariel.Godot/Walls) and the improvement
// textures (src/Ariel.Godot/Improvements), colour in rgb and height in alpha. Each is darkened in its joints by the
// height and divided by its mean (surface_means.gdshaderinc, which the Blender export reads too), so a textured face
// still averages to its vertex colour. The other kinds are drawn here, each also averaging to its colour.
// Patterns are laid in world space like wall_masonry's: along an upright face and up it, up a roof slope, across a
// flat top. They tilt the normal and fade where a pixel spans several courses, so distant views do not shimmer.
// The sky light is shaded by the face's facing (flat tops get all of it, upright faces less, undersides least) and by
// the texture's joints, on top of the baked occlusion. It shades only the ambient light, so sunlit faces stay bright.
// Every face also darkens toward the ground it stands on (foot_darkness over foot_height): the ground reflects little
// light up into the wall's foot, and the walls round it shade each other. It darkens the colour itself, ambient and sun
// alike, so it shows on sunlit walls too, and it is the same on every improvement (above_ground, below).
// Each instance's custom data is (disrepair, splash, slope along X, slope along Z) (ImprovementRenderer). The slope is the
// ground's at the piece's origin, so on a hillside the foot is where the wall meets the ground, not at one level: a wall
// standing bare down the slope is no darker than one on flat land. A contoured mesh (contoured) is many bent pieces in one:
// it has no instance, and its UV holds each vertex's height above the ground and its improvement's disrepair instead. Splash muddies the upright faces near the
// ground, as rain throws mud up a wall's foot, to a ragged edge about splash_height high (the piece's origin stands on
// the ground). An improvement in disrepair is weathered: dulled and darkened, streaked down its upright faces, mossy
// on its tops, its masonry (rubble, ashlar, plaster) cracked from the crack atlas (weathering.gdshaderinc), and its
// lights are out.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D rubble_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ashlar_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D slate_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D thatch_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D plaster_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tile_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one texture tile per kind: rubble, ashlar, slate, wood; then thatch, plaster, tile.
uniform vec4 tile_size_a = vec4(0.12, 0.14, 0.09, 0.08);
uniform vec3 tile_size_b = vec3(0.1, 0.2, 0.07);
#include "res://shaders/surface_means.gdshaderinc"
#include "res://shaders/hash.gdshaderinc"
#include "res://shaders/weathering.gdshaderinc"
uniform sampler2D cracks_texture : filter_linear_mipmap_anisotropic, repeat_disable;
// World size of one crack cell on masonry in disrepair, and the share of cells that hold a crack.
uniform float crack_size = 0.11;
uniform float crack_share = 0.55;
uniform float joint_occlusion = 0.65;
uniform float relief = 0.8;
// Brick course height and length, and the rib spacing of sheet metal, in world units.
uniform vec2 brick_size = vec2(0.0075, 0.018);
uniform float rib_spacing = 0.009;
uniform float upright_occlusion = 0.6;
uniform float underside_occlusion = 0.3;
uniform float glow_strength = 2.2;
uniform float splash_height = 0.09;
// How dark a wall's foot is, how far up it the darkening reaches (world units), and the curve it follows (higher is
// darker near the ground and fades out faster).
uniform float foot_darkness = 0.55;
uniform float foot_height = 0.09;
uniform float foot_curve = 1.6;
uniform bool contoured = false;
uniform vec3 splash_colour : source_color = vec3(0.68, 0.55, 0.39);
uniform vec3 moss_colour : source_color = vec3(0.22, 0.27, 0.12);

varying vec3 world_pos;
varying vec3 world_normal;
// The kind is read per vertex and not interpolated, so no face ever blends two surfaces.
varying flat int kind_id;
// Disrepair and splash of the instance, and the height of the point above the piece's ground.
varying flat vec2 wear;
varying float above_ground;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	kind_id = int((1.0 - COLOR.a) * 16.0 + 0.5);
	vec3 origin = MODEL_MATRIX[3].xyz;
	wear = contoured ? vec2(UV.y, 0.0) : INSTANCE_CUSTOM.xy;
	// The slope only lowers the ground: hills are round, and up the slope it would soon stand above the real ground.
	above_ground = contoured ? UV.x : world_pos.y - origin.y - min(dot(INSTANCE_CUSTOM.zw, world_pos.xz - origin.xz), 0.0);
}

vec4 surface(int kind, vec2 uv) {
	if (kind == 1) return texture(rubble_texture, uv);
	if (kind == 2) return texture(ashlar_texture, uv);
	if (kind == 3) return texture(slate_texture, uv);
	if (kind == 4) return texture(wood_texture, uv);
	if (kind == 5) return texture(thatch_texture, uv);
	if (kind == 6) return texture(plaster_texture, uv);
	return texture(tile_texture, uv);
}

vec3 mean_of(int kind) {
	if (kind == 1) return rubble_mean;
	if (kind == 2) return ashlar_mean;
	if (kind == 3) return slate_mean;
	if (kind == 4) return wood_mean;
	if (kind == 5) return thatch_mean;
	if (kind == 6) return plaster_mean;
	return tile_mean;
}

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float hash3(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// 1 inside a band from lo to hi of each unit cell of t, smoothed over a pixel.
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
	int kind = kind_id;
	vec3 n = normalize(world_normal);
	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	bool flat_top = abs(n.y) > 0.92;
	vec3 along = flat_top ? vec3(1.0, 0.0, 0.0) : normalize(vec3(-n.z, 0.0, n.x) + vec3(1e-5, 0.0, 0.0));
	// Up the face: world up on an upright face, up the slope on a roof, toward +Z on a flat top.
	vec3 up = flat_top ? vec3(0.0, 0.0, 1.0) : normalize(cross(along, n));
	vec2 plane = vec2(dot(world_pos, along), dot(world_pos, up));
	float rough = 0.85;
	float metal = 0.0;
	float spec = 0.5;
	vec3 emission = vec3(0.0);
	if (kind >= 1 && kind <= 7) {
		float tile = kind <= 4 ? tile_size_a[kind - 1] : tile_size_b[kind - 5];
		// Image rows run down the texture, so v counts down the face.
		vec2 uv = vec2(plane.x, -plane.y) / tile;
		vec4 tex = surface(kind, uv);
		float step_uv = 1.5 / 512.0;
		float du = surface(kind, uv + vec2(step_uv, 0.0)).a - tex.a;
		float dv = surface(kind, uv + vec2(0.0, step_uv)).a - tex.a;
		float fade = clamp(1.5 - length(fwidth(uv)) * 300.0, 0.0, 1.0);
		n = normalize(n - (along * du - up * dv) * relief * fade * 6.0);
		colour *= tex.rgb * mix(joint_shade, 1.0, tex.a) / mean_of(kind);
		occlusion *= mix(joint_occlusion, 1.0, tex.a);
		rough = kind == 3 || kind == 7 ? 0.7 : 0.9;
	} else if (kind == 9 && !flat_top) {
		// Brick: staggered courses in pale mortar.
		float cy = plane.y / brick_size.x;
		float cx = plane.x / brick_size.y + 0.5 * mod(floor(cy), 2.0);
		float fade = resolved(cy);
		float brick = band(cy, 0.0, 0.82) * band(cx, 0.0, 0.92);
		float tint = 0.86 + 0.24 * hash(floor(vec2(cx, cy)));
		// Mortar is pale whatever the brick colour; the brick's brightest channel carries its occlusion and fog.
		vec3 mortar = vec3(0.78, 0.74, 0.66) * max(colour.r, max(colour.g, colour.b)) * 1.1;
		colour = mix(colour * 0.97, mix(mortar, colour * tint, brick), fade);
		occlusion *= mix(1.0, mix(0.7, 1.0, brick), fade);
		rough = 0.95;
	} else if (kind == 10) {
		// Ribbed sheet metal: corrugations along the face.
		float r = plane.x / rib_spacing;
		float fade = resolved(r);
		float wave = sin(r * 6.2832);
		n = normalize(n + along * wave * 0.35 * fade);
		colour *= 1.0 + 0.08 * wave * fade;
		rough = 0.5;
		metal = 0.35;
	} else if (kind == 11) {
		// Glass: dark, glossy, with a faint sky sheen toward grazing angles.
		float facing = clamp(dot(normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz), VIEW), 0.0, 1.0);
		colour = mix(colour, vec3(0.55, 0.68, 0.8), pow(1.0 - facing, 3.0) * 0.3);
		rough = 0.12;
		spec = 0.9;
	} else if (kind == 12) {
		// Smooth metal: faint brushed streaks.
		colour *= 1.0 + 0.12 * (vnoise(plane / vec2(0.05, 0.004)) - 0.5);
		rough = 0.45;
		metal = 0.55;
	} else if (kind == 13) {
		// Logs: rounded courses, dark between them.
		float cy = plane.y / 0.017;
		float round_ = sin(fract(cy) * 3.14159);
		float grain = vnoise(vec2(plane.x / 0.05, cy * 3.0));
		float fade = resolved(cy);
		colour *= mix(1.0, (0.5 + 0.55 * round_) * (0.9 + 0.2 * grain) / 0.85, fade);
		occlusion *= mix(1.0, 0.55 + 0.45 * round_, fade);
		rough = 0.9;
	} else if (kind == 14) {
		// Foliage: clumps of leaves catching the light, deep between them.
		float clump = vnoise(world_pos.xz / 0.012 + world_pos.y / 0.015);
		float leaf = vnoise(world_pos.xy / 0.005 + world_pos.zx / 0.006);
		colour *= 0.72 + 0.4 * clump + 0.18 * leaf;
		occlusion *= 0.6 + 0.4 * clump;
		rough = 0.9;
	} else if (kind == 15) {
		// Panels: a seamed grid of large flat sheets.
		float sx = plane.x / 0.05;
		float seam = band(sx, 0.03, 1.0) * band(plane.y / 0.04, 0.04, 1.0);
		colour *= mix(1.0, mix(0.75, 1.03, seam), resolved(sx));
		rough = 0.5;
	} else if (kind == 8) {
		emission = colour * glow_strength;
		occlusion = 1.0;
		rough = 0.6;
	} else {
		// Plain: a faint mottle so paint and cloth are not flat swatches.
		colour *= 0.96 + 0.08 * hash3(floor(world_pos * 90.0));
		rough = 0.85;
	}
	// Splash and weathering, branch-free so their noise stays smooth across faces.
	float upright = 1.0 - smoothstep(0.5, 0.85, abs(n.y));
	vec2 spot = vec2(dot(world_pos.xz, vec2(0.7071, 0.7071)) + world_pos.x * 0.3, world_pos.y);
	float ragged = (vnoise(spot * vec2(90.0, 60.0)) - 0.5) * 0.6 + (vnoise(spot * 320.0) - 0.5) * 0.35;
	float splashed = wear.y * upright * (1.0 - smoothstep(0.55, 1.0, above_ground / splash_height + ragged));
	float specks = smoothstep(0.62, 0.8, vnoise(spot * 420.0)) * (1.0 - smoothstep(1.0, 1.8, above_ground / splash_height + ragged));
	splashed = max(splashed, wear.y * upright * specks * 0.8);
	float grey = dot(colour, vec3(0.3, 0.55, 0.15));
	colour = mix(colour, splash_colour * (0.6 + 0.6 * vnoise(spot * 150.0)), splashed * 0.85);
	occlusion = mix(occlusion, 1.0, splashed * 0.5);
	float decay = wear.x;
	float streaks = vnoise(vec2(dot(world_pos.xz, vec2(-n.z, n.x)) * 140.0, world_pos.y * 9.0));
	float stain = upright * smoothstep(0.35, 0.85, streaks);
	float moss = (1.0 - upright) * smoothstep(0.45, 0.75, vnoise(world_pos.xz * 70.0) * 0.7 + vnoise(world_pos.xz * 260.0) * 0.3);
	moss = max(moss, upright * (1.0 - smoothstep(0.0, splash_height * 0.8, above_ground + ragged * 0.02)) * 0.7);
	vec3 weathered = mix(vec3(grey), colour, 0.55) * (0.86 - 0.2 * stain);
	weathered = mix(weathered, moss_colour * max(grey / 0.3, 0.5), moss * 0.75);
	colour = mix(colour, weathered, decay);
	// Cracks run through the masonry of upright faces, a band of grime round each. Disrepair and kind are the same
	// across a triangle, so sound improvements skip the atlas without breaking its derivatives.
	if (decay > 0.0 && (kind == 1 || kind == 2 || kind == 6)) {
		vec3 crack = crack_cell(cracks_texture, plane / crack_size, crack_share, 71u);
		float masonry = decay * upright;
		colour *= 1.0 - 0.3 * masonry * crack.z;
		colour = mix(colour, colour * mix(0.06, 0.5, crack.y), masonry * crack.x);
		occlusion *= 1.0 - 0.5 * masonry * crack.x;
	}
	// Ground-level occlusion: walls and steep roofs darken toward their foot. A flat top (a table, a roof's ridge) takes none.
	float side = 1.0 - smoothstep(0.6, 0.95, n.y);
	float foot = 1.0 - foot_darkness * side * pow(1.0 - smoothstep(0.0, foot_height, above_ground), foot_curve);
	colour *= foot;
	occlusion *= foot;
	emission *= 1.0 - decay;
	colour = mix(colour, colour * 0.12, decay * float(kind == 8));
	rough = mix(rough, 0.95, decay);
	ALBEDO = colour;
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = rough;
	METALLIC = metal;
	SPECULAR = spec;
	EMISSION = emission;
}
