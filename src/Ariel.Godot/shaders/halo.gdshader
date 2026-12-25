// A soft glow round a light, or a sparkle now and then (ImprovementRenderer.Effects.cs). One quad to an instance, whose
// scale is its radius. The instance's colour is the light's, its alpha the pattern (the light's kind, motion.gdshaderinc)
// and in the fraction a phase. INSTANCE_CUSTOM = (fog brightness, seed, 0, 0).
shader_type spatial;
render_mode skip_vertex_transform, unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

#include "res://shaders/motion.gdshaderinc"

uniform bool sparkle = false;

varying vec2 corner;
varying vec3 light;

void vertex() {
	float pattern = floor(COLOR.a);
	float shift = COLOR.a - pattern;
	float seed = INSTANCE_CUSTOM.g;
	float radius = length(MODEL_MATRIX[0].xyz);
	float level = 1.0;
	int kind = int(pattern);
	if (sparkle) {
		// Once in a few seconds, for a moment; the points of one cluster one after another.
		float t = fract(TIME / 2.8 + shift + seed * 0.6) * 2.8;
		level = t < 0.45 ? sin(t / 0.45 * 3.14159) : 0.0;
		radius *= 0.4 + 0.6 * level;
	} else if (kind == 5) {
		level = light_level(kind, -shift, TIME) * 0.4;
	} else if (kind >= 1 && kind <= 4) {
		// In step with the faces it rings, which take their phase from the same place; beacons keep their own.
		level = light_level(kind, kind == 3 ? shift : shift + motion_hash(floor(MODEL_MATRIX[3].xyz * 9.0 + 0.5)), TIME);
		if (kind == 1 || kind == 2) radius *= 0.8 + 0.12 * level;
		level *= kind == 3 ? 0.33 : 0.6;
	}
	corner = UV;
	light = COLOR.rgb * level * INSTANCE_CUSTOM.r;
	// Drawn toward the camera by its radius, so the wall behind the lamp does not cut it in half.
	vec3 centre = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz;
	centre -= normalize(centre) * radius * 0.8;
	VERTEX = centre + vec3(UV, 0.0) * radius;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float d = length(corner);
	float glow;
	if (sparkle) {
		float star = max(1.0 - abs(corner.x) * 9.0, 0.0) * max(1.0 - abs(corner.y), 0.0)
			+ max(1.0 - abs(corner.y) * 9.0, 0.0) * max(1.0 - abs(corner.x), 0.0);
		glow = star * 1.6 + pow(max(1.0 - d * 2.6, 0.0), 2.0) * 2.0;
	} else {
		glow = pow(max(1.0 - d, 0.0), 2.0) * 0.75 + pow(max(1.0 - d * 3.0, 0.0), 2.0) * 0.6;
	}
	ALBEDO = light * glow;
	ALPHA = 1.0;
}
