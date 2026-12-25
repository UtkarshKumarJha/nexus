class_name Effects
## Short-lived pictures of what the server says has just happened.

const U := Iso.UNIT
const FLASH := 0.14
const LIFE := {"shot": 0.16, "number": 0.9, "burst": 0.55, "ring": 0.7, "quake": 0.6, "light": 0.8, "words": 1.4, "click": 0.35}

var _running: Array[Dictionary] = []
var _hit := {}  # id -> seconds of flash left


func clear() -> void:
	_running.clear()
	_hit.clear()


func advance(delta: float) -> void:
	for effect in _running:
		effect.age += delta
	_running = _running.filter(
		func(effect: Dictionary) -> bool: return effect.age < LIFE[effect.kind]
	)
	for id: int in _hit.keys():
		_hit[id] -= delta
		if _hit[id] <= 0.0:
			_hit.erase(id)


func flash_of(id: int) -> float:
	return _hit.get(id, 0.0) / FLASH


func add(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	match event.kind:
		"damage":
			if target.is_empty():
				return
			_hit[int(event.target)] = FLASH
			var middle := Iso.of(target) - Vector2(0, 0.8 * U)
			if source.get("reach", 0.0) > 1.0 or source.get("kind") == "tower":
				var height := 4.7 if source.kind == "tower" else 0.9
				var from := Iso.of(source) - Vector2(0, height * U)
				_start("shot", middle, int(source.team), {"from": from})
			if target.kind != "minion":
				_start("number", middle, int(target.team), {"text": str(int(event.amount))})
		"death":
			if not target.is_empty():
				var size := 1.0 if target.kind == "minion" else 2.6
				_start("burst", Iso.of(target), int(target.team), {"size": size})
		"heal":
			if not target.is_empty():
				var chest := Iso.of(target) - Vector2(0, 0.8 * U)
				_start("number", chest, int(target.team), {"text": "+%d" % event.amount})
				_start("light", Iso.of(target), int(target.team), {})
		"respawn":
			_start("light", Iso.of(target), int(target.team), {})
		"level_up":
			_start("ring", Iso.of(target), int(target.team), {})
			_start("words", Iso.of(target), int(target.team), {"text": "LEVEL %d" % event.amount})
		"cast":
			if not source.is_empty():
				var wide: bool = source.get("hero") == "bastion" and int(event.amount) == 2
				_start("quake" if wide else "ring", Iso.of(source), int(source.team), {})


func click(at: Vector2, color: Color) -> void:
	_running.append({"kind": "click", "at": at, "age": 0.0, "color": color, "team": 0})


func _start(kind: String, at: Vector2, team: int, more: Dictionary) -> void:
	_running.append({"kind": kind, "at": at, "team": team, "age": 0.0}.merged(more))


func draw_below(on: CanvasItem) -> void:
	for effect in _running:
		if effect.kind not in ["ring", "click", "quake"]:
			continue
		var done: float = effect.age / LIFE[effect.kind]
		on.draw_set_transform(effect.at, 0, Vector2(1, 0.58))
		if effect.kind == "ring":
			var color := Color(Palette.PALE[effect.team], 0.8 * (1.0 - done))
			on.draw_arc(Vector2.ZERO, (0.7 + 1.6 * done) * U, 0, TAU, 40, color, 3.0)
		elif effect.kind == "quake":
			var color := Color(Palette.PALE[effect.team], 0.7 * (1.0 - done))
			for i in 3:
				on.draw_arc(Vector2.ZERO, (3.6 * sqrt(done) - 0.5 * i) * U, 0, TAU, 48, color, 4.0)
		else:
			var color := Color(effect.color, 1.0 - done)
			on.draw_arc(Vector2.ZERO, 0.7 * (1.0 - done) * U, 0, TAU, 24, color, 2.5)
		on.draw_set_transform_matrix(Transform2D.IDENTITY)


func draw_above(on: CanvasItem) -> void:
	var font := ThemeDB.fallback_font
	for effect in _running:
		var done: float = effect.age / LIFE[effect.kind]
		var bright := Palette.PALE[effect.team]
		match effect.kind:
			"shot":
				var tail: Vector2 = effect.from.lerp(effect.at, clampf(done * 1.4 - 0.4, 0, 1))
				var head: Vector2 = effect.from.lerp(effect.at, clampf(done * 1.4, 0, 1))
				on.draw_line(tail, head, Color(Palette.TEAM[effect.team], 0.5), 6.0)
				on.draw_line(tail, head, bright, 2.0)
			"number":
				var spot: Vector2 = effect.at + Vector2(-30, -26 - 26 * done)
				var faded := Color(Palette.GOLD, 1.0 - done * done)
				on.draw_string_outline(
					font, spot, effect.text, HORIZONTAL_ALIGNMENT_CENTER, 60, 15, 4,
					Color(0, 0, 0, faded.a)
				)
				on.draw_string(font, spot, effect.text, HORIZONTAL_ALIGNMENT_CENTER, 60, 15, faded)
			"burst":
				for i in 9:
					var along := Vector2.from_angle(i * TAU / 9.0 + 0.3) * Vector2(1, 0.6)
					var reach: float = effect.size * U * (0.3 + 1.1 * sqrt(done))
					var fly := Vector2(0, -14.0 * sin(done * PI))
					on.draw_circle(
						effect.at + along * reach + fly, 3.4 * (1.0 - done) * sqrt(effect.size),
						Palette.TEAM[effect.team]
					)
			"light":
				var column := Vector2(1.1 * U * (1.0 - done), 5.0 * U)
				on.draw_rect(
					Rect2(effect.at - Vector2(column.x / 2, column.y), column),
					Color(bright, 0.6 * (1.0 - done))
				)
			"words":
				var above: Vector2 = effect.at + Vector2(-60, -3.4 * U - 18 * done)
				on.draw_string_outline(
					font, above, effect.text, HORIZONTAL_ALIGNMENT_CENTER, 120, 16, 4, Color.BLACK
				)
				on.draw_string(
					font, above, effect.text, HORIZONTAL_ALIGNMENT_CENTER, 120, 16,
					Color(Palette.PALE[effect.team], 1.0 - done * done)
				)
