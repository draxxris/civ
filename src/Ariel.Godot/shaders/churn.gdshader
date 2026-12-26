// Churned foam, as under a mill wheel (ImprovementRenderer.Effects.cs). A flat square from -1 to 1 whose scale is its
// reach. INSTANCE_CUSTOM = (fog brightness, seed, 0, 0). All from TIME. Drawn after the water.
shader_type spatial;
render_mode blend_mix, unshaded, cull_back, depth_draw_never, shadows_disabled;

varying vec2 at;
varying float fog;
varying float seed;

void vertex() {
	at = VERTEX.xz;
	fog = INSTANCE_CUSTOM.r;
	seed = INSTANCE_CUSTOM.g;
	VERTEX.y += 0.008 / max(length(MODEL_MATRIX[1].xyz), 0.001);
}

void fragment() {
	float d = length(at);
	float a = atan(at.y, at.x);
	float froth = sin(a * 7.0 + d * 19.0 - TIME * 7.0 + seed * 9.0) * sin(a * 4.0 - d * 27.0 + TIME * 5.0) * 0.5 + 0.5;
	float alpha = smoothstep(0.3, 0.75, froth + (1.0 - d) * 0.45) * (1.0 - smoothstep(0.6, 1.0, d));
	ALPHA = clamp(alpha, 0.0, 0.92);
	ALBEDO = vec3(0.93, 0.98, 1.0) * fog;
}
