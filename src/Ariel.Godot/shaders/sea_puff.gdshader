// A soft lumpy billboard: gun and funnel smoke, splash water and bubbles (Ships/SeaEffects). The instance's scale is the
// puff's radius; INSTANCE_CUSTOM = (seed, age 0..1); COLOR its tint.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

#include "res://shaders/sea_noise.gdshaderinc"

varying vec2 corner;
varying vec2 life;

void vertex() {
	corner = UV * 2.0 - 1.0;
	life = INSTANCE_CUSTOM.rg;
	float size = length(MODEL_MATRIX[0].xyz);
	VERTEX = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz + vec3(corner.x, -corner.y, 0.0) * size;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float lumps = sea_noise(corner * 2.3 + life.x * 40.0) * 0.6 + sea_noise(corner * 5.5 + life.x * 90.0 + life.y * 2.0) * 0.4;
	float d = length(corner) + (lumps - 0.5) * 0.9;
	// Lit from above, its billows shaded: the underside of a cloud is greyer.
	float shade = mix(1.04, 0.66, clamp(corner.y * 0.6 + 0.5, 0.0, 1.0)) * (0.82 + 0.36 * lumps);
	ALBEDO = COLOR.rgb * min(shade, 1.05);
	// It thins and breaks up as it ages.
	float thin = smoothstep(life.y * 0.75 - 0.25, life.y * 0.75 + 0.15, lumps);
	ALPHA = COLOR.a * (1.0 - smoothstep(0.35, 1.0, d)) * (1.0 - smoothstep(0.4, 1.0, life.y)) * thin;
}
