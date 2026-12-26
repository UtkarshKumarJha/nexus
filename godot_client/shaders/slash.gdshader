shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled, blend_add;
// The light that a blade leaves in the air, drawn on a flat square around whoever swings it. The
// particle that carries it tells its age.

uniform vec4 color : source_color = vec4(1.0);
uniform vec4 core : source_color = vec4(1.0);
uniform sampler2D picture : filter_linear_mipmap, repeat_enable; // blue: noise

varying float age; // 0 to 1

void vertex() { age = INSTANCE_CUSTOM.y; }

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float out_to = length(p);
	float along = atan(p.x, -p.y) / 1.35; // -1 to 1 from one side to the other, 0 straight ahead
	float behind = 5.0 * age - 1.0 - along; // how long the blade is past
	float width = 0.46 * max(1.0 - along * along, 0.0);
	float deep = (0.94 - out_to) / max(width, 0.01); // 0 at the edge of the blade, 1 where its light ends
	float shown = step(0.0, behind) * smoothstep(3.2, 0.1, behind) * step(abs(along), 1.0) * smoothstep(-0.04, 0.02, deep) * smoothstep(1.0, 0.2, deep);
	float threads = texture(picture, vec2(deep * 0.35, along * 0.10)).b;
	ALBEDO = shown * (color.rgb * (0.25 + 0.9 * threads) + core.rgb * exp(-pow(deep * 7.0, 2.0)));
}
