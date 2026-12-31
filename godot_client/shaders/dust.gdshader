shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, blend_premul_alpha;
stencil_mode read, compare_not_equal, 2; // figures wrote that: dust rolls around them and hides nobody

#include "res://shaders/spark.gdshaderinc"
#include "res://shaders/hour.gdshaderinc"

uniform sampler2D picture : filter_linear_mipmap, repeat_disable; // 16 moments of its life

vec4 moment(float which, vec2 uv) {
	return texture(picture, (vec2(mod(which, 4.0), floor(which / 4.0)) + uv) / 4.0);
}

void fragment() {
	float now = pow(age, 0.65) * 15.0; // dense for a moment only
	vec2 at = seed > 3.14159 ? vec2(1.0 - UV.x, UV.y) : UV; // not all alike
	vec4 cloud = mix(moment(floor(now), at), moment(min(floor(now) + 1.0, 15.0), at), fract(now));
	ALPHA = cloud.a * color.a;
	ALBEDO = at_this_hour(cloud.rgb * color.rgb, 0.6, vec3(0.0), NIGHT_PEOPLE) * ALPHA;
}
