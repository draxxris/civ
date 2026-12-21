// A soft contact shadow (ContactShadows): drawn as a box around a prop's foot, it finds what lies behind each pixel from
// the depth buffer and darkens it by how near the middle of the box it lies: most at the foot, fading out across the
// ground and up the prop's own base. Multiplies what is there; an instance colour's red is its strength (fog dims it).
// A prop's shadow is round. A footprint's (the material's footprint set) is the building's rectangle, as the box turned
// and scaled to it with the instance colour's blue / 10 world units to spare on every side: full under the footprint,
// fading out over that margin. The shape is the material's, not the colour's: a mesh drawn without colours reads white.
shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, depth_test_disabled, cull_front, shadows_disabled, fog_disabled;

uniform sampler2D depth_texture : hint_depth_texture, filter_nearest;
// How dark the shadow is at its middle.
uniform float darkness = 0.6;
// Draw each box as a building's footprint (ContactShadows.Footprints) instead of a round prop shadow.
uniform bool footprint = false;

varying mat4 to_box;
varying float strength;
varying float margin;
varying vec2 half_size;

void vertex() {
	to_box = inverse(MODEL_MATRIX);
	strength = COLOR.r;
	margin = COLOR.b * 0.1;
	half_size = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[2].xyz));
}

void fragment() {
	float depth = texture(depth_texture, SCREEN_UV).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec3 ndc = vec3(SCREEN_UV, depth) * 2.0 - 1.0;
#else
	vec3 ndc = vec3(SCREEN_UV * 2.0 - 1.0, depth);
#endif
	vec4 view = INV_PROJECTION_MATRIX * vec4(ndc, 1.0);
	vec3 world = (INV_VIEW_MATRIX * vec4(view.xyz / view.w, 1.0)).xyz;
	vec3 local = (to_box * vec4(world, 1.0)).xyz;
	float vertical = 1.0 - smoothstep(0.3, 1.0, abs(local.y));
	float shade;
	if (footprint) {
		// Distance outside the footprint in world units, the box being the footprint grown by the margin.
		vec2 outside = max(abs(local.xz) * half_size - (half_size - margin), vec2(0.0));
		shade = 1.0 - smoothstep(0.0, margin, length(outside));
		if (abs(local.x) > 1.0 || abs(local.z) > 1.0) shade = 0.0;
	} else {
		// The prop's own footprint ends about half of the way out (ContactShadows.Spread): full shadow up to near it,
		// fading out over the rest.
		shade = 1.0 - smoothstep(0.4, 1.0, length(local.xz));
	}
	shade *= vertical;
	ALBEDO = vec3(1.0 - darkness * shade * strength);
}
