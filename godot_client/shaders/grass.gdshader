shader_type spatial;
render_mode cull_disabled, ambient_light_disabled, specular_disabled;
// Tufts that sway a little.

#include "res://shaders/daylight.gdshaderinc"

varying float height;
varying float tone;
varying float root_x;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	height = VERTEX.y;
	root_x = root.x;
	tone = fract(sin(dot(root.xz, vec2(12.9, 78.2))) * 4375.5);
	float sway = sin(TIME * 1.6 + root.x * 0.6 + root.z * 0.4) * 0.12 * height;
	VERTEX.x += sway;
}

void fragment() {
	float side = smoothstep(-14.0, 14.0, root_x);
	vec3 low = mix(vec3(0.17, 0.34, 0.23), vec3(0.31, 0.35, 0.15), side);
	vec3 high = mix(vec3(0.36, 0.56, 0.28), vec3(0.55, 0.54, 0.24), side) * (0.9 + 0.25 * tone);
	ALBEDO = mix(low, high, clamp(height * 2.4, 0.0, 1.0));
	NORMAL = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	EMISSION = ALBEDO * daylight(NORMAL, NORMAL);
	ROUGHNESS = 1.0;
}
