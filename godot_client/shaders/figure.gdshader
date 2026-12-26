shader_type spatial;
// A character's own colours, except that its cloth takes the colour of the team. What the colours of
// its vertices mean is in assets/characters.py.

#include "res://shaders/vivid.gdshaderinc"

uniform sampler2D skin : source_color, filter_linear_mipmap;
uniform vec3 team : source_color = vec3(1.0);
uniform vec2 cloth = vec2(0.4, 0.53); // the hues of the cloth in the original picture
uniform float shade = 0.84;
uniform float hit = 0.0; // 1 right after damage

vec3 hsv(vec3 c) {
	vec4 p = mix(vec4(c.bg, -1.0, 2.0 / 3.0), vec4(c.gb, 0.0, -1.0 / 3.0), step(c.b, c.g));
	vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
	float d = q.x - min(q.w, q.y);
	return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-5)), d / (q.x + 1e-5), q.x);
}

void fragment() {
	vec3 own = texture(skin, UV).rgb;
	vec3 look = hsv(pow(own, vec3(1.0 / 2.2)));
	float hue = look.x < cloth.x ? look.x + 1.0 : look.x;
	float dyed = max(1.0 - COLOR.r, step(0.1, look.y) * step(cloth.x, hue) * step(hue, cloth.y));
	vec3 color = mix(own, team * (0.10 + 0.95 * look.z), dyed);
	ALBEDO = mix(shade * vivid(color), vec3(1.0), 0.15 * hit);
	ROUGHNESS = 0.78;
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	EMISSION = edge * mix(vec3(0.2), team, 0.5) * 0.22 + (0.06 + 0.8 * edge) * hit + (1.0 - COLOR.g) * vec3(1.6, 1.1, 0.2);
}
