shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_always;
// Fields of the picture with walls, columns and towers: units behind them are hidden.

#define TALL
#include "res://shaders/backdrop.gdshaderinc"

void fragment() {
	ALBEDO = painted(UV);
	ALPHA = 1.0; // so it comes after the look at all that is solid, see contour.gdshader
	float high = texture(height, UV).r * HIGHEST;
	// The same pixel, but as near to the camera as what is painted there.
	DEPTH = FRAGCOORD.z + 0.5 * (PROJECTION_MATRIX * vec4(0.0, 0.0, high / sin(PITCH), 0.0)).z;
}
