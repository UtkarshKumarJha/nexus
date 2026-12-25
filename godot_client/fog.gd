class_name Fog
extends MeshInstance3D
## Darkens the ground that the own team does not see. It only shows what the server left out:
## hidden units never reach this client.

const TILE := 2

var _map := {}
var _dark: Array[Vector2] = []  ## corners of the dark tiles
var _picture: Image


func start(map: Dictionary) -> void:
	_map = map
	_dark = []
	hide()
	if not map.get("fog", false):
		return
	var room := Vector2i(int(map.half_length), int(map.half_width)) * 2 / TILE
	_picture = Image.create(room.x, room.y, false, Image.FORMAT_RGBA8)
	var plane := PlaneMesh.new()
	plane.size = room * TILE
	mesh = plane
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = ImageTexture.create_from_image(_picture)
	material_override = material
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	position.y = 0.35


## `mine` is the hero this client plays. Spectators see everything.
func look(units: Array, mine: int) -> void:
	_dark = []
	visible = mine >= 0 and _map.get("fog", false)
	if not visible:
		return
	var eyes: Array[Vector3] = []
	for unit: Dictionary in units:
		if int(unit.team) == mine % 2 and unit.hp > 0.0:
			eyes.append(Vector3(unit.x, unit.y, unit.sight * unit.sight))
	for i in _picture.get_width():
		for j in _picture.get_height():
			var corner := Vector2(i * TILE - _map.half_length, j * TILE - _map.half_width)
			var hidden := not _seen(corner + Vector2.ONE * TILE / 2.0, eyes)
			_picture.set_pixel(i, j, Color(0.01, 0.02, 0.05, 0.62 if hidden else 0.0))
			if hidden:
				_dark.append(corner)
	(material_override.albedo_texture as ImageTexture).update(_picture)


func _seen(spot: Vector2, eyes: Array[Vector3]) -> bool:
	for eye in eyes:
		if spot.distance_squared_to(Vector2(eye.x, eye.y)) <= eye.z:
			return true
	return false


## In world units, for whatever transform is set.
func draw_tiles(on: CanvasItem) -> void:
	for corner in _dark:
		on.draw_rect(Rect2(corner, Vector2(TILE, TILE)), Color(0.01, 0.03, 0.05, 0.55))
