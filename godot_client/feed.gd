class_name Feed
## The last things worth telling, newest at the bottom.

const LINES := 5
const SECONDS := 8.0  ## that a line stays, however fast the match is played

var _lines: Array[Dictionary] = []  ## {parts: [[text, color], ...], time}


func clear() -> void:
	_lines = []


## `name_of` turns the state of a hero into its name.
func add(event: Dictionary, source: Dictionary, target: Dictionary, time: float, name_of: Callable) -> void:
	if event.kind != "death" or target.is_empty() or target.kind in ["minion", "camp"]:
		return
	var winner := int(source.get("team", 1 - int(target.team) if int(target.team) < 2 else 2))
	var side: String = ["Blue", "Red", "The jungle"][winner]
	var by: String = name_of.call(source) if source.get("kind") == "hero" else side
	var what: String = {"tower": "tower", "base": "base", "warden": "a Warden"}.get(target.kind, "")
	var owner: String = ["Blue's ", "Red's ", ""][int(target.team)]
	var whom: String = name_of.call(target) if target.kind == "hero" else owner + what
	var did := " destroyed " if target.kind in ["tower", "base"] else " defeated "
	var parts := [
		[by, Palette.TEAM[winner]], [did, Palette.TEXT], [whom, Palette.TEAM[int(target.team)]]
	]
	_lines.append({"parts": parts, "time": time})
	_lines = _lines.slice(-LINES)


## Lines end at `corner.x`, so they sit well at the right edge.
func draw(on: CanvasItem, corner: Vector2, time: float, speed: float) -> void:
	var font := ThemeDB.fallback_font
	var y := corner.y
	for line in _lines:
		var left: float = 1.0 - (time - line.time) / (SECONDS * speed)
		if left <= 0.0:
			continue
		var strength := clampf(left * 4.0, 0.0, 1.0)
		var width := 0.0
		for part: Array in line.parts:
			width += font.get_string_size(part[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		var x := corner.x - width
		on.draw_rect(Rect2(x - 10, y - 16, width + 20, 23), Color(Palette.PANEL, 0.7 * strength))
		for part: Array in line.parts:
			on.draw_string(
				font, Vector2(x, y), part[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(part[1], strength)
			)
			x += font.get_string_size(part[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		y += 26.0
