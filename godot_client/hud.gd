extends Control
## Names, clock, health of both sides, and who won.

const PANEL := Vector2(268, 118)
const MARGIN := 18.0

var names: Array = ["", ""]
var time_limit := 0.0
var time := 0.0
var outcome := "ongoing"
var status := "Connecting ..."
var heroes := [{}, {}]
var towers := [0.0, 0.0]  ## share of hp left
var bases := [0.0, 0.0]
var open_seats: Array = []  ## seats that wait for a person
var mine := -1  ## the side this client plays, or -1


func start(welcome: Dictionary) -> void:
	names = welcome.names
	time_limit = welcome.time_limit
	outcome = "ongoing"


func show_snapshot(snapshot: Dictionary) -> void:
	time = snapshot.time
	outcome = snapshot.outcome
	towers = [0.0, 0.0]
	bases = [0.0, 0.0]
	for unit: Dictionary in snapshot.units:
		var team := int(unit.team)
		match unit.kind:
			"hero": heroes[team] = unit
			"tower": towers[team] = unit.hp / unit.max_hp
			"base": bases[team] = unit.hp / unit.max_hp
	queue_redraw()


func show_seats(seats: Array) -> void:
	open_seats = seats
	queue_redraw()


func show_mine(team: int) -> void:
	mine = team
	queue_redraw()


func show_status(text: String) -> void:
	status = text
	queue_redraw()


func _draw() -> void:
	if status != "":
		_words(status, size / 2.0, 20, Palette.TEXT)
		return
	_clock()
	_team(0, Vector2(MARGIN, MARGIN))
	_team(1, size - PANEL - Vector2(MARGIN, MARGIN))
	if outcome != "ongoing":
		_result()
	elif open_seats and mine < 0:
		_notice("Press Enter to play %s" % ["blue", "red"][int(open_seats[0])], 22, Palette.GOLD)
	elif open_seats:
		_notice("Waiting for the other player", 18, Palette.TEXT)
	elif mine >= 0:
		_notice("Right click: walk or attack      Q  Lance      W  Slipstep      S  Stop", 14, Palette.MUTED)


func _notice(text: String, points: int, color: Color) -> void:
	_words(text, Vector2(size.x / 2.0, size.y - 34), points, color)


func _clock() -> void:
	var left := maxi(ceili(time_limit - time), 0)
	var middle := Vector2(size.x / 2.0, 34)
	_box(Rect2(middle - Vector2(52, 20), Vector2(104, 40)))
	var urgent := left <= 30
	var color := Palette.GOLD if urgent else Palette.TEXT
	_words("%d:%02d" % [left / 60, left % 60], middle, 24, color)


func _team(team: int, corner: Vector2) -> void:
	_box(Rect2(corner, PANEL))
	draw_rect(Rect2(corner, Vector2(4, PANEL.y)), Palette.TEAM[team])
	var hero: Dictionary = heroes[team]
	if hero.is_empty():
		return
	var x := corner.x + 16
	_left(names[team], Vector2(x, corner.y + 24), 17, Palette.TEAM[team])
	var score := "Lv %d    %d / %d" % [hero.level, hero.kills, hero.deaths]
	_right(score, Vector2(corner.x + PANEL.x - 14, corner.y + 24), 14, Palette.TEXT)
	var width := PANEL.x - 30
	_bar(Vector2(x, corner.y + 34), width, 9, hero.hp / hero.max_hp, Palette.TEAM[team])
	_bar(Vector2(x, corner.y + 46), width, 4, hero.mana / hero.max_mana, Palette.MANA)
	if hero.hp <= 0.0:
		_left("Back in %d s" % ceili(hero.waits.respawn), Vector2(x, corner.y + 72), 14, Palette.GOLD)
	else:
		var keys := ["Q  ", "W  "] if team == mine else ["", ""]
		_ability(keys[0] + "Lance", hero.waits.lance, Vector2(x, corner.y + 58), Palette.TEAM[team])
		_ability(keys[1] + "Slipstep", hero.waits.slipstep, Vector2(x + 122, corner.y + 58), Palette.TEAM[team])
	_left("Tower", Vector2(x, corner.y + 103), 12, Palette.MUTED)
	_bar(Vector2(x + 40, corner.y + 94), 70, 8, towers[team], Palette.TEAM[team])
	_left("Base", Vector2(x + 124, corner.y + 103), 12, Palette.MUTED)
	_bar(Vector2(x + 158, corner.y + 94), 80, 8, bases[team], Palette.TEAM[team])


func _ability(label: String, wait: float, corner: Vector2, color: Color) -> void:
	var ready := wait <= 0.0
	var box := Rect2(corner, Vector2(116, 24))
	draw_rect(box, Color(color, 0.22) if ready else Color(1, 1, 1, 0.05))
	draw_rect(box, Color(color, 0.8) if ready else Color(1, 1, 1, 0.12), false, 1.0)
	var text := label if ready else "%s  %d" % [label, ceili(wait)]
	_left(text, corner + Vector2(9, 17), 13, Palette.TEXT if ready else Palette.MUTED)


func _result() -> void:
	var team := 0 if outcome == "blue_win" else 1
	var middle := size / 2.0
	_box(Rect2(middle - Vector2(230, 62), Vector2(460, 124)))
	if outcome == "draw":
		_words("DRAW", middle, 38, Palette.TEXT)
		return
	_words("%s WINS" % ["BLUE", "RED"][team], middle - Vector2(0, 16), 38, Palette.TEAM[team])
	var how := "destroyed the base" if bases[1 - team] <= 0.0 else "healthier buildings when time ran out"
	_words("%s, %s" % [names[team], how], middle + Vector2(0, 30), 15, Palette.TEXT)


func _box(box: Rect2) -> void:
	draw_rect(box, Palette.PANEL)
	draw_rect(box, Color(1, 1, 1, 0.09), false, 1.0)


func _bar(corner: Vector2, width: float, height: float, share: float, color: Color) -> void:
	draw_rect(Rect2(corner, Vector2(width, height)), Color(1, 1, 1, 0.08))
	draw_rect(Rect2(corner, Vector2(width * clampf(share, 0, 1), height)), color)


func _left(text: String, at: Vector2, points: int, color: Color) -> void:
	draw_string(ThemeDB.fallback_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, points, color)


func _right(text: String, at: Vector2, points: int, color: Color) -> void:
	var width := ThemeDB.fallback_font.get_string_size(text, 0, -1, points).x
	_left(text, at - Vector2(width, 0), points, color)


func _words(text: String, middle: Vector2, points: int, color: Color) -> void:
	var font := ThemeDB.fallback_font
	var block := font.get_multiline_string_size(text, HORIZONTAL_ALIGNMENT_CENTER, -1, points)
	var line := font.get_height(points)
	var start := middle + Vector2(-block.x / 2.0, -block.y / 2.0 + font.get_ascent(points))
	for i in text.split("\n").size():
		var row := text.split("\n")[i]
		draw_string(
			font, start + Vector2(0, i * line), row, HORIZONTAL_ALIGNMENT_CENTER, block.x, points, color
		)
