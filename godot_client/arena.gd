class_name Arena
extends Node3D
## The place itself: ground, stream, lanes, homes, and the forest around them. Nothing here moves,
## and nothing tall stands where units walk.

const GROUND := preload("res://shaders/ground.gdshader")
const GRASS := preload("res://shaders/grass.gdshader")
const PATTERN := preload("res://assets/world/pattern.png")
const FOREST := 34.0  ## how far the forest reaches beyond the edge
const BLOCK := 26.0  ## what stands in one block is drawn, or left out, together
const DETAIL := 2.0  ## pixels of the plan per world unit
const TREES := [
	preload("res://assets/world/tree_single_A.gltf"), preload("res://assets/world/tree_single_A.gltf"),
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
	_plant()


func _ground() -> void:
	var plan := Image.create(int(2 * _half.x * DETAIL), int(2 * _half.y * DETAIL), false, Image.FORMAT_RG8)
	for i in plan.get_width():
		for j in plan.get_height():
			var spot := (Vector2(i, j) + Vector2.ONE * 0.5) / DETAIL - _half
			plan.set_pixel(i, j, Color(_edge(_to_lane(spot), _map.river.bridge), _edge(_to_square(spot), 0.0), 0))
	var bends := Image.create(_map.river.x.size(), 1, false, Image.FORMAT_RH)
	for i in bends.get_width():
		bends.set_pixel(i, 0, Color(_map.river.x[i], 0, 0))
	var material := ShaderMaterial.new()
	material.shader = GROUND
	material.set_shader_parameter("river", ImageTexture.create_from_image(bends))
	material.set_shader_parameter("river_half", _map.river.half_width)
	material.set_shader_parameter("plan", ImageTexture.create_from_image(plan))
	material.set_shader_parameter("pattern", PATTERN)
	material.set_shader_parameter("half_size", _half)
	var plane := PlaneMesh.new()
	plane.size = 2.0 * _half + Vector2.ONE * 400.0
	add_child(Shapes.thing(plane, material))


## 0.5 at the edge of something, more inside. `width` is the distance of the edge from its middle.
func _edge(distance: float, width: float) -> float:
	return clampf(0.5 + (width - distance) / 5.0, 0.0, 1.0)


func _river_x(y: float) -> float:
	var all: Array = _map.river.x
	return all[clampi(roundi(y) + all.size() / 2, 0, all.size() - 1)]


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
	var step := 2.15
	var reach := _half + Vector2.ONE * FOREST
	var x := -reach.x
	while x < reach.x:
		var y := -reach.y
		while y < reach.y:
			_grow(Vector2(x + _chance.randf_range(-0.7, 0.7), y + _chance.randf_range(-0.7, 0.7)))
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
	if absf(spot.x - _river_x(spot.y)) < _map.river.half_width + 1.4:
		return
	if beyond > 12.0 and _chance.randf() < 0.085:
		_put(HILLS, spot, _chance.randf_range(3.5, 5.5))
	elif _chance.randf() < 0.86:
		_put(TREES, spot, _chance.randf_range(2.6, 4.0))


## Small things on the grass: tufts, stones, and lilies on the water.
func _meadow() -> void:
	var tufts := []
	for i in int(_half.x * _half.y * 9.0):
		var spot := Vector2(
			_chance.randf_range(-_half.x - 5, _half.x + 5), _chance.randf_range(-_half.y - 5, _half.y + 5)
		)
		var bank: float = _map.river.half_width + 0.8
		if absf(spot.x - _river_x(spot.y)) < bank or _to_lane(spot) < 4.6 or _to_square(spot) < 0.5:
			continue
		if _chance.randf() < 0.035:
			_put(ROCKS, spot, _chance.randf_range(1.5, 3.0))
			continue
		var turn := Basis(Vector3.UP, _chance.randf() * TAU).scaled(Vector3.ONE * _chance.randf_range(0.6, 1.25))
		tufts.append(Transform3D(turn, Vector3(spot.x, 0, spot.y)))
	var material := ShaderMaterial.new()
	material.shader = GRASS
	var blocks := {}
	for tuft: Transform3D in tufts:
		blocks.get_or_add(_block(tuft)[0], []).append(tuft)
	for block: Array in blocks.values():
		var all := MultiMesh.new()
		all.transform_format = MultiMesh.TRANSFORM_3D
		all.mesh = _tuft()
		all.instance_count = block.size()
		for i in block.size():
			all.set_instance_transform(i, block[i])
		var made := MultiMeshInstance3D.new()
		made.multimesh = all
		made.material_override = material
		made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(made)
	for i in int(_half.y * 2.5):
		var y := _chance.randf_range(-_half.y - 12, _half.y + 12)
		var middle := _river_x(y)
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


## Everything that stands in one block becomes a single mesh. Drawing each kind of model by itself
## took hundreds of goes for a picture, and those cost the processor more than the triangles do.
func _plant() -> void:
	var blocks := {}  # block -> all shapes in it, each with its place
	for model: PackedScene in _plots:
		var full := _coloured(model)
		var simple := _coloured(model, true) if model in TREES else full
		for place: Transform3D in _plots[model]:
			var block := _block(place)
			blocks.get_or_add(block, []).append([full if block[1] else simple, place])
	var material := StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.vertex_color_is_srgb = true
	material.roughness = 0.5
	for block: Array in blocks:
		var tool := SurfaceTool.new()
		for shape: Array in blocks[block]:
			tool.append_from(shape[0], 0, shape[1])
		var made := MeshInstance3D.new()
		made.mesh = tool.commit()
		made.material_override = material
		if not block[1]:
			made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(made)


## Blocks outside the picture cost nothing. Shadows are only worth their price near the lanes.
func _block(place: Transform3D) -> Array:
	var spot := Vector2(place.origin.x, place.origin.z)
	return [(spot / BLOCK).floor(), absf(spot.x) < _half.x + 6.0 and absf(spot.y) < _half.y + 6.0]


## A model with its colours in its corners. The pack paints everything from one small picture of
## smooth colours, so this looks the same, and different models can be drawn together. `simple` takes
## the shape with fewer triangles that Godot made when it imported the model, if there is one.
func _coloured(model: PackedScene, simple := false) -> ArrayMesh:
	var example: Node = model.instantiate()
	var mesh: Mesh = example.find_children("*", "MeshInstance3D", true, false)[0].mesh
	var picture: Image = mesh.surface_get_material(0).albedo_texture.get_image()
	var size := Vector2(picture.get_size())
	var shape := mesh.surface_get_arrays(0)
	var colors := PackedColorArray()
	for spot: Vector2 in shape[Mesh.ARRAY_TEX_UV]:
		colors.append(_tint(model, picture.get_pixelv(Vector2i(spot.posmod(1.0) * size))))
	var kept := []
	kept.resize(Mesh.ARRAY_MAX)
	for part: int in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_INDEX]:
		kept[part] = shape[part]
	kept[Mesh.ARRAY_COLOR] = colors
	var simpler: Array = RenderingServer.mesh_get_surface(mesh.get_rid(), 0).get("lods", [])
	if simple and simpler:
		var packed: PackedByteArray = simpler[0].index_data
		var corners := PackedInt32Array()
		for i in packed.size() / 2:  # two bytes each: no model has more than 65535 corners
			corners.append(packed.decode_u16(2 * i))
		kept[Mesh.ARRAY_INDEX] = corners
	example.free()
	var made := ArrayMesh.new()
	made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, kept)
	return made


## The models come from different sets. This brings their colours together.
func _tint(model: PackedScene, own: Color) -> Color:
	var color := own.srgb_to_linear()
	if model in HILLS:  # yellow grass becomes green
		if own.s > 0.1 and own.h > 0.1 and own.h < 0.25:
			color = Color("4f8a2c").srgb_to_linear() * (0.1 + 0.95 * own.v)
		color *= 0.5
	elif model in TREES:
		color *= Color("cfc58a").srgb_to_linear()
	elif model in ROCKS:
		color *= Color("a9a59c").srgb_to_linear()
	color.a = 1.0
	return color.linear_to_srgb()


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
