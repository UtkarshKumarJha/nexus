shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_add;
// A shield: bright at its rim, nearly nothing in the middle.

uniform vec4 color : source_color = vec4(1.0);

void fragment() {
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.6);
	float wave = 0.8 + 0.2 * sin(UV.y * 40.0 - TIME * 3.0);
	ALBEDO = color.rgb;
	ALPHA = color.a * edge * wave;
}
