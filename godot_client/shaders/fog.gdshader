shader_type spatial;
render_mode unshaded, shadows_disabled, depth_draw_never, depth_test_disabled;
// Dark mist that drifts over everything nobody of the own team sees, also over walls and trees.

uniform sampler2D unseen : filter_linear, repeat_disable; // alpha: 1 where nobody looks
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable; // blue and alpha: noise
uniform vec2 room; // size of the map. Beyond it, the mist is as thick as at the edge

varying vec2 spot;

void vertex() { spot = VERTEX.xz; }

void fragment() {
	float thick = smoothstep(0.05, 0.95, texture(unseen, spot / room + 0.5).a);
	float mist = 0.6 * texture(pattern, spot * 0.017 + vec2(0.006, 0.003) * TIME).b + 0.4 * texture(pattern, spot * 0.041 - vec2(0.004, 0.009) * TIME).a;
	mist = smoothstep(0.35, 0.72, mist);
	ALBEDO = mix(vec3(0.012, 0.022, 0.045), vec3(0.13, 0.17, 0.23), mist * 0.7);
	ALPHA = thick * (0.60 + 0.12 * mist);
}
