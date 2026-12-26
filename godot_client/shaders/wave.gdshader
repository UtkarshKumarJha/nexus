shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, blend_add;
// Light that runs outwards over the ground. The particle that carries it tells its age.

uniform vec4 color : source_color = vec4(1.0);
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // blue: noise

varying float age; // 0 to 1

void vertex() { age = INSTANCE_CUSTOM.y; }

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float d = length(p);
	float left = 1.0 - age;
	float far = 0.92 * (1.0 - left * left * left);
	float threads = texture(picture, vec2(atan(p.y, p.x) * 0.3183, 0.3 * d - 0.4 * age)).b;
	float front = smoothstep(far + 0.03, far, d) * exp(-(far - d) * mix(14.0, 5.0, threads));
	ALBEDO = color.rgb * color.rgb * front * left * (0.45 + 0.9 * threads) + color.rgb * exp(-pow((d - far) / 0.02, 2.0)) * left * left;
}
