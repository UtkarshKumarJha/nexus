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
var _faces := {}  ## [hero, team] -> its portrait
var _waits := {}  ## [hero, ability] -> how long the wait was when it began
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
		_words(status, size / 2.0, 22, Palette.TEXT)
		return
	var duel := names.size() == 2
	if duel:
		_score()
		for id: int in heroes:
			_card(id)
	else:
		_clock(Vector2(size.x / 2.0, 34))
		_team(0, Vector2(MARGIN, MARGIN))
		_team(1, size - Vector2(WIDTH, _height(1)) - Vector2(MARGIN, MARGIN))
	_feed.draw(self, Vector2(size.x - MARGIN - 10, MARGIN + 16), time, speed)
	if not world.whole and world.map:
		var map := Vector2(Minimap.WIDTH, Minimap.height(world.map))
		Minimap.draw(self, world, Vector2(MARGIN, MARGIN if duel else size.y - MARGIN - map.y))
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


## Names, kills and buildings of a duel, with the clock in the middle.
func _score() -> void:
	var middle := Vector2(size.x / 2.0, 34)
	for team in 2:
		var out := -1.0 if team == 0 else 1.0
		var color := Palette.TEAM[team]
		var wing := Rect2(middle + Vector2(-292 if team == 0 else 40, -22), Vector2(252, 46))
		Kit.panel(self, wing, Color(color, 0.75), Palette.PANEL.lerp(Color(Palette.DEEP[team], 0.9), 0.55))
		var hero: Dictionary = heroes.get(team, {})
		var kills := str(int(hero.get("kills", 0)))
		Kit.text(self, kills, middle + Vector2(out * 78, 12), 32, Palette.TEXT, Kit.MIDDLE)
		var end := Kit.RIGHT if team == 0 else Kit.LEFT
		var who := _name_of(hero) if hero else ""
		Kit.text(self, who, middle + Vector2(out * 104, -2), 18, color.lightened(0.25), end, 176.0)
		for i in 2:
			var share: float = [towers, bases][i][team]
			var start := middle.x + out * (112 + 88 * i)
			Kit.building(self, Vector2(start, 48), i == 1, color if share > 0.0 else Color("59616b"))
			var left := start + 12 if team == 1 else start - 12 - 58
			Kit.bar(self, Rect2(left, 44, 58, 6), share, color)
	_clock(middle)


func _clock(middle: Vector2) -> void:
	var left := maxi(ceili(time_limit - time), 0)
	Kit.panel(self, Rect2(middle - Vector2(54, 26), Vector2(108, 54)), Color(Palette.GOLD, 0.75))
	var color := Palette.GOLD if left <= 30 else Palette.TEXT
	Kit.text(self, "%d:%02d" % [left / 60, left % 60], middle + Vector2(0, 11), 30, color, Kit.MIDDLE)


## Everything about one hero of a duel: blue at the left, red at the right.
func _card(id: int) -> void:
	var hero: Dictionary = heroes[id]
	var team := id % 2
	var color := Palette.TEAM[team]
	var room := Vector2(330, 104)
	var corner := Vector2(MARGIN if team == 0 else size.x - MARGIN - room.x, size.y - MARGIN - room.y)
	Kit.panel(self, Rect2(corner, room), Color(color, 0.7), Palette.PANEL.lerp(Color(Palette.DEEP[team], 0.9), 0.4), 14)
	var alive: bool = hero.get("hp", 0.0) > 0.0
	var face := corner + Vector2(54 if team == 0 else room.x - 54, 52)
	Kit.portrait(self, face, 41.0, _face(hero), team, alive or not hero.has("hp"))
	Kit.badge(self, face + Vector2(34 if team == 0 else -34, 32), 13.0, int(hero.level))
	var x := corner.x + (112 if team == 0 else 14)
	if not hero.has("hp"):
		Kit.text(self, "Out of sight", Vector2(x, corner.y + 58), 20, Palette.MUTED)
		return
	if not alive:
		Kit.text(self, str(ceili(hero.back_in)), face + Vector2(0, 15), 40, Palette.TEXT, Kit.MIDDLE)
		Kit.text(self, "Defeated", Vector2(x, corner.y + 50), 22, Palette.TEXT)
		Kit.text(self, "Back in %d s" % ceili(hero.back_in), Vector2(x, corner.y + 74), 16, Palette.MUTED)
		return
	var bar := Rect2(x, corner.y + 14, 204, 18)
	Kit.bar(self, bar, hero.hp / hero.max_hp, color, 0.0, hero.shield / hero.max_hp)
	var health := "%d / %d" % [ceili(hero.hp), hero.max_hp]
	Kit.text(self, health, bar.get_center() + Vector2(0, 5), 14, Palette.TEXT, Kit.MIDDLE, 0.0, 4)
	Kit.bar(self, Rect2(x, corner.y + 37, 204, 7), hero.mana / hero.max_mana, Palette.MANA)
	for i in 2:
		var ability: Dictionary = hero.abilities[i]
		var key := [id, i]
		_waits[key] = maxf(_waits.get(key, 0.0), ability.wait) if ability.wait > 0.0 else 0.0
		var box := Rect2(x + 46 * i, corner.y + 53, 40, 40)
		Kit.ability(self, box, ability.name, ability.wait, _waits[key], team, ["Q", "W"][i] if id == mine else "")
	_small(_doing(hero), Vector2(x + 98, corner.y + 78), 13, Palette.MUTED)


func _face(hero: Dictionary) -> Texture2D:
	var who := [hero.hero, int(hero.id) % 2]
	if not _faces.has(who):
		_faces[who] = Portrait.new({"kind": "hero", "hero": who[0], "team": who[1]})
		add_child(_faces[who])
	return _faces[who].get_texture()


func _notice(text: String, points: int, color: Color) -> void:
	_words(text, Vector2(size.x / 2.0, size.y - 34), points, color)


func _team(team: int, corner: Vector2) -> void:
	var height := _height(team)
	Kit.panel(self, Rect2(corner, Vector2(WIDTH, height)), Color(Palette.TEAM[team], 0.7))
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
		var whom := "a " + str(target.kind)
		if target.kind == "hero":
			whom = "the hero" if names.size() == 2 else _name_of(target)
		return "Attacks " + whom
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
	var middle := size / 2.0 - Vector2(0, table / 2.0 + 20.0)
	_scores(middle.y + 88.0)
	var color := Palette.TEXT if outcome == "draw" else Palette.TEAM[team]
	draw_rect(Rect2(0, middle.y - 74, size.x, 148), Color(0.02, 0.03, 0.05, 0.62))
	for y: float in [-74.0, 71.0]:
		draw_rect(Rect2(0, middle.y + y, size.x, 3), Color(color, 0.8))
	if outcome == "draw":
		_words("DRAW", middle, 64, color)
		return
	_words("%s WINS" % ["BLUE", "RED"][team], middle - Vector2(0, 18), 68, color.lightened(0.15))
	var how := "destroyed the base" if bases[1 - team] <= 0.0 else "healthier buildings when time ran out"
	if names.size() == 2:
		how = "%s, %s" % [names[team], how]
	_words(how, middle + Vector2(0, 42), 19, Palette.TEXT)


func _bar(corner: Vector2, width: float, height: float, share: float, color: Color) -> void:
	Kit.bar(self, Rect2(corner, Vector2(width, height)), share, color)


func _left(text: String, at: Vector2, points: int, color: Color) -> void:
	Kit.text(self, text, at, points, color, Kit.LEFT, 0.0, 0)


func _right(text: String, at: Vector2, points: int, color: Color) -> void:
	Kit.text(self, text, at, points, color, Kit.RIGHT, 0.0, 0)


## In the plain font, which is easier to read when it is small.
func _small(text: String, at: Vector2, points: int, color: Color) -> void:
	draw_string(ThemeDB.fallback_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, 112, points, color)


func _words(text: String, middle: Vector2, points: int, color: Color) -> void:
	var rows := text.split("\n")
	for i in rows.size():
		var down := (i - rows.size() / 2.0 + 0.8) * points * 1.25
		Kit.text(self, rows[i], middle + Vector2(0, down), points, color, Kit.MIDDLE)
