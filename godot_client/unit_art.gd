class_name UnitArt
## How units look. Original shapes drawn in code; `pose` holds what changes from frame to frame.

const U := Iso.UNIT
const STEEL := Color("dfe8e6")


static func draw(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	match unit.kind:
		"hero":
			match unit.hero:
				"bastion": _bastion(on, unit, pose)
				"willow": _willow(on, unit, pose)
				_: _kestrel(on, unit, pose)
			_state_of_hero(on, unit, pose)
		"minion": _minion(on, unit, pose)
		"tower": _tower(on, unit, pose)
		"base": _base(on, unit, pose)
		"camp": _creature(on, unit, pose, 1.0)
		"warden": _creature(on, unit, pose, 1.9)


static func draw_lance(on: CanvasItem, tip: Vector2, along: Vector2, team: int) -> void:
	var lift := Vector2(0, -0.7 * U)
	for i in 5:
		var tail := tip + lift - along * (10.0 + i * 9.0)
		on.draw_line(tip + lift, tail, Color(Palette.TEAM[team], 0.34 - i * 0.06), 9.0 - i * 1.4)
	on.draw_line(tip + lift, tip + lift - along * 26.0, STEEL, 3.0)
	on.draw_circle(tip + lift, 4.0, Palette.PALE[team])


## A hooded falconer: cloak, beaked mask, two tail feathers and a throwing lance.
static func _kestrel(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var team := int(unit.team)
	var bob: float = absf(sin(pose.time * 11.0)) * 2.5 if pose.walking else sin(pose.time * 2.5) * 0.7
	var feet: Vector2 = pose.at
	var body := feet - Vector2(0, bob)
	var look: Vector2 = pose.look
	var side := 1.0 if look.x >= 0.0 else -1.0
	_ground_of_hero(on, unit, pose)
	var cloak := _tint(Palette.TEAM[team].darkened(0.18), pose)
	var fold := _tint(Palette.DEEP[team], pose)
	for i in 2:  # tail feathers
		var root := body + Vector2(-side * 0.25, -0.75) * U
		var end := body + Vector2(-side * (0.95 + 0.2 * i), -0.25 + 0.28 * i) * U
		on.draw_line(root, end, fold.lightened(0.1 * i), 4.0)
	on.draw_colored_polygon(
		_shape(body, [[-0.55, 0.02], [0.0, 0.16], [0.55, 0.02], [0.26, -1.3], [-0.26, -1.3]]), cloak
	)
	on.draw_colored_polygon(
		_shape(body, [[0.0, 0.16], [-side * 0.55, 0.02], [-side * 0.26, -1.3], [0.0, -1.3]]), fold
	)
	on.draw_line(
		body + Vector2(-0.33, -0.72) * U, body + Vector2(0.33, -0.72) * U, Palette.GOLD, 2.0
	)
	var hand := body + Vector2(side * 0.42, -0.85) * U
	on.draw_line(hand - look * 0.8 * U, hand + look * 1.25 * U, STEEL.darkened(0.25), 2.5)
	on.draw_line(hand + look * 0.95 * U, hand + look * 1.4 * U, Palette.PALE[team], 4.0)
	var head := body + Vector2(0, -1.55) * U
	on.draw_circle(head, 0.36 * U, fold)
	on.draw_circle(head + Vector2(side * 0.06, 0.02) * U, 0.27 * U, _tint(STEEL, pose))
	on.draw_colored_polygon(
		[
			head + Vector2(side * 0.18, -0.12) * U,
			head + Vector2(side * 0.62, 0.1) * U,
			head + Vector2(side * 0.18, 0.18) * U,
		],
		Palette.GOLD
	)
	on.draw_circle(head + Vector2(side * 0.14, -0.05) * U, 1.8, Color("10171c"))
	_hero_bars(on, unit, body - Vector2(0, 2.45 * U))


static func _ground_of_hero(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var feet: Vector2 = pose.at
	_shadow(on, feet, 0.8)
	if unit.strong > 0.0:  # a Warden's strength
		_ellipse(on, feet, (1.25 + 0.08 * sin(pose.time * 6.0)) * U, Color(Palette.GOLD, 0.3))
	on.draw_set_transform(feet, 0, Vector2(1, 0.58))
	on.draw_arc(Vector2.ZERO, 0.95 * U, 0, TAU, 32, Color(Palette.TEAM[int(unit.team)], 0.8), 2.0)
	on.draw_set_transform_matrix(Transform2D.IDENTITY)


static func _state_of_hero(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var middle: Vector2 = pose.at - Vector2(0, 0.9 * U)
	if unit.shield > 0.0:
		on.draw_circle(middle, 1.45 * U, Color(Palette.PALE[int(unit.team)], 0.16))
		on.draw_arc(middle, 1.45 * U, 0, TAU, 40, Color(Palette.PALE[int(unit.team)], 0.8), 2.0)
	if unit.held > 0.0:  # roots, or stars around the head
		for i in 5:
			var angle: float = pose.time * 4.0 + i * TAU / 5.0
			var spot: Vector2 = pose.at + Vector2(cos(angle), sin(angle) * 0.5) * 0.8 * U
			on.draw_line(spot, spot - Vector2(0, 0.45 * U), Palette.GOLD, 2.5)


## A walking keep: broad stone shoulders, a slit for the eyes, and a shield as tall as itself.
static func _bastion(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var team := int(unit.team)
	var sway: float = absf(sin(pose.time * 7.0)) * 2.0 if pose.walking else 0.0
	var body: Vector2 = pose.at - Vector2(0, sway)
	var look: Vector2 = pose.look
	var side := 1.0 if look.x >= 0.0 else -1.0
	_ground_of_hero(on, unit, pose)
	var stone := _tint(Color("7c8f92"), pose)
	on.draw_colored_polygon(
		_shape(body, [[-0.6, 0.05], [0.6, 0.05], [0.85, -1.2], [0.5, -1.55], [-0.5, -1.55], [-0.85, -1.2]]),
		stone.darkened(0.25)
	)
	on.draw_colored_polygon(
		_shape(body, [[-0.35, -0.1], [0.35, -0.1], [0.45, -1.25], [-0.45, -1.25]]),
		_tint(Palette.TEAM[team].darkened(0.2), pose)
	)
	on.draw_colored_polygon(
		_shape(body, [[-0.34, -1.4], [0.34, -1.4], [0.3, -2.05], [0.0, -2.2], [-0.3, -2.05]]), stone
	)
	on.draw_line(
		body + Vector2(-0.1 + side * 0.1, -1.78) * U, body + Vector2(0.1 + side * 0.18, -1.78) * U,
		Palette.GOLD, 3.0
	)
	var shield := body + Vector2(side * 0.75, -0.75) * U
	on.draw_colored_polygon(
		_shape(shield, [[-0.32, -0.75], [0.32, -0.75], [0.36, 0.25], [0.0, 0.7], [-0.36, 0.25]]),
		_tint(Palette.DEEP[team], pose)
	)
	on.draw_polyline(
		_shape(shield, [[-0.32, -0.75], [0.32, -0.75], [0.36, 0.25], [0.0, 0.7], [-0.36, 0.25], [-0.32, -0.75]]),
		Palette.PALE[team], 2.0
	)
	_hero_bars(on, unit, body - Vector2(0, 2.85 * U))


## A keeper of the grove: a hood of leaves and a crooked staff with a light in it.
static func _willow(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var team := int(unit.team)
	var bob: float = sin(pose.time * (8.0 if pose.walking else 2.0)) * 1.5
	var body: Vector2 = pose.at - Vector2(0, bob + 1.5)
	var side := 1.0 if pose.look.x >= 0.0 else -1.0
	_ground_of_hero(on, unit, pose)
	var leaf := _tint(Color("6fa06a"), pose)
	on.draw_colored_polygon(
		_shape(body, [[-0.5, 0.05], [0.0, 0.18], [0.5, 0.05], [0.22, -1.25], [-0.22, -1.25]]),
		_tint(Palette.TEAM[team].darkened(0.3), pose)
	)
	for i in 5:  # hanging leaves
		var x := -0.44 + 0.22 * i
		on.draw_line(
			body + Vector2(x * 0.7, -1.3) * U,
			body + Vector2(x * 1.25, -0.55 + 0.05 * sin(pose.time * 3.0 + i)) * U, leaf, 3.5
		)
	on.draw_circle(body + Vector2(0, -1.55) * U, 0.38 * U, leaf)
	on.draw_circle(body + Vector2(side * 0.1, -1.5) * U, 0.24 * U, _tint(STEEL, pose))
	on.draw_circle(body + Vector2(side * 0.18, -1.52) * U, 1.8, Color("10171c"))
	var staff := body + Vector2(side * 0.62, 0) * U
	on.draw_polyline(
		_shape(staff, [[0.0, 0.05], [0.0, -1.7], [side * 0.22, -2.0], [side * 0.05, -2.15]]),
		Color("8b6b4a"), 3.5
	)
	var glow := staff + Vector2(side * 0.05, -1.95) * U
	on.draw_circle(glow, 0.32 * U, Color(Palette.PALE[team], 0.3))
	on.draw_circle(glow, 0.16 * U, Palette.PALE[team])
	_hero_bars(on, unit, body - Vector2(0, 2.65 * U))


static func _hero_bars(on: CanvasItem, unit: Dictionary, top: Vector2) -> void:
	var team := int(unit.team)
	var width := 54.0
	var corner := top - Vector2(width / 2.0 - 7.0, 0)
	on.draw_rect(Rect2(corner - Vector2(1.5, 1.5), Vector2(width + 3, 12)), Color("0a1014"))
	on.draw_rect(Rect2(corner, Vector2(width * unit.hp / unit.max_hp, 6)), Palette.TEAM[team])
	for i in range(1, int(unit.max_hp / 100.0) + 1):
		var x: float = corner.x + width * 100.0 * i / unit.max_hp
		on.draw_line(Vector2(x, corner.y), Vector2(x, corner.y + 4), Color(0, 0, 0, 0.55), 1.0)
	var mana := Rect2(corner + Vector2(0, 7), Vector2(width * unit.mana / unit.max_mana, 2.5))
	on.draw_rect(mana, Palette.MANA)
	var badge := corner + Vector2(-9, 4.5)
	on.draw_circle(badge, 9.0, Color("0a1014"))
	on.draw_arc(badge, 8.5, 0, TAU, 20, Palette.GOLD, 1.5)
	var font := ThemeDB.fallback_font
	on.draw_string(
		font, badge + Vector2(-9, 4.5), str(int(unit.level)), HORIZONTAL_ALIGNMENT_CENTER, 18, 12,
		Palette.TEXT
	)


## Lantern sprites. The ones that fight up close carry a shield, the others an orb.
static func _minion(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var team := int(unit.team)
	var hop: float = absf(sin(pose.time * 9.0)) * 3.0 if pose.walking else 0.0
	var feet: Vector2 = pose.at
	var body := feet - Vector2(0, hop)
	var look: Vector2 = pose.look
	_shadow(on, feet, 0.48)
	var shell := _tint(Palette.DEEP[team].lightened(0.12), pose)
	on.draw_colored_polygon(
		_shape(body, [[-0.36, -0.05], [0.36, -0.05], [0.44, -0.6], [0.0, -1.02], [-0.44, -0.6]]),
		shell
	)
	on.draw_circle(body + Vector2(look.x * 0.12, -0.52) * U, 0.21 * U, Palette.PALE[team])
	on.draw_circle(body + Vector2(look.x * 0.2, -0.52) * U, 0.09 * U, Color("10171c"))
	if unit.reach > 1.0:
		var orb := body + (look * 0.62 + Vector2(0, -0.85 + sin(pose.time * 4.0) * 0.06)) * U
		on.draw_circle(orb, 0.26 * U, Color(Palette.TEAM[team], 0.35))
		on.draw_circle(orb, 0.15 * U, Palette.TEAM[team])
	else:
		var rim := body + look * 0.42 * U - Vector2(0, 0.45 * U)
		var across := look.orthogonal() * 0.34 * U
		on.draw_line(rim - across, rim + across, STEEL.darkened(0.15), 4.0)
		on.draw_circle(rim, 2.5, Palette.TEAM[team])
	if unit.hp < unit.max_hp:
		var corner := body + Vector2(-11, -1.35 * U)
		on.draw_rect(Rect2(corner - Vector2.ONE, Vector2(24, 5)), Color("0a1014"))
		on.draw_rect(Rect2(corner, Vector2(22.0 * unit.hp / unit.max_hp, 3)), Palette.TEAM[team])


## Horned beasts of moss and stone. The Warden is the same, but huge and crowned with light.
static func _creature(on: CanvasItem, unit: Dictionary, pose: Dictionary, size: float) -> void:
	var team := int(unit.team)
	var feet: Vector2 = pose.at
	var breath: float = sin(pose.time * (9.0 if pose.walking else 2.0)) * 0.05
	var side := 1.0 if pose.look.x >= 0.0 else -1.0
	var part := func(corners: Array) -> PackedVector2Array:
		return _shape(feet, corners.map(func(c: Array) -> Array: return [c[0] * side * size, c[1] * size]))
	_shadow(on, feet, 0.9 * size)
	var hide := _tint(Palette.DEEP[team], pose)
	on.draw_colored_polygon(
		part.call([[-0.85, 0.0], [0.6, 0.05], [0.85, -0.6], [0.35, -1.15 - breath], [-0.5, -1.2 - breath], [-0.95, -0.6]]),
		hide
	)
	on.draw_colored_polygon(
		part.call([[-0.6, -1.05], [-0.3, -1.45 - breath], [0.0, -1.1], [0.25, -1.35 - breath], [0.4, -0.95]]),
		_tint(Color("5f7f63"), pose)
	)
	on.draw_colored_polygon(
		part.call([[0.45, -0.95], [1.15, -0.75], [1.1, -0.35], [0.5, -0.25]]), hide.lightened(0.14)
	)
	on.draw_polyline(part.call([[0.6, -0.9], [0.85, -1.35], [1.25, -1.45]]), STEEL.darkened(0.1), 3.0 * size)
	var eye: Vector2 = part.call([[0.85, -0.65]])[0]
	on.draw_circle(eye, 2.2 * size, Palette.GOLD)
	if size > 1.5:
		for i in 3:
			var glow: Vector2 = part.call([[-0.5 + 0.4 * i, -1.6 - 0.1 * sin(pose.time * 2.0 + i)]])[0]
			on.draw_circle(glow, 7.0, Color(Palette.GOLD, 0.25))
			on.draw_circle(glow, 3.0, Palette.GOLD)
	if unit.hp < unit.max_hp:
		_building_bar(on, unit, feet - Vector2(0, 2.1 * size * U))


static func _tower(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var team := int(unit.team)
	var foot: Vector2 = pose.at
	_shadow(on, foot, 1.5)
	var light := _tint(Color("6d8083"), pose)
	var dark := _tint(Color("3e4f55"), pose)
	_ellipse(on, foot, 1.25 * U, dark.darkened(0.25))
	on.draw_colored_polygon(
		_shape(foot, [[-1.0, -0.05], [0.0, 0.5], [0.0, -3.1], [-0.55, -3.35]]), light
	)
	on.draw_colored_polygon(
		_shape(foot, [[1.0, -0.05], [0.0, 0.5], [0.0, -3.1], [0.55, -3.35]]), dark
	)
	for height in [0.9, 1.9]:
		on.draw_polyline(
			_shape(foot, [[-0.86, -height], [0.0, -height + 0.45], [0.86, -height]]),
			Color(Palette.TEAM[team], 0.85), 2.5
		)
	on.draw_colored_polygon(
		_shape(foot, [[-0.95, -3.35], [0.0, -2.9], [0.95, -3.35], [0.0, -3.85]]),
		light.lightened(0.14)
	)
	_crystal(on, foot - Vector2(0, (4.7 + sin(pose.time * 2.0) * 0.1) * U), 0.62 * U, team)
	_building_bar(on, unit, foot - Vector2(0, 6.0 * U))


static func _base(on: CanvasItem, unit: Dictionary, pose: Dictionary) -> void:
	var team := int(unit.team)
	var foot: Vector2 = pose.at
	_shadow(on, foot, 2.1)
	_ellipse(on, foot + Vector2(0, 0.25 * U), 1.95 * U, Color("2b3a40"))
	_ellipse(on, foot, 1.75 * U, _tint(Color("55686c"), pose))
	_ellipse(on, foot - Vector2(0, 0.12 * U), 1.2 * U, Palette.DEEP[team])
	_crystal(on, foot - Vector2(0, (2.3 + sin(pose.time * 1.4) * 0.14) * U), 1.15 * U, team)
	if pose.guarded:  # it cannot be hurt while its tower stands
		var dome := foot - Vector2(0, 1.6 * U)
		on.draw_circle(dome, 2.5 * U, Color(Palette.TEAM[team], 0.07))
		on.draw_arc(dome, 2.5 * U, 0, TAU, 48, Color(Palette.TEAM[team], 0.38), 1.5)
	_building_bar(on, unit, foot - Vector2(0, 4.9 * U))


static func _crystal(on: CanvasItem, middle: Vector2, size: float, team: int) -> void:
	for i in 3:
		on.draw_circle(middle, size * (1.9 - i * 0.35), Color(Palette.TEAM[team], 0.08))
	var top := middle - Vector2(0, size * 1.35)
	var bottom := middle + Vector2(0, size * 1.35)
	var left := middle - Vector2(size * 0.75, 0)
	var right := middle + Vector2(size * 0.75, 0)
	var front := middle + Vector2(-size * 0.12, size * 0.22)
	on.draw_colored_polygon([top, left, front], Palette.PALE[team])
	on.draw_colored_polygon([top, front, right], Palette.TEAM[team])
	on.draw_colored_polygon([bottom, front, left], Palette.TEAM[team].darkened(0.15))
	on.draw_colored_polygon([bottom, right, front], Palette.DEEP[team])


static func _building_bar(on: CanvasItem, unit: Dictionary, top: Vector2) -> void:
	var width := 74.0
	var corner := top - Vector2(width / 2.0, 0)
	on.draw_rect(Rect2(corner - Vector2(1.5, 1.5), Vector2(width + 3, 9)), Color("0a1014"))
	var full := Vector2(width * unit.hp / unit.max_hp, 6)
	on.draw_rect(Rect2(corner, full), Palette.TEAM[int(unit.team)])


static func _shadow(on: CanvasItem, spot: Vector2, radius: float) -> void:
	_ellipse(on, spot, radius * U, Color(0, 0, 0, 0.32))


static func _ellipse(on: CanvasItem, middle: Vector2, radius: float, color: Color) -> void:
	on.draw_set_transform(middle, 0, Vector2(1, 0.58))
	on.draw_circle(Vector2.ZERO, radius, color)
	on.draw_set_transform_matrix(Transform2D.IDENTITY)


static func _shape(origin: Vector2, corners: Array) -> PackedVector2Array:
	var points := PackedVector2Array()
	for corner: Array in corners:
		points.append(origin + Vector2(corner[0], corner[1]) * U)
	return points


static func _tint(color: Color, pose: Dictionary) -> Color:
	return color.lerp(Color.WHITE, 0.75 * pose.flash)
