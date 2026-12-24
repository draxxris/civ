// An arrow in flight: a dark shaft with a pale fletching at its tail and a bright head (Ships/SeaEffects). Laid out as
// sea_shell.gdshader is.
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
	float x = corner.x, y = abs(corner.y);
	float fletch = step(x, -0.68);
	float head = step(0.76, x);
	// A dark shaft that reads against bright water, flaring into the head and the fletching.
	float half_width = mix(0.62, 1.0, max(fletch, head * (1.0 - smoothstep(0.76, 1.0, x))));
	ALBEDO = mix(mix(COLOR.rgb, vec3(0.62, 0.56, 0.46), fletch), vec3(0.16, 0.17, 0.19), head);
	ALPHA = 1.0 - step(half_width, y);
}
