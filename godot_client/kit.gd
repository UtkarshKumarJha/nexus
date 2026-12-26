class_name Kit
## The pieces that everything on the display is drawn with, so that it all looks alike.

const FONT := preload("res://assets/fonts/LilitaOne-Regular.ttf")
const DARK := Color(0.03, 0.045, 0.075, 0.92)
const EDGE := Color(0.02, 0.03, 0.05, 0.85)
enum { LEFT, MIDDLE, RIGHT }  ## which end of a text is at its spot

static var _boxes := {}
static var _round: GradientTexture2D


static func panel(
	on: CanvasItem, box: Rect2, edge := Color(1, 1, 1, 0.16), color := Palette.PANEL, corner := 10
) -> void:
	var key := [edge, color, corner]
	if not _boxes.has(key):
		var made := StyleBoxFlat.new()
		made.bg_color = color
		made.border_color = edge
		made.set_border_width_all(2)
		made.set_corner_radius_all(corner)
		made.shadow_color = Color(0, 0, 0, 0.28)
		made.shadow_size = 5
		_boxes[key] = made
	on.draw_style_box(_boxes[key], box)


## A bar with a dark frame. `lost` is a share that has just gone, `extra` one that comes on top.
static func bar(on: CanvasItem, box: Rect2, share: float, color: Color, lost := 0.0, extra := 0.0) -> void:
	on.draw_rect(box.grow(2.0), DARK)
	var width := box.size.x * clampf(share, 0.0, 1.0)
	if lost > share:
		var gone := Vector2(box.size.x * minf(lost, 1.0) - width, box.size.y)
		on.draw_rect(Rect2(box.position + Vector2(width, 0), gone), Color("ffe3a8"))
	on.draw_rect(Rect2(box.position, Vector2(width, box.size.y)), color)
	on.draw_rect(Rect2(box.position, Vector2(width, box.size.y * 0.42)), Color(1, 1, 1, 0.26))
	var foot := box.position + Vector2(0, box.size.y * 0.8)
	on.draw_rect(Rect2(foot, Vector2(width, box.size.y * 0.2)), Color(0, 0, 0, 0.16))
	if extra > 0.0:
		on.draw_rect(Rect2(box.position, Vector2(box.size.x * minf(extra, 1.0), box.size.y * 0.35)), Color.WHITE)


## Text becomes smaller when it is wider than `room`.
static func text(
	on: CanvasItem, words: String, at: Vector2, points: int, color := Palette.TEXT, end := LEFT,
	room := 0.0, edge := 5
) -> void:
	var width := FONT.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x
	if room > 0.0 and width > room:
		points = maxi(int(points * room / width), 8)
		width = FONT.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x
	var start := at - Vector2(width * [0.0, 0.5, 1.0][end], 0)
	if edge > 0:
		var around := Color(EDGE, EDGE.a * color.a)
		on.draw_string_outline(FONT, start, words, HORIZONTAL_ALIGNMENT_LEFT, -1, points, edge, around)
	on.draw_string(FONT, start, words, HORIZONTAL_ALIGNMENT_LEFT, -1, points, color)


static func badge(on: CanvasItem, middle: Vector2, radius: float, number: int) -> void:
	var half := Vector2.ONE * (radius + 1.5)
	on.draw_texture_rect(_disc(), Rect2(middle - half, 2.0 * half), false)
	text(on, str(number), middle + Vector2(0, radius * 0.5), int(radius * 1.35), Palette.TEXT, MIDDLE, 0.0, 0)


## A dark disc in a golden ring. One picture for all: drawn circles are much more work.
static func _disc() -> Texture2D:
	if _round == null:
		_round = GradientTexture2D.new()
		_round.width = 64
		_round.height = 64
		_round.fill = GradientTexture2D.FILL_RADIAL
		_round.fill_from = Vector2(0.5, 0.5)
		_round.fill_to = Vector2(1.0, 0.5)
		_round.gradient = Gradient.new()
		_round.gradient.offsets = PackedFloat32Array([0.0, 0.74, 0.80, 0.92, 1.0])
		var gold := Palette.GOLD
		_round.gradient.colors = PackedColorArray([DARK, DARK, gold, gold, Color(gold, 0.0)])
	return _round


## The face of a hero, which comes with its ring. See portrait.gd.
static func portrait(on: CanvasItem, middle: Vector2, radius: float, face: Texture2D, alive: bool) -> void:
	var half := Vector2.ONE * radius * Portrait.ROOM
	on.draw_texture_rect(face, Rect2(middle - half, 2.0 * half), false, Color.WHITE if alive else Color(0.36, 0.38, 0.44))


## A square with the picture of an ability. While it waits, a shade runs around it like a clock.
## `from` is the level at which the hero will learn it, if it has not.
static func ability(
	on: CanvasItem, box: Rect2, name: String, wait: float, full: float, team: int, key := "", from := 0
) -> void:
	var ready := wait <= 0.0 and from == 0
	var color := Palette.TEAM[team]
	var edge := Color(Palette.GOLD, 0.95) if ready else Color(1, 1, 1, 0.22)
	panel(on, box, edge, Palette.DEEP[team].lerp(color, 0.35 if ready else 0.05), 8)
	var middle := box.get_center()
	_sign(on, name, middle, box.size.x * 0.34, Color(1, 1, 1, 1.0 if ready else 0.45))
	if from > 0:
		if box.size.y > 30.0:
			text(on, "LV %d" % from, middle + Vector2(0, box.size.y * 0.44), int(box.size.y * 0.3), Palette.TEXT, MIDDLE)
	elif not ready:
		var left := clampf(wait / maxf(full, 0.01), 0.0, 1.0)
		var shade := PackedVector2Array([middle])
		var half := box.size.x / 2.0 - 2.0
		for i in 25:
			var way := Vector2.from_angle(-PI / 2 - TAU * left * i / 24.0)
			shade.append(middle + way * half / maxf(absf(way.x), absf(way.y)))
		if left > 0.01:
			on.draw_colored_polygon(shade, Color(0.01, 0.02, 0.04, 0.62))
		text(on, str(ceili(wait)), middle + Vector2(0, box.size.y * 0.19), int(box.size.y * 0.52), Palette.TEXT, MIDDLE)
	if key != "":
		text(on, key, box.position + Vector2(5, 14), 13, Palette.GOLD)


static func _sign(on: CanvasItem, name: String, at: Vector2, r: float, color: Color) -> void:
	match name:
		"Lance":  # a spear with two stripes behind it
			var along := Vector2(0.707, -0.707) * r
			var aside := Vector2(0.707, 0.707) * r
			var neck := at + along * 0.35
			var head := [at + along * 1.3, neck + aside * 0.42, at + along * 0.1, neck - aside * 0.42]
			on.draw_colored_polygon(PackedVector2Array(head), color)
			on.draw_line(at + along * 0.2, at - along * 1.15, color, r * 0.2, true)
			for side: float in [-0.5, 0.5]:
				var beside := at + aside * side
				on.draw_line(beside - along * 0.1, beside - along * 0.95, Color(color, 0.55 * color.a), r * 0.13, true)
		"Slipstep":  # two arrow heads and the wind
			for i in 2:
				var tip := at + Vector2(r * (1.05 - i * 0.75), 0)
				var head := PackedVector2Array([tip + Vector2(-0.6, -0.75) * r, tip, tip + Vector2(-0.6, 0.75) * r])
				on.draw_polyline(head, Color(color, color.a * (1.0 - 0.35 * i)), r * 0.28, true)
			for y: float in [-0.35, 0.35]:
				var wind := at + Vector2(-1.15, y) * r
				on.draw_line(wind, wind + Vector2(0.65 * r, 0), Color(color, 0.5 * color.a), r * 0.13, true)
		"Quake":  # a blow, and the ground below it breaks
			on.draw_line(at - Vector2(0, 1.2) * r, at - Vector2(0, 0.6) * r, color, r * 0.3, true)
			on.draw_colored_polygon(_points(at, r, [[-0.5, -0.7], [0.5, -0.7], [0, -0.1]]), color)
			on.draw_line(at + Vector2(-1.15, 0.05) * r, at + Vector2(1.15, 0.05) * r, color, r * 0.17, true)
			for crack: Array in [
				[[0, 0.05], [-0.2, 0.45], [0.12, 0.7], [-0.05, 1.15]], [[-0.55, 0.05], [-0.8, 0.45], [-0.62, 0.85]],
				[[0.55, 0.05], [0.8, 0.45], [0.62, 0.85]],
			]:
				on.draw_polyline(_points(at, r, crack), color, r * 0.17, true)
		"Bulwark":  # a shield, half of it in the light
			on.draw_colored_polygon(_points(at, r, [[0, -1.15], [0.9, -0.85], [0.82, 0.25], [0, 1.15]]), Color(color, 0.6 * color.a))
			on.draw_colored_polygon(_points(at, r, [[0, -1.15], [0, 1.15], [-0.82, 0.25], [-0.9, -0.85]]), color)
		"Snare":  # a ring of thorns
			on.draw_arc(at, r * 0.68, 0, TAU, 32, color, r * 0.2, true)
			for i in 6:
				var out := Vector2.from_angle(i * TAU / 6 - 0.4)
				var beside := out.orthogonal() * 0.24
				var thorn := out * 0.7 - beside
				on.draw_colored_polygon(
					PackedVector2Array([at + thorn * r, at + (out * 0.7 + beside) * r, at + (out * 1.25 + beside) * r]), color
				)
			on.draw_circle(at, r * 0.2, color, true, -1, true)
		"Mend":  # a cross with a spark
			for wide: Vector2 in [Vector2(0.95, 0.32), Vector2(0.32, 0.95)]:
				on.draw_rect(Rect2(at + (Vector2(-0.12, 0.12) - wide) * r, 2.0 * wide * r), color)
			on.draw_colored_polygon(_points(at, r, [[0.85, -1.25], [0.97, -0.92], [1.3, -0.8], [0.97, -0.68], [0.85, -0.35], [0.73, -0.68], [0.4, -0.8], [0.73, -0.92]]), color)
		"Lancefall":  # three spears on their way down
			for spear: Array in [[-0.75, 0.0], [0.0, 0.45], [0.75, -0.1]]:
				var foot := at + Vector2(spear[0], spear[1] + 0.45) * r
				var head := PackedVector2Array([foot, foot + Vector2(-0.24, -0.55) * r, foot + Vector2(0.24, -0.55) * r])
				on.draw_colored_polygon(head, color)
				on.draw_line(foot - Vector2(0, 0.5) * r, foot - Vector2(0, 1.45) * r, Color(color, 0.7 * color.a), r * 0.16, true)
			on.draw_polyline(_points(at, r, [[-1.15, 0.85], [-0.5, 1.1], [0.5, 1.1], [1.15, 0.85]]), color, r * 0.15, true)
		"Avalanche":  # a rock that comes down, and what it throws up
			on.draw_colored_polygon(_points(at, r, [[-0.15, -1.05], [0.5, -0.85], [0.7, -0.2], [0.2, 0.35], [-0.45, 0.2], [-0.65, -0.45]]), color)
			for side: float in [-1.0, 1.0]:
				on.draw_polyline(_points(at, r, [[side * 0.45, 0.95], [side * 0.85, 0.6], [side * 1.2, 0.05]]), color, r * 0.17, true)
			on.draw_line(at + Vector2(-0.55, 1.05) * r, at + Vector2(0.55, 1.05) * r, color, r * 0.17, true)
			on.draw_line(at + Vector2(-0.95, -1.1) * r, at + Vector2(-0.75, -0.75) * r, Color(color, 0.55 * color.a), r * 0.13, true)
			on.draw_line(at + Vector2(1.0, -1.2) * r, at + Vector2(0.85, -0.8) * r, Color(color, 0.55 * color.a), r * 0.13, true)
		"Wildbloom":  # a flower with six petals
			for i in 6:
				var out := Vector2.from_angle(i * TAU / 6 - PI / 2) * r
				var beside := out.orthogonal() * 0.30
				on.draw_colored_polygon(
					PackedVector2Array([at + out * 0.28, at + out * 0.75 + beside, at + out * 1.2, at + out * 0.75 - beside]), color
				)
			on.draw_circle(at, r * 0.2, color, true, -1, true)
		"Renew":  # a heart
			on.draw_colored_polygon(_points(at, r, [
				[0, 1.05], [-0.72, 0.4], [-1.05, -0.15], [-1.0, -0.62], [-0.62, -0.92], [-0.22, -0.82], [0, -0.45],
				[0.22, -0.82], [0.62, -0.92], [1.0, -0.62], [1.05, -0.15], [0.72, 0.4],
			]), color)
		"Wellspring":  # a drop, and the rings that it makes
			on.draw_colored_polygon(_points(at, r, [
				[0, -1.2], [0.32, -0.55], [0.42, -0.2], [0.26, 0.12], [0, 0.22], [-0.26, 0.12], [-0.42, -0.2], [-0.32, -0.55],
			]), color)
			for ring: Array in [[0.55, 0.55, 1.0], [1.15, 0.8, 0.6]]:
				var line := PackedVector2Array()
				for i in 13:
					line.append(at + Vector2(cos(i * PI / 12) * ring[0], ring[1] + sin(i * PI / 12) * 0.3 * ring[0]) * r)
				on.draw_polyline(line, Color(color, ring[2] * color.a), r * 0.15, true)
		"Recall":  # the way home
			on.draw_colored_polygon(_points(at, r, [[0, -1.1], [1.15, -0.05], [-1.15, -0.05]]), color)
			for wall: Array in [[[-0.75, 0.05], [-0.28, 0.05], [-0.28, 0.95], [-0.75, 0.95]], [[0.28, 0.05], [0.75, 0.05], [0.75, 0.95], [0.28, 0.95]]]:
				on.draw_colored_polygon(_points(at, r, wall), color)
			on.draw_colored_polygon(_points(at, r, [[-0.3, 0.05], [0.3, 0.05], [0.3, 0.35], [-0.3, 0.35]]), color)
		_:
			text(on, name.left(2), at + Vector2(0, r * 0.6), int(r * 1.5), color, MIDDLE, 0.0, 0)


static func _points(at: Vector2, r: float, spots: Array) -> PackedVector2Array:
	return PackedVector2Array(spots.map(func(spot: Array) -> Vector2: return at + Vector2(spot[0], spot[1]) * r))


## A small tower, or a castle.
static func building(on: CanvasItem, at: Vector2, castle: bool, color: Color) -> void:
	on.draw_rect(Rect2(at + Vector2(-3.5, -3), Vector2(7, 9)), color)
	var roof := [at + Vector2(-5.5, -3), at + Vector2(0, -10), at + Vector2(5.5, -3)]
	on.draw_colored_polygon(PackedVector2Array(roof), color)
	if castle:
		on.draw_rect(Rect2(at + Vector2(-8, 0), Vector2(16, 6)), color)
