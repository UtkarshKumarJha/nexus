shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// The arc that a blade leaves in the air, drawn on a flat square around whoever swings it. The
// particle that carries it tells its age.

uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);

varying float age; // 0 to 1

void vertex() { age = INSTANCE_CUSTOM.y; }

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float out_to = length(p);
	float along = atan(p.x, -p.y) / 1.35; // -1 to 1 from one side to the other, 0 straight ahead
	float behind = mix(-1.0, 2.1, 1.0 - pow(1.0 - age, 2.0)) - along; // how long the blade is past
	float width = 0.42 * max(1.0 - along * along, 0.0) * (1.0 - 0.5 * age);
	float inner = 0.94 - width;
	float soft = fwidth(out_to) * 1.5;
	ALPHA = smoothstep(0.95, 0.95 - soft, out_to) * smoothstep(inner, inner + soft + 0.3 * width, out_to);
	ALPHA *= step(0.0, behind) * smoothstep(1.25, 0.2, behind) * step(abs(along), 1.0);
	ALBEDO = mix(color.rgb, core.rgb, smoothstep(0.7, 0.92, out_to));
}
