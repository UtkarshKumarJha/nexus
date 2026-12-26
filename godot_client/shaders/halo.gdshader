shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_never, blend_add;
// Light around something bright. For a quad that faces the camera.

uniform vec3 color : source_color = vec3(0.3, 0.6, 1.0);

void fragment() {
	float r = 2.0 * length(UV - 0.5);
	ALBEDO = color * smoothstep(1.0, 0.0, r) * (0.10 + 0.55 * exp(-9.0 * r * r)) * (0.9 + 0.1 * sin(TIME * 2.3));
}
