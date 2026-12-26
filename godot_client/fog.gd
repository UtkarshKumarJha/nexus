class_name Fog
extends MeshInstance3D
## Mist over the ground that the own team does not see. It only shows what the server left out:
## hidden units never reach this client.

const MIST := preload("res://shaders/fog.gdshader")
const CELL := 2.0  ## size of a field of the map that is seen or not
const SOFT := 3.0  ## width of the edge
const BEYOND := 70.0  ## the mist goes on over the land around the map
const CHASE := 0.3  ## of the way to what it should be, with each snapshot

var _map := {}
var _room := Vector2i.ZERO  ## in fields
var _shown := PackedFloat32Array()  ## 1 where nobody looks
var _bytes := PackedByteArray()  ## the same as a picture: black, and how thick
var _picture: ImageTexture


func start(map: Dictionary) -> void:
	_map = map
	hide()
	if not map.get("fog", false):
		return
	_room = Vector2i((_whole() / CELL).round())
	_shown.resize(_room.x * _room.y)
	_shown.fill(1.0)
	_bytes.resize(2 * _shown.size())
	_picture = ImageTexture.create_from_image(_image())
	var plane := PlaneMesh.new()
	plane.size = _whole() + 2.0 * Vector2(BEYOND, BEYOND)
	mesh = plane
	var material := ShaderMaterial.new()
	material.shader = MIST
	material.render_priority = -50  # below all effects and marks
	material.set_shader_parameter("unseen", _picture)
	material.set_shader_parameter("pattern", preload("res://assets/world/pattern.png"))
	material.set_shader_parameter("room", _whole())
	material_override = material
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _whole() -> Vector2:
	return 2.0 * Vector2(_map.half_length, _map.half_width)


func _image() -> Image:
	return Image.create_from_data(_room.x, _room.y, false, Image.FORMAT_LA8, _bytes)


## `mine` is the hero this client plays. Spectators see everything.
func look(units: Array, mine: int) -> void:
	var first := not visible
	visible = mine >= 0 and _map.get("fog", false)
	if not visible:
		return
	var light := PackedFloat32Array()
	light.resize(_shown.size())
	for unit: Dictionary in units:
		if int(unit.team) == mine % 2 and unit.hp > 0.0:
			_light_up(light, (Vector2(unit.x, unit.y) + _whole() / 2.0) / CELL - Vector2(0.5, 0.5), unit.sight / CELL)
	for k in light.size():
		var goal := 1.0 - minf(light[k], 1.0)
		_shown[k] = goal if first else lerpf(_shown[k], goal, CHASE)
		_bytes[2 * k + 1] = int(255.0 * _shown[k])
	_picture.update(_image())


## Only looks at the fields near `at`: most of the map is far from everybody.
func _light_up(light: PackedFloat32Array, at: Vector2, reach: float) -> void:
	for j in range(maxi(ceili(at.y - reach), 0), mini(floori(at.y + reach), _room.y - 1) + 1):
		for i in range(maxi(ceili(at.x - reach), 0), mini(floori(at.x + reach), _room.x - 1) + 1):
			var k := j * _room.x + i
			light[k] = maxf(light[k], (reach - Vector2(i, j).distance_to(at)) * CELL / SOFT)


## In world units, for whatever transform is set.
func draw_on(map: CanvasItem) -> void:
	if visible:
		map.draw_texture_rect(_picture, Rect2(-_whole() / 2.0, _whole()), false, Color(1, 1, 1, 0.6))
