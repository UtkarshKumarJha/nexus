shader_type spatial;
render_mode unshaded, shadows_disabled;
// The heart of a base: molten stone for red, light in deep water for blue. It turns around the crystal.

uniform vec3 deep : source_color;
uniform vec3 color : source_color;
uniform vec3 hot : source_color;
uniform float crust = 0.0; // 1: plates of cooled stone float on it
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable; // red: distance to the edge of a cell, blue and alpha: noise

vec2 turned(vec2 p, float angle) {
	float s = sin(angle), c = cos(angle);
	return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}

// The painting lies at the same height, so this is a bit nearer to the camera.
void vertex() { POSITION = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0) + vec4(0.0, 0.0, 0.25, 0.0)); }

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float r = length(p);
	if (r > 1.0) discard;
	float twist = 2.6 * (1.0 - r);
	vec2 one = turned(p, twist + TIME * 0.22), two = turned(p, 1.6 * twist - TIME * 0.13);
	float slow = texture(pattern, one * 0.11).b, fast = texture(pattern, two * 0.19 + 0.37).a;
	float flow = 0.85 * smoothstep(0.34, 0.80, 0.6 * slow + 0.4 * fast);
	float plate = smoothstep(0.10, 0.55, texture(pattern, one * 0.085 + 0.03 * (fast - 0.5)).r) * smoothstep(0.25, 0.6, r + 0.3 * slow);
	float heat = mix(flow, max(1.0 - plate, 0.25 * flow), crust);
	heat = heat * (0.55 + 0.45 * smoothstep(1.0, 0.75, r)) + 0.55 * exp(-7.0 * r * r) * (0.85 + 0.15 * sin(TIME * 2.0));
	ALBEDO = mix(mix(deep, color, smoothstep(0.05, 0.6, heat)), hot, smoothstep(0.62, 1.15, heat)) * (0.65 + 0.35 * smoothstep(1.0, 0.86, r));
}
