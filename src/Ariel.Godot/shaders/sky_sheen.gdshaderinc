// The sky mirrored in window glass, which the city houses and towers add as emission. The map is seen from above, so a
// true mirror on an upright pane would show only the street below it and every window would read as a dark hole. This
// stands in for what glass shows from a street: the sky over the roofs opposite, brightest where the pane is seen
// edge-on (Schlick's Fresnel, with a stronger base than real glass so it reads at the game's distances), broken by
// passing clouds, and the opposite rooftops as a dark band across the lower part. The colours are SceneLighting's sky.

// The light mirrored in glass at view normal n, seen along view direction v (both view space); `world_up` is the world
// up axis in view space, `variation` in 0..1 moves the clouds per pane.
vec3 sky_sheen(vec3 n, vec3 v, vec3 world_up, float variation) {
	float facing = clamp(dot(n, v), 0.0, 1.0);
	float fresnel = 0.12 + 0.88 * pow(1.0 - facing, 5.0);
	vec3 r = reflect(-v, n);
	// Fold the mirrored ray up: a ray the pane sends toward the street shows the sky over the street instead.
	float up = abs(dot(r, world_up));
	vec3 sky = mix(vec3(0.74, 0.77, 0.8), vec3(0.5, 0.6, 0.76), smoothstep(0.1, 0.8, up));
	float cloud = smoothstep(0.35, 0.8, variation);
	sky = mix(sky, vec3(0.86, 0.86, 0.84), 0.45 * cloud);
	// The roofs across the street darken the low part of the reflection.
	sky *= mix(0.45, 1.0, smoothstep(0.05, 0.3, up));
	return sky * fresnel;
}
