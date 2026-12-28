class_name Backdrop
extends Node3D
## The world of a map: one picture, painted by art/world.py from exactly the direction in which the
## camera looks. It lies on the ground and knows how high each of its pixels is, so units can walk
## behind things. The river flows, the wind blows, and towers fall to ruins in the shader.

const CELL := 2.0
const FLAT := preload("res://shaders/backdrop.gdshader")
const TALL := preload("res://shaders/backdrop_tall.gdshader")
const FALLS := preload("res://shaders/backdrop_falls.gdshader")
const FLAME := preload("res://shaders/flame.gdshader")
const FIRE := preload("res://assets/effects/fire.webp")
const LEAF := preload("res://shaders/leaves.gdshader")
const TREETOP := 4.0  ## how high leaves come loose
const TO_SUN := Vector3(-0.62, 0.86, 0.50)  ## as in art/world.py

static var folder := ""  ## of the map that is played
static var room := Rect2(0, 0, 1, 1)  ## what its picture shows, in units of the picture plane
static var notes: Texture2D  ## where the sun reaches the ground, for the light on units

var _ruins: Array[Vector2] = []  ## where the buildings stand that can fall
var _falls: Array[ShaderMaterial] = []  ## the ground around each of them


static func picture() -> Texture2D:
	return load(folder + "world.webp")


## The spot in the picture, from 0 to 1, where something in the world is.
static func on_picture(spot: Vector3) -> Vector2:
	var side := (spot.x + spot.z) / sqrt(2.0)
	var up := (spot.x - spot.z) / sqrt(2.0) * sin(World.PITCH) + spot.y * cos(World.PITCH)
	return Vector2(side - room.position.x, room.end.y - up) / room.size


## What a material of a character has to know about the place.
static func tell(paint: ShaderMaterial) -> void:
	paint.set_shader_parameter("notes", notes)
	paint.set_shader_parameter("room", as_vector())


static func as_vector() -> Vector4:
	return Vector4(room.position.x, room.end.y, room.size.x, room.size.y)


## The spot on the ground that is seen there.
static func on_ground(spot: Vector2) -> Vector3:
	var side := room.position.x + spot.x * room.size.x
	var ahead := (room.end.y - spot.y * room.size.y) / sin(World.PITCH)
	return Vector3(ahead + side, 0.0, side - ahead) / sqrt(2.0)


func _init(map: Dictionary) -> void:
	folder = "res://assets/world/%s/" % ("threes" if map.lanes.size() == 3 else "duel")
	notes = load(folder + "notes.png")
	var place: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "place.json"))
	room = Rect2(place.picture[0], place.picture[1], place.picture[2], place.picture[3])
	var fields := {}  # field -> what it is: nothing for flat ground, TALL, or the number of a building
	for cell: Array in place.tall:
		fields[Vector2i(cell[0], cell[1])] = TALL
	var shares := {}  # field -> how much of it lies under that building; two can want the same
	for i: int in place.ruins.size():
		var ruin: Array = place.ruins[i]
		var size := Vector2(ruin[4], ruin[5])
		var corner := Vector2(ruin[2] - room.position.x, room.end.y - ruin[3]) - size / 2.0
		for cell: Vector2i in fields:
			var share := Rect2(corner, size).intersection(Rect2(cell * CELL, Vector2.ONE * CELL)).get_area()
			if share > shares.get(cell, 0.0):
				shares[cell] = share
				fields[cell] = i
		var ground := _ground(FALLS)
		ground.set_shader_parameter("ruin_at", Vector4(corner.x, corner.y, size.x, size.y) / Vector4(room.size.x, room.size.y, room.size.x, room.size.y))
		ground.set_shader_parameter("slot", Vector2(i % 2, i / 2))
		ground.set_shader_parameter("sheet", Vector2(2, (place.ruins.size() + 1) / 2))
		_ruins.append(Vector2(ruin[0], ruin[1]))
		_falls.append(ground)
	for i in _falls.size():  # only now it is clear which fields are whose
		add_child(Shapes.thing(_fields(fields, i), _falls[i]))
	add_child(Shapes.thing(_fields(fields, null), _ground(FLAT)))
	add_child(Shapes.thing(_fields(fields, TALL), _ground(TALL)))
	_light_fires(place.fires)
	_loosen_leaves(place.treetops)


func _ground(shader: Shader) -> ShaderMaterial:
	var made := ShaderMaterial.new()  # not from Shapes.paint, which would give all buildings the same one
	made.shader = shader
	made.render_priority = -100  # after all that is solid, and before all else
	made.set_shader_parameter("pattern", preload("res://assets/world/pattern.png"))
	made.set_shader_parameter("size", room.size)
	for title: String in ["world.webp", "notes.png", "height.png", "ruins.webp"]:
		made.set_shader_parameter(title.get_basename(), load(folder + title))
	return made


func _fields(fields: Dictionary, wanted: Variant) -> ArrayMesh:
	var points := PackedVector3Array()
	var spots := PackedVector2Array()
	var count := Vector2i(room.size / CELL)
	for i in count.x:
		for j in count.y:
			if not is_same(fields.get(Vector2i(i, j)), wanted):
				continue
			for corner: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 0), Vector2i(1, 1), Vector2i(0, 1)]:
				var spot := Vector2(Vector2i(i, j) + corner) / Vector2(count)
				spots.append(spot)
				points.append(on_ground(spot))
	var shape := []
	shape.resize(Mesh.ARRAY_MAX)
	shape[Mesh.ARRAY_VERTEX] = points
	shape[Mesh.ARRAY_TEX_UV] = spots
	var made := ArrayMesh.new()
	made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, shape)
	return made


## All flames are one drawing. They always face the camera, which never turns.
func _light_fires(fires: Array) -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.7)
	quad.center_offset = Vector3(0, 0.62, 0)
	var all := MultiMesh.new()
	all.transform_format = MultiMesh.TRANSFORM_3D
	all.mesh = quad
	all.instance_count = fires.size()
	for i in fires.size():
		var spot := Vector3(fires[i][0], 1.05, fires[i][1]) + 0.6 * World.FACING.z  # before the rim of its bowl
		all.set_instance_transform(i, Transform3D(World.FACING, spot))
	var made := MultiMeshInstance3D.new()
	made.multimesh = all
	made.material_override = Shapes.paint(FLAME, {"fire": FIRE, "pattern": preload("res://assets/world/pattern.png")})
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(made)


## Green leaves in the summer of blue, coloured ones in the autumn of red. The shader moves them.
func _loosen_leaves(treetops: Array) -> void:
	var luck := RandomNumberGenerator.new()
	luck.seed = 1
	var all := MultiMesh.new()
	all.transform_format = MultiMesh.TRANSFORM_3D
	all.use_custom_data = true
	all.mesh = QuadMesh.new()
	all.instance_count = treetops.size()
	for i in all.instance_count:
		var below := on_ground(Vector2(treetops[i][0], treetops[i][1] + TREETOP * cos(World.PITCH) / room.size.y))
		var autumn := smoothstep(-4.0, 4.0, below.x + luck.randf_range(-3.0, 3.0))
		all.set_instance_transform(i, Transform3D(Basis(), below + Vector3.UP * TREETOP))
		all.set_instance_custom_data(i, Color(luck.randf(), luck.randf(), autumn, luck.randf_range(0.18, 0.30)))
	var made := MultiMeshInstance3D.new()
	made.multimesh = all
	made.material_override = ShaderMaterial.new()
	made.material_override.shader = LEAF
	tell(made.material_override)
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	made.extra_cull_margin = 8.0  # as far as the wind carries them
	add_child(made)


## The building at this spot breaks down.
func ruin(spot: Vector2, seconds: float) -> void:
	for i in _ruins.size():
		if _ruins[i].distance_to(spot) < 1.0:
			create_tween().tween_method(_set_fallen.bind(i), 0.0, 1.0, seconds)


## The building at this spot shows how much of its health is gone.
func wear(spot: Vector2, lost: float) -> void:
	for i in _ruins.size():
		if _ruins[i].distance_to(spot) < 1.0:
			_falls[i].set_shader_parameter("worn", lost)


## What fell before anybody watched lies in ruins from the start. Buildings are always in sight.
func settle(units: Array) -> void:
	for i in _ruins.size():
		var stands := units.any(func(unit: Dictionary) -> bool: return _ruins[i].distance_to(Vector2(unit.x, unit.y)) < 1.0 and unit.kind in ["tower", "base"])
		_set_fallen(0.0 if stands else 1.0, i)
	for unit: Dictionary in units:
		if unit.kind in ["tower", "base"]:
			wear(Vector2(unit.x, unit.y), 1.0 - unit.hp / unit.max_hp)


## Everything stands again.
func restore() -> void:
	for i in _falls.size():
		_set_fallen(0.0, i)
		_falls[i].set_shader_parameter("worn", 0.0)


func _set_fallen(share: float, which: int) -> void:
	_falls[which].set_shader_parameter("fallen", share)
