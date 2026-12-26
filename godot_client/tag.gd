class_name Tag
extends Node2D
## Health of one unit, and for a hero also mana, shield and level. Drawn again only when one of
## them changes by a pixel.

const HERO := Vector2(100, 13)
const BUILDING := Vector2(112, 10)
const SMALL := Vector2(38, 5)
const FALLS := 0.5  ## share of the bar in a second, for the part that was just lost

var raised := 0.0  ## pixels, to make room for the bar of somebody in front
var _unit := {}
var _lost := 0.0  ## share of health until a moment ago
var _shown := []  ## what is drawn now, in pixels


func _init() -> void:
	show_behind_parent = true  # numbers fly in front


func show_unit(unit: Dictionary) -> void:
	_unit = unit
	var share: float = unit.hp / unit.max_hp
	_lost = maxf(share, _lost - FALLS * get_process_delta_time())
	var room: Vector2 = {"hero": HERO, "tower": BUILDING, "base": BUILDING}.get(unit.kind, SMALL)
	var now := [roundi(room.x * share), roundi(room.x * _lost), unit.max_hp]
	if unit.kind == "hero":
		var mana := roundi(HERO.x * unit.mana / unit.max_mana)
		now.append_array([mana, roundi(HERO.x * unit.shield / unit.max_hp), unit.level, _way_home(unit)])
	if now != _shown:
		_shown = now
		queue_redraw()


## How much of a recall is done, in pixels.
static func _way_home(unit: Dictionary) -> int:
	return roundi(HERO.x * (1.0 - unit.recall / Figure.recall_time)) if unit.recall > 0.0 else 0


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
	draw_multiline(marks, Kit.DARK, 1.0)
	var below := Rect2(corner + Vector2(0, HERO.y + 2), Vector2(HERO.x, 4))
	Kit.bar(self, below, _unit.mana / _unit.max_mana, Palette.MANA)
	Kit.badge(self, corner + Vector2(-9, 8), 12.0, int(_unit.level))
	if _unit.recall > 0.0:
		var home := Rect2(corner + Vector2(0, -14), Vector2(HERO.x, 5))
		Kit.bar(self, home, _way_home(_unit) / HERO.x, Palette.PALE[int(_unit.team)])
		Kit.text(self, "RECALL", home.position + Vector2(HERO.x / 2, -4), 12, Palette.TEXT, Kit.MIDDLE)


func _bar(corner: Vector2, room: Vector2) -> void:
	var shield: float = _unit.get("shield", 0.0) / _unit.max_hp
	Kit.bar(self, Rect2(corner, room), _unit.hp / _unit.max_hp, Palette.TEAM[int(_unit.team)], _lost, shield)
