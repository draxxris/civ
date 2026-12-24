shader_type spatial;
render_mode cull_back, depth_draw_opaque;
stencil_mode write, compare_always, 1; // keep selection/destination markers behind the unit (UnitActor.HideMarkers)

// Animates tank/half-track treads on any track* mesh by computing arc length along a 2D stadium loop in node-local
// (z, y) space and scrolling high-contrast grouser cleats by the distance travelled. Preserves the model's atlas
// texture, vertex shading, and owner tint colour.
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform bool has_albedo_tex = false;
uniform bool use_vertex_color = true;
uniform float base_roughness : hint_range(0.0, 1.0) = 0.8;
uniform float base_metallic : hint_range(0.0, 1.0) = 0.0;

uniform vec2 track_center = vec2(0.0); // (cz, cy) in node-local space
uniform float track_flat = 0.0;        // half-length of straight run in local Z
uniform float track_radius = 0.1;      // half-height in local Y
uniform float track_pitch = 0.1;       // cleat spacing in local metres (exact divisor of loop perimeter)
uniform float travel = 0.0;            // signed forward distance in local metres

varying vec3 local_pos;
varying vec3 local_nrm;

void vertex() {
	local_pos = VERTEX;
	local_nrm = NORMAL;
}

// Arc-length coordinate along the closed stadium loop in local (z, y), increasing in the forward-travel direction:
// top run (+Z) -> front arc (-Y) -> bottom run (-Z) -> rear arc (+Y).
float loop_arc(vec2 zy) {
	vec2 d = zy - track_center;
	float r = max(track_radius, 1e-4);
	float f = max(track_flat, 0.0);
	if (d.x > f) {
		float a = atan(d.y, d.x - f);
		return f + r * (1.5707963 - a);
	}
	if (d.x < -f) {
		float a = atan(-d.y, -(d.x + f));
		return 3.0 * f + 3.14159265 * r + r * (1.5707963 - a);
	}
	return d.y >= 0.0 ? d.x : 2.0 * f + 3.14159265 * r - d.x;
}

void fragment() {
	vec3 base = albedo_color.rgb;
	if (has_albedo_tex) {
		base *= texture(albedo_tex, UV).rgb;
	}
	if (use_vertex_color) {
		base *= COLOR.rgb;
	}

	float s = loop_arc(vec2(local_pos.z, local_pos.y));
	float phase = fract((s - travel) / max(track_pitch, 1e-4));

	// Alternating dark link gap and bright metallic-edged grouser bar so motion reads clearly at gameplay zoom.
	float gap = smoothstep(0.0, 0.08, phase) * (1.0 - smoothstep(0.24, 0.34, phase));
	float cleat = smoothstep(0.38, 0.48, phase) * (1.0 - smoothstep(0.78, 0.90, phase));

	// Outer tread faces show full grousers; side faces show slightly softer link teeth so the side profile also reads.
	float side_weight = mix(1.0, 0.80, smoothstep(0.55, 0.85, abs(local_nrm.x)));
	vec3 dark_gap = base * 0.16;
	vec3 bright_cleat = clamp(base * 1.65 + vec3(0.11, 0.105, 0.095), vec3(0.0), vec3(1.0));

	vec3 col = mix(base, dark_gap, gap * 0.90 * side_weight);
	col = mix(col, bright_cleat, cleat * 0.85 * side_weight);

	ALBEDO = col;
	ROUGHNESS = clamp(base_roughness - cleat * 0.34 * side_weight + gap * 0.14, 0.22, 1.0);
	METALLIC = clamp(base_metallic + cleat * 0.42 * side_weight, 0.0, 1.0);
}
