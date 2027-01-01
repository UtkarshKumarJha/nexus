// Poses a soldier without bones: see import_body.gd for what is in the picture, and march.gd for what
// each of them is told. COLOR of an instance: moment, the one before, how dirty + how far between the
// two, moment of the arms. INSTANCE_CUSTOM: how much the arms do that (or, below 0, how far it has turned
// into light), twist, glance, wind + blow.

uniform sampler2D moments : filter_linear, repeat_disable;
uniform int legs; // so many bones belong to them

varying flat float wind;
varying flat float hit;
varying flat float worn;
varying flat float gone;

// One row of a bone. Between two moments the chip mixes by itself.
vec4 number(float moment, int column) {
	vec2 size = vec2(textureSize(moments, 0));
	return textureLod(moments, (vec2(float(column), moment) + 0.5) / size, 0.0);
}

// Its rows, see through.
mat4 bone(float moment, int which) {
	int column = 3 * which; // the hips are bone 0
	return mat4(number(moment, column), number(moment, column + 1), number(moment, column + 2), vec4(0.0, 0.0, 0.0, 1.0));
}

vec3 through(mat4 rows, vec4 v) {
	return vec3(dot(rows[0], v), dot(rows[1], v), dot(rows[2], v));
}

vec3 turned(vec3 v, float angle) {
	float s = sin(angle), c = cos(angle);
	return vec3(c * v.x + s * v.z, v.y, c * v.z - s * v.x);
}

void pose(inout vec3 vertex, inout vec3 normal, vec4 moved, vec2 parts, vec4 what, vec4 how) {
	vec4 bones = floor(moved / 256.0);
	vec4 weights = (moved - 256.0 * bones) / 255.0;
	float fade = min(fract(what.b) / 0.98, 1.0);
	mat4 all = mat4(0.0);
	mat4 hips = bone(what.r, 0);
	if (fade < 1.0) hips = (1.0 - fade) * bone(what.g, 0) + fade * hips;
	for (int i = 0; i < 4; i++) {
		if (weights[i] == 0.0) continue;
		int which = int(bones[i]);
		mat4 one = bone(what.r, which + 1);
		if (fade < 1.0) one = (1.0 - fade) * bone(what.g, which + 1) + fade * one;
		if (how.r > 0.0 && which >= legs) one = (1.0 - how.r) * one + how.r * bone(what.a, which + 1);
		all += weights[i] * one;
	}
	vertex = through(hips, vec4(through(all, vec4(vertex, 1.0)), 1.0));
	normal = through(hips, vec4(through(all, vec4(normal, 0.0)), 0.0));
	if (how.b != 0.0 && parts.y > 0.0) {
		vec3 neck = through(hips, vec4(number(what.r, textureSize(moments, 0).x - 1).xyz, 1.0));
		vertex = neck + turned(vertex - neck, how.b * parts.y);
		normal = turned(normal, how.b * parts.y);
	}
	if (how.g != 0.0 && parts.x > 0.0) {
		vec3 back = through(hips, vec4(number(what.r, textureSize(moments, 0).x - 2).xyz, 1.0));
		vertex = back + turned(vertex - back, how.g * parts.x);
		normal = turned(normal, how.g * parts.x);
	}
}

#define TAKE_POSE pose(VERTEX, NORMAL, CUSTOM0, CUSTOM1.zw, COLOR, INSTANCE_CUSTOM); wind = floor(INSTANCE_CUSTOM.a) / 15.0; hit = fract(INSTANCE_CUSTOM.a); worn = 0.74 + 0.034 * floor(COLOR.b); gone = max(-INSTANCE_CUSTOM.r, 0.0); COLOR = vec4(floor(CUSTOM1.xy / 256.0), mod(CUSTOM1.xy, 256.0)).xzyw / 255.0;
