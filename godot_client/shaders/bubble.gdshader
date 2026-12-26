shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_add;
// A shield of light: bright at its rim, with cells that light up here and there.

uniform vec4 color : source_color = vec4(1.0);
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // red: distance to the edge of a cell, blue: noise

void fragment() {
	float edge = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	vec2 at = vec2(UV.x * 2.0, UV.y) * 0.22;
	float line = smoothstep(0.42, 0.05, texture(picture, at).r);
	float wave = texture(picture, at * 0.5 + vec2(0.03, -0.05) * TIME).b;
	ALBEDO = color.rgb * color.a * (pow(edge, 3.0) + line * (0.06 + 0.7 * smoothstep(0.45, 0.8, wave)) * (0.25 + edge) + 0.05);
}
