shader_type spatial;
render_mode unshaded, shadows_disabled, cull_front, depth_draw_never;
// A rim of one pixel around a character. It takes the steps out of its edge without MSAA, which would
// treat every pixel of the screen, and a breath of shade sets it off from the ground.

#include "res://shaders/person.gdshaderinc"
#include "res://shaders/marked.gdshaderinc"

uniform sampler2D drawn : hint_screen_texture, filter_nearest, repeat_disable; // all that is solid, but not yet the flat ground

void vertex() {
	vec3 at = blown(VERTEX, COLOR.a, MODEL_MATRIX[3].x, TIME);
	vec2 aside = (MODELVIEW_NORMAL_MATRIX * NORMAL).xy;
	vec4 seen = MODELVIEW_MATRIX * vec4(at, 1.0);
	// The inner side of cloth (blue) can slip through the outer one when a leg pulls at it. Its line is
	// only wanted around the cloth, so it lies deeper.
	seen.z -= 0.1 * COLOR.b;
	POSITION = PROJECTION_MATRIX * seen;
	POSITION.xy += aside / max(length(aside), 0.001) * 3.0 / VIEWPORT_SIZE;
}

const int FAR = 8;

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

void fragment() {
	ivec2 at = ivec2(FRAGCOORD.xy);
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
	color /= max(cover, 0.001);
	cover = min(cover, 1.0);
	float shade = 0.4 * smoothstep(0.0, 0.6, abs(dot(NORMAL, VIEW)));
	ALPHA = 1.0 - (1.0 - cover) * (1.0 - shade);
	ALBEDO = color * cover / max(ALPHA, 0.001);
}
