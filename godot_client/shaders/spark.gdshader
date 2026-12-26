shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// Everything short-lived that faces the camera, drawn with hard edges like a cartoon. A particle
// tells its own age, so no textures and no ramps are needed.

uniform int shape; // 0 glint, 1 dust, 2 burst, 3 orb
uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);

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
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(right, 0.0), vec4(up, 0.0), vec4(INV_VIEW_MATRIX[2].xyz * size, 0.0), MODEL_MATRIX[3]);
}

void fragment() {
	vec2 p = (UV - 0.5) * vec2(2.0, -2.0);
	float d = length(p);
	float turn = atan(p.y, p.x);
	float soft = fwidth(d) * 1.5;
	if (shape == 0) {
		float star = pow(abs(p.x), 0.62) + pow(abs(p.y), 0.62);
		ALPHA = smoothstep(1.0, 0.86, star);
		ALBEDO = mix(core.rgb, color.rgb, smoothstep(0.3, 0.75, star));
	} else if (shape == 1) {
		// A puff is eaten from one side as it gets old.
		float rim = 0.80 + 0.09 * abs(sin(turn * 2.5 + seed)) - 0.05 * sin(turn * 2.0 - seed);
		vec2 bite = vec2(cos(seed), sin(seed)) * 0.75;
		float eaten = 1.75 * smoothstep(0.35, 1.0, age);
		ALPHA = smoothstep(rim, rim - soft, d) * smoothstep(eaten - soft, eaten, length(p - bite)) * color.a;
		ALBEDO = mix(color.rgb, core.rgb, smoothstep(-0.05, 0.05, p.y - 0.15 * sin(turn * 3.0 + seed)));
	} else if (shape == 2) {
		float out_to = 1.0 - pow(1.0 - age, 3.0);
		float ring = smoothstep(out_to, out_to - soft, d) * smoothstep(out_to - 0.26 * (1.0 - age) - soft, out_to - 0.26 * (1.0 - age), d);
		float rays = 0.25 + 0.75 * pow(abs(cos(turn * 3.5 + seed)), 5.0);
		float flash = smoothstep(rays * (0.2 + out_to), rays * (0.2 + out_to) - 0.12, d) * step(age, 0.45);
		ALPHA = max(0.85 * ring, flash) * smoothstep(1.0, 0.6, age);
		ALBEDO = mix(color.rgb, core.rgb, max(flash * smoothstep(0.55, 0.15, d), 0.35 * (1.0 - age)));
	} else {
		float rim = 0.70 + 0.09 * sin(turn * 5.0 + TIME * 17.0) + 0.05 * sin(turn * 3.0 - TIME * 23.0);
		ALPHA = max(smoothstep(rim, rim - soft, d), 0.4 * smoothstep(1.0, 0.45, d));
		ALBEDO = mix(core.rgb, color.rgb, smoothstep(0.30, 0.44, d + 0.05 * sin(turn * 4.0 - TIME * 13.0)));
	}
}
