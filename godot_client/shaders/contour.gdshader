shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_never;
// Takes the steps out of a character without MSAA, which would treat every pixel of the screen: those of
// its outline in a rim of one pixel around it, and those between its parts on the body itself. A breath
// of shade sets it off from the ground.

#include "res://shaders/person.gdshaderinc"
#include "res://shaders/marked.gdshaderinc"

uniform sampler2D drawn : hint_screen_texture, filter_nearest, repeat_disable; // all that is solid, but not yet the ground
uniform sampler2D between : hint_screen_texture, filter_linear, repeat_disable; // the same

// This is drawn on the hull of the body (see import_body.gd), which is only roughly its shape, so it reaches a bit further.
const float ROUGH = 0.05;

void vertex() {
	TAKE_POSE
	vec3 at = blown(VERTEX, COLOR.a, MODEL_MATRIX[3].x, TIME) + ROUGH * NORMAL;
	vec2 aside = (MODELVIEW_NORMAL_MATRIX * NORMAL).xy;
	vec4 seen = MODELVIEW_MATRIX * vec4(at, 1.0);
	seen.z += 0.08; // before the body, so it covers that too
	POSITION = PROJECTION_MATRIX * seen;
	POSITION.xy += aside / max(length(aside), 0.001) * 4.0 / VIEWPORT_SIZE;
#ifdef RANKS
	if (gone > 0.0) POSITION = vec4(2.0, 2.0, 2.0, 1.0); // outside of the picture
#endif
}

const int FAR = 8;
const float SHADE = 0.12; // what is left of it where the figure covers nothing

// A pixel of the picture, and in w whether it belongs to a figure.
vec4 pixel(ivec2 at) {
	vec3 found = texelFetch(drawn, at, 0).rgb;
	return vec4(found, is_figure(found));
}

// How far it is to where the edge beside `at` ends, and whether the figure comes nearer there.
vec2 end_of(ivec2 at, ivec2 figure, ivec2 way) {
	for (int i = 1; i <= FAR; i++) {
		if (pixel(at + i * way).a > 0.5) {
			return vec2(float(i) - 0.5, 1.0);
		}
		if (pixel(at + i * way + figure).a < 0.5) {
			return vec2(float(i) - 0.5, 0.0);
		}
	}
	return vec2(float(FAR), 0.0);
}

// How much of a pixel the figure beside it would cover if it had a straight edge instead of steps.
float covered(ivec2 at, ivec2 figure) {
	vec2 one = end_of(at, figure, figure.yx);
	vec2 two = end_of(at, figure, -figure.yx);
	float share = one.x / (one.x + two.x);
	return one.y * two.y > 0.5 ? abs(2.0 * share - 1.0) : mix(one.y, two.y, share);
}

const vec3 BRIGHT = vec3(0.3, 0.6, 0.1);

// A pixel of the body, mixed with others along the edge that runs through it.
vec4 evened(ivec2 at, vec3 own) {
	vec4 a = pixel(at + ivec2(-1, -1)), b = pixel(at + ivec2(1, -1)), c = pixel(at + ivec2(-1, 1)), d = pixel(at + ivec2(1, 1));
	vec4 light = vec4(dot(a.rgb, BRIGHT), dot(b.rgb, BRIGHT), dot(c.rgb, BRIGHT), dot(d.rgb, BRIGHT));
	float middle = dot(own, BRIGHT);
	float low = min(middle, min(min(light.x, light.y), min(light.z, light.w)));
	float high = max(middle, max(max(light.x, light.y), max(light.z, light.w)));
	if (high - low < 0.06 || a.a * b.a * c.a * d.a < 0.5) return vec4(0.0);
	vec2 way = vec2(light.z + light.w - light.x - light.y, light.x + light.z - light.y - light.w);
	way = clamp(way / (min(abs(way.x), abs(way.y)) + 0.03 * (light.x + light.y + light.z + light.w)), -4.0, 4.0);
	vec2 here = vec2(at) + 0.5;
	if (pixel(ivec2(here - 0.5 * way)).a * pixel(ivec2(here + 0.5 * way)).a < 0.5) return vec4(0.0);
	vec2 one = 1.0 / vec2(textureSize(between, 0));
	vec3 near = 0.5 * (textureLod(between, (here - way / 6.0) * one, 0.0).rgb + textureLod(between, (here + way / 6.0) * one, 0.0).rgb);
	vec3 far = 0.5 * near + 0.25 * (textureLod(between, (here - 0.5 * way) * one, 0.0).rgb + textureLod(between, (here + 0.5 * way) * one, 0.0).rgb);
	float found = dot(far, BRIGHT);
	if (found < low || found > high) far = near;
	return vec4(clamp(far, min(own, min(min(a.rgb, b.rgb), min(c.rgb, d.rgb))), max(own, max(max(a.rgb, b.rgb), max(c.rgb, d.rgb)))), 1.0); // nothing from beside the body
}

void fragment() {
	ivec2 at = ivec2(FRAGCOORD.xy);
	vec4 own = pixel(at);
	if (own.a > 0.5) {
		vec4 even = evened(at, own.rgb);
		if (even.a == 0.0) discard;
		ALPHA = 1.0;
		ALBEDO = even.rgb;
	} else {
		float cover = 0.0;
		vec3 color = vec3(0.0);
		for (int i = 0; i < 4; i++) {
			ivec2 figure = ivec2[](ivec2(0, 1), ivec2(0, -1), ivec2(1, 0), ivec2(-1, 0))[i];
			vec4 beside = pixel(at + figure);
			if (beside.a > 0.5) {
				float share = covered(at, figure);
				color += share * beside.rgb;
				cover += share;
			}
		}
		if (cover == 0.0) discard;
		color /= cover;
		cover = min(cover, 1.0);
		ALPHA = 1.0 - (1.0 - cover) * (1.0 - SHADE);
		ALBEDO = color * cover / max(ALPHA, 0.001);
	}
}
