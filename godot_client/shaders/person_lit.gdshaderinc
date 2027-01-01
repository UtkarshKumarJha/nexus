// A character made by art/people.py. Its picture already holds the light of the open sky, so this adds
// the sun, the shine of metal and what the game has to say.

#include "res://shaders/person.gdshaderinc"
#include "res://shaders/marked.gdshaderinc"
#include "res://shaders/hour.gdshaderinc"

uniform sampler2D skin : filter_linear_mipmap, repeat_enable;
uniform sampler2D notes : filter_linear, repeat_disable, hint_default_white; // red: sun on the ground
uniform vec3 to_sun = vec3(-0.62, 0.86, 0.5);
#ifndef RANKS
uniform float hit = 0.0; // 1 right after damage
uniform float worn = 1.0; // darker or lighter than others of its kind
#endif
uniform float stature = 0.0; // 1 for heroes, whom every eye should find first
#ifdef LEAVING
#ifndef RANKS
uniform float gone = 0.0; // how much of the body has turned into light
#endif
uniform vec3 becomes = vec3(1.0); // the colour of that light
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable; // blue: noise
#endif

varying flat vec3 sun; // where it is, for the eye, and as long as it is strong here
varying flat vec3 lamp; // the light of fires and crystals where it stands
varying float high; // 0 at its feet, 1 at its head

void vertex() {
	TAKE_POSE
	vec3 at = MODEL_MATRIX[3].xyz;
	sun = (VIEW_MATRIX * vec4(normalize(to_sun), 0.0)).xyz * mix(0.25, 1.0, textureLod(notes, on_picture(at), 0.0).r);
	lamp = textureLod(lamps, on_picture(at), 0.0).rgb;
	high = clamp(VERTEX.y * 0.45, 0.0, 1.0); // before its size, all are a bit over 2 units tall
	VERTEX = blown(VERTEX, COLOR.a, at.x, TIME);
}

void fragment() {
#ifdef LEAVING
	float holds = mix(0.12, 1.0, clamp(2.0 * texture(pattern, UV * 2.5).b - 0.2, 0.0, 1.0)); // the last grains go when all of the light is up
	if (holds < gone) discard;
#endif
	vec3 own = texture(skin, UV).rgb * worn;
	own = clamp(mix(vec3(dot(own, vec3(0.3, 0.59, 0.11))), own, mix(1.1, 1.45, stature)), 0.0, 1.0) * mix(1.0, 1.04, stature); // richer than the ground,
	own *= mix(0.62 + 0.38 * smoothstep(0.0, 0.7, high), 1.0, COLOR.g); // and darker towards it, so that eyes go to the head
	vec3 color = own;
	float strong = length(sun);
	float facing = max(dot(NORMAL, sun), 0.0);
	float edge = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	vec3 light = mix(vec3(0.74, 0.82, 1.02), vec3(1.95, 1.74, 1.42), facing * (1.0 - 0.7 * COLOR.r)); // metal has only its shine
	color *= mix(light, vec3(1.0 + 0.12 * sin(TIME * 2.6)), COLOR.g); // what glows needs no sun, which would make it white
	float above = 2.0 * dot(NORMAL, VIEW) * dot(NORMAL, VIEW_MATRIX[1].xyz) - dot(VIEW, VIEW_MATRIX[1].xyz); // what metal mirrors: the sky, or dark woods
	color *= mix(1.0, 0.6 + 0.65 * smoothstep(0.0, 0.85, above) + 0.2 * max(-above, 0.0), COLOR.r);
	float shine = pow(max(dot(reflect(-VIEW, NORMAL), sun / strong), 0.0), mix(14.0, 22.0, COLOR.r)) * strong;
	color += shine * (0.05 + 1.3 * COLOR.r * own);
	vec3 lit = at_this_hour(color, strong, lamp * (0.5 + 0.5 * NORMAL.y), NIGHT_PEOPLE);
	color = mix(lit, color * (1.0 + 0.5 * dusk), COLOR.g); // gems and embers do not need the day
	float behind = max(dot(NORMAL.xy, normalize(sun.xy)), 0.0); // the side of its outline that the sun touches
	color += edge * edge * behind * vec3(0.62, 0.54, 0.40) * strong * (0.3 + color) * (1.0 - COLOR.g) * (1.0 - 0.6 * dusk);
	color += stature * edge * edge * edge * (0.12 + 1.3 * own) * (1.0 - COLOR.g); // a fine light all around
	float most = max(color.r, max(color.g, color.b));
	color *= most > 0.74 ? (0.74 + 0.26 * (1.0 - exp((0.74 - most) / 0.26))) / most : 1.0; // bright cloth keeps its colour and its folds
#ifdef LEAVING
	float burns = FRONT_FACING ? 1.0 - smoothstep(0.0, 0.16, holds - gone) : 1.0; // the rim of each hole, and the inside of what is hollow
	vec3 fire = mix(becomes, vec3(1.0, 0.97, 0.90), FRONT_FACING ? 0.9 * burns * burns * burns : 0.0);
	color = mix(color, fire, burns * min(6.0 * gone, 1.0));
#endif
	ALBEDO = marked(mix(color, vec3(1.0, 0.95, 0.9), hit * (0.18 + 0.6 * edge)), 1.0);
}
