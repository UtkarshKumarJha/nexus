shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;
// Buildings, trees, rocks: everything whose colours are in its corners. Alpha is how much daylight
// reaches a corner, so the foot of a tree is darker than its top.

#include "res://shaders/daylight.gdshaderinc"

void fragment() {
	ALBEDO = COLOR.rgb;
	EMISSION = COLOR.rgb * daylight((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, NORMAL) * COLOR.a;
	ROUGHNESS = 1.0;
}
