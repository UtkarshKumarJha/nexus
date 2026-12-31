// The hour of the day, which the siege moves on: the sun goes down and then it is gone. Fires and
// crystals throw their light on ground and people. Everything was painted at noon.

global uniform float dusk; // 0 by day, 0.5 with a low sun, 1 without one
uniform sampler2D lamps : filter_linear, repeat_disable, hint_default_black; // what fires and crystals light up

// `noon` is the painted colour, `sun` how much of the noon sun reaches it, `night` what is left of its colours without any sun.
vec3 at_this_hour(vec3 noon, float sun, vec3 lamp, vec3 night) {
	if (dusk <= 0.0) return noon;
	vec3 low = mix(vec3(0.70, 0.66, 0.84), vec3(1.16, 0.86, 0.58), sun); // long light is golden, shade is violet
	vec3 light = mix(mix(vec3(1.0), low, min(2.0 * dusk, 1.0)), night, max(2.0 * dusk - 1.0, 0.0));
	light += dusk * (0.93 + 0.07 * sin(TIME * 7.0)) * lamp;
	float most = max(noon.r, max(noon.g, noon.b));
	float glows = smoothstep(0.78, 0.96, most) * smoothstep(0.35, 0.6, most - min(noon.r, min(noon.g, noon.b)));
	return noon * mix(light, vec3(1.0), glows); // what shines by itself in the painting still does
}

const vec3 NIGHT_LAND = vec3(0.42, 0.55, 0.82);
const vec3 NIGHT_PEOPLE = vec3(0.68, 0.75, 1.0); // lighter, so that nobody gets lost
