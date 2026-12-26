shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, blend_premul_alpha;
// Everything short-lived that faces the camera. A particle tells its own age, so no ramps are needed.
// Light is added to what is behind it, dust and leaves cover it: ALPHA is only how much they cover.

uniform int shape; // 0 ember, 1 dust, 2 burst, 3 ball of light, 4 leaf, 5 feather
uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // dust: 16 moments of its life. Else noise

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

vec4 moment(float which, vec2 uv) {
	return texture(picture, (vec2(mod(which, 4.0), floor(which / 4.0)) + uv) / 4.0);
}

void fragment() {
	vec2 p = (UV - 0.5) * vec2(2.0, -2.0);
	float d = length(p);
	float cover = 0.0;
	vec3 light = vec3(0.0);
	if (shape == 0) {
		light = color.rgb * 0.8 * exp(-9.0 * d * d) + core.rgb * exp(-60.0 * d * d);
	} else if (shape == 1) {
		float now = pow(age, 0.65) * 15.0; // dense for a moment only
		vec2 at = seed > 3.14159 ? vec2(1.0 - UV.x, UV.y) : UV; // not all alike
		vec4 cloud = mix(moment(floor(now), at), moment(min(floor(now) + 1.0, 15.0), at), fract(now));
		cover = cloud.a * color.a;
		light = cloud.rgb * color.rgb * cover;
	} else if (shape == 2) {
		float left = 1.0 - age;
		float far = 0.85 * (1.0 - left * left * left);
		float rays = texture(picture, vec2(atan(p.y, p.x) * 0.3183 + seed, 0.25 * d - 0.3 * age)).b;
		float ring = exp(-pow((d - far) / 0.09, 2.0)) * left * (0.4 + 0.8 * rays);
		float flash = exp(-d * d * (5.0 + 40.0 * age)) * left;
		light = color.rgb * (0.7 * ring + 2.2 * pow(rays, 3.0) * exp(-4.5 * d) * left) + core.rgb * 1.2 * flash;
	} else if (shape == 3) {
		float swirl = texture(picture, p * 0.10 + vec2(0.31, 0.17) * TIME).b + texture(picture, p.yx * 0.13 - vec2(0.23, 0.29) * TIME).b;
		light = core.rgb * 1.1 * exp(-22.0 * d * d) + color.rgb * exp(-5.0 * d * d) * (0.15 + 0.85 * swirl);
	} else {
		float wide = (shape == 4 ? 0.42 : 0.24) * sqrt(max(1.0 - p.y * p.y, 0.0)) * (1.0 - 0.35 * p.y);
		float barbs = shape == 5 ? 0.12 * step(0.55, fract(p.y * 5.0 - 3.0 * abs(p.x))) : 0.0;
		float edge = abs(p.x) - wide * (1.0 - barbs);
		cover = smoothstep(fwidth(edge), 0.0, edge) * smoothstep(1.0, 0.7, age);
		float rib = smoothstep(0.05, 0.0, abs(p.x));
		light = mix(color.rgb, core.rgb, max(0.7 * rib, 0.45 * step(0.0, p.x))) * (0.75 + 0.3 * p.y) * cover;
	}
	light *= shape == 1 || shape >= 4 ? 1.0 : smoothstep(1.0, 0.75, d);
	ALPHA = cover;
	ALBEDO = light;
}
