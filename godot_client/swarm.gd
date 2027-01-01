class_name Swarm
extends MultiMeshInstance3D
## Everything small that flies: sparks, dust or stones. Each grain is told once how it begins, and the
## graphics chip works out the rest of its way (swarm.gdshaderinc). However many there are, it is one
## node, drawn in one go, and the processor has nothing to do with them any more.

const ROOM := 768  ## grains at a time; more push out the oldest
const ANYWHERE := AABB(Vector3(-200, -5, -200), Vector3(400, 60, 400))

static var _shaders := {}

var _clock := 0.0
var _until := 0.0  ## when the last one is gone
var _next := 0


func _init(mesh: Mesh, shader: Shader, values := {}) -> void:
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.use_custom_data = true
	multimesh.mesh = mesh
	multimesh.instance_count = ROOM
	for i in ROOM:
		multimesh.set_instance_transform(i, Transform3D(Vector3.ZERO, Vector3(-1, 0, 0), Vector3.ZERO, Vector3.ZERO))
	if not _shaders.has(shader):
		_shaders[shader] = Shader.new()
		_shaders[shader].code = shader.code.replace("shader_type spatial;", "shader_type spatial;\n#define SWARM")
	var material := ShaderMaterial.new()
	material.shader = _shaders[shader]
	material.render_priority = 1  # above the soft outlines of whoever stands behind it
	for value: String in values:
		material.set_shader_parameter(value, values[value])
	material_override = material
	custom_aabb = ANYWHERE
	cast_shadow = SHADOW_CASTING_SETTING_OFF
	hide()


func _process(delta: float) -> void:
	_clock += delta
	visible = _clock < _until
	if visible:
		material_override.set_shader_parameter("clock", _clock)


func clear() -> void:
	_until = 0.0


## One grain. It starts `wait` seconds from now with the speed `way`, which `slows` takes from it every
## second. `pull` is how fast it gets faster upwards, so weight is below 0. With a `spin`, `way` is instead
## where it circles around `from`, and how fast it climbs.
func throw(from: Vector3, way: Vector3, life: float, size: float, color: Color, pull := 0.0, slows := 0.0, angle := 0.0, shape := 0, spin := 0.0, wait := 0.0) -> void:
	var born := _clock + wait
	multimesh.set_instance_transform(_next, Transform3D(way, Vector3(born, life, size), Vector3(pull, slows, angle), from))
	multimesh.set_instance_color(_next, color)
	multimesh.set_instance_custom_data(_next, Color(shape, spin, randf(), 0.0))
	_next = (_next + 1) % ROOM
	_until = maxf(_until, born + life)
