shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// Leaves that come loose in the treetops, sail down with the wind, lie for a moment and are gone.
// Every leaf finds its own way from the time alone, so nobody has to move them.

#include "person.gdshaderinc"
#include "hour.gdshaderinc"

uniform sampler2D notes : filter_linear, repeat_disable, hint_default_white; // red: sun on the ground
const vec2 WIND = vec2(-0.34, -0.94); // on the ground, the way the shadows of the clouds go

varying flat vec3 color;

void vertex() {
	float own = INSTANCE_CUSTOM.x;
	float time = TIME / mix(8.0, 13.0, INSTANCE_CUSTOM.y) + own;
	float luck = fract(sin(floor(time) * 12.9898 + own * 78.233) * 43758.5453); // another way each time
	float age = fract(time);
	float fall = min(age / 0.75, 1.0);
	vec3 at = MODEL_MATRIX[3].xyz;
	at.y = at.y * (1.0 - fall) + 0.05;
	at.xz += WIND * fall * (3.0 + 4.0 * luck);
	at.xz += vec2(cos(luck * 6.28), sin(luck * 6.28)) * 0.55 * sin(fall * 14.0) * (1.0 - fall);
	float size = INSTANCE_CUSTOM.w * smoothstep(0.0, 0.04, age) * smoothstep(1.0, 0.93, age);
	float turn = 6.28 * luck + 5.0 * fall;
	vec3 right = INV_VIEW_MATRIX[0].xyz * cos(turn) + INV_VIEW_MATRIX[1].xyz * sin(turn);
	vec3 up = INV_VIEW_MATRIX[1].xyz * cos(turn) - INV_VIEW_MATRIX[0].xyz * sin(turn);
	at += (right * VERTEX.x * (0.3 + 0.7 * abs(cos(own * 6.28 + 11.0 * fall))) + up * VERTEX.y) * size;
	MODELVIEW_MATRIX = VIEW_MATRIX;
	VERTEX = at;
	float autumn = INSTANCE_CUSTOM.z;
	color = mix(mix(vec3(0.30, 0.44, 0.12), vec3(0.56, 0.62, 0.22), luck), mix(vec3(0.66, 0.24, 0.07), vec3(0.88, 0.56, 0.16), luck), autumn);
	float sun = textureLod(notes, on_picture(at), 0.0).r;
	color = at_this_hour(min(color * mix(0.55, 1.1, sun), 0.76), sun, textureLod(lamps, on_picture(at), 0.0).rgb, NIGHT_LAND);
}

void fragment() {
	vec2 p = (UV - 0.5) * vec2(2.0, -2.0);
	float edge = abs(p.x) - 0.5 * sqrt(max(1.0 - p.y * p.y, 0.0)) * (1.0 - 0.35 * p.y);
	ALPHA = smoothstep(fwidth(edge), 0.0, edge);
	ALBEDO = color * (p.x > 0.0 ? 1.15 : 0.9);
}
