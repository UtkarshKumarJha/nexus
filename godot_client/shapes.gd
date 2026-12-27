class_name Shapes
## Small building blocks that several parts of the world use.

const RING := preload("res://shaders/ring.gdshader")
const BUBBLE := preload("res://shaders/bubble.gdshader")

static var _kept := {}


## A circle on the ground.
static func ring(
	radius: float, color: Color, line := 0.08, filling := 0.1, dashes := 0.0, shade := 0.0
) -> MeshInstance3D:
	var material := ShaderMaterial.new()
	material.shader = RING
	var plane: Mesh = PlaneMesh.new()
	if filling > 0.0 or shade > 0.0:
		plane.size = Vector2.ONE * 2.2 * radius
	else:
		plane = _band(radius - 2.0 * line - 0.12, radius + 0.12, 1.1 * radius)
	for value: Array in [
		["color", color], ["radius", radius], ["size", 1.1 * radius], ["line", line],
		["filling", filling], ["dashes", dashes], ["shade", shade],
	]:
		material.set_shader_parameter(value[0], value[1])
	return thing(plane, material)


## Only the edge of a circle: a wide one with nothing inside would still cost each pixel inside.
static func _band(inner: float, outer: float, size: float) -> ArrayMesh:
	const PARTS := 72
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in PARTS:
		for corner: Vector2 in [Vector2(0, 0), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0), Vector2(0, 1), Vector2(1, 1)]:
			var spot := Vector2.from_angle((i + corner.x) * TAU / PARTS) * (inner if corner.y == 0.0 else outer)
			made.set_uv(spot / (2.0 * size) + Vector2(0.5, 0.5))
			made.add_vertex(Vector3(spot.x, 0, spot.y))
	return made.commit()


static func bubble(radius: float, color: Color) -> MeshInstance3D:
	var material := ShaderMaterial.new()
	material.shader = BUBBLE
	material.set_shader_parameter("color", color)
	material.set_shader_parameter("picture", preload("res://assets/world/pattern.png"))
	var sphere := SphereMesh.new()
	sphere.radius = radius
	sphere.height = 2.0 * radius
	return thing(sphere, material)


static var _painted := {}  ## effects come by the hundred, and most look like one before


## The material of short-lived things. Each combination is made once.
static func paint(shader: Shader, values: Dictionary) -> ShaderMaterial:
	var key := [shader, values]
	if not _painted.has(key):
		var material := ShaderMaterial.new()
		material.shader = shader
		for value: String in values:
			material.set_shader_parameter(value, values[value])
		_painted[key] = material
	return _painted[key]


static func thing(mesh: Mesh, material: Material) -> MeshInstance3D:
	var made := MeshInstance3D.new()
	made.mesh = mesh
	made.material_override = material
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return made


## A long crystal with six uneven sides, a shoulder, and a tip that leans.
static func crystal(size: float) -> ArrayMesh:
	const WIDE: Array[float] = [0.50, 0.40, 0.53, 0.43, 0.48, 0.38]
	const RISE: Array[float] = [0.62, 0.38, 0.52, 0.72, 0.44, 0.58]
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	made.set_smooth_group(-1)
	var top := Vector3(0.08, 1.5, 0.05) * size
	var foot := Vector3(0.0, -1.0, 0.0) * size
	for i in 6:
		var next := (i + 1) % 6
		var way := Vector3.RIGHT.rotated(Vector3.UP, -i * TAU / 6) * WIDE[i] * size
		var beside := Vector3.RIGHT.rotated(Vector3.UP, -next * TAU / 6) * WIDE[next] * size
		var a := way + Vector3.UP * RISE[i] * size
		var b := beside + Vector3.UP * RISE[next] * size
		var c := 0.82 * way - Vector3.UP * 0.28 * size
		var d := 0.82 * beside - Vector3.UP * 0.28 * size
		for corner: Vector3 in [a, b, top, c, b, a, c, d, b, d, c, foot]:
			made.add_vertex(corner)
	made.generate_normals()
	return made.commit()


## A stone with flat sides, for those that fly.
static func stone(size: float) -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	made.set_smooth_group(-1)
	var chance := RandomNumberGenerator.new()
	chance.seed = 4
	var ring: Array[Vector3] = []
	for i in 10:
		var out := Vector3.RIGHT.rotated(Vector3.UP, -i * TAU / 5 - (0.6 if i > 4 else 0.0)) * chance.randf_range(0.42, 0.58)
		ring.append((out + Vector3(0, 0.24 if i > 4 else -0.2, 0)) * size)
	for i in 5:
		var next := (i + 1) % 5
		made.set_color(Color.WHITE.darkened(chance.randf_range(0.0, 0.25)))
		for corner: Vector3 in [
			ring[i], ring[next], ring[i + 5], ring[next], ring[next + 5], ring[i + 5],
			ring[i + 5], ring[next + 5], Vector3(0.05, 0.42, 0) * size, ring[next], ring[i], Vector3(0, -0.4, 0) * size,
		]:
			made.add_vertex(corner)
	made.generate_normals()
	return made.commit()


## A lance that flies along y, and the light that it draws behind it, if that is not black.
static func spear(light: Color) -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	made.set_smooth_group(-1)
	for i in 5:
		var a := Vector3.RIGHT.rotated(Vector3.UP, -i * TAU / 5) * 0.15 + Vector3(0, 0.35, 0)
		var b := Vector3.RIGHT.rotated(Vector3.UP, -(i + 1) * TAU / 5) * 0.15 + Vector3(0, 0.35, 0)
		for corner: Vector3 in [a, b, Vector3(0, 1.1, 0), b, a, Vector3(0, -1.1, 0)]:
			made.add_vertex(corner)
	made.generate_normals()
	var mesh := made.commit()
	if light == Color.BLACK:
		return mesh
	made.clear()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	for aside: Vector3 in [Vector3(0.16, 0, 0), Vector3(0, 0, 0.16)]:
		for corner: Vector2 in [Vector2(-1, 0), Vector2(1, 0), Vector2(0, 1)]:
			made.set_color(light if corner.y == 0.0 else Color.BLACK)
			made.add_vertex(aside * corner.x + Vector3(0, 0.3 - 4.5 * corner.y, 0))
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	glow.cull_mode = BaseMaterial3D.CULL_DISABLED
	glow.vertex_color_use_as_albedo = true
	made.set_material(glow)
	return made.commit(mesh)


static var _vines: ArrayMesh  ## one for all heroes


## Vines that break out of the ground, wind around somebody and hold them.
static func thorns() -> ArrayMesh:
	if _vines:
		return _vines
	const VINES := 9
	const SIDES := 6
	const STEPS := 18
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	var chance := RandomNumberGenerator.new()
	chance.seed = 4
	var put := func(spot: Vector3, out: Vector3, color: Color) -> void:
		made.set_color(color)
		made.set_normal(out)
		made.add_vertex(spot)
	for i in VINES:
		var from := (i + chance.randf_range(-0.3, 0.3)) * TAU / VINES
		var turn := chance.randf_range(2.4, 4.0) * (1 if i % 2 else -1)  # they cross each other
		var high := chance.randf_range(0.55, 1.7)
		var thick := chance.randf_range(0.06, 0.10)
		var path := func(u: float) -> Vector3:
			var far := 1.0 + 0.14 * sin(minf(5.0 * u, PI)) - 0.42 * smoothstep(0.1, 0.6, u) + 0.2 * smoothstep(0.85, 1.0, u) + 0.05 * sin(11.0 * u + i)
			var up := high * (0.62 * smoothstep(-0.08, 0.28, u) + 0.38 * u) + 0.05 * sin(13.0 * u + 2.0 * i)
			return Vector3(far, 0, 0).rotated(Vector3.UP, from + turn * smoothstep(-0.1, 1.1, u) * u) + Vector3.UP * (up - 0.12)
		var rings: Array = []  # of [spot, normal, color] for each side
		for k in STEPS + 1:
			var u := k / float(STEPS)
			var middle: Vector3 = path.call(u)
			var along: Vector3 = (path.call(u + 0.02) - path.call(u - 0.02)).normalized()
			var first := (Vector3(middle.x, 0, middle.z) - along * along.dot(Vector3(middle.x, 0, middle.z))).normalized()
			var color := Color("46321f").lerp(Color("5f7a2c"), smoothstep(0.25, 0.95, u))
			var ring: Array = []
			for s in SIDES:
				var angle := s * TAU / SIDES + 1.6 * u * TAU  # ridges of the bark twist around the stem
				var out := first * cos(angle) + first.cross(along) * sin(angle)
				ring.append([middle + out * thick * (1.0 - 0.85 * u) * (1.0 if s % 2 else 0.78), out, color.darkened(0.0 if s % 2 else 0.5)])
			rings.append(ring)
		for k in STEPS:
			for s in SIDES:
				var next := (s + 1) % SIDES
				for corner: Array in [rings[k][s], rings[k][next], rings[k + 1][s], rings[k][next], rings[k + 1][next], rings[k + 1][s]]:
					put.callv(corner)
			if k == 0:
				continue
			var root: Array = rings[k][(3 * k + 1) % SIDES]  # a thorn, bent backwards
			var out: Vector3 = root[1]
			var down: Vector3 = (rings[k - 1][0][0] - rings[k][0][0]).normalized()
			var across := out.cross(down) * 0.022
			var tip: Vector3 = root[0] + out * chance.randf_range(0.09, 0.16) + down * 0.05
			for corner: Vector3 in [root[0] + across, tip, root[0] - across, root[0] + down * 0.05, tip, root[0] + across, root[0] - across, tip, root[0] + down * 0.05]:
				put.call(corner, out, Color("e0cfa0") if corner == tip else Color("5a3220"))
			if k > 4 and k % 3 == i % 3:  # a leaf
				var way := (out + Vector3.UP * 0.6 + down * chance.randf_range(-0.8, 0.8)).normalized() * chance.randf_range(0.16, 0.24)
				var wide := way.cross(Vector3.UP).normalized() * 0.07
				var fold: Vector3 = root[0] + way * 0.5 - Vector3.UP * 0.02
				for corner: Vector3 in [root[0], fold + wide, root[0] + way, root[0], root[0] + way, fold - wide, root[0], root[0] + way, fold + wide, root[0], fold - wide, root[0] + way]:
					put.call(corner, Vector3.UP, Color("9cc24a") if corner == root[0] + way else Color("3f6a24"))
		var hole: Vector3 = path.call(0.0)
		for s in 6:  # pieces of the pavement around its foot
			var spot := Vector3(hole.x, 0, hole.z) + Vector3(chance.randf_range(0.10, 0.24), 0, 0).rotated(Vector3.UP, s * TAU / 6 + chance.randf())
			var size := chance.randf_range(0.05, 0.11)
			var turned := chance.randf_range(0.0, TAU)
			var tip := spot + Vector3(chance.randf_range(-0.04, 0.04), size, chance.randf_range(-0.04, 0.04))
			for k in 4:
				var ends: Array = [k, k + 1].map(func(n: int) -> Vector3: return spot + Vector3(size, 0, 0).rotated(Vector3.UP, turned + n * TAU / 4))
				for corner: Vector3 in [tip, ends[1], ends[0]]:
					put.call(corner, (ends[0] + ends[1] - 2.0 * spot + Vector3.UP * size).normalized(), Color("8a8478") if corner == tip else Color("4d483f"))
	_vines = made.commit()
	return _vines


## Three sparks that chase each other around the head of somebody who is stunned. All light is bright in
## the middle and fades out to the sides.
static func whirl() -> ArrayMesh:
	const STEPS := 9
	const BRIGHT := Color(1.0, 0.95, 0.75)
	const WARM := Color(1.0, 0.6, 0.15)
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	var put := func(spot: Vector3, color: Color, bright: float) -> void:
		made.set_color(Color(color, bright))
		made.add_vertex(spot)
	for i in 3:
		var way := Vector3.RIGHT.rotated(Vector3.UP, i * TAU / 3)
		for k in STEPS:
			var ends: Array = [k, k + 1].map(func(step: int) -> Array:
				var share := step / float(STEPS)
				return [way.rotated(Vector3.UP, -1.9 * share), 0.13 * (1.0 - share), BRIGHT.lerp(WARM, minf(3.0 * share, 1.0)), 1.0 - share])
			for up: bool in [true, false]:  # seen from the side and from above
				for side in [-1, 1]:
					for corner: Array in [[0, 0], [1, 0], [1, side], [0, 0], [1, side], [0, side]]:
						var end: Array = ends[corner[0]]
						put.call(end[0] * 0.58 + (Vector3.UP if up else end[0]) * end[1] * corner[1], end[2], 0.0 if corner[1] else end[3])
		var ahead := way.cross(Vector3.UP)
		for plane: Array in [[way, Vector3.UP], [Vector3.UP, ahead], [ahead, way]]:  # a glint from every side
			for turned: Array in [plane, [plane[1], plane[0]]]:
				for tip: Vector3 in [turned[0] * 0.34, turned[0] * -0.34]:
					for side: Vector3 in [turned[1] * 0.1, turned[1] * -0.1]:
						put.call(way * 0.58, Color.WHITE, 1.0)
						put.call(way * 0.58 + tip, BRIGHT, 0.0)
						put.call(way * 0.58 + side, BRIGHT, 0.0)
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glow.cull_mode = BaseMaterial3D.CULL_DISABLED
	glow.vertex_color_use_as_albedo = true
	made.set_material(glow)
	return made.commit()


## A round bed: ferns and grass, and blossoms between them.
static func flowers(radius: float) -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	made.set_smooth_group(-1)
	var chance := RandomNumberGenerator.new()
	chance.seed = 5
	const PLANTS := 150
	for i in PLANTS:
		var foot := Vector3.RIGHT.rotated(Vector3.UP, i * 2.39996) * radius * 0.97 * sqrt((i + 0.5) / PLANTS)
		foot += Vector3(chance.randf_range(-0.12, 0.12), 0, chance.randf_range(-0.12, 0.12))
		var start := chance.randf_range(0.0, TAU)
		var green := Color("26401d").lerp(Color("6f8f3c"), chance.randf())
		for k in 5:
			var way := Vector3.RIGHT.rotated(Vector3.UP, start + (k + chance.randf_range(-0.3, 0.3)) * TAU / 5)
			made.set_color(green.lightened(0.06 * k))
			_leaf(made, foot, foot + way * chance.randf_range(0.22, 0.4) + Vector3(0, chance.randf_range(0.12, 0.42), 0), way.cross(Vector3.UP) * 0.055)
		if i % 3:
			continue
		var head := foot + Vector3(chance.randf_range(-0.1, 0.1), chance.randf_range(0.4, 0.7), chance.randf_range(-0.1, 0.1))
		var size := chance.randf_range(0.13, 0.22)
		made.set_color(green)
		_leaf(made, foot, head, Vector3(0.02, 0, -0.02))
		var petals: Color = [Color("e9e2ee"), Color("b9a2d8"), Color("e6d9c0")][i / 3 % 3]
		for k in 6:
			var way := Vector3.RIGHT.rotated(Vector3.UP, start + k * TAU / 6)
			made.set_color(petals.darkened(0.12 * (k % 2)))
			_leaf(made, head, head + way * size + Vector3(0, 0.55 * size, 0), way.cross(Vector3.UP) * 0.34 * size)
		made.set_color(Color("d9a441"))
		_leaf(made, head + Vector3(-0.04, 0.05, 0), head + Vector3(0.04, 0.05, 0), Vector3(0, 0, 0.04))
	made.generate_normals()
	return made.commit()


## A diamond from one end to the other, seen from both sides.
static func _leaf(made: SurfaceTool, from: Vector3, to: Vector3, aside: Vector3) -> void:
	var middle := from.lerp(to, 0.6)
	for corner: Vector3 in [from, middle + aside, to, from, to, middle - aside, from, to, middle + aside, from, middle - aside, to]:
		made.add_vertex(corner)


## An arrow that flies towards minus z. Its shaft has the colour of the corners.
static func arrow(feathers: Color) -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	made.set_smooth_group(-1)
	for turn in 2:
		var aside := Vector3.RIGHT if turn == 0 else Vector3.UP
		for part: Array in [  # half its width in front and behind, where it begins and ends
			[0.0, 0.10, -0.62, -0.36, Color("e8edf2")], [0.022, 0.022, -0.36, 0.42, Color("6d5238")],
			[0.02, 0.10, 0.20, 0.46, feathers],
		]:
			var corners := [
				aside * part[0] + Vector3.BACK * part[2], aside * -part[0] + Vector3.BACK * part[2],
				aside * part[1] + Vector3.BACK * part[3], aside * -part[1] + Vector3.BACK * part[3],
			]
			made.set_color(part[4])
			for i: int in [0, 1, 2, 1, 3, 2, 0, 2, 1, 1, 2, 3]:  # from both sides
				made.add_vertex(corners[i])
	made.generate_normals()
	return made.commit()


## A file that is read when it is first needed, and then kept.
static func kept(path: String) -> Resource:
	if not _kept.has(path):
		_kept[path] = load(path)
	return _kept[path]
