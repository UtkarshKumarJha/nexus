class_name Backdrop
extends Node3D
## The world of the 1v1 map: one picture, painted by art/world.py from exactly the direction in which
## the camera looks. It lies on the ground and knows how high each of its pixels is, so units can
## walk behind things. The river flows, the wind blows, and towers fall to ruins in the shader.

const PICTURE := Rect2(-42.0, -29.0, 84.0, 64.0)  ## what it shows, in units of the picture plane
const CELL := 2.0
const FOLDER := "res://assets/world/duel/"
const FLAT := preload("res://shaders/backdrop.gdshader")
const TALL := preload("res://shaders/backdrop_tall.gdshader")
const FALLS := preload("res://shaders/backdrop_falls.gdshader")
const FLAME := preload("res://shaders/flame.gdshader")
const TO_SUN := Vector3(-0.62, 0.86, 0.50)  ## as in art/world.py
## Middles of what changes when a building falls: towers of blue and red, then the nexuses.
const RUINS := [Vector2(-10.41, -6.61), Vector2(10.81, 9.61), Vector2(-17.48, -12.02), Vector2(17.88, 15.02)]
const RUIN_SIZES := [Vector2(6.6, 8.4), Vector2(9.2, 9.8)]
## Where fires burn, in world units.
const FIRES := [
	Vector3(-28.51, 1.05, -11.2), Vector3(-24.49, 1.05, -11.2), Vector3(-19.6, 1.05, 4.6), Vector3(-19.6, 1.05, -4.6),
	Vector3(24.49, 1.05, -11.2), Vector3(28.51, 1.05, -11.2), Vector3(19.6, 1.05, 4.6), Vector3(19.6, 1.05, -4.6),
]

static var notes: Texture2D  ## where the sun reaches the ground, for the light on units

var _falls: Array[ShaderMaterial] = []  ## the ground around each building of RUINS


static func shows(map: Dictionary) -> bool:
	return map.lanes.size() == 1 and map.half_length == 33.0


static func picture() -> Texture2D:
	return load(FOLDER + "world.webp")


## The spot in the picture, from 0 to 1, where something in the world is.
static func on_picture(spot: Vector3) -> Vector2:
	var side := (spot.x + spot.z) / sqrt(2.0)
	var up := (spot.x - spot.z) / sqrt(2.0) * sin(World.PITCH) + spot.y * cos(World.PITCH)
	return Vector2(side - PICTURE.position.x, PICTURE.end.y - up) / PICTURE.size


## The spot on the ground that is seen there.
static func on_ground(spot: Vector2) -> Vector3:
	var side := PICTURE.position.x + spot.x * PICTURE.size.x
	var ahead := (PICTURE.end.y - spot.y * PICTURE.size.y) / sin(World.PITCH)
	return Vector3(ahead + side, 0.0, side - ahead) / sqrt(2.0)


func _init() -> void:
	notes = load(FOLDER + "notes.png")
	var fields := {}  # field -> what it is: nothing for flat ground, TALL, or the number of a building
	for cell: Array in JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "tall.json")):
		fields[Vector2i(cell[0], cell[1])] = TALL
	for i in RUINS.size():
		var size: Vector2 = RUIN_SIZES[i / 2]
		var corner := Vector2(RUINS[i].x - PICTURE.position.x, PICTURE.end.y - RUINS[i].y) - size / 2.0
		for cell: Vector2i in fields:
			if Rect2(corner, size).intersects(Rect2(cell * CELL, Vector2.ONE * CELL)):
				fields[cell] = i
		var ground := _ground(FALLS)
		ground.set_shader_parameter("ruin_at", Vector4(corner.x, corner.y, size.x, size.y) / Vector4(PICTURE.size.x, PICTURE.size.y, PICTURE.size.x, PICTURE.size.y))
		ground.set_shader_parameter("slot", Vector2(i % 2, i / 2))
		_falls.append(ground)
		add_child(Shapes.thing(_fields(fields, i), ground))
	var flat := _ground(FLAT)
	flat.render_priority = -100  # without a depth of its own it must come before all that is not solid
	add_child(Shapes.thing(_fields(fields, null), flat))
	add_child(Shapes.thing(_fields(fields, TALL), _ground(TALL)))
	_light_fires()


func _ground(shader: Shader) -> ShaderMaterial:
	var made := ShaderMaterial.new()  # not from Shapes.paint, which would give all buildings the same one
	made.shader = shader
	made.set_shader_parameter("pattern", preload("res://assets/world/pattern.png"))
	for title: String in ["world.webp", "notes.png", "height.png", "ruins.webp"]:
		made.set_shader_parameter(title.get_basename(), load(FOLDER + title))
	return made


func _fields(fields: Dictionary, wanted: Variant) -> ArrayMesh:
	var points := PackedVector3Array()
	var spots := PackedVector2Array()
	var count := Vector2i(PICTURE.size / CELL)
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
func _light_fires() -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.7)
	quad.center_offset = Vector3(0, 0.62, 0)
	var all := MultiMesh.new()
	all.transform_format = MultiMesh.TRANSFORM_3D
	all.mesh = quad
	all.instance_count = FIRES.size()
	for i in FIRES.size():
		all.set_instance_transform(i, Transform3D(World.FACING, FIRES[i]))
	var made := MultiMeshInstance3D.new()
	made.multimesh = all
	made.material_override = Shapes.paint(FLAME, {"pattern": preload("res://assets/world/pattern.png")})
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(made)


## A building breaks down. `nexus` or tower, of `team`.
func ruin(nexus: bool, team: int, seconds: float) -> void:
	var which := 2 * int(nexus) + team
	create_tween().tween_method(_set_fallen.bind(which), 0.0, 1.0, seconds)


## Everything stands again.
func restore() -> void:
	for i in 4:
		_set_fallen(0.0, i)


func _set_fallen(share: float, which: int) -> void:
	_falls[which].set_shader_parameter("fallen", share)
