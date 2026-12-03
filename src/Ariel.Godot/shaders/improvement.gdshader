// Terrain improvement models made in Blender (ImprovementRenderer, tools/art/improvement_blender.py), chosen by the
// model's scene extra shader = "improvement". Like the wall kits (wall_masonry.gdshader), the vertex colour alpha names
// the surface kind (alpha = 1 - kind / 8): 0 plain, 1 rubble stone, 2 ashlar, 3 slate, 4 timber, 5 thatch, 6 plaster or
// mud, 7 clay tile, 8 glow. On a textured kind the rgb tints the kind's texture (colour in rgb, height in alpha); on a
// plain face it is the colour itself; on a glow face (fire, lit doorways, lamps, gold, screens) it is also emitted.
// The model's ambient occlusion is baked into the rgb, and the rgb carries the instance fog shade too.
// Textures are laid in world space: on upright faces along the face and up it, on sloping roofs along the eaves and up
// the slope, on flat tops across the ground plane, so thatch courses and tile rows run level whatever the part's turn.
// The height map tilts the normal so joints, course edges and gaps catch the light, and darkens them a little.
// Ambient light is shaded like the walls: flat tops get all of it, upright faces less, undersides least.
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
uniform float relief = 0.8;
uniform float glow_strength = 1.0;
uniform float upright_occlusion = 0.6;
uniform float underside_occlusion = 0.3;

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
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

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

void fragment() {
	vec3 colour = COLOR.rgb;
	int kind = int((1.0 - COLOR.a) * 8.0 + 0.5);
	vec3 n = normalize(world_normal);
	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	if (kind >= 1 && kind <= 7) {
		bool flat_top = abs(n.y) > 0.92;
		vec3 along = flat_top ? vec3(1.0, 0.0, 0.0) : normalize(vec3(-n.z, 0.0, n.x) + vec3(1e-5, 0.0, 0.0));
		// Up the face: world up on an upright face, up the slope on a roof.
		vec3 up = flat_top ? vec3(0.0, 0.0, 1.0) : normalize(cross(n, along));
		float tile = kind <= 4 ? tile_size_a[kind - 1] : tile_size_b[kind - 5];
		vec2 uv = vec2(dot(world_pos, along), -dot(world_pos, up)) / tile;
		vec4 tex = surface(kind, uv);
		float step_uv = 1.5 / 512.0;
		float du = surface(kind, uv + vec2(step_uv, 0.0)).a - tex.a;
		float dv = surface(kind, uv + vec2(0.0, step_uv)).a - tex.a;
		float fade = clamp(1.5 - length(fwidth(uv)) * 300.0, 0.0, 1.0);
		n = normalize(n - (along * du - up * dv) * relief * fade * 6.0);
		colour *= tex.rgb * mix(0.78, 1.0, tex.a);
		occlusion *= mix(0.65, 1.0, tex.a);
	} else if (kind == 0) {
		// A faint mottle so plain paint, metal and cloth are not flat swatches.
		colour *= 0.94 + 0.08 * hash(floor(world_pos * 90.0));
	}
	ALBEDO = colour;
	if (kind == 8) {
		EMISSION = colour * glow_strength;
		occlusion = 1.0;
	}
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = kind == 3 || kind == 7 ? 0.7 : 0.9;
}
