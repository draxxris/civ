// A rail gun's rod and the streak behind it: a hot line with a blue edge, added over what is behind it, fading with
// age (Ships/SeaEffects). Laid out as sea_shell.gdshader is.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

varying vec2 corner;
varying float age;

void vertex() {
	corner = UV * 2.0 - 1.0;
	age = INSTANCE_CUSTOM.g;
	vec3 centre = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz;
	vec3 along = (VIEW_MATRIX * vec4(MODEL_MATRIX[0].xyz, 0.0)).xyz;
	vec2 flat_along = normalize(along.xy + vec2(1e-5, 0.0));
	float len = max(length(along.xy), length(MODEL_MATRIX[1].xyz));
	float width = length(MODEL_MATRIX[1].xyz);
	VERTEX = centre + vec3(flat_along * corner.x * len + vec2(-flat_along.y, flat_along.x) * corner.y * width, 0.0);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float across = 1.0 - smoothstep(0.2, 1.0, abs(corner.y));
	float ends = 1.0 - smoothstep(0.85, 1.0, abs(corner.x));
	float core = 1.0 - smoothstep(0.0, 0.35, abs(corner.y));
	ALBEDO = COLOR.rgb * 1.5 + vec3(0.9) * core;
	ALPHA = across * ends * (1.0 - age * age);
}
