class_name Shapes
## Small building blocks that several parts of the world use.

const RING := preload("res://shaders/ring.gdshader")
const BUBBLE := preload("res://shaders/bubble.gdshader")


## A circle on the ground.
static func ring(
	radius: float, color: Color, line := 0.08, filling := 0.1, dashes := 0.0, shade := 0.0
) -> MeshInstance3D:
	var material := ShaderMaterial.new()
	material.shader = RING
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * 2.2 * radius
	for value: Array in [
		["color", color], ["radius", radius], ["size", 1.1 * radius], ["line", line],
		["filling", filling], ["dashes", dashes], ["shade", shade],
	]:
		material.set_shader_parameter(value[0], value[1])
	return thing(plane, material)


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


## A soft shine around something that glows. It always faces the camera.
static func halo(size: float, color: Color) -> MeshInstance3D:
	var fade := Gradient.new()
	fade.set_color(0, Color.WHITE)
	fade.set_color(1, Color.BLACK)
	var picture := GradientTexture2D.new()
	picture.gradient = fade
	picture.fill = GradientTexture2D.FILL_RADIAL
	picture.fill_from = Vector2(0.5, 0.5)
	picture.fill_to = Vector2(1.0, 0.5)
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = picture
	material.albedo_color = color
	var plane := QuadMesh.new()
	plane.size = Vector2.ONE * size
	return thing(plane, material)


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
