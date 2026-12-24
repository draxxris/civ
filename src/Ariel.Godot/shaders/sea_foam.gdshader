// White water lying on the sea: a ragged patch, or a spreading ring when INSTANCE_CUSTOM.b is 1 (Ships/SeaEffects). The
// quad stands upright in its mesh and is laid flat here.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

#include "res://shaders/sea_noise.gdshaderinc"

varying vec2 corner;
varying vec3 life;

void vertex() {
	corner = UV * 2.0 - 1.0;
	life = INSTANCE_CUSTOM.rgb;
	float size = length(MODEL_MATRIX[0].xyz);
	vec3 world = MODEL_MATRIX[3].xyz + vec3(corner.x, 0.0, corner.y) * size;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	NORMAL = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
}

void fragment() {
	float lumps = sea_noise(corner * 3.5 + life.x * 40.0) * 0.65 + sea_noise(corner * 9.0 + life.x * 70.0) * 0.35;
	float d = length(corner) + (lumps - 0.5) * 0.5;
	float shape = life.z > 0.5
		? smoothstep(0.5, 0.7, d) * (1.0 - smoothstep(0.75, 0.95, d))
		: (1.0 - smoothstep(0.45, 0.9, d)) * smoothstep(0.22, 0.6, lumps + 0.15 * (1.0 - d));
	ALBEDO = COLOR.rgb;
	ALPHA = COLOR.a * shape * (1.0 - smoothstep(0.35, 1.0, life.y));
}
