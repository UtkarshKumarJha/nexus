shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;
// Buildings, trees, rocks: everything whose colours are in its corners. Alpha is how much daylight
// reaches a corner, so the foot of a tree is darker than its top. UV is not needed for a picture,
// so it tells how the wind moves a corner: x how far, y how far along a flag it is, 0 for a tree.

#include "res://shaders/daylight.gdshaderinc"

const float RIPPLE = 2.6;

void vertex() {
	if (UV.x > 0.0) {
		float gust = sin(TIME * 1.1 + VERTEX.x * 0.21 + VERTEX.z * 0.16) + 0.35 * sin(TIME * 2.7 + VERTEX.x * 0.8);
		float ripple = TIME * 6.0 - UV.y * RIPPLE;
		VERTEX.xz += UV.x * (UV.y > 0.0 ? sin(ripple) : gust) * vec2(0.35, 0.94);
		NORMAL.x += UV.y > 0.0 ? 0.9 * cos(ripple) * UV.x * RIPPLE : 0.0;
	}
}

void fragment() {
	ALBEDO = COLOR.rgb;
	EMISSION = COLOR.rgb * daylight((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, NORMAL) * COLOR.a;
	ROUGHNESS = 1.0;
}
