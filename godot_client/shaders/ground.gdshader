shader_type spatial;
// Meadow, paved lanes, stone squares and a stream, all from world coordinates.

#include "res://shaders/vivid.gdshaderinc"

uniform sampler2D plan : filter_linear, repeat_disable; // red: lane, green: stone square
uniform sampler2D pattern : filter_linear_mipmap_anisotropic, repeat_enable; // see assets/README.md
uniform sampler2D river : filter_linear, repeat_disable; // its middle, a pixel for each unit of z
uniform float river_half;
uniform vec2 half_size;

varying vec3 spot;

// The pattern is 16 stones wide, and repeats.
float noise(vec2 p) { return texture(pattern, p / 16.0).b; }

// x: how near to the gap between stones, y: a number for each stone
vec2 stones(vec2 p) { return texture(pattern, p / 16.0).rg * vec2(0.5, 1.0); }

void vertex() { spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec2 p = spot.xz;
	float rough = noise(p * 1.3) * 0.65 + noise(p * 4.1) * 0.35;
	float shine = 0.95;

	float middle = texture(river, vec2(p.y / float(textureSize(river, 0).x) + 0.5, 0.5)).r;
	float across = abs(p.x - middle) - river_half + (rough - 0.5) * 0.7; // to the bank
	float water = smoothstep(0.05, -0.1, across);

	vec2 plan_here = texture(plan, (p + half_size) / (2.0 * half_size)).rg;
	float inside = step(abs(p.x), half_size.x) * step(abs(p.y), half_size.y);
	float lane = (plan_here.r + (rough - 0.5) * 0.24) * inside;
	float square = plan_here.g * inside;
	float paved = smoothstep(0.46, 0.52, lane);
	float plated = smoothstep(0.45, 0.52, square);
	water *= 1.0 - max(smoothstep(0.38, 0.44, lane), smoothstep(0.45, 0.5, square));

	// Only what shows is worked out: this covers most of the picture, in every frame.
	vec3 color = vec3(0.0);
	if (max(paved, max(plated, water)) < 1.0) {
		float patches = noise(p * 0.16) * 0.6 + noise(p * 0.55 + 9.0) * 0.4;
		color = mix(vec3(0.06, 0.16, 0.05), vec3(0.17, 0.29, 0.07), patches);
		color *= 0.86 + 0.28 * noise(p * 7.0);
		color = mix(color, vec3(0.38, 0.31, 0.19), smoothstep(0.8, 0.2, across));
		color = mix(color, vec3(0.27, 0.20, 0.12), smoothstep(0.36, 0.44, lane));
	}
	if (paved > 0.0 && plated < 1.0) {
		vec2 stone = stones(p * 1.45);
		vec3 slab = mix(vec3(0.25, 0.235, 0.21), vec3(0.37, 0.34, 0.29), stone.y);
		slab *= 0.62 + 0.38 * smoothstep(0.02, 0.2, stone.x);
		slab = mix(vec3(0.16, 0.13, 0.09), slab, smoothstep(0.02, 0.09, stone.x));
		slab = mix(slab, vec3(0.20, 0.27, 0.10), 0.55 * smoothstep(0.62, 0.8, noise(p * 0.8 + 30.0)));
		color = mix(color, slab, paved);
	}
	if (plated > 0.0) {
		vec2 big = stones(p * 0.85 + 40.0);
		vec3 plate = mix(vec3(0.29, 0.30, 0.32), vec3(0.41, 0.41, 0.41), big.y);
		color = mix(color, plate * (0.6 + 0.4 * smoothstep(0.0, 0.12, big.x)), plated);
	}
	if (water > 0.0) {
		float ripple = noise(vec2(p.x * 2.2, p.y * 1.3 - TIME * 0.9)) * 0.6 + noise(vec2(p.x * 5.0, p.y * 3.0 - TIME * 1.7)) * 0.4;
		vec3 wet = mix(vec3(0.03, 0.20, 0.27), vec3(0.09, 0.42, 0.47), ripple);
		wet += vec3(0.75, 0.9, 0.9) * smoothstep(0.74, 0.8, ripple) * 0.5;
		wet = mix(wet, vec3(0.7, 0.88, 0.88), 0.6 * smoothstep(-0.3, -0.08, across));
		color = mix(color, wet, water);
		shine = mix(shine, 0.18, water);
	}

	ALBEDO = vivid(color);
	ROUGHNESS = shine;
	SPECULAR = 0.3;
}
