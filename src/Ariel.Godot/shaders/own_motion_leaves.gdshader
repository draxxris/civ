// A model's own glTF material (scene extras "materials": "own") on a part that moves or shines
// (ImprovementRenderer.Motion.cs): as the engine's standard material draws it, moved by motion.gdshaderinc.
shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx, cull_disabled;

#include "res://shaders/motion.gdshaderinc"

uniform vec4 tint : source_color = vec4(1.0);
uniform sampler2D albedo_map : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float roughness = 0.9;
uniform float metallic = 0.0;
uniform float specular = 0.5;
uniform vec3 emission : source_color = vec3(0.0);
uniform float emission_energy = 1.0;
uniform float cut = 0.5;

varying float light_weight;
varying flat float light_code;
varying flat float light_phase;
varying flat float fog;

void vertex() {
	light_phase = motion(MODEL_MATRIX, CUSTOM0, CUSTOM1, CUSTOM2, CUSTOM3, UV2, TIME, 0.0, VERTEX, NORMAL);
	light_code = UV2.y;
	light_weight = UV2.x;
	// The fog an instance is seen through (contoured parts carry it in their colour, and are given 1).
	float state = INSTANCE_CUSTOM.x;
	fog = state > 0.0 ? state - 2.0 * step(1.5, state) : 1.0;
}

void fragment() {
	vec4 tex = texture(albedo_map, UV);
	ALBEDO = tex.rgb * tint.rgb * COLOR.rgb;
	ALPHA = tex.a * tint.a;
	ALPHA_SCISSOR_THRESHOLD = cut;
	NORMAL_MAP = texture(normal_map, UV).rgb;
	ROUGHNESS = roughness;
	METALLIC = metallic;
	SPECULAR = specular;
	EMISSION = emission * emission_energy * fog + light_of(light_code, light_weight, light_phase, TIME, ALBEDO) * fog;
}
