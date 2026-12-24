// Lit terrain chunks. Albedo/height textures blend across the height field's corner triangle, then the containing hex
// adds the work-tile overlay, owner borders and the hover outline. Where land meets open water without a cliff, each
// land's own shore runs along the waterline (shore.gdshaderinc). Rivers are separate draped surfaces (river.gdshader)
// over the channels the height field carves. Unexplored tiles become drifting clouds.
shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

#include "res://shaders/terrain_common.gdshaderinc"
#include "res://shaders/shore.gdshaderinc"
#include "res://shaders/litter.gdshaderinc"

// 0 = normal; 1 = sharpened blend weights as RGB; 2 = hidden weight; 3 = blended colour without lines or clouds;
// 4 = white ground (lighting and relief only); 5 = height bands with contour lines every 0.05; 6 = slope (1 - normal.y); 7 = the mesh lattice
// (triangle edges of the default 9-step lattice) over a white ground; 8 = cavity (blue valleys, red ridges, full colour at ±4).
uniform int debug_mode = 0;
uniform float lattice_steps = 9.0;
// Snow caps: altitude of the snow line and half width of its transition. Only mountain summits rise above the line;
// lowland snow comes from tile terrain instead. Snow sticks to faces flatter than snow_shed (normal.y, after rock
// relief) and slides off steeper ones, so the cap breaks up into cliffs and gullies as it fades out.
uniform float snow_line = 0.836;
uniform float snow_fade = 0.194;
uniform float snow_shed = 0.62;

// Mountain relief shading from the lattice cavity (UV2.x): gullies darken and ridges catch light, like ambient occlusion.
// It applies only above the hills, so river channels and lowland folds keep their colour.
uniform float cavity_shade = 0.3;
// Grass does not grow in a wood's shade: under the tree crowns the ground is fallen leaves (litter.gdshaderinc), by
// litter_strength where the crowns close the sky completely.
uniform float litter_strength = 0.9;
uniform float ridge_light = 0.12;
// Snow reaches further down gullies (positive cavity) than over open faces, as height added to the snow test.
uniform float gully_snow = 0.158;
// Mountain rock relief: the rock texture height bumps the normal (world units of relief per unit texture height).
uniform float rock_bump = 0.03;
// Mountains get a harder light than the lowlands: faces turned from the sun darken toward a cool shadow, faces toward it
// brighten a little. sun_direction points toward the scene's directional light.
// Toward the sun; set by the renderer from Sun (ChunkSunlight.cs).
uniform vec3 sun_direction = vec3(-0.612, 0.5, -0.612);
uniform float mountain_shadow = 0.36;
uniform float mountain_light = 0.12;

// Lava in volcano craters: a crust of dark cinders torn by glowing cracks, brightest at the middle of the floor.
uniform vec3 lava_colour : source_color = vec3(1.0, 0.36, 0.06);
uniform float lava_glow = 1.1;

// Cliff faces: the drawn wall of a cliff edge (vertical, inside the cliff share) is painted as stone the colour of the
// rock columns standing in front of it, so what shows between them reads as more of the same rock, not as bare ground.
// cliff_face_tint multiplies the ground's own rock colour towards the rock models' darker, cooler stone; the face gets
// blocky jointing and cracks in face space (along the wall and up it) rather than the ground's top-down texture, which a
// vertical quad would smear into streaks.
uniform vec3 cliff_face_tint = vec3(0.52, 0.58, 0.68);
uniform float cliff_face_joints = 0.55;

varying vec3 world_pos;
varying vec3 ground_normal;
// TerrainField.CliffFaceAt from the mesh UV: the sharp share of a cliff edge at the vertex.
varying float cliff_share;
varying float cavity;
// TerrainField.MouthShoreAt: how far the point lies from a river mouth's seam, and that distance as the beach thinning up
// into the mouth measures it (shore_up_by_mouth).
varying float mouth_gap;
varying float mouth_up;
// ChunkSunlight: the sunlight the terrain between here and the sun lets through, 1 in full sun.
varying float sunlight;
// TerrainField.CraterOf: 1 at the middle of a crater floor, 0 from its rim outwards.
varying float crater;

// Snow cover in [0, 1]: altitude, wrap-safe drift noise and the gully bonus set how much snow can lie here; the face's
// steepness then decides how much of it stays. Inside the transition both terms blend smoothly, so the cap thins out over
// the rock instead of ending in a line.
float snow_cover(vec2 p, float height, float flatness, float hollow) {
	const float drift_height = 0.264;
	// Noise lies in [-0.5, 0.5], so lowlands cannot reach the snow line even at its lowest point.
	height += gully_snow * hollow;
	if (height <= snow_line - snow_fade - 0.5 * drift_height) return 0.0;
	float drift = periodic_fbm(p, 1.1) - 0.5;
	float patch = periodic_fbm(p, 5.0) - 0.5;
	float altitude = (height + drift * drift_height - snow_line) / snow_fade;
	float hold = smoothstep(snow_shed - 0.3, snow_shed + 0.12, flatness + patch * 0.25);
	// High up, snow clings even to steep faces; near the line only cliffs and hollows keep it.
	float cover = clamp(0.5 + 0.5 * altitude, 0.0, 1.0);
	return smoothstep(0.0, 1.0, cover * mix(hold, 1.0, cover * cover * 0.6) + patch * 0.15 * cover);
}

// Height of the rock texture at p, the relief that bumps mountain normals. It is the same hex-tiled sample as the rock
// colour, so light and paint line up. dp = screen derivatives of p, taken outside any branch.
float rock_relief(vec2 p, vec4 dp) {
	return hex_tiled(cliff_layer, p, dp).a;
}

// Bump the normal of the height field by rock relief of the given depth (world units): recover the field's slope from
// the normal, add the relief's slope from finite differences over world xz, and renormalise.
vec3 bump_normal(vec3 n, vec2 p, vec4 dp, float depth) {
	const float e = 0.012;
	float h = rock_relief(p, dp);
	vec2 relief = vec2(rock_relief(p + vec2(e, 0.0), dp) - h, rock_relief(p + vec2(0.0, e), dp) - h) * (depth / e);
	vec2 field = -n.xz / max(n.y, 0.05);
	return normalize(vec3(-(field.x + relief.x), 1.0, -(field.y + relief.y)));
}

void vertex() {
	// Chunk vertices are canonical world positions; wrap copies only translate the instance.
	world_pos = VERTEX;
	ground_normal = NORMAL;
	cliff_share = UV.x;
	mouth_gap = UV.y;
	mouth_up = CUSTOM0.x;
	sunlight = CUSTOM0.y;
	cavity = UV2.x;
	crater = UV2.y;
}

// Stone on a cliff's drawn face; everything else unchanged. The face is found from the triangle's own geometric normal,
// because the mesh keeps the field's smooth normals on the wall's vertices.
vec3 cliff_face(vec3 colour) {
	if (cliff_share <= 0.01) return colour;
	vec3 geo = normalize(cross(dFdx(world_pos), dFdy(world_pos)));
	float face = smoothstep(0.55, 0.85, 1.0 - abs(geo.y)) * smoothstep(0.05, 0.4, cliff_share);
	if (face <= 0.0) return colour;
	vec2 along = normalize(vec2(-geo.z, geo.x) + vec2(1e-5, 0.0));
	vec2 q = vec2(dot(world_pos.xz, along), world_pos.y * 1.7);
	float blocks = seeded_noise(q, 16.0, 70u);
	float grain = seeded_noise(q, 52.0, 71u);
	// Joints: thin dark lines where the block noise crosses its middle, broken up by the grain.
	float joints = 1.0 - smoothstep(0.015, 0.06, abs(blocks - 0.5) + 0.04 * (grain - 0.5));
	vec3 stone = colour * cliff_face_tint * (0.78 + 0.4 * blocks + 0.25 * (grain - 0.5));
	stone *= 1.0 - cliff_face_joints * joints;
	return mix(colour, stone, face);
}

// Lava glow in [0, 1] on a crater floor: slowly shifting cracks in a dark crust, solid melt in the middle.
float lava(vec2 p, float floor_share, float time) {
	if (floor_share <= 0.001) return 0.0;
	float crust = seeded_noise(p + vec2(time * 0.01, 0.0), 22.0, 60u) * 0.6 + seeded_noise(p - vec2(0.0, time * 0.013), 47.0, 61u) * 0.4;
	float cracks = 1.0 - smoothstep(0.04, 0.12, abs(crust - 0.5));
	float pulse = 0.85 + 0.15 * sin(time * 1.3 + crust * 6.0);
	// A small pool of melt in the middle; the rest of the floor is crust split by thin glowing cracks.
	float melt = smoothstep(0.82, 0.97, floor_share + (crust - 0.5) * 0.2);
	return clamp(max(cracks * 0.7 * smoothstep(0.0, 0.5, floor_share), melt * (0.6 + 0.4 * crust)), 0.0, 1.0) * pulse;
}

void fragment() {
	vec2 p = vec2(wrap_world_x(world_pos.x), world_pos.z);
	vec3 land;
	vec4 water_tint;
	float fogged, hidden;
	vec3 w;
	bool linear = !OUTPUT_IS_SRGB;
	vec3 normal = normalize(ground_normal);
	float steep = 1.0 - normal.y;
	vec4 dp = vec4(dFdx(world_pos.xz), dFdy(world_pos.xz));
	vec4 looks_a, looks_b;
	feature_shares(world_pos.xz, looks_a, looks_b);
	// Mountain paint and mountain light belong to mountains. Altitude alone cannot stand in for that: a hill on lifted
	// (cliff) ground stands as high as a mountain's saddle and would take its bare rock for the whole of its top.
	float peak = looks_b.w;
	float slope = smoothstep(0.08, 0.40, steep);
	slope *= smoothstep(-0.01, 0.04, world_pos.y);
	float mountain = peak * smoothstep(0.42, 0.72, world_pos.y);
	// Rock above the hills, so a mountain's high saddles and ledges stay rocky and a neighbouring tile cannot bleed its
	// ground colour onto the upper flanks.
	slope = max(slope, peak * smoothstep(0.32, 0.52, world_pos.y));
	if (mountain > 0.0 && debug_mode != 7) {
		normal = bump_normal(normal, world_pos.xz, dp, rock_bump * mountain);
		NORMAL = normalize((VIEW_MATRIX * vec4(normal, 0.0)).xyz);
	}
	float hollow = clamp(cavity / 4.0, -1.0, 1.0) * mountain;
	// Warm ash keeps a volcano's cone bare of snow.
	float snow = snow_cover(world_pos.xz, world_pos.y, normal.y, max(hollow, 0.0)) * (1.0 - smoothstep(0.1, 0.6, looks_b.z));
	vec3 glow;
	float wet;
	// Keep sample coordinates unwrapped to prevent a mip-derivative jump at the cylinder seam.
	blend_ground(world_pos.xz, linear, slope, snow, cliff_share, looks_a, looks_b, land, water_tint, fogged, hidden, w, glow, wet);
	// The shore along open water: only near a water corner, never on a cliff or a steep face. Its ground continues under
	// the translucent water, where the sea floor takes over.
	float footprint = max(fwidth(world_pos.x), fwidth(world_pos.z));
	float coast_edge, coast_relief;
	vec3 shores_a, shores_b;
	float shore_cover = 0.0, shore_up = 0.0;
	if (hidden < 1.0 && coast_near(world_pos.xz, dp, linear, coast_edge, shores_a, shores_b, coast_relief)) {
		float present = shores_a.x + shores_a.y + shores_a.z + shores_b.x + shores_b.y + shores_b.z;
		// Distance up the shore from the waterline, from the ground's height and slope: the waterline is where the height
		// crosses zero, so the shore keeps one width whether the tile's ground lies high or low.
		float rise = max(length(normal.xz) / max(normal.y, 0.05), 0.02);
		shore_up = shore_up_by_mouth(world_pos.y / rise, coast_edge, mouth_gap, mouth_up);
		shore_cover = shore_share(world_pos.xz, shore_up, coast_edge, coast_relief, world_pos.y, footprint) * present
			* (1.0 - smoothstep(0.0, 0.2, cliff_share)) * (1.0 - smoothstep(0.3, 0.55, steep)) * (1.0 - hidden);
	}
	// The shore's own ground, decided apart from the coast test above: nested in it, the share test let the colour through
	// only at the waterline (seen on Mesa's GL driver).
	if (shore_cover > 0.001) {
		float shine;
		vec3 shore = shore_colour(world_pos.xz, shores_a, shores_b, shore_up, world_pos.y, linear, shine);
		shore = macro_variation(world_pos.xz, shore);
		land = mix(land, mix(shore, fog_tone(shore), fogged), shore_cover);
		wet = mix(wet, shine, shore_cover);
	}
	vec4 crowns = canopy(world_pos.xz);
	vec2 ground_dx = dFdx(world_pos.xz), ground_dy = dFdy(world_pos.xz);
	float roofed = (1.0 - crowns.g) * (1.0 - snow) * (1.0 - hidden);
	if (roofed > 0.001) {
		float texels = footprint * float(textureSize(canopy_owners, 0).x) / canopy_chunk_size.x;
		vec3 litter = leaf_litter(p, world_pos.xz, ground_dx, ground_dy, crowns.ba, texels);
		land = mix(land, mix(litter, fog_tone(litter), fogged), roofed * litter_strength);
	}
	float molten = lava(world_pos.xz, crater, TIME) * (1.0 - hidden) * mix(1.0, 0.35, fogged);
	land = mix(land, land * 0.35, smoothstep(0.0, 0.3, crater));
	vec3 colour = land * (1.0 - cavity_shade * smoothstep(0.0, 1.0, hollow) + ridge_light * smoothstep(0.0, 1.0, -hollow));
	// A mountain face is in shade turned from the sun or in another's shadow, whichever is darker.
	// The terrain's cast shadow, from the vertices, and the trees', per pixel.
	float lit = sunlight * crowns.r;
	float sun = min(smoothstep(-0.25, 0.75, dot(normal, sun_direction)), lit);
	vec3 shade = mix(vec3(1.0 - mountain_shadow) * vec3(0.94, 0.97, 1.04), vec3(1.0 + mountain_light), sun);
	vec3 cast = cast_shade(lit);
	// Bare rock is warm brown low down and cooler grey high up. Snow stays bright: its shadows are soft and blue.
	vec3 rock_tint = mix(vec3(1.08, 0.97, 0.84), vec3(1.0, 0.98, 0.95), smoothstep(0.5, 1.1, world_pos.y));
	vec3 snow_shade = mix(vec3(0.84, 0.89, 0.97), vec3(1.15), sun);
	colour *= mix(cast, mix(shade * rock_tint, snow_shade, snow), mountain);
	colour = cliff_face(colour);
	vec4 sky = clouds(world_pos.xz, hidden, TIME, linear);

	ivec2 hex = containing_hex(p);
	bool inside = on_map(hex);
	int sight = 0;
	bool hover = false;
	if (inside) {
		vec4 b = texelFetch(tile_b, texel_of(hex), 0);
		sight = byte_of(b.r);
		hover = b.b > 0.5;
	}
	vec2 d = p - hex_centre(hex);
	// Under open water the surface paints the lines and marks (water.gdshader). Painted on the floor too, they would show
	// through the water offset from the surface's, like a shadow. Ground below sea level with no water over it, such as a
	// river's channel inland, keeps them.
	float drowned = world_pos.y < 0.0 && land_water_edge(p) < 0.0 ? smoothstep(0.0, LINE_HAND_OVER_DEPTH, -world_pos.y) : 0.0;
	if (debug_mode == 0 && sight > 0) colour = mix(map_overlays(p, colour, linear), colour, drowned);

	float cover = debug_mode == 0 ? sky.a : 0.0;
	if (debug_mode == 1) colour = w;
	else if (debug_mode == 2) colour = vec3(hidden);
	else if (debug_mode == 4) colour = vec3(0.8);
	else if (debug_mode == 5) {
		float band = fract(world_pos.y / 0.05);
		float contour = 1.0 - smoothstep(0.0, 0.07, min(band, 1.0 - band));
		colour = mix(mix(vec3(0.05, 0.25, 0.85), vec3(0.95, 0.2, 0.1), clamp(world_pos.y / 0.9, 0.0, 1.0)), vec3(0.0), contour * 0.85);
	}
	else if (debug_mode == 7) {
		// Triangular lattice: spacing sqrt(3)/k along x, 1.5/k along z; lines are f = integer for three skewed coordinates.
		float s = 1.7320508 / lattice_steps;
		vec3 f = vec3(p.x / s - p.y / (s * 1.7320508), p.x / s + p.y / (s * 1.7320508), p.y * lattice_steps / 1.5);
		vec3 d = abs(fract(f + 0.5) - 0.5) / max(fwidth(f), vec3(1e-5));
		colour = mix(vec3(0.0), vec3(0.85), clamp(min(d.x, min(d.y, d.z)), 0.0, 1.0));
	}
	else if (debug_mode == 8) colour = mix(vec3(0.85), cavity > 0.0 ? vec3(0.1, 0.3, 0.95) : vec3(0.95, 0.15, 0.1), clamp(abs(cavity) / 4.0, 0.0, 1.0));
	else if (debug_mode == 6) colour = mix(vec3(0.05, 0.6, 0.15), vec3(0.95, 0.1, 0.05), smoothstep(0.0, 0.4, steep));

	vec3 lava_light = lava_colour * lava_glow;
	// The glow spills a little over the crater rim.
	vec3 emission = (glow + lava_light * (molten + 0.12 * smoothstep(0.0, 0.25, crater))) * (1.0 - cover) + sky.rgb * cover;
	colour = mix(colour, colour * 0.2, molten);
	if (hover) {
		float outline = hover_outline(d) * (1.0 - drowned);
		emission = mix(emission, vec3(0.9), outline);
		cover = max(cover, outline);
	}
	ALBEDO = colour * (1.0 - cover);
	EMISSION = emission;
	// Standing water (pools, springs) and wet shore are glossy.
	ROUGHNESS = mix(0.92, 0.3, wet);
	SPECULAR = mix(0.15, 0.3, wet) * (1.0 - cover);
}
