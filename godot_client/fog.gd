class_name Fog
## Darkens the ground that the own team does not see. It only shows what the server left out:
## hidden units never reach this client.

const TILE := 2

var _map := {}
var _dark: Array[Vector2] = []  ## corners of the dark tiles


func start(map: Dictionary) -> void:
	_map = map
	_dark = []


## `mine` is the hero this client plays. Spectators see everything.
func look(units: Array, mine: int) -> void:
	_dark = []
	if mine < 0 or not _map.get("fog", false):
		return
	var eyes: Array[Vector3] = []
	for unit: Dictionary in units:
		if int(unit.team) == mine % 2 and unit.hp > 0.0:
			eyes.append(Vector3(unit.x, unit.y, unit.sight * unit.sight))
	for x in range(int(-_map.half_length), int(_map.half_length), TILE):
		for y in range(int(-_map.half_width), int(_map.half_width), TILE):
			if not _seen(Vector2(x + TILE / 2.0, y + TILE / 2.0), eyes):
				_dark.append(Vector2(x, y))


func _seen(spot: Vector2, eyes: Array[Vector3]) -> bool:
	for eye in eyes:
		if spot.distance_squared_to(Vector2(eye.x, eye.y)) <= eye.z:
			return true
	return false


func draw(on: CanvasItem) -> void:
	on.draw_set_transform_matrix(Iso.GROUND)
	draw_tiles(on)
	on.draw_set_transform_matrix(Transform2D.IDENTITY)


## In world units, for whatever transform is set.
func draw_tiles(on: CanvasItem) -> void:
	for corner in _dark:
		on.draw_rect(Rect2(corner, Vector2(TILE, TILE)), Color(0.01, 0.03, 0.05, 0.55))
