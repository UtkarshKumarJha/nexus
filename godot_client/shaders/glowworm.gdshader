shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_add;
// Glow-worms that come out when the sun is low. Every one finds its own way from the time alone.

global uniform float dusk;

varying flat float light;

void vertex() {
	float own = fract(float(INSTANCE_ID) * 0.618034);
	float time = TIME * (0.5 + 0.4 * own) + 40.0 * own;
	vec3 at = MODEL_MATRIX[3].xyz + vec3(1.3 * sin(0.7 * time) + 0.5 * sin(1.9 * time), 0.5 + 0.35 * sin(1.1 * time + 2.0), 1.3 * cos(0.6 * time) + 0.4 * sin(2.3 * time));
	light = smoothstep(0.35 + 0.4 * own, 0.6 + 0.4 * own, dusk) * smoothstep(-0.2, 0.7, sin(2.2 * time)); // it goes on and off
	MODELVIEW_MATRIX = VIEW_MATRIX;
	VERTEX = at + (INV_VIEW_MATRIX[0].xyz * VERTEX.x + INV_VIEW_MATRIX[1].xyz * VERTEX.y) * 0.8 * step(0.01, light);
}

void fragment() {
	float r = 2.0 * length(UV - 0.5);
	ALBEDO = light * (vec3(0.55, 0.80, 0.22) * 0.5 * pow(max(1.0 - r, 0.0), 2.0) + vec3(1.0, 1.0, 0.65) * smoothstep(0.24, 0.10, r));
}
