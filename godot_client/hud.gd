extends Control
## Names, clock, health of both sides, and who won.

signal ended(winner: int)  ## the result is shown: 0 is blue, 1 red, -1 nobody

const MARGIN := 18.0
const PAUSE := 100  ## milliseconds between two pictures of the panels: nobody reads faster
const ROW := Vector2(276, 68)  ## what a hero gets in the list of its team
const CARD := Vector2(396, 142)
const SPECTACLE := 3.2  ## seconds in which a nexus bursts and nothing covers it
const WIDE := 270.0  ## what is beside the face in a card
const KEYS := ["Q", "W", "R", "D", "F", "B"]  ## of the abilities, see orders.gd
const SHOP := Vector2(454, 112)
const REFUSED := 260  ## milliseconds that a button shows red
const GOODS := 48.0  ## what an item is wide in the shop

var names: Array = ["", ""]
var time_limit := 0.0
var ultimate_level := 1
var recall_time := 1.0
var time := 0.0
var speed := 1.0  ## of the match: 2 is twice as fast
var outcome := "ongoing"
var status := "Connecting ..."
var _ended := false  ## and it is time for the result
var heroes := {}  ## id -> newest state
var shop: Array = []  ## what the server sells: item, name, cost, effect
var slots := 4  ## for items
var mana := {}  ## name of a hero -> what its abilities cost
var home := Vector3.ZERO  ## how far the fountains are from the middle, and how wide: x and radius
var siege := 1.0  ## how much more buildings suffer by now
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
var _refused := [-1, 0]  ## the ability that one asked for in vain, and until when that is shown
var _drawn := 0  ## when, in milliseconds
var _pieces := {}  ## name -> Piece
var _crest: TextureRect  ## of the winner, while the result is shown


func _ready() -> void:
	resized.connect(_refresh)
	texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS  # pictures are finer than the screen


func start(welcome: Dictionary) -> void:
	names = welcome.names
	time_limit = welcome.time_limit
	ultimate_level = int(welcome.ultimate_level)
	recall_time = welcome.recall_time
	lanes = welcome.map.lanes.size()
	shop = welcome.shop
	slots = int(welcome.item_slots)
	mana = welcome.mana
	home = Vector3(welcome.map.fountain_x, 0, welcome.map.fountain_radius)
	siege = 1.0
	outcome = "ongoing"
	_forget_end()
	stats = []
	_feed.clear()


func show_stats(counted: Array) -> void:
	stats = counted
	_refresh()


func tell(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	_feed.add(event, source, target, time, _name_of)


func show_snapshot(snapshot: Dictionary) -> void:
	time = snapshot.time
	var news: bool = outcome != snapshot.outcome
	outcome = snapshot.outcome
	siege = snapshot.siege
	if news:
		_forget_end()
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
	if news and outcome != "ongoing":
		_end_after(SPECTACLE / clampf(speed, 1.0, 3.0) if bases.min() <= 0.0 else 0.0)
	if news or Time.get_ticks_msec() - _drawn >= PAUSE:
		_refresh()


func _end_after(seconds: float) -> void:
	if seconds > 0.0:
		await get_tree().create_timer(seconds).timeout
	if outcome == "ongoing":  # the next match began in the meantime
		return
	_ended = true
	ended.emit({"blue_win": 0, "red_win": 1}.get(outcome, -1))
	if outcome != "draw":
		_show_crest(0 if outcome == "blue_win" else 1)
	_refresh()


func _forget_end() -> void:
	_ended = false
	if _crest:
		_crest.queue_free()
		_crest = null


## It comes down on the ribbon with the name of the winner.
func _show_crest(team: int) -> void:
	_crest = TextureRect.new()
	_crest.texture = load("res://assets/panels/crest_%d.webp" % team)
	_crest.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_crest.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_crest)
	_crest.modulate.a = 0.0
	_crest.scale = 1.7 * Vector2.ONE
	var falls := _crest.create_tween().set_parallel()
	falls.tween_property(_crest, "modulate:a", 1.0, 0.25)
	falls.tween_property(_crest, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func show_seats(seats: Array) -> void:
	open_seats = seats
	_refresh()


func show_mine(hero: int) -> void:
	mine = hero
	_refresh()


func show_status(text: String) -> void:
	status = text
	_refresh()


func _refresh() -> void:
	queue_redraw()
	var gone := _pieces.duplicate()
	if status == "":
		_show_pieces(gone)
	for piece: Piece in gone.values():
		piece.hide()


## Takes those that are shown out of `gone`. To hide and show one again would have it painted anew.
func _show_pieces(gone: Dictionary) -> void:
	var health := (towers + bases).map(func(share: float) -> int: return roundi(58 * share))
	_piece(gone, "score", _score, [size, names, _left(), _kills(0), _kills(1), health, siege])
	var watched: int = mine if mine >= 0 else world.follow
	for team in 2:
		var y := MARGIN + Minimap.height() + 22.0
		for id: int in _heroes_of(team):
			var state := _state_of(heroes[id])
			if names.size() == 2 or id == watched:
				_piece(gone, "card %d" % id, _card.bind(id), state + _doings(heroes[id]))
			if names.size() > 2 and not _ended:  # the result has a table with all of them
				_piece(gone, "row %d" % id, _row.bind(id, y, id == watched), state + _waiting(heroes[id], 0.5) + [y, id == watched])
				y += ROW.y + 7.0


	if shop_open():
		_piece(gone, "shop", _shop, [size, heroes[mine].items, heroes[mine].gold, _pointed()])


## A player can buy at home, and while the hero is away. The server has the last word.
func shop_open() -> bool:
	var hero: Dictionary = heroes.get(mine, {})
	if outcome != "ongoing" or not hero.has("hp") or hero.items.size() >= slots:
		return false
	var x := home.x * (1 if mine % 2 else -1)
	return hero.hp <= 0.0 or Vector2(hero.x - x, hero.y).length() <= home.z


## The place of an item in the shop, between the cards of a duel.
func _goods(i: int) -> Rect2:
	var corner := Vector2(size.x / 2.0 - SHOP.x / 2.0, size.y - 52.0 - SHOP.y)
	return Rect2(corner + Vector2(14 + (GOODS + 6) * i, 34), Vector2.ONE * GOODS)


## The number of the item under the mouse, or -1.
func _pointed() -> int:
	for i in shop.size():
		if _goods(i).has_point(world._pointer):
			return i
	return -1


## The name of the item that a click here buys, or nothing.
func item_here() -> String:
	var i := _pointed() if shop_open() else -1
	return shop[i].item if i >= 0 else ""


func _shop(on: CanvasItem) -> void:
	var hero: Dictionary = heroes[mine]
	var pointed := _pointed()
	Kit.panel(on, Rect2(_goods(0).position - Vector2(14, 34), SHOP), Kit.GOLD)
	var line := _goods(0).position - Vector2(0, 12)
	if pointed >= 0:
		Kit.text(on, "%s: %s" % [shop[pointed].name, shop[pointed].effect], line, 15, Palette.TEXT, Kit.LEFT, SHOP.x - 28)
	else:
		Kit.text(on, "Shop: click, or press 1 to 8", line, 15, Palette.MUTED)
	for i in shop.size():
		var box := _goods(i)
		var has: bool = shop[i].item in hero.items
		var can: bool = hero.gold >= shop[i].cost and not has
		Kit.item(on, box.grow(2.0) if i == pointed and can else box, shop[i].item, can or has)
		Kit.text(on, str(i + 1), box.position + Vector2(5, 13), 12, Palette.GOLD if can else Palette.MUTED)
		var price := "owned" if has else str(int(shop[i].cost))
		Kit.text(on, price, box.position + Vector2(GOODS / 2, GOODS + 17), 13, Palette.GOLD if can else Palette.MUTED, Kit.MIDDLE)


func _piece(gone: Dictionary, title: String, paint: Callable, now: Array) -> void:
	gone.erase(title)
	if not _pieces.has(title):
		_pieces[title] = Piece.new()
		add_child(_pieces[title])
	_pieces[title].show_state(paint, now)


## All that the panels tell about a hero, as exactly as they show it.
func _state_of(hero: Dictionary) -> Array:
	var state := [size, hero.level, hero.kills, hero.deaths]
	if hero.has("hp"):
		state.append_array([hero.items, hero.gold])
		var mana := roundi(WIDE * hero.mana / hero.max_mana)
		state.append_array([ceili(hero.hp), hero.max_hp, mana, ceili(hero.shield), ceili(hero.get("back_in", 0.0))])
	return state


## And what only the large card tells.
func _doings(hero: Dictionary) -> Array:
	return [int(hero.id) == mine, _doing(hero)] + _waiting(hero, 0.05) if hero.has("hp") else []


## How long each ability still waits, in steps of so many seconds: a small clock needs few.
func _waiting(hero: Dictionary, step: float) -> Array:
	var waits: Array = hero.get("abilities", []).map(func(one: Dictionary) -> float: return snappedf(one.wait, step))
	for i in waits.size():
		waits.append(_lacks_mana(hero, i))
	return waits + [snappedf(hero.get("recall", 0.0), minf(step, 0.1)), _in_vain(hero)]


func _lacks_mana(hero: Dictionary, i: int) -> bool:
	return i < mana[hero.hero].size() and hero.mana < mana[hero.hero][i]


## The ability of this hero that was just asked for in vain, or -1.
func _in_vain(hero: Dictionary) -> int:
	return _refused[0] if int(hero.id) == mine and Time.get_ticks_msec() < _refused[1] else -1


## Whether the ability with this number could begin about now.
func can(i: int) -> bool:
	var hero: Dictionary = heroes.get(mine, {})
	if hero.get("hp", 0.0) <= 0.0:
		return false
	if i >= hero.abilities.size():
		return true
	return hero.abilities[i].wait < 0.2 and not _lacks_mana(hero, i) and (i != 2 or hero.level >= ultimate_level)


func refuse(i: int) -> void:
	_refused = [i, Time.get_ticks_msec() + REFUSED]
	_refresh()


func _kills(team: int) -> int:
	return _heroes_of(team).reduce(func(sum: int, id: int) -> int: return sum + int(heroes[id].kills), 0)


## Seconds until the end.
func _left() -> int:
	return maxi(ceili(time_limit - time), 0)


func _draw() -> void:
	_drawn = Time.get_ticks_msec()
	if status != "":
		_words(status, Vector2(size.x / 2.0, size.y * 0.9), 22, Palette.TEXT)
		return
	_feed.draw(self, Vector2(size.x - MARGIN - 10, MARGIN + 16), time, speed)
	if not world.whole and world.map:
		Minimap.draw(self, world, Vector2(MARGIN, MARGIN))
	if outcome != "ongoing":
		if _ended:
			_result()
	elif Input.is_key_pressed(KEY_TAB):
		_scores(size.y / 2.0 - Scoreboard.height(heroes.size()) / 2.0)
	elif open_seats and mine < 0:
		_notice("Press Enter to play %s" % ["blue", "red"][int(open_seats[0]) % 2], 22, Palette.GOLD)
	elif open_seats:
		_notice("Waiting for the other players", 18, Palette.TEXT)
	elif mine >= 0:
		_notice("Right click: walk, attack   Hold a key: aim   S: stop   M, N: sound", 12, Palette.MUTED)


## Names, kills and buildings of both sides, with the clock in the middle.
func _score(on: CanvasItem) -> void:
	var middle := Vector2(size.x / 2.0, 34)
	for team in 2:
		var out := -1.0 if team == 0 else 1.0
		var color := Palette.TEAM[team]
		var wing := Rect2(middle + Vector2(-292 if team == 0 else 40, -22), Vector2(252, 46))
		Kit.panel(on, wing, team)
		Kit.text(on, str(_kills(team)), middle + Vector2(out * 78, 12), 32, Palette.TEXT, Kit.MIDDLE)
		var end := Kit.RIGHT if team == 0 else Kit.LEFT
		var who: String = names[team].get_file() if names.size() == 2 else ["Blue team", "Red team"][team]
		Kit.text(on, who, middle + Vector2(out * 104, -2), 18, color.lightened(0.25), end, 176.0)
		for i in 2:
			var share: float = [towers, bases][i][team]
			var start := middle.x + out * (112 + 88 * i)
			Kit.building(on, Vector2(start, 46), i == 1, color if share > 0.0 else Color("59616b"))
			var left := start + 12 if team == 1 else start - 12 - 58
			Kit.bar(on, Rect2(left, 44, 58, 6), share, color)
	_clock(on, middle)


func _clock(on: CanvasItem, middle: Vector2) -> void:
	var left := _left()
	Kit.panel(on, Rect2(middle - Vector2(54, 26), Vector2(108, 54)), Kit.GOLD)
	var color := Palette.GOLD if left <= 30 else Palette.TEXT
	Kit.text(on, "%d:%02d" % [left / 60, left % 60], middle + Vector2(0, 11), 30, color, Kit.MIDDLE)
	if siege > 1.0:
		Kit.text(on, "SIEGE  x%.2f" % siege, middle + Vector2(0, 46), 14, Palette.GOLD, Kit.MIDDLE)


## Everything about one hero: blue at the left, red at the right.
func _card(on: CanvasItem, id: int) -> void:
	var hero: Dictionary = heroes[id]
	var team := id % 2
	var color := Palette.TEAM[team]
	var corner := Vector2(MARGIN if team == 0 else size.x - MARGIN - CARD.x, size.y - MARGIN - CARD.y)
	Kit.panel(on, Rect2(corner, CARD), team)
	var alive: bool = hero.get("hp", 0.0) > 0.0
	var face := corner + Vector2(54 if team == 0 else CARD.x - 54, 52)
	Kit.portrait(on, face, 41.0, _face(hero), alive or not hero.has("hp"))
	Kit.badge(on, face + Vector2(34 if team == 0 else -34, 32), 13.0, int(hero.level))
	var x := corner.x + (112 if team == 0 else 14)
	if not hero.has("hp"):
		Kit.text(on, "Out of sight", Vector2(x, corner.y + 58), 20, Palette.MUTED)
		return
	_belongings(on, hero, Vector2(x, corner.y + 101), 30.0)
	if not alive:
		Kit.text(on, str(ceili(hero.back_in)), face + Vector2(0, 15), 40, Palette.TEXT, Kit.MIDDLE)
		Kit.text(on, "Defeated", Vector2(x, corner.y + 50), 22, Palette.TEXT)
		Kit.text(on, "Back in %d s" % ceili(hero.back_in), Vector2(x, corner.y + 74), 16, Palette.MUTED)
		return
	var bar := Rect2(x, corner.y + 14, WIDE, 18)
	Kit.bar(on, bar, hero.hp / hero.max_hp, color, 0.0, hero.shield / hero.max_hp)
	var health := "%d / %d" % [ceili(hero.hp), hero.max_hp]
	Kit.text(on, health, bar.get_center() + Vector2(0, 5), 14, Palette.TEXT, Kit.MIDDLE, 0.0, 4)
	Kit.bar(on, Rect2(x, corner.y + 37, WIDE, 7), hero.mana / hero.max_mana, Palette.MANA)
	for i in 6:  # the three of this hero, and those that everybody has
		_ability(on, hero, i, Rect2(x + 44 * i + (10 if i > 2 else 0), corner.y + 53, 40, 40))
	var doing := Vector2(x if team == 0 else x + WIDE, corner.y - 9)
	Kit.text(on, _doing(hero), doing, 15, Palette.TEXT, Kit.LEFT if team == 0 else Kit.RIGHT)


## What a hero has bought, and what is left of its gold.
func _belongings(on: CanvasItem, hero: Dictionary, corner: Vector2, wide: float) -> void:
	for i in slots:
		Kit.item(on, Rect2(corner + Vector2((wide + 3) * i, 0), Vector2.ONE * wide), hero.items[i] if i < hero.items.size() else "")
	if hero.gold != null:  # nobody tells that of an enemy
		var end := corner + Vector2((wide + 3) * slots + 0.4 * wide + 4, wide / 2)
		Kit.coin(on, end, 0.25 * wide)
		Kit.text(on, str(int(hero.gold)), end + Vector2(0.42 * wide, 0.19 * wide), int(maxf(0.6 * wide, 12.0)), Palette.GOLD, Kit.LEFT, 0.0, 4 if wide > 20.0 else 0)


## The button of one ability: its first, second, ultimate, the two heals, and the way home.
func _ability(on: CanvasItem, hero: Dictionary, i: int, box: Rect2) -> void:
	var title := "Recall"
	var wait: float = hero.recall
	var full := recall_time
	if i < hero.abilities.size():
		var key := [int(hero.id), i]
		title = hero.abilities[i].name
		wait = hero.abilities[i].wait
		_waits[key] = maxf(_waits.get(key, 0.0), wait) if wait > 0.0 else 0.0
		full = _waits[key]
	var from := ultimate_level if i == 2 and hero.level < ultimate_level else 0
	var button: String = KEYS[i] if int(hero.id) == mine and box.size.x >= 40.0 else ""
	Kit.ability(on, box, title, wait, full, button, from, _lacks_mana(hero, i))
	if i == _in_vain(hero):
		on.draw_rect(box, Color(0.9, 0.12, 0.05, 0.45))


func _face(hero: Dictionary) -> Texture2D:
	var who := [hero.hero, int(hero.id) % 2, Figure.second.has(int(hero.id))]
	if not _faces.has(who):
		_faces[who] = Portrait.new({"kind": "hero", "hero": who[0], "team": who[1], "id": hero.id})
		add_child(_faces[who])
	return _faces[who].get_texture()


func _notice(text: String, points: int, color: Color) -> void:
	_words(text, Vector2(size.x / 2.0, size.y - 34), points, color)


func _heroes_of(team: int) -> Array:
	var ids := heroes.keys().filter(func(id: int) -> bool: return id % 2 == team)
	ids.sort()
	return ids


## One hero of a larger team, in short. The one in the middle of the picture has a golden edge.
func _row(on: CanvasItem, id: int, y: float, watched: bool) -> void:
	var hero: Dictionary = heroes[id]
	var team := id % 2
	var corner := Vector2(MARGIN if team == 0 else size.x - MARGIN - ROW.x, y)
	Kit.panel(on, Rect2(corner, ROW), Kit.GOLD if watched else team)
	var alive: bool = hero.get("hp", 0.0) > 0.0
	var face := corner + Vector2(28 if team == 0 else ROW.x - 28, ROW.y / 2.0)
	Kit.portrait(on, face, 19.0, _face(hero), alive)
	var bar := Rect2(corner + Vector2(60 if team == 0 else 88, 26), Vector2(128, 8))
	Kit.text(on, hero.hero.capitalize(), bar.position - Vector2(0, 9), 14, Palette.TEXT, Kit.LEFT, 0.0, 0)
	var score := "%d / %d" % [hero.kills, hero.deaths]
	Kit.text(on, score, bar.position + Vector2(bar.size.x, -9), 13, Palette.MUTED, Kit.RIGHT, 0.0, 0)
	if alive:
		Kit.bar(on, bar, hero.hp / hero.max_hp, Palette.TEAM[team], 0.0, hero.shield / hero.max_hp)
		Kit.bar(on, Rect2(bar.position + Vector2(0, 12), Vector2(bar.size.x, 4)), hero.mana / hero.max_mana, Palette.MANA)
		for i in 6:
			_ability(on, hero, i, Rect2(corner + Vector2((199 if team == 0 else 6) + 24 * (i % 3), 11.5 + 24 * (i / 3)), Vector2(21, 21)))
	elif hero.has("hp"):
		_small(on, "Back in %d s" % ceili(hero.back_in), bar.position + Vector2(0, 12), 12, Palette.MUTED)
		Kit.text(on, str(ceili(hero.back_in)), face + Vector2(0, 8), 22, Palette.TEXT, Kit.MIDDLE)
	else:
		_small(on, "Out of sight", bar.position + Vector2(0, 12), 12, Palette.MUTED)
	if hero.has("hp"):
		_belongings(on, hero, bar.position + Vector2(0, 20), 17.0)
	Kit.badge(on, face + Vector2(18 if team == 0 else -18, 15), 8.5, int(hero.level))


## Everyone plays Kestrel in a duel, so there the player's name says enough.
func _name_of(hero: Dictionary) -> String:
	var player: String = names[int(hero.id)].get_file()
	return player if names.size() == 2 else "%s (%s)" % [hero.hero.capitalize(), player.left(9)]


func _doing(hero: Dictionary) -> String:
	if hero.stunned > 0.0:
		return "Stunned"
	if hero.recall > 0.0:
		return "On the way home"
	if hero.doing == null:
		return ""
	if hero.doing.action == "attack":
		var target: Dictionary = world.known(int(hero.doing.target))
		if target.is_empty():
			return "Attacks"
		var whom := "a " + str(target.kind)
		if target.kind == "hero":
			whom = "the hero" if names.size() == 2 else target.hero.capitalize()
		return "Attacks " + whom
	if hero.doing.action != "none":
		return "Casts " + hero.doing.action
	return "Walks" if hero.doing.walking else "Stands"


func _scores(top: float) -> void:
	var corner := Vector2((size.x - Scoreboard.WIDTH) / 2.0, top)
	Scoreboard.draw(self, corner, heroes, stats, _name_of)


func _result() -> void:
	var team := 0 if outcome == "blue_win" else 1
	var table := Scoreboard.height(heroes.size())
	var middle := size / 2.0 + Vector2(0, 20.0 - table / 2.0)
	if _crest:
		_crest.size = minf(210.0, middle.y - 118.0) * Vector2.ONE
		_crest.position = middle - Vector2(_crest.size.x / 2.0, _crest.size.y + 52.0)
		_crest.pivot_offset = _crest.size / 2.0
	_scores(middle.y + 88.0)
	var color := Palette.TEXT if outcome == "draw" else Palette.TEAM[team]
	draw_rect(Rect2(0, middle.y - 74, size.x, 148), Color(0.02, 0.03, 0.05, 0.62))
	for y: float in [-74.0, 71.0]:
		draw_rect(Rect2(0, middle.y + y, size.x, 3), Color(color, 0.8))
	if outcome == "draw":
		_words("DRAW", middle, 64, color)
		return
	var title := "%s WINS" % ["BLUE", "RED"][team]
	if mine >= 0:
		title = "VICTORY" if team == mine % 2 else "DEFEAT"
	_words(title, middle - Vector2(0, 18), 68, color.lightened(0.15))
	var how := "destroyed the base" if bases[1 - team] <= 0.0 else "had healthier buildings when time ran out"
	var who: String = names[team] if names.size() == 2 else ["Blue", "Red"][team]
	_words("%s %s" % [who, how], middle + Vector2(0, 42), 19, Palette.TEXT)


## In the plain font, which is easier to read when it is small.
func _small(on: CanvasItem, text: String, at: Vector2, points: int, color: Color) -> void:
	on.draw_string(ThemeDB.fallback_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, 112, points, color)


func _words(text: String, middle: Vector2, points: int, color: Color) -> void:
	var rows := text.split("\n")
	for i in rows.size():
		var down := (i - rows.size() / 2.0 + 0.8) * points * 1.25
		Kit.text(self, rows[i], middle + Vector2(0, down), points, color, Kit.MIDDLE)
