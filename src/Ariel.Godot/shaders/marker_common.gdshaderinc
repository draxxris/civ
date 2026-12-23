// Shared by the markers on the ground (selection.gdshader, destination.gdshader). They are drawn without a depth
// test, so what stands on the tile does not hide them: they show in full on open ground and fainter through whatever
// is in front of them, except a unit, which hides them (the stencil test in each shader).

uniform sampler2D depth_texture : hint_depth_texture, filter_nearest;

const float THROUGH = 0.45; // how much of a marker shows through what stands in front of it
const float CLEAR = 0.03, COVERED = 0.09; // how far behind the drawn surface, in world units, it still counts as open, and as covered

// The share of the marker's opacity to draw at a fragment, from its view-space position.
float marker_seen(vec2 screen_uv, vec3 vertex, mat4 inv_projection) {
	vec3 ndc = vec3(screen_uv * 2.0 - 1.0, texture(depth_texture, screen_uv).r);
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	ndc.z = ndc.z * 2.0 - 1.0;
#endif
	vec4 drawn = inv_projection * vec4(ndc, 1.0);
	float behind = length(vertex) - length(drawn.xyz / drawn.w);
	return mix(1.0, THROUGH, smoothstep(CLEAR, COVERED, behind));
}
