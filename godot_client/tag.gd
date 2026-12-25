class_name Tag
extends Node2D
## Health of one unit, and for a hero also mana, shield and level. Drawn again only when one of
## them changes by a pixel.

const HERO := Vector2(96, 11)
const BUILDING := Vector2(112, 10)
const SMALL := Vector2(38, 5)
const DARK := Color(0.02, 0.035, 0.05, 0.9)

var _unit := {}
var _shown := []  ## what is drawn now, in pixels


func _init() -> void:
	show_behind_parent = true  # numbers fly in front


func show_unit(unit: Dictionary) -> void:
	_unit = unit
	var room: Vector2 = {"hero": HERO, "tower": BUILDING, "base": BUILDING}.get(unit.kind, SMALL)
	var now := [roundi(room.x * unit.hp / unit.max_hp), unit.max_hp]
	if unit.kind == "hero":
		var mana := roundi(HERO.x * unit.mana / unit.max_mana)
		now.append_array([mana, roundi(HERO.x * unit.shield / unit.max_hp), unit.level])
	if now != _shown:
		_shown = now
		queue_redraw()


func _draw() -> void:
	match _unit.kind:
		"hero": _hero()
		"tower", "base": _bar(Vector2(-BUILDING.x / 2, 0), BUILDING)
		_:
			if _unit.hp < _unit.max_hp:
				_bar(Vector2(-SMALL.x / 2, 0), SMALL)


func _hero() -> void:
	var corner := Vector2(9 - HERO.x / 2, -10)
	_bar(corner, HERO)
	var marks := PackedVector2Array()
	for i in range(1, ceili(_unit.max_hp / 100.0)):  # one for every 100 hp
		var x: float = corner.x + HERO.x * i * 100.0 / _unit.max_hp
		marks.append_array([Vector2(x, corner.y), Vector2(x, corner.y + HERO.y * 0.6)])
	draw_multiline(marks, DARK, 1.0)
	if _unit.shield > 0.0:
		var width: float = HERO.x * minf(_unit.shield / _unit.max_hp, 1.0)
		draw_rect(Rect2(corner, Vector2(width, 3)), Color.WHITE)
	var below := corner + Vector2(0, HERO.y + 1)
	draw_rect(Rect2(below - Vector2(2, 0), Vector2(HERO.x + 4, 6)), DARK)
	draw_rect(Rect2(below, Vector2(HERO.x * _unit.mana / _unit.max_mana, 4)), Palette.MANA)
	var badge := corner + Vector2(-9, 8)
	draw_circle(badge, 12.5, DARK, true, -1, true)
	draw_circle(badge, 11.5, Palette.GOLD, false, 1.5, true)
	write(self, str(int(_unit.level)), badge + Vector2(-15, 5.5), 30, 15, Palette.TEXT)


func _bar(corner: Vector2, room: Vector2) -> void:
	draw_rect(Rect2(corner - Vector2(2, 2), room + Vector2(4, 4)), DARK)
	var full := Vector2(room.x * clampf(_unit.hp / _unit.max_hp, 0, 1), room.y)
	draw_rect(Rect2(corner, full), Palette.TEAM[int(_unit.team)])
	draw_rect(Rect2(corner, Vector2(full.x, room.y * 0.4)), Color(1, 1, 1, 0.28))


static func write(on: CanvasItem, text: String, at: Vector2, width: float, points: int, color: Color) -> void:
	var font := ThemeDB.fallback_font
	var edge := Color(0, 0, 0, 0.8 * color.a)
	on.draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_CENTER, width, points, 5, edge)
	on.draw_string(font, at, text, HORIZONTAL_ALIGNMENT_CENTER, width, points, color)
