extends Control
## Names, clock, health of both sides, and who won.

const WIDTH := 268.0
const MARGIN := 18.0
const HERO := 52.0  ## height of a hero's part of the panel
const PAUSE := 100  ## milliseconds between two pictures of the panels: nobody reads faster
const ABILITIES := 54.0  ## added for the heroes whose abilities and orders are shown

var names: Array = ["", ""]
var time_limit := 0.0
var time := 0.0
var speed := 1.0  ## of the match: 2 is twice as fast
var outcome := "ongoing"
var status := "Connecting ..."
var heroes := {}  ## id -> newest state
var lanes := 1  ## and so many towers in each team
var towers := [0.0, 0.0]  ## share of hp left, of all of them together
var bases := [0.0, 0.0]
var open_seats: Array = []  ## seats that wait for a person
var mine := -1  ## the hero this client plays, or -1
var world: Node3D
var stats: Array = []  ## what each hero did so far, when the server tells
var _feed := Feed.new()
var _drawn := 0  ## when, in milliseconds


func start(welcome: Dictionary) -> void:
	names = welcome.names
	time_limit = welcome.time_limit
	lanes = welcome.map.lanes.size()
	outcome = "ongoing"
	stats = []
	_feed.clear()


func show_stats(counted: Array) -> void:
	stats = counted
	queue_redraw()


func tell(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	_feed.add(event, source, target, time, _name_of)


func show_snapshot(snapshot: Dictionary) -> void:
	time = snapshot.time
	var news: bool = outcome != snapshot.outcome
	outcome = snapshot.outcome
	towers = [0.0, 0.0]
	bases = [0.0, 0.0]
	heroes = {}
	for unit: Dictionary in snapshot.units:
		var team := int(unit.team)
		match unit.kind:
			"hero": heroes[int(unit.id)] = unit
			"tower": towers[team] += unit.hp / unit.max_hp / lanes
			"base": bases[team] = unit.hp / unit.max_hp
	for hero: Dictionary in snapshot.hidden:
		heroes[int(hero.id)] = hero
	if news or Time.get_ticks_msec() - _drawn >= PAUSE:
		queue_redraw()


func show_seats(seats: Array) -> void:
	open_seats = seats
	queue_redraw()


func show_mine(hero: int) -> void:
	mine = hero
	queue_redraw()


func show_status(text: String) -> void:
	status = text
	queue_redraw()


func _draw() -> void:
	_drawn = Time.get_ticks_msec()
	if status != "":
		_words(status, size / 2.0, 20, Palette.TEXT)
		return
	_clock()
	_team(0, Vector2(MARGIN, MARGIN))
	_team(1, size - Vector2(WIDTH, _height(1)) - Vector2(MARGIN, MARGIN))
	_feed.draw(self, Vector2(size.x - MARGIN - 10, MARGIN + 16), time, speed)
	if not world.whole and world.map:
		Minimap.draw(self, world, Vector2(MARGIN, size.y - MARGIN))
	if outcome != "ongoing":
		_result()
	elif Input.is_key_pressed(KEY_TAB):
		_scores(size.y / 2.0 - Scoreboard.height(heroes.size()) / 2.0)
	elif open_seats and mine < 0:
		_notice("Press Enter to play %s" % ["blue", "red"][int(open_seats[0]) % 2], 22, Palette.GOLD)
	elif open_seats:
		_notice("Waiting for the other players", 18, Palette.TEXT)
	elif mine >= 0:
		_notice("Right click: walk or attack      Q, W: abilities      S: stop", 14, Palette.MUTED)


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
	var height := _height(team)
	_box(Rect2(corner, Vector2(WIDTH, height)))
	draw_rect(Rect2(corner, Vector2(4, height)), Palette.TEAM[team])
	var x := corner.x + 16
	var y := corner.y
	for id: int in _heroes_of(team):
		_hero(id, Vector2(x, y), Palette.TEAM[team])
		y += HERO + (ABILITIES if _shows_abilities(id) else 0.0)
	_left("Towers" if lanes > 1 else "Tower", Vector2(x, y + 17), 12, Palette.MUTED)
	_bar(Vector2(x + 46, y + 8), 66, 8, towers[team], Palette.TEAM[team])
	_left("Base", Vector2(x + 124, y + 17), 12, Palette.MUTED)
	_bar(Vector2(x + 158, y + 8), 80, 8, bases[team], Palette.TEAM[team])


func _heroes_of(team: int) -> Array:
	var ids := heroes.keys().filter(func(id: int) -> bool: return id % 2 == team)
	ids.sort()
	return ids


## Everyone's in a duel. In larger teams only those of the hero in the middle, for calm.
func _shows_abilities(id: int) -> bool:
	return heroes.size() <= 2 or id == (mine if mine >= 0 else world.follow)


func _height(team: int) -> float:
	var height := 32.0
	for id: int in _heroes_of(team):
		height += HERO + (ABILITIES if _shows_abilities(id) else 0.0)
	return height


func _hero(id: int, corner: Vector2, color: Color) -> void:
	var hero: Dictionary = heroes[id]
	var who: String = names[id]
	if names.size() > 2:
		who = _name_of(hero)
	_left(who, corner + Vector2(0, 24), 17 if names.size() == 2 else 14, color)
	var score := "Lv %d    %d / %d" % [hero.level, hero.kills, hero.deaths]
	var width := WIDTH - 30
	_right(score, corner + Vector2(width, 24), 14, Palette.TEXT)
	if not hero.has("hp"):
		_left("Out of sight", corner + Vector2(0, 46), 14, Palette.MUTED)
		return
	if hero.hp <= 0.0:
		_left("Back in %d s" % ceili(hero.back_in), corner + Vector2(0, 46), 14, Palette.GOLD)
		return
	_bar(corner + Vector2(0, 34), width, 9, hero.hp / hero.max_hp, color)
	_bar(corner + Vector2(0, 46), width, 4, hero.mana / hero.max_mana, Palette.MANA)
	if _shows_abilities(id):
		var keys := ["Q  ", "W  "] if id == mine else ["", ""]
		for i in 2:
			var ability: Dictionary = hero.abilities[i]
			_ability(keys[i] + ability.name, ability.wait, corner + Vector2(122 * i, 58), color)


		_left(_doing(hero), corner + Vector2(0, 98), 12, Palette.MUTED)


## Everyone plays Kestrel in a duel, so there the player's name says enough.
func _name_of(hero: Dictionary) -> String:
	var player: String = names[int(hero.id)].get_file()
	return player if names.size() == 2 else "%s  %s" % [hero.hero.capitalize(), player.left(9)]


func _doing(hero: Dictionary) -> String:
	if hero.doing == null:
		return ""
	if hero.doing.action == "attack":
		var target: Dictionary = world.known(int(hero.doing.target))
		if target.is_empty():
			return "Attacks"
		return "Attacks " + (_name_of(target) if target.kind == "hero" else "a " + target.kind)
	if hero.doing.action != "none":
		return "Casts " + hero.doing.action
	return "Walks" if hero.doing.walking else "Stands"


func _scores(top: float) -> void:
	var corner := Vector2((size.x - Scoreboard.WIDTH) / 2.0, top)
	Scoreboard.draw(self, corner, heroes, stats, _name_of)


func _ability(label: String, wait: float, corner: Vector2, color: Color) -> void:
	var ready := wait <= 0.0
	var box := Rect2(corner, Vector2(116, 24))
	draw_rect(box, Color(color, 0.22) if ready else Color(1, 1, 1, 0.05))
	draw_rect(box, Color(color, 0.8) if ready else Color(1, 1, 1, 0.12), false, 1.0)
	var text := label if ready else "%s  %d" % [label, ceili(wait)]
	_left(text, corner + Vector2(9, 17), 13, Palette.TEXT if ready else Palette.MUTED)


func _result() -> void:
	var team := 0 if outcome == "blue_win" else 1
	var table := Scoreboard.height(heroes.size())
	var middle := size / 2.0 - Vector2(0, table / 2.0 + 8.0)
	_scores(middle.y + 70.0)
	_box(Rect2(middle - Vector2(230, 62), Vector2(460, 124)))
	if outcome == "draw":
		_words("DRAW", middle, 38, Palette.TEXT)
		return
	_words("%s WINS" % ["BLUE", "RED"][team], middle - Vector2(0, 16), 38, Palette.TEAM[team])
	var how := "destroyed the base" if bases[1 - team] <= 0.0 else "healthier buildings when time ran out"
	if names.size() == 2:
		how = "%s, %s" % [names[team], how]
	_words(how, middle + Vector2(0, 30), 15, Palette.TEXT)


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
