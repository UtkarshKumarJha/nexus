// The painted world. What the file asks for more than one look at the picture is only done where it
// shows: in water, in fallen buildings, and in fields where something hides units.

#include "res://shaders/hour.gdshaderinc"

uniform sampler2D world : filter_linear_mipmap, repeat_disable;
uniform vec2 size; // of the picture, in world units
uniform sampler2D notes : filter_linear, repeat_disable; // sun, wind, water, and how much of that falls: see art/finish.py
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
uniform float worn = 0.0; // share of its health that is gone
#endif

const float HIGHEST = 12.0;
const float PITCH = 0.87;
const vec3 CALM = vec3(0.83, 0.84, 0.86); // brightness, a little cooler than people
const float DETAIL = 0.65;

vec3 flowing(vec2 uv, float water, float falls, float sun, vec2 right, vec2 down) {
	// Two copies of the picture slide downstream, and each is faded out before it jumps back.
	vec2 way = mix(vec2(0.35, 0.27) * 0.55, vec2(0.02, 0.4), falls) / size;
	float one = fract(TIME * 1.1), two = fract(TIME * 1.1 + 0.5);
	vec3 waves = mix(textureGrad(world, uv - way * (one - 0.5), right, down).rgb, textureGrad(world, uv - way * (two - 0.5), right, down).rgb, abs(1.0 - 2.0 * one));
	vec2 p = uv * size;
	if (falls > 0.0) { // strands of foam rush down, some faster than others
		float strand = 0.6 * texture(pattern, vec2(p.x * 0.31, p.y * 0.050 - 0.105 * TIME)).a + 0.4 * texture(pattern, vec2(p.x * 0.83 + 0.4, p.y * 0.085 - 0.190 * TIME)).b;
		waves = mix(waves, waves * (0.55 + 0.9 * strand) + 0.55 * (0.4 + 0.6 * sun) * smoothstep(0.52, 0.80, strand), falls);
	}
	if (falls > 0.99) return waves;
	// The river: its depth is the same picture without detail, and of its waves mostly the light ones stay.
	vec3 deep = textureGrad(world, uv, right * 11.0, down * 11.0).rgb;
	vec3 crest = waves - deep;
	vec2 q = vec2(dot(p, vec2(0.79, 0.61)), dot(p, vec2(-0.61, 0.79))); // along the river and across
	vec2 bend = texture(pattern, q * vec2(0.021, 0.034) - vec2(0.012, 0.0) * TIME).ba - 0.5;
	float a = texture(pattern, q * vec2(0.060, 0.105) - vec2(0.034, 0.004) * TIME + 0.045 * bend).r;
	float b = texture(pattern, q * vec2(0.095, 0.080) - vec2(0.055, -0.006) * TIME - 0.055 * bend.yx + 0.37).r;
	float net = pow(1.0 - 0.5 * (a + b), 2.5) * (0.35 + smoothstep(-0.25, 0.35, bend.x)); // light on the bottom, in lines
	vec3 river = deep * (1.12 + 0.5 * bend.y) + max(crest, 0.0) * 1.2 + min(crest, 0.0) * 0.3;
	river += (0.3 + 0.7 * sun) * vec3(0.09, 0.22, 0.20) * net;
	return mix(waves, river, smoothstep(0.4, 0.9, water) * (1.0 - falls));
}

#ifdef FALLS
// How deep the wall is broken here: wide cracks with narrow ones between them.
float broken(vec2 p) {
	float wide = smoothstep(0.60 - 0.42 * worn, 0.95 - 0.2 * worn, texture(pattern, p * 0.083 + 0.21).b); // they end somewhere
	float large = wide * smoothstep(0.06 + 0.26 * wide, 0.0, texture(pattern, p * 0.075).r);
	float small = wide * smoothstep(0.16, 0.0, texture(pattern, p * 0.21 + 0.4).r);
	return max(large, 0.6 * small);
}

// A wall under fire. It breaks at a few places first. Light comes from the upper left.
vec3 battered(vec3 color, vec2 p, float wall) {
	float bad = wall * smoothstep(0.0, 0.4, worn * 1.2 - 0.15 - 0.8 * texture(pattern, p * 0.037).b);
	if (bad <= 0.0) return color;
	vec2 bent = p + 0.5 * (texture(pattern, p * 0.09).ab - 0.5);
	float deep = broken(bent);
	float edge = broken(bent + vec2(-0.045, -0.06)) - deep; // above zero where the light falls on the far side
	color *= 1.0 - bad * (0.25 * worn + 0.68 * deep);
	return color * (1.0 + bad * clamp(-0.5 * edge, -0.35, 0.0)) + bad * 0.16 * max(edge, 0.0);
}
#endif

vec3 painted(vec2 uv) {
	vec4 note = texture(notes, uv);
	vec2 p = uv * size;
	float gust = sin(TIME * 0.9 + p.x * 0.35 + p.y * 0.22);
	uv += note.g * vec2(gust * 0.045 + 0.018 * sin(TIME * 3.1 + p.x * 2.7 + p.y * 1.9), 0.014 * sin(TIME * 2.3 + p.x * 1.7)) / size;
	vec2 right = dFdx(uv), down = dFdy(uv); // inside the condition they are wrong at its edge
	vec3 color = texture(world, uv).rgb;
	// A calm floor: its joints and blades of grass must not shout louder than those who walk on it.
	float most = max(color.r, max(color.g, color.b));
	float glows = smoothstep(0.50, 0.80, most) * smoothstep(0.25, 0.50, most - min(color.r, min(color.g, color.b)));
	vec3 floor_color = mix(CALM, vec3(1.0), 0.7 * min(2.0 * dusk, 1.0)) * mix(textureGrad(world, uv, right * 7.0, down * 7.0).rgb, color, DETAIL);
	color = mix(floor_color, color, glows); // crystals, embers and flowers keep their light
	if (note.b > 0.15) color = mix(color, flowing(uv, note.b, smoothstep(0.4, 0.9, note.a), note.r, right, down), smoothstep(0.15, 0.6, note.b));
	// Shadows of clouds drift over the land.
	color *= 1.0 - 0.20 * smoothstep(0.50, 0.68, texture(pattern, p * 0.0075 + vec2(0.0035, 0.002) * TIME).b);
	return at_this_hour(color, note.r, texture(lamps, uv).rgb, NIGHT_LAND);
}
