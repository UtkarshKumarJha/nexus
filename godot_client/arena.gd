class_name Arena
extends Node3D
## The place itself: ground, stream, lanes, homes, and the forest around them. Nothing here moves,
## and nothing tall stands where units walk.

const GROUND := preload("res://shaders/ground.gdshader")
const GRASS := preload("res://shaders/grass.gdshader")
const PATTERN := preload("res://assets/world/pattern.png")
const FOREST := 34.0  ## how far the forest reaches beyond the edge
const DETAIL := 3.0  ## pixels of the plan per world unit
const TREES := [
	preload("res://assets/world/trees_A_medium.gltf"), preload("res://assets/world/trees_B_medium.gltf"),
	preload("res://assets/world/trees_A_large.gltf"), preload("res://assets/world/trees_B_large.gltf"),
	preload("res://assets/world/tree_single_A.gltf"), preload("res://assets/world/tree_single_B.gltf"),
]
const HILLS := [
	preload("res://assets/world/mountain_A_grass_trees.gltf"),
	preload("res://assets/world/mountain_B_grass_trees.gltf"),
	preload("res://assets/world/mountain_C_grass_trees.gltf"),
	preload("res://assets/world/hills_A_trees.gltf"), preload("res://assets/world/hills_B_trees.gltf"),
]
const ROCKS := [
	preload("res://assets/world/rock_single_A.gltf"), preload("res://assets/world/rock_single_B.gltf"),
	preload("res://assets/world/rock_single_C.gltf"), preload("res://assets/world/rock_single_D.gltf"),
	preload("res://assets/world/rock_single_E.gltf"),
]
const LILIES := [
	preload("res://assets/world/waterlily_A.gltf"), preload("res://assets/world/waterlily_B.gltf"),
	preload("res://assets/world/waterplant_A.gltf"), preload("res://assets/world/waterplant_B.gltf"),
]
## The models come from different sets. This brings their colours together.
const TINTS := {TREES: Color("cfc58a"), ROCKS: Color("a9a59c")}
const WALL := preload("res://assets/world/wall_straight.gltf")
const FLAGS := [
	preload("res://assets/world/flag_blue.gltf"), preload("res://assets/world/flag_red.gltf"),
]

var _map := {}
var _half := Vector2.ZERO
var _chance := RandomNumberGenerator.new()
var _plots := {}  ## model -> where it stands


func _init(map: Dictionary) -> void:
	_map = map
	_half = Vector2(map.half_length, map.half_width)
	_chance.seed = 7
	_ground()
	_forest()
	_meadow()
	_homes()
	for model: PackedScene in _plots:
		_plant(model, _plots[model])


func _ground() -> void:
	var plan := Image.create(int(2 * _half.x * DETAIL), int(2 * _half.y * DETAIL), false, Image.FORMAT_RG8)
	for i in plan.get_width():
		for j in plan.get_height():
			var spot := (Vector2(i, j) + Vector2.ONE * 0.5) / DETAIL - _half
			plan.set_pixel(i, j, Color(_edge(_to_lane(spot), 4.0), _edge(_to_square(spot), 0.0), 0))
	var material := ShaderMaterial.new()
	material.shader = GROUND
	material.set_shader_parameter("plan", ImageTexture.create_from_image(plan))
	material.set_shader_parameter("pattern", PATTERN)
	material.set_shader_parameter("half_size", _half)
	var plane := PlaneMesh.new()
	plane.size = 2.0 * _half + Vector2.ONE * 400.0
	add_child(Shapes.thing(plane, material))


## 0.5 at the edge of something, more inside. `width` is the distance of the edge from its middle.
func _edge(distance: float, width: float) -> float:
	return clampf(0.5 + (width - distance) / 5.0, 0.0, 1.0)


func _to_lane(spot: Vector2) -> float:
	var nearest := INF
	for lane: Array in _map.lanes:
		for i in range(1, lane.size()):
			var a := Vector2(lane[i - 1][0], lane[i - 1][1])
			var b := Vector2(lane[i][0], lane[i][1])
			nearest = minf(nearest, spot.distance_to(Geometry2D.get_closest_point_to_segment(spot, a, b)))
	return nearest


## Distance to the edge of a stone square around a home.
func _to_square(spot: Vector2) -> float:
	return Vector2(absf(spot.x) - _map.fountain_x + 1.0, spot.y).length() - 6.5


func _forest() -> void:
	var step := 2.7
	var reach := _half + Vector2.ONE * FOREST
	var x := -reach.x
	while x < reach.x:
		var y := -reach.y
		while y < reach.y:
			_grow(Vector2(x + _chance.randf_range(-0.9, 0.9), y + _chance.randf_range(-0.9, 0.9)))
			y += step
		x += step


func _grow(spot: Vector2) -> void:
	var beyond := maxf(absf(spot.x) - _half.x, absf(spot.y) - _half.y)
	# What stands between the camera and the lane must not hide it.
	var in_front := spot.y > _half.y or spot.x < -_half.x
	if beyond < (3.4 if in_front else 1.6):
		if beyond > 0.7 and _chance.randf() < 0.4:
			_put(ROCKS, spot, _chance.randf_range(3.0, 6.0))
		return
	if absf(spot.x) < 3.6:  # the stream goes on
		return
	if beyond > 12.0 and _chance.randf() < 0.13:
		_put(HILLS, spot, _chance.randf_range(3.5, 5.5))
	elif _chance.randf() < 0.86:
		_put(TREES, spot, _chance.randf_range(2.3, 3.3))


## Small things on the grass: tufts, stones, and lilies on the water.
func _meadow() -> void:
	var tufts: Array[Transform3D] = []
	for i in int(_half.x * _half.y * 9.0):
		var spot := Vector2(
			_chance.randf_range(-_half.x - 5, _half.x + 5), _chance.randf_range(-_half.y - 5, _half.y + 5)
		)
		if absf(spot.x) < 3.2 or _to_lane(spot) < 4.6 or _to_square(spot) < 0.5:
			continue
		if _chance.randf() < 0.035:
			_put(ROCKS, spot, _chance.randf_range(1.5, 3.0))
			continue
		var turn := Basis(Vector3.UP, _chance.randf() * TAU).scaled(Vector3.ONE * _chance.randf_range(0.6, 1.25))
		tufts.append(Transform3D(turn, Vector3(spot.x, 0, spot.y)))
	var material := ShaderMaterial.new()
	material.shader = GRASS
	add_child(_many(_tuft(), tufts, material))
	for i in int(_half.y * 2.5):
		var y := _chance.randf_range(-_half.y - 12, _half.y + 12)
		var middle := -(sin(y * 0.33) * 0.9 + sin(y * 0.12 + 1.0) * 0.8)
		if _to_lane(Vector2(middle, y)) > 5.5:
			_put(LILIES, Vector2(middle + _chance.randf_range(-1.1, 1.1), y), _chance.randf_range(3.0, 5.0))


func _homes() -> void:
	for team in 2:
		var side := -1.0 if team == 0 else 1.0
		var spring := Shapes.ring(_map.fountain_radius, Color(Palette.TEAM[team], 0.9), 0.1, 0.35)
		spring.position = Vector3(side * _map.fountain_x, 0.05, 0)
		add_child(spring)
		var inner := Shapes.ring(_map.fountain_radius * 0.55, Color(Palette.PALE[team], 0.8), 0.05, 0.3, 12.0)
		inner.position = spring.position + Vector3(0, 0.01, 0)
		add_child(inner)
		var behind := _half.x + 1.3
		for i in range(-3, 4):
			var wall := Transform3D(
				Basis(Vector3.UP, PI / 2).scaled(Vector3(2.0, 2.0, 2.0)), Vector3(side * behind, 0, i * 3.9)
			)
			if absf(i * 3.9) < _half.y:
				_plots.get_or_add(WALL, []).append(wall)
		for i: float in [-1.0, 1.0]:
			var flag := Transform3D(
				Basis(Vector3.UP, PI / 2).scaled(Vector3.ONE * 9.0),
				Vector3(side * (_map.fountain_x + 1.5), 0, i * (_map.fountain_radius + 1.6))
			)
			_plots.get_or_add(FLAGS[team], []).append(flag)


func _put(models: Array, spot: Vector2, size: float) -> void:
	var model: PackedScene = models[_chance.randi() % models.size()]
	var turn := Basis(Vector3.UP, _chance.randf() * TAU).scaled(Vector3.ONE * size)
	_plots.get_or_add(model, []).append(Transform3D(turn, Vector3(spot.x, 0, spot.y)))


## All copies of a model in one go, which is much faster than one node for each.
func _plant(model: PackedScene, places: Array) -> void:
	var example: Node = model.instantiate()
	var part: MeshInstance3D = example.find_children("*", "MeshInstance3D", true, false)[0]
	var made := _many(part.mesh, places, null)
	for kind: Array in TINTS:
		if model not in kind:
			continue
		var paint: BaseMaterial3D = part.mesh.surface_get_material(0).duplicate()
		paint.albedo_color = TINTS[kind]
		made.material_override = paint
	if model in HILLS:  # yellow grass becomes green, as cloth takes the colour of a team
		var turf := ShaderMaterial.new()
		turf.shader = Figure.SKIN
		turf.set_shader_parameter("skin", part.mesh.surface_get_material(0).albedo_texture)
		turf.set_shader_parameter("cloth", Vector2(0.1, 0.25))
		turf.set_shader_parameter("team", Color("4f8a2c"))
		turf.set_shader_parameter("shade", 0.5)
		made.material_override = turf
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	add_child(made)
	example.free()


func _many(mesh: Mesh, places: Array, material: Material) -> MultiMeshInstance3D:
	var all := MultiMesh.new()
	all.transform_format = MultiMesh.TRANSFORM_3D
	all.mesh = mesh
	all.instance_count = places.size()
	for i in places.size():
		all.set_instance_transform(i, places[i])
	var made := MultiMeshInstance3D.new()
	made.multimesh = all
	made.material_override = material
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return made


func _tuft() -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 5:
		var out := Vector3(cos(i * 1.3), 0, sin(i * 1.3))
		var wide := Vector3(-out.z, 0, out.x) * 0.05
		var root := out * 0.07
		for corner: Vector3 in [root - wide, root + wide, root + out * 0.16 + Vector3(0, 0.3 + 0.05 * (i % 3), 0)]:
			made.add_vertex(corner)
	made.generate_normals()
	return made.commit()
