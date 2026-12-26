shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_never;
// Fields of the picture where nothing hides a unit.

#include "res://shaders/backdrop.gdshaderinc"

void fragment() { ALBEDO = painted(UV); }
