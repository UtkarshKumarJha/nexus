shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// A pillar of light that fades upwards.

uniform vec4 color : source_color = vec4(1.0);
uniform float left = 1.0; // 1 when new, 0 when gone

void fragment() {
	float edge = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
	float stripes = 0.75 + 0.25 * sin(UV.x * 50.0 + TIME * 6.0);
	float down = min(2.0 * UV.y, 1.0); // the side of a cylinder has the upper half of a picture
	ALPHA = 0.85 * color.a * left * pow(down, 1.4) * stripes * smoothstep(0.0, 0.5, edge);
	ALBEDO = mix(color.rgb, vec3(1.0), 0.5 * down * down);
}
