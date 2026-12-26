shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;
// A face in a ring of the team's colour, with a dark edge around it.

uniform sampler2D face : filter_linear;
uniform float room; // half the width, in radii of the ring
uniform vec4 ring : source_color;
uniform vec4 behind : source_color;

void fragment() {
	vec2 p = (UV - 0.5) * 2.0 * room;
	float r = length(p);
	float soft = fwidth(p.x);
	vec4 seen = texture(face, p * 0.5 + 0.5);
	vec3 inside = mix(behind.rgb, seen.rgb, seen.a);
	inside = mix(inside, ring.rgb, smoothstep(0.90 - soft, 0.90 + soft, r));
	vec3 color = mix(inside, vec3(0.03, 0.045, 0.075), smoothstep(1.0 - soft, 1.0 + soft, r));
	float whole = 1.0 - smoothstep(1.09 - 2.0 * soft, 1.09, r);
	COLOR = vec4(color * whole, whole);
}
