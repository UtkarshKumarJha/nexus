// How a character made by art/people.py moves in the wind. Every pass that draws one needs the same.

uniform float wind = 0.0; // how hard the air pulls at a cape: 1 at a full run

vec3 blown(vec3 at, float free, float who, float time) {
	float calm = 0.02 * sin(time * 2.1 + at.x * 3.0 + who);
	float flutter = 0.06 * sin(time * 13.0 + at.y * 7.0 + at.x * 2.5);
	return at + free * free * vec3(0.0, wind * 0.05, -calm - wind * (0.30 + flutter));
}
