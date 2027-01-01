// The way of one grain, from how it began alone: see swarm.gd for what is in its matrix.

uniform float clock;

const float BOUNCES = 0.42; // of its speed, for what falls onto stone
const float ROLLS = 0.55;
const float HEAVY = -6.0; // what falls slower than this, like a leaf, does not bounce

struct Grain {
	vec3 at;
	float age; // 0 to 1, and outside of that there is none
	float size;
	float angle;
	float far; // how far it has gone over the ground
	vec3 ahead;
};

Grain grain(mat4 told, vec4 more) {
	vec3 from = told[3].xyz, way = told[0].xyz;
	float t = clock - told[1].x, pull = told[2].x, slows = told[2].y;
	Grain g = Grain(from, t / max(told[1].y, 0.001), told[1].z, told[2].z, 0.0, vec3(0.0, 0.0, 1.0));
	if (g.age < 0.0 || g.age > 1.0 || told[1].x < 0.0) {
		g.size = 0.0;
		return g;
	}
	float pace = length(way);
	if (more.y != 0.0) {
		float turn = more.y * t * (0.5 + 0.5 * g.age);
		vec2 out_there = way.xz * (1.0 - 0.35 * g.age);
		g.at += vec3(cos(turn) * out_there.x + sin(turn) * out_there.y, way.y * t + 0.5 * pull * t * t, cos(turn) * out_there.y - sin(turn) * out_there.x);
	} else if (pull < HEAVY) {
		float floor_at = 0.3 * g.size + 0.03;
		float high = max(from.y - floor_at, 0.0), up = way.y, left = t, keeps = 1.0;
		for (int i = 0; i < 3 && left > 0.0; i++) {
			float down = sqrt(up * up - 2.0 * pull * high);
			float takes = (up + down) / -pull;
			float flies = min(left, takes);
			g.far += keeps * flies;
			high = left < takes ? high + up * left + 0.5 * pull * left * left : 0.0;
			left -= takes;
			up = BOUNCES * down;
			keeps *= ROLLS;
		}
		g.at = vec3(from.x + way.x * g.far, floor_at + high, from.z + way.z * g.far);
		g.far *= length(way.xz);
	} else if (pace > 0.0) {
		float moves = slows > 0.0 ? min(t, pace / slows) : t;
		g.at += way * (moves - 0.5 * slows / pace * moves * moves);
		g.at.y += 0.5 * pull * t * t;
	} else {
		g.at.y += 0.5 * pull * t * t;
	}
	if (length(way.xz) > 0.001) g.ahead = normalize(vec3(way.x, 0.0, way.z));
	return g;
}
