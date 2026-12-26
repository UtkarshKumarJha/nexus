shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;
// Meadow, paved lanes, stone squares and a stream, all from world coordinates. Blue's half of the
// land is cooler and red's is warmer, so a glance tells on whose side a fight is.

#include "res://shaders/daylight.gdshaderinc"

uniform sampler2D plan : filter_linear, repeat_disable; // red: lane, green: stone square, blue: planks
uniform sampler2D shade : filter_linear, repeat_disable; // alpha: darker below trees and walls
uniform sampler2D pattern : filter_linear_mipmap_anisotropic, repeat_enable; // see assets/registry.toml
uniform sampler2D river : filter_linear, repeat_disable; // its middle, a pixel for each unit of z
uniform float river_half;
uniform vec2 half_size;
uniform vec2 shade_half;
uniform float home; // from the middle to the middle of a stone square

varying vec3 spot;

// The pattern is 16 stones wide, and repeats.
float noise(vec2 p) { return texture(pattern, p / 16.0).b; }

// Stones with a bright edge towards the sun and a dark one away from it, as a painter would do it.
// The last number is the distance to the gap between them.
vec4 cobbles(vec2 p, vec3 dark, vec3 bright) {
	vec2 here = texture(pattern, p / 16.0).rg;
	float slope = here.r - texture(pattern, (p + vec2(-0.07, 0.07)) / 16.0).r;
	float rim = smoothstep(0.34, 0.12, here.r); // flat on top
	vec3 stone = mix(dark, bright, here.g) * (1.0 + clamp(slope * 1.5, -0.15, 0.17) * rim);
	return vec4(mix(dark * 0.66, stone, smoothstep(0.045, 0.13, here.r)), here.r);
}

// A round square: rings of cut slabs, one of them in the colour of the team.
vec3 slabs(vec2 q, vec3 stone, vec3 inlay) {
	float r = length(q) / 1.08;
	float ring = floor(r);
	float many = 5.0 * ring + 4.0;
	float turn = (atan(q.y, q.x) / 6.28318 + 0.5) * many + 0.37 * ring;
	float slab = mod(floor(turn), many);
	vec2 inside = vec2(0.5 - abs(fract(r) - 0.5), (0.5 - abs(fract(turn) - 0.5)) * 6.28318 * max(r, 0.4) / many);
	float gap = min(inside.x, inside.y);
	float tone = fract(sin(slab * 12.9 + ring * 78.2) * 437.5);
	vec3 color = ring == 4.0 ? inlay * (0.92 + 0.16 * tone) : stone * (0.88 + 0.2 * tone);
	return color * mix(0.66, 1.0, smoothstep(0.02, 0.06, gap)) * (1.0 + 0.09 * smoothstep(0.13, 0.07, gap));
}

void vertex() { spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec2 p = spot.xz;
	float side = smoothstep(-14.0, 14.0, p.x); // 0 is blue's, 1 is red's
	float rough = noise(p * 1.3) * 0.65 + noise(p * 4.1) * 0.35;

	float middle = texture(river, vec2(p.y / float(textureSize(river, 0).x) + 0.5, 0.5)).r;
	float across = abs(p.x - middle) - river_half + (rough - 0.5) * 0.5; // to the bank
	float water = smoothstep(0.05, -0.05, across);

	vec3 plan_here = texture(plan, (p + half_size) / (2.0 * half_size)).rgb;
	float inside = step(abs(p.x), half_size.x) * step(abs(p.y), half_size.y);
	float lane = (plan_here.r + (rough - 0.5) * 0.2) * inside;
	float square = plan_here.g * inside;
	float paved = smoothstep(0.47, 0.51, lane);
	float plated = smoothstep(0.47, 0.5, square);
	water *= 1.0 - max(smoothstep(0.42, 0.44, lane), smoothstep(0.45, 0.5, square));

	// Only what shows is worked out: this covers most of the picture, in every frame.
	vec3 color = vec3(0.0);
	if (max(paved, max(plated, water)) < 1.0) {
		float patches = noise(p * 0.16) * 0.6 + noise(p * 0.55 + 9.0) * 0.4;
		vec3 low = mix(vec3(0.17, 0.34, 0.24), vec3(0.31, 0.35, 0.15), side);
		vec3 high = mix(vec3(0.29, 0.47, 0.25), vec3(0.45, 0.46, 0.20), side);
		color = mix(low, high, smoothstep(0.32, 0.36, patches) * 0.45 + smoothstep(0.52, 0.56, patches) * 0.4);
		color *= 0.94 + 0.12 * noise(p * 7.0);
		color = mix(color, vec3(0.50, 0.42, 0.29), smoothstep(0.55, 0.35, across)); // sand
		color = mix(color, vec3(0.40, 0.31, 0.21), smoothstep(0.39, 0.42, lane)); // trodden earth
	}
	if (paved > 0.0 && plated < 1.0) {
		vec4 stones = cobbles(p * 1.15, vec3(0.43, 0.395, 0.345), vec3(0.51, 0.47, 0.405));
		vec3 slab = stones.rgb * mix(vec3(0.93, 0.98, 1.05), vec3(1.05, 1.0, 0.91), side);
		float moss = smoothstep(0.60, 0.72, noise(p * 0.7 + 30.0)) + 0.8 * smoothstep(0.62, 0.5, lane);
		slab = mix(slab, vec3(0.27, 0.34, 0.19), clamp(moss, 0.0, 1.0) * smoothstep(0.24, 0.06, stones.a) * 0.6);
		slab *= mix(0.88, 1.0, smoothstep(0.5, 0.62, lane)); // worn in the middle
		float deck = smoothstep(0.49, 0.51, plan_here.b);
		if (deck > 0.0) {
			float plank = p.x * 1.45 + 0.5;
			float gap = 0.5 - abs(fract(plank) - 0.5);
			float tone = fract(sin(floor(plank) * 91.7) * 437.5);
			vec3 wood = mix(vec3(0.40, 0.305, 0.22), vec3(0.50, 0.39, 0.28), tone);
			wood *= (0.93 + 0.14 * noise(vec2(p.x * 9.0, p.y * 0.8))) * mix(0.5, 1.0, smoothstep(0.03, 0.09, gap));
			slab = mix(slab, wood * mix(0.6, 1.0, smoothstep(0.51, 0.55, plan_here.b)), deck);
		}
		color = mix(color, slab, paved);
	}
	if (plated > 0.0) {
		vec3 stone = mix(vec3(0.45, 0.49, 0.55), vec3(0.55, 0.49, 0.45), side);
		vec3 inlay = mix(vec3(0.20, 0.40, 0.66), vec3(0.66, 0.24, 0.22), side);
		vec3 floor_here = slabs(p - vec2(sign(p.x) * home, 0.0), stone, inlay);
		color = mix(color, floor_here * mix(0.7, 1.0, smoothstep(0.5, 0.56, square)), plated);
	}
	if (abs(p.x) < shade_half.x && abs(p.y) < shade_half.y) {
		color *= 1.0 - 0.62 * texture(shade, (p + shade_half) / (2.0 * shade_half)).a;
	}
	if (water > 0.0) {
		float ripple = noise(vec2(p.x * 2.2, p.y * 1.1 - TIME * 0.9)) * 0.6 + noise(vec2(p.x * 4.4, p.y * 2.4 - TIME * 1.6)) * 0.4;
		vec3 wet = mix(vec3(0.05, 0.27, 0.42), vec3(0.17, 0.52, 0.60), smoothstep(-1.5, -0.1, across));
		wet = mix(wet, wet * 1.22, smoothstep(0.5, 0.54, ripple));
		wet = mix(wet, vec3(0.42, 0.68, 0.74), smoothstep(0.71, 0.75, ripple));
		float foam = across + 0.10 * sin(TIME * 1.5 + p.y * 1.7) + 0.05 * sin(TIME * 2.3 - p.y * 3.1);
		wet = mix(wet, vec3(0.66, 0.82, 0.84), smoothstep(-0.15, -0.10, foam));
		wet *= mix(1.0, 0.5, smoothstep(0.28, 0.42, lane)); // below the bridge
		color = mix(color, wet, water);
	}
	ALBEDO = color;
	EMISSION = color * daylight(NORMAL, NORMAL);
	ROUGHNESS = 1.0;
}
