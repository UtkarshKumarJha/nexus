shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;
// Arrows and stones that fly: everything whose colours are in its corners. Alpha is how much daylight
// reaches a corner.

#include "res://shaders/daylight.gdshaderinc"

#ifdef SWARM
#include "res://shaders/swarm.gdshaderinc"

// A stone rolls as far as it goes, and sinks into the ground at the end.
void vertex() {
	Grain g = grain(MODEL_MATRIX, INSTANCE_CUSTOM);
	float turn = g.angle + g.far / max(0.5 * g.size, 0.05);
	vec3 side = vec3(g.ahead.z, 0.0, -g.ahead.x);
	mat3 rolled = mat3(side, vec3(0.0, 1.0, 0.0), g.ahead) * mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, cos(turn), sin(turn)), vec3(0.0, -sin(turn), cos(turn)));
	VERTEX = g.at - vec3(0.0, g.size * smoothstep(0.75, 1.0, g.age), 0.0) + rolled * VERTEX * g.size;
	NORMAL = rolled * NORMAL;
	MODELVIEW_MATRIX = VIEW_MATRIX;
	MODELVIEW_NORMAL_MATRIX = mat3(VIEW_MATRIX);
}
#endif

void fragment() {
	ALBEDO = COLOR.rgb;
	EMISSION = COLOR.rgb * daylight((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, NORMAL) * COLOR.a;
	ROUGHNESS = 1.0;
}
