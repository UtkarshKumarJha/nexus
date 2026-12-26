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
	var sphere := SphereMesh.new()
	sphere.radius = radius
	sphere.height = 2.0 * radius
	return thing(sphere, material)


## Something that shines by itself.
static func light(mesh: Mesh, color: Color, strength := 2.0) -> MeshInstance3D:
	return thing(mesh, glow(color, strength))


static func glow(color: Color, strength := 2.0) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.emission_enabled = true
	material.emission = color
	material.emission_energy_multiplier = strength
	if color.a < 1.0:
		material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return material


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


static func ball(radius: float) -> SphereMesh:
	var mesh := SphereMesh.new()
	mesh.radius = radius
	mesh.height = 2.0 * radius
	mesh.radial_segments = 12
	mesh.rings = 6
	return mesh


## A long crystal: two pyramids with six sides, one on the other's base.
static func crystal(size: float) -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	made.set_smooth_group(-1)
	for i in 6:
		var a := Vector3(cos(i * TAU / 6) * 0.5, 0.15, sin(i * TAU / 6) * 0.5) * size
		var b := Vector3(cos((i + 1) * TAU / 6) * 0.5, 0.15, sin((i + 1) * TAU / 6) * 0.5) * size
		for corner: Vector3 in [a, b, Vector3(0, 1.5, 0) * size, b, a, Vector3(0, -1.0, 0) * size]:
			made.add_vertex(corner)
	made.generate_normals()
	return made.commit()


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


## A model of the pack with its colours in its corners, in the same light as the rest of the world.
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


## A file that is read when it is first needed, and then kept.
static func kept(path: String) -> Resource:
	if not _kept.has(path):
		_kept[path] = load(path)
	return _kept[path]
