// One bit in the picture that says what a pixel shows: the last one of blue, which is 1 for figures and
// 0 where there is none. Contour.gdshader and shadow.gdshader look for it, and no eye can see it.

const float SHADES = 255.0;

// The engine turns what a shader paints into light and back, with formulas that are not quite each
// other's opposite. This finds the colour that arrives in the picture as `blue`.
// shortcut: these are the formulas of Godot 4.7, so look at the edges of figures after an update.
float arriving_as(float blue) {
	float light = pow((blue + 0.055) / 1.055, 2.4);
	float found = max(blue, 0.03);
	for (int i = 0; i < 2; i++) {
		found -= (found * (found * (found * 0.305306011 + 0.682171111) + 0.012522878) - light) / (found * (found * 0.915918033 + 1.364342222) + 0.012522878);
	}
	return found;
}

vec3 marked(vec3 color, float figure) {
	return vec3(color.rg, arriving_as((2.0 * floor(0.5 * SHADES * clamp(color.b, 0.0, 1.0)) + figure) / SHADES));
}

float is_figure(vec3 color) {
	return float(int(round(color.b * SHADES)) & 1);
}
