shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, blend_add;
// A pillar of light that streams upwards and fades.

uniform vec4 color : source_color = vec4(1.0);
uniform float left = 1.0; // 1 when new, 0 when gone
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // blue: noise

void fragment() {
	float edge = smoothstep(0.0, 0.64, abs(dot(NORMAL, VIEW))); // from above, its middle reaches 0.64
	float down = min(2.0 * UV.y, 1.0); // the side of a cylinder has the upper half of a picture
	float stream = texture(picture, vec2(UV.x * 0.5, UV.y * 0.10 + TIME * 0.35)).b;
	ALBEDO = (color.rgb * (0.12 + 1.7 * stream * stream) + vec3(0.12 * down * down)) * left * down * smoothstep(1.0, 0.8, down) * edge * edge;
}
