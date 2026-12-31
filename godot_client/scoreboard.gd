class_name Scoreboard
## What everybody did so far, as a table. The server counts; players see the numbers of a match
## that is still going on only after its end.

const WIDTH := 744.0
const ROW := 26.0
const COLUMNS := {  ## title -> [name in the server's message, right edge]
	"Damage to heroes": ["hero_damage", 432.0],
	"to buildings": ["building_damage", 536.0],
	"Healing": ["healing", 622.0],
}


static func height(heroes: int) -> float:
	return ROW * (heroes + 1) + 14.0


static func draw(
	on: CanvasItem, corner: Vector2, heroes: Dictionary, stats: Array, name_of: Callable
) -> void:
	var box := Rect2(corner, Vector2(WIDTH, height(heroes.size())))
	Kit.panel(on, box, Kit.GOLD)
	var y := corner.y + 21.0
	_right(on, "Level", corner.x + 212, y, Palette.MUTED)
	_right(on, "Kills / deaths", corner.x + 306, y, Palette.MUTED)
	for title: String in COLUMNS:
		_right(on, title, corner.x + COLUMNS[title][1], y, Palette.MUTED)
	_right(on, "Items", corner.x + 674, y, Palette.MUTED)
	var ids := heroes.keys()
	ids.sort_custom(func(a: int, b: int) -> bool: return [a % 2, a] < [b % 2, b])
	for id: int in ids:
		y += ROW
		var hero: Dictionary = heroes[id]
		var color := Palette.TEAM[id % 2]
		Kit.text(on, name_of.call(hero), Vector2(corner.x + 16, y), 15, color, Kit.LEFT, 150.0, 0)
		_right(on, str(int(hero.level)), corner.x + 212, y, Palette.TEXT)
		_right(on, "%d / %d" % [hero.kills, hero.deaths], corner.x + 306, y, Palette.TEXT)
		for title: String in COLUMNS:
			var value := "-" if stats.is_empty() else str(int(stats[id][COLUMNS[title][0]]))
			_right(on, value, corner.x + COLUMNS[title][1], y, Palette.TEXT)
		var items: Array = hero.get("items", [])
		for i in items.size():
			Kit.item(on, Rect2(corner.x + 642 + 23 * i, y - 15, 20, 20), items[i])


static func _right(on: CanvasItem, text: String, x: float, y: float, color: Color) -> void:
	var font := ThemeDB.fallback_font
	var width := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
	on.draw_string(font, Vector2(x - width, y), text, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, color)
