shader_type spatial;
render_mode unshaded, shadows_disabled;
// The same as backdrop_tall, around a building that can fall.

#define TALL
#define FALLS
#include "res://shaders/backdrop.gdshaderinc"
#include "res://shaders/marked.gdshaderinc"

void fragment() {
	ALBEDO = painted(UV);
	float high = texture(height, UV).r * HIGHEST;
#ifdef FALLS
	vec2 inside = (UV - ruin_at.xy) / ruin_at.zw;
	vec2 spot = (slot + inside * ruin_at.zw * size / vec2(9.2, 9.8)) / sheet;
	vec2 right = dFdx(spot), down = dFdy(spot); // inside the condition they are wrong at its edge
	if (max(fallen, worn) > 0.0 && inside == clamp(inside, 0.0, 1.0)) {
		vec4 rubble = textureGrad(ruins, spot, right, down);
		if (worn > 0.15) {
			// The packed picture mixes steps of height in a checkerboard. Its neighbour evens that out.
			float even = 0.5 * (high + texture(height, UV + vec2(1.0 / float(textureSize(height, 0).x), 0.0)).r * HIGHEST);
			ALBEDO = battered(ALBEDO, UV * size, rubble.a * smoothstep(0.3, 1.3, even));
		}
		ALBEDO = mix(ALBEDO, rubble.rgb, rubble.a * fallen);
		high *= 1.0 - rubble.a * fallen;
	}
#endif
	ALBEDO = marked(ALBEDO, 0.0);
	// The same pixel, but as near to the camera as what is painted there.
	DEPTH = FRAGCOORD.z + 0.5 * (PROJECTION_MATRIX * vec4(0.0, 0.0, high / sin(PITCH), 0.0)).z;
}
