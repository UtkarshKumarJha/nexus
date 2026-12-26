shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_add;
// The circle below a hero on the way home. Signs turn in it, and its rim fills like a clock.

uniform vec4 color : source_color = vec4(1.0);
uniform float done = 0.0; // 0 to 1

float line(float off, float wide) {
	return smoothstep(wide + fwidth(off) + 0.004, wide, abs(off));
}

float triangle(vec2 p, float turn) {
	float a = atan(p.y, p.x) + turn;
	return cos(floor(0.5 + a / (TAU / 3.0)) * (TAU / 3.0) - a) * length(p) - 0.27;
}

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float d = length(p);
	float turn = atan(p.y, p.x) / TAU;
	float drawn = max(line(d - 0.94, 0.012), line(d - 0.57, 0.008));
	drawn = max(drawn, line(d - 0.86, 0.035) * step(fract(turn + 0.25), done));
	drawn = max(drawn, 0.7 * max(line(triangle(p, 0.5 * TIME), 0.008), line(triangle(p, 0.5 * TIME + PI), 0.008)) * step(d, 0.57));
	float place = fract(turn + 0.04 * TIME) * 14.0;
	vec2 cell = floor(vec2(fract(place) * 5.0, (d - 0.61) / 0.05)); // each sign is 3 by 3 dots
	float sign_there = step(1.0, cell.x) * step(cell.x, 3.0) * step(0.0, cell.y) * step(cell.y, 2.0);
	drawn = max(drawn, sign_there * step(0.42, fract(sin(dot(vec3(floor(place), cell), vec3(12.99, 78.23, 37.72))) * 43758.55)));
	float glow = 0.24 * exp(-3.0 * d) * (0.4 + done) + 0.18 * exp(-14.0 * abs(d - 0.94));
	ALBEDO = (color.rgb * (0.9 * drawn + glow) + vec3(0.35 * drawn * done)) * smoothstep(1.0, 0.97, d);
}
