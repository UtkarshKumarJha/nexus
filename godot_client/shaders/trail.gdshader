shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, skip_vertex_transform, blend_add;
// A stripe of light behind something fast. It starts at the node and follows its z axis, whose length
// is the length of the stripe, and it always turns its flat side to the camera.

uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);
uniform float width = 0.2;
uniform float left = 1.0; // 1 when new, 0 when gone
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // blue: noise

void vertex() {
	vec3 along = MODEL_MATRIX[2].xyz;
	vec3 at = MODEL_MATRIX[3].xyz + along * UV.y;
	vec3 aside = normalize(cross(along, INV_VIEW_MATRIX[3].xyz - at));
	VERTEX = (VIEW_MATRIX * vec4(at + aside * (UV.x - 0.5) * width, 1.0)).xyz;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float across = abs(UV.x - 0.5) * 2.0;
	float gone = UV.y;
	float threads = texture(picture, vec2(UV.x * 0.35, UV.y * 0.12 - TIME * 0.9)).b;
	float body = exp(-pow(across / (0.62 - 0.35 * gone), 2.0) * 2.5) * smoothstep(1.0, 0.8, across);
	float heart = exp(-pow(across / 0.16, 2.0)) * (1.0 - gone) * (1.0 - gone);
	float shine = smoothstep(0.0, 0.06, gone) * (1.0 - gone) * left;
	ALBEDO = (color.rgb * body * (0.25 + 1.1 * threads) + core.rgb * heart) * shine;
}
