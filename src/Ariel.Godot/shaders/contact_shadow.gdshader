// A soft contact shadow (ContactShadows): drawn as a box around a prop's foot, it finds what lies behind each pixel from
// the depth buffer and darkens it by how near the middle of the box it lies: most at the foot, fading out across the
// ground and up the prop's own base. Multiplies what is there; an instance colour's red is its strength (fog dims it).
shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, depth_test_disabled, cull_front, shadows_disabled, fog_disabled;

uniform sampler2D depth_texture : hint_depth_texture, filter_nearest;
// How dark the shadow is at its middle.
uniform float darkness = 0.6;

varying mat4 to_box;
varying float strength;

void vertex() {
	to_box = inverse(MODEL_MATRIX);
	strength = COLOR.r;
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
	float across = length(local.xz);
	// The prop's own footprint ends about half of the way out (ContactShadows.Spread): full shadow up to near it, fading
	// out over the rest.
	float shade = (1.0 - smoothstep(0.4, 1.0, across)) * (1.0 - smoothstep(0.3, 1.0, abs(local.y)));
	ALBEDO = vec3(1.0 - darkness * shade * strength);
}
