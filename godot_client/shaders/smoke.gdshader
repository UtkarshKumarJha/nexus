shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled;
// A column of smoke that leans with the wind. Every puff finds its own way from the time alone.

uniform sampler2D picture : filter_linear_mipmap; // 16 moments in the life of a puff

varying flat float age; // 0 to 1

void vertex() {
	float own = fract(float(INSTANCE_ID) * 0.618034);
	age = fract(TIME / 4.6 + own);
	float size = mix(1.1, 5.6, age);
	float sway = 0.35 * sin(6.28 * own + 2.0 * age);
	vec3 at = MODEL_MATRIX[3].xyz + vec3(-0.34, 0.0, -0.94) * (5.0 * age * age) + vec3(sway, 7.0 * age, sway);
	MODELVIEW_MATRIX = VIEW_MATRIX;
	VERTEX = at + (INV_VIEW_MATRIX[0].xyz * VERTEX.x + INV_VIEW_MATRIX[1].xyz * VERTEX.y) * size;
}

vec4 moment(float which, vec2 uv) {
	return texture(picture, (vec2(mod(which, 4.0), floor(which / 4.0)) + uv) / 4.0);
}

void fragment() {
	float now = age * 15.0;
	vec4 cloud = mix(moment(floor(now), UV), moment(min(floor(now) + 1.0, 15.0), UV), fract(now));
	ALBEDO = cloud.rgb * mix(vec3(0.17, 0.14, 0.13), vec3(0.50, 0.49, 0.51), age); // black above the fire
	ALPHA = cloud.a * 0.92 * smoothstep(0.0, 0.08, age) * smoothstep(1.0, 0.35, age);
}
