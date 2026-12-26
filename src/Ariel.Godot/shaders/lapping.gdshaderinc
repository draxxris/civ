// Surf round a waterline on a flat sheet (Ships/LappingSheet): the coast's own (surf.gdshaderinc), with `field` holding
// how far each point lies from the line, 0 at it and 1 out of reach. A ship's hull (ship_lap.gdshader) and what stands
// in the sea on a tile (tile_lap.gdshader) both draw it.
#include "res://shaders/hash.gdshaderinc"
#include "res://shaders/surf_common.gdshaderinc"
#include "res://shaders/surf.gdshaderinc"

uniform sampler2D field : filter_linear, repeat_disable;

// Foam coverage in [0, 1] at uv of the sheet, world (x, z) on the sea. clock runs the surf: its lines travel out from the
// waterline, and in toward it when the clock runs backwards. surge lets the foam draw in toward the line and swell out
// again, each stretch of the waterline at its own moment; it never reaches past the sheet's own reach.
float lapping(vec2 uv, vec2 world, float clock, float churn_weight, float streak_weight, float spread, float surge) {
	float far = texture(field, uv).r;
	if (far >= 1.0) return 0.0;
	if (surge > 0.0)
		// Only ever farther, so what is out of reach stays so.
		far *= 1.0 + surge * (0.5 + 0.5 * sin(clock * 2.0 + seeded_noise(world, 3.0, 19u) * 12.0));
	float share = pow(max(1.0 - far, 0.0), spread);
	return cliff_surf(world, share, clock, churn_weight, streak_weight);
}
