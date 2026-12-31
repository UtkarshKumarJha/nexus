shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_always;
// The same as backdrop_tall, around a building that can fall.

#define TALL
#define FALLS
#include "res://shaders/backdrop.gdshaderinc"

void fragment() {
	ALBEDO = painted(UV);
	float high = texture(height, UV).r * HIGHEST;
#ifdef FALLS
	vec2 inside = (UV - ruin_at.xy) / ruin_at.zw;
	vec2 spot = (slot + inside * ruin_at.zw * size / vec2(9.2, 9.8)) / sheet;
	vec2 right = dFdx(spot), down = dFdy(spot); // inside the condition they are wrong at its edge
	if (max(fallen, worn) > 0.0 && inside == clamp(inside, 0.0, 1.0)) {
		vec4 rubble = textureGrad(ruins, spot, right, down);
		if (worn > 0.15) ALBEDO = battered(ALBEDO, UV * size, rubble.a * smoothstep(0.3, 1.3, high));
		ALBEDO = mix(ALBEDO, at_this_hour(rubble.rgb, 0.7, texture(lamps, UV).rgb, NIGHT_LAND), rubble.a * fallen);
		high *= 1.0 - rubble.a * fallen;
	}
#endif
	ALPHA = 1.0; // as in backdrop_tall
	// The same pixel, but as near to the camera as what is painted there.
	DEPTH = FRAGCOORD.z + 0.5 * (PROJECTION_MATRIX * vec4(0.0, 0.0, high / sin(PITCH), 0.0)).z;
}
