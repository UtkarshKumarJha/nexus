// How everything short-lived turns to the camera. A particle tells its own age, so no ramps are needed.

// The shapes: 0 ember, 1 dust, 2 burst, 3 ball of light, 4 leaf, 5 feather
#ifdef SWARM
#include "res://shaders/swarm.gdshaderinc"
varying flat int shape;
varying flat vec4 color;
varying flat vec4 core;
#else
uniform int shape;
uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);
#endif

varying float age; // 0 to 1
varying float seed;

void vertex() {
#ifdef SWARM
	Grain g = grain(MODEL_MATRIX, INSTANCE_CUSTOM);
	shape = int(INSTANCE_CUSTOM.x);
	color = COLOR;
	core = vec4(mix(COLOR.rgb, vec3(1.0), shape >= 4 ? 0.3 : 0.8), 1.0);
	age = g.age;
	seed = INSTANCE_CUSTOM.z * 6.28318;
	float size = g.size * (shape == 0 ? 1.0 - age : 1.0);
	float angle = g.angle;
	vec3 at = g.at;
#else
	age = INSTANCE_CUSTOM.y;
	seed = fract(sin(float(INSTANCE_ID) * 12.9898) * 43758.5453) * 6.28318;
	float size = length(MODEL_MATRIX[0].xyz);
	float angle = INSTANCE_CUSTOM.x;
	vec3 at = MODEL_MATRIX[3].xyz;
#endif
	float c = cos(angle);
	float s = sin(angle);
	vec3 right = (INV_VIEW_MATRIX[0].xyz * c + INV_VIEW_MATRIX[1].xyz * s) * size;
	vec3 up = (INV_VIEW_MATRIX[1].xyz * c - INV_VIEW_MATRIX[0].xyz * s) * size;
	if (shape >= 4) { // it tumbles while it sails
		right *= 0.25 + 0.75 * abs(cos(seed + 5.0 * age));
		up *= 0.55 + 0.45 * abs(sin(1.7 * seed + 4.0 * age));
	}
	VERTEX.z += abs(VERTEX.y) * 0.9; // so far to the front that the ground does not cut it off
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(right, 0.0), vec4(up, 0.0), vec4(INV_VIEW_MATRIX[2].xyz * size, 0.0), vec4(at, 1.0));
}
