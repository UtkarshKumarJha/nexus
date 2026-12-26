shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_mix;
// A circle of light on the ground: a fine line that glows inwards, and a shadow below whoever stands
// in it.

uniform vec4 color : source_color = vec4(1.0);
uniform float radius = 1.0; // world units; the plane is a little larger
uniform float size = 1.1;
uniform float line = 0.08;
uniform float filling = 0.1;
uniform float dashes = 0.0;
uniform float shade = 0.0;

void fragment() {
	vec2 p = (UV - 0.5) * 2.0 * size;
	float d = length(p);
	float soft = fwidth(d) + 0.01;
	float edge = smoothstep(line + soft, line, abs(d - radius + line));
	if (dashes > 0.0) {
		edge *= smoothstep(0.25, 0.35, abs(fract(atan(p.y, p.x) / 6.28318 * dashes + TIME * 0.12) - 0.5) * 2.0);
	}
	float inner = smoothstep(radius, radius - soft, d) * filling * exp(-7.0 * (1.0 - d / radius));
	float shine = min(1.35 * color.a * max(edge, inner), 1.0);
	float dark = shade * smoothstep(radius, 0.25 * radius, d) * (1.0 - shine);
	ALPHA = shine + dark;
	ALBEDO = color.rgb * shine / max(ALPHA, 0.001);
}
