extends Control
## Health above every unit, and the numbers that float up from them. Drawn over the 3D world, so
## they stay sharp and equally large at every distance.

const HERO := Vector2(96, 11)
const BUILDING := Vector2(112, 10)
const SMALL := Vector2(38, 5)
const DARK := Color(0.02, 0.035, 0.05, 0.9)

var world: Node3D


func _process(_delta: float) -> void:
	queue_redraw()


func _draw() -> void:
	for unit: Dictionary in world.living():
		var figure: Figure = world.figures.get(int(unit.id))
		if figure == null or not figure.seen:
			continue
		var top: Vector2 = world.camera.unproject_position(figure.position + Vector3(0, figure.height, 0))
		match unit.kind:
			"hero": _hero(unit, top)
			"tower", "base": _bar(top - Vector2(BUILDING.x / 2, 0), BUILDING, unit)
			_:
				if unit.hp < unit.max_hp:
					_bar(top - Vector2(SMALL.x / 2, 0), SMALL, unit)
	for word: Dictionary in world.effects.words:
		var done: float = word.age / word.life
		var spot: Vector2 = world.camera.unproject_position(word.at) - Vector2(80, 34 * sqrt(done))
		var faded := Color(word.color, 1.0 - done * done)
		_text(word.text, spot, 160, word.points, faded)


func _hero(unit: Dictionary, top: Vector2) -> void:
	var corner := top - Vector2(HERO.x / 2 - 9, 10)
	_bar(corner, HERO, unit)
	var marks := PackedVector2Array()
	for i in range(1, ceili(unit.max_hp / 100.0)):  # one for every 100 hp
		var x: float = corner.x + HERO.x * i * 100.0 / unit.max_hp
		marks.append_array([Vector2(x, corner.y), Vector2(x, corner.y + HERO.y * 0.6)])
	draw_multiline(marks, DARK, 1.0)
	if unit.shield > 0.0:
		var width: float = HERO.x * minf(unit.shield / unit.max_hp, 1.0)
		draw_rect(Rect2(corner, Vector2(width, 3)), Color.WHITE)
	var below := corner + Vector2(0, HERO.y + 1)
	draw_rect(Rect2(below - Vector2(2, 0), Vector2(HERO.x + 4, 6)), DARK)
	draw_rect(Rect2(below, Vector2(HERO.x * unit.mana / unit.max_mana, 4)), Palette.MANA)
	var badge := corner + Vector2(-9, 8)
	draw_circle(badge, 12.5, DARK, true, -1, true)
	draw_circle(badge, 11.5, Palette.GOLD, false, 1.5, true)
	_text(str(int(unit.level)), badge + Vector2(-15, 5.5), 30, 15, Palette.TEXT)


func _bar(corner: Vector2, room: Vector2, unit: Dictionary) -> void:
	draw_rect(Rect2(corner - Vector2(2, 2), room + Vector2(4, 4)), DARK)
	var color := Palette.TEAM[int(unit.team)]
	var full := Vector2(room.x * clampf(unit.hp / unit.max_hp, 0, 1), room.y)
	draw_rect(Rect2(corner, full), color)
	draw_rect(Rect2(corner, Vector2(full.x, room.y * 0.4)), Color(1, 1, 1, 0.28))


func _text(text: String, at: Vector2, width: float, points: int, color: Color) -> void:
	var font := ThemeDB.fallback_font
	draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_CENTER, width, points, 5, Color(0, 0, 0, 0.8 * color.a))
	draw_string(font, at, text, HORIZONTAL_ALIGNMENT_CENTER, width, points, color)
