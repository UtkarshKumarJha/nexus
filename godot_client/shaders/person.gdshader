shader_type spatial;
render_mode unshaded, shadows_disabled;
stencil_mode write, compare_always, 2; // for dust.gdshader
// A character made by art/people.py. Its picture already holds the light of the open sky, so this adds
// the sun, the shine of metal and what the game has to say.

#include "res://shaders/person.gdshaderinc"
#include "res://shaders/marked.gdshaderinc"
#include "res://shaders/hour.gdshaderinc"

uniform sampler2D skin : filter_linear_mipmap, repeat_enable;
uniform sampler2D notes : filter_linear, repeat_disable, hint_default_white; // red: sun on the ground
uniform vec3 to_sun = vec3(-0.62, 0.86, 0.5);
uniform float hit = 0.0; // 1 right after damage
uniform float worn = 1.0; // darker or lighter than others of its kind

varying flat vec3 sun; // where it is, for the eye, and as long as it is strong here
varying flat vec3 lamp; // the light of fires and crystals where it stands

void vertex() {
	vec3 at = MODEL_MATRIX[3].xyz;
	sun = (VIEW_MATRIX * vec4(normalize(to_sun), 0.0)).xyz * mix(0.25, 1.0, textureLod(notes, on_picture(at), 0.0).r);
	lamp = textureLod(lamps, on_picture(at), 0.0).rgb;
	VERTEX = blown(VERTEX, COLOR.a, at.x, TIME);
}

void fragment() {
	vec3 own = texture(skin, UV).rgb * worn;
	vec3 color = own;
	float strong = length(sun);
	float facing = max(dot(NORMAL, sun), 0.0);
	float edge = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	vec3 light = mix(vec3(0.92, 0.98, 1.12), vec3(1.75, 1.58, 1.34), facing * (1.0 - 0.7 * COLOR.r)); // metal has only its shine
	color *= mix(light, vec3(1.0 + 0.12 * sin(TIME * 2.6)), COLOR.g); // what glows needs no sun, which would make it white
	float above = 2.0 * dot(NORMAL, VIEW) * dot(NORMAL, VIEW_MATRIX[1].xyz) - dot(VIEW, VIEW_MATRIX[1].xyz); // what metal mirrors: the sky, or dark woods
	color *= mix(1.0, 0.6 + 0.65 * smoothstep(0.0, 0.85, above) + 0.2 * max(-above, 0.0), COLOR.r);
	float shine = pow(max(dot(reflect(-VIEW, NORMAL), sun / strong), 0.0), mix(14.0, 22.0, COLOR.r)) * strong;
	color += shine * (0.05 + 1.3 * COLOR.r * own);
	vec3 lit = at_this_hour(color, strong, lamp * (0.5 + 0.5 * NORMAL.y), NIGHT_PEOPLE);
	color = mix(lit, color * (1.0 + 0.5 * dusk), COLOR.g); // gems and embers do not need the day
	color += edge * edge * vec3(0.20, 0.24, 0.30) * (0.4 + 0.6 * strong) * (0.25 + 1.5 * color) * (1.0 - COLOR.g); // dark cloth stays dark
	ALBEDO = marked(mix(color, vec3(1.0, 0.95, 0.9), hit * (0.18 + 0.6 * edge)), 1.0);
}
