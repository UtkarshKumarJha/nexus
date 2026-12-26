shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled;
// A column of smoke that leans with the wind. Every puff finds its own way from the time alone.

uniform sampler2D picture : filter_linear_mipmap; // 16 moments in the life of a puff

varying flat float age; // 0 to 1

void vertex() {
	float own = fract(float(INSTANCE_ID) * 0.618034);
	age = fract(TIME / 3.6 + own);
	float size = mix(1.1, 3.4, sqrt(age));
	float sway = 0.35 * sin(6.28 * own + 2.0 * age);
	vec3 at = MODEL_MATRIX[3].xyz + vec3(-0.34, 0.0, -0.94) * (1.8 * age * age) + vec3(sway, 4.6 * age, sway);
	MODELVIEW_MATRIX = VIEW_MATRIX;
	VERTEX = at + (INV_VIEW_MATRIX[0].xyz * VERTEX.x + INV_VIEW_MATRIX[1].xyz * VERTEX.y) * size;
}

vec4 moment(float which, vec2 uv) {
	return texture(picture, (vec2(mod(which, 4.0), floor(which / 4.0)) + uv) / 4.0);
}

void fragment() {
	float now = age * 15.0;
	vec4 cloud = mix(moment(floor(now), UV), moment(min(floor(now) + 1.0, 15.0), UV), fract(now));
	ALBEDO = cloud.rgb * mix(vec3(0.20, 0.17, 0.16), vec3(0.42, 0.42, 0.44), age); // black above the fire
	ALPHA = cloud.a * 0.75 * smoothstep(0.0, 0.12, age) * smoothstep(1.0, 0.5, age);
}
