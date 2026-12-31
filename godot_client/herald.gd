class_name Herald
extends Node2D
## Calls out what turns a match: kills, streaks, fallen towers. A call is painted once and then only
## moved. It counts what this client has seen, so whoever comes late hears of no older streaks.

signal called(title: String, side: int, special: bool)

const SECONDS := 2.6  ## that a call stays
const HURRY := 1.1  ## and if the next one waits
const TOP := 128.0
const HALF := Vector2(330, 40)
const TOGETHER := 10.0  ## seconds of the match from one kill to the next in a row
const ROWS := {2: "DOUBLE KILL", 3: "TRIPLE KILL", 4: "QUADRUPLE KILL", 5: "QUINTUPLE KILL"}
const LONG := 3  ## kills without dying that are a streak

var hud: Control
var _calls: Array[Dictionary] = []  ## the first one is on the screen
var _age := 0.0
var _streaks := {}  ## hero -> kills since it last died
var _rows := {}  ## hero -> [kills in a row, when the last one was]
var _sieged := true  ## the siege has begun, or this client came later than that
var _band := GradientTexture2D.new()


func _init() -> void:
	_band.width = 128
	_band.height = 1
	_band.gradient = Gradient.new()
	_band.gradient.offsets = PackedFloat32Array([0.0, 0.25, 0.75, 1.0])
	var clear := Color(1, 1, 1, 0)
	_band.gradient.colors = PackedColorArray([clear, Color.WHITE, Color.WHITE, clear])
	start()


func start() -> void:
	_calls = []
	_streaks = {}
	_rows = {}
	_sieged = true
	hide()
	set_process(false)


func tell(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	if event.kind != "death" or target.is_empty():
		return
	var side := int(source.get("team", 1 - int(target.team)))
	match target.kind:
		"hero": _tell_kill(source, target)
		"tower": _call("TOWER DESTROYED", "champions will lead %s's waves here" % ["blue", "red"][1 - int(target.team)], 1 - int(target.team))
		"warden" when side < 2: _call("WARDEN DEFEATED", "by %s" % ["Blue", "Red"][side], side)


## `siege` is how much more buildings suffer: 1 until the siege begins.
func show_siege(siege: float) -> void:
	if siege > 1.0 and not _sieged:
		_call("THE SIEGE BEGINS", "from now on, every wave weakens all buildings", 2, {}, {}, true)
	_sieged = siege > 1.0


func _tell_kill(source: Dictionary, target: Dictionary) -> void:
	var ended: bool = _streaks.get(int(target.id), 0) >= LONG
	_streaks[int(target.id)] = 0
	var winner := int(source.get("team", 1 - int(target.team)))
	var whom := _name_of(target)
	if source.get("kind") != "hero":
		var by: String = {"tower": "a tower", "base": "the nexus", "minion": "minions"}.get(source.get("kind"), "the jungle")
		return _call("%s DEFEATED" % whom.to_upper(), "by %s" % by, winner, {}, target)
	var id := int(source.id)
	var streak: int = _streaks.get(id, 0) + 1
	var row: int = 1 + (_rows[id][0] if _rows.has(id) and hud.time - _rows[id][1] <= TOGETHER else 0)
	_streaks[id] = streak
	_rows[id] = [row, hud.time]
	var title := ""
	if hud._kills(0) + hud._kills(1) == 1:
		title = "FIRST BLOOD"
	elif _all_dead(int(target.team)):
		title = "TEAM WIPED OUT"
	elif row > 1:
		title = ROWS[mini(row, 5)]
	elif ended:
		title = "STREAK ENDED"
	elif streak >= LONG:
		title = "%d KILLS IN A ROW" % streak
	if title:
		_call(title, "%s defeated %s" % [_name_of(source), whom], winner, source, target, true)
	else:
		_call("%s DEFEATED" % whom.to_upper(), "by %s" % _name_of(source), winner, source, target)


## Everyone plays Kestrel in a duel, so there the player's name says more.
func _name_of(hero: Dictionary) -> String:
	return hud._name_of(hero) if hud.names.size() == 2 else hero.hero.capitalize()


func _all_dead(team: int) -> bool:
	var size: int = hud.names.size() / 2
	var dead: Array = hud.world.units.values().filter(func(unit: Dictionary) -> bool: return unit.kind == "hero" and int(unit.team) == team and unit.hp <= 0.0)
	return size > 1 and dead.size() == size


func _call(title: String, words: String, side: int, by := {}, whom := {}, special := false) -> void:
	called.emit(title, side, special)
	_calls.append({"title": title, "words": words, "side": side, "by": by, "whom": whom, "special": special})
	if _calls.size() > 3:  # at a high speed more happens than anybody can read
		_calls.remove_at(1)
	if _calls.size() == 1:
		_begin()


func _begin() -> void:
	_age = 0.0
	visible = not _calls.is_empty()
	set_process(visible)
	queue_redraw()


func _process(delta: float) -> void:
	_age += delta
	var stays := HURRY if _calls.size() > 1 else SECONDS
	if _age >= stays or hud.outcome != "ongoing":
		_calls = _calls.slice(1) if hud.outcome == "ongoing" else ([] as Array[Dictionary])
		return _begin()
	var left := 1.0 - minf(_age / 0.18, 1.0)
	scale = Vector2.ONE * (1.0 + 0.4 * left * left)
	modulate.a = (1.0 - left) * minf((stays - _age) / 0.3, 1.0)
	position = Vector2(get_viewport_rect().size.x / 2.0, TOP)


func _draw() -> void:
	if _calls.is_empty():
		return
	var now := _calls[0]
	var color: Color = Palette.GOLD if now.special else Palette.TEAM[now.side].lightened(0.25)
	draw_texture_rect(_band, Rect2(-HALF, 2.0 * HALF), false, Color(Palette.DEEP[now.side].darkened(0.55), 0.88))
	for y: float in [-HALF.y, HALF.y - 2.0]:
		draw_texture_rect(_band, Rect2(-HALF.x, y, 2.0 * HALF.x, 2.0), false, Color(color, 0.9))
	Kit.text(self, now.title, Vector2(0, 6), 38 if now.special else 32, color, Kit.MIDDLE, 400.0, 7)
	Kit.text(self, now.words, Vector2(0, 28), 16, Palette.TEXT, Kit.MIDDLE, 400.0)
	if now.by:
		Kit.portrait(self, Vector2(-HALF.x + 74, 0), 38.0, hud._face(now.by), true)
	if now.whom:
		Kit.portrait(self, Vector2(HALF.x - 74, 0), 38.0, hud._face(now.whom), false)
