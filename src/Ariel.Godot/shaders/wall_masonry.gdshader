// City wall kit parts (ImprovementRenderer, tools/art/walls_blender.py). Vertex colour alpha names the surface kind
// (alpha = 1 - kind / 8): 0 plain, 1 rubble stone, 2 ashlar, 3 slate shingles, 4 timber boards. On a plain face the
// vertex colour rgb is the colour; on a textured face it is a brightness multiplier on the kind's texture
// (src/Ariel.Godot/Walls, colour in rgb, height in alpha). Either way it carries the instance fog shade.
// Textures are laid in world space: on walls along the face and up it, on flat tops across the ground plane, so courses
// run on unbroken from one curtain module to the next and a stretched module does not stretch its stones. The height
// map tilts the normal, so mortar joints and board gaps catch the light as relief, and darkens the joints a little.
// Ambient occlusion keeps the walls from looking evenly lit: the sky light reaches flat tops fully, upright faces less,
// the undersides of overhangs (machicolations, corbels, eaves) least, and less again toward a part's foot and in the
// texture's joints. It shades only the ambient light, so faces the sun reaches stay bright.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D rubble_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ashlar_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D slate_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one texture tile per kind (rubble, ashlar, slate, wood), so stones keep their size on every part.
uniform vec4 tile_size = vec4(0.15, 0.17, 0.11, 0.1);
uniform float relief = 0.9;
// Ambient light reaching an upright face, an underside, and the foot of a part, against 1 on a flat top.
uniform float upright_occlusion = 0.55;
uniform float underside_occlusion = 0.25;
uniform float foot_occlusion = 0.55;

varying vec3 world_pos;
varying vec3 world_normal;
varying float local_height;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	local_height = VERTEX.y;
}

vec4 surface(int kind, vec2 uv) {
	if (kind == 1) return texture(rubble_texture, uv);
	if (kind == 2) return texture(ashlar_texture, uv);
	if (kind == 3) return texture(slate_texture, uv);
	return texture(wood_texture, uv);
}

void fragment() {
	vec3 colour = COLOR.rgb;
	int kind = int((1.0 - COLOR.a) * 8.0 + 0.5);
	vec3 n = normalize(world_normal);
	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	occlusion *= mix(foot_occlusion, 1.0, smoothstep(-0.02, 0.12, local_height));
	if (kind >= 1 && kind <= 4) {
		bool flat_top = abs(n.y) > 0.9;
		vec3 along = flat_top ? vec3(1.0, 0.0, 0.0) : normalize(vec3(-n.z, 0.0, n.x) + vec3(1e-5, 0.0, 0.0));
		vec3 up = flat_top ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
		float tile = tile_size[kind - 1];
		// Image rows run down the texture, so v counts down the wall.
		vec2 uv = vec2(dot(world_pos, along), -dot(world_pos, up)) / tile;
		vec4 tex = surface(kind, uv);
		// The height's slope across one texel, in both directions, tilts the normal.
		float step_uv = 1.5 / 512.0;
		float du = surface(kind, uv + vec2(step_uv, 0.0)).a - tex.a;
		float dv = surface(kind, uv + vec2(0.0, step_uv)).a - tex.a;
		float fade = clamp(1.5 - length(fwidth(uv)) * 300.0, 0.0, 1.0);
		n = normalize(n - (along * du - up * dv) * relief * fade * 6.0);
		colour *= tex.rgb * mix(0.8, 1.0, tex.a);
		occlusion *= mix(0.6, 1.0, tex.a);
	}
	// Ground contact: each part darkens toward the foot it stands on.
	colour *= mix(0.8, 1.0, smoothstep(-0.02, 0.08, local_height));
	ALBEDO = colour;
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = kind == 3 ? 0.65 : 0.9;
}
