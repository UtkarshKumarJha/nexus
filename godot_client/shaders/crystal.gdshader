shader_type spatial;
render_mode unshaded, shadows_disabled;
// A stone with light in it: dark where it is thick, bright at its edges and where facets catch the sky.

uniform vec3 color : source_color = vec3(0.2, 0.6, 1.0);

varying vec3 inside;

void vertex() { inside = VERTEX; }

void fragment() {
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 1.6);
	float facet = pow(clamp(dot(reflect(-VIEW, NORMAL), normalize(vec3(-0.35, 0.80, 0.45))), 0.0, 1.0), 9.0);
	float veins = 0.5 + 0.5 * sin(inside.y * 9.0 + 5.0 * sin(inside.x * 6.0 + inside.z * 7.0) - TIME * 1.7);
	vec3 deep = color * 0.62;
	ALBEDO = mix(deep, color * 1.5 + 0.10, 0.25 + 0.55 * rim + 0.35 * veins) + vec3(0.85, 0.95, 1.0) * (0.75 * facet + 0.45 * rim * rim);
}
