// The 3D parts of routes (MapRenderer.RouteParts.cs): maglev and jumplane decks and their supports, viaducts under raised
// ground routes, bridges, and the portal masts and contact wire over electric railroads. Opaque and lit. COLOR = sRGB albedo. UV = (along, across): along is the path's arc
// length in pattern units (RoutePlan.PatternUnit), across the position on the deck profile in world units.
// UV2.x = surface: 0 plain, 1 concrete with expansion joints, 2 glowing strip, 3 jumplane deck with light bars, 4 metal,
// 5 masonry in courses, 6 timber planks, 7 a maglev beam's precast side (UV.y is then the depth below the deck top),
// 8 a maglev's steel running surface, 9 cast concrete standing upright: columns, footings and abutments (UV is then the
// distance round the part and the height over the ground at its foot).
// UV2.y = margin at a junction (large elsewhere): how much nearer the point is to this deck's centre line than to any other
// deck's, less RouteJunction.Yield. A deck is cut where it is negative, so overlapping decks join as one.
// COLOR.a = disrepair: 1 sound, 0.5 standing in disrepair, 0 fallen to the ground. A part in disrepair is stained and
// streaked with rust, its paint stripe flaked and its lights dead but for a few that still glow unsteadily; a fallen part has no
// light at all.
// Fog tones the parts per pixel, as it does the terrain under them.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

#include "res://shaders/terrain_common.gdshaderinc"

const vec3 GLOW = vec3(0.35, 0.78, 1.0);
// The line's colour: a thin stripe down each side of the maglev beam.
const vec3 LINE_STRIPE = vec3(0.12, 0.34, 0.66);
// Precast lengths of the maglev beam, in pattern units: a joint between each.
const float BEAM_PANEL = 0.4;
// Disrepair: the rust that runs down steel and out of concrete, and the dirt that settles on everything.
const vec3 RUST = vec3(0.42, 0.24, 0.14);
const vec3 GRIME = vec3(0.24, 0.23, 0.19);

varying vec3 world_pos;
varying vec2 pattern;
varying float surface;
varying float rival;
varying float decay;

void vertex() {
	decay = 1.0 - COLOR.a;
	world_pos = VERTEX;
	pattern = UV;
	surface = UV2.x;
	rival = UV2.y;
}

float stripe(float d, float half_width, float px) {
	return 1.0 - smoothstep(half_width - px, half_width + px, d);
}

void fragment() {
	if (rival < 0.0) discard;
	bool linear = !OUTPUT_IS_SRGB;
	vec3 albedo = decode_colour(COLOR.rgb, linear);
	int kind = int(round(surface));
	float fogged, hidden;
	sight_blend(world_pos.xz, fogged, hidden);
	float along_px = fwidth(pattern.x);
	float grain = periodic_noise(world_pos.xz, 47.0) - 0.5;
	float rough = 0.8;
	float metal = 0.0;
	float specular = 0.35;
	vec3 glow = vec3(0.0);
	// Disrepair. Blotches of dirt and rust at two sizes, so they show from far off as well as close to; a light stays
	// on in a few short stretches only, and those glow unsteadily.
	float worn = step(0.25, decay);
	float dirt = 0.0, rust = 0.0, lit = 1.0;
	if (worn > 0.0) {
		float blotch = periodic_noise(world_pos.xz, 9.0) * 0.6 + periodic_noise(world_pos.xz, 31.0) * 0.4;
		dirt = smoothstep(0.3, 0.7, blotch);
		rust = smoothstep(0.45, 0.75, periodic_noise(world_pos.xz + vec2(0.37, 0.11), 23.0) * 0.7 + grain * 0.6 + 0.15);
		float stretch = lattice_hash(ivec2(int(floor(pattern.x / 0.2)), 0), 57u);
		lit = (1.0 - step(0.75, decay)) * step(0.88, stretch) * (0.65 + 0.35 * sin(TIME * 1.3 + stretch * 40.0));
	}
	if (kind == 1) {
		// Cast concrete: faint mottling and a dark joint every pattern unit.
		float joint = stripe(abs(fract(pattern.x / 0.4 + 0.5) - 0.5), 0.02, along_px * 2.5);
		albedo *= (0.93 + grain * 0.12) * (1.0 - joint * 0.35 * (1.0 - smoothstep(0.05, 0.2, along_px)));
		albedo = mix(albedo, albedo * 0.5 + decode_colour(GRIME, linear) * 0.35, dirt * 0.8);
		albedo = mix(albedo, decode_colour(RUST, linear), rust * 0.35);
		rough = 0.9;
		specular = 0.15;
	} else if (kind == 2) {
		float pulse = 0.85 + 0.15 * sin(TIME * 2.0 + pattern.x * 6.0);
		glow = decode_colour(GLOW, linear) * 1.1 * pulse * lit;
		// An unlit strip is dull, dirty glass.
		albedo = mix(decode_colour(vec3(0.2, 0.24, 0.27), linear) * (0.8 + grain * 0.3), decode_colour(GLOW, linear) * 0.3, lit);
		rough = mix(0.7, 0.3, lit);
	} else if (kind == 3) {
		// Double chevron bars down the middle of the deck, lit from inside.
		float v = abs(pattern.y);
		float bar = stripe(abs(fract((pattern.x + v * 0.9) / 0.1 + 0.5) - 0.5), 0.13, along_px * 10.0);
		bar *= stripe(v, 0.028, 0.004) * (1.0 - smoothstep(0.03, 0.08, along_px));
		// Plain deck where decks join, rather than chevrons of several decks cut against each other.
		bar *= smoothstep(0.01, 0.05, rival);
		vec3 plate = albedo * (0.95 + grain * 0.1);
		plate = mix(plate, plate * 0.45 + decode_colour(GRIME, linear) * 0.3, dirt * 0.85);
		plate = mix(plate, decode_colour(RUST, linear), rust * 0.4);
		// A dead bar is a dark slot in the deck.
		albedo = mix(plate, mix(plate * 0.45, decode_colour(GLOW, linear), lit), bar);
		glow = decode_colour(GLOW, linear) * bar * lit;
		rough = 0.75;
		metal = 0.1;
		specular = 0.2;
	} else if (kind == 4) {
		albedo *= 0.95 + grain * 0.1;
		albedo = mix(albedo, decode_colour(RUST, linear) * (0.8 + grain * 0.4), max(rust, dirt * 0.5) * 0.8);
		rough = mix(0.6, 0.9, worn);
		metal = mix(0.3, 0.05, worn);
		specular = 0.25;
	} else if (kind == 5) {
		// Ashlar courses: rows by height, blocks by distance along, each row offset by half a block.
		float course = world_pos.y / 0.016;
		float row = floor(course);
		float block = pattern.x / 0.034 + row * 0.5;
		float y_px = fwidth(course), x_px = fwidth(block);
		float joints = max(stripe(0.5 - abs(fract(course) - 0.5), 0.07, y_px), stripe(0.5 - abs(fract(block) - 0.5), 0.05, x_px));
		joints *= 1.0 - smoothstep(0.3, 0.6, max(y_px, x_px));
		float tint = lattice_hash(ivec2(int(floor(block)), int(row)), 31u) - 0.5;
		albedo *= (0.92 + tint * 0.16 + grain * 0.08) * (1.0 - joints * 0.35);
		rough = 0.92;
		specular = 0.12;
	} else if (kind == 7) {
		// A precast beam side: pale concrete panels with dark joints, a thin stripe in the line's colour under the top
		// edge, rain streaks run down from the top, and grime gathers toward the soffit.
		float depth = -pattern.y;
		float panel = pattern.x / BEAM_PANEL;
		float detail = 1.0 - smoothstep(0.05, 0.2, along_px);
		float joint = stripe(abs(fract(panel + 0.5) - 0.5), 0.012, fwidth(panel) * 1.5) * detail;
		float tint = lattice_hash(ivec2(int(floor(panel)), 0), 41u) - 0.5;
		float d_px = max(fwidth(depth), 1e-5);
		float stripe_band = stripe(abs(depth - 0.013), 0.0028, d_px);
		float streak = smoothstep(0.55, 0.9, periodic_noise(vec2(world_pos.x + world_pos.z, depth * 0.05) * 1.0, 260.0));
		streak *= 1.0 - smoothstep(0.0, 0.045, depth - 0.016);
		albedo *= (0.95 + tint * 0.08 + grain * 0.08) * (1.0 - joint * 0.4) * (1.0 - streak * 0.18 * detail);
		albedo *= mix(1.0, 0.82, smoothstep(0.03, 0.05, depth));
		// In disrepair the streaks run long and dark, rust bleeds out of the joints, and most of the stripe has flaked off.
		float runs = smoothstep(0.35, 0.8, periodic_noise(vec2(world_pos.x + world_pos.z, 0.0), 140.0)) * smoothstep(0.0, 0.02, depth);
		albedo = mix(albedo, albedo * 0.5 + decode_colour(GRIME, linear) * 0.3, worn * max(dirt * 0.7, runs * 0.6));
		albedo = mix(albedo, decode_colour(RUST, linear), worn * max(rust * 0.4, joint * 0.7));
		stripe_band *= 1.0 - worn * smoothstep(0.3, 0.5, periodic_noise(world_pos.xz, 61.0));
		albedo = mix(albedo, decode_colour(LINE_STRIPE, linear), stripe_band);
		rough = mix(0.88, 0.5, stripe_band);
		specular = 0.18;
	} else if (kind == 8) {
		// The running surface: dark steel stator plates with a joint at every panel, and two bright guide rails.
		float v = abs(pattern.y);
		float px = max(fwidth(pattern.y), 1e-5);
		float rails = stripe(abs(v - 0.026), 0.0035, px);
		float plate = stripe(abs(fract(pattern.x / (BEAM_PANEL * 0.25) + 0.5) - 0.5), 0.03, along_px * 6.0)
			* (1.0 - smoothstep(0.03, 0.1, along_px));
		albedo *= (0.9 + grain * 0.12) * (1.0 - plate * 0.3);
		albedo = mix(albedo, vec3(0.72, 0.74, 0.76), rails * (1.0 - worn * 0.7));
		albedo = mix(albedo, decode_colour(RUST, linear) * (0.75 + grain * 0.5), max(rust, dirt * 0.8) * 0.75);
		rough = mix(mix(0.55, 0.25, rails), 0.9, worn);
		metal = mix(mix(0.4, 0.8, rails), 0.1, worn);
		specular = 0.3;
	} else if (kind == 9) {
		// Cast in lifts: a seam at every lift, cloudy from pour to pour, pitted, streaked by rain from the top and
		// damp and dark at the foot.
		float height = pattern.y;
		vec2 face = vec2(pattern.x, world_pos.y);
		float cloud = periodic_noise(face, 45.0) * 0.6 + periodic_noise(face, 130.0) * 0.4;
		float lift = world_pos.y / 0.06;
		float lift_px = fwidth(lift);
		float seam = stripe(abs(fract(lift) - 0.5), 0.035, lift_px) * (1.0 - smoothstep(0.25, 0.6, lift_px));
		float pour = lattice_hash(ivec2(int(floor(lift + 0.5)), 0), 43u) - 0.5;
		float pits = smoothstep(0.78, 0.9, periodic_noise(face, 520.0)) * (1.0 - smoothstep(0.002, 0.006, fwidth(face.x)));
		float streak = smoothstep(0.5, 0.85, periodic_noise(vec2(face.x, 0.0), 330.0)) * smoothstep(0.2, 0.7, periodic_noise(face, 28.0));
		albedo *= (0.84 + cloud * 0.3 + pour * 0.07) * (1.0 - seam * 0.3) * (1.0 - pits * 0.3) * (1.0 - streak * 0.16);
		albedo *= mix(0.72, 1.0, smoothstep(-0.005, 0.03 + cloud * 0.03, height));
		albedo = mix(albedo, albedo * 0.5 + decode_colour(GRIME, linear) * 0.35, dirt * 0.7);
		albedo = mix(albedo, decode_colour(RUST, linear), rust * 0.3 * streak);
		rough = 0.92;
		specular = 0.12;
	} else if (kind == 6) {
		// Planks across the deck, with dark gaps and a fine grain along them.
		float plank = pattern.x / 0.018;
		float gap = stripe(0.5 - abs(fract(plank) - 0.5), 0.08, fwidth(plank)) * (1.0 - smoothstep(0.3, 0.6, fwidth(plank)));
		float tint = lattice_hash(ivec2(int(floor(plank)), 0), 32u) - 0.5;
		float fibre = periodic_noise(world_pos.xz, 160.0) - 0.5;
		albedo *= (0.92 + tint * 0.18 + fibre * 0.12) * (1.0 - gap * 0.5);
		rough = 0.9;
		specular = 0.1;
	}
	ALBEDO = mix(albedo, fog_tone(albedo), fogged);
	EMISSION = glow * (1.0 - fogged * 0.8);
	ROUGHNESS = rough;
	METALLIC = metal;
	SPECULAR = specular;
}
