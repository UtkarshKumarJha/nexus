shader_type spatial;
render_mode unshaded, shadows_disabled, blend_mul, depth_draw_never, skip_vertex_transform, cull_disabled;
stencil_mode read, write, compare_not_equal, 1; // each spot gets dark once, however many figures stand around it
// The shadow of a figure: sharp at its feet, and softer the further away it falls. This is a sheet on the
// ground that asks around each pixel how much of what shade.gdshader left there is shadow.

#include "res://shaders/person.gdshaderinc"
#include "res://shaders/marked.gdshaderinc"

uniform sampler2D notes : filter_linear, repeat_disable; // red: sun on the ground
uniform sampler2D drawn : hint_screen_texture, filter_nearest, repeat_disable;
uniform vec3 to_sun = vec3(-0.62, 0.86, 0.5);

varying float away; // world units from the feet
varying flat float pixels; // of one world unit

void vertex() {
	vec2 along = -to_sun.xz / to_sun.y;
	float high = 3.2 * length(MODEL_MATRIX[1].xyz);
	vec3 feet = MODEL_MATRIX[3].xyz;
	vec2 way = normalize(along);
	away = mix(-0.25 * high, length(along) * high + 0.5, UV.x);
	vec2 at = feet.xz + along * max(feet.y, 0.0) + way * away + vec2(-way.y, way.x) * (UV.y - 0.5) * 0.85 * high;
	UV = on_picture(vec3(at.x, 0.0, at.y));
	VERTEX = (VIEW_MATRIX * vec4(at.x, 0.03, at.y, 1.0)).xyz;
	pixels = 0.5 * VIEWPORT_SIZE.y * PROJECTION_MATRIX[1][1];
}

const vec2 AROUND[12] = vec2[](
	vec2(0.92, 0.30), vec2(-0.30, 0.92), vec2(-0.92, -0.30), vec2(0.30, -0.92),
	vec2(0.60, 0.60), vec2(-0.60, 0.60), vec2(-0.60, -0.60), vec2(0.60, -0.60),
	vec2(0.42, 0.0), vec2(0.0, 0.42), vec2(-0.42, 0.0), vec2(0.0, -0.42)
);

// How dark it is there, and whether anybody can know: a figure may stand before it.
vec2 look(vec2 at) {
	vec3 found = texelFetch(drawn, ivec2(at), 0).rgb;
	bool shade = found.g > 0.98 && found.b < 0.02;
	return vec2(shade ? 1.0 - found.r : 0.0, 1.0 - is_figure(found));
}

void fragment() {
	float wide = pixels * mix(0.02, 0.09, clamp(away / 3.0, 0.0, 1.0)) + 0.7;
	vec2 sum = look(FRAGCOORD.xy);
	for (int i = 0; i < 4; i++) sum += look(FRAGCOORD.xy + wide * AROUND[i]);
	if (sum.x == 0.0) discard; // most of the sheet
	for (int i = 4; i < 12; i++) sum += look(FRAGCOORD.xy + wide * AROUND[i]);
	float dark = sum.x / max(sum.y, 1.0);
	ALBEDO = mix(vec3(1.0), mix(vec3(0.92), vec3(0.40, 0.44, 0.56), texture(notes, UV).r), dark); // little to take away in the shade
}
