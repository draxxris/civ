// Idle movement and light of models (ImprovementRenderer.Motion.cs writes the data into their vertices). A vertex's
// CUSTOM0 holds the pivot of its first move and the move's code (11 spin, 12 gust, 13 sway, 14 flick, 15 bob, 16 wave,
// 17 billow, 18 float, 19 turn, 20 aim, 21 stretch; 0 still), CUSTOM1 its axis and speed; CUSTOM2 and CUSTOM3 a second move carrying the first. UV2 is the
// move's weight and the light (101 window, 102 fire, 103 blink, 104 pulse, 105 chase, 106 band, plus 16 a colour, and a
// phase in the fraction). Everything follows from TIME and a phase of the place, so instances do not move in step.

// How fast a stretch's wave turns over distance, in radians a model unit: a wavelength of about 0.9, so about one wave
// lies across a net a tile wide and it draws out at one end while it gathers at the other.
const float STRETCH_WAVES = 7.0;

float motion_hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

// A rotation of p about the unit axis k.
vec3 turned(vec3 p, vec3 k, float angle) {
	float c = cos(angle), s = sin(angle);
	return p * c + cross(k, p) * s + k * dot(k, p) * (1.0 - c);
}

void motion_step(vec4 pivot, vec4 by, float weight, float phase, float time, inout vec3 p, inout vec3 n) {
	int kind = int(pivot.w + 0.5) - 10;
	if (kind < 1 || kind > 11) return;
	float speed = by.w;
	float wave = 6.2832 * (speed * time + phase);
	vec3 axis = by.xyz;
	float reach = length(axis);
	if (reach < 1e-6) return;
	if (kind <= 4 || kind == 9 || kind == 10) {
		float angle;
		if (kind == 1) angle = wave;
		else if (kind == 2) // gusts now and then: never backwards
			angle = wave + 0.9 * speed * 6.2832 * (sin(time * 0.55 + phase * 17.0) / 0.55 + 0.4 * sin(time * 1.3 + phase * 31.0) / 1.3) * 0.7;
		else if (kind == 3) angle = reach * weight * sin(wave);
		else if (kind >= 9) {
			// Holds, then swings to the next of a run of random places; turn takes either side, aim one.
			float t = speed * time + phase * 7.0;
			float from = motion_hash(vec3(floor(t) - 1.0, phase * 91.0, 5.0));
			float to = motion_hash(vec3(floor(t), phase * 91.0, 5.0));
			float at = mix(from, to, smoothstep(0.0, 0.3, fract(t)));
			// An aim's code carries its low end as a fraction, 0 for none.
			angle = weight * (kind == 9 ? reach * (at * 2.0 - 1.0) : mix(pivot.w - 20.0, reach, at));
		}
		else {
			// A quick twitch, twice over, once in a period.
			float t = fract(speed * time + phase) / speed;
			angle = reach * weight * (t < 0.55 ? sin(t * 22.8) * sin(t * 5.71) : 0.0);
		}
		vec3 k = axis / reach;
		p = turned(p - pivot.xyz, k, angle) + pivot.xyz;
		n = turned(n, k, angle);
	} else if (kind == 5) {
		p += axis * weight * sin(wave);
	} else if (kind == 6) {
		p += axis * weight * (sin(wave - weight * 5.5) + 0.35 * sin(wave * 1.7 - weight * 9.0));
	} else if (kind == 7) {
		p += axis * weight * (0.35 + 0.45 * sin(wave) + 0.2 * sin(wave * 2.6 + p.y * 14.0));
	} else if (kind == 11) {
		// Stretched and gathered: points shift along the axis by a wave that runs along it, the same in any part's frame.
		p += axis * weight * sin(wave + STRETCH_WAVES * dot(p - pivot.xyz, axis / reach));
	} else {
		// Afloat: axis = heave, tilt and yaw.
		vec3 q = p - pivot.xyz;
		float roll = weight * axis.y * sin(wave * 0.83 + 1.7);
		float pitch = weight * axis.y * 0.7 * sin(wave * 1.13 + 4.1);
		float yaw = weight * axis.z * sin(wave * 0.47 + 0.6);
		q = turned(q, vec3(1.0, 0.0, 0.0), roll);
		q = turned(q, vec3(0.0, 0.0, 1.0), pitch);
		q = turned(q, vec3(0.0, 1.0, 0.0), yaw);
		n = turned(turned(turned(n, vec3(1.0, 0.0, 0.0), roll), vec3(0.0, 0.0, 1.0), pitch), vec3(0.0, 1.0, 0.0), yaw);
		p = q + pivot.xyz + vec3(0.0, weight * axis.x * sin(wave), 0.0);
	}
}

// Moves a vertex; returns the phase of its place, for its light.
float motion(mat4 model, vec4 c0, vec4 c1, vec4 c2, vec4 c3, vec2 extra, float time, float still, inout vec3 p, inout vec3 n) {
	vec3 at = (model * vec4(c0.xyz, 1.0)).xyz;
	float phase = motion_hash(floor(at * 9.0 + 0.5));
	if (still < 0.5) {
		motion_step(c0, c1, extra.x, phase, time, p, n);
		// The second move carries the first; its phase is the instance's.
		motion_step(c2, c3, 1.0, motion_hash(floor((model * vec4(c2.xyz, 1.0)).xyz * 9.0 + 0.5)), time, p, n);
	}
	return phase;
}

// How brightly a light of a kind shines now, shift setting it apart from others.
float light_level(int kind, float shift, float time) {
	if (kind == 1) {
		// A lamp behind the pane: steady, but once in forty seconds it sinks a little over a few seconds and comes back.
		float sink = fract(time / 40.0 + shift);
		return 1.2 - 0.12 * smoothstep(0.0, 0.05, sink) * (1.0 - smoothstep(0.08, 0.16, sink));
	}
	if (kind == 2) {
		// An open fire breathes slowly.
		float t = time + shift * 40.0;
		return 1.15 + 0.3 * sin(t * 1.5) + 0.16 * sin(t * 2.6 + 2.0);
	}
	if (kind == 3) {
		// A beacon: one soft flash in seven seconds.
		float t = fract(time / 7.0 + shift);
		return 0.03 + 4.0 * smoothstep(0.0, 0.03, t) * (1.0 - smoothstep(0.12, 0.19, t));
	}
	if (kind == 4) return 0.15 + 1.7 * pow(0.5 + 0.5 * sin(6.2832 * (time * 0.2 + shift)), 2.0);
	if (kind == 5) {
		// In turn: each phase has its own third of the round.
		float t = fract(time * 0.6 + shift);
		return 0.05 + 3.6 * smoothstep(0.0, 0.05, t) * (1.0 - smoothstep(0.22, 0.34, t));
	}
	return 0.0;
}

// The colour a light gives out (times its face's own colour for "own") and how brightly now.
vec3 light_of(float code, float weight, float phase, float time, vec3 own) {
	if (code < 100.5) return vec3(0.0);
	float whole = floor(code);
	int kind = int(whole) - 100;
	int tone = kind / 16;
	kind = kind % 16;
	float shift = phase + (code - whole);
	vec3 colour = own * 1.6 + vec3(0.06);
	if (tone == 1) colour = vec3(1.0, 0.56, 0.16);
	else if (tone == 2) colour = vec3(1.0, 0.33, 0.04);
	else if (tone == 3) colour = vec3(1.0, 0.04, 0.02);
	else if (tone == 4) colour = vec3(0.1, 0.8, 1.0);
	else if (tone == 5) colour = vec3(0.9, 0.95, 1.0);
	else if (tone == 6) colour = vec3(0.6, 0.12, 1.0);
	// Beacons keep only the phase their rule gives, so those of one platform flash together rather than by turns.
	float level = light_level(kind, kind == 3 ? code - whole : shift, time);
	if (kind == 5) level = light_level(kind, -(code - whole), time);
	else if (kind == 6) {
		// A bright line that climbs from the foot (weight 0) to the top (1), then waits.
		float t = fract(time * 0.38 + phase) * 1.35 - 0.1;
		level = 5.0 * (1.0 - smoothstep(0.02, 0.075, abs(weight - t)));
		colour = vec3(0.92, 0.98, 1.0);
	}
	return colour * level;
}
