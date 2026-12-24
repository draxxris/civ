// A surface with a colour map and a normal map of its own, taken from elsewhere (tools/art/improvements_blender/textured.py):
// ImprovementRenderer draws a surface with this shader when its glTF material has a texture. The maps lie on the second UVs of the mesh
// drawn. Tangents are found from how those UVs run across each triangle, so they stay right however the ground bends the mesh and
// however the texture was unwrapped. The vertex colour is the fog times any shade the maps do not hold. Only contoured meshes
// (ImprovementRenderer.Contours.cs) are drawn with it: the first UV holds the height above the ground and the disrepair.
shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D skin_colour : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D skin_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float skin_roughness = 0.85;
#include "res://shaders/improvement_wear.gdshaderinc"
#include "res://shaders/motion.gdshaderinc"

varying vec3 world_pos;
varying vec3 world_normal;
varying flat float disrepair;
varying float above_ground;

void vertex() {
	// Moves only (a turning radar): the second UVs are the texture's, so there is no weight to read.
	motion(MODEL_MATRIX, CUSTOM0, CUSTOM1, CUSTOM2, CUSTOM3, vec2(1.0, 0.0), TIME, step(1.5, UV.y), VERTEX, NORMAL);
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	above_ground = UV.x;
	disrepair = step(1.5, UV.y);
}

void fragment() {
	// The triangle as it lies: its sides along the texture's u and up against its v.
	vec3 dx = dFdx(world_pos), dy = dFdy(world_pos);
	vec2 du = dFdx(UV2), dv = dFdy(UV2);
	float turn = du.x * dv.y - dv.x * du.y;
	vec3 along = (dx * dv.y - dy * du.y) * sign(turn);
	vec3 down = (dy * du.x - dx * dv.x) * sign(turn);
	vec2 tilt = texture(skin_normal, UV2).xy * 2.0 - 1.0;
	vec3 out_ = normalize(FRONT_FACING ? world_normal : -world_normal);
	along -= out_ * dot(out_, along);
	down -= out_ * dot(out_, down);
	vec3 n = out_ * sqrt(max(1.0 - dot(tilt, tilt), 0.0));
	// A sliver no wider than a pixel has no sides to speak of.
	if (abs(turn) > 1e-12) n += normalize(along) * tilt.x - normalize(down) * tilt.y;
	n = normalize(n);

	// Where the ground bends two faces apart, the dark inside shows, not the land behind.
	vec3 colour = (FRONT_FACING ? 1.0 : 0.05) * COLOR.rgb * texture(skin_colour, UV2).rgb;
	float occlusion = 1.0;
	weather(world_pos, n, above_ground, vec2(disrepair, 0.0), colour, occlusion);
	// Half as dark as a wall's foot: the maps darken it too.
	float foot = foot_shade(out_, above_ground, 0.5);
	ALBEDO = colour * foot;
	AO = occlusion * foot;
	AO_LIGHT_AFFECT = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = mix(skin_roughness, 0.95, disrepair);
	METALLIC = 0.0;
	SPECULAR = 0.4;
}
