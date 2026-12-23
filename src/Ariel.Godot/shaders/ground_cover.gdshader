// Textured ground covers of improvements and resources (fields, vineyard rows, a salt crust; ImprovementRenderer.Covers.cs): a patch
// modelled flat in the model's GLB, draped on the height field, painted with one texture of src/Ariel.Godot/Improvements
// placed by the patch's own UVs. Vertex colour rgb is the fog shade; alpha feathers the edge into the terrain, and
// so does the texture's own alpha, for a cover whose picture has an outline (the salt resource's crust). Lit
// like the terrain, and pulled a little toward the camera like the earth patches (ground_decal), which draw over it.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert, specular_disabled;

uniform sampler2D cover_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float depth_pull = 0.0022;

varying vec2 ground_pos;

#include "res://shaders/hash.gdshaderinc"

float hash(vec2 p) {
	return lattice_hash(ivec2(p), 53u);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

void vertex() {
	ground_pos = VERTEX.xz;
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	view.xyz *= 1.0 - depth_pull;
	POSITION = PROJECTION_MATRIX * view;
}

void fragment() {
	vec4 tex = texture(cover_texture, UV);
	float n = 0.65 * value_noise(ground_pos * 7.0) + 0.35 * value_noise(ground_pos * 19.0);
	float edge = COLOR.a;
	// The rim frays with the noise rather than tracing the patch's outline.
	float alpha = smoothstep(0.0, 0.6, edge + 0.45 * (n - 0.5));
	ALBEDO = tex.rgb * COLOR.rgb * mix(0.9, 1.06, n);
	ALPHA = clamp(alpha, 0.0, 1.0) * tex.a;
	ROUGHNESS = 0.95;
}
