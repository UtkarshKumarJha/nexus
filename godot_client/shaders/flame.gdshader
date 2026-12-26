shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_never, blend_premul_alpha;
// A fire: noise that rises and gets thinner. It covers bright stone, or it would look white there.

uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
uniform float soot = 0.0; // how black the wall behind it is

varying float own;

void vertex() { own = MODEL_MATRIX[3].x * 0.37 + MODEL_MATRIX[3].z * 0.53; }

void fragment() {
	vec2 p = vec2(UV.x - 0.5, 1.0 - UV.y);
	float sway = texture(pattern, vec2(own, p.y * 0.05 - TIME * 0.085)).b - 0.5;
	float lick = texture(pattern, vec2(p.x * 0.10 + own, p.y * 0.07 - TIME * 0.13)).a;
	float x = abs(p.x + sway * p.y * 0.8);
	float body = smoothstep(0.30, 0.0, x + p.y * 0.26 + (lick - 0.5) * 0.35 * p.y - 0.02) * smoothstep(0.02, 0.14, p.y - 2.0 * x * x) * smoothstep(1.0, 0.65, p.y);
	float core = smoothstep(0.35, 0.95, body);
	float halo = 0.22 * exp(-14.0 * dot(p - vec2(0.0, 0.32), p - vec2(0.0, 0.32)));
	ALBEDO = mix(vec3(0.95, 0.28, 0.04), vec3(1.0, 0.82, 0.38), core) * body + vec3(1.0, 0.45, 0.12) * halo;
	vec2 wall = (p - vec2(0.0, 0.42)) * vec2(2.6, 1.7);
	ALPHA = max(0.85 * body, soot * smoothstep(1.0, 0.1, length(wall)));
}
