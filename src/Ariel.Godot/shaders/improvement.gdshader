// Terrain improvements modelled in Blender (tools/art/improvement_kit.py; ImprovementRenderer draws a model with this
// shader when its scene extras say "shader": "improvement"). The vertex colour rgb is the face's colour (sRGB values,
// already darkened by the ambient occlusion baked into each corner, and multiplied by the instance fog shade); its
// alpha names the surface kind, alpha = 1 - kind / 8:
//   0 paint (plaster, concrete, painted steel), 1 rubble stone, 2 ashlar, 3 roof slate or tile, 4 timber boards,
//   5 brick, 6 ribbed sheet metal, 7 glass, 8 glow (lamps, flames, energy).
// Kinds 1 to 4 lay the city wall textures (src/Ariel.Godot/Walls) over the colour, each divided by its texture's mean
// so the vertex colour stays the face's average; brick and ribbed metal are drawn here. Patterns are laid in world space
// like wall_masonry's: along an upright face and up it, up a roof slope, across a flat top. They tilt the normal and
// fade out where a pixel spans several courses, so distant views do not shimmer. The sky light is shaded by the face's
// facing (flat tops get all of it, upright faces less, undersides least) on top of the baked occlusion.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D rubble_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ashlar_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D slate_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one texture tile per kind (rubble, ashlar, slate, wood).
uniform vec4 tile_size = vec4(0.12, 0.13, 0.08, 0.08);
// Mean colour of each texture, so a textured face averages to its vertex colour.
uniform vec3 rubble_mean = vec3(0.639, 0.632, 0.628);
uniform vec3 ashlar_mean = vec3(0.936, 0.907, 0.871);
uniform vec3 slate_mean = vec3(0.325, 0.363, 0.417);
uniform vec3 wood_mean = vec3(0.489, 0.367, 0.271);
uniform float relief = 0.8;
// Brick course height and length, and the rib spacing of sheet metal, in world units.
uniform vec2 brick_size = vec2(0.0075, 0.018);
uniform float rib_spacing = 0.009;
uniform float upright_occlusion = 0.7;
uniform float underside_occlusion = 0.4;
uniform float glow_strength = 2.2;

varying vec3 world_pos;
varying vec3 world_normal;
// The kind is read per vertex and not interpolated, so no face ever blends two surfaces.
varying flat int kind_id;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	kind_id = int((1.0 - COLOR.a) * 8.0 + 0.5);
}

vec4 surface(int kind, vec2 uv) {
	if (kind == 1) return texture(rubble_texture, uv);
	if (kind == 2) return texture(ashlar_texture, uv);
	if (kind == 3) return texture(slate_texture, uv);
	return texture(wood_texture, uv);
}

vec3 mean_of(int kind) {
	if (kind == 1) return rubble_mean;
	if (kind == 2) return ashlar_mean;
	if (kind == 3) return slate_mean;
	return wood_mean;
}

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

// 1 inside a band from lo to hi of each unit cell of t, smoothed over a pixel.
float band(float t, float lo, float hi) {
	float f = fract(t);
	float w = max(fwidth(t), 1e-4);
	return smoothstep(lo - w, lo + w, f) * (1.0 - smoothstep(hi - w, hi + w, f));
}

void fragment() {
	vec3 colour = COLOR.rgb;
	int kind = kind_id;
	vec3 n = normalize(world_normal);
	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	bool flat_top = abs(n.y) > 0.92;
	vec3 along = flat_top ? vec3(1.0, 0.0, 0.0) : normalize(vec3(-n.z, 0.0, n.x) + vec3(1e-5, 0.0, 0.0));
	vec3 up = flat_top ? vec3(0.0, 0.0, 1.0) : normalize(cross(along, n));
	vec2 plane = vec2(dot(world_pos, along), dot(world_pos, up));
	float rough = 0.85;
	float metal = 0.0;
	float spec = 0.5;
	vec3 emission = vec3(0.0);
	if (kind >= 1 && kind <= 4) {
		float tile = tile_size[kind - 1];
		// Image rows run down the texture, so v counts down the face.
		vec2 uv = vec2(plane.x, -plane.y) / tile;
		vec4 tex = surface(kind, uv);
		float step_uv = 1.5 / 512.0;
		float du = surface(kind, uv + vec2(step_uv, 0.0)).a - tex.a;
		float dv = surface(kind, uv + vec2(0.0, step_uv)).a - tex.a;
		float fade = clamp(1.5 - length(fwidth(uv)) * 300.0, 0.0, 1.0);
		n = normalize(n - (along * du - up * dv) * relief * fade * 6.0);
		colour *= mix(vec3(1.0), tex.rgb / mean_of(kind), 0.35 + 0.65 * fade);
		occlusion *= mix(0.7, 1.0, tex.a);
		rough = kind == 3 ? 0.7 : 0.9;
	} else if (kind == 5 && !flat_top) {
		float cy = plane.y / brick_size.x;
		float cx = plane.x / brick_size.y + 0.5 * mod(floor(cy), 2.0);
		float resolved = 1.0 - smoothstep(0.25, 0.7, fwidth(cy));
		float brick = band(cy, 0.0, 0.82) * band(cx, 0.0, 0.92);
		vec2 cell = floor(vec2(cx, cy));
		float tint = 0.86 + 0.24 * hash(cell);
		// Mortar is pale whatever the brick colour; the brick's brightest channel carries its occlusion and fog.
		vec3 mortar = vec3(0.78, 0.74, 0.66) * max(colour.r, max(colour.g, colour.b)) * 1.1;
		colour = mix(colour * 0.97, mix(mortar, colour * tint, brick), resolved);
		occlusion *= mix(1.0, mix(0.7, 1.0, brick), resolved);
		rough = 0.95;
	} else if (kind == 6) {
		float r = plane.x / rib_spacing;
		float resolved = 1.0 - smoothstep(0.25, 0.7, fwidth(r));
		float wave = sin(r * 6.2832);
		n = normalize(n + along * wave * 0.35 * resolved);
		colour *= 1.0 + 0.08 * wave * resolved;
		rough = 0.5;
		metal = 0.35;
	} else if (kind == 7) {
		// Glass: dark, glossy, with a faint sky sheen toward grazing angles.
		float facing = clamp(dot(normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz), VIEW), 0.0, 1.0);
		colour = mix(colour, vec3(0.55, 0.68, 0.8), pow(1.0 - facing, 3.0) * 0.3);
		rough = 0.12;
		spec = 0.9;
	} else if (kind == 8) {
		emission = colour * glow_strength;
		occlusion = 1.0;
		rough = 0.6;
	} else {
		float mottle = hash(floor(world_pos.xz * 300.0) + floor(world_pos.y * 300.0));
		rough = 0.8;
		colour *= 0.97 + 0.04 * mottle * clamp(1.5 - length(fwidth(world_pos.xz)) * 300.0, 0.0, 1.0);
	}
	ALBEDO = colour;
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = rough;
	METALLIC = metal;
	SPECULAR = spec;
	EMISSION = emission;
}
