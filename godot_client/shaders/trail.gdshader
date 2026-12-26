shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, skip_vertex_transform;
// A stripe behind something fast. It starts at the node and follows its z axis, whose length is the
// length of the stripe, and it always turns its flat side to the camera.

uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);
uniform float width = 0.2;
uniform float left = 1.0; // 1 when new, 0 when gone

void vertex() {
	vec3 along = MODEL_MATRIX[2].xyz;
	vec3 at = MODEL_MATRIX[3].xyz + along * UV.y;
	vec3 aside = normalize(cross(along, INV_VIEW_MATRIX[3].xyz - at));
	VERTEX = (VIEW_MATRIX * vec4(at + aside * (UV.x - 0.5) * width, 1.0)).xyz;
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float room = (1.0 - UV.y) * (0.12 + 0.88 * smoothstep(0.0, 0.3, UV.y)) * left; // pointed at both ends
	float across = abs(UV.x - 0.5) * 2.0;
	ALPHA = smoothstep(room, room * 0.8 - 0.02, across) * color.a * (0.92 - 0.75 * UV.y);
	ALBEDO = mix(core.rgb, color.rgb, smoothstep(0.2, 0.45, across / max(room, 0.01) + 0.5 * UV.y));
}
