shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled;
// The path of an ability on the ground: two fine edges, a point at the end, and arrows that run along it.

uniform vec4 color : source_color = vec4(1.0);
uniform vec2 size = vec2(0.6, 8.0); // world units

void fragment() {
	float side = abs(UV.x - 0.5) * size.x, along = UV.y * size.y;
	float wide = 0.5 * size.x, left = size.y - along - side; // to the point at the end
	float soft = fwidth(side) + 0.01;
	float inside = smoothstep(0.0, 2.0 * soft, left);
	float edge = max(smoothstep(wide - 0.05 - soft, wide - 0.05, side), smoothstep(0.10 + soft, 0.10, left));
	float arrows = smoothstep(0.55, 0.95, fract(0.7 * (along + side) - 1.5 * TIME));
	ALBEDO = mix(color.rgb, vec3(1.0), 0.35 * edge);
	ALPHA = color.a * inside * smoothstep(0.2, 0.9, along) * max(edge, 0.34 + 0.46 * arrows);
}
