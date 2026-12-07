// The fields of a farm (ImprovementRenderer.Fields.cs): each field is a rectangle draped on the height field and
// painted with one crop cut from a texture of src/Ariel.Godot/Improvements (UV). UV2 is the place in the field, -1 to 1
// along and across it; vertex colour r is the fog shade, g and b half the field's length and width in world units
// (times two). The mesh reaches a little past the field (UV2 beyond -1 and 1): there the ground is worn to a soft tint of earth that fades into the terrain. Lit like the
// terrain, and pulled a little toward the camera like the other ground covers (ground_cover.gdshader).
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert, specular_disabled;

uniform sampler2D cover_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float depth_pull = 0.0022;
// How far the worn earth reaches past a field's side at most, in world units (the mesh's skirt).
uniform float skirt = 0.03;
// The worn earth's tint (ImprovementRenderer.Decals.cs).
const vec3 EARTH = vec3(0.3, 0.18, 0.08);

varying vec2 ground_pos;
varying vec2 place;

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
	place = UV2;
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	view.xyz *= 1.0 - depth_pull;
	POSITION = PROJECTION_MATRIX * view;
}

void fragment() {
	vec4 tex = texture(cover_texture, UV);
	float n = 0.6 * value_noise(ground_pos * 23.0) + 0.4 * value_noise(ground_pos * 61.0);
	float shade = 0.65 * value_noise(ground_pos * 7.0) + 0.35 * value_noise(ground_pos * 19.0);
	vec2 half_size = COLOR.gb * 0.5;
	// Distance in from the nearest side of the field; negative on the skirt round it.
	vec2 inside = half_size * (1.0 - abs(place));
	float edge = min(inside.x, inside.y);
	// The crop stops at the field's side along a slightly ragged line.
	// Along each side run stretches where the earth is worn far out and stretches where the grass has grown back to
	// the crop, and into it a little: a broad wander, frayed by a finer one.
	float wander = smoothstep(0.25, 0.75, value_noise(ground_pos * 14.0));
	float jag = value_noise(ground_pos * 58.0);
	float crop = smoothstep(-0.002, 0.004, edge - 0.004 * n - 0.012 * (1.0 - wander) * jag);
	// Round it the ground is worn to earth, as under the improvements' buildings (ground_decal.gdshader): bare
	// soil, reaching further out along some stretches than others before the terrain takes over.
	// The earth is solid only against the field and thins steadily with the distance from it, to nothing at its reach.
	float reach = skirt * (0.04 + 0.96 * wander * (0.55 + 0.45 * jag));
	// Squared, so the outer half is only a faint stain on the terrain.
	float worn = 1.0 - smoothstep(0.0, reach, -edge);
	worn *= worn;
	float earth_alpha = worn * mix(0.8, 1.0, shade) * 0.95;
	vec3 earth = EARTH * mix(0.85, 1.1, n);
	ALBEDO = mix(earth, tex.rgb, crop) * COLOR.r * mix(0.9, 1.06, shade);
	ALPHA = clamp(mix(earth_alpha, 1.0, crop), 0.0, 1.0);
	ROUGHNESS = 0.95;
}
