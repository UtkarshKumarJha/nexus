shader_type spatial;
render_mode unshaded, shadows_disabled, cull_front, depth_draw_never;
// A soft dark line around a character. It sets it off from the ground and hides the steps of its edge,
// so the whole picture can do without costly smoothing.

#include "res://shaders/person.gdshaderinc"

void vertex() {
	vec3 at = blown(VERTEX, COLOR.a, MODEL_MATRIX[3].x, TIME);
	vec2 aside = (MODELVIEW_NORMAL_MATRIX * NORMAL).xy;
	vec4 seen = MODELVIEW_MATRIX * vec4(at, 1.0);
	// The inner side of cloth (blue) can slip through the outer one when a leg pulls at it. Its line is
	// only wanted around the cloth, so it lies deeper.
	seen.z -= 0.1 * COLOR.b;
	POSITION = PROJECTION_MATRIX * seen;
	POSITION.xy += aside / max(length(aside), 0.001) * 2.2 / VIEWPORT_SIZE;
}

void fragment() {
	ALBEDO = vec3(0.02, 0.02, 0.03);
	ALPHA = 0.5;
}
