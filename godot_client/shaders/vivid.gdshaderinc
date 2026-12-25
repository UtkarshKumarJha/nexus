// Stronger colours. Doing this to the finished picture would cost one more pass over all of it.
vec3 vivid(vec3 color) {
	return max(mix(vec3(dot(color, vec3(0.2126, 0.7152, 0.0722))), color, 1.3), 0.0);
}
