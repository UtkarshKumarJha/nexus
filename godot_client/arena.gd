class_name Arena
extends Node3D
## The place itself: ground, stream, lanes, homes, and the forest around them. Only the wind and the
## stream move here, and nothing tall stands where units walk.

const GROUND := preload("res://shaders/ground.gdshader")
const GRASS := preload("res://shaders/grass.gdshader")
const THINGS := preload("res://shaders/things.tres")
const PATTERN := preload("res://assets/world/pattern.png")
const FOREST := 34.0  ## how far the forest reaches beyond the edge
const BLOCK := 26.0  ## what stands in one block is drawn, or left out, together
const DETAIL := 3.0  ## pixels of the plan per world unit
## Leaves on blue's side, in the middle, and on red's side. Never near the hues of a team.
const LEAVES := [
	[Color("2f7f78"), Color("3b8f80"), Color("2a6f73")], [Color("4b8b45"), Color("5f9c4a"), Color("3f7b48")],
	[Color("a58f3a"), Color("b99a3f"), Color("86883a")],
]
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
const GATE := preload("res://assets/world/wall_straight_gate.gltf")
const FENCE := preload("res://assets/world/fence_stone_straight.gltf")
const MILL := preload("res://assets/world/building_watermill_green.gltf")
const RUIN := preload("res://assets/world/building_destroyed.gltf")
const CORNERS := [
	preload("res://assets/world/building_tower_B_blue.gltf"), preload("res://assets/world/building_tower_B_red.gltf"),
]
const BARRACKS := [
	preload("res://assets/world/building_barracks_blue.gltf"), preload("res://assets/world/building_barracks_red.gltf"),
]
const RANGES := [
	preload("res://assets/world/building_archeryrange_blue.gltf"),
	preload("res://assets/world/building_archeryrange_red.gltf"),
]
const SMITHS := [
	preload("res://assets/world/building_blacksmith_blue.gltf"),
	preload("res://assets/world/building_blacksmith_red.gltf"),
]
const TENT := preload("res://assets/world/tent.gltf")
const RACK := preload("res://assets/world/weaponrack.gltf")
const BARREL := preload("res://assets/world/barrel.gltf")
const CRATE := preload("res://assets/world/crate_A_big.gltf")
const OPEN_CRATE := preload("res://assets/world/crate_open.gltf")
const TARGET := preload("res://assets/world/target.gltf")
const LUMBER := preload("res://assets/world/resource_lumber.gltf")
const STONE := preload("res://assets/world/resource_stone.gltf")
const BARROW := preload("res://assets/world/wheelbarrow.gltf")
const STUMP := preload("res://assets/world/tree_single_A_cut.gltf")
## What stands around a home: model (or one for each team), steps from the end of the map towards the
## middle, steps beyond the edge of the field (minus: far side, away from the camera), turn, size.
const CAMP := [
	[BARRACKS, 7.0, -4.6, 0.0, 4.2], [SMITHS, 14.0, -3.8, 0.2, 3.6], [RANGES, 0.6, -4.4, 0.35, 3.6],
	[RACK, 10.8, -1.6, 0.3, 6.0], [BARREL, 11.9, -1.7, 0.0, 4.5], [BARREL, 12.5, -1.3, 0.8, 4.5],
	[LUMBER, 17.4, -1.9, 0.5, 3.4], [CRATE, 3.6, -1.4, 0.3, 4.5], [CRATE, 4.5, -1.7, 0.9, 5.0],
	[TENT, 3.4, 2.6, 0.3, 5.5], [TENT, 7.2, 3.0, -0.2, 5.5], [CRATE, 5.4, 1.8, 0.5, 4.5],
	[OPEN_CRATE, 5.3, 2.8, 0.1, 4.5], [BARREL, 9.2, 2.0, 0.0, 4.5], [TARGET, 12.4, 2.4, -0.9, 6.0],
	[TARGET, 14.4, 2.9, -0.7, 6.0], [BARROW, 10.6, 1.9, 1.2, 5.0], [STONE, 16.6, 2.0, 0.4, 3.4],
]
const FLAGS := [
	preload("res://assets/world/flag_blue.gltf"), preload("res://assets/world/flag_red.gltf"),
]

var _map := {}
var _half := Vector2.ZERO
var _chance := RandomNumberGenerator.new()
var _plots := {}  ## [model, tone] -> where it stands
var _shade: Image  ## how dark the ground is, below what stands on it
var _kept := []  ## [spot, radius]: where the forest does not grow
var _blots := {}  ## width in pixels -> a soft dark spot


func _init(map: Dictionary) -> void:
	_map = map
	_half = Vector2(map.half_length, map.half_width)
	_chance.seed = 7
	var room := Vector2i(2.0 * (_half + Vector2.ONE * FOREST) * DETAIL)
	_shade = Image.create_empty(room.x, room.y, false, Image.FORMAT_RGBA8)
	_homes()
	_crossings()
	_forest()
	_meadow()
	_plant()
	_ground()


func _ground() -> void:
	var plan := Image.create(int(2 * _half.x * DETAIL), int(2 * _half.y * DETAIL), false, Image.FORMAT_RGB8)
	for i in plan.get_width():
		for j in plan.get_height():
			var spot := (Vector2(i, j) + Vector2.ONE * 0.5) / DETAIL - _half
			var lane := _edge(_to_lane(spot), _map.river.bridge)
			plan.set_pixel(i, j, Color(lane, _edge(_to_square(spot), 0.0), _edge(_to_deck(spot), 0.0)))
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
	material.set_shader_parameter("home", _map.fountain_x - 1.0)
	material.set_shader_parameter("shade", ImageTexture.create_from_image(_shade))
	material.set_shader_parameter("shade_half", _half + Vector2.ONE * FOREST)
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
	return spot.distance_to(_on_lane(spot))


func _on_lane(spot: Vector2) -> Vector2:
	var nearest := Vector2.INF
	for lane: Array in _map.lanes:
		for i in range(1, lane.size()):
			var a := Vector2(lane[i - 1][0], lane[i - 1][1])
			var b := Vector2(lane[i][0], lane[i][1])
			var here := Geometry2D.get_closest_point_to_segment(spot, a, b)
			if spot.distance_squared_to(here) < spot.distance_squared_to(nearest):
				nearest = here
	return nearest


## Distance to the edge of the planks that carry a lane over the stream.
func _to_deck(spot: Vector2) -> float:
	return absf(spot.x - _river_x(_on_lane(spot).y)) - _map.river.half_width - 1.0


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
	for place: Array in _kept:
		if spot.distance_to(place[0]) < place[1]:
			return
	if beyond > 12.0 and _chance.randf() < 0.085:
		_put(HILLS, spot, _chance.randf_range(3.5, 5.5))
	elif beyond < 6.0 and _chance.randf() < 0.07:
		_put([STUMP], spot, _chance.randf_range(3.0, 4.0))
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
		var behind := side * (_half.x + 1.3)
		for i in range(-2, 3):
			_stand(GATE if i == 0 else WALL, Vector2(behind, i * 3.9), -side * PI / 2, 2.0)
		for i: float in [-1.0, 1.0]:
			_stand(CORNERS[team], Vector2(behind, i * 10.6), -side * PI / 2, 2.6)
			for j in 4:
				_fence(Vector2(side * (_half.x - 0.6 - j * 2.7), i * (_half.y + 0.5)), 2.35)
		for thing: Array in CAMP:
			var beyond: float = thing[2]
			var spot := Vector2(side * (_half.x - thing[1]), beyond + signf(beyond) * _half.y)
			_stand(thing[0][team] if thing[0] is Array else thing[0], spot, -side * thing[3], thing[4])
			if is_same(thing[0], SMITHS):
				var smoke := Effects.smoke()
				var chimney: Vector3 = Vector3(0.21, 1.0, -0.14).rotated(Vector3.UP, -side * thing[3]) * thing[4]
				smoke.position = Vector3(spot.x, 0, spot.y) + chimney
				add_child(smoke)
		for i: float in [-1.0, 1.0]:
			var flag := Transform3D(
				Basis(Vector3.UP, PI / 2).scaled(Vector3.ONE * 9.0),
				Vector3(side * (_map.fountain_x + 1.5), 0, i * (_map.fountain_radius + 1.6))
			)
			_plots.get_or_add([FLAGS[team], 0], []).append(flag)


## Where a lane goes over the stream it has a low wall on both sides. A mill and a ruin mark the middle.
func _crossings() -> void:
	for lane: Array in _map.lanes:
		for i: float in [-1.0, 1.0]:
			var middle := _on_lane(Vector2(0, lane[lane.size() / 2][1]))
			var edge: float = middle.y + i * (_map.river.bridge + 0.25)
			for j: float in [-1.0, 1.0]:
				_fence(Vector2(_river_x(middle.y) + j * 1.05, edge), 1.9)
	var bank := -_half.y - 4.0
	_stand(MILL, Vector2(_river_x(bank) + 2.0, bank), PI / 2, 4.4)
	_stand(RUIN, Vector2(8.5, _half.y + 3.4), 0.7, 3.6)
	_stand(STONE, Vector2(5.4, _half.y + 2.4), 0.4, 3.4)


## Something with a place of its own. The forest leaves room for it.
func _stand(model: PackedScene, spot: Vector2, turn: float, size: float) -> void:
	_plots.get_or_add([model, 0], []).append(
		Transform3D(Basis(Vector3.UP, turn).scaled(Vector3.ONE * size), Vector3(spot.x, 0, spot.y))
	)
	_kept.append([spot, 1.0 + 0.9 * size])
	_darken(spot, 1.9 * size if model not in [RACK, BARREL, CRATE, OPEN_CRATE, TARGET, BARROW] else 0.4 * size)


## A piece of low wall along the lane. The model does not have its middle at zero.
func _fence(spot: Vector2, size: float) -> void:
	var turn := Basis(Vector3.UP, PI / 2).scaled(Vector3(size, 1.5 * size, size))
	_plots.get_or_add([FENCE, 0], []).append(Transform3D(turn, Vector3(spot.x, 0, spot.y - size)))
	_darken(spot, size)


func _put(models: Array, spot: Vector2, size: float) -> void:
	var model: PackedScene = models[_chance.randi() % models.size()]
	var turn := Basis(Vector3.UP, _chance.randf() * TAU).scaled(Vector3.ONE * size)
	var tone := 0
	if models == TREES or models == HILLS:
		var side := clampf(spot.x / 26.0 + _chance.randf_range(-0.45, 0.45), -1.0, 1.0)
		tone = 3 * roundi(1.0 + side) + _chance.randi() % 3
	_plots.get_or_add([model, tone], []).append(Transform3D(turn, Vector3(spot.x, 0, spot.y)))
	if models != LILIES:
		_darken(spot, size * (1.9 if models == HILLS else 0.62))


## A soft shadow on the ground, `width` world units wide.
func _darken(spot: Vector2, width: float) -> void:
	var pixels := clampi(roundi(width * DETAIL / 2.0) * 2, 2, 48)
	if not _blots.has(pixels):
		var blot := Image.create_empty(pixels, pixels, false, Image.FORMAT_RGBA8)
		for i in pixels:
			for j in pixels:
				var out := (Vector2(i, j) + Vector2.ONE * 0.5).distance_to(Vector2.ONE * pixels / 2.0) / pixels * 2.0
				blot.set_pixel(i, j, Color(0, 0, 0, 0.8 * smoothstep(1.0, 0.35, out)))
		_blots[pixels] = blot
	var corner := (spot + _half + Vector2.ONE * FOREST) * DETAIL - Vector2.ONE * pixels / 2.0
	_shade.blend_rect(_blots[pixels], Rect2i(0, 0, pixels, pixels), Vector2i(corner))


## Everything that stands in one block becomes a single mesh. Drawing each kind of model by itself
## took hundreds of goes for a picture, and those cost the processor more than the triangles do.
func _plant() -> void:
	var blocks := {}  # block -> all shapes in it, each with its place
	for kind: Array in _plots:
		var full := _coloured(kind[0], kind[1])
		var simple := _coloured(kind[0], kind[1], true) if kind[0] in TREES else full
		for place: Transform3D in _plots[kind]:
			var block := _block(place)
			for part: Array in full if block[1] else simple:
				if part[2].contains("wheel"):
					_turn(part[0], place * part[1])
					continue
				blocks.get_or_add(block, []).append([part[0], place * part[1]])
	for block: Array in blocks:
		var tool := SurfaceTool.new()
		for shape: Array in blocks[block]:
			tool.append_from(shape[0], 0, shape[1])
		var made := MeshInstance3D.new()
		made.mesh = tool.commit()
		made.material_override = THINGS
		if not block[1]:
			made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(made)


## The wheel of a mill, in the stream.
func _turn(mesh: Mesh, place: Transform3D) -> void:
	var axle := Node3D.new()
	axle.transform = place
	var wheel := Shapes.thing(mesh, THINGS)
	axle.add_child(wheel)
	add_child(axle)
	wheel.create_tween().set_loops().tween_property(wheel, "rotation:z", TAU, 9.0).from(0.0)


## Blocks outside the picture cost nothing. Shadows are only worth their price near the lanes.
func _block(place: Transform3D) -> Array:
	var spot := Vector2(place.origin.x, place.origin.z)
	return [(spot / BLOCK).floor(), absf(spot.x) < _half.x + 6.0 and absf(spot.y) < _half.y + 6.0]


## A model with its colours in its corners. The pack paints everything from one small picture of
## smooth colours, so this looks the same, and different models can be drawn together. `simple` takes
## the shape with fewer triangles that Godot made when it imported the model, if there is one.
func _coloured(model: PackedScene, tone: int, simple := false) -> Array:
	var example: Node3D = model.instantiate()
	var parts := []
	for part: MeshInstance3D in example.find_children("*", "MeshInstance3D", true, false):
		var place := part.transform
		var above := part.get_parent()
		while above != example and above is Node3D:
			place = above.transform * place
			above = above.get_parent()
		parts.append([coloured(part.mesh, simple, _tint.bind(model, tone), _loose.bind(model)), place, part.name])
	example.free()
	return parts


static func coloured(mesh: Mesh, simple := false, tint := Callable(), loose := Callable()) -> ArrayMesh:
	var picture: Image = mesh.surface_get_material(0).albedo_texture.get_image()
	var size := Vector2(picture.get_size())
	var shape := mesh.surface_get_arrays(0)
	var top: float = mesh.get_aabb().end.y
	var foot: float = mesh.get_aabb().position.y
	var colors := PackedColorArray()
	var wind := PackedVector2Array()
	for i: int in shape[Mesh.ARRAY_TEX_UV].size():
		var spot: Vector2 = shape[Mesh.ARRAY_TEX_UV][i]
		var color := picture.get_pixelv(Vector2i(spot.posmod(1.0) * size))
		if color.s > 0.3 and color.h > 0.025 and color.h < 0.115:  # wood: orange looks like red's colour
			color = Color.from_hsv(0.092, 0.6 * color.s, 0.72 * color.v)
		if tint.is_valid():
			color = tint.call(color)
		var corner: Vector3 = shape[Mesh.ARRAY_VERTEX][i]
		var height := clampf(corner.y / top, 0.0, 1.0) if foot > -0.5 * top else 1.0  # a wheel has no foot
		color *= 0.8 + 0.3 * height
		color.a = 0.55 + 0.45 * smoothstep(0.0, 0.5, height)
		colors.append(color)
		wind.append(loose.call(corner, height) if loose.is_valid() else Vector2.ZERO)
	var kept := []
	kept.resize(Mesh.ARRAY_MAX)
	for part: int in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_INDEX]:
		kept[part] = shape[part]
	kept[Mesh.ARRAY_COLOR] = colors
	kept[Mesh.ARRAY_TEX_UV] = wind
	var simpler: Array = RenderingServer.mesh_get_surface(mesh.get_rid(), 0).get("lods", [])
	if simple and simpler:
		var packed: PackedByteArray = simpler[0].index_data
		var corners := PackedInt32Array()
		for i in packed.size() / 2:  # two bytes each: no model has more than 65535 corners
			corners.append(packed.decode_u16(2 * i))
		kept[Mesh.ARRAY_INDEX] = corners
	var made := ArrayMesh.new()
	made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, kept)
	return made


## What the wind does with a corner of a model, see things.gdshader.
func _loose(corner: Vector3, height: float, model: PackedScene) -> Vector2:
	if model in FLAGS and corner.z < -0.015:
		return Vector2(1.5 * -corner.z, 9.0 * -corner.z)
	return Vector2(0.13 * height * height, 0.0) if model in TREES else Vector2.ZERO


## The models come from different sets. This brings their colours together.
func _tint(color: Color, model: PackedScene, tone: int) -> Color:
	var leaves: Color = LEAVES[tone / 3][tone % 3]
	if model in TREES or model in HILLS:
		if color.g > color.r * 1.15 and color.g > color.b:  # needles
			return leaves * (0.5 + 0.7 * color.v)
		if color.s > 0.1 and color.h > 0.1 and color.h < 0.25:  # yellow grass
			return leaves.lerp(Color("5a7a3c"), 0.6) * (0.3 + 0.75 * color.v)
	if (model == MILL or model in LILIES) and color.g > color.r * 1.15 and color.g > color.b:
		return Color("5fa058") * (0.35 + 0.8 * color.v)
	if model in ROCKS or model in HILLS or model == STONE:
		return color * Color(0.74, 0.72, 0.72)
	if model == FENCE:
		return color * Color(0.84, 0.82, 0.81)
	if model in [WALL, GATE]:
		return color * Color(0.68, 0.67, 0.67)
	return color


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
