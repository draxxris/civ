// A lantern's flame or a signal lamp (Ships/ShipGlow): a bright core in a soft halo, turned to the camera and drawn a
// little toward it so that the fitting it sits in does not cut it in half.
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

#include "res://shaders/sea_noise.gdshaderinc"

uniform vec3 colour : source_color = vec3(1.0, 0.7, 0.25);
uniform float flicker = 0.0;
uniform float phase = 0.0;

varying vec2 corner;
varying float strength;

void vertex() {
	corner = UV * 2.0 - 1.0;
	float t = TIME + phase * 30.0;
	strength = 1.0 - flicker * (0.55 * sea_noise(vec2(t * 7.0, phase)) + 0.25 * sea_noise(vec2(t * 17.0, 5.0)));
	float size = length(MODEL_MATRIX[0].xyz) * mix(1.0, 0.65 + 0.55 * strength, flicker);
	vec3 centre = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz;
	centre -= normalize(centre) * 0.035;
	VERTEX = centre + vec3(corner * size, 0.0);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float d = length(corner);
	// A flame keeps its colour out to a small white heart; a lamp is white-hot.
	float core = 1.0 - smoothstep(mix(0.18, 0.06, flicker), mix(0.36, 0.22, flicker), d);
	float halo = pow(max(1.0 - d, 0.0), mix(1.6, 1.2, flicker));
	ALBEDO = mix(colour, vec3(1.0, 0.98, 0.85), core);
	ALPHA = clamp(core + halo * 0.95, 0.0, 1.0) * mix(1.0, 0.55 + 0.45 * strength, flicker);
}
