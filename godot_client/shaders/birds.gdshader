shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// Cranes that cross the valley now and then by day, and their shadows on the ground. The time alone
// says where they are, so nothing has to move them.

const float EVERY = 27.0; // seconds from flock to flock
const float FAST = 7.0;
const float HIGH = 8.0;

uniform vec3 to_sun = vec3(-0.62, 0.86, 0.5);
uniform int flock = 7; // whoever comes after that is a shadow

varying flat float shadow;
varying float shade;

void vertex() {
	int bird = INSTANCE_ID % flock;
	shadow = float(INSTANCE_ID / flock);
	float which = floor(TIME / EVERY);
	float since = TIME - which * EVERY;
	vec2 luck = fract(sin(vec2(which + 1.0, which + 57.0) * vec2(12.9898, 78.233)) * 43758.5453);
	float own = fract(float(bird) * 0.618034);

	float beat = 7.0 * TIME + 5.0 * own;
	float flap = mix(0.12, 0.55 * sin(beat), smoothstep(-0.5, 0.3, sin(0.9 * TIME + 4.0 * own))); // between strokes they glide
	float span = abs(VERTEX.x);
	vec3 at = 0.8 * vec3(VERTEX.x * (1.0 - 0.15 * abs(flap)), span * flap, VERTEX.z);
	shade = 1.0 - 0.35 * max(sign(VERTEX.x) * flap, 0.0) * step(0.01, span);

	float row = float((bird + 1) / 2);
	at.x += (float(bird % 2) * 2.0 - 1.0) * row * 1.15 + 0.35 * sin(0.7 * TIME + 9.0 * own) + mix(-12.0, 12.0, luck.y);
	at.z += FAST * (since - 0.5 * EVERY) - 1.05 * row + 0.3 * sin(0.5 * TIME + 7.0 * own);
	at.y += HIGH + 0.3 * sin(1.1 * TIME + 6.0 * own);
	float way = 6.2832 * luck.x;
	at.xz = mat2(vec2(cos(way), sin(way)), vec2(-sin(way), cos(way))) * at.xz;
	if (shadow > 0.5) {
		at.xz -= to_sun.xz / to_sun.y * at.y;
		at.y = 0.05;
	}
	VERTEX = (VIEW_MATRIX * vec4(at, 1.0)).xyz;
	MODELVIEW_MATRIX = mat4(1.0);
	UV.x = span;
}

void fragment() {
	vec3 feathers = mix(vec3(0.93, 0.90, 0.84), vec3(0.10, 0.10, 0.13), smoothstep(0.62, 0.72, UV.x)); // black tips
	ALBEDO = mix(shade * feathers, vec3(0.03, 0.04, 0.08), shadow);
	ALPHA = mix(1.0, 0.38, shadow);
}
