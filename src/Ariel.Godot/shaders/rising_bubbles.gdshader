// Gas bubbles rising through the sea (ImprovementRenderer.Effects): each comes up from the depths, small and blue with the
// water over it, swells and whitens as it nears the surface, then pops and leaves a ring spreading over the water. A
// bubble's place follows from TIME alone. Each is a quad, its four vertices all at the origin; UV is the corner (-1..1),
// UV2 = (phase, direction) and COLOR four random numbers. The instance's transform scales a unit column: 1 deep
// under y = 0 and 1 in radius. INSTANCE_CUSTOM = (fog brightness, seed, 0, 0). Drawn after the water, so the shader tints
// what lies under it.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 deep_colour : source_color = vec3(0.16, 0.42, 0.62);
uniform vec3 surface_colour : source_color = vec3(0.93, 0.98, 1.0);
// Seconds from the depths to the ring's end, before a bubble's own slowness.
uniform float cycle = 3.4;
// Share of the cycle a bubble rises for before it pops.
uniform float rise = 0.78;
// A bubble's radius at the surface as a share of the column's.
uniform float bubble_size = 0.085;

varying float fog;
varying vec2 corner;
varying float risen;
varying float popped;

void vertex() {
	float life = fract(TIME / (cycle * mix(0.8, 1.3, COLOR.r)) + UV2.x + INSTANCE_CUSTOM.g);
	risen = min(life / rise, 1.0);
	popped = max((life - rise) / (1.0 - rise), 0.0);
	float angle = UV2.y * TAU;
	// The column opens out as it rises, and each bubble weaves on its way.
	float out_to = sqrt(COLOR.g) * mix(0.55, 1.0, risen);
	vec2 weave = 0.05 * vec2(sin(risen * 9.0 + COLOR.b * TAU), cos(risen * 7.0 + COLOR.a * TAU)) * (1.0 - popped);
	vec3 place = vec3(cos(angle) * out_to + weave.x, risen - 1.0, sin(angle) * out_to + weave.y);
	float size = length(MODEL_MATRIX[0].xyz) * bubble_size * mix(0.55, 1.3, COLOR.b * COLOR.b);
	vec3 world = (MODEL_MATRIX * vec4(place, 1.0)).xyz;
	corner = UV;
	fog = INSTANCE_CUSTOM.r;
	if (popped > 0.0) {
		world += vec3(UV.x, 0.0, UV.y) * size * 1.9;
		world.y += 0.004;
		VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	} else {
		VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz + vec3(UV, 0.0) * size * mix(0.45, 1.0, risen);
	}
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float d = length(corner);
	float alpha;
	if (popped > 0.0) {
		float r = mix(0.5, 0.95, popped);
		alpha = smoothstep(r - 0.12, r, d) * (1.0 - smoothstep(r, r + 0.05, d)) * 0.8 * (1.0 - popped);
	} else {
		float rim = smoothstep(0.55, 0.85, d) * (1.0 - smoothstep(0.9, 1.0, d));
		float glint = 1.0 - smoothstep(0.1, 0.3, length(corner - vec2(-0.35, 0.38)));
		float body = (1.0 - smoothstep(0.9, 1.0, d)) * 0.35;
		alpha = clamp(rim * 0.9 + glint + body, 0.0, 1.0) * smoothstep(0.0, 0.25, risen);
	}
	ALBEDO = mix(deep_colour, surface_colour, smoothstep(0.2, 0.95, risen)) * fog;
	ALPHA = alpha;
}
