shader_type spatial;
render_mode unshaded, shadows_disabled, blend_mul, depth_draw_never, skip_vertex_transform, cull_disabled;
stencil_mode read, write, compare_not_equal, 1; // each spot gets dark once, however many limbs are above
// The shadow of a figure on level ground: its shape, moved along the light until it lies flat.

uniform sampler2D notes : filter_linear, repeat_disable; // red: sun on the ground
#include "res://shaders/person.gdshaderinc"

uniform vec3 to_sun = vec3(-0.62, 0.86, 0.5);

const float PITCH = 0.87;

varying flat float there; // a body that sinks into the ground takes its shadow along

void vertex() {
	vec3 at = (MODEL_MATRIX * vec4(blown(VERTEX, COLOR.a, MODEL_MATRIX[3].x, TIME), 1.0)).xyz;
	at.xz -= to_sun.xz / to_sun.y * max(at.y, 0.0);
	at.y = 0.03;
	there = clamp(1.0 + 2.0 * MODEL_MATRIX[3].y, 0.0, 1.0);
	UV = vec2((at.x + at.z) * 0.70710678 + 42.0, 35.0 - (at.x - at.z) * 0.70710678 * sin(PITCH)) / vec2(84.0, 64.0);
	VERTEX = (VIEW_MATRIX * vec4(at, 1.0)).xyz;
}

void fragment() {
	ALBEDO = mix(vec3(1.0), mix(vec3(0.92), vec3(0.40, 0.44, 0.56), texture(notes, UV).r), there); // little to take away in the shade
}
