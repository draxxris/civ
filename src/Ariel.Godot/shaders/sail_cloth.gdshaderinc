// A sail and the ropes and trim made fast to it: the model's own painted material (UnitActor.HideMarkers' stencil mark
// included), filling out while the ship is under way. TEXCOORD_1 is how far each vertex moves when full, as (x, z) in the
// model's units; yards and masts carry (0, 0). At billow 0 it draws as the material it stands for.

stencil_mode write, compare_always, 1;

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 albedo : source_color = vec4(1.0);
uniform float roughness = 0.8;

instance uniform float billow = 0.0; // 0 at rest to 1 full
instance uniform float billow_phase = 0.0;

const float RIPPLE = 0.2;       // of the swell
const float RIPPLE_SPEED = 3.5; // radians a second: a slow wave, about one every two seconds

varying vec3 rest_position;

void vertex() {
	rest_position = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float wave = sin(TIME * RIPPLE_SPEED - VERTEX.y * 16.0 - VERTEX.x * 9.0 + billow_phase);
	VERTEX.xz += UV2 * billow * (1.0 + RIPPLE * wave);
}

vec3 facet(vec3 position) {
	vec3 normal = normalize(cross(dFdx(position), dFdy(position)));
	return dot(normal, position) > 0.0 ? -normal : normal;
}

void fragment() {
	vec4 paint = texture(albedo_texture, UV) * albedo;
	ALBEDO = paint.rgb * COLOR.rgb;
	ROUGHNESS = roughness;
	METALLIC = 0.0;
	// Turn the built normal by as much as the billow has turned the surface.
	if (billow > 0.0) {
		NORMAL = normalize(NORMAL + facet(VERTEX) - facet(rest_position));
	}
}
