// City wall kit parts (ImprovementRenderer, tools/art/walls_blender.py). Vertex colour alpha names the surface kind
// (alpha = 1 - kind / 8): 0 plain, 1 rubble stone, 2 ashlar, 3 slate shingles, 4 timber boards, 5 paving (the pale,
// close-set flagstones of the wall walks and tower tops). On a plain face the
// vertex colour rgb is the colour; on a textured face it is a brightness multiplier on the kind's texture
// (src/Ariel.Godot/Walls, colour in rgb, height in alpha). Either way it carries the instance fog shade.
// Textures are laid in world space: on walls along the face and up it, on flat tops across the ground plane, so courses
// run on unbroken from one curtain module to the next and a stretched module does not stretch its stones. The height
// map tilts the normal, so mortar joints and board gaps catch the light as relief, and darkens the joints a little.
// Ambient occlusion keeps the walls from looking evenly lit: the sky light reaches flat tops fully, upright faces less,
// the undersides of overhangs (machicolations, corbels, eaves) least, and less again toward a part's foot and in the
// texture's joints. It shades only the ambient light, so faces the sun reaches stay bright.
// The stone weathers in world space, so neighbouring modules differ and no pattern repeats with the kit: broad patches
// of lighter, darker and warmer stone, rain streaks down the upright faces, a mildew and moss band of uneven height at
// the foot of every part, moss on some flat tops, and the odd soot or rust stain. The paving only darkens and lightens
// a little in broad patches, so the walks stay paler than the stone around them.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D rubble_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ashlar_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D slate_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paving_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// World size of one texture tile per kind (rubble, ashlar, slate, wood), so stones keep their size on every part.
uniform vec4 tile_size = vec4(0.15, 0.17, 0.11, 0.1);
uniform float paving_tile = 0.09;
uniform float relief = 0.9;
// Ambient light reaching an upright face, an underside, and the foot of a part, against 1 on a flat top.
uniform float upright_occlusion = 0.55;
uniform float underside_occlusion = 0.25;
uniform float foot_occlusion = 0.55;

// Highest reach of the mildew band at a part's foot, and how much of it varies along the wall.
uniform float mildew_height = 0.09;
uniform float weathering = 1.0;

varying vec3 world_pos;
varying vec3 world_normal;
varying float local_height;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	local_height = VERTEX.y;
}

#include "res://shaders/hash.gdshaderinc"
#include "res://shaders/weathering.gdshaderinc"

// Weathering over the stone colour at a point of an upright face (u along it, y up) or a flat top.
vec3 weather(vec3 colour, vec3 p, vec2 face, bool flat_top, float height, inout float rough) {
	// Broad patches: some stones lighter, some sooty, some warmer, a few slabs across.
	float broad = weather_noise(face * 9.0, 71u) * 0.7 + weather_noise(face * 31.0, 72u) * 0.3;
	colour *= mix(0.8, 1.12, broad);
	colour = mix(colour, colour * vec3(1.08, 0.98, 0.86), smoothstep(0.6, 0.85, weather_noise(face * 5.0, 73u)) * 0.6);
	if (flat_top) {
		float moss = smoothstep(0.55, 0.8, weather_noise(p.xz * 14.0, 74u) * 0.75 + weather_noise(p.xz * 60.0, 75u) * 0.25);
		return mix(colour, vec3(0.24, 0.3, 0.14) * (0.8 + 0.4 * broad), moss * 0.7);
	}
	// Rain streaks: thin vertical runs, darker, stretched down the face.
	float streak = weather_noise(vec2(face.x * 90.0, face.y * 4.0), 76u);
	colour *= 1.0 - 0.22 * smoothstep(0.55, 0.85, streak) * smoothstep(0.4, 0.7, weather_noise(face * vec2(6.0, 1.5), 77u));
	// Mildew at the foot: dark green-black, fading upward from a ragged line; a little moss on top of it.
	float reach = mildew_height * (0.35 + 0.65 * weather_noise(vec2(face.x * 22.0, 0.0), 78u))
		+ 0.012 * (weather_noise(face * 120.0, 79u) - 0.5);
	float damp = 1.0 - smoothstep(reach * 0.3, reach, height);
	float blotch = 0.6 + 0.4 * weather_noise(face * 70.0, 80u);
	colour = mix(colour, vec3(0.13, 0.16, 0.09), damp * blotch * 0.85);
	colour = mix(colour, vec3(0.26, 0.33, 0.14), damp * smoothstep(0.65, 0.85, weather_noise(face * 45.0, 85u)) * 0.6);
	rough = mix(rough, 1.0, damp);
	// The odd lopsided stain of soot or rust.
	return colour * (1.0 - 0.3 * stain_blots(face, 14.0, 0.02));
}

vec4 surface(int kind, vec2 uv) {
	if (kind == 1) return texture(rubble_texture, uv);
	if (kind == 2) return texture(ashlar_texture, uv);
	if (kind == 3) return texture(slate_texture, uv);
	if (kind == 4) return texture(wood_texture, uv);
	return texture(paving_texture, uv);
}

void fragment() {
	vec3 colour = COLOR.rgb;
	int kind = int((1.0 - COLOR.a) * 8.0 + 0.5);
	vec3 n = normalize(world_normal);
	float occlusion = n.y >= 0.0 ? mix(upright_occlusion, 1.0, smoothstep(0.3, 0.95, n.y))
		: mix(upright_occlusion, underside_occlusion, smoothstep(0.0, 0.7, -n.y));
	occlusion *= mix(foot_occlusion, 1.0, smoothstep(-0.02, 0.12, local_height));
	if (kind >= 1 && kind <= 5) {
		bool flat_top = abs(n.y) > 0.9;
		vec3 along = flat_top ? vec3(1.0, 0.0, 0.0) : normalize(vec3(-n.z, 0.0, n.x) + vec3(1e-5, 0.0, 0.0));
		vec3 up = flat_top ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
		float tile = kind == 5 ? paving_tile : tile_size[kind - 1];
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
	float rough = kind == 3 ? 0.65 : 0.9;
	if ((kind == 1 || kind == 2) && weathering > 0.0) {
		vec3 nw = normalize(world_normal);
		bool flat_top = abs(nw.y) > 0.9;
		vec3 along = normalize(vec3(-nw.z, 0.0, nw.x) + vec3(1e-5, 0.0, 0.0));
		vec2 face = flat_top ? world_pos.xz : vec2(dot(world_pos, along), world_pos.y);
		colour = mix(colour, weather(colour, world_pos, face, flat_top, local_height, rough), weathering);
	} else if (kind == 5 && weathering > 0.0) {
		float broad = weather_noise(world_pos.xz * 9.0, 71u) * 0.7 + weather_noise(world_pos.xz * 31.0, 72u) * 0.3;
		colour *= mix(1.0, mix(0.9, 1.06, broad), weathering);
	}
	ALBEDO = colour;
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = rough;
}
