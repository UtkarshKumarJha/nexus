// How everything short-lived turns to the camera. A particle tells its own age, so no ramps are needed.

uniform int shape; // 0 ember, 1 dust, 2 burst, 3 ball of light, 4 leaf, 5 feather
uniform vec4 color : source_color = vec4(1.0);

varying float age; // 0 to 1
varying float seed;

void vertex() {
	age = INSTANCE_CUSTOM.y;
	seed = fract(sin(float(INSTANCE_ID) * 12.9898) * 43758.5453) * 6.28318;
	float size = length(MODEL_MATRIX[0].xyz);
	float c = cos(INSTANCE_CUSTOM.x);
	float s = sin(INSTANCE_CUSTOM.x);
	vec3 right = (INV_VIEW_MATRIX[0].xyz * c + INV_VIEW_MATRIX[1].xyz * s) * size;
	vec3 up = (INV_VIEW_MATRIX[1].xyz * c - INV_VIEW_MATRIX[0].xyz * s) * size;
	if (shape >= 4) { // it tumbles while it sails
		right *= 0.25 + 0.75 * abs(cos(seed + 5.0 * age));
		up *= 0.55 + 0.45 * abs(sin(1.7 * seed + 4.0 * age));
	}
	VERTEX.z += abs(VERTEX.y) * 0.9; // so far to the front that the ground does not cut it off
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(right, 0.0), vec4(up, 0.0), vec4(INV_VIEW_MATRIX[2].xyz * size, 0.0), MODEL_MATRIX[3]);
}
