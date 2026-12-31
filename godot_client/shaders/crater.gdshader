shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_premul_alpha;
// Broken ground, painted by art/effects.py. It breaks from the middle outwards, glows, cools down and
// sinks back. The particle that carries it tells its age.

#include "res://shaders/hour.gdshaderinc"

uniform sampler2D picture : filter_linear_mipmap, repeat_disable; // above: colours. Below: how hot it is
uniform vec4 color : source_color = vec4(1.0); // of what glows below it

varying float age; // 0 to 1

void vertex() { age = INSTANCE_CUSTOM.y; }

void fragment() {
	vec4 own = texture(picture, vec2(UV.x, clamp(UV.y, 0.004, 0.996) * 0.5));
	float heat = texture(picture, vec2(UV.x, clamp(UV.y, 0.004, 0.996) * 0.5 + 0.5)).r;
	float d = 2.0 * length(UV - 0.5);
	float there = smoothstep(d - 0.1, d, 14.0 * age) * smoothstep(1.0, 0.75, age + 0.15 * d);
	ALPHA = own.a * there;
	vec3 hot = mix(color.rgb * color.rgb, vec3(1.0), 0.7 * exp(-30.0 * age)) * heat * (2.2 * exp(-9.0 * age));
	ALBEDO = at_this_hour(own.rgb, 0.6, vec3(0.0), NIGHT_LAND) * ALPHA + hot * there;
}
