shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_mix;
// A circle of light on the ground: a fine line that glows inwards, and a shadow below whoever stands
// in it. Without a line only the glow is left. The mark of a hero has a second line and four darts.

uniform vec4 color : source_color = vec4(1.0);
uniform float radius = 1.0; // world units; the plane is a little larger
uniform float size = 1.1;
uniform float line = 0.08;
uniform float filling = 0.1;
uniform float dashes = 0.0;
uniform float shade = 0.0;
uniform bool ornate = false;

void fragment() {
	vec2 p = (UV - 0.5) * 2.0 * size;
	float d = length(p);
	float soft = fwidth(d) + 0.01;
	float edge = smoothstep(line + soft, line, abs(d - radius + line));
	if (dashes > 0.0) {
		edge *= smoothstep(0.25, 0.35, abs(fract(atan(p.y, p.x) / 6.28318 * dashes + TIME * 0.12) - 0.5) * 2.0);
	}
	float inner = smoothstep(radius, radius - soft, d) * filling * exp(-7.0 * (1.0 - d / radius));
	float dark = shade * smoothstep(radius, 0.25 * radius, d);
	if (line == 0.0) {
		edge = 0.0;
		inner = filling * exp(-pow((d / radius - 0.82) / 0.17, 2.0));
	}
	if (ornate) {
		edge = max(edge, 0.5 * smoothstep(soft, 0.0, abs(d - 0.84 * radius)));
		vec2 q = abs(p.x) > abs(p.y) ? abs(p.xy) : abs(p.yx); // the four directions are one
		float dart = q.y * 1.5 + abs(q.x - 0.97 * radius) * 0.75;
		edge = max(edge, smoothstep(0.10 + soft, 0.10, dart));
		dark = max(dark, 0.42 * exp(-pow((d - 0.95 * radius) / (0.11 * radius), 2.0)));
	}
	float shine = min(1.35 * color.a * max(edge, inner), 1.0);
	dark *= 1.0 - shine;
	ALPHA = shine + dark;
	ALBEDO = color.rgb * shine / max(ALPHA, 0.001);
}
