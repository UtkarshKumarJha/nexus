shader_type spatial;
render_mode unshaded, shadows_disabled;
stencil_mode write, compare_always, 2; // for dust.gdshader
// A character. The same with LEAVING is person_leaving.gdshader.

#include "res://shaders/person_lit.gdshaderinc"
