shader_type spatial;
render_mode unshaded, shadows_disabled, cull_disabled;
stencil_mode write, compare_always, 2; // for dust.gdshader
// A character who has fallen and turns into light. A shader of its own, because every other body is
// drawn faster without a `discard`.

#define LEAVING
#include "res://shaders/person_lit.gdshaderinc"
