// A shell in flight, drawn as a short glowing streak along its path (Ships/SeaEffects). The instance's X column is the
// direction of travel times the streak's length; its Y column's length is the streak's half width.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

varying vec2 corner;

void vertex() {
	corner = UV * 2.0 - 1.0;
	vec3 centre = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz;
	vec3 along = (VIEW_MATRIX * vec4(MODEL_MATRIX[0].xyz, 0.0)).xyz;
	vec2 flat_along = normalize(along.xy + vec2(1e-5, 0.0));
	float len = max(length(along.xy), length(MODEL_MATRIX[1].xyz));
	float width = length(MODEL_MATRIX[1].xyz);
	VERTEX = centre + vec3(flat_along * corner.x * len + vec2(-flat_along.y, flat_along.x) * corner.y * width, 0.0);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float head = smoothstep(-1.0, 0.8, corner.x);
	ALBEDO = mix(COLOR.rgb, vec3(0.1, 0.09, 0.08), smoothstep(0.55, 0.85, corner.x));
	ALPHA = (1.0 - smoothstep(0.5, 1.0, abs(corner.y))) * head;
}
