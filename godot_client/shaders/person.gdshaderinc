// What every pass that draws a character made by art/people.py needs: how it moves in the wind, and
// where it stands in the painted world.

#ifdef RANKS
#include "res://shaders/ranks.gdshaderinc"
#define SWING (vec3(0.0, 0.05, -0.30) * wind)
#else
#define TAKE_POSE
uniform vec3 swing = vec3(0.0); // where the hem of a cape is, seen from where it hangs: see cloth.gd
uniform vec3 limbs[10]; // upper leg, knee, heel and toes, left and right, and both ends of a shield: see Motion.limbs
#define SWING swing

// Cloth lies on a leg that would come through it, and on a shield that an arm swings back.
vec3 off_limbs(vec3 at, float free) {
	if (limbs[0] == limbs[1]) return at; // nobody has said where they are
	float side = at.z < 0.0 ? -1.0 : 1.0; // a cape is behind them, an apron before them
	float over = 0.0;
	for (int i = 0; i < 9; i++) {
		if (i == 3 || i == 7) continue; // no bone from one leg to the other
		vec3 from = limbs[i], bone = limbs[i + 1] - from;
		float along = clamp(dot(at.xy - from.xy, bone.xy) / max(dot(bone.xy, bone.xy), 0.0001), 0.0, 1.0);
		vec3 limb = from + along * bone;
		float near = smoothstep(0.34, 0.10, length(at.xy - limb.xy) - (i == 8 ? 0.3 : 0.0));
		over = max(over, near * (side * (limb.z - at.z) + 0.2));
	}
	return vec3(at.xy, at.z + side * over * smoothstep(0.0, 0.22, free));
}
#endif

vec3 blown(vec3 at, float free, float who, float time) {
	if (free == 0.0) return at;
	float pull = length(SWING.xz) * 3.3;
	float calm = 0.02 * sin(time * 2.1 + at.x * 3.0 + who);
	float flutter = 0.06 * sin(time * 13.0 + at.y * 7.0 + at.x * 2.5);
	at += free * free * (SWING - vec3(0.0, 0.0, calm + pull * flutter));
#ifndef RANKS
	at = off_limbs(at, free);
#endif
	return at;
}

uniform vec4 room = vec4(0.0, 0.0, 1.0, 1.0); // what the picture of the world shows: left, top, size

// Where in that picture a spot on the ground is.
vec2 on_picture(vec3 at) {
	return vec2((at.x + at.z) * 0.70710678 - room.x, room.y - (at.x - at.z) * 0.70710678 * sin(0.87)) / room.zw;
}
