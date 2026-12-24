class_name Scenery
## The lane itself. Everything on the ground is drawn in world units under the isometric transform.

const STONE := Color("2a3b41")
const MOSS := Color("24413d")
const PATH := Color("3a4d4c")
const EDGE := Color("111c22")


static func draw(on: CanvasItem, map: Dictionary) -> void:
	var length: float = map.half_length
	var width: float = map.half_width
	# The side of the platform that faces the viewer.
	var drop := Vector2(0, 16)
	var front := Iso.at(-length, width)
	on.draw_colored_polygon(
		[Iso.at(-length, -width), front, front + drop, Iso.at(-length, -width) + drop], EDGE
	)
	on.draw_colored_polygon(
		[front, Iso.at(length, width), Iso.at(length, width) + drop, front + drop],
		EDGE.lightened(0.05)
	)
	on.draw_set_transform_matrix(Iso.GROUND)
	on.draw_rect(Rect2(-length, -width, 2 * length, 2 * width), MOSS)
	for i in range(int(-length), int(length), 2):
		for j in range(int(-width), int(width), 2):
			var speckle := absi(i * 73 + j * 151 + i * j * 7) % 5
			on.draw_rect(Rect2(i + 0.04, j + 0.04, 1.92, 1.92), MOSS.lightened(0.012 * speckle))
	for lane: Array in map.lanes:
		_draw_lane(on, lane, length)
	# The middle, where the waves meet.
	on.draw_arc(Vector2.ZERO, 3.0, 0, TAU, 48, Color(Palette.GOLD, 0.22), 0.12)
	on.draw_line(Vector2(0, -width), Vector2(0, width), Color(Palette.GOLD, 0.12), 0.12)
	for team in 2:
		var home := Vector2(map.fountain_x * (1 if team == 1 else -1), 0)
		on.draw_circle(home, map.fountain_radius, Color(Palette.TEAM[team], 0.13))
		on.draw_arc(home, map.fountain_radius, 0, TAU, 64, Color(Palette.TEAM[team], 0.55), 0.12)
		on.draw_arc(home, 1.2, 0, TAU, 32, Color(Palette.TEAM[team], 0.4), 0.1)
	on.draw_rect(
		Rect2(-length, -width, 2 * length, 2 * width), Color(0.8, 0.9, 0.85, 0.16), false, 0.12
	)
	on.draw_set_transform_matrix(Transform2D.IDENTITY)


## A paved band through the turning points of a lane, 8 wide, in tiles of 2.
static func _draw_lane(on: CanvasItem, turns: Array, length: float) -> void:
	for i in range(int(-length), int(length), 2):
		var here := _lane_y(turns, i)
		var next := _lane_y(turns, i + 2)
		var speckle := absi(i * 57 + 11) % 4
		for j in 4:
			var side := -4.0 + 2 * j
			var tone := PATH.lightened(0.02 * ((speckle + j * 3) % 4))
			on.draw_colored_polygon(
				[
					Vector2(i + 0.05, here + side + 0.05),
					Vector2(i + 1.95, next + side + 0.05),
					Vector2(i + 1.95, next + side + 1.95),
					Vector2(i + 0.05, here + side + 1.95),
				],
				tone
			)


static func _lane_y(turns: Array, x: float) -> float:
	for i in range(1, turns.size()):
		if x <= turns[i][0]:
			var share: float = (x - turns[i - 1][0]) / (turns[i][0] - turns[i - 1][0])
			return lerpf(turns[i - 1][1], turns[i][1], clampf(share, 0.0, 1.0))
	return turns[-1][1]


## How far a unit can attack. `at` is on the screen.
static func draw_reach(on: CanvasItem, unit: Dictionary, at: Vector2) -> void:
	on.draw_set_transform_matrix(Iso.GROUND)
	var spot := Iso.GROUND.affine_inverse() * at
	var reach: float = unit.reach + unit.radius
	on.draw_circle(spot, reach, Color(Palette.TEAM[int(unit.team)], 0.045))
	on.draw_arc(spot, reach, 0, TAU, 72, Color(Palette.TEAM[int(unit.team)], 0.28), 0.07)
	on.draw_set_transform_matrix(Transform2D.IDENTITY)


static func draw_ruin(on: CanvasItem, building: Dictionary) -> void:
	on.draw_set_transform_matrix(Iso.GROUND)
	on.draw_circle(Vector2(building.x, building.y), building.radius * 1.3, Color(0, 0, 0, 0.4))
	on.draw_set_transform_matrix(Transform2D.IDENTITY)
	var spot := Iso.of(building)
	for i in 7:
		var angle := i * 2.4
		var stone := spot + Vector2(cos(angle), sin(angle) * 0.55) * (6.0 + i * 2.3)
		var size := 4.0 + (i * 5) % 4
		on.draw_colored_polygon(
			[
				stone + Vector2(-size, 1),
				stone + Vector2(-size * 0.3, -size),
				stone + Vector2(size, -size * 0.2),
				stone + Vector2(size * 0.6, size * 0.6),
			],
			STONE.lightened(0.08 * (i % 3))
		)
