shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, blend_premul_alpha;
// Everything short-lived that faces the camera, but for dust, which has a shader of its own.
// Light is added to what is behind it, leaves cover it: ALPHA is how much of that they take away.

#include "res://shaders/spark.gdshaderinc"

uniform vec4 core : source_color = vec4(1.0);
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // noise

void fragment() {
	vec2 p = (UV - 0.5) * vec2(2.0, -2.0);
	float d = length(p);
	float cover = 0.0;
	vec3 light = vec3(0.0);
	if (shape == 0) {
		light = color.rgb * 0.8 * exp(-9.0 * d * d) + core.rgb * exp(-60.0 * d * d);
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
	if (shape < 4) {
		light *= smoothstep(1.0, 0.75, d);
		cover = 0.8 * min(max(light.r, max(light.g, light.b)), 1.0); // many at one place keep their colour and never turn white
	}
	ALPHA = cover;
	ALBEDO = light;
}
