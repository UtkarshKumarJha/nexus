// The light that everything in the world shares: a soft sun, blue from the sky above and warm from
// the ground below. One place for it keeps characters, buildings, trees and ground in one picture.
// The Compatibility renderer works with the colours of the screen, so nothing here is linear.

const vec3 FROM_SKY = vec3(0.42, 0.50, 0.66);
const vec3 FROM_GROUND = vec3(0.26, 0.24, 0.20);

// What reaches a surface without the sun. Goes into EMISSION, times the surface's own colour.
vec3 daylight(vec3 up_in_view, vec3 normal) {
	return mix(FROM_GROUND, FROM_SKY, 0.5 + 0.5 * dot(up_in_view, normal));
}

vec3 vivid(vec3 color, float amount) {
	return max(mix(vec3(dot(color, vec3(0.2126, 0.7152, 0.0722))), color, amount), 0.0);
}

void light() {
	float facing = smoothstep(-0.25, 0.85, dot(NORMAL, LIGHT)); // wraps around: no hard edge
	DIFFUSE_LIGHT += facing * ATTENUATION * LIGHT_COLOR / PI;
}
