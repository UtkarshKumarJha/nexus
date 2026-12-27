shader_type spatial;
render_mode unshaded, shadows_disabled;
// A stone with light in it. Every facet shows another part of the inside, like cut glass.

uniform vec3 color : source_color = vec3(0.2, 0.6, 1.0);
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable; // red: distance to the edge of a cell, blue: noise

void fragment() {
	vec2 inside = (VERTEX.xy - NODE_POSITION_VIEW.xy) * 0.16 + NORMAL.xy * 0.43;
	float crack = smoothstep(0.30, 0.0, texture(pattern, inside).r);
	float cloud = smoothstep(0.30, 0.75, texture(pattern, inside * 0.7 + vec2(0.012, -0.02) * TIME).b);
	float sky = clamp(dot(NORMAL, normalize(vec3(-0.45, 0.70, 0.55))), 0.0, 1.0); // where the facet looks
	float glint = pow(clamp(dot(reflect(-VIEW, NORMAL), normalize(vec3(-0.35, 0.80, 0.45))), 0.0, 1.0), 12.0);
	float light = 0.12 + 0.55 * sky * sky + 0.45 * cloud + 0.35 * crack;
	vec3 deep = color * color * 0.38;
	ALBEDO = mix(deep, color * 1.05, smoothstep(0.05, 1.05, light)) + (0.35 + 0.65 * color) * (0.75 * smoothstep(0.80, 1.5, light) + 0.55 * glint);
}
