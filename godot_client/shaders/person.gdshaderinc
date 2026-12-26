// What every pass that draws a character made by art/people.py needs: how it moves in the wind, and
// where it stands in the painted world.

uniform float wind = 0.0; // how hard the air pulls at a cape: 1 at a full run

vec3 blown(vec3 at, float free, float who, float time) {
	float calm = 0.02 * sin(time * 2.1 + at.x * 3.0 + who);
	float flutter = 0.06 * sin(time * 13.0 + at.y * 7.0 + at.x * 2.5);
	return at + free * free * vec3(0.0, wind * 0.05, -calm - wind * (0.30 + flutter));
}

uniform vec4 room = vec4(0.0, 0.0, 1.0, 1.0); // what the picture of the world shows: left, top, size

// Where in that picture a spot on the ground is.
vec2 on_picture(vec3 at) {
	return vec2((at.x + at.z) * 0.70710678 - room.x, room.y - (at.x - at.z) * 0.70710678 * sin(0.87)) / room.zw;
}
