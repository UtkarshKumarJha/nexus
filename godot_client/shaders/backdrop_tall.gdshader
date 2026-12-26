shader_type spatial;
render_mode unshaded, shadows_disabled;
// Fields of the picture with walls, columns and towers: units behind them are hidden.

#define TALL
#include "res://shaders/backdrop.gdshaderinc"

void fragment() {
	ALBEDO = painted(UV);
	float high = texture(height, UV).r * HIGHEST;
	for (int i = 0; i < 4; i++) {
		vec2 inside = (UV - ruin_at[i].xy) / ruin_at[i].zw;
		if (fallen[i] > 0.0 && inside == clamp(inside, 0.0, 1.0)) {
			vec2 slot = vec2(float(i % 2), float(i / 2)) + inside * ruin_at[i].zw * SIZE / vec2(9.2, 9.8);
			vec4 rubble = texture(ruins, slot * 0.5);
			ALBEDO = mix(ALBEDO, rubble.rgb, rubble.a * fallen[i]);
			high *= 1.0 - rubble.a * fallen[i];
		}
	}
	// The same pixel, but as near to the camera as what is painted there.
	DEPTH = FRAGCOORD.z + 0.5 * (PROJECTION_MATRIX * vec4(0.0, 0.0, high / sin(PITCH), 0.0)).z;
}
