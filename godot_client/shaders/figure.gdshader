shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;
// A character's own colours, except that its cloth takes the colour of the team. What the colours of
// its vertices mean is in assets/characters.py.

#include "res://shaders/daylight.gdshaderinc"

uniform sampler2D skin : source_color, filter_linear_mipmap;
uniform vec3 team : source_color = vec3(1.0);
uniform vec2 cloth = vec2(0.4, 0.53); // the hues of the cloth in the original picture
uniform float hit = 0.0; // 1 right after damage
uniform float wind = 0.0; // how hard the air pulls at a cape: 1 at a full run

vec3 hsv(vec3 c) {
	vec4 p = mix(vec4(c.bg, -1.0, 2.0 / 3.0), vec4(c.gb, 0.0, -1.0 / 3.0), step(c.b, c.g));
	vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
	float d = q.x - min(q.w, q.y);
	return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-5)), d / (q.x + 1e-5), q.x);
}

varying float height;

void vertex() {
	height = VERTEX.y;
	float calm = 0.035 * sin(TIME * 2.1 + VERTEX.x * 3.0 + MODEL_MATRIX[3].x);
	float flutter = 0.075 * sin(TIME * 13.0 + VERTEX.y * 7.0 + VERTEX.x * 2.5);
	VERTEX.z -= COLOR.a * (0.04 + calm + wind * (0.42 + flutter));
	VERTEX.y += COLOR.a * wind * 0.14;
}

void fragment() {
	vec3 own = texture(skin, UV).rgb;
	vec3 look = hsv(pow(own, vec3(1.0 / 2.2)));
	float hue = look.x < cloth.x ? look.x + 1.0 : look.x;
	float dyed = max(1.0 - COLOR.r, step(0.1, look.y) * step(cloth.x, hue) * step(hue, cloth.y));
	vec3 cloth_color = team * (0.10 + 0.95 * look.z) * mix(0.62, 1.12, smoothstep(0.2, 2.3, height));
	float leather = smoothstep(0.42, 0.55, look.y) * step(0.02, look.x) * step(look.x, 0.12);
	vec3 calm = mix(own, own * vec3(0.66, 0.84, 0.82), leather); // orange looks like red's colour
	vec3 color = vivid(mix(calm, cloth_color, dyed), 1.1);
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float open = smoothstep(0.15, 0.95, COLOR.b); // how much daylight gets here
	ALBEDO = mix(color, vec3(1.0), 0.15 * hit) * mix(0.62, 1.0, open);
	ROUGHNESS = 1.0;
	EMISSION = color * daylight(up, NORMAL) * mix(0.35, 1.05, open) * mix(0.7, 1.15, smoothstep(0.0, 1.4, height));
	EMISSION += edge * smoothstep(-0.2, 0.6, dot(up, NORMAL)) * mix(vec3(0.45, 0.5, 0.6), team, 0.35) * 0.55;
	EMISSION += (0.06 + 0.8 * edge) * hit + (1.0 - COLOR.g) * vec3(1.6, 1.1, 0.2);
}
