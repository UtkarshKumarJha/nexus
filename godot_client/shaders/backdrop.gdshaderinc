// The painted world. What the file asks for more than one look at the picture is only done where it
// shows: in water, in fallen buildings, and in fields where something hides units.

uniform sampler2D world : filter_linear_mipmap, repeat_disable;
uniform vec2 size; // of the picture, in world units
uniform sampler2D notes : filter_linear, repeat_disable; // sun, wind, water: see art/finish.py
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable; // blue and alpha: noise
#ifdef TALL
uniform sampler2D height : filter_linear, repeat_disable;
#endif
#ifdef FALLS
uniform sampler2D ruins : filter_linear_mipmap, repeat_disable;
uniform vec4 ruin_at; // corner and size in the picture
uniform vec2 slot; // its place in the sheet
uniform vec2 sheet; // how many places that has
uniform float fallen = 0.0; // how far it has fallen
#endif

const float HIGHEST = 12.0;
const float PITCH = 0.87;

vec3 flowing(vec2 uv, float water) {
	// Two copies of the picture slide downstream, and each is faded out before it jumps back.
	float falls = smoothstep(0.55, 0.9, water);
	vec2 way = mix(vec2(0.70, 0.54) * 0.55, vec2(0.05, 1.0) * 1.3, falls) / size;
	float time = TIME * mix(0.55, 1.1, falls);
	float one = fract(time), two = fract(time + 0.5);
	vec3 color = mix(texture(world, uv - way * (one - 0.5)).rgb, texture(world, uv - way * (two - 0.5)).rgb, abs(1.0 - 2.0 * one));
	vec2 p = uv * size;
	float ripple = texture(pattern, p * vec2(0.42, 0.30) - vec2(0.16, 0.12) * TIME).b - texture(pattern, p * vec2(0.33, 0.47) - vec2(0.07, 0.15) * TIME + 0.4).b;
	float net = smoothstep(0.045, 0.0, abs(ripple - 0.04)) * (0.5 + ripple * 2.0); // light on the bottom
	return color * (1.0 + 0.35 * (1.0 - falls) * ripple) + (1.0 - falls) * vec3(0.10, 0.20, 0.20) * net;
}

vec3 painted(vec2 uv) {
	vec3 note = texture(notes, uv).rgb;
	vec2 p = uv * size;
	float gust = sin(TIME * 0.9 + p.x * 0.35 + p.y * 0.22);
	uv += note.g * vec2(gust * 0.045 + 0.018 * sin(TIME * 3.1 + p.x * 2.7 + p.y * 1.9), 0.014 * sin(TIME * 2.3 + p.x * 1.7)) / size;
	vec3 color = note.b > 0.08 ? mix(texture(world, uv).rgb, flowing(uv, note.b), smoothstep(0.08, 0.3, note.b)) : texture(world, uv).rgb;
	// Shadows of clouds drift over the land.
	return color * (1.0 - 0.20 * smoothstep(0.50, 0.68, texture(pattern, p * 0.0075 + vec2(0.0035, 0.002) * TIME).b));
}
