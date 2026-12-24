// A muzzle flash: a hot core with ragged spikes, added over what is behind it (Ships/SeaEffects).
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

varying vec2 corner;
varying vec2 life;

void vertex() {
	corner = UV * 2.0 - 1.0;
	life = INSTANCE_CUSTOM.rg;
	float size = length(MODEL_MATRIX[0].xyz);
	VERTEX = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz + vec3(corner.x, -corner.y, 0.0) * size * 1.3;
	// Drawn a little towards the eye, so the hull does not cut the flash in half.
	VERTEX *= 1.0 - 0.12 / max(length(VERTEX), 0.2);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float d = length(corner);
	float angle = atan(corner.y, corner.x) + life.x * TAU;
	float spikes = 0.62 + 0.38 * sin(angle * 5.0) * sin(angle * 3.0 + life.x * 17.0);
	float glow = 1.0 - smoothstep(0.0, spikes, d);
	float core = 1.0 - smoothstep(0.1, 0.42, d);
	ALBEDO = COLOR.rgb * glow * 1.6 + vec3(1.0, 0.95, 0.75) * core * 1.4;
	ALPHA = (1.0 - life.y * life.y);
}
