shader_type canvas_item;
render_mode unshaded, blend_premul_alpha;
// A face in a metal ring of the team's colour, with a dark edge around it. Light comes from the upper left.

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
	inside *= 1.0 - 0.6 * smoothstep(0.72, 0.88, r); // the ring throws a shadow
	float facing = dot(p / max(r, 0.01), vec2(-0.55, -0.83)) * (r > 0.945 ? 1.0 : -1.0); // it is highest in its middle
	vec3 metal = ring.rgb * (0.55 + 0.5 * facing) + vec3(0.45) * pow(max(facing, 0.0), 4.0);
	inside = mix(inside, metal, smoothstep(0.88 - soft, 0.88 + soft, r));
	vec3 color = mix(inside, vec3(0.03, 0.045, 0.075), smoothstep(1.0 - soft, 1.0 + soft, r));
	float whole = 1.0 - smoothstep(1.09 - 2.0 * soft, 1.09, r);
	COLOR = vec4(color * whole, whole);
}
