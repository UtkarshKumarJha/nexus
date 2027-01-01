shader_type spatial;
render_mode unshaded, shadows_disabled, skip_vertex_transform, cull_disabled;
// Where the shadow of a figure falls on level ground: its shape, moved along the light until it lies
// flat, in pure green. The ground is painted over it, so nobody sees it. Only shadow.gdshader does,
// which looks at the picture of all that is solid.

#include "res://shaders/person.gdshaderinc"

uniform vec3 to_sun = vec3(-0.62, 0.86, 0.5);

#ifndef RANKS
uniform float leaving = 0.0; // a body that turns into light has no shadow
varying flat float gone;
#endif

void vertex() {
	TAKE_POSE
	vec3 at = (MODEL_MATRIX * vec4(blown(VERTEX, COLOR.a, MODEL_MATRIX[3].x, TIME), 1.0)).xyz;
	at.xz -= to_sun.xz / to_sun.y * max(at.y, 0.0);
	at.y = 0.0;
#ifndef RANKS
	gone = leaving;
#endif
	VERTEX = (VIEW_MATRIX * vec4(at, 1.0)).xyz - vec3(0.0, 0.0, 2.0); // below the ground, at the same place in the picture
}

void fragment() {
	ALBEDO = vec3(gone, 1.0, 0.0);
}
