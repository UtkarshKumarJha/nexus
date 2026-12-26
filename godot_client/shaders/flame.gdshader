shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_never, blend_premul_alpha;
// A fire: 32 moments of a simulated flow, see art/effects.py. No two are at the same moment. It covers
// bright stone, or it would look white there.

uniform sampler2D fire : filter_linear_mipmap;
uniform float soot = 0.0; // how black the wall behind it is

varying flat vec2 own; // its moment, and whether it is mirrored

void vertex() {
	float chance = fract(dot(MODEL_MATRIX[3].xyz, vec3(3.71, 2.13, 5.37)));
	own = vec2(mod(TIME * 24.0 + chance * 32.0, 32.0), step(0.5, fract(chance * 7.0)));
}

float moment(float which, vec2 uv) {
	return texture(fire, (vec2(mod(which, 8.0), floor(which / 8.0)) + uv) / vec2(8.0, 4.0)).r;
}

void fragment() {
	vec2 uv = vec2(mix(UV.x, 1.0 - UV.x, own.y), UV.y);
	float now = floor(own.x);
	float heat = mix(moment(now, uv), moment(mod(now + 1.0, 32.0), uv), own.x - now);
	vec2 p = vec2(UV.x - 0.5, 1.0 - UV.y);
	heat *= smoothstep(0.02, 0.30, p.y - 1.6 * p.x * p.x); // its foot is round and thin
	float body = smoothstep(0.03, 0.40, heat);
	vec3 color = mix(vec3(0.80, 0.13, 0.01), vec3(1.0, 0.47, 0.06), smoothstep(0.05, 0.50, heat));
	color = mix(color, vec3(1.0, 0.88, 0.50), smoothstep(0.45, 1.0, heat));
	vec2 q = p - vec2(0.0, 0.32);
	float light = 0.26 * exp(-13.0 * dot(q, q)) * smoothstep(0.5, 0.3, abs(p.x)); // on the wall
	ALBEDO = color * body + vec3(1.0, 0.42, 0.10) * light;
	vec2 wall = (p - vec2(0.0, 0.42)) * vec2(2.6, 1.7);
	ALPHA = max(0.9 * body, soot * smoothstep(1.0, 0.1, length(wall)));
}
