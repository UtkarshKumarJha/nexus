shader_type spatial;
render_mode cull_disabled;
// Tufts that sway a little.

#include "res://shaders/vivid.gdshaderinc"

varying float height;
varying float tone;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	height = VERTEX.y;
	tone = fract(sin(dot(root.xz, vec2(12.9, 78.2))) * 4375.5);
	float sway = sin(TIME * 1.6 + root.x * 0.6 + root.z * 0.4) * 0.12 * height;
	VERTEX.x += sway;
}

void fragment() {
	vec3 low = vec3(0.09, 0.20, 0.05);
	vec3 high = mix(vec3(0.24, 0.42, 0.09), vec3(0.38, 0.50, 0.13), tone);
	ALBEDO = vivid(mix(low, high, clamp(height * 2.4, 0.0, 1.0)));
	NORMAL = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
