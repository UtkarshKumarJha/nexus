class_name Ranks
extends Node3D
## Draws all soldiers among its brothers: every kind in one go, however many there are.

const STRIDE := 12 + March.NUMBERS  ## a place in the world, and what March.numbers says
const FAR := AABB(Vector3(-200, -5, -200), Vector3(400, 20, 400))  ## they can be anywhere

static var _shaders := {}

var _drawn := {}  ## model -> the MultiMeshes of bodies and hulls
var _sheets: MultiMesh  ## for the shadows of all of them
var _rings := {}  ## team -> MultiMesh


## Runs after the world has moved everybody, because parents come first.
func _process(delta: float) -> void:
	var rows := {}
	var rings := {}
	var all := PackedFloat32Array()
	for figure in get_parent().get_children():
		if not figure is Figure or figure.march == null or not figure.seen:
			continue
		var march: March = figure.march
		if march.dead:
			march.move(delta)
		else:
			_append(rings.get_or_add(figure.team, PackedFloat32Array()), Transform3D(Basis(), figure.position + Vector3(0, 0.04, 0)))
		if not _drawn.has(march.model):
			_drawn[march.model] = _build(figure.skin, March.drill(march.model))
		var row := PackedFloat32Array()
		_append(row, figure.transform * figure.body().transform)
		row.append_array(march.numbers())
		rows[march.model] = rows.get(march.model, PackedFloat32Array()) + row
	for model: String in _drawn:
		var row: PackedFloat32Array = rows.get(model, PackedFloat32Array())
		all += row
		for part: MultiMesh in _drawn[model]:
			_show(part, row, STRIDE)
	if _sheets == null:
		var sheet := Figure.shadow()
		_sheets = _several(sheet.mesh, sheet.material_override, true)
		sheet.free()
	_show(_sheets, all, STRIDE)
	for team: int in rings:
		if not _rings.has(team):
			var ring := Shapes.ring(0.62, Color(Palette.TEAM[team], 0.8), 0.03, 1.0, 0.0, 0.5)
			_rings[team] = _several(ring.mesh, ring.material_override, false)
			ring.free()
	for team: int in _rings:
		_show(_rings[team], rings.get(team, PackedFloat32Array()), 12)


static func _append(row: PackedFloat32Array, at: Transform3D) -> void:
	var b := at.basis
	var o := at.origin
	row.append_array([b.x.x, b.y.x, b.z.x, o.x, b.x.y, b.y.y, b.z.y, o.y, b.x.z, b.y.z, b.z.z, o.z])


static func _show(what: MultiMesh, row: PackedFloat32Array, stride: int) -> void:
	var count := row.size() / stride
	if what.instance_count < count:
		what.instance_count = count + 8
	what.visible_instance_count = count
	if count:
		var full := row.duplicate()  # the next one needs the same row
		full.resize(what.instance_count * stride)
		what.buffer = full


func _build(skin: Texture2D, drill: Dictionary) -> Array[MultiMesh]:
	var person := _paint(Figure.LEAVING, drill)  # one shader for the living and the fallen
	person.set_shader_parameter("skin", skin)
	person.set_shader_parameter("pattern", Figure.PATTERN)
	person.set_shader_parameter("becomes", Vector3(Figure.EMBER.r, Figure.EMBER.g, Figure.EMBER.b))
	Backdrop.tell(person)
	var shade := _paint(Figure.SHADE, drill)
	shade.set_shader_parameter("to_sun", Backdrop.TO_SUN)
	shade.next_pass = _paint(Figure.CONTOUR, drill)
	shade.next_pass.render_priority = Figure.OUTLINES
	return [_several(drill.body, person, true), _several(drill.hull, shade, true)]


func _several(mesh: Mesh, material: Material, told: bool) -> MultiMesh:
	var made := MultiMesh.new()
	made.transform_format = MultiMesh.TRANSFORM_3D
	made.use_colors = told
	made.use_custom_data = told
	made.mesh = mesh
	var node := MultiMeshInstance3D.new()
	node.multimesh = made
	node.material_override = material
	node.custom_aabb = FAR
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
	return made


## The same shader as for somebody with bones, told to take poses from the drill.
static func _paint(shader: Shader, drill: Dictionary) -> ShaderMaterial:
	if not _shaders.has(shader):
		_shaders[shader] = Shader.new()
		_shaders[shader].code = shader.code.replace("shader_type spatial;", "shader_type spatial;\n#define RANKS")
	var made := ShaderMaterial.new()
	made.shader = _shaders[shader]
	made.set_shader_parameter("moments", drill.moments)
	made.set_shader_parameter("legs", drill.legs)
	return made
